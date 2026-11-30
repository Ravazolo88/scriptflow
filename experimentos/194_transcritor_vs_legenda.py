"""194 — Transcritor (Whisper) contra legendas do YouTube nos 218 vídeos da base. Só cálculo local (as legendas já
estão em dados/legendas_yt/, baixadas pelo 194_baixar_legendas.py). Sem API, sem modelo, sem .env.

Mede a divergência entre dois transcritores, não o erro do Whisper: a legenda automática também é reconhecimento de
fala e erra. A legenda manual (feita pelo canal) aproxima um gabarito, mas é editada (limpa gagueira, hesitação).
  1. Divergência por vídeo: core/diff.comparar (a mesma medida do piloto) e WER por Levenshtein (referência = legenda).
  2. Agregação por criador, grupo (lidos/reservados/novos) e tipo de legenda (manual × automática).
  3. Sanidade: reprodução dos 39 blocos antigos do Ciência Todo Dia (concordância mediana 96,3%).
  4. Onde divergem: palavras de função, marcas de fala da régua (66), nomes próprios, números, conteúdo.
  5. Divergência × acerto da régua no vídeo; piores vídeos por criador.
Saída: dados/194_transcritor_vs_legenda_pt.json
"""
from __future__ import annotations
import collections, html, json, pathlib, re, statistics, sys, unicodedata
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))
from core.diff import comparar  # noqa: E402

LEG = AQUI / "dados" / "legendas_yt"
OUT = {}
CURTO = {"CienciaTodoDia": "CTD", "Nerdologia": "Nerd", "AtilaIamarino": "Atila", "DrauzioVarella": "Drauzio",
         "PauloJubilut": "Paulo", "ManualDoMundo": "Manual", "VoceSabia": "VSabia"}

# ---------------------------------------------------------------- listas do extrator (66 marcas) e funcionais
_src = (AQUI / "extrator_deterministico.py").read_text(encoding="utf-8")
ORAIS_1 = re.search(r'ORAIS_1 = """(.*?)"""', _src, re.S).group(1).split()
ORAIS_2 = re.search(r"ORAIS_2 = \[(.*?)\]", _src, re.S).group(1)
ORAIS_2 = re.findall(r'"([^"]+)"', ORAIS_2)
MFW = set(re.search(r'MFW = """(.*?)"""', _src, re.S).group(1).split())
assert len(ORAIS_1) + len(ORAIS_2) == 66, (len(ORAIS_1), len(ORAIS_2))
MARCA1, MARCA2 = set(ORAIS_1), set(ORAIS_2)
NUM_PAL = set("""um uma dois duas tres quatro cinco seis sete oito nove dez onze doze treze quatorze catorze quinze
dezesseis dezessete dezoito dezenove vinte trinta quarenta cinquenta sessenta setenta oitenta noventa cem cento
duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos mil milhao milhoes bilhao
bilhoes trilhao trilhoes meio meia primeiro segundo terceiro""".split())
NUM_PAL -= {"um", "uma", "segundo", "meio", "meia"}   # ambíguos demais (artigo, unidade de tempo): só contam com dígito

# ---------------------------------------------------------------- texto
_TOK = re.compile(r"[A-Za-zÀ-ÿ0-9']+")


def sem_acento(p):
    return "".join(c for c in unicodedata.normalize("NFD", p) if unicodedata.category(c) != "Mn")


def tokens(texto):
    """[(chave normalizada, original, nome_proprio_provavel)]. Nome próprio = maiúscula fora de início de frase."""
    out = []
    for m in _TOK.finditer(texto or ""):
        o = m.group(0)
        antes = (texto[:m.start()]).rstrip()
        inicio = (not antes) or antes[-1] in ".!?…:\n" or antes.endswith(("...",))
        cap = o[0].isupper() and not inicio and not o.isdigit()
        out.append((sem_acento(o.lower()), o, cap))
    return out


def vtt_para_texto(caminho: pathlib.Path, auto: bool) -> str:
    linhas = []
    for l in caminho.read_text(encoding="utf-8", errors="replace").splitlines():
        if "-->" in l or l.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        l = html.unescape(re.sub(r"<[^>]+>", "", l)).replace("\xa0", " ").strip()
        l = re.sub(r"\[[^\]]*\]|\([^)]*\)|[♪♫]+", " ", l)       # [Música], (Aplausos), ♪
        l = re.sub(r"^>>+|^-\s", "", l.strip()).strip()
        if l:
            linhas.append(l)
    if auto:      # a legenda automática repete a linha anterior em cada cue deslizante
        ded = []
        for l in linhas:
            if not ded or ded[-1] != l:
                ded.append(l)
        linhas = ded
    return " ".join(linhas)


# ---------------------------------------------------------------- WER (Levenshtein) com alinhamento
def alinhar(ref, hip):
    """Levenshtein sobre listas de chaves. Devolve lista de (op, i, j): 'M' casa, 'S', 'D' (só na ref), 'I' (só na hip)."""
    n, m = len(ref), len(hip)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        di, dp, ri = d[i], d[i - 1], ref[i - 1]
        di[0] = i
        for j in range(1, m + 1):
            a = dp[j - 1] + (ri != hip[j - 1]); b = dp[j] + 1; c = di[j - 1] + 1
            di[j] = a if a <= b and a <= c else (b if b <= c else c)
    ops, i, j = [], n, m
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (ref[i - 1] != hip[j - 1]):
            ops.append(("M" if ref[i - 1] == hip[j - 1] else "S", i - 1, j - 1)); i -= 1; j -= 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            ops.append(("D", i - 1, None)); i -= 1
        else:
            ops.append(("I", None, j - 1)); j -= 1
    return ops[::-1], int(d[n][m])


# variantes de registro que o Whisper e o reconhecimento do YouTube escrevem de modo diferente sem que isso seja erro
REGISTRO = {"pra": "para", "ta": "esta", "to": "estou", "tava": "estava", "tamo": "estamos", "ne": "nao e"}


def _reg(ks):
    out = []
    for k in ks:
        out += REGISTRO.get(k, k).split()
    return out


def medir(whisper: str, legenda: str):
    """Referência = legenda, hipótese = Whisper. Devolve métricas e a lista de trechos divergentes classificados."""
    tw, tl = tokens(whisper), tokens(legenda)
    kw, kl = [t[0] for t in tw], [t[0] for t in tl]
    ops, dist = alinhar(kl, kw)
    S = sum(o == "S" for o, *_ in ops); D = sum(o == "D" for o, *_ in ops); I = sum(o == "I" for o, *_ in ops)
    c = comparar(whisper, legenda)
    _, dist_reg = alinhar(_reg(kl), _reg(kw))
    res = {"wer_sem_variantes_de_registro": round(dist_reg / max(len(_reg(kl)), 1), 4), "pal_whisper": len(kw), "pal_legenda": len(kl), "S": S, "D": D, "I": I,
           "wer": round(dist / max(len(kl), 1), 4), "divergencia_comparar": c["divergencia"],
           "edicoes": dist}
    # trechos: grupos contíguos de operações não-M
    trechos, atual = [], []
    for o in ops + [("M", None, None)]:
        if o[0] == "M":
            if atual:
                trechos.append(atual); atual = []
        else:
            atual.append(o)
    cls = collections.Counter(); amostras = collections.defaultdict(list)
    for tr in trechos:
        ref = [tl[i] for _, i, _ in tr if i is not None]      # só na legenda (D e lado ref do S)
        hip = [tw[j] for _, _, j in tr if j is not None]
        nr = [t[0] for t in ref]; nh = [t[0] for t in hip]
        n_edit = max(len(nr), len(nh))
        todas = nr + nh
        bi = {" ".join(p) for seq in (nr, nh) for p in zip(seq, seq[1:])}
        sem_acento_perdido = (len(ref) == len(hip) and all(
            re.search(r"[À-ÿ]", r_[1]) and re.sub(r"[À-ÿ]", "", r_[1].lower()) == h_[1].lower() for r_, h_ in zip(ref, hip)))
        if sem_acento_perdido:
            cat = "letra acentuada ausente no texto do Whisper (voc, s, est)"
        elif "".join(nr) == "".join(nh):
            cat = "grafia (junção/separação)"
        elif any(re.search(r"\d", t) for t in todas) or any(t in NUM_PAL for t in todas):
            cat = "número"
        elif any(t in MARCA1 for t in todas) or (bi & MARCA2):
            cat = "marca de fala da régua"
        elif any(t[2] for t in ref + hip):
            cat = "nome próprio"
        elif all(t in MFW for t in todas):
            cat = "palavra de função"
        else:
            cat = "palavra de conteúdo"
        cls[cat] += n_edit
        if len(amostras[cat]) < 400:
            amostras[cat].append((" ".join(t[1] for t in hip), " ".join(t[1] for t in ref)))
    res["classes"] = dict(cls)
    return res, amostras


# ---------------------------------------------------------------- estatística descritiva
def resumo(xs):
    xs = sorted(xs)
    if not xs:
        return None
    return {"n": len(xs), "media": round(float(np.mean(xs)), 4), "mediana": round(float(np.median(xs)), 4),
            "p90": round(float(np.percentile(xs, 90)), 4), "max": round(max(xs), 4)}


def agrega(regs, chave="wer"):
    r = resumo([x[chave] for x in regs])
    if r:
        e = sum(x["edicoes"] for x in regs); p = sum(x["pal_legenda"] for x in regs)
        r["ponderada_por_palavras"] = round(e / p, 4)
        r["palavras_legenda"] = p
    return r


def mann_whitney(a, b):
    """U e p (aproximação normal, com correção de empates) para duas amostras."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    todos = np.concatenate([a, b]); ordem = todos.argsort(kind="mergesort")
    ranks = np.empty(len(todos)); i = 0
    st = todos[ordem]
    while i < len(st):
        j = i
        while j + 1 < len(st) and st[j + 1] == st[i]:
            j += 1
        ranks[ordem[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    n1, n2 = len(a), len(b)
    U = ranks[:n1].sum() - n1 * (n1 + 1) / 2
    mu = n1 * n2 / 2
    _, cont = np.unique(todos, return_counts=True)
    sd = np.sqrt(n1 * n2 / 12 * ((n1 + n2 + 1) - (cont ** 3 - cont).sum() / ((n1 + n2) * (n1 + n2 - 1))))
    z = (U - mu) / sd if sd else 0.0
    from math import erf, sqrt
    p = 2 * (1 - 0.5 * (1 + erf(abs(z) / sqrt(2))))
    return {"U": float(U), "auc_menor_diverg_nos_acertos": round(float(1 - U / (n1 * n2)), 3), "p_aprox": round(p, 4)}


def spearman(a, b):
    ra = np.argsort(np.argsort(a)).astype(float); rb = np.argsort(np.argsort(b)).astype(float)
    return round(float(np.corrcoef(ra, rb)[0, 1]), 3)


# ================================================================ 1. inventário e carga
def carregar_corpus():
    vids = []
    for arq, grupo in (("transcriptions.json", "lido"), ("holdout.json", "reservado"), ("reserva2.json", "reservado"),
                       ("reserva3.json", "reservado"), ("n1.json", "novo")):
        d = json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8"))
        for c, vs in d.items():
            for v in vs:
                vids.append({"id": v["video"].rsplit(".", 1)[0], "criador": c, "grupo": grupo,
                             "whisper": v["transcription"].strip()})
    return vids


vids = carregar_corpus()
assert len(vids) == 218, len(vids)
inv = {}
for l in (LEG / "_inventario.jsonl").read_text(encoding="utf-8").splitlines():
    if l.strip():
        r = json.loads(l); inv[r["id"]] = r
print("inventário:", len(inv), "de", len(vids))

# inventário
sem_info = [v["id"] for v in vids if v["id"] not in inv or "erro" in inv[v["id"]]]
OUT["inventario"] = {"videos": len(vids), "sem_resposta_do_yt": sem_info}
tab = collections.Counter()
for v in vids:
    r = inv.get(v["id"], {})
    manual = any(k in ("pt", "pt-BR") for k in r.get("manual_pt", []))
    auto = "pt-orig" in r.get("auto_pt", [])
    tab[(v["grupo"], "manual" if manual else "", "auto" if auto else "")] += 1
OUT["inventario"]["por_grupo_e_tipo"] = {f"{g}|{'manual' if m else 'sem manual'}|{'auto' if a else 'sem auto'}": n
                                         for (g, m, a), n in sorted(tab.items())}

# ================================================================ 2-4. medir
por_video, amostras_cls = [], {"auto": collections.defaultdict(list), "manual": collections.defaultdict(list)}
for v in vids:
    r = inv.get(v["id"], {})
    reg = {"id": v["id"], "criador": CURTO[v["criador"]], "grupo": v["grupo"]}
    mp = LEG / f"{v['id']}.pt.vtt"
    ap = LEG / f"{v['id']}.pt-orig.vtt"
    tem_manual = any(k in ("pt", "pt-BR") for k in r.get("manual_pt", []))
    if not tem_manual and (LEG / f"{v['id']}.pt-BR.vtt").exists():
        mp = LEG / f"{v['id']}.pt-BR.vtt"
    leg = {}
    if tem_manual and mp.exists():
        leg["manual"] = vtt_para_texto(mp, auto=False)
    if ap.exists():
        leg["auto"] = vtt_para_texto(ap, auto=True)
    if not leg:
        reg["sem_legenda"] = True
        por_video.append(reg); continue
    reg["tipo_usado"] = "manual" if "manual" in leg else "automática"
    for tipo, txt in leg.items():
        m, am = medir(v["whisper"], txt)
        reg[tipo] = m
        for k, lst in am.items():
            amostras_cls[tipo][k] += lst[:40]
    # legenda manual × automática (quando as duas existem): quanto a automática do YT diverge de um texto humano
    if "manual" in leg and "auto" in leg:
        m, _ = medir(leg["auto"], leg["manual"])   # hip = auto, ref = manual
        reg["auto_x_manual"] = m
    reg["principal"] = reg.get("manual") or reg.get("auto")
    por_video.append(reg)

com = [r for r in por_video if "principal" in r]
print("com legenda:", len(com), "sem:", len(por_video) - len(com))
OUT["por_video"] = por_video

# agregados
def sel(f, chave="principal"):
    return [r[chave] | {"id": r["id"], "criador": r["criador"], "grupo": r["grupo"]} for r in com if f(r) and chave in r]

agg = {}
agg["geral_principal"] = {"wer": agrega(sel(lambda r: True)), "divergencia_comparar": agrega(sel(lambda r: True), "divergencia_comparar")}
agg["por_tipo_usado"] = {t: {"wer": agrega(sel(lambda r, t=t: r["tipo_usado"] == t)),
                             "divergencia_comparar": agrega(sel(lambda r, t=t: r["tipo_usado"] == t), "divergencia_comparar")}
                         for t in ("manual", "automática")}
agg["por_grupo"] = {g: {"wer": agrega(sel(lambda r, g=g: r["grupo"] == g)),
                        "divergencia_comparar": agrega(sel(lambda r, g=g: r["grupo"] == g), "divergencia_comparar")}
                    for g in ("lido", "reservado", "novo")}
agg["por_criador"] = {c: {"wer": agrega(sel(lambda r, c=c: r["criador"] == c)),
                          "divergencia_comparar": agrega(sel(lambda r, c=c: r["criador"] == c), "divergencia_comparar"),
                          "tipos": dict(collections.Counter(r["tipo_usado"] for r in com if r["criador"] == c))}
                      for c in CURTO.values()}
# mesma medida, separando por tipo de legenda dentro de cada criador (manual × automática, sempre contra o Whisper)
agg["whisper_x_manual"] = {"wer": agrega(sel(lambda r: True, "manual")), "divergencia_comparar": agrega(sel(lambda r: True, "manual"), "divergencia_comparar")}
agg["whisper_x_automatica"] = {"wer": agrega(sel(lambda r: True, "auto")), "divergencia_comparar": agrega(sel(lambda r: True, "auto"), "divergencia_comparar")}
# nos vídeos que têm as duas: três pares
ambas = [r for r in com if "manual" in r and "auto" in r]
agg["videos_com_as_duas"] = {"n": len(ambas),
                             "whisper_x_manual": agrega([r["manual"] for r in ambas]),
                             "whisper_x_auto": agrega([r["auto"] for r in ambas]),
                             "auto_x_manual": agrega([r["auto_x_manual"] for r in ambas])}
OUT["agregados"] = agg

# classes de divergência
def classes(chave):
    tot = collections.Counter(); base = 0
    for r in com:
        if chave in r:
            tot.update(r[chave]["classes"]); base += r[chave]["edicoes"]
    return {"edicoes": base, **{k: {"n": n, "pct": round(100 * n / base, 1)} for k, n in tot.most_common()}}


OUT["classes"] = {"principal": classes("principal"), "manual": classes("manual"), "auto": classes("auto")}
# taxa por categoria sobre as palavras do Whisper (quanto da fala de cada categoria diverge) — só marcas, que é o que interessa à régua
tot_marcas_w = tot_marcas_div = 0
for v in vids:
    tw = tokens(v["whisper"]); ks = [t[0] for t in tw]
    tot_marcas_w += sum(k in MARCA1 for k in ks)
OUT["classes"]["marcas_no_whisper_total"] = tot_marcas_w
OUT["classes"]["exemplos"] = {tipo: {k: sorted(collections.Counter(a).items(), key=lambda x: -x[1])[:0] or
                                     [f"{h} | {r}" for h, r in a[:12]] for k, a in d.items()}
                              for tipo, d in amostras_cls.items()}
# pares 1x1 mais frequentes, por tipo
OUT["pares_1x1"] = {}
for tipo in ("manual", "auto"):
    c = collections.Counter()
    for v in vids:
        r = inv.get(v["id"], {})
        arq = LEG / (f"{v['id']}.pt.vtt" if tipo == "manual" else f"{v['id']}.pt-orig.vtt")
        if tipo == "manual" and not any(k in ("pt", "pt-BR") for k in r.get("manual_pt", [])):
            continue
        if not arq.exists():
            continue
        tl = tokens(vtt_para_texto(arq, auto=(tipo == "auto"))); tw = tokens(v["whisper"])
        ops, _ = alinhar([t[0] for t in tl], [t[0] for t in tw])
        for o, i, j in ops:
            if o == "S":
                c[f"{tw[j][0]} (Whisper) <- {tl[i][0]} (legenda)"] += 1
    OUT["pares_1x1"][tipo] = c.most_common(40)

# ================================================================ 3. sanidade: 39 blocos antigos do CTD
ant = pathlib.Path("anotacao_antiga.json")  # arquivo local do estudo antigo, não incluído
san = {}
if ant.exists():
    d = json.loads(ant.read_text(encoding="utf-8"))
    conc, ids10, vid_old = [], [], {}
    for v in d["videos"]:
        w, l = [], []
        for b in v["blocos"]:
            if b.get("legenda"):
                c = comparar(b["texto"], b["legenda"]["texto"])
                conc.append(c["concordancia"]); w.append(b["texto"]); l.append(b["legenda"]["texto"])
        ids10.append(v["id"])
        if w:
            vid_old[v["id"]] = comparar(" ".join(w), " ".join(l))["divergencia"]
    san["blocos_recalculados"] = {"n_blocos": len(conc), "concordancia_mediana": round(float(np.median(conc)), 4),
                                  "concordancia_media": round(float(np.mean(conc)), 4), "minima": round(min(conc), 4)}
    novo_vid = {}
    for i in ids10:
        r = next((x for x in com if x["id"] == i), None)
        if r:
            novo_vid[i] = {"antiga_legenda_do_json": round(vid_old.get(i, float("nan")), 4),
                           "auto_baixada_agora": r.get("auto", {}).get("divergencia_comparar"),
                           "manual_baixada_agora": r.get("manual", {}).get("divergencia_comparar")}
    san["por_video_10_ctd"] = novo_vid
    a = [x["auto_baixada_agora"] for x in novo_vid.values() if x["auto_baixada_agora"] is not None]
    m_ = [x["manual_baixada_agora"] for x in novo_vid.values() if x["manual_baixada_agora"] is not None]
    san["divergencia_mediana_video_inteiro_auto_nova"] = round(float(np.median(a)), 4) if a else None
    san["divergencia_mediana_video_inteiro_manual_nova"] = round(float(np.median(m_)), 4) if m_ else None
    san["divergencia_mediana_video_inteiro_antiga"] = round(float(np.median(list(vid_old.values()))), 4)
OUT["sanidade"] = san

# ================================================================ 5b/c. régua × divergência; piores
piores = {}
for c in CURTO.values():
    xs = sorted([r for r in com if r["criador"] == c], key=lambda r: -r["principal"]["wer"])[:3]
    piores[c] = [{"id": r["id"], "grupo": r["grupo"], "tipo": r["tipo_usado"], "wer": r["principal"]["wer"],
                  "pal": r["principal"]["pal_whisper"], "classes": r["principal"]["classes"]} for r in xs]
OUT["piores_por_criador"] = piores
json.dump(OUT, open(AQUI / "dados" / "194_transcritor_vs_legenda_pt.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("json parcial salvo")

try:
    import importlib.util
    s = importlib.util.spec_from_file_location("b182", AQUI / "182_base_anomalias.py")
    b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
    FAM, _ = b.m93.familias(b.ex)
    SETE = b.SETE
    at_vis = b.atrib(b.soma(b.famD(b.VIS)))
    D_nv = b.loo_nv()
    at_nv = b.atrib(b.soma(D_nv))
    at_n1 = b.atrib(b.soma(b.famD(b.N1)))
    acerto = {}
    for docs, at in ((b.VIS, at_vis), (b.NV, at_nv), (b.N1, at_n1)):
        for d, a in zip(docs, at):
            acerto[d["video"].rsplit(".", 1)[0]] = int(a == d["criador"])
    rx = {"acerto_total": {g: [sum(acerto[r["id"]] for r in com if r["grupo"] == g), sum(1 for r in com if r["grupo"] == g)]
                           for g in ("lido", "reservado", "novo")}}
    conj = [r for r in com if r["id"] in acerto]
    rx["n"] = len(conj)

    def bloco(chave_reg, nome):
        ac = [r[chave_reg]["wer"] for r in conj if acerto[r["id"]] and chave_reg in r]
        er = [r[chave_reg]["wer"] for r in conj if not acerto[r["id"]] and chave_reg in r]
        marc = lambda ks: None
        return {"n_acertos": len(ac), "n_erros": len(er), "wer_mediana_acertos": round(float(np.median(ac)), 4),
                "wer_mediana_erros": round(float(np.median(er)), 4), "wer_media_acertos": round(float(np.mean(ac)), 4),
                "wer_media_erros": round(float(np.mean(er)), 4), "mann_whitney": mann_whitney(ac, er)}

    rx["geral"] = bloco("principal", "geral")
    rx["por_grupo"] = {}
    for g in ("lido", "reservado", "novo"):
        ac = [r["principal"]["wer"] for r in conj if r["grupo"] == g and acerto[r["id"]]]
        er = [r["principal"]["wer"] for r in conj if r["grupo"] == g and not acerto[r["id"]]]
        rx["por_grupo"][g] = {"n_acertos": len(ac), "n_erros": len(er),
                              "mediana_acertos": round(float(np.median(ac)), 4) if ac else None,
                              "mediana_erros": round(float(np.median(er)), 4) if er else None,
                              "mann_whitney": mann_whitney(ac, er) if ac and er else None}
    # só vídeos com legenda automática (medida homogênea): Whisper x auto
    conj_a = [r for r in conj if "auto" in r]
    ac = [r["auto"]["wer"] for r in conj_a if acerto[r["id"]]]; er = [r["auto"]["wer"] for r in conj_a if not acerto[r["id"]]]
    rx["whisper_x_auto"] = {"n_acertos": len(ac), "n_erros": len(er), "mediana_acertos": round(float(np.median(ac)), 4),
                            "mediana_erros": round(float(np.median(er)), 4), "mann_whitney": mann_whitney(ac, er)}
    # divergência nas marcas de fala (o que a régua usa) × acerto
    mm = []
    for r in conj_a:
        n = r["auto"]["edicoes"]; mc = r["auto"]["classes"].get("marca de fala da régua", 0)
        mm.append((mc / max(r["auto"]["pal_whisper"], 1), acerto[r["id"]]))
    ac = [x for x, a in mm if a]; er = [x for x, a in mm if not a]
    rx["marcas_de_fala_divergentes_por_palavra_whisper_x_auto"] = {"mediana_acertos": round(float(np.median(ac)), 4),
                                                                   "mediana_erros": round(float(np.median(er)), 4),
                                                                   "mann_whitney": mann_whitney(ac, er)}
    rx["spearman_wer_x_acerto"] = spearman([r["principal"]["wer"] for r in conj], [acerto[r["id"]] for r in conj])
    # por criador: acerto e WER médio
    rx["por_criador"] = {c: {"acerto": f"{sum(acerto[r['id']] for r in conj if r['criador']==c)}/{sum(1 for r in conj if r['criador']==c)}",
                             "wer_mediana": round(float(np.median([r['principal']['wer'] for r in conj if r['criador'] == c])), 4)}
                         for c in CURTO.values()}
    OUT["regua_x_divergencia"] = rx
    for p_ in piores.values():
        for x in p_:
            x["regua_acertou"] = acerto.get(x["id"])
    OUT["piores_por_criador"] = piores
except Exception as e:           # a régua depende de muitos módulos; o resto já está salvo
    import traceback; traceback.print_exc()
    OUT["regua_x_divergencia"] = {"erro": repr(e)}

json.dump(OUT, open(AQUI / "dados" / "194_transcritor_vs_legenda_pt.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: OUT[k] for k in ("inventario", "agregados", "classes", "sanidade", "regua_x_divergencia") if k in OUT},
                 ensure_ascii=False, indent=1)[:12000])
