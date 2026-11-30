"""177d (C02): recontar as marcas de fala sem tirar os acentos e medir o efeito no acerto da régua (84 lidos e 104 reservados,
deixando um de fora, como no 172) e quantas ocorrências mudam. SEM API.
As 66 marcas (48 palavras + 18 expressões; extrator_deterministico.ORAIS_1/ORAIS_2) são escritas com a grafia correta
(né, aí, então, tá, tô, cê, já, lá, também, é isso, não é, dá uma, só que...). A contagem acentuada usa o texto em minúsculas,
sem pontuação e COM acento; as taxas são por 100 palavras, como antes, e entram na régua com os mesmos nomes de traço.
Uso (WSL): .venv/bin/python experimentos/177d_marcas_com_acento.py"""
import collections, importlib.util, json, pathlib, re, sys, unicodedata
import numpy as np
EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
ex = m.ex
ACENTO = {"ne": "né", "ai": "aí", "entao": "então", "ta": "tá", "to": "tô", "ce": "cê", "serio": "sério", "alias": "aliás",
          "ja": "já", "la": "lá", "tambem": "também", "voce": "você", "ate": "até", "so": "só", "da": "dá"}
def acc(w): return " ".join(ACENTO.get(p, p) for p in w.split())
ESPECIAIS = {"e ai": "é aí" , "nao e": "não é", "e isso": "é isso", "pois e": "pois é"}
O1 = {w: ACENTO.get(w, w) for w in ex.ORAIS_1}
O2 = {b: ESPECIAIS.get(b, acc(b)) for b in ex.ORAIS_2}
O2["e ai"] = "e aí"  # "e aí" (e + aí), não "é aí"
print("lista com acento:", O1, O2, sep="\n")
def norm_ac(t):
    t = unicodedata.normalize("NFC", t.lower())
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())
def contar_ac(texto):
    ws = norm_ac(texto).split(); n = max(len(ws), 1); bi = [" ".join(p) for p in zip(ws, ws[1:])]
    c = {f"fala_{w}": ws.count(a) for w, a in O1.items()}
    c.update({f"fala_{b.replace(' ', '_')}": bi.count(a) for b, a in O2.items()})
    return c, n
def contar_sem(texto):
    ws = ex.norm(texto).split(); n = max(len(ws), 1); bi = [" ".join(p) for p in zip(ws, ws[1:])]
    c = {f"fala_{w}": ws.count(w) for w in O1}
    c.update({f"fala_{b.replace(' ', '_')}": bi.count(b) for b in O2})
    return c, n

R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
# ocorrências
tot_sem, tot_ac = collections.Counter(), collections.Counter()
for d in R:
    cs, _ = contar_sem(d["texto"]); ca, n = contar_ac(d["texto"])
    tot_sem.update(cs); tot_ac.update(ca)
    d["F2"] = {**d["F"], **{k: 100 * v / n for k, v in ca.items()}}
    # confere que a contagem sem acento reproduz o extrator
    assert all(abs(100 * cs[k] / n - d["F"][k]) < 1e-9 for k in cs), "contagem sem acento não reproduz o extrator"
mudam = {k: (tot_sem[k], tot_ac[k]) for k in tot_sem if tot_sem[k] != tot_ac[k]}
tot_s, tot_a = sum(tot_sem.values()), sum(tot_ac.values())
print("textos:", len(R), "| ocorrências sem acento:", tot_s, "| com acento:", tot_a, "| diferença:", tot_s - tot_a)
for k, (a, b) in sorted(mudam.items(), key=lambda kv: -(kv[1][0] - kv[1][1])): print(f"  {k:24s} sem acento {a:5d} -> com acento {b:5d}  ({b - a:+d})")
# textos com ao menos uma marca mudada
nmud = sum(any(contar_sem(d["texto"])[0][k] != contar_ac(d["texto"])[0][k] for k in tot_sem) for d in R)
print("textos em que alguma contagem muda:", nmud, "de", len(R))

FAMS = list(m.REGUAS[m.V2]); SETE, IDX = m.SETE, m.IDX
def rodar(chave):
    docs = [{**d, "F": d[chave]} for d in R]
    NV = [d for d in docs if d["part"] == "nv"]; VIS = [d for d in docs if d["part"] == "visto"]
    AJ, Y = m.ajustar(FAMS, NV)
    DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
    ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
    NVn = {f: np.zeros((len(NV), 7)) for f in FAMS}
    for i, d in enumerate(NV):
        aj, y = m.ajustar(FAMS, [x for j, x in enumerate(NV) if j != i])
        for f in FAMS: NVn[f][i] = m.dist_familia(aj, y, f, [d])[0]
    res = {}
    for nome, fs in (("régua (4 famílias)", FAMS), ("só marcas de fala", ["marcas de fala"]), ("sem marcas de fala", [f for f in FAMS if f != "marcas de fala"])):
        a_v = [int(sum(DV[f][i] / ESC[f] for f in fs).argmin()) == IDX[d["criador"]] for i, d in enumerate(VIS)]
        a_n = [int(sum(NVn[f][i] / ESC[f] for f in fs).argmin()) == IDX[d["criador"]] for i, d in enumerate(NV)]
        res[nome] = {"lidos_84": [int(sum(a_v)), len(a_v), round(100 * np.mean(a_v), 1)],
                     "reservados_104_loo": [int(sum(a_n)), len(a_n), round(100 * np.mean(a_n), 1)]}
    return res
sem, com = rodar("F"), rodar("F2")
for k in sem: print(k, "| sem acento", sem[k], "| com acento", com[k])
(EXP / "dados" / "177d_marcas_com_acento_pt.json").write_text(json.dumps(
    {"lista_palavras": O1, "lista_expressoes": O2, "ocorrencias_sem_acento": tot_s, "ocorrencias_com_acento": tot_a,
     "marcas_que_mudam": {k: {"sem_acento": a, "com_acento": b} for k, (a, b) in mudam.items()}, "textos_afetados": nmud, "n_textos": len(R),
     "acerto_sem_acento": sem, "acerto_com_acento": com}, ensure_ascii=False, indent=1), encoding="utf-8")
