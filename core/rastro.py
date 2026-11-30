"""Rastreabilidade: o caminho que cada arquitetura percorreu numa geração (19/10).

Decisão da reunião de 19/10: a diferença entre A1, A2 e A3 vai ser explicada pelo caminho de
cada uma (o que buscou, que contexto passou adiante, o que decidiu), pelo custo e pela perda de
contexto. Este módulo grava esse caminho em `metrics.rastro`, uma lista de eventos em ordem,
que vai junto da sessão para o JSON da geração (e para a interface).

Tipos de evento:
  modelo      uma chamada ao LLM: etapa, modelo, tokens de entrada (o tamanho do contexto que o
              modelo viu) e de saída, tempo, custo e as ferramentas que ele pediu
  ferramenta  uma ferramenta executada: nome, o que foi pedido (busca ou criador), tamanho do que
              voltou e quantos links
  etapa       o que uma etapa recebeu e o que entregou adiante, em caracteres, com o começo do
              texto entregue (é o que mostra a perda de contexto na A3, em que cada especialista
              só vê o que o anterior entregou)
  decisao     uma decisão de rota do supervisor da A3 (a proposta e a que valeu)

Na A1 o caminho é uma chamada só; na A2, um contexto que cresce; na A3, contextos separados
ligados pelas entregas. `resumo()` condensa o caminho por etapa para comparar as três.
"""
from __future__ import annotations

import time

TRECHO = 240  # caracteres do começo de cada entrega guardados no rastro


def registrar(metrics, tipo: str, etapa: str, **dados) -> None:
    rastro = metrics.rastro
    if not rastro:
        metrics.rastro_t0 = time.time()
    ev = {"n": len(rastro) + 1, "t_s": round(time.time() - (metrics.rastro_t0 or time.time()), 2),
          "tipo": tipo, "etapa": etapa or "-"}
    ev.update({k: v for k, v in dados.items() if v is not None})
    rastro.append(ev)


def entrega(metrics, etapa: str, recebeu: dict[str, str | int] | None = None, entregou: str = "",
            o_que: str = "") -> None:
    """Evento de etapa: tamanhos do que entrou (texto ou número de caracteres) e do que saiu."""
    tam = {k: (v if isinstance(v, int) else len(v or "")) for k, v in (recebeu or {}).items()}
    registrar(metrics, "etapa", etapa, o_que=o_que or None, recebeu_chars=tam or None,
              entregou_chars=len(entregou or ""), entregou_inicio=(entregou or "")[:TRECHO])


def resumo(metrics) -> dict:
    """Por etapa: chamadas, maior contexto visto, tokens de saída, ferramentas e o que foi entregue."""
    por: dict[str, dict] = {}
    for ev in getattr(metrics, "rastro", None) or []:
        e = por.setdefault(ev["etapa"], {"chamadas": 0, "maior_contexto_tokens": 0, "saida_tokens": 0,
                                         "ferramentas": {}, "entregou_chars": 0})
        if ev["tipo"] == "modelo":
            e["chamadas"] += 1
            e["maior_contexto_tokens"] = max(e["maior_contexto_tokens"], ev.get("entrada_tokens", 0))
            e["saida_tokens"] += ev.get("saida_tokens", 0)
        elif ev["tipo"] == "ferramenta":
            e["ferramentas"][ev["nome"]] = e["ferramentas"].get(ev["nome"], 0) + 1
        elif ev["tipo"] == "etapa":
            e["entregou_chars"] = ev.get("entregou_chars", 0)
    return por
