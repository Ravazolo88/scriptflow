"""O instrumento composto, e a validação dele.

Distinção que estrutura tudo:

  TRAÇOS DE PERFIL — exigem áudio ou carimbo de tempo. Servem para descrever
  um criador a partir dos vídeos dele, e para o caso de uso de um criador
  analisar o próprio histórico. NÃO se aplicam a um roteiro gerado, porque
  roteiro é texto e não tem velocidade de fala nem pausa.

  TRAÇOS DE AVALIAÇÃO — computáveis em qualquer texto. São os únicos que
  podem comparar o roteiro gerado com o criador, porque existem dos dois lados.

Confundir os dois é o erro que invalidaria a medição: seria cobrar da saída
do sistema algo que a saída não tem como conter.

A camada de ritmo, portanto, entra duas vezes e de formas diferentes: como
tempo real no perfil, e como proxy textual na avaliação.

Uso:
    python 15_instrumento.py --montar      # razão discriminativa de cada traço
    python 15_instrumento.py --validar     # teste fácil e difícil do instrumento
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"

HYLAND = ["engajamento", "automencao", "reforcadores", "atenuadores", "atitude"]
MOV = ["pergunta_direta", "lacuna_explicita", "contraintuitivo", "dado_de_impacto",
       "cena_narrativa", "imperativo_atencao", "contexto_expositivo", "promessa_utilidade"]

_FIM = re.compile(r"(?<=[.!?])\s+")


_CHAVES_RITMO = ["pal_sentenca", "var_sentenca", "prop_curta", "prop_longa",
                 "densidade_virgula", "rajada", "pal_por_virgula", "tam_palavra",
                 "densidade_ponto", "prop_conjuncao"]

# Conectores que iniciam período na fala espontânea: marcam encadeamento
# aditivo, típico de quem fala em fluxo contínuo sem planejar a frase.
_CONJ = ("e ", "mas ", "então ", "aí ", "porque ", "só que ", "daí ", "e aí ")


def ritmo_textual(texto: str) -> dict:
    """Proxies de ritmo que não dependem de áudio: só da forma do texto.

    É esta camada que sobrevive ao controle de conteúdo. Os traços descrevem
    COMO as unidades são cortadas e encadeadas, não sobre o que elas falam,
    e por isso mudam quando a voz muda mesmo com o assunto fixo.
    """
    sents = [s.strip() for s in _FIM.split(texto) if s.strip()]
    if not sents:
        return {k: 0.0 for k in _CHAVES_RITMO}
    comp = [len(s.split()) for s in sents]
    palavras = max(sum(comp), 1)
    virgulas = texto.count(",")
    media = statistics.fmean(comp)
    desvio = statistics.stdev(comp) if len(comp) > 1 else 0.0
    inicios = sum(1 for s in sents if s.lower().startswith(_CONJ))
    return {
        "pal_sentenca": media,
        "var_sentenca": desvio,
        "prop_curta": sum(1 for c in comp if c < 8) / len(comp),
        "prop_longa": sum(1 for c in comp if c > 25) / len(comp),
        "densidade_virgula": virgulas * 100.0 / palavras,
        # dispersão relativa do comprimento: alto = alterna frase curta e longa
        "rajada": desvio / max(media, 1e-6),
        # quantas palavras cabem entre duas vírgulas: fôlego da unidade
        "pal_por_virgula": palavras / max(virgulas, 1),
        "tam_palavra": statistics.fmean(len(p) for p in texto.split()) if texto.split() else 0.0,
        "densidade_ponto": len(sents) * 100.0 / palavras,
        "prop_conjuncao": inicios / len(sents),
    }


def razao(por_criador: dict[str, list[float]]) -> float:
    cs = sorted(por_criador)
    entre = statistics.pstdev([statistics.fmean(por_criador[c]) for c in cs])
    dentro = statistics.fmean([statistics.stdev(por_criador[c])
                               if len(por_criador[c]) > 1 else 0.0 for c in cs])
    return entre / max(dentro, 1e-9)


def _textos_reais(idioma: str) -> list[dict]:
    itens = []
    for arquivo in ("transcriptions.json", "holdout.json"):
        caminho = RAIZ / "corpus" / idioma / arquivo
        if not caminho.exists():
            continue
        for criador, videos in json.loads(caminho.read_text(encoding="utf-8")).items():
            for v in videos:
                itens.append({"criador": criador, "id": v.get("video"),
                              "texto": (v.get("transcription") or "").strip()})
    return itens


def montar(idioma: str) -> None:
    """Ordena os traços de AVALIAÇÃO pela razão discriminativa."""
    reais = _textos_reais(idioma)
    perfis = json.loads((DADOS / f"perfis_hyland_{idioma}.json").read_text(encoding="utf-8"))
    aber = json.loads((DADOS / f"abertura_{idioma}.json").read_text(encoding="utf-8"))

    linhas = []

    por = {c: {} for c in HYLAND}
    for chave, v in perfis.items():
        cr = chave.split(":")[0]
        for i, cat in enumerate(HYLAND):
            por[cat].setdefault(cr, []).append(v["texto"][i])
    for cat in HYLAND:
        linhas.append((razao(por[cat]), "metadiscurso", cat,
                       {c: statistics.fmean(v) for c, v in por[cat].items()}))

    por_r: dict[str, dict[str, list[float]]] = {}
    for it in reais:
        for k, val in ritmo_textual(it["texto"]).items():
            por_r.setdefault(k, {}).setdefault(it["criador"], []).append(val)
    for k, d in por_r.items():
        linhas.append((razao(d), "ritmo textual", k,
                       {c: statistics.fmean(v) for c, v in d.items()}))

    por_m: dict[str, dict[str, list[float]]] = {}
    for v in aber.values():
        for mov in MOV:
            por_m.setdefault(mov, {}).setdefault(v["criador"], []).append(
                1.0 if v["movimentos"].get(mov) else 0.0)
        por_m.setdefault("instala_e_fecha", {}).setdefault(v["criador"], []).append(
            1.0 if v["fecha"] else 0.0)
        if v["palavras_ate_lacuna"] >= 0:
            por_m.setdefault("palavras_ate_lacuna", {}).setdefault(
                v["criador"], []).append(float(v["palavras_ate_lacuna"]))
    for k, d in por_m.items():
        linhas.append((razao(d), "abertura", k,
                       {c: statistics.fmean(v) for c, v in d.items()}))

    linhas.sort(reverse=True, key=lambda x: x[0])
    cs = sorted(linhas[0][3])
    print(f"{'traço':<22}{'camada':<16}{'razão':>7}   " + "".join(f"{c[:13]:>14}" for c in cs))
    print("-" * (45 + 14 * len(cs)))
    for r, camada, nome, medias in linhas:
        marca = "  <<" if r >= 0.5 else ""
        print(f"{nome:<22}{camada:<16}{r:>7.2f}   "
              + "".join(f"{medias.get(c, 0):>14.2f}" for c in cs) + marca)

    sel = [(n, c, r) for r, c, n, _ in linhas if r >= 0.5]
    print(f"\nINSTRUMENTO: {len(sel)} traços de avaliação com razão >= 0,50")
    for n, c, r in sel:
        print(f"  {n:<22} {c:<16} {r:.2f}")
    (DADOS / f"instrumento_{idioma}.json").write_text(json.dumps(
        {"tracos": [{"traco": n, "camada": c, "razao": r} for n, c, r in sel]},
        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--idioma", default="pt")
    p.add_argument("--montar", action="store_true")
    a = p.parse_args()
    if a.montar:
        montar(a.idioma)
