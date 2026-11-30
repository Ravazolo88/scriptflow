"""A2 — Agente único ReAct (contexto único, Python puro).

Invariante que define o A2 (e o separa do futuro A3): existe UMA única
`session.messages`. Todas as etapas fazem append nela e mandam a lista inteira ao
modelo. Nenhuma etapa cria contexto novo nem resume para outra lista. As funções
de etapa apenas gateiam os checkpoints humanos; por baixo é um só agente decidindo
num laço quando chamar ferramentas.
"""
import json
import re

from core import corpus, guardrails as gr, observability as obs, rastro
from core.config import OUTPUT_LANGUAGE
from core.llm import chat
from core.prompting import (formato_xml, frase_gancho, guia_com_forma, language_name, limitar_ganchos, load_prompt, pedido_ganchos,
                            pedido_xml, regras_sem_copia)
from core.session import Session
from core.tools import SCHEMAS, run_tool

_MAX_ITER = 12  # trava contra laço infinito de tool calls


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _init_messages(session: Session) -> None:
    if not session.messages:
        session.messages.append(
            {"role": "system", "content": load_prompt("copywriter.md")})


def _run_until_answer(session: Session, tool_choice: str = "auto",
                      etapa: str = "") -> str:
    """Uma etapa no LangSmith (22/10) em volta do laço; sem LangSmith, só o laço."""
    with obs.etapa(session, etapa or "etapa", {"pedido": session.messages[-1].get("content") or "",
                                               "mensagens_no_contexto": len(session.messages)}) as rt:
        texto = _laco(session, tool_choice, etapa)
        obs.saida(rt, resposta=texto)
        return texto


def _laco(session: Session, tool_choice: str = "auto", etapa: str = "") -> str:
    """O laço ReAct DENTRO de uma etapa.

    Roda enquanto o modelo pedir ferramentas; retorna o texto quando ele para de
    pedir (sinal de etapa completa). Um só contexto: `session.messages`.

    `etapa` só rotula a chamada na auditoria; não muda o comportamento.
    """
    rotulos = session.trace(etapa)
    session.metrics.start()
    try:
        for _ in range(_MAX_ITER):
            assistant = chat(session.messages, SCHEMAS, session.metrics,
                             tool_choice, trace=rotulos, etapa=etapa)
            session.messages.append(assistant)  # já é dict normalizado

            tool_calls = assistant.get("tool_calls")
            if not tool_calls:
                _entrega(session, etapa, assistant["content"])
                return assistant["content"]

            for tc in tool_calls:
                try:
                    args = json.loads(tc["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                out = run_tool(tc["function"]["name"], args, session.metrics, etapa=etapa)
                session.messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "name": tc["function"]["name"],
                    "content": out,
                })
            tool_choice = "auto"  # depois da 1ª rodada, o modelo decide

        # Excedeu o limite de iterações: força uma resposta em texto.
        session.messages.append({
            "role": "user",
            "content": "Pare de chamar ferramentas e dê a resposta final em texto.",
        })
        assistant = chat(session.messages, SCHEMAS, session.metrics,
                         tool_choice="none", trace=rotulos, etapa=etapa)
        session.messages.append(assistant)
        _entrega(session, etapa, assistant["content"])
        return assistant["content"]
    finally:
        session.metrics.stop()


def _entrega(session: Session, etapa: str, texto: str) -> None:
    """19/10, rastro: na A2 cada etapa vê o contexto inteiro acumulado até ali (um contexto só)."""
    rastro.entrega(session.metrics, etapa, o_que="resposta da etapa",
                   recebeu={"contexto acumulado": sum(len(m.get("content") or "") for m in session.messages),
                            "mensagens": len(session.messages)},
                   entregou=texto)


def _parse_numbered(text: str) -> list[str]:
    """Extrai itens numerados (1. / 1)) ; fallback: linhas não vazias."""
    items = []
    for line in text.splitlines():
        m = re.match(r"^\s*\d+[.)]\s*(.+)$", line)
        if m:
            items.append(m.group(1).strip().strip('"').strip("*").strip())
    if items:
        return items
    return [ln.strip().strip('"').strip("*").strip()
            for ln in text.splitlines() if ln.strip()]


def _creators_from_data() -> list[str]:
    """Fonte determinística dos criadores (não depende do modelo chamar a tool)."""
    return corpus.creators()


# --------------------------------------------------------------------------- #
# Etapas (o chamador — CLI agora, web depois — decide quando invocar)
# --------------------------------------------------------------------------- #
def step_research(session: Session, topic: str) -> str:
    """Etapa 1 — pesquisa web e apresenta o relatório.

    A guarda de entrada (core/guardrails.py) roda aqui, antes da primeira
    chamada: um pedido fora de escopo é barrado sem gastar pesquisa nem modelo.
    """
    _init_messages(session)
    session.topic = topic
    session.language = OUTPUT_LANGUAGE

    entrada = gr.check_request(topic, session.metrics)
    if not entrada.ok:
        session.research_report = entrada.message
        session.stage = "blocked"
        return session.research_report

    session.messages.append({"role": "user", "content": (
        f"ETAPA 1 — SÓ PESQUISA. Tema: '{topic}'. Use tavily_search quantas "
        f"vezes precisar e apresente o relatório final em markdown, com os links "
        f"das fontes, em {language_name()}. Não liste criadores e não escreva "
        f"ganchos nem roteiro. Pare depois do relatório."
    )})
    session.research_report = _run_until_answer(session, etapa="pesquisa")
    session.stage = "research"
    return session.research_report


def step_confirm_research(session: Session, edits: str | None) -> str:
    """Checkpoint 1 — aprova ou pede ajustes na pesquisa (na MESMA lista)."""
    if edits:
        session.messages.append({"role": "user", "content": (
            f"Revise o relatório conforme este retorno e apresente de novo em "
            f"{language_name()}. Continua sendo só pesquisa: {edits}"
        )})
        session.research_report = _run_until_answer(
            session, etapa="pesquisa_revisada")
    else:
        session.messages.append({"role": "user", "content":
            "O relatório foi aprovado. Pode seguir."})
    session.stage = "research_confirmed"
    return session.research_report


def step_list_creators(session: Session) -> list[str]:
    """Etapa 2 — apresenta os criadores disponíveis."""
    session.messages.append({"role": "user", "content": (
        "ETAPA 2 — Chame list_available_creators e apresente as opções. "
        "Pergunte qual criador seguir. Não escreva ganchos ainda."
    )})
    _run_until_answer(session, etapa="criadores")
    session.available_creators = _creators_from_data()
    session.stage = "creator_listed"
    return session.available_creators


def step_pick_creator(session: Session, name: str) -> None:
    """Checkpoint 2 — criador escolhido injetado como turno do usuário."""
    session.chosen_creator = name
    session.messages.append({"role": "user", "content":
        f"Escolho o criador '{name}'. Siga para os ganchos na próxima etapa."})
    session.stage = "creator_chosen"


def step_hooks(session: Session) -> list[str]:
    """Etapa 3 — estuda o estilo do criador e gera 10+ hooks."""
    session.messages.append({"role": "user", "content": (
        f"ETAPA 3 — Chame get_creator_transcriptions('{session.chosen_creator}'), "
        f"estude o estilo e proponha {pedido_ganchos()} em {language_name()}, "
        f"numerados de 1 a N, um por linha, no jeito como o criador costuma abrir "
        f"os vídeos. Só os ganchos, sem roteiro."
        + (f"\n\n{guia_com_forma(session.chosen_creator, "A2")}" if guia_com_forma(session.chosen_creator, "A2") else "")
    )})
    text = _run_until_answer(session, etapa="hooks")
    session.hooks = limitar_ganchos(_parse_numbered(text))
    session.stage = "hooks_ready"
    return session.hooks


def step_write(session: Session, hook_id: int) -> str:
    """Checkpoint 3 + Etapa 4 — escreve o roteiro com o hook escolhido."""
    hook = session.hooks[hook_id - 1]
    session.chosen_hook = hook
    if formato_xml():  # 22/10 (item 33): as transcrições já estão no contexto (etapa 3); aqui só o pedido em XML
        guia = guia_com_forma(session.chosen_creator, "A2")
        session.messages.append({"role": "user", "content": "ETAPA 4\n" + pedido_xml(
            {"criador": session.chosen_creator, "tema": session.topic, "gancho": hook, "guia_do_criador": guia,
             "estilo_extra": session.style_extra}, None,
            regras_sem_copia("nas transcrições que você leu")
            + [f"Escreva o roteiro completo em {language_name()}, {frase_gancho()} e seguindo "
               "as instruções de escrita do início, com os fatos do relatório de pesquisa.",
               "Devolva apenas o roteiro, em texto corrido, sem tags, título ou comentário."])})
    else:
        _pedido_escrita_texto(session, hook_id, hook)
    raw = _run_until_answer(session, tool_choice="none", etapa="roteiro")
    return _fechar_roteiro(session, raw)


def _pedido_escrita_texto(session: Session, hook_id: int, hook: str) -> None:
    """O pedido da etapa 4 em texto corrido (o de sempre)."""
    session.messages.append({"role": "user", "content": (
        f"ETAPA 4 — Escreva o roteiro completo em {language_name()} usando o "
        f"gancho nº {hook_id}: \"{hook}\". Siga as instruções de escrita do início, "
        f"no estilo de {session.chosen_creator}. Devolva apenas o roteiro."
        + (f"\n\n{guia_com_forma(session.chosen_creator, "A2")}" if guia_com_forma(session.chosen_creator, "A2") else "")
        + (f"\n\n{session.style_extra}" if session.style_extra else "")  # 16/10: ex. cartão do criador
    )})


def _fechar_roteiro(session: Session, raw: str) -> str:
    """Guarda de saída e reescrita, as mesmas da A1 e da A3."""

    def _regenerate(instruction: str) -> str:
        """Reescrita corretiva pedida pela guarda de saída (mesmo contexto)."""
        session.messages.append({"role": "user", "content": instruction})
        return gr.normalize(
            _run_until_answer(session, tool_choice="none", etapa="reparo"))

    # Mesma camada e mesma política de tentativa da A1 — é o que mantém a
    # comparação restrita à orquestração.
    script, veredito = gr.enforce_script(
        gr.normalize(raw), _regenerate, session.metrics)

    session.final_script = script
    session.stage = "done" if veredito.ok else "blocked"
    return session.final_script
