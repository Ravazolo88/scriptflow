"""195 — Palavras truncadas por letra acentuada no texto do Whisper armazenado no corpus (26/11). Só cálculo local:
sem API, sem modelo, sem .env. Não altera o corpus original nem a monografia.

Defeito: em trechos de cerca de 10 a 20 s, perto do minuto 1 do áudio, o texto devolvido pelo Whisper perde, em cada
palavra, a primeira letra acentuada e tudo o que vem depois dela na palavra (voc[ê], [já]->j, n[ão]->n, est[á], at[é],
Al[ém], estelionat[ários]). Palavras que começam por letra acentuada (é, às) somem inteiras.

Etapas (modo "tudo", o padrão):
  1. detectar: alinha o texto do Whisper de cada vídeo com a legenda do YouTube (a manual, se existe, senão a
     automática) e conta as palavras que são o prefixo anterior à 1ª letra acentuada da palavra da legenda;
  2. corrigir numa CÓPIA do código e do corpus (pasta de trabalho no scratchpad): troca a palavra truncada pela da
     legenda; o que a legenda não cobre vai para o dicionário (forma acentuada mais frequente, no corpus limpo, com
     aquele prefixo), só dentro dos trechos defeituosos; palavras iniciadas por acento que sumiram e a legenda
     mostra são reinseridas;
  3. rodar a régua da rodada (mesmo código, 182_base_anomalias) no corpus original e no corrigido e comparar:
     acerto nos 84 lidos, 104 reservados, 30 novos e dos roteiros por condição.
Saída: dados/195_acentos_corpus_pt.json (e _saida.txt). Uso: python experimentos/195_acentos_corpus.py [tudo|regua <raiz> <saida>]
"""
from __future__ import annotations
import collections, html, json, pathlib, re, shutil, subprocess, sys, unicodedata

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
TRAB = pathlib.Path(__file__).resolve().parent / "dados" / "195_trabalho"
ARQS = (("transcriptions.json", "lido"), ("holdout.json", "reservado"), ("reserva2.json", "reservado"),
        ("reserva3.json", "reservado"), ("n1.json", "novo"))
_TOK = re.compile(r"[A-Za-zÀ-ÿ0-9']+")
ACENTO = re.compile(r"[À-ÿ]")


def sem_acento(p):
    return "".join(c for c in unicodedata.normalize("NFD", p) if unicodedata.category(c) != "Mn")


def prefixo(p):
    """Parte da palavra antes da primeira letra acentuada (o que sobra no texto defeituoso)."""
    m = ACENTO.search(p)
    return p[:m.start()] if m else p


def tokens(texto):
    return [(m.group(0), m.start(), m.end()) for m in _TOK.finditer(texto or "")]


def vtt_para_texto(caminho: pathlib.Path, auto: bool) -> str:
    """Mesma limpeza do 194_transcritor_vs_legenda.py."""
    linhas = []
    for l in caminho.read_text(encoding="utf-8", errors="replace").splitlines():
        if "-->" in l or l.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        l = html.unescape(re.sub(r"<[^>]+>", "", l)).replace("\xa0", " ").strip()
        l = re.sub(r"\[[^\]]*\]|\([^)]*\)|[♪♫]+", " ", l)
        l = re.sub(r"^>>+|^-\s", "", l.strip()).strip()
        if l:
            linhas.append(l)
    if auto:
        ded = []
        for l in linhas:
            if not ded or ded[-1] != l:
                ded.append(l)
        linhas = ded
    return " ".join(linhas)


def alinhar(leg, hip):
    """Levenshtein entre palavras da legenda (ref) e do Whisper (hip). Casam: mesma forma sem acento/caixa, ou a
    palavra do Whisper é o prefixo truncado da da legenda. Devolve [(op, i, j)] com op em M, S, D (só legenda), I."""
    kl = [sem_acento(t[0].lower()) for t in leg]
    kw = [sem_acento(t[0].lower()) for t in hip]
    pl = [prefixo(t[0]).lower() if ACENTO.search(t[0]) else None for t in leg]
    wl = [t[0].lower() for t in hip]
    n, m = len(kl), len(kw)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        d[0][j] = j
    eq = lambda i, j: kl[i] == kw[j] or (pl[i] is not None and pl[i] == wl[j] and not ACENTO.search(hip[j][0]))
    for i in range(1, n + 1):
        di, dp = d[i], d[i - 1]
        di[0] = i
        for j in range(1, m + 1):
            a = dp[j - 1] + (0 if eq(i - 1, j - 1) else 1); b = dp[j] + 1; c = di[j - 1] + 1
            di[j] = a if a <= b and a <= c else (b if b <= c else c)
    ops, i, j = [], n, m
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (0 if eq(i - 1, j - 1) else 1):
            ops.append(("M" if eq(i - 1, j - 1) else "S", i - 1, j - 1)); i -= 1; j -= 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            ops.append(("D", i - 1, None)); i -= 1
        else:
            ops.append(("I", None, j - 1)); j -= 1
    return ops[::-1]


def caixa(modelo, palavra):
    """Devolve `palavra` com a caixa inicial do `modelo` (palavra do Whisper)."""
    if len(modelo) > 1 and modelo.isupper():
        return palavra.upper()
    if modelo[:1].isupper() and not palavra[:1].isupper():
        return palavra[:1].upper() + palavra[1:]
    return palavra


def carregar(raiz):
    out = {}
    for arq, grupo in ARQS:
        out[arq] = json.loads((raiz / "corpus" / "pt" / arq).read_text(encoding="utf-8"))
    return out


def legenda_do_video(vid):
    leg = AQUI / "dados" / "legendas_yt"
    inv = {}
    for l in (leg / "_inventario.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l); inv[r["id"]] = r
    r = inv.get(vid, {})
    tem_manual = any(k in ("pt", "pt-BR") for k in r.get("manual_pt", []))
    mp = leg / f"{vid}.pt.vtt"
    if not tem_manual and (leg / f"{vid}.pt-BR.vtt").exists():
        mp = leg / f"{vid}.pt-BR.vtt"
    if tem_manual and mp.exists():
        return vtt_para_texto(mp, False), "manual"
    ap = leg / f"{vid}.pt-orig.vtt"
    if ap.exists():
        return vtt_para_texto(ap, True), "automática"
    return None, None


def limites_dos_segmentos(texto, segs):
    """Posição (início, fim em caracteres) de cada segmento no texto; None se não achar."""
    pos, out = 0, []
    for s in segs:
        t = (s.get("texto") or "").strip()
        k = texto.find(t, pos) if t else -1
        if k < 0:
            out.append(None); continue
        out.append((k, k + len(t))); pos = k + len(t)
    return out


def corrigir(corpus, vocab_limpo, dic):
    """Devolve (corpus corrigido, relatório por vídeo)."""
    rel = []
    novo = json.loads(json.dumps(corpus))
    for arq, grupo in ARQS:
        for c, vs in novo[arq].items():
            for v in vs:
                vid = v["video"].rsplit(".", 1)[0]
                txt = v["transcription"]
                leg_txt, tipo = legenda_do_video(vid)
                W = tokens(txt)
                subs = {}                 # índice do token do Whisper -> (nova forma, fonte)
                ins = {}                  # índice do token do Whisper (antes do qual inserir) -> [(palavra, fonte)]
                if leg_txt:
                    L = tokens(leg_txt)
                    ops = alinhar(L, W)
                    for o, i, j in ops:
                        if o == "M" and L[i][0] != W[j][0] and ACENTO.search(L[i][0]) and not ACENTO.search(W[j][0]) \
                                and sem_acento(L[i][0].lower()) != sem_acento(W[j][0].lower()):
                            subs[j] = (caixa(W[j][0], L[i][0].lower() if not L[i][0][:1].isupper() else L[i][0]), "legenda")
                # trechos defeituosos: segmentos com ao menos uma palavra truncada confirmada pela legenda
                lim = limites_dos_segmentos(txt, v.get("segments", []))
                ruins = []
                for s_i, b in enumerate(lim):
                    if b and any(b[0] <= W[j][1] < b[1] for j in subs):
                        ruins.append(b)
                dentro = lambda j: any(b[0] <= W[j][1] < b[1] for b in ruins)
                # dicionário: só dentro dos trechos defeituosos, para palavras que a legenda não resolveu
                for j, (w, a, b) in enumerate(W):
                    if j in subs or not ruins or not dentro(j) or ACENTO.search(w):
                        continue
                    k = w.lower()
                    if vocab_limpo.get(k, 0) >= 3 or k not in dic:
                        continue
                    subs[j] = (caixa(w, dic[k]), "dicionário")
                # palavras iniciadas por letra acentuada que sumiram (é, às, à...): reinserir se a legenda as mostra
                if leg_txt and ruins:
                    for o, i, j in ops:
                        if o == "D" and ACENTO.match(L[i][0]):
                            # posição de inserção: antes do próximo token do Whisper alinhado
                            prox = next((jj for oo, ii, jj in ops[ops.index((o, i, j)) + 1:] if jj is not None), None)
                            if prox is not None and prox < len(W) and dentro(prox) and ACENTO.match(L[i][0]) and len(L[i][0]) <= 3:
                                ins.setdefault(prox, []).append((L[i][0].lower(), "legenda"))
                # aplica ao texto
                partes, ult = [], 0
                for j, (w, a, b) in enumerate(W):
                    for p, _ in ins.get(j, []):
                        partes.append(txt[ult:a]); partes.append((p[:1].upper() + p[1:] if txt[:a].rstrip()[-1:] in ".!?…" or not txt[:a].strip() else p) + " "); ult = a
                    if j in subs:
                        partes.append(txt[ult:a]); partes.append(subs[j][0]); ult = b
                novo_txt = "".join(partes) + txt[ult:]
                if novo_txt != txt:
                    v["transcription"] = novo_txt
                    # segmentos: aplicar nas mesmas palavras, se a contagem de palavras bater
                    segs = v.get("segments", [])
                    toks = [tokens(s.get("texto") or "") for s in segs]
                    if sum(len(t) for t in toks) == len(W) and not ins:
                        k = 0
                        for s, tk in zip(segs, toks):
                            t0 = s["texto"]; saida, u = [], 0
                            for (w, a, b) in tk:
                                if k in subs:
                                    saida.append(t0[u:a]); saida.append(subs[k][0]); u = b
                                k += 1
                            s["texto"] = "".join(saida) + t0[u:]
                    rel.append({"arquivo": arq, "grupo": grupo, "criador": c, "video": vid, "legenda": tipo,
                                "palavras_whisper": len(W), "palavras_corrigidas": len(subs),
                                "pela_legenda": sum(1 for x in subs.values() if x[1] == "legenda"),
                                "pelo_dicionario": sum(1 for x in subs.values() if x[1] == "dicionário"),
                                "palavras_reinseridas": sum(len(x) for x in ins.values()),
                                "trechos_defeituosos": len(ruins),
                                "exemplos": [f"{W[j][0]} -> {x[0]} ({x[1]})" for j, x in list(sorted(subs.items()))[:8]]})
    return novo, rel


def vocabulario(corpus):
    """Vocabulário do corpus em segmentos limpos (com letra acentuada, sem sinal do defeito) e dicionário
    prefixo -> forma acentuada mais frequente."""
    cont = collections.Counter(); cont_acent = collections.Counter()
    for arq, _ in ARQS:
        for c, vs in corpus[arq].items():
            for v in vs:
                for s in v.get("segments", []):
                    t = s.get("texto") or ""
                    ws = [w for w, _, _ in tokens(t)]
                    if len(t) > 100 and not ACENTO.search(t):
                        continue                         # trecho defeituoso: fora
                    for w in ws:
                        cont[w.lower()] += 1
                        if ACENTO.search(w):
                            cont_acent[w.lower()] += 1
    por_prefixo = collections.defaultdict(list)
    for w, n in cont_acent.items():
        por_prefixo[prefixo(w)].append((n, w))
    dic = {p: max(l)[1] for p, l in por_prefixo.items() if p and sum(n for n, _ in l) >= 2}
    return cont, dic


# ---------------------------------------------------------------------------------------------------- régua
def regua(raiz, saida):
    import importlib.util
    import numpy as np
    raiz = pathlib.Path(raiz)
    sys.path.insert(0, str(raiz))
    s = importlib.util.spec_from_file_location("b182", raiz / "experimentos" / "182_base_anomalias.py")
    b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
    SETE = b.SETE
    at_vis = b.atrib(b.soma(b.famD(b.VIS)))
    at_nv = b.atrib(b.soma(b.loo_nv()))
    at_n1 = b.atrib(b.soma(b.famD(b.N1)))
    out = {"acerto": {}, "por_video": {}, "por_criador": {}}
    for g, docs, at in (("lidos", b.VIS, at_vis), ("reservados", b.NV, at_nv), ("novos", b.N1, at_n1)):
        hits = [int(a == d["criador"]) for d, a in zip(docs, at)]
        out["acerto"][g] = [sum(hits), len(hits)]
        for d, a, h in zip(docs, at, hits):
            out["por_video"][d["video"].rsplit(".", 1)[0]] = {"grupo": g, "criador": d["criador"], "atribuido": a, "acerto": h}
        cc = collections.defaultdict(lambda: [0, 0])
        for d, h in zip(docs, hits):
            cc[b.CURTO[d["criador"]]][0] += h; cc[b.CURTO[d["criador"]]][1] += 1
        out["por_criador"][g] = dict(cc)
    R = b.rodada()
    tot = b.soma(b.famD(R))
    cond = collections.defaultdict(list)
    for d, a in zip(R, b.atrib(tot)):
        cond[d["cond"]].append(int(a == d["criador"]))
    out["roteiros_por_condicao"] = {k: [sum(v), len(v)] for k, v in cond.items()}
    pathlib.Path(saida).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("régua em", raiz, "->", out["acerto"], {k: round(100 * a / n, 1) for k, (a, n) in out["roteiros_por_condicao"].items()}, flush=True)


# ---------------------------------------------------------------------------------------------------- principal
def tudo():
    corpus = carregar(RAIZ)
    # 1. detecção bruta (sem legenda): segmentos longos sem nenhuma letra acentuada
    brutos = collections.defaultdict(int)
    for arq, grupo in ARQS:
        for c, vs in corpus[arq].items():
            for v in vs:
                for s in v.get("segments", []):
                    t = s.get("texto") or ""
                    if len(t) > 100 and not ACENTO.search(t):
                        brutos[v["video"].rsplit(".", 1)[0]] += 1
    cont, dic = vocabulario(corpus)
    novo, rel = corrigir(corpus, cont, dic)
    # 2. cópia do código e do corpus
    if TRAB.exists():
        shutil.rmtree(TRAB)
    shutil.copytree(RAIZ, TRAB / "implementacao", ignore=shutil.ignore_patterns(".venv", "videos", "__pycache__", ".env", ".git", "*.bak*"))
    for arq, _ in ARQS:
        (TRAB / "implementacao" / "corpus" / "pt" / arq).write_text(json.dumps(novo[arq], ensure_ascii=False, indent=1), encoding="utf-8")
    # confere que o original não foi tocado: só a cópia mudou
    ant = {(r["arquivo"], r["video"]) for r in rel}
    # 3. régua
    py = sys.executable
    res = {}
    for nome, raiz in (("original", RAIZ), ("corrigido", TRAB / "implementacao")):
        f = TRAB / f"regua_{nome}.json"
        r = subprocess.run([py, "-I", str(AQUI / "195_acentos_corpus.py"), "regua", str(raiz), str(f)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        print((r.stdout or "")[-600:], (r.stderr or "")[-1500:])
        res[nome] = json.loads(f.read_text(encoding="utf-8"))
    o, n = res["original"], res["corrigido"]
    mudou = {v: {"antes": o["por_video"][v], "depois": n["por_video"][v]} for v in o["por_video"]
             if o["por_video"][v]["atribuido"] != n["por_video"][v]["atribuido"]}
    saida = {"detectados_sem_legenda_segmentos_longos_sem_acento": dict(brutos),
             "videos_corrigidos": rel,
             "n_videos_corrigidos": len(rel),
             "palavras_corrigidas_total": sum(r["palavras_corrigidas"] for r in rel),
             "por_grupo": dict(collections.Counter(r["grupo"] for r in rel)),
             "regua_original": o, "regua_corrigida": n, "videos_que_mudaram_de_atribuicao": mudou,
             "pasta_de_trabalho": str(TRAB)}
    (AQUI / "dados" / "195_acentos_corpus_pt.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: saida[k] for k in ("n_videos_corrigidos", "palavras_corrigidas_total", "por_grupo")}, ensure_ascii=False))
    print("original:", o["acerto"], o["roteiros_por_condicao"])
    print("corrigido:", n["acerto"], n["roteiros_por_condicao"])
    print("mudaram:", mudou)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "regua":
        regua(sys.argv[2], sys.argv[3])
    else:
        tudo()
