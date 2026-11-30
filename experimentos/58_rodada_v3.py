"""Rodada v3 (05/10): valida os prompts v3 contra a v2, com o gancho sorteado.

Condições (uma por processo, porque PROMPT_VERSAO é lido quando o core é importado):
  v3                   PROMPT_VERSAO=v3: tamanho do criador, guia de abertura medido, temperatura 0,7.
                       A1, A2 e A3. Na A2 e na A3, o gancho é SORTEADO entre os propostos.
  v2_gancho_sorteado   prompts v2 (padrão), só A2 e A3, com o gancho sorteado. Separa o efeito de
                       sempre escolher o gancho nº 1 (como nas rodadas até 05/10) do efeito da v3.
Mesmos 12 temas e mesma pesquisa congelada da rodada v2 (exploratorio_roteiros_pt.json); a A1
continua sem pesquisa. O sorteio do gancho usa uma semente por tema, criador e repetição.

Uso (venv do projeto, no WSL, com o .env carregado):
    PROMPT_VERSAO=v3 GASTO_RODADA=gasto_rodada_0510c.json TETO_RODADA=1.20 \
        .venv/bin/python experimentos/58_rodada_v3.py --condicao v3 --teto 0.30
    .venv/bin/python experimentos/58_rodada_v3.py --condicao v2_gancho_sorteado --teto 0.25
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("OUTPUT_LANGUAGE", "pt")
AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
sys.path.insert(0, str(RAIZ))
ORIGEM = DADOS / "exploratorio_roteiros_pt.json"
DESTINO = DADOS / "rodada_v3_roteiros_pt.json"
GASTO = DADOS / os.getenv("GASTO_RODADA", "gasto_rodada_0510c.json")
TETO_RODADA = float(os.getenv("TETO_RODADA", "1.20"))
CONDICOES = {"v3": ("A1", "A2", "A3"), "v2_gancho_sorteado": ("A2", "A3")}
_trava = threading.Lock()


def _custo(prompt, saida):
    from core.config import preco
    p = preco()
    return (prompt * p["prompt"] + saida * p["completion"]) / 1e6


def _sorteio(chave: str, n: int) -> int:
    return random.Random(chave).randint(1, max(n, 1))


def rodar_a1(tema, criador, pesquisa, chave):
    from agents import a1_fewshot
    from core.session import Session
    s = Session(architecture="A1", language="pt", topic=tema)
    return a1_fewshot.generate_script(s, tema, criador), s, None


def rodar_a2(tema, criador, pesquisa, chave):
    from agents import a2_react
    from core.prompting import language_name
    from core.session import Session
    s = Session(architecture="A2", language="pt", topic=tema)
    a2_react._init_messages(s)
    s.messages.append({"role": "user", "content": (
        f"ETAPA 1 — SÓ PESQUISA. Tema: '{tema}'. Use tavily_search quantas vezes precisar e apresente o "
        f"relatório final em markdown, com os links das fontes, em {language_name()}. Não liste criadores e "
        f"não escreva ganchos nem roteiro. Pare depois do relatório.")})
    s.research_report = pesquisa
    s.messages.append({"role": "assistant", "content": pesquisa})
    a2_react.step_confirm_research(s, None)
    a2_react.step_pick_creator(s, criador)
    ganchos = a2_react.step_hooks(s)
    i = _sorteio(chave, len(ganchos))
    return a2_react.step_write(s, i), s, i


def rodar_a3(tema, criador, pesquisa, chave):
    from langgraph.types import Command
    from agents import a3_supervisor as a3
    from core.session import Session
    s = Session(architecture="A3", language="pt", topic=tema)
    s.research_report = pesquisa
    s.stage = "research_confirmed"
    grafo = a3.construir(s, com_estilo=True)
    cfg = {"configurable": {"thread_id": s.session_id}, "recursion_limit": 60}
    estado = grafo.invoke({"proximo": ""}, config=cfg)
    escolhido = None
    while "__interrupt__" in estado:
        p = estado["__interrupt__"][0].value
        if p.get("checkpoint") == "criador":
            resp = criador
        elif p.get("checkpoint") == "gancho":
            escolhido = _sorteio(chave, len(p.get("opcoes") or []))
            resp = str(escolhido)
        else:
            resp = ""
        estado = grafo.invoke(Command(resume=resp), config=cfg)
    return s.final_script, s, escolhido


RODAR = {"A1": rodar_a1, "A2": rodar_a2, "A3": rodar_a3}


def main() -> int:
    from core import config
    ap = argparse.ArgumentParser()
    ap.add_argument("--condicao", required=True, choices=sorted(CONDICOES))
    ap.add_argument("--repeticoes", default="1")
    ap.add_argument("--teto", type=float, required=True)
    a = ap.parse_args()
    if a.condicao == "v3" and config.PROMPT_VERSAO != "v3":
        raise SystemExit("a condição v3 precisa de PROMPT_VERSAO=v3 no ambiente")
    if a.condicao != "v3" and config.PROMPT_VERSAO != "v2":
        raise SystemExit("a condição v2 precisa rodar sem PROMPT_VERSAO")
    if not 0 < a.teto <= TETO_RODADA:
        raise SystemExit("teto inválido")
    origem = json.loads(ORIGEM.read_text(encoding="utf-8"))
    estado = json.loads(DESTINO.read_text(encoding="utf-8")) if DESTINO.exists() else {"roteiros": []}
    gasto = json.loads(GASTO.read_text(encoding="utf-8")) if GASTO.exists() else {}
    gasto.setdefault("geracao_usd", 0.0)
    total = lambda: sum(v for v in gasto.values() if isinstance(v, (int, float)))
    feitos = {(r["condicao"], r["criador"], r["video"], r["arquitetura"], r["repeticao"]) for r in estado["roteiros"]}
    tarefas = [(ch.split(":", 1)[0], ch.split(":", 1)[1], t["tema"], t["pesquisa"], arq, rep)
               for ch, t in origem["temas"].items() for arq in CONDICOES[a.condicao]
               for rep in [int(x) for x in a.repeticoes.split(",")]
               if (a.condicao, ch.split(":", 1)[0], ch.split(":", 1)[1], arq, rep) not in feitos]
    print(f"{a.condicao}: {len(tarefas)} execuções | versão {config.PROMPT_VERSAO} | temperatura "
          f"{config.GEN_TEMPERATURE} | rodada US$ {total():.4f}", flush=True)
    etapa, parar = [0.0], threading.Event()

    def executar(t):
        criador, video, tema, pesquisa, arq, rep = t
        if parar.is_set():
            return
        t0 = time.time()
        try:
            texto, s, gancho = RODAR[arq](tema, criador, pesquisa, f"{criador}|{video}|{arq}|{rep}")
        except Exception as e:
            print(f"  FALHOU {arq} {criador} {video}: {type(e).__name__}: {e}"[:200], flush=True)
            return
        m = s.metrics
        c = _custo(m.prompt_tokens, m.completion_tokens)
        reg = {"condicao": a.condicao, "versao_prompts": config.PROMPT_VERSAO, "temperatura": config.GEN_TEMPERATURE,
               "criador": criador, "video": video, "tema": tema, "arquitetura": arq, "repeticao": rep,
               "roteiro": texto, "gancho": s.chosen_hook, "gancho_indice": gancho, "n_ganchos": len(s.hooks),
               "segundos": round(time.time() - t0, 1), "chamadas": m.n_llm_calls, "tokens_prompt": m.prompt_tokens,
               "tokens_saida": m.completion_tokens, "custo_usd": c, "stage": s.stage}
        with _trava:
            estado["roteiros"].append(reg)
            gasto["geracao_usd"] += c
            etapa[0] += c
            DESTINO.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
            GASTO.write_text(json.dumps(gasto, indent=2), encoding="utf-8")
            if etapa[0] >= a.teto or total() >= TETO_RODADA:
                parar.set()
        print(f"  {arq} {criador:<15} gancho {gancho} de {len(s.hooks)}  {len(texto.split())} palavras  US$ {c:.4f}", flush=True)

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(executar, tarefas))
    print(f"fim | esta execução US$ {etapa[0]:.4f} | rodada US$ {total():.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
