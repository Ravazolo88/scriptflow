"""Três conferências pedidas pela leitura hostil dos resultados. Sem API; usa só dados/134_itens_rodada_final_pt.json.

  1. Acerto entre 6 criadores, sem o Drauzio (fora dos pedidos e fora dos candidatos), em todas as condições,
     e diferenças entre condições com o criador como unidade (6 criadores).
  2. A3 - A1 no acerto tirando um criador de cada vez (os 7), para mostrar os dois extremos e não só um.
  3. Para onde vão os roteiros: fração atribuída a cada criador, por condição, e fração dos ERROS que vai para
     cada criador (o que mostra se o texto gerado tem um destino preferido).

Saída: dados/155_sem_drauzio_e_destino_saida.txt
"""
import json
import pathlib
import random
import statistics as st

AQUI = pathlib.Path(__file__).resolve().parent
I = json.loads((AQUI / "dados" / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))
SETE = sorted({i["criador"] for i in I})
G = ["A1", "A2", "A3", "A1 sem lista", "Genérico"]
D = "DrauzioVarella"
rnd = random.Random(20261114)
out = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out.append(s)


def acerto6(i):
    d = {c: v for c, v in i["dist_7"].items() if c != D}
    return 100.0 * (min(d, key=d.get) == i["criador"])


def por_criador(g, f, criadores):
    r = {}
    for c in criadores:
        temas = {}
        for i in I:
            if i["grupo"] == g and i["criador"] == c:
                temas.setdefault(i["tema"], []).append(f(i))
        r[c] = st.mean(st.mean(v) for v in temas.values())
    return r


def faixa(vals, n=10000):
    vals = list(vals)
    ms = sorted(st.mean(rnd.choice(vals) for _ in vals) for _ in range(n))
    return st.mean(vals), ms[int(0.025 * n)], ms[int(0.975 * n)]


SEIS = [c for c in SETE if c != D]
p("== 1. Sem o Drauzio (6 criadores pedidos, 6 candidatos; acaso 16,7%)")
ac6 = {g: por_criador(g, acerto6, SEIS) for g in G}
ac7 = {g: por_criador(g, lambda i: 100.0 * i["regua"], SETE) for g in G}
p(f"{'grupo':13s} {'entre 7':>8s} {'entre 6, sem Drauzio':>21s}   por criador (entre 6)")
for g in G:
    p(f"{g:13s} {st.mean(ac7[g].values()):8.1f} {st.mean(ac6[g].values()):21.1f}   " + " ".join(f"{c[:5]} {ac6[g][c]:.1f}" for c in SEIS))
for a, b in (("A1", "Genérico"), ("A3", "A1"), ("A3", "A2"), ("A2", "A1"), ("A1", "A1 sem lista")):
    dif = [ac6[a][c] - ac6[b][c] for c in SEIS]
    m, lo, hi = faixa(dif)
    p(f"   {a} - {b}: {m:+.1f} ({lo:+.1f} a {hi:+.1f})  criadores + / - / 0: {sum(d > 0 for d in dif)} / {sum(d < 0 for d in dif)} / {sum(d == 0 for d in dif)}   "
      + " ".join(f"{d:+.1f}" for d in dif))
p()
p("== 2. A3 - A1 no acerto entre 7, tirando um criador de cada vez")
dif7 = {c: ac7["A3"][c] - ac7["A1"][c] for c in SETE}
p("todos:", f"{st.mean(dif7.values()):+.1f}")
for c in SETE:
    p(f"   sem {c:16s} {st.mean(v for k, v in dif7.items() if k != c):+.1f}")
p("   sem Drauzio e sem Manual do Mundo:", f"{st.mean(v for k, v in dif7.items() if k not in (D, 'ManualDoMundo')):+.1f}")
p()
p("== 3. Para onde vão os roteiros (% atribuída a cada criador; por acaso seria 14,3% cada)")
p(f"{'grupo':13s} " + " ".join(f"{c[:6]:>7s}" for c in SETE))
for g in G:
    it = [i for i in I if i["grupo"] == g]
    p(f"{g:13s} " + " ".join(f"{100 * st.mean(i['atribuido'] == c for i in it):7.1f}" for c in SETE))
p("-- só os erros (% dos erros que vai para cada criador)")
for g in G:
    er = [i for i in I if i["grupo"] == g and not i["regua"]]
    p(f"{g:13s} " + " ".join(f"{100 * st.mean(i['atribuido'] == c for i in er):7.1f}" for c in SETE) + f"   (n erros = {len(er)})")
p("-- roteiros pedidos para OUTRO criador que são atribuídos a cada um (%)")
for g in G:
    linha = []
    for c in SETE:
        it = [i for i in I if i["grupo"] == g and i["criador"] != c]
        linha.append(f"{100 * st.mean(i['atribuido'] == c for i in it):7.1f}")
    p(f"{g:13s} " + " ".join(linha))

(AQUI / "dados" / "155_sem_drauzio_e_destino_saida.txt").write_text("\n".join(out), encoding="utf-8")
