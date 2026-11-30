"""12/11 (reunião de 11/11, ponto 2, frente F1): por que a régua v2 favorece a A3? Sem API, só dados que já existem.

Perguntas:
  1. Margem por família. Para cada roteiro da rodada final, as 4 distâncias de família (palavras, letras, ritmo,
     marcas de fala) ao criador PEDIDO e ao concorrente mais perto (o outro criador de menor soma), cada uma
     dividida pela escala da régua (mediana, nos 84 lidos, da distância de cada vídeo ao próprio criador).
     Margem = soma no concorrente − soma no pedido (> 0 = acerto). Ela se decompõe exatamente por família.
     A3 × A1 e A3 × A2: média e faixa de 95% por reamostragem dos 42 pares criador × tema (média das 10 amostras
     de cada par). Também: acerto com cada família sozinha e sem cada família.
  2. Distância ao criador pedido, por família e arquitetura, contra a dos vídeos reais ao próprio criador
     (84 lidos, fora do perfil; e 104 nunca vistos, deixando um de fora). "Mais perto que o vídeo real".
  3. Hipótese da ficha de estilo: marcas de fala por 100 palavras e medidas de ritmo (palavras por frase,
     proporção de frases curtas, alternância, vírgulas) nos roteiros e nos vídeos reais do mesmo criador.
     Nível acertado, exagerado ou aquém ("fração do caminho" da média dos 7 até o nível do criador).
  4. Hipótese da pesquisa: A2 e A3 recebem a mesma pesquisa congelada (101_rodada_final.py, pesq[k]["pesquisa"]);
     a A1 não pesquisa. Números e datas por 100 palavras em cada grupo e nos vídeos reais.
  Extra exploratório: nota do juiz por faixa de marcas de fala; palavras de "exagero" nas justificativas.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/136_regua_por_que_a3.py
Saída: dados/136_regua_por_que_a3_pt.json"""
import collections, importlib.util, json, pathlib, re, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
ex = m.ex
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = m.SETE, m.IDX
DD = EXP / "dados"
rng = np.random.default_rng(20261112)
B = 5000

# ------------------------------------------------------------------ régua (igual à do 135)
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}


def loo(base):
    D = {f: np.zeros((len(base), 7)) for f in FAMS}
    for i, d in enumerate(base):
        aj, y = m.ajustar(FAMS, [x for j, x in enumerate(base) if j != i])
        for f in FAMS:
            D[f][i] = m.dist_familia(aj, y, f, [d])[0]
    return D


DN = loo(NV)

# ------------------------------------------------------------------ roteiros
GRUPOS = ["A1", "A2", "A3", "A1 sem lista", "Genérico"]
COND = {"padrao": ("A1", "A2", "A3"), "generico": ("A1",), "sem_lista": ("A1",)}
NOME = {"generico": "Genérico", "sem_lista": "A1 sem lista"}
itens134 = {(i["grupo"], int(i["amostra"]), i["criador"], i["tema"]): i
            for i in json.loads((DD / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))}
ROT = []
for cond, arqs in COND.items():
    for k in range(1, 11):
        for r in json.loads((DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in arqs and (r.get("roteiro") or "").strip():
                g = NOME.get(cond, r["arq"])
                d = m.prep(r["roteiro"], r["criador"])
                d.update(grupo=g, amostra=k, tema=r["tema_id"])
                ROT.append(d)
DG = {f: m.dist_familia(AJ, Y, f, ROT) for f in FAMS}
N = {f: DG[f] / ESC[f] for f in FAMS}  # distâncias divididas pela escala, roteiros × 7
TOT = sum(N[f] for f in FAMS)
pedido = np.array([IDX[d["criador"]] for d in ROT])
ii = np.arange(len(ROT))
T2 = TOT.copy(); T2[ii, pedido] = np.inf
rival = T2.argmin(1)
for f in FAMS:
    for i, d in enumerate(ROT):
        d[f"own_{f}"] = float(N[f][i, pedido[i]])
        d[f"riv_{f}"] = float(N[f][i, rival[i]])
        d[f"marg_{f}"] = d[f"riv_{f}"] - d[f"own_{f}"]
for i, d in enumerate(ROT):
    d["marg"] = float(TOT[i, rival[i]] - TOT[i, pedido[i]])
    d["acerto"] = bool(d["marg"] > 0)
    d["atrib"] = SETE[int(TOT[i].argmin())]
    it = itens134.get((d["grupo"], d["amostra"], d["criador"], d["tema"]))
    d["it"] = it

# conferência com o 134 (a régua oficial)
conf = [(d["atrib"] == d["it"]["atribuido"]) for d in ROT if d["it"]]
out = {"escala": ESC, "n_roteiros": dict(collections.Counter(d["grupo"] for d in ROT)),
       "conferencia_com_134": {"casados": len(conf), "mesmo_atribuido_pct": round(100 * np.mean(conf), 2)}}


def media(xs):
    return round(float(np.mean(xs)), 4) if len(xs) else None


def por_grupo(chave, grupos=GRUPOS):
    return {g: media([d[chave] for d in ROT if d["grupo"] == g]) for g in grupos}


PARES = [(c, t) for c in SETE for t in sorted({d["tema"] for d in ROT})]


def media_par(g, valor):
    """valor(d) médio por par criador × tema (média das amostras)."""
    acc = collections.defaultdict(list)
    for d in ROT:
        if d["grupo"] == g:
            acc[(d["criador"], d["tema"])].append(valor(d))
    return np.array([np.mean(acc[p]) for p in PARES])


def pareada(a, b):
    """b − a, pares criador × tema, faixa de 95% por reamostragem dos pares."""
    dif = b - a
    bs = dif[rng.integers(0, len(dif), (B, len(dif)))].mean(1)
    return {"dif": round(float(dif.mean()), 4), "faixa95": [round(float(np.percentile(bs, 2.5)), 4),
                                                           round(float(np.percentile(bs, 97.5)), 4)], "n_pares": len(dif)}


# ------------------------------------------------------------------ 1. margem por família
P1 = {"acerto_pct": {g: round(100 * np.mean([d["acerto"] for d in ROT if d["grupo"] == g]), 1) for g in GRUPOS},
      "margem_media": {g: {"total": media([d["marg"] for d in ROT if d["grupo"] == g]),
                           **{f: media([d[f"marg_{f}"] for d in ROT if d["grupo"] == g]) for f in FAMS}} for g in GRUPOS},
      "comparacoes": {}}
for a, b in (("A1", "A3"), ("A2", "A3"), ("A2", "A1"), ("A1 sem lista", "A1")):
    comp = {"total": pareada(media_par(a, lambda d: d["marg"]), media_par(b, lambda d: d["marg"]))}
    for f in FAMS:
        comp[f] = {"margem": pareada(media_par(a, lambda d, f=f: d[f"marg_{f}"]), media_par(b, lambda d, f=f: d[f"marg_{f}"])),
                   # a margem da família = (concorrente) − (pedido); separa as duas pontas
                   "dist_ao_pedido": pareada(media_par(a, lambda d, f=f: d[f"own_{f}"]), media_par(b, lambda d, f=f: d[f"own_{f}"])),
                   "dist_ao_concorrente": pareada(media_par(a, lambda d, f=f: d[f"riv_{f}"]), media_par(b, lambda d, f=f: d[f"riv_{f}"]))}
    tot = comp["total"]["dif"]
    comp["parcela_da_diferenca_pct"] = {f: round(100 * comp[f]["margem"]["dif"] / tot, 1) if abs(tot) > 1e-9 else None for f in FAMS}
    comp["acerto"] = pareada(media_par(a, lambda d: 100 * d["acerto"]), media_par(b, lambda d: 100 * d["acerto"]))
    P1["comparacoes"][f"{b} − {a}"] = comp


def acerto_com(fs, grupo):
    idx = [i for i, d in enumerate(ROT) if d["grupo"] == grupo]
    tot = sum(N[f][idx] for f in fs)
    return round(100 * float(np.mean([SETE[int(j)] == ROT[i]["criador"] for j, i in zip(tot.argmin(1), idx)])), 1)


P1["por_criador"] = {c: {g: {"acerto_pct": round(100 * float(np.mean([d["acerto"] for d in ROT if d["grupo"] == g and d["criador"] == c])), 1),
                             "margem_ritmo": media([d["marg_ritmo"] for d in ROT if d["grupo"] == g and d["criador"] == c])}
                         for g in ("A1", "A2", "A3")} for c in SETE}
P1["acerto_so_uma_familia"] ={f: {g: acerto_com([f], g) for g in GRUPOS} for f in FAMS}
P1["acerto_sem_uma_familia"] = {f: {g: acerto_com([x for x in FAMS if x != f], g) for g in GRUPOS} for f in FAMS}
P1["acerto_sem_escala"] = {g: round(100 * float(np.mean([SETE[int(j)] == d["criador"] for j, d in zip(
    sum(DG[f] for f in FAMS)[[i for i, d in enumerate(ROT) if d["grupo"] == g]].argmin(1), [d for d in ROT if d["grupo"] == g])])), 1)
    for g in GRUPOS}
# ritmo: a distância euclidiana ao quadrado se reparte por traço; A3 − A1 no quadrado da distância ao pedido
t_r, z_r, ztr_r = AJ["ritmo"]
cen_r = np.vstack([ztr_r[Y == c].mean(0) for c in SETE])
nomes_r = [k for k in sorted(ROT[0]["F"]) if ex.GRUPOS["ritmo"](k)]
sd_ok = np.vstack([t_r(d) for d in NV]).std(0) > 1e-9
nomes_r = [n for n, ok in zip(nomes_r, sd_ok) if ok]
Zr = z_r(np.vstack([t_r(d) for d in ROT]))
sq = (Zr - cen_r[pedido]) ** 2  # roteiros × traços
Zv = z_r(np.vstack([t_r(d) for d in VIS]))
sqv = (Zv - cen_r[[IDX[d["criador"]] for d in VIS]]) ** 2
P1["ritmo_por_traco_dist2_ao_pedido"] = {n: {**{g: round(float(sq[[i for i, d in enumerate(ROT) if d["grupo"] == g], j].mean()), 3)
                                               for g in GRUPOS}, "84 lidos": round(float(sqv[:, j].mean()), 3)}
                                         for j, n in enumerate(nomes_r)}
out["1_margem_por_familia"] = P1

# ------------------------------------------------------------------ 2. distância ao pedido × vídeo real
P2 = {}
for f in FAMS:
    lid = DV[f][np.arange(len(VIS)), [IDX[d["criador"]] for d in VIS]] / ESC[f]
    nv = DN[f][np.arange(len(NV)), [IDX[d["criador"]] for d in NV]] / ESC[f]
    linha = {"84 lidos": {"mediana": round(float(np.median(lid)), 3), "media": round(float(lid.mean()), 3)},
             "104 nunca vistos (deixa um de fora)": {"mediana": round(float(np.median(nv)), 3), "media": round(float(nv.mean()), 3)}}
    for g in GRUPOS:
        v = np.array([d[f"own_{f}"] for d in ROT if d["grupo"] == g])
        linha[g] = {"mediana": round(float(np.median(v)), 3), "media": round(float(v.mean()), 3),
                    "pct_mais_perto_que_mediana_dos_lidos": round(100 * float(np.mean(v < np.median(lid))), 1)}
    P2[f] = linha
# por criador (só a família ritmo e marcas, A1/A2/A3 e lidos)
P2["por_criador"] = {f: {c: {**{g: round(float(np.median([d[f"own_{f}"] for d in ROT if d["grupo"] == g and d["criador"] == c])), 3)
                                for g in ("A1", "A2", "A3")},
                             "84 lidos": round(float(np.median([DV[f][i, IDX[c]] / ESC[f] for i, d in enumerate(VIS) if d["criador"] == c])), 3)}
                         for c in SETE} for f in FAMS}
out["2_distancia_ao_pedido"] = P2

# ------------------------------------------------------------------ 3. marcas e ritmo: nível do real × gerado
EXT = set("""dois duas tres quatro cinco seis sete oito nove dez onze doze treze quatorze catorze quinze dezesseis
dezessete dezoito dezenove vinte trinta quarenta cinquenta sessenta setenta oitenta noventa cem cento duzentos
duzentas trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos mil milhao milhoes bilhao
bilhoes trilhao trilhoes metade dobro triplo""".split())
MESES = set("janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split())
RE_NUM = re.compile(r"\d+(?:[.,]\d+)*")
RE_ANO = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")


def medidas(d):
    F, ws = d["F"], d["ws"]
    n = max(len(ws), 1)
    alg = RE_NUM.findall(d["texto"])
    return {"palavras": len(ws),
            "marcas_100": sum(v for k, v in F.items() if k.startswith("fala_")),
            "pal_por_frase": F["ritmo_pal_sentenca"], "prop_frases_curtas": F["ritmo_prop_curta"],
            "alternancia": F["ritmo_rajada"], "virgulas_100": F["ritmo_densidade_virgula"],
            "prop_inicio_conjuncao": F["ritmo_prop_conjuncao"],
            "algarismos_100": 100 * len(alg) / n,
            "numeros_extenso_100": 100 * (sum(w in EXT for w in ws) + " ".join(ws).count("por cento")) / n,
            "datas_100": 100 * (len(RE_ANO.findall(d["texto"])) + sum(w in MESES for w in ws) + ws.count("seculo")) / n}


for d in R + ROT:
    d["M"] = medidas(d)
    d["M"]["numeros_e_datas_100"] = d["M"]["algarismos_100"] + d["M"]["numeros_extenso_100"] + d["M"]["datas_100"]
MED = list(R[0]["M"])
real_c = {k: {c: float(np.mean([d["M"][k] for d in R if d["criador"] == c])) for c in SETE} for k in MED}
real_vis_c = {k: {c: float(np.mean([d["M"][k] for d in VIS if d["criador"] == c])) for c in SETE} for k in MED}
P3 = {"nivel_medio": {}, "fracao_do_caminho": {}, "desvio_absoluto_do_real": {}, "por_criador": {}}
for k in MED:
    linha = {"reais 188 (média dos 7 criadores)": round(float(np.mean(list(real_c[k].values()))), 3),
             "84 lidos (média dos 7)": round(float(np.mean(list(real_vis_c[k].values()))), 3)}
    for g in GRUPOS:
        linha[g] = round(float(np.mean([d["M"][k] for d in ROT if d["grupo"] == g])), 3)
    P3["nivel_medio"][k] = linha
    gmed = float(np.mean(list(real_c[k].values())))
    # fração do caminho: (gerado_c − média dos 7 reais) / (real_c − média dos 7 reais). 1 = acerta o nível; > 1 exagera
    fc = {}
    for g in ("A1", "A2", "A3"):
        fr = {}
        for c in SETE:
            den = real_c[k][c] - gmed
            x = float(np.mean([d["M"][k] for d in ROT if d["grupo"] == g and d["criador"] == c]))
            fr[c] = round((x - gmed) / den, 2) if abs(den) > 1e-9 else None
        fc[g] = fr
    P3["fracao_do_caminho"][k] = fc
    # desvio absoluto do nível do criador, por par criador × tema; A3 − A1 e A3 − A2 (negativo = A3 mais perto do real)
    dev = {g: media_par(g, lambda d, k=k: d["M"][k]) for g in GRUPOS}
    ref = np.array([real_c[k][c] for c, _ in PARES])
    P3["desvio_absoluto_do_real"][k] = {
        **{g: round(float(np.abs(dev[g] - ref).mean()), 3) for g in GRUPOS},
        "A3 − A1": pareada(np.abs(dev["A1"] - ref), np.abs(dev["A3"] - ref)),
        "A3 − A2": pareada(np.abs(dev["A2"] - ref), np.abs(dev["A3"] - ref)),
        "nivel A3 − A1": pareada(dev["A1"], dev["A3"]), "nivel A3 − A2": pareada(dev["A2"], dev["A3"])}
    P3["por_criador"][k] = {c: {"real": round(real_c[k][c], 3),
                                **{g: round(float(np.mean([d["M"][k] for d in ROT if d["grupo"] == g and d["criador"] == c])), 3)
                                   for g in ("A1", "A2", "A3", "Genérico")}} for c in SETE}
# quais marcas a A3 usa mais que o real (média dos 7, por 100 palavras)
marcas = [k for k in R[0]["F"] if k.startswith("fala_")]
mrc = {}
for k in marcas:
    re_ = float(np.mean([np.mean([d["F"][k] for d in R if d["criador"] == c]) for c in SETE]))
    mrc[k[5:]] = {"real": round(re_, 3), **{g: round(float(np.mean([d["F"][k] for d in ROT if d["grupo"] == g])), 3) for g in ("A1", "A2", "A3")}}
# contraste entre criadores: inclinação da reta "média do gerado por criador" sobre "média do real por criador"
# (1 = reproduz todo o contraste entre os 7; 0 = escreve igual para todos; > 1 = amplia o contraste)
P3["contraste_entre_criadores"] = {}
for k in ("marcas_100", "pal_por_frase", "prop_frases_curtas", "alternancia", "virgulas_100", "prop_inicio_conjuncao", "numeros_e_datas_100"):
    xr = np.array([real_c[k][c] for c in SETE])
    lin = {"amplitude_real (máx − mín)": round(float(xr.max() - xr.min()), 3)}
    for g in ("A1", "A2", "A3", "Genérico"):
        xg = np.array([np.mean([d["M"][k] for d in ROT if d["grupo"] == g and d["criador"] == c]) for c in SETE])
        incl = float(np.cov(xr, xg, bias=True)[0, 1] / np.var(xr))
        lin[g] = {"inclinacao": round(incl, 2), "correlacao": round(float(np.corrcoef(xr, xg)[0, 1]), 2),
                  "amplitude": round(float(xg.max() - xg.min()), 3)}
    P3["contraste_entre_criadores"][k] = lin
P3["marcas_individuais_top"] = dict(sorted(mrc.items(), key=lambda kv: -abs(kv[1]["A3"] - kv[1]["real"]))[:15])
out["3_marcas_e_ritmo"] = P3

# ------------------------------------------------------------------ 4. pesquisa (números e datas)
out["4_pesquisa"] = {"nota": "A2 e A3 recebem a mesma pesquisa congelada por tema (101_rodada_final.py); a A1 não pesquisa.",
                     "nivel_medio": {k: P3["nivel_medio"][k] for k in ("algarismos_100", "numeros_extenso_100", "datas_100", "numeros_e_datas_100")},
                     "A3 − A2 (números e datas)": pareada(media_par("A2", lambda d: d["M"]["numeros_e_datas_100"]), media_par("A3", lambda d: d["M"]["numeros_e_datas_100"])),
                     "A3 − A1 (números e datas)": pareada(media_par("A1", lambda d: d["M"]["numeros_e_datas_100"]), media_par("A3", lambda d: d["M"]["numeros_e_datas_100"]))}
# margem da régua por terço de números e datas, dentro de A2 e de A3 (exploratório)
terc = {}
for g in ("A1", "A2", "A3"):
    L = [d for d in ROT if d["grupo"] == g]
    v = np.array([d["M"]["numeros_e_datas_100"] for d in L])
    cortes = np.percentile(v, [33.3, 66.7])
    terc[g] = {nome: {"n": int(sel.sum()), "acerto_pct": round(100 * float(np.mean([L[i]["acerto"] for i in np.where(sel)[0]])), 1),
                      "margem": round(float(np.mean([L[i]["marg"] for i in np.where(sel)[0]])), 3)}
               for nome, sel in (("terço baixo", v <= cortes[0]), ("terço médio", (v > cortes[0]) & (v <= cortes[1])), ("terço alto", v > cortes[1]))}
out["4_pesquisa"]["regua_por_terco_de_numeros"] = terc

# ------------------------------------------------------------------ extra: juiz × marcas (exploratório)
EXAG = re.compile(r"exager|forçad|forcad|caricat|artificia|excess|repetiti|mecânic|mecanic|encaixad|clichê|cliche|for[cç]a a barra", re.I)
DADO = re.compile(r"n[uú]mero|dados|estat[ií]stic|porcentag|percentu|cifra|denso|informativ|enciclop|did[aá]tic|t[eé]cnic", re.I)
ORAL = re.compile(r"coloquial|informal|oralidade|marcas? de fala|descontra|conversa", re.I)
# só crítica à densidade de dados ou ao texto de jeito escrito (a DADO acima mistura elogio e crítica)
CRIT = re.compile(r"empilh|dens[oa]s?\b|artigo|jornal[ií]s|enciclop|estat[ií]sticas|excesso de (dados|n[uú]meros|informa)|"
                  r"muitos (dados|n[uú]meros)|cheio de (dados|n[uú]meros)|texto escrito|lista de (dados|fatos)", re.I)
EX = {"justificativas_com_palavra_de_exagero_pct": {}, "justificativas_falam_de_dados_ou_tom_tecnico_pct": {},
      "justificativas_criticam_densidade_ou_texto_escrito_pct": {},
      "justificativas_falam_de_coloquialidade_pct": {}, "juiz_por_terco_de_marcas_relativas": {},
      "juiz_por_terco_de_numeros": {}, "nota_media_juiz": {}}
for g in GRUPOS:
    L = [d for d in ROT if d["grupo"] == g and d["it"] and d["it"].get("juiz") is not None]
    EX["nota_media_juiz"][g] = round(float(np.mean([d["it"]["juiz"] for d in L])), 3) if L else None
    for nome, rx in (("justificativas_com_palavra_de_exagero_pct", EXAG), ("justificativas_falam_de_dados_ou_tom_tecnico_pct", DADO),
                     ("justificativas_falam_de_coloquialidade_pct", ORAL), ("justificativas_criticam_densidade_ou_texto_escrito_pct", CRIT)):
        EX[nome][g] = round(100 * float(np.mean([bool(rx.search(d["it"].get("justificativa") or "")) for d in L])), 1) if L else None
    if g in ("A1", "A2", "A3") and L:
        v = np.array([d["M"]["numeros_e_datas_100"] for d in L])
        cortes = np.percentile(v, [33.3, 66.7])
        EX["juiz_por_terco_de_numeros"][g] = {
            nome: {"n": int(sel.sum()), "numeros_100": round(float(v[sel].mean()), 2),
                   "juiz": round(float(np.mean([L[i]["it"]["juiz"] for i in np.where(sel)[0]])), 2)}
            for nome, sel in (("terço baixo", v <= cortes[0]), ("terço médio", (v > cortes[0]) & (v <= cortes[1])), ("terço alto", v > cortes[1]))}
    if g in ("A1", "A2", "A3") and L:
        rel = np.array([d["M"]["marcas_100"] / max(real_c["marcas_100"][d["criador"]], 1e-9) for d in L])
        EX["juiz_por_terco_de_marcas_relativas"][g] = {
            nome: {"n": int(sel.sum()), "marcas_rel_media": round(float(rel[sel].mean()), 2),
                   "juiz": round(float(np.mean([L[i]["it"]["juiz"] for i in np.where(sel)[0]])), 2),
                   "regua_acerto_pct": round(100 * float(np.mean([L[i]["acerto"] for i in np.where(sel)[0]])), 1)}
            for nome, sel in (("abaixo de 0,8× o real", rel < 0.8), ("0,8 a 1,25× o real", (rel >= 0.8) & (rel <= 1.25)), ("acima de 1,25× o real", rel > 1.25))}
out["extra_juiz"] = EX

# ------------------------------------------------------------------ 5. checagem: ritmo sem pontuação
# A pontuação dos vídeos reais vem do transcritor (Whisper), não do criador. A família "ritmo sem pontuação" do
# script 92 corta o texto em unidades pelos conectivos (e, mas, então, porque...), sem olhar ponto nem vírgula.
# Se a vantagem da A3 sobrevive a essa troca, ela não depende só de imitar a pontuação do transcritor.
RSP = "ritmo sem pontuação"
m.FAM[RSP] = m.m92.fam_ritmo_sem_pontuacao(ex); m.MET[RSP] = "euclidiana"
F5 = ["palavras", "letras", RSP, "marcas de fala"]
aj5, y5 = m.ajustar([RSP], NV)
DV5 = m.dist_familia(aj5, y5, RSP, VIS)
esc5 = dict(ESC); esc5[RSP] = float(np.median(DV5[np.arange(len(VIS)), [IDX[d["criador"]] for d in VIS]]))
DN5 = np.zeros((len(NV), 7))
for i, d in enumerate(NV):
    a_, y_ = m.ajustar([RSP], [x for j, x in enumerate(NV) if j != i])
    DN5[i] = m.dist_familia(a_, y_, RSP, [d])[0]
DG5 = m.dist_familia(aj5, y5, RSP, ROT)


def acerto5(mats, docs):
    tot = sum(mats[f] / esc5[f] for f in F5)
    return [SETE[int(j)] == d["criador"] for j, d in zip(tot.argmin(1), docs)]


P5 = {"escala_ritmo_sem_pontuacao": esc5[RSP],
      "teto_84_lidos_pct": {"régua v2": round(100 * float(np.mean([SETE[int(j)] == d["criador"] for j, d in zip(sum(DV[f] / ESC[f] for f in FAMS).argmin(1), VIS)])), 1),
                            "com ritmo sem pontuação": round(100 * float(np.mean(acerto5({**DV, RSP: DV5}, VIS))), 1)},
      "nunca_vistos_104_pct": {"régua v2": round(100 * float(np.mean([SETE[int(j)] == d["criador"] for j, d in zip(sum(DN[f] / ESC[f] for f in FAMS).argmin(1), NV)])), 1),
                               "com ritmo sem pontuação": round(100 * float(np.mean(acerto5({**DN, RSP: DN5}, NV))), 1)},
      "grupos_pct": {}, "so_ritmo_sem_pontuacao_pct": {}}
a5 = acerto5({**DG, RSP: DG5}, ROT)
for i, d in enumerate(ROT):
    d["acerto5"] = a5[i]
    d["marg_rsp"] = float(DG5[i, rival[i]] / esc5[RSP] - DG5[i, pedido[i]] / esc5[RSP])  # mesmo concorrente da régua v2
for g in GRUPOS:
    P5["grupos_pct"][g] = round(100 * float(np.mean([d["acerto5"] for d in ROT if d["grupo"] == g])), 1)
    idx = [i for i, d in enumerate(ROT) if d["grupo"] == g]
    P5["so_ritmo_sem_pontuacao_pct"][g] = round(100 * float(np.mean([SETE[int(j)] == ROT[i]["criador"] for j, i in zip(DG5[idx].argmin(1), idx)])), 1)
P5["A3 − A1 (acerto, pp)"] = pareada(media_par("A1", lambda d: 100 * d["acerto5"]), media_par("A3", lambda d: 100 * d["acerto5"]))
P5["A3 − A2 (acerto, pp)"] = pareada(media_par("A2", lambda d: 100 * d["acerto5"]), media_par("A3", lambda d: 100 * d["acerto5"]))
P5["A3 − A1 (margem do ritmo sem pontuação, mesmo concorrente)"] = pareada(media_par("A1", lambda d: d["marg_rsp"]), media_par("A3", lambda d: d["marg_rsp"]))
P5["A3 − A2 (margem do ritmo sem pontuação, mesmo concorrente)"] = pareada(media_par("A2", lambda d: d["marg_rsp"]), media_par("A3", lambda d: d["marg_rsp"]))
out["5_ritmo_sem_pontuacao"] = P5

(DD / "136_regua_por_que_a3_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
