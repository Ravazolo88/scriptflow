"""12/11 (reunião de 11/11, ponto 8): cópia medida com um algoritmo de plágio estabelecido. Sem API.

Algoritmo: winnowing (Schleimer, Wilkerson e Aiken, 2003), o mesmo princípio do MOSS.
  1. Normalização: minúsculas, sem acento, pontuação vira espaço (a mesma _norm do script 51, usada pela regra atual).
  2. k-gramas de PALAVRAS, k = 5. Hash de 64 bits (blake2b) de cada k-grama.
  3. Janela w = 4: em cada janela de w hashes consecutivos guarda-se o menor (o mais à direita em empate).
     Os hashes guardados são as impressões digitais do texto.
  Garantias do artigo: trecho comum com menos de k palavras nunca é detectado (limiar de ruído = 5 palavras);
  trecho comum com t = w + k - 1 = 8 palavras ou mais é sempre detectado. t = 8 coincide com o limite da regra atual
  (no máximo 8 palavras seguidas), e k = 5 fica uma palavra acima da sequência de 4 palavras da regra atual.
  Similaridade = contenção (Broder, 1997): fração das impressões do texto que aparecem nas impressões da fonte.
  "Sem bordões": não conta as impressões que são k-gramas presentes em 2 ou mais vídeos lidos do criador da fonte
  (análogo ao corte de passagens frequentes do MOSS e ao corte de bordões da regra atual).

Matrizes:
  (a) roteiros de cada condição (A1, A2, A3, A1 sem lista, Genérico) × os 12 lidos de cada um dos 7 criadores;
  (b) base real: lidos de um criador × lidos dos outros (e × os outros 11 lidos do mesmo, deixando o próprio de fora),
      e nunca vistos de cada criador × lidos dos 7;
  (c) maior trecho contínuo em comum (palavras, exato, difflib sem autojunk) por condição e na base real.
Comparação com a regra atual (script 51, conteudo: 5% de 4-gramas sem bordões e no máximo 8 palavras seguidas).
Sensibilidade: outros k e w com o mesmo t, k-gramas exatos de 8 palavras e k-gramas de caracteres.
Limiares das bandeiras definidos antes de rodar: (i) contenção sem bordões > 5% (o número da regra atual);
(ii) contenção sem bordões acima do maior valor dos 104 nunca vistos contra os lidos do próprio criador.

Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/138_plagio_winnowing.py
Saída: dados/138_plagio_winnowing_pt.json"""
import collections, difflib, hashlib, importlib.util, json, pathlib, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DD = EXP / "dados"
CORP = RAIZ / "corpus" / "pt"
sys.path.insert(0, str(RAIZ)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m51", EXP / "51_regua_completa_e_dele.py")
m51 = importlib.util.module_from_spec(sp); sp.loader.exec_module(m51)

SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
GRUPOS = ["A1", "A2", "A3", "A1 sem lista", "Genérico"]
PRINCIPAL = ("palavras", 5, 4)
CONFIGS = [PRINCIPAL, ("palavras", 4, 5), ("palavras", 6, 3), ("palavras", 8, 1), ("caracteres", 20, 20)]
rng = np.random.default_rng(20261112)


def ler(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- dados
reais = []
for arq, part in (("transcriptions", "visto"), ("holdout", "nv"), ("reserva2", "nv"), ("reserva3", "nv")):
    for c, vs in ler(CORP / f"{arq}.json").items():
        for v in vs:
            t = (v.get("transcription") or "").strip()
            if c in SETE and t:
                reais.append({"tipo": "real", "part": part, "criador": c, "video": v["video"], "texto": t})
LIDOS = [d for d in reais if d["part"] == "visto"]
NV = [d for d in reais if d["part"] == "nv"]

rots = []
for cond, mapa in (("padrao", {"A1": "A1", "A2": "A2", "A3": "A3"}), ("generico", {"A1": "Genérico"}),
                   ("sem_lista", {"A1": "A1 sem lista"})):
    for k in range(1, 11):
        for r in ler(DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json")["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in mapa and (r.get("roteiro") or "").strip():
                rots.append({"tipo": "roteiro", "grupo": mapa[r["arq"]], "amostra": k, "criador": r["criador"],
                             "tema": r["tema_id"], "texto": r["roteiro"].strip()})
print("lidos", len(LIDOS), "nunca vistos", len(NV), "roteiros", collections.Counter(r["grupo"] for r in rots))


# ---------------------------------------------------------------- winnowing
def h64(s):
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")


def kgramas(toks, unidade, k):
    if unidade == "palavras":
        return [h64(" ".join(toks[i:i + k])) for i in range(len(toks) - k + 1)]
    s = "".join(toks)  # caracteres: sem espaços, como no MOSS para texto
    return [h64(s[i:i + k]) for i in range(len(s) - k + 1)]


def winnow(hs, w):
    """Winnowing robusto: em cada janela, o menor hash; em empate, o mais à direita; grava cada posição uma vez."""
    if not hs:
        return set()
    if len(hs) <= w:
        return {min(hs)}
    fp, ult = set(), -1
    for i in range(len(hs) - w + 1):
        jan = hs[i:i + w]
        mn = min(jan)
        pos = i + max(j for j, x in enumerate(jan) if x == mn)
        if pos != ult:
            fp.add(mn); ult = pos
    return fp


def preparar(cfg):
    unidade, k, w = cfg
    for d in reais + rots:
        hs = kgramas(d["toks"], unidade, k)
        d.setdefault("H", {})[cfg] = set(hs)
        d.setdefault("FP", {})[cfg] = winnow(hs, w)


for d in reais + rots:
    d["toks"] = m51._norm(d["texto"])
for cfg in CONFIGS:
    preparar(cfg)

POR_C = {c: [d for d in LIDOS if d["criador"] == c] for c in SETE}


def fonte(c, cfg, sem=None):
    """União das impressões dos lidos de c e bordões (k-gramas em 2+ lidos de c), deixando de fora o vídeo `sem`."""
    vs = [v for v in POR_C[c] if v is not sem]
    uni = set().union(*[v["FP"][cfg] for v in vs])
    cont = collections.Counter(h for v in vs for h in v["H"][cfg])
    return uni, {h for h, n in cont.items() if n >= 2}, vs


FONTE = {cfg: {c: fonte(c, cfg) for c in SETE} for cfg in CONFIGS}


def contencao(fp, uni, bord):
    if not fp:
        return 0.0, 0.0
    com = fp & uni
    return len(com) / len(fp), len(com - bord) / len(fp)


def medir(d, cfg):
    """Contenção de d contra os lidos de cada criador: união (bruta e sem bordões) e o maior valor contra um só vídeo."""
    out = {}
    for c in SETE:
        if d["tipo"] == "real" and d["part"] == "visto" and d["criador"] == c:
            uni, bord, vs = fonte(c, cfg, sem=d)  # deixa o próprio vídeo de fora
        else:
            uni, bord, vs = FONTE[cfg][c]
        bruta, sb = contencao(d["FP"][cfg], uni, bord)
        um = max((len(d["FP"][cfg] & v["FP"][cfg]) / max(len(d["FP"][cfg]), 1) for v in vs), default=0.0)
        out[c] = {"bruta": bruta, "sem_bordoes": sb, "um_video": um}
    return out


for cfg in CONFIGS:
    for d in reais + rots:
        d.setdefault("C", {})[cfg] = medir(d, cfg)

# ---------------------------------------------------------------- maior trecho contínuo (palavras, exato)
MATCHERS = []
for v in LIDOS:
    sm = difflib.SequenceMatcher(None, autojunk=False)
    sm.set_seq2(v["toks"])
    MATCHERS.append((v, sm))
for d in reais + rots:
    melhor = {c: (0, "", "") for c in SETE}
    for v, sm in MATCHERS:
        if v is d:
            continue
        sm.set_seq1(d["toks"])
        mt = sm.find_longest_match(0, len(d["toks"]), 0, len(v["toks"]))
        if mt.size > melhor[v["criador"]][0]:
            melhor[v["criador"]] = (mt.size, " ".join(d["toks"][mt.a:mt.a + mt.size]), v["video"])
    d["trecho"] = melhor

# ---------------------------------------------------------------- regra atual (script 51 / 101)
fontes4, bord4 = {}, {}
for c in SETE:
    gs = [set(m51._ng(m51._norm(v["texto"]))) for v in POR_C[c]]
    fontes4[c] = set().union(*gs)
    cnt = collections.Counter(g for s in gs for g in s)
    bord4[c] = {g for g, n in cnt.items() if n >= 2}


def regra(d):
    c = d["criador"]
    if d["tipo"] == "real" and d["part"] == "visto":  # deixa o próprio vídeo de fora
        gs = [set(m51._ng(m51._norm(v["texto"]))) for v in POR_C[c] if v is not d]
        f = set().union(*gs)
        cnt = collections.Counter(g for s in gs for g in s)
        b = {g for g, n in cnt.items() if n >= 2}
    else:
        f, b = fontes4[c], bord4[c]
    cp = m51.conteudo(d["texto"], f, b)
    return {"pct": cp["cob_sem_bordao"], "maior": cp["maior_sem_bordao"],
            "ok": cp["cob_sem_bordao"] <= 5 and cp["maior_sem_bordao"] <= 8}


for d in reais + rots:
    d["regra"] = regra(d)


# ---------------------------------------------------------------- resumos
def r1(x, n=1):
    return round(float(x), n)


def dist(vals):
    a = 100 * np.asarray(vals, float)
    return {"n": len(a), "media": r1(a.mean(), 2), "mediana": r1(np.median(a), 2), "p90": r1(np.percentile(a, 90), 2),
            "p95": r1(np.percentile(a, 95), 2), "max": r1(a.max(), 2), "pct_zero": r1(100 * np.mean(a == 0)),
            "pct_acima_5": r1(100 * np.mean(a > 5)), "pct_acima_10": r1(100 * np.mean(a > 10))}


def propria(d, cfg, med="sem_bordoes"):
    return d["C"][cfg][d["criador"]][med]


def outros(d, cfg, med="sem_bordoes"):
    return float(np.mean([d["C"][cfg][c][med] for c in SETE if c != d["criador"]]))


PARES = sorted({(r["criador"], r["tema"]) for r in rots})
BOOT = rng.integers(0, len(PARES), (5000, len(PARES)))


def por_par(L, f):
    acc = collections.defaultdict(list)
    for d in L:
        acc[(d["criador"], d["tema"])].append(f(d))
    return np.array([np.mean(acc[p]) if acc[p] else np.nan for p in PARES])


def faixa_pares(v):
    bs = np.nanmean(v[BOOT], axis=1)
    return [r1(100 * np.nanmean(v), 2), r1(100 * np.percentile(bs, 2.5), 2), r1(100 * np.percentile(bs, 97.5), 2)]


def faixa_videos(vals):
    a = np.asarray(vals, float)
    bs = a[rng.integers(0, len(a), (5000, len(a)))].mean(1)
    return [r1(100 * a.mean(), 2), r1(100 * np.percentile(bs, 2.5), 2), r1(100 * np.percentile(bs, 97.5), 2)]


G = {g: [r for r in rots if r["grupo"] == g] for g in GRUPOS}
out = {"parametros": {"principal": {"unidade": "palavras", "k": 5, "w": 4, "t_garantia": 8, "limiar_ruido": 5},
                      "hash": "blake2b 64 bits", "normalizacao": "minúsculas, sem acento, pontuação vira espaço (_norm do 51)",
                      "contencao": "|FP(texto) ∩ FP(fonte)| / |FP(texto)|; sem bordões: tira impressões em 2+ lidos do criador da fonte",
                      "sensibilidade": [list(c) for c in CONFIGS]},
       "n": {"lidos": len(LIDOS), "nunca_vistos": len(NV), **{g: len(L) for g, L in G.items()}}}

cfg = PRINCIPAL
# (a) matrizes 7×7 por condição: linha = criador pedido; coluna = criador dos lidos comparados
mat = {}
for g, L in G.items():
    mat[g] = {}
    for med in ("bruta", "sem_bordoes"):
        mat[g][med] = {cr: {cc: r1(100 * np.mean([d["C"][cfg][cc][med] for d in L if d["criador"] == cr]), 2) for cc in SETE}
                       for cr in SETE}
# (b) base real
mat["Reais: nunca vistos × lidos"] = {med: {cr: {cc: r1(100 * np.mean([d["C"][cfg][cc][med] for d in NV if d["criador"] == cr]), 2)
                                              for cc in SETE} for cr in SETE} for med in ("bruta", "sem_bordoes")}
mat["Reais: lidos × lidos (próprio fora)"] = {med: {cr: {cc: r1(100 * np.mean([d["C"][cfg][cc][med] for d in LIDOS if d["criador"] == cr]), 2)
                                                     for cc in SETE} for cr in SETE} for med in ("bruta", "sem_bordoes")}
out["a_b_matrizes_pct"] = mat

conjuntos = {**G, "Reais: nunca vistos": NV, "Reais: lidos (próprio fora)": LIDOS}
res = {}
for nome, L in conjuntos.items():
    e = {}
    for med in ("bruta", "sem_bordoes", "um_video"):
        e[med] = {"proprio": dist([propria(d, cfg, med) for d in L]), "outros_media": dist([outros(d, cfg, med) for d in L]),
                  "outros_max": dist([max(d["C"][cfg][c][med] for c in SETE if c != d["criador"]) for d in L])}
    e["proprio_maior_que_todos_outros_pct"] = r1(100 * np.mean([propria(d, cfg) > max(d["C"][cfg][c]["sem_bordoes"] for c in SETE if c != d["criador"]) for d in L]))
    if nome in G:
        e["faixa_proprio_sem_bordoes"] = faixa_pares(por_par(L, lambda d: propria(d, cfg)))
        e["faixa_proprio_bruta"] = faixa_pares(por_par(L, lambda d: propria(d, cfg, "bruta")))
        e["faixa_excesso_proprio_menos_outros_sem_bordoes"] = faixa_pares(por_par(L, lambda d: propria(d, cfg) - outros(d, cfg)))
    else:
        e["faixa_proprio_sem_bordoes"] = faixa_videos([propria(d, cfg) for d in L])
        e["faixa_proprio_bruta"] = faixa_videos([propria(d, cfg, "bruta") for d in L])
        e["faixa_excesso_proprio_menos_outros_sem_bordoes"] = faixa_videos([propria(d, cfg) - outros(d, cfg) for d in L])
    res[nome] = e
out["a_b_resumo"] = res

# diferenças entre condições (pareadas pelos pares criador × tema)
dif = {}
pp = {g: por_par(L, lambda d: propria(d, cfg)) for g, L in G.items()}
ppb = {g: por_par(L, lambda d: propria(d, cfg, "bruta")) for g, L in G.items()}
for a_, b_ in (("A1", "Genérico"), ("A2", "Genérico"), ("A3", "Genérico"), ("A1 sem lista", "Genérico"),
               ("A1", "A3"), ("A1", "A2"), ("A3", "A2"), ("A1", "A1 sem lista")):
    dif[f"{a_} − {b_}"] = {"sem_bordoes": faixa_pares(pp[a_] - pp[b_]), "bruta": faixa_pares(ppb[a_] - ppb[b_])}
out["diferencas_pp"] = dif

# (c) maior trecho contínuo
tre = {}
for nome, L in conjuntos.items():
    prop = [d["trecho"][d["criador"]][0] for d in L]
    outr = [max(d["trecho"][c][0] for c in SETE if c != d["criador"]) for d in L]
    top = sorted(L, key=lambda d: -d["trecho"][d["criador"]][0])[:6]
    tre[nome] = {"proprio": {"media": r1(np.mean(prop), 2), "mediana": r1(np.median(prop)), "p95": r1(np.percentile(prop, 95)),
                             "max": int(max(prop)), "pct_9_ou_mais": r1(100 * np.mean(np.array(prop) >= 9)),
                             "pct_12_ou_mais": r1(100 * np.mean(np.array(prop) >= 12))},
                 "outros_criadores": {"media": r1(np.mean(outr), 2), "mediana": r1(np.median(outr)), "p95": r1(np.percentile(outr, 95)),
                                      "max": int(max(outr)), "pct_9_ou_mais": r1(100 * np.mean(np.array(outr) >= 9))},
                 "maiores": [{"palavras": d["trecho"][d["criador"]][0], "trecho": d["trecho"][d["criador"]][1],
                              "video_fonte": d["trecho"][d["criador"]][2], "criador": d["criador"],
                              "tema_ou_video": d.get("tema") or d.get("video"), "amostra": d.get("amostra"),
                              "regra_ok": d["regra"]["ok"]} for d in top]}
out["c_maior_trecho"] = tre


# trechos de 9 palavras ou mais: quais são e se contêm um bordão (4 palavras presentes em 2+ lidos do criador)
def tem_bordao(trecho, c):
    return any(g in bord4[c] for g in m51._ng(trecho.split()))


longos = {}
for nome, L in conjuntos.items():
    cnt = collections.Counter()
    for d in L:
        n_, tr, _ = d["trecho"][d["criador"]]
        if n_ >= 9:
            cnt[(d["criador"], tr)] += 1
    longos[nome] = {"roteiros": sum(cnt.values()), "trechos_distintos": len(cnt),
                    "com_bordao": sum(n for (c, tr), n in cnt.items() if tem_bordao(tr, c)),
                    "lista": [{"criador": c, "trecho": tr, "vezes": n, "contem_bordao": tem_bordao(tr, c)}
                              for (c, tr), n in cnt.most_common()]}
out["c_trechos_9_ou_mais"] = longos
out["impressoes_por_texto"] = {nome: {"media": r1(np.mean([len(d["FP"][cfg]) for d in L])),
                                      "palavras_media": r1(np.mean([len(d["toks"]) for d in L]))} for nome, L in conjuntos.items()}
out["reprovados_regra_por_criador"] = {g: dict(collections.Counter(d["criador"] for d in L if not d["regra"]["ok"])) for g, L in G.items()}

# comparação com a regra atual
lim_base = max(propria(d, cfg) for d in NV)
cmpr = {"limite_base_max_nunca_vistos_pct": r1(100 * lim_base, 2)}
for nome, L in conjuntos.items():
    rep = [d for d in L if not d["regra"]["ok"]]
    f5 = [propria(d, cfg) > 0.05 for d in L]
    fb = [propria(d, cfg) > lim_base for d in L]
    ok = [d["regra"]["ok"] for d in L]
    cmpr[nome] = {"n": len(L), "reprovados_regra": len(rep),
                  "bandeira_win_5pct": int(sum(f5)), "bandeira_win_acima_base": int(sum(fb)),
                  "reprovado_e_bandeira5": int(sum((not o) and f for o, f in zip(ok, f5))),
                  "reprovado_e_bandeira_base": int(sum((not o) and f for o, f in zip(ok, fb))),
                  "aprovado_e_bandeira5": int(sum(o and f for o, f in zip(ok, f5))),
                  "reprovados_contencao_sem_bordoes_pct": [r1(100 * propria(d, cfg), 1) for d in rep],
                  "reprovados_maior_trecho": [d["trecho"][d["criador"]][0] for d in rep],
                  "reprovados_motivo": dict(collections.Counter(
                      "cobertura e trecho" if d["regra"]["pct"] > 5 and d["regra"]["maior"] > 8 else
                      "só cobertura > 5%" if d["regra"]["pct"] > 5 else "só trecho > 8 palavras" for d in rep)),
                  "regra_pct_media": r1(np.mean([d["regra"]["pct"] for d in L]), 2)}
    if rep:
        cmpr[nome]["reprovados_win_sem_bordoes_media_pct"] = r1(100 * np.mean([propria(d, cfg) for d in rep]), 2)
        cmpr[nome]["aprovados_win_sem_bordoes_media_pct"] = r1(100 * np.mean([propria(d, cfg) for d in L if d["regra"]["ok"]]), 2)
out["comparacao_regra_atual"] = cmpr

# sensibilidade
sens = {}
for c_ in CONFIGS:
    nomec = f"{c_[0]} k={c_[1]} w={c_[2]} (t={c_[1] + c_[2] - 1})"
    sens[nomec] = {}
    for nome, L in conjuntos.items():
        pv = [propria(d, c_) for d in L]
        sens[nomec][nome] = {"proprio_sem_bordoes_media": r1(100 * np.mean(pv), 2),
                             "proprio_bruta_media": r1(100 * np.mean([propria(d, c_, "bruta") for d in L]), 2),
                             "outros_sem_bordoes_media": r1(100 * np.mean([outros(d, c_) for d in L]), 2),
                             "p95": r1(100 * np.percentile(pv, 95), 2), "max": r1(100 * max(pv), 2),
                             "pct_acima_5": r1(100 * np.mean(np.array(pv) > 0.05))}
out["sensibilidade"] = sens

# itens por roteiro (para auditoria)
out["itens"] = [{"grupo": d["grupo"], "amostra": d["amostra"], "criador": d["criador"], "tema": d["tema"],
                 "win_proprio_bruta": r1(100 * propria(d, cfg, "bruta"), 2), "win_proprio_sem_bordoes": r1(100 * propria(d, cfg), 2),
                 "win_outros_sem_bordoes_media": r1(100 * outros(d, cfg), 2),
                 "maior_trecho_proprio": d["trecho"][d["criador"]][0],
                 "trecho_proprio": d["trecho"][d["criador"]][1] if d["trecho"][d["criador"]][0] >= 9 else "",
                 "regra_pct": r1(d["regra"]["pct"], 2), "regra_maior": d["regra"]["maior"], "regra_ok": d["regra"]["ok"]}
                for d in rots]
(DD / "138_plagio_winnowing_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k not in ("itens", "a_b_matrizes_pct")}, ensure_ascii=False, indent=1))
