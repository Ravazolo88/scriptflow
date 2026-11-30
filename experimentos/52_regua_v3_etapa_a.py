"""Rodada de 05/10, etapa A (sem API): traços novos, distâncias, impostores e explicações.

Plano e base teórica em o material de acompanhamento (não incluído) (documento da rodada de
05/10). Protocolo fixado ANTES de rodar; todas as variantes são relatadas.

Famílias de traços (todas padronizadas pela média e desvio dos 84 vídeos do corpus):
  ritmo, completa, dele   as de antes (script 51)
  oral    H2   ~55 marcas de oralidade (né, tipo, aí, a gente, pra, tá, olha só...), por 100 palavras
               (Aggazzotti e Smith 2025; marcadores discursivos, Risso, Silva e Urbano 2006)
  mfw     H2   as 150 palavras mais frequentes do corpus, frequência relativa (Delta de Burrows)
  pos     H2b  classes gramaticais (17) e os 60 pares de classes mais comuns, spaCy pt_core_news_sm
               (Topic Confusion Task, Altakrori et al. 2021; Sousa-Silva et al. 2010)
  mask    H1   texto com o assunto mascarado: palavra fora das 100 mais frequentes vira "*";
               trigramas de caracteres desse texto, os 300 mais comuns (Stamatatos 2017)

Formas de medir a distância ao perfil do criador (H4), escolhidas por família no T1:
  euclid (a atual), cosseno (Cosine Delta, Evert et al. 2017), mahal (Mahalanobis com covariância
  dentro do criador encolhida por Ledoit-Wolf) e lda (análise discriminante com encolhimento). As
  que aprendem algo (mahal, lda) são ajustadas só com os vídeos de treino de cada rodada.
  Regra: troca a forma se ganhar >= 3 pontos no T1 deixando um de fora E na reserva.

Testes: T1 (7 e 5, um de fora e reserva), T2 (original × imitação), T3 (arquiteturas, 4 criadores).
H3 robustez ao transcritor: T1 com o texto do corpus (Groq) e com o local (faster-whisper);
   "robusta" = muda <= 5 pontos.
H5 impostores (Koppel e Winter 2014): 200 sorteios de metade dos traços; nota = fração em que o
   criador pedido vence os outros e o "criador genérico" (média de todos). Calibração com vídeos
   reais da reserva; arquiteturas com faixa de variação por reamostragem pareada por tema.
H6 genericidade e erro por assunto. H10 explicações dos resultados em aberto.

Uso (venv de experimentos, no WSL):  python experimentos/52_regua_v3_etapa_a.py
"""
from __future__ import annotations

import collections
import hashlib
import importlib.util
import itertools
import json
import pathlib
import re
import sys

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
DADOS = AQUI / "dados"
SAIDA = DADOS / "regua_v3_etapa_a_pt.json"
CACHE_POS = DADOS / "pos_cache_pt.json"
RNG = np.random.default_rng(5)


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


r51 = _mod("r51", "51_regua_completa_e_dele.py")
QUATRO, MESMO = r51.QUATRO, r51.MESMO

ORAIS_1 = """ne tipo ai entao olha cara galera gente pessoal pra pro pros pras ta to tava tamo ce beleza sabe
entendeu bom enfim serio inclusive alias basicamente literalmente simplesmente assim nossa caramba putz
uau ok certo viu bora mano vei galerinha agora ja la aqui isso mesmo tambem""".split()
ORAIS_2 = ["a gente", "ou seja", "so que", "e ai", "olha so", "imagina so", "pois e", "na verdade",
           "por exemplo", "quer dizer", "sabe o", "ce sabe", "voce sabe", "da uma", "tipo assim", "e tal",
           "nao e", "e isso"]


def toks(t: str) -> list[str]:
    return r51._norm(t)


# ------------------------------------------------------------- famílias ---

class Familias:
    def __init__(self, B):
        self.B = B
        corp = [k for k in B.R if "|corpus|" in k]
        cont = collections.Counter(w for k in corp for w in toks(B.R[k]["texto"]))
        self.mfw = [w for w, _ in cont.most_common(150)]
        self.top100 = set(w for w, _ in cont.most_common(100))
        tri = collections.Counter()
        for k in corp:
            tri.update(self._tri(B.R[k]["texto"]))
        self.tri = [g for g, _ in tri.most_common(300)]
        self.pos_cache = json.loads(CACHE_POS.read_text(encoding="utf-8")) if CACHE_POS.exists() else {}
        self._nlp = None
        posbi = collections.Counter()
        for k in corp:
            tags = self.tags(B.R[k]["texto"])
            posbi.update(zip(tags, tags[1:]))
        self.posbi = [f"{a}_{b}" for (a, b), _ in posbi.most_common(60)]
        self.UPOS = ["ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ", "NOUN", "NUM", "PART", "PRON", "PROPN",
                     "PUNCT", "SCONJ", "SYM", "VERB", "X"]

    def _tri(self, t):
        palavras = re.findall(r"\w+|[^\w\s]", t.lower())
        dist = " ".join(w if (not w[0].isalnum() or r51._norm(w) and r51._norm(w)[0] in self.top100) else "*" for w in palavras) \
            if hasattr(self, "top100") else ""
        return [dist[i:i + 3] for i in range(len(dist) - 2)]

    def tags(self, t):
        h = hashlib.sha1(t.encode("utf-8")).hexdigest()[:16]
        if h not in self.pos_cache:
            if self._nlp is None:
                import spacy
                self._nlp = spacy.load("pt_core_news_sm", disable=["ner", "lemmatizer"])
            self.pos_cache[h] = [w.pos_ for w in self._nlp(t)]
        return self.pos_cache[h]

    def salvar_cache(self):
        CACHE_POS.write_text(json.dumps(self.pos_cache), encoding="utf-8")

    def vetor(self, fam: str, texto: str) -> np.ndarray:
        if fam == "oral":
            ws = toks(texto)
            n = max(len(ws), 1)
            bi = collections.Counter(" ".join(p) for p in zip(ws, ws[1:]))
            c = collections.Counter(ws)
            return np.array([100 * c[w] / n for w in ORAIS_1] + [100 * bi[b] / n for b in ORAIS_2])
        if fam == "mfw":
            ws = toks(texto)
            c = collections.Counter(ws)
            n = max(len(ws), 1)
            return np.array([c[w] / n for w in self.mfw])
        if fam == "mask":
            c = collections.Counter(self._tri(texto))
            n = max(sum(c.values()), 1)
            return np.array([c[g] / n for g in self.tri])
        if fam == "pos":
            tags = self.tags(texto)
            n = max(len(tags), 1)
            c = collections.Counter(tags)
            b = collections.Counter(f"{x}_{y}" for x, y in zip(tags, tags[1:]))
            return np.array([c[u] / n for u in self.UPOS] + [b[g] / n for g in self.posbi])
        raise KeyError(fam)


# ------------------------------------------------------------ medidas ---

class Medida:
    """Vetores padronizados de uma família e distância a perfis de criador por um método."""

    def __init__(self, nome, reais: dict, metodo="euclid"):
        self.nome, self.metodo = nome, metodo
        corp = [k for k in reais if "|corpus|" in k]
        M = np.vstack([reais[k] for k in corp])
        # 05/10: traço que não varia no corpus (ex.: "pois é", que nenhum criador usa) sai da medida. Com
        # desvio ~0, um texto que o usa ganhava valor padronizado da ordem de 1e9, as distâncias a todos os
        # criadores empatavam e o "mais próximo" virava o primeiro da lista.
        self.ok = M.std(axis=0) > 1e-9
        self.mu, self.sd = M.mean(axis=0)[self.ok], M.std(axis=0)[self.ok]
        self.X = {k: self.z(v) for k, v in reais.items()}
        self._fit = {}

    def z(self, v):
        return (np.asarray(v, float)[self.ok] - self.mu) / self.sd

    def _ajuste(self, treino: tuple, crit):
        chave = (treino, crit)
        if chave in self._fit:
            return self._fit[chave]
        cs = sorted(set(crit(k) for k in treino))
        cen = {c: np.mean([self.X[k] for k in treino if crit(k) == c], axis=0) for c in cs}
        extra = None
        if self.metodo == "mahal":
            from sklearn.covariance import LedoitWolf
            R = np.vstack([self.X[k] - cen[crit(k)] for k in treino])
            extra = np.linalg.pinv(LedoitWolf().fit(R).covariance_)
        elif self.metodo == "lda":
            from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
            lda = LinearDiscriminantAnalysis(solver="eigen", shrinkage="auto")
            lda.fit(np.vstack([self.X[k] for k in treino]), [crit(k) for k in treino])
            extra = lda
            cen = {c: np.mean([lda.transform(self.X[k][None])[0] for k in treino if crit(k) == c], axis=0) for c in cs}
        self._fit[chave] = (cen, extra)
        return self._fit[chave]

    def dists(self, x, treino: tuple, crit) -> dict:
        cen, extra = self._ajuste(treino, crit)
        out = {}
        for c, m in cen.items():
            if self.metodo == "euclid":
                out[c] = float(np.linalg.norm(x - m))
            elif self.metodo == "cos":
                out[c] = float(1 - x @ m / (np.linalg.norm(x) * np.linalg.norm(m) + 1e-12))
            elif self.metodo == "mahal":
                d = x - m
                out[c] = float(np.sqrt(max(d @ extra @ d, 0)))
            elif self.metodo == "lda":
                out[c] = float(np.linalg.norm(extra.transform(x[None])[0] - m))
        return out


def escala(med: Medida, B) -> float:
    corp = tuple(k for k in B.R if "|corpus|" in k)
    ds = [np.mean(list(med.dists(med.X[k], corp, B.criador).values())) for k in list(B.R)[::3]]
    return float(np.mean(ds)) or 1.0


def combinar(meds, esc, vets: dict, treino, crit, conj) -> dict:
    """Soma das distâncias normalizadas de várias medidas; vets: nome -> vetor z do texto."""
    tot = {c: 0.0 for c in conj}
    for m in meds:
        d = m.dists(vets[m.nome], treino, crit)
        for c in conj:
            tot[c] += d[c] / esc[m.nome]
    return tot


# -------------------------------------------------------------- testes ---

def t1(B, meds, esc, conj, modo):
    crit = B.criador
    ks = [k for k in B.R if crit(k) in conj]
    ok = []
    for k in ks:
        if modo == "um_fora":
            treino = tuple(x for x in ks if x != k)
        else:
            if "|holdout|" not in k:
                continue
            treino = tuple(x for x in ks if "|corpus|" in x)
        d = combinar(meds, esc, {m.nome: m.X[k] for m in meds}, treino, crit, conj)
        ok.append(min(d, key=d.get) == crit(k))
    return round(100 * float(np.mean(ok)), 1)


def t1_todos(B, meds, esc):
    crs = sorted({B.criador(k) for k in B.R})
    return {"7": t1(B, meds, esc, crs, "um_fora"), "7 reserva": t1(B, meds, esc, crs, "reserva"),
            "5": t1(B, meds, esc, sorted(MESMO), "um_fora"), "5 reserva": t1(B, meds, esc, sorted(MESMO), "reserva")}


# ---------------------------------------------------------------- main ---

def main() -> int:
    B = r51.Base()
    FAM = Familias(B)
    G = r51.gerados()
    VG = r51._vetores_gerados(B, G)
    vozes = json.loads((DADOS / "texto_cru_voz_pt.json").read_text(encoding="utf-8"))
    dificil = {r["id"]: r for r in json.loads((DADOS / "dificil_pt.json").read_text(encoding="utf-8"))}
    loc = json.loads((DADOS / "palavras_largev3_pt.json").read_text(encoding="utf-8"))
    texto_local = {k: " ".join(w["p"].strip() for w in loc.get(k, []) if w["p"].strip()) for k in B.R}
    res = {"protocolo": __doc__.split("Uso")[0]}

    # vetores crus de cada família para reais, gerados e imitações
    NOVAS = ["oral", "mfw", "pos", "mask"]
    cru = {f: {k: FAM.vetor(f, B.R[k]["texto"]) for k in B.R} for f in NOVAS}
    cru["ritmo"] = {k: B.F[k] and np.array([B.F[k][t] for t in r51.RIT]) for k in B.R}
    cru["completa"] = {k: np.array([B.F[k][t] for t in r51.COMP]) for k in B.R}
    cru["dele"] = {k: B.V[k]["dele"] for k in B.R}
    FAM.salvar_cache()

    def vet_texto(fam, texto, vg=None):
        if fam in NOVAS:
            return FAM.vetor(fam, texto)
        if fam == "ritmo":
            return np.array([r51.inst.ritmo_textual(texto)[t] for t in r51.RIT])
        raise KeyError(fam)

    # ------------------------------------------------ H4: método por família, no T1
    metodos = ["euclid", "cos", "mahal", "lda"]
    h4, escolha = {}, {}
    for fam in ["ritmo", "completa", "dele"] + NOVAS:
        h4[fam] = {}
        for met in metodos:
            m = Medida(fam, cru[fam], met)
            e = {fam: escala(m, B)}
            h4[fam][met] = t1_todos(B, [m], e)
            print(f"H4 {fam:8s} {met:6s} {h4[fam][met]}", flush=True)
        base = h4[fam]["euclid"]
        melhor = "euclid"
        for met in metodos[1:]:
            r = h4[fam][met]
            if r["7"] - base["7"] >= 3 and r["7 reserva"] - base["7 reserva"] >= 3 and \
                    r["7"] + r["7 reserva"] > h4[fam][melhor]["7"] + h4[fam][melhor]["7 reserva"]:
                melhor = met
        escolha[fam] = melhor
    res["h4_metodos_t1"] = h4
    res["h4_escolha"] = escolha
    MED = {fam: Medida(fam, cru[fam], escolha[fam]) for fam in cru}
    ESC = {fam: escala(MED[fam], B) for fam in MED}

    # ------------------------------------------------ T1 por combinação
    combos = {"ritmo": ["ritmo"], "completa": ["completa"], "oral": ["oral"], "mfw": ["mfw"], "pos": ["pos"],
              "mask": ["mask"], "oral+mfw": ["oral", "mfw"], "completa+oral": ["completa", "oral"],
              "completa+mfw": ["completa", "mfw"], "completa+pos": ["completa", "pos"],
              "completa+mask": ["completa", "mask"], "completa+oral+mfw": ["completa", "oral", "mfw"],
              "completa+oral+mfw+pos": ["completa", "oral", "mfw", "pos"],
              "sem_modelo: ritmo+oral+mfw+pos": ["ritmo", "oral", "mfw", "pos"]}
    res["t1"] = {}
    for nome, fams in combos.items():
        res["t1"][nome] = t1_todos(B, [MED[f] for f in fams], ESC)
        print(f"T1 {nome:32s} {res['t1'][nome]}", flush=True)

    # ------------------------------------------------ H3 robustez ao transcritor
    res["h3"] = {}
    for fam in ["ritmo"] + NOVAS:
        crul = {k: vet_texto(fam, texto_local[k]) for k in B.R}
        ml = Medida(fam, crul, escolha[fam])
        el = {fam: escala(ml, B)}
        a = res["t1"][fam]["7"]
        b = t1_todos(B, [ml], el)["7"]
        res["h3"][fam] = {"corpus": a, "local": b, "diferenca": round(b - a, 1), "robusta": abs(b - a) <= 5}
        print(f"H3 {fam:8s} {res['h3'][fam]}", flush=True)
    FAM.salvar_cache()

    # escolha da régua v3 pelo T1 na reserva (7 criadores), entre as combinações com e sem modelo
    cands = {n: r for n, r in res["t1"].items()}
    v3 = max(cands, key=lambda n: (cands[n]["7 reserva"] + cands[n]["5 reserva"], cands[n]["7"]))
    sem_modelo = max([n for n in cands if not any(f in combos[n] for f in ("completa", "dele"))],
                     key=lambda n: (cands[n]["7 reserva"] + cands[n]["5 reserva"], cands[n]["7"]))
    res["v3"] = {"com_modelo": v3, "sem_modelo": sem_modelo}
    print("régua v3:", res["v3"], flush=True)

    # ------------------------------------------------ vetores dos gerados e das imitações
    def vets_gerado(k, g):
        out = {}
        for fam in MED:
            if fam in NOVAS:
                out[fam] = MED[fam].z(FAM.vetor(fam, g["texto"]))
            elif fam == "ritmo":
                out[fam] = MED[fam].z(vet_texto("ritmo", g["texto"]))
            elif fam == "completa" and "completa" in VG[k]:
                f = r51._feats(g["texto"], None, None, None)
                out[fam] = MED[fam].z(VG[k]["completa"] * B.sd["completa"] + B.mu["completa"])
            elif fam == "dele" and "dele" in VG[k]:
                out[fam] = MED[fam].z(VG[k]["dele"])
        return out
    VGZ = {k: vets_gerado(k, g) for k, g in G.items()}
    FAM.salvar_cache()

    # ------------------------------------------------ T2 original × imitação
    hy = json.loads((DADOS / "perfis_hyland_pt.json").read_text(encoding="utf-8"))
    abs_ = json.loads((DADOS / "abertura_sintetica_pt.json").read_text(encoding="utf-8"))
    porvid = {(B.criador(k), B.R[k]["video"]): k for k in B.R}
    imit = {}
    for kc, v in vozes.items():
        c, vid = kc.split(":", 1)
        k = porvid.get((c, vid))
        if not k:
            continue
        a = abs_.get(kc + "|outra_voz_cru", {})
        f = r51._feats(v["outra_voz_cru"], hy[kc]["outra_voz_cru"], a.get("movimentos"), a.get("fecha"))
        vz = {fam: MED[fam].z(FAM.vetor(fam, v["outra_voz_cru"])) for fam in NOVAS}
        vz["ritmo"] = MED["ritmo"].z(np.array([f[t] for t in r51.RIT]))
        vz["completa"] = MED["completa"].z(np.array([f[t] for t in r51.COMP]))
        og = B.og.get("cru", {}).get(kc)
        if og:
            vz["dele"] = MED["dele"].z(r51._dele(og["passadas"][0]))
        imit[kc] = (k, c, vz, dificil.get(kc, {}).get("voz_distrator"))
    FAM.salvar_cache()
    res["t2"] = {}
    for nome, fams in combos.items():
        for corte, conj in (("7", None), ("5", MESMO)):
            ok = []
            for kc, (k, c, vz, _) in imit.items():
                if conj and c not in conj:
                    continue
                treino = tuple(x for x in B.R if x != k)
                crs = sorted({B.criador(x) for x in treino})
                meds = [MED[f] for f in fams]
                dr = combinar(meds, ESC, {f: MED[f].X[k] for f in fams}, treino, B.criador, crs)[c]
                di = combinar(meds, ESC, {f: vz[f] for f in fams}, treino, B.criador, crs)[c]
                ok.append(dr < di)
            res["t2"].setdefault(nome, {})[corte] = round(100 * float(np.mean(ok)), 1)
        print(f"T2 {nome:32s} {res['t2'][nome]}", flush=True)

    # ------------------------------------------------ T3 arquiteturas + atrator e assunto
    corp4 = tuple(k for k in B.R if B.criador(k) in QUATRO and "|corpus|" in k)
    from sklearn.feature_extraction.text import TfidfVectorizer
    tf = TfidfVectorizer(tokenizer=toks, lowercase=False, token_pattern=None,
                         stop_words=sorted(FAM.top100), min_df=2)
    tf.fit([B.R[k]["texto"] for k in B.R if "|corpus|" in k])
    assunto_c = {c: np.asarray(tf.transform([" ".join(B.R[k]["texto"] for k in corp4 if B.criador(k) == c)]).todense())[0]
                 for c in QUATRO}

    def mais_proximo_assunto(texto, excluir):
        v = np.asarray(tf.transform([texto]).todense())[0]
        sims = {c: float(v @ assunto_c[c] / (np.linalg.norm(v) * np.linalg.norm(assunto_c[c]) + 1e-12))
                for c in QUATRO if c != excluir}
        return max(sims, key=sims.get)

    grupos = sorted({f"{g['cond']} {g['arq']}" for g in G.values()})
    res["t3"] = {}
    for nome in ["ritmo", "completa", v3, sem_modelo, "oral+mfw", "mask"]:
        fams = combos[nome]
        linha = {}
        for gn in grupos:
            ok, para_drauzio, erro_assunto = [], [], []
            for k, g in G.items():
                if f"{g['cond']} {g['arq']}" != gn or not all(f in VGZ[k] for f in fams):
                    continue
                d = combinar([MED[f] for f in fams], ESC, VGZ[k], corp4, B.criador, QUATRO)
                pred = min(d, key=d.get)
                ok.append(pred == g["criador"])
                if pred != g["criador"]:
                    para_drauzio.append(pred == "DrauzioVarella")
                    erro_assunto.append(pred == mais_proximo_assunto(g["texto"], g["criador"]))
            if ok:
                linha[gn] = {"acerto": round(100 * float(np.mean(ok)), 1), "n": len(ok),
                             "erros_para_drauzio": round(100 * float(np.mean(para_drauzio)), 1) if para_drauzio else None,
                             "erros_para_o_criador_do_assunto": round(100 * float(np.mean(erro_assunto)), 1) if erro_assunto else None}
        res["t3"][nome] = linha
        print(f"T3 {nome}: " + json.dumps({g: (v['acerto'], v['erros_para_drauzio']) for g, v in linha.items()}), flush=True)

    # ------------------------------------------------ H6 genericidade
    fams_v3 = combos[v3]

    def generic(vets, alvo, treino):
        crs = sorted({B.criador(x) for x in treino})
        d = combinar([MED[f] for f in fams_v3], ESC, vets, treino, B.criador, crs)
        geral = sum(float(np.linalg.norm(vets[f] - np.mean([MED[f].X[x] for x in treino], axis=0))) / ESC[f] for f in fams_v3)
        return d[alvo] - geral  # > 0: mais perto do genérico do que do criador
    todos_corpus = tuple(k for k in B.R if "|corpus|" in k)
    res["h6_genericidade"] = {"reais da reserva (4 criadores)": round(float(np.mean(
        [generic({f: MED[f].X[k] for f in fams_v3}, B.criador(k), todos_corpus) for k in B.R
         if B.criador(k) in QUATRO and "|holdout|" in k])), 3)}
    for gn in grupos:
        vs = [generic(VGZ[k], g["criador"], todos_corpus) for k, g in G.items()
              if f"{g['cond']} {g['arq']}" == gn and all(f in VGZ[k] for f in fams_v3)]
        if vs:
            res["h6_genericidade"][gn] = round(float(np.mean(vs)), 3)
    print("H6", res["h6_genericidade"], flush=True)

    # ------------------------------------------------ H5 impostores
    feats_v3 = fams_v3

    def nota_gi(vets, alvo, treino, cands, iters=200):
        crs = sorted(set(cands))
        cen = {c: {f: np.mean([MED[f].X[x] for x in treino if B.criador(x) == c], axis=0) for f in feats_v3} for c in crs}
        ger = {f: np.mean([MED[f].X[x] for x in treino], axis=0) for f in feats_v3}
        dims = {f: len(vets[f]) for f in feats_v3}
        vence = 0
        for _ in range(iters):
            mask = {f: RNG.random(dims[f]) < 0.5 for f in feats_v3}

            def d(m):
                return sum(float(1 - (vets[f][mask[f]] @ m[f][mask[f]]) /
                                 (np.linalg.norm(vets[f][mask[f]]) * np.linalg.norm(m[f][mask[f]]) + 1e-12)) for f in feats_v3)
            da = d(cen[alvo])
            outros = [d(cen[c]) for c in crs if c != alvo] + [d(ger)]
            vence += da < min(outros)
        return vence / iters
    pos, neg = [], []
    for k in B.R:
        if B.criador(k) in QUATRO and "|holdout|" in k:
            v = {f: MED[f].X[k] for f in feats_v3}
            pos.append(nota_gi(v, B.criador(k), corp4, QUATRO))
            neg += [nota_gi(v, c, corp4, QUATRO) for c in QUATRO if c != B.criador(k)]
    auc = float(np.mean([p > n for p in pos for n in neg]) + 0.5 * np.mean([p == n for p in pos for n in neg]))
    res["h5_calibracao"] = {"nota_media_real_para_o_proprio_criador": round(float(np.mean(pos)), 3),
                            "nota_media_real_para_outro_criador": round(float(np.mean(neg)), 3), "auc": round(auc, 3)}
    print("H5 calibração", res["h5_calibracao"], flush=True)
    notas = collections.defaultdict(dict)
    for k, g in G.items():
        if all(f in VGZ[k] for f in feats_v3):
            notas[f"{g['cond']} {g['arq']}"][k] = nota_gi(VGZ[k], g["criador"], corp4, QUATRO, iters=100)
    res["h5_notas"] = {gn: round(float(np.mean(list(v.values()))), 3) for gn, v in notas.items()}
    # faixa por reamostragem pareada por tema (mesmo tema nas três arquiteturas da v2)
    tema = lambda k: "|".join(k.split("|")[2:4])
    arqs = ["v2_pt A1", "v2_pt A2", "v2_pt A3"]
    temas = sorted({tema(k) for k in notas["v2_pt A1"]})
    por_tema = {a: {t: np.mean([v for k, v in notas[a].items() if tema(k) == t] or [0]) for t in temas} for a in arqs}
    ordem_ok, faixas = 0, {a: [] for a in arqs}
    for _ in range(1000):
        amostra = RNG.choice(temas, len(temas))
        medias = {a: float(np.mean([por_tema[a][t] for t in amostra])) for a in arqs}
        for a in arqs:
            faixas[a].append(medias[a])
        ordem_ok += medias["v2_pt A3"] > medias["v2_pt A1"] > medias["v2_pt A2"]
    res["h5_faixas_v2"] = {a: [round(float(np.percentile(faixas[a], 5)), 3), round(float(np.percentile(faixas[a], 95)), 3)] for a in arqs}
    res["h5_ordem_A3_A1_A2_pct"] = round(100 * ordem_ok / 1000, 1)
    print("H5 notas", res["h5_notas"], res["h5_faixas_v2"], res["h5_ordem_A3_A1_A2_pct"], flush=True)

    # ------------------------------------------------ H10 explicações
    h10 = {}
    # a) régua do coorientador no T2: herança do original × troca para o doador, por recurso
    MIC = r51.MIC
    def mic_prop(pa):
        c = collections.Counter(x for x in pa["micro"] if x != "O")
        n = sum(c.values()) or 1
        return np.array([c[m] / n for m in MIC])
    cen_mic = {c: np.mean([mic_prop(B.og["reais"][k]["passadas"][0]) for k in B.R if B.criador(k) == c], axis=0)
               for c in sorted({B.criador(k) for k in B.R})}
    pares = []
    for kc, (k, c, vz, doador) in imit.items():
        og = B.og.get("cru", {}).get(kc)
        if og and doador:
            pares.append((mic_prop(B.og["reais"][k]["passadas"][0]), mic_prop(og["passadas"][0]), cen_mic[doador]))
    O, I, D = (np.vstack([p[i] for p in pares]) for i in range(3))
    h10["a_dele_heranca_por_recurso"] = {
        m: {"correlacao_original_imitacao": round(float(np.corrcoef(O[:, j], I[:, j])[0, 1]), 2) if O[:, j].std() and I[:, j].std() else None,
            "foi_para_o_doador_pct": round(100 * float(np.mean(np.abs(I[:, j] - D[:, j]) < np.abs(O[:, j] - D[:, j]))), 1)}
        for j, m in enumerate(MIC)}
    # b) quanto da variação de cada recurso é explicada pelo criador (eta²)
    ks = list(B.R)
    Mi = np.vstack([mic_prop(B.og["reais"][k]["passadas"][0]) for k in ks])
    crs_k = np.array([B.criador(k) for k in ks])
    eta = {}
    for j, m in enumerate(MIC):
        tot = Mi[:, j].var() * len(ks)
        ent = sum(((crs_k == c).sum() * (Mi[crs_k == c, j].mean() - Mi[:, j].mean()) ** 2) for c in set(crs_k))
        eta[m] = round(float(ent / tot), 2) if tot else None
    h10["b_dele_parte_da_variacao_explicada_pelo_criador"] = eta
    # relação entre parecença de assunto e distância na régua do coorientador
    Tf = np.asarray(tf.transform([B.R[k]["texto"] for k in ks]).todense())
    Tf = Tf / (np.linalg.norm(Tf, axis=1, keepdims=True) + 1e-12)
    sim_ass, d_dele, mesmo = [], [], []
    for i, j in itertools.combinations(range(len(ks)), 2):
        sim_ass.append(float(Tf[i] @ Tf[j]))
        d_dele.append(float(np.linalg.norm(B.V[ks[i]]["dele"] - B.V[ks[j]]["dele"])))
        mesmo.append(crs_k[i] == crs_k[j])
    sim_ass, d_dele, mesmo = map(np.array, (sim_ass, d_dele, mesmo))
    h10["b_correlacao_assunto_x_distancia_dele"] = round(float(np.corrcoef(sim_ass, d_dele)[0, 1]), 3)
    h10["b_correlacao_assunto_x_distancia_ritmo"] = round(float(np.corrcoef(sim_ass, [
        np.linalg.norm(B.V[ks[i]]["ritmo"] - B.V[ks[j]]["ritmo"]) for i, j in itertools.combinations(range(len(ks)), 2)])[0, 1]), 3)
    # c) régua completa no T2: para que lado cada traço da imitação se moveu
    cen_comp = {c: np.mean([MED["completa"].X[k] for k in B.R if B.criador(k) == c], axis=0) for c in cen_mic}
    mov = collections.defaultdict(list)
    for kc, (k, c, vz, doador) in imit.items():
        if not doador:
            continue
        o, i_, d = MED["completa"].X[k], vz["completa"], cen_comp[doador]
        for j, t in enumerate(r51.COMP):
            mov[t].append(abs(i_[j] - d[j]) < abs(o[j] - d[j]))
    h10["c_completa_traco_foi_para_o_doador_pct"] = {t: round(100 * float(np.mean(v)), 1) for t, v in mov.items()}
    # d) A2 e as aberturas genéricas
    MOLDES = [r"\bvoce (ja|sabia)\b", r"\bja (parou|imaginou|pensou)\b", r"\bimagina so\b", r"\bpois e\b", r"^e ai\b",
              r"\bvamos descobrir\b", r"\bvou te (contar|explicar)\b"]
    def abre_com_molde(t):
        ab = " ".join(toks(t)[:20])
        return any(re.search(p, ab) for p in MOLDES)
    h10["d_abertura_com_molde_generico_pct"] = {"reais (105)": round(100 * float(np.mean([abre_com_molde(B.R[k]["texto"]) for k in B.R])), 1)}
    for gn in grupos:
        v = [abre_com_molde(g["texto"]) for g in G.values() if f"{g['cond']} {g['arq']}" == gn]
        h10["d_abertura_com_molde_generico_pct"][gn] = round(100 * float(np.mean(v)), 1)
    # e) oscilação: quanto da variação do acerto vem do tema
    def eta_tema(gn_lista, fams):
        lin = []
        for k, g in G.items():
            if f"{g['cond']} {g['arq']}" in gn_lista and all(f in VGZ[k] for f in fams):
                d = combinar([MED[f] for f in fams], ESC, VGZ[k], corp4, B.criador, QUATRO)
                lin.append((tema(k), float(min(d, key=d.get) == g["criador"])))
        y = np.array([v for _, v in lin])
        t = np.array([a for a, _ in lin])
        tot = y.var() * len(y)
        ent = sum((t == a).sum() * (y[t == a].mean() - y.mean()) ** 2 for a in set(t))
        return round(float(ent / tot), 2) if tot else None, len(y)
    h10["e_parte_da_variacao_do_acerto_explicada_pelo_tema"] = {
        gn: eta_tema([gn], combos[v3]) for gn in ["a1_limpo_v3 A1", "a1_xml A1", "v2_pt A1", "v2_pt A2", "v2_pt A3"]}
    # f) XML e cópia: os trechos copiados vêm de partes marcadas dos exemplos?
    rotulo_ng = collections.defaultdict(collections.Counter)
    base_rot = collections.defaultdict(collections.Counter)
    for k in corp4:
        r = B.og["reais"][k]
        ws = [r51._norm(w)[0] if r51._norm(w) else "" for w in r["palavras"]]
        de = r["frase_de_palavra"]
        pa = r["passadas"][0]
        for i in range(len(ws) - 3):
            if all(ws[i:i + 4]):
                mac = pa["macro"][de[i]] if de[i] < len(pa["macro"]) else "O"
                lab = mac if mac in ("gancho", "cta", "arremate") else ("micro:" + pa["micro"][i] if pa["micro"][i] != "O" else "corpo")
                rotulo_ng[B.criador(k)][tuple(ws[i:i + 4])] = lab
                base_rot[B.criador(k)][lab] += 1
    copia = {}
    for cond in ["a1_limpo_v3", "a1_xml", "a1_corpus"]:
        cont = collections.Counter()
        for k, g in G.items():
            if g["cond"] != cond:
                continue
            for ng in set(r51._ng(toks(g["texto"]))):
                lab = rotulo_ng[g["criador"]].get(ng)
                if lab:
                    cont[lab] += 1
        n = sum(cont.values()) or 1
        copia[cond] = {"ngramas_copiados": sum(cont.values()),
                       "de_gancho_cta_arremate_pct": round(100 * sum(v for l, v in cont.items() if l in ("gancho", "cta", "arremate")) / n, 1)}
    nb = sum(sum(c.values()) for c in base_rot.values())
    copia["proporcao_desses_trechos_nos_exemplos_pct"] = round(100 * sum(c[l] for c in base_rot.values() for l in ("gancho", "cta", "arremate")) / nb, 1)
    h10["f_xml_copia_origem"] = copia
    res["h10"] = h10
    print("H10", json.dumps(h10, ensure_ascii=False)[:3000], flush=True)

    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"salvo em {SAIDA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
