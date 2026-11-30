"""185 — Anomalias nos roteiros (Átila, Manual, Nerdologia → Drauzio, tema real, juiz × régua, ficha). Só cálculo local.

  1. Traços dos roteiros por criador e condição contra os vídeos reais do criador (exagero/apagamento).
  2. Ritmo traço a traço: o que afasta os roteiros do Átila e do Manual do próprio perfil e os aproxima do vencedor.
  3. Homogeneização: separação entre os perfis dos roteiros de criadores diferentes × separação entre os vídeos reais.
  4. Tipicidade no tema real: distância ao próprio perfil dos originais × dos roteiros.
  5. Juiz × régua: correlação das diferenças por criador; dentro da A3, nota com e sem travessão/negrito/porcentagem.
  6. Ficha: A3 × A3 sem ficha (amostras 2 a 5), traços e acerto por criador.
  7. Tamanho: acerto por diferença de tamanho em relação ao criador pedido.
Saídas: dados/185_roteiros_pt.json e _saida.txt.
"""
from __future__ import annotations
import collections, importlib.util, json, pathlib, re
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
s = importlib.util.spec_from_file_location("b182", AQUI / "182_base_anomalias.py")
b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
SETE, C, FAMS, ABR, IDX = b.SETE, b.CURTO, b.FAMS, b.ABR, b.IDX
LOG, OUT = [], {}


def p(*a):
    t = " ".join(str(x) for x in a); print(t, flush=True); LOG.append(t)


R = b.rodada()
X = b.extras()
TR = b.tema_real()
VIS, NV, N1 = b.VIS, b.NV, b.N1
for docs in (R, X, TR):
    tot = b.soma(b.famD(docs))
    for d, a, row in zip(docs, b.atrib(tot), tot):
        d["at"], d["tot"] = a, row


def extra_tracos(d):
    t = d["texto"]; low = t.lower(); n = b.ex.norm(t)
    fs = [f for f in re.split(r"(?<=[.!?…])\s+", t.strip()) if f.strip()]
    prim = re.sub(r"[*#_]", "", fs[0]).strip().lower() if fs else ""
    w = n.split()
    def taxa(expr):
        return 100 * len(re.findall(r"\b" + expr + r"\b", n)) / max(len(w), 1)
    return {**b.tracos(d),
            "moral_da_historia": float("moral da historia" in n),
            "abre_voce_ja": float(prim.startswith(("você já", "voce ja", "já pensou"))),
            "abre_pergunta": float(prim.endswith("?")),
            "tem_porcento": float("%" in t or " por cento" in low),
            "tem_negrito": float("**" in t),
            "tem_travessao": float("—" in t or " – " in t),
            "a_gente": taxa("a gente"), "super": taxa("super"), "ne": taxa("ne"), "tipo": taxa("tipo"),
            "so_que": taxa("so que"), "voce": taxa("voce"), "ta": taxa("ta"), "olha": taxa("olha"),
            "pal_por_virgula": d["F"]["ritmo_pal_por_virgula"], "prop_longa": d["F"]["ritmo_prop_longa"],
            "prop_curta": d["F"]["ritmo_prop_curta"], "prop_conjuncao": d["F"]["ritmo_prop_conjuncao"]}


for docs in (R, X, TR, VIS, NV, N1):
    for d in docs:
        d["T"] = extra_tracos(d)
KEYS = ["palavras", "pal_por_frase", "prop_longa", "prop_curta", "virgulas_100", "pal_por_virgula", "prop_conjuncao",
        "marcas_fala_100", "a_gente", "super", "ne", "tipo", "so_que", "voce", "ta", "olha", "interrog_100", "abre_pergunta",
        "abre_voce_ja", "moral_da_historia", "tem_porcento", "tem_negrito", "tem_travessao", "tam_palavra"]


def media(docs, k):
    return float(np.mean([d["T"][k] for d in docs])) if docs else float("nan")


# ---------- 1. traços
p("=== 1. Traços médios por criador: reais (lidos+reservados) | A1 | A2 | A3 | genérico | A3-SF ; z = (roteiro − real)/desvio real")
OUT["tracos"] = {}
for c in SETE:
    reais = [d for d in VIS + NV if d["criador"] == c]
    grupos = {"reais": reais, "lidos": [d for d in VIS if d["criador"] == c]}
    for cnd in ("A1", "A2", "A3", "genérico", "A1 sem lista"):
        grupos[cnd] = [d for d in R if d["cond"] == cnd and d["criador"] == c]
    grupos["A3-SF"] = [d for d in X if d["cond"] == "A3-SF" and d["criador"] == c]
    grupos["A3-D (mesmas amostras 2-5)"] = [d for d in X if d["cond"] == "A3" and d["criador"] == c and 2 <= d["amostra"] <= 5]
    row = {}
    for k in KEYS:
        sd = float(np.std([d["T"][k] for d in reais], ddof=1)) or 1.0
        mr = media(reais, k)
        row[k] = {g: round(media(v, k), 3) for g, v in grupos.items()}
        row[k]["z"] = {g: round((media(v, k) - mr) / sd, 2) for g, v in grupos.items() if g not in ("reais", "lidos")}
    OUT["tracos"][C[c]] = row
    p(f"\n  {C[c]}")
    for k in KEYS:
        r = row[k]
        p(f"    {k:18s} real {r['reais']:7.2f} | A1 {r['A1']:7.2f} ({r['z']['A1']:+.1f}) | A2 {r['A2']:7.2f} ({r['z']['A2']:+.1f}) | "
          f"A3 {r['A3']:7.2f} ({r['z']['A3']:+.1f}) | gen {r['genérico']:7.2f} ({r['z']['genérico']:+.1f}) | A3-SF {r['A3-SF']:7.2f} ({r['z']['A3-SF']:+.1f})")

# variação entre criadores de cada traço: os roteiros diferenciam os criadores tanto quanto os reais? (razão entre desvios das médias)
p("\n  Variação entre criadores (desvio das 7 médias) nos roteiros ÷ nos reais (1 = mesma diferenciação; < 1 = homogeneização)")
OUT["razao_variacao"] = {}
for k in KEYS:
    mr = np.std([media([d for d in VIS + NV if d["criador"] == c], k) for c in SETE])
    r = {}
    for cnd in ("A1", "A2", "A3", "genérico"):
        mc = np.std([media([d for d in R if d["cond"] == cnd and d["criador"] == c], k) for c in SETE])
        r[cnd] = round(float(mc / mr), 2) if mr > 1e-9 else None
    OUT["razao_variacao"][k] = r
    p(f"    {k:18s}", r)

# ---------- 2. ritmo traço a traço (Átila e Manual)
p("\n=== 2. Ritmo traço a traço (z padronizado da régua): média do roteiro − centróide do pedido, e − centróide do vencedor")
t_, z_, ztr = b.aj["ritmo"]
cent = np.vstack([ztr[b.y == c].mean(axis=0) for c in SETE])
nomes = sorted(k for k in VIS[0]["F"] if k.startswith("ritmo_"))
OUT["ritmo_tracos"] = {}
for c, cnds in (("AtilaIamarino", ("A1", "A2", "A3")), ("ManualDoMundo", ("A1", "A2", "A3")), ("NerdologiaX", ())):
    for cnd in cnds:
        docs = [d for d in R if d["cond"] == cnd and d["criador"] == c]
        Z = z_(np.vstack([t_(d) for d in docs]))
        win = collections.Counter(d["at"] for d in docs if d["at"] != c).most_common(1)[0][0]
        dp = Z.mean(axis=0) - cent[IDX[c]]
        dw = Z.mean(axis=0) - cent[IDX[win]]
        OUT["ritmo_tracos"][f"{C[c]} {cnd}"] = {"vencedor_principal": C[win],
                                                 **{n: {"−pedido": round(float(a), 2), "−vencedor": round(float(w), 2)} for n, a, w in zip(nomes, dp, dw)}}
        p(f"  {C[c]} {cnd} (vencedor principal {C[win]}):", " ".join(f"{n[6:]}:{a:+.2f}/{w:+.2f}" for n, a, w in zip(nomes, dp, dw)))
p("  centróides de ritmo (z): ", {C[c]: {n[6:]: round(float(v), 2) for n, v in zip(nomes, cent[IDX[c]])} for c in ("AtilaIamarino", "PauloJubilut", "ManualDoMundo", "CienciaTodoDia", "VoceSabia")})

# contribuição de cada família para Átila perder (margem pedido − vencedor por família)
p("\n  Átila e Manual: margem por família (distância ao pedido − ao vencedor; >0 empurra para o vencedor), média dos roteiros errados")
OUT["margem_familia"] = {}
DR = b.famD(R)
for c in ("AtilaIamarino", "ManualDoMundo", "Nerdologia", "DrauzioVarella"):
    for cnd in ("A1", "A2", "A3"):
        ii = [i for i, d in enumerate(R) if d["cond"] == cnd and d["criador"] == c and d["at"] != c]
        if not ii:
            continue
        r = {ABR[f]: round(float(np.mean([DR[f][i, IDX[c]] - DR[f][i, IDX[R[i]["at"]]] for i in ii])), 3) for f in FAMS}
        OUT["margem_familia"][f"{C[c]} {cnd}"] = {"n_errados": len(ii), **r}
        p(f"    {C[c]:8s} {cnd} (n={len(ii)})", r)

# ---------- 3. homogeneização (perfis dos roteiros)
p("\n=== 3. Separação média entre os centróides dos 7 criadores (soma das 4 famílias ÷ escala), reais × roteiros")
OUT["separacao"] = {}
def separacao(docs):
    tot = 0.0; pares = 0
    cs = {}
    for f in FAMS:
        t, z, _ = b.aj[f]
        Z = z(np.vstack([t(d) for d in docs]))
        cs[f] = np.vstack([Z[[i for i, d in enumerate(docs) if d["criador"] == c]].mean(axis=0) for c in SETE])
    M = np.zeros((7, 7))
    for f in FAMS:
        A = cs[f]
        if b.REG[f] == "euclidiana":
            D = np.linalg.norm(A[:, None] - A[None], axis=2)
        else:
            An = A / np.linalg.norm(A, axis=1, keepdims=True); D = 1 - An @ An.T
        M += D / b.escala[f]
    return float(M[np.triu_indices(7, 1)].mean()), M
for nome, docs in [("reservados", NV), ("lidos", VIS)] + [(c, [d for d in R if d["cond"] == c]) for c in ("A1", "A2", "A3", "genérico", "A1 sem lista")]:
    m, M = separacao(docs)
    OUT["separacao"][nome] = round(m, 3)
    p(f"  {nome:14s} {m:.3f}")
# dispersão interna: distância média de cada roteiro ao centróide dos roteiros do mesmo criador/condição (família palavras e ritmo)
# ---------- 4. tipicidade no tema real
p("\n=== 4. Tema real: distância ao próprio perfil (soma) e acerto, originais × roteiros, por criador")
DN1 = b.soma(b.famD(N1)); at_n1 = b.atrib(DN1)
DNV = b.soma(b.famD(NV))
OUT["tema_real"] = {}
vid_orig = {d["video"].rsplit(".", 1)[0]: (d, DN1[i]) for i, d in enumerate(N1)}
for c in [x for x in SETE if x != "AtilaIamarino"]:
    orig = [DN1[i, IDX[c]] for i, d in enumerate(N1) if d["criador"] == c]
    marg_o = [DN1[i, IDX[c]] - np.delete(DN1[i], IDX[c]).min() for i, d in enumerate(N1) if d["criador"] == c]
    r = {}
    for cnd in ("A1", "A2", "A3"):
        docs = [d for d in TR if d["cond"] == cnd and d["criador"] == c]
        r[cnd] = {"dist": round(float(np.mean([d["tot"][IDX[c]] for d in docs])), 2),
                  "margem": round(float(np.mean([d["tot"][IDX[c]] - np.delete(d["tot"], IDX[c]).min() for d in docs])), 2),
                  "palavras": round(media(docs, "palavras")), "acerto": b.pct(sum(d["at"] == c for d in docs), len(docs))}
    OUT["tema_real"][C[c]] = {"original": {"dist": round(float(np.mean(orig)), 2), "margem": round(float(np.mean(marg_o)), 2),
                                           "palavras": round(media([d for d in N1 if d["criador"] == c], "palavras")),
                                           "acerto": b.pct(sum(1 for i, d in enumerate(N1) if d["criador"] == c and at_n1[i] == c), 5)}, **r}
    p(f"  {C[c]:8s}", OUT["tema_real"][C[c]])
# pareado por vídeo: o roteiro fica mais perto do perfil que o original do mesmo tema?
mais_perto = []
for d in TR:
    o = vid_orig.get(d["tema"])
    if o:
        mais_perto.append(d["tot"][IDX[d["criador"]]] < o[1][IDX[d["criador"]]])
OUT["tema_real_pareado_mais_perto_pct"] = b.pct(sum(mais_perto), len(mais_perto))
p("  roteiros mais perto do perfil do criador que o próprio original do tema:", OUT["tema_real_pareado_mais_perto_pct"], "% de", len(mais_perto))
# dispersão: desvio da distância ao próprio perfil, reais × roteiros (roteiros concentrados perto do centro?)
for c in [x for x in SETE if x != "AtilaIamarino"]:
    reais = [DNV[i, IDX[c]] for i, d in enumerate(NV) if d["criador"] == c]
    rot = [d["tot"][IDX[c]] for d in TR if d["criador"] == c]
    p(f"    {C[c]:8s} distância ao perfil: reservados (não LOO) média {np.mean(reais):.2f} dp {np.std(reais):.2f} | roteiros tema real média {np.mean(rot):.2f} dp {np.std(rot):.2f}")

# ---------- 5. juiz
p("\n=== 5. Juiz × régua")
J = {}
for cond, rot in (("padrao", None), ("generico", "genérico"), ("sem_lista", "A1 sem lista")):
    for a in range(1, 11):
        f = b.DADOS / f"rodada_final_juiz_{cond}_a{a}_pt.json"
        for k, v in json.loads(f.read_text(encoding="utf-8")).items():
            arq, cri, tema = k.split("|")
            J[(rot or arq, cri, tema, a)] = v
for d in R:
    v = J.get((d["cond"], d["criador"], d["tema"], d["amostra"]))
    d["nota"] = v.get("nota_geral") if isinstance(v, dict) else None
    d["just"] = v.get("justificativa", "") if isinstance(v, dict) else ""
p("  notas encontradas:", sum(d["nota"] is not None for d in R), "de", len(R))
reg = {c: 100 * (np.mean([d["at"] == c for d in R if d["cond"] == "A3" and d["criador"] == c]) - np.mean([d["at"] == c for d in R if d["cond"] == "A1" and d["criador"] == c])) for c in SETE}
jui = {c: np.mean([d["nota"] for d in R if d["cond"] == "A3" and d["criador"] == c and d["nota"] is not None]) - np.mean([d["nota"] for d in R if d["cond"] == "A1" and d["criador"] == c and d["nota"] is not None]) for c in SETE}
rr = float(np.corrcoef([reg[c] for c in SETE], [jui[c] for c in SETE])[0, 1])
OUT["juiz_regua_por_criador"] = {"A3−A1 régua": {C[c]: round(reg[c], 1) for c in SETE}, "A3−A1 juiz": {C[c]: round(float(jui[c]), 2) for c in SETE}, "pearson": round(rr, 2)}
p("  ", OUT["juiz_regua_por_criador"])
# nota do juiz conforme o roteiro foi ou não atribuído ao criador pela régua
p("  nota média quando a régua acerta × erra, por condição")
OUT["juiz_regua_roteiro"] = {}
for cnd in ("A1", "A2", "A3", "genérico"):
    ac = [d["nota"] for d in R if d["cond"] == cnd and d["nota"] is not None and d["at"] == d["criador"]]
    er = [d["nota"] for d in R if d["cond"] == cnd and d["nota"] is not None and d["at"] != d["criador"]]
    OUT["juiz_regua_roteiro"][cnd] = {"acerta": round(float(np.mean(ac)), 2), "erra": round(float(np.mean(er)), 2), "n": [len(ac), len(er)]}
    p(f"    {cnd:9s}", OUT["juiz_regua_roteiro"][cnd])
# formatação e nota dentro de cada arquitetura
p("  nota com e sem traço de formatação (dentro da condição, média dos criadores para tirar o efeito do criador)")
OUT["juiz_formatacao"] = {}
for cnd in ("A1", "A2", "A3"):
    r = {}
    for k in ("tem_travessao", "tem_negrito", "tem_porcento", "moral_da_historia", "abre_pergunta"):
        difs = []
        for c in SETE:
            com = [d["nota"] for d in R if d["cond"] == cnd and d["criador"] == c and d["nota"] is not None and d["T"][k] > 0]
            sem = [d["nota"] for d in R if d["cond"] == cnd and d["criador"] == c and d["nota"] is not None and d["T"][k] == 0]
            if len(com) >= 3 and len(sem) >= 3:
                difs.append(np.mean(com) - np.mean(sem))
        r[k] = {"dif_media_com−sem": round(float(np.mean(difs)), 2) if difs else None, "criadores": len(difs),
                "pct_roteiros_com": b.pct(sum(d["T"][k] > 0 for d in R if d["cond"] == cnd), sum(d["cond"] == cnd for d in R))}
    OUT["juiz_formatacao"][cnd] = r
    p(f"    {cnd}", r)
# palavras das justificativas
KW = {"formal/escrito/texto": r"formal|escrit|redaç|texto escrito|literári", "travessão/pontuação": r"travess|pontua",
      "dados/números": r"\bdado|númer|estatíst|porcent|%", "estrutura/lista/tópicos": r"lista|tópic|estrutura|didátic",
      "marcas/expressões": r"express|marca|bordão|muleta", "abertura": r"abertura|abre|gancho", "fecho/CTA": r"fecho|fecha|cta|encerr"}
OUT["justificativas"] = {}
for cnd in ("A1", "A2", "A3"):
    js = [d["just"].lower() for d in R if d["cond"] == cnd]
    OUT["justificativas"][cnd] = {k: b.pct(sum(bool(re.search(v, j)) for j in js), len(js)) for k, v in KW.items()}
    p(f"    justificativas {cnd}:", OUT["justificativas"][cnd])

# ---------- 6. ficha
p("\n=== 6. Ficha: acerto por criador A3-D × A3-SF (amostras 2 a 5) e destinos")
OUT["ficha"] = {}
for c in SETE:
    a3 = [d for d in X if d["cond"] == "A3" and d["criador"] == c and 2 <= d["amostra"] <= 5]
    sf = [d for d in X if d["cond"] == "A3-SF" and d["criador"] == c and 2 <= d["amostra"] <= 5]
    OUT["ficha"][C[c]] = {"A3-D": b.pct(sum(d["at"] == c for d in a3), len(a3)), "A3-SF": b.pct(sum(d["at"] == c for d in sf), len(sf)),
                          "destinos_SF": {C[k]: n for k, n in collections.Counter(d["at"] for d in sf if d["at"] != c).most_common(3)},
                          "palavras": [round(media(a3, "palavras")), round(media(sf, "palavras"))]}
    p(f"  {C[c]:8s}", OUT["ficha"][C[c]])

# ---------- 7. tamanho relativo
p("\n=== 7. Tamanho do roteiro ÷ mediana do criador pedido (lidos) e acerto")
med = {c: float(np.median([len(d["ws"]) for d in VIS if d["criador"] == c])) for c in SETE}
OUT["tamanho"] = {}
for cnd in ("A1", "A2", "A3", "genérico"):
    r = {}
    for c in SETE:
        docs = [d for d in R if d["cond"] == cnd and d["criador"] == c]
        r[C[c]] = round(float(np.median([len(d["ws"]) / med[c] for d in docs])), 2)
    OUT["tamanho"][cnd] = r
    p(f"  {cnd:9s} razão mediana:", r)
bins = [(0, .8), (.8, 1.2), (1.2, 1.6), (1.6, 9)]
for cnd in ("A1", "A2", "A3"):
    r = {}
    for lo, hi in bins:
        docs = [d for d in R if d["cond"] == cnd and lo <= len(d["ws"]) / med[d["criador"]] < hi]
        r[f"{lo}-{hi}"] = f"{b.pct(sum(d['at'] == d['criador'] for d in docs), len(docs))}% (n={len(docs)})"
    OUT["tamanho"][cnd + " acerto por faixa"] = r
    p(f"  {cnd} acerto por faixa de razão:", r)

b.salvar("185_roteiros", OUT, LOG)
