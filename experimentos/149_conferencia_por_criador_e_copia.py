"""13/11: Conferência independente da referência de vídeo real, das diferenças por criador (régua e juiz, com o criador como unidade) e da cópia da pesquisa (winnowing reimplementado). Origem: verificação de 12/11 (verificacao-plano-fable-a.md).
Sem API. Só lê dados que já existem e imprime os números; a saída fica em dados/149_conferencia_por_criador_e_copia_saida.txt.
Uso (WSL: COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/149_conferencia_por_criador_e_copia.py > experimentos/dados/149_conferencia_por_criador_e_copia_saida.txt)"""
import collections, hashlib, importlib.util, itertools, json, pathlib, re, sys, unicodedata
import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parent.parent
EXP = RAIZ / "experimentos"; DD = EXP / "dados"
sys.path.insert(0, str(RAIZ)); sys.argv = [sys.argv[0]]
rng = np.random.default_rng(7)
ler = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))

IT = ler(DD / "134_itens_rodada_final_pt.json")
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
TEMAS = sorted({i["tema"] for i in IT})
GR = ["A1", "A2", "A3", "Genérico", "A1 sem lista"]
print("n por grupo", collections.Counter(i["grupo"] for i in IT), "temas", TEMAS)
print("juiz ausente", sum(i.get("juiz") is None for i in IT))


def mat(g, campo):
    M = np.full((7, 6), np.nan)
    for a, c in enumerate(SETE):
        for b, t in enumerate(TEMAS):
            v = [float(i[campo]) for i in IT if i["grupo"] == g and i["criador"] == c and i["tema"] == t and i.get(campo) is not None]
            if v:
                M[a, b] = np.mean(v)
    return M


def boot_cri(pc, B=20000):
    bs = pc[rng.integers(0, 7, (B, 7))].mean(1)
    return np.percentile(bs, [2.5, 97.5])


def sinais(pc):
    """fração das 128 trocas de sinal com |média| >= |observada| (reamostragem por troca de sinal, exata)."""
    obs = abs(pc.mean()); n = 0
    for s in itertools.product([1, -1], repeat=7):
        n += abs((pc * np.array(s)).mean()) >= obs - 1e-12
    return n / 128


print("\n=== A. por criador, a partir do 134 (sem recalcular a régua)")
for campo, esc in (("regua", 100), ("juiz", 1)):
    M = {g: esc * mat(g, campo) for g in GR}
    print(campo, "tabela por criador (média dos pares):")
    for a, c in enumerate(SETE):
        print(f"  {c:16s}", " ".join(f"{np.nanmean(M[g][a]):7.2f}" for g in GR))
    print(f"  {'total roteiros':16s}", " ".join(f"{esc * np.mean([float(i[campo]) for i in IT if i['grupo'] == g and i.get(campo) is not None]):7.2f}" for g in GR))
    for x, y in (("A3", "A1"), ("A3", "A2"), ("A2", "A1"), ("A1", "Genérico"), ("A1", "A1 sem lista")):
        D = M[x] - M[y]; pc = np.nanmean(D, 1)
        lo, hi = boot_cri(pc)
        tir = [np.delete(pc, i).mean() for i in range(7)]
        print(f"  {x}−{y}: média {pc.mean():+.3f} | por criador {np.round(pc, 2).tolist()} | +{(pc > 1e-9).sum()} −{(pc < -1e-9).sum()} | "
              f"faixa criadores [{lo:+.2f}; {hi:+.2f}] | tirando um [{min(tir):+.2f}; {max(tir):+.2f}] | troca de sinal {sinais(pc):.3f}")
        # temas dentro do criador com mesmo sinal
        if (x, y) == ("A3", "A1"):
            print("     por par (linhas=criadores):"); print(np.round(D, 1 if esc == 100 else 2))

# ---------------------------------------------------------------- régua (m119)
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2]); IDX = m.IDX
assert list(m.SETE) == SETE, m.SETE
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; EXE = [d for d in R if d["part"] == "visto"]
print("\n=== B. régua: exemplos", len(EXE), "referência", len(NV), collections.Counter(d["criador"] for d in NV))
orig = {}
for arq in ("holdout", "reserva2", "reserva3"):
    for c, vs in ler(RAIZ / "corpus" / "pt" / f"{arq}.json").items():
        print("  ", arq, c, len(vs), end=";")
        for v in vs:
            orig[(c, v["video"])] = arq
print()
yE = np.array([IDX[d["criador"]] for d in EXE]); yN = np.array([IDX[d["criador"]] for d in NV])
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, EXE) for f in FAMS}
ESC = {f: float(np.median(DV[f][np.arange(len(EXE)), yE])) for f in FAMS}
totE = sum(DV[f] / ESC[f] for f in FAMS)
acE = (totE.argmin(1) == yE)
print("exemplos v2:", round(100 * acE.mean(), 1), "por criador", {c: round(100 * acE[yE == i].mean(), 1) for i, c in enumerate(SETE)})
# deixa-um-de-fora: (i) escala oficial (calculada com o perfil de 104, que inclui o vídeo testado)
#                  (ii) escala estrita: refeita em cada dobra, com o perfil sem o vídeo
ac_of, ac_es = [], []
for i, d in enumerate(NV):
    tr = [x for j, x in enumerate(NV) if j != i]
    aj, y = m.ajustar(FAMS, tr)
    Dd = {f: m.dist_familia(aj, y, f, [d])[0] for f in FAMS}
    De = {f: m.dist_familia(aj, y, f, EXE) for f in FAMS}
    esc_i = {f: float(np.median(De[f][np.arange(len(EXE)), yE])) for f in FAMS}
    ac_of.append(int(np.argmin(sum(Dd[f] / ESC[f] for f in FAMS)) == yN[i]))
    ac_es.append(int(np.argmin(sum(Dd[f] / esc_i[f] for f in FAMS)) == yN[i]))
ac_of, ac_es = np.array(ac_of), np.array(ac_es)
print("referência LOO, escala oficial:", round(100 * ac_of.mean(), 1), "| escala refeita sem o vídeo:", round(100 * ac_es.mean(), 1),
      "| atribuições diferentes:", int((ac_of != ac_es).sum()))
print("  por criador", {c: round(100 * ac_of[yN == i].mean(), 1) for i, c in enumerate(SETE)})
r3 = np.array([orig[(d["criador"], d["video"])] == "reserva3" for d in NV])
print("  reserva3 LOO", round(100 * ac_of[r3].mean(), 1), "n", r3.sum(), "| h+r2", round(100 * ac_of[~r3].mean(), 1), "n", (~r3).sum())
# real − arquitetura, por criador (unidade = criador)
realc = np.array([100 * acE[yE == i].mean() for i in range(7)])
for g in ("A1", "A2", "A3"):
    gc = np.nanmean(100 * mat(g, "regua"), 1)
    pc = realc - gc; lo, hi = boot_cri(pc)
    print(f"  vídeo real − {g}: {pc.mean():+.1f} por criador {np.round(pc, 1).tolist()} faixa criadores [{lo:+.1f}; {hi:+.1f}] sinais +{(pc > 0).sum()}")
# Drauzio: erros e margem por família contra o Nerdologia
dr, ne = IDX["DrauzioVarella"], IDX["Nerdologia"]
sel = np.where(yE == dr)[0]
print("  Drauzio exemplos: atribuídos", collections.Counter(SETE[k] for k in totE[sel].argmin(1)))
print("  Drauzio exemplos: (dist ao Nerdologia − dist ao Drauzio)/escala, média por família:",
      {f: round(float(((DV[f][sel, ne] - DV[f][sel, dr]) / ESC[f]).mean()), 3) for f in FAMS})
print("  Drauzio: família sozinha, exemplos:", {f: round(100 * float((DV[f][sel].argmin(1) == dr).mean()), 1) for f in FAMS})

# roteiros: ordem das arquiteturas em algumas combinações (cálculo próprio)
ROT = []
for cond, mapa in (("padrao", {"A1": "A1", "A2": "A2", "A3": "A3"}), ("generico", {"A1": "Genérico"}), ("sem_lista", {"A1": "A1 sem lista"})):
    for k in range(1, 11):
        for r in ler(DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json")["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in mapa and (r.get("roteiro") or "").strip():
                ROT.append({"g": mapa[r["arq"]], "k": k, "c": r["criador"], "t": r["tema_id"], "tx": r["roteiro"]})
docs = [m.prep(r["tx"], r["c"]) for r in ROT]
DG = {f: m.dist_familia(AJ, Y, f, docs) for f in FAMS}
yR = np.array([IDX[r["c"]] for r in ROT]); gR = np.array([r["g"] for r in ROT])
it134 = {(i["grupo"], int(i["amostra"]), i["criador"], i["tema"]): i for i in IT}
print("\n=== C. 15 combinações nos roteiros (cálculo próprio)")
res = {}
for kk in range(1, 5):
    for fs in itertools.combinations(FAMS, kk):
        tot = sum(DG[f] / ESC[f] for f in fs); a = tot.argmin(1) == yR
        ae = (sum(DV[f] / ESC[f] for f in fs).argmin(1) == yE).mean()
        res[fs] = {g: 100 * a[gR == g].mean() for g in GR}
        # A3−A1 por criador
        pc = []
        for ci in range(7):
            pc.append(100 * (a[(gR == "A3") & (yR == ci)].mean() - a[(gR == "A1") & (yR == ci)].mean()))
        pc = np.array(pc)
        print(f"  {'+'.join(x[:3] for x in fs):18s} ex {100 * ae:5.1f} | A1 {res[fs]['A1']:5.1f} A2 {res[fs]['A2']:5.1f} A3 {res[fs]['A3']:5.1f} Gen {res[fs]['Genérico']:5.1f} | "
              f"A3−A1 criadores+ {(pc > 0).sum()}/7 | ordem {' > '.join(sorted(['A1', 'A2', 'A3'], key=lambda g: -res[fs][g]))}")
        if len(fs) == 4:
            ok = sum(bool(it134[(r['g'], r['k'], r['c'], r['t'])]["regua"]) == bool(x) for r, x in zip(ROT, a))
            print("     v2 igual ao 134 em", ok, "de", len(ROT))
            # margem por família A3−A1 por criador
            ii = np.arange(len(ROT)); NRm = {f: DG[f] / ESC[f] for f in FAMS}; T = sum(NRm.values())
            T2 = T.copy(); T2[ii, yR] = np.inf; riv = T2.argmin(1)
            for f in FAMS:
                mg = NRm[f][ii, riv] - NRm[f][ii, yR]
                pcf = []
                for ci in range(7):
                    # média dos pares (como o 142)
                    dif = []
                    for t in TEMAS:
                        tt = np.array([r["t"] == t for r in ROT])
                        dif.append(mg[(gR == "A3") & (yR == ci) & tt].mean() - mg[(gR == "A1") & (yR == ci) & tt].mean())
                    pcf.append(np.mean(dif))
                pcf = np.array(pcf); lo, hi = boot_cri(pcf)
                print(f"     margem A3−A1 {f:15s} {pcf.mean():+.3f} por criador {np.round(pcf, 3).tolist()} faixa criadores [{lo:+.3f}; {hi:+.3f}] troca de sinal {sinais(pcf):.3f}")

# ---------------------------------------------------------------- winnowing próprio
print("\n=== D. cópia da pesquisa (winnowing reimplementado)")
def norm(t):
    t = unicodedata.normalize("NFKD", t.lower()); t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", t).split()
def h(s):
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")
def fps(toks, k=5, w=4):
    hs = [h(" ".join(toks[i:i + k])) for i in range(len(toks) - k + 1)]
    if not hs:
        return set(), set()
    if len(hs) <= w:
        return set(hs), {min(hs)}
    out = set()
    for i in range(len(hs) - w + 1):
        out.add(min(hs[i:i + w]))
    return set(hs), out
PESQ = ler(DD / "rodada_final_pesquisa_6temas_pt.json")
print("  temas na pesquisa", sorted(PESQ), "palavras", {t: len(norm(PESQ[t]["pesquisa"])) for t in PESQ})
PF = {t: fps(norm(PESQ[t]["pesquisa"])) for t in PESQ}
for r in ROT:
    H, F = fps(norm(r["tx"]))
    r["cont"] = len(F & PF[r["t"]][1]) / max(len(F), 1)
    r["simples"] = len(H & PF[r["t"]][0]) / max(len(H), 1)
    r["trav"] = "—" in r["tx"]
cont = np.array([r["cont"] for r in ROT])
for g in GR:
    v = 100 * cont[gR == g]; s = 100 * np.array([r["simples"] for r in ROT])[gR == g]
    pc = np.array([v[yR[gR == g] == ci].mean() for ci in range(7)]); lo, hi = boot_cri(pc)
    print(f"  {g:13s} n {len(v)} média {v.mean():.2f} [{lo:.2f}; {hi:.2f}] mediana {np.median(v):.2f} p95 {np.percentile(v, 95):.2f} máx {v.max():.2f} "
          f">5% {100 * (v > 5).mean():.1f}% >10% {100 * (v > 10).mean():.1f}% | contenção simples (sem winnowing) {s.mean():.2f}")
for x, y in (("A3", "A2"), ("A3", "A1"), ("A2", "A1")):
    pc = np.array([100 * (cont[(gR == x) & (yR == ci)].mean() - cont[(gR == y) & (yR == ci)].mean()) for ci in range(7)])
    lo, hi = boot_cri(pc)
    print(f"  {x}−{y}: {pc.mean():+.2f} por criador {np.round(pc, 2).tolist()} faixa [{lo:+.2f}; {hi:+.2f}]")
print("  A3 por tema", {t: round(100 * cont[(gR == 'A3') & np.array([r['t'] == t for r in ROT])].mean(), 2) for t in TEMAS})
print("  A3 por criador", {c: round(100 * cont[(gR == 'A3') & (yR == i)].mean(), 2) for i, c in enumerate(SETE)})
p95a1 = np.percentile(cont[gR == "A1"], 95)
baixo = (gR == "A3") & (cont <= p95a1)
print("  p95 A1", round(100 * p95a1, 2), "| A3 com cópia <= p95 A1:", int(baixo.sum()), "por criador", collections.Counter(SETE[i] for i in yR[baixo]),
      "por tema", collections.Counter(r["t"] for r, b in zip(ROT, baixo) if b))
# teste 7.1 refeito: margem de ritmo A3 pouco-copia − A1 do mesmo par; e por criador
ii = np.arange(len(ROT)); NRm = {f: DG[f] / ESC[f] for f in FAMS}; T = sum(NRm.values()); T2 = T.copy(); T2[ii, yR] = np.inf; riv = T2.argmin(1)
mr = NRm["ritmo"][ii, riv] - NRm["ritmo"][ii, yR]
tR = np.array([r["t"] for r in ROT])
juiz = np.array([float(it134[(r['g'], r['k'], r['c'], r['t'])]["juiz"]) if it134[(r['g'], r['k'], r['c'], r['t'])].get("juiz") is not None else np.nan for r in ROT])
pares, pares_all, pj = {}, {}, {}
for ci in range(7):
    for t in TEMAS:
        b = baixo & (yR == ci) & (tR == t); a1 = (gR == "A1") & (yR == ci) & (tR == t); a3 = (gR == "A3") & (yR == ci) & (tR == t)
        if b.any():
            pares[(ci, t)] = mr[b].mean() - mr[a1].mean(); pares_all[(ci, t)] = mr[a3].mean() - mr[a1].mean()
            pj[(ci, t)] = np.nanmean(juiz[b]) - np.nanmean(juiz[a1])
v = np.array(list(pares.values())); va = np.array(list(pares_all.values())); vj = np.array(list(pj.values()))
bs = v[rng.integers(0, len(v), (20000, len(v)))].mean(1)
print(f"  7.1: {len(v)} pares; margem de ritmo A3 pouca cópia − A1 = {v.mean():+.3f} faixa pares [{np.percentile(bs, 2.5):+.3f}; {np.percentile(bs, 97.5):+.3f}] | todos A3 nos mesmos pares {va.mean():+.3f} | juiz {vj.mean():+.3f}")
pcc = np.array([np.mean([x for (ci, t), x in pares.items() if ci == c]) for c in range(7)])
print("       por criador", np.round(pcc, 3).tolist(), "faixa criadores", np.round(boot_cri(pcc), 3).tolist(), "n pares por criador", [sum(ci == c for ci, _ in pares) for c in range(7)])
# todos os 42 pares, margem de ritmo A3−A1, para referência
allp = np.array([mr[(gR == "A3") & (yR == ci) & (tR == t)].mean() - mr[(gR == "A1") & (yR == ci) & (tR == t)].mean() for ci in range(7) for t in TEMAS])
print("       42 pares A3−A1 ritmo", round(allp.mean(), 3))
print("  travessão: A2", round(100 * np.mean([r['trav'] for r in ROT if r['g'] == 'A2']), 1), "A3", round(100 * np.mean([r['trav'] for r in ROT if r['g'] == 'A3']), 1))
