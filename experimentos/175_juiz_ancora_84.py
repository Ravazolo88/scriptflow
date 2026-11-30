"""23/11 (D6, opção c): âncora do juiz com os 84 vídeos lidos pelo gerador (transcrições reais).

Cada vídeo lido é julgado duas vezes pelo Sonnet (claude -p, ferramentas desligadas, sem configurações, pasta vazia),
com o pedido da rodada final (script 101): "Criador X", 12 vídeos reservados como referência, resposta JSON com
nota_geral e justificativa.
  certo:  referência = os 12 reservados do próprio criador;
  errado: referência = os 12 reservados de um criador sorteado entre os outros 6 (semente 175, registrado).
Total 168 chamadas; cada resultado vai para dados/175_juiz_ancora_84_pt.jsonl à medida que sai (retomada automática).
Uso: python experimentos/175_juiz_ancora_84.py [--max N]
Saídas: dados/175_juiz_ancora_84_pt.jsonl (bruto), dados/175_juiz_ancora_84_pt.json (julgamentos + resumo)
"""
from __future__ import annotations
import argparse, importlib.util, json, pathlib, random, statistics as st, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DADOS = EXP / "dados"
JSONL = DADOS / "175_juiz_ancora_84_pt.jsonl"
SAIDA = DADOS / "175_juiz_ancora_84_pt.json"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
_trava = threading.Lock()


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _mod(nome, arq):
    sp = importlib.util.spec_from_file_location(nome, EXP / arq)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _tarefas():
    refs = {}
    for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            refs.setdefault(c, []).extend({"sem": v["transcription"].strip()} for v in vs if v["transcription"].strip())
    lidos = _ler(RAIZ / "corpus" / "pt" / "transcriptions.json", {})
    rnd = random.Random(175)
    ts = []
    for c in SETE:
        outros = [x for x in SETE if x != c]
        for j, v in enumerate(lidos[c]):
            t = v["transcription"].strip()
            if not t:
                continue
            errado = rnd.choice(outros)
            ts.append({"id": f"{c}|{j}", "criador": c, "errado": errado, "texto": t,
                       "refs_certo": c, "refs_errado": errado})
    return refs, ts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m98.VAZIA.mkdir(exist_ok=True)
    sis = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    arq_sis = m98.VAZIA / "sis_rf_12refs.txt"
    arq_sis.write_text(sis, encoding="utf-8")
    refs, ts = _tarefas()
    feitos = {}
    if JSONL.exists():
        for l in JSONL.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                feitos[r["k"]] = r
    tarefas = []
    for t in ts:
        for cond, rc in (("certo", t["refs_certo"]), ("errado", t["refs_errado"])):
            k = f"{cond}|{t['id']}"
            if k not in feitos:
                tarefas.append((k, t, cond, m98._prompt("Criador X", refs[rc][:12], "sem", t["texto"])))
    if a.max:
        tarefas = tarefas[:a.max]
    print(f"{len(ts)} vídeos | {len(tarefas)} chamadas agora | {len(feitos)} já feitas", flush=True)
    limite = threading.Event()

    def um(x):
        k, t, cond, usr = x
        if limite.is_set():
            return
        for tent in range(3):
            try:
                d = m98.sonnet(arq_sis, usr)
                reg = {"k": k, "video": t["id"], "criador": t["criador"], "condicao": cond,
                       "criador_referencia": t["criador"] if cond == "certo" else t["errado"], "resp": d}
                with _trava:
                    with JSONL.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
                return
            except Exception as e:
                if "limit" in str(e).lower():
                    limite.set()
                    print("LIMITE DE USO:", str(e)[:160], flush=True)
                    return
                time.sleep(5 * (tent + 1))
        print("FALHOU", k, flush=True)

    t0 = time.time()
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(um, tarefas))
    print(f"tempo desta execução: {(time.time() - t0) / 60:.1f} min", flush=True)
    resumir(limite.is_set())
    return 0


def resumir(parou=False):
    reg = [json.loads(l) for l in JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]
    por = {}
    for r in reg:
        n = r["resp"].get("nota_geral") if isinstance(r["resp"], dict) else None
        if isinstance(n, (int, float)):
            por.setdefault(r["video"], {})[r["condicao"]] = (float(n), r["criador"])
    pares = {v: d for v, d in por.items() if "certo" in d and "errado" in d}
    def est(xs):
        return {"media": round(st.mean(xs), 3), "mediana": st.median(xs)} if xs else None
    cs = [d["certo"][0] for d in pares.values()]
    es = [d["errado"][0] for d in pares.values()]
    mai = sum(c > e for c, e in zip(cs, es)); ig = sum(c == e for c, e in zip(cs, es)); me = sum(c < e for c, e in zip(cs, es))
    n = len(cs)
    resumo = {"pares": n, "certo": est(cs), "errado": est(es), "auc": round((mai + 0.5 * ig) / n, 4) if n else None,
              "certo_maior": mai, "empate": ig, "certo_menor": me, "parou_no_limite": parou,
              "distribuicao_certo": {k: cs.count(k) for k in sorted(set(cs))},
              "distribuicao_errado": {k: es.count(k) for k in sorted(set(es))}, "por_criador": {}}
    for c in SETE:
        pc = [d for v, d in pares.items() if d["certo"][1] == c]
        if pc:
            a_, b_ = [d["certo"][0] for d in pc], [d["errado"][0] for d in pc]
            resumo["por_criador"][c] = {"n": len(pc), "certo": est(a_), "errado": est(b_),
                                        "auc": round((sum(x > y for x, y in zip(a_, b_)) + .5 * sum(x == y for x, y in zip(a_, b_))) / len(pc), 4)}
    SAIDA.write_text(json.dumps({"resumo": resumo, "julgamentos": reg}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
