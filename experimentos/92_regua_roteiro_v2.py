"""Régua do roteiro, versão 2 (15/10): dá para identificar melhor o criador só com texto? Sem API.

A régua do roteiro só usa texto (o roteiro não tem áudio). Os números dela vinham de recortes diferentes
(extrator 52-57% na reserva de 56 vídeos; régua completa com o luna 68%; 81% numa reserva antiga de 21), e não se
comparavam. Aqui:

  1 base única    os 140 vídeos reais (20 por criador), deixando um de fora por vez: o perfil de cada criador
                  sai dos outros 139 e o vídeo de fora é atribuído entre os 7 (acaso 14%). Também a AUC do
                  controle: distância ao próprio criador × a outro (pareamento dos scripts 81 e 85)
  2 distância     centroide com distância euclidiana (a de hoje), Burrows' Delta (Manhattan nos z-escores) e
                  Cosine Delta (cosseno nos z-escores; Evert et al., 2017)
  3 palavras      palavras funcionais da lista fixa do extrator × as N mais frequentes do corpus (N = 50, 100,
                  200, 300), escolhidas só com os vídeos de treino de cada rodada
  4 letras        sequências de 3 e 4 letras com o conteúdo mascarado: cada palavra fora das 100 mais frequentes
                  vira asteriscos do mesmo tamanho (Stamatatos, 2017), 300 sequências mais frequentes do treino
  5 rótulos       estrutura e recursos do coorientador (luna, maioria de 3 passadas) e metadiscurso + abertura do
                  luna (a régua completa antiga); só no teste com vídeos reais
  6 combinação    soma das famílias com distâncias normalizadas e regressão logística com todas juntas
  7 pontuação     ritmo sem pontuação: unidades cortadas nos conectivos, não nos pontos e vírgulas do Whisper
  8 aderência     nos roteiros gerados: em que percentil a distância ao criador pedido cai entre os vídeos reais
                  dele (abaixo do 10º = mais perto que qualquer vídeo real comum, sinal de caricatura)

Uso (venv de experimentos): python experimentos/92_regua_roteiro_v2.py
Saída: dados/regua_roteiro_v2_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import json
import pathlib
import re
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
SAIDA = DADOS / "regua_roteiro_v2_pt.json"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
OUTRO = {c: SETE[(i + 3) % 7] for i, c in enumerate(SETE)}
CONECTIVOS = set("e mas entao porque que quando se ou pois porem como enquanto depois aí ai so tambem".split())


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


# ----------------------------------------------------------------- famílias ---
# Cada família é uma função (textos de treino) -> transformador (texto ou chave -> vetor). As que dependem do
# vocabulário escolhem o vocabulário só com o treino.

def fam_extrator(ex, grupo):
    return lambda treino: (lambda d: np.array(ex.vetor(d["F"], grupo), float))


def fam_ritmo_sem_pontuacao(ex):
    def tr(d):
        ws = ex.norm(d["texto"]).split()
        unid, atual = [], 0
        for w in ws:
            if w in CONECTIVOS and atual:
                unid.append(atual)
                atual = 0
            atual += 1
        unid.append(atual)
        u = np.array(unid, float)
        return np.array([np.mean([len(w) for w in ws]) if ws else 0, u.mean(), u.std(), float(np.mean(u <= 4)),
                         float(np.mean(u >= 15)), 100 * sum(w in CONECTIVOS for w in ws) / max(len(ws), 1)])
    return lambda treino: tr


def fam_mfw_corpus(ex, n):
    def ajustar(treino):
        cont = collections.Counter(w for d in treino for w in d["ws"])
        vocab = [w for w, _ in cont.most_common(n)]
        def tr(d):
            c = collections.Counter(d["ws"])
            t = max(len(d["ws"]), 1)
            return np.array([c[w] / t for w in vocab], float)
        return tr
    return ajustar


def fam_letras(n_letras, k_palavras=100, n_seq=300):
    def distorcer(ws, frequentes):
        return " ".join(w if w in frequentes else "*" * len(w) for w in ws)

    def ajustar(treino):
        frequentes = {w for w, _ in collections.Counter(w for d in treino for w in d["ws"]).most_common(k_palavras)}
        cont = collections.Counter()
        for d in treino:
            s = distorcer(d["ws"], frequentes)
            cont.update(s[i:i + n_letras] for i in range(len(s) - n_letras + 1))
        vocab = [g for g, _ in cont.most_common(n_seq)]
        def tr(d):
            s = distorcer(d["ws"], frequentes)
            c = collections.Counter(s[i:i + n_letras] for i in range(len(s) - n_letras + 1))
            t = max(sum(c.values()), 1)
            return np.array([c[g] / t for g in vocab], float)
        return tr
    return ajustar


def fam_fixa(dic):
    return lambda treino: (lambda d: dic[d["chave"]])


# ---------------------------------------------------------------- distâncias ---

def padronizar(Xtr):
    mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
    ok = sd > 1e-9
    return lambda x: (x[..., ok] - mu[ok]) / sd[ok]


def distancias(metodo, ztr, ytr, zte):
    """Distância de cada linha de zte ao perfil (média) de cada criador. ztr/zte já padronizados."""
    cen = np.vstack([ztr[ytr == c].mean(axis=0) for c in SETE])
    if metodo == "euclidiana":
        return np.linalg.norm(zte[:, None, :] - cen[None], axis=2)
    if metodo == "burrows":
        return np.abs(zte[:, None, :] - cen[None]).mean(axis=2)
    a = zte / (np.linalg.norm(zte, axis=1, keepdims=True) + 1e-12)
    b = cen / (np.linalg.norm(cen, axis=1, keepdims=True) + 1e-12)
    return 1 - a @ b.T  # cosine delta


def auc(pos, neg):
    pos, neg = np.asarray(pos), np.asarray(neg)
    return float(((pos[:, None] < neg[None]) + 0.5 * (pos[:, None] == neg[None])).mean())  # menor distância = melhor


# ------------------------------------------------------------------------ main ---

def main() -> int:
    ex = _mod("ext", "extrator_deterministico.py")
    m72 = _mod("m72", "72_marcadores.py")
    r51 = _mod("r51", "51_regua_completa_e_dele.py")
    reais = []
    for arq, part in (("transcriptions.json", "corpus"), ("holdout.json", "holdout"), ("reserva2.json", "reserva2")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            for v in vs:
                t = v["transcription"].strip()
                if c in SETE and t:
                    reais.append({"chave": f"{c}|{part}|{v['video']}", "criador": c, "video": v["video"], "texto": t})

    def prep(d):
        d["F"] = ex.extrair(d["texto"])
        d["ws"] = ex.norm(d["texto"]).split()
        return d
    reais = [prep(d) for d in reais]
    y = np.array([d["criador"] for d in reais])
    print(f"{len(reais)} vídeos reais: {dict(collections.Counter(y))}", flush=True)

    # rótulos do luna nos reais: estrutura e recursos (coorientador) e metadiscurso + abertura (régua completa antiga)
    FUNC = ["gancho", "contexto", "desenvolvimento", "virada", "arremate", "cta"]
    REC = list(m72._tx().MICRO) + ["marca_fala", "automencao"]

    def tracos_luna(k):
        r = m72.rotulos(k)
        if not r:
            return None
        n = max(len(r["palavras"]), 1)
        func = [r["macro"][f] if f < len(r["macro"]) else "O" for f in sorted(set(r["frase_de_palavra"]))]
        v = [sum(x == f for x in func) / max(len(func), 1) for f in FUNC] + [float(f in func) for f in FUNC]
        v += [100 * sum(1 for i, m in enumerate(r["micro"]) if m == c and (i == 0 or r["micro"][i - 1] != c)) / n for c in REC]
        return np.array(v, float)
    estrutura = {d["chave"]: tracos_luna(d["chave"]) for d in reais}
    B = r51.Base()
    META = ["engajamento", "automencao", "reforcadores", "atenuadores", "atitude"]
    MOV = ["pergunta_direta", "lacuna_explicita", "contraintuitivo", "dado_de_impacto", "cena_narrativa",
           "imperativo_atencao", "contexto_expositivo", "promessa_utilidade"]
    r2 = _ler(DADOS / "reserva2_rotulos_pt.json", {})
    luna_regua = {}
    for d in reais:
        k = d["chave"]
        if k in B.F:
            f = B.F[k]
            luna_regua[k] = np.array([f[m] for m in META] + [f[m] for m in MOV] + [f["instala_e_fecha"]], float)
        elif k in r2 and r2[k].get("metadiscurso"):
            g = r2[k]
            luna_regua[k] = np.array(list(g["metadiscurso"]) + [float(bool(g["movimentos"].get(m))) for m in MOV]
                                     + [float(bool(g.get("fecha")))], float)
    cobre = lambda dic: all(dic.get(d["chave"]) is not None for d in reais)
    print(f"rótulos do luna: estrutura {sum(v is not None for v in estrutura.values())}/140, "
          f"régua completa antiga {len(luna_regua)}/140", flush=True)

    FAM = {
        "ritmo": fam_extrator(ex, "ritmo"),
        "ritmo sem pontuação": fam_ritmo_sem_pontuacao(ex),
        "palavras funcionais (lista fixa)": fam_extrator(ex, "mfw"),
        "palavras do corpus 50": fam_mfw_corpus(ex, 50),
        "palavras do corpus 100": fam_mfw_corpus(ex, 100),
        "palavras do corpus 200": fam_mfw_corpus(ex, 200),
        "palavras do corpus 300": fam_mfw_corpus(ex, 300),
        "letras 3 mascaradas": fam_letras(3),
        "letras 4 mascaradas": fam_letras(4),
        "marcas de fala": fam_extrator(ex, "marcas_fala"),
        "metadiscurso por regra": fam_extrator(ex, "metadiscurso"),
    }
    if cobre(estrutura):
        FAM["estrutura e recursos (luna)"] = fam_fixa(estrutura)
    if cobre(luna_regua):
        FAM["metadiscurso + abertura (luna)"] = fam_fixa(luna_regua)

    # --------------------------------------------------- 1 a 5: deixando um de fora
    n = len(reais)
    D = {(f, m): np.zeros((n, 7)) for f in FAM for m in ("euclidiana", "burrows", "cosseno")}
    for i in range(n):
        tr_idx = [j for j in range(n) if j != i]
        treino = [reais[j] for j in tr_idx]
        ytr = y[tr_idx]
        for f, ajustar in FAM.items():
            t = ajustar(treino)
            Xtr = np.vstack([t(d) for d in treino])
            z = padronizar(Xtr)
            ztr, zte = z(Xtr), z(t(reais[i])[None])
            for m in ("euclidiana", "burrows", "cosseno"):
                D[(f, m)][i] = distancias(m, ztr, ytr, zte)[0]
        if (i + 1) % 35 == 0:
            print(f"  {i + 1}/{n}", flush=True)
    idx = {c: SETE.index(c) for c in SETE}

    def avaliar(Dm):
        acerto = float(np.mean([SETE[int(np.argmin(Dm[i]))] == y[i] for i in range(n)]))
        pr = [Dm[i, idx[y[i]]] for i in range(n)]
        ou = [Dm[i, idx[OUTRO[y[i]]]] for i in range(n)]
        return {"acerto_pct": round(100 * acerto, 1), "auc": round(auc(pr, ou), 3)}
    res = {"n_reais": n, "acaso_pct": round(100 / 7, 1), "familias": {}}
    for f in FAM:
        res["familias"][f] = {m: avaliar(D[(f, m)]) for m in ("euclidiana", "burrows", "cosseno")}
    print("\n== cada família (acerto % | AUC), deixando um de fora entre os 140 reais")
    for f, v in res["familias"].items():
        print(f"  {f:38s} " + "  ".join(f"{m[:6]} {v[m]['acerto_pct']:5.1f} | {v[m]['auc']:.3f}" for m in v))

    # --------------------------------------------------- 6: combinações
    def norm_fam(Dm):
        # cada família na mesma escala: divide pela mediana da distância de cada vídeo ao próprio criador
        return Dm / (np.median([Dm[i, idx[y[i]]] for i in range(n)]) + 1e-12)
    melhor_m = {f: max(("euclidiana", "burrows", "cosseno"), key=lambda m: res["familias"][f][m]["acerto_pct"]) for f in FAM}
    combos = {
        "extrator de hoje (ritmo + palavras fixas)": ["ritmo", "palavras funcionais (lista fixa)"],
        "palavras do corpus 200 + letras 3": ["palavras do corpus 200", "letras 3 mascaradas"],
        "palavras + letras + ritmo sem pontuação": ["palavras do corpus 200", "letras 3 mascaradas", "ritmo sem pontuação"],
        "palavras + letras + ritmo + marcas de fala": ["palavras do corpus 200", "letras 3 mascaradas", "ritmo", "marcas de fala"],
        "só código, tudo": ["ritmo", "ritmo sem pontuação", "palavras do corpus 200", "letras 3 mascaradas", "letras 4 mascaradas",
                            "marcas de fala", "metadiscurso por regra"],
    }
    if "estrutura e recursos (luna)" in FAM:
        combos["só código + estrutura (luna)"] = combos["só código, tudo"] + ["estrutura e recursos (luna)"]
    if "metadiscurso + abertura (luna)" in FAM:
        combos["régua completa antiga (ritmo + metadiscurso e abertura do luna)"] = ["ritmo", "metadiscurso + abertura (luna)"]
        combos["só código + rótulos do luna"] = combos["só código, tudo"] + [f for f in ("estrutura e recursos (luna)", "metadiscurso + abertura (luna)") if f in FAM]
    res["combinacoes"] = {}
    for nome, fs in combos.items():
        res["combinacoes"][nome] = {"familias": fs, "metodo_por_familia": {f: melhor_m[f] for f in fs},
                                    **avaliar(sum(norm_fam(D[(f, melhor_m[f])]) for f in fs))}
    # regressão logística com todas as famílias de código (z-escores do treino), deixando um de fora
    try:
        from sklearn.linear_model import LogisticRegression
        fs = combos["só código, tudo"]
        acertos = {0.1: [], 1.0: []}
        for i in range(n):
            tr_idx = [j for j in range(n) if j != i]
            treino = [reais[j] for j in tr_idx]
            blocos_tr, blocos_te = [], []
            for f in fs:
                t = FAM[f](treino)
                Xtr = np.vstack([t(d) for d in treino])
                z = padronizar(Xtr)
                blocos_tr.append(z(Xtr))
                blocos_te.append(z(t(reais[i])[None]))
            Xtr, Xte = np.hstack(blocos_tr), np.hstack(blocos_te)
            for C in acertos:
                clf = LogisticRegression(C=C, max_iter=2000).fit(Xtr, y[tr_idx])
                acertos[C].append(clf.predict(Xte)[0] == y[i])
        res["regressao_logistica_so_codigo"] = {f"C={C}": round(100 * float(np.mean(v)), 1) for C, v in acertos.items()}
    except ImportError:
        res["regressao_logistica_so_codigo"] = "sklearn ausente"
    print("\n== combinações (acerto % | AUC)")
    for nome, v in res["combinacoes"].items():
        print(f"  {nome:62s} {v['acerto_pct']:5.1f} | {v['auc']:.3f}")
    print("  regressão logística, só código:", res["regressao_logistica_so_codigo"])

    # --------------------------------------------------- 8: roteiros gerados
    melhor = max((k for k in res["combinacoes"] if "luna" not in k), key=lambda k: res["combinacoes"][k]["acerto_pct"])
    fs = res["combinacoes"][melhor]["familias"]
    res["regua_escolhida_para_roteiros"] = melhor
    print(f"\n== régua aplicada aos roteiros: {melhor}")
    # distância de cada vídeo real ao próprio criador (deixando ele de fora), para os percentis
    Dr = sum(norm_fam(D[(f, melhor_m[f])]) for f in fs)
    escala = {f: np.median([D[(f, melhor_m[f])][i, idx[y[i]]] for i in range(n)]) for f in fs}
    reais_dist = {c: np.array([Dr[i, idx[c]] for i in range(n) if y[i] == c]) for c in SETE}
    conjuntos = {
        "gpt-4.1-mini": [("piloto_tags_roteiros_pt.json", ("piloto_C0a", "piloto_C2", "piloto_C7", "piloto_C8")),
                         ("base2_roteiros_pt.json", None)],
        "DeepSeek V4.1 Flash": [("piloto_tags_roteiros_deepseek_pt.json", ("piloto_C0a", "piloto_C2", "piloto_C7")),
                                ("base2_roteiros_deepseek_pt.json", None)],
    }
    res["roteiros"] = {}
    cache_aj = {}
    for gerador, fontes in conjuntos.items():
        grupos = collections.defaultdict(list)
        for arq, conds in fontes:
            for r in _ler(DADOS / arq, {"roteiros": []})["roteiros"]:
                if r.get("stage") != "done":
                    continue
                if conds:
                    if r["condicao"] not in conds or not r.get("roteiro_limpo"):
                        continue
                    g, texto = r["condicao"].replace("piloto_", ""), r["roteiro_limpo"]
                    tema_c, tema_v = r["tema_de"].split(":", 1)
                    excluir = tema_v if tema_c == r["criador"] else None
                else:
                    if r.get("condicao", "base2") != "base2" or not (r.get("roteiro") or "").strip():
                        continue
                    g, texto, excluir = r["arquitetura"], r["roteiro"], r["video"]
                grupos[g].append((r["criador"], texto, excluir))
        out = {}
        for g, itens in sorted(grupos.items()):
            acertos, pct, cats = [], [], collections.Counter()
            for c, texto, excluir in itens:
                treino_idx = [j for j in range(n) if reais[j]["video"] != excluir]  # sem o vídeo que deu o tema
                chave_cache = excluir
                if chave_cache not in cache_aj:
                    treino = [reais[j] for j in treino_idx]
                    aj = {}
                    for f in fs:
                        t = FAM[f](treino)
                        Xtr = np.vstack([t(d) for d in treino])
                        z = padronizar(Xtr)
                        aj[f] = (t, z, z(Xtr))
                    cache_aj[chave_cache] = (aj, y[treino_idx])
                aj, ytr = cache_aj[chave_cache]
                d = prep({"chave": "gerado", "texto": texto})
                tot = np.zeros(7)
                for f in fs:
                    t, z, ztr = aj[f]
                    tot += distancias(melhor_m[f], ztr, ytr, z(t(d)[None]))[0] / (escala[f] + 1e-12)
                acertos.append(SETE[int(np.argmin(tot))] == c)
                p = float(np.mean(reais_dist[c] <= tot[idx[c]]))
                pct.append(p)
                cats["mais perto que 90% dos reais (caricatura?)" if p < 0.1 else
                     "mais longe que 90% dos reais" if p > 0.9 else "dentro da faixa dos reais"] += 1
            out[g] = {"n": len(itens), "acerto_pct": round(100 * float(np.mean(acertos)), 1),
                      "percentil_medio_da_distancia": round(100 * float(np.mean(pct)), 1),
                      "aderencia": {k: round(100 * v / len(itens), 1) for k, v in cats.items()}}
            print(f"  {gerador:20s} {g:4s} n={len(itens):3d} acerto {out[g]['acerto_pct']:5.1f}%  "
                  f"percentil {out[g]['percentil_medio_da_distancia']:5.1f}  {out[g]['aderencia']}", flush=True)
        res["roteiros"][gerador] = out
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
