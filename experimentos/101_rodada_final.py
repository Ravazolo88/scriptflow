"""Rodada final (desenho de 17/10): as três arquiteturas, os 7 criadores, temas neutros. Gerador DeepSeek.

Por que este desenho (auditoria de 17/10, acompanhamento/ACOMPANHAMENTO.md):
  - temas NEUTROS: nenhum dos 10 temas aparece nos vídeos de nenhum dos 7 criadores (conferido por código,
    --checar-temas). Nos 32 temas das arquiteturas o tema era do próprio criador e valia ~10 pontos de régua,
    ou seja, parte do acerto podia ser assunto e não estilo;
  - cada tema escrito no estilo dos 7: o assunto é o mesmo para todos, só o criador muda;
  - os 7 criadores: o motivo de 24/09 para ficar com 4 (texto curto, perfil instável) caiu com a reserva 3;
  - 10 amostras (08/11; antes 3, pela D4 de 03/11): 6 temas x 7 criadores = 42 roteiros por arquitetura em cada
    amostra, 1.260 no total, mais o genérico (A1 sem exemplos) e a A1 sem a lista de dimensões, 10 amostras cada;
  - temperatura fixa em 0,7 (GEN_TEMPERATURE), para cada rodada oscilar menos;
  - pesquisa congelada por tema, feita uma vez pelo pesquisador do sistema (o mesmo da A3: gerador + busca)
    e a mesma para A2 e A3; a A1 não pesquisa, por desenho. As arquiteturas são comparadas como pacotes
    fechados de informação e orquestração (a A1 lê as 12 transcrições; o redator da A3, a ficha);
  - o checador dos traços nunca instruídos ficou só como registro (D3, 03/11): não barra a geração nem entra na avaliação;
  - a A3 usa a ficha de estilo com os números de abertura e fechamento do criador (padrão desde 17/10, cartão P11
    nos temas de teste do 102).
Domínio dos temas: 5 de física e química, 5 de biologia e corpo. Lista fixada antes de gerar.

Etapas:
  --checar-temas   sem API: confere que nenhum tema aparece no corpus dos 7 (transcrições e títulos)
  --estimar        sem API: custo esperado, pelos tokens por roteiro do T100 e o preço do DeepSeek
  --pesquisa       10 pesquisas congeladas (gerador + Tavily)
  --gerar --arq A1|A2|A3 --amostra 1|2|3 [--condicao padrao|generico|sem_lista]   70 roteiros por vez
  --avaliar        sem API: régua v2, teto e normalizado, faixas, pareadas, controles, aderência relativa, juiz,
                   forma, cópia, custo (contas pré-registradas do cap. 6, ver o bloco acima de avaliar_rodada)
  --juiz           Sonnet pela linha de comando claude -p (cota da conta do autor), sem tag, 12 vídeos reais de referência, nota e justificativa

Uso (WSL, venv do projeto, .env carregado):
  GERADOR=deepseek/deepseek-v4.1-flash PROMPT_VERSAO=p12 GEN_TEMPERATURE=0.7 \
      .venv/bin/python experimentos/101_rodada_final.py --gerar --arq A1 --teto 0.6
  COM_RESERVA3=1 ~/tcc-estilo/.venv/bin/python experimentos/101_rodada_final.py --avaliar
  python experimentos/101_rodada_final.py --juiz        (Windows, claude no PATH)
Saídas: dados/rodada_final_{pesquisa,roteiros,juiz,resultado}_pt.json, dados/gasto_rodada_final.json
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import pathlib
import statistics as st
import sys
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("OUTPUT_LANGUAGE", "pt")
AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
sys.path.insert(0, str(RAIZ))
PESQUISA = DADOS / "rodada_final_pesquisa_6temas_pt.json"  # 08/11: a dos 10 temas anteriores fica em rodada_final_pesquisa_pt.json
ROTEIROS = DADOS / "rodada_final_roteiros_pt.json"
JUIZ = DADOS / "rodada_final_juiz_pt.json"
RESULTADO = DADOS / "rodada_final_resultado_pt.json"
GASTO = DADOS / "gasto_rodada_final.json"
TETO_TOTAL = 11.00  # 16/11: 11,00 com o N3 em paralelo (A3 na DeepInfra ~US$ 0,006 por roteiro); antes 9,00 # 16/11: 9,00 para o N2 e o N3 (DeepInfra); antes 6,50 só para o N2 (A1 com pesquisa e controle na DeepInfra, ~US$ 2,5); 08/11: 4,30
# 03/11 (D4): 3 amostras por condição (08/11: 10), um arquivo por (condição, amostra). Condições:
#   padrao     as três arquiteturas, configuração final (o resultado da monografia)
#   generico   A1 sem exemplos (A1_SHOTS=0): piso da régua e controle de obediência (mesmo pedido, sem exemplos)
#   sem_lista  A1 com os exemplos e sem a lista de dimensões da instrução de escrita (ESCRITA_SEM_LISTA=1, P53)
CONDICOES_RF = ("padrao", "generico", "sem_lista")
# 16/11 (N2 do pré-registro de 16/11): condição extra, fora das contas da rodada final (não entra em CONDICOES_RF)
CONDICOES_EXTRA = ("com_pesquisa", "padrao_deepinfra", "a3_transcricoes", "a3_sem_ficha")  # 17/11: a3_sem_ficha (N5); 16/11: a Morph deixou de servir o modelo; as duas
# rodam na DeepInfra (fp8), e "padrao_deepinfra" é a A1 da rodada, sem mudança, para separar o efeito do provedor
AMOSTRAS_RF = tuple(range(1, 11))  # 08/11: 10 amostras, também nos controles
CONDICAO, AMOSTRA = "padrao", 1
PARES = None  # 16/11 (163, tema real): se definido, só esses pares (criador, tema) são gerados
# 04/11: teste a seco (--seco): 1 criador x 2 temas, arquivos com sufixo _seco, nunca os da rodada de verdade.
SECO = False
SECO_CRIADORES = ("ManualDoMundo",)
SECO_TEMAS = ("frango", "emoji")  # 08/11: temas novos
# 04/11: contas do cap. 6 (avaliar_rodada). Faixa de 95% por reamostragem dos PARES criador × tema (as 10 amostras
# repetem os mesmos 70 pares, então sortear roteiros deixaria a faixa estreita demais).
B_RF = 10000          # reamostras
SEMENTE_RF = 20261104  # semente fixa: a mesma faixa em toda execução
N_REFS_JUIZ = 12
JUIZ_PARCIAIS = ("abertura", "ritmo", "tratamento_publico", "expressoes", "estrutura")
ACASO = 1 / 7


def _arquivos_rf(cond, amostra):
    """Aponta ROTEIROS e JUIZ para o arquivo da condição e da amostra (o 102 troca esses caminhos do seu jeito)."""
    global ROTEIROS, JUIZ, CONDICAO, AMOSTRA
    CONDICAO, AMOSTRA = cond, amostra
    suf = "_seco" if SECO else ""
    ROTEIROS = DADOS / f"rodada_final_roteiros_{cond}_a{amostra}{suf}_pt.json"
    JUIZ = DADOS / f"rodada_final_juiz_{cond}_a{amostra}{suf}_pt.json"


SETE =["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
_trava = threading.Lock()

# tema -> palavras que, se aparecerem no corpus de algum criador, tiram o tema da lista (--checar-temas)
# 08/11 (P57): 6 temas do dia a dia, fora do território de ciência dos sete criadores, dados como assunto com ângulo
# (sem pergunta, para não induzir abertura com pergunta). Checados no corpus (188 vídeos e títulos/descrições dos
# canais) e aprovados no piloto de neutralidade (A1, 2 amostras: nenhum com mais da metade dos erros num criador,
# nenhum com acerto ≤ 4 de 14). Os 10 temas anteriores (ciência e curiosidade) ficam em TEMAS_ANTERIORES.
TEMAS = {
    "frango": ("Dicas para grelhar frango em casa sem ressecar", ["frango", "grelh"]),
    "horario_verao": ("A origem do horário de verão no Brasil", ["horario de verao"]),
    "lentilha": ("O costume de comer lentilha no Ano Novo", ["lentilha"]),
    "cartao_credito": ("O funcionamento do cartão de crédito", ["cartao de credito"]),
    "emoji": ("A origem dos emojis", ["emoji"]),
    "curriculo": ("Erros comuns ao montar um currículo", ["curriculo"]),
}
TEMAS_ANTERIORES = {
    "relogio_atomico": ("Como funcionam os relógios atômicos", ["relogio atomico", "relogios atomicos"]),
    "gelo_flutua": ("Por que o gelo flutua na água", ["gelo flutua", "gelo boia", "gelo e menos denso"]),
    "aviao": ("Como um avião consegue ficar no ar", ["aviao voa", "avioes voam", "asa do aviao", "sustentacao"]),
    "mar_salgado": ("Por que o mar é salgado", ["mar e salgado", "agua do mar salgada", "sal do mar"]),
    "panela_pressao": ("Por que a panela de pressão cozinha mais rápido", ["panela de pressao"]),
    "bocejo": ("Por que bocejar é contagioso", ["bocej"]),
    "cebola": ("Por que cortar cebola faz chorar", ["cebola"]),
    "polvo_cor": ("Como os polvos mudam de cor", ["polvo"]),
    "frio_barriga": ("Por que sentimos frio na barriga", ["frio na barriga"]),
    "vaga_lume": ("Como os vaga-lumes produzem luz", ["vaga-lume", "vagalume", "bioluminesc"]),
}
# Mesmo pedido do pesquisador da A3 (agents/a3_supervisor._no_pesquisador), para a pesquisa ser a do sistema.
PESQ_PAPEL = "Você pesquisa temas para vídeos curtos. Reúne fatos, dados e exemplos verificáveis e cita as fontes."
PESQ_PEDIDO = ("Pesquise o tema '{tema}'. Use tavily_search quantas vezes precisar e entregue um relatório em markdown, "
               "com os links das fontes, em português. O relatório traz uma explicação geral, fatos e exemplos concretos "
               "e as limitações do tema. Não escreva ganchos nem roteiro.")


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _gravar(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _somar_gasto(chave, v):
    with _trava:
        g = _ler(GASTO, {})
        g[chave] = round(g.get(chave, 0.0) + v, 6)
        _gravar(GASTO, g)
        return sum(x for x in g.values() if isinstance(x, (int, float)))


def _norm(s):
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


# ------------------------------------------------------------------ sem API

def checar_temas() -> bool:
    textos = []
    for arq in ("transcriptions.json", "holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            textos += [(c, v["video"], _norm(v["transcription"])) for v in vs]
    for f in glob.glob(str(RAIZ / "videos" / "*" / "**" / "*.info.json"), recursive=True):
        try:
            d = json.loads(pathlib.Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        textos.append((pathlib.Path(f).parts[-3], pathlib.Path(f).name, _norm(d.get("title", "") + " " + (d.get("description") or "")[:300])))
    ok = True
    for k, (tema, chaves) in TEMAS.items():
        hits = sorted({(c, v) for c, v, x in textos for p in chaves if p in x})
        ok &= not hits
        print(f"  {'ok' if not hits else 'APARECE'}  {tema}" + (f"  {hits[:3]}" if hits else ""))
    print(f"{len(textos)} textos conferidos; {'todos os temas são neutros' if ok else 'há tema a trocar'}")
    return ok


def estimar():
    """Tokens por roteiro do T100 (mesmo gerador, prompt p12/p123) × preço do provedor DeepSeek."""
    from core.config import preco
    p = preco("deepseek/deepseek-v4.1-flash")
    rs = _ler(DADOS / "prompt_genero_roteiros_pt.json", {"roteiros": []})["roteiros"]
    total = 0.0
    for arq in ("A1", "A2", "A3"):
        L = [r for r in rs if r.get("arq") == arq and r.get("variante", "").startswith("p12")] or [r for r in rs if r.get("arq") == arq]
        c = st.mean((r["tokens_prompt"] * p["prompt"] + r["tokens_saida"] * p["completion"]) / 1e6 for r in L)
        total += 70 * c
        print(f"  {arq}: US$ {c:.4f} por roteiro (base: {len(L)} roteiros do T100) → 70 roteiros US$ {70 * c:.2f}")
    print(f"  pesquisa: ~US$ 0,05 (10 temas)\n  total esperado: US$ {total + 0.05:.2f} (teto do script US$ {TETO_TOTAL:.2f})")
    print("  juiz: até 1.050 chamadas ao Sonnet pela cota da conta do autor (210 por condição e amostra; o custo de tabela não é cobrado)")


# ------------------------------------------------------------------ pesquisa e geração

def _exigir_configuracao(com_prompt=True):
    from core import config
    if config.MODEL != "deepseek/deepseek-v4.1-flash":
        raise SystemExit("defina GERADOR=deepseek/deepseek-v4.1-flash (checkpoint de 10/09, fixado)")
    # 28/10 (P38): outra temperatura só é aceita com TEMPERATURA_TESTE=1, para os testes de temperatura
    # (*_temp09 do P38 e a varredura 0,0 a 1,3 do P54, 04/11); a rodada final fica em 0,7
    if config.GEN_TEMPERATURE != 0.7 and not (os.getenv("TEMPERATURA_TESTE") == "1"
                                              and config.GEN_TEMPERATURE in (0.0, 0.3, 0.9, 1.0, 1.3)):
        raise SystemExit("defina GEN_TEMPERATURE=0.7 (desenho da rodada final)")
    if com_prompt and not config.PROMPT_VERSAO.startswith("p"):
        raise SystemExit("PROMPT_VERSAO precisa ser uma das variantes p (padrão p12 desde 17/10)")
    return config


def pesquisa():
    _exigir_configuracao(com_prompt=False)
    from agents import a3_supervisor as a3
    from core.session import Session
    out = _ler(PESQUISA, {})

    def um(item):
        k, (tema, _) = item
        s = Session(architecture="A3", language="pt", topic=tema)
        txt = a3._executar(s, PESQ_PAPEL, PESQ_PEDIDO.format(tema=tema), a3._tools("tavily_search"), "pesquisa")
        with _trava:
            out[k] = {"tema": tema, "pesquisa": txt, "fontes": s.metrics.web_sources, "alertas": s.metrics.web_alerts}
            _gravar(PESQUISA, out)
        _somar_gasto("pesquisa_usd", s.metrics.cost_usd)
    with ThreadPoolExecutor(5) as ex:
        list(ex.map(um, [x for x in TEMAS.items() if x[0] not in out]))
    print(f"pesquisa: {len(out)} temas | gasto {_ler(GASTO, {})}")


def gerar(arq, teto):
    config = _exigir_configuracao()
    chk = _mod("chk", "checar_nunca_instruidos.py")
    # 03/11 (D3): os traços nunca instruídos saíram da avaliação; o checador fica só como registro e não barra a geração
    # (o resultado dele vai ao rastro da ficha da A3, campo ficha_acusa)
    m100 = _mod("m100", "100_prompt_genero.py")
    m106 = _mod("m106", "106_so_estrutura.py")
    from agents import a1_fewshot, a2_react, a3_supervisor as a3
    from core import rastro
    from core.prompting import language_name
    from core.session import Session
    from langgraph.types import Command
    pesq = _ler(PESQUISA, {})
    if (arq != "A1" or CONDICAO == "com_pesquisa") and len(pesq) < len(TEMAS):
        raise SystemExit("rode --pesquisa antes da A2 e da A3")
    est = _ler(ROTEIROS, {"roteiros": []})
    feitos = {(r["arq"], r["criador"], r["tema_id"]) for r in est["roteiros"] if r.get("stage") == "done"}
    tarefas = [(c, k) for k in TEMAS for c in SETE if (arq, c, k) not in feitos and (PARES is None or (c, k) in PARES)
               and (not SECO or (c in SECO_CRIADORES and k in SECO_TEMAS))]
    com_tamanho = False  # o sistema já põe o tamanho do criador no pedido (core/prompting.guia_criador)
    print(f"{arq} | prompt {config.PROMPT_VERSAO} | temperatura {config.GEN_TEMPERATURE} | {len(tarefas)} roteiros", flush=True)
    parar, gasto_arq = threading.Event(), [0.0]

    def um(t):
        criador, k = t
        if parar.is_set():
            return
        tema = TEMAS[k][0]
        extra = m100.tamanho_tipico(criador) if com_tamanho else ""
        t0 = time.time()
        try:
            if arq == "A1":
                s = Session(architecture="A1", language="pt", topic=tema)
                # 21/10 (P14): A1_EXEMPLOS=estrutura|xml troca as 12 transcrições pela estrutura delas (106)
                exs, nota = m106.exemplos_a1(criador, os.getenv("A1_EXEMPLOS", "").strip())
                shots = os.getenv("A1_SHOTS", "").strip()  # 21/10: curva de exemplos (0, 1, 3; vazio = os 12)
                if shots and os.getenv("A1_SORTEIO", "").strip() and exs is None:  # 21/10: P20b, exemplos sorteados
                    import random
                    from core import corpus as _corpus
                    _ts = _corpus.transcripts(criador)
                    exs = random.Random(f"{os.getenv('A1_SORTEIO')}|{criador}").sample(_ts, min(int(shots), len(_ts)))
                # 16/11 (N2): a A1 recebe o mesmo relatório de pesquisa fixo que a A2 e a A3 (parâmetro research,
                # que já existia desde o experimento 97); nas outras condições, nenhuma pesquisa
                texto = a1_fewshot.generate_script(s, tema, criador, n_shots=int(shots) if shots else None,
                                                   examples=exs, examples_note=nota + extra,
                                                   research=pesq[k]["pesquisa"] if CONDICAO == "com_pesquisa" else "")
            elif arq == "A2":
                s = Session(architecture="A2", language="pt", topic=tema)
                s.style_extra = extra.strip()
                a2_react._init_messages(s)
                s.messages.append({"role": "user", "content": (
                    f"ETAPA 1 — SÓ PESQUISA. Tema: '{tema}'. Use tavily_search quantas vezes precisar e apresente o "
                    f"relatório final em markdown, com os links das fontes, em {language_name()}. Não liste criadores e "
                    f"não escreva ganchos nem roteiro. Pare depois do relatório.")})
                s.research_report = pesq[k]["pesquisa"]
                s.messages.append({"role": "assistant", "content": s.research_report})
                a2_react.step_confirm_research(s, None)
                a2_react.step_pick_creator(s, criador)
                a2_react.step_hooks(s)
                texto = a2_react.step_write(s, 1)
            else:
                s = Session(architecture="A3", language="pt", topic=tema)
                s.research_report, s.stage, s.style_extra = pesq[k]["pesquisa"], "research_confirmed", (extra + (
                    "\n\n" + m106.molde_estrutura(criador, k) if os.getenv("A3_MOLDE", "").strip() == "1" else "")).strip()
                # 17/11 (N5): a3_sem_ficha tira o nó do estilista (com_estilo=False, ablação que já existia no grafo);
                # o redator recebe as 12 transcrições (A3_TRANSCRICOES_REDATOR=1) e nenhuma ficha
                grafo = a3.construir(s, com_estilo=CONDICAO != "a3_sem_ficha")
                cfg = {"configurable": {"thread_id": s.session_id}, "recursion_limit": 60}
                e = grafo.invoke({"proximo": ""}, config=cfg)
                while "__interrupt__" in e:
                    p = e["__interrupt__"][0].value
                    e = grafo.invoke(Command(resume=criador if p.get("checkpoint") == "criador" else ("1" if p.get("checkpoint") == "gancho" else "")), config=cfg)
                texto = s.final_script
        except Exception as ex:
            print(f"  FALHOU {arq} {criador} {k}: {type(ex).__name__}: {ex}"[:1500], flush=True)
            return
        m = s.metrics
        reg = {"arq": arq, "criador": criador, "tema_id": k, "tema": tema, "condicao": CONDICAO, "amostra": AMOSTRA,
               "prompt": config.PROMPT_VERSAO,
               "temperatura": config.GEN_TEMPERATURE, "raciocinio": config.GEN_RACIOCINIO_MODO, "formato": config.PROMPT_FORMATO, "forma_numeros": sorted(config.FORMA_NUMEROS), "a1_tipicos": config.A1_TIPICOS, "marcas_alvo": config.MARCAS_ALVO_MODO, "sem_nao_e": config.SEM_NAO_E, "escrita_sem_lista": os.getenv("ESCRITA_SEM_LISTA", "").strip() == "1", "corpus_root": config.CORPUS_ROOT, "pedido_fim_regra": os.getenv("PEDIDO_FIM_REGRA", "").strip() or "corrigida", "sem_tamanho": os.getenv("SEM_TAMANHO", "").strip() == "1", "regra_forma": os.getenv("REGRA_FORMA", "").strip() or "metade", "a3_ficha_numeros": os.getenv("A3_FICHA_COM_NUMEROS", "1").strip() != "0", "a3_regra_proporcoes": os.getenv("A3_REGRA_PROPORCOES", "").strip() == "1", "roteiro": texto, "segundos": round(time.time() - t0, 1),
               "chamadas": m.n_llm_calls, "tokens_prompt": m.prompt_tokens, "tokens_saida": m.completion_tokens,
               "custo_usd": m.cost_usd, "provedores": m.provedores, "modelos_servidos": m.modelos_servidos, "stage": s.stage,
               "rastro": rastro.resumo(m)}  # 19/10: o caminho por etapa (core/rastro.py)
        if arq == "A3":  # 02/11 (D10): a ficha do estilista vai ao redator e não passava pelo checador; só registra
            reg["ficha"] = s.style_notes
            reg["ficha_acusa"] = [{"traco": tr, "linha": ln} for tr, ln in chk.checar_texto(s.style_notes)]
        with _trava:
            est["roteiros"] = [r for r in est["roteiros"] if (r["arq"], r["criador"], r["tema_id"]) != (arq, criador, k)] + [reg]
            _gravar(ROTEIROS, est)
            gasto_arq[0] += m.cost_usd
        if _somar_gasto(f"geracao_{arq}_usd", m.cost_usd) >= TETO_TOTAL or gasto_arq[0] >= teto:
            parar.set()
            print("  TETO ATINGIDO. Parando.", flush=True)
    with ThreadPoolExecutor(int(os.getenv("RF_PARALELO", "6"))) as ex:  # 17/11: RF_PARALELO limita o paralelismo (N5: 4)
        list(ex.map(um, tarefas))
    print(f"fim {arq} | US$ {gasto_arq[0]:.4f} | gasto da rodada {_ler(GASTO, {})}", flush=True)


# ------------------------------------------------------------------ avaliação (sem API)

_BASE: dict = {}  # 04/11: perfil, escala e referência dos vídeos reais, montados uma vez por execução


def _base():
    """Perfil da régua (ajustado nos nunca vistos), escala (mediana nos 84 lidos), cópia e a referência dos vídeos
    reais. Tudo da base que está no disco nesta execução: o teto nunca vem de uma constante (risco 10 do levantamento)."""
    if _BASE:
        return _BASE
    import collections
    import numpy as np
    m93 = _mod("m93", "93_regua_roteiro_revisao.py")
    m100 = _mod("m100", "100_prompt_genero.py")
    ex = _mod("ext", "extrator_deterministico.py")
    IDX = m93.IDX
    FAM, REGUAS = m93.familias(ex)
    rs = {"régua": REGUAS["v2 completa (palavras + letras + ritmo + marcas de fala)"],
          "nunca instruídos": REGUAS["selados + letras mascaradas (nunca instruídos)"]}
    reais = []
    for arq, part in (("transcriptions.json", "visto"), ("holdout.json", "nv"), ("reserva2.json", "nv"), ("reserva3.json", "nv")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            reais += [{"criador": c, "video": v["video"], "part": part, "texto": v["transcription"].strip()} for v in vs
                      if c in SETE and v["transcription"].strip()]
    prep = lambda d: {**d, "F": ex.extrair(d["texto"]), "ws": ex.norm(d["texto"]).split()}
    reais = [prep(d) for d in reais]
    nv, vis = [d for d in reais if d["part"] == "nv"], [d for d in reais if d["part"] == "visto"]
    fams = sorted(set(rs["régua"]) | set(rs["nunca instruídos"]))
    aj, y = m93.ajustar(FAM, fams, nv)  # tema neutro: nenhum vídeo a tirar do perfil
    escala = {}
    for f in fams:
        mm = rs["régua"].get(f) or rs["nunca instruídos"].get(f)
        t, z, ztr = aj[f]
        D = m93.distancias(mm, ztr, y, z(np.vstack([t(d) for d in vis])))
        escala[f] = float(np.median([D[i, IDX[d["criador"]]] for i, d in enumerate(vis)]))
    tam_real = {c: st.median(len(d["ws"]) for d in reais if d["criador"] == c) for c in SETE}
    forma_real = {c: {k: st.mean(m100._forma(d["texto"])[k] for d in reais if d["criador"] == c) for k in ("pergunta1", "cta", "molde")} for c in SETE}
    # 02/11 (D11): cópia = a conta do aceite da interface (interface/avaliacao.py, copia): sequências de 4 palavras do
    # roteiro que estão nos 12 vídeos lidos do criador, sem contar os bordões (4 palavras em 2+ vídeos lidos dele);
    # passa com até 5% de cobertura e até 8 palavras seguidas.
    m51 = _mod("m51", "51_regua_completa_e_dele.py")
    fontes, bord = {}, {}
    for c in SETE:
        gs = [set(m51._ng(m51._norm(d["texto"]))) for d in vis if d["criador"] == c]
        fontes[c] = set().union(*gs)
        cont = __import__("collections").Counter(g for s in gs for g in s)
        bord[c] = {g for g, n in cont.items() if n >= 2}
    # 04/11: referência dos vídeos reais para o cap. 6. MR = distâncias dos 84 lidos aos 7 perfis (régua v2).
    #   teto      = acerto da régua nos 84 lidos (o que o gerador leu), total e por criador (12 cada)
    #   PROPRIA   = distância de cada lido ao perfil do próprio criador: a régua da aderência relativa (script 114)
    #   aderência do vídeo real: deixa o próprio vídeo de fora (como no 114), para mostrar que o típico fica em ~0,50
    MR = m93.dist_regua(aj, y, rs["régua"], escala, vis)
    propria = {c: np.array([MR[i, IDX[c]] for i, d in enumerate(vis) if d["criador"] == c]) for c in SETE}
    lidos = []
    for i, d in enumerate(vis):
        c, dist = d["criador"], float(MR[i, IDX[d["criador"]]])
        ref = np.delete(propria[c], int(np.argmin(np.abs(propria[c] - dist))))
        at = SETE[int(np.argmin(MR[i]))]
        lidos.append({"criador": c, "video": d["video"], "régua_atribuido": at, "régua": at == c,
                      "dist_propria": dist, "aderencia": float(np.mean(ref >= dist))})
    forma_nv = {c: {k: st.mean(m100._forma(d["texto"])[k] for d in nv if d["criador"] == c) for k in ("pergunta1", "cta", "molde")}
                for c in SETE}
    _BASE.update(np=np, m93=m93, m100=m100, m51=m51, IDX=IDX, rs=rs, prep=prep, aj=aj, y=y, escala=escala,
                 tam_real=tam_real, forma_real=forma_real, forma_nv=forma_nv, fontes=fontes, bord=bord,
                 propria=propria, lidos=lidos, n_nv=len(nv), n_lidos=len(vis), collections=collections)
    return _BASE


def aderencia_relativa(dist, ref):
    """Conta do 114 (l. 73): fração dos vídeos reais do criador que ficam TÃO LONGE OU MAIS LONGE do perfil dele do
    que o texto. 0,5 = vídeo real típico; perto de 1 = mais perto do centro que quase todos os reais. Nunca usar o
    pct do 93 (np.mean(ref <= D)): é o complemento e daria 0,33 onde o certo é 0,67."""
    import numpy as np
    return float(np.mean(np.asarray(ref) >= dist))


def avaliar(devolver_itens=False, com_nunca=True):
    """Avalia um arquivo de roteiros. com_nunca=False (rodada final, D3) não calcula os traços nunca instruídos;
    o 102 continua chamando com o padrão."""
    B = _base()
    np, m93, m100, m51, IDX, prep = B["np"], B["m93"], B["m100"], B["m51"], B["IDX"], B["prep"]
    aj, y, escala, tam_real, forma_real, fontes, bord = (B[k] for k in ("aj", "y", "escala", "tam_real", "forma_real", "fontes", "bord"))
    rs = B["rs"] if com_nunca else {"régua": B["rs"]["régua"]}
    juiz = _ler(JUIZ, {})
    itens = [r for r in _ler(ROTEIROS, {"roteiros": []})["roteiros"] if r.get("stage") == "done" and (r.get("roteiro") or "").strip()]
    for it in itens:
        d = prep({"texto": it["roteiro"]})
        for nome, r in rs.items():
            linha = m93.dist_regua(aj, y, r, escala, [d])[0]
            it[nome + "_atribuido"] = SETE[int(np.argmin(linha))]
            it[nome] = it[nome + "_atribuido"] == it["criador"]
            if nome == "régua":  # 08/11: ranking guardado (distância aos 7 e posição do criador pedido)
                it["dist_7"] = {c: round(float(linha[IDX[c]]), 6) for c in SETE}
                it["posicao_criador"] = 1 + sum(float(linha[IDX[c]]) < float(linha[IDX[it["criador"]]]) for c in SETE)
            if nome == "régua":  # 04/11: aderência relativa, conta do 114
                it["dist_propria"] = float(linha[IDX[it["criador"]]])
                it["aderencia"] = aderencia_relativa(it["dist_propria"], B["propria"][it["criador"]])
        fo = m100._forma(it["roteiro"])
        it.update({k: fo[k] for k in ("molde", "pergunta1", "cta")})
        it["dist_tam"] = abs(float(np.log(fo["pal"] / tam_real[it["criador"]])))
        cp = m51.conteudo(it["roteiro"], fontes[it["criador"]], bord[it["criador"]])
        it.update({"copia_pct": cp["cob_sem_bordao"], "copia_maior": cp["maior_sem_bordao"],
                   "copia_ok": cp["cob_sem_bordao"] <= 5 and cp["maior_sem_bordao"] <= 8})
        j = juiz.get(f"{it['arq']}|{it['criador']}|{it['tema_id']}")
        it["sonnet"] = float(j["nota_geral"]) if j and j.get("nota_geral") is not None else None
        for p in JUIZ_PARCIAIS:  # 04/11: notas parciais do juiz (1 a 5), além da geral (1 a 10)
            it["juiz_" + p] = float(j[p]) if j and isinstance(j.get(p), (int, float)) else None
    res = {"forma_real": {k: round(st.mean(forma_real[c][k] for c in SETE), 3) for k in ("pergunta1", "cta", "molde")},
           "arquiteturas": {}, "por_criador": {}, "confusao": {}}
    medidas = ["régua", "nunca instruídos", "sonnet", "pergunta1", "cta", "molde", "dist_tam", "copia_pct", "copia_maior", "copia_ok"]
    if not com_nunca:
        medidas = [m for m in medidas if m != "nunca instruídos"] + ["aderencia"]
    media = lambda L, m: (round(float(np.mean([float(i[m]) for i in L if i.get(m) is not None])), 3)
                          if any(i.get(m) is not None for i in L) else None)
    for arq in ("A1", "A2", "A3"):
        L = [i for i in itens if i["arq"] == arq]
        if not L:
            continue
        res["arquiteturas"][arq] = {"n": len(L), **{m: media(L, m) for m in medidas}}
        if arq == "A3" and com_nunca:  # 02/11 (D10): nunca instruídos também sem os roteiros cuja ficha citou um traço selado
            limpos = [i for i in L if "ficha" in i and not i.get("ficha_acusa")]
            res["arquiteturas"][arq].update({"fichas_gravadas": sum("ficha" in i for i in L),
                                             "fichas_acusadas": sum(bool(i.get("ficha_acusa")) for i in L),
                                             "nunca instruídos (fichas limpas)": media(limpos, "nunca instruídos")})
        res["por_criador"][arq] = {c: {m: media([i for i in L if i["criador"] == c], m) for m in list(rs)} for c in SETE}
        res["confusao"][arq] = {c: dict(__import__("collections").Counter(i["régua_atribuido"] for i in L if i["criador"] == c)) for c in SETE}
    print(f"vídeo real: pergunta na 1ª frase {res['forma_real']['pergunta1']:.2f} | pedido no fim {res['forma_real']['cta']:.2f}")
    for arq, v in res["arquiteturas"].items():
        print(f"  {arq} n={v['n']:3d} " + " ".join(f"{m}={v[m]}" for m in medidas))
        print("     atribuídos (régua): " + "; ".join(f"{c[:8]}→{max(d, key=d.get)[:8] if d else '-'}" for c, d in res["confusao"][arq].items()))
    _gravar(RESULTADO, res)
    return itens if devolver_itens else None  # o 102 usa os itens para comparar condições


# ------------------------------------------------------------------ juiz (Windows, cota da conta do autor)

def juiz():
    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m98.VAZIA.mkdir(exist_ok=True)
    # 08/11 (P58, script 133): 12 referências e resposta "nota geral, depois uma justificativa". Separou o vídeo real
    # do próprio criador do de outro em 100% dos pares, com a maior distância entre as notas (4,5 pontos).
    sis = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    arq_sis = m98.VAZIA / "sis_rf_12refs.txt"
    arq_sis.write_text(sis, encoding="utf-8")
    # referências do juiz: os 12 primeiros vídeos nunca vistos (holdout + reserva2 + reserva3) de cada criador, sem
    # tag, os mesmos do teste 133
    refs = {}
    for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            refs.setdefault(c, []).extend({"sem": v["transcription"].strip()} for v in vs if v["transcription"].strip())
    est = _ler(JUIZ, {})
    # 02/11 (D2): juiz cego ao nome, como no P35 (113_juiz_incharacter.py): o pedido diz "Criador X" no lugar do
    # nome; os textos de referência e o roteiro não mudam. Separa o vídeo real do próprio criador do de outro em 92%
    # dos pares, contra 93% com o nome. JUIZ_COM_NOME=1 volta ao pedido com o nome (o das condições até 01/11).
    nome = (lambda c: c) if os.getenv("JUIZ_COM_NOME", "").strip() == "1" else (lambda c: "Criador X")
    tarefas = [(f"{r['arq']}|{r['criador']}|{r['tema_id']}", m98._prompt(nome(r["criador"]), refs[r["criador"]][:N_REFS_JUIZ], "sem", r["roteiro"]))
               for r in _ler(ROTEIROS, {"roteiros": []})["roteiros"]
               if r.get("stage") == "done" and (r.get("roteiro") or "").strip() and f"{r['arq']}|{r['criador']}|{r['tema_id']}" not in est]
    print(f"{len(tarefas)} chamadas ao Sonnet", flush=True)
    limite = threading.Event()

    def f(t):
        k, usr = t
        if limite.is_set():
            return
        for tent in range(3):
            try:
                d = m98.sonnet(arq_sis, usr)
                with _trava:
                    est[k] = {**d, "cego": nome("") != ""} if isinstance(d, dict) else d
                    if len(est) % 25 == 0:
                        _gravar(JUIZ, est)
                return
            except Exception as e:
                if "limit" in str(e).lower():
                    limite.set()
                    print("LIMITE da conta:", str(e)[:160], flush=True)
                    return
                time.sleep(5 * (tent + 1))
        print("falhou", k, flush=True)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(f, tarefas))
    _gravar(JUIZ, est)
    print(f"fim: {len(est)} julgamentos", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checar-temas", action="store_true")
    ap.add_argument("--estimar", action="store_true")
    ap.add_argument("--pesquisa", action="store_true")
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--arq", choices=["A1", "A2", "A3"])
    ap.add_argument("--teto", type=float, default=0.8, help="teto de gasto desta arquitetura, em US$")
    ap.add_argument("--avaliar", action="store_true")
    ap.add_argument("--juiz", action="store_true")
    ap.add_argument("--condicao", choices=CONDICOES_RF + CONDICOES_EXTRA, default="padrao")
    ap.add_argument("--amostra", type=int, choices=AMOSTRAS_RF, default=1)
    ap.add_argument("--seco", action="store_true", help="teste a seco: 1 criador x 2 temas, arquivos _seco")
    a = ap.parse_args()
    if a.seco:
        global SECO, GASTO
        SECO, GASTO = True, DADOS / "gasto_rodada_final_seco.json"
    if a.gerar and a.condicao == "a3_sem_ficha" and not a.seco:  # 17/11 (N5): contador e teto próprios, US$ 2,50 no total
        global TETO_TOTAL
        GASTO, TETO_TOTAL = DADOS / "gasto_165_n5.json", 2.50
    if a.checar_temas and not checar_temas():
        return 1
    if a.estimar:
        estimar()
    if a.pesquisa:
        pesquisa()
    if a.gerar or a.juiz:
        _arquivos_rf(a.condicao, a.amostra)
    if a.gerar:
        if not a.arq:
            raise SystemExit("--gerar precisa de --arq")
        # 16/11: padrao_deepinfra vale para A1 e A3 (A1-D e A3-D); a3_transcricoes é só da A3 (N3, A3+T)
        if a.condicao in ("a3_transcricoes", "a3_sem_ficha") and a.arq != "A3":
            raise SystemExit(f"--condicao {a.condicao} é só da A3")
        if a.condicao not in ("padrao", "padrao_deepinfra", "a3_transcricoes", "a3_sem_ficha") and a.arq != "A1":
            raise SystemExit(f"--condicao {a.condicao} é só da A1")
        # as chaves de cada condição são postas aqui, e nunca herdadas do ambiente por engano
        if os.getenv("A1_SHOTS", "").strip() or os.getenv("ESCRITA_SEM_LISTA", "").strip():
            raise SystemExit("não defina A1_SHOTS nem ESCRITA_SEM_LISTA: use --condicao generico ou sem_lista")
        if a.condicao == "generico":
            os.environ["A1_SHOTS"] = "0"
        elif a.condicao == "sem_lista":
            os.environ["ESCRITA_SEM_LISTA"] = "1"
        elif a.condicao in ("a3_transcricoes", "a3_sem_ficha"):  # 16/11 (N3): o redator lê as 12 transcrições além da ficha
            os.environ["A3_TRANSCRICOES_REDATOR"] = "1"        # 17/11 (N5): sem ficha, só as transcrições (ver gerar)
        gerar(a.arq, a.teto)
    if a.avaliar:
        avaliar_rodada()
    if a.juiz:
        juiz()
    return 0


# ------------------------------------------------------------------ contas do cap. 6 (sem API)
#
# CONTAS PRÉ-REGISTRADAS (04/11/2026, escritas antes de existir qualquer roteiro da rodada final; o cap. 6 reporta
# estas contas e só estas, todas sem truncar e sem escolher depois de ver):
#   1. acerto da régua v2 por condição (A1, A2, A3, A1 sem lista, genérico), em % de roteiros atribuídos ao criador
#      pedido entre os 7; acaso = 1/7.
#   2. teto = acerto da mesma régua nos 84 vídeos lidos (12 por criador), calculado nesta execução, total e por criador.
#   3. acerto normalizado = acerto ÷ teto (Park et al., 2024), reportado como está, inclusive acima de 1.
#   4. faixa de 95% de toda medida por reamostragem dos pares criador × tema (B_RF reamostras, SEMENTE_RF); no
#      normalizado, o teto é reamostrado junto (12 lidos de cada criador, com reposição).
#   5. diferenças pareadas nos mesmos pares: A3 − A1, A3 − A2, A2 − A1, em régua, aderência, juiz e forma; nas 10
#      amostras juntas e em cada uma.
#   6. controles da A1, também pareados: A1 − genérico (aprendeu dos exemplos ou só obedeceu?) e A1 − A1 sem lista.
#   7. aderência relativa, conta do 114 (fração dos 12 lidos do criador com distância ao perfil dele maior ou igual à
#      do roteiro), resumida pela mediana; o vídeo real, deixando o próprio de fora, fica em ~0,50.
#   8. matriz de confusão das 10 amostras juntas, ao lado da matriz dos 84 lidos.
#   9. por criador: acerto, normalizado com o teto do criador, aderência, juiz, forma e cópia, com o genérico ao lado.
#  10. juiz cego: nota geral (1 a 10), por condição (08/11: sem as 5 parciais; 12 referências, nota e justificativa).
#  11. forma (pergunta na 1ª frase, "você sabia", pedido no fim, distância de tamanho) contra os nunca vistos do criador.
#  12. cópia (guarda): taxa de aceite, cobertura média, maior trecho e a lista dos reprovados.
#  13. custo, tempo, chamadas e tokens (medianas e totais), provedores que serviram, maior contexto por etapa.
#  14. n efetivo por condição e amostra, e os pares que faltam.
# Não entram: traços nunca instruídos (D3), AWAY/TOWARDS (D1), "dentro da faixa" e "entre os 2" (só no 114).

ROTULO_RF = {"padrao": None, "generico": "Genérico", "sem_lista": "A1 sem lista"}
GRUPOS_RF = ("A1", "A2", "A3", "A1 sem lista", "Genérico")
PAREADAS_RF = (("A3", "A1"), ("A3", "A2"), ("A2", "A1"))
CONTROLES_RF = (("A1", "Genérico"), ("A1", "A1 sem lista"))
# medida -> (resumo, escala): % multiplica por 100; a aderência usa a mediana, como no 114
MEDIDAS_RF = {"régua": ("media", 100), "aderencia": ("mediana", 1), "sonnet": ("media", 1),
              **{"juiz_" + p: ("media", 1) for p in JUIZ_PARCIAIS},
              "pergunta1": ("media", 100), "molde": ("media", 100), "cta": ("media", 100), "dist_tam": ("media", 1),
              "copia_ok": ("media", 100), "copia_pct": ("media", 1)}
MEDIDAS_PAREADAS = ("régua", "aderencia", "sonnet", "pergunta1", "molde", "cta", "dist_tam")


def _rng(rotulo):
    """Gerador com semente fixa e derivada do rótulo: a mesma conta dá a mesma faixa em toda execução, e as duas
    condições de uma diferença pareada usam os mesmos pares sorteados."""
    import zlib
    import numpy as np
    return np.random.default_rng([SEMENTE_RF, zlib.crc32(rotulo.encode("utf-8"))])


def _resumir(X, tipo):
    import warnings
    import numpy as np
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmedian(X, axis=1) if tipo == "mediana" else np.nanmean(X, axis=1)


def _faixa(V, tipo, escala, rotulo, W=None):
    """V: matriz pares × amostras (NaN onde falta). Sorteia linhas (pares) com reposição. Com W, devolve a diferença
    pareada V − W nos mesmos pares sorteados. Valor, faixa de 95% e n de roteiros."""
    import numpy as np
    linhas = ~np.all(np.isnan(V), axis=1)
    if W is not None:
        linhas &= ~np.all(np.isnan(W), axis=1)
    V = V[linhas]
    W = W[linhas] if W is not None else None
    if not len(V):
        return None
    f = lambda M, idx: _resumir(M[idx].reshape(len(idx), -1), tipo)
    tudo = np.arange(len(V))[None, :]
    idx = _rng(rotulo).integers(0, len(V), (B_RF, len(V)))
    pt, reps = f(V, tudo)[0], f(V, idx)
    if W is not None:
        pt, reps = pt - f(W, tudo)[0], reps - f(W, idx)
    reps = reps[~np.isnan(reps)]
    if np.isnan(pt) or not len(reps):
        return None
    return {"valor": round(float(pt) * escala, 3),
            "faixa95": [round(float(np.percentile(reps, 2.5)) * escala, 3), round(float(np.percentile(reps, 97.5)) * escala, 3)],
            "n": int(np.sum(~np.isnan(V if W is None else V + W))), "pares": int(len(V))}


def _matriz_rf(itens, pares, medida, colunas):
    import numpy as np
    pos = {p: i for i, p in enumerate(pares)}
    V = np.full((len(pares), len(colunas)), np.nan)
    for it in itens:
        v = it.get(medida)
        if v is None or it["amostra_rf"] not in colunas:
            continue
        V[pos[(it["criador"], it["tema_id"])], colunas.index(it["amostra_rf"])] = float(v)
    return V


def _teto_reps(lidos, rotulo, criadores):
    """Teto reamostrado: 12 lidos de cada criador, com reposição (estratificado), B_RF vezes."""
    import numpy as np
    rng = _rng("teto|" + rotulo)
    por = [np.array([float(d["régua"]) for d in lidos if d["criador"] == c]) for c in criadores]
    return np.mean([a[rng.integers(0, len(a), (B_RF, len(a)))].mean(axis=1) for a in por], axis=0)


def _normalizado(V, lidos, criadores, rotulo):
    import numpy as np
    linhas = ~np.all(np.isnan(V), axis=1)
    V = V[linhas]
    if not len(V):
        return None
    teto = float(np.mean([np.mean([d["régua"] for d in lidos if d["criador"] == c]) for c in criadores]))
    idx = _rng(rotulo).integers(0, len(V), (B_RF, len(V)))
    reps = _resumir(V[idx].reshape(B_RF, -1), "media") / _teto_reps(lidos, rotulo, criadores)
    reps = reps[np.isfinite(reps)]
    return {"valor": round(float(np.nanmean(V)) / teto, 3), "teto": round(100 * teto, 1),
            "faixa95": [round(float(np.percentile(reps, 2.5)), 3), round(float(np.percentile(reps, 97.5)), 3)]}


def avaliar_rodada():
    """03/11 + 04/11: avalia cada (condição, amostra) com o avaliar() de sempre e calcula as contas pré-registradas do
    cap. 6 (bloco acima), nas 10 amostras juntas e em cada uma."""
    import collections
    import numpy as np
    global RESULTADO
    por = collections.defaultdict(list)
    for cond in CONDICOES_RF:
        for n in AMOSTRAS_RF:
            _arquivos_rf(cond, n)
            if not ROTEIROS.exists():
                continue
            RESULTADO = DADOS / f"rodada_final_resultado_{cond}_a{n}{'_seco' if SECO else ''}_pt.json"
            print(f"\n== {cond}, amostra {n}")
            for it in avaliar(devolver_itens=True, com_nunca=False) or []:
                if cond != "padrao" and it["arq"] != "A1":
                    continue
                it["amostra_rf"], it["grupo"] = n, ROTULO_RF[cond] or it["arq"]
                por[it["grupo"]].append(it)
    B = _base()
    lidos = B["lidos"]
    grupos = [g for g in GRUPOS_RF if por.get(g)]
    esperados = [(c, k) for c in SETE for k in TEMAS]
    pares = sorted({(i["criador"], i["tema_id"]) for g in grupos for i in por[g]} | set(esperados))
    amostras = sorted({i["amostra_rf"] for g in grupos for i in por[g]})
    cols = {"juntas": amostras, **{f"amostra {n}": [n] for n in amostras}}
    teto = {c: round(100 * float(np.mean([d["régua"] for d in lidos if d["criador"] == c])), 1) for c in SETE}
    res = {"pre_registro": "contas fixadas em 04/11/2026, antes da rodada final (bloco de comentário acima de avaliar_rodada)",
           "parametros": {"reamostras": B_RF, "semente": SEMENTE_RF, "unidade": "par criador × tema", "acaso": round(100 * ACASO, 1)},
           "referencia_real": {
               "n_lidos": B["n_lidos"], "n_nunca_vistos": B["n_nv"],
               "teto": round(100 * float(np.mean([d["régua"] for d in lidos])), 1), "teto_por_criador": teto,
               "aderencia_lidos_mediana": round(float(np.median([d["aderencia"] for d in lidos])), 3),
               "aderencia_lidos_por_criador": {c: round(float(np.median([d["aderencia"] for d in lidos if d["criador"] == c])), 3) for c in SETE},
               "confusao": {c: dict(collections.Counter(d["régua_atribuido"] for d in lidos if d["criador"] == c)) for c in SETE},
               "forma_nunca_vistos": {c: {k: round(100 * v, 1) for k, v in B["forma_nv"][c].items()} for c in SETE},
               "controle_juiz_real": None},  # item 11 do levantamento: precisa de chamadas ao juiz; ainda não feito
           "grupos": {}, "pareadas": {}, "controles": {}}
    for g in grupos:
        L = por[g]
        r = {"n": {nome: sum(1 for i in L if i["amostra_rf"] in cs) for nome, cs in cols.items()},
             "pares_faltando": {f"amostra {n}": sorted(f"{c}|{k}" for c, k in esperados
                                                       if not any(i["amostra_rf"] == n and (i["criador"], i["tema_id"]) == (c, k) for i in L))
                                for n in amostras}}
        for nome, cs in cols.items():
            bloco = {m: _faixa(_matriz_rf(L, pares, m, cs), t, e, f"{g}|{nome}|{m}") for m, (t, e) in MEDIDAS_RF.items()}
            bloco["normalizado"] = _normalizado(_matriz_rf(L, pares, "régua", cs), lidos, SETE, f"{g}|{nome}|norm")
            r[nome] = bloco
        r["por_criador"] = {}
        for c in SETE:
            pc = [p for p in pares if p[0] == c]
            Lc = [i for i in L if i["criador"] == c]
            if not Lc:
                continue
            bc = {m: _faixa(_matriz_rf(Lc, pc, m, amostras), t, e, f"{g}|{c}|{m}") for m, (t, e) in MEDIDAS_RF.items()}
            bc["normalizado"] = _normalizado(_matriz_rf(Lc, pc, "régua", amostras), lidos, [c], f"{g}|{c}|norm")
            bc["maior_trecho_copiado"] = max(i["copia_maior"] for i in Lc)
            r["por_criador"][c] = bc
        r["confusao"] = {c: dict(collections.Counter(i["régua_atribuido"] for i in L if i["criador"] == c)) for c in SETE}
        r["copia"] = {"aceitos_pct": round(100 * float(np.mean([i["copia_ok"] for i in L])), 1),
                      "maior_trecho": max(i["copia_maior"] for i in L),
                      "reprovados": [{"criador": i["criador"], "tema": i["tema_id"], "amostra": i["amostra_rf"],
                                      "cobertura_pct": i["copia_pct"], "maior_trecho": i["copia_maior"]} for i in L if not i["copia_ok"]]}
        med = lambda k: (round(float(np.median([i[k] for i in L if i.get(k) is not None])), 4)
                         if any(i.get(k) is not None for i in L) else None)
        etapas = collections.defaultdict(list)
        for i in L:
            for et, v in (i.get("rastro") or {}).items():
                if isinstance(v, dict) and v.get("maior_contexto_tokens") is not None:
                    etapas[et].append(v["maior_contexto_tokens"])
        prov = collections.Counter()
        for i in L:
            prov.update(i.get("provedores") or {})
        r["operacional"] = {**{f"mediana_{k}": med(k) for k in ("custo_usd", "segundos", "chamadas", "tokens_prompt", "tokens_saida")},
                            "total_custo_usd": round(sum(i.get("custo_usd") or 0 for i in L), 4),
                            "total_horas": round(sum(i.get("segundos") or 0 for i in L) / 3600, 2),
                            "provedores_chamadas": dict(prov),
                            "maior_contexto_mediano_por_etapa": {et: int(np.median(v)) for et, v in etapas.items()}}
        res["grupos"][g] = r
    for destino, lista in (("pareadas", PAREADAS_RF), ("controles", CONTROLES_RF)):
        for g1, g2 in lista:
            if not (por.get(g1) and por.get(g2)):
                continue
            res[destino][f"{g1} − {g2}"] = {
                nome: {m: _faixa(_matriz_rf(por[g1], pares, m, cs), MEDIDAS_RF[m][0], MEDIDAS_RF[m][1], f"{g1}-{g2}|{nome}|{m}",
                                 W=_matriz_rf(por[g2], pares, m, cs)) for m in MEDIDAS_PAREADAS}
                for nome, cs in cols.items()}
    rf = res["referencia_real"]
    print(f"\n== rodada final ({len(amostras)} amostras) | teto {rf['teto']}% nos {rf['n_lidos']} lidos | acaso "
          f"{100 * ACASO:.1f}% | aderência dos lidos {rf['aderencia_lidos_mediana']}")
    fx = lambda f: "—" if not f else f"{f['valor']} [{f['faixa95'][0]}; {f['faixa95'][1]}]"
    for g, r in res["grupos"].items():
        j = r["juntas"]
        amos = " / ".join(fx(r[f"amostra {n}"]["régua"]) for n in amostras)
        print(f"  {g:13s} n={r['n']['juntas']:3d} régua {fx(j['régua'])} norm {fx(j['normalizado'])} aderência {fx(j['aderencia'])} "
              f"juiz {fx(j['sonnet'])} cópia ok {fx(j['copia_ok'])}\n{'':16s}por amostra: {amos}")
    for destino in ("pareadas", "controles"):
        for k, v in res[destino].items():
            print(f"  {destino[:-1]} {k:18s} régua {fx(v['juntas']['régua'])} aderência {fx(v['juntas']['aderencia'])} juiz {fx(v['juntas']['sonnet'])}")
    _gravar(DADOS / ("rodada_final_resultado_seco_pt.json" if SECO else "rodada_final_resultado_pt.json"), res)
    return res


if __name__ == "__main__":
    sys.exit(main())
