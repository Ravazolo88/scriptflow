"""186 — Testes complementares das anomalias. Só cálculo local.
  a. A3 sem ficha × A3 cortadas no tamanho típico do criador pedido (mediana dos lidos): a queda sem a ficha some?
  b. Juiz: modelo linear nota ~ condição + criador + porcentagem + travessão + negrito; o coeficiente da A3 encolhe?
  c. Drauzio: os acertos dos lidos são os mais antigos? (teste exato de postos) e traços antes × depois de ago/2026.
  d. "Moral da história" e acerto do Manual com e sem a lista (A1 × A1 sem lista).
  e. Você Sabia?: traços da reserva 3 (out/2022) × demais vídeos.
Saídas: dados/186_testes_complementares_pt.json e _saida.txt.
"""
from __future__ import annotations
import collections, datetime as dt, importlib.util, itertools, json, pathlib, re
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("b182", AQUI / "182_base_anomalias.py")
b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
SETE, C, IDX = b.SETE, b.CURTO, b.IDX
LOG, OUT = [], {}


def p(*a):
    t = " ".join(str(x) for x in a); print(t, flush=True); LOG.append(t)


def cortar(d, n):
    ws = d["texto"].split()
    if len(ws) <= n:
        return d
    return {**b.prep({"criador": d["criador"], "texto": " ".join(ws[:n])}), "cond": d["cond"], "amostra": d["amostra"], "tema": d["tema"]}


med = {c: int(np.median([len(d["texto"].split()) for d in b.VIS if d["criador"] == c])) for c in SETE}
# ---------- a
p("=== a. A3-D × A3-SF (amostras 2 a 5), sem corte e cortados na mediana de palavras do criador pedido")
X = [d for d in b.extras() if d["cond"] in ("A3", "A3-SF") and 2 <= d["amostra"] <= 5]
OUT["a"] = {}
for tag, docs in (("sem corte", X), ("cortado na mediana do criador", [cortar(d, med[d["criador"]]) for d in X])):
    at = b.atrib(b.soma(b.famD(docs)))
    r = {}
    for cnd in ("A3", "A3-SF"):
        por = {C[c]: b.pct(sum(1 for d, a in zip(docs, at) if d["cond"] == cnd and d["criador"] == c and a == c),
                           sum(1 for d in docs if d["cond"] == cnd and d["criador"] == c)) for c in SETE}
        r[cnd] = {"media_criadores": round(float(np.mean(list(por.values()))), 1), **por}
    OUT["a"][tag] = r
    p(f"  {tag}:", r)
p("  medianas de palavras dos lidos (corte):", {C[c]: v for c, v in med.items()})

# ---------- b
p("\n=== b. Juiz: mínimos quadrados, nota ~ condição + criador (+ traços de superfície)")
R = [d for d in b.rodada() if d["cond"] in ("A1", "A2", "A3")]
J = {}
for a in range(1, 11):
    for k, v in json.loads((b.DADOS / f"rodada_final_juiz_padrao_a{a}_pt.json").read_text(encoding="utf-8")).items():
        arq, cri, tema = k.split("|"); J[(arq, cri, tema, a)] = v.get("nota_geral") if isinstance(v, dict) else None
R = [d for d in R if J.get((d["cond"], d["criador"], d["tema"], d["amostra"])) is not None]
yv = np.array([J[(d["cond"], d["criador"], d["tema"], d["amostra"])] for d in R], float)
def feats(d):
    t = d["texto"]
    return {"porcentagem": float("%" in t or " por cento" in t.lower()), "travessao": float("—" in t or " – " in t),
            "negrito": float("**" in t), "palavras_100": len(d["ws"]) / 100}
OUT["b"] = {}
for nome, extra in (("só condição + criador", []), ("+ porcentagem, travessão, negrito", ["porcentagem", "travessao", "negrito"]),
                    ("+ porcentagem, travessão, negrito, tamanho", ["porcentagem", "travessao", "negrito", "palavras_100"])):
    cols = ["const", "A2", "A3"] + [f"cri_{C[c]}" for c in SETE[1:]] + extra
    Xm = np.array([[1, d["cond"] == "A2", d["cond"] == "A3"] + [d["criador"] == c for c in SETE[1:]] + [feats(d)[e] for e in extra] for d in R], float)
    beta, *_ = np.linalg.lstsq(Xm, yv, rcond=None)
    res = yv - Xm @ beta
    sig2 = res @ res / (len(yv) - len(cols))
    se = np.sqrt(np.diag(sig2 * np.linalg.inv(Xm.T @ Xm)))
    OUT["b"][nome] = {c: [round(float(bb), 3), round(float(ss), 3)] for c, bb, ss in zip(cols, beta, se) if not c.startswith("cri_")}
    p(f"  {nome}: (coef, erro-padrão)", OUT["b"][nome])

# ---------- c
p("\n=== c. Drauzio: data e acerto dos lidos; traços antes × a partir de 15/08/2026 (todos os 32 vídeos)")
datas = json.loads((b.DADOS / "180_datas_publicacao_pt.json").read_text(encoding="utf-8"))["videos"]
def dia(d):
    x = datas[d["video"].rsplit(".", 1)[0]]["data"]; return dt.date(int(x[:4]), int(x[4:6]), int(x[6:]))
tot = b.soma(b.famD(b.VIS)); at = b.atrib(tot)
dz = sorted([(dia(d), a == "DrauzioVarella") for d, a in zip(b.VIS, at) if d["criador"] == "DrauzioVarella"])
postos = [i + 1 for i, (_, ok) in enumerate(dz) if ok]
S = sum(postos); n, k = len(dz), len(postos)
cnt = sum(1 for comb in itertools.combinations(range(1, n + 1), k) if sum(comb) <= S)
tot_comb = sum(1 for _ in itertools.combinations(range(1, n + 1), k))
OUT["c_postos"] = {"postos_dos_acertos_por_data": postos, "soma": S, "p_unilateral": round(cnt / tot_comb, 4)}
p("  acertos (ordem de data, 1 = mais antigo):", postos, f"p exato unilateral = {cnt}/{tot_comb} = {cnt / tot_comb:.4f}")
corte = dt.date(2026, 8, 15)
todos = [d for d in b.VIS + b.NV + b.N1 if d["criador"] == "DrauzioVarella"]
TRK = ["palavras", "pal_por_frase", "frases_100", "virgulas_100", "marcas_fala_100", "enderecamento", "automencao", "tam_palavra"]
antes = [b.tracos(d) for d in todos if dia(d) < corte]; depois = [b.tracos(d) for d in todos if dia(d) >= corte]
OUT["c_tracos"] = {k: {"antes": round(float(np.mean([x[k] for x in antes])), 2), "depois": round(float(np.mean([x[k] for x in depois])), 2)} for k in TRK}
OUT["c_tracos"]["n"] = [len(antes), len(depois)]
nerd = [b.tracos(d) for d in b.VIS + b.NV if d["criador"] == "Nerdologia"]
OUT["c_tracos"]["Nerdologia (referência)"] = {k: round(float(np.mean([x[k] for x in nerd])), 2) for k in TRK}
p("  ", OUT["c_tracos"])
# distância de cada Drauzio ao perfil Drauzio e ao Nerd, antes/depois
Dd = b.soma(b.famD(todos))
for tag, f in (("antes", lambda d: dia(d) < corte), ("depois", lambda d: dia(d) >= corte)):
    ii = [i for i, d in enumerate(todos) if f(d)]
    p(f"  {tag}: n={len(ii)} dist Drauzio {Dd[ii, IDX['DrauzioVarella']].mean():.2f} | dist Nerd {Dd[ii, IDX['Nerdologia']].mean():.2f} (perfil = reservados, sem LOO)")

# ---------- d
p("\n=== d. Manual do Mundo: 'moral da história' e acerto, A1 × A1 sem lista × A3")
Rall = b.rodada()
at_all = b.atrib(b.soma(b.famD(Rall)))
OUT["d"] = {}
for cnd in ("A1", "A1 sem lista", "A2", "A3", "genérico"):
    docs = [(d, a) for d, a in zip(Rall, at_all) if d["cond"] == cnd and d["criador"] == "ManualDoMundo"]
    com = [a == "ManualDoMundo" for d, a in docs if "moral da historia" in b.ex.norm(d["texto"])]
    sem = [a == "ManualDoMundo" for d, a in docs if "moral da historia" not in b.ex.norm(d["texto"])]
    OUT["d"][cnd] = {"pct_com_moral": b.pct(len(com), len(docs)), "acerto_com": b.pct(sum(com), len(com)), "acerto_sem": b.pct(sum(sem), len(sem))}
    p(f"  {cnd:13s}", OUT["d"][cnd])
lidos_m = [d for d in b.VIS if d["criador"] == "ManualDoMundo" and "moral da historia" in b.ex.norm(d["texto"])]
p("  lidos do Manual com 'moral da história':", len(lidos_m), "de 12;", "reservados:", sum("moral da historia" in b.ex.norm(d["texto"]) for d in b.NV if d["criador"] == "ManualDoMundo"))

# ---------- e
p("\n=== e. Você Sabia?: reserva 3 (out/2022) × holdout+reserva 2 × lidos")
vs = {"lidos": [d for d in b.VIS if d["criador"] == "VoceSabia"],
      "holdout+reserva2": [d for d in b.NV if d["criador"] == "VoceSabia" and d["part"] != "reserva3"],
      "reserva3": [d for d in b.NV if d["criador"] == "VoceSabia" and d["part"] == "reserva3"],
      "Ciência Todo Dia (todos)": [d for d in b.VIS + b.NV if d["criador"] == "CienciaTodoDia"]}
OUT["e"] = {g: {k: round(float(np.mean([b.tracos(d)[k] for d in v])), 2) for k in TRK} for g, v in vs.items()}
for g, v in OUT["e"].items():
    p(f"  {g:26s}", v)

b.salvar("186_testes_complementares", OUT, LOG)
