"""174 (23/11): insumos numéricos do capítulo de Resultados, parte 2, SEM API (só leitura de registros e cálculo local).

(1) Validação da régua: intervalos de Wilson (95%) e exato de Clopper-Pearson para os acertos dos 84 lidos, dos 104
    reservados (um de fora), dos 30 vídeos novos e das combinações da base de 188; acerto por criador e pares mais
    confundidos, lidos das matrizes de dados/166_confusao_nicho.txt.
(2) Tema de vídeos reais (167): diferença roteiro − original por criador (6 criadores), com troca de sinais (2^6 = 64).
(3) Juiz: nota média por condição e por criador a partir de dados/rodada_final_resultado_pt.json (campo "sonnet"), com as
    diferenças por criador, faixa bootstrap (10.000, criadores, semente 20261116) e troca de sinais (128 arranjos);
    oscilação entre as 10 amostras; sessão intercalada (161, blocos 1 a 4).
Saída: dados/174_resultados_insumos_validacao_juiz_pt.json
"""
from __future__ import annotations

import itertools
import json
import math
import pathlib
import re
from collections import Counter

import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)


def _cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def _bis(f, lo=0.0, hi=1.0):
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid):
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def exato(k, n, a=0.05):
    # Clopper-Pearson por bisseção: limite inferior = p tal que P(X >= k) = a/2; superior = p tal que P(X <= k) = a/2
    lo = 0.0 if k == 0 else _bis(lambda p: 1 - _cdf(k - 1, n, p) >= a / 2)
    hi = 1.0 if k == n else _bis(lambda p: _cdf(k, n, p) <= a / 2)
    return 100 * lo, 100 * hi


def ic(k, n):
    w, e = wilson(k, n), exato(k, n)
    return {"k": k, "n": n, "pct": round(100 * k / n, 1), "wilson95": [round(w[0], 1), round(w[1], 1)],
            "exato95": [round(e[0], 1), round(e[1], 1)]}


def faixa(vals, seed=20261116, B=10000):
    a = np.array(vals, float)
    rng = np.random.default_rng(seed)
    ms = a[rng.integers(0, len(a), (B, len(a)))].mean(1)
    return float(a.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))


def troca(dd):
    dd = np.array(dd, float)
    obs = abs(dd.mean())
    c = sum(abs((np.array(s) * dd).mean()) >= obs - 1e-9 for s in itertools.product([1, -1], repeat=len(dd)))
    return c / 2 ** len(dd), int(c), 2 ** len(dd)


def dif(A, Bc, chaves):
    dd = [A[c] - Bc[c] for c in chaves]
    m, lo, hi = faixa(dd)
    p, c, t = troca(dd)
    return {"media": round(m, 3), "lo": round(lo, 3), "hi": round(hi, 3), "a_favor": sum(x > 0 for x in dd),
            "contra": sum(x < 0 for x in dd), "p_troca_sinais": round(p, 4), "arranjos": f"{c}/{t}",
            "por_criador": {k: round(x, 3) for k, x in zip(chaves, dd)}}


RES = {}
# ---------------------------------------------------------------- (1) matrizes do 166
txt = (DD / "166_confusao_nicho.txt").read_text(encoding="utf-8")
blocos = re.split(r"\n=== ", "\n" + txt)
mats = {}
for b in blocos:
    if "matriz" not in b:
        continue
    nome = b.split(":")[0].strip()
    linhas = [l for l in b.splitlines() if l.strip().split() and l.strip().split()[0] in SETE]
    M = np.array([[int(x) for x in l.split()[1:]] for l in linhas])
    mats[nome[:40]] = M
RES["validacao"] = {}
for nome, M in mats.items():
    n = int(M.sum())
    k = int(np.trace(M))
    por = {SETE[i]: ic(int(M[i, i]), int(M[i].sum())) for i in range(7) if M[i].sum() > 0}
    pares = sorted(((SETE[i], SETE[j], int(M[i, j])) for i in range(7) for j in range(7) if i != j and M[i, j] > 0),
                   key=lambda x: -x[2])
    # acerto por criador: média dos criadores (sem criador vazio)
    med = float(np.mean([M[i, i] / M[i].sum() for i in range(7) if M[i].sum() > 0]))
    RES["validacao"][nome] = {"global": ic(k, n), "por_criador": por, "pares_mais_confundidos": pares[:8],
                              "media_dos_criadores_pct": round(100 * med, 1), "matriz": M.tolist()}
RES["validacao"]["combinacoes_base188"] = {
    "4 famílias (palavras, letras, ritmo, marcas de fala)": ic(round(0.734 * 188), 188),
    "palavras + letras": ic(round(0.745 * 188), 188),
    "nota": "contagens reconstruídas dos percentuais do registro (familias_regua_base188_loo_pt.json, b_188_loo): 73,4% = 138/188; 74,5% = 140/188",
    "diferenca_pareada": "não calculável sem as atribuições por vídeo das duas combinações no registro (só o percentual foi gravado)",
}
r136 = json.loads((DD / "136_regua_por_que_a3_pt.json").read_text(encoding="utf-8"))["5_ritmo_sem_pontuacao"]
RES["validacao"]["sem_pontuacao"] = {"lidos_84": ic(round(0.595 * 84), 84), "reservados_104": ic(round(0.567 * 104), 104),
                                     "fonte": "136_regua_por_que_a3_pt.json, 5_ritmo_sem_pontuacao"}

# ---------------------------------------------------------------- (2) tema real
t = json.loads((DD / "167_tema_real_resultado.json").read_text(encoding="utf-8"))
RES["tema_real"] = {}
orig = t["original"]["por_criador"]
for a, v in t["arq"].items():
    cs = list(orig.keys())
    d = dif(v["por_criador"], orig, cs)
    RES["tema_real"][a] = {"acerto_6criadores": round(v["acerto_6criadores"], 1), "faixa_registro": v["faixa_acerto"],
                           "n_roteiros": t["n_roteiros"][a], "original": round(t["original"]["acerto"], 1),
                           "por_criador": {c: round(x, 1) for c, x in v["por_criador"].items()},
                           "dif_roteiro_menos_original": d}
RES["tema_real"]["original_ic"] = ic(19, 30)
RES["tema_real"]["copia"] = t["copia"]

# ---------------------------------------------------------------- (3) juiz
r = json.loads((DD / "rodada_final_resultado_pt.json").read_text(encoding="utf-8"))
G = r["grupos"]
ordem = ["A1", "A2", "A3", "Genérico", "A1 sem lista"]
RES["juiz"] = {"por_condicao": {}, "comparacoes": {}}
for g in ordem:
    pc = {c: G[g]["por_criador"][c]["sonnet"]["valor"] for c in SETE}
    am = [G[g][f"amostra {n}"]["sonnet"]["valor"] for n in range(1, 11)]
    RES["juiz"]["por_condicao"][g] = {
        "media_pares": G[g]["juntas"]["sonnet"]["valor"], "faixa95_pares_registro": G[g]["juntas"]["sonnet"]["faixa95"],
        "media7_criadores": round(float(np.mean(list(pc.values()))), 3), "por_criador": {c: round(v, 2) for c, v in pc.items()},
        "por_amostra": [round(x, 2) for x in am], "min": round(min(am), 2), "max": round(max(am), 2),
        "desvio_amostral": round(float(np.std(am, ddof=1)), 2)}
PARES = [("A1", "Genérico"), ("A2", "Genérico"), ("A3", "Genérico"), ("A1", "A2"), ("A1", "A3"), ("A2", "A3"),
         ("A1", "A1 sem lista")]
for a, b in PARES:
    A = {c: RES["juiz"]["por_condicao"][a]["por_criador"][c] for c in SETE}
    Bc = {c: RES["juiz"]["por_condicao"][b]["por_criador"][c] for c in SETE}
    RES["juiz"]["comparacoes"][f"{a} − {b}"] = dif(A, Bc, SETE)

# sessão intercalada (161), blocos 1 a 4 (A1, A1+P, A1-D, A3) e 1 a 3 (demais)
z = json.loads((DD / "161_juiz_sessao_unica_pt.json").read_text(encoding="utf-8"))
reg = {}
for k, v in z.items():
    g, n, c, tm = k.split("|")
    if int(v["bloco"]) > 4:
        continue
    reg.setdefault(g, {}).setdefault(c, {}).setdefault(tm, []).append(float(v["nota_geral"]))
RES["sessao_intercalada_161"] = {"nota": "blocos 1 a 4 completos para A1, A1+P, A1-D e A3; blocos 1 a 3 para os demais; bloco 5 incompleto (ignorado)",
                                 "por_condicao": {}, "comparacoes": {}}
PC = {}
for g, d in reg.items():
    pc = {c: float(np.mean([np.mean(v) for v in d[c].values()])) for c in SETE}
    PC[g] = pc
    n = sum(len(v) for c in d.values() for v in c.values())
    RES["sessao_intercalada_161"]["por_condicao"][g] = {"n_notas": n, "media7_criadores": round(float(np.mean(list(pc.values()))), 3),
                                                        "por_criador": {c: round(v, 2) for c, v in pc.items()}}
for a, b in [("A3", "A1"), ("A1+P", "A1-D"), ("A3+T", "A3-D"), ("A3-D", "A1-D"), ("A3 sem pesquisa", "A3")]:
    if a in PC and b in PC:
        RES["sessao_intercalada_161"]["comparacoes"][f"{a} − {b}"] = dif(PC[a], PC[b], SETE)
# A3 − A1 restrito aos blocos 1 a 3 para a mesma base dos demais
(DD / "174_resultados_insumos_validacao_juiz_pt.json").write_text(json.dumps(RES, ensure_ascii=False, indent=1), encoding="utf-8")
print("ok", list(RES["validacao"].keys()))
