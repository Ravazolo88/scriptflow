"""Provedores de modelo: o único lugar que decide de onde vem cada modelo (19/10).

Antes, cada parte do sistema montava o próprio cliente: a geração em `core/llm.py`, a busca
em `core/tools.py` e os painéis de avaliação em `interface/avaliacao.py`, este último preso à
OpenAI. Agora todos pedem o cliente aqui, e trocar o provedor de um modelo é só configuração:

  nome sem "/"        OpenAI (ex.: gpt-6-luna, gpt-4.1-mini)
  nome com "/"        OpenRouter (ex.: deepseek/deepseek-v4.1-flash, openai/gpt-6-luna)

Para passar o luna da OpenAI para o OpenRouter, por exemplo: `MODELO_LUNA=openai/gpt-6-luna`
no `.env` (lido em `interface/avaliacao.py`). O resto do sistema não muda.

Regras que valem para qualquer provedor:
  - modelos da Anthropic nunca são chamados por API neste projeto (nem pelo OpenRouter): o
    Claude só entra pelo `claude -p`, com autorização. `provedor()` recusa o nome;
  - pelo OpenRouter, a chamada pede o custo cobrado de volta (usage.cost) e segue a regra de
    roteamento de `core/config.py` (OPENROUTER_PROVEDOR, o mais barato por padrão);
  - a trava do checkpoint do gerador continua em `core/llm.py`, que confere a resposta.
"""
from __future__ import annotations

from core import observability as obs
from core.config import OPENROUTER_BASE, OPENROUTER_PROVEDOR, get_key

# provedor -> (endereço da API, variável da chave); None = endereço padrão da OpenAI
PROVEDORES = {
    "openai": (None, "OPENAI_API_KEY"),
    "openrouter": (OPENROUTER_BASE, "OPENROUTER_API_KEY"),
}

_clientes: dict[tuple[str, bool], object] = {}
_trava = __import__("threading").Lock()


def provedor(modelo: str) -> str:
    """Provedor de um modelo pelo nome. Recusa modelos da Anthropic."""
    m = (modelo or "").strip().lower()
    if m.startswith(("anthropic/", "claude")) or "/claude" in m:
        raise ValueError(f"{modelo}: modelos da Anthropic não são chamados por API neste projeto "
                         "(só pelo claude -p, com autorização).")
    return "openrouter" if "/" in m else "openai"


def cliente(modelo: str | None = None, nome_provedor: str | None = None, instrumentado: bool = True):
    """Cliente (interface da OpenAI) do provedor do modelo, um por provedor.

    `instrumentado=True` usa o cliente do LangSmith quando ele está ligado (`core/observability.py`);
    a busca web e os painéis de avaliação usam o cliente puro, como antes.
    """
    p = nome_provedor or provedor(modelo or "")
    if p not in PROVEDORES:
        raise ValueError(f"provedor desconhecido: {p}")
    chave = (p, instrumentado)
    with _trava:  # 24/10: um cliente por provedor mesmo com chamadas em paralelo
        return _montar(chave, p, instrumentado)


def _montar(chave, p, instrumentado):
    if chave not in _clientes:
        base, var = PROVEDORES[p]
        if instrumentado:
            fabrica = obs.cliente_openai()
        else:
            from openai import OpenAI as fabrica
        kw = {"api_key": get_key(var)}
        if base:
            kw["base_url"] = base
        _clientes[chave] = fabrica(**kw)
    return _clientes[chave]


def corpo_extra(modelo: str, extra: dict | None = None) -> dict | None:
    """`extra_body` da chamada: pelo OpenRouter, custo cobrado de volta e a regra de roteamento."""
    if provedor(modelo) != "openrouter":
        return extra
    out = dict(extra or {}, usage={"include": True})
    if OPENROUTER_PROVEDOR:
        out["provider"] = OPENROUTER_PROVEDOR
    return out


def custo_cobrado(resp) -> float | None:
    """O que o provedor cobrou pela chamada (o OpenRouter devolve em usage.cost); None se não veio."""
    u = getattr(resp, "usage", None)
    if u is None:
        return None
    c = getattr(u, "cost", None)
    if c is None:
        c = (getattr(u, "model_extra", None) or {}).get("cost")
    return None if c is None else float(c)


def provedor_servido(resp) -> str | None:
    """Quem atendeu de fato (o OpenRouter diz qual dos seus provedores)."""
    return getattr(resp, "provider", None) or (getattr(resp, "model_extra", None) or {}).get("provider")
