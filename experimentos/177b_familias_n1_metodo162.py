"""177b (C04/C79): as combinações cabíveis no código do 119/162 (perfil nos 104 reservados, escala na mediana dos 84 lidos)
nos 30 vídeos novos, com Wilson. Mesmo procedimento do 162 (que deu 63,3% para as 4 famílias). SEM API."""
import importlib.util, json, math, pathlib, sys
import numpy as np
EXP = pathlib.Path(__file__).resolve().parent; RAIZ = EXP.parent
sys.path.insert(0, str(RAIZ)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
sp2 = importlib.util.spec_from_file_location("w", EXP / "177_familias_n1.py")
def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(100 * (c - h), 1), round(100 * (c + h), 1)]
SETE, IDX = m.SETE, m.IDX
ALL = ["palavras", "letras", "ritmo", "marcas de fala", "palavras sem marcas de fala"]
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(ALL, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in ALL}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in ALL}
n1 = json.loads((RAIZ / "corpus" / "pt" / "n1.json").read_text(encoding="utf-8"))
V = [m.prep(v["transcription"].strip(), c, video=v["video"], part="n1") for c, vs in n1.items() for v in vs]
N = {f: m.dist_familia(AJ, Y, f, V) / ESC[f] for f in ALL}
COMB = {"palavras + letras": ["palavras", "letras"], "palavras + letras + ritmo (com pontuação)": ["palavras", "letras", "ritmo"],
        "palavras + letras + ritmo + marcas (régua adotada)": ["palavras", "letras", "ritmo", "marcas de fala"],
        "só palavras": ["palavras"], "só letras": ["letras"], "só ritmo": ["ritmo"], "só marcas de fala": ["marcas de fala"],
        "régua sem marcas de fala": ["palavras", "letras", "ritmo"]}
out = {}
for nome, fs in COMB.items():
    tot = sum(N[f] for f in fs)
    a = np.array([int(tot[i].argmin()) == IDX[d["criador"]] for i, d in enumerate(V)])
    out[nome] = {"acertos": int(a.sum()), "n": len(V), "pct": round(100 * a.mean(), 1), "wilson95": wilson(int(a.sum()), len(V))}
    print(nome, out[nome])
pathlib.Path(EXP / "dados" / "177b_familias_n1_metodo162_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
