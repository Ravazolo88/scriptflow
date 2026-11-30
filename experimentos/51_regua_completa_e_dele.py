"""Rodada de 04/10: régua completa × taxonomia do coorientador, critério de dois eixos e transcrição.

Protocolo fixado ANTES de rodar (para não escolher a combinação que der o maior número):

  Réguas (todas com a mesma padronização, média e desvio dos 105 vídeos reais):
    ritmo        9 traços de ritmo textual (script 15), sem modelo
    completa     ritmo + metadiscurso + abertura: os 15 traços de instrumento_pt.json menos
                 palavras_ate_lacuna, que não existe em texto gerado (mesma regra do script 38)
    dele         taxonomia do coorientador, macro + micro, só texto (script 47/48)
  Combinações relatadas, todas: dele, ritmo, completa, dele+ritmo, dele+completa. Somar duas
  réguas = somar as distâncias, cada uma dividida pela distância média entre vídeos reais.

  Rótulos: uma passada do gpt-6-luna em tudo (vídeos reais: script 30; imitações: script 42;
  roteiros: script 38 e a parte `rotular` deste script, mesma função cal.rotular).

  Testes:
    T1  identificar o criador de um vídeo real: deixando um de fora e reserva estrita; 7 e 5
    T2  "qual é o original": real × imitação com texto cru, perto do perfil do criador
    T3  arquiteturas (v2_pt A1/A2/A3 e A2 com o tema corrigido), 4 criadores; teto = reserva
    T5  A1 com exemplos: v2_pt (corpus, 01/10), a1_corpus (corpus, 04/10), a1_limpo_v3 e a1_xml
        (texto da transcrição local), acerto por repetição para medir a oscilação
    T4  critério de dois eixos com a NOSSA régua na forma: forma_ok = distância ao criador pedido
        dentro do que os vídeos reais do próprio criador têm (percentil 90, deixando um de fora);
        alvo_vence = o criador pedido é o mais próximo; conteúdo = 4-gramas do roteiro no corpus
        do criador, com e sem a regra de bordão
    bordao  4-grama que aparece em 2 ou mais vídeos do corpus do mesmo criador é expressão
        recorrente dele, não cópia de um vídeo; a cobertura é medida com e sem esses 4-gramas
    transcricao  a régua de ritmo sobre o texto da transcrição local (faster-whisper large-v3,
        script 35) em vez da do corpus (Whisper large-v3 pela API do Groq): quanto os dois textos
        diferem e se T1 e T2 mudam

Uso (venv de experimentos, no WSL):
    GASTO_RODADA=gasto_rodada_0410.json TETO_RODADA=1.20 python experimentos/51_regua_completa_e_dele.py rotular --teto 0.60
    python experimentos/51_regua_completa_e_dele.py analisar
"""
from __future__ import annotations

import argparse
import collections
import difflib
import importlib.util
import itertools
import json
import os
import pathlib
import re
import statistics as st
import sys
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
ROTULOS = DADOS / "exploratorio_rotulos_luna_pt.json"
SAIDA = DADOS / "regua_completa_resultado_pt.json"
GASTO = DADOS / os.getenv("GASTO_RODADA", "gasto_rodada_0410.json")
TETO_RODADA = float(os.getenv("TETO_RODADA", "1.20"))
PRECO = {"entrada": 0.10, "saida": 0.50}
HY = ["engajamento", "automencao", "reforcadores", "atenuadores", "atitude"]
MAC = ["gancho", "contexto", "desenvolvimento", "virada", "arremate", "cta"]
MIC = ["pergunta_retorica", "bordao", "analogia", "escalada", "enderecamento", "humor", "etapa",
       "autoridade", "atenuacao", "intensificacao"]
MESMO = {"CienciaTodoDia", "ManualDoMundo", "VoceSabia", "Nerdologia", "AtilaIamarino"}
QUATRO = ["CienciaTodoDia", "DrauzioVarella", "ManualDoMundo", "VoceSabia"]
COMBOS = {"dele": ("dele",), "ritmo": ("ritmo",), "completa": ("completa",),
          "dele+ritmo": ("dele", "ritmo"), "dele+completa": ("dele", "completa")}


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


inst = _mod("inst", "15_instrumento.py")
RIT = ["pal_sentenca", "var_sentenca", "prop_curta", "prop_longa", "densidade_virgula", "pal_por_virgula",
       "tam_palavra", "densidade_ponto", "prop_conjuncao"]
_INST = [t["traco"] if isinstance(t, dict) else t
         for t in json.loads((DADOS / "instrumento_pt.json").read_text(encoding="utf-8"))["tracos"]]
COMP = RIT + [t for t in _INST if t not in RIT and t != "palavras_ate_lacuna"]


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


# ---------------------------------------------------------------- textos ---

def reais() -> dict[str, dict]:
    out = {}
    for arquivo, particao in (("transcriptions.json", "corpus"), ("holdout.json", "holdout")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arquivo, {}).items():
            for v in vs:
                out[f"{c}|{particao}|{v['video']}"] = {"criador": c, "particao": particao, "video": v["video"],
                                                      "texto": (v.get("transcription") or "").strip()}
    return out


def gerados() -> dict[str, dict]:
    """Roteiros com texto, por chave condicao|arq|criador|video|rN."""
    out = {}
    for r in _ler(DADOS / "rodada_v2_roteiros_pt.json", {"roteiros": []})["roteiros"]:
        if r["condicao"] in ("v2_pt", "a2_com_tema") and (r.get("roteiro") or "").strip():
            k = f"{r['condicao']}|{r['arquitetura']}|{r['criador']}|{r['video']}|r{r['repeticao']}"
            out[k] = {"criador": r["criador"], "cond": r["condicao"], "arq": r["arquitetura"],
                      "rep": int(r["repeticao"]), "texto": r["roteiro"].strip(), "tokens": int(r.get("tokens_prompt") or 0)}
    for r in (_ler(DADOS / "rodada_v3_roteiros_pt.json", {"roteiros": []})["roteiros"]  # 05/10, script 58
              + _ler(DADOS / "temas_novos_roteiros_pt.json", {"roteiros": []})["roteiros"]  # 05/10, script 62
              + _ler(DADOS / "base2_roteiros_pt.json", {"roteiros": []})["roteiros"]):  # 05/10, script 67 (base 2)
        if (r.get("roteiro") or "").strip() and r.get("stage") == "done":
            k = f"{r['condicao']}|{r['arquitetura']}|{r['criador']}|{r['video']}|r{r['repeticao']}"
            out[k] = {"criador": r["criador"], "cond": r["condicao"], "arq": r["arquitetura"],
                      "rep": int(r["repeticao"]), "texto": r["roteiro"].strip(), "tokens": int(r.get("tokens_prompt") or 0)}
    for r in (_ler(DADOS / "a1_xml_roteiros_pt.json", {"roteiros": []})["roteiros"]
              + _ler(DADOS / "prosodia_roteiros_pt.json", {"roteiros": []})["roteiros"]  # 05/10, script 69
              + _ler(DADOS / "piloto_tags_roteiros_pt.json", {"roteiros": []})["roteiros"]):  # 07/10, script 73
        if (r.get("roteiro_limpo") or "").strip():
            out[r["chave"]] = {"criador": r["criador"], "cond": r["condicao"], "arq": "A1", "rep": int(r["repeticao"]),
                               "texto": r["roteiro_limpo"].strip(), "tokens": int(r.get("tokens_prompt") or 0)}
    return out


# --------------------------------------------------------------- rotular ---

def rotular(teto: float) -> None:
    from openai import OpenAI
    cal = _mod("cal", "20_calibrar_rotulador.py")
    feitos = _ler(ROTULOS, {})
    gasto = _ler(GASTO, {})
    gasto.setdefault("anotacao_usd", 0.0)
    gasto.setdefault("geracao_usd", 0.0)
    so = [c for c in os.getenv("ROTULAR_SO", "").split(",") if c]  # 08/10: limitar a algumas condições
    pend = [(k, g) for k, g in gerados().items() if f"1|gerado|{k}" not in feitos and (not so or g["cond"] in so)]
    print(f"{len(pend)} roteiros sem rótulo de metadiscurso/abertura ({3 * len(pend)} chamadas) | "
          f"gasto da rodada US$ {gasto['anotacao_usd'] + gasto['geracao_usd']:.4f}", flush=True)
    cli = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    original = cli.chat.completions.create
    trava, parar, etapa = threading.Lock(), threading.Event(), [0.0]

    def medido(*a, **kw):
        r = original(*a, **kw)
        u = getattr(r, "usage", None)
        if u:
            c = (u.prompt_tokens * PRECO["entrada"] + u.completion_tokens * PRECO["saida"]) / 1e6
            with trava:
                etapa[0] += c
                gasto["anotacao_usd"] += c
                if etapa[0] >= teto or sum(v for v in gasto.values() if isinstance(v, (int, float))) >= TETO_RODADA:
                    parar.set()
        return r
    cli.chat.completions.create = medido

    def um(t):
        k, g = t
        if parar.is_set():
            return None
        try:
            return k, cal.rotular(cli, "gpt-6-luna", {"texto": g["texto"], "abertura": " ".join(g["texto"].split()[:45])})
        except Exception as e:
            print(f"  falhou {k}: {type(e).__name__}", flush=True)
            return None

    with ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(um, pend):
            if res:
                feitos[f"1|gerado|{res[0]}"] = res[1]
    ROTULOS.write_text(json.dumps(feitos, ensure_ascii=False, indent=2), encoding="utf-8")
    GASTO.write_text(json.dumps(gasto, indent=2), encoding="utf-8")
    print(f"custo US$ {etapa[0]:.4f} | rodada US$ {gasto['anotacao_usd'] + gasto['geracao_usd']:.4f}"
          + (" | TETO ATINGIDO" if parar.is_set() else ""))


# ------------------------------------------------------------- vetores ---

def _feats(texto: str, meta: list | None, mov: dict | None, fecha: bool | None) -> dict:
    v = dict(inst.ritmo_textual(texto))
    if meta is not None:
        v.update({h: float(meta[i]) for i, h in enumerate(HY)})
        v.update({m: 1.0 if b else 0.0 for m, b in (mov or {}).items()})
        v["instala_e_fecha"] = 1.0 if fecha else 0.0
    return v


def _dele(pa) -> np.ndarray:
    out = []
    for rot, ordem in ((pa["macro"], MAC), (pa["micro"], MIC)):
        c = collections.Counter(x for x in rot if x != "O")
        v = np.array([c.get(k, 0) for k in ordem], float)
        v = v / v.sum() if v.sum() else v
        n = np.linalg.norm(v)
        out.append(0.5 * (v / n if n else v))
    return np.concatenate(out)


class Base:
    """Vetores das três réguas para vídeos reais e textos novos, na mesma padronização."""

    def __init__(self):
        self.R = reais()
        hy = _ler(DADOS / "perfis_hyland_pt.json", {})
        ab = _ler(DADOS / "abertura_pt.json", {})
        self.og = _ler(DADOS / "oratoria_coorientador_pt.json", {})
        self.F = {}
        for k, r in self.R.items():
            idk = f"{r['criador']}:{r['video']}"
            a = ab.get(idk, {})
            self.F[k] = _feats(r["texto"], hy[idk]["texto"], a.get("movimentos"), a.get("fecha"))
        M = {nome: np.array([[self.F[k][t] for t in ts] for k in self.R]) for nome, ts in (("ritmo", RIT), ("completa", COMP))}
        self.mu = {n: m.mean(axis=0) for n, m in M.items()}
        self.sd = {n: m.std(axis=0) + 1e-9 for n, m in M.items()}
        # vídeos que entraram depois da auditoria de 05/10 não têm os rótulos do coorientador (régua "dele")
        self.V = {k: self.vetores(self.F[k], self.og["reais"].get(k, {}).get("passadas", [None])[0]) for k in self.R}
        self.esc = {g: float(np.mean([np.linalg.norm(self.V[a][g] - self.V[b][g])
                                      for a, b in itertools.combinations(self.R, 2) if g in self.V[a] and g in self.V[b]]))
                    for g in ("dele", "ritmo", "completa")}

    def vetores(self, f: dict, pa: dict | None) -> dict:
        out = {"ritmo": (np.array([f[t] for t in RIT]) - self.mu["ritmo"]) / self.sd["ritmo"]}
        if all(t in f for t in COMP):
            out["completa"] = (np.array([f[t] for t in COMP]) - self.mu["completa"]) / self.sd["completa"]
        if pa is not None:
            out["dele"] = _dele(pa)
        return out

    def criador(self, k):
        return self.R[k]["criador"]

    def centro(self, c, regua, chaves, excluir=None):
        return np.mean([self.V[k][regua] for k in chaves if self.criador(k) == c and k != excluir], axis=0)

    def dist(self, vs, c, reguas, chaves, excluir=None):
        return sum(float(np.linalg.norm(vs[g] - self.centro(c, g, chaves, excluir))) / self.esc[g] for g in reguas)

    def atribuir(self, vs, conj, reguas, chaves, excluir=None):
        return min(conj, key=lambda c: self.dist(vs, c, reguas, chaves, excluir))


# ---------------------------------------------------------------- testes ---

def t1(B: Base) -> dict:
    out = {}
    criadores = sorted({B.criador(k) for k in B.R})
    for corte, conj in (("7", criadores), ("5", sorted(MESMO))):
        ks = [k for k in B.R if B.criador(k) in conj]
        corp = [k for k in ks if "|corpus|" in k]
        res = {}
        for nome, rg in COMBOS.items():
            res[nome] = round(100 * np.mean([B.atribuir(B.V[k], conj, rg, ks, k) == B.criador(k) for k in ks]), 1)
            res[nome + " (reserva)"] = round(100 * np.mean([B.atribuir(B.V[k], conj, rg, corp) == B.criador(k)
                                                            for k in ks if "|holdout|" in k]), 1)
        res["acaso"] = round(100 / len(conj), 1)
        out[corte] = res
    return out


def t2(B: Base) -> dict:
    vozes = _ler(DADOS / "texto_cru_voz_pt.json", {})
    hy = _ler(DADOS / "perfis_hyland_pt.json", {})
    abs_ = _ler(DADOS / "abertura_sintetica_pt.json", {})
    cru = B.og.get("cru", {})
    porvid = {(B.criador(k), B.R[k]["video"]): k for k in B.R}
    out = {}
    for corte, conj in (("7", None), ("5", MESMO)):
        ok = collections.defaultdict(list)
        for kc, v in vozes.items():
            c, vid = kc.split(":", 1)
            k = porvid.get((c, vid))
            if not k or (conj and c not in conj) or kc not in cru:
                continue
            a = abs_.get(kc + "|outra_voz_cru", {})
            fi = _feats(v["outra_voz_cru"], hy[kc]["outra_voz_cru"], a.get("movimentos"), a.get("fecha"))
            im = B.vetores(fi, cru[kc]["passadas"][0])
            for nome, rg in COMBOS.items():
                ok[nome].append(B.dist(B.V[k], c, rg, list(B.R), k) < B.dist(im, c, rg, list(B.R), k))
        out[corte] = {n: round(100 * np.mean(x), 1) for n, x in ok.items()}
        out[corte]["n"] = len(ok["dele"])
        out[corte]["acaso"] = 50.0
    return out


def _vetores_gerados(B: Base, G: dict) -> dict:
    rot = _ler(ROTULOS, {})
    orat = {**B.og.get("roteiros", {}), **B.og.get("xml", {}), **B.og.get("piloto", {})}
    out = {}
    for k, g in G.items():
        r = rot.get(f"1|gerado|{k}")
        f = _feats(g["texto"], r["metadiscurso"], r["movimentos"], r["fecha"]) if r else _feats(g["texto"], None, None, None)
        pa = orat.get(k, {}).get("passadas", [None])[0]
        out[k] = B.vetores(f, pa)
    return out


def t3_t5(B: Base, G: dict, VG: dict) -> dict:
    corp = [k for k in B.R if B.criador(k) in QUATRO and "|corpus|" in k]
    grupos = collections.defaultdict(lambda: collections.defaultdict(list))
    reps = collections.defaultdict(lambda: collections.defaultdict(list))
    for k, g in G.items():
        vs = VG[k]
        for nome, rg in COMBOS.items():
            if all(x in vs for x in rg):
                acerto = B.atribuir(vs, QUATRO, rg, corp) == g["criador"]
                grupos[f"{g['cond']} {g['arq']}"][nome].append(acerto)
                reps[f"{g['cond']} {g['arq']}"][(nome, g["rep"])].append(acerto)
    out = {"acaso": 25.0, "grupos": {}, "por_repeticao": {}}
    for gnome, d in sorted(grupos.items()):
        out["grupos"][gnome] = {n: {"acerto": round(100 * np.mean(x), 1), "n": len(x)} for n, x in d.items()}
        out["por_repeticao"][gnome] = {f"{n} r{r}": round(100 * np.mean(x), 1) for (n, r), x in sorted(reps[gnome].items())
                                       if n in ("ritmo", "completa")}
    teto = {}
    for nome, rg in COMBOS.items():
        teto[nome] = round(100 * np.mean([B.atribuir(B.V[k], QUATRO, rg, corp) == B.criador(k)
                                          for k in B.R if B.criador(k) in QUATRO and "|holdout|" in k]), 1)
    out["teto_reserva"] = teto
    out["tokens_entrada_medio"] = {gn: round(float(np.mean([g["tokens"] for g in G.values() if f"{g['cond']} {g['arq']}" == gn])))
                                   for gn in grupos}
    return out


# ------------------------------------------------------- dois eixos e bordão ---

def _norm(t: str) -> list[str]:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", t).split()


def _ng(p, n=4):
    return [tuple(p[i:i + n]) for i in range(len(p) - n + 1)]


def bordoes(B: Base) -> dict[str, collections.Counter]:
    """4-gramas presentes em 2+ vídeos do corpus do mesmo criador: expressões recorrentes."""
    out = {}
    for c in sorted({B.criador(k) for k in B.R}):
        cont = collections.Counter()
        for k in B.R:
            if B.criador(k) == c and "|corpus|" in k:
                cont.update(set(_ng(_norm(B.R[k]["texto"]))))
        out[c] = collections.Counter({g: n for g, n in cont.items() if n >= 2})
    return out


def conteudo(texto: str, fontes: set, recorrentes: set) -> dict:
    g = _norm(texto)
    ng = _ng(g)
    if not ng:
        return {"cob": 0.0, "cob_sem_bordao": 0.0, "maior": 0, "maior_sem_bordao": 0, "trecho": ""}

    def maior(validos):
        m, ini, i = 0, 0, 0
        while i < len(ng):
            if ng[i] in validos:
                j = i
                while j < len(ng) and ng[j] in validos:
                    j += 1
                if j - i + 3 > m:
                    m, ini = j - i + 3, i
                i = j
            else:
                i += 1
        return m, " ".join(g[ini:ini + m]) if m else ""
    u = set(ng)
    sem = fontes - recorrentes
    m1, tr1 = maior(fontes)
    m2, tr2 = maior(sem)
    return {"cob": 100 * len(u & fontes) / len(u), "cob_sem_bordao": 100 * len(u & sem) / len(u),
            "maior": m1, "maior_sem_bordao": m2, "trecho": tr1, "trecho_sem_bordao": tr2}


def t4(B: Base, G: dict, VG: dict) -> dict:
    corp = [k for k in B.R if B.criador(k) in QUATRO and "|corpus|" in k]
    bord = bordoes(B)
    fontes = {c: set().union(*[set(_ng(_norm(B.R[k]["texto"]))) for k in corp if B.criador(k) == c]) for c in QUATRO}
    exemplos_bordao = {c: [" ".join(g) for g, _ in bord[c].most_common(6)] for c in QUATRO}
    out = {"exemplos_de_bordao": exemplos_bordao, "reguas": {}}
    for nome, rg in (("ritmo", ("ritmo",)), ("completa", ("completa",)), ("dele+completa", ("dele", "completa"))):
        # limite de forma: distância (deixando um de fora) dos vídeos do corpus ao próprio criador, percentil 90
        proprias = [B.dist(B.V[k], B.criador(k), rg, corp, k) for k in corp]
        limite = float(np.percentile(proprias, 90))
        res = {"limite_forma_p90": round(limite, 3)}
        casos = {f"{g['cond']} {g['arq']}": [] for g in G.values()}
        casos["reais da reserva (controle positivo)"] = []
        for k, g in G.items():
            if not all(x in VG[k] for x in rg):
                continue
            d = {c: B.dist(VG[k], c, rg, corp) for c in QUATRO}
            ct = conteudo(g["texto"], fontes[g["criador"]], set(bord[g["criador"]]))
            casos[f"{g['cond']} {g['arq']}"].append((d, g["criador"], ct))
        for k in B.R:
            c = B.criador(k)
            if c in QUATRO and "|holdout|" in k:
                d = {x: B.dist(B.V[k], x, rg, corp) for x in QUATRO}
                casos["reais da reserva (controle positivo)"].append((d, c, conteudo(B.R[k]["texto"], fontes[c], set(bord[c]))))
        for gnome, lista in casos.items():
            if not lista:
                continue
            forma = [d[c] <= limite for d, c, _ in lista]
            vence = [min(d, key=d.get) == c for d, c, _ in lista]
            cont = [x["cob"] <= 5 and x["maior"] <= 8 for _, _, x in lista]
            cont2 = [x["cob_sem_bordao"] <= 5 and x["maior_sem_bordao"] <= 8 for _, _, x in lista]
            res[gnome] = {"n": len(lista), "forma_ok": round(100 * np.mean(forma), 1), "alvo_vence": round(100 * np.mean(vence), 1),
                          "conteudo_ok": round(100 * np.mean(cont), 1), "conteudo_ok_sem_bordao": round(100 * np.mean(cont2), 1),
                          "cobertura_media": round(float(np.mean([x["cob"] for _, _, x in lista])), 2),
                          "cobertura_sem_bordao": round(float(np.mean([x["cob_sem_bordao"] for _, _, x in lista])), 2),
                          "aprovado_tres": round(100 * np.mean([f and v and c for f, v, c in zip(forma, vence, cont2)]), 1)}
        out["reguas"][nome] = res
    # o maior trecho copiado de cada arquitetura, para exemplo
    piores = {}
    for k, g in G.items():
        ct = conteudo(g["texto"], fontes[g["criador"]], set(bord[g["criador"]]))
        gn = f"{g['cond']} {g['arq']}"
        if ct["maior_sem_bordao"] > piores.get(gn, {}).get("maior_sem_bordao", 0):
            piores[gn] = {"chave": k, "maior": ct["maior"], "maior_sem_bordao": ct["maior_sem_bordao"],
                          "trecho_sem_bordao": ct["trecho_sem_bordao"], "trecho": ct["trecho"]}
    out["maior_copia_por_grupo"] = piores
    return out


# ------------------------------------------------------------- transcrição ---

def transcricao(B: Base) -> dict:
    loc = _ler(DADOS / "palavras_largev3_pt.json", {})
    sims, F2 = [], {}
    for k, r in B.R.items():
        ws = [w["p"].strip() for w in loc.get(k, []) if w["p"].strip()]
        if not ws:
            continue
        t2 = " ".join(ws)
        sims.append(difflib.SequenceMatcher(None, _norm(r["texto"]), _norm(t2), autojunk=False).ratio())
        F2[k] = (np.array([inst.ritmo_textual(t2)[t] for t in RIT]) - B.mu["ritmo"]) / B.sd["ritmo"]
    criadores = sorted({B.criador(k) for k in B.R})
    ks = [k for k in B.R if k in F2]
    V2 = {k: {"ritmo": F2[k]} for k in ks}
    ok_corpus = [B.atribuir(B.V[k], criadores, ("ritmo",), ks, k) == B.criador(k) for k in ks]
    # atribuição com o texto local: centros também do texto local
    def atr2(k):
        return min(criadores, key=lambda c: float(np.linalg.norm(V2[k]["ritmo"] - np.mean(
            [V2[x]["ritmo"] for x in ks if B.criador(x) == c and x != k], axis=0))))
    ok_local = [atr2(k) == B.criador(k) for k in ks]
    exemplo = next(k for k in ks if k.startswith("CienciaTodoDia|corpus|"))
    return {"n": len(ks), "semelhanca_media_palavras": round(float(np.mean(sims)), 3),
            "semelhanca_min": round(float(np.min(sims)), 3),
            "t1_ritmo_texto_corpus": round(100 * np.mean(ok_corpus), 1),
            "t1_ritmo_texto_local": round(100 * np.mean(ok_local), 1),
            "frases_por_100_corpus_vs_local": [round(float(np.mean([inst.ritmo_textual(B.R[k]["texto"])["densidade_ponto"] for k in ks])), 2),
                                               round(float(np.mean([F2[k][RIT.index("densidade_ponto")] * B.sd["ritmo"][RIT.index("densidade_ponto")] + B.mu["ritmo"][RIT.index("densidade_ponto")] for k in ks])), 2)],
            "exemplo": {"corpus": B.R[exemplo]["texto"][:200],
                        "local": " ".join(w["p"] for w in loc[exemplo][:40])}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("parte", choices=["rotular", "analisar"])
    ap.add_argument("--teto", type=float, default=0.0)
    a = ap.parse_args()
    if a.parte == "rotular":
        if not 0 < a.teto <= TETO_RODADA:
            raise SystemExit(f"teto inválido: {a.teto}")
        rotular(a.teto)
        return 0
    B = Base()
    G = gerados()
    VG = _vetores_gerados(B, G)
    res = {"protocolo": {"completa": COMP, "ritmo": RIT, "combinacoes": list(COMBOS)},
           "sem_rotulo_completa": sorted({f"{g['cond']} {g['arq']}" for k, g in G.items() if "completa" not in VG[k]})}
    for nome, fn in (("t1", lambda: t1(B)), ("t2", lambda: t2(B)), ("t3_t5", lambda: t3_t5(B, G, VG)),
                     ("t4", lambda: t4(B, G, VG)), ("transcricao", lambda: transcricao(B))):
        res[nome] = fn()
        print(f"\n== {nome}\n" + json.dumps(res[nome], ensure_ascii=False, indent=1)[:6000], flush=True)
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nsalvo em {SAIDA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
