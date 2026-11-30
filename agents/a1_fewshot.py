"""A1 — LLM em modo few-shot (chamada única, sem ferramentas, sem fluxo).

Invariante que define a A1 (e a separa da A2): UMA única chamada ao modelo, sem
ferramentas e sem laço ReAct. Toda a informação disponível vai no prompt — a
variável de estudo é quantos exemplos do criador entram (zero-shot, one-shot,
few-shot). Reusa o mesmo núcleo (core/) da A2: mesmo modelo (core/config.py),
mesmo corpus de transcrições e a mesma instrumentação de métricas.
"""
from core import corpus, guardrails as gr, observability as obs, rastro
from core.config import OUTPUT_LANGUAGE
from core.llm import chat
from core.prompting import (exemplos_tipicos, formato_xml, guia_com_forma, language_name, load_prompt, pedido_xml,
                            regras_sem_copia)
from core.session import Session


# --------------------------------------------------------------------------- #
# Corpus (mesma fonte da A2, pelo mesmo módulo — nunca alcança o holdout)
# --------------------------------------------------------------------------- #
def _creator_examples(creator: str, n_shots: int | None) -> list[str]:
    """Transcrições do criador para servirem de exemplo no prompt.

    n_shots = 0    -> nenhuma (zero-shot)
    n_shots = 1    -> uma      (one-shot)
    n_shots = None -> todas    (few-shot); um inteiro >= nº disponível também.
    """
    texts = corpus.transcripts(creator)
    if n_shots is None:
        return texts
    return texts[: max(0, n_shots)]


def _build_examples_block(examples: list[str]) -> str:
    if not examples:
        return ("Nenhuma transcrição foi fornecida. Use o que você sabe sobre "
                "esse criador e esse nicho.")
    return "\n\n".join(f"Transcrição {i}:\n{t}" for i, t in enumerate(examples, 1))


def _regime_label(n_shots: int | None) -> str:
    if n_shots == 0:
        return "zero-shot"
    if n_shots == 1:
        return "one-shot"
    return "few-shot"


# --------------------------------------------------------------------------- #
# Geração (chamada única)
# --------------------------------------------------------------------------- #
def generate_script(session: Session, topic: str, creator: str,
                    n_shots: int | None = None, examples: list[str] | None = None,
                    examples_note: str = "", research: str = "",
                    sem_criador: bool = False) -> str:
    """Gera o roteiro numa única chamada ao modelo, sem ferramentas.

    n_shots controla o regime: 0 (zero-shot), 1 (one-shot) ou None/todos
    (few-shot). O roteiro final fica em `session.final_script`.

    examples substitui as transcrições do corpus por outros textos do mesmo
    criador (por exemplo, anotados em XML; ver experimentos/50) e examples_note
    é uma explicação que vai antes deles. Sem os dois, nada muda.

    A camada de guardrails (core/guardrails.py) envolve a geração: o pedido é
    verificado antes da chamada e o roteiro depois dela. Uma eventual reescrita
    por reprovação na saída é contada em `metrics.n_repair_calls`, à parte da
    chamada de geração — a A1 continua sendo de uma única chamada de geração,
    sem ferramentas e sem laço.
    """
    session.architecture = "A1"
    session.topic = topic
    session.chosen_creator = None if sem_criador else creator
    session.shot_regime = _regime_label(n_shots)
    session.language = OUTPUT_LANGUAGE

    entrada = gr.check_request(topic, session.metrics)
    if not entrada.ok:
        session.final_script = entrada.message
        session.stage = "blocked"
        return session.final_script

    # 25/11 (179, controle do orientador): sem_criador=True não manda nome, tamanho, frequências nem transcrições;
    # só o tema e uma instrução de escrita geral (prompts/p12/fewshot_neutro.md). Os outros caminhos não mudam.
    if sem_criador:
        if formato_xml():
            raise ValueError("sem_criador não existe no formato XML")
        system_prompt = load_prompt("fewshot_neutro.md")
        user_msg = f"Tema: {topic}\n\nEscreva o roteiro agora, em {language_name()}. Devolva apenas o roteiro."
        examples = []
    else:
        system_prompt = load_prompt("fewshot.md")

        if examples is None:
            examples = exemplos_tipicos(creator) or _creator_examples(creator, n_shots)  # 23/10: A1_TIPICOS
        guia = guia_com_forma(creator, "A1")  # vazio na v2; 23/10: com FORMA_NUMEROS=1, os números de abertura e fechamento
        user_msg = (
            f"Criador: {creator}\n"
            f"Tema: {topic}\n\n"
            # 16/10 (experimentos/97): a A1 pode receber a mesma pesquisa da A2 e da A3; vazio = sem pesquisa
            + (f"Pesquisa sobre o tema:\n{research}\n\n" if research else "")
            + (f"{guia}\n\n" if guia else "") +
            f"Transcrições do criador:\n{examples_note}{_build_examples_block(examples)}\n\n"
            f"Escreva o roteiro agora, em {language_name()}. Devolva apenas o roteiro."
        )

        if formato_xml():  # 22/10 (item 33): o mesmo conteúdo, em blocos XML e com a proibição de copiar
            user_msg = pedido_xml(
                {"criador": creator, "tema": topic, "pesquisa": research, "guia_do_criador": guia},
                examples or None,
                ([examples_note.strip()] if examples_note.strip() else [])
                + regras_sem_copia("em <examples>" if examples else "no pedido")
                + [f"Escreva um roteiro novo sobre o tema de <context>, em {language_name()}.",
                   "Devolva apenas o roteiro, em texto corrido, sem tags, título ou comentário."])

    session.messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_msg},
    ]

    def _regenerate(instruction: str) -> str:
        """Reescrita corretiva pedida pela guarda de saída (sem ferramentas)."""
        session.messages.append({"role": "user", "content": instruction})
        retry = chat(session.messages, None, session.metrics,
                     trace=session.trace("reparo"), rotulo="reparo")
        session.messages.append(retry)
        return gr.normalize(retry["content"])

    session.metrics.start()
    # 22/10: a geração inteira vira uma etapa no LangSmith (core/observability.py), com a chamada dentro
    with obs.etapa(session, "geracao", {"tema": topic, "criador": creator, "exemplos": len(examples),
                                        "pedido": user_msg}) as rt:
        try:
            # tools=None: sem ferramentas nem tool_choice (ver core/llm.py). É o que
            # separa a A1 da A2 — uma chamada, nenhum laço.
            assistant = chat(session.messages, None, session.metrics,
                             trace=session.trace("geracao"), rotulo="geracao")
            session.messages.append(assistant)
            script, veredito = gr.enforce_script(
                gr.normalize(assistant["content"]), _regenerate, session.metrics)
        finally:
            session.metrics.stop()
        obs.saida(rt, roteiro=script, aprovado=veredito.ok)

    session.final_script = script
    session.stage = "done" if veredito.ok else "blocked"
    # 19/10: na A1 o caminho é uma chamada só; o rastro guarda o que entrou nela e o que saiu
    rastro.entrega(session.metrics, "geracao", o_que="roteiro",
                   recebeu={"instrução": system_prompt, "pedido": user_msg, "pesquisa": research,
                            "transcrições": sum(len(t) for t in examples), "exemplos": len(examples)},
                   entregou=session.final_script)
    return session.final_script
