"""173 (23/11): insumos numéricos do capítulo de Resultados, SEM API (só cálculo local).

Reaplica a régua de quatro famílias (a mesma do 159/164/165) a todos os roteiros das condições da rodada final e das
condições adicionais e calcula, por condição: acerto (média dos 7 criadores; cada tema é a média das amostras; cada
criador é a média dos temas), acerto por criador, acerto por amostra (oscilação), acerto com o ritmo sem pontuação e
acerto só com palavras. Para cada comparação pareada: as 7 diferenças por criador, média, contagem a favor/contra, faixa
bootstrap de 95% (10.000 reamostragens dos 7 criadores, semente 20261116, como no 165) e p do teste exato de troca de
sinais (2^7 = 128 arranjos, bilateral; menor p possível 2/128 = 1/64).
Grupos: Morph (padrao): A1, A2, A3; generico; sem_lista. DeepInfra (padrao_deepinfra): A1-D, A3-D. com_pesquisa: A1+P.
a3_transcricoes: A3+T. a3_sem_ficha: A3-SF (só amostras completas 2 a 5, comparado com A3-D/A1-D nas mesmas amostras).
Uso (Windows ou WSL, a partir de implementacao/): COM_RESERVA3=1 python experimentos/173_resultados_insumos.py
Saída: dados/173_resultados_insumos_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import itertools
import json
import pathlib
import sys

import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
sys.path.insert(0, str(EXP.parent))


def _mod(nome, arquivo):
    sp = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    mm = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mm)
    return mm


def ler(pth):
    return json.loads(pathlib.Path(pth).read_text(encoding="utf-8"))


m51 = _mod("m51", "51_regua_completa_e_dele.py")
sys.argv = [sys.argv[0]]
m = _mod("m119", "119_assunto_obediencia.py")
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = list(m.SETE), m.IDX
B = 10000

R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]
VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
print(f"referência {len(NV)} | exemplo {len(VIS)} | famílias {FAMS}", flush=True)
RSP = "ritmo sem pontuação"
m.FAM[RSP] = m.m92.fam_ritmo_sem_pontuacao(m.ex)
m.MET[RSP] = "euclidiana"
AJ5, Y5 = m.ajustar([RSP], NV)
DV5 = m.dist_familia(AJ5, Y5, RSP, VIS)
ESC5 = float(np.median(DV5[np.arange(len(VIS)), [IDX[d["criador"]] for d in VIS]]))

# (grupo): (condição de arquivo, arquitetura)
FONTES = {
    "A1": ("padrao", "A1"), "A2": ("padrao", "A2"), "A3": ("padrao", "A3"),
    "Genérico": ("generico", "A1"), "A1 sem lista": ("sem_lista", "A1"),
    "A1-D": ("padrao_deepinfra", "A1"), "A3-D": ("padrao_deepinfra", "A3"),
    "A1+P": ("com_pesquisa", "A1"), "A3+T": ("a3_transcricoes", "A3"), "A3-SF": ("a3_sem_ficha", "A3"),
}
ROT = []
for g, (cond, arq) in FONTES.items():
    for n in range(1, 11):
        f = DD / f"rodada_final_roteiros_{cond}_a{n}_pt.json"
        if not f.exists():
            continue
        for r in ler(f)["roteiros"]:
            if r["arq"] == arq and r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                d = m.prep(r["roteiro"], r["criador"])
                d.update(grupo=g, amostra=n, tema=r["tema_id"])
                ROT.append(d)
NROT = {g: sum(d["grupo"] == g for d in ROT) for g in FONTES}
print("roteiros por grupo:", NROT, flush=True)

N = {f: m.dist_familia(AJ, Y, f, ROT) / ESC[f] for f in FAMS}
TOT = sum(N[f] for f in FAMS)
D5 = m.dist_familia(AJ5, Y5, RSP, ROT) / ESC5
TOT5 = N["palavras"] + N["letras"] + D5 + N["marcas de fala"]
for i, d in enumerate(ROT):
    ped = IDX[d["criador"]]
    d["acerto"] = 100.0 * (int(TOT[i].argmin()) == ped)
    d["acerto_rsp"] = 100.0 * (int(TOT5[i].argmin()) == ped)
    d["acerto_palavras"] = 100.0 * (int(N["palavras"][i].argmin()) == ped)
    d["atrib"] = SETE[int(TOT[i].argmin())]

TEMAS = sorted({d["tema"] for d in ROT})


def sel(g, amostras=None):
    return [d for d in ROT if d["grupo"] == g and (amostras is None or d["amostra"] in amostras)]


def por_criador(g, k, amostras=None):
    L = sel(g, amostras)
    v = {}
    for c in SETE:
        ts = [np.mean([d[k] for d in L if d["criador"] == c and d["tema"] == t]) for t in TEMAS
              if any(d["criador"] == c and d["tema"] == t for d in L)]
        v[c] = float(np.mean(ts))
    return v


def faixa(vals):
    a = np.array(vals)
    rng = np.random.default_rng(20261116)
    idx = rng.integers(0, len(a), (B, len(a)))
    ms = a[idx].mean(1)
    return float(a.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))


def troca_sinais(dd):
    dd = np.array(dd)
    obs = abs(dd.mean())
    cont = 0
    tot = 0
    for s in itertools.product([1, -1], repeat=len(dd)):
        tot += 1
        if abs((np.array(s) * dd).mean()) >= obs - 1e-9:
            cont += 1
    return cont / tot, cont, tot


def dif(g1, g2, k="acerto", amostras=None):
    A, Bc = por_criador(g1, k, amostras), por_criador(g2, k, amostras)
    dd = [A[c] - Bc[c] for c in SETE]
    mm, lo, hi = faixa(dd)
    p, c, t = troca_sinais(dd)
    return {"par": f"{g1} − {g2}", "chave": k, "media": round(mm, 2), "lo": round(lo, 2), "hi": round(hi, 2),
            "a_favor": sum(x > 0 for x in dd), "contra": sum(x < 0 for x in dd), "zero": sum(x == 0 for x in dd),
            "p_troca_sinais": round(p, 4), "arranjos_tao_extremos": f"{c}/{t}",
            "mA": round(float(np.mean(list(A.values()))), 2), "mB": round(float(np.mean(list(Bc.values()))), 2),
            "por_criador": {c: round(x, 2) for c, x in zip(SETE, dd)}}


RES = {"semente_bootstrap": 20261116, "reamostras": B, "roteiros_por_grupo": NROT}
RES["condicoes"] = {}
for g in FONTES:
    am = [2, 3, 4, 5] if g == "A3-SF" else None
    ent = {}
    for k in ("acerto", "acerto_rsp", "acerto_palavras"):
        pc = por_criador(g, k, am)
        mm, lo, hi = faixa(list(pc.values()))
        ent[k] = {"media7": round(mm, 2), "faixa95_criadores": [round(lo, 2), round(hi, 2)],
                  "por_criador": {c: round(v, 2) for c, v in pc.items()}}
    ent["acerto_agrupado_roteiros"] = round(float(np.mean([d["acerto"] for d in sel(g, am)])), 2)
    amost = sorted({d["amostra"] for d in sel(g, am)})
    osc = {n: round(float(np.mean(list(por_criador(g, "acerto", [n]).values()))), 2) for n in amost}
    vs = list(osc.values())
    ent["por_amostra"] = {str(n): v for n, v in osc.items()}
    ent["oscilacao"] = {"min": min(vs), "max": max(vs), "desvio_amostral": round(float(np.std(vs, ddof=1)), 2),
                        "amplitude": round(max(vs) - min(vs), 2), "n_amostras": len(vs)}
    RES["condicoes"][g] = ent

PARES = [("A1", "Genérico"), ("A2", "Genérico"), ("A3", "Genérico"), ("A1", "A2"), ("A1", "A3"), ("A2", "A3"),
         ("A1", "A1 sem lista")]
RES["comparacoes_rodada"] = {k: [dif(a, b, k) for a, b in PARES] for k in ("acerto", "acerto_rsp", "acerto_palavras")}
RES["comparacoes_adicionais"] = {
    "A1+P − A1-D (10 amostras)": dif("A1+P", "A1-D"),
    "A3+T − A3-D (10 amostras)": dif("A3+T", "A3-D"),
    "A3-SF − A3-D (amostras 2-5)": dif("A3-SF", "A3-D", amostras=[2, 3, 4, 5]),
    "A3-SF − A1-D (amostras 2-5)": dif("A3-SF", "A1-D", amostras=[2, 3, 4, 5]),
    "A3-D − A3 (2º provedor − Morph)": dif("A3-D", "A3"),
    "A1-D − A1 (2º provedor − Morph)": dif("A1-D", "A1"),
    "A3-D − A1-D": dif("A3-D", "A1-D"),
    "A1+P − A1 (Morph)": dif("A1+P", "A1"),
}
RES["generico_atribuicao"] = dict(collections.Counter(d["atrib"] for d in sel("Genérico")))
pathlib.Path(DD / "173_resultados_insumos_pt.json").write_text(json.dumps(RES, ensure_ascii=False, indent=1), encoding="utf-8")
print("ok")
