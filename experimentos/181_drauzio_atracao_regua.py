"""181 — Por que a régua atribui 75% dos roteiros neutros ao Drauzio? Só cálculo local (sem API, sem modelo).

Usa a mesma base do 101._base (perfil = nunca vistos; escala = mediana nos 84 lidos). Saída: dados/181_drauzio_atracao_pt.json
e dados/181_drauzio_atracao_saida.txt. Uso: PYTHONIOENCODING=utf-8 python experimentos/181_drauzio_atracao_regua.py
"""
from __future__ import annotations
import collections, importlib.util, json, pathlib, re, sys
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
sys.path.insert(0, str(RAIZ))


def _mod(n, a):
    s = importlib.util.spec_from_file_location(n, AQUI / a)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


m101 = _mod("m101", "101_rodada_final.py")
B = m101._base()
m93, IDX, prep, aj, y, escala, SETE = B["m93"], B["IDX"], B["prep"], B["aj"], B["y"], B["escala"], m101.SETE
REG = B["rs"]["régua"]
FAMS = list(REG)
ABR = {"palavras do corpus 200": "palavras", "letras 3 mascaradas": "letras", "ritmo": "ritmo", "marcas de fala": "marcas"}
D_ = "DrauzioVarella"
N_ = "Nerdologia"
OUT = {}
LOG = []
S0 = "S0 atual (global por família)"


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


def ler(arq):
    return json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8"))


vis, nv = [], []
for arq, dest in (("transcriptions.json", vis), ("holdout.json", nv), ("reserva2.json", nv), ("reserva3.json", nv)):
    for c, vs in ler(arq).items():
        dest += [prep({"criador": c, "video": v["video"], "texto": v["transcription"].strip()})
                 for v in vs if c in SETE and v["transcription"].strip()]
assert len(vis) == 84 and len(nv) == 104
neut_raw = [r for r in json.loads((DADOS / "179_controle_neutro_pt.json").read_text(encoding="utf-8"))["roteiros"]
            if r.get("stage") == "done"]
neut = [prep({"criador": None, "texto": r["roteiro"], "tema": r["tema_id"]}) for r in neut_raw]
neut150 = [prep({"criador": None, "texto": " ".join(r["roteiro"].split()[:150]), "tema": r["tema_id"]}) for r in neut_raw]
rod = []
for cond in ("padrao", "generico"):
    for a in range(1, 11):
        f = DADOS / f"rodada_final_roteiros_{cond}_a{a}_pt.json"
        for r in json.loads(f.read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                d = prep({"criador": r["criador"], "texto": r["roteiro"]})
                d["cond"] = "genérico" if cond == "generico" else r["arq"]
                rod.append(d)
p("neutros", len(neut), "| lidos", len(vis), "| nunca vistos", len(nv), "| rodada", len(rod), dict(collections.Counter(d["cond"] for d in rod)))


def famD(docs):
    out = {}
    for f in FAMS:
        t, z, ztr = aj[f]
        out[f] = m93.distancias(REG[f], ztr, y, z(np.vstack([t(d) for d in docs])))
    return out


DV = famD(vis)
yv = np.array([d["criador"] for d in vis])
esc_c = {f: np.array([np.median([DV[f][i, IDX[c]] for i in range(len(vis)) if yv[i] == c]) for c in SETE]) for f in FAMS}
for f in FAMS:
    assert abs(np.median([DV[f][i, IDX[yv[i]]] for i in range(len(vis))]) - escala[f]) < 1e-9
ESC = {S0: {f: escala[f] for f in FAMS},
       "S1 sem normalização": {f: 1.0 for f in FAMS},
       "S2 por criador (hipótese)": {f: esc_c[f] for f in FAMS}}


def soma(Dd, esc, sem=None):
    return sum(Dd[f] / esc[f] for f in FAMS if f != sem)


def somaS(Dd, nome):
    esc = ESC[nome]
    if nome.startswith("S2"):
        return sum(Dd[f] / esc[f][None, :] for f in FAMS)
    return soma(Dd, esc)


def atrib(tot):
    return [SETE[int(i)] for i in np.argmin(tot, axis=1)]


def dist_pct(at):
    n = len(at)
    c = collections.Counter(at)
    return {k: round(100 * c[k] / n, 1) for k in SETE}


p("\n=== ESCALA")
p("  é GLOBAL por família (um número por família, igual para os 7 criadores):", {ABR[f]: round(escala[f], 3) for f in FAMS})
p("  por criador (usado só na variante S2):")
for f in FAMS:
    p("   ", ABR[f], {c[:6]: round(float(esc_c[f][i]), 2) for i, c in enumerate(SETE)})
OUT["escala_global"] = escala
OUT["escala_por_criador"] = {f: dict(zip(SETE, map(float, esc_c[f]))) for f in FAMS}

DN, DN150, DR = famD(neut), famD(neut150), famD(rod)

# ---------------- teste 1
p("\n=== TESTE 1: família responsável (60 neutros; escala atual)")
r1 = {}
p("  reprodução do 179:", dist_pct(atrib(soma(DN, ESC[S0]))))


def linha(tag, tot):
    d = dist_pct(atrib(tot))
    r1[tag] = d
    top = max(d, key=d.get)
    p(f"  {tag:28s} Drauzio {d[D_]:5.1f}% | mais atraente {top[:8]} {d[top]:.1f}% | " + ", ".join(f"{k[:5]} {v:.0f}" for k, v in d.items()))


linha("régua completa", soma(DN, ESC[S0]))
for f in FAMS:
    linha("só " + ABR[f], DN[f] / escala[f])
for f in FAMS:
    linha("sem " + ABR[f], soma(DN, ESC[S0], sem=f))
OUT["t1_neutros"] = dict(r1)
p("  distância média dos 60 neutros a cada perfil, por família (unidades da escala):")
for f in FAMS:
    m = (DN[f] / escala[f]).mean(axis=0)
    p("   ", ABR[f].ljust(8), {c[:6]: round(float(m[IDX[c]]), 2) for c in SETE})
m = soma(DN, ESC[S0]).mean(axis=0)
p("    soma     ", {c[:6]: round(float(m[IDX[c]]), 2) for c in SETE})


def acerto(tot, ytrue):
    return float(np.mean([a == b for a, b in zip(atrib(tot), ytrue)]))


r1l = {"completa": round(100 * acerto(soma(DV, ESC[S0]), yv), 1)}
for f in FAMS:
    r1l["só " + ABR[f]] = round(100 * acerto(DV[f] / escala[f], yv), 1)
for f in FAMS:
    r1l["sem " + ABR[f]] = round(100 * acerto(soma(DV, ESC[S0], sem=f), yv), 1)
p("  (referência) acerto nos 84 lidos:", r1l)
OUT["t1_lidos_acerto"] = r1l

# ---------------- teste 2
p("\n=== TESTE 2: centralidade dos perfis (espaço padronizado da régua)")
r2 = {}


def dd(cen, v, metodo):
    if metodo == "euclidiana":
        return np.linalg.norm(cen - v, axis=1)
    return 1 - (cen @ v) / (np.linalg.norm(cen, axis=1) * np.linalg.norm(v) + 1e-12)


cent7 = np.zeros(7)
centN = np.zeros(7)
for f in FAMS:
    t, z, ztr = aj[f]
    cen = np.vstack([ztr[y == c].mean(axis=0) for c in SETE])
    d7 = dd(cen, cen.mean(axis=0), REG[f])
    dall = dd(cen, ztr.mean(axis=0), REG[f])
    cn = z(np.vstack([t(d) for d in neut])).mean(axis=0)
    dn = dd(cen, cn, REG[f])
    cent7 += d7 / escala[f]
    centN += dn / escala[f]
    r2[f] = {"ao_centroide_dos_7": {c: round(float(d7[i]), 3) for i, c in enumerate(SETE)},
             "ao_centroide_de_todos_os_reservados": {c: round(float(dall[i]), 3) for i, c in enumerate(SETE)},
             "ao_centroide_dos_neutros": {c: round(float(dn[i]), 3) for i, c in enumerate(SETE)}}
    for rot, v in (("centróide dos 7", d7), ("média de todos os reservados", dall), ("centróide dos 60 neutros", dn)):
        o = sorted(SETE, key=lambda c: v[IDX[c]])
        p(f"  {ABR[f]:8s} perfil -> {rot:28s}: " + ", ".join(f"{c[:6]} {v[IDX[c]]:.2f}" for c in o) + f" | Drauzio {o.index(D_) + 1}º de 7")
OUT["t2"] = r2
p("  soma normalizada perfil -> centróide dos 7:", {c[:6]: round(float(cent7[i]), 2) for i, c in enumerate(SETE)})
p("  soma normalizada perfil -> centróide dos neutros:", {c[:6]: round(float(centN[i]), 2) for i, c in enumerate(SETE)})
OUT["t2_soma"] = {"centroide7": dict(zip(SETE, map(float, cent7))), "neutros": dict(zip(SETE, map(float, centN)))}

# ---------------- teste 3
p("\n=== TESTE 3a: dispersão interna (dist. dos vídeos ao perfil do próprio criador)")
r3 = {}
for f in FAMS:
    t, z, ztr = aj[f]
    Dnv = m93.distancias(REG[f], ztr, y, ztr)
    r3[f] = {}
    for c in SETE:
        a = [DV[f][i, IDX[c]] for i in range(len(vis)) if yv[i] == c]
        b = [Dnv[i, IDX[c]] for i in range(len(nv)) if y[i] == c]
        r3[f][c] = {"lidos_media": round(float(np.mean(a)), 2), "lidos_mediana": round(float(np.median(a)), 2),
                    "nv_media": round(float(np.mean(b)), 2), "nv_mediana": round(float(np.median(b)), 2), "n_lidos": len(a), "n_nv": len(b)}
    p(f"  {ABR[f]:8s} mediana lidos : " + ", ".join(f"{c[:6]} {r3[f][c]['lidos_mediana']:.2f}" for c in SETE) + f" | global {escala[f]:.2f}")
    p(f"  {'':8s} média lidos   : " + ", ".join(f"{c[:6]} {r3[f][c]['lidos_media']:.2f}" for c in SETE))
    p(f"  {'':8s} mediana nunca vistos (dentro da amostra): " + ", ".join(f"{c[:6]} {r3[f][c]['nv_mediana']:.2f}" for c in SETE))
OUT["t3a"] = r3
rel = {c: round(float(np.mean([r3[f][c]["lidos_mediana"] / escala[f] for f in FAMS])), 3) for c in SETE}
p("  dispersão relativa (mediana do criador ÷ escala global; >1 = mais heterogêneo):", rel)
OUT["t3a_relativa"] = rel

p("\n=== TESTE 3b: atribuição sob três normalizações")
r3b = {}
yr = [d["criador"] for d in rod]
for nome in ESC:
    r3b[nome] = {}
    p(f" -- {nome}")
    for tag, Dd, ytrue in (("60 neutros", DN, None), ("60 neutros (150 palavras)", DN150, None), ("84 lidos", DV, yv)):
        at = atrib(somaS(Dd, nome))
        d = dist_pct(at)
        r3b[nome][tag] = {"distribuicao": d}
        s = f"    {tag:28s} Drauzio {d[D_]:5.1f}% | " + ", ".join(f"{k[:5]} {v:.0f}" for k, v in d.items())
        if ytrue is not None:
            ac = 100 * float(np.mean([a == b for a, b in zip(at, ytrue)]))
            por = {c[:6]: round(100 * float(np.mean([at[i] == c for i in range(len(vis)) if yv[i] == c])), 1) for c in SETE}
            r3b[nome][tag].update({"acerto": round(ac, 1), "por_criador": por})
            s += f" | acerto {ac:.1f}% {por}"
        p(s)
    at = atrib(somaS(DR, nome))
    rr = {}
    for cond in ("A1", "A2", "A3", "genérico"):
        ix = [i for i, d in enumerate(rod) if d["cond"] == cond]
        acc = 100 * np.mean([at[i] == yr[i] for i in ix])
        accD = 100 * np.mean([at[i] == D_ for i in ix if yr[i] == D_])
        fp = 100 * np.mean([at[i] == D_ for i in ix if yr[i] != D_])
        pctD = 100 * np.mean([at[i] == D_ for i in ix])
        rr[cond] = {"acerto": round(float(acc), 1), "acerto_drauzio": round(float(accD), 1), "falso_positivo_drauzio": round(float(fp), 1), "total_ao_drauzio": round(float(pctD), 1)}
        p(f"    rodada {cond:9s} n={len(ix)} acerto {acc:5.1f}% | Drauzio pedido {accD:5.1f}% | falso positivo Drauzio {fp:5.1f}% | total atribuído a ele {pctD:5.1f}%")
    r3b[nome]["rodada"] = rr
OUT["t3b"] = r3b

# ---------------- teste 4
p("\n=== TESTE 4: tamanho e forma")


def nsent(t):
    return len([s for s in re.split(r"(?<=[.!?…])\s+", t.strip()) if s.strip()])


def traits(d):
    w = len(d["texto"].split())
    F = d["F"]
    return {"palavras": w, "pal_por_frase": w / max(nsent(d["texto"]), 1), "frases_por_100": 100 * nsent(d["texto"]) / max(w, 1),
            "virgulas_por_100": 100 * d["texto"].count(",") / max(w, 1), **{k: F[k] for k in F if k.startswith("ritmo_")}}


reais = vis + nv
Tr = {c: [traits(d) for d in reais if d["criador"] == c] for c in SETE}
Tn = [traits(d) for d in neut]
Tn150 = [traits(d) for d in neut150]
ks = list(Tn[0].keys())
sd = {k: float(np.std([t[k] for c in SETE for t in Tr[c]])) + 1e-9 for k in ks}
r4 = {"criadores": {c: {k: round(float(np.mean([t[k] for t in Tr[c]])), 3) for k in ks} for c in SETE},
      "neutros": {k: round(float(np.mean([t[k] for t in Tn])), 3) for k in ks},
      "neutros150": {k: round(float(np.mean([t[k] for t in Tn150])), 3) for k in ks}}
p("  traço                     neutros neut150 | " + " ".join(c[:6].rjust(7) for c in SETE))
for k in ks:
    p(f"  {k:24s} {r4['neutros'][k]:8.2f} {r4['neutros150'][k]:8.2f} | " + " ".join(f"{r4['criadores'][c][k]:7.2f}" for c in SETE))
p("  palavras (mediana): neutros", float(np.median([t["palavras"] for t in Tn])), "| criadores (reais, 188):",
  {c[:6]: float(np.median([t["palavras"] for t in Tr[c]])) for c in SETE})
ks_r = [k for k in ks if k != "palavras"]
dz = {c: float(np.sqrt(np.mean([((r4["neutros"][k] - r4["criadores"][c][k]) / sd[k]) ** 2 for k in ks_r]))) for c in SETE}
p("  distância z média (todos os traços de ritmo) neutros -> média do criador:", {c[:6]: round(v, 2) for c, v in sorted(dz.items(), key=lambda x: x[1])})
dz1 = {c: float(np.sqrt(np.mean([((r4["neutros"][k] - r4["criadores"][c][k]) / sd[k]) ** 2 for k in ("pal_por_frase", "frases_por_100", "virgulas_por_100")]))) for c in SETE}
p("  só palavras/frase, frases/100, vírgulas/100:", {c[:6]: round(v, 2) for c, v in sorted(dz1.items(), key=lambda x: x[1])})
for k in ("palavras", "pal_por_frase", "virgulas_por_100", "frases_por_100"):
    vd = [t[k] for t in Tr[D_]]
    lo, hi = np.percentile(vd, [10, 90])
    nn = [t[k] for t in Tn]
    p(f"  {k}: p10-p90 do Drauzio {lo:.2f}-{hi:.2f}; neutros dentro: {100 * np.mean([lo <= x <= hi for x in nn]):.0f}%; mediana neutros {np.median(nn):.2f}")
OUT["t4"] = r4
OUT["t4_dist_z"] = dz
p("  atribuição dos neutros truncados em 150 palavras (escala atual):")
for f in FAMS:
    linha("150p só " + ABR[f], DN150[f] / escala[f])
linha("150p régua completa", soma(DN150, ESC[S0]))
OUT["t4_trunc150"] = {k: v for k, v in r1.items() if k.startswith("150p")}

# ---------------- teste 5
p("\n=== TESTE 5: efeito nos resultados (rodada; escala atual)")
tot = soma(DR, ESC[S0])
at = atrib(tot)
tot6 = tot.copy()
tot6[:, IDX[D_]] = np.inf
at6 = atrib(tot6)
r5 = {}
p(f"  atração neutra (neutros -> Drauzio): {100 * np.mean([a == D_ for a in atrib(soma(DN, ESC[S0]))]):.1f}%")
for cond in ("A1", "A2", "A3", "genérico"):
    ix = [i for i, d in enumerate(rod) if d["cond"] == cond]
    iD = [i for i in ix if yr[i] == D_]
    iO = [i for i in ix if yr[i] != D_]
    acc = 100 * np.mean([at[i] == yr[i] for i in ix])
    accD = 100 * np.mean([at[i] == D_ for i in iD])
    fp = 100 * np.mean([at[i] == D_ for i in iO])
    accO = 100 * np.mean([at[i] == yr[i] for i in iO])
    acc6 = 100 * np.mean([at6[i] == yr[i] for i in iO])
    porc = {c[:6]: round(100 * float(np.mean([at[i] == c for i in ix if yr[i] == c])), 1) for c in SETE}
    destino = dict(collections.Counter(at[i] for i in iO))
    r5[cond] = {"n": len(ix), "n_pedidos_drauzio": len(iD), "acerto_7": round(float(acc), 1), "acerto_drauzio": round(float(accD), 1),
                "falso_positivo_drauzio": round(float(fp), 1), "acerto_sem_pedidos_drauzio_7opcoes": round(float(accO), 1),
                "acerto_6_criadores_6opcoes": round(float(acc6), 1), "por_criador": porc, "destino_dos_outros": destino}
    p(f"  {cond:9s} n={len(ix)} acerto 7: {acc:.1f}% | Drauzio pedido: {accD:.1f}% (n={len(iD)}) | falso positivo outros->Drauzio: {fp:.1f}% | "
      f"sem pedidos do Drauzio, 7 opções: {accO:.1f}% | 6 criadores, 6 opções: {acc6:.1f}%")
    p(f"            por criador pedido: {porc}")
OUT["t5"] = r5
p("  diferenças entre condições (pontos):")
for a, b in (("A3", "A1"), ("A2", "A1"), ("A3", "A2"), ("A1", "genérico")):
    p(f"   {a}-{b}: 7 criadores {r5[a]['acerto_7'] - r5[b]['acerto_7']:+.1f} | 6 criadores/7 opções {r5[a]['acerto_sem_pedidos_drauzio_7opcoes'] - r5[b]['acerto_sem_pedidos_drauzio_7opcoes']:+.1f} | 6 criadores/6 opções {r5[a]['acerto_6_criadores_6opcoes'] - r5[b]['acerto_6_criadores_6opcoes']:+.1f}")

# ---------------- teste 6
p("\n=== TESTE 6: lidos do Drauzio -> Nerdologia")
iDr = [i for i, d in enumerate(vis) if d["criador"] == D_]
atl = atrib(soma(DV, ESC[S0]))
p("  destino dos 12 lidos do Drauzio (escala atual):", dict(collections.Counter(atl[i] for i in iDr)))
bad = [i for i in iDr if atl[i] == N_]
r6 = {"videos": []}
for i in bad:
    por = {ABR[f]: round(float((DV[f][i, IDX[D_]] - DV[f][i, IDX[N_]]) / escala[f]), 2) for f in FAMS}
    r6["videos"].append({"video": vis[i]["video"], "palavras": len(vis[i]["texto"].split()), "dif_D_menos_N": por})
    p(f"  {vis[i]['video'][:36]:36s} {len(vis[i]['texto'].split()):4d} pal | (dist D - dist N)/escala por família: {por} | soma {sum(por.values()):.2f}")
p("  média sobre os 6:", {ABR[f]: round(float(np.mean([v['dif_D_menos_N'][ABR[f]] for v in r6['videos']])), 2) for f in FAMS})
r6["normalizacoes"] = {}
for nome in ESC:
    a = atrib(somaS(DV, nome))
    c = dict(collections.Counter(a[i] for i in iDr))
    r6["normalizacoes"][nome] = c
    p(f"  {nome}: lidos do Drauzio -> {c} | dos 6, ainda no Nerdologia: {sum(a[i] == N_ for i in bad)}/6 | "
      f"lidos de outros -> Drauzio {sum(a[i] == D_ for i in range(len(vis)) if yv[i] != D_)}/72, -> Nerdologia {sum(a[i] == N_ for i in range(len(vis)) if yv[i] != N_)}/72")
for f in FAMS:
    a = atrib(soma(DV, ESC[S0], sem=f))
    p(f"  sem {ABR[f]}: lidos do Drauzio -> {dict(collections.Counter(a[i] for i in iDr))}")
OUT["t6"] = r6
cm = {c: dict(collections.Counter(atl[i] for i in range(len(vis)) if yv[i] == c)) for c in SETE}
p("  matriz de confusão dos 84 lidos (escala atual):")
for c in SETE:
    p("   ", c[:8].ljust(9), cm[c])
OUT["confusao_lidos"] = cm

(DADOS / "181_drauzio_atracao_pt.json").write_text(json.dumps(OUT, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
(DADOS / "181_drauzio_atracao_saida.txt").write_text("\n".join(LOG), encoding="utf-8")
