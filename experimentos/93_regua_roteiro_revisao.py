"""Régua do roteiro, revisão (16/10): os números de 15/10 resistem? Sem API.

Revisão crítica dos scripts 88 e 92 apontou cinco problemas. Cada item abaixo responde a um:

  1 vazamento     o perfil dos scripts 88/92 usava os 140 vídeos, e 12 por criador (corpus/pt/transcriptions.json)
                  são justamente os exemplos que o gerador lê. Aqui o perfil sai só dos 8 vídeos por criador que o
                  gerador nunca viu (holdout 3 + reserva2 5), sem o vídeo que deu o tema. Os 12 vistos servem de
                  referência de vídeo real (atribuídos contra esse mesmo perfil). Também mede quanto do roteiro é
                  cópia literal dos exemplos (sequências de 5 palavras) e cruza isso com a "caricatura"
  2 tema          no piloto (C0a/C2/C7), 180 dos 210 temas vêm de vídeo de outro criador; em A1/A2/A3 todos vêm de
                  vídeo do próprio criador. Mede, entre os erros, quantos vão para o dono do tema (acaso: 1 em 6) e
                  compara arquitetura com condição só no recorte de tema próprio
  3 obediência    o cartão do C2/C7 ensina palavras por frase, frases curtas e longas, marcas de fala, endereçamento
                  e automenção; a régua v2 mede parte disso. Compara a v2 completa com a v2 sem o que o cartão
                  ensina e com os 4 traços selados + letras mascaradas (nunca instruídos)
  4 oscilação     faixa de 95% por reamostragem em cada percentual e nas diferenças pareadas por tema
  5 seleção       os 77,9% da v2 saíram da melhor de várias combinações escolhida no mesmo teste que a mediu.
                  Aqui a escolha (família, distância, combinação) é feita dentro de cada rodada (5 dobras externas ×
                  4 internas, 3 sorteios)

Uso (venv de experimentos): python experimentos/93_regua_roteiro_revisao.py
Saída: dados/regua_roteiro_revisao_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import json
import os
import pathlib
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
# 16/10: COM_RESERVA3=1 junta os 48 vídeos da reserva 3 (script 95) aos não vistos
RESERVA3 = bool(os.getenv("COM_RESERVA3"))
SAIDA = DADOS / ("regua_roteiro_revisao_reserva3_pt.json" if RESERVA3 else "regua_roteiro_revisao_pt.json")
METODOS = ("euclidiana", "burrows", "cosseno")
B_BOOT = 2000


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


m92 = _mod("m92", "92_regua_roteiro_v2.py")
SETE, _ler, distancias = m92.SETE, m92._ler, m92.distancias
IDX = {c: i for i, c in enumerate(SETE)}


def faixa(vals, rng, b=B_BOOT):
    """Média em % e faixa de 95% por reamostragem."""
    v = np.asarray(vals, float)
    if not len(v):
        return None
    medias = v[rng.integers(0, len(v), (b, len(v)))].mean(axis=1)
    return {"pct": round(100 * v.mean(), 1), "faixa95": [round(100 * float(np.percentile(medias, 2.5)), 1),
                                                         round(100 * float(np.percentile(medias, 97.5)), 1)], "n": len(v)}


def fmt(f):
    return "—" if f is None else f"{f['pct']:5.1f} [{f['faixa95'][0]:5.1f}, {f['faixa95'][1]:5.1f}] n={f['n']}"


# ------------------------------------------------------------------- famílias ---

def familias(ex):
    INSTR = {"ritmo_pal_sentenca", "ritmo_prop_curta", "ritmo_prop_longa"}  # o cartão mostra estas
    SELADOS = ["ritmo_tam_palavra", "ritmo_densidade_virgula", "ritmo_pal_por_virgula", "ritmo_prop_conjuncao"]
    fala = {ex.norm(w) for w in ex.ORAIS_1} | {ex.norm(w) for w in ("você", "vocês", "gente")}

    def mfw_sem_fala(n):
        def ajustar(treino):
            cont = collections.Counter(w for d in treino for w in d["ws"] if w not in fala)
            vocab = [w for w, _ in cont.most_common(n)]
            def tr(d):
                c = collections.Counter(d["ws"])
                return np.array([c[w] / max(len(d["ws"]), 1) for w in vocab], float)
            return tr
        return ajustar

    FAM = {
        "ritmo": m92.fam_extrator(ex, "ritmo"),
        "ritmo sem pontuação": m92.fam_ritmo_sem_pontuacao(ex),
        "palavras funcionais (lista fixa)": m92.fam_extrator(ex, "mfw"),
        "palavras do corpus 50": m92.fam_mfw_corpus(ex, 50),
        "palavras do corpus 100": m92.fam_mfw_corpus(ex, 100),
        "palavras do corpus 200": m92.fam_mfw_corpus(ex, 200),
        "palavras do corpus 300": m92.fam_mfw_corpus(ex, 300),
        "letras 3 mascaradas": m92.fam_letras(3),
        "letras 4 mascaradas": m92.fam_letras(4),
        "marcas de fala": m92.fam_extrator(ex, "marcas_fala"),
        "metadiscurso por regra": m92.fam_extrator(ex, "metadiscurso"),
        "ritmo não instruído": lambda treino: (lambda d: np.array(
            [d["F"][k] for k in sorted(d["F"]) if k.startswith("ritmo_") and k not in INSTR], float)),
        "selados": lambda treino: (lambda d: np.array([d["F"][k] for k in SELADOS], float)),
        "palavras do corpus 200 sem marcas de fala": mfw_sem_fala(200),
    }
    e, cs = "euclidiana", "cosseno"
    REGUAS = {  # distância por família: a escolhida no script 92 (as novas seguem a família de origem)
        "extrator de hoje (ritmo + palavras fixas)": {"ritmo": e, "palavras funcionais (lista fixa)": e},
        "v2 completa (palavras + letras + ritmo + marcas de fala)": {
            "palavras do corpus 200": e, "letras 3 mascaradas": e, "ritmo": e, "marcas de fala": cs},
        "v2 sem o que o cartão ensina": {
            "palavras do corpus 200 sem marcas de fala": e, "letras 3 mascaradas": e, "ritmo não instruído": e},
        "selados + letras mascaradas (nunca instruídos)": {"selados": e, "letras 3 mascaradas": e},
    }
    return FAM, REGUAS


def ajustar(FAM, nomes, treino):
    """Para cada família: transformador, padronização e treino padronizado; mais os rótulos do treino."""
    aj = {}
    for f in nomes:
        t = FAM[f](treino)
        Xtr = np.vstack([t(d) for d in treino])
        z = m92.padronizar(Xtr)
        aj[f] = (t, z, z(Xtr))
    return aj, np.array([d["criador"] for d in treino])


def dist_regua(aj, ytr, regua, escala, docs):
    tot = np.zeros((len(docs), 7))
    for f, m in regua.items():
        t, z, ztr = aj[f]
        tot += distancias(m, ztr, ytr, z(np.vstack([t(d) for d in docs]))) / (escala[f] + 1e-12)
    return tot


def ngramas(ws, n=5):
    return {" ".join(ws[i:i + n]) for i in range(len(ws) - n + 1)}


# ------------------------------------------------------------------------ main ---

def main() -> int:
    rng = np.random.default_rng(1610)
    ex = _mod("ext", "extrator_deterministico.py")
    FAM, REGUAS = familias(ex)
    fams_reguas = sorted({f for r in REGUAS.values() for f in r})

    reais = []
    partes = [("transcriptions.json", "visto"), ("holdout.json", "nao_visto"), ("reserva2.json", "nao_visto")]
    if RESERVA3:
        partes.append(("reserva3.json", "nao_visto"))
    for arq, part in partes:
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            for v in vs:
                t = v["transcription"].strip()
                if c in SETE and t:
                    reais.append({"criador": c, "video": v["video"], "part": part, "texto": t})

    def prep(d):
        d["F"] = ex.extrair(d["texto"])
        d["ws"] = ex.norm(d["texto"]).split()
        return d
    reais = [prep(d) for d in reais]
    vistos = [d for d in reais if d["part"] == "visto"]
    nao_vistos = [d for d in reais if d["part"] == "nao_visto"]
    print(f"reais: {len(vistos)} vistos pelo gerador, {len(nao_vistos)} não vistos", flush=True)
    res = {"desenho": "perfil só com os vídeos que o gerador não viu; ver docstring", "acaso_pct": round(100 / 7, 1)}

    # ============================================ 1 e 3: perfil só com os não vistos
    aj56, y56 = ajustar(FAM, fams_reguas, nao_vistos)
    # escala de cada família: mediana da distância dos 84 vistos ao próprio criador (são reais e estão fora do perfil)
    escala = {}
    for f in fams_reguas:
        t, z, ztr = aj56[f]
        m = next(r[f] for r in REGUAS.values() if f in r)
        Dv = distancias(m, ztr, y56, z(np.vstack([t(d) for d in vistos])))
        escala[f] = float(np.median([Dv[i, IDX[d["criador"]]] for i, d in enumerate(vistos)]))
    ref = {}
    res["reais"] = {}
    for nome, regua in REGUAS.items():
        Dv = dist_regua(aj56, y56, regua, escala, vistos)
        ac_v = [SETE[int(np.argmin(Dv[i]))] == d["criador"] for i, d in enumerate(vistos)]
        ref[nome] = {c: np.array([Dv[i, IDX[c]] for i, d in enumerate(vistos) if d["criador"] == c]) for c in SETE}
        ac_l = []  # deixando um de fora dentro dos 56 (escala fixa)
        for i, d in enumerate(nao_vistos):
            aj, ytr = ajustar(FAM, list(regua), [x for j, x in enumerate(nao_vistos) if j != i])
            ac_l.append(SETE[int(np.argmin(dist_regua(aj, ytr, regua, escala, [d])[0]))] == d["criador"])
        res["reais"][nome] = {"vistos_contra_perfil_dos_nao_vistos": faixa(ac_v, rng),
                              "nao_vistos_deixando_um_de_fora": faixa(ac_l, rng)}
    print("\n== vídeo real, perfil só dos não vistos (acerto % [faixa 95%])")
    for nome, v in res["reais"].items():
        print(f"  {nome:58s} 84 vistos {fmt(v['vistos_contra_perfil_dos_nao_vistos'])}   "
              f"56 não vistos {fmt(v['nao_vistos_deixando_um_de_fora'])}")

    # cópia literal: sequências de 5 palavras do roteiro que estão nos 12 exemplos do criador
    exemplos5 = {c: set().union(*(ngramas(d["ws"]) for d in vistos if d["criador"] == c)) for c in SETE}
    copia = lambda c, ws: len(ngramas(ws) & exemplos5[c]) / max(len(ngramas(ws)), 1)
    res["copia_referencia_reais_nao_vistos_pct"] = round(100 * float(np.mean(
        [copia(d["criador"], d["ws"]) for d in nao_vistos])), 2)

    # roteiros gerados
    dono = {(d["criador"], d["video"]): d["criador"] for d in reais}
    itens = []
    fontes = [("gpt-4.1-mini", "piloto_tags_roteiros_pt.json", ("C0a", "C2", "C7", "C8"), ""),
              ("gpt-4.1-mini", "base2_roteiros_pt.json", None, ""),
              ("DeepSeek V4.1 Flash", "piloto_tags_roteiros_deepseek_pt.json", ("C0a", "C2", "C7", "C8"), ""),
              ("DeepSeek V4.1 Flash", "piloto_tags_roteiros_deepseek_r2_pt.json", ("C7",), "r2"),  # 16/10: 2ª amostra
              ("DeepSeek V4.1 Flash", "base2_roteiros_deepseek_pt.json", None, "")]
    for gerador, arq, conds, suf in fontes:
        for r in _ler(DADOS / arq, {"roteiros": []})["roteiros"]:
            if r.get("stage") != "done":
                continue
            if conds:
                g = r["condicao"].replace("piloto_", "")
                if g not in conds or not r.get("roteiro_limpo"):
                    continue
                tc, tv = r["tema_de"].split(":", 1)
                itens.append({"gerador": gerador, "grupo": g + suf, "criador": r["criador"], "texto": r["roteiro_limpo"],
                              "tema_dono": tc, "tema_video": tv, "par": (r["criador"], r["tema_de"])})
            else:
                if r.get("condicao", "base2") != "base2" or not (r.get("roteiro") or "").strip():
                    continue
                itens.append({"gerador": gerador, "grupo": r["arquitetura"], "criador": r["criador"], "texto": r["roteiro"],
                              "tema_dono": r["criador"], "tema_video": r["video"],
                              "par": (r["criador"], r["video"], r.get("repeticao", 0))})
    cache = {}
    for k, it in enumerate(itens):
        prep(it)
        tv = it["tema_video"]
        if tv not in cache:
            cache[tv] = ajustar(FAM, fams_reguas, [d for d in nao_vistos if d["video"] != tv])
        aj, ytr = cache[tv]
        it["copia"] = copia(it["criador"], it["ws"])
        it["tema_proprio"] = it["tema_dono"] == it["criador"]
        it["res"] = {}
        for nome, regua in REGUAS.items():
            D = dist_regua(aj, ytr, regua, escala, [it])[0]
            pred = SETE[int(np.argmin(D))]
            it["res"][nome] = {"acerto": pred == it["criador"], "pred": pred,
                               "pct": float(np.mean(ref[nome][it["criador"]] <= D[IDX[it["criador"]]]))}
        if (k + 1) % 100 == 0:
            print(f"  roteiros {k + 1}/{len(itens)}", flush=True)

    grupos = collections.defaultdict(list)
    for it in itens:
        grupos[(it["gerador"], it["grupo"])].append(it)
    res["roteiros"] = {}
    print("\n== roteiros, perfil só dos não vistos (acerto % [faixa 95%]; caricatura = mais perto que 90% dos vistos)")
    for (gerador, g), its in sorted(grupos.items()):
        out = {"n": len(its), "copia_media_pct": round(100 * float(np.mean([i["copia"] for i in its])), 2)}
        for nome in REGUAS:
            car = [i["res"][nome]["pct"] < 0.1 for i in its]
            cop_car = [i["copia"] for i in its if i["res"][nome]["pct"] < 0.1]
            cop_nao = [i["copia"] for i in its if i["res"][nome]["pct"] >= 0.1]
            out[nome] = {"acerto": faixa([i["res"][nome]["acerto"] for i in its], rng),
                         "caricatura": faixa(car, rng),
                         "copia_pct_caricatura_x_resto": [round(100 * float(np.mean(cop_car)), 2) if cop_car else None,
                                                          round(100 * float(np.mean(cop_nao)), 2) if cop_nao else None]}
        res["roteiros"][f"{gerador} | {g}"] = out
        print(f"  {gerador:20s} {g:4s} n={len(its):3d} cópia {out['copia_media_pct']:5.2f}%")
        for nome in REGUAS:
            o = out[nome]
            print(f"      {nome[:56]:56s} acerto {fmt(o['acerto'])}  caricatura {o['caricatura']['pct']:5.1f}%  "
                  f"cópia caric./resto {o['copia_pct_caricatura_x_resto']}")
    print(f"  cópia de referência (vídeo real não visto contra os exemplos do mesmo criador): "
          f"{res['copia_referencia_reais_nao_vistos_pct']}%")

    # ============================================ 2: tema
    res["tema"] = {}
    print("\n== tema: no piloto, roteiros com tema de outro criador; erros que vão para o dono do tema (acaso 16,7%)")
    for (gerador, g), its in sorted(grupos.items()):
        if g.startswith("A"):
            continue
        out = {}
        for nome in REGUAS:
            prop = [i for i in its if i["tema_proprio"]]
            alheio = [i for i in its if not i["tema_proprio"]]
            erros = [i for i in alheio if not i["res"][nome]["acerto"]]
            out[nome] = {"acerto_tema_proprio": faixa([i["res"][nome]["acerto"] for i in prop], rng),
                         "acerto_tema_de_outro": faixa([i["res"][nome]["acerto"] for i in alheio], rng),
                         "erros_para_o_dono_do_tema": faixa([i["res"][nome]["pred"] == i["tema_dono"] for i in erros], rng)}
        res["tema"][f"{gerador} | {g}"] = out
        for nome in REGUAS:
            o = out[nome]
            print(f"  {gerador:20s} {g:4s} {nome[:40]:40s} próprio {fmt(o['acerto_tema_proprio'])}  "
                  f"de outro {fmt(o['acerto_tema_de_outro'])}  erros→dono {fmt(o['erros_para_o_dono_do_tema'])}")

    # ============================================ 4: diferenças pareadas por tema
    def pareada(a, b, nome):
        pa = {i["par"]: i["res"][nome]["acerto"] for i in grupos.get(a, [])}
        pb = {i["par"]: i["res"][nome]["acerto"] for i in grupos.get(b, [])}
        comuns = sorted(set(pa) & set(pb))
        if not comuns:
            return None
        d = np.array([float(pb[k]) - float(pa[k]) for k in comuns])
        medias = d[rng.integers(0, len(d), (B_BOOT, len(d)))].mean(axis=1)
        return {"dif_pontos": round(100 * d.mean(), 1), "faixa95": [round(100 * float(np.percentile(medias, 2.5)), 1),
                round(100 * float(np.percentile(medias, 97.5)), 1)], "n_pares": len(comuns)}
    pares = [(("DeepSeek V4.1 Flash", "C0a"), ("DeepSeek V4.1 Flash", "C2")),
             (("DeepSeek V4.1 Flash", "C0a"), ("DeepSeek V4.1 Flash", "C7")),
             (("DeepSeek V4.1 Flash", "C2"), ("DeepSeek V4.1 Flash", "C7")),
             (("DeepSeek V4.1 Flash", "C7"), ("DeepSeek V4.1 Flash", "C7r2")),
             (("DeepSeek V4.1 Flash", "C7"), ("DeepSeek V4.1 Flash", "C8")),
             (("DeepSeek V4.1 Flash", "A1"), ("DeepSeek V4.1 Flash", "A3")),
             (("DeepSeek V4.1 Flash", "A2"), ("DeepSeek V4.1 Flash", "A3")),
             (("DeepSeek V4.1 Flash", "A1"), ("DeepSeek V4.1 Flash", "A2")),
             (("gpt-4.1-mini", "C0a"), ("gpt-4.1-mini", "C7")),
             (("gpt-4.1-mini", "C7"), ("gpt-4.1-mini", "C8")),
             (("gpt-4.1-mini", "A1"), ("gpt-4.1-mini", "A3")),
             (("gpt-4.1-mini", "C7"), ("DeepSeek V4.1 Flash", "C7")),
             (("gpt-4.1-mini", "A3"), ("DeepSeek V4.1 Flash", "A3"))]
    res["diferencas_pareadas"] = {}
    print("\n== diferenças pareadas pelo mesmo tema (pontos percentuais [faixa 95%]); faixa que cruza o zero = não separa")
    for a, b in pares:
        k = f"{a[0]} {a[1]} → {b[0]} {b[1]}"
        res["diferencas_pareadas"][k] = {nome: pareada(a, b, nome) for nome in REGUAS}
        for nome, v in res["diferencas_pareadas"][k].items():
            if v:
                print(f"  {k:52s} {nome[:40]:40s} {v['dif_pontos']:+6.1f} [{v['faixa95'][0]:+6.1f}, {v['faixa95'][1]:+6.1f}] "
                      f"pares={v['n_pares']}")

    # ============================================ 5: seleção dentro de cada rodada
    print("\n== seleção aninhada nos 140 reais (5 dobras externas × 4 internas)", flush=True)
    nomes_fam = list(FAM)
    combos = {"extrator de hoje": ["ritmo", "palavras funcionais (lista fixa)"],
              "palavras 200 + letras 3": ["palavras do corpus 200", "letras 3 mascaradas"],
              "palavras + letras + ritmo sem pontuação": ["palavras do corpus 200", "letras 3 mascaradas", "ritmo sem pontuação"],
              "v2 completa": ["palavras do corpus 200", "letras 3 mascaradas", "ritmo", "marcas de fala"],
              "só código, tudo": ["ritmo", "ritmo sem pontuação", "palavras do corpus 200", "letras 3 mascaradas",
                                  "letras 4 mascaradas", "marcas de fala", "metadiscurso por regra"],
              "v2 sem o que o cartão ensina": ["palavras do corpus 200 sem marcas de fala", "letras 3 mascaradas", "ritmo não instruído"],
              "selados + letras": ["selados", "letras 3 mascaradas"]}
    y = np.array([d["criador"] for d in reais])

    def dobras(idx, k, sem):
        r = np.random.default_rng(sem)
        out = [[] for _ in range(k)]
        for c in SETE:
            ii = [i for i in idx if y[i] == c]
            r.shuffle(ii)
            for j, i in enumerate(ii):
                out[j % k].append(i)
        return out

    def D_fora(tr, te):
        aj, ytr = ajustar(FAM, nomes_fam, [reais[i] for i in tr])
        docs = [reais[i] for i in te]
        return {(f, m): distancias(m, aj[f][2], ytr, aj[f][1](np.vstack([aj[f][0](d) for d in docs])))
                for f in nomes_fam for m in METODOS}

    def acc(Dm, ii):
        return float(np.mean([SETE[int(np.argmin(Dm[j]))] == y[i] for j, i in enumerate(ii)]))

    res["selecao_aninhada"] = {"sorteios": []}
    for sem in (1, 2, 3):
        externas = dobras(list(range(len(reais))), 5, sem)
        acertos_out, escolhas, fixa_v2 = [], [], []
        for k, te in enumerate(externas):
            tr = [i for kk, f in enumerate(externas) if kk != k for i in f]
            # distâncias internas fora da amostra para os 112 de treino
            Din = {key: np.zeros((len(tr), 7)) for key in ((f, m) for f in nomes_fam for m in METODOS)}
            pos = {i: j for j, i in enumerate(tr)}
            for te_in in dobras(tr, 4, 100 * sem + k):
                tr_in = [i for i in tr if i not in set(te_in)]
                Dk = D_fora(tr_in, te_in)
                for key, M in Dk.items():
                    for j, i in enumerate(te_in):
                        Din[key][pos[i]] = M[j]
            melhor_m = {f: max(METODOS, key=lambda m: acc(Din[(f, m)], tr)) for f in nomes_fam}
            esc = {f: float(np.median([Din[(f, melhor_m[f])][pos[i], IDX[y[i]]] for i in tr])) for f in nomes_fam}
            cand = {f"{f} ({m})": [(f, m)] for f in nomes_fam for m in METODOS}
            cand.update({c: [(f, melhor_m[f]) for f in fs] for c, fs in combos.items()})
            soma = lambda D, fms: sum(D[(f, m)] / (esc[f] + 1e-12) for f, m in fms)
            nota = {c: acc(soma(Din, fms), tr) for c, fms in cand.items()}
            esc_nome = max(nota, key=nota.get)
            Dout = D_fora(tr, te)
            acertos_out.append(acc(soma(Dout, cand[esc_nome]), te))
            fixa_v2.append(acc(soma(Dout, [("palavras do corpus 200", "euclidiana"), ("letras 3 mascaradas", "euclidiana"),
                                           ("ritmo", "euclidiana"), ("marcas de fala", "cosseno")]), te))
            escolhas.append({"escolhida": esc_nome, "acerto_interno_pct": round(100 * nota[esc_nome], 1)})
        s = {"sorteio": sem, "acerto_aninhado_pct": round(100 * float(np.mean(acertos_out)), 1),
             "v2_fixa_nas_mesmas_dobras_pct": round(100 * float(np.mean(fixa_v2)), 1), "escolhas": escolhas}
        res["selecao_aninhada"]["sorteios"].append(s)
        print(f"  sorteio {sem}: aninhado {s['acerto_aninhado_pct']}%  v2 fixa {s['v2_fixa_nas_mesmas_dobras_pct']}%  "
              f"escolhas {[e['escolhida'] for e in escolhas]}", flush=True)
    ss = res["selecao_aninhada"]["sorteios"]
    res["selecao_aninhada"]["media_aninhado_pct"] = round(float(np.mean([s["acerto_aninhado_pct"] for s in ss])), 1)
    res["selecao_aninhada"]["media_v2_fixa_pct"] = round(float(np.mean([s["v2_fixa_nas_mesmas_dobras_pct"] for s in ss])), 1)
    print(f"  média: aninhado {res['selecao_aninhada']['media_aninhado_pct']}%  "
          f"v2 fixa {res['selecao_aninhada']['media_v2_fixa_pct']}% (deixando um de fora, script 92: 77,9%)")

    res["escala_por_familia"] = escala
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
