"""190 — Anomalia A6, etapa 1: por que o juiz põe a A3 abaixo da A1 e a régua a põe acima. Só cálculo local (sem API, sem modelo).

  H2  sobreposição lexical (n-gramas de 2 a 5 palavras) com os 12 vídeos lidos e com os 12 reservados do juiz; bordões.
  H2b/H3  inventário das notas do juiz que existem por condição (A3+T, A1+P, A3-SF) e comparação onde houver.
  H4  distância de tamanho em relação à mediana dos lidos do criador.
  H5  estrutura por expressão regular (abertura em pergunta, pedido no fim, moldes), contra os vídeos reais.
  H6  A3 − A1 e A3 − A2 família por família da régua (inclui ritmo sem pontuação), por criador.
  Regressões: nota ~ condição + criador, depois em blocos; acerto da régua (probabilidade linear e logística).
Saídas: dados/190_a6_etapa1_pt.json e dados/190_a6_etapa1_saida.txt.
"""
from __future__ import annotations
import collections, importlib.util, json, pathlib, re, unicodedata
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("b182", AQUI / "182_base_anomalias.py")
b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
SETE, C, FAMS, IDX = b.SETE, b.CURTO, b.FAMS, b.IDX
LOG, OUT = [], {}


def p(*a):
    t = " ".join(str(x) for x in a); print(t, flush=True); LOG.append(t)


# ====================================================================== dados
R = b.rodada()  # A1, A2, A3, genérico, A1 sem lista (cond)
EXT = b._rot(None, [("a3_sem_ficha", "A3-SF"), ("a3_transcricoes", "A3+T"), ("com_pesquisa", "A1+P")])
for d in b._rot(None, [("padrao_deepinfra", None)]):
    d["cond"] += "-D"
    EXT.append(d)
ALL = R + EXT
VIS, NV = b.VIS, b.NV
CONDS = ["A1", "A2", "A3", "genérico", "A1 sem lista", "A1-D", "A2-D", "A3-D", "A1+P", "A3+T", "A3-SF"]
p("roteiros:", dict(collections.Counter(d["cond"] for d in ALL)))

# notas do juiz da rodada final (padrao, generico, sem_lista) — como o 185
J = {}
for cond, rot in (("padrao", None), ("generico", "genérico"), ("sem_lista", "A1 sem lista")):
    for a in range(1, 11):
        f = b.DADOS / f"rodada_final_juiz_{cond}_a{a}_pt.json"
        for k, v in json.loads(f.read_text(encoding="utf-8")).items():
            arq, cri, tema = k.split("|")
            J[(rot or arq, cri, tema, a)] = v
for d in ALL:
    v = J.get((d["cond"], d["criador"], d["tema"], d["amostra"])) if d["cond"] in ("A1", "A2", "A3", "genérico", "A1 sem lista") else None
    d["nota"] = float(v["nota_geral"]) if isinstance(v, dict) and v.get("nota_geral") is not None else np.nan
p("notas do juiz por condição (n com nota / n):", {c: f"{int(np.sum(~np.isnan([d['nota'] for d in ALL if d['cond'] == c])))}/{sum(d['cond'] == c for d in ALL)}" for c in CONDS})

# ---------------------------------------------------------------- régua por família por roteiro
DF = b.famD(ALL)  # {fam: (n,7)} já dividido pela escala
FAM_DEF, _ = b.m93.familias(b.ex)
RSP = "ritmo sem pontuação"
aj5, y5 = b.m93.ajustar(FAM_DEF, [RSP], NV)
t5, z5, ztr5 = aj5[RSP]
D5v = b.m93.distancias("euclidiana", ztr5, y5, z5(np.vstack([t5(d) for d in VIS])))
esc5 = float(np.median([D5v[i, IDX[d["criador"]]] for i, d in enumerate(VIS)]))
D5 = b.m93.distancias("euclidiana", ztr5, y5, z5(np.vstack([t5(d) for d in ALL]))) / esc5
DF[RSP] = D5
FAM4 = FAMS  # palavras, letras, ritmo, marcas (nomes completos)
NOME = {**b.ABR, RSP: "rsp"}
TOT = sum(DF[f] for f in FAM4)
TOT5 = sum(DF[f] for f in FAM4 if f != "ritmo") + DF[RSP]
TOT_SR = sum(DF[f] for f in FAM4 if f != "ritmo")
ped = np.array([IDX[d["criador"]] for d in ALL])
ii = np.arange(len(ALL))


def acertos(tot):
    return (tot.argmin(1) == ped).astype(float)


def rival(tot):
    t2 = tot.copy(); t2[ii, ped] = np.inf
    return t2.argmin(1)


acerto = acertos(TOT)
rv = rival(TOT)
marg = {f: DF[f][ii, rv] - DF[f][ii, ped] for f in list(DF)}
own = {f: DF[f][ii, ped] for f in DF}
for k, d in enumerate(ALL):
    d["acerto"] = acerto[k]
cond_arr = np.array([d["cond"] for d in ALL]); cri_arr = np.array([d["criador"] for d in ALL])
nota = np.array([d["nota"] for d in ALL])


def mcond(v, c):
    m = cond_arr == c
    return float(np.mean(v[m])) if m.any() else float("nan")


# ====================================================================== H2 sobreposição lexical e bordões
def ngr(ws, n):
    return {" ".join(ws[i:i + n]) for i in range(len(ws) - n + 1)}


NS = (2, 3, 4, 5)
lid = {c: [d for d in VIS if d["criador"] == c] for c in SETE}
res_all = {c: [d for d in NV if d["criador"] == c] for c in SETE}
ref12 = {c: res_all[c][:12] for c in SETE}  # as 12 referências do juiz (holdout, reserva2, reserva3, nessa ordem)
assert all(len(v) == 12 for v in lid.values()) and all(len(v) >= 12 for v in res_all.values())


def uniao(docs, n):
    s_ = set()
    for d in docs:
        s_ |= ngr(d["ws"], n)
    return s_


U_lid = {c: {n: uniao(lid[c], n) for n in NS} for c in SETE}
U_ref = {c: {n: uniao(ref12[c], n) for n in NS} for c in SETE}


def sobre(d, Uset):
    out = {}
    for n in NS:
        g = ngr(d["ws"], n)
        out[n] = len(g & Uset[n]) / len(g) if g else 0.0
    return out


for d in ALL:
    c = d["criador"]
    sl, sr = sobre(d, U_lid[c]), sobre(d, U_ref[c])
    d["ov_lid"], d["ov_res"] = sl, sr
    # controle: média da sobreposição com o conjunto de cada um dos outros 6 criadores
    d["ov_res_out"] = {n: float(np.mean([sobre(d, U_ref[o])[n] for o in SETE if o != c])) for n in NS} if False else None

# controle "outros criadores" só 4-gramas e 2-gramas, por roteiro (barato o bastante)
for d in ALL:
    c = d["criador"]
    g2, g4 = ngr(d["ws"], 2), ngr(d["ws"], 4)
    d["ov_res_out"] = {2: float(np.mean([len(g2 & U_ref[o][2]) / max(len(g2), 1) for o in SETE if o != c])),
                       4: float(np.mean([len(g4 & U_ref[o][4]) / max(len(g4), 1) for o in SETE if o != c]))}

# bordões: n-gramas de 2 a 4 em >=3 vídeos do criador (lidos + reservados) e <=1 vídeo dos outros criadores
BN = (2, 3, 4)
VID = {c: lid[c] + res_all[c] for c in SETE}
DFc = {c: {n: collections.Counter(g for d in VID[c] for g in ngr(d["ws"], n)) for n in BN} for c in SETE}
DFtot = {n: collections.Counter() for n in BN}
for c in SETE:
    for n in BN:
        DFtot[n].update(DFc[c][n])
BORD = {c: {n: {g for g, k in DFc[c][n].items() if k >= 3 and DFtot[n][g] - k <= 1} for n in BN} for c in SETE}
p("bordões por criador (n=2/3/4):", {C[c]: [len(BORD[c][n]) for n in BN] for c in SETE})
for d in ALL:
    c = d["criador"]
    nb = {n: len(ngr(d["ws"], n) & BORD[c][n]) for n in BN}
    d["bord"] = nb
    w = max(len(d["ws"]), 1)
    d["bord_100"] = {n: 100 * nb[n] / w for n in BN}
    d["bord_tot_100"] = 100 * sum(nb.values()) / w
# referência dos vídeos reais (deixando o próprio de fora)
real_bord = {}
for c in SETE:
    for d in VID[c]:
        nb = 0
        for n in BN:
            g = ngr(d["ws"], n)
            for x in g:
                k = DFc[c][n].get(x, 0) - 1  # menos o próprio vídeo
                if k >= 3 and DFtot[n][x] - DFc[c][n][x] <= 1:
                    nb += 1
        real_bord.setdefault(c, []).append(100 * nb / max(len(d["ws"]), 1))
real_bord_media = float(np.mean([np.mean(v) for v in real_bord.values()]))

# referência dos reais: sobreposição (deixando o próprio vídeo de fora)
real_ov = {"lidos_vs_ref12": {n: [] for n in NS}, "lidos_vs_outros11_lidos": {n: [] for n in NS},
           "reservados_vs_lidos": {n: [] for n in NS}, "reservados_vs_outros_ref": {n: [] for n in NS}}
for c in SETE:
    for k, d in enumerate(lid[c]):
        U_o = {n: uniao(lid[c][:k] + lid[c][k + 1:], n) for n in NS}
        sa, sb_ = sobre(d, U_ref[c]), sobre(d, U_o)
        for n in NS:
            real_ov["lidos_vs_ref12"][n].append(sa[n]); real_ov["lidos_vs_outros11_lidos"][n].append(sb_[n])
    for k, d in enumerate(res_all[c]):
        U_l = U_lid[c]
        outros = [x for j, x in enumerate(res_all[c][:12]) if not (k < 12 and j == k)] if k < 12 else res_all[c][:12]
        U_o = {n: uniao(outros, n) for n in NS}
        sa, sb_ = sobre(d, U_l), sobre(d, U_o)
        for n in NS:
            real_ov["reservados_vs_lidos"][n].append(sa[n]); real_ov["reservados_vs_outros_ref"][n].append(sb_[n])

p("\n=== H2. Sobreposição lexical: proporção dos n-gramas do roteiro presentes nos vídeos do criador (média dos roteiros)")
T = {}
for tag, key in (("12 LIDOS", "ov_lid"), ("12 RESERVADOS do juiz", "ov_res")):
    p(f"  {tag}   (n-grama:  " + " ".join(f"{n}" for n in NS) + ")")
    T[tag] = {}
    for c in CONDS:
        v = [float(np.mean([d[key][n] for d in ALL if d["cond"] == c])) for n in NS]
        T[tag][c] = [round(100 * x, 2) for x in v]
        p(f"    {c:13s}", " ".join(f"{100 * x:6.2f}%" for x in v))
for tag, dd in real_ov.items():
    T["real " + tag] = [round(100 * float(np.mean(dd[n])), 2) for n in NS]
    p(f"    real {tag:26s}", " ".join(f"{100 * float(np.mean(dd[n])):6.2f}%" for n in NS))
p("  controle: sobreposição média com os 12 reservados de OUTRO criador (2 e 4 gramas)")
T["outros_criadores_ref12_2e4"] = {}
for c in CONDS:
    v = [round(100 * float(np.mean([d["ov_res_out"][n] for d in ALL if d["cond"] == c])), 2) for n in (2, 4)]
    T["outros_criadores_ref12_2e4"][c] = v
    p(f"    {c:13s}", v)
p("  bordões (n-gramas 2-4, >=3 vídeos do criador, <=1 dos outros): média por roteiro (contagem) e por 100 palavras")
T["bordoes"] = {}
for c in CONDS:
    m = cond_arr == c
    cnt = [round(float(np.mean([d["bord"][n] for d in ALL if d["cond"] == c])), 2) for n in BN]
    r100 = round(float(np.mean([d["bord_tot_100"] for d in ALL if d["cond"] == c])), 3)
    T["bordoes"][c] = {"contagem_2_3_4": cnt, "por_100_palavras": r100}
    p(f"    {c:13s} contagem(2/3/4) {cnt}  por 100 palavras {r100}")
p(f"    vídeos reais (deixando o próprio de fora; média dos 7 criadores) por 100 palavras: {real_bord_media:.3f}")
T["bordoes"]["real_LOO_por_100_palavras"] = round(real_bord_media, 3)
OUT["H2"] = T
# por criador (4-gramas reservados e bordões)
OUT["H2_por_criador"] = {C[c]: {cond: {"ov_res_4": round(100 * float(np.mean([d["ov_res"][4] for d in ALL if d["cond"] == cond and d["criador"] == c])), 2),
                                        "ov_lid_4": round(100 * float(np.mean([d["ov_lid"][4] for d in ALL if d["cond"] == cond and d["criador"] == c])), 2),
                                        "bord_100": round(float(np.mean([d["bord_tot_100"] for d in ALL if d["cond"] == cond and d["criador"] == c])), 3)}
                                for cond in ("A1", "A2", "A3", "genérico")} for c in SETE}
p("  por criador (4-gramas reservados % | lidos % | bordões/100 pal) A1 / A2 / A3:")
for c in SETE:
    p("    " + f"{C[c]:8s}", " | ".join(f"{k} " + "/".join(str(OUT['H2_por_criador'][C[c]][k][x]) for x in ('ov_res_4', 'ov_lid_4', 'bord_100')) for k in ("A1", "A2", "A3")))

# ====================================================================== H4 tamanho
med = {c: float(np.median([len(d["ws"]) for d in lid[c]])) for c in SETE}
for d in ALL:
    m_ = med[d["criador"]]
    d["pal"] = len(d["ws"])
    d["dsig"] = d["pal"] - m_
    d["dabs"] = abs(d["dsig"])
    d["drel"] = d["dabs"] / m_
p("\n=== H4. Tamanho: |palavras − mediana dos lidos do criador| (absoluta e relativa)")
OUT["H4"] = {"mediana_lidos": {C[c]: med[c] for c in SETE}}
for c in CONDS:
    ds = [d for d in ALL if d["cond"] == c]
    r = {"palavras": round(float(np.mean([d["pal"] for d in ds])), 1), "dif_sinal": round(float(np.mean([d["dsig"] for d in ds])), 1),
         "abs": round(float(np.mean([d["dabs"] for d in ds])), 1), "rel_abs": round(float(np.mean([d["drel"] for d in ds])), 3)}
    OUT["H4"][c] = r
    p(f"    {c:13s}", r)

# ====================================================================== H5 estrutura
def plain(t):
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c)).replace("*", "").replace("#", "")


_FR = re.compile(r"(?<=[.!?…])\s+")
RX = {"moral": re.compile(r"moral da historia"), "nofim": re.compile(r"no fim das contas"), "verdade": re.compile(r"a verdade e que"),
      "eai": re.compile(r"\be ai\b"), "poise": re.compile(r"\bpois e\b"), "voce_sabia": re.compile(r"voce sabia"),
      "imagina": re.compile(r"\bimagin(?:a|e)\b"),
      "nao_e_xy": re.compile(r"\bnao (?:e|foi|era)\b[^.!?\n]{1,80}?(?:,|;|:| - |—|–)\s*(?:mas |e sim |sim )?(?:e|foi|era)\b")}
CTA = re.compile(r"\b(?:segue|siga|curte|curta|comenta|comente|compartilha|compartilhe|inscreva|inscreve|inscreva-se)\b")


def estrutura(t):
    fs = [f for f in _FR.split(t.strip()) if f.strip()]
    pl = plain(t)
    prim = re.sub(r"[*#_]", "", fs[0]).strip() if fs else ""
    fim = plain(" ".join(fs[-2:])) if fs else ""
    r = {"abre_pergunta": float(prim.endswith("?")), "cta_fim": float(bool(CTA.search(fim)))}
    for k, rx in RX.items():
        r[k] = float(bool(rx.search(pl)))
    return r


EK = ["abre_pergunta", "cta_fim"] + list(RX)
for d in ALL:
    d["E"] = estrutura(d["texto"])
real = [d for d in VIS + NV]
for d in real:
    d["E"] = estrutura(d["texto"])
real_freq = {c: {k: float(np.mean([d["E"][k] for d in real if d["criador"] == c])) for k in EK} for c in SETE}
real_pool = {k: float(np.mean([real_freq[c][k] for c in SETE])) for k in EK}
p("\n=== H5. Estrutura: % de roteiros com o traço (média dos 7 criadores; real = lidos + reservados)")
p("    " + f"{'':13s}" + " ".join(f"{k[:9]:>9s}" for k in EK) + "   gap abs. médio vs real (pp)")
OUT["H5"] = {"real": {k: round(100 * v, 1) for k, v in real_pool.items()}}
p("    " + f"{'REAL':13s}" + " ".join(f"{100 * real_pool[k]:9.1f}" for k in EK))
for c in CONDS:
    fr = {cr: {k: float(np.mean([d["E"][k] for d in ALL if d["cond"] == c and d["criador"] == cr])) for k in EK} for cr in SETE}
    pool = {k: float(np.mean([fr[cr][k] for cr in SETE])) for k in EK}
    gap = float(np.mean([abs(fr[cr][k] - real_freq[cr][k]) for cr in SETE for k in EK]))
    OUT["H5"][c] = {"freq_pct": {k: round(100 * v, 1) for k, v in pool.items()}, "gap_abs_medio_pp": round(100 * gap, 1),
                    "por_criador_pct": {C[cr]: {k: round(100 * v, 1) for k, v in fr[cr].items()} for cr in SETE}}
    p("    " + f"{c:13s}" + " ".join(f"{100 * pool[k]:9.1f}" for k in EK) + f"   {100 * gap:.1f}")
OUT["H5"]["real_por_criador_pct"] = {C[cr]: {k: round(100 * v, 1) for k, v in real_freq[cr].items()} for cr in SETE}

# ====================================================================== H6 régua por família
p("\n=== H6. Régua por família: margem (distância ao rival − distância ao pedido; >0 favorece o acerto), média por condição")
fl = list(DF)
p("    " + f"{'':13s}" + " ".join(f"{NOME[f]:>9s}" for f in fl) + "   total(4)  acerto%")
OUT["H6"] = {"margem_media": {}, "acerto_pct": {}}
for c in CONDS:
    mm = {NOME[f]: round(mcond(marg[f], c), 3) for f in fl}
    mt = round(mcond(sum(marg[f] for f in FAM4), c), 3)
    ac = round(100 * mcond(acerto, c), 1)
    OUT["H6"]["margem_media"][c] = {**mm, "total_4": mt}; OUT["H6"]["acerto_pct"][c] = ac
    p("    " + f"{c:13s}" + " ".join(f"{mm[NOME[f]]:9.3f}" for f in fl) + f"   {mt:8.3f}  {ac:6.1f}")


def par(cA, cB, fun):  # média sobre criadores da diferença B − A (mesma conta de 'média das condições por criador')
    return float(np.mean([np.mean(fun[(cond_arr == cB) & (cri_arr == c)]) - np.mean(fun[(cond_arr == cA) & (cri_arr == c)]) for c in SETE]))


p("  A3 − A1 e A3 − A2 (média dos 7 criadores): margem por família e acerto em pp")
OUT["H6"]["dif"] = {}
for ref in ("A1", "A2"):
    r = {NOME[f]: round(par(ref, "A3", marg[f]), 3) for f in fl}
    r["total_4"] = round(par(ref, "A3", sum(marg[f] for f in FAM4)), 3)
    r["acerto_pp_4fam"] = round(100 * par(ref, "A3", acerto), 2)
    r["parcela_ritmo_pct_do_total"] = round(100 * r["ritmo"] / r["total_4"], 1)
    r["acerto_pp_sem_ritmo(3fam)"] = round(100 * par(ref, "A3", acertos(TOT_SR)), 2)
    r["acerto_pp_com_ritmo_sem_pontuacao_no_lugar"] = round(100 * par(ref, "A3", acertos(TOT5)), 2)
    r["acerto_pp_so_ritmo"] = round(100 * par(ref, "A3", acertos(DF["ritmo"])), 2)
    r["acerto_pp_so_rsp"] = round(100 * par(ref, "A3", acertos(DF[RSP])), 2)
    OUT["H6"]["dif"][f"A3 − {ref}"] = r
    p(f"    A3 − {ref}:", r)
p("  acerto (% pooled) por condição em 4 famílias | sem ritmo | rsp no lugar do ritmo | só ritmo | só rsp")
OUT["H6"]["acerto_variantes_pooled"] = {}
for c in ("A1", "A2", "A3", "genérico", "A1 sem lista", "A1+P", "A3+T", "A3-SF"):
    r = [round(100 * mcond(x, c), 1) for x in (acerto, acertos(TOT_SR), acertos(TOT5), acertos(DF["ritmo"]), acertos(DF[RSP]))]
    OUT["H6"]["acerto_variantes_pooled"][c] = r
    p(f"    {c:13s}", r)
p("  por criador: A3 − A1 (acerto 4 fam, pp | margem total | margem ritmo | margem rsp | margem palavras | letras | marcas)")
OUT["H6"]["por_criador_A3_menos_A1"] = {}
for c in SETE:
    mA, mB = (cond_arr == "A1") & (cri_arr == c), (cond_arr == "A3") & (cri_arr == c)
    r = {"acerto_pp": round(100 * float(acerto[mB].mean() - acerto[mA].mean()), 1),
         "total": round(float(sum(marg[f] for f in FAM4)[mB].mean() - sum(marg[f] for f in FAM4)[mA].mean()), 2)}
    for f in fl:
        r[NOME[f]] = round(float(marg[f][mB].mean() - marg[f][mA].mean()), 2)
    OUT["H6"]["por_criador_A3_menos_A1"][C[c]] = r
    p(f"    {C[c]:8s}", r)
OUT["H6"]["por_criador_A3_menos_A2"] = {}
for c in SETE:
    mA, mB = (cond_arr == "A2") & (cri_arr == c), (cond_arr == "A3") & (cri_arr == c)
    r = {"acerto_pp": round(100 * float(acerto[mB].mean() - acerto[mA].mean()), 1)}
    for f in fl:
        r[NOME[f]] = round(float(marg[f][mB].mean() - marg[f][mA].mean()), 2)
    OUT["H6"]["por_criador_A3_menos_A2"][C[c]] = r
p("  distância ao pedido (própria, dividida pela escala), média por condição")
OUT["H6"]["dist_pedido"] = {}
for c in CONDS:
    OUT["H6"]["dist_pedido"][c] = {NOME[f]: round(mcond(own[f], c), 3) for f in fl}
    p(f"    {c:13s}", OUT["H6"]["dist_pedido"][c])

# ====================================================================== H2b/H3 inventário de notas
p("\n=== H2b/H3. Notas do juiz existentes por condição")
inv = {"rodada_final (juiz padrão, 12 refs, Sonnet; 10 amostras)": "existem para A1, A2, A3, genérico, A1 sem lista; NÃO existem para A3+T, A1+P, A3-SF nem para as deepinfra (A1-D/A2-D/A3-D): "
       "nenhum arquivo rodada_final_juiz_* além de padrao/generico/sem_lista (a1..a10)."}
pil = {}
for nome in ("base", "redator", "ficha", "ficha_rep2", "ficha_rep3", "a1_base", "a2_base"):
    dd = json.loads((b.DADOS / f"temas_teste_juiz_{nome}_pt.json").read_text(encoding="utf-8"))
    pil[nome] = {"n": len(dd), "nota_media": round(float(np.mean([v["nota_geral"] for v in dd.values() if isinstance(v, dict) and v.get("nota_geral") is not None])), 3)}
inv["piloto temas_teste_juiz_* (5 temas × 7 criadores, juiz antigo de 5 dimensões, outros temas; NÃO comparável à rodada final)"] = pil
inv["redator (piloto)"] = "A3_REDATOR_SEM_MOLDE = redator deixa de ser 'de vídeo curto'; NÃO é 'transcrições no redator'. Nenhum arquivo com nota para A3 com transcrições no redator."
OUT["H2b_H3"] = inv
p(json.dumps(inv, ensure_ascii=False, indent=1))
p("  o que existe para A3+T, A1+P, A3-SF (só régua e traços locais): acerto, sobreposição e tamanho constam das tabelas H2/H4/H6; não há nota.")

# ====================================================================== regressões
def design(rows_mask, blocos):
    m = rows_mask
    cols, X = ["const"], [np.ones(m.sum())]
    for cnd in ("A2", "A3"):
        cols.append(cnd); X.append((cond_arr[m] == cnd).astype(float))
    for c in SETE[1:]:
        cols.append("cri_" + C[c]); X.append((cri_arr[m] == c).astype(float))
    for nome, v in blocos:
        cols.append(nome); X.append(np.asarray(v, float)[m])
    return cols, np.column_stack(X)


def ols(y, X):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    res = y - X @ beta
    gl = len(y) - np.linalg.matrix_rank(X)
    sig2 = res @ res / gl
    se = np.sqrt(np.diag(sig2 * np.linalg.pinv(X.T @ X)))
    r2 = 1 - res @ res / ((y - y.mean()) @ (y - y.mean()))
    return beta, se, float(r2)


def logit(y, X, it=60):
    beta = np.zeros(X.shape[1])
    for _ in range(it):
        mu = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
        W = mu * (1 - mu) + 1e-9
        H = X.T @ (X * W[:, None]) + 1e-8 * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - mu))
        beta = beta + step
        if np.max(np.abs(step)) < 1e-9:
            break
    mu = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
    W = mu * (1 - mu) + 1e-9
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ (X * W[:, None]) + 1e-8 * np.eye(X.shape[1]))))
    ll = float(np.sum(y * np.log(mu + 1e-12) + (1 - y) * np.log(1 - mu + 1e-12)))
    return beta, se, ll


def V(f):  # vetor de variável por documento
    return np.array([f(d) for d in ALL], float)


BLOCO = {
    "P: porcentagem, travessão, negrito": [("porcentagem", V(lambda d: float("%" in d["texto"] or " por cento" in d["texto"].lower()))),
                                          ("travessao", V(lambda d: float("—" in d["texto"] or " – " in d["texto"]))),
                                          ("negrito", V(lambda d: float("**" in d["texto"])))],
    "LR: sobreposição reservados (2-5)": [(f"ov_res_{n}", V(lambda d, n=n: d["ov_res"][n])) for n in NS],
    "LL: sobreposição lidos (2-5)": [(f"ov_lid_{n}", V(lambda d, n=n: d["ov_lid"][n])) for n in NS],
    "BO: bordões (2,3,4 por 100 pal.)": [(f"bord{n}_100", V(lambda d, n=n: d["bord_100"][n])) for n in BN],
    "T: distância de tamanho": [("dabs_rel", V(lambda d: d["drel"])), ("dabs_pal_100", V(lambda d: d["dabs"] / 100))],
    "E: estrutura (10 marcas)": [(k, V(lambda d, k=k: d["E"][k])) for k in EK],
    "FR: régua, distância ao pedido do ritmo (+rsp)": [("own_ritmo", own["ritmo"]), ("own_rsp", own[RSP])],
    "FD: régua, palavras, letras, marcas": [("own_palavras", own[FAM4[0]]), ("own_letras", own[FAM4[1]]), ("own_marcas", own[FAM4[3]])],
}
BL = list(BLOCO)
OUT["regressao"] = {}


def rodar(tag, y, mask, kind):
    res = {"alone": {}, "cumulativo": {}}
    cols, X0 = design(mask, [])
    yy = y[mask]
    f0 = ols(yy, X0) if kind != "logit" else logit(yy, X0)
    k3 = cols.index("A3")
    if kind == "logit":
        base = (float(f0[0][k3]), float(f0[1][k3]), f0[2])
    else:
        base = (float(f0[0][k3]), float(f0[1][k3]), f0[2])
    res["base"] = base
    p(f"\n--- {tag}: n={int(mask.sum())}; base (cond + criador): coef A3 = {base[0]:+.3f} (ep {base[1]:.3f}); {'R2' if kind != 'logit' else 'logL'} = {base[2]:.3f}")
    hdr = "    bloco" + " " * 44 + "A3 (ep)           absorve   " + ("R2" if kind != "logit" else "logL")
    p(hdr)

    def um(blocos):
        cols_, X_ = design(mask, blocos)
        f = ols(yy, X_) if kind != "logit" else logit(yy, X_)
        k = cols_.index("A3")
        return cols_, f, float(f[0][k]), float(f[1][k]), f[2]
    p("  (a) cada bloco sozinho sobre a base")
    for bn in BL:
        cols_, f, c3, s3, r2 = um(BLOCO[bn])
        res["alone"][bn] = {"A3": round(c3, 3), "ep": round(s3, 3), "absorve_pct": round(100 * (1 - c3 / base[0]), 1), "r2_ou_logL": round(r2, 4)}
        p(f"    {bn:50s} {c3:+.3f} ({s3:.3f})   {100 * (1 - c3 / base[0]):6.1f}%   {r2:.4f}")
    p("  (b) cumulativo, na ordem dos blocos")
    acc = []
    for bn in BL:
        acc += BLOCO[bn]
        cols_, f, c3, s3, r2 = um(acc)
        res["cumulativo"][bn] = {"A3": round(c3, 3), "ep": round(s3, 3), "absorve_pct": round(100 * (1 - c3 / base[0]), 1), "r2_ou_logL": round(r2, 4)}
        p(f"    + {bn:48s} {c3:+.3f} ({s3:.3f})   {100 * (1 - c3 / base[0]):6.1f}%   {r2:.4f}")
    # tudo menos a régua; e só régua
    sem_reg = [x for bn in BL if not bn.startswith("F") for x in BLOCO[bn]]
    cols_, f, c3, s3, r2 = um(sem_reg)
    res["tudo_menos_regua"] = {"A3": round(c3, 3), "ep": round(s3, 3), "absorve_pct": round(100 * (1 - c3 / base[0]), 1), "r2_ou_logL": round(r2, 4)}
    p(f"  tudo menos os blocos da régua: {c3:+.3f} ({s3:.3f})  absorve {100 * (1 - c3 / base[0]):.1f}%  {r2:.4f}")
    # coeficientes do modelo completo (sem criador)
    cols_, f, c3, s3, r2 = um([x for bn in BL for x in BLOCO[bn]])
    res["modelo_completo_coefs"] = {c: [round(float(bb), 3), round(float(ss), 3)] for c, bb, ss in zip(cols_, f[0], f[1]) if not c.startswith("cri_")}
    p(f"  modelo completo, coeficientes (ep):", res["modelo_completo_coefs"])
    OUT["regressao"][tag] = res


m_nota = np.isin(cond_arr, ["A1", "A2", "A3"]) & ~np.isnan(nota)
m_reg = np.isin(cond_arr, ["A1", "A2", "A3"])
p("\n=== REGRESSÕES (A1, A2, A3 da rodada final; referência = A1; criador como efeito fixo)")
cols, X0 = design(m_nota, [])
b0 = ols(nota[m_nota], X0)
p(f"conferência com o 186: coef A3 = {b0[0][cols.index('A3')]:+.3f} (ep {b0[1][cols.index('A3')]:.3f}), A2 = {b0[0][cols.index('A2')]:+.3f}; n = {int(m_nota.sum())}")
OUT["conferencia_186"] = {"A3": round(float(b0[0][cols.index("A3")]), 3), "ep": round(float(b0[1][cols.index("A3")]), 3)}
rodar("NOTA DO JUIZ (OLS)", np.nan_to_num(nota), m_nota, "ols")
rodar("ACERTO DA RÉGUA, probabilidade linear (OLS)", acerto, m_reg, "ols")
rodar("ACERTO DA RÉGUA, logística (coef em log-odds)", acerto, m_reg, "logit")

# ---------------------------------------------------------------- correlação das variáveis com a nota
p("\n=== Correlação com a nota (dentro de A1+A2+A3): bruta e parcial (tirando condição + criador)")
cols, Xb = design(m_nota, [])
yy = nota[m_nota]
ry = yy - Xb @ np.linalg.lstsq(Xb, yy, rcond=None)[0]
OUT["correlacao_nota"] = {}
var_simples = {"ov_res_2": V(lambda d: d["ov_res"][2]), "ov_res_3": V(lambda d: d["ov_res"][3]), "ov_res_4": V(lambda d: d["ov_res"][4]),
               "ov_res_5": V(lambda d: d["ov_res"][5]), "ov_lid_2": V(lambda d: d["ov_lid"][2]), "ov_lid_3": V(lambda d: d["ov_lid"][3]),
               "ov_lid_4": V(lambda d: d["ov_lid"][4]), "ov_lid_5": V(lambda d: d["ov_lid"][5]), "bord_tot_100": V(lambda d: d["bord_tot_100"]),
               "dabs_rel": V(lambda d: d["drel"]), "pal": V(lambda d: d["pal"]), "porcentagem": BLOCO[BL[0]][0][1],
               **{k: V(lambda d, k=k: d["E"][k]) for k in EK}, **{"own_" + NOME[f]: own[f] for f in fl}}
for k, v in var_simples.items():
    x = v[m_nota]
    if x.std() < 1e-12:
        continue
    rx = x - Xb @ np.linalg.lstsq(Xb, x, rcond=None)[0]
    OUT["correlacao_nota"][k] = {"bruta": round(float(np.corrcoef(x, yy)[0, 1]), 3), "parcial": round(float(np.corrcoef(rx, ry)[0, 1]), 3)}
    p(f"    {k:14s} bruta {OUT['correlacao_nota'][k]['bruta']:+.3f}  parcial {OUT['correlacao_nota'][k]['parcial']:+.3f}")

# nota média por condição (conferência) e acerto
p("\n=== Conferência: nota média e acerto por condição (rodada final)")
OUT["conferencia"] = {c: {"nota": round(float(np.nanmean(nota[cond_arr == c])), 3) if (cond_arr == c).any() and not np.all(np.isnan(nota[cond_arr == c])) else None,
                          "acerto_pct": round(100 * mcond(acerto, c), 1), "n": int((cond_arr == c).sum())} for c in CONDS}
for c, v in OUT["conferencia"].items():
    p(f"    {c:13s}", v)
p("    A3 − A1 acerto (média por criador, pp):", round(100 * par("A1", "A3", acerto), 2), "| pooled:", round(100 * (mcond(acerto, "A3") - mcond(acerto, "A1")), 2))

b.salvar("190_a6_etapa1", OUT, LOG)
