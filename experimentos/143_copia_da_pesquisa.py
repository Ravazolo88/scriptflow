"""12/11 (revisão interna, item 4 / C3): cópia do relatório de pesquisa, medida com o winnowing oficial do 138.
Sem API, sem gerar nada.

Pergunta: a F3 (138) comparou os roteiros só com os vídeos lidos do criador. A2 e A3 recebem também o relatório de
pesquisa congelado do tema (101_rodada_final.py, s.research_report = pesq[tema]["pesquisa"]); a A1, a A1 sem lista e
o Genérico não recebem. Quanto do roteiro repete literalmente esse relatório?

Método (o mesmo do 138, com as funções importadas dele):
  - normalização _norm do 51; k-gramas de palavras k = 5; janela w = 4 (garantia t = 8 palavras); contenção de
    Broder = |impressões do roteiro ∩ impressões da fonte| / |impressões do roteiro|;
  - fonte = o relatório de pesquisa do tema do roteiro (campo "pesquisa" de rodada_final_pesquisa_6temas_pt.json);
  - base de coincidência: A1 e Genérico (e A1 sem lista), que não recebem a pesquisa; e, para todas as condições,
    a contenção contra os relatórios dos OUTROS cinco temas (o que coincide só por ser português escrito);
  - variante "exclusiva da pesquisa": não conta as impressões que também são k-gramas dos 12 lidos do criador pedido
    (para não atribuir à pesquisa o que pode ter vindo do criador);
  - maior trecho contínuo em comum com o relatório (difflib sem autojunk, palavras normalizadas);
  - regra atual do trabalho (script 51, conteudo: 4-gramas, até 5% e até 8 palavras seguidas) aplicada com o
    relatório como fonte e sem corte de bordões, só para saber quantos roteiros ela reprovaria.
Limiar fixado antes de rodar: contenção acima de 5% (o mesmo da regra atual e do 138).

Também: (i) a matriz 7 × 7 completa roteiro do criador X × 12 lidos do criador Y para A1, A2 e A3 (recalculada aqui
com as mesmas funções e conferida contra o JSON do 138); (ii) se a cópia da pesquisa acompanha, DENTRO do par
criador × tema, a margem de ritmo da régua v2 (recalculada como no 136) e a nota do juiz (134). Faixas de 95% por
reamostragem dos 42 pares e, quando a unidade é o criador, dos 7 criadores. (iii) Teste direto: A2 e A3 com cópia
no nível da coincidência (até o p95 da A1) contra a A1 do mesmo par. (iv) Pista para o C4 da revisão interna: travessão nos
relatórios e nos roteiros. Tudo o que vem depois dos dados é exploratório.

Importação do 138: só as funções (h64, kgramas, winnow, contencao) e a constante PRINCIPAL, lidas da árvore
sintática do arquivo. Importar o módulo inteiro executaria a análise toda do 138 e regravaria o JSON dele.

Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/143_copia_da_pesquisa.py
Saída: dados/143_copia_da_pesquisa_pt.json"""
import ast, collections, difflib, hashlib, importlib.util, json, pathlib, sys, types
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DD = EXP / "dados"
CORP = RAIZ / "corpus" / "pt"
sys.path.insert(0, str(RAIZ)); sys.argv = [sys.argv[0]]


def _mod(nome, arquivo):
    sp = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def _funcoes_do_138():
    arq = EXP / "138_plagio_winnowing.py"
    arvore = ast.parse(arq.read_text(encoding="utf-8"))
    quero = {"h64", "kgramas", "winnow", "contencao"}
    corpo = [n for n in arvore.body if (isinstance(n, ast.FunctionDef) and n.name in quero)
             or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "PRINCIPAL" for t in n.targets))]
    mod = types.ModuleType("m138")
    mod.__dict__["hashlib"] = hashlib
    exec(compile(ast.Module(body=corpo, type_ignores=[]), str(arq), "exec"), mod.__dict__)
    assert quero <= set(mod.__dict__) and "PRINCIPAL" in mod.__dict__
    return mod


m138 = _funcoes_do_138()
m51 = _mod("m51", "51_regua_completa_e_dele.py")
m119 = _mod("m119", "119_assunto_obediencia.py")

SETE, IDX = m119.SETE, m119.IDX
GRUPOS = ["A1", "A2", "A3", "A1 sem lista", "Genérico"]
COM_PESQ = ("A2", "A3")
CFG = m138.PRINCIPAL  # ("palavras", 5, 4)
UNI, K, W = CFG
LIM = 0.05
rng = np.random.default_rng(20261112)
B = 5000


def ler(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def fp_de(toks):
    hs = m138.kgramas(toks, UNI, K)
    return set(hs), m138.winnow(hs, W)


# ------------------------------------------------------------------ fontes: relatórios de pesquisa
PESQ = ler(DD / "rodada_final_pesquisa_6temas_pt.json")
TEMAS = sorted(PESQ)
P = {}
for t in TEMAS:
    toks = m51._norm(PESQ[t]["pesquisa"])
    H, FP = fp_de(toks)
    P[t] = {"toks": toks, "H": H, "FP": FP, "ng4": set(m51._ng(toks))}
    sm = difflib.SequenceMatcher(None, autojunk=False); sm.set_seq2(toks)
    P[t]["sm"] = sm

# ------------------------------------------------------------------ vídeos lidos (para a matriz e a variante exclusiva)
LIDOS = []
for c, vs in ler(CORP / "transcriptions.json").items():
    for v in vs:
        tx = (v.get("transcription") or "").strip()
        if c in SETE and tx:
            toks = m51._norm(tx)
            H, FP = fp_de(toks)
            LIDOS.append({"criador": c, "video": v["video"], "toks": toks, "H": H, "FP": FP})
POR_C = {c: [d for d in LIDOS if d["criador"] == c] for c in SETE}
FONTE_C = {}
for c in SETE:
    uni = set().union(*[v["FP"] for v in POR_C[c]])
    todos_k = set().union(*[v["H"] for v in POR_C[c]])
    cont = collections.Counter(h for v in POR_C[c] for h in v["H"])
    FONTE_C[c] = {"uni": uni, "todos_k": todos_k, "bord": {h for h, n in cont.items() if n >= 2}}

# ------------------------------------------------------------------ roteiros
itens134 = {(i["grupo"], int(i["amostra"]), i["criador"], i["tema"]): i for i in ler(DD / "134_itens_rodada_final_pt.json")}
ROT = []
for cond, mapa in (("padrao", {"A1": "A1", "A2": "A2", "A3": "A3"}), ("generico", {"A1": "Genérico"}),
                   ("sem_lista", {"A1": "A1 sem lista"})):
    for k in range(1, 11):
        for r in ler(DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json")["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in mapa and (r.get("roteiro") or "").strip():
                tx = r["roteiro"].strip()
                toks = m51._norm(tx)
                H, FP = fp_de(toks)
                g = mapa[r["arq"]]
                it = itens134.get((g, k, r["criador"], r["tema_id"]))
                ROT.append({"grupo": g, "amostra": k, "criador": r["criador"], "tema": r["tema_id"], "texto": tx,
                            "toks": toks, "H": H, "FP": FP, "juiz": (it or {}).get("juiz")})
print("roteiros", dict(collections.Counter(d["grupo"] for d in ROT)), "| relatórios",
      {t: len(P[t]["toks"]) for t in TEMAS})

# ------------------------------------------------------------------ medidas contra a pesquisa
for d in ROT:
    fp, t, c = d["FP"], d["tema"], d["criador"]
    n = max(len(fp), 1)
    com = fp & P[t]["FP"]
    d["pesq"] = len(com) / n
    d["pesq_exclusiva"] = len(com - FONTE_C[c]["todos_k"]) / n
    d["pesq_outros_temas"] = float(np.mean([len(fp & P[u]["FP"]) / n for u in TEMAS if u != t]))
    sm = P[t]["sm"]; sm.set_seq1(d["toks"])
    mt = sm.find_longest_match(0, len(d["toks"]), 0, len(P[t]["toks"]))
    d["trecho_pesq"] = mt.size
    d["trecho_pesq_txt"] = " ".join(d["toks"][mt.a:mt.a + mt.size])
    mo = 0
    for u in TEMAS:
        if u == t:
            continue
        smu = P[u]["sm"]; smu.set_seq1(d["toks"])
        mo = max(mo, smu.find_longest_match(0, len(d["toks"]), 0, len(P[u]["toks"])).size)
    d["trecho_outros_temas"] = mo
    cp = m51.conteudo(d["texto"], P[t]["ng4"], set())
    d["regra_pesq"] = {"cob": cp["cob_sem_bordao"], "maior": cp["maior_sem_bordao"],
                       "reprova": cp["cob_sem_bordao"] > 5 or cp["maior_sem_bordao"] > 8}
    # contra o próprio criador (para a frase-argumento), igual ao 138
    fc = FONTE_C[c]
    com_c = fp & fc["uni"]
    d["criador_bruta"] = len(com_c) / n
    d["criador_sem_bordoes"] = len(com_c - fc["bord"]) / n


# ------------------------------------------------------------------ utilidades
def r(x, n=2):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


PARES = [(c, t) for c in SETE for t in TEMAS]


def por_par(g, f):
    acc = collections.defaultdict(list)
    for d in ROT:
        if d["grupo"] == g:
            acc[(d["criador"], d["tema"])].append(f(d))
    return np.array([np.mean(acc[p]) if acc[p] else np.nan for p in PARES])


BOOT_P = rng.integers(0, len(PARES), (B, len(PARES)))
BOOT_C = rng.integers(0, 7, (B, 7))
PAR_C = np.array([IDX[c] for c, _ in PARES])


def faixa_pares(v, esc=100):
    bs = np.nanmean(v[BOOT_P], axis=1)
    return [r(esc * np.nanmean(v)), r(esc * np.percentile(bs, 2.5)), r(esc * np.percentile(bs, 97.5))]


def faixa_criadores(v, esc=100):
    """v por par (42). Reamostra os 7 criadores (cada um leva os seus 6 pares)."""
    porc = np.array([np.nanmean(v[PAR_C == i]) for i in range(7)])
    bs = porc[BOOT_C].mean(1)
    return [r(esc * porc.mean()), r(esc * np.percentile(bs, 2.5)), r(esc * np.percentile(bs, 97.5))]


def dist(vals, esc=100):
    a = esc * np.asarray(vals, float)
    return {"n": len(a), "media": r(a.mean()), "mediana": r(np.median(a)), "p90": r(np.percentile(a, 90)),
            "p95": r(np.percentile(a, 95)), "max": r(a.max()), "pct_zero": r(100 * np.mean(a == 0), 1),
            "pct_acima_5": r(100 * np.mean(a > 5 * esc / 100), 1), "pct_acima_10": r(100 * np.mean(a > 10 * esc / 100), 1)}


def trechos(vals):
    a = np.asarray(vals)
    return {"mediana": r(np.median(a), 1), "p95": r(np.percentile(a, 95), 1), "max": int(a.max()),
            "pct_9_ou_mais": r(100 * np.mean(a >= 9), 1), "pct_12_ou_mais": r(100 * np.mean(a >= 12), 1),
            "pct_20_ou_mais": r(100 * np.mean(a >= 20), 1)}


G = {g: [d for d in ROT if d["grupo"] == g] for g in GRUPOS}
out = {"parametros": {"unidade": UNI, "k": K, "w": W, "t_garantia": K + W - 1, "limiar": "5%",
                      "fonte": "relatório de pesquisa congelado do tema (campo 'pesquisa')",
                      "funcoes": "h64, kgramas, winnow, contencao do 138 (importadas da árvore sintática)",
                      "faixas": f"{B} reamostras; pares criador × tema (42) e criadores (7)"},
       "relatorios": {t: {"palavras": len(P[t]["toks"]), "impressoes": len(P[t]["FP"]), "tema": PESQ[t]["tema"]} for t in TEMAS},
       "n": {g: len(L) for g, L in G.items()}}

# ------------------------------------------------------------------ 1. resumo por condição
res = {}
for g, L in G.items():
    res[g] = {"recebe_pesquisa": g in COM_PESQ,
              "contencao_pesquisa": dist([d["pesq"] for d in L]),
              "contencao_pesquisa_exclusiva": dist([d["pesq_exclusiva"] for d in L]),
              "contencao_outros_temas": dist([d["pesq_outros_temas"] for d in L]),
              "faixa_pares": faixa_pares(por_par(g, lambda d: d["pesq"])),
              "faixa_criadores": faixa_criadores(por_par(g, lambda d: d["pesq"])),
              "maior_trecho_pesquisa": trechos([d["trecho_pesq"] for d in L]),
              "maior_trecho_outros_temas": trechos([d["trecho_outros_temas"] for d in L]),
              "regra_atual_com_pesquisa": {"reprova_pct": r(100 * np.mean([d["regra_pesq"]["reprova"] for d in L]), 1),
                                           "cobertura_media_pct": r(np.mean([d["regra_pesq"]["cob"] for d in L])),
                                           "so_cobertura_pct": r(100 * np.mean([d["regra_pesq"]["cob"] > 5 for d in L]), 1),
                                           "so_trecho_pct": r(100 * np.mean([d["regra_pesq"]["maior"] > 8 for d in L]), 1)},
              "contencao_criador": {"bruta": dist([d["criador_bruta"] for d in L]),
                                    "sem_bordoes": dist([d["criador_sem_bordoes"] for d in L])}}
out["1_resumo"] = res

# diferenças pareadas (pontos percentuais)
dif = {}
pp = {g: por_par(g, lambda d: d["pesq"]) for g in GRUPOS}
for a_, b_ in (("A3", "A2"), ("A3", "A1"), ("A2", "A1"), ("A3", "Genérico"), ("A2", "Genérico"), ("A1", "Genérico")):
    v = pp[a_] - pp[b_]
    porc = np.array([np.nanmean(v[PAR_C == i]) for i in range(7)])
    dif[f"{a_} − {b_}"] = {"pares": faixa_pares(v), "criadores": faixa_criadores(v),
                           "criadores_com_sinal_positivo": int((porc > 0).sum()),
                           "por_criador": {c: r(100 * porc[IDX[c]]) for c in SETE}}
out["1_diferencas_pp"] = dif

# ------------------------------------------------------------------ 2. por tema e por criador
out["2_por_tema"] = {t: {g: {"media": r(100 * np.mean([d["pesq"] for d in L if d["tema"] == t])),
                             "mediana": r(100 * np.median([d["pesq"] for d in L if d["tema"] == t])),
                             "pct_acima_5": r(100 * np.mean([d["pesq"] > LIM for d in L if d["tema"] == t]), 1),
                             "maior_trecho_max": int(max(d["trecho_pesq"] for d in L if d["tema"] == t)),
                             "maior_trecho_mediana": r(np.median([d["trecho_pesq"] for d in L if d["tema"] == t]), 1)}
                         for g, L in G.items()} for t in TEMAS}
out["2_por_criador"] = {c: {g: {"media": r(100 * np.mean([d["pesq"] for d in L if d["criador"] == c])),
                                "mediana": r(100 * np.median([d["pesq"] for d in L if d["criador"] == c])),
                                "pct_acima_5": r(100 * np.mean([d["pesq"] > LIM for d in L if d["criador"] == c]), 1),
                                "maior_trecho_max": int(max(d["trecho_pesq"] for d in L if d["criador"] == c)),
                                "maior_trecho_mediana": r(np.median([d["trecho_pesq"] for d in L if d["criador"] == c]), 1)}
                            for g, L in G.items()} for c in SETE}
# maiores trechos da A3 e da A2 (para ler o que é copiado)
out["2_maiores_trechos"] = {g: [{"palavras": d["trecho_pesq"], "trecho": d["trecho_pesq_txt"], "criador": d["criador"],
                                 "tema": d["tema"], "amostra": d["amostra"], "contencao_pct": r(100 * d["pesq"])}
                                for d in sorted(G[g], key=lambda d: -d["trecho_pesq"])[:8]] for g in ("A1", "A2", "A3")}

# ------------------------------------------------------------------ 3. matriz 7 × 7 roteiro do criador X × lidos de Y
mat = {}
for g in ("A1", "A2", "A3"):
    mat[g] = {}
    for med in ("bruta", "sem_bordoes"):
        mat[g][med] = {}
        for cr in SETE:
            Lc = [d for d in G[g] if d["criador"] == cr]
            linha = {}
            for cc in SETE:
                fc = FONTE_C[cc]
                vals = []
                for d in Lc:
                    b_, sb = m138.contencao(d["FP"], fc["uni"], fc["bord"])
                    vals.append(b_ if med == "bruta" else sb)
                linha[cc] = r(100 * np.mean(vals))
            mat[g][med][cr] = linha
    # porcentagem de roteiros com alguma impressão em comum (bruta)
    mat[g]["pct_com_alguma_impressao"] = {cr: {cc: r(100 * np.mean([len(d["FP"] & FONTE_C[cc]["uni"]) > 0
                                                                     for d in G[g] if d["criador"] == cr]), 1)
                                               for cc in SETE} for cr in SETE}
    diag = [mat[g]["bruta"][c][c] for c in SETE]
    fora = [mat[g]["bruta"][a][b] for a in SETE for b in SETE if a != b]
    mat[g]["resumo_bruta"] = {"diagonal_media": r(np.mean(diag)), "fora_media": r(np.mean(fora), 3),
                              "fora_max": r(max(fora)), "linhas_em_que_a_diagonal_e_o_maior": int(sum(
                                  mat[g]["bruta"][c][c] >= max(mat[g]["bruta"][c][o] for o in SETE if o != c) for c in SETE))}
# conferência com o 138
try:
    m138json = ler(DD / "138_plagio_winnowing_pt.json")["a_b_matrizes_pct"]
    difmax = max(abs(mat[g][med][a][b] - m138json[g][med][a][b]) for g in ("A1", "A2", "A3")
                 for med in ("bruta", "sem_bordoes") for a in SETE for b in SETE)
    out["3_conferencia_com_138"] = {"maior_diferenca_pp": r(difmax, 3)}
except Exception as e:  # noqa: BLE001
    out["3_conferencia_com_138"] = {"erro": str(e)}
out["3_matriz_7x7_pct"] = mat

# ------------------------------------------------------------------ 4. a cópia acompanha a régua e o juiz?
# régua v2 como no 136: perfil nos 104 nunca vistos, escala = mediana nos 84 lidos, margem por família
FAMS = list(m119.REGUAS[m119.V2])
R = [m119.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m119.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m119.ajustar(FAMS, NV)
DV = {f: m119.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
RP = [d for d in ROT if d["grupo"] in ("A1", "A2", "A3")]
docs = [m119.prep(d["texto"], d["criador"]) for d in RP]
N = {f: m119.dist_familia(AJ, Y, f, docs) / ESC[f] for f in FAMS}
TOT = sum(N[f] for f in FAMS)
ped = np.array([IDX[d["criador"]] for d in RP]); ii = np.arange(len(RP))
T2 = TOT.copy(); T2[ii, ped] = np.inf
riv = T2.argmin(1)
for i, d in enumerate(RP):
    d["marg"] = float(TOT[i, riv[i]] - TOT[i, ped[i]])
    d["marg_ritmo"] = float(N["ritmo"][i, riv[i]] - N["ritmo"][i, ped[i]])
    d["acerto"] = bool(d["marg"] > 0)
    d["pal_por_frase"] = float(docs[i]["F"]["ritmo_pal_sentenca"])
    d["atrib"] = SETE[int(TOT[i].argmin())]
conf = [d["atrib"] == itens134[(d["grupo"], d["amostra"], d["criador"], d["tema"])]["atribuido"]
        for d in RP if (d["grupo"], d["amostra"], d["criador"], d["tema"]) in itens134]
out["4_conferencia_regua"] = {"casados": len(conf), "mesmo_atribuido_que_134_pct": r(100 * np.mean(conf))}

CEL = PARES


def dentro_do_par(g, y, nome_y):
    """Inclinação de y sobre a cópia (em pontos percentuais) dentro do par criador × tema (cada par centrado)."""
    L = [d for d in RP if d["grupo"] == g]
    x = lambda d: 100 * d["pesq"]  # noqa: E731
    # pré-agrupa por par para acelerar a reamostragem
    porp = {p: ([x(d) for d in L if (d["criador"], d["tema"]) == p and y(d) is not None],
                [y(d) for d in L if (d["criador"], d["tema"]) == p and y(d) is not None]) for p in CEL}

    def calc(sel):
        num = den = syy = 0.0
        for p in sel:
            xs, ys = np.array(porp[p][0], float), np.array(porp[p][1], float)
            if len(xs) < 2:
                continue
            xc, yc = xs - xs.mean(), ys - ys.mean()
            num += (xc * yc).sum(); den += (xc ** 2).sum(); syy += (yc ** 2).sum()
        return (num / den if den else np.nan), (num / np.sqrt(den * syy) if den and syy else np.nan)
    b, rr = calc(CEL)
    bp = np.array([calc([CEL[j] for j in idx]) for idx in BOOT_P[:2000]])
    bc = np.array([calc([p for i in idx for p in CEL if IDX[p[0]] == i]) for idx in BOOT_C[:2000]])
    return {"y": nome_y, "inclinacao_por_ponto_pct": r(b, 4), "correlacao": r(rr, 3),
            "faixa_inclinacao_pares": [r(np.nanpercentile(bp[:, 0], 2.5), 4), r(np.nanpercentile(bp[:, 0], 97.5), 4)],
            "faixa_inclinacao_criadores": [r(np.nanpercentile(bc[:, 0], 2.5), 4), r(np.nanpercentile(bc[:, 0], 97.5), 4)],
            "faixa_correlacao_pares": [r(np.nanpercentile(bp[:, 1], 2.5), 3), r(np.nanpercentile(bp[:, 1], 97.5), 3)]}


ALVOS = {"margem_ritmo": lambda d: d["marg_ritmo"], "margem_total": lambda d: d["marg"],
         "nota_juiz": lambda d: d["juiz"], "palavras_por_frase": lambda d: d["pal_por_frase"]}
q4 = {"dentro_do_par": {g: {k: dentro_do_par(g, f, k) for k, f in ALVOS.items()} for g in COM_PESQ}}
# terços de cópia, por arquitetura
ters = {}
for g in COM_PESQ:
    L = [d for d in RP if d["grupo"] == g]
    cut = np.percentile([d["pesq"] for d in L], [100 / 3, 200 / 3])
    ters[g] = {}
    for nome, sel in (("terço baixo", lambda d: d["pesq"] <= cut[0]), ("terço médio", lambda d: cut[0] < d["pesq"] <= cut[1]),
                      ("terço alto", lambda d: d["pesq"] > cut[1])):
        s = [d for d in L if sel(d)]
        ters[g][nome] = {"n": len(s), "copia_media_pct": r(100 * np.mean([d["pesq"] for d in s])),
                         "margem_ritmo": r(np.mean([d["marg_ritmo"] for d in s]), 3),
                         "acerto_regua_pct": r(100 * np.mean([d["acerto"] for d in s]), 1),
                         "nota_juiz": r(np.mean([d["juiz"] for d in s if d["juiz"] is not None]))}
q4["tercos_de_copia"] = ters

# A2 e A3 que copiam no nível da coincidência (contenção ≤ p95 da A1, que não recebe a pesquisa) contra a A1 do
# mesmo par: se a vantagem de ritmo da A3 viesse da cópia, deveria sumir nesses roteiros.
LIM_BASE = float(np.percentile([d["pesq"] for d in G["A1"]], 95))
pouca = {"limite_pct": r(100 * LIM_BASE)}
for g in COM_PESQ:
    sel = [d for d in RP if d["grupo"] == g and d["pesq"] <= LIM_BASE]
    pouca[g] = {"n": len(sel), "pares_com_ao_menos_um": len({(d["criador"], d["tema"]) for d in sel})}
    for nome, f in (("margem_ritmo", lambda d: d["marg_ritmo"]), ("margem_total", lambda d: d["marg"]),
                    ("acerto", lambda d: 100.0 * d["acerto"]), ("nota_juiz", lambda d: d["juiz"])):
        acc_g, acc_1 = collections.defaultdict(list), collections.defaultdict(list)
        for d in sel:
            if f(d) is not None:
                acc_g[(d["criador"], d["tema"])].append(f(d))
        for d in RP:
            if d["grupo"] == "A1" and f(d) is not None:
                acc_1[(d["criador"], d["tema"])].append(f(d))
        v = np.array([np.mean(acc_g[p]) - np.mean(acc_1[p]) if acc_g[p] and acc_1[p] else np.nan for p in PARES])
        todos = np.array([np.mean([f(d) for d in RP if d["grupo"] == g and (d["criador"], d["tema"]) == p and f(d) is not None])
                          - np.mean(acc_1[p]) for p in PARES])
        pouca[g][f"{nome}: {g} pouca cópia − A1"] = {"pares": faixa_pares(v, 1), "criadores": faixa_criadores(v, 1)}
        pouca[g][f"{nome}: {g} todos − A1 (mesmos pares)"] = {"pares": faixa_pares(np.where(np.isnan(v), np.nan, todos), 1)}
q4["pouca_copia_contra_A1"] = pouca

# entre pares: a diferença A3 − A2 de cópia acompanha a diferença A3 − A2 de margem de ritmo e de nota?
entre = {}
for a_, b_ in (("A3", "A2"), ("A3", "A1")):
    dc = por_par(a_, lambda d: 100 * d["pesq"]) - por_par(b_, lambda d: 100 * d["pesq"])
    for nome, f in (("margem_ritmo", lambda d: d["marg_ritmo"]), ("nota_juiz", lambda d: d["juiz"] if d["juiz"] is not None else np.nan)):
        dy = por_par(a_, f) - por_par(b_, f)
        ok = ~np.isnan(dc) & ~np.isnan(dy)
        bs = []
        for idx in BOOT_P[:2000]:
            x_, y_ = dc[idx], dy[idx]
            k_ = ~np.isnan(x_) & ~np.isnan(y_)
            bs.append(np.corrcoef(x_[k_], y_[k_])[0, 1])
        porc_x = np.array([np.nanmean(dc[PAR_C == i]) for i in range(7)])
        porc_y = np.array([np.nanmean(dy[PAR_C == i]) for i in range(7)])
        entre[f"{a_} − {b_}: cópia × {nome}"] = {
            "correlacao_42_pares": r(np.corrcoef(dc[ok], dy[ok])[0, 1], 3),
            "faixa_pares": [r(np.nanpercentile(bs, 2.5), 3), r(np.nanpercentile(bs, 97.5), 3)],
            "correlacao_7_criadores": r(np.corrcoef(porc_x, porc_y)[0, 1], 3),
            "por_criador": {c: {"dif_copia_pp": r(porc_x[IDX[c]]), f"dif_{nome}": r(porc_y[IDX[c]], 3)} for c in SETE}}
q4["entre_pares"] = entre
# tabela por criador (A3 − A1 e A3 − A2 na margem de ritmo e na nota, ao lado da cópia da A3)
q4["por_criador"] = {c: {"copia_A2_pct": r(100 * np.mean([d["pesq"] for d in G["A2"] if d["criador"] == c])),
                         "copia_A3_pct": r(100 * np.mean([d["pesq"] for d in G["A3"] if d["criador"] == c])),
                         **{f"margem_ritmo_{g}": r(np.mean([d["marg_ritmo"] for d in RP if d["grupo"] == g and d["criador"] == c]), 3)
                            for g in ("A1", "A2", "A3")},
                         **{f"juiz_{g}": r(np.mean([d["juiz"] for d in RP if d["grupo"] == g and d["criador"] == c and d["juiz"] is not None]))
                            for g in ("A1", "A2", "A3")},
                         **{f"acerto_{g}_pct": r(100 * np.mean([d["acerto"] for d in RP if d["grupo"] == g and d["criador"] == c]), 1)
                            for g in ("A1", "A2", "A3")}} for c in SETE}
out["4_copia_x_regua_e_juiz"] = q4

# ------------------------------------------------------------------ 5. pista para o C4 da revisão interna (exploratória)
# O relatório usa travessão e negrito. O roteiro com travessão copia mais a pesquisa? (dentro do par)
TRAV = "—"
fmt = {"relatorios": {t: {"travessoes": PESQ[t]["pesquisa"].count(TRAV), "negritos": PESQ[t]["pesquisa"].count("**") // 2,
                          "palavras": len(P[t]["toks"])} for t in TEMAS}}
for g in ("A1", "A2", "A3"):
    L = G[g]
    com_t = [d for d in L if TRAV in d["texto"]]
    sem_t = [d for d in L if TRAV not in d["texto"]]
    v = np.array([np.mean([d["pesq"] for d in L if (d["criador"], d["tema"]) == p and TRAV in d["texto"]])
                  - np.mean([d["pesq"] for d in L if (d["criador"], d["tema"]) == p and TRAV not in d["texto"]])
                  if any(TRAV in d["texto"] for d in L if (d["criador"], d["tema"]) == p)
                  and any(TRAV not in d["texto"] for d in L if (d["criador"], d["tema"]) == p) else np.nan for p in PARES])
    fmt[g] = {"pct_com_travessao": r(100 * len(com_t) / len(L), 1),
              "copia_com_travessao_pct": r(100 * np.mean([d["pesq"] for d in com_t])) if com_t else None,
              "copia_sem_travessao_pct": r(100 * np.mean([d["pesq"] for d in sem_t])) if sem_t else None,
              "dentro_do_par_com_menos_sem_pp": {"pares_validos": int((~np.isnan(v)).sum()),
                                                 "pares": faixa_pares(v) if (~np.isnan(v)).sum() >= 5 else None}}
out["5_pista_travessao"] = fmt

# ------------------------------------------------------------------ itens
out["itens"] = [{"grupo": d["grupo"], "amostra": d["amostra"], "criador": d["criador"], "tema": d["tema"],
                 "pesq_pct": r(100 * d["pesq"]), "pesq_exclusiva_pct": r(100 * d["pesq_exclusiva"]),
                 "pesq_outros_temas_pct": r(100 * d["pesq_outros_temas"]), "maior_trecho_pesq": d["trecho_pesq"],
                 "trecho_pesq": d["trecho_pesq_txt"] if d["trecho_pesq"] >= 9 else "",
                 "regra_pesq_cob": r(d["regra_pesq"]["cob"]), "regra_pesq_maior": d["regra_pesq"]["maior"],
                 "criador_sem_bordoes_pct": r(100 * d["criador_sem_bordoes"]),
                 "margem_ritmo": r(d.get("marg_ritmo"), 4), "margem_total": r(d.get("marg"), 4), "juiz": d["juiz"]}
                for d in ROT]
(DD / "143_copia_da_pesquisa_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k not in ("itens", "3_matriz_7x7_pct", "2_por_tema", "2_por_criador")},
                 ensure_ascii=False, indent=1))
