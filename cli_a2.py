"""Driver de terminal do A2 — o ÚNICO lugar com input()/print().

O núcleo (core/) e a arquitetura (agents/) não fazem I/O; recebem argumentos e
devolvem valores. Um handler FastAPI/Flask futuro substitui este arquivo: uma rota
por etapa, `Session.from_dict(request.json)` na entrada e `session.to_dict()` na saída.
"""
import terminal
from agents import a2_react as a2
from core import observability as obs
from core.repo import JsonRepo
from core.session import Session


def main() -> None:
    terminal.preparar()
    repo = JsonRepo("results")
    session = Session()

    topic = terminal.ler("Tema do Reel: ").strip()

    # Etapa 1 — pesquisa
    print("\n=== PESQUISA ===\n")
    print(a2.step_research(session, topic))

    # Guarda de entrada barrou o pedido: encerra sem seguir o fluxo.
    if session.stage == "blocked":
        _resumo(session, repo)
        return

    # Checkpoint 1 — aprovar/editar
    edits = terminal.ler("\nAjustes na pesquisa? (enter = aprovar): ").strip()
    if edits:
        print("\n=== PESQUISA REVISADA ===\n")
        print(a2.step_confirm_research(session, edits))
    else:
        a2.step_confirm_research(session, None)

    # Etapa 2 — criadores
    creators = a2.step_list_creators(session)
    print("\n=== CRIADORES ===")
    for c in creators:
        print(f"  - {c}")

    # Checkpoint 2 — escolher criador
    creator = terminal.ler("\nEscolha o criador: ").strip()
    a2.step_pick_creator(session, creator)

    # Etapa 3 — hooks
    hooks = a2.step_hooks(session)
    print("\n=== HOOKS ===")
    for i, h in enumerate(hooks, 1):
        print(f"  {i}. {h}")

    # Checkpoint 3 — escolher hook
    hook_id = int(terminal.ler("\nEscolha o hook (número): ").strip())

    # Etapa 4 — roteiro
    print("\n=== ROTEIRO ===\n")
    print(a2.step_write(session, hook_id))

    _resumo(session, repo)


def _resumo(session: Session, repo: JsonRepo) -> None:
    """Persiste o transcript com o custo calculado e imprime o rodapé."""
    transcript = session.to_dict()
    transcript["metrics"]["cost_usd"] = session.metrics.cost_usd
    path = repo.store(transcript)

    m = session.metrics
    print(f"\n--- métricas: {m.n_llm_calls} chamadas | {m.prompt_tokens}+{m.completion_tokens} tokens "
          f"| ~US${m.cost_usd} | {m.elapsed_s:.1f}s")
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
