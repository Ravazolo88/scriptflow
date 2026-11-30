"""10/11: análises depois da rodada final, só com os dados que já existem (sem API, sem gerar nada).
Passo 1 (--itens): avalia os 2.099 roteiros com o avaliar() do 101 e grava um item por roteiro, com a régua
(atribuído, distância aos 7, posição do criador pedido), a nota e a justificativa do juiz, a cópia e a forma.
Passo 2 (--analisar): as 7 análises.
  1. régua sem o Drauzio e o "ímã" do genérico;   2. régua × juiz roteiro a roteiro;
  3. justificativas do juiz por arquitetura;         4. resultado por tema;
  5. top-2 do ranking;                                6. curva de amostras (1, 3, 5, 10);
  7. sem os roteiros reprovados na cópia.
Faixas de 95% por reamostragem dos pares criador × tema (5.000 reamostras, semente 20261110).
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/134_analises_pos_rodada.py --itens
           python experimentos/134_analises_pos_rodada.py --analisar"""
import argparse
import collections
import contextlib
import importlib.util
import io
import json
import pathlib
import random
import re
import statistics as st
import sys

EXP = pathlib.Path(__file__).resolve().parent
DADOS = EXP / "dados"
ITENS = DADOS / "134_itens_rodada_final_pt.json"
SAIDA = DADOS / "134_analises_pos_rodada_pt.json"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
G = ["A1", "A2", "A3", "A1 sem lista", "Genérico"]


def itens():
    sys.path.insert(0, str(EXP.parent))
    sys.argv = [sys.argv[0]]
    sp = importlib.util.spec_from_file_location("m101", EXP / "101_rodada_final.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    out = []
    for cond in m.CONDICOES_RF:
        for n in m.AMOSTRAS_RF:
            m._arquivos_rf(cond, n)
            m.RESULTADO = DADOS / "_134_descartavel.json"
            with contextlib.redirect_stdout(io.StringIO()):
                its = m.avaliar(devolver_itens=True, com_nunca=False) or []
            juiz = json.loads(m.JUIZ.read_text(encoding="utf-8")) if m.JUIZ.exists() else {}
            for it in its:
                if cond != "padrao" and it["arq"] != "A1":
                    continue
                j = juiz.get(f"{it['arq']}|{it['criador']}|{it['tema_id']}") or {}
                out.append({"grupo": m.ROTULO_RF[cond] or it["arq"], "amostra": n, "criador": it["criador"],
                            "tema": it["tema_id"], "regua": bool(it["régua"]), "atribuido": it["régua_atribuido"],
                            "dist_7": it.get("dist_7"), "posicao": it.get("posicao_criador"),
                            "aderencia": it.get("aderencia"), "juiz": it.get("sonnet"),
                            "justificativa": j.get("justificativa"), "copia_ok": bool(it["copia_ok"]),
                            "palavras": len(it["roteiro"].split())})
            print(cond, n, len(its), flush=True)
    (DADOS / "_134_descartavel.json").unlink(missing_ok=True)
    ITENS.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print("itens:", len(out))


def analisar():
    I = json.loads(ITENS.read_text(encoding="utf-8"))
    rng = random.Random(20261110)
    R = {}
    by = {g: [i for i in I if i["grupo"] == g] for g in G}

    def pct(i):
        return 100.0 * i["regua"]

    def nota(i):
        return i["juiz"]

    def por_par(L, f):
        d = collections.defaultdict(list)
        for i in L:
            v = f(i)
            if v is not None:
                d[(i["criador"], i["tema"])].append(float(v))
        return {k: st.mean(v) for k, v in d.items()}

    def faixa(L, f, B=5000):
        p = por_par(L, f)
        ks = sorted(p)
        vals = sorted(st.mean(p[rng.choice(ks)] for _ in ks) for _ in range(B))
        return [round(st.mean(p.values()), 2), round(vals[int(.025 * B)], 2), round(vals[int(.975 * B)], 2)]

    def pareada(La, Lb, f, B=5000):
        a, b = por_par(La, f), por_par(Lb, f)
        ks = sorted(set(a) & set(b))
        d = {k: a[k] - b[k] for k in ks}
        vals = sorted(st.mean(d[rng.choice(ks)] for _ in ks) for _ in range(B))
        return [round(st.mean(d.values()), 2), round(vals[int(.025 * B)], 2), round(vals[int(.975 * B)], 2)]

    # 1. sem o Drauzio
    sem_d = {g: [i for i in by[g] if i["criador"] != "DrauzioVarella"] for g in G}
    R["1_sem_drauzio"] = {
        "atribuidos_ao_drauzio_pct": {g: round(100 * sum(i["atribuido"] == "DrauzioVarella" for i in by[g]) / len(by[g]), 1) for g in G},
        "destino_do_generico_pct": {c: round(100 * sum(i["atribuido"] == c for i in by["Genérico"]) / len(by["Genérico"]), 1) for c in SETE},
        "regua_sem_drauzio": {g: faixa(sem_d[g], pct) for g in G},
        "pareadas_sem_drauzio": {"A3 − A1": pareada(sem_d["A3"], sem_d["A1"], pct),
                                 "A3 − A2": pareada(sem_d["A3"], sem_d["A2"], pct),
                                 "A2 − A1": pareada(sem_d["A2"], sem_d["A1"], pct),
                                 "A1 − genérico": pareada(sem_d["A1"], sem_d["Genérico"], pct)}}

    # 2. régua × juiz
    def rk(v):
        s = sorted(range(len(v)), key=lambda k: v[k])
        r = [0.0] * len(v)
        k = 0
        while k < len(s):
            j = k
            while j + 1 < len(s) and v[s[j + 1]] == v[s[k]]:
                j += 1
            for t in range(k, j + 1):
                r[s[t]] = (k + j) / 2
            k = j + 1
        return r

    def spearman(x, y):
        rx, ry = rk(x), rk(y)
        mx, my = st.mean(rx), st.mean(ry)
        num = sum((p - mx) * (q - my) for p, q in zip(rx, ry))
        return round(num / (sum((p - mx) ** 2 for p in rx) * sum((q - my) ** 2 for q in ry)) ** .5, 3)

    def pontos(L):
        a = [i["juiz"] for i in L if i["regua"] and i["juiz"] is not None]
        e = [i["juiz"] for i in L if not i["regua"] and i["juiz"] is not None]
        return {"juiz_quando_regua_acerta": round(st.mean(a), 2) if a else None, "n_acerta": len(a),
                "juiz_quando_regua_erra": round(st.mean(e), 2) if e else None, "n_erra": len(e)}

    T = [i for i in I if i["juiz"] is not None and i["aderencia"] is not None]
    Tg = [i for i in T if i["grupo"] != "Genérico"]
    R["2_regua_x_juiz"] = {
        "por_grupo": {g: pontos(by[g]) for g in G},
        "tres_arquiteturas": pontos([i for i in I if i["grupo"] in ("A1", "A2", "A3")]),
        "spearman_aderencia_juiz_todos": spearman([i["aderencia"] for i in T], [i["juiz"] for i in T]),
        "spearman_aderencia_juiz_sem_generico": spearman([i["aderencia"] for i in Tg], [i["juiz"] for i in Tg]),
        "spearman_por_grupo": {g: spearman([i["aderencia"] for i in T if i["grupo"] == g], [i["juiz"] for i in T if i["grupo"] == g]) for g in G}}

    # 3. justificativas
    TERMOS = {
        "soa escrito / texto": r"\bescrit|\btexto (escrito|lido|corrido|de blog|de revista)|\bredação|\bredigid|\bliterári",
        "formal / aula / expositivo": r"\bformal|\bacadêmic|\baula\b|\bdidátic|\bexpositiv|\bpalestra|\benciclop",
        "genérico / impessoal": r"\bgenéric|\bimpessoal|\bsem personalidade|\bneutr|\bpadrão de",
        "lista / tópicos": r"\blista\b|\blistas\b|\btópicos|\benumera|\bprimeiro,|\bitem a item",
        "acerta marcas do criador": r"\bbordão|\bbordões|\bmarcas\b|\bexpressões\b|\btiques|\bmuletas",
        "abertura / gancho": r"\babertura|\bgancho|\babre com|\bcomeça com",
        "longo / denso": r"\blongo\b|\bdenso|\bextens|\bexcesso|\bmuita informação|\bsobrecarreg",
        "artificial / forçado": r"\bartificia|\bforçad|\bcaricat|\bexagerad|\bimitação|\bimita\b"}
    jt = {}
    for g in G:
        js = [(i["justificativa"] or "").lower() for i in by[g] if i["justificativa"]]
        jt[g] = {"n": len(js), **{t: round(100 * sum(bool(re.search(p, x)) for x in js) / len(js), 1) for t, p in TERMOS.items()},
                 "palavras_medias_roteiro": round(st.mean(i["palavras"] for i in by[g]), 1)}
    ex = {}
    for g in ("A1", "A2", "A3"):
        L = [i for i in by[g] if i["amostra"] == 1 and i["tema"] == "frango" and i["justificativa"]]
        ex[g] = {i["criador"]: [i["juiz"], i["justificativa"]] for i in L}
    R["3_justificativas"] = {"termos_pct": jt, "exemplos_frango_amostra1": ex}

    # 4. por tema
    temas = sorted({i["tema"] for i in I})
    R["4_por_tema"] = {t: {**{g: round(100 * st.mean(i["regua"] for i in by[g] if i["tema"] == t), 1) for g in G},
                           **{"juiz " + g: round(st.mean(i["juiz"] for i in by[g] if i["tema"] == t and i["juiz"] is not None), 2)
                              for g in ("A1", "A2", "A3")}} for t in temas}
    R["4_tirando_cada_tema"] = {t: {"A3 − A1 régua": pareada([i for i in by["A3"] if i["tema"] != t], [i for i in by["A1"] if i["tema"] != t], pct, 2000),
                                    "A3 − A2 régua": pareada([i for i in by["A3"] if i["tema"] != t], [i for i in by["A2"] if i["tema"] != t], pct, 2000),
                                    "A3 − A1 juiz": pareada([i for i in by["A3"] if i["tema"] != t], [i for i in by["A1"] if i["tema"] != t], nota, 2000)}
                                for t in temas}

    # 5. top-2
    R["5_top2"] = {g: {"top1": faixa(by[g], pct), "top2": faixa(by[g], lambda i: 100.0 * (i["posicao"] <= 2)),
                       "posicao_media": round(st.mean(i["posicao"] for i in by[g]), 2)} for g in G}
    R["5_top2_pareadas"] = {"A3 − A1": pareada(by["A3"], by["A1"], lambda i: 100.0 * (i["posicao"] <= 2)),
                            "A3 − A2": pareada(by["A3"], by["A2"], lambda i: 100.0 * (i["posicao"] <= 2))}

    # 6. curva de amostras
    R["6_curva"] = {}
    for k in (1, 3, 5, 10):
        sub = {g: [i for i in by[g] if i["amostra"] <= k] for g in G}
        R["6_curva"][str(k)] = {"A3 − A1 régua": pareada(sub["A3"], sub["A1"], pct, 2000),
                                "A3 − A2 régua": pareada(sub["A3"], sub["A2"], pct, 2000),
                                "A3 − A1 juiz": pareada(sub["A3"], sub["A1"], nota, 2000),
                                "A3 − A2 juiz": pareada(sub["A3"], sub["A2"], nota, 2000),
                                "A1 − genérico régua": pareada(sub["A1"], sub["Genérico"], pct, 2000)}

    # 7. sem reprovados na cópia
    ok = {g: [i for i in by[g] if i["copia_ok"]] for g in G}
    R["7_sem_reprovados_copia"] = {
        "reprovados": {g: sum(not i["copia_ok"] for i in by[g]) for g in G},
        "regua": {g: faixa(ok[g], pct) for g in G}, "juiz": {g: faixa(ok[g], nota) for g in G},
        "pareadas": {"A3 − A1 régua": pareada(ok["A3"], ok["A1"], pct), "A3 − A2 régua": pareada(ok["A3"], ok["A2"], pct),
                     "A3 − A1 juiz": pareada(ok["A3"], ok["A1"], nota), "A1 − genérico régua": pareada(ok["A1"], ok["Genérico"], pct)}}
    SAIDA.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in R.items() if k != "3_justificativas"}, ensure_ascii=False, indent=1))
    print(json.dumps(R["3_justificativas"]["termos_pct"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--itens", action="store_true")
    ap.add_argument("--analisar", action="store_true")
    a = ap.parse_args()
    if a.itens:
        itens()
    if a.analisar:
        analisar()
