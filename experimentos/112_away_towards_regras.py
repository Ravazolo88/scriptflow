"""P32 e P33 (28/10): métricas do STYLL refeitas com a régua v2, e regras superficiais contra a régua. Sem API.

P32  AWAY, TOWARDS, SIM e JOINT (Patel, Andrews e Callison-Burch, STYLL, seção 5), com a régua v2 no lugar dos
     embeddings de autoria (UAR, treinados em inglês). A "origem" é a voz padrão do modelo: o centro dos 35
     roteiros gerados sem exemplos (condição a1_0). O "alvo" é o perfil do criador nos vídeos que o gerador nunca
     viu. Distância = soma, por família da régua v2, da distância ao centro normalizada pela escala (como no 101).
       AWAY(x)    = min(D(x, gen), D(alvo, gen)) / D(alvo, gen)          quanto saiu da voz padrão
       TOWARDS(x) = max(D(gen, alvo) - D(x, alvo), 0) / D(gen, alvo)     quanto chegou ao criador
       SIM(x)     = palavras de conteúdo da versão neutra que continuam no texto (só onde há versão neutra)
       ESTILO     = média geométrica de AWAY e TOWARDS
       JOINT      = ESTILO^(2/3) * SIM^(1/3) (estilo pesa o dobro, regra de decisão do trabalho); JOINT_igual
                    = raiz de ESTILO * SIM, o peso do artigo
     Referências: vídeo real do criador que o gerador leu (os 12 de exemplo) como teto; a1_0 como piso.
P33  Regras feitas à mão sobre os roteiros genéricos (a1_0), como o baseline LING do STYLL: marcas de fala do
     criador na taxa dele, densidade de vírgulas e frases que começam com conjunção ajustadas à média dele. Mede o
     quanto a régua v2 e os traços nunca instruídos sobem só com truques.

Uso (venv de experimentos): python experimentos/112_away_towards_regras.py
Saída: dados/away_towards_regras_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import json
import pathlib
import random
import re
import sys

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
SAIDA = DADOS / "away_towards_regras_pt.json"
V2 = "v2 completa (palavras + letras + ritmo + marcas de fala)"
NUNCA = "selados + letras mascaradas (nunca instruídos)"


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


m93, ex, m92 = _mod("m93", "93_regua_roteiro_revisao.py"), _mod("ext", "extrator_deterministico.py"), _mod("m92", "92_regua_roteiro_v2.py")
FAM, REGUAS = m93.familias(ex)
SETE = m93.SETE
prep = lambda t, c=None: {"criador": c, "texto": t, "F": ex.extrair(t), "ws": ex.norm(t).split()}


def reais():
    out = []
    for arq, part in (("transcriptions.json", "visto"), ("holdout.json", "nv"), ("reserva2.json", "nv"), ("reserva3.json", "nv")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            out += [{**prep(v["transcription"].strip(), c), "part": part} for v in vs if c in SETE and v["transcription"].strip()]
    return out


R = reais()
NV, VIS = [d for d in R if d["part"] == "nv"], [d for d in R if d["part"] == "visto"]
FAMS = sorted(set(REGUAS[V2]) | set(REGUAS[NUNCA]))
AJ, Y = m93.ajustar(FAM, FAMS, NV)
ESC = {}
for f in FAMS:
    t, z, ztr = AJ[f]
    D = m93.distancias(REGUAS[V2].get(f) or REGUAS[NUNCA].get(f), ztr, Y, z(np.vstack([t(d) for d in VIS])))
    ESC[f] = float(np.median([D[i, m93.IDX[d["criador"]]] for i, d in enumerate(VIS)]))


def _dist(metodo, a, b):
    if metodo == "euclidiana":
        return float(np.linalg.norm(a - b))
    return float(1 - a @ b / ((np.linalg.norm(a) + 1e-12) * (np.linalg.norm(b) + 1e-12)))


def vetores(docs, regua):
    return {f: AJ[f][1](np.vstack([AJ[f][0](d) for d in docs])) for f in REGUAS[regua]}


def centro(docs, regua):
    return {f: v.mean(axis=0) for f, v in vetores(docs, regua).items()}


def D(a, b, regua):
    return sum(_dist(REGUAS[regua][f], a[f], b[f]) / (ESC[f] + 1e-12) for f in REGUAS[regua])


def acerto(docs, regua):
    M = m93.dist_regua(AJ, Y, REGUAS[regua], ESC, docs)
    return [SETE[int(np.argmin(M[i]))] == d["criador"] for i, d in enumerate(docs)]


def roteiros(cond):
    rs = _ler(DADOS / f"temas_teste_roteiros_{cond}_pt.json", {"roteiros": []})["roteiros"]
    return [r for r in rs if r.get("stage") == "done" and (r.get("roteiro") or "").strip()]


GEN = [prep(r["roteiro"], r["criador"]) for r in roteiros("a1_0")]
FUNCAO = None


def palavras_conteudo(t):
    global FUNCAO
    if FUNCAO is None:
        cont = collections.Counter(w for d in NV for w in d["ws"])
        FUNCAO = {w for w, _ in cont.most_common(200)}
    return {w for w in ex.norm(t).split() if len(w) >= 4 and w not in FUNCAO}


def away_towards(docs, regua=V2, neutros=None):
    gen = centro(GEN, regua)
    alvos = {c: centro([d for d in NV if d["criador"] == c], regua) for c in SETE}
    vs = vetores(docs, regua)
    out = []
    for i, d in enumerate(docs):
        x = {f: vs[f][i] for f in vs}
        a = alvos[d["criador"]]
        dga, dxg, dxa = D(gen, a, regua), D(x, gen, regua), D(x, a, regua)
        away = min(dxg, dga) / dga
        tow = max(dga - dxa, 0) / dga
        it = {"away": away, "towards": tow, "estilo": float(np.sqrt(away * tow))}
        if neutros:
            n = palavras_conteudo(neutros[i])
            it["sim"] = len(n & palavras_conteudo(d["texto"])) / max(len(n), 1)
            it["joint"] = it["estilo"] ** (2 / 3) * it["sim"] ** (1 / 3)
            it["joint_igual"] = float(np.sqrt(it["estilo"] * it["sim"]))
        out.append(it)
    if not out:
        return {}
    res = {k: round(float(np.mean([o[k] for o in out])), 3) for k in out[0]}
    # Como no STYLL, que mede o CONJUNTO de posts de cada par de autores (R(P) sobre os 16 posts): o centro dos
    # textos de cada criador contra o centro genérico e o perfil. Um texto sozinho fica longe de qualquer centro,
    # e a medida por texto subestima tudo, inclusive o vídeo real.
    grupo = []
    for c in SETE:
        idx = [i for i, d in enumerate(docs) if d["criador"] == c]
        if not idx:
            continue
        x = {f: vs[f][idx].mean(axis=0) for f in vs}
        a = alvos[c]
        dga = D(gen, a, regua)
        aw, tw = min(D(x, gen, regua), dga) / dga, max(dga - D(x, a, regua), 0) / dga
        grupo.append((aw, tw))
    res["away_grupo"] = round(float(np.mean([g[0] for g in grupo])), 3)
    res["towards_grupo"] = round(float(np.mean([g[1] for g in grupo])), 3)
    res["estilo_grupo"] = round(float(np.mean([np.sqrt(g[0] * g[1]) for g in grupo])), 3)
    return res


# ------------------------------------------------------------------ P33: regras
def perfil_regras(c):
    ds = [d for d in NV if d["criador"] == c]
    r52 = _mod("r52", "52_regua_v3_etapa_a.py")
    n = sum(len(d["ws"]) for d in ds)
    c1 = collections.Counter(w for d in ds for w in d["ws"])
    marcas = {m: 100 * c1[m] / n for m in r52.ORAIS_1 if m not in ("pra", "pro", "isso", "agora", "ja", "la", "aqui", "mesmo", "tambem", "assim")}
    marcas = {m: v for m, v in sorted(marcas.items(), key=lambda kv: -kv[1])[:6] if v > 0.05}
    return {"marcas": marcas, "virgula": float(np.mean([d["F"]["ritmo_densidade_virgula"] for d in ds])),
            "conj": float(np.mean([d["F"]["ritmo_prop_conjuncao"] for d in ds]))}


ACENTO = {"ne": "né", "ai": "aí", "entao": "então", "ta": "tá", "to": "tô", "ce": "cê", "serio": "sério", "vei": "véi"}


def aplicar_regras(texto, p, rng):
    frases = [f for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if f.strip()]
    # 1) frases que começam com conjunção, até a proporção do criador
    alvo = round(p["conj"] * len(frases))
    tem = sum(1 for f in frases if re.match(r"(?i)(e|mas|então|aí|porque|só que|daí) ", f))
    idx = [i for i in range(1, len(frases)) if not re.match(r"(?i)(e|mas|então|aí) ", frases[i])]
    rng.shuffle(idx)
    for i in idx[:max(0, alvo - tem)]:
        frases[i] = rng.choice(["E ", "Então ", "Mas "]) + frases[i][0].lower() + frases[i][1:]
    t = " ".join(frases)
    # 2) vírgulas: tira ou põe antes de "e", "que", "mas" até a densidade do criador
    ws = t.split()
    alvo_v = round(p["virgula"] * len(ws) / 100)
    atual = t.count(",")
    if atual > alvo_v:
        pos = [m.start() for m in re.finditer(",", t)]
        rng.shuffle(pos)
        for k in sorted(pos[:atual - alvo_v], reverse=True):
            t = t[:k] + t[k + 1:]
    else:
        cand = [m.start() for m in re.finditer(r"(?<=[a-zà-ú]) (?=(e|que|mas|porque) )", t)]
        rng.shuffle(cand)
        for k in sorted(cand[:alvo_v - atual], reverse=True):
            t = t[:k] + "," + t[k:]
    # 3) marcas de fala na taxa do criador, em fim de frase ("..., né?") ou depois de vírgula
    n = len(t.split())
    for m, taxa in p["marcas"].items():
        for _ in range(round(taxa * n / 100)):
            fr = [f for f in re.split(r"(?<=[.!?])\s+", t) if f.strip()]
            j = rng.randrange(len(fr))
            w = ACENTO.get(m, m)
            fr[j] = (fr[j][:-1] + f", {w}" + fr[j][-1]) if fr[j][-1] in ".!?" else fr[j] + f", {w}"
            t = " ".join(fr)
    return t


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    res = {"p32": {}, "p33": {}}
    # referências
    # teto: 5 vídeos reais por criador (o mesmo tamanho de grupo dos roteiros: 5 temas), 50 sorteios
    rs_ = random.Random(5)
    amostras = [away_towards([d for c in SETE for d in rs_.sample([v for v in VIS if v["criador"] == c], 5)]) for _ in range(50)]
    res["p32"]["vídeo real (5 por criador, teto)"] = {k: round(float(np.mean([a[k] for a in amostras])), 3) for k in amostras[0]}
    res["p32"]["vídeo real (5 por criador, teto)"]["regua_v2"] = round(100 * np.mean(acerto(VIS, V2)), 1)
    conds = ["a1_0", "a1_1", "a1_base", "a1_marcas2", "a2_base", "a2_numeros", "a2_marcas2", "base", "ficha", "ficha_marcas2",
             "a1_pares", "a1_pares_desc", "a1_desc", "a1_anon", "a1_ficha", "a1_ficha_transc", "a1_temp09", "ficha_temp09",
             "a1_base_camada", "a2_numeros_camada", "ficha_camada"]
    neutros_de = _ler(DADOS / "styll_neutros_pt.json", {}).get("roteiros", {})
    for c in conds:
        rs = roteiros(c)
        if not rs:
            continue
        docs = [prep(r["roteiro"], r["criador"]) for r in rs]
        neu = [neutros_de.get(f"{c}|{r['criador']}|{r['tema_id']}") for r in rs]
        neu = neu if all(neu) else None
        res["p32"][c] = {**away_towards(docs, V2, neu), "regua_v2": round(100 * np.mean(acerto(docs, V2)), 1),
                         "nunca": round(100 * np.mean(acerto(docs, NUNCA)), 1), "n": len(docs)}
    # P33
    rng = random.Random(28)
    perf = {c: perfil_regras(c) for c in SETE}
    antes = GEN
    depois = [prep(aplicar_regras(d["texto"], perf[d["criador"]], rng), d["criador"]) for d in GEN]
    fam_acerto = {}
    for nome, docs in (("genérico (a1_0)", antes), ("genérico + regras", depois)):
        linha = {"regua_v2": round(100 * np.mean(acerto(docs, V2)), 1), "nunca": round(100 * np.mean(acerto(docs, NUNCA)), 1)}
        for f in REGUAS[V2]:
            M = m93.dist_regua(AJ, Y, {f: REGUAS[V2][f]}, ESC, docs)
            linha[f] = round(100 * np.mean([SETE[int(np.argmin(M[i]))] == d["criador"] for i, d in enumerate(docs)]), 1)
        linha.update({k: v for k, v in away_towards(docs).items()})
        fam_acerto[nome] = linha
    res["p33"] = {"perfil_usado": {c: {"marcas": {k: round(v, 2) for k, v in p["marcas"].items()}, "virgula": round(p["virgula"], 2),
                                       "conj": round(p["conj"], 3)} for c, p in perf.items()},
                  "resultado": fam_acerto, "exemplo": {"antes": antes[0]["texto"][:600], "depois": depois[0]["texto"][:700]}}
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("P32 (régua v2):")
    for c, v in res["p32"].items():
        print(f"  {c:32s} " + " ".join(f"{k}={v[k]}" for k in v))
    print("P33:")
    for c, v in fam_acerto.items():
        print(f"  {c:20s} " + " ".join(f"{k}={v[k]}" for k in v))
    print(f"gravado em {SAIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
