"""Carregamento de prompts com o idioma resolvido em um só lugar.

Os prompts trazem o marcador `{{IDIOMA}}` onde antes havia "inglês" escrito na
mão. Assim a troca de idioma do estudo é uma linha em `core/config.py`, e não
uma caçada por strings espalhadas pelos arquivos de prompt e pelas instruções de
etapa das arquiteturas.
"""
import json
import os
from functools import lru_cache

from core.config import (A1_TIPICOS, CORPUS_ROOT, FORMA_NUMEROS, GUIA_VOZ, LANGUAGE_NAMES, MARCAS_ALVO, MARCAS_ALVO_MODO, SELADOS_NO_PEDIDO,
                         OUTPUT_LANGUAGE, PROMPT_FORMATO, PROMPT_VERSAO)

_PROMPTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")

MARKER = "{{IDIOMA}}"

# Instrução comum de escrita no estilo do criador. Um só arquivo, incluído igual nas
# três arquiteturas, para que nenhuma receba uma instrução de estilo mais rica que a outra.
MARKER_ESCRITA = "{{ESCRITA}}"
ESCRITA = "escrita.md"


def language_name(language: str | None = None) -> str:
    """Nome do idioma como deve aparecer dentro de um prompt."""
    lang = language or OUTPUT_LANGUAGE
    return LANGUAGE_NAMES.get(lang, lang)


def _caminho(filename: str) -> str:
    """Na v3, usa prompts/v3/<arquivo> quando existir; senão, o prompt de sempre (v2)."""
    if PROMPT_VERSAO != "v2":
        alt = os.path.join(_PROMPTS_DIR, PROMPT_VERSAO, filename)
        if os.path.exists(alt):
            return alt
    return os.path.join(_PROMPTS_DIR, filename)


@lru_cache(maxsize=1)
def _perfis_v3() -> dict:
    caminho = os.path.join(os.path.dirname(_PROMPTS_DIR), CORPUS_ROOT, OUTPUT_LANGUAGE, "perfis_v3.json")
    if not os.path.exists(caminho):
        return {}
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------- marcas de fala (24/10, P26) ---
# As marcas da família "marcas de fala" da régua (experimentos/52, ORAIS_1 e ORAIS_2), sem as palavras comuns que não
# são marca de fala ("isso", "aqui", "agora"). Contadas sem acento, como na régua.
_MARCAS_1 = """ne tipo ai entao olha cara galera pessoal pra pro ta to tava tamo ce beleza sabe entendeu bom enfim
serio inclusive alias basicamente literalmente simplesmente assim nossa caramba putz uau ok certo viu bora mano vei""".split()
_MARCAS_2 = ["a gente", "ou seja", "so que", "e ai", "olha so", "imagina so", "pois e", "na verdade", "por exemplo",
             "quer dizer", "ce sabe", "voce sabe", "da uma", "tipo assim", "e tal", "nao e", "e isso"]
# marcas que os roteiros gerados usaram sem o criador usar (experimentos/109) ou que viraram molde ("pois é")
_GENERICAS = ["pois e", "olha", "olha so", "imagina so", "quer dizer", "caramba", "literalmente", "basicamente",
              "galera", "pessoal", "ou seja", "na verdade", "e ai", "cara", "viu"]
_COM_ACENTO = {"ne": "né", "ai": "aí", "entao": "então", "ta": "tá", "to": "tô", "ce": "cê", "serio": "sério",
               "alias": "aliás", "vei": "véi", "so que": "só que", "e ai": "e aí", "olha so": "olha só",
               "imagina so": "imagina só", "pois e": "pois é", "ce sabe": "cê sabe", "voce sabe": "você sabe",
               "da uma": "dá uma", "nao e": "não é", "e isso": "é isso"}


def _sem_acento(t: str) -> list[str]:
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", t).split()


def marcas_alvo(criador: str) -> str:
    """MARCAS_ALVO=1: a taxa real das marcas de fala do criador nas 12 transcrições de exemplo, em vezes por roteiro
    do tamanho típico, e as marcas genéricas que ele não usa. Em vez de proibir, dá a medida (coorientador, 23/10)."""
    from collections import Counter
    from core import corpus
    textos = [t for t in corpus.transcripts(criador) if t.strip()]
    if not textos:
        return ""
    n, c1, c2 = 0, Counter(), Counter()
    for t in textos:
        ws = _sem_acento(t)
        n += len(ws)
        c1.update(ws)
        c2.update(" ".join(p) for p in zip(ws, ws[1:]))
    taxa = {m: 100 * c1[m] / n for m in _MARCAS_1} | {m: 100 * c2[m] / n for m in _MARCAS_2}
    n_pal = sorted(len(t.split()) for t in textos)
    k = len(n_pal)
    tam = int(n_pal[k // 2] if k % 2 else (n_pal[k // 2 - 1] + n_pal[k // 2]) / 2)  # a mesma mediana de tamanho_criador
    if MARCAS_ALVO_MODO == "2":
        return _marcas_alvo_v2(criador, taxa, tam)
    usa = sorted((m for m in taxa if taxa[m] >= 0.15 and m != "nao e"), key=lambda m: -taxa[m])[:8]
    nunca = [m for m in _GENERICAS if taxa.get(m, 0) == 0]
    nome = lambda m: f"\"{_COM_ACENTO.get(m, m)}\""
    vezes = lambda x: "1 vez" if x == 1 else f"{x} vezes"
    partes = []
    if usa:
        partes.append(f"Marcas de fala de {criador}, medidas nos vídeos dele: num roteiro de {tam} palavras, "
                      + "; ".join(f"{nome(m)} umas {vezes(max(1, round(taxa[m] * tam / 100)))}" for m in usa)
                      + ". Use essas marcas nessa medida, sem passar disso.")
    if nunca:
        partes.append("Ele não usa " + ", ".join(nome(m) for m in nunca) + ": não use.")
    ne = round(taxa["nao e"] * tam / 100)
    partes.append(f"Ele diz \"não é\" (como em \"não é X, é Y\") umas {vezes(ne)} num vídeo desse tamanho; não passe disso."
                  if ne else "Ele quase nunca diz \"não é\" (como em \"não é X, é Y\"): evite.")
    return " ".join(partes)


# P27: o que o P26 errou, achado na análise dos resultados (cartão P27 no acompanhamento):
#  - "então", "aí", "só que", "e aí" com teto cortavam frases que começam com conjunção, que é traço selado
#    (experimentos/15_instrumento.py, _CONJ): o P26 instruía sem querer um traço nunca instruído;
#  - max(1, ...) forçava 1 vez marca que o criador usa 0,3 vez por roteiro (6 de 8 marcas do Atila);
#  - a lista longa de "não use" e o "sem passar disso" secavam o texto: o juiz caiu em tratamento do público e
#    expressões, com a mesma justificativa ("didático e neutro, sem humor, sem apartes"), sobretudo no Pedro Loos.
_ABRE_FRASE = {"entao", "ai", "so que", "e ai"}
# marcas que o gerador usou sem o criador usar, nos temas de teste das três arquiteturas (experimentos/109)
_GERADOR_INVENTA = ["pois e", "olha", "caramba", "pessoal", "literalmente", "basicamente", "quer dizer", "cara"]


def _marcas_alvo_v2(criador: str, taxa: dict, tam: int) -> str:
    nome = lambda m: f"\"{_COM_ACENTO.get(m, m)}\""
    vezes = lambda x: "1 vez" if x == 1 else f"{x} vezes"
    usa = sorted((m for m in taxa if m not in _ABRE_FRASE and m != "nao e" and round(taxa[m] * tam / 100) >= 1),
                 key=lambda m: -taxa[m])[:6]
    evita = [m for m in _GERADOR_INVENTA if taxa.get(m, 0) == 0]
    partes = []
    if usa:
        partes.append(f"Algumas marcas de fala de {criador}, medidas nos vídeos dele: num roteiro de {tam} palavras, "
                      + "; ".join(f"{nome(m)} {'umas ' if round(taxa[m] * tam / 100) > 1 else ''}"
                                  f"{vezes(round(taxa[m] * tam / 100))}" for m in usa) + ".")
    if evita:
        partes.append("Ele não usa " + ", ".join(nome(m) for m in evita) + ".")
    ne = round(taxa["nao e"] * tam / 100)
    partes.append(f"Ele diz \"não é\" (como em \"não é X, é Y\") umas {vezes(ne)} num vídeo desse tamanho."
                  if ne else "Ele quase nunca diz \"não é\" (como em \"não é X, é Y\").")
    partes.append("Esses números servem só para não exagerar nessas palavras. Mantenha o humor, os apartes, as perguntas "
                  "a quem assiste e as expressões próprias dele que aparecem nos vídeos.")
    return " ".join(partes)


def tamanho_criador(criador: str) -> str:
    """Tamanho típico dos vídeos do criador, para as versões p1, p12 e p123 (padrão p12 desde 17/10).

    Faixa do 10º ao 90º percentil e mediana do número de palavras das 12 transcrições que o gerador
    já recebe como exemplo; é o mesmo texto que o teste T100 (experimentos/100) pôs no pedido.
    """
    from core import corpus  # aqui dentro: core.corpus importa este módulo
    n = sorted(len(t.split()) for t in corpus.transcripts(criador))
    if not n:
        return ""
    q = lambda p: n[min(len(n) - 1, int(round(p * (len(n) - 1))))]
    med = n[len(n) // 2] if len(n) % 2 else (n[len(n) // 2 - 1] + n[len(n) // 2]) / 2
    return (f"Tamanho típico dos vídeos de {criador}: de {q(.1)} a {q(.9)} palavras (mediana {int(med)}). "
            f"Escreva perto desse tamanho.")


@lru_cache(maxsize=None)
def _voz_criadores() -> dict:
    p = os.path.join(CORPUS_ROOT, OUTPUT_LANGUAGE, "voz_criadores.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def voz_criador(criador: str) -> str:
    """Velocidade de fala e duração típica do criador (GUIA_VOZ=1; item 18, 19/10).

    Mediana e faixa do 10º ao 90º percentil nos 12 vídeos de exemplo (experimentos/105). Pausas ficam de
    fora: ligam-se a um dos traços nunca instruídos que a avaliação mede (ver experimentos/105).
    """
    v = _voz_criadores().get(criador)
    if not v:
        return ""
    return (f"Ritmo de fala de {criador}: em geral de {v['palavras_por_minuto_p10']} a {v['palavras_por_minuto_p90']} "
            f"palavras por minuto (mediana {v['palavras_por_minuto_mediana']}); os vídeos duram cerca de "
            f"{v['duracao_s_mediana']} segundos. O roteiro vai ser falado nesse ritmo.")


def guia_criador(criador: str) -> str:
    """O que vai ao pedido sobre o criador, além das transcrições ou da ficha.

    p1, p12 e p123: o tamanho típico (tamanho_criador). v3: tamanho e tipos de abertura medidos nos
    vídeos dele (corpus/<idioma>/perfis_v3.json, experimentos/57). v2: nada. Nunca traz traços de
    ritmo, metadiscurso nem marcas de fala, que são o que a avaliação mede.
    """
    if PROMPT_VERSAO in ("p1", "p12", "p123"):
        voz = voz_criador(criador) if GUIA_VOZ else ""
        marcas = marcas_alvo(criador) if MARCAS_ALVO else ""  # 24/10, P26
        # 24/10, P28: o texto fica em core/selados_p28.py, fora do que o checador de traços selados lê, porque só
        # entra no pedido quando SELADOS_NO_PEDIDO está ligado de propósito
        selados = __import__("core.selados_p28", fromlist=["x"]).selados_no_pedido(criador) if SELADOS_NO_PEDIDO else ""
        # 08/11 (P56, ablação das regras): SEM_TAMANHO=1 tira o tamanho típico do pedido (padrão: com tamanho)
        tam = "" if os.getenv("SEM_TAMANHO", "").strip() == "1" else tamanho_criador(criador)
        return "\n".join(x for x in (tam, voz, marcas, selados) if x)
    if PROMPT_VERSAO != "v3":
        return ""
    p = _perfis_v3().get(criador)
    if not p:
        return ""
    aberturas = "; ".join(f"{a['descricao']} ({a['pct']}% dos vídeos)" for a in p["aberturas"])
    return (f"GUIA DE {criador.upper()} (medido nos vídeos dele):\n"
            f"- Tamanho: os vídeos têm em geral de {p['palavras_p25']} a {p['palavras_p75']} palavras "
            f"(mediana {p['palavras_mediana']}). Escreva perto de {p['palavras_mediana']} palavras.\n"
            f"- Como ele costuma abrir: {aberturas}. Use um desses jeitos de abrir, com as palavras dele, "
            f"e não uma fórmula genérica de vídeo curto.")


# ------------------------------------------------------- números de abertura e fechamento (23/10) ---
import re as _re

_FORMULA = _re.compile(r"^\W*(voc[eê] sabia|voc[eê] j[aá] (parou|imaginou|se perguntou|ouviu)|j[aá] (parou|imaginou)|"
                       r"imagina (s[oó] )?|e se eu te disser)", _re.I)
# 02/11 (D7, P50): a regra antiga procurava pedaços de palavra e pegava "consegue", "o saneamento salva" e
# "salvando" (Manual do Mundo 42% nos lidos, contra 17% contando só pedido de fato), além de perder "assista ao
# vídeo completo no YouTube", "manda esse vídeo" e "deixa o seu like". A corrigida foi conferida nos 188 vídeos
# (scratch d7). PEDIDO_FIM_REGRA=antiga volta à regra de antes, para refazer as condições anteriores a 02/11.
PEDIDO_FIM_ANTIGA = _re.compile(r"(coment|segue|siga|inscrev|compartilh|marca (a[ií] |nos )|curt[ei]|at[eé] a pr[oó]xima|link|salva)", _re.I)
PEDIDO_FIM_CORRIGIDA = _re.compile(
    r"(?<!\w)(coment[aáeo]|siga(?!\w)|segue (a gente|o canal|a p[aá]gina|o perfil|a[ií])|seguir (o|a) |"
    r"inscrev|compartilh|marca (a[ií] |nos |algu[eé]m)|curt[ei]|curta (esse|este|o|a[ií])|at[eé] a pr[oó]xima|link|"
    r"salva (esse|este|o v[ií]deo|a[ií])|manda (esse|este|o) v[ií]deo|envi[ae] (esse|este|o v[ií]deo|tamb[eé]m|pra|para)|"
    r"(deixa|d[aá]) (o seu |seu |um )?(like|joinha)|v[ií]deo completo|assist(e|a|ir) l[aá]|l[aá] no site|tchau)", _re.I)
_PEDIDO_FIM = PEDIDO_FIM_ANTIGA if os.getenv("PEDIDO_FIM_REGRA", "").strip().lower() == "antiga" else PEDIDO_FIM_CORRIGIDA


def proporcoes_forma(criador: str) -> tuple[int, int, int] | None:
    """% dos 12 vídeos de exemplo que abrem com pergunta, abrem com fórmula e terminam com pedido (as mesmas
    regras de agents/a3_supervisor.py, `_numeros_de_forma`, que a ficha da A3 usa desde 17/10)."""
    from core import corpus
    textos = [t.strip() for t in corpus.transcripts(criador) if t.strip()]
    if not textos:
        return None
    frases = [[f for f in _re.split(r"(?<=[.!?])\s+", t) if f.strip()] for t in textos]
    pct = lambda xs: round(100 * sum(xs) / len(xs))
    return (pct([bool(fs) and fs[0].rstrip().endswith("?") for fs in frases]),
            pct([bool(fs) and bool(_FORMULA.search(fs[0])) for fs in frases]),
            pct([bool(_PEDIDO_FIM.search(" ".join(fs[-2:]))) for fs in frases]))


def numeros_de_forma(criador: str) -> str:
    """FORMA_NUMEROS=1 (A1 e A2): os números de abertura e fechamento, ditos a quem escreve."""
    p = proporcoes_forma(criador)
    if not p:
        return ""
    pergunta, formula, pedido = p
    return (f"Como {criador} abre e fecha os vídeos (medido nos vídeos dele): {pergunta}% abrem com uma pergunta; "
            f"{formula}% abrem com fórmula pronta (\"Você sabia...\", \"Já parou para pensar...\"); {pedido}% terminam "
            f"pedindo comentário, curtida, inscrição ou se despedindo. " + (
                # 08/11 (P56, ablação das regras): REGRA_FORMA=proporcoes pede só as proporções, sem a regra da metade
                "Siga essas proporções." if os.getenv("REGRA_FORMA", "").strip() == "proporcoes" else
                "Siga essas proporções: o que ele faz em menos da metade dos vídeos, não faça neste roteiro."))


def guia_com_forma(criador: str, arquitetura: str) -> str:
    """O guia de sempre e, nas arquiteturas de FORMA_NUMEROS (padrão desde 03/11: A1 e A2; a A3 recebe pela ficha), os números de abertura e fechamento."""
    guia = guia_criador(criador)
    num = numeros_de_forma(criador) if arquitetura.lower() in FORMA_NUMEROS else ""
    return "\n".join(x for x in (guia, num) if x)


def exemplos_tipicos(criador: str) -> list[str] | None:
    """A1_TIPICOS=k: os k vídeos de exemplo mais típicos do criador (corpus/<idioma>/exemplos_tipicos.json)."""
    if not A1_TIPICOS:
        return None
    from core import corpus
    p = os.path.join(CORPUS_ROOT, OUTPUT_LANGUAGE, "exemplos_tipicos.json")
    if not os.path.exists(p):  # sem a ordem calculada (experimentos/108): os exemplos de sempre
        return None
    with open(p, encoding="utf-8") as f:
        ordem = json.load(f)["ordem"].get(criador)
    if not ordem:
        return None
    with open(os.path.join(CORPUS_ROOT, OUTPUT_LANGUAGE, "transcriptions.json"), encoding="utf-8") as f:
        texto = {v["video"]: v["transcription"] for v in json.load(f)[criador]}
    return [texto[v] for v in ordem[:A1_TIPICOS]]


# ------------------------------------------------------------------ pedido em XML (22/10) ---
def formato_xml() -> bool:
    """PROMPT_FORMATO=xml ou xml_forte: pedido de escrita em <context>, <examples> e <instructions>."""
    return PROMPT_FORMATO in ("xml", "xml_forte", "xml_ficha", "xml_gancho", "xml_abertura")


def frase_gancho() -> str:
    """Como o pedido em XML cita o gancho. `xml_gancho` (23/10, P24) usa a mesma frase do texto corrido ("usando o
    gancho"); as outras versões dizem "começando pelo gancho", o que pode empurrar a abertura para a pergunta."""
    return "usando o gancho de <context>" if PROMPT_FORMATO == "xml_gancho" else "começando pelo gancho de <context>"


def _esc(t: str) -> str:
    return (t or "").replace("<", "‹").replace(">", "›")


def regras_sem_copia(origem: str = "nos exemplos") -> list[str]:
    """As instruções contra a cópia, iguais nas três arquiteturas (a forte detalha o que não reaproveitar)."""
    base = [f"O que está {origem} é só referência do jeito de falar do criador: como ele abre e fecha, o tom, "
            "as expressões que se repetem, o modo de se dirigir a quem assiste.",
            f"Não copie frases nem trechos {origem}. Escreva tudo com palavras novas.",
            "O conteúdo vem só do tema e da pesquisa, quando houver."]
    if PROMPT_FORMATO == "xml_forte":
        base += [f"Não reaproveite os fatos, as histórias, as piadas, as comparações nem os exemplos que aparecem {origem}, "
                 "mesmo reescritos.",
                 "Antes de entregar, confira: se alguma sequência de cinco palavras do roteiro estiver igual a um "
                 "trecho de referência, reescreva essa parte."]
    return base


def pedido_xml(contexto: dict[str, str], exemplos: list[str] | None, instrucoes: list[str],
               estilo: str = "") -> str:
    """Monta o pedido em blocos XML. `contexto`: rótulo -> texto; `exemplos`: textos do criador (ou None);
    `estilo`: a ficha ou o guia do criador, quando a arquitetura não manda exemplos."""
    partes = ["<context>"] + [f"<{k}>{_esc(v)}</{k}>" for k, v in contexto.items() if (v or "").strip()] + ["</context>"]
    if estilo.strip():
        partes += ["<style>", _esc(estilo.strip()), "</style>"]
    if exemplos:
        partes += ["<examples>"] + [f'<example n="{i}">\n{_esc(t)}\n</example>' for i, t in enumerate(exemplos, 1)] + ["</examples>"]
    partes += ["<instructions>"] + [f"- {x}" for x in instrucoes] + ["</instructions>"]
    return "\n".join(partes)


def load_prompt(filename: str, language: str | None = None) -> str:
    """Lê um arquivo de `prompts/` e resolve o marcador de idioma."""
    with open(_caminho(filename), encoding="utf-8") as f:
        texto = f.read()
    from core.config import SEM_NAO_E
    if filename == ESCRITA and os.getenv("ESCRITA_SEM_LISTA", "").strip() == "1":
        # 03/11 (P53): sem a lista de dimensões ("o tamanho das frases...", "o vocabulário...", "o tom...", "o modo de
        # se dirigir..."), para medir quanto do estilo vem dos exemplos e quanto vem de apontar as dimensões
        import re as _r
        texto = _r.sub(r"Reproduza, a partir do material sobre o criador:\s*\n(?:\s*- [^\n]*\n)+",
                       "Escreva no jeito de falar do criador, a partir do material sobre ele.\n", texto)
    if filename == ESCRITA and os.getenv("SEM_TAMANHO", "").strip() == "1":
        # 08/11 (P56): sem o tamanho típico, a instrução não remete a ele
        texto = texto.replace("Escreva um roteiro completo no tamanho típico dos vídeos do criador, indicado no pedido.",
                              "Escreva um roteiro completo.")
    if filename == ESCRITA and SEM_NAO_E:
        # 03/11 (T2, P51, adotado): o tique do modelo, na instrução de escrita única (A1 e A2 pelo marcador, A3 direto)
        texto = (texto.rstrip() + "\nNão use a construção \"não é X, é Y\" nem \"não é só X, é também Y\" se o "
                 "criador não costuma usá-la nas transcrições.\n")
    if MARKER_ESCRITA in texto:
        texto = texto.replace(MARKER_ESCRITA, load_prompt(ESCRITA, language).strip())
    return texto.replace(MARKER, language_name(language))


def pedido_ganchos() -> str:
    """Quantos ganchos pedir, igual para A2 e A3. Sem N_GANCHOS, o texto original das rodadas."""
    from core.config import N_GANCHOS
    if N_GANCHOS is None:
        return "PELO MENOS 10 ganchos"
    return (f"os {N_GANCHOS} melhores ganchos (pense em mais opções e mantenha só os {N_GANCHOS} mais fortes), "
            f"do mais forte para o mais fraco,")


def limitar_ganchos(ganchos: list[str]) -> list[str]:
    """Com N_GANCHOS, guarda só os N primeiros (o modelo os ordena do mais forte ao mais fraco)."""
    from core.config import N_GANCHOS
    return ganchos[:N_GANCHOS] if N_GANCHOS else ganchos
