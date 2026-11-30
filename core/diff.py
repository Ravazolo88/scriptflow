"""Comparação entre duas transcrições independentes do mesmo áudio.

Serve para localizar erro de transcrição sem gabarito humano. Onde o Whisper e
o reconhecimento do YouTube dizem a mesma coisa, a chance de ambos errarem igual
é baixa e o trecho pode ser lido rápido. Onde divergem, pelo menos um está
errado, e é ali que a revisão humana rende.

A comparação ignora o que não é fala: caixa, acento e pontuação saem antes,
porque diferença de pontuação entre dois sistemas é ruído, não erro. O que
sobra é a sequência de palavras.
"""
import difflib
import re
import unicodedata

# Divergência a partir da qual o bloco entra na fila de revisão. Abaixo disso a
# diferença costuma ser de grafia ou de contração ("pra" contra "para").
LIMIAR_DIVERGENCIA = 0.12


def _palavras(texto: str) -> list[str]:
    return re.findall(r"[a-zà-ÿ0-9']+", (texto or "").lower())


def _sem_acento(palavra: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", palavra)
        if unicodedata.category(c) != "Mn"
    )


def _normalizar(texto: str) -> list[str]:
    return [_sem_acento(p) for p in _palavras(texto)]


def comparar(a: str, b: str) -> dict:
    """Compara duas versões do mesmo trecho.

    Devolve a taxa de concordância, a divergência (seu complemento) e a lista
    de trechos em que as duas discordam, cada um com o que cada lado disse.
    """
    pa, pb = _normalizar(a), _normalizar(b)
    if not pa and not pb:
        return {"concordancia": 1.0, "divergencia": 0.0, "diferencas": [],
                "palavras_a": 0, "palavras_b": 0}
    if not pa or not pb:
        return {"concordancia": 0.0, "divergencia": 1.0,
                "diferencas": [{"tipo": "ausente",
                                "a": " ".join(pa), "b": " ".join(pb)}],
                "palavras_a": len(pa), "palavras_b": len(pb)}

    # As palavras originais (com acento) voltam na saída: quem revisa precisa
    # ver "Geórgia", não "georgia".
    oa, ob = _palavras(a), _palavras(b)
    sm = difflib.SequenceMatcher(None, pa, pb, autojunk=False)
    opcodes = sm.get_opcodes()

    diferencas = []
    for pos, (tag, i1, i2, j1, j2) in enumerate(opcodes):
        if tag == "equal":
            continue
        # Os dois sistemas marcam o tempo de forma um pouco diferente, então a
        # mesma frase pode cair num bloco aqui e no bloco vizinho ali. Isso
        # produz texto sobrando só numa das pontas, que é efeito de fronteira e
        # não erro de transcrição. Fica registrado, mas não conta na divergência.
        borda = (
            tag in ("delete", "insert")
            and pos in (0, len(opcodes) - 1)
        )
        diferencas.append({
            "tipo": {"replace": "trocado", "delete": "só na primeira",
                     "insert": "só na segunda"}[tag],
            "a": " ".join(oa[i1:i2]),
            "b": " ".join(ob[j1:j2]),
            "borda": borda,
        })

    internas = [d for d in diferencas if not d["borda"]]
    palavras_internas = sum(
        max(len(d["a"].split()), len(d["b"].split())) for d in internas)
    base = max(len(pa), len(pb)) or 1
    divergencia = min(1.0, palavras_internas / base)

    return {
        "concordancia": round(1 - divergencia, 4),
        "divergencia": round(divergencia, 4),
        "concordancia_bruta": round(sm.ratio(), 4),
        "diferencas": diferencas,
        "diferencas_internas": len(internas),
        "palavras_a": len(pa),
        "palavras_b": len(pb),
    }


def marcar(texto_a: str, texto_b: str) -> list[dict]:
    """Fatia o primeiro texto em pedaços, dizendo quais divergem do segundo.

    A comparação roda sobre palavras normalizadas, mas o resultado precisa
    devolver o texto **original**, com acento, caixa e pontuação, porque é ele
    que a pessoa vai ler e corrigir. Por isso o texto é fatiado preservando tudo,
    e só os pedaços que são palavra recebem a marca.
    """
    # Fatia em palavras e não-palavras, sem perder nada pelo caminho.
    pedacos = re.findall(r"[A-Za-zÀ-ÿ0-9']+|[^A-Za-zÀ-ÿ0-9']+", texto_a or "")
    indices_palavra = [i for i, p in enumerate(pedacos)
                       if re.match(r"[A-Za-zÀ-ÿ0-9']", p)]

    pa = [_sem_acento(p.lower()) for p in
          (pedacos[i] for i in indices_palavra)]
    pb = _normalizar(texto_b)

    divergentes: set[int] = set()
    if pa and pb:
        opcodes = difflib.SequenceMatcher(None, pa, pb, autojunk=False).get_opcodes()
        for pos, (tag, i1, i2, _j1, _j2) in enumerate(opcodes):
            if tag in ("equal", "insert"):
                continue
            # Sobra de fronteira não é erro; ver comentário em comparar().
            if tag == "delete" and pos in (0, len(opcodes) - 1):
                continue
            divergentes.update(range(i1, i2))

    mapa = {i: ordem for ordem, i in enumerate(indices_palavra)}
    tokens = []
    for i, p in enumerate(pedacos):
        ordem = mapa.get(i)
        tokens.append({
            "t": p,
            "d": ordem is not None and ordem in divergentes,
        })
    return tokens


def classificar(resultado: dict, limiar: float = LIMIAR_DIVERGENCIA) -> str:
    """Traduz a divergência numa recomendação de trabalho."""
    d = resultado["divergencia"]
    if d == 0:
        return "idênticas"
    if d < limiar / 2:
        return "diferença mínima"
    if d < limiar:
        return "diferença pequena"
    if d < 0.35:
        return "conferir"
    return "conferir com prioridade"


def precisa_conferir(resultado: dict, limiar: float = LIMIAR_DIVERGENCIA) -> bool:
    return resultado["divergencia"] >= limiar
