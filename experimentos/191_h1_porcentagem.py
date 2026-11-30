"""191 — A6/H1: o juiz muda a nota quando as porcentagens saem do roteiro? Pareado: original x versão sem porcentagem (regex, sem LLM).

Juiz idêntico ao da rodada final (função/pedido do 178: Sonnet via claude -p, 12 referências reservadas, "Criador X").
Até 42 roteiros por condição (A1, A2, A3) com porcentagem, ~6 por criador. Original e trocado intercalados na mesma execução.
Uso: python experimentos/191_h1_porcentagem.py [--max N] [--resumo]
Saídas: dados/191_h1_porcentagem_pt.jsonl (bruto, retomável), dados/191_h1_trocas_pt.json, dados/191_h1_porcentagem_pt.json
"""
from __future__ import annotations
import argparse, importlib.util, json, pathlib, random, re, statistics as st, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
DADOS = EXP / "dados"
JSONL = DADOS / "191_h1_porcentagem_pt.jsonl"
TROCAS = DADOS / "191_h1_trocas_pt.json"
SAIDA = DADOS / "191_h1_porcentagem_pt.json"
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


NUM = r"\d+(?:[.,]\d+)?"
PCT = NUM + r"\s*(?:%|por cento)"
SEP2 = r"(?:\s*(?:-|–)\s*|\s+(?:e|a|ou|até)\s+)"
SEP = r"\s*(?:,|e|a|ou|até|-|–)\s*"
# cadeia "X% e Y%" / "entre X% e Y%" / "X%, Y% e Z%" (cada item com %), ou "X a Y%" (só o último com %), ou N% isolado.
# Cadeia ou intervalo viram UMA expressão (pela média dos valores); "entre" e os hedges iniciais saem.
RX = re.compile(r"(?P<pre>\b(?:entre|cerca de|em torno de|aproximadamente|pouco mais de|pouco menos de|mais de|menos de|quase|uns)\s+)?"
                r"(?P<corpo>" + PCT + r"(?:" + SEP + PCT + r")+|" + NUM + SEP2 + NUM + r"\s*(?:%|por cento)|" + PCT + r")", re.I)


def faixa(v):
    if v > 100:
        return "várias vezes"
    if v >= 99.5:
        return "todos"
    if v > 95:
        return "quase todos"
    if v >= 80:
        return "a grande maioria"
    if v >= 55:
        return "a maioria"
    if v >= 45:
        return "cerca de metade"
    if v >= 30:
        return "quase metade"
    if v >= 10:
        return "uma parte"
    return "uma parcela pequena"


def num(s):
    return float(s.replace(",", "."))


def trocar(t):
    log = []

    def f(m):
        nums = [num(x) for x in re.findall(NUM, m["corpo"])]
        v = sum(nums) / len(nums)
        e = faixa(v)
        antes = t[:m.start()].rstrip(" \t")
        ini = antes == "" or antes[-1] in ".!?…\n"
        out = e[0].upper() + e[1:] if ini else e
        log.append({"original": m.group(0), "valor": v, "n_valores": len(nums), "troca": out})
        return out
    return RX.sub(f, t), log


def temp(t):
    return bool(RX.search(t))


def carregar():
    rot = []
    for a in range(1, 11):
        f = DADOS / f"rodada_final_roteiros_padrao_a{a}_pt.json"
        for r in json.loads(f.read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                rot.append({"cond": r["arq"], "criador": r["criador"], "tema": r["tema_id"], "amostra": a, "texto": r["roteiro"]})
    return rot


def escolher(rot, verbose=True):
    rng = random.Random(191)
    sel = []
    for cond in ("A1", "A2", "A3"):
        com = [r for r in rot if r["cond"] == cond and temp(r["texto"])]
        por = {}
        for r in com:
            por.setdefault(r["criador"], []).append(r)
        for v in por.values():
            rng.shuffle(v)
        esc = []
        for c in sorted(por):
            esc += por[c][:6]
        resto = [r for c in sorted(por) for r in por[c][6:]]
        rng.shuffle(resto)
        esc += resto[:max(0, 42 - len(esc))]
        sel += esc[:42]
        if verbose:
            print(cond, "com %:", len(com), "de", sum(r["cond"] == cond for r in rot), "| escolhidos:", len(esc[:42]),
                  {c: len(v) for c, v in por.items()})
    return sel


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
    sel = escolher(carregar())
    itens, trocas = [], []
    for r in sel:
        novo, log = trocar(r["texto"])
        k = f"{r['cond']}|{r['criador']}|{r['tema']}|{r['amostra']}"
        trocas.append({"k": k, "trocas": log, "texto_trocado": novo})
        itens.append({"k": k + "|orig", "par": k, "v": "orig", "cond": r["cond"], "criador": r["criador"], "texto": r["texto"]})
        itens.append({"k": k + "|troc", "par": k, "v": "troc", "cond": r["cond"], "criador": r["criador"], "texto": novo})
    TROCAS.write_text(json.dumps(trocas, ensure_ascii=False, indent=1), encoding="utf-8")
    pares = [itens[i:i + 2] for i in range(0, len(itens), 2)]
    random.Random(7).shuffle(pares)
    itens = [x for p in pares for x in p]
    feitos = set()
    if JSONL.exists():
        for l in JSONL.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                if isinstance(r["resp"], dict) and isinstance(r["resp"].get("nota_geral"), (int, float)):
                    feitos.add(r["k"])
    tarefas = [(i, m98._prompt("Criador X", refs[i["criador"]][:12], "sem", i["texto"])) for i in itens if i["k"] not in feitos]
    if a.max:
        tarefas = tarefas[:a.max]
    print(f"{len(itens)} itens | {len(tarefas)} chamadas agora | {len(feitos)} feitas", flush=True)
    limite = threading.Event()

    def um(x):
        i, usr = x
        if limite.is_set():
            return
        for tent in range(3):
            try:
                d = chamar(m98, arq_sis, usr)
                with _trava, JSONL.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"k": i["k"], "par": i["par"], "v": i["v"], "cond": i["cond"], "criador": i["criador"],
                                        "resp": d}, ensure_ascii=False) + "\n")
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


def resumir():
    reg = {}
    for l in JSONL.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            if isinstance(r["resp"], dict) and isinstance(r["resp"].get("nota_geral"), (int, float)):
                reg[r["k"]] = r
    pr = {}
    for r in reg.values():
        pr.setdefault(r["par"], {})[r["v"]] = (float(r["resp"]["nota_geral"]), r["cond"], r["criador"])
    pr = {k: v for k, v in pr.items() if "orig" in v and "troc" in v}
    try:
        from scipy.stats import wilcoxon
    except Exception:
        wilcoxon = None
    out = {"n_registros": len(reg), "n_pares": len(pr), "por_condicao": {}}
    for c in ("A1", "A2", "A3"):
        P = [(v["orig"][0], v["troc"][0]) for v in pr.values() if v["orig"][1] == c]
        d = [t - o for o, t in P]
        if not d:
            continue
        o = {"n": len(d), "media_original": round(st.mean(x[0] for x in P), 3), "media_trocada": round(st.mean(x[1] for x in P), 3),
             "dif_media_troc_menos_orig": round(st.mean(d), 3), "dp_dif": round(st.stdev(d), 3) if len(d) > 1 else None,
             "n_sobe": sum(x > 0 for x in d), "n_desce": sum(x < 0 for x in d), "n_igual": sum(x == 0 for x in d), "p_sinal": sinal_p(d)}
        if wilcoxon and any(x != 0 for x in d):
            try:
                o["p_wilcoxon"] = float(wilcoxon(d).pvalue)
            except Exception:
                pass
        out["por_condicao"][c] = o
    m = out["por_condicao"]
    for a_, b_ in (("A1", "A3"), ("A2", "A3")):
        if a_ in m and b_ in m:
            out[f"{b_}_menos_{a_}"] = {"original": round(m[b_]["media_original"] - m[a_]["media_original"], 3),
                                       "trocada": round(m[b_]["media_trocada"] - m[a_]["media_trocada"], 3)}
    SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
