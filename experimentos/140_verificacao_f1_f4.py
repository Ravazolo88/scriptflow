"""12/11 (reunião de 11/11, verificador): conferências independentes de F1, F2 e F4, sem API.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/140_verificacao_f1_f4.py
Saída: dados/140_verificacao_f1_f4_pt.json. A reprodução dos scripts 136 a 139 foi feita com cópias que gravam fora do projeto;
as cinco saídas JSON saíram idênticas byte a byte às gravadas."""
import collections, importlib.util, json, pathlib, re, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2]); SETE, IDX = list(m.SETE), m.IDX
DD = EXP / "dados"
rng = np.random.default_rng(7)
B = 4000
OUT = {}

itens = json.loads((DD / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))
por = collections.defaultdict(list)
for it in itens:
    por[it["grupo"]].append(it)
OUT["n_por_grupo"] = {g: len(v) for g, v in por.items()}


def boot_pairs(vals_by_pair):
    ks = sorted(vals_by_pair); v = np.array([vals_by_pair[k] for k in ks])
    bs = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
    return [round(float(v.mean()), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4), len(ks)]


def par_media(L, f):
    acc = collections.defaultdict(list)
    for x in L:
        acc[(x["criador"], x["tema"])].append(f(x))
    return {k: float(np.mean(v)) for k, v in acc.items()}


# ---------------------------------------------------------------- F4: razões e ímã a partir do 134
DRZ = "DrauzioVarella"; O6 = [c for c in SETE if c != DRZ]
def ac6(i):
    return min(O6, key=lambda c: i["dist_7"][c]) == i["criador"]
A1, GEN = por["A1"], por["Genérico"]
A1o = [i for i in A1 if i["criador"] != DRZ]; GENo = [i for i in GEN if i["criador"] != DRZ]
f4 = {}
f4["acerto7"] = {g: round(100 * np.mean([i["regua"] for i in por[g]]), 2) for g in por}
f4["6ped_7cand"] = {"A1": round(100 * np.mean([i["regua"] for i in A1o]), 2), "Gen": round(100 * np.mean([i["regua"] for i in GENo]), 2)}
f4["6ped_6cand"] = {"A1": round(100 * np.mean([ac6(i) for i in A1o]), 2), "Gen": round(100 * np.mean([ac6(i) for i in GENo]), 2)}
f4["ima_pct"] = {g: round(100 * np.mean([i["atribuido"] == DRZ for i in por[g] if i["criador"] != DRZ]), 2) for g in por}
f4["gen_total_ao_drauzio_pct_incl_drauzio"] = round(100 * np.mean([i["atribuido"] == DRZ for i in GEN]), 2)
f4["juiz"] = {g: round(float(np.mean([i["juiz"] for i in por[g] if i["juiz"] is not None])), 4) for g in por}
# acerto do Genérico por criador e citação do nome
f4["gen_por_criador"] = {c: round(100 * np.mean([i["regua"] for i in GEN if i["criador"] == c]), 1) for c in SETE}
OUT["F4"] = f4

# ---------------------------------------------------------------- textos
ROT = []
NOME = {"generico": "Genérico", "sem_lista": "A1 sem lista"}
for cond, arqs in {"padrao": ("A1", "A2", "A3"), "generico": ("A1",)}.items():
    for k in range(1, 11):
        for r in json.loads((DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in arqs and (r.get("roteiro") or "").strip():
                ROT.append({"grupo": NOME.get(cond, r["arq"]), "amostra": k, "criador": r["criador"], "tema": r["tema_id"], "texto": r["roteiro"]})
it134 = {(i["grupo"], int(i["amostra"]), i["criador"], i["tema"]): i for i in itens}
for d in ROT:
    d["it"] = it134.get((d["grupo"], d["amostra"], d["criador"], d["tema"]))

# nome citado no Genérico (o padrão "você sabia" casa com a fórmula)
RX_VS = re.compile(r"\bvoc[eê] sabia\b", re.I)
OUT["F4_vocesabia_formula_no_generico_pct"] = round(100 * np.mean([bool(RX_VS.search(d["texto"])) for d in ROT if d["grupo"] == "Genérico" and d["criador"] == "VoceSabia"]), 1)

# ---------------------------------------------------------------- F2: travessões e markdown
RE_TRAV = re.compile(r"[—–]"); RE_MD = re.compile(r"\*\*|^\s*#", re.M)
R = m.reais()
NVr = [d for d in R if d["part"] == "nv"]
REF = {c: [d for d in NVr if d["criador"] == c][:12] for c in SETE}
OUT["F2_travessao_roteiros"] = {g: int(sum(bool(RE_TRAV.search(d["texto"])) for d in ROT if d["grupo"] == g)) for g in ("A1", "A2", "A3", "Genérico")}
OUT["F2_markdown_pct"] = {g: round(100 * np.mean([bool(RE_MD.search(d["texto"])) for d in ROT if d["grupo"] == g]), 1) for g in ("A1", "A2", "A3")}
OUT["F2_travessao_refs_juiz"] = int(sum(bool(RE_TRAV.search(d["texto"])) for c in SETE for d in REF[c]))
OUT["F2_travessao_188_reais"] = int(sum(bool(RE_TRAV.search(d["texto"])) for d in R))
OUT["F2_refs_por_criador"] = {c: len(REF[c]) for c in SETE}

# ---------------------------------------------------------------- régua recalculada (sem deixa-um-de-fora)
Rp = [m.prep(d["texto"], d["criador"], part=d["part"]) for d in R]
NV = [d for d in Rp if d["part"] == "nv"]; VIS = [d for d in Rp if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
OUT["escala"] = ESC
P = [m.prep(d["texto"], d["criador"]) for d in ROT]
N = {f: m.dist_familia(AJ, Y, f, P) / ESC[f] for f in FAMS}
ped = np.array([IDX[d["criador"]] for d in ROT])
TOT = sum(N[f] for f in FAMS)
for i, d in enumerate(ROT):
    d["acerto"] = bool(TOT[i].argmin() == ped[i])
    d["ws"] = len(P[i]["ws"])
    oth = np.delete(TOT[i], ped[i]); d["marg"] = float(oth.min() - TOT[i, ped[i]])
    for nome, fs in (("sem_ritmo", [f for f in FAMS if f != "ritmo"]), ("so_ritmo", ["ritmo"])):
        t = sum(N[f][i] for f in fs); d[nome] = bool(t.argmin() == ped[i])
    for f in FAMS:
        d["own_" + f] = float(N[f][i, ped[i]])
        d["meanoth_" + f] = float(np.delete(N[f][i], ped[i]).mean())
OUT["conf_acerto_com_134"] = round(100 * np.mean([d["acerto"] == bool(d["it"]["regua"]) for d in ROT if d["it"]]), 2)
OUT["acerto"] = {g: round(100 * np.mean([d["acerto"] for d in ROT if d["grupo"] == g]), 1) for g in ("A1", "A2", "A3", "Genérico")}

# F1: diferenças pareadas sem ritmo e só ritmo, com faixa
f1 = {}
for nome in ("acerto", "sem_ritmo", "so_ritmo"):
    for o in ("A1", "A2"):
        a = par_media([d for d in ROT if d["grupo"] == "A3"], lambda d: 100 * d[nome])
        b = par_media([d for d in ROT if d["grupo"] == o], lambda d: 100 * d[nome])
        f1[f"{nome} A3 − {o}"] = boot_pairs({k: a[k] - b[k] for k in a})
# tamanho (palavras) por grupo e nos reais
f1["palavras_media"] = {g: round(float(np.mean([d["ws"] for d in ROT if d["grupo"] == g])), 1) for g in ("A1", "A2", "A3", "Genérico")}
f1["palavras_media_reais"] = {"lidos": round(float(np.mean([len(d["ws"]) for d in VIS])), 1), "nv": round(float(np.mean([len(d["ws"]) for d in NV])), 1)}
# distância de palavras/letras ao pedido e média aos outros 6 (centralidade), por grupo
f1["centralidade"] = {g: {f: {"ao_pedido": round(float(np.mean([d["own_" + f] for d in ROT if d["grupo"] == g])), 3),
                              "media_aos_outros6": round(float(np.mean([d["meanoth_" + f] for d in ROT if d["grupo"] == g])), 3)}
                          for f in FAMS} for g in ("A1", "A2", "A3")}
f1["centralidade_lidos"] = {f: {"ao_proprio": round(float(np.mean(DV[f][np.arange(len(VIS)), [IDX[d["criador"]] for d in VIS]] / ESC[f])), 3),
                                "media_aos_outros6": round(float(np.mean([np.delete(DV[f][i] / ESC[f], IDX[d["criador"]]).mean() for i, d in enumerate(VIS)])), 3)}
                            for f in FAMS}
# tamanho × distância de palavras dentro da A3 e da A1 (correlação de postos)
def rk(x):
    return np.argsort(np.argsort(x))
for g in ("A1", "A3"):
    L = [d for d in ROT if d["grupo"] == g]
    for f in ("palavras", "letras"):
        x = np.array([d["ws"] for d in L]); y = np.array([d["meanoth_" + f] for d in L])
        f1[f"corr_postos_tamanho_x_dist_media_{f}_{g}"] = round(float(np.corrcoef(rk(x), rk(y))[0, 1]), 3)
OUT["F1"] = f1

# ---------------------------------------------------------------- F2: correlação margem × juiz dentro da célula, com faixa
def spear(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    def rankdata(z):
        z = np.asarray(z, float); u, inv = np.unique(z, return_inverse=True)
        o = np.argsort(z, kind='mergesort'); r = np.empty(len(z)); r[o] = np.arange(len(z))
        return np.array([r[inv == j].mean() for j in range(len(u))])[inv]
    a, b = rankdata(x), rankdata(y)
    if a.std() == 0 or b.std() == 0:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])
try:
    pass
    tem_scipy = True
except Exception:
    tem_scipy = False
f2 = {"tem_scipy": tem_scipy}
if tem_scipy:
    for g in ("A1", "A2", "A3"):
        cel = collections.defaultdict(list)
        for d in ROT:
            if d["grupo"] == g and d["it"] and d["it"]["juiz"] is not None:
                cel[(d["criador"], d["tema"])].append(d)
        ks = sorted(cel)
        rho = {k: spear([d["marg"] for d in cel[k]], [d["it"]["juiz"] for d in cel[k]]) for k in ks}
        rho = {k: v for k, v in rho.items() if v == v}
        f2[f"margem_x_juiz_dentro_celula_{g}"] = boot_pairs(rho)
        # pooled por arquitetura (sem controle de par), para comparar
        L = [d for k in ks for d in cel[k]]
        f2[f"margem_x_juiz_pooled_{g}"] = round(spear([d["marg"] for d in L], [d["it"]["juiz"] for d in L]), 3)
        # pooled após centrar margem e juiz pela média do par (remove criador × tema)
        xc = np.concatenate([np.array([d["marg"] for d in cel[k]]) - np.mean([d["marg"] for d in cel[k]]) for k in ks])
        yc = np.concatenate([np.array([d["it"]["juiz"] for d in cel[k]]) - np.mean([d["it"]["juiz"] for d in cel[k]]) for k in ks])
        f2[f"margem_x_juiz_pearson_centrado_{g}"] = round(float(np.corrcoef(xc, yc)[0, 1]), 3)
# trio: régua × juiz, a partir do 134 (regua e juiz oficiais)
TR = collections.defaultdict(dict)
for i in itens:
    if i["grupo"] in ("A1", "A2", "A3"):
        TR[(i["criador"], i["tema"], int(i["amostra"]))][i["grupo"]] = i
TR = {k: v for k, v in TR.items() if len(v) == 3 and all(v[g]["juiz"] is not None for g in v)}
f2["trios"] = len(TR)
for o in ("A1", "A2"):
    tab = {}
    for nome, f in (("so_A3", lambda v: v["A3"]["regua"] and not v[o]["regua"]), ("ambas", lambda v: v["A3"]["regua"] and v[o]["regua"]),
                    ("nenhuma", lambda v: not v["A3"]["regua"] and not v[o]["regua"]), ("so_outra", lambda v: v[o]["regua"] and not v["A3"]["regua"])):
        L = [v for v in TR.values() if f(v)]
        tab[nome] = {"n": len(L), "dif": round(float(np.mean([v["A3"]["juiz"] - v[o]["juiz"] for v in L])), 3),
                     "outra_maior": sum(v[o]["juiz"] > v["A3"]["juiz"] for v in L), "empate": sum(v[o]["juiz"] == v["A3"]["juiz"] for v in L),
                     "A3_maior": sum(v[o]["juiz"] < v["A3"]["juiz"] for v in L)}
    f2["trio_" + o] = tab
both = [k for k, v in TR.items() if all(v["A3"]["regua"] and not v[o]["regua"] and v[o]["juiz"] > v["A3"]["juiz"] for o in ("A1", "A2"))]
uni = [k for k, v in TR.items() if any(v["A3"]["regua"] and not v[o]["regua"] and v[o]["juiz"] > v["A3"]["juiz"] for o in ("A1", "A2"))]
f2["ambos"] = len(both); f2["uniao"] = len(uni)
# terços da margem (no conjunto A1+A2+A3): juiz por arquitetura
L3 = [d for d in ROT if d["grupo"] in ("A1", "A2", "A3") and d["it"] and d["it"]["juiz"] is not None]
v = np.array([d["marg"] for d in L3]); c1, c2 = np.percentile(v, [33.3, 66.7])
f2["tercos_margem"] = {nome: {g: round(float(np.mean([d["it"]["juiz"] for d in L3 if d["grupo"] == g and f(d["marg"])])), 2) for g in ("A1", "A2", "A3")}
                       for nome, f in (("baixo", lambda x: x <= c1), ("medio", lambda x: c1 < x <= c2), ("alto", lambda x: x > c2))}
OUT["F2"] = f2

# ---------------------------------------------------------------- F1 juiz: regex CRIT em A1 e A3 (amostra para leitura)
CRIT = re.compile(r"empilh|dens[oa]s?\b|artigo|jornal[ií]s|enciclop|estat[ií]sticas|excesso de (dados|n[uú]meros|informa)|"
                  r"muitos (dados|n[uú]meros)|cheio de (dados|n[uú]meros)|texto escrito|lista de (dados|fatos)", re.I)
am = {}
for g in ("A1", "A3"):
    L = [i for i in por[g] if CRIT.search(i.get("justificativa") or "")]
    sel = rng.choice(len(L), size=min(8, len(L)), replace=False)
    am[g] = [L[j]["justificativa"] for j in sel]
OUT["amostra_CRIT"] = am
# exemplo do ManualDoMundo emoji amostra 3
for d in ROT:
    if d["grupo"] == "A3" and d["criador"] == "ManualDoMundo" and d["amostra"] == 3 and "emoji" in str(d["tema"]).lower():
        OUT["ex_MdM"] = {"inicio": d["texto"][:300], "just": d["it"]["justificativa"], "juiz": d["it"]["juiz"], "tema": d["tema"]}

(DD / "140_verificacao_f1_f4_pt.json").write_text(json.dumps(OUT, ensure_ascii=False, indent=1), encoding="utf-8")
print("ok")
