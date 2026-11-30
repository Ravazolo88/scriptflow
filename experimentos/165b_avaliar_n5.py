"""N5 (pre-registro-n5.md, hash em pre-registro.sha256): avaliação SEM API (só cálculo local; nenhum modelo é chamado).
Molde do 164_avaliar_n3.py.

Grupos (6 temas x 7 criadores por amostra; DeepInfra salvo indicação):
  A3-SF  A3 sem estilista e sem ficha: o redator lê as 12  rodada_final_roteiros_a3_sem_ficha_a{n}_pt.json   (arq A3)
         transcrições no lugar da ficha
  A3-D   A3 da rodada, sem mudança (controle)              rodada_final_roteiros_padrao_deepinfra_a{n}_pt.json (arq A3)
  A1-D   A1 da rodada, sem mudança (controle do N2)        idem (arq A1)
  A3M    A3 da rodada final (Morph, só referência)         rodada_final_roteiros_padrao_a{n}_pt.json           (arq A3)
  A1M    A1 da rodada final (Morph, só referência)         idem (arq A1)
A3-SF, A3-D e A1-D entram só nas amostras completas (42 roteiros terminados) nas TRÊS condições. Unidade: o criador
(média dos temas; cada tema é a média das amostras); faixa de 95% reamostrando os 7 criadores (10.000 vezes, semente
20261116). Régua, escala e medidas por roteiro como no 159 e no 164. A nota do juiz NÃO é calculada no N5.

Uso (WSL, venv do projeto, a partir de implementacao/):
  COM_RESERVA3=1 .venv/bin/python experimentos/165b_avaliar_n5.py
Saídas: dados/165b_n5_cinco_amostras.json e dados/165b_n5_cinco_amostras_saida.txt
"""
from __future__ import annotations

import ast
import collections
import difflib
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
import types

import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
sys.path.insert(0, str(EXP.parent))
out_txt = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    out_txt.append(s)


def _mod(nome, arquivo):
    sp = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _funcoes_do_138():
    arq = EXP / "138_plagio_winnowing.py"
    arvore = ast.parse(arq.read_text(encoding="utf-8"))
    quero = {"h64", "kgramas", "winnow"}
    corpo = [n for n in arvore.body if (isinstance(n, ast.FunctionDef) and n.name in quero)
             or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "PRINCIPAL" for t in n.targets))]
    mod = types.ModuleType("m138")
    mod.__dict__["hashlib"] = hashlib
    exec(compile(ast.Module(body=corpo, type_ignores=[]), str(arq), "exec"), mod.__dict__)
    return mod


def ler(pth):
    return json.loads(pathlib.Path(pth).read_text(encoding="utf-8"))


m138 = _funcoes_do_138()
m51 = _mod("m51", "51_regua_completa_e_dele.py")
m147 = _mod("m147", "147_a3_sem_pesquisa.py")
sys.argv = [sys.argv[0]]
m = _mod("m119", "119_assunto_obediencia.py")
UNI, K, W = m138.PRINCIPAL
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = list(m.SETE), m.IDX
B = 10000
RE_NEGRITO = re.compile(r"\*\*")

# ------------------------------------------------------------------ régua (igual ao 159)
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]
VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
p(f"vídeos de referência {len(NV)} | de exemplo {len(VIS)} | famílias {FAMS}")

# régua com o ritmo sem pontuação (igual ao 136, item 5)
RSP = "ritmo sem pontuação"
m.FAM[RSP] = m.m92.fam_ritmo_sem_pontuacao(m.ex)
m.MET[RSP] = "euclidiana"
AJ5, Y5 = m.ajustar([RSP], NV)
DV5 = m.dist_familia(AJ5, Y5, RSP, VIS)
ESC5 = float(np.median(DV5[np.arange(len(VIS)), [IDX[d["criador"]] for d in VIS]]))

# ------------------------------------------------------------------ roteiros
FONTES = {
    "A3-SF": ("a3_sem_ficha", "A3"),
    "A3-D": ("padrao_deepinfra", "A3"),
    "A1-D": ("padrao_deepinfra", "A1"),
    "A3M": ("padrao", "A3"),
    "A1M": ("padrao", "A1"),
}


def carregar(cond, arq, n):
    f = DD / f"rodada_final_roteiros_{cond}_a{n}_pt.json"
    if not f.exists():
        return []
    return [r for r in ler(f)["roteiros"]
            if r["arq"] == arq and r.get("stage") == "done" and (r.get("roteiro") or "").strip()]


cont = {g: {n: len(carregar(c, a, n)) for n in range(1, 11)} for g, (c, a) in FONTES.items()}
COMPLETAS = [n for n in range(1, 11) if cont["A3-SF"][n] == 42 and cont["A3-D"][n] == 42 and cont["A1-D"][n] == 42]
p("roteiros terminados por amostra:", {g: [cont[g][n] for n in range(1, 11)] for g in FONTES})
p("amostras completas nas três condições (A3-SF, A3-D e A1-D):", COMPLETAS)
if len(COMPLETAS) < 3:
    p("MENOS DE 3 AMOSTRAS COMPLETAS: todas as perguntas ficam INCONCLUSIVO pelo pré-registro")

ROT = []
for g, (cond, arq) in FONTES.items():
    amostras = COMPLETAS if g in ("A3-SF", "A3-D", "A1-D") else range(1, 11)
    for n in amostras:
        for r in carregar(cond, arq, n):
            d = m.prep(r["roteiro"], r["criador"])
            d.update(grupo=g, amostra=n, tema=r["tema_id"], provedores=r.get("provedores"))
            ROT.append(d)
NROT = {g: sum(d["grupo"] == g for d in ROT) for g in FONTES}
p("roteiros por grupo:", NROT)

N = {f: m.dist_familia(AJ, Y, f, ROT) / ESC[f] for f in FAMS}
TOT = sum(N[f] for f in FAMS)
D5 = m.dist_familia(AJ5, Y5, RSP, ROT) / ESC5
TOT5 = N["palavras"] + N["letras"] + D5 + N["marcas de fala"]
pedido = np.array([IDX[d["criador"]] for d in ROT])
ii = np.arange(len(ROT))
T2 = TOT.copy()
T2[ii, pedido] = np.inf
rival = T2.argmin(1)  # o concorrente mais perto na régua completa (definição do 136)

# bordões e fontes próprias para a cópia literal (como no 138)
H_LIDOS = {}
for c in SETE:
    vs = [d for d in VIS if d["criador"] == c]
    FPs, Hs = [], []
    for v in vs:
        hs = m138.kgramas(m51._norm(v["texto"]), UNI, K)
        Hs.append(set(hs))
        FPs.append(m138.winnow(hs, W))
    cnt = collections.Counter(h for H in Hs for h in H)
    H_LIDOS[c] = (set().union(*FPs), {h for h, k in cnt.items() if k >= 2},
                  [m51._norm(v["texto"]) for v in vs])

for i, d in enumerate(ROT):
    ped = pedido[i]
    d["acerto"] = 100.0 * (int(TOT[i].argmin()) == ped)
    d["acerto_rsp"] = 100.0 * (int(TOT5[i].argmin()) == ped)
    d["acerto_palavras"] = 100.0 * (int(N["palavras"][i].argmin()) == ped)
    d["rit_pedido"] = float(N["ritmo"][i, ped])
    d["rit_outros6"] = float(np.delete(N["ritmo"][i], ped).mean())
    d["rit_rival"] = float(N["ritmo"][i, rival[i]])
    d["prox4"] = float(TOT[i, ped])  # soma das 4 famílias normalizadas ao criador pedido (menor = mais perto)
    d.update(m147.medidas(d))
    d["trav"] = 100.0 * d["tem_travessao"]
    d["negrito"] = 100.0 * float(bool(RE_NEGRITO.search(d["texto"])))
    toks = m51._norm(d["texto"])
    fp = m138.winnow(m138.kgramas(toks, UNI, K), W)
    uni, bord, lidos_tok = H_LIDOS[d["criador"]]
    d["copia"] = 100.0 * len((fp & uni) - bord) / len(fp) if fp else 0.0
    d["acima5"] = 100.0 * float(d["copia"] > 5)
    mx = 0
    for lt in lidos_tok:
        sm = difflib.SequenceMatcher(None, autojunk=False)
        sm.set_seq2(lt)
        sm.set_seq1(toks)
        mx = max(mx, sm.find_longest_match(0, len(toks), 0, len(lt)).size)
    d["trecho9"] = 100.0 * float(mx >= 9)

TEMAS = sorted({d["tema"] for d in ROT})


def por_criador(g, k):
    v = {}
    for c in SETE:
        ts = [np.mean([d[k] for d in ROT if d["grupo"] == g and d["criador"] == c and d["tema"] == t]) for t in TEMAS
              if any(d["grupo"] == g and d["criador"] == c and d["tema"] == t for d in ROT)]
        v[c] = float(np.mean(ts))
    return v


def faixa(vals):
    a = np.array(vals)
    rng = np.random.default_rng(20261116)
    idx = rng.integers(0, len(a), (B, len(a)))
    ms = a[idx].mean(1)
    return float(a.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))


def dif(g1, g2, k):
    A, Bc = por_criador(g1, k), por_criador(g2, k)
    dd = [A[c] - Bc[c] for c in SETE]
    mm, lo, hi = faixa(dd)
    return {"media": mm, "lo": lo, "hi": hi, "pos": sum(x > 0 for x in dd), "neg": sum(x < 0 for x in dd),
            "mA": float(np.mean(list(A.values()))), "mB": float(np.mean(list(Bc.values()))),
            "por_criador": dict(zip(SETE, [round(x, 3) for x in dd]))}


def fmt(x, esc="", d=2):
    return (f"{x['media']:+.{d}f}{esc} ({x['lo']:+.{d}f} a {x['hi']:+.{d}f}); criadores + {x['pos']} / - {x['neg']}   "
            + " ".join(f"{c[:5]} {v:+.2f}" for c, v in x["por_criador"].items()))


def media_grupo(g, k):
    return float(np.mean(list(por_criador(g, k).values())))


RES = {"n_roteiros": NROT, "amostras_completas": COMPLETAS, "contagem_por_amostra": cont}

# ------------------------------------------------------------------ reproduções exigidas pelo pré-registro (seção 1)
p("\n== Reproduções exigidas antes de ler dado novo (valores do pré-registro entre colchetes)")
rep = {}
rep["acerto_A3M"] = media_grupo("A3M", "acerto")
rep["acerto_A3M_ritmo_sem_pontuacao"] = media_grupo("A3M", "acerto_rsp")
rep["acerto_A1M_ritmo_sem_pontuacao"] = media_grupo("A1M", "acerto_rsp")
rep["travessao_A3M"] = media_grupo("A3M", "trav")
rep["acerto_A3M_so_palavras"] = media_grupo("A3M", "acerto_palavras")
rep["acerto_A1M_so_palavras"] = media_grupo("A1M", "acerto_palavras")
p(f"   acerto da A3 (Morph) {rep['acerto_A3M']:.1f}%  [64,8]")
p(f"   acerto da A3 (Morph) com ritmo sem pontuação {rep['acerto_A3M_ritmo_sem_pontuacao']:.1f}%  [43,6]; A1 {rep['acerto_A1M_ritmo_sem_pontuacao']:.1f}%  [44,9]")
p(f"   roteiros da A3 (Morph) com travessão {rep['travessao_A3M']:.1f}%  [47,1]")
p(f"   acerto só palavras: A3 {rep['acerto_A3M_so_palavras']:.1f}%  [38,3]; A1 {rep['acerto_A1M_so_palavras']:.1f}%  [46,5]")

# +0,151: o 136 usa o concorrente mais perto, com os 42 pares criador x tema como unidade (média das amostras)
PARES = [(c, t) for c in SETE for t in TEMAS]


def media_par(g, k):
    acc = collections.defaultdict(list)
    for d in ROT:
        if d["grupo"] == g:
            acc[(d["criador"], d["tema"])].append(d[k])
    return np.array([np.mean(acc[q]) for q in PARES])


def pareada(a, b):
    rng = np.random.default_rng(20261112)
    dd = b - a
    bs = dd[rng.integers(0, len(dd), (5000, len(dd)))].mean(1)
    return float(dd.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


r136 = pareada(media_par("A1M", "rit_rival"), media_par("A3M", "rit_rival"))
rep["A3M_menos_A1M_rit_rival_pares"] = r136
p(f"   distância de ritmo ao concorrente mais perto, A3 - A1 (Morph; 42 pares, definição do 136): {r136[0]:+.3f} ({r136[1]:+.3f} a {r136[2]:+.3f})  [+0,151; 0,082 a 0,222]")
r6p = pareada(media_par("A1M", "rit_outros6"), media_par("A3M", "rit_outros6"))
r6c = dif("A3M", "A1M", "rit_outros6")
rep["A3M_menos_A1M_rit_outros6_pares"] = r6p
rep["A3M_menos_A1M_rit_outros6_criadores"] = r6c
p(f"   distância média de ritmo aos outros seis, A3 - A1 (Morph): pares {r6p[0]:+.3f} ({r6p[1]:+.3f} a {r6p[2]:+.3f}); criadores {r6c['media']:+.3f} ({r6c['lo']:+.3f} a {r6c['hi']:+.3f})")
rc = dif("A3M", "A1M", "rit_rival")
rep["A3M_menos_A1M_rit_rival_criadores"] = rc
p(f"   idem, concorrente mais perto, unidade criador: {rc['media']:+.3f} ({rc['lo']:+.3f} a {rc['hi']:+.3f})")
rped = dif("A3M", "A1M", "rit_pedido")
p(f"   distância de ritmo ao criador pedido, A3 - A1 (Morph; criador): {rped['media']:+.3f} ({rped['lo']:+.3f} a {rped['hi']:+.3f})  [+0,013; -0,069 a 0,094 em pares]")
rp4 = dif("A3M", "A1M", "prox4")
p(f"   proximidade ao pedido somando as 4 famílias, A3 - A1 (Morph; criador): {rp4['media']:+.3f} ({rp4['lo']:+.3f} a {rp4['hi']:+.3f})  [-0,144; -0,302 a +0,032]")
RES["reproducoes"] = rep

# ------------------------------------------------------------------ médias por grupo
p("\n== Médias por grupo (média dos 7 criadores)")
KS = ("acerto", "acerto_rsp", "acerto_palavras", "rit_outros6", "rit_rival", "rit_pedido", "prox4", "trav", "negrito",
      "copia", "acima5", "trecho9", "palavras")
p(f"{'grupo':6s} " + " ".join(f"{k[:10]:>10s}" for k in KS))
RES["medias"] = {}
for g in FONTES:
    v = {k: media_grupo(g, k) for k in KS}
    RES["medias"][g] = v
    p(f"{g:6s} " + " ".join(f"{v[k]:10.3f}" for k in KS))

# ------------------------------------------------------------------ conferências prévias (seção 2 do pré-registro do N5)
p("\n== Seção 2. Conferências prévias (só relato, sem critério)")
eq = dif("A3-D", "A3M", "acerto")
RES["equivalencia_provedores_A3"] = eq
p("   A3-D - A3 (Morph), acerto:", fmt(eq, " pt"))
ex6 = dif("A3-D", "A1-D", "rit_outros6")
exr = dif("A3-D", "A1-D", "rit_rival")
RES["ritmo_A3D_menos_A1D"] = {"outros6": ex6, "rival": exr}
p("   A3-D - A1-D, ritmo aos outros seis:", fmt(ex6, "", 3))
p("   A3-D - A1-D, ritmo ao concorrente mais perto:", fmt(exr, "", 3))
p(f"   travessão: A3-D {RES['medias']['A3-D']['trav']:.1f}%, A1-D {RES['medias']['A1-D']['trav']:.1f}%")


# ------------------------------------------------------------------ classificadores
def classe_pontos(x, lim):
    """Acerto da régua, em pontos: DIFERENTE / IGUAL (faixa dentro de ±lim) / INCONCLUSIVO."""
    if len(COMPLETAS) < 3:
        return "INCONCLUSIVO (menos de 3 amostras)"
    if (x["lo"] > 0 or x["hi"] < 0) and max(x["pos"], x["neg"]) >= 6:
        return "DIFERENTE"
    if -lim <= x["lo"] and x["hi"] <= lim:
        return "IGUAL"
    return "INCONCLUSIVO"


def classe_ritmo(x):
    if len(COMPLETAS) < 3:
        return "INCONCLUSIVO (menos de 3 amostras)"
    if x["media"] >= 0.075 and x["lo"] > 0 and x["pos"] >= 6:
        return "MAIOR"
    if x["media"] <= -0.075 and x["hi"] < 0 and x["neg"] >= 6:
        return "MENOR"
    if x["lo"] >= -0.075 and x["hi"] <= 0.075:
        return "IGUAL"
    return "INCONCLUSIVO"


# ------------------------------------------------------------------ pergunta 1: acerto
p("\n== Pergunta 1 (principal). Acerto da régua: A3-SF contra A1-D e contra A3-D")
q1a = dif("A3-SF", "A1-D", "acerto")
q1b = dif("A3-SF", "A3-D", "acerto")
RES["P1"] = {"A3SF_menos_A1D": q1a, "A3SF_menos_A3D": q1b}
RES["veredito_P1_vs_A1D"], RES["veredito_P1_vs_A3D"] = classe_pontos(q1a, 7), classe_pontos(q1b, 7)
p(f"   A3-SF {q1a['mA']:.1f}% contra A1-D {q1a['mB']:.1f}%:", fmt(q1a, " pt"), "->", RES["veredito_P1_vs_A1D"])
p(f"   A3-SF {q1b['mA']:.1f}% contra A3-D {q1b['mB']:.1f}%:", fmt(q1b, " pt"), "->", RES["veredito_P1_vs_A3D"])
p("   secundárias (exploratórias, sem frase de causa):")
sec1 = {}
for k, nome in (("acerto_rsp", "régua com ritmo sem pontuação"), ("acerto_palavras", "régua só de palavras")):
    for g2 in ("A1-D", "A3-D"):
        sec1[f"{k}_vs_{g2}"] = dif("A3-SF", g2, k)
        x = sec1[f"{k}_vs_{g2}"]
        p(f"     {nome}, A3-SF - {g2}: {fmt(x, ' pt')} [A3-SF {x['mA']:.1f}%, {g2} {x['mB']:.1f}%]")
for g2 in ("A1-D", "A3-D"):
    sec1[f"prox4_vs_{g2}"] = dif("A3-SF", g2, "prox4")
    p(f"     proximidade ao pedido somando as 4 famílias (menor = mais perto), A3-SF - {g2}:", fmt(sec1[f'prox4_vs_{g2}'], "", 3))
RES["P1_secundarias"] = sec1
sentido_dif = (sec1["prox4_vs_A1-D"]["media"] < 0) != (q1a["media"] > 0)
p("   acerto e proximidade em sentidos diferentes (ler como A3b):", bool(sentido_dif))

# ------------------------------------------------------------------ pergunta 2: ritmo
p("\n== Pergunta 2. Distância de ritmo aos outros seis: A3-SF contra A1-D e contra A3-D")
q2a = dif("A3-SF", "A1-D", "rit_outros6")
q2b = dif("A3-SF", "A3-D", "rit_outros6")
q2ar = dif("A3-SF", "A1-D", "rit_rival")
q2br = dif("A3-SF", "A3-D", "rit_rival")
RES["P2"] = {"A3SF_menos_A1D": q2a, "A3SF_menos_A3D": q2b, "rival_A1D": q2ar, "rival_A3D": q2br}
RES["veredito_P2_vs_A1D"], RES["veredito_P2_vs_A3D"] = classe_ritmo(q2a), classe_ritmo(q2b)
p("   A3-SF - A1-D:", fmt(q2a, "", 3), "->", RES["veredito_P2_vs_A1D"])
p("   A3-SF - A3-D:", fmt(q2b, "", 3), "->", RES["veredito_P2_vs_A3D"])
p("   conferência (concorrente mais perto, medida do 136): A3-SF - A1-D", fmt(q2ar, "", 3), "| A3-SF - A3-D", fmt(q2br, "", 3))
p("   distância de ritmo ao criador pedido: A3-SF - A1-D", fmt(dif("A3-SF", "A1-D", "rit_pedido"), "", 3), "| A3-SF - A3-D", fmt(dif("A3-SF", "A3-D", "rit_pedido"), "", 3))
p("   Ressalva A6b: a diferença de ritmo depende da pontuação; mudança aqui pode ser mudança no hábito de pontuar.")

# ------------------------------------------------------------------ pergunta 3: travessão e negrito
p("\n== Pergunta 3. Travessão e negrito (pontos percentuais de roteiros)")


def classe_trav(x):
    """Contra A3-D: DIMINUI (metade ou menos, faixa abaixo de zero, 6 de 7) / NÃO DIMINUI (faixa dentro de ±10)."""
    if len(COMPLETAS) < 3:
        return "INCONCLUSIVO (menos de 3 amostras)"
    if x["mA"] <= 0.5 * x["mB"] and x["hi"] < 0 and x["neg"] >= 6:
        return "DIMINUI"
    if -10 <= x["lo"] and x["hi"] <= 10:
        return "NÃO DIMINUI"
    return "INCONCLUSIVO"


def classe_trav_a1(x):
    """Contra A1-D: NA FAIXA DA A1-D (dentro de ±10) / ACIMA (faixa acima de zero, 6 de 7) / INCONCLUSIVO."""
    if len(COMPLETAS) < 3:
        return "INCONCLUSIVO (menos de 3 amostras)"
    if -10 <= x["lo"] and x["hi"] <= 10:
        return "NA FAIXA DA A1-D"
    if x["lo"] > 0 and x["pos"] >= 6:
        return "ACIMA DA A1-D"
    return "INCONCLUSIVO"


for k, nome in (("trav", "travessão"), ("negrito", "negrito")):
    xa, xb = dif("A3-SF", "A1-D", k), dif("A3-SF", "A3-D", k)
    RES[f"P3_{k}"] = {"A3SF_menos_A3D": xb, "A3SF_menos_A1D": xa}
    RES[f"veredito_P3_{k}_vs_A3D"], RES[f"veredito_P3_{k}_vs_A1D"] = classe_trav(xb), classe_trav_a1(xa)
    p(f"   {nome}: A3-SF {xb['mA']:.1f}%, A3-D {xb['mB']:.1f}%, A1-D {xa['mB']:.1f}%")
    p("     A3-SF - A3-D:", fmt(xb, " pt", 1), "->", RES[f"veredito_P3_{k}_vs_A3D"])
    p("     A3-SF - A1-D:", fmt(xa, " pt", 1), "->", RES[f"veredito_P3_{k}_vs_A1D"])

# ------------------------------------------------------------------ pergunta 4: cópia literal
p("\n== Pergunta 4. Cópia literal dos vídeos de exemplo (contenção sem bordões no criador pedido, winnowing 5/4)")
for g in ("A3-SF", "A3-D", "A1-D", "A3M"):
    p(f"   {g:5s}: média {media_grupo(g, 'copia'):.3f}% | roteiros acima de 5%: {media_grupo(g, 'acima5'):.2f}% ({int(round(sum(d['acima5'] for d in ROT if d['grupo'] == g) / 100))} de {NROT[g]}) | trecho >= 9 palavras: {media_grupo(g, 'trecho9'):.1f}% dos roteiros")
q4a, q4b = dif("A3-SF", "A1-D", "copia"), dif("A3-SF", "A3-D", "copia")
n_acima = int(round(sum(d["acima5"] for d in ROT if d["grupo"] == "A3-SF") / 100))
mT, a5T = media_grupo("A3-SF", "copia"), 100.0 * n_acima / max(NROT["A3-SF"], 1)
if len(COMPLETAS) < 3:
    v4 = "INCONCLUSIVO (menos de 3 amostras)"
elif mT <= 0.30 and a5T < 1.0:
    v4 = "MANTÉM"
elif (mT >= 0.50 or a5T >= 2.0) and q4b["pos"] >= 6:
    v4 = "AUMENTA"
else:
    v4 = "INCONCLUSIVO"
RES["P4"] = {"A3SF_menos_A1D": q4a, "A3SF_menos_A3D": q4b, "acima5_n": n_acima, "acima5_pct": a5T}
RES["veredito_P4"] = v4
p("   A3-SF - A1-D, contenção (pontos %):", fmt(q4a, "", 3))
p("   A3-SF - A3-D, contenção (pontos %):", fmt(q4b, "", 3))
p(f"   A3-SF: média {mT:.3f}%; {n_acima} roteiros acima de 5% ({a5T:.2f}%)")
p("   veredito P4:", v4)
p("   secundária: trecho >= 9 palavras, A3-SF - A3-D (pontos % de roteiros):", fmt(dif("A3-SF", "A3-D", "trecho9"), "", 1))

p("\n== Nota do juiz: NÃO MEDIDA no N5 (sem sessão do juiz; custo zero além da geração).")
RES["juiz"] = "não medida"

(DD / "165b_n5_cinco_amostras.json").write_text(json.dumps(RES, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
(DD / "165b_n5_cinco_amostras_saida.txt").write_text("\n".join(out_txt), encoding="utf-8")
