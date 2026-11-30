"""Faithfulness: o roteiro fica ancorado no material de pesquisa que recebeu?

Sugestão do coorientador na call de 30/09 (00:20:50 a 00:25:34): usar a métrica de
faithfulness dos pipelines de RAG para ver se a geração está ancorada no documento
de base, sem prometer nada sobre viralização. Não mede estilo; mede se a troca de
estilo distorce o conteúdo.

Como é feito (no molde do RAGAS): um modelo lista as afirmações factuais
verificáveis do roteiro e classifica cada uma como sustentada, contradita ou
ausente no material. Faithfulness = sustentadas / total.

Referência: o relatório de pesquisa congelado do tema (o mesmo para todas as
condições, para a comparação ser justa; o texto cru deriva dele). Grupos:
  A2 a2_com_tema   recebe o relatório inteiro
  A2 a2_texto_cru  recebe o texto cru feito a partir do relatório
  A3 v2_pt         o redator recebe o relatório (via supervisor)
  A1 v2_pt         não recebe pesquisa nenhuma: é o CONTROLE. Mostra quanto do
                   roteiro coincide com o relatório só pelo que o modelo já sabe

Juiz: gpt-4.1-mini, temperatura 0. Gasto em dados/gasto_rodada_v2.json, campo
juiz_usd, com teto.

Uso (venv do projeto ou de experimentos, no WSL):
    python experimentos/44_faithfulness.py --teto 0.18
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import pathlib
import statistics as st
import threading
from concurrent.futures import ThreadPoolExecutor

AQUI = pathlib.Path(__file__).resolve().parent
DADOS = AQUI / "dados"
RESPOSTAS = DADOS / "faithfulness_respostas_pt.json"
SAIDA = DADOS / "faithfulness_pt.json"
GASTO = DADOS / "gasto_rodada_v2.json"
MODELO = "gpt-4.1-mini"
PRECO = {"entrada": 0.40, "cache": 0.10, "saida": 1.60}
GRUPOS = [("a2_com_tema", "A2"), ("a2_texto_cru", "A2"), ("v2_pt", "A3"), ("v2_pt", "A1")]

SISTEMA = (
    "Você verifica se as afirmações de um roteiro de vídeo curto estão sustentadas por um "
    "material de referência.\n\n"
    "Liste cada afirmação factual verificável do roteiro: fatos, números, datas, nomes, lugares, "
    "relações de causa. Ignore opiniões, perguntas, chamadas a quem assiste e frases de efeito. "
    "Para cada afirmação, classifique:\n"
    "  s = sustentada: o material diz isso\n"
    "  c = contradita: o material diz o contrário\n"
    "  a = ausente: o material não trata disso\n\n"
    "Responda em JSON: {{\"afirmacoes\": [{{\"a\": \"resumo em até 12 palavras\", \"v\": \"s|c|a\"}}]}}\n\n"
    "--- MATERIAL DE REFERÊNCIA ---\n{material}\n--- FIM ---"
)


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def tarefas():
    temas = _ler(DADOS / "exploratorio_roteiros_pt.json", {})["temas"]
    out = []
    for r in _ler(DADOS / "rodada_v2_roteiros_pt.json", {"roteiros": []})["roteiros"]:
        if (r["condicao"], r["arquitetura"]) not in GRUPOS:
            continue
        ref = temas[f"{r['criador']}:{r['video']}"]["pesquisa"]
        out.append({"chave": f"{r['condicao']}|{r['arquitetura']}|{r['criador']}|{r['video']}|r{r['repeticao']}",
                    "grupo": f"{r['condicao']}|{r['arquitetura']}", "sistema": SISTEMA.format(material=ref),
                    "roteiro": (r["roteiro"] or "").strip(), "criador": r["criador"]})
    return out


def chamar(lista, teto) -> None:
    from openai import OpenAI

    cli = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    feitas = _ler(RESPOSTAS, {})
    gasto = _ler(GASTO, {})
    gasto.setdefault("juiz_usd", 0.0)
    trava, parar, etapa = threading.Lock(), threading.Event(), [0.0]
    pend = [t for t in lista if t["chave"] not in feitas]
    print(f"{len(pend)} roteiros a verificar | teto US$ {teto:.2f}")

    def uma(t):
        if parar.is_set():
            return
        try:
            r = cli.chat.completions.create(
                model=MODELO, temperature=0, response_format={"type": "json_object"},
                messages=[{"role": "system", "content": t["sistema"]},
                          {"role": "user", "content": f"Roteiro:\n\n{t['roteiro']}"}])
            d = json.loads(r.choices[0].message.content or "{}")
        except Exception as e:
            print(f"  falhou {t['chave']}: {type(e).__name__}")
            return
        u = r.usage
        cache = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        c = ((u.prompt_tokens - cache) * PRECO["entrada"] + cache * PRECO["cache"]
             + u.completion_tokens * PRECO["saida"]) / 1e6
        with trava:
            etapa[0] += c
            gasto["juiz_usd"] += c
            feitas[t["chave"]] = d.get("afirmacoes", [])
            if etapa[0] >= teto:
                parar.set()

    # uma chamada por relatório primeiro, para o cache do prefixo valer nas outras
    vistos, primeiro, resto = set(), [], []
    for t in pend:
        (resto if t["sistema"] in vistos else primeiro).append(t)
        vistos.add(t["sistema"])
    for lote, n in ((primeiro, 4), (resto, 6)):
        with ThreadPoolExecutor(max_workers=n) as ex:
            list(ex.map(uma, lote))
    RESPOSTAS.write_text(json.dumps(feitas, ensure_ascii=False, indent=1), encoding="utf-8")
    GASTO.write_text(json.dumps(gasto, indent=2), encoding="utf-8")
    print(f"custo desta execução US$ {etapa[0]:.4f}" + (" | TETO ATINGIDO" if parar.is_set() else ""))


def resumir(lista) -> dict:
    feitas = _ler(RESPOSTAS, {})
    g = collections.defaultdict(list)
    for t in lista:
        afs = feitas.get(t["chave"])
        if afs is None:
            continue
        v = [str(a.get("v", "")).strip().lower()[:1] for a in afs]
        n = len(v)
        g[t["grupo"]].append({"n": n, "s": v.count("s"), "c": v.count("c"), "a": v.count("a")})
    out = {"modelo": MODELO, "referencia": "relatório de pesquisa congelado do tema", "grupos": {}}
    for k, linhas in g.items():
        com = [x for x in linhas if x["n"]]
        out["grupos"][k] = {
            "n_roteiros": len(linhas),
            "faithfulness_media": st.fmean(x["s"] / x["n"] for x in com) if com else None,
            "contraditas_por_roteiro": st.fmean(x["c"] for x in linhas),
            "afirmacoes_por_roteiro": st.fmean(x["n"] for x in linhas),
            "fracao_ausentes": sum(x["a"] for x in linhas) / max(sum(x["n"] for x in linhas), 1)}
    SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teto", type=float, default=0.18)
    ap.add_argument("--sem-chamar", action="store_true")
    a = ap.parse_args()
    lista = tarefas()
    if not a.sem_chamar:
        chamar(lista, a.teto)
    out = resumir(lista)
    print(f"{'grupo':<20}{'n':>4}{'faithfulness':>14}{'contraditas':>13}{'afirmações':>12}{'ausentes':>10}")
    for k, v in out["grupos"].items():
        f = v["faithfulness_media"]
        print(f"{k:<20}{v['n_roteiros']:>4}{(f or 0) * 100:>13.1f}%{v['contraditas_por_roteiro']:>13.2f}"
              f"{v['afirmacoes_por_roteiro']:>12.1f}{v['fracao_ausentes'] * 100:>9.1f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
