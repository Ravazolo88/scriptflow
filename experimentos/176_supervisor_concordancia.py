"""176 — Concordância entre a proposta do supervisor da A3 e a rota admissível do código (C14, 23/11).

Na rodada final o registro (`rastro.resumo`) descartou as decisões do supervisor. Aqui se refaz 1 amostra da A3
(6 temas x 7 criadores = 42 roteiros) nas MESMAS condições da rodada (gerador DeepSeek V4.1 Flash, checkpoint
fixado, temperatura 0,7, provedor Morph, prompt p12, pesquisa congelada, criador e gancho confirmados por código)
e grava cada decisão de `session.supervisor_log` (proposto, aceito = rota do código, motivo). Não altera a A3.

Não escreve nos arquivos da rodada (roteiros, gasto): saídas próprias, `dados/176_*`.

Uso (WSL, .venv do projeto):
  GERADOR=deepseek/deepseek-v4.1-flash GEN_TEMPERATURE=0.7 .venv/bin/python experimentos/176_supervisor_concordancia.py --teste
  ... --rodar [--teto 0.5]
  ... --resumir        (sem API: refaz o JSON final a partir do .jsonl)
Decisão com legal == "fim" ("nada pendente") é do código, sem chamada ao modelo: fica fora da taxa.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import os
import pathlib
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("OUTPUT_LANGUAGE", "pt")
AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
DADOS = AQUI / "dados"
BRUTO = DADOS / "176_supervisor_concordancia_pt.jsonl"
FINAL = DADOS / "176_supervisor_concordancia_pt.json"
ORDEM = ["pesquisador", "curador", "estilista", "estrategista", "redator", "revisor", "fim"]
_trava = threading.Lock()


def _mod():
    s = importlib.util.spec_from_file_location("m101", AQUI / "101_rodada_final.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def classificar(proposto: str, legal: str) -> str:
    if proposto == legal:
        return "concorda"
    if proposto == "(ilegível)":
        return "ilegível"
    if proposto == "fim":
        return "encerra cedo"
    if proposto in ORDEM and legal in ORDEM:
        return "pula etapa" if ORDEM.index(proposto) > ORDEM.index(legal) else "repete"
    return "outro"


def gerar_um(m, criador, k, pesq):
    from agents import a3_supervisor as a3
    from core.session import Session
    from langgraph.types import Command
    tema = m.TEMAS[k][0]
    t0 = time.time()
    s = Session(architecture="A3", language="pt", topic=tema)
    s.research_report, s.stage, s.style_extra = pesq[k]["pesquisa"], "research_confirmed", ""
    grafo = a3.construir(s, com_estilo=True)
    cfg = {"configurable": {"thread_id": s.session_id}, "recursion_limit": 60}
    e = grafo.invoke({"proximo": ""}, config=cfg)
    while "__interrupt__" in e:
        p = e["__interrupt__"][0].value
        e = grafo.invoke(Command(resume=criador if p.get("checkpoint") == "criador" else ("1" if p.get("checkpoint") == "gancho" else "")), config=cfg)
    mt = s.metrics
    decisoes, anteriores = [], []
    for i, d in enumerate(s.supervisor_log, 1):
        decisoes.append({"posicao": i, "estado_anterior": list(anteriores), "proposto": d.get("proposto"),
                         "rota_codigo": d.get("aceito"), "porque": d.get("porque", ""),
                         "consultou_modelo": d.get("porque") != "nada pendente"})
        anteriores.append(d.get("aceito"))
    return {"criador": criador, "tema_id": k, "stage": s.stage, "chamadas": mt.n_llm_calls, "custo_usd": mt.cost_usd,
            "segundos": round(time.time() - t0, 1), "provedores": mt.provedores, "modelos_servidos": mt.modelos_servidos,
            "decisoes": decisoes}


def resumir(extra=None):
    regs = [json.loads(l) for l in BRUTO.read_text(encoding="utf8").splitlines() if l.strip()]
    todas = [dict(d, criador=r["criador"], tema_id=r["tema_id"]) for r in regs for d in r["decisoes"]]
    modelo = [d for d in todas if d["consultou_modelo"]]
    tipos = collections.Counter(classificar(d["proposto"], d["rota_codigo"]) for d in modelo)
    n, ok = len(modelo), tipos.get("concorda", 0)
    por_pos = {}
    for d in modelo:
        p = por_pos.setdefault(d["posicao"], {"decisoes": 0, "concorda": 0, "rota_codigo": collections.Counter(), "divergencias": collections.Counter()})
        c = classificar(d["proposto"], d["rota_codigo"])
        p["decisoes"] += 1
        p["rota_codigo"][d["rota_codigo"]] += 1
        if c == "concorda":
            p["concorda"] += 1
        else:
            p["divergencias"][f"{c}: propôs {d['proposto']} (código {d['rota_codigo']})"] += 1
    for p in por_pos.values():
        p["pct_concordancia"] = round(100 * p["concorda"] / p["decisoes"], 1)
        p["rota_codigo"], p["divergencias"] = dict(p["rota_codigo"]), dict(p["divergencias"])
    pares = collections.Counter(f"propôs {d['proposto']} onde o código mandava {d['rota_codigo']}" for d in modelo if d["proposto"] != d["rota_codigo"])
    saida = {
        "descricao": "Concordância supervisor x rota admissível, A3 padrão, 1 amostra (6 temas x 7 criadores), condições da rodada final",
        "configuracao": {"gerador": os.getenv("GERADOR"), "temperatura": os.getenv("GEN_TEMPERATURE"), "prompt": os.getenv("PROMPT_VERSAO", "p12"),
                         "provedor": os.getenv("OPENROUTER_PROVEDOR", "morph"), "pesquisa": "congelada (rodada_final_pesquisa_6temas_pt.json)"},
        "roteiros": len(regs), "roteiros_concluidos": sum(r["stage"] == "done" for r in regs),
        "decisoes_total": len(todas), "decisoes_do_codigo_sem_modelo_nada_pendente": len(todas) - n,
        "decisoes_com_modelo": n, "concordam": ok, "pct_concordancia": round(100 * ok / n, 2) if n else None,
        "divergencias": n - ok, "tipos_de_divergencia": {k: v for k, v in tipos.items() if k != "concorda"},
        "divergencias_por_par": dict(pares), "por_posicao_na_rota": dict(sorted(por_pos.items())),
        "custo_usd_total": round(sum(r["custo_usd"] for r in regs), 6),
        "tempo_s_soma_roteiros": round(sum(r["segundos"] for r in regs), 1),
        "tempo_s_parede": (extra or {}).get("parede"),
        "decisoes": todas,
    }
    FINAL.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf8")
    print({k: v for k, v in saida.items() if k not in ("decisoes", "por_posicao_na_rota", "descricao")})
    return saida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teste", action="store_true", help="1 roteiro, arquivo de teste")
    ap.add_argument("--rodar", action="store_true")
    ap.add_argument("--resumir", action="store_true")
    ap.add_argument("--teto", type=float, default=0.5)
    a = ap.parse_args()
    global BRUTO, FINAL
    if a.resumir:
        resumir()
        return 0
    m = _mod()
    m._exigir_configuracao()  # recusa outro gerador, temperatura ou prompt
    pesq = m._ler(m.PESQUISA, {})
    if len(pesq) < len(m.TEMAS):
        raise SystemExit("pesquisa congelada incompleta")
    tarefas = [(c, k) for k in m.TEMAS for c in m.SETE]
    if a.teste:
        BRUTO = DADOS / "176_teste.jsonl"
        tarefas = tarefas[:1]
    elif not a.rodar:
        raise SystemExit("use --teste, --rodar ou --resumir")
    feitos = set()
    if BRUTO.exists() and not a.teste:
        feitos = {(r["criador"], r["tema_id"]) for r in map(json.loads, BRUTO.read_text(encoding="utf8").splitlines()) if r["stage"] == "done"}
    tarefas = [t for t in tarefas if t not in feitos]
    parar, gasto = threading.Event(), [0.0]

    def um(t):
        if parar.is_set():
            return
        try:
            r = gerar_um(m, t[0], t[1], pesq)
        except Exception as ex:
            print(f"FALHOU {t}: {type(ex).__name__}: {ex}"[:600], flush=True)
            return
        with _trava:
            with BRUTO.open("a", encoding="utf8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            gasto[0] += r["custo_usd"]
            if gasto[0] >= a.teto:
                parar.set()
                print("TETO atingido", flush=True)
        print(f"{t} {r['stage']} {r['chamadas']} chamadas US$ {r['custo_usd']:.5f} {r['segundos']}s | {[d['proposto'] + '/' + d['rota_codigo'] for d in r['decisoes']]}", flush=True)

    t0 = time.time()
    with ThreadPoolExecutor(int(os.getenv("RF_PARALELO", "6"))) as ex:
        list(ex.map(um, tarefas))
    parede = round(time.time() - t0, 1)
    print(f"gasto US$ {gasto[0]:.5f} | {parede}s")
    if a.teste:
        print("teste: projeção 42 roteiros = US$ %.4f" % (gasto[0] * 42))
        return 0
    resumir({"parede": parede})
    return 0


if __name__ == "__main__":
    sys.exit(main())
