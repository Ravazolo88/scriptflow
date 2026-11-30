"""Teto de gasto da interface.

Toda chamada paga que parte da interface (geração e avaliação) passa por aqui:
`exigir()` antes, `registrar()` depois. O teto vem de TETO_INTERFACE_USD (padrão
US$ 0,85, o combinado para desenvolvimento e testes em 04/10) e o acumulado fica
em results/gasto_interface.json, fora do git.

O Tavily não entra na conta em dólar; as buscas aparecem nas métricas de cada execução.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

ARQ = Path(__file__).resolve().parent.parent / "results" / "gasto_interface.json"
_trava = threading.Lock()


class TetoAtingido(RuntimeError):
    pass


def teto() -> float:
    return float(os.getenv("TETO_INTERFACE_USD", "0.85"))


def gasto() -> dict:
    with _trava:
        d = json.loads(ARQ.read_text(encoding="utf-8")) if ARQ.exists() else {}
    d.setdefault("total_usd", 0.0)
    d.setdefault("por_tipo", {})
    d["teto_usd"] = teto()
    return d


def exigir() -> None:
    g = gasto()
    if g["total_usd"] >= g["teto_usd"]:
        raise TetoAtingido(f"Limite de gasto da interface atingido: US$ {g['total_usd']:.4f} de "
                           f"US$ {g['teto_usd']:.2f}. Aumente TETO_INTERFACE_USD para continuar.")


def registrar(valor: float, tipo: str) -> None:
    if valor <= 0:
        return
    with _trava:
        d = json.loads(ARQ.read_text(encoding="utf-8")) if ARQ.exists() else {"total_usd": 0.0, "por_tipo": {}}
        d["total_usd"] = d.get("total_usd", 0.0) + valor
        d.setdefault("por_tipo", {})[tipo] = d["por_tipo"].get(tipo, 0.0) + valor
        ARQ.parent.mkdir(exist_ok=True)
        ARQ.write_text(json.dumps(d, indent=2), encoding="utf-8")
