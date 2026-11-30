"""Tema real (pré-registro-tema-real.md, hash em pre-registro.sha256): avaliação SEM API (só cálculo local).

Material: 30 vídeos do N1 (corpus/pt/n1.json), um tema por vídeo (dados/163_temas_reais.json); roteiros A1/A2/A3 do 163
(5 amostras x 30 temas). Régua v2 de quatro famílias, perfil dos 104 vídeos de referência, escala na mediana dos 84 de
exemplo (como no 162 e no 164); atribuição entre os 7 criadores.
Medidas: acerto do vídeo original e dos roteiros por arquitetura; diferença roteiro - original por criador (média dos
temas; cada tema é a média das amostras), faixa de 95% reamostrando os 6 criadores (10.000 vezes, semente 20261116);
secundária só palavras; comparação descritiva com os temas neutros da rodada final; contenção de cada roteiro no vídeo
original do tema (impressões digitais de 5 palavras, w=4, como no 163 --checar).

Uso (WSL, a partir de implementacao/):  COM_RESERVA3=1 .venv/bin/python experimentos/167_avaliar_tema_real.py
Saídas: dados/167_tema_real_resultado.json e dados/167_tema_real_saida.txt
"""
from __future__ import annotations

import ast
import collections
import difflib
import hashlib
import importlib.util
import json
import pathlib
import sys
import types

import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DD = EXP / "dados"
out_txt = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    out_txt.append(s)


def _mod(nome, arquivo):
    sp = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def ler(pth):
    return json.loads(pathlib.Path(pth).read_text(encoding="utf-8"))


def _funcoes_do_138():
    arq = EXP / "138_plagio_winnowing.py"
    arvore = ast.parse(arq.read_text(encoding="utf-8"))
    quero = {"h64", "kgramas", "winnow"}
    corpo = [n for n in arvore.body if (isinstance(n, ast.FunctionDef) and n.name in quero)
             or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "PRINCIPAL" for t in n.targets))]
    mod = types.ModuleType("m138")
    mod.__dict__["hashlib"] = hashlib
    exec(compile(ast.Module(body=corpo, type_ignores=[]), str(arq), "exec"), mod.__dict__)
    return mod


m138 = _funcoes_do_138()
m51 = _mod("m51", "51_regua_completa_e_dele.py")
sys.argv = [sys.argv[0]]
m = _mod("m119", "119_assunto_obediencia.py")
UNI, K, W = m138.PRINCIPAL
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = list(m.SETE), m.IDX
SEIS = [c for c in SETE if c != "AtilaIamarino"]
B = 10000

# ------------------------------------------------------------------ régua (igual ao 162/164)
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]
VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
p(f"vídeos de referência {len(NV)} | de exemplo {len(VIS)} | famílias {FAMS}")


def avaliar(docs):
    N = {f: m.dist_familia(AJ, Y, f, docs) / ESC[f] for f in FAMS}
    tot = sum(N[f] for f in FAMS)
    ped = np.array([IDX[d["criador"]] for d in docs])
    return (100.0 * (tot.argmin(1) == ped), 100.0 * (N["palavras"].argmin(1) == ped), [SETE[int(i)] for i in tot.argmin(1)])


# ------------------------------------------------------------------ vídeos originais
n1 = ler(RAIZ / "corpus" / "pt" / "n1.json")
TEMAS = ler(DD / "163_temas_reais.json")
ja = {d["video"] for d in R}
ORIG = {}
for c, tm in TEMAS.items():
    for vid in tm:
        v = [x for x in n1[c] if vid in x["video"]][0]
        assert v["video"] not in ja, f"vídeo do N1 já está na base: {v['video']}"
        d = m.prep(v["transcription"].strip(), c, video=v["video"], part="n1")
        d.update(vid=vid, crit=c)
        ORIG[vid] = d
VID = list(ORIG)
ac, acp, atr = avaliar([ORIG[v] for v in VID])
for v, a, b, t in zip(VID, ac, acp, atr):
    ORIG[v].update(acerto=a, acerto_pal=b, atribuido=t)
p(f"vídeos originais: {len(VID)} | acerto {np.mean(ac):.1f}% | só palavras {np.mean(acp):.1f}%")

# ------------------------------------------------------------------ roteiros do teste
ROT, vazios = [], []
for n in range(1, 6):
    for r in ler(DD / f"163_roteiros_a{n}_pt.json")["roteiros"]:
        if r.get("stage") != "done" or not (r.get("roteiro") or "").strip():
            vazios.append((r["arq"], r["criador"], r["tema_id"], n))
            continue
        d = m.prep(r["roteiro"], r["criador"])
        d.update(arq=r["arq"], amostra=n, vid=r["tema_id"], crit=r["criador"])
        ROT.append(d)
ARQS = ["A1", "A2", "A3"]
p("roteiros por arquitetura:", {a: sum(d["arq"] == a for d in ROT) for a in ARQS}, "| ausentes/sem texto:", vazios)
ac, acp, atr = avaliar(ROT)
for d, a, b, t in zip(ROT, ac, acp, atr):
    d.update(acerto=a, acerto_pal=b, atribuido=t)

# ------------------------------------------------------------------ cópia contra o vídeo original do tema
FPV = {v: set(m138.winnow(m138.kgramas(m51._norm(ORIG[v]["texto"]), UNI, K), W)) for v in VID}
TOKV = {v: m51._norm(ORIG[v]["texto"]) for v in VID}
for d in ROT:
    toks = m51._norm(d["texto"])
    fp = m138.winnow(m138.kgramas(toks, UNI, K), W)
    d["copia"] = 100.0 * len(set(fp) & FPV[d["vid"]]) / len(fp) if fp else 0.0
    sm = difflib.SequenceMatcher(None, autojunk=False)
    sm.set_seq2(TOKV[d["vid"]])
    sm.set_seq1(toks)
    d["trecho"] = sm.find_longest_match(0, len(toks), 0, len(TOKV[d["vid"]])).size
    d["acima5"] = 100.0 * float(d["copia"] > 5)

# ------------------------------------------------------------------ agregações
rng = np.random.default_rng(20261116)


def faixa(vals):
    a = np.array(vals, dtype=float)
    ms = a[rng.integers(0, len(a), (B, len(a)))].mean(1)
    return float(a.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))


def por_tema(arq, k):
    r = {c: [] for c in SEIS}
    for v in VID:
        xs = [d[k] for d in ROT if d["arq"] == arq and d["vid"] == v]
        if xs:
            r[ORIG[v]["crit"]].append(float(np.mean(xs)))
    return r


def por_tema_orig(k):
    r = {c: [] for c in SEIS}
    for v in VID:
        r[ORIG[v]["crit"]].append(float(ORIG[v][k]))
    return r


def media_cr(dic):
    return {c: float(np.mean(x)) for c, x in dic.items()}


def dif_orig(arq, k_rot, k_orig):
    """roteiro - original por criador (média dos 5 temas; cada tema = média das amostras menos o original do tema)"""
    r, o = por_tema(arq, k_rot), por_tema_orig(k_orig)
    dd = {}
    for c in SEIS:
        vs = [v for v in VID if ORIG[v]["crit"] == c]
        dd[c] = float(np.mean([np.mean([d[k_rot] for d in ROT if d["arq"] == arq and d["vid"] == v]) - ORIG[v][k_orig] for v in vs]))
    mm, lo, hi = faixa(list(dd.values()))
    return {"media": mm, "lo": lo, "hi": hi, "pos": sum(x > 0 for x in dd.values()), "neg": sum(x < 0 for x in dd.values()),
            "zero": sum(x == 0 for x in dd.values()), "por_criador": dd,
            "roteiro": float(np.mean(list(media_cr(r).values()))), "original": float(np.mean(list(media_cr(o).values())))}


def veredito(x):
    if x["lo"] <= 0 <= x["hi"] and x["media"] >= -10:
        return "PERTO DO ORIGINAL"
    if x["hi"] < 0:
        return "ABAIXO DO ORIGINAL"
    return "INCONCLUSIVO"


RES = {"n_roteiros": {a: sum(d["arq"] == a for d in ROT) for a in ARQS}, "ausentes": vazios}
o_cr = media_cr(por_tema_orig("acerto"))
RES["original"] = {"acerto": float(np.mean(list(o_cr.values()))), "acerto_global_30": float(np.mean([ORIG[v]["acerto"] for v in VID])),
                   "por_criador": o_cr, "so_palavras": float(np.mean(list(media_cr(por_tema_orig("acerto_pal")).values()))),
                   "erros": [(ORIG[v]["crit"], ORIG[v]["atribuido"]) for v in VID if not ORIG[v]["acerto"]]}
p(f"\n== Vídeo original (6 criadores, média por criador): {RES['original']['acerto']:.1f}% ({sum(ORIG[v]['acerto'] for v in VID) / 100:.0f} de 30)"
  f" | por criador: " + "; ".join(f"{c} {v:.0f}" for c, v in o_cr.items()))
p("   erros do original (criador→atribuído):", RES["original"]["erros"], "| só palavras %.1f%%" % RES["original"]["so_palavras"])

# ------------------------------------------------------------------ acerto por arquitetura e veredito
p("\n== Acerto da régua por arquitetura (média dos 6 criadores) e diferença roteiro - original")
RES["arq"] = {}
for a in ARQS:
    acr = media_cr(por_tema(a, "acerto"))
    x = dif_orig(a, "acerto", "acerto")
    xp = dif_orig(a, "acerto_pal", "acerto_pal")
    mm, lo, hi = faixa(list(acr.values()))
    glob = float(np.mean([d["acerto"] for d in ROT if d["arq"] == a]))
    x["veredito"] = veredito(x)
    RES["arq"][a] = {"acerto_6criadores": mm, "faixa_acerto": [lo, hi], "acerto_global_roteiros": glob, "por_criador": acr,
                     "dif": x, "dif_so_palavras": xp, "so_palavras": xp["roteiro"]}
    p(f"{a}: acerto {mm:.1f}% (faixa {lo:.1f} a {hi:.1f}; global {glob:.1f}% em {sum(d['arq'] == a for d in ROT)} roteiros) | original {x['original']:.1f}%")
    p(f"    roteiro - original: {x['media']:+.1f} ({x['lo']:+.1f} a {x['hi']:+.1f}); criadores + {x['pos']} / - {x['neg']} / 0 {x['zero']}   "
      + " ".join(f"{c[:5]} {v:+.1f}" for c, v in x["por_criador"].items()))
    p(f"    VEREDITO: {x['veredito']}")
    p(f"    secundária só palavras: roteiro {xp['roteiro']:.1f}% contra original {xp['original']:.1f}%; dif {xp['media']:+.1f} ({xp['lo']:+.1f} a {xp['hi']:+.1f})")

# ------------------------------------------------------------------ comparação com temas neutros da rodada final
p("\n== Comparação descritiva com os temas neutros da rodada final (6 criadores, sem o Átila; 10 amostras)")


def neutro(cond, arq):
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    docs = []
    for n in range(1, 11):
        f = DD / f"rodada_final_roteiros_{cond}_a{n}_pt.json"
        if not f.exists():
            continue
        for r in ler(f)["roteiros"]:
            if r["arq"] == arq and r.get("stage") == "done" and (r.get("roteiro") or "").strip() and r["criador"] in SEIS:
                d = m.prep(r["roteiro"], r["criador"])
                d.update(tema=r["tema_id"], crit=r["criador"])
                docs.append(d)
    if not docs:
        return None
    a_, _, _ = avaliar(docs)
    for d, x in zip(docs, a_):
        acc[d["crit"]][d["tema"]].append(x)
    cr = {c: float(np.mean([np.mean(v) for v in acc[c].values()])) for c in SEIS}
    return cr, len(docs)


RES["neutros"] = {}
for cond, rot in (("padrao_deepinfra", "mesmo provedor do teste"), ("padrao", "Morph, provedor da rodada")):
    for a in ARQS:
        r = neutro(cond, a)
        if r is None:
            continue
        cr, nd = r
        mm, lo, hi = faixa(list(cr.values()))
        tr = media_cr(por_tema(a, "acerto"))
        dd = [tr[c] - cr[c] for c in SEIS]
        dm, dlo, dhi = faixa(dd)
        RES["neutros"][f"{a}_{cond}"] = {"acerto": mm, "faixa": [lo, hi], "n_roteiros": nd, "dif_temareal_menos_neutro": [dm, dlo, dhi],
                                         "pos": sum(x > 0 for x in dd), "neg": sum(x < 0 for x in dd), "por_criador": cr}
        p(f"{a} neutro ({cond}; {rot}; {nd} roteiros): {mm:.1f}% ({lo:.1f} a {hi:.1f}) | tema real {RES['arq'][a]['acerto_6criadores']:.1f}% | tema real - neutro {dm:+.1f} ({dlo:+.1f} a {dhi:+.1f}); criadores + {sum(x > 0 for x in dd)} / - {sum(x < 0 for x in dd)}")

# ------------------------------------------------------------------ cópia
p("\n== Cópia: contenção do roteiro no vídeo original do tema (impressões digitais de 5 palavras, w=4)")
RES["copia"] = {}
for a in ARQS:
    xs = [d for d in ROT if d["arq"] == a]
    med = float(np.mean([d["copia"] for d in xs]))
    n5 = sum(d["copia"] > 5 for d in xs)
    pct5 = 100.0 * n5 / len(xs)
    lim = "COM RESSALVA DE CÓPIA" if (med >= 1.0 or pct5 >= 2.0) else "dentro dos limites"
    mx = max(xs, key=lambda d: d["copia"])
    RES["copia"][a] = {"media": med, "max": mx["copia"], "n_acima5": n5, "pct_acima5": pct5, "n": len(xs), "limite": lim,
                       "max_trecho_palavras": max(d["trecho"] for d in xs), "n_trecho9": sum(d["trecho"] >= 9 for d in xs)}
    p(f"{a}: média {med:.3f}% | máxima {mx['copia']:.2f}% ({mx['crit']}, {mx['vid']}, amostra {mx['amostra']}) | acima de 5%: {n5} de {len(xs)} ({pct5:.2f}%) | maior trecho comum {RES['copia'][a]['max_trecho_palavras']} palavras; roteiros com trecho >= 9: {RES['copia'][a]['n_trecho9']} | {lim}")
top = sorted(ROT, key=lambda d: -d["copia"])[:8]
RES["copia_top"] = [{"arq": d["arq"], "criador": d["crit"], "tema_id": d["vid"], "amostra": d["amostra"], "copia": d["copia"], "trecho": d["trecho"]} for d in top]
p("maiores contenções:", "; ".join(f"{d['arq']} {d['crit']} {d['vid']} a{d['amostra']} {d['copia']:.2f}% (trecho {d['trecho']})" for d in top))
acima = [d for d in ROT if d["copia"] > 5]
RES["acima_de_5"] = [{"arq": d["arq"], "criador": d["crit"], "tema_id": d["vid"], "amostra": d["amostra"], "copia": d["copia"]} for d in acima]
p(f"roteiros acima de 5% (a listar): {len(acima)}", [(d['arq'], d['crit'], d['vid'], d['amostra'], round(d['copia'], 2)) for d in acima])
p(f"média geral da contenção: {np.mean([d['copia'] for d in ROT]):.3f}% (referência: sobreposição natural entre vídeos reais do mesmo criador, 0,09% a 0,15%)")
if acima:
    p("acerto sem os roteiros acima de 5%:", {a: round(float(np.mean([d['acerto'] for d in ROT if d['arq'] == a and d['copia'] <= 5])), 1) for a in ARQS})

(DD / "167_tema_real_resultado.json").write_text(json.dumps(RES, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
(DD / "167_tema_real_saida.txt").write_text("\n".join(out_txt), encoding="utf-8")
