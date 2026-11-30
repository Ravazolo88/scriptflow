"""Ablação nos roteiros gerados (04/11): as 15 combinações de famílias aplicadas aos roteiros dos temas de teste
(5 temas × 7 criadores; A1, A2, A3 com a regra contra o tique, 3 amostras cada; genérico 1 amostra). Perfil e escala
iguais aos da régua: perfil nos nunca vistos, escala pela mediana das distâncias dos lidos. Sem API.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt ~/tcc-estilo/.venv/bin/python experimentos/130_ablacao_regua_gerados.py <experimentos> experimentos/dados/130_ablacao_regua_gerados_pt.json"""
import importlib.util, itertools, json, sys, collections
import numpy as np

EXP, SAIDA = sys.argv[1], sys.argv[2]
sys.path.insert(0, EXP + "/.."); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP + "/119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
DADOS = EXP + "/dados/"
FAMS = list(m.REGUAS[m.V2])
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
ESC = {f: float(np.median([m.dist_familia(AJ, Y, f, VIS)[i, m.IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}

GRUPOS = {"A1": ["a1_sem_nao_e", "a1_sem_nao_e_r2", "a1_sem_nao_e_r3"],
          "A2": ["a2_sem_nao_e", "a2_sem_nao_e_r2", "a2_sem_nao_e_r3"],
          "A3": ["ficha_sem_nao_e", "ficha_sem_nao_e_r2", "ficha_sem_nao_e_r3"],
          "Genérico": ["a1_0"]}
docs = {}
for g, conds in GRUPOS.items():
    lst = []
    for c in conds:
        for r in json.load(open(f"{DADOS}temas_teste_roteiros_{c}_pt.json", encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                if g != "Genérico" or r["arq"] == "A1":
                    lst.append(m.prep(r["roteiro"], r["criador"]))
    docs[g] = lst
D = {g: {f: m.dist_familia(AJ, Y, f, lst) for f in FAMS} for g, lst in docs.items()}
print({g: len(v) for g, v in docs.items()}, flush=True)

rng = np.random.default_rng(20261104)
out = {"n": {g: len(v) for g, v in docs.items()}, "combinacoes": []}
for k in range(1, 5):
    for fs in itertools.combinations(FAMS, k):
        linha = {"familias": list(fs)}
        txt = []
        for g, lst in docs.items():
            tot = sum(D[g][f] / (ESC[f] + 1e-12) for f in fs)
            ac = (tot.argmin(1) == np.array([m.IDX[d["criador"]] for d in lst])).astype(float)
            bs = ac[rng.integers(0, len(ac), (5000, len(ac)))].mean(1)
            linha[g] = {"acerto": round(100 * ac.mean(), 1),
                        "faixa95": [round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)]}
            txt.append(f"{g} {linha[g]['acerto']:5.1f}")
        out["combinacoes"].append(linha)
        print(f"{' + '.join(fs):45s} " + " | ".join(txt), flush=True)
json.dump(out, open(SAIDA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("gravado", SAIDA)
