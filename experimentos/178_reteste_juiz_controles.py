"""23/11 (C86): reteste do juiz nos dois controles da amostra 1 (roteiro genérico e A1 sem a lista), 42 + 42 = 84.

Mesmo desenho do 144 (b): juiz idêntico ao da rodada final (Sonnet via claude -p, ferramentas desligadas, pasta vazia,
SIS_SIM + nota_geral/justificativa, 12 referências reservadas, "Criador X"), roteiros sem mudança nenhuma, nova sessão
para cada chamada. Comparação: nota da rodada final x nota do reteste, por condição, e com o 144 (A1, A2, A3).
Uso: python experimentos/178_reteste_juiz_controles.py [--max N] [--resumo]
Saídas: dados/178_reteste_juiz_controles_pt.jsonl (bruto, retomável), dados/178_reteste_juiz_controles_pt.json
"""
from __future__ import annotations
import argparse, importlib.util, json, pathlib, statistics as st, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DADOS = EXP / "dados"
JSONL = DADOS / "178_reteste_juiz_controles_pt.jsonl"
SAIDA = DADOS / "178_reteste_juiz_controles_pt.json"
CONDS = {"generico": "roteiro genérico", "sem_lista": "A1 sem a lista"}
_trava = threading.Lock()


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _mod(nome, arq):
    sp = importlib.util.spec_from_file_location(nome, EXP / arq)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _refs():
    refs = {}
    for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            refs.setdefault(c, []).extend({"sem": v["transcription"].strip()} for v in vs if v["transcription"].strip())
    return refs


def _itens():
    its = []
    for cond in CONDS:
        rot = _ler(DADOS / f"rodada_final_roteiros_{cond}_a1_pt.json", {"roteiros": []})["roteiros"]
        jui = _ler(DADOS / f"rodada_final_juiz_{cond}_a1_pt.json", {})
        for r in rot:
            if r.get("stage") != "done" or not (r.get("roteiro") or "").strip():
                continue
            k = f"{r['arq']}|{r['criador']}|{r['tema_id']}"
            its.append({"k": f"{cond}|{k}", "cond": cond, "criador": r["criador"], "texto": r["roteiro"],
                        "nota_rodada": (jui.get(k) or {}).get("nota_geral")})
    return its


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--resumo", action="store_true")
    a = ap.parse_args()
    if a.resumo:
        resumir()
        return 0
    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m98.VAZIA.mkdir(exist_ok=True)
    sis = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    arq_sis = m98.VAZIA / "sis_rf_12refs.txt"
    if arq_sis.exists():
        assert arq_sis.read_text(encoding="utf-8") == sis, "sistema diferente do da rodada final"
    arq_sis.write_text(sis, encoding="utf-8")
    refs = _refs()
    its = _itens()
    assert len(its) == 84, len(its)
    feitos = {}
    if JSONL.exists():
        for l in JSONL.read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                if isinstance(r["resp"], dict) and isinstance(r["resp"].get("nota_geral"), (int, float)):
                    feitos[r["k"]] = r
    tarefas = [(i, m98._prompt("Criador X", refs[i["criador"]][:12], "sem", i["texto"])) for i in its if i["k"] not in feitos]
    if a.max:
        tarefas = tarefas[:a.max]
    print(f"{len(its)} roteiros | {len(tarefas)} chamadas agora | {len(feitos)} já feitas", flush=True)
    limite = threading.Event()

    def um(x):
        i, usr = x
        if limite.is_set():
            return
        for tent in range(3):
            try:
                d = m98.sonnet(arq_sis, usr)
                with _trava:
                    with JSONL.open("a", encoding="utf-8") as f:
                        f.write(json.dumps({"k": i["k"], "cond": i["cond"], "criador": i["criador"],
                                            "nota_rodada": i["nota_rodada"], "resp": d}, ensure_ascii=False) + "\n")
                return
            except Exception as e:
                if isinstance(e, RuntimeError) and ("limit" in str(e).lower() or "quota" in str(e).lower()):
                    limite.set()
                    print("LIMITE DE USO:", str(e)[:160], flush=True)
                    return
                time.sleep(5 * (tent + 1))
        print("FALHOU", i["k"], flush=True)

    t0 = time.time()
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(um, tarefas))
    print(f"tempo desta execução: {(time.time() - t0) / 60:.1f} min", flush=True)
    if not a.max:
        resumir()
    return 0


def _pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    return round(sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy), 3) if sx and sy else None


def _desc(pares):
    d = [b - a for a, b in pares]
    if not d:
        return {"n": 0}
    n = len(d)
    return {"n": n, "pct_identicas": round(100 * sum(x == 0 for x in d) / n, 1),
            "pct_ate_1": round(100 * sum(abs(x) <= 1 for x in d) / n, 1),
            "dif_abs_media": round(st.mean(abs(x) for x in d), 3), "dif_media_reteste_menos_rodada": round(st.mean(d), 3),
            "maior_abs": max(abs(x) for x in d),
            "correlacao_pearson": _pearson([a for a, _ in pares], [b for _, b in pares]) if n > 2 else None,
            "media_rodada": round(st.mean(a for a, _ in pares), 3), "media_reteste": round(st.mean(b for _, b in pares), 3)}


def resumir():
    reg = {}
    for l in JSONL.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            if isinstance(r["resp"], dict) and isinstance(r["resp"].get("nota_geral"), (int, float)) and r["nota_rodada"] is not None:
                reg[r["k"]] = r
    out = {"descricao": __doc__, "n_registros": len(reg), "controles": {}}
    todos = []
    for c in CONDS:
        p = [(float(r["nota_rodada"]), float(r["resp"]["nota_geral"])) for r in reg.values() if r["cond"] == c]
        out["controles"][c] = _desc(p)
        todos += p
    out["controles"]["os_dois"] = _desc(todos)
    d144 = _ler(DADOS / "144_juiz_normalizado_e_reteste_pt.json", {}).get("resumo", {}).get("b_reteste", {})
    out["comparacao_144_arquiteturas"] = {a: {k: v for k, v in d144[a].items() if k in
                                              ("n", "pct_identicas", "pct_ate_1", "media_abs", "media", "maior_abs")}
                                          for a in ("A1", "A2", "A3", "todas") if a in d144}
    out["comparacao_144_arquiteturas"]["correlacao_postos_todas"] = d144.get("correlacao_postos_rodada_reteste")
    SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "descricao"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
