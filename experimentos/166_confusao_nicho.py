"""Matriz de confusão da régua v2 nos vídeos reais: os erros caem mais dentro do nicho (4 criadores de ciência/divulgação)?
Sem API. Reproduz (a) 71,4% dos 84 vídeos de exemplo contra o perfil dos 104 de referência e (b) 76,9% deixando-um-de-fora
nos 104 (mesma lógica do 135_auditoria_teto.py, escala = mediana dos 84 de exemplo). Opcional: os 30 vídeos do N1 (162).
Uso (WSL, a partir de implementacao/): COM_RESERVA3=1 .venv/bin/python experimentos/166_confusao_nicho.py
Saída: dados/166_confusao_nicho.txt"""
import importlib.util, json, pathlib, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2]); SETE, IDX = m.SETE, m.IDX
NICHO = {"Nerdologia", "AtilaIamarino", "CienciaTodoDia", "ManualDoMundo"}
out = []
def p(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)

R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}

def pred(D, docs, esc):
    tot = sum(D[f] / (esc[f] + 1e-12) for f in FAMS)
    return [SETE[int(i)] for i in tot.argmin(1)]

def loo(base):
    D = {f: np.zeros((len(base), 7)) for f in FAMS}
    for i, d in enumerate(base):
        aj, y = m.ajustar(FAMS, [x for j, x in enumerate(base) if j != i])
        for f in FAMS:
            D[f][i] = m.dist_familia(aj, y, f, [d])[0]
    return D

def relatorio(nome, docs, pr):
    ver = [d["criador"] for d in docs]
    ac = np.mean([a == b for a, b in zip(ver, pr)])
    p(f"\n=== {nome}: n={len(docs)}, acerto {100*ac:.1f}%")
    M = np.zeros((7, 7), int)
    for a, b in zip(ver, pr): M[IDX[a], IDX[b]] += 1
    p("matriz (linhas = verdadeiro, colunas = atribuído); ordem:", ", ".join(SETE))
    for c in SETE: p(f"  {c[:14]:14s}", " ".join(f"{x:3d}" for x in M[IDX[c]]))
    nn = nf = fn = ff = 0
    for a, b in zip(ver, pr):
        if a == b: continue
        if a in NICHO and b in NICHO: nn += 1
        elif a in NICHO: nf += 1
        elif b in NICHO: fn += 1
        else: ff += 1
    E = nn + nf + fn + ff
    p(f"erros: {E} | nicho→nicho {nn} | nicho→fora {nf} | fora→nicho {fn} | fora→fora {ff}")
    en = nn + nf; ef = fn + ff
    if en: p(f"erros de criador do nicho ({en}): ficaram no nicho {nn} = {100*nn/en:.1f}% (acaso 3/6 = 50%)")
    if ef: p(f"erros de criador de fora ({ef}): foram para outro de fora {ff} = {100*ff/ef:.1f}% (acaso 2/6 = 33,3%)")
    # esperado sob acaso, ponderando pelos erros observados
    p(f"esperado sob acaso: nicho→nicho {en*0.5:.1f} (obs {nn}); fora→fora {ef*2/6:.1f} (obs {ff})")
    vn = [a == b for a, b, d in zip(ver, pr, docs) if d["criador"] in NICHO]
    vf = [a == b for a, b, d in zip(ver, pr, docs) if d["criador"] not in NICHO]
    p(f"acerto nicho: {sum(vn)}/{len(vn)} = {100*np.mean(vn):.1f}% | fora: {sum(vf)}/{len(vf)} = {100*np.mean(vf):.1f}%")
    # teste binomial exato simples (unilateral) do nicho→nicho contra 50%
    from math import comb
    if en:
        pv = sum(comb(en, k) for k in range(nn, en + 1)) / 2 ** en
        p(f"binomial unilateral P(>= {nn} de {en} | 0,5) = {pv:.3f}")
    if ef:
        pv = sum(comb(ef, k) * (1/3) ** k * (2/3) ** (ef - k) for k in range(ff, ef + 1))
        p(f"binomial unilateral P(>= {ff} de {ef} | 1/3) = {pv:.3f}")

pr84 = pred(DV, VIS, ESC)
a84 = 100 * np.mean([a == d["criador"] for a, d in zip(pr84, VIS)])
DN = loo(NV)
pr104 = pred(DN, NV, ESC)
a104 = 100 * np.mean([a == d["criador"] for a, d in zip(pr104, NV)])
p(f"REPRODUÇÃO: exemplo {a84:.1f}% (esperado 71,4) | deixa-um-de-fora {a104:.1f}% (esperado 76,9)")
if round(a84, 1) != 71.4 or round(a104, 1) != 76.9:
    p("NÃO REPRODUZ. Parando."); (EXP / "dados" / "166_confusao_nicho.txt").write_text("\n".join(out), encoding="utf-8"); sys.exit(1)
relatorio("84 vídeos de exemplo (perfil nos 104 de referência)", VIS, pr84)
relatorio("104 vídeos de referência (deixa um de fora)", NV, pr104)

# opcional: N1
f = EXP.parent / "corpus" / "pt" / "n1.json"
if f.exists():
    n1 = json.loads(f.read_text(encoding="utf-8")); V = []
    for c, vs in n1.items():
        for v in vs: V.append(m.prep(v["transcription"].strip(), c, video=v["video"], part="n1"))
    DN1 = {fm: m.dist_familia(AJ, Y, fm, V) for fm in FAMS}
    relatorio("N1 (vídeos novos, perfil nos 104)", V, pred(DN1, V, ESC))
(EXP / "dados" / "166_confusao_nicho.txt").write_text("\n".join(out), encoding="utf-8")
