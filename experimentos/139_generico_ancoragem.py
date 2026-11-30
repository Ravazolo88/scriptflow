"""12/11 (reunião de 11/11, ponto 9): o controle Genérico, a ancoragem e o conhecimento prévio do modelo. Sem API.

O Genérico é o mesmo pedido da A1 sem as 12 transcrições: recebe o nome do criador (o identificador do corpus, como
"AtilaIamarino"), o tema, o tamanho típico e as proporções de abertura e fechamento, e a instrução "use o que você
sabe sobre esse criador". Por isso ele é, ao mesmo tempo, o controle da ancoragem e um teste de conhecimento prévio.

Perguntas:
  1. Por criador: acerto da régua da A1 e do Genérico, razão A1/Genérico, posição média do criador pedido no ranking
     dos 7, nota do juiz e destino dos erros do Genérico.
  2. Ímã do Drauzio: o Genérico vai para o Drauzio em 69% dos casos. Acerto "descontado" do ímã (régua só com os
     outros 6 candidatos; posição do criador pedido entre os outros 6) e a razão A1/Genérico com e sem o Drauzio,
     com faixas de 95% por reamostragem dos pares criador × tema.
  3. Conhecimento prévio: (a) nota do juiz cego por criador (o juiz não tem o ímã da régua); (b) deslocamento
     específico: quanto pedir o criador c aproxima o texto do perfil de c, comparado com os textos pedidos para os
     outros 6 criadores no mesmo tema (desconta o registro padrão do modelo, que vale para todos os pedidos);
     (c) de que família vem o ímã; (d) se o texto cita o próprio nome do criador.
Análise exploratória, feita depois de ver os dados da rodada final.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/139_generico_ancoragem.py
Saída: dados/139_generico_ancoragem_pt.json"""
import collections, importlib.util, json, pathlib, re, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = list(m.SETE), m.IDX
DRZ = "DrauzioVarella"
OUTROS6 = [c for c in SETE if c != DRZ]
DD = EXP / "dados"
rng = np.random.default_rng(20261112)
B = 5000
GRUPOS = ["A1", "A2", "A3", "A1 sem lista", "Genérico"]

itens = json.loads((DD / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))
por = collections.defaultdict(list)
for it in itens:
    por[it["grupo"]].append(it)
TEMAS = sorted({it["tema"] for it in itens})


def r1(x, k=1):
    return None if x is None else round(float(x), k)


def mat(it):
    return np.array([it["dist_7"][c] for c in SETE], float)


def rank_entre(it, candidatos):
    """Posição (1 = mais perto) do criador pedido entre os candidatos."""
    d = it["dist_7"]
    alvo = d[it["criador"]]
    return 1 + sum(1 for c in candidatos if c != it["criador"] and d[c] < alvo)


def acerta6(it):
    d = it["dist_7"]
    return min(OUTROS6, key=lambda c: d[c]) == it["criador"]


# ------------------------------------------------------------------ reamostragem dos pares criador × tema
def pares(L, f):
    cel = collections.defaultdict(list)
    for it in L:
        cel[(it["criador"], it["tema"])].append(f(it))
    return {k: np.mean(v) for k, v in cel.items()}


def faixa_media(L, f, escala=100.0):
    p = pares(L, f); ks = sorted(p); v = np.array([p[k] for k in ks])
    bs = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
    return [r1(escala * v.mean()), r1(escala * np.percentile(bs, 2.5)), r1(escala * np.percentile(bs, 97.5)), len(ks)]


def faixa_razao(La, Lb, fa, fb):
    """Razão média(A)/média(B) com os mesmos pares criador × tema sorteados para os dois grupos."""
    pa, pb = pares(La, fa), pares(Lb, fb); ks = sorted(set(pa) & set(pb))
    a = np.array([pa[k] for k in ks]); b = np.array([pb[k] for k in ks])
    idx = rng.integers(0, len(ks), (B, len(ks)))
    ra = a[idx].mean(1) / np.maximum(b[idx].mean(1), 1e-9)
    return {"A1": r1(100 * a.mean()), "Genérico": r1(100 * b.mean()), "razao": r1(a.mean() / b.mean(), 2),
            "faixa95": [r1(np.percentile(ra, 2.5), 2), r1(np.percentile(ra, 97.5), 2)], "pares": len(ks)}


def faixa_simples(v, escala=1.0, k=2):
    v = np.asarray(v, float)
    if not len(v):
        return None
    bs = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
    return [r1(escala * v.mean(), k), r1(escala * np.percentile(bs, 2.5), k), r1(escala * np.percentile(bs, 97.5), k), len(v)]


out = {"nota": "Análise exploratória, feita depois de ver os dados da rodada final. Sem chamada paga.",
       "acaso": {"entre 7": round(100 / 7, 1), "entre 6": round(100 / 6, 1), "posicao_media_7": 4.0, "posicao_media_6": 3.5}}

# ------------------------------------------------------------------ 1. por criador
A1, GEN = por["A1"], por["Genérico"]
porc = {}
for c in SETE:
    a = [i for i in A1 if i["criador"] == c]; g = [i for i in GEN if i["criador"] == c]
    ha, hg = np.mean([i["regua"] for i in a]), np.mean([i["regua"] for i in g])
    erros = collections.Counter(i["atribuido"] for i in g if not i["regua"])
    porc[c] = {
        "n_A1": len(a), "n_Genérico": len(g),
        "acerto_A1": r1(100 * ha), "acerto_Genérico": r1(100 * hg),
        "razao_A1_Genérico": r1(ha / hg, 2) if hg else None,
        "posicao_media_A1": r1(np.mean([i["posicao"] for i in a]), 2), "posicao_media_Genérico": r1(np.mean([i["posicao"] for i in g]), 2),
        "juiz_A1": r1(np.mean([i["juiz"] for i in a if i["juiz"] is not None]), 2),
        "juiz_Genérico": r1(np.mean([i["juiz"] for i in g if i["juiz"] is not None]), 2),
        "juiz_A1_menos_Genérico": r1(np.mean([i["juiz"] for i in a if i["juiz"] is not None]) - np.mean([i["juiz"] for i in g if i["juiz"] is not None]), 2),
        "juiz_Genérico_faixa": faixa_simples([i["juiz"] for i in g if i["juiz"] is not None]),
        "erros_Genérico_destino": dict(erros.most_common()),
        "erros_Genérico_pct_no_Drauzio": r1(100 * erros.get(DRZ, 0) / max(sum(erros.values()), 1)),
        # sem o Drauzio como candidato (só para os 6 outros criadores)
        "acerto6_A1": None if c == DRZ else r1(100 * np.mean([acerta6(i) for i in a])),
        "acerto6_Genérico": None if c == DRZ else r1(100 * np.mean([acerta6(i) for i in g])),
        "posicao6_A1": None if c == DRZ else r1(np.mean([rank_entre(i, OUTROS6) for i in a]), 2),
        "posicao6_Genérico": None if c == DRZ else r1(np.mean([rank_entre(i, OUTROS6) for i in g]), 2),
    }
    if c != DRZ:
        h6a, h6g = np.mean([acerta6(i) for i in a]), np.mean([acerta6(i) for i in g])
        porc[c]["razao6_A1_Genérico"] = r1(h6a / h6g, 2) if h6g else None
out["1_por_criador"] = porc

# ------------------------------------------------------------------ 2. o ímã do Drauzio
outros = {g: [i for i in por[g] if i["criador"] != DRZ] for g in GRUPOS}
out["2_ima"] = {
    "pct_ao_Drauzio_pedido_outro": {g: r1(100 * np.mean([i["atribuido"] == DRZ for i in outros[g]])) for g in GRUPOS},
    "pct_ao_Drauzio_por_criador_pedido_Genérico": {c: r1(100 * np.mean([i["atribuido"] == DRZ for i in GEN if i["criador"] == c])) for c in OUTROS6},
    "Drauzio_pedido_acerto_Genérico": porc[DRZ]["acerto_Genérico"],
}
out["2_razoes"] = {
    "todos (7 criadores, 7 candidatos)": faixa_razao(A1, GEN, lambda i: i["regua"], lambda i: i["regua"]),
    "sem os pedidos do Drauzio (6 criadores, 7 candidatos)": faixa_razao(outros["A1"], outros["Genérico"], lambda i: i["regua"], lambda i: i["regua"]),
    "sem o Drauzio (6 criadores, 6 candidatos)": faixa_razao(outros["A1"], outros["Genérico"], acerta6, acerta6),
}
out["2_acertos_por_grupo"] = {g: {"7 criadores, 7 candidatos": faixa_media(por[g], lambda i: i["regua"]),
                                  "6 criadores, 7 candidatos": faixa_media(outros[g], lambda i: i["regua"]),
                                  "6 criadores, 6 candidatos": faixa_media(outros[g], acerta6),
                                  "posicao media entre 7": faixa_media(por[g], lambda i: i["posicao"], 1.0),
                                  "posicao media entre os 6 (sem Drauzio)": faixa_media(outros[g], lambda i: rank_entre(i, OUTROS6), 1.0),
                                  "top2 entre os 6 (sem Drauzio)": faixa_media(outros[g], lambda i: rank_entre(i, OUTROS6) <= 2)}
                              for g in GRUPOS}

# ------------------------------------------------------------------ 3. recomputa as distâncias por família
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}

rot = {"A1": [], "Genérico": []}
for cond, g in (("padrao", "A1"), ("generico", "Genérico")):
    for k in range(1, 11):
        for r in json.loads((DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r["arq"] == "A1" and (r.get("roteiro") or "").strip():
                rot[g].append(r)
DF, TOT, DOCS = {}, {}, {}
for g, L in rot.items():
    DOCS[g] = [m.prep(r["roteiro"], r["criador"]) for r in L]
    DF[g] = {f: m.dist_familia(AJ, Y, f, DOCS[g]) / (ESC[f] + 1e-12) for f in FAMS}
    TOT[g] = sum(DF[g][f] for f in FAMS)
conf = {g: r1(100 * np.mean([SETE[int(np.argmin(TOT[g][i]))] == d["criador"] for i, d in enumerate(DOCS[g])])) for g in rot}
out["3_conferencia"] = {"acerto_recomputado": conf, "acerto_itens_134": {g: r1(100 * np.mean([i["regua"] for i in por[g]])) for g in rot},
                        "n": {g: len(rot[g]) for g in rot}, "escala": {f: round(ESC[f], 3) for f in FAMS}}

# 3c. de que família vem o ímã: em cada família sozinha, % dos textos pedidos para outro criador que ficam mais perto
# do Drauzio; e o mesmo nos vídeos reais (lidos, perfil nos nunca vistos)
ima_fam = {}
for g in rot:
    sel = [i for i, d in enumerate(DOCS[g]) if d["criador"] != DRZ]
    ima_fam[g] = {f: r1(100 * np.mean([int(np.argmin(DF[g][f][i])) == IDX[DRZ] for i in sel])) for f in FAMS}
    ima_fam[g]["soma das 4 (régua)"] = r1(100 * np.mean([int(np.argmin(TOT[g][i])) == IDX[DRZ] for i in sel]))
selv = [i for i, d in enumerate(VIS) if d["criador"] != DRZ]
ima_fam["vídeos reais lidos (72 de outros criadores)"] = {f: r1(100 * np.mean([int(np.argmin(DV[f][i] / ESC[f])) == IDX[DRZ] for i in selv])) for f in FAMS}
ima_fam["vídeos reais lidos (72 de outros criadores)"]["soma das 4 (régua)"] = r1(100 * np.mean([int(np.argmin(sum(DV[f][i] / ESC[f] for f in FAMS))) == IDX[DRZ] for i in selv]))
out["3c_ima_por_familia_pct_ao_Drauzio"] = ima_fam

# 3b. deslocamento específico: no mesmo tema, distância ao perfil de c dos textos pedidos para c contra a dos textos
# pedidos para os outros 6. Positivo = pedir c aproxima o texto de c. Desconta o registro padrão do modelo.
def deslocamento(g, c, fam=None):
    M = TOT[g] if fam is None else DF[g][fam]
    j = IDX[c]
    difs = []
    for t in sorted({r["tema_id"] for r in rot[g]}):
        a = [M[i, j] for i, r in enumerate(rot[g]) if r["tema_id"] == t and r["criador"] == c]
        b = [M[i, j] for i, r in enumerate(rot[g]) if r["tema_id"] == t and r["criador"] != c]
        if a and b:
            difs.append((np.mean(b) - np.mean(a), a, b))
    val = float(np.mean([x[0] for x in difs]))
    bs = []
    for _ in range(2000):
        s = []
        for _, a, b in difs:
            aa = np.asarray(a)[rng.integers(0, len(a), len(a))]; bb = np.asarray(b)[rng.integers(0, len(b), len(b))]
            s.append(bb.mean() - aa.mean())
        bs.append(np.mean(s))
    return [round(val, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


desl = {}
for c in SETE:
    da, dg = deslocamento("A1", c), deslocamento("Genérico", c)
    desl[c] = {"A1": da, "Genérico": dg, "Genérico_sobre_A1_pct": r1(100 * dg[0] / da[0]) if da[0] > 0 else None,
               "por_familia": {f: {"A1": deslocamento("A1", c, f)[0], "Genérico": deslocamento("Genérico", c, f)[0]} for f in FAMS}}
out["3b_deslocamento_especifico"] = desl

# distância média de cada grupo ao perfil do Drauzio e ao do criador pedido (contexto do ímã)
out["3b_distancias_medias"] = {g: {"ao_Drauzio (pedido outro)": r1(np.mean([TOT[g][i, IDX[DRZ]] for i, d in enumerate(DOCS[g]) if d["criador"] != DRZ]), 2),
                                   "ao_pedido (pedido outro)": r1(np.mean([TOT[g][i, IDX[d["criador"]]] for i, d in enumerate(DOCS[g]) if d["criador"] != DRZ]), 2),
                                   "ao_Drauzio (pedido Drauzio)": r1(np.mean([TOT[g][i, IDX[DRZ]] for i, d in enumerate(DOCS[g]) if d["criador"] == DRZ]), 2)}
                               for g in rot}
out["3b_distancias_medias"]["vídeos reais lidos"] = {
    "ao_Drauzio (outro criador)": r1(np.mean([sum(DV[f][i, IDX[DRZ]] / ESC[f] for f in FAMS) for i in selv]), 2),
    "ao_próprio (outro criador)": r1(np.mean([sum(DV[f][i, IDX[VIS[i]["criador"]]] / ESC[f] for f in FAMS) for i in selv]), 2)}

# 3d. o texto cita o nome do criador? (sinal de que o modelo "sabe quem é")
NOMES = {"AtilaIamarino": r"\b[aá]tila\b", "DrauzioVarella": r"\bdrauzio\b", "ManualDoMundo": r"\bmanual do mundo\b|\biberê\b",
         "CienciaTodoDia": r"\bci[eê]ncia todo dia\b|\bpedro loos\b", "Nerdologia": r"\bnerdologia\b", "VoceSabia": r"\bvoc[eê] sabia\b",
         "PauloJubilut": r"\bjubilut\b|\bbiologia total\b"}
cita = {}
for c, rx in NOMES.items():
    pr = re.compile(rx, re.I)
    cita[c] = {"Genérico": r1(100 * np.mean([bool(pr.search(r["roteiro"])) for r in rot["Genérico"] if r["criador"] == c])),
               "A1": r1(100 * np.mean([bool(pr.search(r["roteiro"])) for r in rot["A1"] if r["criador"] == c])),
               "vídeos reais (188)": r1(100 * np.mean([bool(pr.search(d["texto"])) for d in R if d["criador"] == c]))}
out["3d_cita_o_nome_pct"] = {"padroes": NOMES, "pct": cita,
                             "nota": "VoceSabia: o padrão é a fórmula 'você sabia', que também é o nome; não indica conhecimento do canal."}

# juiz por grupo (todos os criadores e sem os pedidos do Drauzio) e diferença pareada A1 − Genérico por par criador × tema
def _juiz(i):
    return i["juiz"] if i["juiz"] is not None else np.nan


def faixa_dif(La, Lb, f):
    pa, pb = pares(La, f), pares(Lb, f); ks = sorted(set(pa) & set(pb))
    d = np.array([pa[k] - pb[k] for k in ks])
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return [r1(d.mean(), 2), r1(np.percentile(bs, 2.5), 2), r1(np.percentile(bs, 97.5), 2), len(ks)]


comj = {g: [i for i in por[g] if i["juiz"] is not None] for g in GRUPOS}
out["juiz"] = {
    "media_por_grupo": {g: faixa_media(comj[g], _juiz, 1.0) for g in GRUPOS},
    "media_sem_pedidos_do_Drauzio": {g: faixa_media([i for i in comj[g] if i["criador"] != DRZ], _juiz, 1.0) for g in GRUPOS},
    "A1_menos_Genérico": faixa_dif(comj["A1"], comj["Genérico"], _juiz),
    "A1_menos_Genérico_sem_Drauzio": faixa_dif([i for i in comj["A1"] if i["criador"] != DRZ], [i for i in comj["Genérico"] if i["criador"] != DRZ], _juiz),
    "sem_nota": {g: sum(1 for i in por[g] if i["juiz"] is None) for g in GRUPOS},
}

# a pesquisa congelada dos 6 temas cita algum dos 7 criadores? (o material do criador vem só do corpus)
pq = json.loads((DD / "rodada_final_pesquisa_6temas_pt.json").read_text(encoding="utf-8"))
rxc = re.compile(r"drauzio|[aá]tila|iamarino|jubilut|nerdologia|manual do mundo|iber[eê]|ci[eê]ncia todo dia|voc[eê] sabia", re.I)
out["pesquisa_cita_criador"] = {k: sorted({x.lower() for x in rxc.findall(v["pesquisa"] + " " + json.dumps(v.get("fontes"), ensure_ascii=False))}) for k, v in pq.items()}

(DD / "139_generico_ancoragem_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
