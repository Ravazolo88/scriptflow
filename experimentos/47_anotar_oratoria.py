"""Taxonomia de oratória do coorientador (macro + micro) anotada com o gpt-6-luna.

O código dele (coorientador/codigo/) anota com um modelo local de 27B. Aqui só o
anotador muda: os prompts, as categorias e os cinco exemplos resolvidos são
importados de coorientador/codigo/taxonomia_shorts.py sem alteração. São duas
chamadas por texto, uma para a camada micro (recursos, por palavra) e uma para
a macro (função de cada frase).

Fontes:
  t0        os 3 Shorts que o coorientador anotou, sobre a lista de palavras dele,
            para comparar as duas anotações marca a marca (teste de mesa)
  reais     os 105 vídeos, sobre as palavras do Whisper large-v3 com tempo
            (dados/palavras_largev3_pt.json), para o cruzamento com a prosódia
  cru       as 105 imitações com texto cru do teste 2 (outra_voz_cru)
  roteiros  roteiros da rodada v2 (v2_pt, A1/A2/A3) e da A2 com o tema corrigido
  xml       roteiros da A1 do script 50 (exemplos limpos e exemplos em XML)
  reserva3  19/10: os 48 vídeos da reserva 3, para o perfil da estrutura ter os mesmos vídeos que a régua v2
  deepseek  15/10: roteiros gerados pelo DeepSeek V4.1 Flash (C0a, C2, C7 nos 70 temas; A1/A2/A3 nos 32),
            rotulados depois da geração pelo mesmo luna que rotulou as transcrições (reunião de 14/10)

Uma passada por texto. O luna não aceita temperatura 0, então o rótulo varia
entre chamadas; --passadas 3 com --amostra anota mais duas vezes o corpus dos 4
criadores das arquiteturas (os exemplos em XML do script 50 usam a maioria das
3) e 3 vídeos de cada outro criador. Isso mede o ruído do anotador, o número
comparável ao do relatório dele.

Gasto em dados/gasto_rodada_0310.json; o total do dia não passa de US$ 1,50.

Uso (venv de experimentos, no WSL, com o .env carregado):
    python experimentos/47_anotar_oratoria.py --fonte t0 --teto 0.05
    python experimentos/47_anotar_oratoria.py --fonte reais --teto 0.40
    python experimentos/47_anotar_oratoria.py --fonte reais --amostra --passadas 3 --teto 0.15
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
REPO = RAIZ.parent
DADOS = AQUI / "dados"
GUI = REPO / "coorientador"
SAIDA = DADOS / "oratoria_coorientador_pt.json"
GASTO = DADOS / os.getenv("GASTO_RODADA", "gasto_rodada_0310.json")
TETO_DIA = float(os.getenv("TETO_RODADA", "1.50"))
MODELO = "gpt-6-luna"
PRECO = {"entrada": 0.10, "cache": 0.01, "saida": 0.50}
CRIADORES_V2 = ("v2_pt", "a2_com_tema")
ARQ = {"CienciaTodoDia", "DrauzioVarella", "ManualDoMundo", "VoceSabia"}


def _taxonomia():
    spec = importlib.util.spec_from_file_location("taxonomia_shorts", GUI / "codigo" / "taxonomia_shorts.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


tx = _taxonomia()

ESQ_MICRO = {"type": "object", "additionalProperties": False, "properties": {"marcas": {"type": "array", "items": {
    "type": "object", "additionalProperties": False,
    "properties": {"inicio": {"type": "integer"}, "fim": {"type": "integer"},
                   "categoria": {"type": "string", "enum": list(tx.MICRO)}},
    "required": ["inicio", "fim", "categoria"]}}}, "required": ["marcas"]}
ESQ_MACRO = {"type": "object", "additionalProperties": False, "properties": {"segmentos": {"type": "array", "items": {
    "type": "object", "additionalProperties": False,
    "properties": {"frase": {"type": "integer"}, "funcao": {"type": "string", "enum": list(tx.MACRO)}},
    "required": ["frase", "funcao"]}}}, "required": ["segmentos"]}


# ---------------------------------------------------------------- rótulos ---
# Mesmas regras de anotar_shorts.py (copiadas para não depender do servidor local).

def micro_para_rotulos(marcas: list[dict], n: int) -> list[str]:
    rot = ["O"] * n
    for m in marcas:
        try:
            i, j, c = int(m["inicio"]), int(m["fim"]), str(m["categoria"]).lower()
        except (KeyError, TypeError, ValueError):
            continue
        if c not in tx.MICRO or not (0 <= i <= j < n) or (j - i) > 25:
            continue
        for k in range(i, j + 1):
            if rot[k] == "O":
                rot[k] = c
    return rot


def macro_para_rotulos(segmentos: list[dict], n_frases: int) -> list[str]:
    rot = ["O"] * n_frases
    for s in segmentos:
        try:
            i, f = int(s["frase"]), str(s["funcao"]).lower()
        except (KeyError, TypeError, ValueError):
            continue
        if f in tx.MACRO and 0 <= i < n_frases:
            rot[i] = f
    return rot


# ----------------------------------------------------------------- fontes ---

def _frases_por_pontuacao(palavras: list[str]) -> tuple[list[str], list[int]]:
    """Agrupa palavras em frases pela pontuação final; devolve as frases e a frase de cada palavra."""
    frases, de, atual = [], [], []
    for p in palavras:
        atual.append(p)
        de.append(len(frases))
        if re.search(r"[.?!…]['\"”)]*$", p):
            frases.append(" ".join(atual))
            atual = []
    if atual:
        frases.append(" ".join(atual))
    return frases, de


def _item(palavras: list[str], **extra) -> dict:
    frases, de = _frases_por_pontuacao(palavras)
    return {"palavras": palavras, "frases": frases, "frase_de_palavra": de, **extra}


def carregar(fonte: str, amostra: bool, so_corpus: bool = False, so_reserva: bool = False) -> dict[str, dict]:
    if fonte == "t0":
        out = {}
        for p in sorted((GUI / "dados" / "transcricoes").glob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            pal = [w["text"].strip() for w in d["palavras"] if w.get("text", "").strip()]
            frases = [f["text"].strip() for f in d.get("frases", []) if f.get("text", "").strip()]
            out[p.stem] = {"palavras": pal, "frases": frases}
        return out
    if fonte == "reais":
        base = json.loads((DADOS / "palavras_largev3_pt.json").read_text(encoding="utf-8"))
        out = {k: _item([w["p"] for w in v if w["p"].strip()]) for k, v in base.items() if len(v) >= 30}
        if so_corpus:
            # 07/10: só o corpus vigente (base corrigida), que vira exemplo marcado no script 72
            atual = json.loads((RAIZ / "corpus" / "pt" / "transcriptions.json").read_text(encoding="utf-8"))
            vale = {f"{c}|corpus|{v['video']}" for c, vs in atual.items() for v in vs}
            out = {k: v for k, v in out.items() if k in vale}
        if so_reserva:
            # 08/10: a reserva vigente (antiga e nova), para o pacote do coorientador ter as 140 transcrições marcadas
            vale = set()
            for arq, part in (("holdout.json", "holdout"), ("reserva2.json", "reserva2")):
                for c, vs in json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8")).items():
                    vale |= {f"{c}|{part}|{v['video']}" for v in vs}
            out = {k: v for k, v in out.items() if k in vale}
        if amostra:
            # corpus inteiro dos 4 criadores das arquiteturas (viram exemplo em XML no script 50)
            # e 3 vídeos do corpus de cada um dos outros
            vistos: dict[str, int] = {}
            fica = {}
            for k in sorted(out):
                c, particao, _ = k.split("|")
                if particao == "corpus" and (c in ARQ or vistos.get(c, 0) < 3):
                    vistos[c] = vistos.get(c, 0) + 1
                    fica[k] = out[k]
            out = fica
        return out
    if fonte == "reserva3":  # 19/10, P13b: os 48 vídeos da reserva 3 (Whisper large-v3 pelo Groq, script 95)
        out = {}
        for c, vs in json.loads((RAIZ / "corpus" / "pt" / "reserva3.json").read_text(encoding="utf-8")).items():
            for v in vs:
                ws = (v.get("transcription") or "").split()
                if len(ws) >= 30:
                    out[f"{c}|reserva3|{v['video']}"] = _item(ws)
        return out
    if fonte == "temas_teste":  # 21/10, P14: roteiros dos temas de teste (CONDS_ANOTAR, separadas por vírgula)
        out = {}
        for cond in os.getenv("CONDS_ANOTAR", "a1_base,a1_estrutura,a1_estrutura_texto,ficha").split(","):
            arq = DADOS / f"temas_teste_roteiros_{cond.strip()}_pt.json"
            if not arq.exists():
                continue
            for r in json.loads(arq.read_text(encoding="utf-8"))["roteiros"]:
                if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                    out[f"{cond.strip()}|{r['criador']}|{r['tema_id']}"] = _item(r["roteiro"].split())
        return out
    if fonte == "cru":
        base = json.loads((DADOS / "texto_cru_voz_pt.json").read_text(encoding="utf-8"))
        return {k: _item(v["outra_voz_cru"].split()) for k, v in base.items() if v.get("outra_voz_cru")}
    if fonte == "roteiros":
        regs = json.loads((DADOS / "rodada_v2_roteiros_pt.json").read_text(encoding="utf-8"))["roteiros"]
        return {f"{r['condicao']}|{r['arquitetura']}|{r['criador']}|{r['video']}|r{r['repeticao']}":
                _item((r["roteiro"] or "").split()) for r in regs
                if r["condicao"] in CRIADORES_V2 and (r["roteiro"] or "").strip()}
    if fonte == "xml":
        regs = json.loads((DADOS / "a1_xml_roteiros_pt.json").read_text(encoding="utf-8"))["roteiros"]
        return {r["chave"]: _item(r["roteiro_limpo"].split()) for r in regs if r.get("roteiro_limpo")}
    if fonte == "piloto":  # 07/10, script 73: o texto sem tags, rotulado do zero
        regs = json.loads((DADOS / "piloto_tags_roteiros_pt.json").read_text(encoding="utf-8"))["roteiros"]
        return {r["chave"]: _item(r["roteiro_limpo"].split()) for r in regs if r.get("roteiro_limpo")}
    if fonte == "deepseek":  # 15/10: roteiros gerados pelo DeepSeek V4.1 Flash (reunião de 14/10), rotulados depois
        out = {}
        for r in json.loads((DADOS / "piloto_tags_roteiros_deepseek_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r.get("roteiro_limpo"):
                out[f"ds|{r['condicao'].replace('piloto_', '')}|{r['criador']}|{r['video']}"] = _item(r["roteiro_limpo"].split())
        for r in json.loads((DADOS / "base2_roteiros_deepseek_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                out[f"ds|{r['arquitetura']}|{r['criador']}|{r['video']}"] = _item(r["roteiro"].split())
        return out
    raise SystemExit(f"fonte desconhecida: {fonte}")


# ---------------------------------------------------------------- chamada ---

def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonte", required=True, choices=["t0", "reais", "reserva3", "temas_teste", "cru", "roteiros", "xml", "piloto", "deepseek"])
    ap.add_argument("--passadas", type=int, default=1)
    ap.add_argument("--amostra", action="store_true",
                    help="só o corpus dos 4 criadores das arquiteturas e 3 vídeos de cada outro")
    ap.add_argument("--so-corpus", action="store_true", help="só o corpus vigente dos 7 criadores (07/10)")
    ap.add_argument("--so-reserva", action="store_true", help="só a reserva vigente dos 7 criadores (08/10)")
    ap.add_argument("--teto", type=float, required=True, help="limite desta execução, em US$")
    ap.add_argument("--limite", type=int, default=0, help="só os N primeiros textos (teste)")
    args = ap.parse_args()
    if not 0 < args.teto <= TETO_DIA:
        raise SystemExit(f"teto inválido: {args.teto}")

    from openai import OpenAI
    cli = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    todos = _ler(SAIDA, {})
    est = todos.setdefault(args.fonte, {})
    gasto = _ler(GASTO, {"anotacao_usd": 0.0, "geracao_usd": 0.0})
    trava, parar, etapa = threading.Lock(), threading.Event(), [0.0]
    formato = {"schema": True}

    def pedir(sistema, usuario, esquema, nome):
        for tentativa in range(3):
            try:
                rf = ({"type": "json_schema", "json_schema": {"name": nome, "schema": esquema, "strict": True}}
                      if formato["schema"] else {"type": "json_object"})
                r = cli.chat.completions.create(model=MODELO, response_format=rf, messages=[
                    {"role": "system", "content": sistema}, {"role": "user", "content": usuario}])
                u = r.usage
                cache = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
                c = ((u.prompt_tokens - cache) * PRECO["entrada"] + cache * PRECO["cache"]
                     + u.completion_tokens * PRECO["saida"]) / 1e6
                with trava:
                    etapa[0] += c
                    gasto["anotacao_usd"] += c
                    if etapa[0] >= args.teto or gasto["anotacao_usd"] + gasto["geracao_usd"] >= TETO_DIA:
                        parar.set()
                return json.loads(r.choices[0].message.content or "{}")
            except Exception as e:
                if formato["schema"] and "response_format" in str(e):
                    formato["schema"] = False
                    print("  json_schema recusado; usando json_object", flush=True)
                    continue
                if tentativa == 2:
                    raise
                time.sleep(3)
        return {}

    textos = carregar(args.fonte, args.amostra, args.so_corpus, args.so_reserva)
    tarefas = []
    for k, it in textos.items():
        feitas = len(est.get(k, {}).get("passadas", []))
        tarefas += [(k, it)] * max(0, args.passadas - feitas)
    if args.limite:
        tarefas = tarefas[: args.limite]
    print(f"{args.fonte}: {len(textos)} textos, {len(tarefas)} anotações pendentes "
          f"({2 * len(tarefas)} chamadas) | gasto do dia US$ {gasto['anotacao_usd'] + gasto['geracao_usd']:.4f}"
          f" | teto desta execução US$ {args.teto:.2f}", flush=True)

    def fazer(tarefa):
        k, it = tarefa
        if parar.is_set():
            return
        try:
            rm = pedir(tx.SISTEMA_MICRO, tx.montar_prompt_micro(it["palavras"]), ESQ_MICRO, "micro")
            ra = pedir(tx.SISTEMA_MACRO, tx.montar_prompt_macro(it["frases"]), ESQ_MACRO, "macro")
        except Exception as e:
            print(f"  falhou {k}: {type(e).__name__}: {str(e)[:120]}", flush=True)
            return
        passada = {"micro": micro_para_rotulos(rm.get("marcas", []), len(it["palavras"])),
                   "macro": macro_para_rotulos(ra.get("segmentos", []), len(it["frases"])),
                   "marcas": rm.get("marcas", []), "segmentos": ra.get("segmentos", [])}
        with trava:
            reg = est.setdefault(k, {kk: vv for kk, vv in it.items()})
            reg.setdefault("passadas", []).append(passada)

    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(fazer, tarefas))
    SAIDA.write_text(json.dumps(todos, ensure_ascii=False), encoding="utf-8")
    GASTO.write_text(json.dumps(gasto, indent=2), encoding="utf-8")
    print(f"custo desta execução US$ {etapa[0]:.4f} | dia US$ {gasto['anotacao_usd'] + gasto['geracao_usd']:.4f}"
          + (" | TETO ATINGIDO" if parar.is_set() else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
