"""Análise da taxonomia de oratória do coorientador anotada pelo luna (script 47).

Perfil de um texto, como em coorientador/codigo/perfil_criador.py, na configuração
"só texto" que o relatório dele recomenda para avaliar roteiro: distribuição das
6 funções macro e dos 10 recursos micro, cada bloco com norma 1 e peso 0,5.
Distância euclidiana entre perfis.

Partes:
  t0        luna × modelo do coorientador nos 3 Shorts dele: concordância de rótulo
            e se o perfil do luna cai mais perto do perfil dele do mesmo vídeo
  ruido     distância entre passadas do mesmo vídeo (luna) contra a distância
            entre vídeos de criadores diferentes; d de Cohen como o dele
  t1        atribuição dos 105 vídeos reais deixando um de fora (7 criadores e
            os 5 do mesmo assunto), comparada com a nossa taxonomia (61,9%)
  t2        teste 2 com texto cru: o original fica mais perto do perfil do
            criador que a imitação? (nossa taxonomia: 74,3%)
  t3        arquiteturas: o roteiro "no estilo de X" fica mais perto de X?
  t4        critério de dois eixos: forma alta e pouca cópia (4-gramas)
  t5        A1 com exemplos limpos × exemplos em XML (script 50)

Sem API, sem custo. Lê dados/oratoria_coorientador_pt.json; grava
dados/oratoria_coorientador_resultado_pt.json.

Uso:
    python experimentos/48_analisar_oratoria.py t0
    python experimentos/48_analisar_oratoria.py tudo
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import pathlib
import re
import sys
import unicodedata
from collections import Counter

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
REPO = RAIZ.parent
DADOS = AQUI / "dados"
GUI = REPO / "coorientador"
ENTRADA = DADOS / "oratoria_coorientador_pt.json"
SAIDA = DADOS / "oratoria_coorientador_resultado_pt.json"
MESMO_DOMINIO = {"CienciaTodoDia", "ManualDoMundo", "VoceSabia", "Nerdologia", "AtilaIamarino"}
ARQ_CRIADORES = {"CienciaTodoDia", "DrauzioVarella", "ManualDoMundo", "VoceSabia"}

spec = importlib.util.spec_from_file_location("taxonomia_shorts", GUI / "codigo" / "taxonomia_shorts.py")
tx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tx)


# ----------------------------------------------------------------- perfil ---

def _dist(rotulos: list[str], ordem: list[str]) -> np.ndarray:
    c = Counter(x for x in rotulos if x != "O")
    v = np.array([c.get(k, 0) for k in ordem], float)
    return v / v.sum() if v.sum() else v


def perfil(micro: list[str], macro: list[str]) -> dict:
    return {"macro": _dist(macro, tx.ORDEM_MACRO), "micro": _dist(micro, tx.ORDEM_MICRO)}


def vetor(p: dict, pesos=(("macro", 0.5), ("micro", 0.5))) -> np.ndarray:
    partes = []
    for b, w in pesos:
        v = np.asarray(p[b], float)
        n = np.linalg.norm(v)
        partes.append(w * (v / n if n else v))
    return np.concatenate(partes)


def dist(a, b) -> float:
    return float(np.linalg.norm(a - b))


def media(vs):
    return np.mean(np.vstack(vs), axis=0)


def _carregar() -> dict:
    return json.loads(ENTRADA.read_text(encoding="utf-8")) if ENTRADA.exists() else {}


def vetores_da_fonte(fonte: dict, passada: int = 0) -> dict[str, np.ndarray]:
    out = {}
    for k, r in fonte.items():
        ps = r.get("passadas", [])
        if len(ps) > passada:
            out[k] = vetor(perfil(ps[passada]["micro"], ps[passada]["macro"]))
    return out


# --------------------------------------------------------------------- t0 ---

def t0(dados: dict) -> dict:
    luna = dados.get("t0", {})
    out = {"videos": {}}
    dele = {}
    for p in sorted((GUI / "dados" / "anotacoes").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        dele[p.stem] = d
    v_dele = {k: [vetor(perfil(pa["micro"], pa["macro"])) for pa in d["passadas"]] for k, d in dele.items()}
    for k, r in luna.items():
        if k not in dele:
            continue
        d = dele[k]
        # rótulo de maioria das 5 passadas dele
        maj_macro = [Counter(col).most_common(1)[0][0] for col in zip(*[pa["macro"] for pa in d["passadas"]])]
        maj_micro = [Counter(col).most_common(1)[0][0] for col in zip(*[pa["micro"] for pa in d["passadas"]])]
        lm, lu = r["passadas"][0]["macro"], r["passadas"][0]["micro"]
        acordo_macro = float(np.mean([a == b for a, b in zip(lm, maj_macro)]))
        marc_l = {i for i, x in enumerate(lu) if x != "O"}
        marc_d = {i for i, x in enumerate(maj_micro) if x != "O"}
        inter = marc_l & marc_d
        mesma_cat = sum(lu[i] == maj_micro[i] for i in inter)
        v_l = vetor(perfil(lu, lm))
        out["videos"][k] = {
            "acordo_macro": round(acordo_macro, 3),
            "palavras_marcadas_luna": len(marc_l), "palavras_marcadas_dele": len(marc_d),
            "sobreposicao_marcas": len(inter), "mesma_categoria_na_sobreposicao": mesma_cat,
            "macro_luna": lm, "macro_dele": maj_macro,
            "micro_luna": dict(Counter(x for x in lu if x != "O")),
            "micro_dele": dict(Counter(x for x in maj_micro if x != "O")),
            "dist_luna_ao_mesmo_video_dele": round(dist(v_l, media(v_dele[k])), 3),
            "dist_luna_aos_outros_videos_dele": {o: round(dist(v_l, media(v_dele[o])), 3)
                                                  for o in v_dele if o != k},
        }
    # ruído dele na configuração só texto, para a escala
    intra = [dist(a, b) for vs in v_dele.values() for a, b in itertools.combinations(vs, 2)]
    entre = [dist(a, b) for g1, g2 in itertools.combinations(v_dele, 2) for a in v_dele[g1] for b in v_dele[g2]]
    out["escala_dele_so_texto"] = {"intra": round(float(np.mean(intra)), 3), "entre": round(float(np.mean(entre)), 3)}
    acertos = sum(min(v["dist_luna_aos_outros_videos_dele"].values()) > v["dist_luna_ao_mesmo_video_dele"]
                  for v in out["videos"].values())
    out["luna_mais_perto_do_mesmo_video"] = f"{acertos}/{len(out['videos'])}"
    return out


# ------------------------------------------------- nossa régua (ritmo) ---

def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


RITMO = ["pal_sentenca", "var_sentenca", "prop_curta", "prop_longa", "densidade_virgula",
         "pal_por_virgula", "tam_palavra", "densidade_ponto", "prop_conjuncao"]


def textos_reais() -> dict[str, dict]:
    """Transcrições do corpus (as que a nossa taxonomia sempre usou), na chave do script 35."""
    out = {}
    for arquivo, particao in (("transcriptions.json", "corpus"), ("holdout.json", "holdout")):
        for c, vs in json.loads((RAIZ / "corpus" / "pt" / arquivo).read_text(encoding="utf-8")).items():
            for v in vs:
                out[f"{c}|{particao}|{v['video']}"] = {"criador": c, "particao": particao,
                                                      "texto": (v.get("transcription") or "").strip()}
    return out


class Ritmo:
    """Régua só de ritmo (como os scripts 38 e 41), padronizada nos 105 vídeos reais."""

    def __init__(self, reais: dict[str, dict]):
        self.inst = _mod("inst", "15_instrumento.py")
        F = [self._f(r["texto"]) for r in reais.values()]
        self.mu, self.sd = np.mean(F, axis=0), np.std(F, axis=0) + 1e-9

    def _f(self, texto):
        d = self.inst.ritmo_textual(texto)
        return np.array([d[t] for t in RITMO], float)

    def __call__(self, texto) -> np.ndarray:
        return (self._f(texto) - self.mu) / self.sd


# ------------------------------------------------------------ utilidades ---

def _escala(vs: dict[str, np.ndarray]) -> float:
    """Distância média entre vídeos, para somar réguas de escalas diferentes."""
    ks = list(vs)
    ds = [dist(vs[a], vs[b]) for a, b in itertools.combinations(ks, 2)]
    return float(np.mean(ds)) or 1.0


def _atribuir(alvo_vs: dict[str, np.ndarray], base: dict[str, tuple[str, dict]], criadores, excluir=None):
    """Centroide mais próximo. base: chave -> (criador, {régua: vetor}); alvo_vs: {régua: vetor}."""
    melhor, menor = None, 1e9
    for c in criadores:
        d = 0.0
        for regua, v in alvo_vs.items():
            vs = [r[regua] for k, (cc, r) in base.items() if cc == c and k != excluir and regua in r]
            d += dist(v, media(vs)) / ESCALAS[regua]
        if d < menor:
            melhor, menor = c, d
    return melhor


ESCALAS: dict[str, float] = {}
REGUAS = {"dele": ("dele",), "nossa": ("nossa",), "juntas": ("dele", "nossa")}


def preparar(dados):
    reais_txt = textos_reais()
    rit = Ritmo(reais_txt)
    reais = dados.get("reais", {})
    base = {}
    for k, r in reais.items():
        if not r.get("passadas") or k not in reais_txt:
            continue
        pa = r["passadas"][0]
        base[k] = (k.split("|")[0], {"dele": vetor(perfil(pa["micro"], pa["macro"])),
                                     "nossa": rit(reais_txt[k]["texto"])})
    for regua in ("dele", "nossa"):
        ESCALAS[regua] = _escala({k: r[regua] for k, (_, r) in base.items()})
    return base, rit, reais_txt


# ------------------------------------------------------------------ ruído ---

def ruido(dados) -> dict:
    reais = dados.get("reais", {})
    passadas = {k: [vetor(perfil(p["micro"], p["macro"])) for p in r["passadas"]]
                for k, r in reais.items() if len(r.get("passadas", [])) >= 2}
    if not passadas:
        return {"erro": "sem vídeos com 2+ passadas"}
    intra = [dist(a, b) for vs in passadas.values() for a, b in itertools.combinations(vs, 2)]
    um = {k: r["passadas"][0] for k, r in reais.items() if r.get("passadas")}
    v1 = {k: vetor(perfil(p["micro"], p["macro"])) for k, p in um.items()}
    cri = {k: k.split("|")[0] for k in v1}
    mesmo_criador = [dist(v1[a], v1[b]) for a, b in itertools.combinations(v1, 2) if cri[a] == cri[b]]
    outro_criador = [dist(v1[a], v1[b]) for a, b in itertools.combinations(v1, 2) if cri[a] != cri[b]]

    def d_cohen(x, y):
        return (np.mean(y) - np.mean(x)) / np.sqrt((np.var(x) + np.var(y)) / 2 + 1e-12)
    return {"videos_com_passadas": len(passadas),
            "ruido_anotador": round(float(np.mean(intra)), 3),
            "mesmo_criador_outro_video": round(float(np.mean(mesmo_criador)), 3),
            "criadores_diferentes": round(float(np.mean(outro_criador)), 3),
            "d_ruido_vs_criadores": round(float(d_cohen(intra, outro_criador)), 2),
            "d_mesmo_criador_vs_criadores": round(float(d_cohen(mesmo_criador, outro_criador)), 2),
            "referencia_dele_so_texto": {"ruido": 0.238, "entre": 0.628, "d": 4.95}}


# --------------------------------------------------------------------- t1 ---

def t1(dados) -> dict:
    base, _, _ = preparar(dados)
    criadores = sorted({c for c, _ in base.values()})
    out = {"n_videos": len(base)}
    for corte, conj in (("7", criadores), ("5", sorted(MESMO_DOMINIO))):
        itens = {k: v for k, v in base.items() if v[0] in conj}
        res = {}
        for nome, reguas in REGUAS.items():
            ok = [(_atribuir({g: r[g] for g in reguas}, itens, conj, excluir=k) == c) for k, (c, r) in itens.items()]
            res[nome] = round(100 * float(np.mean(ok)), 1)
        # reserva estrita: perfis com o corpus, teste nos vídeos da reserva
        corp = {k: v for k, v in itens.items() if "|corpus|" in k}
        for nome, reguas in REGUAS.items():
            ok = [(_atribuir({g: r[g] for g in reguas}, corp, conj) == c)
                  for k, (c, r) in itens.items() if "|holdout|" in k]
            res[f"{nome}_reserva"] = round(100 * float(np.mean(ok)), 1) if ok else None
        res["acaso"] = round(100 / len(conj), 1)
        out[corte] = res
    return out


# --------------------------------------------------------------------- t2 ---

def t2(dados) -> dict:
    base, rit, reais_txt = preparar(dados)
    cru = dados.get("cru", {})
    vozes = json.loads((DADOS / "texto_cru_voz_pt.json").read_text(encoding="utf-8"))
    por_video = {k.split("|")[2]: k for k in base}
    out = {}
    for corte, conj in (("7", None), ("5", MESMO_DOMINIO)):
        ok = {n: [] for n in REGUAS}
        for kc, r in cru.items():
            criador, video = kc.split(":", 1)
            k = por_video.get(video)
            if not k or not r.get("passadas") or (conj and criador not in conj):
                continue
            pa = r["passadas"][0]
            imit = {"dele": vetor(perfil(pa["micro"], pa["macro"])), "nossa": rit(vozes[kc]["outra_voz_cru"])}
            real = base[k][1]
            for nome, reguas in REGUAS.items():
                d_real = d_imit = 0.0
                for g in reguas:
                    cen = media([rr[g] for kk, (cc, rr) in base.items() if cc == criador and kk != k])
                    d_real += dist(real[g], cen) / ESCALAS[g]
                    d_imit += dist(imit[g], cen) / ESCALAS[g]
                ok[nome].append(d_real < d_imit)
        out[corte] = {n: round(100 * float(np.mean(v)), 1) for n, v in ok.items() if v}
        out[corte]["n"] = len(ok["dele"])
        out[corte]["acaso"] = 50.0
    out["referencia_nossa_regua_completa_script42"] = {"7": 74.3, "5": 68.0}
    return out


# --------------------------------------------------------------------- t3 ---

def t3(dados) -> dict:
    base, rit, reais_txt = preparar(dados)
    rot = dados.get("roteiros", {})
    regs = json.loads((DADOS / "rodada_v2_roteiros_pt.json").read_text(encoding="utf-8"))["roteiros"]
    textos = {f"{r['condicao']}|{r['arquitetura']}|{r['criador']}|{r['video']}|r{r['repeticao']}": r["roteiro"]
              for r in regs}
    conj = sorted(ARQ_CRIADORES)
    corp = {k: v for k, v in base.items() if v[0] in conj and "|corpus|" in k}
    out = {"acaso": 25.0}
    grupos: dict[str, dict[str, list]] = {}
    for k, r in rot.items():
        if not r.get("passadas"):
            continue
        cond, arq, criador = k.split("|")[:3]
        pa = r["passadas"][0]
        vs = {"dele": vetor(perfil(pa["micro"], pa["macro"])), "nossa": rit(textos[k])}
        g = grupos.setdefault(f"{cond} {arq}", {n: [] for n in REGUAS})
        for nome, reguas in REGUAS.items():
            g[nome].append(_atribuir({x: vs[x] for x in reguas}, corp, conj) == criador)
    for g, v in sorted(grupos.items()):
        out[g] = {n: round(100 * float(np.mean(x)), 1) for n, x in v.items()}
        out[g]["n"] = len(v["dele"])
    teto = {n: [] for n in REGUAS}
    for k, (c, r) in base.items():
        if c in conj and "|holdout|" in k:
            for nome, reguas in REGUAS.items():
                teto[nome].append(_atribuir({x: r[x] for x in reguas}, corp, conj) == c)
    out["teto_videos_reais_da_reserva"] = {n: round(100 * float(np.mean(x)), 1) for n, x in teto.items()}
    out["referencia_nossa_script38"] = {"v2_pt A1": 44, "v2_pt A2": 33, "v2_pt A3": 50, "a2_com_tema A2": 39}
    return out


# --------------------------------------------------------------------- t4 ---

def _norm(texto: str) -> list[str]:
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", t).split()


def _ngramas(p, n=4):
    return {tuple(p[i:i + n]) for i in range(len(p) - n + 1)}


def _conteudo(gerado: str, fontes: list[str], n=4) -> tuple[float, int]:
    g = _norm(gerado)
    nf = set().union(*[_ngramas(_norm(f), n) for f in fontes]) if fontes else set()
    ng = _ngramas(g, n)
    if not ng:
        return 0.0, 0
    maior, i = 0, 0
    while i < len(g) - n + 1:
        if tuple(g[i:i + n]) in nf:
            j = i
            while j < len(g) - n + 1 and tuple(g[j:j + n]) in nf:
                j += 1
            maior = max(maior, j - i + n - 1)
            i = j
        else:
            i += 1
    return 100 * len(ng & nf) / len(ng), maior


def t4(dados) -> dict:
    base, rit, reais_txt = preparar(dados)
    conj = sorted(ARQ_CRIADORES)
    v = {k: r["dele"] for k, (c, r) in base.items()}
    cri = {k: c for k, (c, r) in base.items()}
    # calibração: forma (100 × (1 − distância)) do vídeo real ao perfil do próprio criador e ao dos outros
    def forma(a, b):
        return 100 * (1 - dist(a, b))
    proprio, outros = [], []
    for k in v:
        for c in conj:
            if cri[k] not in conj:
                continue
            cen = media([v[kk] for kk in v if cri[kk] == c and kk != k and "|corpus|" in kk])
            (proprio if c == cri[k] else outros).append(forma(v[k], cen))
    piso = float(np.percentile(proprio, 10))
    # cópia: 4-gramas dos vídeos reais da reserva contra o corpus do próprio criador (deveria ser ~0)
    corpus_txt = {c: [r["texto"] for k, r in reais_txt.items() if r["criador"] == c and r["particao"] == "corpus"]
                  for c in conj}
    cob_reais = [_conteudo(r["texto"], corpus_txt[r["criador"]])[0] for k, r in reais_txt.items()
                 if r["criador"] in conj and r["particao"] == "holdout"]
    regs = json.loads((DADOS / "rodada_v2_roteiros_pt.json").read_text(encoding="utf-8"))["roteiros"]
    textos = {f"{r['condicao']}|{r['arquitetura']}|{r['criador']}|{r['video']}|r{r['repeticao']}": r["roteiro"]
              for r in regs}
    cents = {c: media([v[k] for k in v if cri[k] == c and "|corpus|" in k]) for c in conj}
    grupos: dict[str, list] = {}
    for k, r in dados.get("roteiros", {}).items():
        if not r.get("passadas"):
            continue
        cond, arq, criador = k.split("|")[:3]
        pa = r["passadas"][0]
        vg = vetor(perfil(pa["micro"], pa["macro"]))
        f = forma(vg, cents[criador])
        alvo_vence = all(f > forma(vg, cents[o]) for o in conj if o != criador)
        cob, maior = _conteudo(textos[k], corpus_txt[criador])
        grupos.setdefault(f"{cond} {arq}", []).append(
            {"forma": f, "forma_ok": f >= piso, "alvo_vence": alvo_vence,
             "cobertura": cob, "maior_trecho": maior, "conteudo_ok": cob <= 5 and maior <= 8})
    out = {"piso_forma_p10_do_proprio_criador": round(piso, 1),
           "forma_real_ao_proprio_criador": round(float(np.mean(proprio)), 1),
           "forma_real_aos_outros_criadores": round(float(np.mean(outros)), 1),
           "cobertura_4gramas_reais_da_reserva_media": round(float(np.mean(cob_reais)), 2),
           "grupos": {}}
    for g, xs in sorted(grupos.items()):
        out["grupos"][g] = {
            "n": len(xs), "forma_media": round(float(np.mean([x["forma"] for x in xs])), 1),
            "forma_ok_pct": round(100 * np.mean([x["forma_ok"] for x in xs]), 1),
            "alvo_vence_pct": round(100 * np.mean([x["alvo_vence"] for x in xs]), 1),
            "conteudo_ok_pct": round(100 * np.mean([x["conteudo_ok"] for x in xs]), 1),
            "cobertura_media": round(float(np.mean([x["cobertura"] for x in xs])), 2),
            "aprovado_pct": round(100 * np.mean([x["forma_ok"] and x["conteudo_ok"] and x["alvo_vence"]
                                                 for x in xs]), 1)}
    return out


# --------------------------------------------------------------------- t5 ---

def t5(dados) -> dict:
    """A1 com exemplos limpos (large-v3) × exemplos em XML × a v2_pt da rodada."""
    base, rit, reais_txt = preparar(dados)
    conj = sorted(ARQ_CRIADORES)
    corp = {k: v for k, v in base.items() if v[0] in conj and "|corpus|" in k}
    cents = {c: media([r["dele"] for k, (cc, r) in corp.items() if cc == c]) for c in conj}
    gerados = {r["chave"]: r for r in json.loads((DADOS / "a1_xml_roteiros_pt.json").read_text(encoding="utf-8"))["roteiros"]}
    regs = json.loads((DADOS / "rodada_v2_roteiros_pt.json").read_text(encoding="utf-8"))["roteiros"]
    v2 = {f"{r['condicao']}|{r['arquitetura']}|{r['criador']}|{r['video']}|r{r['repeticao']}": r for r in regs
          if r["condicao"] == "v2_pt" and r["arquitetura"] == "A1"}
    fontes = [("v2_pt A1 (referência, transcrição antiga)", dados.get("roteiros", {}), v2, "roteiro"),
              ("a1_limpo_v3", {k: v for k, v in dados.get("xml", {}).items() if k.startswith("a1_limpo_v3")},
               gerados, "roteiro_limpo"),
              ("a1_xml", {k: v for k, v in dados.get("xml", {}).items() if k.startswith("a1_xml")},
               gerados, "roteiro_limpo")]
    out = {"acaso": 25.0}
    for nome, anot, textos, campo in fontes:
        acc = {n: [] for n in REGUAS}
        forma, vence, palavras, vazou = [], [], [], []
        for k, r in anot.items():
            if k not in textos or not r.get("passadas"):
                continue
            criador = k.split("|")[2]
            pa = r["passadas"][0]
            vs = {"dele": vetor(perfil(pa["micro"], pa["macro"])), "nossa": rit(textos[k][campo])}
            for n, reguas in REGUAS.items():
                acc[n].append(_atribuir({x: vs[x] for x in reguas}, corp, conj) == criador)
            f = 100 * (1 - dist(vs["dele"], cents[criador]))
            forma.append(f)
            vence.append(all(f > 100 * (1 - dist(vs["dele"], cents[o])) for o in conj if o != criador))
            palavras.append(len(textos[k][campo].split()))
            vazou.append(bool(textos[k].get("vazou_tag")))
        if not forma:
            continue
        out[nome] = {**{n: round(100 * float(np.mean(x)), 1) for n, x in acc.items()},
                     "n": len(forma), "forma_media": round(float(np.mean(forma)), 1),
                     "alvo_vence_pct": round(100 * float(np.mean(vence)), 1),
                     "palavras_media": round(float(np.mean(palavras)), 1),
                     "vazou_tag_pct": round(100 * float(np.mean(vazou)), 1)}
    return out


def main() -> int:
    partes = sys.argv[1:] or ["tudo"]
    dados = _carregar()
    res = json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {}
    tudo = "tudo" in partes
    for nome, fn in (("ruido", ruido), ("t1", t1), ("t2", t2), ("t3", t3), ("t4", t4), ("t5", t5)):
        if nome in partes or tudo:
            if not dados.get("reais") or (nome == "t5" and not dados.get("xml")):
                print(f"{nome}: faltam anotações")
                continue
            res[nome] = fn(dados)
            print(f"\n{nome.upper()}")
            print(json.dumps(res[nome], ensure_ascii=False, indent=1))
    if "t0" in partes or tudo:
        res["t0"] = t0(dados)
        r = res["t0"]
        print("T0 — luna × modelo do coorientador (maioria de 5 passadas)")
        for k, v in r["videos"].items():
            print(f"  {k[:34]:<36} macro igual {v['acordo_macro']:.0%} | marcas micro luna {v['palavras_marcadas_luna']}"
                  f" dele {v['palavras_marcadas_dele']} juntas {v['sobreposicao_marcas']} (mesma categoria "
                  f"{v['mesma_categoria_na_sobreposicao']}) | dist mesmo vídeo {v['dist_luna_ao_mesmo_video_dele']}"
                  f" outros {v['dist_luna_aos_outros_videos_dele']}")
            print(f"      micro luna {v['micro_luna']}\n      micro dele {v['micro_dele']}")
        print(f"  escala dele (só texto): intra {r['escala_dele_so_texto']['intra']} entre {r['escala_dele_so_texto']['entre']}")
        print(f"  perfil do luna mais perto do mesmo vídeo dele: {r['luna_mais_perto_do_mesmo_video']}")
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
