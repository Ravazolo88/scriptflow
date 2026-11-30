"""N1 (pré-registro de 16/11 e desvio-n1-populacao.md): a régua, como está, em vídeos que não participaram de nenhuma
etapa do estudo. SEM API.

Vídeos: corpus/pt/n1.json (montado pelo 160, 5 por criador; o Átila não tem nenhum: o canal só tem 38 Shorts e todos
já estiveram na base). Régua v2: perfil nos 104 vídeos de referência, escala na mediana dos 84 de exemplo (como no
147 e no 159). Atribuição entre os 7 criadores.
Medidas (pré-registro): acerto global; faixa por reamostragem em dois níveis (criadores e, dentro de cada um,
vídeos), 10.000 vezes, semente 20261116; acertos por criador (só a contagem); secundária: só a família palavras.
Critérios aplicados sem mudança, inclusive o de "inconclusivo".

Uso (WSL, venv do projeto, a partir de implementacao/):  COM_RESERVA3=1 .venv/bin/python experimentos/162_avaliar_n1.py
Saídas: dados/162_avaliar_n1_pt.json e dados/162_avaliar_n1_saida.txt
"""
from __future__ import annotations

import collections
import importlib.util
import json
import pathlib
import sys

import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DD = EXP / "dados"
out = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    out.append(s)


def _mod(nome, arquivo):
    sp = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


sys.argv = [sys.argv[0]]
m = _mod("m119", "119_assunto_obediencia.py")
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = m.SETE, m.IDX
rng = np.random.default_rng(20261116)

R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]
VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}

n1 = json.loads((RAIZ / "corpus" / "pt" / "n1.json").read_text(encoding="utf-8"))
ja = {d["video"] for d in R}
V = []
for c, vs in n1.items():
    for v in vs:
        assert v["video"] not in ja, f"vídeo do N1 já está na base: {v['video']}"
        V.append(m.prep(v["transcription"].strip(), c, video=v["video"], part="n1"))
p(f"vídeos do N1: {len(V)} | por criador: {dict(collections.Counter(d['criador'] for d in V))}")

N = {f: m.dist_familia(AJ, Y, f, V) / ESC[f] for f in FAMS}


def acertos(fams):
    tot = sum(N[f] for f in fams)
    return np.array([int(tot[i].argmin()) == IDX[d["criador"]] for i, d in enumerate(V)]), [SETE[int(tot[i].argmin())] for i in range(len(V))]


def faixa_dois_niveis(ac):
    por_c = collections.defaultdict(list)
    for d, a in zip(V, ac):
        por_c[d["criador"]].append(float(a))
    cs = list(por_c)
    ms = []
    for _ in range(10000):
        amost = []
        for c in rng.choice(cs, len(cs)):
            x = np.array(por_c[c])
            amost.extend(x[rng.integers(0, len(x), len(x))])
        ms.append(np.mean(amost))
    return 100 * float(np.percentile(ms, 2.5)), 100 * float(np.percentile(ms, 97.5))


ac, atr = acertos(FAMS)
glob = 100 * ac.mean()
lo, hi = faixa_dois_niveis(ac)
por_criador = {c: (int(sum(a for d, a in zip(V, ac) if d["criador"] == c)), sum(d["criador"] == c for d in V)) for c in SETE}
p(f"\nACERTO GLOBAL (régua de quatro famílias): {glob:.1f}% ({int(ac.sum())} de {len(V)}); faixa {lo:.1f}% a {hi:.1f}%")
p("acertos por criador: " + "; ".join(f"{c} {a}/{n}" for c, (a, n) in por_criador.items()))
p("atribuídos (erros): " + "; ".join(f"{d['criador']}→{t}" for d, a, t in zip(V, ac, atr) if not a))
com2 = sum(a >= 2 for a, n in por_criador.values())
com3v = sum(n >= 3 for a, n in por_criador.values())
if len(V) < 21 or com3v < 5 or (glob >= 60 and com2 < 5):
    vered = "INCONCLUSIVO"
elif glob >= 60 and com2 >= 5:
    vered = "MANTÉM"
elif glob >= 40 and lo > 100 / 7:
    vered = "CAI, ACIMA DO ACASO"
else:
    vered = "CAI FORTE"
p(f"criadores com 2+ acertos: {com2}; criadores com 3+ vídeos: {com3v}")
p("VEREDITO (pré-registro):", vered)

acp, _ = acertos(["palavras"])
p(f"\nsecundária, só palavras: {100 * acp.mean():.1f}% ({int(acp.sum())} de {len(V)})")

(DD / "162_avaliar_n1_pt.json").write_text(json.dumps({
    "n": len(V), "acerto": glob, "faixa": [lo, hi], "por_criador": por_criador, "veredito": vered,
    "so_palavras": 100 * float(acp.mean()),
    "itens": [{"criador": d["criador"], "video": d["video"], "atribuido": t, "acerto": bool(a)} for d, a, t in zip(V, ac, atr)],
}, ensure_ascii=False, indent=1), encoding="utf-8")
(DD / "162_avaliar_n1_saida.txt").write_text("\n".join(out), encoding="utf-8")
