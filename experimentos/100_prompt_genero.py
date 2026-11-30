"""O prompt base trabalha contra a taxonomia? (16/10) Gerador DeepSeek; juiz Claude Sonnet 5.5 pela linha de comando claude -p.

A auditoria de 16/10 mostrou que o prompt base empurra todo roteiro para um molde de vídeo de rede social:
150 a 250 palavras para todos (só 45% dos vídeos reais cabem nisso; PauloJubilut 0%), abertura em molde
(gerados 34–61%, reais 4%), pergunta na 1ª frase (59–97% × 26%), chamada para ação no fim (21–74% × 16%),
frases curtas (10–12 palavras × 17) e humor quase ausente. São justamente dimensões da taxonomia.

Variantes de prompt (prompts/p1, p2, p3, p123; PROMPT_VERSAO), uma mudança de cada vez:
  p1    tamanho = o típico do criador (faixa do 10º ao 90º percentil dos 12 exemplos, informada no pedido)
  p2    sem o molde "Reels e Shorts"; abrir e fechar como o criador
  p3    humor, ironia, analogias, apartes e autocomentário na lista do que reproduzir
  p123  as três

Etapas (2 amostras cada; linha de base já existente onde houver):
  1  A1 nos 70 temas do piloto (7 criadores): C0a (prompt atual; 2ª amostra nova) × p1, p2, p3, p123
  2  A2 e A3 nos 32 temas das arquiteturas com a melhor variante da etapa 1 (base: A2, A2_r2, A3, A3_r2)
  3  pesquisa neutra (sem "números e ângulos surpreendentes", sem "vídeo curto") na A3, 2 amostras
  5  (17/10, item 4 do plano) A3 com p12 e SÓ a etapa de ganchos mudada (A3_GANCHO_CRIADOR=1): aberturas como as
     do criador, com a proporção de perguntas das transcrições dele. 1 amostra, roteamento livre (como o T100)
  4  candidata da A3: p12 + A3_SEM_MOLDE=1 (estrategista e redator sem "vídeo curto") + pesquisa em lista de
     fatos (dados/pesquisa_fatos_base2_pt.json), 2 amostras
Medidas: régua v2 e traços nunca instruídos (perfil só com vídeos não vistos, reserva 3), molde (tamanho
relativo ao criador, abertura em molde, pergunta na 1ª frase, chamada no fim, palavras por frase) e juiz
Sonnet (mesmo prompt do script 79, sem tag; as notas antigas da linha de base são reaproveitadas).

Uso:
  WSL, venv do projeto, .env:  GERADOR=deepseek/deepseek-v4.1-flash PROMPT_VERSAO=p1 .venv/bin/python
                               experimentos/100_prompt_genero.py --gerar e1 --variante p1 --amostra 1
  WSL, venv de experimentos:   COM_RESERVA3=1 python experimentos/100_prompt_genero.py --avaliar
  Windows:                     python experimentos/100_prompt_genero.py --juiz
Saída: dados/prompt_genero_roteiros_pt.json, prompt_genero_juiz_pt.json, prompt_genero_resultado_pt.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import statistics as st
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("OUTPUT_LANGUAGE", "pt")
AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
sys.path.insert(0, str(RAIZ))
ROTEIROS = DADOS / "prompt_genero_roteiros_pt.json"
JUIZ = DADOS / "prompt_genero_juiz_pt.json"
RESULTADO = DADOS / "prompt_genero_resultado_pt.json"
PESQ_NEUTRA = DADOS / "pesquisa_neutra_base2_pt.json"
GASTO = DADOS / "gasto_rodada_1610_prompt_genero.json"
TETO_TOTAL = 2.5
_trava = threading.Lock()

PROMPT_PESQ_NEUTRA = ("Escreva um relatório de pesquisa em português sobre '{tema}', com os fatos principais e "
                      "explicações claras, em markdown, para servir de base a um roteiro. Não escreva ganchos nem roteiro.")


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _gravar_gasto(chave, v):
    with _trava:
        g = _ler(GASTO, {})
        g[chave] = round(g.get(chave, 0.0) + v, 6)
        GASTO.write_text(json.dumps(g, indent=1), encoding="utf-8")
        return sum(x for x in g.values() if isinstance(x, (int, float)))


def tamanho_tipico(criador):
    """Faixa do 10º ao 90º percentil e mediana do tamanho dos 12 exemplos (os mesmos números do cartão)."""
    from core import corpus
    n = sorted(len(t.split()) for t in corpus.transcripts(criador))
    q = lambda p: n[min(len(n) - 1, int(round(p * (len(n) - 1))))]
    return (f"Tamanho típico dos vídeos de {criador}: de {q(.1)} a {q(.9)} palavras (mediana {int(st.median(n))}). "
            f"Escreva perto desse tamanho.\n\n")


# ------------------------------------------------------------------ geração

def gerar(etapa, variante, amostra, teto):
    from core import config
    if "/" not in config.MODEL:
        raise SystemExit("defina GERADOR=deepseek/deepseek-v4.1-flash")
    if etapa == "e4" and not os.getenv("A3_SEM_MOLDE"):
        raise SystemExit("etapa 4: rode com A3_SEM_MOLDE=1")
    if etapa == "e5" and not os.getenv("A3_GANCHO_CRIADOR"):
        raise SystemExit("etapa 5: rode com A3_GANCHO_CRIADOR=1")
    if variante.startswith("p") and config.PROMPT_VERSAO != variante.split("_")[0]:
        raise SystemExit(f"rode com PROMPT_VERSAO={variante.split('_')[0]}")
    if not variante.startswith("p") and config.PROMPT_VERSAO != "v2":
        raise SystemExit("linha de base: rode sem PROMPT_VERSAO")
    m58 = _mod("m58", "58_rodada_v3.py")
    from agents import a1_fewshot, a2_react, a3_supervisor as a3
    from core.prompting import language_name
    from core.session import Session
    from langgraph.types import Command
    # Desde 17/10 o próprio sistema põe o tamanho no pedido (core/prompting.guia_criador) quando
    # PROMPT_VERSAO é p1, p12 ou p123; o script não repete.
    com_tamanho = False
    est = _ler(ROTEIROS, {"roteiros": []})
    grupo = f"{etapa}:{variante}:r{amostra}"
    feitos = {(r["grupo"], r["criador"], r["video"]) for r in est["roteiros"]}
    if etapa == "e1":
        temas = [(r["criador"], r["tema_de"].split(":", 1)[1], r["tema"], "", r["tema_de"])
                 for r in _ler(DADOS / "piloto_tags_roteiros_deepseek_pt.json", {"roteiros": []})["roteiros"]
                 if r["condicao"] == "piloto_C0a" and r.get("stage") == "done"]
        arq = "A1"
    else:
        base = _ler(DADOS / "base2_roteiros_deepseek_pt.json", {})
        neutra = _ler(PESQ_NEUTRA, {}) if etapa == "e3" else _ler(DADOS / "pesquisa_fatos_base2_pt.json", {}) if etapa == "e4" else {}
        temas = [(ch.split(":", 1)[0], ch.split(":", 1)[1], t["tema"], neutra.get(ch, t["pesquisa"]), ch) for ch, t in base["temas"].items()]
        arq = variante.split("_")[-1]  # ex.: p123_A3, base_A3
    tarefas = [t for t in temas if (grupo, t[0], t[1]) not in feitos]
    print(f"{grupo}: {len(tarefas)} roteiros", flush=True)
    parar, etapa_usd = threading.Event(), [0.0]

    def um(t):
        criador, video, tema, pesquisa, tema_de = t
        if parar.is_set():
            return
        extra = tamanho_tipico(criador) if com_tamanho else ""
        t0 = time.time()
        try:
            if arq == "A1":
                s = Session(architecture="A1", language="pt", topic=tema)
                texto = a1_fewshot.generate_script(s, tema, criador, examples_note=extra)
            elif arq == "A2":
                s = Session(architecture="A2", language="pt", topic=tema)
                s.style_extra = extra.strip()
                a2_react._init_messages(s)
                s.messages.append({"role": "user", "content": (
                    f"ETAPA 1 — SÓ PESQUISA. Tema: '{tema}'. Use tavily_search quantas vezes precisar e apresente o "
                    f"relatório final em markdown, com os links das fontes, em {language_name()}. Não liste criadores e "
                    f"não escreva ganchos nem roteiro. Pare depois do relatório.")})
                s.research_report = pesquisa
                s.messages.append({"role": "assistant", "content": pesquisa})
                a2_react.step_confirm_research(s, None)
                a2_react.step_pick_creator(s, criador)
                a2_react.step_hooks(s)
                texto = a2_react.step_write(s, 1)
            else:
                s = Session(architecture="A3", language="pt", topic=tema)
                s.research_report, s.stage, s.style_extra = pesquisa, "research_confirmed", extra.strip()
                grafo = a3.construir(s, com_estilo=True)
                cfg = {"configurable": {"thread_id": s.session_id}, "recursion_limit": 60}
                e = grafo.invoke({"proximo": ""}, config=cfg)
                while "__interrupt__" in e:
                    p = e["__interrupt__"][0].value
                    e = grafo.invoke(Command(resume=criador if p.get("checkpoint") == "criador" else ("1" if p.get("checkpoint") == "gancho" else "")), config=cfg)
                texto = s.final_script
        except Exception as ex:
            print(f"  FALHOU {grupo} {criador} {video}: {type(ex).__name__}: {ex}"[:200], flush=True)
            return
        m = s.metrics
        c = m.cost_usd
        reg = {"grupo": grupo, "etapa": etapa, "variante": variante, "amostra": amostra, "arq": arq, "criador": criador,
               "video": video, "tema": tema, "tema_de": tema_de, "roteiro": texto, "segundos": round(time.time() - t0, 1),
               "chamadas": m.n_llm_calls, "tokens_prompt": m.prompt_tokens, "tokens_saida": m.completion_tokens,
               "custo_usd": c, "stage": s.stage}
        with _trava:
            est["roteiros"].append(reg)
            ROTEIROS.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
        etapa_usd[0] += c
        if _gravar_gasto("deepseek_usd", c) >= TETO_TOTAL or etapa_usd[0] >= teto:
            parar.set()
            print("  TETO ATINGIDO", flush=True)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(um, tarefas))
    print(f"fim {grupo} | US$ {etapa_usd[0]:.4f} | total {_ler(GASTO, {}).get('deepseek_usd', 0):.4f}", flush=True)


def pesquisa_neutra():
    from core.llm import chat
    from core.session import Session
    m58 = _mod("m58", "58_rodada_v3.py")
    base = _ler(DADOS / "base2_roteiros_deepseek_pt.json", {})
    out = _ler(PESQ_NEUTRA, {})

    def um(item):
        ch, t = item
        s = Session(architecture="A1", language="pt", topic="")
        r = chat([{"role": "user", "content": PROMPT_PESQ_NEUTRA.format(tema=t["tema"])}], None, s.metrics)
        with _trava:
            out[ch] = (r.get("content") or "").strip()
            PESQ_NEUTRA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        _gravar_gasto("deepseek_usd", s.metrics.cost_usd)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(um, [x for x in base["temas"].items() if x[0] not in out]))
    print(f"pesquisa neutra: {len(out)} temas", flush=True)


# ------------------------------------------------------------------ avaliação (sem API)

MOLDE = re.compile(r"^\W*(voc[eê] sabia|voc[eê] j[aá] (parou|imaginou|se perguntou|ouviu)|j[aá] (parou|imaginou)|imagina (s[oó] )?|e se eu te disser)", re.I)
# 02/11 (D7, P50): a regra corrigida de core/prompting.py (PEDIDO_FIM_CORRIGIDA), copiada para a medida não depender
# do core. A medida usa sempre a corrigida, inclusive para reavaliar condições geradas com a regra antiga.
CTA = re.compile(
    r"(?<!\w)(coment[aáeo]|siga(?!\w)|segue (a gente|o canal|a p[aá]gina|o perfil|a[ií])|seguir (o|a) |"
    r"inscrev|compartilh|marca (a[ií] |nos |algu[eé]m)|curt[ei]|curta (esse|este|o|a[ií])|at[eé] a pr[oó]xima|link|"
    r"salva (esse|este|o v[ií]deo|a[ií])|manda (esse|este|o) v[ií]deo|envi[ae] (esse|este|o v[ií]deo|tamb[eé]m|pra|para)|"
    r"(deixa|d[aá]) (o seu |seu |um )?(like|joinha)|v[ií]deo completo|assist(e|a|ir) l[aá]|l[aá] no site|tchau)", re.I)


def _forma(t):
    # 24/10: tira o markdown antes de cortar as frases. A A3 às vezes escreve a 1ª frase em negrito ("**Por que...?**"),
    # e a frase passava a terminar em "**", não em "?": a pergunta na abertura da A3 aparecia como 23% quando era 46%.
    # Vídeos reais, A1 e A2 não usam markdown e não mudam.
    t = re.sub(r"\*+|`+|^\s*#+\s*", "", t, flags=re.M)
    fs = [f for f in re.split(r"(?<=[.!?])\s+", t.strip()) if f.strip()]
    ws = t.split()
    return {"pal": len(ws), "molde": float(bool(fs and MOLDE.search(fs[0]))), "pergunta1": float(bool(fs and fs[0].rstrip().endswith("?"))),
            "cta": float(bool(CTA.search(" ".join(fs[-2:])))), "pal_frase": len(ws) / max(len(fs), 1)}


def itens_avaliados():
    """Linhas de base existentes + roteiros novos, com o grupo de comparação."""
    out = []
    for r in _ler(DADOS / "piloto_tags_roteiros_deepseek_pt.json", {"roteiros": []})["roteiros"]:
        if r["condicao"] == "piloto_C0a" and r.get("stage") == "done":
            out.append({"grupo": "e1:base:r1", "criador": r["criador"], "video": r["tema_de"].split(":", 1)[1], "texto": r["roteiro_limpo"],
                        "jk": f"ds|C0a|{r['criador']}|{r['video']}"})
    for r in _ler(DADOS / "base2_roteiros_deepseek_pt.json", {"roteiros": []})["roteiros"]:
        if r.get("stage") == "done" and r["arquitetura"] in ("A2", "A3"):
            out.append({"grupo": f"e2:base_{r['arquitetura']}:r1", "criador": r["criador"], "video": r["video"], "texto": r["roteiro"],
                        "jk": f"ds|{r['arquitetura']}|{r['criador']}|{r['video']}"})
    for r in _ler(DADOS / "variantes_base2_deepseek_pt.json", {"roteiros": []})["roteiros"]:
        if r.get("stage") == "done" and r["variante"] in ("A2_r2", "A3_r2"):
            out.append({"grupo": f"e2:base_{r['variante'][:2]}:r2", "criador": r["criador"], "video": r["video"], "texto": r["roteiro"],
                        "jk": f"ds|{r['variante'][:2]}|{r['criador']}|{r['video']}", "novo_juiz": True})
    for r in _ler(ROTEIROS, {"roteiros": []})["roteiros"]:
        if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
            ref = "C0a" if r["arq"] == "A1" else r["arq"]
            out.append({"grupo": r["grupo"], "criador": r["criador"], "video": r["video"], "texto": r["roteiro"],
                        "jk": f"ds|{ref}|{r['criador']}|{r['video']}", "novo_juiz": True})
    return out


def avaliar():
    import numpy as np
    m93 = _mod("m93", "93_regua_roteiro_revisao.py")
    ex = _mod("ext", "extrator_deterministico.py")
    SETE, IDX = m93.SETE, m93.IDX
    rng = np.random.default_rng(1610)
    FAM, REGUAS = m93.familias(ex)
    rs = {"régua": REGUAS["v2 completa (palavras + letras + ritmo + marcas de fala)"],
          "nunca instruídos": REGUAS["selados + letras mascaradas (nunca instruídos)"]}
    reais = []
    for arq, part in (("transcriptions.json", "visto"), ("holdout.json", "nv"), ("reserva2.json", "nv"), ("reserva3.json", "nv")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            for v in vs:
                if c in SETE and v["transcription"].strip():
                    reais.append({"criador": c, "video": v["video"], "part": part, "texto": v["transcription"].strip()})
    prep = lambda d: {**d, "F": ex.extrair(d["texto"]), "ws": ex.norm(d["texto"]).split()}
    reais = [prep(d) for d in reais]
    nv, vis = [d for d in reais if d["part"] == "nv"], [d for d in reais if d["part"] == "visto"]
    fams = sorted(set(rs["régua"]) | set(rs["nunca instruídos"]))
    aj, y = m93.ajustar(FAM, fams, nv)
    escala = {}
    for f in fams:
        mm = rs["régua"].get(f) or rs["nunca instruídos"].get(f)
        t, z, ztr = aj[f]
        D = m93.distancias(mm, ztr, y, z(np.vstack([t(d) for d in vis])))
        escala[f] = float(np.median([D[i, IDX[d["criador"]]] for i, d in enumerate(vis)]))
    tam_real = {c: st.median(len(d["ws"]) for d in reais if d["criador"] == c) for c in SETE}
    forma_real = {c: {k: st.mean(_forma(d["texto"])[k] for d in reais if d["criador"] == c) for k in ("molde", "pergunta1", "cta", "pal_frase")} for c in SETE}
    juiz = {**_ler(DADOS / "juiz_gerador_deepseek_pt.json", {}), **_ler(JUIZ, {})}
    itens, cache = itens_avaliados(), {}
    for it in itens:
        d = prep({"texto": it["texto"]})
        if it["video"] not in cache:
            cache[it["video"]] = m93.ajustar(FAM, fams, [x for x in nv if x["video"] != it["video"]])
        a, yt = cache[it["video"]]
        for nome, r in rs.items():
            it[nome] = SETE[int(np.argmin(m93.dist_regua(a, yt, r, escala, [d])[0]))] == it["criador"]
        fo = _forma(it["texto"])
        it.update({k: fo[k] for k in ("molde", "pergunta1", "cta")})
        it["tam_rel"] = fo["pal"] / tam_real[it["criador"]]
        it["dist_tam"] = abs(np.log(it["tam_rel"]))
        it["frase_rel"] = fo["pal_frase"] / forma_real[it["criador"]]["pal_frase"]
        chave = (f"novo|{it['grupo']}|{it['criador']}|{it['video']}" if it.get("novo_juiz") else f"sonnet|sem|{it['jk']}")
        j = juiz.get(chave)
        it["sonnet"] = float(j["nota_geral"]) if j and j.get("nota_geral") is not None else None
    grupos = sorted({i["grupo"] for i in itens})
    res = {"forma_real_media": {k: round(st.mean(forma_real[c][k] for c in SETE), 3) for k in ("molde", "pergunta1", "cta", "pal_frase")}, "grupos": {}, "pares": {}}
    medidas = ["régua", "nunca instruídos", "sonnet", "molde", "pergunta1", "cta", "dist_tam", "frase_rel"]
    for g in grupos:
        L = [i for i in itens if i["grupo"] == g]
        res["grupos"][g] = {"n": len(L), **{m: round(float(np.mean([float(i[m]) for i in L if i.get(m) is not None])), 3) if any(i.get(m) is not None for i in L) else None for m in medidas}}
    print("== por grupo (régua e nunca instr.: acerto; molde/pergunta1/cta: proporção; dist_tam: |log(tam/criador)|, 0 = igual)")
    print(f"   vídeo real: molde {res['forma_real_media']['molde']:.2f} pergunta1 {res['forma_real_media']['pergunta1']:.2f} cta {res['forma_real_media']['cta']:.2f}")
    for g, v in res["grupos"].items():
        print(f"  {g:20s} n={v['n']:3d} " + " ".join(f"{m}={v[m] if v[m] is None else round(v[m], 2)}" for m in medidas), flush=True)
    # comparação pareada por tema, 2 amostras de cada lado
    def lado(prefixo):
        return [g for g in grupos if g.rsplit(":", 1)[0] == prefixo]
    comps = [("e1:base", f"e1:{v}") for v in ("p1", "p2", "p3", "p123")]
    comps += [(f"e2:base_{a}", f"e2:{v}") for a in ("A2", "A3") for v in sorted({g.split(":")[1] for g in grupos if g.startswith("e2:p") and g.split(":")[1].endswith(a)})]
    comps += [("e2:base_A3", f"e3:{v}") for v in sorted({g.split(":")[1] for g in grupos if g.startswith("e3:")})]
    comps += [(b, f"e4:{v}") for v in sorted({g.split(":")[1] for g in grupos if g.startswith("e4:")}) for b in ("e2:base_A3", "e2:p12_A3")]
    comps += [(b, f"e5:{v}") for v in sorted({g.split(":")[1] for g in grupos if g.startswith("e5:")}) for b in ("e2:base_A3", "e2:p12_A3")]
    print("\n== pareado pelo tema, média das amostras de cada lado (pontos ou nota; [faixa 95%])")
    for a, b in comps:
        ga, gb = lado(a), lado(b)
        if not ga or not gb:
            continue
        out = {}
        for m in ("régua", "nunca instruídos", "sonnet", "molde", "cta", "dist_tam"):
            ka = {}
            for i in itens:
                if i["grupo"] in ga and i.get(m) is not None:
                    ka.setdefault((i["criador"], i["video"]), []).append(float(i[m]))
            kb = {}
            for i in itens:
                if i["grupo"] in gb and i.get(m) is not None:
                    kb.setdefault((i["criador"], i["video"]), []).append(float(i[m]))
            ks = sorted(set(ka) & set(kb))
            if not ks:
                continue
            d = np.array([np.mean(kb[k]) - np.mean(ka[k]) for k in ks])
            boot = d[rng.integers(0, len(d), (2000, len(d)))].mean(axis=1)
            f = 1 if m in ("sonnet", "dist_tam") else 100
            out[m] = {"dif": round(f * float(d.mean()), 2), "faixa95": [round(f * float(np.percentile(boot, 2.5)), 2), round(f * float(np.percentile(boot, 97.5)), 2)], "temas": len(ks)}
        res["pares"][f"{a} → {b}"] = out
        print(f"  {a:12s} → {b:14s} " + "  ".join(f"{m}: {v['dif']:+.2f} [{v['faixa95'][0]:+.2f}, {v['faixa95'][1]:+.2f}]" for m, v in out.items()), flush=True)
    RESULTADO.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ juiz (Windows)

def juiz():
    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m98.VAZIA.mkdir(exist_ok=True)
    sis = m98.SIS_SIM + (" Responda só em JSON: {\"abertura\": 1-5, \"ritmo\": 1-5, \"tratamento_publico\": 1-5, "
                         "\"expressoes\": 1-5, \"estrutura\": 1-5, \"nota_geral\": 1-10, \"justificativa\": \"uma frase\"}.")
    arq_sis = m98.VAZIA / "sis_padrao.txt"
    arq_sis.write_text(sis, encoding="utf-8")
    textos = _ler(DADOS / "textos_juiz_deepseek_pt.json", {})
    est = _ler(JUIZ, {})
    tarefas = []
    for it in itens_avaliados():
        if not it.get("novo_juiz"):
            continue
        k = f"novo|{it['grupo']}|{it['criador']}|{it['video']}"
        t = textos.get(it["jk"])
        if k in est or not t or len(t["refs"]) < 3:
            continue
        tarefas.append((k, m98._prompt(it["criador"], t["refs"], "sem", it["texto"])))
    ordem = lambda k: (0 if k.startswith("novo|e5") else 1 if k.startswith("novo|e4") else 2, k)
    tarefas.sort(key=lambda t: ordem(t[0]))
    print(f"{len(tarefas)} chamadas ao Sonnet", flush=True)
    feitas, limite = [0], threading.Event()

    def f(t):
        k, usr = t
        if limite.is_set():
            return
        for tent in range(3):
            try:
                d = m98.sonnet(arq_sis, usr)
                with _trava:
                    est[k] = d
                    feitas[0] += 1
                    if feitas[0] % 25 == 0:
                        JUIZ.write_text(json.dumps(est, ensure_ascii=False), encoding="utf-8")
                        print(f"  {feitas[0]}/{len(tarefas)}", flush=True)
                return
            except Exception as e:
                if "limit" in str(e).lower():
                    if not limite.is_set():
                        print("LIMITE da conta:", str(e)[:160], flush=True)
                    limite.set()
                    return
                time.sleep(5 * (tent + 1))
        print("falhou", k, flush=True)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(f, tarefas))
    JUIZ.write_text(json.dumps(est, ensure_ascii=False), encoding="utf-8")
    print(f"fim: {len(est)} julgamentos novos | Sonnet (preço de tabela) US$ {_ler(m98.GASTO, {}).get('sonnet_preco_tabela_usd', 0):.2f}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gerar", choices=["e1", "e2", "e3", "e4", "e5"])
    ap.add_argument("--variante", default="")
    ap.add_argument("--amostra", type=int, default=1)
    ap.add_argument("--teto", type=float, default=0.30)
    ap.add_argument("--pesquisa-neutra", action="store_true")
    ap.add_argument("--avaliar", action="store_true")
    ap.add_argument("--juiz", action="store_true")
    a = ap.parse_args()
    if a.pesquisa_neutra:
        pesquisa_neutra()
    if a.gerar:
        gerar(a.gerar, a.variante, a.amostra, a.teto)
    if a.avaliar:
        avaliar()
    if a.juiz:
        juiz()
    return 0


if __name__ == "__main__":
    sys.exit(main())
