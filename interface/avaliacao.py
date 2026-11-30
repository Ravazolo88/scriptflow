"""Painéis de avaliação da interface: o roteiro gerado comparado com o criador.

Cada painel reaproveita uma medida que passou nos testes (base corrigida, 05/10), sem mudar a medida:

  aderencia     régua v2 (experimentos/92, 93; a mesma da avaliação dos testes desde 17/10): distância aos
                7 criadores, a régua dos traços nunca instruídos, a forma (abertura e fim) e o tamanho
                contra o criador. Sem modelo. Aceite = o criador pedido é o mais próximo na régua v2 e
                não há cópia. Até 23/10 era a régua de 05/10 (ritmo + metadiscurso e abertura do luna)
  copia         sequências de 4 palavras já presentes no corpus do criador, sem contar os bordões
                (expressões que ele repete em 2+ vídeos). Interna desde 24/10: entra no aceite, mas a
                tela não mostra o painel (combinado em 21/10)
                Desde 18/11 a tela não mostra o aceite; o campo segue calculado e não é exibido.
  caricatura    abertura em molde e marcas de fala genéricas ("pois é"): descritivo, sem custo
  oratoria      estrutura do roteiro (experimentos/47), anotada pelo gpt-6-luna. Descritiva
  faithfulness  afirmações do roteiro sustentadas pela pesquisa (experimentos/44)
  perfil        cartão do criador medido nos vídeos reais: ritmo, metadiscurso, abertura e voz

O juiz de modelo saiu da tela em 05/10: foi descartado como medida (quatro versões, no máximo 62%).
Resultados pagos ficam em results/interface_avaliacoes.json, pela soma do texto, do criador e do
painel: abrir de novo o mesmo roteiro não gasta outra vez.
"""
from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
import os
import re
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

from interface import orcamento

RAIZ = Path(__file__).resolve().parent.parent
EXP = RAIZ / "experimentos"
DADOS = EXP / "dados"
CACHE = RAIZ / "results" / "interface_avaliacoes.json"
# 19/10: o modelo de cada painel vem do .env; o provedor sai do nome (core/provedores.py). Ex.:
# MODELO_LUNA=openai/gpt-6-luna passa o luna para o OpenRouter sem mudar mais nada.
LUNA = os.getenv("MODELO_LUNA", "gpt-6-luna")
MINI = os.getenv("MODELO_MINI", "gpt-4.1-mini")
_PRECO_BASE = {"gpt-6-luna": (0.10, 0.01, 0.50), "gpt-4.1-mini": (0.40, 0.10, 1.60)}
PRECO = {m: _PRECO_BASE[m.split("/")[-1]] for m in (LUNA, MINI) if m.split("/")[-1] in _PRECO_BASE}
_trava = threading.Lock()

NOMES_MACRO = {"gancho": "Gancho", "contexto": "Contextualização", "desenvolvimento": "Desenvolvimento",
               "virada": "Virada", "arremate": "Arremate", "cta": "Chamada à ação"}
NOMES_MICRO = {"pergunta_retorica": "Pergunta retórica", "bordao": "Bordão", "analogia": "Analogia cotidiana",
               "escalada": "Escalada numérica", "enderecamento": "Endereçamento direto", "humor": "Humor",
               "etapa": "Marcação de etapa", "autoridade": "Apelo à autoridade", "atenuacao": "Atenuação",
               "intensificacao": "Intensificação"}
NOMES_ABERTURA = {"pergunta_direta": "Pergunta direta", "dado_de_impacto": "Dado de impacto",
                  "promessa_utilidade": "Promessa de utilidade", "contexto_expositivo": "Contexto expositivo",
                  "contraintuitivo": "Contraintuitivo", "cena_narrativa": "Cena narrativa",
                  "lacuna_explicita": "Lacuna explícita", "imperativo_atencao": "Imperativo de atenção"}
TRACOS_VISIVEIS = [("pal_sentenca", "Palavras por frase", 1, ""), ("prop_curta", "Frases curtas", 100, "%"),
                   ("densidade_virgula", "Vírgulas a cada 100 palavras", 1, ""), ("tam_palavra", "Letras por palavra", 1, ""),
                   ("engajamento", "Endereçamento a quem assiste (você, a gente, perguntas)", 1, "/100"),
                   ("automencao", "Automenção (eu, meu)", 1, "/100")]
MOLDES = [r"\bvoce (ja|sabia)\b", r"\bja (parou|imaginou|pensou)\b", r"\bimagina so\b", r"\bpois e\b", r"^e ai\b",
          r"\bvamos descobrir\b", r"\bvou te (contar|explicar)\b"]


def _mod(nome: str, arquivo: Path):
    spec = importlib.util.spec_from_file_location(nome, arquivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@lru_cache(maxsize=1)
def _m():
    """Módulos dos experimentos (carregados uma vez)."""
    return {"r51": _mod("r51", EXP / "51_regua_completa_e_dele.py"),
            "r52": _mod("r52", EXP / "52_regua_v3_etapa_a.py"),
            "anot": _mod("anot47", EXP / "47_anotar_oratoria.py"),
            "faith": _mod("faith44", EXP / "44_faithfulness.py")}


def _ler(p: Path, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _oral(texto: str) -> np.ndarray:
    """Marcas de fala a cada 100 palavras (a mesma conta da família "oral" do script 52)."""
    r52 = _m()["r52"]
    ws = r52.toks(texto)
    n = max(len(ws), 1)
    bi = collections.Counter(" ".join(p) for p in zip(ws, ws[1:]))
    c = collections.Counter(ws)
    return np.array([100 * c[w] / n for w in r52.ORAIS_1] + [100 * bi[b] / n for b in r52.ORAIS_2])


# ------------------------------------------------------------ referência ---

@lru_cache(maxsize=1)
def referencia() -> dict:
    """Réguas e perfis dos criadores, calculados uma vez a partir dos vídeos reais da base corrigida."""
    r51, r52 = _m()["r51"], _m()["r52"]
    B = r51.Base()
    corp = tuple(k for k in B.R if "|corpus|" in k)
    criadores = sorted({B.criador(k) for k in corp})
    bord = r51.bordoes(B)
    fontes = {c: set().union(*[set(r51._ng(r51._norm(B.R[k]["texto"]))) for k in corp if B.criador(k) == c])
              for c in criadores}
    textos = {c: [B.R[k]["texto"] for k in corp if B.criador(k) == c] for c in criadores}
    # perfil legível
    A = _ler(DADOS / "abertura_pt.json", {})
    bruto = {c: {t: float(np.mean([B.F[k][t] for k in corp if B.criador(k) == c])) for t, *_ in TRACOS_VISIVEIS}
             for c in criadores}
    abertura = {}
    for c in criadores:
        ks = [f"{c}:{B.R[k]['video']}" for k in corp if B.criador(k) == c]
        cont = collections.Counter(m for ch in ks for m, sim in (A.get(ch, {}).get("movimentos") or {}).items() if sim)
        abertura[c] = {m: n / max(len(ks), 1) for m, n in cont.items()}
    oral_cri = {c: np.mean([_oral(t) for t in textos[c]], axis=0) for c in criadores}
    voz = {}
    p31 = {f"{v['criador']}|{v['particao']}|{v['video']}": v["audio"] for v in _ler(DADOS / "prosodia_audio_pt.json", {}).get("videos", [])}
    W = _ler(DADOS / "palavras_largev3_pt.json", {})
    for c in criadores:
        ks = [k for k in corp if B.criador(k) == c]
        fa = [p31[k]["f0_amplitude"] for k in ks if k in p31]
        ps = [len(W[k]) / max(W[k][-1]["fim"] - W[k][0]["ini"], 1) for k in ks if W.get(k)]
        if fa and ps:
            voz[c] = {"faixa": float(np.mean(fa)), "palavras_s": float(np.mean(ps))}
    return {"B": B, "corp": corp, "criadores": criadores, "bord": bord, "fontes": fontes, "textos": textos,
            "bruto": bruto, "abertura": abertura, "oral_cri": oral_cri, "voz": voz}


def criadores() -> list[str]:
    return referencia()["criadores"]


# ----------------------------------------------------------------- cache ---

def _chave(painel: str, *partes: str) -> str:
    return painel + ":" + hashlib.sha1("\x1f".join(partes).encode("utf-8")).hexdigest()[:20]


def _do_cache(chave):
    with _trava:
        return _ler(CACHE, {}).get(chave)


def _guardar(chave, valor):
    with _trava:
        d = _ler(CACHE, {})
        d[chave] = valor
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _chamar(modelo: str, mensagens: list[dict], tipo: str, esquema: dict | None = None, **extra) -> dict:
    """Chamada paga, com o teto da interface conferido antes e o gasto registrado depois."""
    from core import provedores
    orcamento.exigir()
    rf = ({"type": "json_schema", "json_schema": {"name": "saida", "schema": esquema, "strict": True}}
          if esquema else {"type": "json_object"})
    corpo = provedores.corpo_extra(modelo, extra.pop("extra_body", None))
    if corpo:
        extra["extra_body"] = corpo
    r = provedores.cliente(modelo, instrumentado=False).chat.completions.create(
        model=modelo, response_format=rf, messages=mensagens, **extra)
    u = r.usage
    cobrado = provedores.custo_cobrado(r)
    if cobrado is None:  # a OpenAI não devolve o custo: tabela de preço
        cache = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        e, c, s = PRECO[modelo]
        cobrado = ((u.prompt_tokens - cache) * e + cache * c + u.completion_tokens * s) / 1e6
    orcamento.registrar(cobrado, tipo)
    return json.loads(r.choices[0].message.content or "{}")


# ---------------------------------------------------------------- painéis ---

# ------------------------------------------------------- aderência: régua v2 (24/10) ---
# A mesma régua dos testes desde 17/10 (experimentos/92, 93; avaliação do 101 e do 102): só código, sem modelo.
REGUA_V2 = "v2 completa (palavras + letras + ritmo + marcas de fala)"
NUNCA = "selados + letras mascaradas (nunca instruídos)"
TRACOS_V2 = [("ritmo_pal_sentenca", "Palavras por frase", 1, ""), ("ritmo_prop_curta", "Frases curtas", 100, "%"),
             ("ritmo_densidade_virgula", "Vírgulas a cada 100 palavras", 1, ""), ("ritmo_tam_palavra", "Letras por palavra", 1, ""),
             ("enderecamento", "Endereçamento (você, a gente)", 1, ""), ("automencao", "Automenção (eu, meu)", 1, ""),
             ("perguntas", "Perguntas", 1, "")]


@lru_cache(maxsize=1)
def _v2() -> dict:
    """Perfil da régua v2 montado nos vídeos que o gerador nunca viu; escala nos 12 de exemplo (como no 101)."""
    m93, ex, m100 = _mod("m93", EXP / "93_regua_roteiro_revisao.py"), _mod("ext", EXP / "extrator_deterministico.py"),         _mod("m100", EXP / "100_prompt_genero.py")
    FAM, REGUAS = m93.familias(ex)
    rs = {"v2": REGUAS[REGUA_V2], "nunca": REGUAS[NUNCA]}
    prep = lambda d: {**d, "F": ex.extrair(d["texto"]), "ws": ex.norm(d["texto"]).split()}
    reais = []
    for arq, part in (("transcriptions.json", "visto"), ("holdout.json", "nv"), ("reserva2.json", "nv"), ("reserva3.json", "nv")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            reais += [prep({"criador": c, "part": part, "texto": v["transcription"].strip()}) for v in vs
                      if c in m93.SETE and (v.get("transcription") or "").strip()]
    nv, vis = [d for d in reais if d["part"] == "nv"], [d for d in reais if d["part"] == "visto"]
    fams = sorted(set(rs["v2"]) | set(rs["nunca"]))
    aj, y = m93.ajustar(FAM, fams, nv)
    escala = {}
    for f in fams:
        t, z, ztr = aj[f]
        D = m93.distancias(rs["v2"].get(f) or rs["nunca"].get(f), ztr, y, z(np.vstack([t(d) for d in vis])))
        escala[f] = float(np.median([D[i, m93.IDX[d["criador"]]] for i, d in enumerate(vis)]))
    por = {c: [d for d in reais if d["criador"] == c] for c in m93.SETE}
    tam = {c: [len(d["texto"].split()) for d in ds] for c, ds in por.items()}
    # 28/11: o tamanho também só nas 12 transcrições lidas pelo gerador (a base do perfil que vai no pedido)
    tam_lidos = {c: [len(d["texto"].split()) for d in ds if d["part"] == "visto"] for c, ds in por.items()}
    _tam = lambda v: {"mediana": float(np.median(v)), "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90)),
                      "n": len(v)}
    return {"m93": m93, "m100": m100, "prep": prep, "rs": rs, "aj": aj, "y": y, "escala": escala,
            "tam": {c: _tam(v) for c, v in tam.items()},
            "tam_lidos": {c: _tam(v) for c, v in tam_lidos.items()},
            "forma": {c: {k: float(np.mean([m100._forma(d["texto"])[k] for d in ds])) for k in ("pergunta1", "cta", "molde")}
                      for c, ds in por.items()},
            "tracos": {c: {t: float(np.mean([d["F"][t] for d in ds if d["part"] == "visto"])) for t, *_ in TRACOS_V2}
                       for c, ds in por.items()}}


# Margem entre o 1º e o 2º colocado na régua v2 (diferença das distâncias somadas). Limiares tirados da distribuição das
# margens nos vídeos reais (scripts locais, sem API): 188 vídeos dos 7 criadores, 84 lidos pelo gerador e 104 reservados.
# Acertos da régua por faixa de margem (reservados deixando o próprio vídeo de fora da média de referência):
# abaixo de 0,2 (um quarto dos lidos): 10 de 20 lidos e 11 de 27 reservados; de 0,2 a 0,5: 22 de 32 e 23 de 31;
# de 0,5 em diante: 28 de 32 e 46 de 46. A mediana da margem nos lidos é 0,398; o 0,5 não é a mediana.
MARGEM_PEQUENA, MARGEM_GRANDE = 0.2, 0.5


def _margem(distancias: list[dict]) -> dict:
    """Diferença entre o 2º e o 1º colocado e a leitura em três níveis."""
    v = round(distancias[1]["distancia"] - distancias[0]["distancia"], 3)
    nivel = "pequena" if v < MARGEM_PEQUENA else "media" if v < MARGEM_GRANDE else "grande"
    return {"valor": v, "nivel": nivel, "limiar_pequena": MARGEM_PEQUENA, "limiar_grande": MARGEM_GRANDE}


def aderencia(texto: str, criador: str) -> dict:
    """De qual dos 7 criadores o roteiro está mais perto, pela régua v2 e pelos traços que nenhum prompt pede."""
    V = _v2()
    m93, d = V["m93"], V["prep"]({"texto": texto})
    reguas = {}
    for g in ("v2", "nunca"):
        D = m93.dist_regua(V["aj"], V["y"], V["rs"][g], V["escala"], [d])[0]
        dist = {c: float(D[i]) for i, c in enumerate(m93.SETE)}
        ordem = sorted(dist, key=dist.get)
        reguas[g] = {"distancias": [{"criador": c, "distancia": round(dist[c], 3)} for c in ordem],
                     "posicao": ordem.index(criador) + 1, "mais_proximo": ordem[0]}
        reguas[g]["margem"] = _margem(reguas[g]["distancias"])
    fo, fr, tm = V["m100"]._forma(texto), V["forma"][criador], V["tam"][criador]
    forma = [{"traco": nome, "roteiro": bool(fo[k]), "criador_pct": round(100 * fr[k])}
             for k, nome in (("pergunta1", "1ª frase é pergunta"), ("molde", "Abre com fórmula pronta"), ("cta", "Pede algo no fim"))]
    tamanho = {"palavras": int(fo["pal"]), "mediana": round(tm["mediana"], 1), "p10": round(tm["p10"]), "p90": round(tm["p90"]),
               "dentro": tm["p10"] <= fo["pal"] <= tm["p90"]}
    tracos = [{"traco": nome, "roteiro": round(d["F"][t] * mult, 1), "criador": round(V["tracos"][criador][t] * mult, 1),
               "unidade": un} for t, nome, mult, un in TRACOS_V2]
    cp = copia(texto, criador)
    return {"reguas": reguas, "aceite": reguas["v2"]["posicao"] == 1 and cp["ok"], "copia_ok": cp["ok"],
            "n_criadores": len(m93.SETE), "forma": forma, "tamanho": tamanho, "tracos": tracos,
            "nota_texto": "Régua de estilo, a mesma da rodada de avaliação: palavras de função, sequências de letras com o assunto apagado, "
                          "ritmo das frases e marcas de fala, sem chamar modelo. O perfil de cada criador sai das transcrições dos vídeos reservados "
                          "para a avaliação, que o gerador nunca lê. Nas transcrições dos vídeos lidos pelo gerador, a régua acerta o criador "
                          "em 71,4% dos casos; nos vídeos reservados, deixando um vídeo reservado de fora por vez, em 76,9% (acaso 14,3%). O pedido ao gerador já informa o tamanho e a forma; por isso eles aparecem à parte, fora do "
                          "resultado da régua de estilo."}


def copia(texto: str, criador: str) -> dict:
    ref = referencia()
    r51 = _m()["r51"]
    ct = r51.conteudo(texto, ref["fontes"][criador], set(ref["bord"][criador]))
    ok = ct["cob_sem_bordao"] <= 5 and ct["maior_sem_bordao"] <= 8
    return {"cobertura_pct": round(ct["cob_sem_bordao"], 2), "maior_trecho": ct["maior_sem_bordao"],
            "trecho": ct.get("trecho_sem_bordao", ""), "cobertura_com_bordao": round(ct["cob"], 2), "ok": ok,
            "nota": "Sequências de 4 palavras do roteiro que já estão nas transcrições dos 12 vídeos lidos pelo gerador, sem contar "
                    "os bordões (expressões que ele repete em 2 ou mais vídeos). Limites: até 5% e até 8 palavras seguidas."}


def caricatura(texto: str, criador: str) -> dict:
    ref = referencia()
    r52 = _m()["r52"]
    abre = " ".join(r52.toks(texto)[:20])
    molde = next((m.group(0) for p in MOLDES if (m := re.search(p, abre))), None)
    o, oc = _oral(texto), ref["oral_cri"][criador]
    nomes = r52_marcas()
    marcas = sorted(({"marca": n, "roteiro": round(float(o[i]), 2), "criador": round(float(oc[i]), 2)}
                     for i, n in enumerate(nomes) if o[i] > 0 or oc[i] >= 0.3), key=lambda x: -(x["roteiro"] + x["criador"]))[:10]
    pois = sum(1 for _ in re.finditer(r"\bpois e\b", " ".join(r52.toks(texto))))
    return {"molde": molde, "pois_e": pois, "marcas": marcas,
            "nota": "Descritivo, sem custo. Na base corrigida, 69% a 88% dos roteiros das arquiteturas abrem em molde "
                    "(\"Você sabia...\", \"Você já imaginou...\"), contra 9% dos vídeos reais; \"pois é\" aparece em 43% "
                    "dos roteiros e em 4% dos vídeos. Tirar a caricatura não aproxima do criador por si só."}


def oratoria(texto: str, criador: str, rotulos_prontos: dict | None = None) -> dict:
    anot = _m()["anot"]
    palavras = texto.split()
    frases, de = anot._frases_por_pontuacao(palavras)
    chave = _chave("oratoria", texto)
    rot = rotulos_prontos or _do_cache(chave)
    if not rot:
        tx = anot.tx
        rm = _chamar(LUNA, [{"role": "system", "content": tx.SISTEMA_MICRO},
                            {"role": "user", "content": tx.montar_prompt_micro(palavras)}], "avaliacao", anot.ESQ_MICRO)
        ra = _chamar(LUNA, [{"role": "system", "content": tx.SISTEMA_MACRO},
                            {"role": "user", "content": tx.montar_prompt_macro(frases)}], "avaliacao", anot.ESQ_MACRO)
        rot = {"micro": anot.micro_para_rotulos(rm.get("marcas", []), len(palavras)),
               "macro": anot.macro_para_rotulos(ra.get("segmentos", []), len(frases))}
        _guardar(chave, rot)
    blocos = []
    for fi in sorted(set(de)):
        idx = [i for i, x in enumerate(de) if x == fi]
        trechos, i = [], 0
        while i < len(idx):
            cat = rot["micro"][idx[i]]
            j = i
            while j + 1 < len(idx) and rot["micro"][idx[j + 1]] == cat:
                j += 1
            trechos.append({"texto": " ".join(palavras[k] for k in idx[i:j + 1]), "recurso": None if cat == "O" else cat})
            i = j + 1
        func = rot["macro"][fi] if fi < len(rot["macro"]) and rot["macro"][fi] != "O" else None
        blocos.append({"funcao": func, "trechos": trechos})
    return {"blocos": blocos,
            "marcas_por_100": round(100 * sum(1 for x in rot["micro"] if x != "O") / max(len(palavras), 1), 1),
            "nota": "Estrutura do roteiro anotada pelo gpt-6-luna: a função de cada frase e os recursos de oratória. "
                    "Descreve o roteiro para quem lê; não entra na distância ao criador, porque varia mais entre vídeos "
                    "do que entre criadores."}


def faithfulness(texto: str, pesquisa: str, afirmacoes_prontas: list | None = None) -> dict:
    if not (pesquisa or "").strip():
        return {"indisponivel": "Sem pesquisa nesta execução (a A1 não pesquisa), então não há o que conferir."}
    chave = _chave("faithfulness", texto, pesquisa)
    afs = afirmacoes_prontas or _do_cache(chave)
    if afs is None:
        sistema = _m()["faith"].SISTEMA.format(material=pesquisa)
        d = _chamar(MINI, [{"role": "system", "content": sistema},
                           {"role": "user", "content": f"Roteiro:\n\n{texto}"}], "avaliacao", temperature=0)
        afs = d.get("afirmacoes", [])
        _guardar(chave, afs)
    n = len(afs)
    s = sum(1 for a in afs if a.get("v") == "s")
    return {"afirmacoes": afs, "sustentadas": s, "total": n,
            "pct": round(100 * s / n, 1) if n else None,
            "nota": "Afirmações factuais do roteiro conferidas contra a pesquisa (molde RAGAS, gpt-4.1-mini). "
                    "Mede ancoragem do conteúdo, não estilo."}


def perfil(criador: str) -> dict:
    ref = referencia()
    crs = ref["criadores"]
    tracos = [{"traco": nome, "valor": round(ref["bruto"][criador][t] * mult, 1), "unidade": un,
               "media_geral": round(float(np.mean([ref["bruto"][c][t] for c in crs])) * mult, 1)}
              for t, nome, mult, un in TRACOS_VISIVEIS]
    ab = sorted(ref["abertura"][criador].items(), key=lambda kv: -kv[1])[:3]
    voz = None
    if criador in ref["voz"]:
        v = ref["voz"]
        rank = lambda k: 1 + sorted((v[c][k] for c in v), reverse=True).index(v[criador][k])
        voz = {"faixa_de_tom_st": {"valor": round(v[criador]["faixa"], 1), "posicao": rank("faixa")},
               "palavras_por_s": {"valor": round(v[criador]["palavras_s"], 2), "posicao": rank("palavras_s")},
               "n": len(v)}
    V = _v2()
    nomes = r52_marcas()
    oc = ref["oral_cri"][criador]
    marcas = [{"marca": nomes[i], "taxa": round(float(oc[i]), 2)} for i in np.argsort(-oc)[:6] if oc[i] > 0]
    tm, fr = V["tam"][criador], V["forma"][criador]
    return {"criador": criador, "tracos": tracos,
            "abertura": [{"nome": NOMES_ABERTURA.get(m, m), "proporcao": round(p, 2)} for m, p in ab],
            "voz": voz, "marcas": marcas,
            "tamanho": {"mediana": round(tm["mediana"], 1), "p10": round(tm["p10"]), "p90": round(tm["p90"]), "n": tm["n"]},
            "tamanho_lidos": {k: (round(v, 1) if k == "mediana" else round(v)) for k, v in V["tam_lidos"][criador].items()},
            "forma": {"pergunta1": round(fr["pergunta1"], 2), "cta": round(fr["cta"], 2)},
            "nota": "Traços de texto e abertura medidos nas transcrições dos 12 vídeos lidos pelo gerador; tamanho, pergunta na "
                    "abertura e pedido no fim nas transcrições de todos os vídeos do criador na base (27; 26 no Manual do Mundo). Pelo texto, a régua de estilo "
                    "acerta o criador em 71,4% das transcrições dos vídeos lidos pelo gerador e em 76,9% das dos vídeos "
                    "reservados para a avaliação, deixando um vídeo reservado de fora por vez (acaso 14,3%)."}


ACENTOS = {"ne": "né", "ai": "aí", "entao": "então", "ta": "tá", "to": "tô", "ce": "cê", "ja": "já", "la": "lá",
           "tambem": "também", "serio": "sério", "alias": "aliás", "so que": "só que", "e ai": "e aí", "olha so": "olha só",
           "imagina so": "imagina só", "pois e": "pois é", "nao e": "não é", "ce sabe": "cê sabe", "voce sabe": "você sabe",
           "e isso": "é isso", "vei": "véi", "da uma": "dá uma"}


def r52_marcas() -> list[str]:
    """Nomes das marcas de fala para a tela, com acento (o extrator compara sem acento)."""
    r52 = _m()["r52"]
    return [ACENTOS.get(m, m) for m in list(r52.ORAIS_1) + list(r52.ORAIS_2)]
