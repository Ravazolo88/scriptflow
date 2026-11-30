"""P39 (28/10): aderência ao próprio criador. Sem API.

A régua v2 responde "qual dos 7 criadores é este texto?", e criadores do mesmo nicho se confundem entre si. Aqui o
roteiro é comparado só com o criador pedido, usando os vídeos reais dele como referência:
  ACERTO NORMALIZADO   acerto da régua v2 dividido pelo acerto dos vídeos reais (os 12 que o gerador leu, por
                       criador). Mesma ideia da acurácia normalizada de Park et al. (2024, arXiv 2411.10109), que
                       divide o acerto do agente pela consistência da própria pessoa.
  ADERÊNCIA RELATIVA   distância do roteiro ao perfil do próprio criador (soma das famílias da régua v2,
                       normalizadas como no 112), comparada com a dos vídeos reais dele: fração dos vídeos reais
                       que ficam tão longe ou mais longe do perfil. Vídeo real típico = 0,5.
  DENTRO DA FAIXA      roteiro tão perto do perfil quanto 90% dos vídeos reais do criador.
  POSIÇÃO              lugar do criador pedido entre os 7 (1 = mais perto); "entre os 2" = 1º ou 2º.
  ERRO VIZINHO         quando erra, se o criador apontado é um com quem os vídeos reais também se confundem.
Vídeo real: cada vídeo é comparado com os outros 11 do mesmo criador (deixa um de fora).

Uso (venv de experimentos): python experimentos/114_aderencia_proprio_criador.py
Saída: dados/aderencia_proprio_criador_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import json
import pathlib
import sys

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
SAIDA = AQUI / "dados" / "aderencia_proprio_criador_pt.json"


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


m = _mod("m112", "112_away_towards_regras.py")
SETE, IDX, V2 = m.SETE, m.m93.IDX, m.V2
CONDS = {"genérico, sem exemplos (a1_0, piso)": "a1_0", "A1 (a1_base)": "a1_base", "A2 (a2_numeros)": "a2_numeros",
         "A3 (ficha)": "ficha"}


def matriz(docs):
    return m.m93.dist_regua(m.AJ, m.Y, m.REGUAS[V2], m.ESC, docs)


MR = matriz(m.VIS)
PROPRIA = {c: np.array([MR[i, IDX[c]] for i, d in enumerate(m.VIS) if d["criador"] == c]) for c in SETE}
P90 = {c: float(np.percentile(v, 90)) for c, v in PROPRIA.items()}

# confusões dos vídeos reais: para onde cada criador é atribuído quando a régua erra
CONF = {c: collections.Counter() for c in SETE}
for i, d in enumerate(m.VIS):
    CONF[d["criador"]][SETE[int(np.argmin(MR[i]))]] += 1
VIZINHOS = {c: {o for o, n in CONF[c].items() if o != c and n > 0} for c in SETE}


def medir(docs, M, real=False):
    linhas = []
    for i, d in enumerate(docs):
        c = d["criador"]
        dist = M[i, IDX[c]]
        ref = PROPRIA[c]
        if real:  # deixa o próprio vídeo de fora
            k = int(np.argmin(np.abs(ref - dist)))
            ref = np.delete(ref, k)
        ordem = list(np.argsort(M[i]))
        pos = ordem.index(IDX[c]) + 1
        ap = SETE[ordem[0]]
        linhas.append({"criador": c, "acerto": ap == c, "rel": float(np.mean(ref >= dist)),
                       "dentro": dist <= float(np.percentile(ref, 90)), "pos": pos,
                       "erro": None if ap == c else ap, "vizinho": None if ap == c else ap in VIZINHOS[c]})
    return linhas


def resumo(linhas, teto=None):
    erros = [l for l in linhas if l["erro"]]
    r = {"n": len(linhas), "regua_v2": round(100 * np.mean([l["acerto"] for l in linhas]), 1),
         "aderencia_relativa": round(float(np.median([l["rel"] for l in linhas])), 2),
         "dentro_da_faixa": round(100 * np.mean([l["dentro"] for l in linhas]), 1),
         "posicao_media": round(float(np.mean([l["pos"] for l in linhas])), 2),
         "entre_os_2": round(100 * np.mean([l["pos"] <= 2 for l in linhas]), 1),
         "erro_vizinho": round(100 * np.mean([l["vizinho"] for l in erros]), 1) if erros else None}
    if teto:
        r["acerto_normalizado"] = round(r["regua_v2"] / teto, 2)
    return r


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    real = medir(m.VIS, MR, real=True)
    teto = resumo(real)["regua_v2"]
    res = {"teto_regua_v2": teto, "confusoes_reais": {c: dict(CONF[c]) for c in SETE}, "geral": {}, "por_criador": {}}
    res["geral"]["vídeo real (12 por criador, teto)"] = resumo(real, teto)
    por = {"vídeo real": real}
    for nome, cond in CONDS.items():
        rs = m.roteiros(cond)
        docs = [m.prep(r["roteiro"], r["criador"]) for r in rs]
        ls = medir(docs, matriz(docs))
        res["geral"][nome] = resumo(ls, teto)
        por[nome] = ls
    for c in SETE:
        res["por_criador"][c] = {n: resumo([l for l in ls if l["criador"] == c]) for n, ls in por.items()}
        for n, ls in por.items():
            res["por_criador"][c][n]["apontado_no_erro"] = dict(collections.Counter(l["erro"] for l in ls if l["criador"] == c and l["erro"]))
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"teto (vídeo real na régua v2): {teto}%")
    for n, v in res["geral"].items():
        print(f"  {n:38s} " + " ".join(f"{k}={v[k]}" for k in v))
    print("confusões dos vídeos reais:")
    for c in SETE:
        print(f"  {c:16s} {dict(CONF[c])}")
    print("por criador (dentro da faixa % | aderência relativa | régua %):")
    for c in SETE:
        print(f"  {c:16s} " + " | ".join(f"{n.split(' (')[0]}: {v['dentro_da_faixa']}/{v['aderencia_relativa']}/{v['regua_v2']}"
                                         for n, v in res["por_criador"][c].items()))
    print(f"gravado em dados/{SAIDA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
