"""Atribuição x proximidade: o acerto da régua (o roteiro é atribuído ao criador pedido entre os 7) e a
proximidade ao perfil do criador pedido são a mesma coisa?

Sem API e sem gerar nada. Usa só dados/134_itens_rodada_final_pt.json (2.099 roteiros com dist_7, posição e
aderência relativa já calculadas pelo 101).

Definições (todas da régua de quatro famílias):
  d_ped   = distância do roteiro ao perfil do criador pedido (menor = mais perto)
  d_conc  = distância ao mais próximo dos outros 6 criadores
  margem  = d_conc - d_ped (acima de zero = acerto)
  ader    = aderência relativa: fração dos 12 vídeos de exemplo do criador que ficam tão longe ou mais longe do
            perfil dele do que o roteiro (0,5 = vídeo real típico; 1,0 = mais perto do centro que todos os 12)

Perguntas:
  1. Entre grupos, quem acerta mais também fica mais perto do criador pedido?
  2. Quantos roteiros acertam estando longe (ader baixa) e quantos erram estando perto (ader alta)?
  3. A diferença A3 - A1 no acerto vem de d_ped ou de d_conc? (criador como unidade)
  4. Quantos roteiros ficam mais perto do centro do perfil que todos os vídeos reais (ader = 1)?

Saída: dados/153_atribuicao_x_proximidade_saida.txt
"""
import json
import pathlib
import random
import statistics as st

AQUI = pathlib.Path(__file__).resolve().parent
I = json.loads((AQUI / "dados" / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))
G = ["A1", "A2", "A3", "sem_lista", "generico"]
grupos = sorted({i["grupo"] for i in I})
SETE = sorted({i["criador"] for i in I})
rnd = random.Random(20261114)
out = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out.append(s)


for i in I:
    d = i["dist_7"]
    i["d_ped"] = d[i["criador"]]
    i["d_conc"] = min(v for c, v in d.items() if c != i["criador"])
    i["margem"] = i["d_conc"] - i["d_ped"]


def por_criador(g, f):
    """média por criador (cada criador = média dos temas, cada tema = média das amostras)"""
    r = {}
    for c in SETE:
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


p("grupos no arquivo:", grupos, "| roteiros:", len(I))
p()
p("== 1. Por grupo: acerto, proximidade ao pedido e distância ao concorrente (média dos 7 criadores)")
p(f"{'grupo':10s} {'acerto%':>8s} {'d_ped':>7s} {'d_conc':>7s} {'margem':>7s} {'ader_med':>8s} {'ader>=0,5':>9s} {'ader=1':>7s} {'ader=0':>7s}")
for g in grupos:
    it = [i for i in I if i["grupo"] == g]
    ac = st.mean(por_criador(g, lambda i: 100.0 * i["regua"]).values())
    dp = st.mean(por_criador(g, lambda i: i["d_ped"]).values())
    dc = st.mean(por_criador(g, lambda i: i["d_conc"]).values())
    mg = st.mean(por_criador(g, lambda i: i["margem"]).values())
    p(f"{g:10s} {ac:8.1f} {dp:7.3f} {dc:7.3f} {mg:7.3f} {st.median(i['aderencia'] for i in it):8.3f} "
      f"{100 * st.mean(i['aderencia'] >= 0.5 for i in it):8.1f}% {100 * st.mean(i['aderencia'] >= 0.999 for i in it):6.1f}% "
      f"{100 * st.mean(i['aderencia'] <= 0.001 for i in it):6.1f}%")
p("(vídeo real de exemplo, por construção: aderência mediana perto de 0,5)")
p()
p("== 2. Acerto x proximidade, roteiro a roteiro")
for g in grupos:
    it = [i for i in I if i["grupo"] == g]
    ac = [i for i in it if i["regua"]]
    er = [i for i in it if not i["regua"]]
    longe_ac = 100 * st.mean(i["aderencia"] < 0.25 for i in ac) if ac else float("nan")
    perto_er = 100 * st.mean(i["aderencia"] >= 0.5 for i in er) if er else float("nan")
    p(f"{g:10s} acertos {len(ac):4d}: {longe_ac:5.1f}% com aderência < 0,25 (acerta longe) | "
      f"erros {len(er):4d}: {perto_er:5.1f}% com aderência >= 0,5 (erra perto)")
p()
p("== 2b. Por criador: acerto% / aderência mediana / % com aderência = 1")
for g in grupos:
    linha = []
    for c in SETE:
        it = [i for i in I if i["grupo"] == g and i["criador"] == c]
        linha.append(f"{c[:6]} {100 * st.mean(i['regua'] for i in it):5.1f}/{st.median(i['aderencia'] for i in it):.2f}/"
                     f"{100 * st.mean(i['aderencia'] >= 0.999 for i in it):3.0f}")
    p(f"{g:10s}", " | ".join(linha))
p()
p("== 3. Diferenças entre grupos com o criador como unidade (média; faixa 95% reamostrando criadores)")
pares = [("A3", "A1"), ("A3", "A2"), ("A2", "A1"), ("A1", "Genérico"), ("A3", "Genérico")]
medidas = [("acerto (pontos)", lambda i: 100.0 * i["regua"]), ("d_ped", lambda i: i["d_ped"]),
           ("d_conc", lambda i: i["d_conc"]), ("margem", lambda i: i["margem"]), ("aderência", lambda i: i["aderencia"])]
for a, b in pares:
    if a not in grupos or b not in grupos:
        continue
    p(f"-- {a} - {b}")
    for nome, f in medidas:
        A, B = por_criador(a, f), por_criador(b, f)
        dif = [A[c] - B[c] for c in SETE]
        m, lo, hi = faixa(dif)
        pos = sum(d > 0 for d in dif)
        p(f"   {nome:16s} {m:+8.3f} ({lo:+.3f} a {hi:+.3f})  criadores + / - : {pos} / {7 - pos}   "
          + " ".join(f"{c[:5]} {d:+.2f}" for c, d in zip(SETE, dif)))
p()
p("== 4. Correlação de postos entre aderência e nota do juiz, dentro de cada grupo")


def postos(x):
    o = sorted(range(len(x)), key=lambda k: x[k])
    r = [0.0] * len(x)
    k = 0
    while k < len(o):
        j = k
        while j + 1 < len(o) and x[o[j + 1]] == x[o[k]]:
            j += 1
        for t in range(k, j + 1):
            r[o[t]] = (k + j) / 2 + 1
        k = j + 1
    return r


def spearman(x, y):
    rx, ry = postos(x), postos(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


for g in grupos:
    it = [i for i in I if i["grupo"] == g and i.get("juiz") is not None]
    if len(it) > 10:
        p(f"{g:10s} n={len(it):4d}  juiz x aderência {spearman([i['aderencia'] for i in it], [i['juiz'] for i in it]):+.2f}   "
          f"juiz x margem {spearman([i['margem'] for i in it], [i['juiz'] for i in it]):+.2f}   "
          f"juiz x (-d_ped) {spearman([-i['d_ped'] for i in it], [i['juiz'] for i in it]):+.2f}")

(AQUI / "dados" / "153_atribuicao_x_proximidade_saida.txt").write_text("\n".join(out), encoding="utf-8")
