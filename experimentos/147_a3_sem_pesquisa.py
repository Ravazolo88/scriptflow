"""12/11 (reunião de 11/11, item 14 da revisão interna, B1-3): a A3 sem a pesquisa.

Pergunta: a vantagem da A3 na família ritmo da régua (136) e os números e datas que ela põe no roteiro vêm da
arquitetura ou do relatório de pesquisa que ela recebe? A A1 não recebe pesquisa; A2 e A3 recebem a mesma. Só
gerando a A3 sem pesquisa dá para separar as duas coisas.

Desenho (fixado antes de gerar):
  - A3 na configuração da rodada final (101_rodada_final.py: GERADOR=deepseek/deepseek-v4.1-flash, PROMPT_VERSAO=p12,
    GEN_TEMPERATURE=0.7, provedor Morph), nos 6 temas da rodada final × 7 criadores × 3 amostras = 126 roteiros.
  - O relatório de pesquisa é trocado por um texto vazio de propósito: "Sem pesquisa: escreva com o que você sabe
    sobre o tema." Ele entra pelo mesmo caminho da pesquisa congelada (session.research_report), e por isso o
    estrategista e o redator recebem esse texto no lugar do relatório. Como research_report não fica vazio, o
    supervisor nunca é levado ao pesquisador (agents/a3_supervisor._rota_legal), que é o único nó com tavily_search:
    nenhuma busca na web acontece. A conferência sai do rastro de cada roteiro (nenhuma etapa "pesquisa" e nenhuma
    chamada a tavily_search).
  - A ficha de estilo vai ao registro (campo "ficha", gravado pelo 101).
Comparação (sem API) com a A3 da rodada final, amostras 1 a 3, nos mesmos 42 pares criador × tema:
  acerto da régua v2; margem por família (como no 136: distância normalizada ao concorrente mais perto menos a
  distância ao criador pedido, > 0 = acerto; a soma das 4 famílias dá a margem total); distância ao criador pedido por
  família; números e datas por 100 palavras (contagem do 136); travessão e markdown (expressões do 137); medidas de
  ritmo do extrator. Diferença "sem − com" pareada (média das 3 amostras por par), com faixa de 95% reamostrando os
  42 pares e, como unidade principal, reamostrando os 7 criadores. A1 e A2 da rodada final (amostras 1 a 3) ficam ao
  lado como referência.
Gasto: o mesmo arquivo do 146 (dados/gasto_146_147.json), teto de US$ 1,20 para os dois juntos; o 147 roda depois do
146 e para se o gasto não couber.

Uso (WSL, venv do projeto):
  GERADOR=deepseek/deepseek-v4.1-flash PROMPT_VERSAO=p12 GEN_TEMPERATURE=0.7 OUTPUT_LANGUAGE=pt LANGSMITH_TRACING=false \\
      LANGCHAIN_TRACING_V2=false .venv/bin/python experimentos/147_a3_sem_pesquisa.py --gerar --amostras 1 2 3
  COM_RESERVA3=1 ... --avaliar
Saídas: dados/147_pesquisa_vazia_pt.json, dados/147_a3_sem_pesquisa_roteiros_a{n}_pt.json,
dados/147_a3_sem_pesquisa_pt.json (avaliação)
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import re
import sys

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
sys.path.insert(0, str(EXP.parent))

TEXTO_VAZIO = "Sem pesquisa: escreva com o que você sabe sobre o tema."
PESQ_VAZIA = DD / "147_pesquisa_vazia_pt.json"
SAIDA = DD / "147_a3_sem_pesquisa_pt.json"
CUSTO_A3 = 0.0033  # US$ por roteiro, média da A3 na rodada final (420 roteiros: 0,003248)


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


m146 = _mod("m146", "146_tema_de_video_real.py")
ler, gravar = m146.ler, m146.gravar


def arquivo(n):
    return DD / f"147_a3_sem_pesquisa_roteiros_a{n}_pt.json"


def gerar(amostras):
    m146.conferir_config()
    temas = _mod("m101_temas", "101_rodada_final.py").TEMAS
    gravar(PESQ_VAZIA, {k: {"tema": t, "pesquisa": TEXTO_VAZIO, "fontes": [], "alertas": []} for k, (t, _) in temas.items()})
    for n in amostras:
        faltam = 42 - sum(1 for r in ler(arquivo(n), {"roteiros": []})["roteiros"] if r.get("stage") == "done")
        if m146.gasto_total() + faltam * CUSTO_A3 > m146.TETO_TOTAL:
            print(f"amostra {n} não cabe: gasto {m146.gasto_total():.4f} + {faltam} × {CUSTO_A3} > {m146.TETO_TOTAL}. Parando.", flush=True)
            break
        m = m146.instancia(f"m101_147_{n}", "147", temas, PESQ_VAZIA)
        m.CONDICAO, m.AMOSTRA = "a3_sem_pesquisa", n
        m.ROTEIROS = arquivo(n)
        m.gerar("A3", m146.TETO_TOTAL)
        print(f"== amostra {n} | gasto total {m146.gasto_total():.4f}", flush=True)
        if m146.gasto_total() >= m146.TETO_PARADA:
            print("teto de parada atingido. Parando.", flush=True)
            break


# contagens do 136 (números e datas) e do 137 (travessão e markdown)
EXT = set("""dois duas tres quatro cinco seis sete oito nove dez onze doze treze quatorze catorze quinze dezesseis
dezessete dezoito dezenove vinte trinta quarenta cinquenta sessenta setenta oitenta noventa cem cento duzentos
duzentas trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos mil milhao milhoes bilhao
bilhoes trilhao trilhoes metade dobro triplo""".split())
MESES = set("janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split())
RE_NUM = re.compile(r"\d+(?:[.,]\d+)*")
RE_ANO = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")
RE_TRAV = re.compile(r"[—–]")
RE_MD = re.compile(r"\*\*|^\s*#", re.M)


def medidas(d):
    F, ws, t = d["F"], d["ws"], d["texto"]
    n = max(len(ws), 1)
    num = (100 * len(RE_NUM.findall(t)) / n + 100 * (sum(w in EXT for w in ws) + " ".join(ws).count("por cento")) / n
           + 100 * (len(RE_ANO.findall(t)) + sum(w in MESES for w in ws) + ws.count("seculo")) / n)
    return {"palavras": len(ws), "numeros_e_datas_100": num,
            "tem_travessao": float(bool(RE_TRAV.search(t))), "travessoes_100": 100 * len(RE_TRAV.findall(t)) / n,
            "tem_markdown": float(bool(RE_MD.search(t))),
            "pal_por_frase": F["ritmo_pal_sentenca"], "prop_frases_curtas": F["ritmo_prop_curta"],
            "alternancia": F["ritmo_rajada"], "virgulas_100": F["ritmo_densidade_virgula"],
            "marcas_100": sum(v for k, v in F.items() if k.startswith("fala_"))}


def avaliar():
    import numpy as np
    sys.argv = [sys.argv[0]]
    m = _mod("m119", "119_assunto_obediencia.py")
    FAMS = list(m.REGUAS[m.V2])
    SETE, IDX = m.SETE, m.IDX
    rng = np.random.default_rng(20261112)
    B = 5000
    R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
    NV = [d for d in R if d["part"] == "nv"]
    VIS = [d for d in R if d["part"] == "visto"]
    AJ, Y = m.ajustar(FAMS, NV)
    DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
    ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}

    ROT, sem_web = [], []
    for n in (1, 2, 3):
        for r in ler(arquivo(n), {"roteiros": []})["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                d = m.prep(r["roteiro"], r["criador"])
                d.update(grupo="A3 sem pesquisa", amostra=n, tema=r["tema_id"], custo=r.get("custo_usd"), chamadas=r.get("chamadas"),
                         ficha=bool(r.get("ficha")))
                ROT.append(d)
                ra = r.get("rastro") or {}
                sem_web.append({"etapa_pesquisa": "pesquisa" in ra,
                                "tavily": sum((v.get("ferramentas") or {}).get("tavily_search", 0) for v in ra.values())})
        for r in ler(DD / f"rodada_final_roteiros_padrao_a{n}_pt.json")["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                d = m.prep(r["roteiro"], r["criador"])
                d.update(grupo=r["arq"] if r["arq"] != "A3" else "A3 com pesquisa", amostra=n, tema=r["tema_id"],
                         custo=r.get("custo_usd"), chamadas=r.get("chamadas"), ficha=bool(r.get("ficha")))
                ROT.append(d)
    N = {f: m.dist_familia(AJ, Y, f, ROT) / ESC[f] for f in FAMS}
    TOT = sum(N[f] for f in FAMS)
    ii = np.arange(len(ROT))
    ped = np.array([IDX[d["criador"]] for d in ROT])
    T2 = TOT.copy()
    T2[ii, ped] = np.inf
    riv = T2.argmin(1)
    for i, d in enumerate(ROT):
        d["acerto"] = 100.0 * (int(TOT[i].argmin()) == ped[i])
        d["atribuido"] = SETE[int(TOT[i].argmin())]
        d["margem"] = float(TOT[i, riv[i]] - TOT[i, ped[i]])
        for f in FAMS:
            d[f"margem_{f}"] = float(N[f][i, riv[i]] - N[f][i, ped[i]])
            d[f"dist_{f}"] = float(N[f][i, ped[i]])
        d.update(medidas(d))
    GR = ["A3 sem pesquisa", "A3 com pesquisa", "A1", "A2"]
    temas = sorted({d["tema"] for d in ROT})
    PARES = [(c, t) for c in SETE for t in temas]
    MED = (["acerto", "margem"] + [f"margem_{f}" for f in FAMS] + [f"dist_{f}" for f in FAMS] +
           ["numeros_e_datas_100", "tem_travessao", "travessoes_100", "tem_markdown", "palavras", "pal_por_frase",
            "prop_frases_curtas", "alternancia", "virgulas_100", "marcas_100"])

    def por_par(g, k):
        acc = collections.defaultdict(list)
        for d in ROT:
            if d["grupo"] == g:
                acc[(d["criador"], d["tema"])].append(d[k])
        return np.array([np.mean(acc[p]) if acc[p] else np.nan for p in PARES])

    def fx(v):
        return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]

    def dif(k, g1="A3 sem pesquisa", g2="A3 com pesquisa"):
        a, b = por_par(g1, k), por_par(g2, k)
        ok = ~np.isnan(a) & ~np.isnan(b)
        dd = (a - b)[ok]
        cr = np.array([np.mean([x for x, p, o in zip(a - b, PARES, ok) if o and p[0] == c]) for c in SETE])
        return {"sem_menos_com": round(float(dd.mean()), 4),
                "faixa95_pares": fx(dd[rng.integers(0, len(dd), (B, len(dd)))].mean(1)),
                "faixa95_criadores": fx(cr[rng.integers(0, 7, (B, 7))].mean(1)),
                "criadores_com_sinal_negativo": int((cr < 0).sum()), "criadores_com_sinal_positivo": int((cr > 0).sum()),
                "pares": int(ok.sum())}

    res = {"conferencia_sem_web": {"roteiros": len(sem_web), "com_etapa_pesquisa": sum(x["etapa_pesquisa"] for x in sem_web),
                                   "chamadas_tavily": sum(x["tavily"] for x in sem_web)},
           "n": dict(collections.Counter(d["grupo"] for d in ROT)),
           "fichas_gravadas": {g: sum(d["ficha"] for d in ROT if d["grupo"] == g) for g in GR},
           "media_por_grupo": {g: {k: round(float(np.mean([d[k] for d in ROT if d["grupo"] == g])), 4) for k in MED} for g in GR if any(d["grupo"] == g for d in ROT)},
           "videos_reais_media_dos_7": {k: round(float(np.mean([np.mean([medidas(d)[k] for d in R if d["criador"] == c]) for c in SETE])), 4)
                                        for k in ("numeros_e_datas_100", "tem_travessao", "tem_markdown", "palavras", "pal_por_frase",
                                                  "prop_frases_curtas", "alternancia", "virgulas_100", "marcas_100")},
           "sem_menos_com": {k: dif(k) for k in MED},
           "referencia_A3_com_menos_A1": {k: dif(k, "A3 com pesquisa", "A1") for k in ["acerto", "margem", "margem_ritmo", "numeros_e_datas_100"]},
           "referencia_A3_sem_menos_A1": {k: dif(k, "A3 sem pesquisa", "A1") for k in ["acerto", "margem", "margem_ritmo", "numeros_e_datas_100"]},
           "por_criador": {}, "custo": {}}
    for c in SETE:
        res["por_criador"][c] = {g: {k: round(float(np.mean([d[k] for d in ROT if d["grupo"] == g and d["criador"] == c])), 3)
                                     for k in ("acerto", "margem", "margem_ritmo", "numeros_e_datas_100", "tem_travessao", "pal_por_frase")}
                                 for g in GR if any(d["grupo"] == g and d["criador"] == c for d in ROT)}
    for g in ("A3 sem pesquisa", "A3 com pesquisa"):
        L = [d for d in ROT if d["grupo"] == g]
        res["custo"][g] = {"total_usd": round(sum(d["custo"] or 0 for d in L), 4),
                           "media_usd": round(float(np.mean([d["custo"] or 0 for d in L])), 6),
                           "desvio_usd": round(float(np.std([d["custo"] or 0 for d in L])), 6),
                           "chamadas_media": round(float(np.mean([d["chamadas"] or 0 for d in L])), 2),
                           "chamadas_min_max": [int(min(d["chamadas"] or 0 for d in L)), int(max(d["chamadas"] or 0 for d in L))]}
    res["confusao_A3_sem_pesquisa"] = {c: dict(collections.Counter(d["atribuido"] for d in ROT if d["grupo"] == "A3 sem pesquisa" and d["criador"] == c)) for c in SETE}
    out = {"desenho": __doc__.split("Uso (WSL")[0].strip(), "texto_no_lugar_da_pesquisa": TEXTO_VAZIO, "escala": ESC,
           "gasto": ler(m146.GASTO, {}), "resultado": res}
    gravar(SAIDA, out)
    print(json.dumps(res, ensure_ascii=False, indent=1)[:15000])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--amostras", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--avaliar", action="store_true")
    a = ap.parse_args()
    if a.gerar:
        gerar(a.amostras)
    if a.avaliar:
        avaliar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
