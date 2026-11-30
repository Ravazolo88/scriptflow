"""12/11 (item 8 da revisão interna, C4 + C6): juiz com texto normalizado e reteste da configuração final.

Juiz idêntico ao da rodada final (101_rodada_final.juiz): Sonnet pela linha de comando claude -p (cota da conta, nunca
pelo OpenRouter nem por chave de API), sistema SIS_SIM + "nota geral, depois uma justificativa", 12 referências (os 12
primeiros vídeos de referência de holdout + reserva2 + reserva3 de cada criador), pedido cego ("Criador X").

Subamostra fixa: amostra 1 da condição padrão da rodada final, 7 criadores × 6 temas × A1, A2, A3 = 126 roteiros
(lista gravada em dados/144_subamostra_pt.json, para o item 9 reaproveitar).

(a) Texto normalizado. Os roteiros da A3 da subamostra que têm travessão (— ou –) ou markdown (**, __, # no início
    da linha, marcador de lista no início da linha, * de itálico) são rejulgados com esses sinais removidos, por uma
    regra mecânica fixada antes de rodar (limpar(), abaixo): intervalo numérico sem espaço (1931–1933) vira
    "1931 a 1933"; travessão no início ou no fim da linha some; os demais viram vírgula; ** __ * somem; # e marcador
    de lista no início da linha somem; pontuação dobrada que a troca cria (", ," ",." ",?") é desfeita. Nenhuma
    palavra é tirada nem acrescentada. A1 e A2 não têm esses sinais na amostra 1 (conferido: 0 de 42 em cada).
(b) Reteste. Os 126 roteiros, sem mudança nenhuma, são julgados mais uma vez.

CRITÉRIOS, ESCRITOS ANTES DE RODAR (12/11, antes da primeira chamada):
  Faixas de 95% por reamostragem (10.000 reamostras, semente fixa), em duas versões: sorteando roteiros (ou pares
  criador × tema) e sorteando criadores (7 unidades; a mais conservadora). O veredito usa a faixa por criador; a
  outra vai junto, como leitura.
  (a) Formatação.
      a1. Medida principal: limpo − cru, dentro do mesmo roteiro, com cru = nota da rodada final (pedido do item 8).
          Medidas de apoio: limpo − cru do reteste (julgado na mesma sessão que o limpo) e limpo − média dos dois
          crus. Referência de ruído: reteste − rodada nos mesmos roteiros, sem limpeza.
      a2. "A formatação pesa na nota" só se: média de limpo − cru (rodada) > 0 com faixa inteira acima de zero E
          limpo − cru (reteste) com o mesmo sinal. Se a faixa incluir o zero: "não se confirmou com esta amostra"
          (com ~24 roteiros, efeito de 0,2 ponto, que é o estimado na revisão interna, pode ficar escondido no ruído; dizer
          isso, e não "não há efeito").
      a3. Quanto da penalidade da A3 a limpeza desfaz: A3 − A1 e A3 − A2 nos 42 pares da subamostra, com a nota
          crua e com a nota limpa no lugar da crua para os roteiros limpos. Relatar a fração desfeita só se a2
          passar; se não, relatar as duas diferenças sem fração.
  (b) Reteste.
      b1. Proporção de notas idênticas, proporção com diferença de no máximo 1 ponto, diferença média (reteste −
          rodada) com faixa, diferença absoluta média, maior diferença; por arquitetura e no total. Desvio de um
          julgamento estimado pelo desvio das diferenças dividido por raiz de 2.
      b2. Referência fixada antes: no teste 133, a configuração (6 refs, só nota) repetiu 39 de 49 notas (80%) e
          (3 refs, formato antigo) 29 de 49 (59%). "O juiz repete" se, no total, ≥ 60% de notas idênticas e ≥ 90%
          a no máximo 1 ponto. "Desloca" se a faixa da diferença média (por criador) não incluir o zero.
      b3. "A penalidade da A3 se repete no reteste" se A3 − A1 e A3 − A2 nos 42 pares forem negativas no reteste.
          Relatar a faixa e em quantos dos 7 criadores o sinal é negativo, na rodada e no reteste.
  Tudo é posterior aos dados da rodada final e, portanto, exploratório. Uma rodada de reteste, uma de limpeza.

Uso (Windows, claude no PATH): python experimentos/144_juiz_normalizado_e_reteste.py [--max N] [--resumo]
  --resumo   só recalcula o resumo a partir do que já foi julgado (sem chamada)
Saídas: dados/144_subamostra_pt.json, dados/144_juiz_normalizado_e_reteste_pt.json (grava a cada 20; retomável),
        dados/144_gasto_sonnet_preco_tabela.json (custo de tabela informado pelo claude -p; a cota não é cobrada)
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import pathlib
import random
import re
import statistics as st
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
sys.path.insert(0, str(RAIZ))
DADOS = EXP / "dados"
SAIDA = DADOS / "144_juiz_normalizado_e_reteste_pt.json"
SUBAMOSTRA = DADOS / "144_subamostra_pt.json"
GASTO = DADOS / "144_gasto_sonnet_preco_tabela.json"
ROTEIROS = DADOS / "rodada_final_roteiros_padrao_a1_pt.json"
JUIZ_RF = DADOS / "rodada_final_juiz_padrao_a1_pt.json"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
N_REFS = 12
MODELO = "claude-sonnet-5-5"
B = 10000
SEMENTE = 20261112
_trava = threading.Lock()

TRAV = re.compile("[—–]")
MD = re.compile(r"\*|__|^[ \t]*#|^[ \t]*(?:[-•]|\d+[.)])[ \t]+", re.M)


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _gravar(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _mod(nome, arq):
    sp = importlib.util.spec_from_file_location(nome, EXP / arq)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def limpar(t: str) -> str:
    """Regra mecânica fixada antes de rodar: tira travessão e markdown sem tirar nem pôr palavra."""
    s = t.replace("**", "").replace("__", "")
    s = re.sub(r"^[ \t]*#{1,6}[ \t]*", "", s, flags=re.M)
    s = re.sub(r"^[ \t]*(?:[-*•]|\d+[.)])[ \t]+", "", s, flags=re.M)
    s = s.replace("*", "")
    s = re.sub(r"(\d)[–—](\d)", r"\1 a \2", s)
    s = re.sub(r"^[ \t]*[–—][ \t]*", "", s, flags=re.M)
    s = re.sub(r"[ \t]*[–—][ \t]*(?=\n|$)", "", s)
    s = re.sub(r"[ \t]*[–—][ \t]*", ", ", s)
    s = re.sub(r",[ \t]*([.,!?;:])", r"\1", s)
    s = re.sub(r"([.!?;:])[ \t]*,", r"\1", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s


def subamostra():
    rot = _ler(ROTEIROS, {"roteiros": []})["roteiros"]
    jrf = _ler(JUIZ_RF, {})
    sub = []
    for r in rot:
        if r.get("stage") != "done" or not (r.get("roteiro") or "").strip():
            continue
        k = f"{r['arq']}|{r['criador']}|{r['tema_id']}"
        t = r["roteiro"]
        n_tr, n_md = len(TRAV.findall(t)), len(MD.findall(t))
        sub.append({"id": k, "arq": r["arq"], "criador": r["criador"], "tema_id": r["tema_id"], "condicao": "padrao",
                    "amostra": 1, "arquivo_roteiros": ROTEIROS.name, "arquivo_juiz": JUIZ_RF.name,
                    "nota_rodada": (jrf.get(k) or {}).get("nota_geral"), "n_travessao": n_tr, "n_markdown": n_md,
                    "rejulgar_limpo": r["arq"] == "A3" and (n_tr + n_md) > 0, "_texto": t})
    sub.sort(key=lambda x: (x["arq"], SETE.index(x["criador"]), x["tema_id"]))
    return sub


def _refs():
    refs = {}
    for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            refs.setdefault(c, []).extend({"sem": v["transcription"].strip()} for v in vs if v["transcription"].strip())
    return refs


# ------------------------------------------------------------------ contas (sem chamada)

def _faixa(valores, grupos=None, f=st.mean):
    """Faixa de 95% por reamostragem. Sem grupos: sorteia os valores. Com grupos: sorteia os grupos (criadores)."""
    rng = random.Random(SEMENTE)
    if not valores:
        return None
    if grupos is None:
        n = len(valores)
        bs = sorted(f([valores[rng.randrange(n)] for _ in range(n)]) for _ in range(B))
    else:
        por = {}
        for v, g in zip(valores, grupos):
            por.setdefault(g, []).append(v)
        gs = list(por)
        bs = []
        for _ in range(B):
            amo = [x for _ in gs for x in por[gs[rng.randrange(len(gs))]]]
            bs.append(f(amo))
        bs.sort()
    return [round(bs[int(0.025 * B)], 3), round(bs[int(0.975 * B) - 1], 3)]


def _desc(d, grupos):
    if not d:
        return {"n": 0}
    return {"n": len(d), "media": round(st.mean(d), 3), "faixa_roteiros": _faixa(d),
            "faixa_criadores": _faixa(d, grupos), "media_abs": round(st.mean(abs(x) for x in d), 3),
            "identicas": sum(x == 0 for x in d), "pct_identicas": round(100 * sum(x == 0 for x in d) / len(d), 1),
            "ate_1": sum(abs(x) <= 1 for x in d), "pct_ate_1": round(100 * sum(abs(x) <= 1 for x in d) / len(d), 1),
            "sobe": sum(x > 0 for x in d), "desce": sum(x < 0 for x in d), "maior_abs": max(abs(x) for x in d),
            "desvio_dif": round(st.pstdev(d), 3) if len(d) > 1 else None,
            "desvio_um_julgamento": round(st.pstdev(d) / 2 ** 0.5, 3) if len(d) > 1 else None,
            "distribuicao": {str(k): sum(x == k for x in d) for k in sorted(set(d))}}


def _postos(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def _pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else None


def _gap(notas, a, b):
    """notas: {(arq, criador, tema): nota}. Diferença a − b nos pares em que as duas existem."""
    d, g, por_c = [], [], {}
    for (arq, c, t), v in notas.items():
        if arq == a and (b, c, t) in notas:
            x = v - notas[(b, c, t)]
            d.append(x)
            g.append(c)
            por_c.setdefault(c, []).append(x)
    medias_c = {c: round(st.mean(v), 3) for c, v in por_c.items()}
    return {"n_pares": len(d), "media": round(st.mean(d), 3) if d else None, "faixa_pares": _faixa(d),
            "faixa_criadores": _faixa(d, g), "por_criador": medias_c,
            "criadores_negativos": sum(v < 0 for v in medias_c.values()),
            "criadores_positivos": sum(v > 0 for v in medias_c.values())}


def resumo(sub, est):
    def nota(k):
        v = est.get(k)
        return float(v["nota_geral"]) if isinstance(v, dict) and isinstance(v.get("nota_geral"), (int, float)) else None

    rodada, reteste, limpo = {}, {}, {}
    for s in sub:
        chave = (s["arq"], s["criador"], s["tema_id"])
        if s["nota_rodada"] is not None:
            rodada[chave] = float(s["nota_rodada"])
        r = nota("reteste|" + s["id"])
        if r is not None:
            reteste[chave] = r
        if s["rejulgar_limpo"]:
            li = nota("limpo|" + s["id"])
            if li is not None:
                limpo[chave] = li
    out = {"n_subamostra": len(sub), "n_reteste_feitos": len(reteste), "n_limpo_feitos": len(limpo),
           "n_limpo_previstos": sum(s["rejulgar_limpo"] for s in sub),
           "a3_sinais": {"so_travessao": sum(s["arq"] == "A3" and s["n_travessao"] and not s["n_markdown"] for s in sub),
                         "so_markdown": sum(s["arq"] == "A3" and s["n_markdown"] and not s["n_travessao"] for s in sub),
                         "os_dois": sum(s["arq"] == "A3" and s["n_markdown"] and s["n_travessao"] for s in sub),
                         "sem_sinal": sum(s["arq"] == "A3" and not (s["n_markdown"] or s["n_travessao"]) for s in sub)}}

    # (b) reteste
    rt = {}
    for arq in ("A1", "A2", "A3", "todas"):
        ks = [k for k in reteste if k in rodada and (arq == "todas" or k[0] == arq)]
        rt[arq] = _desc([reteste[k] - rodada[k] for k in ks], [k[1] for k in ks])
    ks = [k for k in reteste if k in rodada]
    if len(ks) > 2:
        rt["correlacao_postos_rodada_reteste"] = round(_pearson(_postos([rodada[k] for k in ks]),
                                                                 _postos([reteste[k] for k in ks])), 3)
        rt["media_rodada"] = {a: round(st.mean(rodada[k] for k in ks if k[0] == a), 3) for a in ("A1", "A2", "A3")}
        rt["media_reteste"] = {a: round(st.mean(reteste[k] for k in ks if k[0] == a), 3) for a in ("A1", "A2", "A3")}
    out["b_reteste"] = rt
    tot = rt["todas"]
    out["b_veredito"] = None if not tot.get("n") else {
        "repete (>=60% idênticas e >=90% até 1 ponto)": tot["pct_identicas"] >= 60 and tot["pct_ate_1"] >= 90,
        "desloca (faixa por criador sem o zero)": not (tot["faixa_criadores"][0] <= 0 <= tot["faixa_criadores"][1])}

    # penalidade da A3 na subamostra
    pen = {"rodada": {"A3-A1": _gap(rodada, "A3", "A1"), "A3-A2": _gap(rodada, "A3", "A2"), "A2-A1": _gap(rodada, "A2", "A1")}}
    if len(reteste) == len(sub):
        pen["reteste"] = {"A3-A1": _gap(reteste, "A3", "A1"), "A3-A2": _gap(reteste, "A3", "A2"), "A2-A1": _gap(reteste, "A2", "A1")}
        pen["media_rodada_reteste"] = {g: _gap({k: (rodada[k] + reteste[k]) / 2 for k in rodada}, *g.split("-"))
                                       for g in ("A3-A1", "A3-A2")}
    out["penalidade_a3_subamostra"] = pen
    if "reteste" in pen:
        out["b3_veredito"] = {"A3-A1 negativa no reteste": pen["reteste"]["A3-A1"]["media"] < 0,
                              "A3-A2 negativa no reteste": pen["reteste"]["A3-A2"]["media"] < 0}

    # (a) limpo × cru
    a = {}
    kl = [k for k in limpo if k in rodada]
    a["limpo_menos_cru_rodada"] = _desc([limpo[k] - rodada[k] for k in kl], [k[1] for k in kl])
    kr = [k for k in kl if k in reteste]
    a["limpo_menos_cru_reteste"] = _desc([limpo[k] - reteste[k] for k in kr], [k[1] for k in kr])
    a["limpo_menos_media_crus"] = _desc([limpo[k] - (rodada[k] + reteste[k]) / 2 for k in kr], [k[1] for k in kr])
    a["ruido_reteste_menos_rodada_mesmos"] = _desc([reteste[k] - rodada[k] for k in kr], [k[1] for k in kr])
    a3_sem = [k for k in rodada if k[0] == "A3" and k not in {(s["arq"], s["criador"], s["tema_id"]) for s in sub if s["rejulgar_limpo"]}]
    a3_com = [k for k in rodada if k[0] == "A3" and k not in a3_sem]
    a["nota_rodada_media_a3_com_sinal"] = round(st.mean(rodada[k] for k in a3_com), 3) if a3_com else None
    a["nota_rodada_media_a3_sem_sinal"] = round(st.mean(rodada[k] for k in a3_sem), 3) if a3_sem else None
    a["por_roteiro"] = [{"id": f"A3|{k[1]}|{k[2]}", "cru_rodada": rodada[k], "cru_reteste": reteste.get(k), "limpo": limpo[k]}
                        for k in sorted(kl, key=lambda k: (SETE.index(k[1]), k[2]))]
    out["a_limpo_x_cru"] = a
    d = a["limpo_menos_cru_rodada"]
    if d.get("n") and len(kl) == out["n_limpo_previstos"]:
        f = d["faixa_criadores"]
        out["a_veredito"] = {"formatação pesa na nota (faixa por criador acima de zero e mesmo sinal no reteste)":
                             d["media"] > 0 and f[0] > 0 and (a["limpo_menos_cru_reteste"].get("media") or 0) > 0}
        # a3: substitui a nota crua pela limpa nos roteiros limpos
        com_limpo = {k: limpo.get(k, v) for k, v in rodada.items()}
        pen["rodada_com_limpo"] = {"A3-A1": _gap(com_limpo, "A3", "A1"), "A3-A2": _gap(com_limpo, "A3", "A2")}
        if "reteste" in pen:
            com_limpo_rt = {k: limpo.get(k, v) for k, v in reteste.items()}
            pen["reteste_com_limpo"] = {"A3-A1": _gap(com_limpo_rt, "A3", "A1"), "A3-A2": _gap(com_limpo_rt, "A3", "A2")}
    return out


# ------------------------------------------------------------------ chamadas

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0, help="no máximo N chamadas nesta execução (0 = todas)")
    ap.add_argument("--resumo", action="store_true", help="só recalcula o resumo, sem chamada")
    a = ap.parse_args()

    sub = subamostra()
    assert len(sub) == 126, len(sub)
    assert all(s["nota_rodada"] is not None for s in sub)
    _gravar(SUBAMOSTRA, {"descricao": "Subamostra fixa do item 8 (script 144): amostra 1 da condição padrão da rodada "
                                      "final, 7 criadores × 6 temas × A1, A2, A3. Chave = arq|criador|tema_id, a mesma "
                                      "do arquivo do juiz da rodada.",
                         "itens": [{k: v for k, v in s.items() if not k.startswith("_")} for s in sub]})
    salvo = _ler(SAIDA, {})
    est = salvo.get("julgamentos", {})
    limpos = {}
    for s in sub:
        if s["rejulgar_limpo"]:
            t = limpar(s["_texto"])
            assert not TRAV.search(t) and not MD.search(t), s["id"]
            limpos[s["id"]] = t

    def gravar():
        _gravar(SAIDA, {"criterio": __doc__, "modelo": MODELO, "n_refs": N_REFS, "cego": True,
                        "textos_limpos": limpos, "julgamentos": est, "resumo": resumo(sub, est)})

    if a.resumo:
        gravar()
        print(json.dumps(resumo(sub, est), ensure_ascii=False, indent=1))
        return 0

    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m98.GASTO = GASTO  # o custo de tabela vai para um arquivo deste script, sem tocar no do 98
    m98.VAZIA.mkdir(exist_ok=True)
    sis = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    rf = m98.VAZIA / "sis_rf_12refs.txt"
    if rf.exists():
        assert rf.read_text(encoding="utf-8") == sis, "sistema diferente do da rodada final"
    arq_sis = m98.VAZIA / "sis_144_12refs.txt"
    arq_sis.write_text(sis, encoding="utf-8")
    refs = _refs()
    tarefas = []
    # o limpo vai primeiro, intercalado com o reteste do mesmo roteiro, para os dois saírem da mesma sessão
    for s in sorted(sub, key=lambda s: not s["rejulgar_limpo"]):
        r12 = refs[s["criador"]][:N_REFS]
        assert len(r12) == N_REFS
        if s["rejulgar_limpo"] and "limpo|" + s["id"] not in est:
            tarefas.append(("limpo|" + s["id"], m98._prompt("Criador X", r12, "sem", limpos[s["id"]])))
        if "reteste|" + s["id"] not in est:
            tarefas.append(("reteste|" + s["id"], m98._prompt("Criador X", r12, "sem", s["_texto"])))
    if a.max:
        tarefas = tarefas[:a.max]
    print(f"{len(sub)} roteiros | {len(limpos)} limpos | {len(tarefas)} chamadas nesta execução | {len(est)} já feitas",
          flush=True)
    limite = threading.Event()

    def um(t):
        k, usr = t
        if limite.is_set():
            return
        for _ in range(3):
            try:
                d = m98.sonnet(arq_sis, usr)
                with _trava:
                    est[k] = {**d, "cego": True, "quando": dt.datetime.now().isoformat(timespec="seconds")}
                    if len(est) % 20 == 0:
                        gravar()
                return
            except Exception as e:
                if "limit" in str(e).lower():
                    limite.set()
                    print(f"  LIMITE DE USO: {str(e)[:160]}", flush=True)
                    return
        print(f"  FALHOU {k}", flush=True)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(um, tarefas))
    with _trava:
        gravar()
    falta = sum(1 for s in sub if "reteste|" + s["id"] not in est) + sum(1 for i in limpos if "limpo|" + i not in est)
    print(f"fim: {len(est)} julgamentos gravados; faltam {falta}" + (" (parou no limite de uso)" if limite.is_set() else ""),
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
