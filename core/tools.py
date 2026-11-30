"""Ferramentas do agente: schemas + dispatch + busca web.

Substitui o `agno.tools.tavily.TavilyTools` por uma chamada direta, e embrulha as duas
funções já existentes em `transcription_reader.py` (que continuam intactas).

A busca web tem dois motores, escolhidos por BUSCA_WEB (core/config.py); a ferramenta
continua se chamando `tavily_search` nos dois, para A2 e A3 não mudarem:
  tavily      tavily-python (padrão de todas as rodadas até 16/10)
  openrouter  um modelo pequeno do OpenRouter (BUSCA_MODELO, padrão o LFM grátis) com o
              plugin "web", que busca de verdade e devolve as fontes como url_citation.
              O modelo é grátis; a busca não: cobra por requisição (BUSCA_MOTOR/BUSCA_MODO)
"""
import re

import transcription_reader as tr
from core import observability as obs, provedores, rastro
from core.config import BUSCA_MAX, BUSCA_MODELO, BUSCA_MODO, BUSCA_MOTOR, BUSCA_WEB, OPENROUTER_PROVEDOR, get_key

_LINK = re.compile(r"\]\((https?://[^)\s]+)\)")

_tavily = None
_openrouter = None
_PEDIDO_BUSCA = ("Pesquise na web e responda em português do Brasil, com fatos, dados e exemplos concretos e "
                 "verificáveis, citando a fonte de cada informação. Seja direto, sem introdução. Pesquisa: {query}")


def _tavily_client():
    global _tavily
    if _tavily is None:
        from tavily import TavilyClient
        _tavily = TavilyClient(api_key=get_key("TAVILY_API_KEY"))
    return _tavily


def tavily_search(query: str, max_results: int = 5) -> str:
    """Busca web. Retorna markdown com resumo e links (para o relatório do Reel)."""
    if BUSCA_WEB == "openrouter":
        return _busca_openrouter(query, max_results)
    r = _tavily_client().search(
        query=query,
        max_results=max_results,
        search_depth="advanced",
        include_answer=True,
    )
    lines = []
    if r.get("answer"):
        lines.append(f"**Summary:** {r['answer']}\n")
    for it in r.get("results", []):
        lines.append(f"- [{it.get('title', 'link')}]({it.get('url', '')})\n  {it.get('content', '')}")
    return "\n".join(lines) if lines else "No results."


def _busca_openrouter(query: str, max_results: int = 5) -> str:
    """Mesmo formato de saída da Tavily (resumo + lista de links), para o relatório e o
    registro de fontes (metrics.record_web) não perceberem a troca de motor."""
    global _openrouter
    if _openrouter is None:
        _openrouter = provedores.cliente(nome_provedor="openrouter", instrumentado=False)
    plugin = {"id": "web", "max_results": min(max(int(max_results or BUSCA_MAX), 1), 10)}
    if BUSCA_MOTOR:
        plugin["engine"] = BUSCA_MOTOR
    if BUSCA_MODO:
        plugin["mode"] = BUSCA_MODO
    r = _openrouter.chat.completions.create(
        model=BUSCA_MODELO, messages=[{"role": "user", "content": _PEDIDO_BUSCA.format(query=query)}],
        # 16/11: a chamada de busca segue o mesmo provedor fixado para o gerador (OPENROUTER_PROVEDOR), se houver
        extra_body={"plugins": [plugin], "usage": {"include": True},
                    **({"provider": OPENROUTER_PROVEDOR} if OPENROUTER_PROVEDOR else {})})
    msg = r.choices[0].message
    fontes, vistas = [], set()
    for a in getattr(msg, "annotations", None) or []:
        c = a.get("url_citation", a) if isinstance(a, dict) else getattr(a, "url_citation", a)
        c = c if isinstance(c, dict) else getattr(c, "__dict__", {})
        url = c.get("url", "")
        if url and url not in vistas:
            vistas.add(url)
            fontes.append(f"- [{c.get('title') or 'link'}]({url})\n  {(c.get('content') or '').strip()[:600]}")
    custo = float(getattr(r.usage, "cost", 0) or (getattr(r.usage, "model_extra", None) or {}).get("cost", 0) or 0)
    _ultimo_custo[0] = custo
    linhas = [f"**Summary:** {msg.content.strip()}\n"] if (msg.content or "").strip() else []
    return "\n".join(linhas + fontes) if (linhas or fontes) else "No results."


_ultimo_custo = [0.0]  # custo (US$) da última busca pelo OpenRouter; run_tool passa para as métricas


# Schemas no formato de function calling da OpenAI.
SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "tavily_search",
            "description": "Pesquisa na web fatos, dados e exemplos verificáveis sobre o tema do roteiro.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "max_results": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_available_creators",
            "description": "Lista os criadores de conteúdo disponíveis na base de transcrições.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_creator_transcriptions",
            "description": "Devolve, em markdown, todas as transcrições de um criador.",
            "parameters": {
                "type": "object",
                "properties": {"creator_name": {"type": "string"}},
                "required": ["creator_name"],
            },
        },
    },
]

DISPATCH = {
    "tavily_search": tavily_search,
    "list_available_creators": tr.list_available_creators,   # intacto
    "get_creator_transcriptions": tr.get_creator_transcriptions,  # intacto
}


def run_tool(name: str, args: dict, metrics=None, etapa: str = "") -> str:
    """Executa uma ferramenta pelo nome. Erros voltam como texto (o modelo se recupera).

    19/10: cada execução entra no rastro da geração (core/rastro.py), com o que foi pedido e o
    tamanho do que voltou.
    """
    with obs.ferramenta(name, args) as rt:  # 22/10: a ferramenta no LangSmith, dentro da etapa
        saida = _run_tool(name, args, metrics)
        obs.saida(rt, saida=saida)
    if metrics is not None:
        rastro.registrar(metrics, "ferramenta", etapa, nome=name,
                         pedido=args.get("query") or args.get("creator_name"), saida_chars=len(saida),
                         links=len(_LINK.findall(saida)) if name == "tavily_search" else None,
                         erro=saida.startswith("ERROR") or None)
    return saida


def _run_tool(name: str, args: dict, metrics=None) -> str:
    fn = DISPATCH.get(name)
    if fn is None:
        return f"ERROR: unknown tool '{name}'"
    try:
        if metrics is not None:
            metrics.record_tool(name)
        _ultimo_custo[0] = 0.0
        saida = str(fn(**args))
        if name == "tavily_search" and metrics is not None:
            # mesma regra para A2 e A3, por isso aqui e não dentro de um agente
            metrics.record_web(args.get("query", ""),
                               re.findall(r"\]\((https?://[^)\s]+)\)", saida))
            metrics.web_cost_usd += _ultimo_custo[0]
        return saida
    except Exception as e:
        return f"ERROR executing {name}: {e}"
