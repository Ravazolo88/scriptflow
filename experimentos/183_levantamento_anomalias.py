"""183 — Levantamento das anomalias (etapa 1). Só cálculo local.

Matrizes de confusão dos roteiros por condição, acerto por família por criador e condição, margem do criador pedido,
acerto por tema e por amostra, A1 sem lista contra A1 por criador × tema, genérico por criador.
Saídas: dados/183_levantamento_pt.json e dados/183_levantamento_saida.txt.
Uso: PYTHONIOENCODING=utf-8 python experimentos/183_levantamento_anomalias.py
"""
from __future__ import annotations
import collections, importlib.util, pathlib
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("b182", AQUI / "182_base_anomalias.py")
b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
SETE, C, FAMS, ABR = b.SETE, b.CURTO, b.FAMS, b.ABR
LOG, OUT = [], {}


def p(*a):
    t = " ".join(str(x) for x in a); print(t, flush=True); LOG.append(t)


# validação: reprodução
DV = b.famD(b.VIS)
at = b.atrib(b.soma(DV))
p("reprodução 84 lidos:", b.pct(sum(a == d["criador"] for a, d in zip(at, b.VIS)), 84))

R = b.rodada()
DR = b.famD(R)
TOT = b.soma(DR)
AT = b.atrib(TOT)
for d, a in zip(R, AT):
    d["at"] = a
conds = ["A1", "A2", "A3", "genérico", "A1 sem lista"]
p("roteiros:", dict(collections.Counter(d["cond"] for d in R)))

# 1. matrizes de confusão
OUT["confusao"] = {}
for cnd in conds:
    p(f"\n=== Matriz {cnd} (linha = pedido; % dos 60)")
    p("pedido".ljust(8), " ".join(C[c][:6].rjust(7) for c in SETE))
    M = {}
    for c in SETE:
        idx = [i for i, d in enumerate(R) if d["cond"] == cnd and d["criador"] == c]
        cnt = collections.Counter(AT[i] for i in idx)
        M[c] = {k: b.pct(cnt[k], len(idx)) for k in SETE}
        p(C[c].ljust(8), " ".join(f"{M[c][k]:7.1f}" for k in SETE))
    # recebidos de outros
    rec = {k: b.pct(sum(1 for i, d in enumerate(R) if d["cond"] == cnd and d["criador"] != k and AT[i] == k),
                    sum(1 for d in R if d["cond"] == cnd and d["criador"] != k)) for k in SETE}
    p("recebe (% dos pedidos de outros):", {C[k]: v for k, v in rec.items()})
    OUT["confusao"][cnd] = {"matriz": M, "recebe_de_outros": rec}

# 2. acerto por família sozinha e soma sem cada família, por criador
OUT["familias"] = {}
for cnd in conds:
    idx = [i for i, d in enumerate(R) if d["cond"] == cnd]
    res = {}
    for tag, tot in [("soma", TOT)] + [("só " + ABR[f], DR[f]) for f in FAMS] + [("sem " + ABR[f], b.soma(DR, sem=f)) for f in FAMS]:
        a = b.atrib(tot[idx])
        res[tag] = {C[c]: b.pct(sum(1 for j, i in enumerate(idx) if R[i]["criador"] == c and a[j] == c),
                                sum(1 for i in idx if R[i]["criador"] == c)) for c in SETE}
    OUT["familias"][cnd] = res
    p(f"\n=== Famílias, {cnd} (acerto por criador)")
    for tag, v in res.items():
        p(tag.ljust(12), " ".join(f"{C[c]}:{v[C[c]]:5.1f}" for c in SETE))
# idem nos 84 lidos
res = {}
for tag, tot in [("soma", b.soma(DV))] + [("só " + ABR[f], DV[f]) for f in FAMS] + [("sem " + ABR[f], b.soma(DV, sem=f)) for f in FAMS]:
    a = b.atrib(tot)
    res[tag] = {C[c]: b.pct(sum(1 for j, d in enumerate(b.VIS) if d["criador"] == c and a[j] == c), 12) for c in SETE}
OUT["familias"]["84 lidos"] = res
p("\n=== Famílias, 84 lidos")
for tag, v in res.items():
    p(tag.ljust(12), " ".join(f"{C[c]}:{v[C[c]]:5.1f}" for c in SETE))

# 3. margem: distância ao pedido − ao vencedor (unidades da escala, soma) e por família
OUT["margem"] = {}
p("\n=== Distância ao pedido − à melhor alternativa (soma; >0 = perdeu), média por criador; e distância ao pedido")
for cnd in conds + ["84 lidos"]:
    row = {}
    for c in SETE:
        if cnd == "84 lidos":
            Dd, ii = DV, [i for i, d in enumerate(b.VIS) if d["criador"] == c]
        else:
            Dd, ii = DR, [i for i, d in enumerate(R) if d["cond"] == cnd and d["criador"] == c]
        tot = b.soma(Dd)[ii]
        k = b.IDX[c]
        outros = np.delete(tot, k, axis=1).min(axis=1)
        fam = {ABR[f]: round(float(Dd[f][ii][:, k].mean()), 3) for f in FAMS}
        row[C[c]] = {"margem": round(float((tot[:, k] - outros).mean()), 3), "dist_pedido": round(float(tot[:, k].mean()), 3), **fam}
    OUT["margem"][cnd] = row
    p(cnd.ljust(12), " ".join(f"{C[c]}:{row[C[c]]['margem']:+.2f}/{row[C[c]]['dist_pedido']:.2f}" for c in SETE))
p("\n  por família (distância média ao criador pedido, unidades da escala)")
for cnd in ["84 lidos", "A1", "A2", "A3", "genérico"]:
    for f in FAMS:
        p(f"  {cnd:9s} {ABR[f]:8s}", " ".join(f"{C[c]}:{OUT['margem'][cnd][C[c]][ABR[f]]:.2f}" for c in SETE))

# 4. por tema e por amostra
OUT["tema"] = {}
temas = sorted({d["tema"] for d in R})
p("\n=== Acerto por tema (média dos criadores, %)")
for cnd in conds:
    v = {}
    for t in temas:
        ii = [i for i, d in enumerate(R) if d["cond"] == cnd and d["tema"] == t]
        v[t] = b.pct(sum(AT[i] == R[i]["criador"] for i in ii), len(ii))
    OUT["tema"][cnd] = v
    p(cnd.ljust(12), v)
p("\n=== Tema × criador (A1, A2, A3 somadas; %)")
OUT["tema_criador"] = {}
for t in temas:
    v = {}
    for c in SETE:
        ii = [i for i, d in enumerate(R) if d["cond"] in ("A1", "A2", "A3") and d["tema"] == t and d["criador"] == c]
        v[C[c]] = b.pct(sum(AT[i] == c for i in ii), len(ii))
    OUT["tema_criador"][t] = v
    p(t.ljust(10), v)
p("\n=== Para onde vão, por tema (A1+A2+A3, todos os pedidos; % de atribuições)")
OUT["tema_destino"] = {}
for t in temas:
    ii = [i for i, d in enumerate(R) if d["cond"] in ("A1", "A2", "A3") and d["tema"] == t]
    cnt = collections.Counter(AT[i] for i in ii)
    OUT["tema_destino"][t] = {C[k]: b.pct(cnt[k], len(ii)) for k in SETE}
    p(t.ljust(10), OUT["tema_destino"][t])

# amostras discrepantes: criador × amostra
p("\n=== Criador × amostra (acerto em 6 temas): mín–máx por condição")
OUT["amostra_criador"] = {}
for cnd in conds:
    v = {}
    for c in SETE:
        xs = []
        for a in range(1, 11):
            ii = [i for i, d in enumerate(R) if d["cond"] == cnd and d["criador"] == c and d["amostra"] == a]
            if ii:
                xs.append(b.pct(sum(AT[i] == c for i in ii), len(ii)))
        v[C[c]] = xs
    OUT["amostra_criador"][cnd] = v
    p(cnd.ljust(12), " ".join(f"{k}:{min(x):.0f}-{max(x):.0f}" for k, x in v.items()))

# 5. A1 sem lista − A1 por criador × tema
p("\n=== A1 sem lista − A1, por criador × tema (pontos)")
OUT["sem_lista_menos_a1"] = {}
for c in SETE:
    v = {}
    for t in temas:
        def ac(cnd):
            ii = [i for i, d in enumerate(R) if d["cond"] == cnd and d["criador"] == c and d["tema"] == t]
            return 100 * sum(AT[i] == c for i in ii) / len(ii)
        v[t] = round(ac("A1 sem lista") - ac("A1"), 1)
    OUT["sem_lista_menos_a1"][C[c]] = v
    p(C[c].ljust(8), v)

# 6. genérico: acerto por criador e intervalo binomial exato contra acaso 1/7
from math import comb
def p_sup(k, n, q=1 / 7):
    return sum(comb(n, j) * q ** j * (1 - q) ** (n - j) for j in range(k, n + 1))
p("\n=== Genérico: acerto por criador e P(X ≥ k | acaso 1/7), n = 60")
OUT["generico"] = {}
for c in SETE:
    ii = [i for i, d in enumerate(R) if d["cond"] == "genérico" and d["criador"] == c]
    k = sum(AT[i] == c for i in ii)
    OUT["generico"][C[c]] = {"acertos": k, "n": len(ii), "p_acima_acaso": p_sup(k, len(ii))}
    p(C[c], k, len(ii), f"{p_sup(k, len(ii)):.4f}")

b.salvar("183_levantamento", OUT, LOG)
