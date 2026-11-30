"""117 (29/10): por que estas 4 famílias na régua v2, e dá para melhorar a régua? Sem API.

A régua v2 atribui um texto a um dos 7 criadores pela menor soma de distâncias ao perfil de cada um, em quatro
famílias: palavras do corpus (200 mais frequentes, euclidiana), letras (trigramas de caracteres com o assunto
mascarado, euclidiana), ritmo (10 traços de frase e vírgula, euclidiana) e marcas de fala (cosseno). O perfil sai
só dos 104 vídeos que o gerador nunca viu (NV); cada família é dividida pela sua escala (mediana da distância dos
84 vídeos que o gerador leu ao próprio criador), como nos scripts 93, 101, 112 e 114.

(a) ABLAÇÃO  cada família sozinha, cada combinação de 3 (tira uma) e as 4. Medido em:
      NV deixando um de fora   cada um dos 104 vídeos nunca vistos sai do perfil e é atribuído (como o 93)
      84 vistos                os vídeos que o gerador leu, contra o perfil dos 104 (teto do script 114)
      roteiros                 a1_base (A1), a2_numeros (A2), ficha (A3) e a1_0 (genérico sem exemplos), 35 cada,
                               nos 5 temas neutros; acerto normalizado = acerto do roteiro ÷ acerto dos 84 vistos
      separação                média das três arquiteturas menos o genérico, pareada por (criador, tema)
(b) CANDIDATAS  famílias calculáveis só com código, sem treino de modelo:
      letras 3 e 4 sem máscara, pontuação (tipos e taxas), variação do tamanho de frase, ritmo sem pontuação,
      riqueza de vocabulário (TTR por janela de 50 e 100 palavras, TTR móvel, hapax por janela), bigramas de
      palavras funcionais (o que não está entre as 100 mais frequentes vira "*"), bigramas de palavras sem
      máscara, começo de frase, distribuição do tamanho das palavras, classes gramaticais (spaCy
      pt_core_news_sm, já instalado: 1 e 2-gramas e 3-gramas de etiquetas), palavras "espalhadas" (200 mais
      frequentes entre as que aparecem em pelo menos 25% dos vídeos de treino) e as 200 palavras com Burrows'
      Delta (média das diferenças absolutas dos z-escores) e Cosine Delta (cosseno dos z-escores; Evert et al.,
      2017) no lugar da euclidiana. Para cada uma: acerto sozinha e efeito de somar à v2 (diferença pareada
      vídeo a vídeo, com faixa de 95% por reamostragem). A distância de cada candidata é fixada antes
      (euclidiana); as outras duas aparecem só como descrição.
(c) ASSUNTO  pares com e sem máscara do assunto (letras, bigramas, riqueza, começo de frase, palavras); uma
      família "assunto" (300 palavras de conteúdo, fora das 200 mais frequentes) como sonda; e, nos vídeos em que
      o assunto erra, quantas vezes cada família erra para o mesmo criador. Os roteiros nos 5 temas neutros são o
      controle natural: o assunto é o mesmo para os 7 criadores.
(d) RÉGUA v3  seleção aninhada nos 104 NV (5 dobras externas × 4 internas, 3 sorteios): em cada dobra externa,
      escolhe-se pelas internas a melhor entre a v2, as combinações de 3, a v2 + cada candidata e as trocas de
      distância; a escolhida é medida na dobra externa e comparada com a v2 fixa nas mesmas dobras. Uma v3 só é
      proposta se ganhar aqui (fora da faixa de oscilação) e não piorar a separação gerado × genérico.
(e) EXTRA  a régua dos traços nunca instruídos (4 selados + letras mascaradas) somada às candidatas que nenhum
      prompt pede (classes gramaticais, bigramas funcionais; pontuação e riqueza com ressalva, ver resultado).

Uso (venv de experimentos, WSL): ~/tcc-estilo/.venv/bin/python experimentos/117_familias_candidatas.py
Saída: dados/familias_candidatas_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import itertools
import json
import pathlib
import re
import sys
import time
import warnings

import numpy as np

warnings.filterwarnings("ignore")
AQUI = pathlib.Path(__file__).resolve().parent
DADOS = AQUI / "dados"
SAIDA = DADOS / "familias_candidatas_pt.json"
METODOS = ("euclidiana", "burrows", "cosseno")
B_BOOT = 2000
CONDS = {"A1 (a1_base)": "a1_base", "A2 (a2_numeros)": "a2_numeros", "A3 (ficha)": "ficha",
         "genérico (a1_0)": "a1_0"}
ARQS = ["A1 (a1_base)", "A2 (a2_numeros)", "A3 (ficha)"]
GEN = "genérico (a1_0)"


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


m112 = _mod("m112", "112_away_towards_regras.py")  # carrega reais (R/NV/VIS), prep e roteiros(cond)
m93, m92, ex = m112.m93, m112.m92, m112.ex
SETE, IDX = m93.SETE, m93.IDX
FAM_BASE, REGUAS = m112.FAM, m112.REGUAS
V2_NOME, NUNCA_NOME = m112.V2, m112.NUNCA
NV, VIS = m112.NV, m112.VIS
rng = np.random.default_rng(2910)


# --------------------------------------------------------------------- utilidades ---

def faixa(vals, b=B_BOOT):
    v = np.asarray(vals, float)
    if not len(v):
        return None
    medias = v[rng.integers(0, len(v), (b, len(v)))].mean(axis=1)
    return {"pct": round(100 * v.mean(), 1), "faixa95": [round(100 * float(np.percentile(medias, 2.5)), 1),
                                                         round(100 * float(np.percentile(medias, 97.5)), 1)], "n": len(v)}


def fmt(f):
    return "—" if f is None else f"{f['pct']:5.1f} [{f['faixa95'][0]:5.1f},{f['faixa95'][1]:5.1f}]"


def fmt_d(f):
    return "—" if f is None else f"{f['pct']:+5.1f} [{f['faixa95'][0]:+5.1f},{f['faixa95'][1]:+5.1f}]"


def frequentes(treino, k=100):
    return {w for w, _ in collections.Counter(w for d in treino for w in d["ws"]).most_common(k)}


def mascarar(ws, freq):
    return [w if w in freq else "*" for w in ws]


def vec_vocab(cont_doc, vocab, total=None):
    t = max(total if total is not None else sum(cont_doc.values()), 1)
    return np.array([cont_doc[g] / t for g in vocab], float)


# --------------------------------------------------------------- famílias novas ---
# Cada família: função (docs de treino) -> transformador (doc -> vetor). Vocabulários só com o treino.

def _cg(d, n):
    """Contagem de sequências de n caracteres no texto normalizado (sem máscara), com cache no doc."""
    k = f"_cg{n}"
    if k not in d:
        s = " ".join(d["ws"])
        d[k] = collections.Counter(s[i:i + n] for i in range(len(s) - n + 1))
    return d[k]


def fam_letras_cru(n, n_seq=300):
    def ajustar(treino):
        cont = collections.Counter()
        for d in treino:
            cont.update(_cg(d, n))
        vocab = [g for g, _ in cont.most_common(n_seq)]
        return lambda d: vec_vocab(_cg(d, n), vocab)
    return ajustar


_RET = re.compile(r"\.\.\.|…")
_TRAV = re.compile(r"\s[-–—]\s|—|–")
_ASP = re.compile(r'["“”«»]')


def pontuacao(d):
    t = d["texto"]
    n = max(len(d["ws"]), 1)
    ret = len(_RET.findall(t))
    pontos = t.count(".") - 3 * t.count("...")
    fs = ex.frases(t)
    k = max(len(fs), 1)
    return np.array([100 * t.count(",") / n, 100 * pontos / n, 100 * t.count("?") / n, 100 * t.count("!") / n,
                     100 * t.count(":") / n, 100 * t.count(";") / n, 100 * ret / n, 100 * len(_TRAV.findall(t)) / n,
                     100 * len(_ASP.findall(t)) / n, 100 * t.count("(") / n,
                     sum(f.endswith("?") for f in fs) / k, sum(f.endswith("!") for f in fs) / k], float)


def var_frase(d):
    comp = np.array([len(f.split()) for f in ex.frases(d["texto"])] or [0], float)
    m = max(comp.mean(), 1e-6)
    alt = float(np.mean(np.abs(np.diff(comp)))) / m if len(comp) > 1 else 0.0
    return np.array([comp.mean(), comp.std(), comp.std() / m, *np.percentile(comp, [10, 25, 50, 75, 90]),
                     comp.max() / m, float(np.mean(comp <= 5)), float(np.mean(comp >= 20)), alt], float)


def riqueza_vals(toks):
    n = len(toks)
    if not n:
        return [0.0] * 5

    def msttr(w):
        js = [toks[i:i + w] for i in range(0, n - w + 1, w)]
        return float(np.mean([len(set(j)) / w for j in js])) if js else len(set(toks)) / n

    w = min(50, n)
    mattr = float(np.mean([len(set(toks[i:i + w])) / w for i in range(0, n - w + 1)]))
    js = [toks[i:i + 100] for i in range(0, n - 99, 100)] or [toks]
    hap, dis = [], []
    for j in js:
        c = collections.Counter(j)
        hap.append(sum(1 for v in c.values() if v == 1) / len(j))
        dis.append(sum(1 for v in c.values() if v == 2) / len(j))
    return [msttr(50), msttr(100), mattr, float(np.mean(hap)), float(np.mean(dis))]


def fam_riqueza(mascarada):
    def ajustar(treino):
        freq = frequentes(treino) if mascarada else None
        return lambda d: np.array(riqueza_vals(mascarar(d["ws"], freq) if mascarada else d["ws"]), float)
    return ajustar


def fam_bigramas(mascarada, n_seq=300):
    def ajustar(treino):
        freq = frequentes(treino) if mascarada else None
        def bg(d):
            ws = mascarar(d["ws"], freq) if mascarada else d["ws"]
            return collections.Counter(" ".join(p) for p in zip(ws, ws[1:]))
        cont = collections.Counter()
        for d in treino:
            cont.update(bg(d))
        vocab = [g for g, _ in cont.most_common(n_seq)]
        return lambda d: vec_vocab(bg(d), vocab)
    return ajustar


def fam_comeco(mascarada, k=40):
    def ajustar(treino):
        freq = frequentes(treino) if mascarada else None
        def iniciais(d):
            out = []
            for f in ex.frases(d["texto"]):
                w = ex.norm(f).split()
                if w:
                    out.append(w[0] if not mascarada or w[0] in freq else "*")
            return out
        cont = collections.Counter(w for d in treino for w in iniciais(d))
        vocab = [w for w, _ in cont.most_common(k)]
        def tr(d):
            ini = iniciais(d)
            c = collections.Counter(ini)
            v = vec_vocab(c, vocab, len(ini))
            return np.append(v, 1 - v.sum())
        return tr
    return ajustar


def tam_palavras(d):
    L = np.array([len(w) for w in d["ws"]] or [0])
    return np.array([float(np.mean(L == k)) for k in range(1, 15)] + [float(np.mean(L >= 15))], float)


def fam_palavras_espalhadas(n=200, df_min=0.25):
    def ajustar(treino):
        df = collections.Counter(w for d in treino for w in set(d["ws"]))
        ok = {w for w, v in df.items() if v >= df_min * len(treino)}
        cont = collections.Counter(w for d in treino for w in d["ws"] if w in ok)
        vocab = [w for w, _ in cont.most_common(n)]
        return lambda d: vec_vocab(collections.Counter(d["ws"]), vocab, len(d["ws"]))
    return ajustar


def fam_assunto(n=300, fora=200):
    def ajustar(treino):
        cont = collections.Counter(w for d in treino for w in d["ws"])
        topo = {w for w, _ in cont.most_common(fora)}
        vocab = [w for w, _ in cont.most_common() if w not in topo and len(w) >= 4][:n]
        return lambda d: vec_vocab(collections.Counter(d["ws"]), vocab, len(d["ws"]))
    return ajustar


UPOS = ["ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ", "NOUN", "NUM", "PART", "PRON", "PROPN", "PUNCT",
        "SCONJ", "SYM", "VERB", "X"]


def fam_pos(ns, n_seq):
    def gramas(d):
        p = d["pos"]
        c = collections.Counter()
        for n in ns:
            c.update(" ".join(p[i:i + n]) for i in range(len(p) - n + 1))
        return c

    def ajustar(treino):
        cont = collections.Counter()
        for d in treino:
            cont.update(gramas(d))
        vocab = [g for g, _ in cont.most_common(n_seq)]
        return lambda d: vec_vocab(gramas(d), vocab)
    return ajustar


def fam_pos_uni(d):
    c = collections.Counter(d["pos"])
    return vec_vocab(c, UPOS)


fixa = lambda f: (lambda treino: f)

V2F = {"palavras do corpus 200": "euclidiana", "letras 3 mascaradas": "euclidiana", "ritmo": "euclidiana",
       "marcas de fala": "cosseno"}
CURTO = {"palavras do corpus 200": "palavras", "letras 3 mascaradas": "letras", "ritmo": "ritmo",
         "marcas de fala": "marcas de fala"}
SELADOS = "selados"

FAMS = {f: FAM_BASE[f] for f in list(V2F) + ["letras 4 mascaradas", SELADOS, "ritmo sem pontuação"]}
CAND = {  # candidata: (ajustador, distância fixada antes, é gêmea mascarada de)
    "letras 3 sem máscara": (fam_letras_cru(3), "euclidiana"),
    "letras 4 sem máscara": (fam_letras_cru(4), "euclidiana"),
    "letras 4 mascaradas": (FAM_BASE["letras 4 mascaradas"], "euclidiana"),
    "pontuação": (fixa(pontuacao), "euclidiana"),
    "variação do tamanho de frase": (fixa(var_frase), "euclidiana"),
    "ritmo sem pontuação": (FAM_BASE["ritmo sem pontuação"], "euclidiana"),
    "riqueza de vocabulário": (fam_riqueza(False), "euclidiana"),
    "riqueza de vocabulário mascarada": (fam_riqueza(True), "euclidiana"),
    "bigramas de palavras funcionais": (fam_bigramas(True), "euclidiana"),
    "bigramas de palavras (sem máscara)": (fam_bigramas(False), "euclidiana"),
    "começo de frase": (fam_comeco(False), "euclidiana"),
    "começo de frase mascarado": (fam_comeco(True), "euclidiana"),
    "tamanho das palavras (distribuição)": (fixa(tam_palavras), "euclidiana"),
    "palavras espalhadas (df ≥ 25%)": (fam_palavras_espalhadas(), "euclidiana"),
    "classes gramaticais (1-gramas)": (fixa(fam_pos_uni), "euclidiana"),
    "classes gramaticais (1 e 2-gramas)": (fam_pos((1, 2), 150), "euclidiana"),
    "classes gramaticais (3-gramas)": (fam_pos((3,), 200), "euclidiana"),
}
FAMS.update({f: a for f, (a, _) in CAND.items()})
FAMS["assunto (palavras de conteúdo)"] = fam_assunto()
MET_PAD = {**V2F, **{f: m for f, (_, m) in CAND.items()}, SELADOS: "euclidiana",
           "assunto (palavras de conteúdo)": "euclidiana"}
GEMEAS = [("letras 3 sem máscara", "letras 3 mascaradas"), ("letras 4 sem máscara", "letras 4 mascaradas"),
          ("bigramas de palavras (sem máscara)", "bigramas de palavras funcionais"),
          ("riqueza de vocabulário", "riqueza de vocabulário mascarada"),
          ("começo de frase", "começo de frase mascarado"),
          ("palavras do corpus 200", "palavras espalhadas (df ≥ 25%)")]
NUNCA_EXTRA = ["classes gramaticais (1 e 2-gramas)", "classes gramaticais (3-gramas)", "classes gramaticais (1-gramas)",
               "bigramas de palavras funcionais", "pontuação", "riqueza de vocabulário mascarada",
               "tamanho das palavras (distribuição)"]


# ------------------------------------------------------------------------ réguas ---

def reguas():
    v2 = [(f, m) for f, m in V2F.items()]
    R = {"v2 (as 4)": v2}
    for f in V2F:  # sozinhas e combinações de 3
        R[f"só {CURTO[f]}"] = [(f, V2F[f])]
    for tira in V2F:
        R[f"v2 sem {CURTO[tira]}"] = [(f, m) for f, m in v2 if f != tira]
    for f, (_, m) in CAND.items():
        R[f"v2 + {f}"] = v2 + [(f, m)]
    troca = lambda f0, f1, m1: [(f1, m1) if f == f0 else (f, m) for f, m in v2]
    R["v2 com palavras em Burrows' Delta"] = troca("palavras do corpus 200", "palavras do corpus 200", "burrows")
    R["v2 com palavras em Cosine Delta"] = troca("palavras do corpus 200", "palavras do corpus 200", "cosseno")
    R["v2 com letras sem máscara"] = troca("letras 3 mascaradas", "letras 3 sem máscara", "euclidiana")
    R["v2 com palavras espalhadas"] = troca("palavras do corpus 200", "palavras espalhadas (df ≥ 25%)", "euclidiana")
    R["v2 com ritmo sem pontuação"] = troca("ritmo", "ritmo sem pontuação", "euclidiana")
    R["v2 + classes gramaticais + bigramas funcionais"] = v2 + [("classes gramaticais (1 e 2-gramas)", "euclidiana"),
                                                               ("bigramas de palavras funcionais", "euclidiana")]
    R["tudo (v2 + todas as candidatas mascaradas ou sem assunto)"] = v2 + [
        (f, CAND[f][1]) for f in ("letras 4 mascaradas", "pontuação", "variação do tamanho de frase", "ritmo sem pontuação",
                                  "riqueza de vocabulário mascarada", "bigramas de palavras funcionais",
                                  "começo de frase mascarado", "tamanho das palavras (distribuição)",
                                  "classes gramaticais (1 e 2-gramas)", "classes gramaticais (3-gramas)")]
    R["nunca instruídos (selados + letras)"] = [(SELADOS, "euclidiana"), ("letras 3 mascaradas", "euclidiana")]
    for f in NUNCA_EXTRA:
        R[f"nunca instruídos + {f}"] = R["nunca instruídos (selados + letras)"] + [(f, MET_PAD[f])]
    return R


def D_todas(treino, testes, fams):
    """Distância de cada doc de teste ao perfil de cada criador, para cada (família, distância)."""
    ytr = np.array([d["criador"] for d in treino])
    out = {}
    for f in fams:
        t = FAMS[f](treino)
        Xtr = np.vstack([t(d) for d in treino])
        z = m92.padronizar(Xtr)
        ztr, zte = z(Xtr), z(np.vstack([t(d) for d in testes]))
        for m in METODOS:
            out[(f, m)] = m92.distancias(m, ztr, ytr, zte)
    return out


def soma(D, regua, esc):
    return sum(D[fm] / (esc[fm] + 1e-12) for fm in regua)


def acertos(M, docs):
    return np.array([SETE[int(np.argmin(M[i]))] == d["criador"] for i, d in enumerate(docs)], float)


def preds(M):
    return [SETE[int(np.argmin(r))] for r in M]


# ------------------------------------------------------------------------- main ---

def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    import spacy
    nlp = spacy.load("pt_core_news_sm", disable=["ner", "parser", "lemmatizer"])
    ger = {}
    for nome, cond in CONDS.items():
        rs = m112.roteiros(cond)
        ger[nome] = [{**m112.prep(r["roteiro"], r["criador"]), "tema": r["tema_id"]} for r in rs]
    todos = NV + VIS + [d for v in ger.values() for d in v]
    for d, doc in zip(todos, nlp.pipe([d["texto"] for d in todos], batch_size=32)):
        d["pos"] = [t.pos_ for t in doc if not t.is_space]
    print(f"etiquetas gramaticais prontas ({len(todos)} textos, {time.time() - t0:.0f}s); NV={len(NV)} vistos={len(VIS)} "
          f"roteiros={ {k: len(v) for k, v in ger.items()} }", flush=True)
    fams = list(FAMS)
    R = reguas()

    # perfil com os 104 NV; escala de cada (família, distância) nos 84 vistos
    Dfull = D_todas(NV, VIS + [d for v in ger.values() for d in v], fams)
    nV = len(VIS)
    esc = {fm: float(np.median([M[i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for fm, M in Dfull.items()}
    Dvis = {fm: M[:nV] for fm, M in Dfull.items()}
    Dger, k0 = {}, nV
    for nome, docs in ger.items():
        Dger[nome] = {fm: M[k0:k0 + len(docs)] for fm, M in Dfull.items()}
        k0 += len(docs)

    # NV deixando um de fora
    Dloo = {fm: np.zeros((len(NV), 7)) for fm in Dfull}
    for i, d in enumerate(NV):
        Di = D_todas([x for j, x in enumerate(NV) if j != i], [d], fams)
        for fm, M in Di.items():
            Dloo[fm][i] = M[0]
        if (i + 1) % 26 == 0:
            print(f"  NV deixando um de fora: {i + 1}/{len(NV)} ({time.time() - t0:.0f}s)", flush=True)

    # ----------------------------------------------------- medir cada régua
    pares = {}  # (criador, tema) -> índice em cada condição
    for nome, docs in ger.items():
        pares[nome] = {(d["criador"], d["tema"]): i for i, d in enumerate(docs)}
    chaves = sorted(set.intersection(*[set(p) for p in pares.values()]))

    def medir(regua):
        a_nv = acertos(soma(Dloo, regua, esc), NV)
        a_vis = acertos(soma(Dvis, regua, esc), VIS)
        out = {"familias": [f"{f} ({m})" for f, m in regua], "nv_deixando_um": faixa(a_nv), "vistos_84": faixa(a_vis),
               "roteiros": {}, "normalizado": {}}
        ag = {}
        for nome, docs in ger.items():
            ag[nome] = acertos(soma(Dger[nome], regua, esc), docs)
            out["roteiros"][nome] = faixa(ag[nome])
            out["normalizado"][nome] = round(float(ag[nome].mean() / max(a_vis.mean(), 1e-9)), 2)
        arq = np.mean([[ag[a][pares[a][k]] for a in ARQS] for k in chaves], axis=1)
        gen = np.array([ag[GEN][pares[GEN][k]] for k in chaves])
        out["media_arquiteturas"] = round(100 * float(arq.mean()), 1)
        out["separacao_arq_menos_generico"] = faixa(arq - gen)
        out["_a_nv"], out["_a_vis"], out["_arq_gen"] = a_nv, a_vis, arq - gen
        return out

    res = {"desenho": "ver docstring", "acaso_pct": round(100 / 7, 1), "n": {"nv": len(NV), "vistos": len(VIS),
           "roteiros_por_condicao": {k: len(v) for k, v in ger.items()}, "pares_criador_tema": len(chaves)},
           "escala": {f"{f} | {m}": round(v, 4) for (f, m), v in esc.items()}}
    medidas = {nome: medir(r) for nome, r in R.items()}
    base = medidas["v2 (as 4)"]

    def dif(a, b):  # pareada vídeo a vídeo (ou par criador × tema)
        return faixa(a - b)

    for nome, m in medidas.items():
        m["dif_nv_vs_v2"] = dif(m["_a_nv"], base["_a_nv"])
        m["dif_vistos_vs_v2"] = dif(m["_a_vis"], base["_a_vis"])
        m["dif_separacao_vs_v2"] = dif(m["_arq_gen"], base["_arq_gen"])
    limpa = lambda m: {k: v for k, v in m.items() if not k.startswith("_")}

    # (a) ablação
    abl = [n for n in R if n == "v2 (as 4)" or n.startswith("só ") or n.startswith("v2 sem ")]
    res["a_ablacao"] = {n: limpa(medidas[n]) for n in abl}
    print("\n== (a) ablação da v2: acerto % [faixa 95%] | NV deixando um (n=104) | 84 vistos | A1 A2 A3 genérico (n=35) | "
          "separação arq − genérico | normalizado A1/A2/A3")
    for n in abl:
        m = medidas[n]
        print(f"  {n:24s} NV {fmt(m['nv_deixando_um'])} vis {fmt(m['vistos_84'])} | "
              + " ".join(f"{m['roteiros'][c]['pct']:5.1f}" for c in CONDS)
              + f" | sep {fmt_d(m['separacao_arq_menos_generico'])} | norm "
              + "/".join(f"{m['normalizado'][c]:.2f}" for c in ARQS))

    # (b) candidatas sozinhas (três distâncias, descritivo) e somadas à v2
    sozinhas = {}
    for f in list(V2F) + list(CAND) + [SELADOS, "assunto (palavras de conteúdo)"]:
        sozinhas[f] = {"distancia_fixada": MET_PAD[f]}
        for mt in METODOS:
            sozinhas[f][mt] = {"nv_deixando_um": faixa(acertos(Dloo[(f, mt)], NV)),
                               "vistos_84": faixa(acertos(Dvis[(f, mt)], VIS)),
                               "roteiros": {c: faixa(acertos(Dger[c][(f, mt)], ger[c]))["pct"] for c in CONDS}}
    res["b_familias_sozinhas"] = sozinhas
    print("\n== (b) cada família sozinha (NV deixando um de fora, n=104): euclidiana | Burrows | cosseno; "
          "e, na distância fixada, 84 vistos e roteiros A1 A2 A3 genérico")
    for f, v in sozinhas.items():
        mp = v["distancia_fixada"]
        print(f"  {f:40s} " + " | ".join(f"{v[mt]['nv_deixando_um']['pct']:5.1f}" for mt in METODOS)
              + f"   [{mp[:6]}] vis {v[mp]['vistos_84']['pct']:5.1f} rot " + " ".join(f"{v[mp]['roteiros'][c]:5.1f}" for c in CONDS))
    cand = [n for n in R if n.startswith("v2 + ") or n.startswith("v2 com ") or n.startswith("tudo")]
    res["b_somadas_a_v2"] = {n: limpa(medidas[n]) for n in cand}
    print("\n== (b) somadas à v2 (diferença pareada contra a v2, pontos [faixa 95%])")
    print(f"  {'régua':58s} {'NV n=104':22s} {'Δ NV':22s} {'Δ vistos n=84':22s} rot A1 A2 A3 gen   {'Δ separação n=35':22s}")
    for n in ["v2 (as 4)"] + cand:
        m = medidas[n]
        print(f"  {n[:58]:58s} {fmt(m['nv_deixando_um']):22s} {fmt_d(m['dif_nv_vs_v2']):22s} {fmt_d(m['dif_vistos_vs_v2']):22s} "
              + " ".join(f"{m['roteiros'][c]['pct']:5.1f}" for c in CONDS) + f"  {fmt_d(m['dif_separacao_vs_v2'])}")

    # (c) assunto
    p_ass = preds(Dloo[("assunto (palavras de conteúdo)", "euclidiana")])
    erros_ass = [i for i, d in enumerate(NV) if p_ass[i] != d["criador"]]
    ass = {"acerto_assunto_sozinho_nv": sozinhas["assunto (palavras de conteúdo)"]["euclidiana"]["nv_deixando_um"],
           "videos_em_que_o_assunto_erra": len(erros_ass), "gemeas": {}, "erro_igual_ao_do_assunto": {}}
    for cru, masc in GEMEAS:
        a, b = acertos(Dloo[(cru, MET_PAD[cru])], NV), acertos(Dloo[(masc, MET_PAD[masc])], NV)
        ass["gemeas"][f"{cru} → {masc}"] = {"sem_mascara_nv": faixa(a), "mascarada_nv": faixa(b), "dif_mascarada_menos_cru": faixa(b - a),
                                           "roteiros_sem_mascara": sozinhas[cru][MET_PAD[cru]]["roteiros"],
                                           "roteiros_mascarada": sozinhas[masc][MET_PAD[masc]]["roteiros"]}
    for f in sozinhas:
        if f == "assunto (palavras de conteúdo)":
            continue
        p = preds(Dloo[(f, MET_PAD[f])])
        ass["erro_igual_ao_do_assunto"][f] = round(100 * float(np.mean([p[i] == p_ass[i] for i in erros_ass])), 1)
    pv2 = preds(soma(Dloo, R["v2 (as 4)"], esc))
    ass["erro_igual_ao_do_assunto"]["v2 (as 4)"] = round(100 * float(np.mean([pv2[i] == p_ass[i] for i in erros_ass])), 1)
    res["c_assunto"] = ass
    print(f"\n== (c) assunto: 300 palavras de conteúdo sozinhas acertam {fmt(ass['acerto_assunto_sozinho_nv'])} nos NV; "
          f"elas erram em {len(erros_ass)} vídeos")
    for k, v in ass["gemeas"].items():
        print(f"  {k:72s} NV sem máscara {fmt(v['sem_mascara_nv'])} mascarada {fmt(v['mascarada_nv'])} "
              f"Δ {fmt_d(v['dif_mascarada_menos_cru'])} | rot sem {list(v['roteiros_sem_mascara'].values())} "
              f"masc {list(v['roteiros_mascarada'].values())}")
    print("  % dos erros do assunto em que a família aponta o MESMO criador errado (acaso ~1/7 se independente; alto = segue o assunto):")
    for f, v in sorted(ass["erro_igual_ao_do_assunto"].items(), key=lambda kv: -kv[1]):
        print(f"    {f:44s} {v:5.1f}")

    # (d) seleção aninhada nos 104 NV
    print("\n== (d) seleção aninhada nos 104 NV (5 dobras externas × 4 internas, 3 sorteios)", flush=True)
    cands_sel = [n for n in R if not n.startswith("nunca") and not n.startswith("só ")]
    y = np.array([d["criador"] for d in NV])

    def dobras(idx, k, sem):
        r = np.random.default_rng(sem)
        out = [[] for _ in range(k)]
        for c in SETE:
            ii = [i for i in idx if y[i] == c]
            r.shuffle(ii)
            for j, i in enumerate(ii):
                out[j % k].append(i)
        return out

    def acc_idx(M, ii):
        return np.array([SETE[int(np.argmin(M[j]))] == y[i] for j, i in enumerate(ii)], float)

    sel = {"candidatas": cands_sel, "sorteios": []}
    for sem in (1, 2, 3):
        ext = dobras(list(range(len(NV))), 5, sem)
        ac_esc, ac_v2, escolhas = [], [], []
        for k, te in enumerate(ext):
            tr = [i for kk, f in enumerate(ext) if kk != k for i in f]
            pos = {i: j for j, i in enumerate(tr)}
            Din = {fm: np.zeros((len(tr), 7)) for fm in Dfull}
            for te_in in dobras(tr, 4, 100 * sem + k):
                s_in = set(te_in)
                Dk = D_todas([NV[i] for i in tr if i not in s_in], [NV[i] for i in te_in], fams)
                for fm, M in Dk.items():
                    for j, i in enumerate(te_in):
                        Din[fm][pos[i]] = M[j]
            e_in = {fm: float(np.median([Din[fm][pos[i], IDX[y[i]]] for i in tr])) for fm in Din}
            nota = {n: float(acc_idx(soma(Din, R[n], e_in), tr).mean()) for n in cands_sel}
            escolhida = max(cands_sel, key=lambda n: (nota[n], n == "v2 (as 4)"))  # empate: fica a v2
            Dout = D_todas([NV[i] for i in tr], [NV[i] for i in te], fams)
            ac_esc += list(acc_idx(soma(Dout, R[escolhida], e_in), te))
            ac_v2 += list(acc_idx(soma(Dout, R["v2 (as 4)"], e_in), te))
            top3 = sorted(nota, key=nota.get, reverse=True)[:3]
            escolhas.append({"escolhida": escolhida, "interno_pct": round(100 * nota[escolhida], 1),
                             "v2_interno_pct": round(100 * nota["v2 (as 4)"], 1),
                             "top3": [(n, round(100 * nota[n], 1)) for n in top3]})
        s = {"sorteio": sem, "escolha_aninhada": faixa(ac_esc), "v2_fixa_mesmas_dobras": faixa(ac_v2),
             "dif_escolha_menos_v2": faixa(np.array(ac_esc) - np.array(ac_v2)), "escolhas": escolhas}
        sel["sorteios"].append(s)
        print(f"  sorteio {sem}: escolha {fmt(s['escolha_aninhada'])}  v2 fixa {fmt(s['v2_fixa_mesmas_dobras'])}  "
              f"Δ {fmt_d(s['dif_escolha_menos_v2'])}  escolhidas {[e['escolhida'] for e in escolhas]} "
              f"({time.time() - t0:.0f}s)", flush=True)
    sel["media_escolha_pct"] = round(float(np.mean([s["escolha_aninhada"]["pct"] for s in sel["sorteios"]])), 1)
    sel["media_v2_fixa_pct"] = round(float(np.mean([s["v2_fixa_mesmas_dobras"]["pct"] for s in sel["sorteios"]])), 1)
    sel["contagem_escolhas"] = dict(collections.Counter(e["escolhida"] for s in sel["sorteios"] for e in s["escolhas"]))
    res["d_selecao_aninhada"] = sel
    print(f"  média: escolha aninhada {sel['media_escolha_pct']}%  v2 fixa {sel['media_v2_fixa_pct']}%  "
          f"escolhas {sel['contagem_escolhas']}")

    # critério da v3 (tudo pré-declarado): ganhar no aninhado com Δ médio > 0 e faixa do Δ acima de 0 em pelo menos
    # 2 dos 3 sorteios, e não piorar a separação (Δ separação ≥ 0 na régua mais escolhida)
    mais = max(sel["contagem_escolhas"], key=sel["contagem_escolhas"].get)
    ganha = sum(s["dif_escolha_menos_v2"]["faixa95"][0] > 0 for s in sel["sorteios"])
    sep_ok = medidas[mais]["dif_separacao_vs_v2"]["pct"] >= 0
    res["d_decisao"] = {"regua_mais_escolhida": mais, "sorteios_com_ganho_fora_da_faixa": ganha,
                        "separacao_nao_piora_na_mais_escolhida": bool(sep_ok),
                        "propor_v3": bool(ganha >= 2 and sep_ok and mais != "v2 (as 4)")}
    print(f"  decisão: mais escolhida = {mais}; sorteios com ganho fora da faixa = {ganha}/3; separação não piora = {sep_ok}"
          f" → propor v3: {res['d_decisao']['propor_v3']}")

    # (e) nunca instruídos + candidatas
    nn = [n for n in R if n.startswith("nunca")]
    base_n = medidas["nunca instruídos (selados + letras)"]
    res["e_nunca_instruidos"] = {}
    print("\n== (e) régua dos nunca instruídos + candidatas (Δ pareado contra a régua nunca instruídos)")
    for n in nn:
        m = medidas[n]
        out = limpa(m)
        out["dif_nv_vs_nunca"] = dif(m["_a_nv"], base_n["_a_nv"])
        out["dif_vistos_vs_nunca"] = dif(m["_a_vis"], base_n["_a_vis"])
        out["dif_separacao_vs_nunca"] = dif(m["_arq_gen"], base_n["_arq_gen"])
        res["e_nunca_instruidos"][n] = out
        print(f"  {n[:62]:62s} NV {fmt(m['nv_deixando_um'])} Δ {fmt_d(out['dif_nv_vs_nunca'])} vis {fmt(m['vistos_84'])} "
              f"Δ {fmt_d(out['dif_vistos_vs_nunca'])} | rot " + " ".join(f"{m['roteiros'][c]['pct']:5.1f}" for c in CONDS)
              + f" | Δ sep {fmt_d(out['dif_separacao_vs_nunca'])}")

    res["tempo_s"] = round(time.time() - t0)
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\ngravado em dados/{SAIDA.name} ({res['tempo_s']}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
