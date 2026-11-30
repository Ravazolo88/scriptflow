"""179 — Controle sem nenhuma informação do criador (cartão C62, pedido do orientador, 25/11/2026).

O "roteiro genérico" da rodada (A1_SHOTS=0) não lê transcrições, mas recebe o nome do criador, o tamanho típico e as
frequências de abertura e fechamento. Este controle recebe SÓ o tema e uma instrução de escrita geral
(prompts/p12/fewshot_neutro.md, via a1_fewshot.generate_script(sem_criador=True)): sem nome, sem tamanho, sem
frequências, sem transcrições. Mesmo gerador e checkpoint (deepseek/deepseek-v4.1-flash, 20260910), temperatura 0,7,
prompt p12, provedor DeepInfra fp8 (a Morph deixou de servir o modelo em 16/11; mesmo caminho do teste 176).

Desenho: como o controle não tem criador, são 6 temas da rodada x 10 amostras = 60 roteiros neutros. O mesmo roteiro
é atribuído pela régua (mesmo código da rodada, 101._base) e comparado com cada um dos 7 criadores "pedidos".
  - distribuição de atribuições entre os 7 (para onde cai um texto sem estilo: "atração do texto neutro");
  - acerto se cada roteiro for contado contra cada um dos 7: vale 1/7 por construção, porque cada roteiro é
    atribuído a um só criador; o que informa é a distribuição e, por criador, a fração de roteiros atribuída a ele;
  - juiz: 1 criador sorteado por roteiro (semente 179), mesmo pedido do juiz da rodada (101.juiz), "Criador X",
    12 vídeos reservados como referência, Sonnet por claude -p; compara com o genérico (3,14) e a âncora errada (3,11).

Etapas (cada uma retoma de onde parou; tudo grava em dados/179_controle_neutro_pt.json):
  --teste     1 roteiro (frango, amostra 1), mede custo e projeta os 60; pare se a projeção passar de US$ 1,00
  --gerar     os 60 roteiros (teto --teto, padrão US$ 1,00 no total)
  --avaliar   sem API: régua, distribuição, acerto contra cada criador, tamanho   (WSL, venv do projeto)
  --juiz      60 chamadas ao Sonnet via claude -p                                  (Windows, claude no PATH)

Uso (WSL, venv do projeto, .env carregado):
  OPENROUTER_PROVEDOR=deepinfra/fp8 GERADOR=deepseek/deepseek-v4.1-flash PROMPT_VERSAO=p12 GEN_TEMPERATURE=0.7 \
      COM_RESERVA3=1 .venv/bin/python experimentos/179_controle_neutro.py --teste
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import random
import statistics as st
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("OUTPUT_LANGUAGE", "pt")
AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
sys.path.insert(0, str(RAIZ))
SAIDA = DADOS / "179_controle_neutro_pt.json"
SEMENTE_JUIZ = 179
AMOSTRAS = range(1, 11)
_trava = threading.Lock()
GENERICO_REGUA = 21.0   # % de acerto do genérico da rodada (A1 sem exemplos), do cap. 6
GENERICO_JUIZ = 3.14    # nota média do genérico
ANCORA_ERRADA_JUIZ = 3.11  # nota média da âncora errada (script 175)


def _mod(nome, arq):
    s = importlib.util.spec_from_file_location(nome, AQUI / arq)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler():
    return json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {"roteiros": []}


def _gravar(d):
    SAIDA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ geração

def gerar(m101, teste: bool, teto: float):
    from core import config
    if config.MODEL != "deepseek/deepseek-v4.1-flash":
        raise SystemExit("defina GERADOR=deepseek/deepseek-v4.1-flash (checkpoint de 10/09, fixado)")
    if config.GEN_TEMPERATURE != 0.7 or not config.PROMPT_VERSAO.startswith("p12"):
        raise SystemExit("defina GEN_TEMPERATURE=0.7 e PROMPT_VERSAO=p12")
    if os.getenv("OPENROUTER_PROVEDOR", "").strip().lower() != "deepinfra/fp8":
        raise SystemExit("defina OPENROUTER_PROVEDOR=deepinfra/fp8 (a Morph não serve mais o modelo)")
    from agents import a1_fewshot
    from core.session import Session
    est = _ler()
    feitos = {(r["tema_id"], r["amostra"]) for r in est["roteiros"] if r.get("stage") == "done"}
    tarefas = [(k, a) for a in AMOSTRAS for k in m101.TEMAS if (k, a) not in feitos]
    if teste:
        tarefas = [("frango", 1)] if ("frango", 1) not in feitos else []
    gasto = [sum(r.get("custo_usd", 0.0) for r in est["roteiros"])]
    parar = threading.Event()
    print(f"{len(tarefas)} roteiros a gerar | já feitos {len(feitos)} | gasto até agora US$ {gasto[0]:.4f}", flush=True)

    def um(t):
        k, a = t
        if parar.is_set():
            return
        tema = m101.TEMAS[k][0]
        t0 = time.time()
        s = Session(architecture="A1", language="pt", topic=tema)
        try:
            texto = a1_fewshot.generate_script(s, tema, "", sem_criador=True)
        except Exception as e:
            print(f"  FALHOU {k} a{a}: {type(e).__name__}: {e}"[:600], flush=True)
            return
        m = s.metrics
        reg = {"tema_id": k, "tema": tema, "amostra": a, "roteiro": texto, "stage": s.stage,
               "prompt": config.PROMPT_VERSAO, "temperatura": config.GEN_TEMPERATURE, "gerador": config.MODEL,
               "segundos": round(time.time() - t0, 1), "chamadas": m.n_llm_calls, "tokens_prompt": m.prompt_tokens,
               "tokens_saida": m.completion_tokens, "custo_usd": m.cost_usd, "provedores": m.provedores,
               "modelos_servidos": m.modelos_servidos,
               "palavras": len(texto.split())}
        with _trava:
            e2 = _ler()
            e2["roteiros"] = [r for r in e2["roteiros"] if (r["tema_id"], r["amostra"]) != (k, a)] + [reg]
            _gravar(e2)
            gasto[0] += m.cost_usd
            if gasto[0] >= teto:
                parar.set()
                print("  TETO ATINGIDO. Parando.", flush=True)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(um, tarefas))
    est = _ler()
    rs = [r for r in est["roteiros"] if r.get("stage") == "done"]
    if rs:
        c = st.mean(r["custo_usd"] for r in rs)
        print(f"{len(rs)} roteiros prontos | custo médio US$ {c:.6f} | total US$ {sum(r['custo_usd'] for r in rs):.4f} "
              f"| projeção dos 60: US$ {60 * c:.4f} | provedores {sorted({str(r['provedores']) for r in rs})}", flush=True)
        print(f"  palavras: mediana {st.median(r['palavras'] for r in rs)}", flush=True)
        for r in rs[:1]:
            print("--- exemplo ---\n" + r["roteiro"][:700], flush=True)


# ------------------------------------------------------------------ régua (sem API)

def avaliar(m101):
    SETE = m101.SETE
    B = m101._base()
    np, m93, IDX, prep = B["np"], B["m93"], B["IDX"], B["prep"]
    aj, y, escala, rs = B["aj"], B["y"], B["escala"], B["rs"]
    est = _ler()
    itens = [r for r in est["roteiros"] if r.get("stage") == "done" and (r.get("roteiro") or "").strip()]
    for it in itens:
        d = prep({"texto": it["roteiro"]})
        linha = m93.dist_regua(aj, y, rs["régua"], escala, [d])[0]
        it["regua_atribuido"] = SETE[int(np.argmin(linha))]
        it["dist_7"] = {c: round(float(linha[IDX[c]]), 6) for c in SETE}
    n = len(itens)
    cont = {c: sum(i["regua_atribuido"] == c for i in itens) for c in SETE}
    dist = {c: round(100 * cont[c] / n, 1) for c in SETE}
    # acerto contando cada roteiro neutro contra cada um dos 7 "pedidos": por criador = fração atribuída a ele; a média
    # dos 7 é exatamente 1/7 (cada roteiro é atribuído a um só), então o que informa é o desvio da uniforme
    acerto_por = {c: dist[c] for c in SETE}
    media7 = round(st.mean(acerto_por.values()), 2)
    esperado = n / 7
    qui2 = round(sum((cont[c] - esperado) ** 2 / esperado for c in SETE), 2)
    maior = max(SETE, key=lambda c: cont[c])
    # faixa de 95% por reamostragem dos temas x amostras (roteiros), semente fixa, para a fração do mais atraente
    rnd = random.Random(179)
    boot = []
    for _ in range(10000):
        amostra = [itens[rnd.randrange(n)]["regua_atribuido"] for _ in range(n)]
        boot.append(100 * amostra.count(maior) / n)
    boot.sort()
    por_tema = {k: {c: sum(1 for i in itens if i["tema_id"] == k and i["regua_atribuido"] == c) for c in SETE}
                for k in sorted({i["tema_id"] for i in itens})}
    est["regua"] = {"n_roteiros": n, "atribuidos": cont, "distribuicao_pct": dist,
                    "acerto_por_criador_pedido_pct": acerto_por, "acerto_medio_contra_os_7_pct": media7,
                    "acaso_pct": round(100 / 7, 1), "generico_atual_pct": GENERICO_REGUA,
                    "mais_atraente": maior, "mais_atraente_pct": dist[maior],
                    "mais_atraente_faixa95": [round(boot[250], 1), round(boot[9749], 1)],
                    "qui_quadrado_uniforme_6gl": qui2, "criadores_sem_nenhum": [c for c in SETE if cont[c] == 0],
                    "por_tema": por_tema,
                    "palavras_mediana": st.median(i["palavras"] for i in itens),
                    "palavras_faixa": [min(i["palavras"] for i in itens), max(i["palavras"] for i in itens)],
                    "nota": "a média contra os 7 é 1/7 por construção; o acerto do genérico (21,0%) é contra o criador pedido"}
    _gravar(est)
    print(json.dumps(est["regua"], ensure_ascii=False, indent=1))


# ------------------------------------------------------------------ juiz (Windows, claude -p)

def juiz(m101):
    SETE = m101.SETE
    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m98.VAZIA.mkdir(exist_ok=True)
    sis = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    arq_sis = m98.VAZIA / "sis_rf_12refs.txt"
    arq_sis.write_text(sis, encoding="utf-8")
    refs = {}
    for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8")).items():
            refs.setdefault(c, []).extend({"sem": v["transcription"].strip()} for v in vs if v["transcription"].strip())
    est = _ler()
    itens = sorted([r for r in est["roteiros"] if r.get("stage") == "done"], key=lambda r: (r["tema_id"], r["amostra"]))
    rnd = random.Random(SEMENTE_JUIZ)
    sorteio = {f"{r['tema_id']}|{r['amostra']}": rnd.choice(SETE) for r in itens}  # sorteio fixo, independente do que já foi julgado
    est["juiz_sorteio"] = sorteio
    julg = est.get("juiz", {})
    tarefas = [(f"{r['tema_id']}|{r['amostra']}", sorteio[f"{r['tema_id']}|{r['amostra']}"], r) for r in itens
               if f"{r['tema_id']}|{r['amostra']}" not in julg]
    print(f"{len(tarefas)} chamadas ao Sonnet", flush=True)
    limite = threading.Event()

    def f(t):
        k, c, r = t
        if limite.is_set():
            return
        usr = m98._prompt("Criador X", refs[c][:12], "sem", r["roteiro"])
        for tent in range(3):
            try:
                d = m98.sonnet(arq_sis, usr)
                with _trava:
                    julg[k] = {**d, "criador_referencia": c} if isinstance(d, dict) else {"resp": d, "criador_referencia": c}
                return
            except Exception as e:
                if "limit" in str(e).lower():
                    limite.set()
                    print("LIMITE da conta:", str(e)[:160], flush=True)
                    return
                time.sleep(5 * (tent + 1))
        print("falhou", k, flush=True)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(f, tarefas))
    est["juiz"] = julg
    notas = [float(v["nota_geral"]) for v in julg.values() if isinstance(v.get("nota_geral"), (int, float))]
    if notas:
        rnd2 = random.Random(1790)
        boot = sorted(st.mean(rnd2.choice(notas) for _ in notas) for _ in range(10000))
        est["juiz_resumo"] = {"n": len(notas), "media": round(st.mean(notas), 2), "mediana": st.median(notas),
                              "faixa95_media": [round(boot[250], 2), round(boot[9749], 2)],
                              "distribuicao": {str(k): notas.count(k) for k in sorted(set(notas))},
                              "generico_rodada": GENERICO_JUIZ, "ancora_errada": ANCORA_ERRADA_JUIZ,
                              "referencia": "pedido do juiz da rodada (101.juiz): Criador X, 12 vídeos reservados, Sonnet por claude -p"}
        print(json.dumps(est["juiz_resumo"], ensure_ascii=False, indent=1))
    _gravar(est)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teste", action="store_true")
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--teto", type=float, default=1.00)
    ap.add_argument("--avaliar", action="store_true")
    ap.add_argument("--juiz", action="store_true")
    a = ap.parse_args()
    m101 = _mod("m101", "101_rodada_final.py")
    if a.teste or a.gerar:
        gerar(m101, a.teste, a.teto)
    if a.avaliar:
        avaliar(m101)
    if a.juiz:
        juiz(m101)
    return 0


if __name__ == "__main__":
    sys.exit(main())
