"""As marcas da taxonomia por dentro (14/10): onde ajudam, se foram seguidas e qual peça ajuda. Sem API.

Pergunta de 09/10: com o juiz GPT, o prompt atual (C0a) teve 5,9 e o prompt com marcas (C2), 5,5. Os juízes
rigorosos (Sonnet, DeepSeek, Nemotron) depois deram nota maior com marcas, mas o ganho é pequeno. Aqui:

  dimensoes   as notas por dimensão que os juízes já deram (abertura, ritmo, tratamento do público, expressões,
              estrutura), C0a × C2 nos 70 temas, por juiz e por criador. Onde as marcas ajudam e onde atrapalham
  obediencia  o cartão do criador mostra faixas (10º ao 90º percentil do corpus). Pelo extrator determinístico,
              quantos traços de cada roteiro caem dentro da faixa do criador pedido: os traços MOSTRADOS no cartão
              (tamanho, palavras por frase, frases curtas e longas, endereçamento, automenção) e os SELADOS, que
              nunca entraram no prompt (tamanho das palavras, vírgulas, palavras por vírgula, frase que começa com
              conjunção). Vídeos reais da reserva dão o teto. E se seguir a faixa acompanha a nota do Sonnet
  atrator     atribuição entre os 7 criadores pelo extrator (ritmo + palavras funcionais, perfil médio mais próximo):
              com marcas, os roteiros ainda vão para o Drauzio?
  ablacao     (P1) as condições do piloto de 07/10 julgadas pelo Sonnet (script 87, grupo piloto), nos 24 temas
              (3 criadores × 8): C0b e C0c medem o ruído do mesmo prompt; C1 tags; C2 tags + cartão; C3 saída sem
              tags; C4 + sinal; C5 + regra de registro (C5b, C5c repetições); C6 só as bordas marcadas.
              14/10: C7 (C2 com a saída sem tags) e C8 (C7 + expressões do criador), nos 70 temas

Uso (venv de experimentos): python experimentos/88_marcas_dimensoes_obediencia.py
Saída: dados/marcas_dimensoes_obediencia_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import json
import pathlib
import sys

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
# 15/10: ROTEIROS_PILOTO aponta para outra rodada (ex.: a do DeepSeek). Aí só obediência e atrator rodam, porque
# as notas dos juízes de 14/10 são dos roteiros do gpt-4.1-mini.
import os
ROTEIROS = os.getenv("ROTEIROS_PILOTO", "piloto_tags_roteiros_pt.json")
OUTRA_RODADA = ROTEIROS != "piloto_tags_roteiros_pt.json"
SAIDA = DADOS / ("marcas_dimensoes_obediencia_pt.json" if not OUTRA_RODADA else "obediencia_" + ROTEIROS)
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
DIMS = ["abertura", "ritmo", "tratamento_publico", "expressoes", "estrutura", "nota_geral"]
MOSTRADOS = ["tamanho", "ritmo_pal_sentenca", "ritmo_prop_curta", "ritmo_prop_longa", "enderecamento", "automencao"]
SELADOS = ["ritmo_tam_palavra", "ritmo_densidade_virgula", "ritmo_pal_por_virgula", "ritmo_prop_conjuncao"]
CONDS = ["C0a", "C0b", "C0c", "C1", "C2", "C3", "C4", "C5", "C5b", "C5c", "C6", "C7", "C8"]


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def r2(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 2)


def notas_dos_juizes() -> dict:
    """{juiz: {(cond, criador, video): {dim: média das repetições}}}"""
    brutas = collections.defaultdict(lambda: collections.defaultdict(list))

    def por(juiz, cond, c, v, d):
        if isinstance(d, dict) and "nota_geral" in d:
            brutas[juiz][(cond, c, v)].append(d)
    for nome, arq in (("Sonnet 5.5", "juiz_claude_sonnet_pt.json"), ("DeepSeek V4.1 Flash", "juiz_deepseek-v4_1-flash_pt.json")):
        for k, d in _ler(DADOS / arq, {}).items():
            p = k.split("|")
            if len(p) == 4:
                por(nome, p[1], p[2], p[3], d)
    for k, d in _ler(DADOS / "juizes_openrouter_marcas_pt.json", {}).items():
        p = k.split("|")
        if len(p) == 4:
            por("Nemotron 3 Ultra" if p[0].startswith("nvidia") else "dots 3", p[1], p[2], p[3], d)
    for k, d in _ler(DADOS / "similaridade_cego_pt.json", {}).items():
        p = k.split("|")
        if len(p) == 4 and p[0] == "sim":
            por("gpt-4.1-mini", p[1], p[2], p[3], d)
    out = {}
    for j, itens in brutas.items():
        out[j] = {ch: {dm: float(np.mean([float(x.get(dm, np.nan)) for x in ds])) for dm in DIMS} for ch, ds in itens.items()}
    return out


def comparar(N: dict, a: str, b: str, filtro=lambda c: True) -> dict:
    """b contra a, pareado por (criador, vídeo), em cada dimensão."""
    pares = [(N[(a, c, v)], N[(b, c, v)]) for (cd, c, v) in N if cd == a and (b, c, v) in N and filtro(c)]
    out = {"pares": len(pares)}
    for dm in DIMS:
        xs = [(x[dm], y[dm]) for x, y in pares if not (np.isnan(x[dm]) or np.isnan(y[dm]))]
        if xs:
            out[dm] = {a: r2(np.mean([x for x, _ in xs])), b: r2(np.mean([y for _, y in xs])),
                       "dif": r2(np.mean([y - x for x, y in xs])),
                       "melhor": sum(y > x for x, y in xs), "pior": sum(y < x for x, y in xs)}
    return out


def main() -> int:
    ex = _mod("ext", "extrator_deterministico.py")
    N = {} if OUTRA_RODADA else notas_dos_juizes()
    res = {}

    # ---------------------------------------------------------------- dimensoes ---
    res["dimensoes"] = {j: comparar(n, "C0a", "C2") for j, n in N.items()}
    res["dimensoes_por_criador"] = {j: {c: {dm: comparar(N[j], "C0a", "C2", lambda x, c=c: x == c).get(dm, {}).get("dif")
                                            for dm in DIMS} for c in SETE}
                                    for j in ("Sonnet 5.5", "DeepSeek V4.1 Flash", "Nemotron 3 Ultra") if j in N}

    # --------------------------------------------------------------- obediencia ---
    corpus = _ler(RAIZ / "corpus" / "pt" / "transcriptions.json", {})
    reserva = {}
    for arq in ("holdout.json", "reserva2.json"):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            reserva.setdefault(c, []).extend(v["transcription"].strip() for v in vs if v["transcription"].strip())

    def feats(t):
        f = ex.extrair(t)
        f["tamanho"] = float(len(t.split()))
        return f
    Fc = {c: [feats(v["transcription"]) for v in corpus.get(c, []) if v["transcription"].strip()] for c in SETE}
    faixa = {c: {k: (np.percentile([f[k] for f in Fc[c]], 10), np.percentile([f[k] for f in Fc[c]], 90))
                 for k in MOSTRADOS + SELADOS} for c in SETE}

    def dentro(f, c, ks):
        return float(np.mean([faixa[c][k][0] <= f[k] <= faixa[c][k][1] for k in ks]))
    rot = [r for r in _ler(DADOS / ROTEIROS, {"roteiros": []})["roteiros"]
           if r.get("stage") == "done" and r.get("roteiro_limpo")]
    G = [(r["condicao"].replace("piloto_", ""), r["criador"], r["video"], feats(r["roteiro_limpo"])) for r in rot]
    R = [("real", c, str(i), feats(t)) for c in SETE for i, t in enumerate(reserva.get(c, []))]
    ob = {}
    for cond in ["real"] + CONDS:
        xs = [(c, f) for cd, c, _, f in R + G if cd == cond]
        if not xs:
            continue
        ob[cond] = {"n": len(xs), "mostrados_dentro_pct": r2(100 * np.mean([dentro(f, c, MOSTRADOS) for c, f in xs])),
                    "selados_dentro_pct": r2(100 * np.mean([dentro(f, c, SELADOS) for c, f in xs])),
                    "por_traco_pct": {k: r2(100 * np.mean([faixa[c][k][0] <= f[k] <= faixa[c][k][1] for c, f in xs]))
                                      for k in MOSTRADOS + SELADOS}}
    res["obediencia"] = ob
    # mesmos 24 temas do piloto, para as condições compararem com a mesma base
    temas24 = {(c, v) for cd, c, v, _ in G if cd == "C1"}
    res["obediencia_24_temas"] = {cond: {"mostrados_dentro_pct": r2(100 * np.mean([dentro(f, c, MOSTRADOS) for cd, c, v, f in G if cd == cond and (c, v) in temas24])),
                                         "selados_dentro_pct": r2(100 * np.mean([dentro(f, c, SELADOS) for cd, c, v, f in G if cd == cond and (c, v) in temas24]))}
                                  for cond in CONDS if any(cd == cond and (c, v) in temas24 for cd, c, v, _ in G)}
    # seguir a faixa acompanha a nota do Sonnet? (C0a e C2, 140 roteiros)
    if "Sonnet 5.5" in N:
        xs, ys = [], []
        for cd, c, v, f in G:
            if cd in ("C0a", "C2") and (cd, c, v) in N["Sonnet 5.5"]:
                xs.append(dentro(f, c, MOSTRADOS))
                ys.append(N["Sonnet 5.5"][(cd, c, v)]["nota_geral"])
        res["obediencia_x_nota_sonnet"] = {"n": len(xs), "correlacao": r2(np.corrcoef(xs, ys)[0, 1])}

    # ------------------------------------------------------------------ atrator ---
    fam = ["ritmo", "mfw"]
    Xc = {g: np.array([ex.vetor(f, g) for c in SETE for f in Fc[c]]) for g in fam}
    mu = {g: Xc[g].mean(axis=0) for g in fam}
    sd = {g: Xc[g].std(axis=0) for g in fam}
    ok = {g: sd[g] > 1e-9 for g in fam}
    z = {g: (lambda f, g=g: (np.array(ex.vetor(f, g))[ok[g]] - mu[g][ok[g]]) / sd[g][ok[g]]) for g in fam}
    cen = {c: {g: np.mean([z[g](f) for f in Fc[c]], axis=0) for g in fam} for c in SETE}
    escala = {g: float(np.median([np.linalg.norm(z[g](f) - cen[c][g]) for c in SETE for f in Fc[c]])) for g in fam}

    def atribui(f):
        return min(SETE, key=lambda c: sum(np.linalg.norm(z[g](f) - cen[c][g]) / escala[g] for g in fam))
    at = {}
    for cond in ["real"] + CONDS:
        xs = [(c, atribui(f)) for cd, c, _, f in R + G if cd == cond]
        if not xs:
            continue
        fora_drauzio = [(c, a) for c, a in xs if c != "DrauzioVarella"]
        at[cond] = {"n": len(xs), "acerto_pct": r2(100 * np.mean([c == a for c, a in xs])),
                    "outros_criadores_para_o_drauzio_pct": r2(100 * np.mean([a == "DrauzioVarella" for _, a in fora_drauzio])) if fora_drauzio else None,
                    "destino": dict(collections.Counter(a for _, a in xs).most_common())}
    res["atrator"] = at
    at24 = {}
    for cond in CONDS:
        xs = [(c, atribui(f)) for cd, c, v, f in G if cd == cond and (c, v) in temas24]
        fora = [a for c, a in xs if c != "DrauzioVarella"]
        if xs:
            at24[cond] = {"n": len(xs), "acerto_pct": r2(100 * np.mean([c == a for c, a in xs])),
                          "outros_para_o_drauzio_pct": r2(100 * np.mean([a == "DrauzioVarella" for a in fora]))}
    res["atrator_24_temas"] = at24

    # ------------------------------------------------------------------ ablacao ---
    if "Sonnet 5.5" in N:
        S = N["Sonnet 5.5"]
        ab = {}
        for cond in CONDS[1:]:
            cmp_ = comparar({k: v for k, v in S.items() if (k[1], k[2]) in temas24}, "C0a", cond)
            if cmp_["pares"]:
                ab[cond] = cmp_
        res["ablacao_sonnet_24_temas"] = ab
        # 14/10: as versões novas nos 70 temas (7 criadores), contra o prompt atual e contra C2
        v70 = {}
        for x, y in (("C0a", "C2"), ("C0a", "C7"), ("C2", "C7"), ("C7", "C8"), ("C0a", "C8")):
            cmp_ = comparar(S, x, y)
            if cmp_["pares"]:
                cmp_["nota_geral_por_criador"] = {c: comparar(S, x, y, lambda z, c=c: z == c).get("nota_geral", {}).get("dif") for c in SETE}
                v70[f"{x}->{y}"] = cmp_
        res["versoes_sonnet_70_temas"] = v70
        res["ablacao_sonnet_por_criador"] = {cond: {c: comparar({k: v for k, v in S.items() if (k[1], k[2]) in temas24}, "C0a", cond,
                                                                  lambda x, c=c: x == c).get("nota_geral", {}).get("dif")
                                                    for c in ("CienciaTodoDia", "DrauzioVarella", "ManualDoMundo")}
                                             for cond in ab}

    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    # resumo na tela
    print("== notas por dimensão, C0a -> C2 (diferença; temas melhor/pior)")
    for j, d in res["dimensoes"].items():
        print(f"  {j:22s}", "  ".join(f"{dm[:6]} {d[dm]['dif']:+.2f} ({d[dm]['melhor']}/{d[dm]['pior']})" for dm in DIMS if dm in d))
    print("== obediência (% de traços dentro da faixa do criador): mostrados | selados")
    for cond, d in ob.items():
        print(f"  {cond:5s} n={d['n']:3d}  {d['mostrados_dentro_pct']:5.1f} | {d['selados_dentro_pct']:5.1f}")
    print("== obediência × nota do Sonnet:", res.get("obediencia_x_nota_sonnet"))
    print("== atrator: acerto % | outros criadores atribuídos ao Drauzio %")
    for cond, d in at.items():
        print(f"  {cond:5s} n={d['n']:3d}  {d['acerto_pct']:5.1f} | {d['outros_criadores_para_o_drauzio_pct']}")
    print("== 24 temas do piloto (3 criadores): obediência mostrados | selados || atrator acerto | outros para o Drauzio")
    for cond in CONDS:
        o, a = res["obediencia_24_temas"].get(cond), at24.get(cond)
        if o and a:
            print(f"  {cond:4s}  {o['mostrados_dentro_pct']:5.1f} | {o['selados_dentro_pct']:5.1f} || {a['acerto_pct']:5.1f} | {a['outros_para_o_drauzio_pct']}")
    if res.get("ablacao_sonnet_24_temas"):
        print("== ablação (Sonnet, 24 temas): condição contra C0a, nota geral")
        for cond, d in res["ablacao_sonnet_24_temas"].items():
            g = d.get("nota_geral", {})
            print(f"  {cond:4s} pares={d['pares']:2d}  {g.get('C0a')} -> {g.get(cond)}  dif {g.get('dif')}  melhor {g.get('melhor')} pior {g.get('pior')}")
    for k, d in res.get("versoes_sonnet_70_temas", {}).items():
        g = d.get("nota_geral", {})
        x, y = k.split("->")
        print(f"== {k} (Sonnet, {d['pares']} temas): {g.get(x)} -> {g.get(y)}  dif {g.get('dif')}  melhor {g.get('melhor')} pior {g.get('pior')}"
              f"  | expressões {d.get('expressoes', {}).get('dif')}  | por criador {d['nota_geral_por_criador']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
