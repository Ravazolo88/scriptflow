"""Teste P28 (24/10): os traços selados do criador ditos no pedido, para medir o trade-off entre instruir e
selar. Fica fora de core/prompting.py de propósito: experimentos/checar_nunca_instruidos.py lê aquele arquivo e
barraria toda geração, mesmo com o teste desligado. Só é chamado com SELADOS_NO_PEDIDO=1."""


def selados_no_pedido(criador: str) -> str:
    """SELADOS_NO_PEDIDO=1 (P28): os traços selados do criador, com as mesmas contas de experimentos/15_instrumento.py
    (_ritmo), nas 12 transcrições de exemplo."""
    import re
    from core import corpus
    textos = [t.strip() for t in corpus.transcripts(criador) if t.strip()]
    if not textos:
        return ""
    conj = ("e ", "mas ", "então ", "aí ", "porque ", "só que ", "daí ", "e aí ")
    virg, pal, tam, fr, ini = 0, 0, [], 0, 0
    for t in textos:
        frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", t) if f.strip()]
        ws = t.split()
        virg += t.count(",")
        pal += len(ws)
        tam += [len(w) for w in ws]
        fr += len(frases)
        ini += sum(1 for f in frases if f.lower().startswith(conj))
    return (f"Como {criador} escreve, medido nos vídeos dele: {100 * virg / pal:.1f} vírgulas a cada 100 palavras "
            f"(uma vírgula a cada {pal / max(virg, 1):.0f} palavras); palavras com {sum(tam) / len(tam):.1f} letras em "
            f"média; {round(100 * ini / max(fr, 1))}% das frases começam com \"e\", \"mas\", \"então\" ou \"aí\". "
            f"Escreva perto desses números.")
