"""Rastreabilidade e provedores com o modelo dublado — sem API, sem custo (19/10).

Diferente do test_a3.py, que troca `core.llm.chat` inteiro, aqui só o cliente do provedor é
falso: a chamada passa pelo `core/llm.py` de verdade, e assim o teste confere que cada chamada,
ferramenta, entrega e decisão entra no rastro da geração (core/rastro.py) nas três arquiteturas.
Também confere as regras de core/provedores.py.

    python test_rastro.py
"""
import json
import os
import sys
from types import SimpleNamespace as NS

os.environ["GERADOR"] = "deepseek/deepseek-v4.1-flash"  # o gerador do TCC, para a trava do checkpoint valer
os.environ["GEN_RACIOCINIO"] = "0"  # confere o caminho que desliga o raciocínio (o padrão é ligado, sem pedir nada)

from core import corpus, provedores, rastro, tools

ROTEIRO = "O céu parece azul porque a luz do sol se espalha no ar e o azul se espalha mais. " * 12
_falhas: list[str] = []


def checar(cond: bool, descricao: str) -> None:
    print(("  [ok  ] " if cond else "  [FALHA] ") + descricao)
    if not cond:
        _falhas.append(descricao)


# ------------------------------------------------------------ modelo dublado ---
def responder(messages, ferramentas):
    sistema = messages[0]["content"]
    pedido = next(m["content"] for m in reversed(messages) if m["role"] == "user") or ""
    acabou_de_usar = messages[-1]["role"] == "tool"
    nomes = [t["function"]["name"] for t in (ferramentas or [])]
    if "SUPERVISOR" in sistema:
        for marca, quem in (("Relatório de pesquisa: faltando", "pesquisador"), ("Criador escolhido: (nenhum)", "curador"),
                            ("Ficha de estilo: faltando", "estilista"), ("gancho escolhido: (nenhum)", "estrategista"),
                            ("Roteiro: faltando", "redator")):
            if marca in pedido:
                return json.dumps({"proximo": quem, "porque": "fluxo"}), None
        return json.dumps({"proximo": "revisor", "porque": "fluxo"}), None
    if ("roteiro completo" in pedido or "Escreva o roteiro agora" in pedido or "outra pessoa" in sistema
            or ("<instructions>" in pedido and "roteiro" in pedido)):
        return ROTEIRO, None
    for marca, ferr, args in (("ETAPA 1", "tavily_search", {"query": "por que o céu é azul"}),
                              ("Pesquise o tema", "tavily_search", {"query": "por que o céu é azul"}),
                              ("ETAPA 2", "list_available_creators", {}),
                              ("ETAPA 3", "get_creator_transcriptions", {"creator_name": "CriadorA"})):
        if marca in pedido and ferr in nomes and not acabou_de_usar:
            return "", [(ferr, args)]
    if "ETAPA 3" in pedido or "primeira frase" in sistema:
        return "\n".join(f"{i}. Gancho número {i}" for i in range(1, 11)), None
    if "ETAPA 1" in pedido or "Pesquise o tema" in pedido:
        return "# Relatório\n- a luz azul se espalha mais\n[fonte](http://exemplo.org/ceu)", None
    if "organiza a base" in sistema:
        return "CriadorA", None
    if "analisa a voz" in sistema:
        return "Frases curtas. Abre informando. Fecha sem pedir comentário.", None
    return "Certo.", None


class Cliente:
    def __init__(self, modelo_servido):
        self.servido = modelo_servido
        self.chat = NS(completions=NS(create=self.create))

    def create(self, **kw):
        texto, pedidos = responder(kw["messages"], kw.get("tools"))
        tcs = [NS(id=f"c{i}", function=NS(name=n, arguments=json.dumps(a))) for i, (n, a) in enumerate(pedidos or [])]
        return NS(model=self.servido, usage=NS(prompt_tokens=sum(len(m.get("content") or "") for m in kw["messages"]) // 4,
                                               completion_tokens=len(texto) // 4, cost=None, model_extra={}),
                  choices=[NS(message=NS(content=texto, tool_calls=tcs or None))])


provedores.cliente = lambda modelo=None, nome_provedor=None, instrumentado=True: Cliente(modelo or "x")
tools.DISPATCH["tavily_search"] = lambda query, max_results=5: "**Summary:** luz\n- [fonte](http://exemplo.org/ceu)\n  texto"
tools.DISPATCH["list_available_creators"] = lambda: "CriadorA, CriadorB"
tools.DISPATCH["get_creator_transcriptions"] = lambda creator_name: "Transcrição de exemplo " * 50
corpus.creators = lambda language=None: ["CriadorA", "CriadorB"]
corpus.transcripts = lambda creator, language=None: ["Transcrição de exemplo do criador. " * 20]

from agents import a1_fewshot as a1, a2_react as a2, a3_supervisor as a3  # noqa: E402
from core.session import Session  # noqa: E402
from langgraph.types import Command  # noqa: E402


def tipos(s):
    return [e["tipo"] for e in s.metrics.rastro]


def main() -> int:
    print("== provedores")
    checar(provedores.provedor("gpt-6-luna") == "openai", "nome sem / vai para a OpenAI")
    checar(provedores.provedor("deepseek/deepseek-v4.1-flash") == "openrouter", "nome com / vai para o OpenRouter")
    checar(provedores.provedor("openai/gpt-6-luna") == "openrouter", "o luna pelo OpenRouter é só trocar o nome")
    for nome in ("anthropic/claude-sonnet-5.5", "claude-sonnet-5-5", "openrouter/claude-x"):
        try:
            provedores.provedor(nome)
            checar(False, f"recusa {nome}")
        except ValueError:
            checar(True, f"recusa {nome}")
    ce = provedores.corpo_extra("deepseek/deepseek-v4.1-flash")
    checar(ce.get("usage") == {"include": True}, "OpenRouter pede o custo cobrado de volta")
    checar(provedores.corpo_extra("gpt-6-luna") is None, "OpenAI não recebe corpo extra")

    print("== trava do checkpoint e raciocínio")
    from core import llm
    from core.metrics import Metrics
    pedidos = []
    original = provedores.cliente
    for servido, deve_parar in (("deepseek/deepseek-v4.1-flash", False), ("deepseek/deepseek-v4.1-flash-20260910", False),
                                ("deepseek/deepseek-v4.1-flash-1017", True), ("deepseek/deepseek-v4.1-flash-20261017", True)):
        c = Cliente(servido)
        criar = c.create
        c.chat = NS(completions=NS(create=lambda **kw: (pedidos.append(kw), criar(**kw))[1]))
        provedores.cliente = lambda modelo=None, nome_provedor=None, instrumentado=True, c=c: c
        try:
            llm.chat([{"role": "user", "content": "oi"}], None, Metrics(), etapa="roteiro")
            parou = False
        except RuntimeError:
            parou = True
        checar(parou == deve_parar, f"servido {servido}: {'para' if deve_parar else 'segue'}")
    provedores.cliente = original
    checar(all(p.get("extra_body", {}).get("reasoning") == {"enabled": False} for p in pedidos),
           "a geração pelo OpenRouter desliga o raciocínio")

    print("== A1")
    s = Session()
    a1.generate_script(s, "por que o céu é azul", "CriadorA")
    t = tipos(s)
    checar(t.count("modelo") == 1 and t[-1] == "etapa", f"uma chamada e uma entrega ({t})")
    ev = s.metrics.rastro[-1]
    checar(ev["recebeu_chars"]["exemplos"] == 1 and ev["entregou_chars"] > 500, "entrega com exemplos e roteiro")
    checar(s.metrics.rastro[0]["etapa"] == "geracao", "a chamada da A1 sai com o rótulo geracao")

    print("== A2")
    s = Session()
    a2.step_research(s, "por que o céu é azul")
    a2.step_confirm_research(s, None)
    a2.step_list_creators(s)
    a2.step_pick_creator(s, "CriadorA")
    a2.step_hooks(s)
    a2.step_write(s, 1)
    r = s.metrics.rastro
    ferr = [e for e in r if e["tipo"] == "ferramenta"]
    checar({e["nome"] for e in ferr} >= {"tavily_search", "get_creator_transcriptions"}, "busca e leitura das transcrições no rastro")
    checar(any(e["nome"] == "tavily_search" and e.get("links") == 1 and e["etapa"] == "pesquisa" for e in ferr),
           "a busca guarda o pedido, a etapa e os links")
    ctx = [e["recebeu_chars"]["contexto acumulado"] for e in r if e["tipo"] == "etapa"]
    checar(ctx == sorted(ctx) and len(ctx) >= 4, f"o contexto da A2 só cresce ({ctx})")
    checar(s.final_script and s.stage == "done", "A2 termina")

    print("== A3")
    s = Session()
    assert a3.barrar_pedido(s, "por que o céu é azul") is None
    grafo = a3.construir(s)
    cfg = {"configurable": {"thread_id": s.session_id}, "recursion_limit": 60}
    est = grafo.invoke({"proximo": ""}, config=cfg)
    for resp in ["", "1", "3"]:
        if "__interrupt__" not in est:
            break
        est = grafo.invoke(Command(resume=resp), config=cfg)
    r = s.metrics.rastro
    dec = [e for e in r if e["tipo"] == "decisao"]
    checar(len(dec) == len(s.supervisor_log) and dec, f"cada decisão do supervisor no rastro ({len(dec)})")
    red = [e for e in r if e["tipo"] == "etapa" and e["etapa"] == "roteiro"]
    checar(bool(red), "a entrega do redator está no rastro")
    if red:
        viu = red[-1].get("viu", [])
        checar("pesquisa" in viu and "gancho" in viu and "transcrições do criador" not in viu,
               f"o redator vê pesquisa e gancho, e não as transcrições ({viu})")
    checar(any(e["tipo"] == "ferramenta" and e["etapa"] == "pesquisa" for e in r), "a busca do pesquisador no rastro")
    res = rastro.resumo(s.metrics)
    checar("roteiro" in res and res["roteiro"]["chamadas"] >= 1, "resumo por etapa")
    checar(json.loads(json.dumps(s.to_dict()))["metrics"]["rastro"] == r, "o rastro vai junto da sessão para o JSON")
    tempos = [e["t_s"] for e in r]
    checar(tempos == sorted(tempos) and [e["n"] for e in r] == list(range(1, len(r) + 1)), "eventos em ordem")

    print(f"\n{'tudo certo' if not _falhas else str(len(_falhas)) + ' falha(s)'}")
    return 1 if _falhas else 0


if __name__ == "__main__":
    sys.exit(main())
