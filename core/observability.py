"""Instrumentação opcional das execuções (LangSmith, desde 22/10; antes, Langfuse).

O LangSmith registra cada geração num painel navegável (smith.langchain.com): a árvore de cada execução,
com cada etapa, cada chamada ao modelo (pedido, resposta, tokens, tempo), cada ferramenta (o que buscou e o
que voltou) e, na A3, cada nó do grafo do LangGraph. As execuções da mesma sessão ficam agrupadas numa
"thread" pela chave `session_id`. É o painel que o coorientador pediu na reunião de 21/10; o rastro próprio do
projeto (`core/rastro.py`) continua, porque vai junto do JSON de cada geração e alimenta as análises.

Como cada arquitetura aparece:
  A1  uma etapa ("A1 · geracao") com a chamada ao modelo dentro (e a reescrita, se houver)
  A2  uma etapa por função de etapa (pesquisa, criadores, ganchos, roteiro), com as chamadas e as
      ferramentas do laço ReAct dentro; a A2 continua em Python puro, sem grafo
  A3  a execução do grafo (LangGraph se registra sozinho), com cada especialista como etapa e as chamadas
      e ferramentas dentro

A instrumentação é opcional de propósito. Sem a chave no `.env`, o projeto roda exatamente como antes, com
o cliente puro da OpenAI: gerar roteiro nunca depende de um serviço de auditoria estar de pé. O que vai ao
LangSmith são os pedidos e as respostas (transcrições públicas e roteiros gerados).

Para ligar, no `.env`:

    LANGSMITH_API_KEY=lsv2_...
    LANGSMITH_PROJECT=scriptflow-tcc
    (LANGSMITH_TRACING=false desliga sem apagar a chave)
"""
import os
import threading
from contextlib import nullcontext

# Resolvido uma vez, na primeira chamada. `None` = ainda não decidido.
_ativo: bool | None = None
_trava = threading.Lock()


def _resolver() -> None:
    """24/10: com trava e decisão gravada só no fim. Antes, `_ativo = False` vinha primeiro e, com gerações em
    paralelo (experimentos 101/102), outra thread lia esse False provisório, montava o cliente sem o LangSmith e o
    guardava em cache; depois `rotulos` já via True e mandava `langsmith_extra` ao cliente puro (TypeError)."""
    global _ativo
    if _ativo is not None:
        return
    with _trava:
        if _ativo is not None:
            return
        ligado = bool(os.getenv("LANGSMITH_API_KEY")) and os.getenv("LANGSMITH_TRACING", "").strip().lower() != "false"
        if ligado:
            try:
                import langsmith  # noqa: F401
                from langsmith.wrappers import wrap_openai  # noqa: F401
            except ImportError:  # chave configurada mas pacote ausente: segue sem auditoria
                ligado = False
        if ligado:
            os.environ.setdefault("LANGSMITH_TRACING", "true")  # o LangGraph (A3) se registra sozinho com isto
            os.environ.setdefault("LANGSMITH_PROJECT", "scriptflow-tcc")
        _ativo = ligado


def ativo() -> bool:
    _resolver()
    return bool(_ativo)


def cliente_openai():
    """Fábrica de cliente (interface da OpenAI): instrumentada pelo LangSmith quando ligado."""
    from openai import OpenAI
    if not ativo():
        return OpenAI
    from langsmith.wrappers import wrap_openai
    return lambda **kw: wrap_openai(OpenAI(**kw))


def _metadados(arquitetura: str, session_id: str, etapa: str, idioma: str = "", **extra) -> dict:
    return {"session_id": session_id, "arquitetura": arquitetura, "etapa": etapa, "idioma": idioma,
            **{k: v for k, v in extra.items() if v not in (None, "")}}


def rotulos(arquitetura: str, session_id: str, etapa: str, idioma: str = "") -> dict:
    """Argumento extra que nomeia a chamada ao modelo no painel e a liga à sessão.

    Só existe quando o LangSmith está ligado: o cliente puro da OpenAI recusaria o parâmetro.
    """
    if not ativo():
        return {}
    return {"langsmith_extra": {"name": f"{arquitetura}:{etapa}" if etapa else arquitetura,
                                "tags": [t for t in (arquitetura, idioma) if t],
                                "metadata": _metadados(arquitetura, session_id, etapa, idioma)}}


def etapa(session, nome: str, entradas: dict | None = None):
    """Trecho de uma etapa no painel; as chamadas e ferramentas de dentro ficam penduradas nele.

    Uso: `with obs.etapa(session, "pesquisa") as rt: ...`; `rt` é None quando desligado.
    """
    if not ativo():
        return nullcontext()
    import langsmith as ls
    return ls.trace(name=f"{session.architecture} · {nome}", run_type="chain",
                    inputs=entradas or {"tema": session.topic, "criador": session.chosen_creator},
                    tags=[t for t in (session.architecture, session.language) if t],
                    metadata=_metadados(session.architecture, session.session_id, nome, session.language,
                                        tema=session.topic, criador=session.chosen_creator))


def ferramenta(nome: str, args: dict):
    """Trecho de uma ferramenta (busca, transcrições, lista de criadores) dentro da etapa corrente."""
    if not ativo():
        return nullcontext()
    import langsmith as ls
    return ls.trace(name=nome, run_type="tool", inputs=dict(args))


def saida(rt, **dados) -> None:
    """Anexa a saída a um trecho aberto por `etapa` ou `ferramenta` (nada quando desligado)."""
    if rt is not None:
        try:
            rt.add_outputs(dados)
        except Exception:
            pass  # auditoria nunca derruba a geração


def config_grafo(session) -> dict:
    """Nome e metadados da execução do grafo da A3 no painel (vai em `grafo.with_config`)."""
    return {"run_name": f"A3 · {session.topic or 'geração'}",
            "metadata": _metadados("A3", session.session_id, "grafo", session.language, tema=session.topic)}


def encerrar() -> None:
    """Despeja o que ficou na fila antes do processo morrer.

    O envio é em segundo plano e em lote; numa execução curta de terminal o processo termina antes do lote
    subir. Chamado pelos drivers ao final.
    """
    if not ativo():
        return
    try:
        from langsmith.run_trees import get_cached_client
        get_cached_client().flush()
    except Exception:
        try:
            from langsmith import Client
            Client().flush()
        except Exception:
            pass  # auditoria nunca derruba a geração
