"""193 — Anomalia A6, H7: pedir ao gerador o comprimento médio de frase do criador. A1 (few-shot) com uma linha a mais no pedido:
"Escreva frases com cerca de N palavras em média, como o criador." (N = palavras por frase médias dos 12 vídeos lidos do criador,
mesma conta do tracos() do 182). Nada do código existente muda: a linha entra por um envoltório de guia_com_forma neste script.

Uso (WSL, venv do projeto):
  python experimentos/193_a1_comprimento_frase.py --gerar [--criadores Nerdologia,AtilaIamarino|todos] [--amostras 1,2,3] [--limite 1]
  python experimentos/193_a1_comprimento_frase.py --avaliar      (sem API)
Gerador deepseek/deepseek-v4.1-flash, temperatura 0,7, prompt p12, provedor deepinfra/fp8, os 6 temas da rodada final.
Saídas: dados/193_roteiros_pt.json, dados/193_gasto.json, dados/193_a1_comprimento_frase_pt.json e _saida.txt.
"""
from __future__ import annotations
import argparse, importlib.util, json, os, pathlib, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

AQUI = pathlib.Path(__file__).resolve().parent
DADOS = AQUI / "dados"
ROT = DADOS / "193_roteiros_pt.json"
GASTO = DADOS / "193_gasto.json"
TETO = 0.45  # US$ (limite autorizado: 0,50)
LINHA = "Escreva frases com cerca de {n} palavras em média, como o criador."
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
_trava = threading.Lock()


def _mod(nome, arq):
    s = importlib.util.spec_from_file_location(nome, AQUI / arq)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, d):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else d


def medias_lidos():
    b = _mod("b182", "182_base_anomalias.py")
    import numpy as np
    return {c: float(np.mean([b.tracos(d)["pal_por_frase"] for d in b.VIS if d["criador"] == c])) for c in b.SETE}, b


def gerar(criadores, amostras, limite):
    os.environ.update({"GERADOR": "deepseek/deepseek-v4.1-flash", "PROMPT_VERSAO": "p12", "GEN_TEMPERATURE": "0.7",
                       "OPENROUTER_PROVEDOR": "deepinfra/fp8", "OUTPUT_LANGUAGE": "pt"})
    sys.path.insert(0, str(AQUI.parent))
    m101 = _mod("m101", "101_rodada_final.py")
    m101._exigir_configuracao()
    m106 = _mod("m106", "106_so_estrutura.py")
    from core import config
    from agents import a1_fewshot
    from core.session import Session
    mlid, b = medias_lidos()
    N = {c: int(round(v)) for c, v in mlid.items()}
    print("N por criador (palavras por frase, 12 lidos):", {c: (round(mlid[c], 2), N[c]) for c in N}, flush=True)
    orig = a1_fewshot.guia_com_forma

    def guia(criador, arq):  # o guia original + a linha nova
        g = orig(criador, arq)
        return (g + "\n" if g else "") + LINHA.format(n=N[criador])
    a1_fewshot.guia_com_forma = guia

    est = _ler(ROT, {"roteiros": []})
    feitos = {(r["criador"], r["tema_id"], int(r["amostra"])) for r in est["roteiros"] if r.get("stage") == "done"}
    tarefas = [(c, k, a) for a in amostras for k in m101.TEMAS for c in criadores if (c, k, a) not in feitos]
    if limite:
        tarefas = tarefas[:limite]
    parar = threading.Event()
    print(f"{len(tarefas)} roteiros | gasto anterior {_ler(GASTO, {}).get('usd', 0)}", flush=True)

    def um(t):
        c, k, a = t
        if parar.is_set():
            return
        tema = m101.TEMAS[k][0]
        t0 = time.time()
        try:
            s = Session(architecture="A1", language="pt", topic=tema)
            exs, nota = m106.exemplos_a1(c, "")
            texto = a1_fewshot.generate_script(s, tema, c, n_shots=None, examples=exs, examples_note=nota, research="")
        except Exception as e:
            print(f"  FALHOU {c} {k}: {type(e).__name__}: {e}"[:600], flush=True)
            return
        m = s.metrics
        reg = {"arq": "A1", "criador": c, "tema_id": k, "tema": tema, "condicao": "193_frase", "amostra": a,
               "prompt": config.PROMPT_VERSAO, "temperatura": config.GEN_TEMPERATURE, "n_pedido": N[c],
               "pal_frase_lidos": round(mlid[c], 3), "roteiro": texto, "segundos": round(time.time() - t0, 1),
               "chamadas": m.n_llm_calls, "tokens_prompt": m.prompt_tokens, "tokens_saida": m.completion_tokens,
               "custo_usd": m.cost_usd, "provedores": m.provedores, "modelos_servidos": m.modelos_servidos, "stage": s.stage}
        with _trava:
            est["roteiros"] = [r for r in est["roteiros"] if (r["criador"], r["tema_id"], int(r["amostra"])) != (c, k, a)] + [reg]
            ROT.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
            g = _ler(GASTO, {"usd": 0.0})
            g["usd"] = round(g["usd"] + (m.cost_usd or 0), 6)
            GASTO.write_text(json.dumps(g, indent=1), encoding="utf-8")
            if g["usd"] >= TETO:
                parar.set()
                print("  TETO ATINGIDO", flush=True)
        print(f"  ok {c} {k} a{a}: US$ {m.cost_usd:.5f} prov={m.provedores} servido={m.modelos_servidos} stage={s.stage}", flush=True)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(um, tarefas))
    print("gasto acumulado:", _ler(GASTO, {}), flush=True)


def avaliar():
    import numpy as np
    sys.path.insert(0, str(AQUI.parent))
    b = _mod("b182", "182_base_anomalias.py")
    SETE_, C, FAMS, IDX, VIS = b.SETE, b.CURTO, b.FAMS, b.IDX, b.VIS
    LOG = []

    def p(*a):
        t = " ".join(str(x) for x in a)
        print(t, flush=True)
        LOG.append(t)
    novos = []
    for r in _ler(ROT, {"roteiros": []})["roteiros"]:
        if r.get("stage") == "done" and r["roteiro"].strip():
            d = b.prep({"criador": r["criador"], "texto": r["roteiro"], "tema": r["tema_id"], "amostra": int(r["amostra"])})
            d["cond"] = "A1-F"
            novos.append(d)
    ext = []
    for d in b._rot(None, [("padrao_deepinfra", None)]):
        d["cond"] += "-D"
        ext.append(d)
    ALL = novos + ext
    crit = sorted({d["criador"] for d in novos}, key=SETE_.index)
    am_novas = sorted({d["amostra"] for d in novos})
    p("criadores gerados:", [C[c] for c in crit], "| amostras:", am_novas, "| roteiros A1-F:", len(novos))
    DF = b.famD(ALL)
    FAM_DEF, _ = b.m93.familias(b.ex)
    RSP = "ritmo sem pontuação"
    aj5, y5 = b.m93.ajustar(FAM_DEF, [RSP], b.NV)
    t5, z5, ztr5 = aj5[RSP]
    D5v = b.m93.distancias("euclidiana", ztr5, y5, z5(np.vstack([t5(d) for d in VIS])))
    esc5 = float(np.median([D5v[i, IDX[d["criador"]]] for i, d in enumerate(VIS)]))
    DF[RSP] = b.m93.distancias("euclidiana", ztr5, y5, z5(np.vstack([t5(d) for d in ALL]))) / esc5
    TOT = sum(DF[f] for f in FAMS)
    TOT5 = sum(DF[f] for f in FAMS if f != "ritmo") + DF[RSP]
    ped = np.array([IDX[d["criador"]] for d in ALL])
    ac4 = (TOT.argmin(1) == ped).astype(float)
    ac5 = (TOT5.argmin(1) == ped).astype(float)
    cond = np.array([d["cond"] for d in ALL])
    cri = np.array([d["criador"] for d in ALL])
    amo = np.array([d["amostra"] for d in ALL])
    ppf = np.array([b.tracos(d)["pal_por_frase"] for d in ALL])
    conds = sorted(set(cond))
    p("condições presentes:", {c: int((cond == c).sum()) for c in conds})
    mlid, _ = medias_lidos()
    OUT = {}
    amset = np.isin(amo, am_novas)
    K = ("A1-F", "A1-D", "A3-D")

    def sel(cn, c, matched):
        m = cond == cn
        if cn != "A1-F" and matched:
            m &= amset
        if c:
            m &= cri == c
        return m

    def mm(v, cn, c, matched):
        m = sel(cn, c, matched)
        return float(v[m].mean()) if m.any() else float("nan")
    for tag, matched in (("amostras pareadas (as mesmas amostras do A1-F)", True), ("todas as amostras existentes", False)):
        p(f"\n=== {tag}")
        p(f"{'criador':9s} {'lidos':>6s} | palavras/frase obtidas: A1-F  A1-D  A3-D | acerto 4 fam %: A1-F A1-D A3-D | com ritmo s/ pontuação: A1-F A1-D A3-D | n")
        OUT[tag] = {}
        for c in crit + [None]:
            nome = C[c] if c else "TODOS"
            lid = mlid[c] if c else float(np.mean([mlid[x] for x in crit]))
            r = {"criador_lidos": round(lid, 2),
                 "pal_frase": [round(mm(ppf, k, c, matched), 2) for k in K],
                 "acerto4": [round(100 * mm(ac4, k, c, matched), 1) for k in K],
                 "acerto_rsp": [round(100 * mm(ac5, k, c, matched), 1) for k in K],
                 "n": [int(sel(k, c, matched).sum()) for k in K]}
            OUT[tag][nome] = r
            p(f"{nome:9s} {lid:6.2f} | " + " ".join(f"{x:6.2f}" for x in r["pal_frase"]) + "  | " + " ".join(f"{x:5.1f}" for x in r["acerto4"])
              + "  | " + " ".join(f"{x:5.1f}" for x in r["acerto_rsp"]) + f"  | {r['n']}")
    nov = _ler(ROT, {"roteiros": []})["roteiros"]
    OUT["custo_usd"] = round(sum(r.get("custo_usd") or 0 for r in nov), 5)
    prov = {}
    for r in nov:
        for k, v in (r.get("provedores") or {}).items():
            prov[k] = prov.get(k, 0) + v
    OUT["provedores"] = prov
    OUT["n_roteiros"] = len(nov)
    OUT["palavras_medias_por_roteiro"] = {k: round(float(np.mean([len(d["ws"]) for d in ALL if d["cond"] == k])), 1) for k in conds}
    p("\ncusto dos roteiros A1-F:", OUT["custo_usd"], "| provedores:", prov, "| palavras por roteiro:", OUT["palavras_medias_por_roteiro"])
    b.salvar("193_a1_comprimento_frase", OUT, LOG)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--avaliar", action="store_true")
    ap.add_argument("--criadores", default="Nerdologia,AtilaIamarino")
    ap.add_argument("--amostras", default="1")
    ap.add_argument("--limite", type=int, default=0)
    a = ap.parse_args()
    if a.gerar:
        cr = SETE if a.criadores == "todos" else [x.strip() for x in a.criadores.split(",")]
        gerar(cr, [int(x) for x in a.amostras.split(",")], a.limite)
    if a.avaliar:
        avaliar()
