"""A3 — multiagente com supervisor com o corpus e a saída em português.

Mesmo driver de sempre; muda só o idioma do estudo, que passa a ser o português —
o que significa outro corpus, não tradução. O `import idioma_pt` precisa vir
antes de qualquer outro import do projeto: é ele que ajusta o ambiente enquanto
`core/config.py` ainda não foi carregado.

    uv run python cli_a3pt.py
    uv run python cli_a3pt.py --pesquisa pesquisas/lua.md --sem-estilo
"""
import idioma_pt  # primeiro: ajusta o idioma antes dos demais imports

import cli_a3  # noqa: E402


def main() -> None:
    idioma_pt.anunciar("A3 — multiagente com supervisor")
    cli_a3.main()


if __name__ == "__main__":
    main()
