"""Leitura do corpus para as ferramentas do agente.

As duas funções aqui são as que o modelo enxerga por `core/tools.py`; a
assinatura e o formato de retorno seguem os mesmos. O que mudou por dentro é a
origem dos dados: em vez de abrir `transcriptions.json` pelo caminho relativo,
elas delegam a `core/corpus.py`, que resolve idioma e partição.

Consequência que importa: nenhuma destas funções alcança a partição de holdout.
O agente não tem como ler, nem por engano, os vídeos reservados para servir de
teto na avaliação.
"""
from core import corpus


def get_creator_transcriptions(creator_name):
    """Transcrições de um criador, formatadas para o prompt."""
    try:
        return corpus.as_markdown(creator_name)
    except Exception as e:
        return f"Erro inesperado: {str(e)}"


def list_available_creators():
    """Criadores presentes no corpus do idioma corrente."""
    try:
        nomes = corpus.creators()
    except Exception as e:
        return f"Erro ao listar criadores: {str(e)}"
    if not nomes:
        return ("Nenhum criador encontrado. Rode transcripter.py para montar o "
                "corpus do idioma configurado em core/config.py.")
    return f"Criadores disponíveis: {', '.join(nomes)}"
