"""13/11: Conferência do reteste do juiz e da diferença A3 - A1 por criador, por amostra e sem dois criadores. Origem: verificação de 12/11 (verificacao-plano-fable-b.md).
Sem API. Só lê dados que já existem e imprime os números; a saída fica em dados/152_conferencia_juiz_reteste_e_por_criador_saida.txt.
Uso (Windows: python experimentos/152_conferencia_juiz_reteste_e_por_criador.py > experimentos/dados/152_conferencia_juiz_reteste_e_por_criador_saida.txt)"""
import json, pathlib, collections, statistics as st, sys, random, datetime
sys.stdout.reconfigure(encoding="utf-8")
D = pathlib.Path(__file__).resolve().parent / "dados"
L = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
d = L(D / "144_juiz_normalizado_e_reteste_pt.json"); J = d["julgamentos"]; print(list(d.keys())); print(collections.Counter(k.split("|")[0] for k in J))
sub = L(D / "144_subamostra_pt.json")["itens"]
qs = sorted(v["quando"] for v in J.values()); print("chamadas:", qs[0], qs[-1], "| gasto:", (D / "144_gasto_sonnet_preco_tabela.json").read_text())
p = D.parent / "144_juiz_normalizado_e_reteste.py"; print("mtime script:", datetime.datetime.fromtimestamp(p.stat().st_mtime))
SETE = sorted({s["criador"] for s in sub})
def fx(vals, gr, B=10000):
    rng = random.Random(3); por = collections.defaultdict(list)
    for v, g in zip(vals, gr): por[g].append(v)
    gs = list(por); bs = sorted(st.mean([x for _ in gs for x in por[rng.choice(gs)]]) for _ in range(B))
    return "%.2f (%.2f a %.2f)" % (st.mean(vals), bs[250], bs[9749])
rt = {s["id"]: J["reteste|" + s["id"]]["nota_geral"] for s in sub}
for a in ("A1", "A2", "A3", None):
    X = [s for s in sub if a in (None, s["arq"])]; dd = [rt[s["id"]] - s["nota_rodada"] for s in X]
    print(a or "Total", len(X), "idênticas %d (%.1f%%) ≤1: %d" % (sum(x == 0 for x in dd), 100 * st.mean(x == 0 for x in dd), sum(abs(x) <= 1 for x in dd)), "média", fx(dd, [s["criador"] for s in X]), "| rodada %.2f reteste %.2f" % (st.mean(s["nota_rodada"] for s in X), st.mean(rt[s["id"]] for s in X)))
limp = [s for s in sub if s["rejulgar_limpo"]]; print("limpos:", len(limp), collections.Counter(s["arq"] for s in limp))
kl = [k for k in J if k.startswith("limpo")][:2]; print(kl)
ln = {s["id"]: J["limpo|" + s["id"]]["nota_geral"] for s in limp}
print("limpo − rodada:", fx([ln[s["id"]] - s["nota_rodada"] for s in limp], [s["criador"] for s in limp]))
print("limpo − reteste:", fx([ln[s["id"]] - rt[s["id"]] for s in limp], [s["criador"] for s in limp]))
print("reteste − rodada (24):", fx([rt[s["id"]] - s["nota_rodada"] for s in limp], [s["criador"] for s in limp]))
nl = [s for s in sub if s["arq"] == "A3" and not s["rejulgar_limpo"]]
print("A3 sem sinal (18) reteste − rodada:", fx([rt[s["id"]] - s["nota_rodada"] for s in nl], [s["criador"] for s in nl]))
m = {(s["arq"], s["criador"], s["tema_id"]): s for s in sub}
for a, b in (("A3", "A1"), ("A3", "A2"), ("A2", "A1")):
    ks = [(c, t) for (q, c, t) in m if q == a]
    print(a, "−", b, "rodada", fx([m[a, c, t]["nota_rodada"] - m[b, c, t]["nota_rodada"] for c, t in ks], [c for c, t in ks]), "| reteste", fx([rt[m[a, c, t]["id"]] - rt[m[b, c, t]["id"]] for c, t in ks], [c for c, t in ks]))
# a penalidade da rodada inteira
it = L(D / "134_itens_rodada_final_pt.json")
P = collections.defaultdict(dict)
for i in it:
    if i["grupo"] in ("A1", "A2", "A3") and i.get("juiz") is not None: P[(i["criador"], i["tema"], int(i["amostra"]))][i["grupo"]] = i["juiz"]
ks = [k for k, v in P.items() if "A1" in v and "A3" in v]
print("rodada inteira A3−A1:", fx([P[k]["A3"] - P[k]["A1"] for k in ks], [k[0] for k in ks]), "n", len(ks), "| por criador", {c[:5]: round(st.mean(P[k]["A3"] - P[k]["A1"] for k in ks if k[0] == c), 2) for c in SETE})
# por amostra: quão variável é A3−A1 entre as 10 amostras (42 pares cada)?
print("A3−A1 por amostra (42 pares):", [round(st.mean(P[k]["A3"] - P[k]["A1"] for k in ks if k[2] == a), 2) for a in range(1, 11)])
print("por criador exato:", {c[:5]: round(st.mean(P[k]["A3"] - P[k]["A1"] for k in ks if k[0] == c), 4) for c in SETE})
k2 = [k for k in ks if k[0] not in ("VoceSabia", "DrauzioVarella")]
print("sem VoceSabia e Drauzio:", fx([P[k]["A3"] - P[k]["A1"] for k in k2], [k[0] for k in k2]))
for fora in SETE:
    kk = [k for k in ks if k[0] != fora]; print("  sem", fora, fx([P[k]["A3"] - P[k]["A1"] for k in kk], [k[0] for k in kk]))
ks2 = [k for k, v in P.items() if "A2" in v and "A3" in v]
print("rodada inteira A3−A2:", fx([P[k]["A3"] - P[k]["A2"] for k in ks2], [k[0] for k in ks2]), {c[:5]: round(st.mean(P[k]["A3"] - P[k]["A2"] for k in ks2 if k[0] == c), 2) for c in SETE})
# dif-em-dif: subida do reteste nos com sinal − nos sem sinal, por criador
a3 = [s for s in sub if s["arq"] == "A3"]
rng = random.Random(5); bs = []
por = collections.defaultdict(list)
for s in a3: por[s["criador"]].append(s)
def dd(X):
    f = [rt[s["id"]] - s["nota_rodada"] for s in X if s["rejulgar_limpo"]]; n = [rt[s["id"]] - s["nota_rodada"] for s in X if not s["rejulgar_limpo"]]
    return st.mean(f) - st.mean(n) if f and n else None
for _ in range(10000):
    X = [s for _ in SETE for s in por[rng.choice(SETE)]]; v = dd(X)
    if v is not None: bs.append(v)
bs.sort(); print("dif-em-dif (com sinal − sem sinal) na subida reteste−rodada: %.2f (%.2f a %.2f)" % (dd(a3), bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]))
print("com sinal por criador:", {c[:5]: sum(s["rejulgar_limpo"] for s in por[c]) for c in SETE})
