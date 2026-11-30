"""Calibração do modelo rotulador: um barato serve no lugar de um mais forte?

A reunião de 22/09 decidiu que a avaliação não pode ser feita pelo mesmo modelo
que gera os roteiros (gpt-4.1-mini). As camadas de metadiscurso e de abertura
precisam de um rotulador novo. Este script decide entre um candidato barato
(gpt-6-luna) e um mais forte (gpt-6-sol), usando uma amostra pequena antes de
reprocessar o corpus inteiro.

Os dois modelos só aceitam a temperatura padrão, então o rótulo pode variar de
uma chamada para outra. Por isso cada modelo rotula a amostra DUAS vezes, e a
comparação tem três partes:

  estabilidade   o modelo concorda consigo mesmo?          (sol×sol, luna×luna)
  concordância   o barato concorda com o forte?            (luna×sol)
  referência     e com o rotulador atual?                  (gpt-4.1-mini×sol)

Critério fixado ANTES de rodar: o luna é aceito se, em média, discordar do sol
no máximo tanto quanto o sol discorda de si mesmo (tolerância de 5 pontos de
concordância na abertura e de 0,10 de correlação no metadiscurso). Ou seja: a
diferença entre os dois cabe dentro do ruído do próprio modelo forte. Se o luna
também for menos estável que o sol, isso pesa contra ele mesmo que passe.

Amostra: 3 textos reais por criador, sorteados com random.Random(42).

Uso:
    python 20_calibrar_rotulador.py                      # gpt-6-luna contra gpt-6-sol
    python 20_calibrar_rotulador.py --barato gpt-5-mini  # outro candidato; reaproveita o sol já rotulado
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import random
import statistics
from concurrent.futures import ThreadPoolExecutor

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
DADOS = AQUI / "dados"
RAIZ = AQUI.parent

BARATO, FORTE = "gpt-6-luna", "gpt-6-sol"
RODADAS = (1, 2)
POR_CRIADOR = 3
TOL_ABERTURA = 0.05
TOL_METADISCURSO = 0.10


def _mod(nome: str, arquivo: str):
    spec = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


hy = _mod("hy", "06_juiz_hyland.py")
ab = _mod("ab", "14_abertura.py")


def _json(cli, modelo: str, prompt: str) -> dict:
    # sem temperature: gpt-6-* só aceita o padrão
    r = cli.chat.completions.create(
        model=modelo, messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"})
    return json.loads(r.choices[0].message.content or "{}")


def rotular(cli, modelo: str, item: dict) -> dict:
    d = _json(cli, modelo, hy.PROMPT.format(texto=item["texto"]))
    palavras = max(int(d.get("palavras") or len(item["texto"].split())), 1)
    meta = [float((d.get(c) or {}).get("n", 0)) * 100.0 / palavras for c in hy.CATEGORIAS]
    a = _json(cli, modelo, ab.PROMPT.format(texto=item["abertura"]))
    f = _json(cli, modelo, ab.PROMPT_FECHA.format(abertura=item["abertura"], texto=item["texto"]))
    movs = {m: bool((a.get("movimentos") or {}).get(m)) for m in ab.MOVIMENTOS}
    return {"metadiscurso": meta, "movimentos": movs, "fecha": bool(f.get("fecha"))}


def amostra() -> list[dict]:
    regs = json.loads((DADOS / "dificil_pt.json").read_text(encoding="utf-8"))
    abre = json.loads((DADOS / "abertura_pt.json").read_text(encoding="utf-8"))
    hyl = json.loads((DADOS / "perfis_hyland_pt.json").read_text(encoding="utf-8"))
    por: dict[str, list] = {}
    for r in sorted(regs, key=lambda r: r["id"]):
        por.setdefault(r["criador"], []).append(r)
    itens = []
    for c in sorted(por):
        escolha = list(por[c])
        random.Random(42).shuffle(escolha)
        for r in escolha[:POR_CRIADOR]:
            chave = f"{c}:{r['id'].split(':')[-1]}"
            atual = abre.get(chave) or abre.get(r["id"]) or {}
            itens.append({
                "id": r["id"], "criador": c, "texto": r["texto"],
                "abertura": atual.get("abertura") or " ".join(r["texto"].split()[:45]),
                # rótulo atual, do gpt-4.1-mini, para servir de referência
                "atual": {"metadiscurso": (hyl.get(r["id"]) or {}).get("texto"),
                          "movimentos": {m: bool((atual.get("movimentos") or {}).get(m))
                                         for m in ab.MOVIMENTOS},
                          "fecha": bool(atual.get("fecha"))}})
    return itens


def conc_abertura(xs: list[dict], ys: list[dict]) -> dict:
    """Proporção de textos em que os dois rótulos batem, por movimento."""
    out = {m: statistics.fmean(x["movimentos"][m] == y["movimentos"][m] for x, y in zip(xs, ys))
           for m in ab.MOVIMENTOS}
    out["fecha"] = statistics.fmean(x["fecha"] == y["fecha"] for x, y in zip(xs, ys))
    return out


def corr_meta(xs: list[dict], ys: list[dict]) -> dict:
    """Correlação entre as taxas por 100 palavras, por categoria."""
    out = {}
    for i, c in enumerate(hy.CATEGORIAS):
        a = np.array([x["metadiscurso"][i] for x in xs])
        b = np.array([y["metadiscurso"][i] for y in ys])
        out[c] = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else float("nan")
    return out


def _media(d: dict) -> float:
    vals = [v for v in d.values() if v == v]  # descarta nan
    return statistics.fmean(vals) if vals else float("nan")


def main() -> int:
    import argparse
    from openai import OpenAI

    global BARATO
    p = argparse.ArgumentParser()
    p.add_argument("--barato", default=BARATO, help="candidato barato a comparar com o forte")
    p.add_argument("--maioria", action="store_true",
                   help="o barato rotula 3 vezes e vale o voto da maioria (mediana no metadiscurso)")
    a_ = p.parse_args()
    BARATO = a_.barato
    rod_barato = (1, 2, 3) if a_.maioria else RODADAS

    cli = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    itens = amostra()
    destino = DADOS / "calibracao_rotulador_pt.json"
    feitos = json.loads(destino.read_text(encoding="utf-8")) if destino.exists() else {}

    tarefas = [(m, k, it) for m, ks in ((BARATO, rod_barato), (FORTE, RODADAS)) for k in ks for it in itens
               if f"{m}|{k}|{it['id']}" not in feitos]
    print(f"amostra: {len(itens)} textos, {len({i['criador'] for i in itens})} criadores | "
          f"chamadas pendentes: {len(tarefas) * 3}")

    def executar(t):
        m, k, it = t
        return f"{m}|{k}|{it['id']}", rotular(cli, m, it)

    with ThreadPoolExecutor(max_workers=8) as ex:
        for n, (chave, rot) in enumerate(ex.map(executar, tarefas), 1):
            feitos[chave] = rot
            if n % 10 == 0 or n == len(tarefas):
                print(f"  {n}/{len(tarefas)}")
                destino.write_text(json.dumps(feitos, ensure_ascii=False, indent=2), encoding="utf-8")

    def serie(m, k):
        return [feitos[f"{m}|{k}|{it['id']}"] for it in itens]

    def maioria(m):
        """Voto de 2 em 3 na abertura; mediana das três contagens no metadiscurso."""
        out = []
        for trio in zip(*(serie(m, k) for k in (1, 2, 3))):
            out.append({
                "movimentos": {mv: sum(t["movimentos"][mv] for t in trio) >= 2 for mv in ab.MOVIMENTOS},
                "fecha": sum(t["fecha"] for t in trio) >= 2,
                "metadiscurso": [statistics.median(t["metadiscurso"][i] for t in trio)
                                 for i in range(len(hy.CATEGORIAS))]})
        return out

    atual = [it["atual"] for it in itens]
    tem_meta_atual = all(a["metadiscurso"] for a in atual)
    pares = {
        "sol × sol (estabilidade)": (serie(FORTE, 1), serie(FORTE, 2)),
        f"{BARATO} × {BARATO}": (serie(BARATO, 1), serie(BARATO, 2)),
        f"{BARATO} × sol": (serie(BARATO, 1), serie(FORTE, 1)),
        **({f"{BARATO} maioria de 3 × sol": (maioria(BARATO), serie(FORTE, 1))} if a_.maioria else {}),
        "4.1-mini × sol (referência)": (atual, serie(FORTE, 1)),
    }

    res = {}
    print(f"\n{'ABERTURA — concordância':<30}" + "".join(f"{m[:10]:>11}" for m in ab.MOVIMENTOS)
          + f"{'fecha':>8}{'MÉDIA':>8}")
    for nome, (x, y) in pares.items():
        c = conc_abertura(x, y)
        res.setdefault(nome, {})["abertura"] = c
        print(f"{nome:<30}" + "".join(f"{c[m]*100:>10.0f}%" for m in ab.MOVIMENTOS)
              + f"{c['fecha']*100:>7.0f}%{_media(c)*100:>7.1f}%")

    print(f"\n{'METADISCURSO — correlação':<30}" + "".join(f"{c[:11]:>12}" for c in hy.CATEGORIAS)
          + f"{'MÉDIA':>8}")
    for nome, (x, y) in pares.items():
        if nome.startswith("4.1") and not tem_meta_atual:
            continue
        c = corr_meta(x, y)
        res[nome]["metadiscurso"] = c
        print(f"{nome:<30}" + "".join(f"{v:>12.2f}" for v in c.values()) + f"{_media(c):>8.2f}")

    ab_sol = _media(res["sol × sol (estabilidade)"]["abertura"])
    comparado = f"{BARATO} maioria de 3 × sol" if a_.maioria else f"{BARATO} × sol"
    ab_ls = _media(res[comparado]["abertura"])
    me_sol = _media(res["sol × sol (estabilidade)"]["metadiscurso"])
    me_ls = _media(res[comparado]["metadiscurso"])
    passa_ab = ab_ls >= ab_sol - TOL_ABERTURA
    passa_me = me_ls >= me_sol - TOL_METADISCURSO
    est_luna = (_media(res[f"{BARATO} × {BARATO}"]["abertura"]),
                _media(res[f"{BARATO} × {BARATO}"]["metadiscurso"]))

    print("\nCRITÉRIO (fixado antes de rodar)")
    print(f"  abertura:     {BARATO}×sol {ab_ls*100:.1f}%  vs  sol×sol {ab_sol*100:.1f}% "
          f"(tolerância {TOL_ABERTURA*100:.0f} pts) -> {'PASSA' if passa_ab else 'NÃO PASSA'}")
    print(f"  metadiscurso: {BARATO}×sol {me_ls:.2f}  vs  sol×sol {me_sol:.2f} "
          f"(tolerância {TOL_METADISCURSO:.2f}) -> {'PASSA' if passa_me else 'NÃO PASSA'}")
    print(f"  estabilidade do {BARATO}: abertura {est_luna[0]*100:.1f}%, metadiscurso {est_luna[1]:.2f}")
    veredito = BARATO if (passa_ab and passa_me) else FORTE
    print(f"\n  => rotulador escolhido: {veredito}")

    (DADOS / f"resultado_calibracao_rotulador_pt_{BARATO}{'_maioria' if a_.maioria else ''}.json").write_text(json.dumps({
        "amostra": len(itens), "modelos": [BARATO, FORTE], "rodadas": len(RODADAS),
        "pares": res, "criterio": {"abertura": passa_ab, "metadiscurso": passa_me},
        "veredito": veredito}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
