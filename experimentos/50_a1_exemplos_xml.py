"""T5: exemplos anotados em XML ajudam a A1 a seguir o criador?

Proposta do coorientador (call de 02/10): em vez da transcrição crua, o exemplo
few-shot vai com as tags da taxonomia dele, para o modelo ver a estrutura. O
relatório dele (03/10) recomenda o contrário, não expor a taxonomia ao gerador.
O desenho que resolve a contradição: o XML vira uma condição de teste, e a
avaliação anota o roteiro do zero, com qualquer tag removida da saída.

Duas condições, mesma A1 (a1_fewshot.generate_script, mesmo prompt de sistema,
uma chamada), mesmos 12 temas e mesmas 3 repetições da rodada v2, mesmos 12
vídeos do corpus como exemplo. Só muda o formato do exemplo:

  a1_limpo_v3   transcrição do Whisper large-v3, sem tags
  a1_xml        a mesma transcrição com as tags macro e micro, marca mantida
                quando aparece em pelo menos 2 das 3 passadas do script 47
  a1_corpus     (04/10) as transcrições do corpus, como a A1 lê por padrão; serve para
                repetir a v2_pt e ver se a diferença entre ela e a1_limpo_v3 é oscilação
  a1_anti_molde (05/10) igual a a1_corpus, com uma nota que proíbe as aberturas-modelo e o
                "pois é" (a caricatura medida no script 52b); o prompt de produção não muda

Os dois usam o texto do large-v3 para que a única diferença seja a tag. A
condição v2_pt da rodada (transcrição antiga do corpus, sem tags) fica como
referência. A anotação dos roteiros é do script 47 (--fonte xml) e a análise do
48 (parte t5).

Uso (venv de experimentos, no WSL, com o .env carregado):
    python experimentos/50_a1_exemplos_xml.py --mostrar ManualDoMundo
    python experimentos/50_a1_exemplos_xml.py --teto 0.30
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("OUTPUT_LANGUAGE", "pt")

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
sys.path.insert(0, str(RAIZ))

ORIGEM = DADOS / "exploratorio_roteiros_pt.json"
ANOT = DADOS / "oratoria_coorientador_pt.json"
DESTINO = DADOS / "a1_xml_roteiros_pt.json"
# rodada de 03/10: gasto_rodada_0310.json, teto 1,50; a de 04/10 usa GASTO_RODADA e TETO_RODADA
GASTO = DADOS / os.getenv("GASTO_RODADA", "gasto_rodada_0310.json")
TETO_DIA = float(os.getenv("TETO_RODADA", "1.50"))
NOTA_XML = ("As transcrições estão anotadas com tags XML. A tag externa de cada frase diz a função "
            "dela no vídeo (gancho, contexto, desenvolvimento, virada, arremate, cta); as tags internas "
            "marcam recursos de oratória (pergunta_retorica, bordao, analogia, escalada, enderecamento, "
            "humor, etapa, autoridade, atenuacao, intensificacao). Use as tags só para entender como o "
            "criador estrutura o vídeo. O roteiro sai em texto corrido, sem nenhuma tag.\n\n")
NOTA_ANTI = ("Atenção à abertura e às marcas de fala: não comece com fórmulas genéricas como \"Você sabia que\", "
             "\"Você já imaginou\", \"Você já parou pra pensar\", \"Já pensou\" ou \"Imagina só\", e não use \"pois é\". "
             "Abra e conduza o vídeo como este criador faz nas transcrições abaixo, usando as expressões dele, não "
             "expressões genéricas de vídeo curto.\n\n")
_trava = threading.Lock()


def _maioria(rotulos: list[list[str]], minimo: int) -> list[str]:
    out = []
    for col in zip(*rotulos):
        c, n = Counter(col).most_common(1)[0]
        out.append(c if n >= minimo else "O")
    return out


def render(reg: dict, xml: bool) -> str:
    """Texto do vídeo; com xml=True, a função macro envolve a frase e o recurso micro o trecho."""
    pal, de = reg["palavras"], reg["frase_de_palavra"]
    if not xml:
        return " ".join(pal)
    ps = reg["passadas"][:3]
    minimo = 2 if len(ps) >= 3 else 1
    micro = _maioria([p["micro"] for p in ps], minimo)
    macro = _maioria([p["macro"] for p in ps], minimo)
    partes = []
    for f in sorted(set(de)):
        idx = [i for i, x in enumerate(de) if x == f]
        dentro, i = [], 0
        while i < len(idx):
            cat = micro[idx[i]]
            j = i
            while j + 1 < len(idx) and micro[idx[j + 1]] == cat:
                j += 1
            trecho = " ".join(pal[k] for k in idx[i:j + 1])
            dentro.append(trecho if cat == "O" else f"<{cat}>{trecho}</{cat}>")
            i = j + 1
        func = macro[f] if f < len(macro) and macro[f] != "O" else "desenvolvimento"
        partes.append(f"<{func}>{' '.join(dentro)}</{func}>")
    return " ".join(partes)


def exemplos(xml: bool) -> dict[str, list[str]]:
    anot = json.loads(ANOT.read_text(encoding="utf-8"))["reais"]
    out: dict[str, list[str]] = {}
    for k in sorted(anot):
        c, particao, _ = k.split("|")
        if particao == "corpus":
            out.setdefault(c, []).append(render(anot[k], xml))
    return out


def _custo(prompt: int, saida: int) -> float:
    from core.config import PRICING
    p = PRICING["gpt-4.1-mini"]
    return (prompt * p["prompt"] + saida * p["completion"]) / 1_000_000


def gerar(tema, criador, exs, xml, nota=None):
    from agents import a1_fewshot
    from core.session import Session
    s = Session(architecture="A1", language="pt", topic=tema)
    texto = a1_fewshot.generate_script(s, tema, criador, examples=exs[criador] if exs else None,
                                       examples_note=nota if nota is not None else (NOTA_XML if xml else ""))
    m = s.metrics
    return texto, {"chamadas": m.n_llm_calls, "tokens_prompt": m.prompt_tokens, "tokens_saida": m.completion_tokens,
                   "custo_usd": _custo(m.prompt_tokens, m.completion_tokens), "stage": s.stage}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teto", type=float, default=0.0)
    ap.add_argument("--mostrar", default="", help="imprime o primeiro exemplo XML de um criador e sai")
    ap.add_argument("--paralelo", type=int, default=6)
    ap.add_argument("--repeticoes", default="1,2,3")
    ap.add_argument("--condicoes", default="a1_limpo_v3,a1_xml")
    a = ap.parse_args()
    if a.mostrar:
        print(exemplos(True)[a.mostrar][0])
        return 0
    if not 0 < a.teto <= TETO_DIA:
        raise SystemExit(f"teto inválido: {a.teto}")
    origem = json.loads(ORIGEM.read_text(encoding="utf-8"))
    estado = json.loads(DESTINO.read_text(encoding="utf-8")) if DESTINO.exists() else {"roteiros": []}
    gasto = json.loads(GASTO.read_text(encoding="utf-8")) if GASTO.exists() else {"anotacao_usd": 0.0, "geracao_usd": 0.0}
    gasto.setdefault("anotacao_usd", 0.0)
    gasto.setdefault("geracao_usd", 0.0)
    feitos = {r["chave"] for r in estado["roteiros"]}
    etapa, parar = [0.0], threading.Event()

    reps = [int(x) for x in a.repeticoes.split(",")]
    for cond in a.condicoes.split(","):
        xml = cond == "a1_xml"
        exs = None if cond in ("a1_corpus", "a1_anti_molde") else exemplos(xml)
        nota = NOTA_ANTI if cond == "a1_anti_molde" else None
        tarefas = [(cond, xml, ch.split(":", 1)[0], ch.split(":", 1)[1], t["tema"], rep)
                   for ch, t in origem["temas"].items() for rep in reps
                   if f"{cond}|A1|{ch.split(':', 1)[0]}|{ch.split(':', 1)[1]}|r{rep}" not in feitos]
        print(f"{cond}: {len(tarefas)} pendentes | exemplos por criador "
              f"{ {c: len(v) for c, v in (exs or {}).items() if c in {t[2] for t in tarefas}} or 'corpus' }", flush=True)

        def executar(t):
            cond, xml, criador, video, tema, rep = t
            if parar.is_set():
                return
            t0 = time.time()
            try:
                texto, extra = gerar(tema, criador, exs, xml, nota)
            except Exception as e:
                print(f"  FALHOU {cond} {criador} {video} r{rep}: {type(e).__name__}: {e}", flush=True)
                return
            limpo = re.sub(r"\s+", " ", re.sub(r"</?[a-z_]+>", " ", texto)).strip()
            reg = {"chave": f"{cond}|A1|{criador}|{video}|r{rep}", "condicao": cond, "criador": criador,
                   "video": video, "tema": tema, "arquitetura": "A1", "repeticao": rep, "roteiro": texto,
                   "roteiro_limpo": limpo, "vazou_tag": limpo != re.sub(r"\s+", " ", texto).strip(),
                   "segundos": round(time.time() - t0, 1), **extra}
            with _trava:
                estado["roteiros"].append(reg)
                gasto["geracao_usd"] += extra["custo_usd"]
                etapa[0] += extra["custo_usd"]
                DESTINO.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
                GASTO.write_text(json.dumps(gasto, indent=2), encoding="utf-8")
                if etapa[0] >= a.teto or sum(v for v in gasto.values() if isinstance(v, (int, float))) >= TETO_DIA:
                    parar.set()
                    print("  TETO ATINGIDO. Parando.", flush=True)
            print(f"  {cond} {criador:<15} {video} r{rep}  prompt {extra['tokens_prompt']}  "
                  f"US$ {extra['custo_usd']:.4f}" + ("  (vazou tag)" if reg["vazou_tag"] else ""), flush=True)

        with ThreadPoolExecutor(max_workers=a.paralelo) as ex:
            list(ex.map(executar, tarefas))
    print(f"fim | geração desta execução US$ {etapa[0]:.4f} | dia US$ "
          f"{gasto['geracao_usd'] + gasto['anotacao_usd']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
