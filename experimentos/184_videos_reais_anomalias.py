"""184 — Anomalias nos vídeos reais (Drauzio 5/12 × 13/15; Você Sabia? 10/12 × 8/15; Ciência e Manual nos novos).
Só cálculo local. Testes:
  1. Troca de papéis: perfil montado nos 84 lidos e teste nos 104 reservados (e deixa-um-de-fora dentro de cada conjunto).
     Se o criador acerta bem dentro do próprio conjunto e mal no outro, nos dois sentidos, a diferença é entre conjuntos
     (época/assunto/forma), não direção do teste.
  2. Traços dos lidos × reservados × novos por criador (tamanho de efeito d de Cohen apenas descritivo).
  3. Época: distância ao próprio perfil × distância em dias da mediana de datas do conjunto do perfil.
  4. Novos: acerto por criador com perfil = reservados (procedimento do 162) e = reservados + lidos.
  5. Homogeneidade e distinção de cada criador.
Saídas: dados/184_videos_reais_pt.json e _saida.txt.
"""
from __future__ import annotations
import collections, datetime as dt, importlib.util, json, pathlib
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("b182", AQUI / "182_base_anomalias.py")
b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
SETE, C, FAMS, ABR, m93, ex = b.SETE, b.CURTO, b.FAMS, b.ABR, b.m93, b.ex
FAM, _ = m93.familias(ex)
LOG, OUT = [], {}


def p(*a):
    t = " ".join(str(x) for x in a); print(t, flush=True); LOG.append(t)


def acerto_por_criador(docs, at):
    return {C[c]: f"{sum(1 for d, a in zip(docs, at) if d['criador'] == c and a == c)}/{sum(1 for d in docs if d['criador'] == c)}" for c in SETE}


def perfil(pool):
    return m93.ajustar(FAM, FAMS, pool)


def dist(docs, pool):
    aj_, y_ = perfil(pool)
    return b.famD(docs, aj_, y_)


def loo(pool):
    out = {f: np.zeros((len(pool), 7)) for f in FAMS}
    for i, d in enumerate(pool):
        Dd = dist([d], pool[:i] + pool[i + 1:])
        for f in FAMS:
            out[f][i] = Dd[f][0]
    return out


VIS, NV, N1 = b.VIS, b.NV, b.N1
# ---------- 1. troca de papéis
p("=== 1. Troca de papéis (escala global fixa da régua)")
D_vis_nv = b.famD(VIS)                    # oficial: perfil nos reservados, teste nos lidos
D_nv_loo = loo(NV)                        # oficial: reservados deixando um de fora
D_nv_vis = dist(NV, VIS)                  # troca: perfil nos lidos, teste nos reservados
D_vis_loo = loo(VIS)                      # lidos deixando um de fora, perfil nos lidos
casos = {"lidos, perfil reservados (oficial)": (VIS, D_vis_nv), "reservados LOO (oficial)": (NV, D_nv_loo),
         "reservados, perfil lidos (troca)": (NV, D_nv_vis), "lidos LOO (perfil lidos)": (VIS, D_vis_loo)}
OUT["troca"] = {}
for k, (docs, Dd) in casos.items():
    at = b.atrib(b.soma(Dd))
    tot = sum(a == d["criador"] for d, a in zip(docs, at))
    OUT["troca"][k] = {"total": f"{tot}/{len(docs)}", **acerto_por_criador(docs, at)}
    dest = collections.Counter(a for d, a in zip(docs, at) if d["criador"] == "DrauzioVarella")
    p(f"  {k:38s} {tot}/{len(docs)} ", OUT["troca"][k], "| destino dos do Drauzio:", {C[x]: n for x, n in dest.items()})
    dest = collections.Counter(a for d, a in zip(docs, at) if d["criador"] == "VoceSabia")
    p(f"  {'':38s} destino dos do Você Sabia?:", {C[x]: n for x, n in dest.items()})

# por família, Drauzio e VSabia nos 4 casos
p("\n  Acerto por família sozinha (Drauzio | VSabia)")
OUT["troca_familias"] = {}
for k, (docs, Dd) in casos.items():
    r = {}
    for f in FAMS:
        at = b.atrib(Dd[f])
        r[ABR[f]] = {c: acerto_por_criador(docs, at)[c] for c in ("Drauzio", "VSabia", "CTD", "Manual")}
    OUT["troca_familias"][k] = r
    p(f"  {k:38s}", {f: (v["Drauzio"], v["VSabia"]) for f, v in r.items()})

# ---------- 2. traços por conjunto
p("\n=== 2. Traços médios por criador e conjunto (lidos | reservados | novos); d = (reservados − lidos)/desvio combinado")
TR = ["palavras", "pal_por_frase", "frases_100", "virgulas_100", "marcas_fala_100", "enderecamento", "automencao", "interrog_100", "tam_palavra"]
OUT["tracos"] = {}
for c in SETE:
    g = {"lidos": [b.tracos(d) for d in VIS if d["criador"] == c], "reservados": [b.tracos(d) for d in NV if d["criador"] == c],
         "novos": [b.tracos(d) for d in N1 if d["criador"] == c]}
    row = {}
    for t in TR:
        a = np.array([x[t] for x in g["lidos"]]); r = np.array([x[t] for x in g["reservados"]])
        sd = np.sqrt((a.var(ddof=1) + r.var(ddof=1)) / 2) or 1
        nvv = np.array([x[t] for x in g["novos"]]) if g["novos"] else None
        row[t] = {"lidos": round(float(a.mean()), 2), "reservados": round(float(r.mean()), 2),
                  "novos": round(float(nvv.mean()), 2) if nvv is not None else None, "d": round(float((r.mean() - a.mean()) / sd), 2)}
    OUT["tracos"][C[c]] = row
    p(f"  {C[c]:8s}", " | ".join(f"{t}: {v['lidos']}/{v['reservados']}/{v['novos']} (d {v['d']:+.2f})" for t, v in row.items()))

# subpartes dos reservados (holdout, reserva2, reserva3) para Drauzio e VSabia
p("\n  Reservados por subparte (acerto LOO oficial)")
at_nv = b.atrib(b.soma(D_nv_loo))
OUT["subparte"] = {}
for c in SETE:
    r = {}
    for part in ("holdout", "reserva2", "reserva3"):
        ii = [i for i, d in enumerate(NV) if d["criador"] == c and d["part"] == part]
        r[part] = f"{sum(at_nv[i] == c for i in ii)}/{len(ii)}"
    OUT["subparte"][C[c]] = r
    p(f"  {C[c]:8s}", r)

# ---------- 3. época
datas = json.loads((b.DADOS / "180_datas_publicacao_pt.json").read_text(encoding="utf-8"))["videos"]
def dia(v):
    x = datas.get(v["video"].rsplit(".", 1)[0] if v["video"].endswith((".m4a", ".mp3", ".webm", ".mp4")) else v["video"], {}).get("data")
    return dt.date(int(x[:4]), int(x[4:6]), int(x[6:])) if x else None
p("\n=== 3. Época: distância ao próprio perfil (soma, perfil = reservados; LOO nos reservados) × dias até a mediana dos reservados")
tot_vis, tot_nv, tot_n1 = b.soma(D_vis_nv), b.soma(D_nv_loo), b.soma(b.famD(N1))
OUT["epoca"] = {}
def spearman(a, b_):
    ra = np.argsort(np.argsort(a)).astype(float); rb = np.argsort(np.argsort(b_)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])
pares_all = []
for c in SETE:
    ref = sorted(dia(d) for d in NV if d["criador"] == c and dia(d))
    med = ref[len(ref) // 2]
    xs, ys, ok = [], [], []
    for docs, tot, at in ((VIS, tot_vis, b.atrib(tot_vis)), (NV, tot_nv, at_nv), (N1, tot_n1, b.atrib(tot_n1))):
        for i, d in enumerate(docs):
            if d["criador"] == c and dia(d):
                xs.append(abs((dia(d) - med).days)); ys.append(float(tot[i, b.IDX[c]])); ok.append(at[i] == c)
    rho = spearman(xs, ys) if len(set(xs)) > 2 else float("nan")
    xs, ok = np.array(xs), np.array(ok)
    perto = ok[xs <= np.median(xs)].mean(); longe = ok[xs > np.median(xs)].mean()
    OUT["epoca"][C[c]] = {"n": len(xs), "spearman_dias_distancia": round(float(rho), 3),
                          "acerto_perto_da_epoca": round(100 * float(perto), 1), "acerto_longe": round(100 * float(longe), 1)}
    pares_all += [(C[c], x, yv) for x, yv in zip(xs, ys)]
    p(f"  {C[c]:8s}", OUT["epoca"][C[c]])
# conjunto: correlação dentro do criador (postos centrados)
p("\n  Drauzio lidos, um a um: data, acertou?, destino, distância Drauzio − Nerdologia (soma)")
for i, d in enumerate(VIS):
    if d["criador"] == "DrauzioVarella":
        a = b.atrib(tot_vis[i:i + 1])[0]
        p(f"   {d['video']} {dia(d)} {a == 'DrauzioVarella'} {C[a]} {tot_vis[i, b.IDX['DrauzioVarella']] - tot_vis[i, b.IDX['Nerdologia']]:+.2f} palavras={len(d['ws'])}")
p("  Drauzio reservados, um a um (LOO)")
for i, d in enumerate(NV):
    if d["criador"] == "DrauzioVarella":
        p(f"   {d['video']} {d['part']} {dia(d)} {at_nv[i] == 'DrauzioVarella'} {C[at_nv[i]]} {tot_nv[i, b.IDX['DrauzioVarella']] - tot_nv[i, b.IDX['Nerdologia']]:+.2f} palavras={len(d['ws'])}")
p("  Você Sabia? reservados, um a um (LOO)")
for i, d in enumerate(NV):
    if d["criador"] == "VoceSabia":
        p(f"   {d['video']} {d['part']} {dia(d)} {at_nv[i] == 'VoceSabia'} {C[at_nv[i]]} palavras={len(d['ws'])}")
p("  Você Sabia? lidos")
at_vis = b.atrib(tot_vis)
for i, d in enumerate(VIS):
    if d["criador"] == "VoceSabia":
        p(f"   {d['video']} {dia(d)} {at_vis[i] == 'VoceSabia'} {C[at_vis[i]]} palavras={len(d['ws'])}")

# ---------- 4. novos
p("\n=== 4. Novos: perfil = reservados (oficial) e perfil = reservados + lidos")
OUT["novos"] = {}
for k, pool in (("perfil reservados", NV), ("perfil reservados + lidos", NV + VIS), ("perfil lidos", VIS)):
    Dd = dist(N1, pool)
    at = b.atrib(b.soma(Dd))
    OUT["novos"][k] = {"total": sum(a == d["criador"] for d, a in zip(N1, at)), **acerto_por_criador(N1, at),
                       "destinos": [f"{C[d['criador']]}→{C[a]}" for d, a in zip(N1, at) if a != d["criador"]]}
    p(f"  {k:28s}", OUT["novos"][k])
    for f in FAMS:
        at_f = b.atrib(Dd[f])
        p(f"     só {ABR[f]:8s}", acerto_por_criador(N1, at_f))

# ---------- 5. homogeneidade e distinção
p("\n=== 5. Homogeneidade (distância LOO ao próprio perfil nos reservados, soma) e distinção (distância entre perfis)")
aj_, y_ = perfil(NV)
OUT["homog"] = {}
cent = {}
for f in FAMS:
    t, z, ztr = aj_[f]
    cent[f] = np.vstack([ztr[y_ == c].mean(axis=0) for c in SETE])
for c in SETE:
    ii = [i for i, d in enumerate(NV) if d["criador"] == c]
    proprio = float(np.mean(tot_nv[ii, b.IDX[c]]))
    k = b.IDX[c]
    sep = {}
    for c2 in SETE:
        if c2 == c:
            continue
        sep[c2] = sum((np.linalg.norm(cent[f][k] - cent[f][b.IDX[c2]]) if b.REG[f] == "euclidiana" else
                       1 - cent[f][k] @ cent[f][b.IDX[c2]] / (np.linalg.norm(cent[f][k]) * np.linalg.norm(cent[f][b.IDX[c2]]))) / b.escala[f]
                      for f in FAMS)
    viz = min(sep, key=sep.get)
    OUT["homog"][C[c]] = {"dispersao_propria": round(proprio, 2), "vizinho": C[viz], "dist_vizinho": round(sep[viz], 2),
                          "razao_distincao": round(sep[viz] / proprio, 2)}
    p(f"  {C[c]:8s}", OUT["homog"][C[c]])

b.salvar("184_videos_reais", OUT, LOG)
