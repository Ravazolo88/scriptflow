"""Os traços "nunca instruídos" continuam fora dos prompts? (17/10) Sem API.

A medida "traços nunca instruídos" (régua com os 4 traços selados + letras mascaradas, script 93) só
separa "pegou o estilo" de "obedeceu" enquanto nenhum prompt pedir esses traços. A cada versão nova de
prompt (p1 passou a pedir tamanho; o P7 vai pôr uma descrição do criador), alguém precisa conferir.
Este script confere: lê todos os textos que vão ao gerador e acusa menção a um traço selado.

Traços selados (scripts 72 e 93) e o que no prompt os instruiria:
  tam_palavra       tamanho/comprimento das palavras, palavras curtas/longas/simples/difíceis
  densidade_virgula vírgulas, pontuação
  pal_por_virgula   vírgulas (mesmo grupo)
  prop_conjuncao    conjunções, conectivos
  letras mascaradas esqueleto/estrutura sintática das frases, palavras funcionais
"Tamanho das frases" e "frases curtas e longas" NÃO são selados (são ritmo instruído desde a v2).

Onde procura: prompts/ (todas as versões), os prompts embutidos em agents/ e core/, e o texto que os
scripts de experimento acrescentam ao pedido (tamanho_tipico do 100/101). Um alvo extra pode ser passado
na linha de comando (ex.: o arquivo de descrições do P7).

Uso: python experimentos/checar_nunca_instruidos.py [arquivo_extra ...]
Sai com código 1 se achar menção; o script 101 chama isto antes de gerar.
"""
from __future__ import annotations

import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PADROES = {
    "tam_palavra": r"(tamanho|comprimento|extens[ãa]o)\s+(m[eé]dio\s+)?(d[ae]s?\s+)?palavras|palavras\s+(curtas|longas|simples|dif[ií]ceis|pequenas|grandes)",
    "vírgulas / pontuação": r"v[ií]rgula|pontua[çc][ãa]o",
    "conjunções": r"conjun[çc][ãa]o|conjun[çc][õo]es|conectivo",
    "letras mascaradas": r"esqueleto|estrutura\s+sint[áa]tica|palavras\s+funcionais|palavras\s+gramaticais",
}
# Partes dos prompts que pertencem a uma variante já conhecida e documentada como instruída.
FONTES = [RAIZ / "prompts", RAIZ / "agents", RAIZ / "core" / "prompting.py",
          RAIZ / "experimentos" / "100_prompt_genero.py", RAIZ / "experimentos" / "101_rodada_final.py"]


def _textos(alvo: pathlib.Path):
    arquivos = sorted(alvo.rglob("*")) if alvo.is_dir() else [alvo]
    for f in arquivos:
        if f.suffix not in (".md", ".py", ".txt", ".json") or not f.is_file() or "__pycache__" in f.parts:
            continue
        texto = f.read_text(encoding="utf-8", errors="ignore")
        if f.suffix == ".py":  # só as strings vão ao modelo; a docstring do módulo e os comentários não
            corpo = re.sub(r'^\s*"""[\s\S]*?"""', "", texto, count=1)
            texto = "\n".join(m.group(0) for m in re.finditer(r'"""[\s\S]*?"""|"[^"\n]*"|\'[^\'\n]*\'', corpo))
        yield f, texto


def checar(extras: list[str] = ()) -> list[tuple[str, int, str, str]]:
    achados = []
    for alvo in [*FONTES, *map(pathlib.Path, extras)]:
        if not alvo.exists():
            continue
        for f, texto in _textos(alvo):
            for n, linha in enumerate(texto.splitlines(), 1):
                for traco, pad in PADROES.items():
                    if re.search(pad, linha, re.I):
                        achados.append((str(f.relative_to(RAIZ)) if RAIZ in f.parents else str(f), n, traco, linha.strip()[:140]))
    return achados + _checar_guias()


def checar_texto(texto: str) -> list[tuple[str, str]]:
    """02/11 (D10): um texto montado durante a geração, como a ficha que o estilista da A3 escreve a cada roteiro.
    Devolve (traço, linha) para cada menção; o 101 grava o resultado no registro do roteiro e não barra a geração."""
    return [(traco, linha.strip()[:140]) for linha in (texto or "").splitlines()
            for traco, pad in PADROES.items() if re.search(pad, linha, re.I)]


def _checar_guias() -> list[tuple[str, int, str, str]]:
    """24/10 (P27): o texto montado em tempo de execução para cada criador (guia_criador) também vai ao gerador.
    O P26 pôs teto em "então", "aí", "só que" e "e aí", as palavras que contam como frase que começa com conjunção
    (15_instrumento.py, _CONJ), sem que o checador visse: ele só lia arquivos. Agora monta o guia dos 7 criadores
    com as chaves do ambiente e procura essas palavras citadas entre aspas."""
    import os
    os.environ.setdefault("OUTPUT_LANGUAGE", "pt")
    sys.path.insert(0, str(RAIZ))
    from core import corpus, prompting
    achados = []
    conj = r'"(e|mas|ent[aã]o|a[ií]|porque|s[oó] que|da[ií]|e a[ií])"'
    for c in corpus.creators():
        for n, linha in enumerate(prompting.guia_criador(c).splitlines(), 1):
            if re.search(conj, linha, re.I):
                achados.append((f"guia_criador({c})", n, "conjunções", linha.strip()[:140]))
    return achados


def main() -> int:
    achados = checar(sys.argv[1:])
    if not achados:
        print("ok: nenhum prompt menciona os traços selados (tam_palavra, vírgulas, conjunções, letras mascaradas)")
        return 0
    print(f"{len(achados)} menção(ões) a traço selado. Se o texto vai ao gerador, o traço deixa de ser 'nunca instruído':")
    for f, n, traco, linha in achados:
        print(f"  [{traco}] {f}:{n}  {linha}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
