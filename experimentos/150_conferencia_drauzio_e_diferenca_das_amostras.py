"""13/11: Conferência do caso do Drauzio (perfil sem a série de corrida), de só palavras por criador e da faixa da diferença entre 76,9% e 71,4%. Origem: verificação de 12/11 (verificacao-plano-fable-a.md).
Sem API. Só lê dados que já existem e imprime os números; a saída fica em dados/150_conferencia_drauzio_e_diferenca_das_amostras_saida.txt.
Uso (WSL: COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/150_conferencia_drauzio_e_diferenca_das_amostras.py > experimentos/dados/150_conferencia_drauzio_e_diferenca_das_amostras_saida.txt)"""
import collections, importlib.util, json, pathlib, sys
import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parent.parent
EXP = RAIZ / "experimentos"; DD = EXP / "dados"
sys.path.insert(0, str(RAIZ)); sys.argv = [sys.argv[0]]
ler = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2]); IDX = m.IDX; SETE = list(m.SETE)
rng = np.random.default_rng(11)
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; EXE = [d for d in R if d["part"] == "visto"]
orig = {}
for arq in ("holdout", "reserva2", "reserva3"):
    for c, vs in ler(RAIZ / "corpus" / "pt" / f"{arq}.json").items():
        for v in vs:
            orig[(c, v["video"])] = arq
yE = np.array([IDX[d["criador"]] for d in EXE])
dr, ne = IDX["DrauzioVarella"], IDX["Nerdologia"]


def roda(perfil, nome, teste=EXE, yT=yE, esc=None):
    aj, y = m.ajustar(FAMS, perfil)
    D = {f: m.dist_familia(aj, y, f, teste) for f in FAMS}
    if esc is None:
        De = {f: m.dist_familia(aj, y, f, EXE) for f in FAMS}
        esc = {f: float(np.median(De[f][np.arange(len(EXE)), yE])) for f in FAMS}
    tot = sum(D[f] / esc[f] for f in FAMS)
    ac = tot.argmin(1) == yT
    print(f"{nome}: total {100 * ac.mean():.1f} | Drauzio {100 * ac[yT == dr].mean():.1f} (n {int((yT == dr).sum())}) | "
          f"atribuídos Drauzio: {dict(collections.Counter(SETE[k] for k in tot[yT == dr].argmin(1)))}")
    return D, esc, tot, ac


print("--- exemplos contra perfis diferentes do Drauzio")
D0, ESC, tot0, ac0 = roda(NV, "perfil oficial (104)")
sem_r3 = [d for d in NV if not (d["criador"] == "DrauzioVarella" and orig[(d["criador"], d["video"])] == "reserva3")]
roda(sem_r3, "sem a reserva 3 do Drauzio (série de corrida; Drauzio com 8 vídeos)")
so_r3 = [d for d in NV if not (d["criador"] == "DrauzioVarella" and orig[(d["criador"], d["video"])] != "reserva3")]
roda(so_r3, "Drauzio só com a reserva 3 (7 vídeos)")
# controle: tirar 7 vídeos quaisquer do Drauzio (20 sorteios)
idxd = [i for i, d in enumerate(NV) if d["criador"] == "DrauzioVarella"]
accs = []
for s in range(20):
    fora = set(rng.choice(idxd, 7, replace=False).tolist())
    perf = [d for i, d in enumerate(NV) if i not in fora]
    aj, y = m.ajustar(FAMS, perf)
    D = {f: m.dist_familia(aj, y, f, EXE) for f in FAMS}
    esc = {f: float(np.median(D[f][np.arange(len(EXE)), yE])) for f in FAMS}
    accs.append(100 * (sum(D[f] / esc[f] for f in FAMS).argmin(1) == yE)[yE == dr].mean())
print("controle: tirando 7 vídeos sorteados do Drauzio, acerto dos exemplos dele:", np.round(sorted(accs), 1).tolist())

print("--- os 7 erros do Drauzio: parcela de cada família em (dist ao atribuído − dist ao Drauzio)/escala (negativo = empurra para fora)")
sel = np.where(yE == dr)[0]
for i in sel:
    a = int(tot0[i].argmin())
    if a != dr:
        print("  ", EXE[i]["video"][:14], "->", SETE[a], {f: round(float((D0[f][i, a] - D0[f][i, dr]) / ESC[f]), 2) for f in FAMS},
              "palavras:", len(EXE[i]["texto"].split()))
err = [i for i in sel if tot0[i].argmin() != dr]
print("   média nos 7 erros:", {f: round(float(np.mean([(D0[f][i, tot0[i].argmin()] - D0[f][i, dr]) / ESC[f] for i in err])), 3) for f in FAMS})
print("   cada família sozinha nos 12 exemplos do Drauzio:", {f: round(100 * float((D0[f][sel].argmin(1) == dr).mean()), 1) for f in FAMS})
for fs in (("palavras", "letras"), ("palavras", "letras", "ritmo"), ("palavras", "letras", "marcas de fala"), ("palavras", "ritmo", "marcas de fala"), ("letras", "ritmo", "marcas de fala")):
    print("   ", "+".join(fs), round(100 * float((sum(D0[f][sel] / ESC[f] for f in fs).argmin(1) == dr).mean()), 1))

print("--- referência − exemplos por criador (pontos)")
# LOO oficial
acN = []
for i, d in enumerate(NV):
    aj, y = m.ajustar(FAMS, [x for j, x in enumerate(NV) if j != i])
    acN.append(int(np.argmin(sum(m.dist_familia(aj, y, f, [d])[0] / ESC[f] for f in FAMS)) == IDX[d["criador"]]))
acN = np.array(acN); yN = np.array([IDX[d["criador"]] for d in NV])
dif = np.array([100 * (acN[yN == i].mean() - ac0[yE == i].mean()) for i in range(7)])
print("  ", dict(zip(SETE, np.round(dif, 1).tolist())), "média", round(dif.mean(), 1))
bs = dif[rng.integers(0, 7, (20000, 7))].mean(1)
print("   faixa reamostrando criadores:", np.round(np.percentile(bs, [2.5, 97.5]), 1).tolist())
# faixa da diferença 76,9 − 71,4 reamostrando vídeos (dois grupos independentes)
b = [acN[rng.integers(0, 104, 104)].mean() - ac0[rng.integers(0, 84, 84)].mean() for _ in range(20000)]
print("   faixa da diferença reamostrando vídeos:", np.round(100 * np.percentile(b, [2.5, 97.5]), 1).tolist())

print("--- só palavras: A3 − A1 por criador (pares)")
IT = ler(DD / "134_itens_rodada_final_pt.json")
ROT = []
for k in range(1, 11):
    for r in ler(DD / f"rodada_final_roteiros_padrao_a{k}_pt.json")["roteiros"]:
        if r.get("stage") == "done" and r["arq"] in ("A1", "A3") and (r.get("roteiro") or "").strip():
            ROT.append(r)
docs = [m.prep(r["roteiro"], r["criador"]) for r in ROT]
aj, y = m.ajustar(FAMS, NV)
Dp = m.dist_familia(aj, y, "palavras", docs)
a = Dp.argmin(1) == np.array([IDX[r["criador"]] for r in ROT])
TEMAS = sorted({r["tema_id"] for r in ROT})
for c in SETE:
    difs = []
    for t in TEMAS:
        x3 = [a[i] for i, r in enumerate(ROT) if r["arq"] == "A3" and r["criador"] == c and r["tema_id"] == t]
        x1 = [a[i] for i, r in enumerate(ROT) if r["arq"] == "A1" and r["criador"] == c and r["tema_id"] == t]
        difs.append(100 * (np.mean(x3) - np.mean(x1)))
    r3 = [a[i] for i, r in enumerate(ROT) if r["arq"] == "A3" and r["criador"] == c]; r1 = [a[i] for i, r in enumerate(ROT) if r["arq"] == "A1" and r["criador"] == c]
    print(f"   {c:16s} por pares {np.mean(difs):+.2f} | por roteiros {100 * (np.mean(r3) - np.mean(r1)):+.2f} (n A1 {len(r1)})")
