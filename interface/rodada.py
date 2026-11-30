"""Rodada final, só leitura (28/11): os roteiros da rodada de avaliação como foram gravados, sem gerar nada.

Fontes (experimentos/dados/):
  rodada_final_roteiros_{padrao,generico,sem_lista}_a{1..10}_pt.json   texto, tempo, chamadas, tokens, custo
  134_itens_rodada_final_pt.json                                        régua (acerto, distâncias aos 7), juiz, palavras
  rodada_final_pesquisa_6temas_pt.json                                  pesquisa fixa de cada tema (A2 e A3)
Nada é recalculado aqui além de ordenar as distâncias gravadas e da diferença entre o 1º e o 2º colocado.
"""
from __future__ import annotations

import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from interface import autoidentificacao

DADOS = Path(__file__).resolve().parent.parent / "experimentos" / "dados"

# condição: (arquivo, arquitetura no arquivo, grupo no 134, rótulo da monografia)
CONDICOES = [
    ("A1", "padrao", "A1", "A1", "A1: LLM em modo few-shot"),
    ("A2", "padrao", "A2", "A2", "A2: agente único"),
    ("A3", "padrao", "A3", "A3", "A3: sistema multiagente com supervisor"),
    ("generico", "generico", "A1", "Genérico", "Roteiro genérico"),
    ("sem_lista", "sem_lista", "A1", "A1 sem lista", "A1 sem a lista"),
]
ORDEM_TEMAS = ["frango", "horario_verao", "lentilha", "cartao_credito", "emoji", "curriculo"]
ORDEM_CRIADORES = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut",
                   "ManualDoMundo", "VoceSabia"]


def _ler(nome: str):
    return json.loads((DADOS / nome).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _base() -> dict:
    itens = {(x["grupo"], x["criador"], x["tema"], x["amostra"]): x for x in _ler("134_itens_rodada_final_pt.json")}
    roteiros, temas = {}, {}
    for cod, arq_cond, arq, grupo, _ in CONDICOES:
        for n in range(1, 11):
            for r in _ler(f"rodada_final_roteiros_{arq_cond}_a{n}_pt.json")["roteiros"]:
                if r.get("arq") != arq:
                    continue
                temas[r["tema_id"]] = r["tema"]
                roteiros[(cod, r["criador"], r["tema_id"], r["amostra"])] = r
    pesquisas = _ler("rodada_final_pesquisa_6temas_pt.json")
    return {"itens": itens, "roteiros": roteiros, "temas": temas, "pesquisas": pesquisas}


def _grupo(cod: str) -> str:
    return next(c[3] for c in CONDICOES if c[0] == cod)


def indice() -> dict:
    b = _base()
    validos = defaultdict(int)
    for (cod, cr, tema, am), r in b["roteiros"].items():
        if (_grupo(cod), cr, tema, am) in b["itens"]:
            validos[cod] += 1
    return {
        "temas": [{"id": t, "tema": b["temas"][t]} for t in ORDEM_TEMAS if t in b["temas"]],
        "criadores": ORDEM_CRIADORES,
        "condicoes": [{"id": c[0], "rotulo": c[4], "avaliados": validos[c[0]]} for c in CONDICOES],
        "amostras": 10,
        "avaliados": sum(validos.values()),
        "gerados": len(b["roteiros"]),
    }


def tabela() -> list[dict]:
    """Acerto da régua por condição e criador, nos itens avaliados (o mesmo recorte da tabela de resultados)."""
    b = _base()
    out = []
    for cod, *_r, rotulo in CONDICOES:
        g = _grupo(cod)
        por = {}
        for cr in ORDEM_CRIADORES:
            xs = [x for (gg, c, _t, _a), x in b["itens"].items() if gg == g and c == cr]
            # unidade da tabela da monografia: par criador × tema (média dos temas, cada um com as suas amostras)
            temas = defaultdict(list)
            for x in xs:
                temas[x["tema"]].append(bool(x["regua"]))
            pct = 100 * sum(sum(v) / len(v) for v in temas.values()) / len(temas) if temas else 0.0
            por[cr] = {"acertos": sum(bool(x["regua"]) for x in xs), "n": len(xs), "pct": pct}
        todos = [x for (gg, *_), x in b["itens"].items() if gg == g]
        juiz = [x["juiz"] for x in todos if x.get("juiz") is not None]
        out.append({"condicao": cod, "rotulo": rotulo, "por_criador": por,
                    "juiz_media": sum(juiz) / len(juiz) if juiz else None, "n": len(todos)})
    return out


def item(cod: str, criador: str, tema: str, amostra: int) -> dict | None:
    b = _base()
    r = b["roteiros"].get((cod, criador, tema, amostra))
    if r is None:
        return None
    av = b["itens"].get((_grupo(cod), criador, tema, amostra))
    regua = None
    if av:
        ordem = sorted(av["dist_7"].items(), key=lambda kv: kv[1])
        regua = {"acertou": bool(av["regua"]), "atribuido": av["atribuido"], "posicao": av["posicao"],
                 "distancias": [{"criador": c, "distancia": d} for c, d in ordem],
                 "margem": ordem[1][1] - ordem[0][1]}
    # exibição: a apresentação em nome da pessoa não aparece; o texto gravado (e avaliado) não é alterado
    texto, trocas = autoidentificacao.mascarar_pessoa(r.get("roteiro", ""), ORDEM_CRIADORES)
    return {
        "mascarado": bool(trocas),
        "condicao": cod, "rotulo": next(c[4] for c in CONDICOES if c[0] == cod), "criador": criador,
        "tema_id": tema, "tema": r["tema"], "amostra": amostra, "roteiro": texto,
        "avaliado": av is not None, "regua": regua,
        "juiz": None if not av or av.get("juiz") is None else {"nota": av["juiz"], "justificativa": av.get("justificativa", "")},
        "palavras": av["palavras"] if av else len((r.get("roteiro") or "").split()),
        "copia_ok": av.get("copia_ok") if av else None,
        "execucao": {"segundos": r.get("segundos"), "chamadas": r.get("chamadas"), "tokens_entrada": r.get("tokens_prompt"),
                     "tokens_saida": r.get("tokens_saida"), "custo_usd": r.get("custo_usd"),
                     "provedores": r.get("provedores") or {}, "temperatura": r.get("temperatura"), "etapa": r.get("stage")},
        "ficha": r.get("ficha") or "",
        "pesquisa": (b["pesquisas"].get(tema) or {}).get("pesquisa", "") if cod in ("A2", "A3") else "",
    }
