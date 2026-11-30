"""12/11 (reunião de 11/11, ponto 3, frente F2): régua × juiz. Sem API, só dados que já existem.

A régua v2 põe a A3 à frente (64,8% contra 58,7% da A1 e 57,1% da A2); o juiz cego (Sonnet, 12 vídeos reais do
"Criador X") dá à A3 a menor nota média (4,43 contra 4,77). Análise exploratória, feita depois de ver os dados.

Perguntas:
  1. Casos discordantes: trios (criador, tema, amostra) em que a régua acerta a A3, erra a A1 (ou a A2) e o juiz
     dá nota maior à A1 (ou à A2). Quantos são, e o que muda no texto (medidas objetivas, pareadas no trio), contra a
     mesma diferença em todos os trios. Margem da régua por família nesses casos. Candidatos a exemplo.
  2. Uma medida objetiva acompanha o juiz? Números e datas por 100 palavras, comparados ao nível dos 12 vídeos
     reais que o juiz recebe do mesmo criador (excesso = gerado − real). Também: marcas de fala relativas ao real,
     desvio de palavras por frase, proporção de frases que começam com conector, tamanho, e as 4 distâncias de
     família da régua ao criador pedido. Correlação de postos (Spearman) roteiro a roteiro com a nota do juiz,
     dentro de cada arquitetura, no total e dentro do par criador × tema; faixa de 95% por reamostragem dos 42
     pares criador × tema. Teste pareado no trio: a diferença na medida (A3 − A1) acompanha a diferença no juiz?
     Estratificação: a A3 continua abaixo no juiz quando a medida é parecida?
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/137_regua_x_juiz.py
Saída: dados/137_regua_x_juiz_pt.json (e dados/137_exemplos_discordantes_pt.json, candidatos a exemplo)"""
import collections, importlib.util, json, pathlib, re, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = m.SETE, m.IDX
DD = EXP / "dados"
rng = np.random.default_rng(20261112)
B = 4000
ARQS = ("A1", "A2", "A3")

# ------------------------------------------------------------------ régua (igual à do 135/136, sem o deixa-um-de-fora)
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
# referência do juiz: os 12 primeiros nunca vistos de cada criador (holdout + reserva2 + reserva3), como no 101
REF = {c: [d for d in NV if d["criador"] == c][:12] for c in SETE}

# ------------------------------------------------------------------ roteiros (só A1, A2, A3 da condição padrão)
it134 = {(i["grupo"], int(i["amostra"]), i["criador"], i["tema"]): i
         for i in json.loads((DD / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))}
ROT = []
for k in range(1, 11):
    for r in json.loads((DD / f"rodada_final_roteiros_padrao_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
        if r.get("stage") == "done" and r["arq"] in ARQS and (r.get("roteiro") or "").strip():
            it = it134.get((r["arq"], k, r["criador"], r["tema_id"]))
            if not it or it.get("juiz") is None:
                continue
            d = m.prep(r["roteiro"], r["criador"])
            d.update(grupo=r["arq"], amostra=k, tema=r["tema_id"], tema_txt=r["tema"], it=it,
                     acerto=bool(it["regua"]), juiz=float(it["juiz"]), just=it.get("justificativa") or "")
            ROT.append(d)
DG = {f: m.dist_familia(AJ, Y, f, ROT) for f in FAMS}
N = {f: DG[f] / ESC[f] for f in FAMS}
TOT = sum(N[f] for f in FAMS)
ped = np.array([IDX[d["criador"]] for d in ROT]); ii = np.arange(len(ROT))
T2 = TOT.copy(); T2[ii, ped] = np.inf; riv = T2.argmin(1)
conf = []
for i, d in enumerate(ROT):
    for f in FAMS:
        d[f"own_{f}"] = float(N[f][i, ped[i]])
        d[f"marg_{f}"] = float(N[f][i, riv[i]] - N[f][i, ped[i]])
    d["marg"] = float(TOT[i, riv[i]] - TOT[i, ped[i]])
    conf.append((d["marg"] > 0) == d["acerto"])

# ------------------------------------------------------------------ medidas objetivas do texto
EXT = set("""dois duas tres quatro cinco seis sete oito nove dez onze doze treze quatorze catorze quinze dezesseis
dezessete dezoito dezenove vinte trinta quarenta cinquenta sessenta setenta oitenta noventa cem cento duzentos
duzentas trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos mil milhao milhoes bilhao
bilhoes trilhao trilhoes metade dobro triplo""".split())
MESES = set("janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split())
RE_NUM = re.compile(r"\d+(?:[.,]\d+)*")
RE_ANO = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")
RE_PCT = re.compile(r"%|por cento")
RE_TRAV = re.compile(r"[—–]")
RE_MD = re.compile(r"\*\*|^\s*#", re.M)
RE_SIMB = re.compile(r"%|°|km|kg|mg|ml|kWh|R\$|US\$")


def medidas(d):
    F, ws, t = d["F"], d["ws"], d["texto"]
    n = max(len(ws), 1)
    alg = len(RE_NUM.findall(t)); ext = sum(w in EXT for w in ws) + " ".join(ws).count("por cento")
    dat = len(RE_ANO.findall(t)) + sum(w in MESES for w in ws) + ws.count("seculo")
    return {"palavras": float(len(ws)),
            "numeros_e_datas_100": 100 * (alg + ext + dat) / n,
            "porcentagens_100": 100 * len(RE_PCT.findall(t.lower())) / n,
            "marcas_100": sum(v for k, v in F.items() if k.startswith("fala_")),
            "pal_por_frase": F["ritmo_pal_sentenca"],
            "prop_inicio_conector": F["ritmo_prop_conjuncao"],
            "prop_frases_curtas": F["ritmo_prop_curta"],
            "virgulas_100": F["ritmo_densidade_virgula"],
            # forma de texto escrito: travessões, negrito ou título em markdown, símbolos de unidade, parágrafos
            "travessoes_100": 100 * len(RE_TRAV.findall(t)) / n,
            "markdown": float(bool(RE_MD.search(t))),
            "simbolos_100": 100 * len(RE_SIMB.findall(t)) / n,
            "pal_por_paragrafo": len(ws) / max(len([x for x in re.split(r"\n\s*\n", t) if x.strip()]), 1)}


for d in R + ROT:
    d["M"] = medidas(d)
MED = list(ROT[0]["M"])
NIV = {k: {c: float(np.mean([d["M"][k] for d in REF[c]])) for c in SETE} for k in MED}  # nível dos 12 do juiz
NIV188 = {k: {c: float(np.mean([d["M"][k] for d in R if d["criador"] == c])) for c in SETE} for k in MED}
for d in ROT:
    c = d["criador"]; M = d["M"]
    d["X"] = {  # medidas relativas ao nível do criador (12 referências do juiz)
        "excesso_numeros_100": M["numeros_e_datas_100"] - NIV["numeros_e_datas_100"][c],
        "excesso_numeros_100 (nível dos 188)": M["numeros_e_datas_100"] - NIV188["numeros_e_datas_100"][c],
        "numeros_e_datas_100": M["numeros_e_datas_100"],
        "porcentagens_100": M["porcentagens_100"],
        "marcas_relativas_ao_real": M["marcas_100"] / max(NIV["marcas_100"][c], 1e-9),
        "desvio_abs_pal_por_frase": abs(M["pal_por_frase"] - NIV["pal_por_frase"][c]),
        "prop_inicio_conector": M["prop_inicio_conector"],
        "palavras": M["palavras"],
        "travessoes_100": M["travessoes_100"], "markdown": M["markdown"], "simbolos_100": M["simbolos_100"],
        "pal_por_paragrafo": M["pal_por_paragrafo"],
        **{f"dist_regua_{f}": d[f"own_{f}"] for f in FAMS},
        "dist_regua_soma": sum(d[f"own_{f}"] for f in FAMS),
        "margem_regua": d["marg"]}
XM = list(ROT[0]["X"])

PARES = sorted({(d["criador"], d["tema"]) for d in ROT})
PIDX = {p: j for j, p in enumerate(PARES)}


def ranks(x):
    x = np.asarray(x, float); o = np.argsort(x, kind="mergesort"); r = np.empty(len(x)); r[o] = np.arange(len(x))
    s = x[o]; i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        r[o[i:j + 1]] = (i + j) / 2; i = j + 1
    return r


def spearman(x, y):
    if len(x) < 3:
        return float("nan")
    a, b = ranks(x), ranks(y)
    if a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def rho_faixa(docs, chave, dentro_par=False):
    """Spearman medida × juiz; faixa de 95% reamostrando os pares criador × tema."""
    porpar = collections.defaultdict(list)
    for d in docs:
        porpar[(d["criador"], d["tema"])].append(d)
    ps = list(porpar)

    def calc(sel):
        if dentro_par:
            v = [spearman([d["X"][chave] for d in porpar[p]], [d["juiz"] for d in porpar[p]]) for p in sel]
            v = [x for x in v if x == x]
            return float(np.mean(v)) if v else float("nan")
        L = [d for p in sel for d in porpar[p]]
        return spearman([d["X"][chave] for d in L], [d["juiz"] for d in L])

    est = calc(ps)
    bs = [calc([ps[j] for j in rng.integers(0, len(ps), len(ps))]) for _ in range(B // 4)]
    bs = [x for x in bs if x == x]
    if not bs:
        return {"rho": None, "faixa95": None, "n": len(docs), "nota": "medida constante"}
    return {"rho": round(est, 3), "faixa95": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
            "n": len(docs)}


def boot_media(v, grupos_par):
    """média de v e faixa de 95% reamostrando os pares criador × tema (v agrupado por par)."""
    acc = collections.defaultdict(list)
    for x, p in zip(v, grupos_par):
        acc[p].append(x)
    ps = list(acc); arr = [np.array(acc[p]) for p in ps]
    est = float(np.mean(v))
    bs = []
    for _ in range(B):
        sel = rng.integers(0, len(ps), len(ps))
        bs.append(float(np.mean(np.concatenate([arr[j] for j in sel]))))
    return {"media": round(est, 3), "faixa95": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
            "n": len(v)}


out = {"nota": "Análise exploratória, feita depois de ver o resultado da rodada final. Nenhuma conta foi pré-registrada.",
       "conferencia_regua": {"roteiros": len(ROT), "acerto_igual_ao_134_pct": round(100 * float(np.mean(conf)), 2)},
       "n_por_grupo": dict(collections.Counter(d["grupo"] for d in ROT)),
       "acerto_regua_pct": {g: round(100 * float(np.mean([d["acerto"] for d in ROT if d["grupo"] == g])), 1) for g in ARQS},
       "nota_juiz_media": {g: round(float(np.mean([d["juiz"] for d in ROT if d["grupo"] == g])), 3) for g in ARQS},
       "referencia_juiz": "nível do criador = média dos 12 primeiros vídeos nunca vistos (os mesmos que o juiz recebe)"}

# ------------------------------------------------------------------ 1. casos discordantes
TRIO = {}
for d in ROT:
    TRIO.setdefault((d["criador"], d["tema"], d["amostra"]), {})[d["grupo"]] = d
TRIOS = {t: v for t, v in TRIO.items() if all(g in v for g in ARQS)}
P1 = {"trios_completos": len(TRIOS)}
DIFS = ["palavras", "numeros_e_datas_100", "porcentagens_100", "marcas_100", "pal_por_frase", "prop_inicio_conector",
        "prop_frases_curtas", "virgulas_100", "travessoes_100", "markdown", "simbolos_100", "pal_por_paragrafo"]
sel_uniao = set()
for o in ("A1", "A2"):
    base = [t for t, v in TRIOS.items() if v["A3"]["acerto"] and not v[o]["acerto"]]
    disc = [t for t in base if TRIOS[t][o]["juiz"] > TRIOS[t]["A3"]["juiz"]]
    emp = [t for t in base if TRIOS[t][o]["juiz"] == TRIOS[t]["A3"]["juiz"]]
    inv = [t for t, v in TRIOS.items() if v[o]["acerto"] and not v["A3"]["acerto"]]
    inv_disc = [t for t in inv if TRIOS[t]["A3"]["juiz"] > TRIOS[t][o]["juiz"]]
    sel_uniao |= set(disc)
    bloco = {"regua_acerta_A3_e_erra_" + o: len(base),
             "desses, juiz dá nota maior a " + o: len(disc),
             "desses, juiz empata": len(emp),
             "desses, juiz dá nota maior à A3": len(base) - len(disc) - len(emp),
             "inverso: régua acerta " + o + " e erra A3": len(inv),
             "inverso, e juiz dá nota maior à A3": len(inv_disc),
             "em todos os trios, juiz dá nota maior a " + o + " (pct)": round(100 * float(np.mean([v[o]["juiz"] > v["A3"]["juiz"] for v in TRIOS.values()])), 1),
             "em todos os trios, juiz dá nota maior à A3 (pct)": round(100 * float(np.mean([v[o]["juiz"] < v["A3"]["juiz"] for v in TRIOS.values()])), 1)}
    # diferenças A3 − o nas medidas: nos discordantes e em todos os trios
    dif = {}
    for k in DIFS:
        vd = [TRIOS[t]["A3"]["M"][k] - TRIOS[t][o]["M"][k] for t in disc]
        va = [v["A3"]["M"][k] - v[o]["M"][k] for v in TRIOS.values()]
        dif[k] = {"discordantes": boot_media(vd, [t[:2] for t in disc]),
                  "todos_os_trios": boot_media(va, [t[:2] for t in TRIOS])}
    dif["juiz"] = {"discordantes": boot_media([TRIOS[t]["A3"]["juiz"] - TRIOS[t][o]["juiz"] for t in disc], [t[:2] for t in disc]),
                   "todos_os_trios": boot_media([v["A3"]["juiz"] - v[o]["juiz"] for v in TRIOS.values()], [t[:2] for t in TRIOS])}
    bloco["diferencas_A3_menos_" + o] = dif
    # nível absoluto das medidas nos discordantes (e nível do criador nos 12 do juiz)
    bloco["nivel_nos_discordantes"] = {k: {"A3": round(float(np.mean([TRIOS[t]["A3"]["M"][k] for t in disc])), 3),
                                           o: round(float(np.mean([TRIOS[t][o]["M"][k] for t in disc])), 3),
                                           "real (12 do juiz, mesmos criadores)": round(float(np.mean([NIV[k][t[0]] for t in disc])), 3)}
                                       for k in DIFS}
    # margem da régua por família nesses casos (A3 acerta: margem > 0; o erra: margem < 0)
    bloco["margem_regua_por_familia"] = {g: {f: round(float(np.mean([TRIOS[t][g][f"marg_{f}"] for t in disc])), 3) for f in FAMS}
                                         | {"total": round(float(np.mean([TRIOS[t][g]["marg"] for t in disc])), 3)} for g in ("A3", o)}
    bloco["por_criador"] = dict(collections.Counter(t[0] for t in disc))
    bloco["por_criador_base"] = dict(collections.Counter(t[0] for t in base))
    P1["contra_" + o] = bloco
P1["uniao_A1_ou_A2"] = len(sel_uniao)
ambos = [t for t in sel_uniao if all(TRIOS[t]["A3"]["acerto"] and not TRIOS[t][o]["acerto"] and TRIOS[t][o]["juiz"] > TRIOS[t]["A3"]["juiz"] for o in ("A1", "A2"))]
P1["contra_A1_e_A2_ao_mesmo_tempo"] = len(ambos)
out["1_casos_discordantes"] = P1

# candidatos a exemplo: discordantes contra as duas, com maior distância no juiz
cand = sorted(ambos, key=lambda t: (-(min(TRIOS[t]["A1"]["juiz"], TRIOS[t]["A2"]["juiz"]) - TRIOS[t]["A3"]["juiz"]), t))
EXS = []
for t in cand[:12]:
    v = TRIOS[t]
    EXS.append({"criador": t[0], "tema": t[1], "amostra": t[2],
                **{g: {"juiz": v[g]["juiz"], "acerto": v[g]["acerto"], "atribuido": v[g]["it"]["atribuido"],
                       "M": {k: round(x, 2) for k, x in v[g]["M"].items()}, "justificativa": v[g]["just"],
                       "texto": v[g]["texto"]} for g in ARQS},
                "real": {k: round(NIV[k][t[0]], 2) for k in MED}})
(DD / "137_exemplos_discordantes_pt.json").write_text(json.dumps(EXS, ensure_ascii=False, indent=1), encoding="utf-8")

# ------------------------------------------------------------------ 2. medida objetiva × juiz
P2 = {"nivel_medio": {}, "spearman_total_A1A2A3": {}, "spearman_por_arquitetura": {}, "spearman_dentro_do_par": {},
      "pareado_no_trio": {}, "estratificado": {}}
for k in XM:
    P2["nivel_medio"][k] = {g: round(float(np.mean([d["X"][k] for d in ROT if d["grupo"] == g])), 3) for g in ARQS}
for k in XM:
    P2["spearman_total_A1A2A3"][k] = rho_faixa(ROT, k)
    P2["spearman_por_arquitetura"][k] = {g: rho_faixa([d for d in ROT if d["grupo"] == g], k) for g in ARQS}
    P2["spearman_dentro_do_par"][k] = rho_faixa(ROT, k, dentro_par=True)
# pareado no trio: Spearman entre (medida A3 − medida o) e (juiz A3 − juiz o), um ponto por trio
for k in XM:
    lin = {}
    for o in ("A1", "A2"):
        ts = list(TRIOS)
        dx = np.array([TRIOS[t]["A3"]["X"][k] - TRIOS[t][o]["X"][k] for t in ts])
        dj = np.array([TRIOS[t]["A3"]["juiz"] - TRIOS[t][o]["juiz"] for t in ts])
        porpar = collections.defaultdict(list)
        for j, t in enumerate(ts):
            porpar[t[:2]].append(j)
        ps = list(porpar)
        est = spearman(dx, dj)
        bs = []
        for _ in range(B // 4):
            idx = np.concatenate([porpar[ps[j]] for j in rng.integers(0, len(ps), len(ps))])
            bs.append(spearman(dx[idx], dj[idx]))
        lin["A3 − " + o] = {"rho": round(est, 3), "faixa95": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)], "n": len(ts)}
    P2["pareado_no_trio"][k] = lin
# estratificado: terços da medida (cortes no conjunto A1+A2+A3); nota do juiz por arquitetura em cada terço
for k in ("excesso_numeros_100", "marcas_relativas_ao_real", "desvio_abs_pal_por_frase", "dist_regua_palavras", "dist_regua_ritmo",
          "travessoes_100", "pal_por_paragrafo"):
    v = np.array([d["X"][k] for d in ROT]); c1, c2 = np.percentile(v, [33.3, 66.7])
    lin = {}
    for nome, f in (("terço baixo", lambda x: x <= c1), ("terço médio", lambda x: c1 < x <= c2), ("terço alto", lambda x: x > c2)):
        L = [d for d in ROT if f(d["X"][k])]
        lin[nome] = {g: {"n": sum(d["grupo"] == g for d in L),
                         "juiz": round(float(np.mean([d["juiz"] for d in L if d["grupo"] == g])), 2) if any(d["grupo"] == g for d in L) else None,
                         "regua_acerto_pct": round(100 * float(np.mean([d["acerto"] for d in L if d["grupo"] == g])), 1) if any(d["grupo"] == g for d in L) else None}
                     for g in ARQS}
        lin[nome]["corte"] = [round(float(c1), 3), round(float(c2), 3)]
    P2["estratificado"][k] = lin
# ajuste linear simples: juiz ~ arquitetura + medida(s) + par criador × tema (efeito fixo). Quanto da distância
# A3 − A1 no juiz sobra depois de descontar a medida? (coeficientes, sem inferência)
def ajuste(chaves):
    X, yv = [], []
    for d in ROT:
        lin = [1.0, float(d["grupo"] == "A2"), float(d["grupo"] == "A3")] + [d["X"][k] for k in chaves]
        par = [0.0] * (len(PARES) - 1)
        j = PIDX[(d["criador"], d["tema"])]
        if j > 0:
            par[j - 1] = 1.0
        X.append(lin + par); yv.append(d["juiz"])
    X, yv = np.array(X), np.array(yv)
    beta = np.linalg.lstsq(X, yv, rcond=None)[0]
    res = yv - X @ beta
    return {"A2 − A1": round(float(beta[1]), 3), "A3 − A1": round(float(beta[2]), 3),
            **{f"coef {k}": round(float(beta[3 + i]), 4) for i, k in enumerate(chaves)},
            "variancia_residual": round(float(res.var()), 3)}


P2["ajuste_linear_com_par_fixo"] = {
    "só arquitetura": ajuste([]),
    "+ excesso de números": ajuste(["excesso_numeros_100"]),
    "+ marcas relativas": ajuste(["marcas_relativas_ao_real"]),
    "+ desvio de palavras por frase": ajuste(["desvio_abs_pal_por_frase"]),
    "+ as 4 distâncias da régua": ajuste([f"dist_regua_{f}" for f in FAMS]),
    "+ números, marcas, frase, conector e tamanho": ajuste(["excesso_numeros_100", "marcas_relativas_ao_real", "desvio_abs_pal_por_frase",
                                                            "prop_inicio_conector", "palavras"]),
    "+ tudo (5 medidas e 4 distâncias)": ajuste(["excesso_numeros_100", "marcas_relativas_ao_real", "desvio_abs_pal_por_frase",
                                                 "prop_inicio_conector", "palavras"] + [f"dist_regua_{f}" for f in FAMS])}
# inclinação "dentro de arquitetura × par" (só a variação entre as 10 amostras do mesmo par e da mesma arquitetura):
# não mistura arquitetura nem criador × tema. A diferença prevista no juiz = inclinação × diferença média da medida.
CEL = collections.defaultdict(list)
for d in ROT:
    CEL[(d["grupo"], d["criador"], d["tema"])].append(d)


def inclinacao(chave, pares):
    xs, ys = [], []
    for p in pares:
        for g in ARQS:
            L = CEL.get((g,) + p, [])
            if len(L) < 2:
                continue
            x = np.array([d["X"][chave] for d in L]); y = np.array([d["juiz"] for d in L])
            xs.append(x - x.mean()); ys.append(y - y.mean())
    x, y = np.concatenate(xs), np.concatenate(ys)
    return float((x * y).sum() / max((x * x).sum(), 1e-12))


P2["dentro_de_arquitetura_e_par"] = {}
for k in XM:
    est = inclinacao(k, PARES)
    bs = [inclinacao(k, [PARES[j] for j in rng.integers(0, len(PARES), len(PARES))]) for _ in range(B // 8)]
    rho_cel = {}
    for g in ARQS:
        v = [spearman([d["X"][k] for d in CEL[(g,) + p]], [d["juiz"] for d in CEL[(g,) + p]]) for p in PARES]
        v = [x for x in v if x == x]
        rho_cel[g] = round(float(np.mean(v)), 3)
    nivel = {g: float(np.mean([d["X"][k] for d in ROT if d["grupo"] == g])) for g in ARQS}
    fa = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    P2["dentro_de_arquitetura_e_par"][k] = {
        "inclinacao_juiz_por_unidade": round(est, 4), "faixa95": [round(fa[0], 4), round(fa[1], 4)],
        "spearman_medio_dentro_da_celula": rho_cel,
        "dif_prevista_no_juiz A3 − A1": round(est * (nivel["A3"] - nivel["A1"]), 3),
        "faixa_prevista A3 − A1": sorted([round(fa[0] * (nivel["A3"] - nivel["A1"]), 3), round(fa[1] * (nivel["A3"] - nivel["A1"]), 3)]),
        "dif_prevista_no_juiz A3 − A2": round(est * (nivel["A3"] - nivel["A2"]), 3),
        "faixa_prevista A3 − A2": sorted([round(fa[0] * (nivel["A3"] - nivel["A2"]), 3), round(fa[1] * (nivel["A3"] - nivel["A2"]), 3)]),
        "dif_observada_no_juiz": {"A3 − A1": round(out["nota_juiz_media"]["A3"] - out["nota_juiz_media"]["A1"], 3),
                                  "A3 − A2": round(out["nota_juiz_media"]["A3"] - out["nota_juiz_media"]["A2"], 3)}}
# várias medidas juntas, ainda dentro de arquitetura × par: diferença prevista entre arquiteturas
def multi(chaves, pares):
    xs, ys = [], []
    for p in pares:
        for g in ARQS:
            L = CEL.get((g,) + p, [])
            if len(L) < 2:
                continue
            x = np.array([[d["X"][k] for k in chaves] for d in L]); y = np.array([d["juiz"] for d in L])
            xs.append(x - x.mean(0)); ys.append(y - y.mean())
    return np.linalg.lstsq(np.vstack(xs), np.concatenate(ys), rcond=None)[0]


P2["varias_medidas_dentro_de_arquitetura_e_par"] = {}
for nome, ch in (("números + marcas + conector", ["excesso_numeros_100", "marcas_relativas_ao_real", "prop_inicio_conector"]),
                 ("números + marcas + conector + frase + tamanho", ["excesso_numeros_100", "marcas_relativas_ao_real", "prop_inicio_conector",
                                                                     "desvio_abs_pal_por_frase", "palavras"]),
                 ("números + marcas + conector + travessão + símbolos + parágrafo + markdown", ["excesso_numeros_100", "marcas_relativas_ao_real",
                  "prop_inicio_conector", "travessoes_100", "simbolos_100", "pal_por_paragrafo", "markdown"]),
                 ("as 4 distâncias da régua", [f"dist_regua_{f}" for f in FAMS])):
    b = multi(ch, PARES)
    niv = {g: np.array([np.mean([d["X"][k] for d in ROT if d["grupo"] == g]) for k in ch]) for g in ARQS}
    bsd = collections.defaultdict(list)
    for _ in range(B // 8):
        bb = multi(ch, [PARES[j] for j in rng.integers(0, len(PARES), len(PARES))])
        for a_, b_ in (("A3", "A1"), ("A3", "A2"), ("A2", "A1")):
            bsd[f"{a_} − {b_}"].append(float(bb @ (niv[a_] - niv[b_])))
    P2["varias_medidas_dentro_de_arquitetura_e_par"][nome] = {
        "coeficientes": {k: round(float(x), 4) for k, x in zip(ch, b)},
        **{f"prevista {a_} − {b_}": {"dif": round(float(b @ (niv[a_] - niv[b_])), 3),
                                     "faixa95": [round(float(np.percentile(bsd[f'{a_} − {b_}'], 2.5)), 3),
                                                 round(float(np.percentile(bsd[f'{a_} − {b_}'], 97.5)), 3)]}
           for a_, b_ in (("A3", "A1"), ("A3", "A2"), ("A2", "A1"))},
        "observada": {"A3 − A1": round(out["nota_juiz_media"]["A3"] - out["nota_juiz_media"]["A1"], 3),
                      "A3 − A2": round(out["nota_juiz_media"]["A3"] - out["nota_juiz_media"]["A2"], 3),
                      "A2 − A1": round(out["nota_juiz_media"]["A2"] - out["nota_juiz_media"]["A1"], 3)}}
# régua no trio × juiz no trio: quem a régua acerta, e a diferença de nota A3 − o
P2["regua_no_trio_x_juiz"] = {}
for o in ("A1", "A2"):
    lin = {}
    for nome, f in (("só A3 acerta", lambda v: v["A3"]["acerto"] and not v[o]["acerto"]),
                    ("as duas acertam", lambda v: v["A3"]["acerto"] and v[o]["acerto"]),
                    ("as duas erram", lambda v: not v["A3"]["acerto"] and not v[o]["acerto"]),
                    ("só " + o + " acerta", lambda v: v[o]["acerto"] and not v["A3"]["acerto"])):
        L = [v for v in TRIOS.values() if f(v)]
        lin[nome] = {"n": len(L), "juiz A3 − " + o: round(float(np.mean([v["A3"]["juiz"] - v[o]["juiz"] for v in L])), 3),
                     "juiz maior na A3 (pct)": round(100 * float(np.mean([v["A3"]["juiz"] > v[o]["juiz"] for v in L])), 1),
                     "juiz maior em " + o + " (pct)": round(100 * float(np.mean([v["A3"]["juiz"] < v[o]["juiz"] for v in L])), 1)}
    P2["regua_no_trio_x_juiz"]["A3 × " + o] = lin
# para a mesma margem da régua, a A3 recebe nota menor? (terços da margem no conjunto)
v = np.array([d["marg"] for d in ROT]); c1, c2 = np.percentile(v, [33.3, 66.7])
P2["juiz_por_terco_da_margem_da_regua"] = {
    nome: {g: {"n": sum(1 for d in ROT if d["grupo"] == g and f(d["marg"])),
               "juiz": round(float(np.mean([d["juiz"] for d in ROT if d["grupo"] == g and f(d["marg"])])), 2)} for g in ARQS}
    for nome, f in (("terço baixo", lambda x: x <= c1), ("terço médio", lambda x: c1 < x <= c2), ("terço alto", lambda x: x > c2))}
# a direção: quantos criadores têm a A3 acima da A1 e da A2 no excesso de números (concorda com o juiz)
P2["direcao_por_criador"] = {c: {g: round(float(np.mean([d["X"]["excesso_numeros_100"] for d in ROT if d["grupo"] == g and d["criador"] == c])), 2)
                                 for g in ARQS} | {"juiz": {g: round(float(np.mean([d["juiz"] for d in ROT if d["grupo"] == g and d["criador"] == c])), 2) for g in ARQS},
                                                   "real_numeros_100": round(NIV["numeros_e_datas_100"][c], 2)}
                             for c in SETE}
P2["nivel_do_criador_12_do_juiz"] = {k: {c: round(NIV[k][c], 3) for c in SETE} for k in ("numeros_e_datas_100", "marcas_100", "pal_por_frase", "prop_inicio_conector")}
out["2_medida_x_juiz"] = P2

(DD / "137_regua_x_juiz_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
