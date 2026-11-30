"""192 — A6/H2b: nota do juiz para A3+T (A3 com transcrições no redator) x A3-D (A3 DeepInfra, mesmos criadores e temas), amostra 1.

Juiz idêntico ao da rodada final (pedido/função do 178). 42 + 42 = 84 chamadas. Também: sobreposição de bigramas (e 4-gramas)
com os 12 reservados do juiz, por condição (amostra 1 e todas as amostras disponíveis).
Uso: python experimentos/192_h2b_a3t.py [--max N] [--resumo]
Saídas: dados/192_h2b_a3t_pt.jsonl (bruto, retomável), dados/192_h2b_a3t_pt.json
"""
from __future__ import annotations
import argparse, importlib.util, json, pathlib, random, statistics as st, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
DADOS = EXP / "dados"
JSONL = DADOS / "192_h2b_a3t_pt.jsonl"
SAIDA = DADOS / "192_h2b_a3t_pt.json"
_trava = threading.Lock()


def chamar(m98, arq_sis, usr):
    """Cópia da chamada do 98 (mesmos flags); guarda a saída bruta quando falha."""
    import shutil, subprocess
    cmd = [shutil.which("claude"), "-p", "--model", "claude-sonnet-5-5", "--tools", "", "--setting-sources", "",
           "--strict-mcp-config", "--no-session-persistence", "--output-format", "json", "--system-prompt-file", str(arq_sis)]
    p = subprocess.run(cmd, input=usr, capture_output=True, text=True, encoding="utf-8", cwd=m98.VAZIA, timeout=300)
    try:
        out = json.loads(p.stdout)
        if out.get("is_error"):
            raise RuntimeError(str(out.get("result"))[:200])
        try:
            m98._somar_gasto("sonnet_preco_tabela_usd", float(out.get("total_cost_usd") or 0))
        except Exception:
            pass  # contador de gasto do 98 corrompido/concorrente; não afeta a nota
        return m98._json(out["result"])
    except Exception:
        with _trava, (DADOS / "191_192_falhas_brutas.txt").open("a", encoding="utf-8") as f:
            f.write("=== rc=%s\nSTDOUT:%s\nSTDERR:%s\n" % (p.returncode, (json.loads(p.stdout).get('result') if p.stdout.startswith('{') else p.stdout[:1500]), p.stderr[:500]))
        raise


def _mod(nome, arq):
    sp = importlib.util.spec_from_file_location(nome, EXP / arq)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _rots(prefixo, so_a3, amostras):
    out = []
    for a in amostras:
        f = DADOS / f"rodada_final_roteiros_{prefixo}_a{a}_pt.json"
        if not f.exists():
            continue
        for r in json.loads(f.read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip() and (not so_a3 or r["arq"] == "A3"):
                out.append({"criador": r["criador"], "tema": r["tema_id"], "amostra": a, "texto": r["roteiro"]})
    return out


def itens():
    T = {(r["criador"], r["tema"]): r for r in _rots("a3_transcricoes", True, [1])}
    D = {(r["criador"], r["tema"]): r for r in _rots("padrao_deepinfra", True, [1])}
    its = []
    for k in sorted(set(T) & set(D)):
        for cond, r in (("A3+T", T[k]), ("A3-D", D[k])):
            its.append({"k": f"{cond}|{k[0]}|{k[1]}|1", "cond": cond, "criador": k[0], "tema": k[1], "texto": r["texto"]})
    return its


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--resumo", action="store_true")
    a = ap.parse_args()
    if a.resumo:
        resumir()
        return 0
    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m178 = _mod("m178", "178_reteste_juiz_controles.py")
    m98.VAZIA.mkdir(exist_ok=True)
    sis = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    arq_sis = m98.VAZIA / "sis_rf_12refs.txt"
    if arq_sis.exists():
        assert arq_sis.read_text(encoding="utf-8") == sis
    arq_sis.write_text(sis, encoding="utf-8")
    refs = m178._refs()
    its = itens()
    print("itens:", len(its))
    random.Random(192).shuffle(its)
    feitos = set()
    if JSONL.exists():
        for l in JSONL.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                if isinstance(r["resp"], dict) and isinstance(r["resp"].get("nota_geral"), (int, float)):
                    feitos.add(r["k"])
    tarefas = [(i, m98._prompt("Criador X", refs[i["criador"]][:12], "sem", i["texto"])) for i in its if i["k"] not in feitos]
    if a.max:
        tarefas = tarefas[:a.max]
    print(f"{len(tarefas)} chamadas agora | {len(feitos)} feitas", flush=True)
    limite = threading.Event()

    def um(x):
        i, usr = x
        if limite.is_set():
            return
        for tent in range(3):
            try:
                d = chamar(m98, arq_sis, usr)
                with _trava, JSONL.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"k": i["k"], "cond": i["cond"], "criador": i["criador"], "tema": i["tema"], "resp": d},
                                       ensure_ascii=False) + "\n")
                return
            except Exception as e:
                ult = repr(e)[:200]
                if isinstance(e, RuntimeError) and ("limit" in str(e).lower() or "quota" in str(e).lower()):
                    limite.set()
                    print("LIMITE:", str(e)[:160], flush=True)
                    return
                time.sleep(5 * (tent + 1))
        print("FALHOU", i["k"], ult, flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(um, tarefas))
    print(f"tempo: {(time.time() - t0) / 60:.1f} min", flush=True)
    if not a.max:
        resumir()
    return 0


def sinal_p(d):
    from math import comb
    d = [x for x in d if x != 0]
    n = len(d)
    if not n:
        return None
    k = min(sum(x > 0 for x in d), sum(x < 0 for x in d))
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def sobreposicao():
    b = _mod("b182", "182_base_anomalias.py")
    SETE = b.SETE
    res = {c: [d for d in b.NV if d["criador"] == c][:12] for c in SETE}

    def ng(ws, n):
        return {" ".join(ws[i:i + n]) for i in range(len(ws) - n + 1)}
    U = {c: {n: set().union(*[ng(d["ws"], n) for d in res[c]]) for n in (2, 4)} for c in SETE}
    out = {}
    for nome, pref, amostras in (("A3+T", "a3_transcricoes", range(1, 11)), ("A3-D", "padrao_deepinfra", range(1, 11))):
        for rotulo, am in (("amostra1", [1]), ("todas", list(amostras))):
            rs = _rots(pref, True, am)
            vals = {2: [], 4: []}
            for r in rs:
                d = b.prep({"criador": r["criador"], "texto": r["texto"], "tema": r["tema"], "amostra": r["amostra"]})
                for n in (2, 4):
                    g = ng(d["ws"], n)
                    vals[n].append(len(g & U[r["criador"]][n]) / len(g) if g else 0.0)
            out[f"{nome}|{rotulo}"] = {"n": len(rs), "bigramas_pct": round(100 * st.mean(vals[2]), 2), "4gramas_pct": round(100 * st.mean(vals[4]), 2)}
    return out


def resumir():
    reg = {}
    for l in JSONL.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            if isinstance(r["resp"], dict) and isinstance(r["resp"].get("nota_geral"), (int, float)):
                reg[r["k"]] = r
    out = {"n_registros": len(reg), "por_condicao": {}, "por_criador": {}}
    for c in ("A3+T", "A3-D"):
        v = [float(r["resp"]["nota_geral"]) for r in reg.values() if r["cond"] == c]
        if v:
            out["por_condicao"][c] = {"n": len(v), "media": round(st.mean(v), 3), "dp": round(st.stdev(v), 3) if len(v) > 1 else None}
    for cr in sorted({r["criador"] for r in reg.values()}):
        out["por_criador"][cr] = {c: round(st.mean(float(r["resp"]["nota_geral"]) for r in reg.values() if r["cond"] == c and r["criador"] == cr), 2)
                                  for c in ("A3+T", "A3-D") if any(r["cond"] == c and r["criador"] == cr for r in reg.values())}
    pr = {}
    for r in reg.values():
        pr.setdefault((r["criador"], r["tema"]), {})[r["cond"]] = float(r["resp"]["nota_geral"])
    d = [v["A3+T"] - v["A3-D"] for v in pr.values() if "A3+T" in v and "A3-D" in v]
    if d:
        o = {"n_pares": len(d), "dif_media_T_menos_D": round(st.mean(d), 3), "dp_dif": round(st.stdev(d), 3) if len(d) > 1 else None,
             "n_T_maior": sum(x > 0 for x in d), "n_T_menor": sum(x < 0 for x in d), "n_igual": sum(x == 0 for x in d), "p_sinal": sinal_p(d)}
        try:
            from scipy.stats import wilcoxon
            if any(x != 0 for x in d):
                o["p_wilcoxon"] = float(wilcoxon(d).pvalue)
        except Exception:
            pass
        out["pareado"] = o
    out["sobreposicao_reservados"] = sobreposicao()
    SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
