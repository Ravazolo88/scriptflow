"""Driver de terminal da A3 — o ÚNICO lugar com input()/print().

O grafo não sabe que existe um terminal: ele pausa nos `interrupt()` e devolve o
que precisa perguntar. Quem traduz isso em pergunta é este arquivo, e é só ele
que um front web precisaria substituir.

    python cli_a3.py
    python cli_a3.py --pesquisa results/20260911-094126_A3_9460877d.json
"""
import argparse
import json
from pathlib import Path

from langgraph.types import Command

import terminal
from agents import a3_supervisor as a3
from core import observability as obs
from core.repo import JsonRepo
from core.session import Session

_ROOT = Path(__file__).resolve().parent


def _carregar_pesquisa(caminho: str) -> str:
    """Relatório de pesquisa de uma execução anterior.

    Existe para segurar a pesquisa constante enquanto se olha outra coisa — o
    efeito do criador nos ganchos, por exemplo. Sem isso, cada execução refaz a
    busca e reescreve o relatório, e aí não dá para saber se a diferença no
    roteiro veio da escolha ou do texto de partida ter mudado.

    Aceita o transcript salvo em `results/` ou um arquivo de texto solto.
    """
    p = Path(caminho)
    if not p.is_absolute():
        p = _ROOT / p
    if not p.exists():
        raise SystemExit(f"{p} não existe.")

    bruto = p.read_text(encoding="utf-8")
    texto = ((json.loads(bruto).get("research_report") or "")
             if p.suffix == ".json" else bruto).strip()
    if not texto:
        raise SystemExit(f"{p} não tem relatório de pesquisa dentro.")
    return texto


def _salvar_pesquisa(caminho: str, relatorio: str) -> bool:
    """Guarda o relatório aprovado para as próximas execuções reusarem."""
    p = Path(caminho)
    if not p.is_absolute():
        p = _ROOT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(relatorio, encoding="utf-8")
    print(f"\n  > pesquisa salva em {caminho} "
          f"(reuse com --pesquisa {caminho})")
    return True


def _perguntar(pedido: dict) -> str:
    """Traduz um checkpoint do grafo numa pergunta de terminal."""
    print(f"\n=== {pedido.get('titulo', 'CHECKPOINT').upper()} ===\n")

    if pedido.get("aviso"):
        print(f"  ! {pedido['aviso']}\n")
    if pedido.get("conteudo"):
        print(pedido["conteudo"])
    for i, opcao in enumerate(pedido.get("opcoes") or [], 1):
        print(f"  {i}. {opcao}")

    return terminal.ler(f"\n{pedido.get('pergunta', 'Resposta')}: ").strip()


def _confirmar(session: Session, antes: tuple[str, str]) -> None:
    """Ecoa o que a resposta virou, antes de o fluxo seguir.

    O número digitado é resolvido dentro do grafo, então sem este eco a pessoa
    não teria como saber se o "1" virou o criador que ela queria — ou se não
    virou criador nenhum.
    """
    criador, gancho = antes
    if session.chosen_creator and session.chosen_creator != criador:
        print(f"\n  > criador escolhido: {session.chosen_creator}")
    if session.chosen_hook and session.chosen_hook != gancho:
        print(f"\n  > gancho escolhido: {session.chosen_hook}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Roda a A3 (multiagente com supervisor).")
    ap.add_argument("--pesquisa", metavar="ARQUIVO",
                    help="reaproveita o relatório de pesquisa de uma execução "
                         "anterior (results/*.json ou arquivo de texto)")
    ap.add_argument("--salvar-pesquisa", metavar="ARQUIVO",
                    help="grava o relatório aprovado num arquivo de texto, "
                         "para reusar com --pesquisa nas próximas execuções")
    ap.add_argument("--sem-estilo", action="store_true",
                    help="condição de ablação: não lê as transcrições do "
                         "criador; o redator recebe só o nome dele")
    args = ap.parse_args()

    terminal.preparar()
    repo = JsonRepo("results")
    session = Session()

    topic = terminal.ler("Tema do Reel: ").strip()

    # Guarda de entrada, antes de qualquer chamada ao modelo.
    barrado = a3.barrar_pedido(session, topic)
    if barrado:
        print(f"\n{barrado}")
        _resumo(session, repo)
        return

    if args.pesquisa:
        # Basta preencher o relatório: o supervisor roteia pelo que falta, então
        # o pesquisador simplesmente não é chamado, e o checkpoint dele também
        # não acontece. Nenhuma bifurcação nova no grafo.
        session.research_report = _carregar_pesquisa(args.pesquisa)
        session.stage = "research_confirmed"
        print(f"\nPesquisa reaproveitada de {args.pesquisa} "
              f"({len(session.research_report.split())} palavras). "
              f"O pesquisador não roda.")

    if args.sem_estilo:
        print("\nAblação: as transcrições do criador não serão lidas.")

    grafo = a3.construir(session, com_estilo=not args.sem_estilo)
    config = {"configurable": {"thread_id": session.session_id},
              "recursion_limit": 60}

    salvo = False
    estado = grafo.invoke({"proximo": ""}, config=config)
    while "__interrupt__" in estado:
        resposta = _perguntar(estado["__interrupt__"][0].value)
        antes = (session.chosen_creator, session.chosen_hook)
        estado = grafo.invoke(Command(resume=resposta), config=config)
        _confirmar(session, antes)

        # Grava assim que o relatório existe, e não no fim: se a execução for
        # abandonada depois, a pesquisa já está guardada e não precisa ser
        # refeita (nem paga de novo).
        if (args.salvar_pesquisa and not args.pesquisa
                and session.research_report and not salvo):
            salvo = _salvar_pesquisa(args.salvar_pesquisa,
                                     session.research_report)

    print("\n=== ROTEIRO ===\n")
    print(session.final_script)
    _resumo(session, repo)


def _resumo(session: Session, repo: JsonRepo) -> None:
    """Persiste o transcript com o custo calculado e imprime o rodapé."""
    transcript = session.to_dict()
    transcript["metrics"]["cost_usd"] = session.metrics.cost_usd
    path = repo.store(transcript)

    m = session.metrics
    print(f"\n--- métricas: {m.n_llm_calls} chamadas | "
          f"{m.prompt_tokens}+{m.completion_tokens} tokens "
          f"| ~US${m.cost_usd} | {m.elapsed_s:.1f}s")
    print(f"--- voz do criador: {session.style_source} "
          f"| criador: {session.chosen_creator or '(nenhum)'}")

    if session.supervisor_log:
        desvios = [d for d in session.supervisor_log
                   if d["proposto"] != d["aceito"]]
        rota = " → ".join(d["aceito"] for d in session.supervisor_log)
        print(f"--- supervisor: {len(session.supervisor_log)} decisão(ões), "
              f"{len(desvios)} fora da rota | {rota}")

    if m.guardrail_events:
        regras = ", ".join(f"{e['phase']}:{e['rule']}" for e in m.guardrail_events)
        print(f"--- guardrails: {len(m.guardrail_events)} disparo(s) "
              f"({m.n_repair_calls} reescrita[s]) | {regras}")
    if m.web_sources:
        n_links = sum(len(b["urls"]) for b in m.web_sources)
        print(f"--- busca web: {len(m.web_sources)} consulta(s), {n_links} link(s) gravados no "
              f"transcript | alertas de vídeo/transcrição: {len(m.web_alerts)}")
        for u in m.web_alerts:
            print(f"    ALERTA: {u}")

    if obs.ativo():
        print("--- auditoria: chamadas enviadas ao Langfuse")
    obs.encerrar()
    print(f"--- salvo em: {path}")


if __name__ == "__main__":
    main()
