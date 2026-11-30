"""Ajusta o ambiente para uma execução em português.

Importar este módulo **antes de qualquer outro do projeto** é o que faz efeito. O
idioma é resolvido no momento em que `core/config.py` é importado, e os demais
módulos leem a constante uma vez e guardam o valor — mudar depois não muda nada.
Por isso a atribuição está no topo, fora de função, e por isso os lançadores
`cli_a1pt.py`, `cli_a2pt.py` e `cli_a3pt.py` importam este módulo primeiro.

Não substitui os drivers em inglês: eles continuam intactos e são chamados por
baixo, só que com o ambiente ajustado.
"""
import os

# Primeira coisa do módulo. Não mover para dentro de função.
os.environ.setdefault("OUTPUT_LANGUAGE", "pt")


def anunciar(arquitetura: str) -> list[str]:
    """Mostra em que pé está o corpus antes de gastar chamada.

    Falhar aqui, com a instrução de como coletar, é melhor do que deixar o
    agente descobrir no meio do fluxo que não há criador nenhum para imitar.
    """
    from core import corpus
    from core.config import OUTPUT_LANGUAGE
    from core.prompting import language_name

    criadores = corpus.creators()
    if not criadores:
        raise SystemExit(
            f"Não há corpus em {OUTPUT_LANGUAGE!r}.\n"
            f"Colete e transcreva antes:\n"
            f"  uv run python collector.py --creator CienciaTodoDia\n"
            f"  uv run python transcripter.py --language pt --creator CienciaTodoDia")

    print(f"Idioma: {language_name()}  ·  Arquitetura: {arquitetura}")
    print(f"Criadores no corpus: {', '.join(criadores)}")
    print()
    return criadores
