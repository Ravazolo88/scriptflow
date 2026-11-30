"""Camada de CADÊNCIA da taxonomia: ritmo medido a partir dos carimbos de tempo.

É a camada que o modelo de metadiscurso não cobre e que a notação de Análise
da Conversa cobriria, mas ao custo de retranscrever tudo à mão. Aqui se extrai
um conjunto de aproximações textuais e temporais a partir do que o corpus já
tem: segmentos com início e fim em segundos.

Não é notação jeffersoniana e não deve ser apresentada como tal. É um conjunto
de proxies de ritmo, declarado como tal.

Traços extraídos, todos por vídeo:

  velocidade        palavras por segundo de fala efetiva
  pausa_media       silêncio médio entre segmentos, em segundos
  pausa_max         maior silêncio do vídeo
  pausa_pos         onde cai a maior pausa (0 = início, 1 = fim)
  silencio_prop     proporção do vídeo em silêncio entre segmentos
  unidade           duração média do segmento (unidade entoacional)
  unidade_palavras  palavras por segmento
  variacao          desvio-padrão da velocidade entre segmentos
  aceleracao        velocidade da 2ª metade dividida pela 1ª
  densidade_inicio  velocidade nos primeiros 10 s, sobre a média do vídeo

Uso:
    python 12_cadencia.py --idioma pt
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"

TRACOS = ["velocidade", "pausa_media", "pausa_max", "pausa_pos", "silencio_prop",
          "unidade", "unidade_palavras", "variacao", "aceleracao", "densidade_inicio"]


def perfil_cadencia(segmentos: list[dict]) -> dict | None:
    """Traços de ritmo de um vídeo, a partir dos segmentos com tempo."""
    segs = [s for s in segmentos
            if (s.get("fim_s", 0) - s.get("inicio_s", 0)) > 0 and (s.get("texto") or "").strip()]
    if len(segs) < 4:
        return None

    duracoes = [s["fim_s"] - s["inicio_s"] for s in segs]
    palavras = [len(s["texto"].split()) for s in segs]
    vels = [p / d for p, d in zip(palavras, duracoes)]
    total = segs[-1]["fim_s"] - segs[0]["inicio_s"]

    pausas = [segs[i + 1]["inicio_s"] - segs[i]["fim_s"] for i in range(len(segs) - 1)]
    pausas = [p for p in pausas if p >= 0]
    i_max = pausas.index(max(pausas)) if pausas else 0

    meio = len(segs) // 2
    v1 = sum(palavras[:meio]) / max(sum(duracoes[:meio]), 1e-6)
    v2 = sum(palavras[meio:]) / max(sum(duracoes[meio:]), 1e-6)

    ini = [s for s in segs if s["inicio_s"] < segs[0]["inicio_s"] + 10]
    v_ini = (sum(len(s["texto"].split()) for s in ini)
             / max(sum(s["fim_s"] - s["inicio_s"] for s in ini), 1e-6)) if ini else 0.0
    v_geral = sum(palavras) / max(sum(duracoes), 1e-6)

    return {
        "velocidade": v_geral,
        "pausa_media": statistics.fmean(pausas) if pausas else 0.0,
        "pausa_max": max(pausas) if pausas else 0.0,
        "pausa_pos": (segs[i_max]["fim_s"] - segs[0]["inicio_s"]) / max(total, 1e-6) if pausas else 0.0,
        "silencio_prop": sum(pausas) / max(total, 1e-6) if pausas else 0.0,
        "unidade": statistics.fmean(duracoes),
        "unidade_palavras": statistics.fmean(palavras),
        "variacao": statistics.stdev(vels) if len(vels) > 1 else 0.0,
        "aceleracao": v2 / max(v1, 1e-6),
        "densidade_inicio": v_ini / max(v_geral, 1e-6),
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--idioma", default="pt")
    args = p.parse_args()

    perfis = []
    for arquivo, particao in (("transcriptions.json", "corpus"), ("holdout.json", "holdout")):
        caminho = RAIZ / "corpus" / args.idioma / arquivo
        if not caminho.exists():
            continue
        for criador, videos in json.loads(caminho.read_text(encoding="utf-8")).items():
            for v in videos:
                perf = perfil_cadencia(v.get("segments") or [])
                if perf:
                    perfis.append({"criador": criador, "id": v.get("video"),
                                   "particao": particao, **perf})

    DADOS.mkdir(parents=True, exist_ok=True)
    (DADOS / f"cadencia_{args.idioma}.json").write_text(
        json.dumps(perfis, ensure_ascii=False, indent=2), encoding="utf-8")

    criadores = sorted({p["criador"] for p in perfis})
    print(f"{len(perfis)} vídeos | {len(criadores)} criadores\n")

    rotulos = {"velocidade": "pal/s", "pausa_media": "pausa méd", "pausa_max": "pausa máx",
               "pausa_pos": "pos pausa", "silencio_prop": "% silênc", "unidade": "unid (s)",
               "unidade_palavras": "unid (pal)", "variacao": "variação",
               "aceleracao": "acelera", "densidade_inicio": "dens iníc"}

    print(f"{'criador':<17}" + "".join(f"{rotulos[t]:>11}" for t in TRACOS))
    print("-" * (17 + 11 * len(TRACOS)))
    medias = {}
    for c in criadores:
        sub = [p for p in perfis if p["criador"] == c]
        m = {t: statistics.fmean(p[t] for p in sub) for t in TRACOS}
        medias[c] = m
        print(f"{c:<17}" + "".join(f"{m[t]:>11.2f}" for t in TRACOS))

    # quanto cada traço separa os criadores: variância entre médias sobre
    # variância dentro do criador. Quanto maior, mais discriminativo.
    print(f"\n{'traço':<20}{'entre':>9}{'dentro':>9}{'razão':>9}")
    print("-" * 47)
    ranking = []
    for t in TRACOS:
        entre = statistics.pstdev([medias[c][t] for c in criadores])
        dentro = statistics.fmean([
            statistics.stdev([p[t] for p in perfis if p["criador"] == c])
            for c in criadores])
        razao = entre / max(dentro, 1e-9)
        ranking.append((razao, t, entre, dentro))
    for razao, t, entre, dentro in sorted(ranking, reverse=True):
        print(f"{t:<20}{entre:>9.3f}{dentro:>9.3f}{razao:>9.2f}")

    print("\nrazão > 0,5 indica traço que separa criadores melhor do que varia dentro deles.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
