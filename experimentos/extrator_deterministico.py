"""Extrator determinístico das características da taxonomia (10/10).

Pedido do orientador na reunião de 09/10: as características saem de código, não de LLM. O mesmo texto dá
sempre o mesmo resultado. Junta o que já era código no projeto e troca por regras o que vinha do luna.

    extrair(texto) -> dict com
      ritmo          10 traços de 15_instrumento.ritmo_textual (palavras por frase, frases curtas e longas,
                     vírgulas, tamanho das palavras, frases que começam com conjunção...)
      enderecamento  "você(s)", "cê", "a gente", "te/teu/tua", vocativos ("galera", "pessoal") por 100 palavras
      perguntas      frases terminadas em "?" por 100 palavras
      automencao     "eu, meu, minha, mim, comigo, me" por 100 palavras (antes: luna)
      abertura       regras na 1ª frase (antes: luna):
                       ab_pergunta  termina em "?"
                       ab_numero    tem algarismo ou número por extenso grande (mil, milhão, bilhão...)
                       ab_utilidade promessa de utilidade ("como", "dica", "vou te mostrar", "aprenda"...)
                       ab_contexto  nenhuma das anteriores
      marcas_fala    vetor das marcas de fala da régua (script 52, ORAIS_1 e ORAIS_2) por 100 palavras
      mfw            frequência relativa das palavras funcionais de uma lista fixa

Não precisa de API nem de modelo. Uso: from extrator_deterministico import extrair, vetor
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import unicodedata

AQUI = pathlib.Path(__file__).resolve().parent


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


_inst = _mod("inst15", "15_instrumento.py")
RITMO = list(_inst._CHAVES_RITMO)

ORAIS_1 = """ne tipo ai entao olha cara galera gente pessoal pra pro pros pras ta to tava tamo ce beleza sabe
entendeu bom enfim serio inclusive alias basicamente literalmente simplesmente assim nossa caramba putz
uau ok certo viu bora mano vei galerinha agora ja la aqui isso mesmo tambem""".split()
ORAIS_2 = ["a gente", "ou seja", "so que", "e ai", "olha so", "imagina so", "pois e", "na verdade",
           "por exemplo", "quer dizer", "sabe o", "ce sabe", "voce sabe", "da uma", "tipo assim", "e tal",
           "nao e", "e isso"]
# palavras funcionais (lista fixa, independente do corpus)
MFW = """de a o que e do da em um para pra com nao uma os no se na por mais as dos como mas ao ele das
seu sua ou quando muito nos ja eu tambem so pelo pela ate isso ela entre depois sem mesmo aos ter seus
quem nas me esse eles voce essa num nem suas meu minha numa pelos elas qual nos lhe deles essas esses
pelas este dele tu te voces vos lhes meus minhas teu tua teus tuas nosso nossa nossos nossas""".split()

_FIM = re.compile(r"(?<=[.!?…])\s+")
_NUM_EXT = re.compile(r"\b(mil|milhao|milhoes|bilhao|bilhoes|trilhao|trilhoes|centenas|milhares|dezenas)\b")
_UTIL = re.compile(r"\b(como (fazer|evitar|usar|saber|identificar|escolher)|dica|dicas|vou te (mostrar|ensinar)|"
                   r"aprenda|descubra|o que fazer|cuidado com|voce precisa|passo a passo)\b")
_ENDER = re.compile(r"\b(voce|voces|ce|a gente|te|teu|tua|teus|tuas|galera|pessoal)\b")
_AUTO = re.compile(r"\b(eu|meu|minha|meus|minhas|mim|comigo|me)\b")


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def frases(t: str) -> list[str]:
    return [f.strip() for f in _FIM.split(t.strip()) if f.strip()]


def extrair(texto: str) -> dict:
    t = texto.strip()
    n_txt = norm(t)
    ws = n_txt.split()
    n = max(len(ws), 1)
    fs = frases(t)
    primeira = fs[0] if fs else ""
    p_norm = norm(primeira)
    out = {f"ritmo_{k}": float(v) for k, v in _inst.ritmo_textual(t).items()}
    out["enderecamento"] = 100 * len(_ENDER.findall(n_txt)) / n
    out["perguntas"] = 100 * sum(1 for f in fs if f.rstrip().endswith("?")) / n
    out["automencao"] = 100 * len(_AUTO.findall(n_txt)) / n
    ab_p = primeira.rstrip().endswith("?")
    ab_n = bool(re.search(r"\d", primeira)) or bool(_NUM_EXT.search(p_norm))
    ab_u = bool(_UTIL.search(p_norm))
    out.update({"ab_pergunta": float(ab_p), "ab_numero": float(ab_n), "ab_utilidade": float(ab_u),
                "ab_contexto": float(not (ab_p or ab_n or ab_u))})
    bi = [" ".join(p) for p in zip(ws, ws[1:])]
    for w in ORAIS_1:
        out[f"fala_{w}"] = 100 * ws.count(w) / n
    for b in ORAIS_2:
        out[f"fala_{b.replace(' ', '_')}"] = 100 * bi.count(b) / n
    for w in MFW:
        out[f"mfw_{w}"] = ws.count(w) / n
    return out


GRUPOS = {
    "ritmo": lambda k: k.startswith("ritmo_"),
    "metadiscurso": lambda k: k in ("enderecamento", "perguntas", "automencao"),
    "abertura": lambda k: k.startswith("ab_"),
    "marcas_fala": lambda k: k.startswith("fala_"),
    "mfw": lambda k: k.startswith("mfw_"),
}


def vetor(feats: dict, grupo: str) -> list[float]:
    return [feats[k] for k in sorted(feats) if GRUPOS[grupo](k)]
