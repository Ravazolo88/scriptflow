"""13/11: Conferência do teste com tema de vídeo real (efeito do tamanho do texto, tamanho igualado) e da A3 sem pesquisa (distância de ritmo ao criador pedido). Origem: verificação de 12/11 (verificacao-plano-fable-b.md).
Sem API. Só lê dados que já existem e imprime os números; a saída fica em dados/151_conferencia_tema_real_e_a3_sem_pesquisa_saida.txt.
Uso (WSL: COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/151_conferencia_tema_real_e_a3_sem_pesquisa.py > experimentos/dados/151_conferencia_tema_real_e_a3_sem_pesquisa_saida.txt)"""
import sys, json, pathlib, collections, importlib.util, re
import numpy as np
RAIZ = pathlib.Path(__file__).resolve().parent.parent
EXP = RAIZ / "experimentos"; DD = EXP / "dados"
sys.path.insert(0, str(RAIZ))
sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
L = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
FAMS = list(m.REGUAS[m.V2]); SETE, IDX = m.SETE, m.IDX
rng = np.random.default_rng(99)
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
print("NV", len(NV), "VIS", len(VIS))
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
tot = lambda aj, y, docs: sum(m.dist_familia(aj, y, f, docs) / ESC[f] for f in FAMS)
def fxc(v):  # v: por criador (7)
    v = np.asarray(v, float); bs = v[rng.integers(0, len(v), (10000, len(v)))].mean(1)
    return "%.3f (%.3f a %.3f)" % (v.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5))

# =============== ITEM 10
d146 = L(DD / "146_tema_de_video_real_pt.json")
print("chaves 146:", list(d146.keys()))
rots = []
for p in sorted((DD / "146_roteiros").glob("*.json")):
    j = L(p); rs = j["roteiros"] if isinstance(j, dict) else j
    rots += [r for r in rs if r.get("stage") == "done" and (r.get("roteiro") or "").strip()]
print("roteiros 146:", len(rots), collections.Counter(r["arq"] for r in rots), "custo", round(sum(r.get("custo_usd") or 0 for r in rots), 4),
      "modelos", collections.Counter(json.dumps(r.get("modelos_servidos"), sort_keys=True) for r in rots).most_common(3),
      "prov", collections.Counter(json.dumps(r.get("provedores"), sort_keys=True) for r in rots).most_common(3))
orig_info = d146["resultado"]["originais"]["por_tema"]
temas = list(orig_info)
its = []
LOO_real = []
# deixa-um-de-fora em TODOS os 104 reais: distância própria × nº de palavras (o tamanho do texto mexe na distância?)
for i, d in enumerate(NV):
    aj, y = m.ajustar(FAMS, [x for j, x in enumerate(NV) if j != i]); T = tot(aj, y, [d])[0]; ic = IDX[d["criador"]]
    LOO_real.append((d["criador"], d["video"], len(d["ws"]), T[ic], np.delete(T, ic).mean(), np.delete(T, ic).min() - T[ic], int(T.argmin()) == ic))
pw = np.array([x[2] for x in LOO_real]); dp = np.array([x[3] for x in LOO_real]); do = np.array([x[4] for x in LOO_real])
print("\n104 reais LOO: acerto %.1f | palavras mediana %d (min %d max %d)" % (100 * np.mean([x[6] for x in LOO_real]), np.median(pw), pw.min(), pw.max()))
rk=lambda v: np.argsort(np.argsort(v)).astype(float)
spearmanr=lambda a,b:(np.corrcoef(rk(a),rk(b))[0,1],)
print("  corr postos palavras × dist própria: %.2f | palavras × dist média aos outros 6: %.2f" % (spearmanr(pw, dp)[0], spearmanr(pw, do)[0]))
for lo, hi in ((0, 150), (150, 220), (220, 300), (300, 500), (500, 99999)):
    k = (pw >= lo) & (pw < hi)
    if k.sum(): print("  %4d–%5d palavras: n=%2d dist própria %.2f | aos outros %.2f | acerto %.0f%%" % (lo, hi, k.sum(), dp[k].mean(), do[k].mean(), 100 * np.mean([x[6] for x, kk in zip(LOO_real, k) if kk])))
res10 = collections.defaultdict(list)
trunc = collections.defaultdict(list)
for k in temas:
    o = orig_info[k]; c = o["criador"]; ic = IDX[c]
    od = next(d for d in NV if d["criador"] == c and d["video"] == o["video"])
    aj, y = m.ajustar(FAMS, [d for d in NV if d is not od])
    To = tot(aj, y, [od])[0]
    Lr = [r for r in rots if r["tema_id"] == k]
    docs = [m.prep(r["roteiro"], c) for r in Lr]
    T = tot(aj, y, docs)
    for j, r in enumerate(Lr):
        its.append(dict(arq=r["arq"], c=c, k=k, pal=len(docs[j]["ws"]), dp=T[j, ic], ok=int(T[j].argmin()) == ic, dif=T[j, ic] - To[ic],
                        difo=np.delete(T[j], ic).mean() - np.delete(To, ic).mean(), opal=len(od["ws"]), ook=int(To.argmin()) == ic, odp=To[ic]))
    # controle de tamanho: original e roteiros cortados no mesmo nº de palavras (o menor dos dois)
    for j, r in enumerate(Lr):
        n = min(len(r["roteiro"].split()), len(od["texto"].split()) if "texto" in od else 10**9)
        ot = " ".join(od["texto"].split()[:n]); gt = " ".join(r["roteiro"].split()[:n])
        a = tot(aj, y, [m.prep(ot, c)])[0]; b = tot(aj, y, [m.prep(gt, c)])[0]
        trunc[r["arq"]].append((c, k, b[ic] - a[ic], np.delete(b, ic).mean() - np.delete(a, ic).mean(), int(a.argmin()) == ic, int(b.argmin()) == ic, n))
print("\nITEM 10 recálculo:")
print("  originais: acerto %d/21 | palavras:" % sum(o["acerto"] for o in orig_info.values()), sorted(o["palavras"] for o in orig_info.values()))
for a in ("A1", "A2", "A3"):
    X = [i for i in its if i["arq"] == a]
    pc = lambda f: [np.mean([np.mean([f(i) for i in X if i["k"] == k]) for k in temas if orig_info[k]["criador"] == c]) for c in SETE]
    print("  %s n=%d acerto %.1f | palavras med %d | gerado−original dist própria %s | aos outros 6 %s | mais perto %.1f%%" % (
        a, len(X), 100 * np.mean([i["ok"] for i in X]), np.median([i["pal"] for i in X]), fxc(pc(lambda i: i["dif"])), fxc(pc(lambda i: i["difo"])), 100 * np.mean([i["dif"] < 0 for i in X])))
    # sem VoceSabia
    v = [x for x, c in zip(pc(lambda i: i["dif"]), SETE) if c != "VoceSabia"]; print("     sem VoceSabia (6 criadores): %s" % fxc(v), "| por criador:", dict(zip([c[:5] for c in SETE], np.round(pc(lambda i: i["dif"]), 2))))
    Tq = trunc[a]
    pcT = lambda idx: [np.mean([np.mean([t[idx] for t in Tq if t[1] == k]) for k in temas if orig_info[k]["criador"] == c]) for c in SETE]
    print("     MESMO TAMANHO (cortados no menor): gerado−original própria %s | aos outros %s | acerto orig cortado %.1f%% gerado cortado %.1f%% | n palavras med %d" % (
        fxc(pcT(2)), fxc(pcT(3)), 100 * np.mean([t[4] for t in Tq]), 100 * np.mean([t[5] for t in Tq]), np.median([t[6] for t in Tq])))

# =============== ITEM 14
ROT = []
for n in (1, 2, 3):
    for r in L(DD / f"147_a3_sem_pesquisa_roteiros_a{n}_pt.json")["roteiros"]:
        if r.get("stage") == "done": ROT.append(("sem", n, r))
    for r in L(DD / f"rodada_final_roteiros_padrao_a{n}_pt.json")["roteiros"]:
        if r.get("stage") == "done": ROT.append((r["arq"] if r["arq"] != "A3" else "com", n, r))
print("\nITEM 14:", collections.Counter(g for g, n, r in ROT))
for g in ("sem", "com"):
    X = [r for gg, n, r in ROT if gg == g]
    ra = [r.get("rastro") or {} for r in X]
    print(" ", g, "custo %.4f" % sum(r.get("custo_usd") or 0 for r in X), "| etapas no rastro:", collections.Counter(k for x in ra for k in x).most_common(8),
          "| tavily:", sum((v.get("ferramentas") or {}).get("tavily_search", 0) for x in ra for v in x.values() if isinstance(v, dict)),
          "| modelos:", collections.Counter(json.dumps(r.get("modelos_servidos"), sort_keys=True) for r in X).most_common(2),
          "| prov:", collections.Counter(json.dumps(r.get("provedores"), sort_keys=True) for r in X).most_common(2),
          "| cfg:", collections.Counter((r.get("prompt"), r.get("temperatura"), r.get("raciocinio")) for r in X).most_common(2))
docs = [m.prep(r["roteiro"], r["criador"]) for g, n, r in ROT]
N = {f: m.dist_familia(AJ, Y, f, docs) / ESC[f] for f in FAMS}; TOT = sum(N[f] for f in FAMS)
ped = np.array([IDX[r["criador"]] for g, n, r in ROT]); ii = np.arange(len(ROT)); T2 = TOT.copy(); T2[ii, ped] = np.inf; riv = T2.argmin(1)
rit = [f for f in FAMS if "ritmo" in f][0]
V = collections.defaultdict(dict)
acc = collections.defaultdict(lambda: collections.defaultdict(list))
for i, (g, n, r) in enumerate(ROT):
    key = (r["criador"], r["tema_id"])
    acc[g, "acerto"][key].append(100.0 * (TOT[i].argmin() == ped[i]))
    acc[g, "mrit"][key].append(N[rit][i, riv[i]] - N[rit][i, ped[i]])
    acc[g, "mrit_propria"][key].append(-N[rit][i, ped[i]])
    acc[g, "trav"][key].append(100.0 * bool(re.search("[—–]", r["roteiro"])))
temas6 = sorted({r["tema_id"] for g, n, r in ROT})
def dif(k, g1, g2):
    cr = [np.mean([np.mean(acc[g1, k][(c, t)]) - np.mean(acc[g2, k][(c, t)]) for t in temas6]) for c in SETE]
    return fxc(cr) + " | por criador " + str(dict(zip([c[:5] for c in SETE], np.round(cr, 2))))
for g in ("sem", "com", "A1", "A2"):
    print("  %s: acerto %.1f | margem ritmo %.3f | travessão %.1f%%" % (g, np.mean([np.mean(v) for v in acc[g, "acerto"].values()]), np.mean([np.mean(v) for v in acc[g, "mrit"].values()]), np.mean([np.mean(v) for v in acc[g, "trav"].values()])))
print("  acerto sem−com:", dif("acerto", "sem", "com"))
print("  acerto sem−A1:", dif("acerto", "sem", "A1"))
print("  acerto com−A1:", dif("acerto", "com", "A1"))
print("  margem ritmo sem−A1:", dif("mrit", "sem", "A1"))
print("  margem ritmo com−A1:", dif("mrit", "com", "A1"))
print("  margem ritmo sem−com:", dif("mrit", "sem", "com"))
print("  dist. ritmo ao pedido (−dist) sem−A1:", dif("mrit_propria", "sem", "A1"))
print("  dist. ritmo ao pedido (−dist) com−A1:", dif("mrit_propria", "com", "A1"))
# A3 com pesquisa: amostras 1-3 × 10 amostras (as 3 representam as 10?)
it134 = L(DD / "134_itens_rodada_final_pt.json")
for g in ("A1", "A2", "A3"):
    a3 = [i["regua"] for i in it134 if i["grupo"] == g and int(i["amostra"]) <= 3]; a10 = [i["regua"] for i in it134 if i["grupo"] == g]
    print("  rodada final %s: acerto amostras 1–3 %.1f (n=%d) | 10 amostras %.1f (n=%d)" % (g, 100 * np.mean(a3), len(a3), 100 * np.mean(a10), len(a10)))
print("  grupos no 134:", collections.Counter(i["grupo"] for i in it134))
