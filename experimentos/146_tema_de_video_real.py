"""12/11 (reunião de 11/11, item 10 da revisão interna, P11): roteiro com o tema de um vídeo real do criador.

Pergunta: quando o tema é o assunto de um vídeo que o criador gravou de verdade, o roteiro gerado fica tão perto do
perfil do criador quanto o vídeo original? É a única comparação direta "gerado × original" do trabalho.

Desenho (fixado antes de gerar):
  - 7 criadores × 3 vídeos da REFERÊNCIA (os "nunca vistos" pelo gerador). Regra de escolha, sem olhar o conteúdo:
    os 3 últimos vídeos de cada criador na ordem holdout + reserva 2 + reserva 3 (todos caem na reserva 3; no Manual
    do Mundo, que tem 14 vídeos, o primeiro dos três é o 12º da lista e por isso é uma das 12 referências do juiz).
  - O tema de cada roteiro é o assunto do vídeo original, numa linha neutra escrita a partir da transcrição, sem citar
    o criador, sem pergunta e sem gancho (mesma forma dos temas da rodada final: assunto com ângulo).
  - A1, A2 e A3 na configuração da rodada final (101_rodada_final.py: GERADOR=deepseek/deepseek-v4.1-flash,
    PROMPT_VERSAO=p12, GEN_TEMPERATURE=0.7, provedor Morph), até 3 amostras se o gasto couber (63 roteiros por
    amostra). A pesquisa é congelada por tema, feita uma vez pelo pesquisador do 101 (função pesquisa), a mesma para
    A2 e A3; a A1 não pesquisa, como na rodada final.
  - A ficha de estilo da A3 vai ao registro de cada roteiro (campo "ficha"): o 101 já lê session.style_notes depois
    da geração, sem mudar o comportamento da arquitetura (o mesmo campo existe nos 420 roteiros da A3 da rodada final).
Avaliação (sem API):
  - régua v2 (as 4 famílias, escala = mediana nos 84 lidos, como no 135 e no 136) com o perfil refeito SEM o vídeo
    original (103 vídeos de referência). O original é medido contra esse perfil (deixa-um-de-fora) e os roteiros do
    mesmo tema também;
  - distância normalizada ao perfil do próprio criador: gerado − original, pareado por tema (média das amostras);
    acerto e posição (1 a 7) do original e dos gerados; faixa de 95% reamostrando os 7 criadores;
  - cópia: winnowing do 138 (k = 5 palavras, janela 4, contenção) do gerado contra o original, contra os outros dois
    originais do mesmo criador (base de coincidência) e contra a pesquisa; a pesquisa contra o original;
  - régua "só assunto" (119) nos gerados de tema real e nos da rodada final (tema neutro, amostras 1 a 3), para
    mostrar quanto do acerto o assunto sozinho carrega quando o tema é do próprio criador.
Ressalva de desenho: tema próprio mistura assunto com estilo (script 119: o tema do próprio criador valia cerca de 10
pontos de régua). O acerto aqui NÃO é comparável ao da rodada final; o que se compara é gerado × original no mesmo tema.

Uso (WSL, venv do projeto):
  GERADOR=deepseek/deepseek-v4.1-flash PROMPT_VERSAO=p12 GEN_TEMPERATURE=0.7 OUTPUT_LANGUAGE=pt LANGSMITH_TRACING=false \\
      LANGCHAIN_TRACING_V2=false .venv/bin/python experimentos/146_tema_de_video_real.py --checar-outubro --estimar
  ... --pesquisa
  ... --gerar --amostras 1 2 3
  COM_RESERVA3=1 ... --avaliar
Saídas: dados/146_pesquisa_temas_reais_pt.json, dados/146_roteiros/{criador}_a{n}.json (um por criador e amostra,
porque o 101 deduplica por arquitetura × criador × tema), dados/146_tema_de_video_real_pt.json (desenho, roteiros com
ficha, avaliação), dados/gasto_146_147.json (gasto do 146 e do 147, teto de US$ 1,20 para os dois juntos).
"""
from __future__ import annotations

import argparse
import collections
import difflib
import hashlib
import importlib.util
import json
import os
import pathlib
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DD = EXP / "dados"
CORP = RAIZ / "corpus" / "pt"
sys.path.insert(0, str(RAIZ))

SAIDA = DD / "146_tema_de_video_real_pt.json"
PESQ = DD / "146_pesquisa_temas_reais_pt.json"
DIR_ROT = DD / "146_roteiros"
GASTO = DD / "gasto_146_147.json"
TETO_TOTAL = 1.20      # US$, autorizado para o 146 e o 147 juntos
TETO_PARADA = 1.12     # o 101 só confere o teto depois de cada roteiro; a margem cobre as chamadas em andamento
RESERVA_147 = 0.45     # US$ guardados para o 147 (126 roteiros da A3 × ~US$ 0,0033, com folga)
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
LOCK = threading.Lock()

# tema_id -> (criador, vídeo original, tema). Linhas escritas a partir da transcrição, sem nome de criador.
TEMAS_REAIS = {
    "ctd_satelites": ("CienciaTodoDia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "ctd_superficie_sol": ("CienciaTodoDia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "ctd_lua_mineral": ("CienciaTodoDia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "pj_agua_esgoto": ("PauloJubilut", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "pj_turismo_favela": ("PauloJubilut", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "pj_chagas": ("PauloJubilut", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "mdm_avos": ("ManualDoMundo", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "mdm_espelho": ("ManualDoMundo", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "mdm_taca": ("ManualDoMundo", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "dv_folego": ("DrauzioVarella", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "dv_postura": ("DrauzioVarella", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "dv_flexibilidade": ("DrauzioVarella", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "vs_curiosidades": ("VoceSabia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "vs_ilusoes": ("VoceSabia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "vs_asteroide": ("VoceSabia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "nerd_africa_sul": ("Nerdologia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "nerd_magico_oz": ("Nerdologia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "nerd_familia_moore": ("Nerdologia", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "atila_alfabeto": ("AtilaIamarino", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "atila_plastico": ("AtilaIamarino", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
    "atila_faca_hashi": ("AtilaIamarino", "<id do vídeo omitido>.m4a", "<descrição do tema do vídeo omitida>"),
}
# campos de configuração gravados pelo 101 em cada roteiro; têm de ser iguais aos da rodada final
CHAVES_CONFIG = ("prompt", "temperatura", "raciocinio", "formato", "forma_numeros", "a1_tipicos", "marcas_alvo",
                 "sem_nao_e", "escrita_sem_lista", "corpus_root", "pedido_fim_regra", "sem_tamanho", "regra_forma",
                 "a3_ficha_numeros", "a3_regra_proporcoes")
PROIBIDAS = ("ESCRITA_SEM_LISTA", "A1_SHOTS", "A1_EXEMPLOS", "A1_SORTEIO", "PEDIDO_FIM_REGRA", "PROMPT_FORMATO",
             "SEM_NAO_E", "MARCAS_ALVO", "SELADOS_NO_PEDIDO", "GUIA_VOZ", "TEMPERATURA_TESTE", "JUIZ_COM_NOME",
             "SEM_TAMANHO", "FORMA_NUMEROS", "A3_FICHA_COM_NUMEROS", "REGRA_FORMA", "A3_REGRA_PROPORCOES",
             "GEN_RACIOCINIO", "A3_MOLDE", "A3_SEM_MOLDE", "A3_REDATOR_SEM_MOLDE", "A3_TRANSCRICOES_REDATOR",
             "A3_GANCHO_CRIADOR", "CORPUS_ROOT")


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def ler(p, padrao=None):
    p = pathlib.Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def gravar(p, d):
    pathlib.Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def gasto_total():
    g = ler(GASTO, {})
    return sum(v for v in g.values() if isinstance(v, (int, float)))


# ------------------------------------------------------------------ sem API
def escolher():
    """A regra de escolha: os 3 últimos vídeos de referência de cada criador. Confere que a tabela acima segue a regra."""
    refs = collections.defaultdict(list)
    for arq in ("holdout", "reserva2", "reserva3"):
        for c, vs in ler(CORP / f"{arq}.json").items():
            refs[c] += [(arq, v["video"]) for v in vs if v["transcription"].strip()]
    esperado = {(c, v): (arq, i) for c in SETE for i, (arq, v) in enumerate(refs[c]) if i >= len(refs[c]) - 3}
    tabela = {(c, v) for c, v, _ in TEMAS_REAIS.values()}
    if tabela != set(esperado):
        raise SystemExit(f"a tabela de temas não segue a regra: {sorted(tabela ^ set(esperado))}")
    return {k: {"criador": c, "video": v, "particao": esperado[(c, v)][0], "posicao_na_referencia": esperado[(c, v)][1] + 1,
                "referencia_do_juiz": esperado[(c, v)][1] < 12, "tema": t} for k, (c, v, t) in TEMAS_REAIS.items()}


def checar_outubro():
    """Os roteiros de outubro com tema de vídeo real servem? Descreve o que eles são, sem API."""
    out = {}
    b2 = ler(DD / "base2_roteiros_deepseek_pt.json", {"roteiros": []})["roteiros"]
    pg = [r for r in ler(DD / "prompt_genero_roteiros_pt.json", {"roteiros": []})["roteiros"] if r.get("grupo", "").startswith("e2:p12_")]
    part = {}
    for arq in ("transcriptions", "holdout", "reserva2", "reserva3"):
        for c, vs in ler(CORP / f"{arq}.json").items():
            for v in vs:
                part[(c, v["video"])] = arq
    rf = ler(DD / "rodada_final_roteiros_padrao_a1_pt.json")["roteiros"][0]
    for nome, L in (("base2 (05/10, script 67)", b2), ("prompt p12, grupo e2 (16-17/10, script 100)", pg)):
        out[nome] = {"roteiros": len(L),
                     "arquiteturas": dict(collections.Counter(r.get("arquitetura") or r.get("arq") for r in L)),
                     "criadores": sorted({r["criador"] for r in L}),
                     "videos_tema": len({(r["criador"], r["video"]) for r in L}),
                     "particao_dos_videos_tema": dict(collections.Counter(part.get(cv, "?") for cv in {(r["criador"], r["video"]) for r in L})),
                     "versao_prompt": sorted({str(r.get("versao_prompts") or r.get("variante") or r.get("grupo")) for r in L})[:6],
                     "temperatura_gravada": sorted({str(r.get("temperatura")) for r in L}),
                     "ficha_gravada": sum(bool(r.get("ficha")) for r in L)}
    out["rodada_final_para_comparar"] = {k: rf.get(k) for k in CHAVES_CONFIG}
    out["veredito"] = (
        "Não servem como resposta ao item 10: (1) só 4 dos 7 criadores (CienciaTodoDia, DrauzioVarella, ManualDoMundo, "
        "VoceSabia); (2) a base2 usa os prompts v2, anteriores ao p12, e o grupo e2 do 100 tem só A2 e A3, sem a A1; "
        "(3) nenhum dos dois grava temperatura, e os dois são anteriores às regras de 02/11 (D6, D7: regra da metade e "
        "pedido no fim corrigido) e à retranscrição do corpus em mp3 de 03/11, então nem o gerador nem as referências "
        "são os da rodada final; (4) nenhum guarda a ficha de estilo da A3; (5) os vídeos-tema são do holdout e da "
        "reserva 2, que entraram na escolha das famílias da régua em 15/10.")
    return out


def estimar(n_amostras):
    rs = []
    for k in range(1, 11):
        rs += ler(DD / f"rodada_final_roteiros_padrao_a{k}_pt.json")["roteiros"]
    med = {a: sum(r["custo_usd"] for r in rs if r["arq"] == a) / max(1, sum(r["arq"] == a for r in rs)) for a in ("A1", "A2", "A3")}
    pesq = 0.08 / 6  # gasto_rodada_final.json: US$ 0,080 de pesquisa; conta pessimista (como se fossem só os 6 temas)
    ger = len(TEMAS_REAIS) * sum(med.values())
    return {"custo_medio_por_roteiro_rodada_final": {a: round(v, 6) for a, v in med.items()},
            "pesquisa_21_temas_pessimista": round(21 * pesq, 3), "geracao_por_amostra": round(ger, 3),
            f"total_{n_amostras}_amostras": round(21 * pesq + n_amostras * ger, 3),
            "reserva_147": RESERVA_147, "teto": TETO_TOTAL, "gasto_atual": round(gasto_total(), 4)}


# ------------------------------------------------------------------ geração (OpenRouter)
def conferir_ambiente():
    for k in PROIBIDAS:
        if os.getenv(k, "").strip():
            raise SystemExit(f"{k} precisa ficar vazio: a configuração tem de ser a da rodada final")
    if os.getenv("OPENROUTER_PROVEDOR", "morph").strip().lower() != "morph":
        raise SystemExit("provedor fixo: morph (padrão do core/config.py)")
    if os.getenv("LANGSMITH_TRACING", "").lower() != "false":
        raise SystemExit("defina LANGSMITH_TRACING=false")


def config_atual():
    """Os mesmos campos que o 101 grava em cada roteiro, lidos da configuração deste processo."""
    from core import config
    return {"prompt": config.PROMPT_VERSAO, "temperatura": config.GEN_TEMPERATURE, "raciocinio": config.GEN_RACIOCINIO_MODO,
            "formato": config.PROMPT_FORMATO, "forma_numeros": sorted(config.FORMA_NUMEROS), "a1_tipicos": config.A1_TIPICOS,
            "marcas_alvo": config.MARCAS_ALVO_MODO, "sem_nao_e": config.SEM_NAO_E,
            "escrita_sem_lista": os.getenv("ESCRITA_SEM_LISTA", "").strip() == "1", "corpus_root": config.CORPUS_ROOT,
            "pedido_fim_regra": os.getenv("PEDIDO_FIM_REGRA", "").strip() or "corrigida",
            "sem_tamanho": os.getenv("SEM_TAMANHO", "").strip() == "1", "regra_forma": os.getenv("REGRA_FORMA", "").strip() or "metade",
            "a3_ficha_numeros": os.getenv("A3_FICHA_COM_NUMEROS", "1").strip() != "0",
            "a3_regra_proporcoes": os.getenv("A3_REGRA_PROPORCOES", "").strip() == "1"}


def conferir_config():
    conferir_ambiente()
    rf = ler(DD / "rodada_final_roteiros_padrao_a1_pt.json")["roteiros"][0]
    atual = config_atual()
    dif = {k: (atual[k], rf.get(k)) for k in CHAVES_CONFIG if atual[k] != rf.get(k)}
    if dif:
        raise SystemExit(f"configuração diferente da rodada final (atual, rodada final): {dif}")


def instancia(nome, prefixo, temas, pesquisa_arq, sete=None):
    """Uma cópia própria do módulo 101, com temas, pesquisa, gasto e teto trocados. Todas as cópias dividem a mesma
    trava, para o arquivo de gasto ser somado sem perda quando várias rodam ao mesmo tempo."""
    m = _mod(nome, "101_rodada_final.py")
    m._trava = LOCK
    m.TEMAS = temas
    m.PESQUISA = pesquisa_arq
    m.GASTO = GASTO
    m.TETO_TOTAL = TETO_PARADA
    if sete is not None:
        m.SETE = sete
    original = m._somar_gasto
    m._somar_gasto = lambda chave, v: original(f"{prefixo}_{chave}", v)
    return m


def pesquisa():
    conferir_config()
    temas = {k: (t, []) for k, (_, _, t) in TEMAS_REAIS.items()}
    m = instancia("m101_pesq", "146", temas, PESQ)
    antes = gasto_total()
    m.pesquisa()
    print(f"pesquisa: US$ {gasto_total() - antes:.4f} | total {gasto_total():.4f}")


def gerar(amostras, paralelo=3):
    conferir_config()
    pesq = ler(PESQ, {})
    if len(pesq) < len(TEMAS_REAIS):
        raise SystemExit("rode --pesquisa antes")
    DIR_ROT.mkdir(exist_ok=True)
    por_c = collections.defaultdict(dict)
    for k, (c, _, t) in TEMAS_REAIS.items():
        por_c[c][k] = (t, [])
    custo_amostra = estimar(1)["geracao_por_amostra"]
    for n in amostras:
        if gasto_total() + custo_amostra + RESERVA_147 > TETO_TOTAL:
            print(f"amostra {n} não cabe: gasto {gasto_total():.4f} + amostra ~{custo_amostra} + reserva do 147 "
                  f"{RESERVA_147} > {TETO_TOTAL}. Parando.", flush=True)
            break

        def um_criador(c):
            m = instancia(f"m101_{c}_{n}", "146", por_c[c], PESQ, sete=[c])
            for arq in ("A1", "A2", "A3"):
                if gasto_total() >= TETO_PARADA:
                    print(f"  teto de parada atingido antes de {c} {arq} a{n}", flush=True)
                    return
                m.CONDICAO, m.AMOSTRA = "tema_real", n
                m.ROTEIROS = DIR_ROT / f"{c}_a{n}.json"
                m.gerar(arq, TETO_TOTAL)
        with ThreadPoolExecutor(paralelo) as ex:
            list(ex.map(um_criador, SETE))
        print(f"== amostra {n} pronta | gasto total {gasto_total():.4f}", flush=True)


# ------------------------------------------------------------------ avaliação (sem API)
def roteiros():
    out = []
    for p in sorted(DIR_ROT.glob("*_a*.json")):
        for r in ler(p, {"roteiros": []})["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                out.append(r)
    return out


# winnowing: as mesmas funções e parâmetros do 138 (k = 5 palavras, janela w = 4)
def _h64(s):
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big")


def _winnow(hs, w=4):
    if not hs:
        return set()
    if len(hs) <= w:
        return {min(hs)}
    fp, ult = set(), -1
    for i in range(len(hs) - w + 1):
        jan = hs[i:i + w]
        mn = min(jan)
        pos = i + max(j for j, x in enumerate(jan) if x == mn)
        if pos != ult:
            fp.add(mn)
            ult = pos
    return fp


def avaliar():
    import numpy as np
    sys.argv = [sys.argv[0]]
    m = _mod("m119", "119_assunto_obediencia.py")
    m51 = _mod("m51", "51_regua_completa_e_dele.py")
    FAMS = list(m.REGUAS[m.V2])
    IDX = m.IDX
    rng = np.random.default_rng(20261112)
    B = 5000
    escolha = escolher()
    R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
    NV = [d for d in R if d["part"] == "nv"]
    VIS = [d for d in R if d["part"] == "visto"]
    AJ, Y = m.ajustar(FAMS, NV)
    DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
    ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
    pesq = ler(PESQ, {})
    rots = roteiros()
    orig = {k: next(d for d in NV if d["criador"] == e["criador"] and d["video"] == e["video"]) for k, e in escolha.items()}

    def vetor(aj, y, docs):
        D = {f: m.dist_familia(aj, y, f, docs) / ESC[f] for f in FAMS}
        return D, sum(D[f] for f in FAMS)

    itens, originais = [], {}
    for k, e in escolha.items():
        c, ic = e["criador"], IDX[e["criador"]]
        aj, y = m.ajustar(FAMS, [d for d in NV if d is not orig[k]])  # perfil sem o vídeo original
        D, T = vetor(aj, y, [orig[k]])
        originais[k] = {"criador": c, "video": e["video"], "tema": e["tema"], "palavras": len(orig[k]["ws"]),
                        "dist_propria": round(float(T[0, ic]), 4), "acerto": bool(int(T[0].argmin()) == ic),
                        "dist_rival": round(float(np.delete(T[0], ic).min()), 4),
                        "margem": round(float(np.delete(T[0], ic).min() - T[0, ic]), 4),
                        "dist_media_aos_outros_6": round(float(np.delete(T[0], ic).mean()), 4),
                        "atribuido": m.SETE[int(T[0].argmin())], "posicao": int(1 + (T[0] < T[0, ic]).sum()),
                        "familias_dist_propria": {f: round(float(D[f][0, ic]), 4) for f in FAMS}}
        L = [r for r in rots if r["tema_id"] == k]
        if not L:
            continue
        docs = [m.prep(r["roteiro"], r["criador"]) for r in L]
        D, T = vetor(aj, y, docs)
        for j, r in enumerate(L):
            itens.append({"arq": r["arq"], "amostra": r["amostra"], "criador": c, "tema_id": k, "palavras": len(docs[j]["ws"]),
                          "dist_propria": float(T[j, ic]), "acerto": bool(int(T[j].argmin()) == ic),
                          "dist_rival": float(np.delete(T[j], ic).min()),
                          "margem": float(np.delete(T[j], ic).min() - T[j, ic]),
                          "dist_media_aos_outros_6": float(np.delete(T[j], ic).mean()),
                          "atribuido": m.SETE[int(T[j].argmin())], "posicao": int(1 + (T[j] < T[j, ic]).sum()),
                          "familias_dist_propria": {f: float(D[f][j, ic]) for f in FAMS},
                          "dif_dist_original": float(T[j, ic]) - originais[k]["dist_propria"],
                          "mais_perto_que_original": bool(T[j, ic] < originais[k]["dist_propria"]),
                          "texto": r["roteiro"], "ficha": r.get("ficha"), "custo_usd": r.get("custo_usd"),
                          "chamadas": r.get("chamadas"), "rastro": r.get("rastro")})

    # ---------------- faixas: unidade = criador (7), reamostrando criadores
    def faixa_criadores(valor_por_criador):
        v = np.array([valor_por_criador[c] for c in m.SETE if c in valor_por_criador], float)
        bs = v[rng.integers(0, len(v), (B, len(v)))].mean(1)
        return {"valor": round(float(v.mean()), 3), "faixa95": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
                "n_criadores": int(len(v))}

    res = {"acaso_pct": round(100 / 7, 1), "originais": {}, "arquiteturas": {}, "por_criador": {}, "copia": {}, "so_assunto": {}}
    res["originais"]["acerto_pct"] = faixa_criadores({c: 100 * np.mean([o["acerto"] for o in originais.values() if o["criador"] == c]) for c in m.SETE})
    res["originais"]["posicao_media"] = round(float(np.mean([o["posicao"] for o in originais.values()])), 2)
    res["originais"]["dist_propria_media"] = round(float(np.mean([o["dist_propria"] for o in originais.values()])), 3)
    res["originais"]["margem_media"] = faixa_criadores({c: float(np.mean([o["margem"] for o in originais.values() if o["criador"] == c])) for c in m.SETE})
    res["originais"]["dist_media_aos_outros_6"] = round(float(np.mean([o["dist_media_aos_outros_6"] for o in originais.values()])), 3)
    res["originais"]["por_tema"] = originais
    for a in ("A1", "A2", "A3"):
        L = [i for i in itens if i["arq"] == a]
        if not L:
            continue
        pc = lambda f: {c: float(np.mean([f(i) for i in L if i["criador"] == c])) for c in m.SETE if any(i["criador"] == c for i in L)}
        # diferença ao original: média das amostras por tema, depois média por criador
        dif_tema = {k: float(np.mean([i["dif_dist_original"] for i in L if i["tema_id"] == k])) for k in TEMAS_REAIS if any(i["tema_id"] == k for i in L)}
        dif_c = {c: float(np.mean([v for k, v in dif_tema.items() if escolha[k]["criador"] == c])) for c in m.SETE
                 if any(escolha[k]["criador"] == c for k in dif_tema)}
        res["arquiteturas"][a] = {
            "n_roteiros": len(L), "amostras": sorted({i["amostra"] for i in L}),
            "acerto_pct": faixa_criadores(pc(lambda i: 100 * i["acerto"])),
            "posicao_media": faixa_criadores(pc(lambda i: i["posicao"])),
            "dist_propria_media": round(float(np.mean([i["dist_propria"] for i in L])), 3),
            "gerado_menos_original_dist": faixa_criadores(dif_c),
            "criadores_com_gerado_mais_perto_que_original": sum(v < 0 for v in dif_c.values()),
            "temas_com_gerado_mais_perto_que_original": sum(v < 0 for v in dif_tema.values()),
            "roteiros_mais_perto_que_original_pct": round(100 * float(np.mean([i["mais_perto_que_original"] for i in L])), 1),
            "por_familia_gerado_menos_original": {f: faixa_criadores({c: float(np.mean([i["familias_dist_propria"][f] - originais[i["tema_id"]]["familias_dist_propria"][f]
                                                                                       for i in L if i["criador"] == c])) for c in m.SETE if any(i["criador"] == c for i in L)}) for f in FAMS},
            "palavras_mediana": float(np.median([i["palavras"] for i in L])),
            "custo_total_usd": round(sum(i["custo_usd"] or 0 for i in L), 4),
            # posterior aos dados (exploratório): o gerado fica mais perto do próprio perfil e mesmo assim acerta menos
            # que o original? A margem (rival mais perto − próprio, > 0 = acerto) e a distância média aos outros 6
            # mostram se ele também se aproximou dos outros criadores.
            "gerado_menos_original_por_criador": {c: round(v, 3) for c, v in dif_c.items()},
            "margem_media": faixa_criadores(pc(lambda i: i["margem"])),
            "gerado_menos_original_margem": faixa_criadores({c: float(np.mean([i["margem"] - originais[i["tema_id"]]["margem"]
                                                                               for i in L if i["criador"] == c])) for c in m.SETE if any(i["criador"] == c for i in L)}),
            "gerado_menos_original_dist_aos_outros_6": faixa_criadores({c: float(np.mean([i["dist_media_aos_outros_6"] - originais[i["tema_id"]]["dist_media_aos_outros_6"]
                                                                                          for i in L if i["criador"] == c])) for c in m.SETE if any(i["criador"] == c for i in L)})}
    for c in m.SETE:
        res["por_criador"][c] = {"original_acerto": f"{sum(o['acerto'] for o in originais.values() if o['criador'] == c)} de 3",
                                 "original_dist_media": round(float(np.mean([o["dist_propria"] for o in originais.values() if o["criador"] == c])), 3),
                                 **{a: {"acerto_pct": round(100 * float(np.mean([i["acerto"] for i in itens if i["arq"] == a and i["criador"] == c])), 1),
                                        "dist_media": round(float(np.mean([i["dist_propria"] for i in itens if i["arq"] == a and i["criador"] == c])), 3),
                                        "atribuidos": dict(collections.Counter(i["atribuido"] for i in itens if i["arq"] == a and i["criador"] == c))}
                                    for a in ("A1", "A2", "A3") if any(i["arq"] == a and i["criador"] == c for i in itens)}}

    # ---------------- cópia (winnowing do 138) e procedência da pesquisa
    toks = lambda t: m51._norm(t)

    def fp(t):
        ts = toks(t)
        hs = [_h64(" ".join(ts[i:i + 5])) for i in range(len(ts) - 4)]
        return _winnow(hs), set(hs)

    lidos_c = {c: [d for d in VIS if d["criador"] == c] for c in m.SETE}
    bord = {}
    for c in m.SETE:
        cont = collections.Counter(h for d in lidos_c[c] for h in fp(d["texto"])[1])
        bord[c] = {h for h, n in cont.items() if n >= 2}
    FO = {k: fp(orig[k]["texto"]) for k in TEMAS_REAIS}
    FP_P = {k: fp(pesq[k]["pesquisa"]) for k in TEMAS_REAIS if k in pesq}

    def cont(a, b, c=None):
        if not a:
            return 0.0
        com = a & b
        if c is not None:
            com = com - bord[c]
        return 100 * len(com) / len(a)

    def maior_trecho(a, b):
        sa, sb = toks(a), toks(b)
        sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
        mt = sm.find_longest_match(0, len(sa), 0, len(sb))
        return mt.size, " ".join(sa[mt.a:mt.a + mt.size])

    for i in itens:
        k, c = i["tema_id"], i["criador"]
        f_g = fp(i["texto"])[0]
        outros = [kk for kk in TEMAS_REAIS if escolha[kk]["criador"] == c and kk != k]
        i["copia_original_pct"] = cont(f_g, FO[k][0], c)
        i["copia_original_bruta_pct"] = cont(f_g, FO[k][0])
        i["copia_outros_originais_pct"] = float(np.mean([cont(f_g, FO[kk][0], c) for kk in outros]))
        i["copia_pesquisa_pct"] = cont(f_g, FP_P[k][0]) if k in FP_P else None
        i["maior_trecho_original"], i["maior_trecho_original_texto"] = maior_trecho(i["texto"], orig[k]["texto"])
    for a in ("A1", "A2", "A3"):
        L = [i for i in itens if i["arq"] == a]
        if not L:
            continue
        res["copia"][a] = {
            "contra_o_original_sem_bordoes_pct": {"media": round(float(np.mean([i["copia_original_pct"] for i in L])), 2),
                                                   "maximo": round(float(max(i["copia_original_pct"] for i in L)), 2),
                                                   "acima_de_5pct": sum(i["copia_original_pct"] > 5 for i in L)},
            "contra_o_original_bruta_pct_media": round(float(np.mean([i["copia_original_bruta_pct"] for i in L])), 2),
            "contra_os_outros_2_originais_do_criador_pct_media": round(float(np.mean([i["copia_outros_originais_pct"] for i in L])), 2),
            "contra_a_pesquisa_pct": ({"media": round(float(np.mean([i["copia_pesquisa_pct"] for i in L])), 2),
                                       "acima_de_5pct": sum(i["copia_pesquisa_pct"] > 5 for i in L)} if L[0]["copia_pesquisa_pct"] is not None else None),
            "maior_trecho_com_o_original_palavras": {"mediana": float(np.median([i["maior_trecho_original"] for i in L])),
                                                     "maximo": int(max(i["maior_trecho_original"] for i in L)),
                                                     "exemplo_do_maximo": max(L, key=lambda i: i["maior_trecho_original"])["maior_trecho_original_texto"]}}
    res["copia_por_tema"] = {k: {a: {"contra_original_pct": round(float(np.mean([i["copia_original_pct"] for i in itens if i["arq"] == a and i["tema_id"] == k])), 2),
                                     "maior_trecho": int(max(i["maior_trecho_original"] for i in itens if i["arq"] == a and i["tema_id"] == k))}
                                 for a in ("A1", "A2", "A3") if any(i["arq"] == a and i["tema_id"] == k for i in itens)} for k in TEMAS_REAIS}
    # a pesquisa contém o texto do original? (Tavily pode achar a página do próprio vídeo)
    # nomes normalizados (sem acento, minúsculas); "voce sabia" é expressão comum e só conta como pista fraca
    nomes = {"CienciaTodoDia": ["ciencia todo dia", "pedro loos"], "Nerdologia": ["nerdologia"], "AtilaIamarino": ["atila", "iamarino"],
             "DrauzioVarella": ["drauzio", "varella"], "PauloJubilut": ["jubilut", "biologia total"], "ManualDoMundo": ["manual do mundo", "ibere", "thenorio"],
             "VoceSabia": ["canal voce sabia"]}
    norm_txt = lambda t: " " + " ".join(m51._norm(t or "")) + " "
    res["procedencia_pesquisa"] = {k: {"original_na_pesquisa_pct": round(cont(FO[k][0], FP_P[k][0]), 2) if k in FP_P else None,
                                       "maior_trecho_original_pesquisa": maior_trecho(orig[k]["texto"], pesq[k]["pesquisa"])[0] if k in pesq else None,
                                       "cita_o_criador_ou_canal": [n for n in nomes[escolha[k]["criador"]] if f" {n} " in norm_txt(pesq[k]["pesquisa"])] if k in pesq else None,
                                       "fontes_youtube": sum("youtube" in str(f).lower() or "youtu.be" in str(f).lower() for f in (pesq[k].get("fontes") or [])) if k in pesq else None}
                                   for k in TEMAS_REAIS}

    # ---------------- só assunto: tema real × tema neutro (rodada final, amostras 1 a 3)
    sa = ["só assunto"]
    AJs, Ys = m.ajustar(sa, NV)
    Dvs = m.dist_familia(AJs, Ys, sa[0], VIS)
    acerto_sa_lidos = 100 * float(np.mean([m.SETE[int(Dvs[i].argmin())] == d["criador"] for i, d in enumerate(VIS)]))
    res["so_assunto"]["lidos_84_pct"] = round(acerto_sa_lidos, 1)
    for k in TEMAS_REAIS:
        L = [i for i in itens if i["tema_id"] == k]
        if not L:
            continue
        aj, y = m.ajustar(sa, [d for d in NV if d is not orig[k]])
        Ds = m.dist_familia(aj, y, sa[0], [m.prep(i["texto"], i["criador"]) for i in L])
        for j, i in enumerate(L):
            i["so_assunto_acerto"] = m.SETE[int(Ds[j].argmin())] == i["criador"]
    rf = []
    for n in (1, 2, 3):
        rf += [r for r in ler(DD / f"rodada_final_roteiros_padrao_a{n}_pt.json")["roteiros"] if r.get("stage") == "done" and (r.get("roteiro") or "").strip()]
    Drf = m.dist_familia(AJs, Ys, sa[0], [m.prep(r["roteiro"], r["criador"]) for r in rf])
    it134 = [i for i in ler(DD / "134_itens_rodada_final_pt.json") if int(i["amostra"]) in (1, 2, 3) and i["grupo"] in ("A1", "A2", "A3")]
    for a in ("A1", "A2", "A3"):
        L = [i for i in itens if i["arq"] == a]
        idx = [j for j, r in enumerate(rf) if r["arq"] == a]
        res["so_assunto"][a] = {
            "tema_real_pct": round(100 * float(np.mean([i["so_assunto_acerto"] for i in L])), 1) if L else None,
            "tema_neutro_rodada_final_a1_a3_pct": round(100 * float(np.mean([m.SETE[int(Drf[j].argmin())] == rf[j]["criador"] for j in idx])), 1),
            "regua_v2_tema_real_pct": round(100 * float(np.mean([i["acerto"] for i in L])), 1) if L else None,
            "regua_v2_tema_neutro_rodada_final_a1_a3_pct": round(100 * float(np.mean([i["regua"] for i in it134 if i["grupo"] == a])), 1)}

    # ---------------- pesquisa sem busca: a cota do Tavily acabou durante a pesquisa congelada (12/11); nesses temas o
    # relatório saiu do que o modelo sabe, e o próprio relatório avisa ("usage limit"). Separa os resultados.
    import re as _re
    limite = {k for k in TEMAS_REAIS if k in pesq and _re.search(r"usage limit|limite de uso", pesq[k]["pesquisa"])}
    res["pesquisa_tavily"] = {"temas_com_limite": sorted(limite),
                              "fontes_por_tema": {k: len(pesq[k].get("fontes") or []) for k in TEMAS_REAIS if k in pesq}}
    for a in ("A1", "A2", "A3"):
        for nome, sel in (("com_busca", lambda k: k not in limite), ("sem_busca_por_limite", lambda k: k in limite)):
            L = [i for i in itens if i["arq"] == a and sel(i["tema_id"])]
            if L:
                res["pesquisa_tavily"].setdefault(a, {})[nome] = {
                    "n": len(L), "acerto_pct": round(100 * float(np.mean([i["acerto"] for i in L])), 1),
                    "gerado_menos_original_dist": round(float(np.mean([i["dif_dist_original"] for i in L])), 3),
                    "copia_original_pct_media": round(float(np.mean([i["copia_original_pct"] for i in L])), 2)}

    # ---------------- ficha de estilo da A3
    L3 = [i for i in itens if i["arq"] == "A3"]
    trav = lambda t: bool(_re.search(r"[—–]", t or ""))
    res["ficha_a3"] = {"roteiros_a3": len(L3), "com_ficha": sum(bool(i.get("ficha")) for i in L3),
                       "caracteres_mediana": float(np.median([len(i["ficha"]) for i in L3 if i.get("ficha")])) if L3 else None,
                       # exploratório: a ficha que o redator lê já vem com travessão? (F7: o juiz pune o travessão da A3)
                       "fichas_com_travessao": sum(trav(i.get("ficha")) for i in L3),
                       "roteiros_a3_com_travessao": sum(trav(i["texto"]) for i in L3),
                       "roteiros_com_travessao_por_arq": {a: sum(trav(i["texto"]) for i in itens if i["arq"] == a) for a in ("A1", "A2", "A3")},
                       "fichas_que_citam_numero_de_palavras_por_frase": sum(bool(_re.search(r"\d+\s*(?:a|–|-)?\s*\d*\s*palavras", i.get("ficha") or "")) for i in L3),
                       "nota": "o 101 grava session.style_notes no campo 'ficha' de todo roteiro da A3; o mesmo campo está "
                               "nos 420 roteiros da A3 da rodada final"}
    # ---------------- web: a A1 não pesquisa; A2 e A3 não buscam na geração (pesquisa congelada)
    res["buscas_na_geracao"] = {a: sum(sum((v.get("ferramentas") or {}).get("tavily_search", 0) for v in (i.get("rastro") or {}).values()) for i in itens if i["arq"] == a)
                                for a in ("A1", "A2", "A3")}
    out = {"desenho": __doc__.split("Uso (WSL")[0].strip(), "escolha": escolha, "outubro": checar_outubro(),
           "gasto": ler(GASTO, {}), "escala": ESC, "resultado": res,
           "roteiros": [{k: v for k, v in i.items() if k not in ("rastro",)} for i in itens]}
    gravar(SAIDA, out)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str)[:12000])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--checar-outubro", action="store_true")
    ap.add_argument("--estimar", action="store_true")
    ap.add_argument("--pesquisa", action="store_true")
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--amostras", type=int, nargs="+", default=[1])
    ap.add_argument("--avaliar", action="store_true")
    a = ap.parse_args()
    if a.checar_outubro:
        print(json.dumps(checar_outubro(), ensure_ascii=False, indent=1))
    if a.estimar:
        escolher()
        print(json.dumps(estimar(len(a.amostras)), ensure_ascii=False, indent=1))
    if a.pesquisa:
        escolher()
        pesquisa()
    if a.gerar:
        escolher()
        gerar(a.amostras)
    if a.avaliar:
        avaliar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
