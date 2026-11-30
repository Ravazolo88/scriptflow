"""Camada de ABERTURA da taxonomia: movimentos de gancho.

Não existe taxonomia acadêmica consolidada de ganchos de vídeo curto. O que
existe é literatura de marketing, sem revisão por pares, e teoria psicológica
que explica POR QUE um gancho funciona, sem dizer QUAIS formas ele toma.

Esta camada é construída aqui, a partir de duas âncoras teóricas:

  Loewenstein (1994), lacuna informacional — a curiosidade nasce da percepção
  de uma lacuna entre o que se sabe e o que se poderia saber. Daí vêm os
  movimentos que instalam lacuna e a distinção entre instalar e fechar.

  Green & Brock (2000), transporte narrativo — absorção por atenção, emoção e
  imagética. Daí vem o movimento de abertura em cena, oposto à abertura
  expositiva.

Os oito movimentos não são exclusivos: uma abertura pode combinar vários.
O rótulo é atribuído por modelo de linguagem, com definição e exemplo de
cada movimento no prompt, e cada decisão vem acompanhada do trecho literal
que a justifica, para permitir conferência manual.

Uso:
    python 14_abertura.py --idioma pt
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import statistics

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"

MOVIMENTOS = [
    "pergunta_direta",
    "lacuna_explicita",
    "contraintuitivo",
    "dado_de_impacto",
    "cena_narrativa",
    "imperativo_atencao",
    "contexto_expositivo",
    "promessa_utilidade",
]

PROMPT = """Você analisa a ABERTURA de vídeos curtos. Abaixo está o começo da fala de um vídeo.

Identifique quais MOVIMENTOS DE ABERTURA estão presentes. Um movimento pode estar
presente ou ausente; vários podem coexistir.

  pergunta_direta: abre perguntando algo a quem assiste.
    ex.: "Você sabe por que o céu é azul?"
  lacuna_explicita: anuncia que existe algo que quem assiste não sabe, sem revelar já.
    ex.: "Poucas pessoas sabem o que acontece depois disso."
  contraintuitivo: afirma algo que contraria o senso comum ou nega uma crença corrente.
    ex.: "Tudo o que te contaram sobre isso está errado."
  dado_de_impacto: abre com número, estatística ou quantidade que impressiona.
    ex.: "São 8 mil litros de água para fazer uma calça jeans."
  cena_narrativa: abre contando um caso concreto, com personagem, tempo ou lugar.
    ex.: "Em 2011, uma senhora de 75 anos estava cavando no quintal."
  imperativo_atencao: ordena ou convoca a atenção de quem assiste.
    ex.: "Olha só isso aqui", "Presta atenção".
  contexto_expositivo: abre explicando o tema de forma direta, sem instalar tensão.
    ex.: "O impacto das mudanças climáticas tem aumentado a seca no Brasil."
  promessa_utilidade: promete que quem assistir vai saber ou conseguir fazer algo.
    ex.: "No fim desse vídeo você vai saber identificar isso sozinho."

Responda em JSON, sem comentários, com as chaves:
  "movimentos": objeto com as oito chaves acima, cada uma com valor true ou false
  "evidencias": objeto com as chaves marcadas true, cada uma com o trecho LITERAL do
     texto que justifica a marcação (no máximo 15 palavras por trecho)
  "palavras_ate_lacuna": inteiro — quantas palavras se passam até que fique claro que
     há algo a descobrir. Use -1 se nenhuma lacuna é instalada na abertura.

--- ABERTURA ---
{texto}
--- FIM ---"""

PROMPT_FECHA = """Abaixo está a transcrição completa de um vídeo curto e a pergunta ou
tensão que a abertura instala.

Responda em JSON, sem comentários, com a chave "fecha" (true ou false): o vídeo entrega
a resposta ou a resolução daquilo que a abertura prometeu?

--- ABERTURA ---
{abertura}
--- FIM ABERTURA ---

--- VÍDEO COMPLETO ---
{texto}
--- FIM ---"""


def abertura(segmentos: list[dict], texto: str, segundos: float = 15.0) -> str:
    """Primeiros segundos de fala; cai para o começo do texto se não houver tempo."""
    segs = [s for s in segmentos if (s.get("texto") or "").strip()]
    if not segs:
        return " ".join(texto.split()[:45])
    t0 = segs[0]["inicio_s"]
    ini = [s["texto"].strip() for s in segs if s["inicio_s"] < t0 + segundos]
    return " ".join(ini) if ini else segs[0]["texto"].strip()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--idioma", default="pt")
    args = p.parse_args()

    from openai import OpenAI

    cli = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    destino = DADOS / f"abertura_{args.idioma}.json"
    feitos = json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else {}

    itens = []
    for arquivo in ("transcriptions.json", "holdout.json"):
        caminho = RAIZ / "corpus" / args.idioma / arquivo
        if not caminho.exists():
            continue
        for criador, videos in json.loads(caminho.read_text(encoding="utf-8")).items():
            for v in videos:
                itens.append({"criador": criador, "id": v.get("video"),
                              "abertura": abertura(v.get("segments") or [],
                                                   v.get("transcription") or ""),
                              "texto": (v.get("transcription") or "").strip()})

    for i, it in enumerate(itens):
        chave = f"{it['criador']}:{it['id']}"
        if chave in feitos:
            continue
        r = cli.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[{"role": "user", "content": PROMPT.format(texto=it["abertura"])}],
            temperature=0, response_format={"type": "json_object"})
        d = json.loads(r.choices[0].message.content or "{}")

        r2 = cli.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[{"role": "user", "content": PROMPT_FECHA.format(
                abertura=it["abertura"], texto=it["texto"])}],
            temperature=0, response_format={"type": "json_object"})
        d2 = json.loads(r2.choices[0].message.content or "{}")

        feitos[chave] = {"criador": it["criador"], "abertura": it["abertura"],
                         "movimentos": d.get("movimentos", {}),
                         "evidencias": d.get("evidencias", {}),
                         "palavras_ate_lacuna": d.get("palavras_ate_lacuna", -1),
                         "fecha": bool(d2.get("fecha", False))}
        print(f"  [{i+1}/{len(itens)}] {chave}")
        destino.write_text(json.dumps(feitos, ensure_ascii=False, indent=2), encoding="utf-8")

    criadores = sorted({v["criador"] for v in feitos.values()})
    print(f"\n{'movimento':<22}" + "".join(f"{c[:13]:>14}" for c in criadores) + f"{'razão':>8}")
    print("-" * (22 + 14 * len(criadores) + 8))
    for mov in MOVIMENTOS:
        col, props = [], {}
        for c in criadores:
            sub = [v for v in feitos.values() if v["criador"] == c]
            vals = [1.0 if v["movimentos"].get(mov) else 0.0 for v in sub]
            props[c] = statistics.fmean(vals)
            col.append(vals)
        entre = statistics.pstdev([props[c] for c in criadores])
        dentro = statistics.fmean([statistics.stdev(v) if len(v) > 1 else 0.0 for v in col])
        r = entre / max(dentro, 1e-9)
        marca = "  <<" if r >= 0.5 else ""
        print(f"{mov:<22}" + "".join(f"{props[c]*100:>13.0f}%" for c in criadores)
              + f"{r:>8.2f}{marca}")

    print(f"\n{'':<22}" + "".join(f"{c[:13]:>14}" for c in criadores))
    for rotulo, fn in (("instala e fecha", lambda v: 1.0 if v["fecha"] else 0.0),
                       ("palavras até lacuna",
                        lambda v: float(v["palavras_ate_lacuna"]) if v["palavras_ate_lacuna"] >= 0 else None)):
        linha = []
        for c in criadores:
            sub = [v for v in feitos.values() if v["criador"] == c]
            vals = [x for x in (fn(v) for v in sub) if x is not None]
            linha.append(statistics.fmean(vals) if vals else 0.0)
        fmt = "{:>13.0f}%" if rotulo == "instala e fecha" else "{:>14.1f}"
        print(f"{rotulo:<22}" + "".join(
            fmt.format(x * 100 if rotulo == "instala e fecha" else x) for x in linha))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
