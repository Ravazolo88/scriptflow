"""Acesso ao corpus de transcrições, separado por idioma e por partição.

Estrutura em disco:

    corpus/<idioma>/transcriptions.json   partição CORPUS  — o que os agentes leem
    corpus/<idioma>/holdout.json          partição HOLDOUT — reserva intocada

A separação existe por causa da avaliação, não por organização. A similaridade
de cosseno precisa de um **teto**: roteiros reais do próprio criador medidos
contra o corpus dele. Se todo vídeo coletado entrar no corpus, esse teto deixa
de existir, e não há conserto depois — qualquer vídeo retirado a posteriori já
terá influenciado os roteiros gerados. Por isso a reserva é decidida na coleta e
nenhuma função usada por agente enxerga a partição HOLDOUT.

Os caminhos são resolvidos a partir da raiz do repositório, e não do diretório
de onde o script foi chamado. Enquanto o corpus em inglês não for movido, o
`transcriptions.json` da raiz continua sendo lido como se fosse `corpus/en/`.
"""
import json
import os

from core.config import CORPUS_ROOT, OUTPUT_LANGUAGE

CORPUS = "corpus"
HOLDOUT = "holdout"

_FILENAMES = {CORPUS: "transcriptions.json", HOLDOUT: "holdout.json"}
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Corpus do protótipo, ainda na raiz do repositório.
_LEGACY = os.path.join(_ROOT, "transcriptions.json")


def path(partition: str = CORPUS, language: str | None = None) -> str:
    """Caminho absoluto do arquivo de uma partição."""
    lang = language or OUTPUT_LANGUAGE
    return os.path.join(_ROOT, CORPUS_ROOT, lang, _FILENAMES[partition])


def load(partition: str = CORPUS, language: str | None = None) -> dict:
    """Carrega uma partição inteira: {criador: [{video, transcription}, ...]}."""
    p = path(partition, language)
    if not os.path.exists(p):
        lang = language or OUTPUT_LANGUAGE
        if partition == CORPUS and lang == "en" and os.path.exists(_LEGACY):
            p = _LEGACY
        else:
            return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(data: dict, partition: str = CORPUS, language: str | None = None) -> str:
    """Grava uma partição, criando o diretório do idioma se preciso."""
    p = path(partition, language)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return p


def creators(language: str | None = None) -> list[str]:
    """Criadores disponíveis no corpus (nunca no holdout)."""
    return sorted(load(CORPUS, language).keys())


def transcripts(creator: str, language: str | None = None,
                partition: str = CORPUS) -> list[str]:
    """Textos de um criador, já sem entradas vazias."""
    data = load(partition, language)
    return [
        item["transcription"].strip()
        for item in data.get(creator, [])
        if item.get("transcription", "").strip()
    ]


def as_markdown(creator: str, language: str | None = None) -> str:
    """Transcrições do criador formatadas para irem ao prompt (uso das tools)."""
    disponiveis = creators(language)
    if creator not in disponiveis:
        return (f"Criador '{creator}' não encontrado. "
                f"Criadores disponíveis: {', '.join(disponiveis) or 'nenhum'}")
    textos = transcripts(creator, language)
    if not textos:
        return f"Nenhuma transcrição encontrada para o criador '{creator}'"
    return "\n\n".join(f"Transcript {i}\n{t}" for i, t in enumerate(textos, 1))


def summary(language: str | None = None) -> dict:
    """Contagem por criador nas duas partições. Serve de conferência da coleta."""
    corpus_data = load(CORPUS, language)
    holdout_data = load(HOLDOUT, language)
    nomes = sorted(set(corpus_data) | set(holdout_data))
    return {
        nome: {
            CORPUS: len(corpus_data.get(nome, [])),
            HOLDOUT: len(holdout_data.get(nome, [])),
        }
        for nome in nomes
    }
