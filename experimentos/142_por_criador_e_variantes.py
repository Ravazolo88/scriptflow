"""12/11 (revisão interna, itens 2 e 3: [C1] e [C2]). Sem API, só dados que já existem. Exploratório (posterior
aos dados da rodada final).

[C1] Unidade de análise = criador. Para a régua v2 e para o juiz cego:
  - tabela 7 criadores × (vídeo real, A1, A2, A3, Genérico, A1 sem lista). Na régua, "real" é o acerto nos 84 lidos
    (12 por criador, perfil nos 104 de referência) e, ao lado, nos 104 de referência com deixa-um-de-fora. No juiz
    não há nota de vídeo real na rodada final; a coluna vem do script 133 (mesma configuração: 12 referências, nota e
    justificativa), com só 2 vídeos do próprio criador fora das referências e 2 de outro criador, por criador;
  - A3 − A1, A3 − A2, A2 − A1 (e A1 − Genérico, A1 − A1 sem lista): diferença por criador, quantos dos 7 têm o
    mesmo sinal, faixa de 95% reamostrando CRIADORES (7 unidades), reamostrando criadores e, dentro de cada um, os
    6 temas, e (para comparar com a F1) reamostrando os 42 pares criador × tema; efeito de tirar um criador de cada vez;
  - parcela de cada família na margem da régua (como no 136: margem = soma no concorrente mais perto − soma no
    criador pedido, cada família dividida pela escala), A3 − A1 e A3 − A2, por criador e com as mesmas faixas.
[C2] As 15 combinações das 4 famílias: acerto nos 84 lidos, nos 104 (deixa-um-de-fora) e na rodada final (A1, A2,
  A3, Genérico, A1 sem lista), com A3 − A1 e A3 − A2 por criador. Marca em quais a A3 fica à frente das duas e o que
  essas combinações têm em comum.
Perfil, escala e famílias iguais aos do 135 e 136 (119_assunto_obediencia.py). Confere a régua v2 contra o 134.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/142_por_criador_e_variantes.py
Saída: dados/142_por_criador_e_variantes_pt.json"""
import collections, importlib.util, itertools, json, pathlib, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2])  # palavras, letras, ritmo, marcas de fala
SETE, IDX = m.SETE, m.IDX
DD = EXP / "dados"
rng = np.random.default_rng(20261112)
B = 10000

# ------------------------------------------------------------------ régua: perfil nos 104, escala nos 84 lidos
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
DN = {f: np.zeros((len(NV), 7)) for f in FAMS}
for i, d in enumerate(NV):
    aj, y = m.ajustar(FAMS, [x for j, x in enumerate(NV) if j != i])
    for f in FAMS:
        DN[f][i] = m.dist_familia(aj, y, f, [d])[0]
print(f"lidos {len(VIS)} | referência {len(NV)} | escala {ESC}", flush=True)

# ------------------------------------------------------------------ roteiros da rodada final
GRUPOS = ["A1", "A2", "A3", "Genérico", "A1 sem lista"]
COND = {"padrao": ("A1", "A2", "A3"), "generico": ("A1",), "sem_lista": ("A1",)}
NOME = {"generico": "Genérico", "sem_lista": "A1 sem lista"}
itens134 = {(i["grupo"], int(i["amostra"]), i["criador"], i["tema"]): i
            for i in json.loads((DD / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))}
ROT = []
for cond, arqs in COND.items():
    for k in range(1, 11):
        for r in json.loads((DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in arqs and (r.get("roteiro") or "").strip():
                d = m.prep(r["roteiro"], r["criador"])
                d.update(grupo=NOME.get(cond, r["arq"]), amostra=k, tema=r["tema_id"])
                ROT.append(d)
TEMAS = sorted({d["tema"] for d in ROT})
DG = {f: m.dist_familia(AJ, Y, f, ROT) for f in FAMS}
NR = {f: DG[f] / ESC[f] for f in FAMS}
pedido = np.array([IDX[d["criador"]] for d in ROT])
GR = np.array([d["grupo"] for d in ROT])
CR = np.array([d["criador"] for d in ROT])
TE = np.array([d["tema"] for d in ROT])


def acerto(D, docs, fs):
    """Acerto (0/1) por texto com a soma das famílias fs, cada uma dividida pela escala."""
    tot = sum(D[f] / ESC[f] for f in fs)
    return (tot.argmin(1) == np.array([IDX[d["criador"]] for d in docs])).astype(float)


# margem por família (igual ao 136): concorrente = outro criador de menor soma na v2 completa
TOT = sum(NR[f] for f in FAMS)
ii = np.arange(len(ROT))
T2 = TOT.copy(); T2[ii, pedido] = np.inf
rival = T2.argmin(1)
MARG = {f: NR[f][ii, rival] - NR[f][ii, pedido] for f in FAMS}
MARG["total"] = TOT[ii, rival] - TOT[ii, pedido]
AC_V2 = acerto(DG, ROT, FAMS)
JUIZ = np.full(len(ROT), np.nan)
casados, iguais = 0, 0
for i, d in enumerate(ROT):
    it = itens134.get((d["grupo"], d["amostra"], d["criador"], d["tema"]))
    if it:
        casados += 1; iguais += int(bool(it["regua"]) == bool(AC_V2[i]))
        if it.get("juiz") is not None:
            JUIZ[i] = float(it["juiz"])
out = {"escala": ESC, "n_roteiros": dict(collections.Counter(GR.tolist())), "temas": TEMAS,
       "conferencia_com_134": {"casados": casados, "mesmo_acerto_pct": round(100 * iguais / max(casados, 1), 2)}}
print(out["conferencia_com_134"], out["n_roteiros"], flush=True)


# ------------------------------------------------------------------ ferramentas
def matriz(g, valor):
    """7 criadores × 6 temas: média das amostras do grupo g em cada par (NaN se vazio)."""
    M = np.full((7, len(TEMAS)), np.nan)
    for a, c in enumerate(SETE):
        for b, t in enumerate(TEMAS):
            sel = (GR == g) & (CR == c) & (TE == t) & ~np.isnan(valor)
            if sel.any():
                M[a, b] = valor[sel].mean()
    return M


def r2(x, n=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def resumo(Dm, n=3):
    """Dm: 7 × 6 diferenças por par (x − y). Média, por criador, sinais, três faixas e tirar um criador."""
    pc = np.nanmean(Dm, axis=1)                                   # por criador (média dos 6 temas)
    pc = np.where(np.abs(pc) < 1e-9, 0.0, pc)                     # empate exato não conta como sinal
    bs_c = pc[rng.integers(0, 7, (B, 7))].mean(1)                 # (a) criadores
    cs = rng.integers(0, 7, (B, 7)); ts = rng.integers(0, Dm.shape[1], (B, 7, Dm.shape[1]))
    bs_ct = np.nanmean(Dm[cs[..., None], ts], axis=(1, 2))        # (b) criadores e, dentro, temas
    v = Dm.ravel(); v = v[~np.isnan(v)]
    bs_p = v[rng.integers(0, len(v), (B, len(v)))].mean(1)        # (c) pares criador × tema (como na F1)
    tir = {c: np.delete(pc, i).mean() for i, c in enumerate(SETE)}
    fx = lambda b: [r2(np.percentile(b, 2.5), n), r2(np.percentile(b, 97.5), n)]
    return {"media_dos_7": r2(pc.mean(), n), "por_criador": {c: r2(x, n) for c, x in zip(SETE, pc)},
            "criadores_positivo": int((pc > 0).sum()), "criadores_negativo": int((pc < 0).sum()),
            "criadores_empate": int((pc == 0).sum()),
            "faixa95_criadores": fx(bs_c), "faixa95_criadores_e_temas": fx(bs_ct), "faixa95_pares_42": fx(bs_p),
            "tirando_um_criador": {c: r2(x, n) for c, x in tir.items()},
            "tirando_um_min_max": [r2(min(tir.values()), n), r2(max(tir.values()), n)]}


COMPS = [("A3", "A1"), ("A3", "A2"), ("A2", "A1"), ("A1", "Genérico"), ("A1", "A1 sem lista")]

# ------------------------------------------------------------------ [C1] régua por criador
ac_vis = acerto(DV, VIS, FAMS); ac_nv = acerto(DN, NV, FAMS)
tab_r = {}
for c in SETE:
    tab_r[c] = {"real 84 lidos (12)": r2(100 * ac_vis[[d["criador"] == c for d in VIS]].mean(), 1),
                "real 104 referência (deixa um de fora)": r2(100 * ac_nv[[d["criador"] == c for d in NV]].mean(), 1),
                **{g: r2(100 * AC_V2[(GR == g) & (CR == c)].mean(), 1) for g in GRUPOS}}
tab_r["Total"] = {"real 84 lidos (12)": r2(100 * ac_vis.mean(), 1), "real 104 referência (deixa um de fora)": r2(100 * ac_nv.mean(), 1),
                  **{g: r2(100 * AC_V2[GR == g].mean(), 1) for g in GRUPOS}}
MAT_R = {g: matriz(g, 100 * AC_V2) for g in GRUPOS}
C1R = {"tabela_acerto_pct": tab_r, "comparacoes_pontos": {f"{x} − {y}": resumo(MAT_R[x] - MAT_R[y], 1) for x, y in COMPS}}

# ------------------------------------------------------------------ [C1] juiz por criador
j133 = json.loads((DD / "133_testes_juiz_pt.json").read_text(encoding="utf-8"))
def nota133(tipo, c):
    vs = []
    for k, v in j133.items():
        p = k.split("|")
        if p[:3] == ["12", "nota_just", "1"] and p[3] == tipo and p[4] == c and isinstance(v, dict) and v.get("nota_geral") is not None:
            vs.append(float(v["nota_geral"]))
    return vs
tab_j = {}
for c in SETE:
    pr, ou = nota133("real_proprio", c), nota133("real_outro", c)
    tab_j[c] = {"real próprio (133, n)": [r2(np.mean(pr), 2) if pr else None, len(pr)],
                "real de outro criador (133, n)": [r2(np.mean(ou), 2) if ou else None, len(ou)],
                **{g: r2(np.nanmean(JUIZ[(GR == g) & (CR == c)]), 2) for g in GRUPOS}}
todos_pr = [x for c in SETE for x in nota133("real_proprio", c)]; todos_ou = [x for c in SETE for x in nota133("real_outro", c)]
tab_j["Total"] = {"real próprio (133, n)": [r2(np.mean(todos_pr), 2), len(todos_pr)],
                  "real de outro criador (133, n)": [r2(np.mean(todos_ou), 2), len(todos_ou)],
                  **{g: r2(np.nanmean(JUIZ[GR == g]), 2) for g in GRUPOS}}
MAT_J = {g: matriz(g, JUIZ) for g in GRUPOS}
C1J = {"tabela_nota_media": tab_j, "comparacoes_nota": {f"{x} − {y}": resumo(MAT_J[x] - MAT_J[y], 3) for x, y in COMPS},
       "sem_nota": int(np.isnan(JUIZ).sum())}

# ------------------------------------------------------------------ [C1] parcela de cada família na margem, por criador
C1F = {}
for x, y in (("A3", "A1"), ("A3", "A2")):
    C1F[f"{x} − {y}"] = {f: resumo(matriz(x, MARG[f]) - matriz(y, MARG[f]), 3) for f in FAMS + ["total"]}
C1F["margem_media_por_criador"] = {f: {c: {g: r2(MARG[f][(GR == g) & (CR == c)].mean(), 3) for g in ("A1", "A2", "A3")}
                                       for c in SETE} for f in ("ritmo", "total")}
out["C1_regua"] = C1R; out["C1_juiz"] = C1J; out["C1_margem_por_familia"] = C1F

# ------------------------------------------------------------------ [C2] 15 combinações
C2 = []
vis_v2, nv_v2 = ac_vis, ac_nv


def dif_videos(a, b):
    """b − a (pontos) nos mesmos vídeos, faixa de 95% reamostrando vídeos."""
    d = 100 * (b - a)
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return [r2(d.mean(), 1), r2(np.percentile(bs, 2.5), 1), r2(np.percentile(bs, 97.5), 1)]


for k in range(1, 5):
    for fs in itertools.combinations(FAMS, k):
        av, an, ar = acerto(DV, VIS, fs), acerto(DN, NV, fs), acerto(DG, ROT, fs)
        lin = {"familias": list(fs), "tem_ritmo": "ritmo" in fs,
               "lidos_84_pct": r2(100 * av.mean(), 1), "referencia_104_pct": r2(100 * an.mean(), 1),
               "lidos_menos_v2": dif_videos(vis_v2, av), "referencia_menos_v2": dif_videos(nv_v2, an),
               **{g: r2(100 * ar[GR == g].mean(), 1) for g in GRUPOS}}
        mats = {g: matriz(g, 100 * ar) for g in ("A1", "A2", "A3")}
        for x, y in (("A3", "A1"), ("A3", "A2"), ("A2", "A1")):
            rs = resumo(mats[x] - mats[y], 1)
            lin[f"{x} − {y}"] = {kk: rs[kk] for kk in ("media_dos_7", "criadores_positivo", "criadores_negativo", "criadores_empate",
                                                       "faixa95_criadores", "faixa95_criadores_e_temas")}
        ordem = sorted(("A1", "A2", "A3"), key=lambda g: -lin[g])
        lin["ordem"] = " > ".join(ordem)
        lin["A3_a_frente_das_duas"] = lin["A3"] > lin["A1"] and lin["A3"] > lin["A2"]
        C2.append(lin)
fr = [l for l in C2 if l["A3_a_frente_das_duas"]]
nfr = [l for l in C2 if not l["A3_a_frente_das_duas"]]
comuns = sorted(set.intersection(*[set(l["familias"]) for l in fr])) if fr else []
out["C2_combinacoes"] = C2
out["C2_resumo"] = {
    "A3_a_frente_das_duas": [" + ".join(l["familias"]) for l in fr],
    "familias_em_todas_essas": comuns,
    "combinacoes_com_ritmo_e_A3_a_frente": f"{sum(l['tem_ritmo'] for l in fr)} de {sum(l['tem_ritmo'] for l in C2)}",
    "combinacoes_sem_ritmo_e_A3_a_frente": f"{sum(not l['tem_ritmo'] for l in fr)} de {sum(not l['tem_ritmo'] for l in C2)}",
    "A1_primeira": [" + ".join(l["familias"]) for l in C2 if l["ordem"].startswith("A1")],
    "A2_primeira": [" + ".join(l["familias"]) for l in C2 if l["ordem"].startswith("A2")],
    "A3_frente_A1_faixa_criadores_e_temas_acima_de_zero": [" + ".join(l["familias"]) for l in C2
                                                           if l["A3 − A1"]["faixa95_criadores_e_temas"][0] > 0],
    "A3_frente_A1_em_7_de_7_criadores": [" + ".join(l["familias"]) for l in C2 if l["A3 − A1"]["criadores_positivo"] == 7],
}
# conferência com o 130 (vídeos reais; mesma régua)
try:
    o130 = {" + ".join(l["familias"]): l for l in json.loads((DD / "130_ablacao_regua_mp3_pt.json").read_text(encoding="utf-8"))["combinacoes"]}
    out["conferencia_com_130"] = {"maior_diferenca_lidos": max(abs(o130[" + ".join(l["familias"])]["lidos"]["acerto"] - l["lidos_84_pct"]) for l in C2),
                                  "maior_diferenca_104": max(abs(o130[" + ".join(l["familias"])]["nunca_vistos"]["acerto"] - l["referencia_104_pct"]) for l in C2)}
except Exception as e:  # noqa: BLE001
    out["conferencia_com_130"] = f"não conferido: {e}"

(DD / "142_por_criador_e_variantes_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

# ------------------------------------------------------------------ resumo na tela
print("\n[C1] régua, acerto por criador (%)")
cols = ["real 84 lidos (12)", "real 104 referência (deixa um de fora)"] + GRUPOS
print(f"{'criador':16s} " + " ".join(f"{c[:10]:>10s}" for c in cols))
for c, l in tab_r.items():
    print(f"{c:16s} " + " ".join(f"{l[k]:10.1f}" for k in cols))
print("\n[C1] juiz, nota média por criador")
for c, l in tab_j.items():
    print(f"{c:16s} próprio {l['real próprio (133, n)']} outro {l['real de outro criador (133, n)']} " + " ".join(f"{g} {l[g]}" for g in GRUPOS))
for nome, bloco in (("régua (pontos)", C1R["comparacoes_pontos"]), ("juiz (nota)", C1J["comparacoes_nota"])):
    for k, rs in bloco.items():
        print(f"{nome} {k}: média {rs['media_dos_7']} | + {rs['criadores_positivo']}/7 − {rs['criadores_negativo']}/7 | "
              f"faixa criadores {rs['faixa95_criadores']} | criadores+temas {rs['faixa95_criadores_e_temas']} | pares {rs['faixa95_pares_42']} | "
              f"tirando um {rs['tirando_um_min_max']}")
        print("    por criador", rs["por_criador"])
for k in ("A3 − A1", "A3 − A2"):
    for f in FAMS + ["total"]:
        rs = C1F[k][f]
        print(f"margem {k} {f}: {rs['media_dos_7']} | + {rs['criadores_positivo']}/7 | criadores {rs['faixa95_criadores']} | "
              f"criadores+temas {rs['faixa95_criadores_e_temas']} | pares {rs['faixa95_pares_42']} | tirando um {rs['tirando_um_min_max']}")
print("\n[C2] 15 combinações")
for l in sorted(C2, key=lambda l: -l["lidos_84_pct"]):
    print(f"{' + '.join(l['familias']):42s} lidos {l['lidos_84_pct']:5.1f} ref {l['referencia_104_pct']:5.1f} | "
          f"A1 {l['A1']:5.1f} A2 {l['A2']:5.1f} A3 {l['A3']:5.1f} Gen {l['Genérico']:5.1f} SL {l['A1 sem lista']:5.1f} | "
          f"A3−A1 {l['A3 − A1']['media_dos_7']:+5.1f} ({l['A3 − A1']['criadores_positivo']}/7) {l['A3 − A1']['faixa95_criadores_e_temas']} | {l['ordem']}")
print(json.dumps(out["C2_resumo"], ensure_ascii=False, indent=1))
print("conferência 130:", out["conferencia_com_130"])
