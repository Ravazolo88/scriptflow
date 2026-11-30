"""Filtro de autoidentificação da interface.

O roteiro é gerado no estilo de um criador real, mas não é fala dele. Quando o texto se
apresenta como o criador ou o canal ("Olá, eu sou Átila Iamarino", "aqui no Manual do Mundo",
"no Nerdologia de hoje"), a interface remove a frase e avisa quem pediu. Vale só para a interface:
as arquiteturas e o programa da rodada não passam por aqui, e os resultados não mudam.

A escolha foi remover a frase, e não reescrevê-la nem barrar o roteiro inteiro: remover é
determinístico, não gasta chamada de modelo e preserva o resto do texto; o aviso mostra o que saiu.
"""
from __future__ import annotations

import re

# criador -> nomes pelos quais o texto pode se apresentar (canal, nome completo, apelido, apresentador)
NOMES_AUTOIDENTIFICACAO: dict[str, list[str]] = {
    "AtilaIamarino": ["Átila Iamarino", "Átila", "Ciência e Cultura"],
    "CienciaTodoDia": ["Ciência Todo Dia", "Pedro Loos"],
    "DrauzioVarella": ["Drauzio Varella", "Drauzio", "Doutor Drauzio", "Dr. Drauzio"],
    "ManualDoMundo": ["Manual do Mundo", "Iberê Thenório", "Mariana Fulfaro"],
    "Nerdologia": ["Nerdologia", "Átila Iamarino", "Altay de Souza"],
    "PauloJubilut": ["Paulo Jubilut", "Jubilut"],
    "VoceSabia": ["Você Sabia", "Você Sabia?"],
}

_ACENTOS = {"a": "aáàâãä", "e": "eéèêë", "i": "iíìîï", "o": "oóòôõö", "u": "uúùûü", "c": "cç"}


def _flex(texto: str) -> str:
    """Regex que ignora maiúsculas, acentos e variações de espaço."""
    saida = []
    for ch in texto:
        b = ch.lower()
        if b in _ACENTOS:
            saida.append(f"[{_ACENTOS[b]}{_ACENTOS[b].upper()}]")
        elif ch == " ":
            saida.append(r"\s+")
        elif ch in ".?":
            saida.append(re.escape(ch) + "?")
        else:
            saida.append(re.escape(ch))
    return "".join(saida)


def _alternativas(nomes) -> str:
    return "(?:" + "|".join(_flex(n) for n in sorted(set(nomes), key=len, reverse=True)) + ")"


def _montar() -> re.Pattern:
    todos = {n for nomes in NOMES_AUTOIDENTIFICACAO.values() for n in nomes}
    pessoas = _alternativas(todos)
    art = r"(?:(?:o|a|do|da)\s+)?"
    apresenta = "|".join(_flex(x) for x in [
        "eu sou", "meu nome é", "me chamo", "aqui é", "aqui quem fala é", "quem fala é", "quem fala aqui é",
        "esse é", "este é", "isso é", "bem-vindo ao", "bem-vindos ao", "bem-vinda ao", "bem-vindas ao",
        "bem vindo ao", "bem vindos ao", "você está no", "voce está no", "e aqui é", "sou"])
    regras = [
        rf"\b(?:{apresenta})\s+{art}{pessoas}\b",                         # "eu sou o Drauzio", "esse é o Nerdologia"
        rf"\baqui\s+(?:n[oa]|no\s+canal)\s+{pessoas}\b",                  # "aqui no Manual do Mundo"
        rf"\bn[oa]\s+{pessoas}\s+de\s+hoje\b",                            # "no Nerdologia de hoje"
        rf"\b{pessoas}\s+aqui\b",                                         # "Nerdologia aqui"
        rf"\b(?:aqui\s+)?n[oa]\s+(?:meu|nosso)\s+canal\b",                # "no meu canal"
        rf"\bfaz\s+aqui\s+n[oa]\s+{pessoas}\b",                           # "o que a gente faz aqui no X"
    ]
    return re.compile("|".join(f"(?:{r})" for r in regras), re.IGNORECASE)


_PADRAO = _montar()
_FRASE = re.compile(r"[^.!?…\n]+(?:[.!?…]+[\"”')\]]*|$)\s*", re.UNICODE)


def filtrar(roteiro: str) -> tuple[str, list[str]]:
    """Devolve (roteiro sem as frases de autoidentificação, frases removidas)."""
    if not roteiro or not _PADRAO.search(roteiro):
        return roteiro, []
    removidas: list[str] = []
    linhas = []
    for linha in roteiro.split("\n"):
        if not _PADRAO.search(linha):
            linhas.append(linha)
            continue
        mantidas = []
        for f in _FRASE.findall(linha):
            if _PADRAO.search(f):
                removidas.append(f.strip())
            else:
                mantidas.append(f)
        resto = "".join(mantidas).strip()
        if resto:
            linhas.append(resto)
        elif not removidas or linha.strip() == "":
            linhas.append(linha)
    texto = "\n".join(linhas)
    texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
    return texto, removidas


def aviso(removidas: list[str]) -> str:
    if not removidas:
        return ""
    n = len(removidas)
    return (f"{'Uma frase' if n == 1 else f'{n} frases'} em que o texto se apresentava como o criador ou o canal "
            f"{'foi removida' if n == 1 else 'foram removidas'}: o roteiro é gerado no estilo do criador, "
            "mas não é fala dele.")


def rodape(criador_nome: str) -> str:
    """Linha final acrescentada ao roteiro copiado ou exportado."""
    if not criador_nome:
        return "Roteiro gerado por ScriptFlow a partir de estilos de criadores. Não é fala de nenhum criador."
    return f"Roteiro gerado a partir do estilo de {criador_nome}. Não é fala de {criador_nome}."


# ---------------------------------------------------------------------------------------------
# Máscara de EXIBIÇÃO (28/11). Não é o filtro da geração (`filtrar`, acima, que continua igual).
# A rodada final mostra o texto gravado, que não pode ser alterado; aqui só se troca, na tela, o
# trecho em que o texto se apresenta como a PESSOA ("eu sou Átila Iamarino", "aqui é o Iberê").
# Citar o canal ("esse é o Nerdologia", "aqui no Manual do Mundo") é aceitável e fica como está.
# ---------------------------------------------------------------------------------------------

# apresentadores dos sete canais (nomes completos e como o texto costuma chamá-los)
PESSOAS_APRESENTADORES = [
    "Átila Iamarino", "Atila Iamarino", "Átila", "Atila", "Pedro Loos", "Drauzio Varella", "Doutor Drauzio",
    "Dr Drauzio", "Dr Drauzio Varella", "Drauzio",
    "Iberê Thenório", "Iberê", "Mariana Fulfaro", "Altay de Souza", "Filipe Figueiredo",
    "Paulo Jubilut", "Jubilut", "Daniel Molo", "Lukas Marques",
]
_VERBOS_PESSOA = ["eu sou", "meu nome é", "me chamo", "aqui é", "aqui quem fala é", "quem fala é", "quem fala aqui é",
                  "quem vos fala é", "e aqui é", "esse é", "este é", "sou"]
_FIM = r"(?=[\s\"”')\]]*(?:[.!?…]|$))"          # a oração acaba aqui
_CONT_E = r"\s*,?\s+e\s+(?=\w)"                 # "... Fulano e esse é o canal", "... Fulano, e hoje"


def _montar_pessoa(extras: list[str] | None = None) -> dict[str, re.Pattern]:
    pessoas = _alternativas(PESSOAS_APRESENTADORES + (extras or []))
    verbos = "|".join(_flex(v) for v in _VERBOS_PESSOA)
    art = r"(?:(?:o|a|do|da)\s+)?"
    nucleo = rf"(?:\b(?:{verbos})\s+{art}{pessoas}\b|\b{pessoas}\s+aqui\b)"
    return {"nucleo": re.compile(nucleo, re.IGNORECASE),
            "com_e": re.compile(rf"(?:,\s*|\s+)?{nucleo}{_CONT_E}", re.IGNORECASE),
            "no_fim": re.compile(rf"(?:,\s*|\s+)?{nucleo}{_FIM}", re.IGNORECASE)}


_PESSOA = _montar_pessoa()


def _maiuscula_inicial(s: str) -> str:
    for i, ch in enumerate(s):
        if ch.isalpha():
            return s[:i] + ch.upper() + s[i + 1:]
        if ch.isdigit():
            break
    return s


def _mascarar_frase(frase: str, pad: dict[str, re.Pattern]) -> str:
    """Troca mínima numa frase; se a troca mínima não for segura, devolve '' (frase inteira omitida)."""
    nova = frase
    for _ in range(3):
        if not pad["nucleo"].search(nova):
            break
        m_e = pad["com_e"].search(nova)
        m = m_e or pad["no_fim"].search(nova)
        if not m:
            return ""                              # apositivo ou outra continuação: remove a frase inteira
        antes, depois = nova[:m.start()], nova[m.end():]
        if m_e:                                    # "eu sou X e esse é o canal" -> "esse é o canal"
            if not antes.strip():
                depois = _maiuscula_inicial(depois)
            virgula = "," if m.group(0).lstrip(" ").startswith(",") and antes.strip() else ""
            nova = (antes.rstrip() + virgula + " " + depois) if antes.strip() else depois
        else:                                      # "Olá, eu sou X." -> "Olá."
            nova = antes.rstrip() + depois
        nova = re.sub(r"\s*,\s*([.!?…])", r"", nova).strip()
    if pad["nucleo"].search(nova):
        return ""
    return nova if re.search(r"\w", nova) else ""


def mascarar_pessoa(texto: str, criadores: list[str] | None = None) -> tuple[str, list[tuple[str, str]]]:
    """Devolve (texto para exibir, [(frase antes, frase depois)]).

    Só mexe na frase em que o texto se apresenta como um dos apresentadores dos sete canais (qualquer um,
    não só o do criador pedido). `criadores` só documenta o recorte: os apresentadores dos sete canais sempre valem, e o nome do canal nunca é tratado como pessoa. O canal não é tocado.
    """
    if not texto:
        return texto, []
    pad = _PESSOA
    protegido = re.sub(r"\b(Dra?)\.", lambda m: m.group(1) + "\x01", texto)
    if not pad["nucleo"].search(protegido):
        return texto, []
    trocas: list[tuple[str, str]] = []
    linhas = []
    for linha in protegido.split("\n"):
        if not pad["nucleo"].search(linha):
            linhas.append(linha)
            continue
        partes = []
        for f in _FRASE.findall(linha):
            if not pad["nucleo"].search(f):
                partes.append(f)
                continue
            nova = _mascarar_frase(f.strip(), pad)
            cauda = f[len(f.rstrip()):]
            trocas.append((f.strip().replace("\x01", "."), nova.replace("\x01", ".")))
            if nova:
                partes.append(nova + cauda)
        linhas.append("".join(partes).rstrip())
    saida = "\n".join(linhas).replace("\x01", ".")
    return saida, trocas
