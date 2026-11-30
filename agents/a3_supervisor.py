"""A3 — Sistema multiagente com supervisor (LangGraph).

Invariante que define a A3 (e a separa da A2): NÃO existe contexto único. Cada
especialista recebe uma lista de mensagens nova, montada na hora com apenas o
que ele precisa para a sua tarefa — a pesquisa não vê a ficha de estilo, o
redator não vê o histórico de chamadas de ferramenta do pesquisador. O que
atravessa os especialistas é o estado da sessão, não a conversa. Entre um e
outro há um supervisor, que é ele próprio um agente: recebe o estado e decide
quem trabalha em seguida.

O grafo é do LangGraph — um nó por tarefa, com as ferramentas de cada nó
declaradas nele. Os nós, porém, chamam `core/llm.py`, e não um cliente de
modelo do LangChain. Isso é deliberado: é o que mantém o modelo fixo e a
contagem de chamadas, tokens e custo idêntica à da A1 e da A2. Se a A3 medisse
custo por um caminho diferente, a comparação entre as três arquiteturas — que é
o objeto do trabalho — perderia o sentido. O LangGraph entra pela orquestração,
que é justamente a variável do estudo.

Os três checkpoints humanos da A2 (aprovar pesquisa, escolher criador, escolher
gancho) existem aqui como `interrupt()`, para que a comparação seja entre
arquiteturas e não entre graus de autonomia.
"""
import json
import operator
import os
import re
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from core import corpus, guardrails as gr, observability as obs, rastro
from core.config import GUARDRAIL_MAX_REPAIRS, OUTPUT_LANGUAGE
from core.llm import chat
from core.prompting import (formato_xml, frase_gancho, guia_criador, numeros_de_forma, language_name, limitar_ganchos, load_prompt, pedido_ganchos,
                            pedido_xml, regras_sem_copia)
from core.session import Session
from core.tools import SCHEMAS, run_tool

_MAX_ITER = 8  # trava do laço de ferramentas DENTRO de um especialista

# Rotas que o supervisor pode escolher. `fim` encerra o grafo.
ESPECIALISTAS = ("pesquisador", "curador", "estilista", "estrategista",
                 "redator", "revisor")
ROTAS = ESPECIALISTAS + ("fim",)


# --------------------------------------------------------------------------- #
# Estado do grafo
# --------------------------------------------------------------------------- #
class Estado(TypedDict, total=False):
    """O que trafega pelo grafo — só roteamento.

    O conteúdo (pesquisa, ficha de estilo, ganchos, roteiro) vive na `Session`,
    que é o mesmo objeto persistido em A1 e A2. Manter os dois separados evita
    duas fontes de verdade e faz o transcript da A3 sair no mesmo formato dos
    outros.
    """
    proximo: str
    entregues: Annotated[list[str], operator.add]
    rejeicoes: Annotated[list[str], operator.add]


# --------------------------------------------------------------------------- #
# Ferramentas por nó
# --------------------------------------------------------------------------- #
def _tools(*nomes: str) -> list[dict] | None:
    """Recorta o catálogo de ferramentas para o que aquele nó pode usar."""
    if not nomes:
        return None
    return [s for s in SCHEMAS if s["function"]["name"] in nomes]


# --------------------------------------------------------------------------- #
# Execução de um especialista
# --------------------------------------------------------------------------- #
def _executar(session: Session, papel: str, instrucao: str,
              tools: list[dict] | None, etapa: str) -> str:
    """Um especialista vira uma etapa no LangSmith (22/10), dentro do nó do grafo."""
    with obs.etapa(session, etapa, {"papel": papel, "pedido": instrucao}) as rt:
        texto = _especialista(session, papel, instrucao, tools, etapa)
        obs.saida(rt, entrega=texto)
        return texto


def _especialista(session: Session, papel: str, instrucao: str,
                  tools: list[dict] | None, etapa: str) -> str:
    """Roda UM especialista num contexto próprio e devolve o texto final.

    O laço de ferramentas é o mesmo da A2, mas confinado: a lista de mensagens
    nasce e morre aqui. Para auditoria, só o pedido e a entrega vão para
    `session.messages` — o miolo de chamadas de ferramenta fica de fora, senão o
    transcript da A3 viraria o contexto acumulado que a arquitetura não tem.
    """
    mensagens = [
        {"role": "system", "content": papel},
        {"role": "user", "content": instrucao},
    ]
    rotulos = session.trace(etapa)
    texto = ""

    session.metrics.start()
    try:
        for _ in range(_MAX_ITER):
            assistant = chat(mensagens, tools, session.metrics, "auto",
                             trace=rotulos, etapa=etapa)
            mensagens.append(assistant)

            chamadas = assistant.get("tool_calls")
            if not chamadas:
                texto = assistant["content"] or ""
                break

            for tc in chamadas:
                try:
                    args = json.loads(tc["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                mensagens.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "name": tc["function"]["name"],
                    "content": run_tool(tc["function"]["name"], args,
                                        session.metrics, etapa=etapa),
                })
        else:
            # Estourou o limite de iterações: força uma resposta em texto.
            mensagens.append({"role": "user", "content":
                              "Pare de chamar ferramentas e responda em texto agora."})
            assistant = chat(mensagens, tools, session.metrics,
                             tool_choice="none", trace=rotulos, etapa=etapa)
            texto = assistant["content"] or ""
    finally:
        session.metrics.stop()

    session.messages.append({"role": "user", "content": f"[{etapa}] {instrucao}"})
    session.messages.append({"role": "assistant", "content": texto})
    # 19/10, rastro: o especialista só vê o próprio pedido; o rastro guarda o tamanho dele, quais
    # insumos da sessão estavam dentro e o que ele entregou adiante
    rastro.entrega(session.metrics, etapa, o_que="entrega do especialista",
                   recebeu={"papel": papel, "pedido": instrucao}, entregou=texto)
    session.metrics.rastro[-1]["viu"] = session.contem(instrucao)
    return texto


def _parse_numerado(texto: str) -> list[str]:
    """Itens numerados (1. / 1)); se não houver, linhas não vazias."""
    itens = []
    for linha in texto.splitlines():
        m = re.match(r"^\s*\d+[.)]\s*(.+)$", linha)
        if m:
            itens.append(m.group(1).strip().strip('"').strip("*").strip())
    if itens:
        return itens
    return [ln.strip().strip('"').strip("*").strip()
            for ln in texto.splitlines() if ln.strip()]


# --------------------------------------------------------------------------- #
# Supervisor
# --------------------------------------------------------------------------- #
def _bloco_estilo(session: Session) -> str:
    """O que estrategista e redator recebem sobre a voz do criador.

    Na condição de ablação não existe ficha, e o que sobra é o nome. A diferença
    entre os dois blocos é exatamente a variável que a ablação isola: quanto do
    resultado vem de ter lido o criador, e quanto vem de apenas saber quem ele é.
    """
    guia = guia_criador(session.chosen_creator)  # vazio na v2
    extra = f"\n\n{session.style_extra}" if session.style_extra else ""  # 16/10: ex. cartão do criador
    if session.style_notes:
        return (f"FICHA DE ESTILO de {session.chosen_creator}:\n"
                f"{session.style_notes}" + (f"\n\n{guia}" if guia else "") + extra)
    return (f"Criador a imitar: {session.chosen_creator}. Não há ficha de estilo; "
            f"use o que você já sabe sobre esse criador.")


def _rota_legal(session: Session, entregues: list[str], rejeicoes: list[str],
                com_estilo: bool = True) -> str:
    """A rota que o fluxo exige, dado o que já existe na sessão.

    Serve para duas coisas: dizer ao supervisor quais escolhas são admissíveis e
    ser o destino de contorno quando ele responde algo impossível.

    A conta de rejeições é por saldo, não por lista cheia: `rejeicoes` só
    cresce, então perguntar "há alguma rejeição?" devolveria o roteiro ao
    redator para sempre. O que decide é se o redator já respondeu à última.
    """
    if rejeicoes and entregues.count("redator") <= len(rejeicoes):
        return "redator"
    if not session.research_report:
        return "pesquisador"
    if not session.chosen_creator:
        return "curador"
    if com_estilo and not session.style_notes:
        return "estilista"
    if not session.chosen_hook:
        return "estrategista"
    if not session.final_script:
        return "redator"
    if session.stage not in ("done", "blocked"):
        return "revisor"
    return "fim"


def _ler_json(bruto: str) -> dict | None:
    m = re.search(r"\{.*\}", bruto or "", re.DOTALL)
    if not m:
        return None
    try:
        dados = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return dados if isinstance(dados, dict) else None


def _ler_rota(bruto: str) -> str:
    """Extrai o nome do especialista da resposta do supervisor."""
    dados = _ler_json(bruto)
    if dados:
        valor = str(dados.get("proximo", "")).strip().lower()
        if valor in ROTAS:
            return valor
    # Sem JSON válido: procura um nome de rota solto no texto.
    for nome in ROTAS:
        if re.search(rf"\b{nome}\b", bruto or "", re.IGNORECASE):
            return nome
    return ""


def _ler_motivo(bruto: str) -> str:
    dados = _ler_json(bruto)
    return str(dados.get("porque", "")).strip() if dados else ""


def _no_supervisor(session: Session, com_estilo: bool = True):
    def no(estado: Estado) -> dict:
        entregues = list(estado.get("entregues", []))
        rejeicoes = estado.get("rejeicoes", [])
        legal = _rota_legal(session, entregues, rejeicoes, com_estilo)

        # Encerramento não se delega: se não há trabalho, não há o que decidir.
        if legal == "fim":
            session.supervisor_log.append(
                {"proposto": "fim", "aceito": "fim", "porque": "nada pendente"})
            rastro.registrar(session.metrics, "decisao", "supervisao", proposto="fim", aceito="fim",
                             porque="nada pendente")
            return {"proximo": "fim"}

        situacao = (
            f"Tema: {session.topic or '(nenhum)'}\n"
            f"Relatório de pesquisa: {'pronto' if session.research_report else 'faltando'}\n"
            f"Criadores listados: {'sim' if session.available_creators else 'não'}\n"
            f"Criador escolhido: {session.chosen_creator or '(nenhum)'}\n"
            f"Ficha de estilo: "
            f"{'pronta' if session.style_notes else ('faltando' if com_estilo else 'não usada')}\n"
            f"Ganchos: {len(session.hooks)} propostos, "
            f"gancho escolhido: {session.chosen_hook or '(nenhum)'}\n"
            f"Roteiro: {'escrito' if session.final_script else 'faltando'}\n"
            f"Já entregaram: {', '.join(sorted(set(entregues))) or '(ninguém)'}\n"
            f"Rejeitado e a refazer: {len(rejeicoes)} vez(es)\n\n"
            f"Quem trabalha agora?"
        )
        bruto = _executar(session, load_prompt("supervisor.md"), situacao,
                          None, "supervisao")

        proposto = _ler_rota(bruto)
        aceito = proposto if proposto == legal else legal
        session.supervisor_log.append({
            "proposto": proposto or "(ilegível)",
            "aceito": aceito,
            "porque": _ler_motivo(bruto),
        })
        rastro.registrar(session.metrics, "decisao", "supervisao", **session.supervisor_log[-1])
        return {"proximo": aceito}
    return no


# --------------------------------------------------------------------------- #
# Especialistas
# --------------------------------------------------------------------------- #
def _no_pesquisador(session: Session):
    def no(estado: Estado) -> dict:
        # Um nó que pausa num `interrupt()` roda DE NOVO desde a primeira linha
        # quando o fluxo retoma — o `interrupt()` é que passa a devolver a
        # resposta em vez de pausar. Sem esta guarda, cada checkpoint humano
        # custaria uma segunda pesquisa, e o relatório que a pessoa aprovou não
        # seria o que segue adiante. Vale para todo nó com checkpoint.
        if not session.research_report:
            session.research_report = _executar(
                session,
                "Você pesquisa temas para vídeos curtos. Reúne fatos, dados e "
                "exemplos verificáveis e cita as fontes.",
                f"Pesquise o tema '{session.topic}'. Use tavily_search quantas "
                f"vezes precisar e entregue um relatório em markdown, com os links "
                f"das fontes, em {language_name()}. O relatório traz uma explicação "
                f"geral, fatos e exemplos concretos e as limitações do tema. "
                f"Não escreva ganchos nem roteiro.",
                _tools("tavily_search"), "pesquisa")
        # 24/10: a pesquisa revisada volta ao mesmo checkpoint até a pessoa aprovar. Antes, o relatório revisado
        # seguia adiante sem ser mostrado. Como o nó roda de novo desde o início a cada retomada, cada revisão já
        # feita fica guardada na sessão e é reaproveitada, para não pagar a mesma revisão duas vezes.
        revisoes = session.__dict__.setdefault("revisoes_pesquisa", [])
        rodada = 0
        while True:
            texto = session.research_report
            ajustes = interrupt({
                "checkpoint": "pesquisa",
                "titulo": "Pesquisa revisada" if rodada else "Pesquisa concluída",
                "conteudo": texto,
                "pergunta": "Ajustes na pesquisa? (vazio = aprovar)",
            })
            if not ajustes:
                break
            if rodada < len(revisoes) and revisoes[rodada][0] == ajustes:
                session.research_report = revisoes[rodada][1]
            else:
                session.research_report = _executar(
                    session,
                    "Você pesquisa temas para vídeos curtos.",
                    f"Revise este relatório conforme o retorno e entregue de novo em "
                    f"{language_name()}, continuando só com pesquisa."
                    f"\n\nRETORNO: {ajustes}\n\nRELATÓRIO:\n{texto}",
                    _tools("tavily_search"), "pesquisa_revisada")
                revisoes.append((ajustes, session.research_report))
            rodada += 1

        session.stage = "research_confirmed"
        return {"entregues": ["pesquisador"]}
    return no


def _resolver_criador(resposta, disponiveis: list[str]) -> str:
    """Converte a resposta do humano num criador que existe de fato.

    A lista é apresentada numerada, então digitar "1" é o gesto natural; o resto
    do fluxo, porém, precisa do nome, que é o que a ferramenta de transcrições
    conhece. Devolver vazio quando não resolve é de propósito: sem criador o
    supervisor manda de volta ao checkpoint, em vez de seguir com uma ficha de
    estilo que diz que o criador não foi encontrado.
    """
    texto = str(resposta or "").strip()
    if not texto:
        return ""
    if texto.isdigit():
        i = int(texto) - 1
        return disponiveis[i] if 0 <= i < len(disponiveis) else ""
    for nome in disponiveis:
        if nome.casefold() == texto.casefold():
            return nome
    return ""


def _no_curador(session: Session):
    def no(estado: Estado) -> dict:
        if not session.available_creators:
            _executar(
                session,
                "Você organiza a base de transcrições. Só lista o que existe.",
                "Chame list_available_creators e apresente as opções.",
                _tools("list_available_creators"), "criadores")
            # Fonte determinística: não depende de o modelo chamar a ferramenta.
            session.available_creators = corpus.creators()

        escolhido = interrupt({
            "checkpoint": "criador",
            "titulo": "Criadores disponíveis",
            "opcoes": session.available_creators,
            "pergunta": "Escolha o criador (pode digitar o número)",
            # Só aparece quando o checkpoint volta a ser feito, isto é, quando a
            # resposta anterior não correspondeu a criador nenhum.
            "aviso": ("Resposta anterior não corresponde a nenhum criador."
                      if "curador" in estado.get("entregues", []) else ""),
        })
        session.chosen_creator = _resolver_criador(
            escolhido, session.available_creators)
        if session.chosen_creator:
            session.stage = "creator_chosen"
        return {"entregues": ["curador"]}
    return no


# Mesmas expressões do experimentos/100 (_forma): fórmula de abertura e pedido no fim do vídeo.
_FORMULA = re.compile(r"^\W*(voc[eê] sabia|voc[eê] j[aá] (parou|imaginou|se perguntou|ouviu)|j[aá] (parou|imaginou)|"
                      r"imagina (s[oó] )?|e se eu te disser)", re.I)
# 02/11 (D7, P50): a mesma regra do pedido no fim que vai à A2 (core/prompting.py; PEDIDO_FIM_REGRA=antiga volta à de antes)
from core.prompting import _PEDIDO_FIM  # noqa: E402


def _ficha_com_numeros() -> bool:
    """17/10 (condição "ficha", experimentos/102, cartão P11): o estilista põe na ficha quanto o criador abre com
    pergunta, abre com fórmula e termina pedindo comentário, medido nas transcrições dele. Padrão da A3 desde
    17/10 (nos temas de teste: pergunta 51% -> 23%, fórmula 46% -> 11%, régua 57% -> 69%, juiz -0,26).
    A3_FICHA_COM_NUMEROS=0 volta à ficha de antes (a linha de base P9)."""
    return os.getenv("A3_FICHA_COM_NUMEROS", "1").strip() != "0"


def _numeros_de_forma(criador: str) -> str:
    """Abertura e fechamento medidos nas 12 transcrições que o estilista já lê."""
    textos = [t.strip() for t in corpus.transcripts(criador) if t.strip()]
    if not textos:
        return ""
    frases = [[f for f in re.split(r"(?<=[.!?])\s+", t) if f.strip()] for t in textos]
    pct = lambda xs: round(100 * sum(xs) / len(xs))
    pergunta = pct([bool(fs) and fs[0].rstrip().endswith("?") for fs in frases])
    formula = pct([bool(fs) and bool(_FORMULA.search(fs[0])) for fs in frases])
    pedido = pct([bool(_PEDIDO_FIM.search(" ".join(fs[-2:]))) for fs in frases])
    return (f"Números medidos nos vídeos de {criador}, para pôr na ficha como estão: {pergunta}% abrem com uma "
            f"pergunta; {formula}% abrem com fórmula pronta (\"Você sabia...\", \"Já parou para pensar...\"); "
            f"{pedido}% terminam pedindo comentário, curtida, inscrição ou se despedindo. Diga na ficha que o "
            f"roteiro deve seguir essas proporções" + (
                "." if os.getenv("A3_REGRA_PROPORCOES", "").strip() == "1" else
                # 02/11 (D6): a mesma regra da A2 (core/prompting.numeros_de_forma). Um roteiro só não reproduz uma
                # taxa, e no P50 a A3 já fazia a escolha mais provável (0% ou 80 a 100% por criador).
                # A3_REGRA_PROPORCOES=1 volta à frase de antes.
                ": o que ele faz em menos da metade dos vídeos, não faça neste roteiro."))


def _no_estilista(session: Session):
    def no(estado: Estado) -> dict:
        numeros = _numeros_de_forma(session.chosen_creator) if _ficha_com_numeros() else ""
        session.style_notes = _executar(
            session,
            "Você analisa a voz de um criador. Descreve como ele fala, nunca "
            "sobre o que ele deveria falar.",
            f"Chame get_creator_transcriptions('{session.chosen_creator}') e "
            f"escreva uma ficha de estilo em {language_name()}: tamanho típico "
            f"das frases e alternância entre curtas e longas, vocabulário e "
            f"expressões que se repetem, tom e grau de formalidade, modo de se "
            f"dirigir a quem assiste, de abrir e de encerrar. Seja concreto e "
            f"cite trechos curtos." + (f"\n\n{numeros}" if numeros else ""),
            _tools("get_creator_transcriptions"), "estilo")
        return {"entregues": ["estilista"]}
    return no


def _resolver_gancho(resposta, ganchos: list[str]) -> str:
    """Gancho escolhido pelo número da lista; vazio quando o número não existe.

    Vazio devolve a pessoa ao checkpoint, em vez de escolher um gancho por ela
    — uma escolha silenciosa aqui contaminaria o roteiro sem deixar rastro.
    """
    texto = str(resposta or "").strip()
    if not texto.isdigit() or not ganchos:
        return ""
    i = int(texto) - 1
    return ganchos[i] if 0 <= i < len(ganchos) else ""


def _gancho_do_criador() -> bool:
    """17/10 (item 4 do plano, experimentos/100 etapa 5): com A3_GANCHO_CRIADOR=1, só a etapa de ganchos
    muda: o estrategista deixa de escrever "primeira frase de vídeos curtos" e propõe aberturas como as do
    criador, com a proporção de perguntas medida nas transcrições dele. Sem a variável, o de sempre."""
    return bool(os.getenv("A3_GANCHO_CRIADOR"))


def _aberturas_com_pergunta(criador: str) -> int:
    """% das transcrições do criador cuja primeira frase termina em pergunta (as mesmas 12 que o estilista lê)."""
    textos = [t.strip() for t in corpus.transcripts(criador) if t.strip()]
    if not textos:
        return 0
    primeira = lambda t: re.split(r"(?<=[.!?])\s+", t, maxsplit=1)[0].rstrip()
    return round(100 * sum(primeira(t).endswith("?") for t in textos) / len(textos))


def _no_estrategista(session: Session):
    def no(estado: Estado) -> dict:
        if not session.hooks and _gancho_do_criador():
            pct = _aberturas_com_pergunta(session.chosen_creator)
            texto = _executar(
                session,
                "Você escreve a primeira frase de um vídeo falado no jeito de um criador. Nada além disso.",
                f"Tema: {session.topic}\n\n"
                f"PESQUISA:\n{session.research_report}\n\n"
                f"{_bloco_estilo(session)}\n\n"
                f"Proponha {pedido_ganchos()} em {language_name()}, numerados de 1 a N, um por linha, do "
                f"mais parecido com o jeito de {session.chosen_creator} abrir os vídeos para o menos parecido. "
                f"Nas transcrições dele, {pct}% dos vídeos abrem com uma pergunta; mantenha essa proporção "
                f"nos ganchos e, nos outros, abra como ele abre (afirmando algo, contando um caso, explicando o "
                f"contexto). Não use fórmula de vídeo de rede social. Só os ganchos.",
                None, "hooks")
            session.hooks = limitar_ganchos(_parse_numerado(texto))
        if not session.hooks:
            texto = _executar(
                session,
                ("Você escreve a primeira frase de um vídeo falado no jeito de um criador. Nada além disso."
                 if _sem_molde() else
                 "Você escreve a primeira frase de vídeos curtos no jeito de um "
                 "criador. Nada além disso."),
                f"Tema: {session.topic}\n\n"
                f"PESQUISA:\n{session.research_report}\n\n"
                f"{_bloco_estilo(session)}\n\n"
                f"Proponha {pedido_ganchos()} em {language_name()}, numerados "
                f"de 1 a N, um por linha, no jeito como o criador costuma abrir "
                f"os vídeos. Só os ganchos."
                + (" Abra como ele abre nas transcrições: se ele não costuma abrir com pergunta, "
                   "não proponha perguntas; se ele abre explicando o contexto, faça o mesmo." if _sem_molde() else ""),
                None, "hooks")
            session.hooks = limitar_ganchos(_parse_numerado(texto))

        escolha = interrupt({
            "checkpoint": "gancho",
            "titulo": "Ganchos propostos",
            "opcoes": session.hooks,
            "pergunta": "Escolha o gancho (pode digitar o número)",
            "aviso": ("Número fora da lista."
                      if "estrategista" in estado.get("entregues", []) else ""),
        })
        session.chosen_hook = _resolver_gancho(escolha, session.hooks)
        if session.chosen_hook:
            session.stage = "hooks_ready"
        return {"entregues": ["estrategista"]}
    return no


def _sem_molde() -> bool:
    """16/10 (experimentos/100, etapa 4): com A3_SEM_MOLDE=1, estrategista e redator deixam de ser
    "de vídeo curto" e a abertura segue a do criador. Sem a variável, comportamento de sempre."""
    return bool(os.getenv("A3_SEM_MOLDE"))


def _redator_sem_molde() -> bool:
    """17/10 (condição "redator", experimentos/102): com A3_REDATOR_SEM_MOLDE=1, só o redator deixa de ser "de vídeo
    curto" (a metade do A3_SEM_MOLDE que não mexe nos ganchos). Sem a variável, o de sempre."""
    return bool(os.getenv("A3_REDATOR_SEM_MOLDE"))


def _transcricoes_redator(session: Session) -> str:
    """16/10 (experimentos/97): com A3_TRANSCRICOES_REDATOR=1, o redator lê também as transcrições do
    criador, como a A1. Sem a variável, recebe só a ficha de estilo (comportamento de sempre)."""
    if not os.getenv("A3_TRANSCRICOES_REDATOR"):
        return ""
    textos = corpus.transcripts(session.chosen_creator)
    bloco = "\n\n".join(f"Transcrição {i}:\n{t}" for i, t in enumerate(textos, 1))
    return f"TRANSCRIÇÕES DE {session.chosen_creator} (escreva como ele fala nelas):\n{bloco}\n\n"


def _no_redator(session: Session):
    def no(estado: Estado) -> dict:
        correcao = ""
        if estado.get("rejeicoes"):
            correcao = ("\n\nA tentativa anterior foi rejeitada. Corrija: "
                        + estado["rejeicoes"][-1])
        papel = ("Você escreve roteiros falados na voz de outra pessoa." if _sem_molde() or _redator_sem_molde()
                 else "Você escreve roteiros de vídeo curto na voz de outra pessoa.")
        if formato_xml():  # 22/10 (item 33): o mesmo conteúdo em blocos XML, com a proibição de copiar
            transc = corpus.transcripts(session.chosen_creator) if os.getenv("A3_TRANSCRICOES_REDATOR") else None
            ficha_regra = os.getenv("PROMPT_FORMATO", "").strip().lower() == "xml_ficha"  # 23/10, P23
            abertura = os.getenv("PROMPT_FORMATO", "").strip().lower() == "xml_abertura"  # 23/10, P25
            onde = "na ficha de estilo" if ficha_regra else "em <style>"
            session.final_script = gr.normalize(_executar(session, papel, pedido_xml(
                {"tema": session.topic, "gancho": session.chosen_hook, "pesquisa": session.research_report},
                transc, ([f"Escreva na voz de {session.chosen_creator} seguindo esta ficha de estilo, inclusive os "
                          "números de como ele abre e termina os vídeos:\n" + _bloco_estilo(session)] if ficha_regra else [])
                + ([numeros_de_forma(session.chosen_creator),
                    "A primeira frase do roteiro segue esses números, e não o formato do gancho: se o criador abre com "
                    "pergunta em menos da metade dos vídeos, não abra com pergunta; diga o gancho como afirmação."]
                   if abertura else [])
                + regras_sem_copia(f"{onde} e em <examples>" if transc else f"{onde}, inclusive nos trechos citados")
                + [load_prompt("escrita.md").strip(),
                   f"Escreva o roteiro completo em {language_name()}, {frase_gancho()}.",
                   f"Devolva apenas o roteiro, em texto corrido, sem tags, título ou comentário.{correcao}"],
                estilo="" if ficha_regra else _bloco_estilo(session)), None, "roteiro"))
            return {"entregues": ["redator"]}
        session.final_script = gr.normalize(_executar(
            session,
            papel,
            f"Escreva o roteiro completo em {language_name()} usando este gancho: "
            f"\"{session.chosen_hook}\".\n\n"
            f"PESQUISA:\n{session.research_report}\n\n"
            f"{_bloco_estilo(session)}\n\n"
            + _transcricoes_redator(session) +
            f"{load_prompt('escrita.md').strip()}\n\n"
            f"Devolva apenas o roteiro.{correcao}",
            None, "roteiro"))
        return {"entregues": ["redator"]}
    return no


def _no_revisor(session: Session):
    """Guarda de saída — a MESMA de A1 e A2, com a reescrita virando rota.

    A diferença é só de forma: aqui a nova tentativa não é uma chamada aninhada
    dentro da etapa de escrita, é o supervisor mandando o trabalho de volta ao
    redator. A política de quantas tentativas e o que reprova continua inteira
    em `core/guardrails.py`, que é o que mantém as três arquiteturas sob a mesma
    régua.
    """
    def no(estado: Estado) -> dict:
        veredito = gr.check_script(session.final_script, session.metrics,
                                   session.language)
        if veredito.ok:
            session.stage = "done"
            return {"entregues": ["revisor"]}

        reescritas = len(estado.get("rejeicoes", []))
        if reescritas >= GUARDRAIL_MAX_REPAIRS:
            session.final_script = veredito.message
            session.stage = "blocked"
            return {"entregues": ["revisor"]}

        session.metrics.record_repair(veredito.rule)
        return {
            "entregues": ["revisor"],
            "rejeicoes": [gr.repair_instruction(veredito, session.language)],
        }
    return no


# --------------------------------------------------------------------------- #
# Montagem
# --------------------------------------------------------------------------- #
def construir(session: Session, com_estilo: bool = True):
    """Compila o grafo desta sessão.

    O grafo fecha sobre a `Session`: o estado do LangGraph carrega roteamento e
    o conteúdo fica no objeto que já é persistido pelas outras arquiteturas.

    `com_estilo=False` monta a condição de ablação: o nó do estilista sai do
    grafo e o redator recebe só o nome do criador, sem nunca ver as
    transcrições. Serve de piso de comparação — mede quanto do resultado vem do
    corpus e quanto vem do modelo já conhecer aquele criador.
    """
    session.architecture = "A3"
    session.style_source = "corpus" if com_estilo else "nenhuma"
    if not session.language:
        session.language = OUTPUT_LANGUAGE

    fabricas = {
        "supervisor": lambda s: _no_supervisor(s, com_estilo),
        "pesquisador": _no_pesquisador,
        "curador": _no_curador,
        "estilista": _no_estilista,
        "estrategista": _no_estrategista,
        "redator": _no_redator,
        "revisor": _no_revisor,
    }
    if not com_estilo:
        del fabricas["estilista"]
    especialistas = [n for n in ESPECIALISTAS if n in fabricas]

    g = StateGraph(Estado)
    for nome, fabrica in fabricas.items():
        g.add_node(nome, fabrica(session))

    g.add_edge(START, "supervisor")
    g.add_conditional_edges(
        "supervisor", lambda e: e["proximo"],
        {**{n: n for n in especialistas}, "fim": END})
    for nome in especialistas:
        g.add_edge(nome, "supervisor")

    # O checkpointer é requisito do `interrupt()`; em memória basta, porque a
    # persistência de verdade é o transcript gravado em `results/`.
    grafo = g.compile(checkpointer=InMemorySaver())
    # 22/10: no LangSmith, a execução do grafo leva o nome do tema e a sessão (thread) desta geração
    return grafo.with_config(**obs.config_grafo(session)) if obs.ativo() else grafo


def barrar_pedido(session: Session, topic: str) -> str | None:
    """Guarda de entrada, antes de o grafo rodar.

    Mesma checagem de A1 e A2 — um pedido fora de escopo não deve custar nem uma
    chamada de supervisor. Devolve a mensagem de contorno quando barra, e None
    quando o pedido passa.
    """
    session.architecture = "A3"
    session.topic = topic
    session.language = OUTPUT_LANGUAGE

    veredito = gr.check_request(topic, session.metrics)
    if veredito.ok:
        return None
    session.final_script = veredito.message
    session.stage = "blocked"
    return veredito.message
