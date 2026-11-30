"""Juiz por rubrica: perfil de metadiscurso interacional (Hyland, 2005).

Em vez de perguntar ao modelo "a voz mudou?", que se mostrou inútil na
checagem de manipulação, pergunta-se o que é contável: quantas realizações
de cada categoria interacional o texto tem, normalizadas por 100 palavras.

  marcadores_engajamento  vocativo, imperativo, pergunta direta, 2ª pessoa
  automencao              1ª pessoa, posse, presença do autor
  reforcadores            marcas de certeza ("é óbvio", "com certeza")
  atenuadores             marcas de reserva ("parece que", "pode ser")
  marcadores_atitude      avaliação afetiva ("o absurdo é", "o mais legal")

O texto vira um vetor de cinco números. A aderência de voz passa a ser a
distância entre o vetor do roteiro gerado e o vetor do criador.

Validação embutida: o perfil deve ficar PERTO na condição "mesmo estilo,
outro assunto" e LONGE na condição "mesmo assunto, outro registro". É o
mesmo gabarito usado para auditar os embeddings, então os números são
diretamente comparáveis.

Uso:
    python 06_juiz_hyland.py --idioma pt
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import statistics

import numpy as np

DADOS = pathlib.Path(__file__).resolve().parent / "dados"
CATEGORIAS = [
    "marcadores_engajamento",
    "automencao",
    "reforcadores",
    "atenuadores",
    "marcadores_atitude",
]

PROMPT = """Você é um analista de discurso. Analise o texto falado abaixo segundo o modelo
interacional de metadiscurso de Hyland (2005).

Conte as OCORRÊNCIAS de cada categoria e liste alguns exemplos literais retirados do texto.

  marcadores_engajamento: puxam o ouvinte para dentro — vocativos, imperativos,
    perguntas diretas ao ouvinte, uso de "você"/"tu".
  automencao: presença explícita de quem fala — "eu", "meu", "a gente" incluindo o falante.
  reforcadores: marcam certeza e fecham a proposição — "é óbvio", "com certeza",
    "não tem dúvida", "simplesmente".
  atenuadores: marcam reserva e probabilidade — "parece que", "talvez", "pode ser",
    "na maioria dos casos", "os estudos sugerem".
  marcadores_atitude: avaliação afetiva do falante — "o absurdo é", "o mais legal",
    "infelizmente", "incrível".

Responda em JSON, sem comentários, com as chaves:
  "palavras": inteiro, total aproximado de palavras do texto
  "marcadores_engajamento", "automencao", "reforcadores", "atenuadores",
  "marcadores_atitude": cada uma um objeto {{"n": inteiro, "exemplos": [até 3 trechos literais]}}

--- TEXTO ---
{texto}
--- FIM ---"""


def perfil(cli, texto: str) -> np.ndarray:
    r = cli.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[{"role": "user", "content": PROMPT.format(texto=texto)}],
        temperature=0,
        response_format={"type": "json_object"},
    )
    d = json.loads(r.choices[0].message.content or "{}")
    palavras = max(int(d.get("palavras") or len(texto.split())), 1)
    return np.asarray(
        [float(d.get(c, {}).get("n", 0)) * 100.0 / palavras for c in CATEGORIAS]
    )


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--idioma", choices=["pt", "en"], required=True)
    args = p.parse_args()

    from openai import OpenAI

    regs = json.loads((DADOS / f"dificil_{args.idioma}.json").read_text(encoding="utf-8"))
    cli = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

    destino = DADOS / f"perfis_hyland_{args.idioma}.json"
    feitos = json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else {}

    campos = ("texto", "mesmo_estilo", "mesmo_conteudo", "outra_voz")
    for i, r in enumerate(regs):
        if r["id"] in feitos:
            continue
        feitos[r["id"]] = {
            c: perfil(cli, r[c]).tolist() for c in campos
        }
        print(f"  [{i+1}/{len(regs)}] {r['id']}")
        destino.write_text(json.dumps(feitos, ensure_ascii=False, indent=2), encoding="utf-8")

    # distância entre perfis: euclidiana no espaço das 5 categorias por 100 palavras
    def dist(a, b):
        return float(np.linalg.norm(np.asarray(a) - np.asarray(b)))

    acertos_facil, acertos_dificil, dd = [], [], {c: [] for c in campos[1:]}
    for r in regs:
        f = feitos[r["id"]]
        d_est = dist(f["texto"], f["mesmo_estilo"])
        d_con = dist(f["texto"], f["mesmo_conteudo"])
        d_voz = dist(f["texto"], f["outra_voz"])
        acertos_facil.append(d_est < d_con)
        acertos_dificil.append(d_est < d_voz)
        dd["mesmo_estilo"].append(d_est)
        dd["mesmo_conteudo"].append(d_con)
        dd["outra_voz"].append(d_voz)

    resumo = {
        "n": len(regs),
        "acuracia_facil": sum(acertos_facil) / len(acertos_facil),
        "acuracia_dificil": sum(acertos_dificil) / len(acertos_dificil),
        "distancia_media": {k: statistics.fmean(v) for k, v in dd.items()},
    }
    (DADOS / f"resultados_hyland_{args.idioma}.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"\nn = {resumo['n']}")
    print(f"acerto no teste fácil   (mesmo estilo mais perto que reescrita formal): {resumo['acuracia_facil']*100:.1f}%")
    print(f"acerto no teste DIFÍCIL (mesmo estilo mais perto que outra voz oral):   {resumo['acuracia_dificil']*100:.1f}%")
    print("\ndistância média do perfil do original:")
    for k, v in resumo["distancia_media"].items():
        print(f"  {k:<16} {v:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
