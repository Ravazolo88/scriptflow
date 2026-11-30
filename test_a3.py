"""Bateria da A3 com o modelo dublado — sem API, sem custo.

Roda o grafo inteiro trocando `core.llm.chat` e `core.tools.run_tool` por
funções falsas. Não testa a qualidade do texto (isso é a avaliação do TCC);
testa o que o grafo promete: que cada especialista recebe só as suas
ferramentas, que os checkpoints humanos não repetem trabalho já feito, que a
reprovação do guardrail volta ao redator uma única vez e que um supervisor que
erra a rota não muda o resultado.

    python test_a3.py
"""
import json
import sys

from core import corpus, llm, observability as obs, tools

# Liga os rótulos de auditoria sem exigir Langfuse configurado — é assim que o
# teste consegue verificar que cada chamada sai etiquetada com a sua etapa.
obs.ativo = lambda: True

CHAMADAS: list[dict] = []
SUPERVISOR_ESPERTO = True

ROTEIRO_BOM = "The sky looks blue because sunlight scatters in the air. " * 20


def fake_chat(messages, tls, metrics, tool_choice="auto", trace=None, etapa=""):
    """Responde como o modelo responderia, sem sair da máquina."""
    sistema = messages[0]["content"]
    ultimo = messages[-1]["content"]
    CHAMADAS.append({
        "etapa": ((trace or {}).get("langsmith_extra") or trace or {}).get("name", "SEM-ROTULO"),
        "tools": tuple(t["function"]["name"] for t in (tls or [])),
    })
    metrics.record_call(100, 50)

    def r(txt):
        return {"role": "assistant", "content": txt}

    if "SUPERVISOR" in sistema:
        if not SUPERVISOR_ESPERTO:
            return r('{"proximo":"redator","porque":"chute"}')
        if "Relatório de pesquisa: faltando" in ultimo:
            proximo = "pesquisador"
        elif "Criador escolhido: (nenhum)" in ultimo:
            proximo = "curador"
        elif "Ficha de estilo: faltando" in ultimo:
            proximo = "estilista"
        elif "gancho escolhido: (nenhum)" in ultimo:
            proximo = "estrategista"
        elif "Roteiro: faltando" in ultimo:
            proximo = "redator"
        else:
            proximo = "revisor"
        return r(json.dumps({"proximo": proximo, "porque": "fluxo"}))

    # A ordem importa: os papéis compartilham palavras — "voice" aparece no
    # estilista e no redator —, então casa-se pelo trecho exclusivo de cada um.
    if "outra pessoa" in sistema:
        # 1ª tentativa curta (reprova no guardrail), 2ª dentro da faixa.
        n = sum(1 for c in CHAMADAS if c["etapa"].endswith(":roteiro"))
        return r("Roteiro curto demais." if n == 1 else ROTEIRO_BOM)
    if "pesquisa temas" in sistema and "RETORNO:" in ultimo:  # 24/10: revisão pedida no checkpoint da pesquisa
        n = sum(1 for c in CHAMADAS if c["etapa"].endswith(":pesquisa_revisada")) - 1
        return r(f"# Relatório revisado {n}\n- fato prático\n[fonte](http://exemplo)")
    if "pesquisa temas" in sistema:
        return r("# Relatório\n- fato um\n[fonte](http://exemplo)")
    if "organiza a base" in sistema:
        return r("CriadorA, CriadorB")
    if "analisa a voz" in sistema:
        return r("Frases curtas. Abre com pergunta. Fecha com convite.")
    if "primeira frase" in sistema:
        return r("\n".join(f"{i}. Gancho número {i}" for i in range(1, 11)))
    return r("?")


llm.chat = fake_chat
tools.run_tool = lambda nome, args, metrics=None, etapa="": f"[saída dublada de {nome}]"
corpus.creators = lambda language=None: ["CriadorA", "CriadorB"]

# Os módulos já importaram os nomes; redireciona as referências deles também.
from agents import a3_supervisor as a3  # noqa: E402  (depois das substituições)
from core.session import Session        # noqa: E402
from langgraph.types import Command     # noqa: E402

a3.chat, a3.run_tool, a3.corpus = fake_chat, tools.run_tool, corpus


def _rodar(supervisor_esperto: bool, respostas: list[str] | None = None,
           com_estilo: bool = True) -> tuple[Session, int]:
    global SUPERVISOR_ESPERTO
    SUPERVISOR_ESPERTO = supervisor_esperto
    CHAMADAS.clear()

    # Padrão: aprova a pesquisa, escolhe o criador pelo NÚMERO da lista (que é
    # como a pessoa responde de verdade) e o gancho 3.
    respostas = respostas or ["", "1", "3"]

    session = Session()
    assert a3.barrar_pedido(session, "por que o céu é azul") is None, \
        "a guarda de entrada barrou um pedido legítimo"

    grafo = a3.construir(session, com_estilo=com_estilo)
    config = {"configurable": {"thread_id": session.session_id},
              "recursion_limit": 60}

    estado = grafo.invoke({"proximo": ""}, config=config)
    n = 0
    while "__interrupt__" in estado:
        estado = grafo.invoke(Command(resume=respostas[n]), config=config)
        n += 1
    return session, n


_falhas: list[str] = []


def _checar(condicao: bool, descricao: str) -> None:
    print(("  [ok  ] " if condicao else "  [FALHA] ") + descricao)
    if not condicao:
        _falhas.append(descricao)


def main() -> None:
    rotas = []

    for esperto in (True, False):
        titulo = "supervisor que acerta" if esperto else "supervisor que erra sempre"
        print(f"\n{titulo}\n" + "-" * len(titulo))

        s, n_checkpoints = _rodar(esperto)
        rota = [d["aceito"] for d in s.supervisor_log]
        fora = sum(1 for d in s.supervisor_log if d["proposto"] != d["aceito"])
        etapas = [c["etapa"] for c in CHAMADAS]
        rotas.append(rota)

        # Setas Unicode não passam no console padrão do Windows (cp1252).
        print("  rota: " + " -> ".join(rota))

        _checar(n_checkpoints == 3, f"três checkpoints humanos (deu {n_checkpoints})")
        for etapa in ("pesquisa", "criadores", "hooks"):
            n = etapas.count(f"A3:{etapa}")
            _checar(n == 1, f"o checkpoint não repete a etapa '{etapa}' (deu {n})")
        _checar(s.chosen_creator == "CriadorA",
                f"o número da lista vira o nome do criador ({s.chosen_creator!r})")
        _checar(s.chosen_hook == "Gancho número 3",
                f"o gancho escolhido é o do humano ({s.chosen_hook!r})")
        _checar(rota.count("redator") == 2,
                f"a reprovação devolve ao redator uma vez (deu {rota.count('redator')})")
        _checar(s.metrics.n_repair_calls == 1,
                f"a reescrita é contabilizada à parte (deu {s.metrics.n_repair_calls})")
        _checar(s.stage == "done", f"termina aprovado (stage={s.stage})")
        _checar(s.final_script.startswith("The sky"),
                "o roteiro entregue é a versão corrigida")

        por_no = {c["etapa"]: c["tools"] for c in CHAMADAS if c["tools"]}
        _checar(por_no.get("A3:pesquisa") == ("tavily_search",),
                "o pesquisador só alcança a busca web")
        _checar(por_no.get("A3:estilo") == ("get_creator_transcriptions",),
                "o estilista só alcança as transcrições")
        _checar("A3:roteiro" not in por_no and "A3:supervisao" not in por_no,
                "redator e supervisor não têm ferramenta nenhuma")
        _checar(bool(json.dumps(s.to_dict())), "o transcript serializa em JSON")
        _checar((fora <= 1) if esperto else (fora >= 5),
                f"os desvios do supervisor ficam registrados ({fora} de {len(rota)})")

    print("\nRobustez do roteamento\n" + "-" * 22)
    _checar(rotas[0] == rotas[1],
            "um supervisor que erra sempre não muda o resultado")

    # Resposta que não corresponde a opção nenhuma tem de repetir a pergunta em
    # vez de seguir adiante — foi assim que uma ficha de estilo vazia chegou até
    # o roteiro na primeira execução real.
    print("\nResposta inválida no checkpoint\n" + "-" * 31)
    s, n = _rodar(True, ["", "naoexiste", "2", "99", "3"])
    etapas = [c["etapa"] for c in CHAMADAS]

    _checar(n == 5, f"a pergunta é refeita até a resposta valer (deu {n})")
    _checar(s.chosen_creator == "CriadorB",
            f"vale a resposta válida, não a inválida ({s.chosen_creator!r})")
    _checar(s.chosen_hook == "Gancho número 3",
            f"o gancho fora da lista não é aceito ({s.chosen_hook!r})")
    _checar(etapas.count("A3:criadores") == 1,
            f"refazer a pergunta não relista os criadores (deu {etapas.count('A3:criadores')})")
    _checar(etapas.count("A3:hooks") == 1,
            f"refazer a pergunta não regera os ganchos (deu {etapas.count('A3:hooks')})")
    _checar("não foi encontrado" not in s.style_notes
            and "not found" not in s.style_notes,
            "a ficha de estilo não é uma mensagem de erro")

    # Condição de ablação: o mesmo fluxo sem nunca ler o criador.
    print("\nAblação (sem ficha de estilo)\n" + "-" * 29)
    s, n = _rodar(True, ["", "1", "3"], com_estilo=False)
    etapas = [c["etapa"] for c in CHAMADAS]
    rota = [d["aceito"] for d in s.supervisor_log]

    print("  rota: " + " -> ".join(rota))
    _checar("estilista" not in rota, "o estilista não entra na rota")
    _checar("A3:estilo" not in etapas, "as transcrições não são lidas")
    _checar(s.style_notes == "", "a sessão fica sem ficha de estilo")
    _checar(s.style_source == "nenhuma",
            f"a condição fica registrada no transcript ({s.style_source!r})")
    _checar(s.chosen_creator == "CriadorA",
            "o criador continua sendo escolhido, só a voz dele não é lida")
    _checar(n == 3, f"os três checkpoints continuam existindo (deu {n})")
    _checar(s.stage == "done", f"termina aprovado (stage={s.stage})")

    s_com, _ = _rodar(True)
    _checar(s_com.style_source == "corpus",
            f"o braço normal fica rotulado 'corpus' ({s_com.style_source!r})")

    # 24/10: pedir ajuste na pesquisa mostra a versão revisada e pergunta de novo, sem refazer revisões já feitas
    print("\najustes na pesquisa\n-------------------")
    global SUPERVISOR_ESPERTO
    SUPERVISOR_ESPERTO = True
    CHAMADAS.clear()
    s = Session()
    a3.barrar_pedido(s, "por que o céu é azul")
    grafo = a3.construir(s, com_estilo=True)
    config = {"configurable": {"thread_id": s.session_id}, "recursion_limit": 60}
    estado = grafo.invoke({"proximo": ""}, config=config)
    mostrados, respostas, n = [], ["mais prático", "mais curto", "", "1", "3"], 0
    while "__interrupt__" in estado:
        v = estado["__interrupt__"][0].value
        mostrados.append((v["checkpoint"], v["titulo"], v.get("conteudo", "")[:30]))
        estado = grafo.invoke(Command(resume=respostas[n]), config=config)
        n += 1
    revisoes = sum(1 for c in CHAMADAS if c["etapa"].endswith(":pesquisa_revisada"))
    pesquisas = sum(1 for c in CHAMADAS if c["etapa"].endswith(":pesquisa"))
    _checar([m[0] for m in mostrados[:3]] == ["pesquisa"] * 3,
            f"a pesquisa volta à confirmação a cada ajuste ({[m[0] for m in mostrados]})")
    _checar(mostrados[1][1] == "Pesquisa revisada" and "revisado 0" in mostrados[1][2],
            f"a 2ª confirmação mostra a versão revisada ({mostrados[1][1:]})")
    _checar("revisado 1" in mostrados[2][2], f"a 3ª mostra a 2ª revisão ({mostrados[2][2]!r})")
    _checar(revisoes == 2, f"cada ajuste custa uma revisão só (deu {revisoes})")
    _checar(pesquisas == 1, f"a pesquisa inicial não se repete (deu {pesquisas})")
    _checar("revisado 1" in s.research_report and s.stage == "done",
            "o roteiro sai da última versão aprovada")

    print("\n" + ("Todas as verificações passaram."
                  if not _falhas else f"{len(_falhas)} verificação(ões) falharam."))
    sys.exit(1 if _falhas else 0)


if __name__ == "__main__":
    main()
