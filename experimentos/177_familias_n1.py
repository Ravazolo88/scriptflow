"""177 (C04/C79): acerto das combinações de famílias do Apêndice A.4 nos 30 vídeos novos (N1), com Wilson. SEM API.

Mesmo procedimento do familias_regua_base188_loo_script.py (base de 188 transcrições; melhor distância por família e
escala = mediana das distâncias ao criador certo, ambas medidas no deixa-um-de-fora da base de 188). Os 30 vídeos do
N1 (corpus/pt/n1.json) são atribuídos contra a média de referência das 188 inteiras. Também refaz o acerto das 188
(deixa-um-de-fora) com contagem inteira e Wilson.
Uso (WSL): .venv/bin/python experimentos/177_familias_n1.py
"""
import importlib.util, json, math, pathlib, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
sp = importlib.util.spec_from_file_location("m92", EXP / "92_regua_roteiro_v2.py")
m92 = importlib.util.module_from_spec(sp); sys.argv = [sys.argv[0]]; sp.loader.exec_module(m92)
ex = m92._mod("ext", "extrator_deterministico.py")
SETE = m92.SETE; IDX = {c: i for i, c in enumerate(SETE)}


def ler(arq, part):
    out = []
    for c, vs in m92._ler(m92.RAIZ / "corpus" / "pt" / arq, {}).items():
        for v in vs:
            t = v["transcription"].strip()
            if c in SETE and t:
                out.append({"criador": c, "video": v["video"], "part": part, "texto": t})
    return out


def prep(d):
    d["F"] = ex.extrair(d["texto"]); d["ws"] = ex.norm(d["texto"]).split(); return d


BASE = [prep(d) for d in ler("transcriptions.json", "lidos") + ler("holdout.json", "holdout")
        + ler("reserva2.json", "reserva2") + ler("reserva3.json", "reserva3")]
N1 = [prep(d) for d in ler("n1.json", "n1")]
FAM = {"ritmo": m92.fam_extrator(ex, "ritmo"), "ritmo sem pontuação": m92.fam_ritmo_sem_pontuacao(ex),
       "palavras fixas": m92.fam_extrator(ex, "mfw"), "palavras do corpus 200": m92.fam_mfw_corpus(ex, 200),
       "letras 3": m92.fam_letras(3), "letras 4": m92.fam_letras(4), "marcas de fala": m92.fam_extrator(ex, "marcas_fala"),
       "metadiscurso por regra": m92.fam_extrator(ex, "metadiscurso")}
MET = ("euclidiana", "burrows", "cosseno")
COMBOS = {"1 fixas+ritmo": ["ritmo", "palavras fixas"],
          "2 palavras+letras": ["palavras do corpus 200", "letras 3"],
          "3 palavras+letras+ritmo s/ pont.": ["palavras do corpus 200", "letras 3", "ritmo sem pontuação"],
          "4 palavras+letras+ritmo+marcas (régua adotada)": ["palavras do corpus 200", "letras 3", "ritmo", "marcas de fala"],
          "5 todas de código": ["ritmo", "ritmo sem pontuação", "palavras do corpus 200", "letras 3", "letras 4",
                                "marcas de fala", "metadiscurso por regra"]}


def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - h), 1), round(100 * (c + h), 1)


def dist_para(treino, ytr, alvos):
    out = {}
    for f, aj in FAM.items():
        t = aj(treino); Xtr = np.vstack([t(d) for d in treino]); z = m92.padronizar(Xtr); ztr = z(Xtr)
        zte = z(np.vstack([t(d) for d in alvos]))
        for m in MET: out[(f, m)] = m92.distancias(m, ztr, ytr, zte)
    return out


n = len(BASE); y = np.array([d["criador"] for d in BASE])
D = {(f, m): np.zeros((n, 7)) for f in FAM for m in MET}
for i in range(n):
    idx = [j for j in range(n) if j != i]
    r = dist_para([BASE[j] for j in idx], y[idx], [BASE[i]])
    for k in D: D[k][i] = r[k][0]
ac = lambda Dm, yy: np.array([SETE[int(np.argmin(Dm[i]))] == yy[i] for i in range(len(yy))])
melhor = {f: max(MET, key=lambda m: ac(D[(f, m)], y).mean()) for f in FAM}
esc = {f: float(np.median([D[(f, melhor[f])][i, IDX[y[i]]] for i in range(n)])) for f in FAM}
y1 = np.array([d["criador"] for d in N1])
D1 = dist_para(BASE, y, N1)
res = {"n_base": n, "n_n1": len(N1), "melhor_distancia": melhor, "combos": {}}
for nome, fs in COMBOS.items():
    a188 = ac(sum(D[(f, melhor[f])] / (esc[f] + 1e-12) for f in fs), y)
    tot1 = sum(D1[(f, melhor[f])] / (esc[f] + 1e-12) for f in fs)
    a30 = ac(tot1, y1)
    res["combos"][nome] = {"acerto_188_loo": [int(a188.sum()), n, round(100 * a188.mean(), 1), wilson(int(a188.sum()), n)],
                           "acerto_30_novos": [int(a30.sum()), len(N1), round(100 * a30.mean(), 1), wilson(int(a30.sum()), len(N1))],
                           "por_criador_30": {c: [int(a30[y1 == c].sum()), int((y1 == c).sum())] for c in SETE if (y1 == c).any()}}
res["familias_sozinhas_30_novos"] = {f: round(100 * float(ac(D1[(f, melhor[f])], y1).mean()), 1) for f in FAM}
(DD / "177_familias_n1_pt.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for k, v in res["combos"].items(): print(k, v["acerto_188_loo"], v["acerto_30_novos"])
print(res["familias_sozinhas_30_novos"])
