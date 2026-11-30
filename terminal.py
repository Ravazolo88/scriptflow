"""Leitura de terminal à prova de acento.

Existe por causa de um defeito que só aparecia tarde: o Python abre o `stdin`
com o tratamento de erro `surrogateescape`, que guarda byte inválido como um
caractere impossível de reenviar. Quem digitasse um acento num terminal que não
manda UTF-8 limpo escrevia o tema, via a pesquisa começar, e só então recebia um
`UnicodeEncodeError` vindo de dentro da biblioteca HTTP — longe da causa.

A correção é recuperar os bytes originais e tentar decodificá-los de novo pelas
codificações que aparecem na prática. Fica aqui, ao lado dos drivers, porque
este é o único lugar do projeto que fala com o terminal.
"""
import sys

# Ordem de tentativa: primeiro a que o terminal deveria estar usando, depois as
# duas do Windows que sobram quando ele não está.
_CODIFICACOES = ("utf-8", "cp1252", "latin-1")


def sanear(texto: str) -> str:
    """Devolve um texto que com certeza pode ser enviado em UTF-8.

    Sem byte inválido, devolve o mesmo texto. Com byte inválido, reconstrói os
    bytes e tenta decodificá-los de novo; se nenhuma tentativa funcionar, troca
    o que sobrou pelo caractere de substituição em vez de deixar quebrar.
    """
    if not texto:
        return texto
    try:
        texto.encode("utf-8")
        return texto
    except UnicodeEncodeError:
        pass

    brutos = texto.encode("utf-8", "surrogateescape")
    for codec in _CODIFICACOES:
        try:
            return brutos.decode(codec)
        except UnicodeDecodeError:
            continue
    return brutos.decode("utf-8", "replace")


def ler(mensagem: str = "") -> str:
    """`input()` com o saneamento aplicado."""
    return sanear(input(mensagem))


def preparar() -> None:
    """Põe a saída em UTF-8 tolerante, para acento não derrubar um `print`.

    A entrada continua com `surrogateescape` de propósito: é o que preserva os
    bytes originais para o `sanear` poder recuperá-los.
    """
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass  # fluxo redirecionado que não aceita reconfiguração
