"""Driver de terminal da A1 (few-shot) — o ÚNICO lugar com input()/print() da A1.

A A1 não tem checkpoints nem fluxo: recebe criador, tema e regime de shots, faz uma
única chamada e persiste o transcript (mesma evidência de auditoria da A2, agora
rotulada como arquitetura A1). Um handler web futuro substitui este arquivo.
"""
import terminal
from agents import a1_fewshot as a1
from core import observability as obs
from core.repo import JsonRepo
from core.session import Session
import transcription_reader as tr

# Entrada do usuário -> n_shots aceito por generate_script.
_REGIMES = {"0": 0, "zero": 0, "1": 1, "one": 1, "few": None, "": None}


def main() -> None:
    terminal.preparar()
    repo = JsonRepo("results")
    session = Session()

    print(tr.list_available_creators())
    creator = terminal.ler("Criador a imitar: ").strip()
    topic = terminal.ler("Tema do Reel: ").strip()
    regime_in = terminal.ler(
        "Regime (0 = zero-shot, 1 = one-shot, few = todos) [few]: ").strip().lower()
    n_shots = _REGIMES.get(regime_in, None)

    print(f"\n=== ROTEIRO (A1, {a1._regime_label(n_shots)}) ===\n")
    print(a1.generate_script(session, topic, creator, n_shots))

    transcript = session.to_dict()
    transcript["metrics"]["cost_usd"] = session.metrics.cost_usd
    path = repo.store(transcript)

    m = session.metrics
    print(f"\n--- métricas: {m.n_llm_calls} chamada(s) | "
          f"{m.prompt_tokens}+{m.completion_tokens} tokens | ~US${m.cost_usd} | "
          f"{m.elapsed_s:.1f}s | regime: {session.shot_regime}")
    if m.guardrail_events:
        regras = ", ".join(f"{e['phase']}:{e['rule']}" for e in m.guardrail_events)
        print(f"--- guardrails: {len(m.guardrail_events)} disparo(s) "
              f"({m.n_repair_calls} reescrita[s]) | {regras}")
    if obs.ativo():
        print("--- auditoria: chamadas enviadas ao Langfuse")
    obs.encerrar()
    print(f"--- salvo em: {path}")


if __name__ == "__main__":
    main()
