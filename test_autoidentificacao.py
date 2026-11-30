"""Testes do filtro de autoidentificação (sem chave nem custo): uv run python test_autoidentificacao.py"""
from interface.autoidentificacao import aviso, filtrar, rodape

CASOS_REAIS = [  # os 4 roteiros da rodada final citados em pesquisa_etica.md
    "Olá, eu sou Átila Iamarino e esse é o Nerdologia. Hoje vamos falar de frango.",
    "No Nerdologia de hoje, a gente vai falar de frango. Ele resseca por um motivo simples.",
    "Aqui no Manual do Mundo a gente gosta de abrir as coisas. Hoje é o frango.",
    "O que a gente faz aqui no Manual do Mundo? Testa, erra e explica.",
]
LIMPOS = [
    "Você já tentou grelhar um frango e ele ficou parecendo sola de sapato? O problema é a temperatura.",
    "Segundo o Drauzio Varella, o sono é decisivo para a memória. Vale testar por uma semana.",
    "O Nerdologia publicou um vídeo sobre isso. Eu sou meio cético com essas dicas, mas funcionam.",
    "O Manual do Mundo mostrou o experimento da mentira de que o chocolate escurece o cabelo.",
    "Eu sou do tipo que revisa a temperatura duas vezes. Aqui em casa funciona assim.",
    "Pedro Loos e o Átila Iamarino já comentaram o assunto em entrevistas.",
]

for c in CASOS_REAIS:
    t, r = filtrar(c)
    assert r, f"não detectou: {c}"
    assert not filtrar(t)[1], f"sobrou autoidentificação: {t}"
    print("OK barrado:", c[:50], "->", repr(t[:50]))
for c in LIMPOS:
    t, r = filtrar(c)
    assert not r and t == c, f"falso positivo: {c} -> {r}"
print("OK limpos:", len(LIMPOS))
t, r = filtrar("Primeiro parágrafo.\n\nEu sou o Drauzio.\n\nTerceiro.")
assert t == "Primeiro parágrafo.\n\nTerceiro." and len(r) == 1, t
assert "removida" in aviso(r)
assert rodape("Nerdologia") == "Roteiro gerado a partir do estilo de Nerdologia. Não é fala de Nerdologia."
print("todos os testes passaram")
