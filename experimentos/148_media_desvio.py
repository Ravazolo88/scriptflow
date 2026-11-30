"""12/11: comportamento técnico da rodada final com média ± desvio e mediana (pedido P5 da reunião de 11/11).

Sem API. Lê os roteiros da rodada final (rodada_final_roteiros_{padrao|generico|sem_lista}_a{1..10}_pt.json, sem os
arquivos _seco) e calcula, por arquitetura e por controle:
  - chamadas ao gerador: mínimo, máximo, média, mediana e quantos roteiros passaram do mínimo da arquitetura;
  - tempo (s) e custo (US$) por roteiro: média ± desvio-padrão, mediana, mínimo e máximo;
  - tokens de entrada e de saída: média ± desvio e mediana;
  - de onde vem a variação do tempo (só descritivo): mediana do tempo em cada uma das 10 amostras (rodadas em
    momentos diferentes, mesmo pedido) e tempo médio por terço de tokens de saída (o raciocínio interno do modelo
    entra nos tokens de saída).
O tempo é o relógio de parede de cada roteiro, com a pesquisa congelada (A2 e A3 recebem o relatório pronto; a
pesquisa dos 6 temas foi feita uma vez e o custo dela fica à parte, em gasto_rodada_final.json).
O desvio é o desvio-padrão amostral dos roteiros; não é faixa de incerteza da média.

Uso (WSL): .venv/bin/python experimentos/148_media_desvio.py
Saída: dados/148_media_desvio_pt.json
"""
import json
import pathlib
import statistics as st

EXP = pathlib.Path(__file__).resolve().parent
DADOS = EXP / "dados"
SAIDA = DADOS / "148_media_desvio_pt.json"
CONDICOES = ("padrao", "generico", "sem_lista")
AMOSTRAS = range(1, 11)
ROTULO = {"generico": "Genérico", "sem_lista": "A1 sem lista"}
ORDEM = ["A1", "A2", "A3", "Genérico", "A1 sem lista"]
MINIMO = {"A1": 1, "A2": 3, "A3": 11, "Genérico": 1, "A1 sem lista": 1}  # mínimo fixado pelo código (pesquisa congelada)


def carregar():
    grupos = {g: [] for g in ORDEM}
    for cond in CONDICOES:
        for n in AMOSTRAS:
            arq = DADOS / f"rodada_final_roteiros_{cond}_a{n}_pt.json"
            for r in json.loads(arq.read_text(encoding="utf-8"))["roteiros"]:
                if r.get("stage") != "done":
                    continue
                if cond != "padrao" and r["arq"] != "A1":
                    continue
                g = ROTULO.get(cond) or r["arq"]
                grupos[g].append({**{k: r.get(k) for k in ("criador", "tema_id", "segundos", "chamadas", "custo_usd",
                                                           "tokens_prompt", "tokens_saida")}, "amostra": n})
    return grupos


def resumo(v, casas=4):
    v = [float(x) for x in v if x is not None]
    return {"n": len(v), "media": round(st.mean(v), casas), "desvio": round(st.stdev(v), casas),
            "mediana": round(st.median(v), casas), "minimo": round(min(v), casas), "maximo": round(max(v), casas),
            "p10": round(st.quantiles(v, n=10)[0], casas), "p90": round(st.quantiles(v, n=10)[-1], casas)}


def main():
    G = carregar()
    out = {"fonte": "rodada_final_roteiros_{padrao|generico|sem_lista}_a{1..10}_pt.json (sem _seco)",
           "nota": "desvio = desvio-padrão amostral dos roteiros; tempo = relógio de parede com a pesquisa congelada",
           "pesquisa_congelada": json.loads((DADOS / "gasto_rodada_final.json").read_text(encoding="utf-8")),
           "grupos": {}}
    for g in ORDEM:
        L = G[g]
        ch = [r["chamadas"] for r in L]
        dist = {}
        for c in ch:
            dist[str(c)] = dist.get(str(c), 0) + 1
        seg = [r["segundos"] for r in L]
        # variação entre as 10 amostras (rodadas em momentos diferentes, mesmo pedido)
        por_amostra = {n: st.median([r["segundos"] for r in L if r["amostra"] == n]) for n in AMOSTRAS}
        # tempo por terço de tokens de saída
        ordenados = sorted(L, key=lambda r: r["tokens_saida"])
        k = len(ordenados) // 3
        tercos = [ordenados[:k], ordenados[k:2 * k], ordenados[2 * k:]]
        out["grupos"][g] = {
            "roteiros": len(L),
            "chamadas": {**resumo(ch, 2), "distribuicao": dict(sorted(dist.items(), key=lambda x: int(x[0]))),
                         "minimo_do_codigo": MINIMO[g],
                         "acima_do_minimo": sum(c > MINIMO[g] for c in ch),
                         "acima_do_minimo_pct": round(100 * sum(c > MINIMO[g] for c in ch) / len(ch), 1)},
            "segundos": resumo(seg, 1),
            "custo_usd": resumo([r["custo_usd"] for r in L], 6),
            "custo_total_usd": round(sum(r["custo_usd"] for r in L), 4),
            "tokens_prompt": resumo([r["tokens_prompt"] for r in L], 0),
            "tokens_saida": resumo([r["tokens_saida"] for r in L], 0),
            "variacao_tempo": {
                "mediana_por_amostra_s": {str(n): round(v, 1) for n, v in por_amostra.items()},
                "menor_e_maior_mediana_de_amostra_s": [round(min(por_amostra.values()), 1),
                                                        round(max(por_amostra.values()), 1)],
                "tempo_medio_por_terco_de_tokens_saida": [
                    {"tokens_saida_faixa": [t[0]["tokens_saida"], t[-1]["tokens_saida"]],
                     "segundos_media": round(st.mean(r["segundos"] for r in t), 1),
                     "segundos_mediana": round(st.median(r["segundos"] for r in t), 1)} for t in tercos],
                "segundos_por_mil_tokens_saida": resumo([1000 * r["segundos"] / r["tokens_saida"] for r in L
                                                         if r["tokens_saida"]], 1),
                "tres_mais_lentos": [{k: r[k] for k in ("criador", "tema_id", "amostra", "segundos", "chamadas",
                                                         "tokens_saida", "custo_usd")}
                                     for r in sorted(L, key=lambda r: -r["segundos"])[:3]],
            },
            # sensibilidade: o mesmo resumo sem o roteiro mais lento do grupo (um caso isolado puxa média e desvio)
            "sem_o_mais_lento": {
                "segundos": resumo(sorted(seg)[:-1], 1),
                "custo_usd": resumo([r["custo_usd"] for r in sorted(L, key=lambda r: r["segundos"])[:-1]], 6)},
            "faltantes": sorted(f"{c}|{t}|a{n}" for c in {r["criador"] for r in L} for t in {r["tema_id"] for r in L}
                                for n in AMOSTRAS if not any(r["criador"] == c and r["tema_id"] == t and r["amostra"] == n
                                                             for r in L)),
        }
    a1, a3 = out["grupos"]["A1"], out["grupos"]["A3"]
    out["razoes_A3_sobre_A1"] = {
        "custo_media": round(a3["custo_usd"]["media"] / a1["custo_usd"]["media"], 1),
        "custo_mediana": round(a3["custo_usd"]["mediana"] / a1["custo_usd"]["mediana"], 1),
        "tempo_media": round(a3["segundos"]["media"] / a1["segundos"]["media"], 1),
        "tempo_mediana": round(a3["segundos"]["mediana"] / a1["segundos"]["mediana"], 1)}
    SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    def br(x, c):
        return f"{x:.{c}f}".replace(".", ",")
    print("grupo | n | chamadas mín-máx (média; acima do mínimo) | tempo média ± desvio (mediana) | custo média ± desvio (mediana)")
    for g in ORDEM:
        d = out["grupos"][g]
        c, s, u = d["chamadas"], d["segundos"], d["custo_usd"]
        print(f"{g} | {d['roteiros']} | {c['minimo']:.0f}-{c['maximo']:.0f} ({br(c['media'], 2)}; {c['acima_do_minimo']} = "
              f"{br(c['acima_do_minimo_pct'], 1)}%) | {br(s['media'], 1)} ± {br(s['desvio'], 1)} s ({br(s['mediana'], 1)}) | "
              f"US$ {br(u['media'], 4)} ± {br(u['desvio'], 4)} ({br(u['mediana'], 4)}) | total US$ {br(d['custo_total_usd'], 2)}")
        print("   chamadas:", c["distribuicao"], "| tempo p10-p90:", s["p10"], "-", s["p90"], "| mín-máx:", s["minimo"], "-", s["maximo"])
        print("   mediana por amostra:", d["variacao_tempo"]["mediana_por_amostra_s"])
        print("   por terço de tokens de saída:", d["variacao_tempo"]["tempo_medio_por_terco_de_tokens_saida"])
        print("   mais lentos:", d["variacao_tempo"]["tres_mais_lentos"], "| faltantes:", d["faltantes"])
        print("   tokens saída:", d["tokens_saida"]["media"], "±", d["tokens_saida"]["desvio"], "| entrada:", d["tokens_prompt"]["media"], "±", d["tokens_prompt"]["desvio"])
    print("razões A3/A1:", out["razoes_A3_sobre_A1"])
    print("pesquisa congelada:", out["pesquisa_congelada"])


if __name__ == "__main__":
    main()
