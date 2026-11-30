"""N2 (pré-registro de 16/11, pre-registro-e-enquadramento.md, e desvio-n2-provedor.md): avaliação SEM API.

Grupos (10 amostras cada, 6 temas x 7 criadores):
  A1+P  A1 com o relatório de pesquisa fixo        DeepInfra  rodada_final_roteiros_com_pesquisa_a{n}_pt.json
  A1-D  A1 da rodada, sem mudança (controle)        DeepInfra  rodada_final_roteiros_padrao_deepinfra_a{n}_pt.json
  A1    A1 da rodada final                          Morph      rodada_final_roteiros_padrao_a{n}_pt.json
  A3    A3 da rodada final (referência)             Morph      idem
Medidas por roteiro: acerto da régua v2 (perfil nos 104 vídeos de referência, escala na mediana dos 84 de exemplo,
como no 147), números e datas por 100 palavras e travessão (contagens do 147), reaproveitamento literal do relatório
de pesquisa do tema (winnowing do 138/143: palavras, k=5, w=4; fração das impressões do roteiro presentes no
relatório). Unidade: o criador (média dos temas; cada tema é a média das amostras); faixa de 95% reamostrando os 7
criadores (10.000 vezes, semente 20261116). Os critérios aplicados abaixo são os do pré-registro, sem mudança.

Uso (WSL, venv do projeto, a partir de implementacao/):
  COM_RESERVA3=1 .venv/bin/python experimentos/159_avaliar_n2.py
Saídas: dados/159_avaliar_n2_pt.json e dados/159_avaliar_n2_saida.txt
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import pathlib
import sys
import types

import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
sys.path.insert(0, str(EXP.parent))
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


def ler(pth):
    return json.loads(pathlib.Path(pth).read_text(encoding="utf-8"))


m138 = _funcoes_do_138()
m51 = _mod("m51", "51_regua_completa_e_dele.py")
m147 = _mod("m147", "147_a3_sem_pesquisa.py")
sys.argv = [sys.argv[0]]
m = _mod("m119", "119_assunto_obediencia.py")
UNI, K, W = m138.PRINCIPAL
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = m.SETE, m.IDX
rng = np.random.default_rng(20261116)
B = 10000

# régua: perfil nos vídeos de referência, escala nos 84 de exemplo (igual ao 147)
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]
VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
p(f"vídeos de referência {len(NV)} | de exemplo {len(VIS)} | famílias {FAMS}")

# relatórios de pesquisa
PESQ = ler(DD / "rodada_final_pesquisa_6temas_pt.json")
FP_P = {t: m138.winnow(m138.kgramas(m51._norm(PESQ[t]["pesquisa"]), UNI, K), W) for t in PESQ}

FONTES = {"A1+P": ("com_pesquisa", "A1"), "A1-D": ("padrao_deepinfra", "A1"), "A1": ("padrao", "A1"), "A3": ("padrao", "A3")}
ROT = []
for g, (cond, arq) in FONTES.items():
    for n in range(1, 11):
        f = DD / f"rodada_final_roteiros_{cond}_a{n}_pt.json"
        if not f.exists():
            continue
        for r in ler(f)["roteiros"]:
            if r["arq"] == arq and r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                d = m.prep(r["roteiro"], r["criador"])
                d.update(grupo=g, amostra=n, tema=r["tema_id"], provedores=r.get("provedores"), custo=r.get("custo_usd"))
                fp = m138.winnow(m138.kgramas(m51._norm(r["roteiro"]), UNI, K), W)
                d["reaprov"] = 100.0 * len(fp & FP_P[r["tema_id"]]) / len(fp) if fp else 0.0
                ROT.append(d)
p("roteiros por grupo:", {g: sum(d["grupo"] == g for d in ROT) for g in FONTES})

N = {f: m.dist_familia(AJ, Y, f, ROT) / ESC[f] for f in FAMS}
TOT = sum(N[f] for f in FAMS)
for i, d in enumerate(ROT):
    d["acerto"] = 100.0 * (int(TOT[i].argmin()) == IDX[d["criador"]])
    d.update(m147.medidas(d))
    d["trav"] = 100.0 * d["tem_travessao"]

TEMAS = sorted({d["tema"] for d in ROT})


def por_criador(g, k):
    v = {}
    for c in SETE:
        ts = [np.mean([d[k] for d in ROT if d["grupo"] == g and d["criador"] == c and d["tema"] == t]) for t in TEMAS
              if any(d["grupo"] == g and d["criador"] == c and d["tema"] == t for d in ROT)]
        v[c] = float(np.mean(ts))
    return v


def faixa(vals):
    a = np.array(vals)
    idx = rng.integers(0, len(a), (B, len(a)))
    ms = a[idx].mean(1)
    return float(a.mean()), float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))


def dif(g1, g2, k):
    A, Bc = por_criador(g1, k), por_criador(g2, k)
    dd = [A[c] - Bc[c] for c in SETE]
    mm, lo, hi = faixa(dd)
    return {"media": mm, "lo": lo, "hi": hi, "pos": sum(x > 0 for x in dd), "neg": sum(x < 0 for x in dd),
            "por_criador": dict(zip(SETE, [round(x, 3) for x in dd]))}


RES = {"n": {g: sum(d["grupo"] == g for d in ROT) for g in FONTES}}
p("\n== Médias por grupo (média dos 7 criadores)")
p(f"{'grupo':6s} {'acerto%':>8s} {'num/100':>8s} {'reaprov%':>9s} {'travessão%':>11s} {'palavras':>9s}")
for g in FONTES:
    v = {k: float(np.mean(list(por_criador(g, k).values()))) for k in ("acerto", "numeros_e_datas_100", "reaprov", "trav", "palavras")}
    RES[g] = v
    p(f"{g:6s} {v['acerto']:8.1f} {v['numeros_e_datas_100']:8.2f} {v['reaprov']:9.2f} {v['trav']:11.1f} {v['palavras']:9.0f}")


def fmt(x, esc=""):
    return (f"{x['media']:+.2f}{esc} ({x['lo']:+.2f} a {x['hi']:+.2f}); criadores + {x['pos']} / - {x['neg']}   "
            + " ".join(f"{c[:5]} {v:+.2f}" for c, v in x["por_criador"].items()))


p("\n== Equivalência de provedor (desvio-n2-provedor.md): A1-D - A1 no acerto")
eq = dif("A1-D", "A1", "acerto")
RES["equivalencia"] = eq
p("  ", fmt(eq, " pt"))
if -7 <= eq["lo"] and eq["hi"] <= 7:
    veq = "EQUIVALENTES (faixa inteira dentro de ±7 pontos)"
elif (eq["lo"] > 0 or eq["hi"] < 0) and max(eq["pos"], eq["neg"]) >= 6:
    veq = "DIFERENTES (faixa de um lado do zero e 6+ criadores no mesmo sentido)"
else:
    veq = "INCONCLUSIVO"
p("   veredito:", veq)
RES["veredito_equivalencia"] = veq

p("\n== (a) Marcas da pesquisa: A1+P contra A1-D")
num = dif("A1+P", "A1-D", "numeros_e_datas_100")
rea = dif("A1+P", "A1-D", "reaprov")
trv = dif("A1+P", "A1-D", "trav")
RES["a"] = {"numeros": num, "reaprov": rea, "travessao": trv}
p("   números e datas por 100 palavras, diferença:", fmt(num))
p("   reaproveitamento do relatório (%), diferença:", fmt(rea))
p("   roteiros com travessão (pontos %), diferença:", fmt(trv))
nP, rP, tP = RES["A1+P"]["numeros_e_datas_100"], RES["A1+P"]["reaprov"], RES["A1+P"]["trav"]
if nP >= 4.0 and num["pos"] >= 6 and rP >= 2.0:
    va = "APARECEM"
elif nP < 2.8 and rP < 1.0:
    va = "NÃO APARECEM"
else:
    va = "INCONCLUSIVO"
vt = ("o relatório é uma das origens do travessão" if tP >= 10 else
      "o relatório, entregue à A1, não produziu travessão" if tP < 3 else "só o número")
p(f"   A1+P: {nP:.2f} números e datas por 100 palavras; reaproveitamento {rP:.2f}%; travessão em {tP:.1f}%")
p("   veredito (a):", va, "| travessão:", vt)
RES["veredito_a"], RES["veredito_travessao"] = va, vt

p("\n== (b) Acerto da régua: A1+P - A1-D")
ac = dif("A1+P", "A1-D", "acerto")
RES["b"] = ac
p("  ", fmt(ac, " pt"))
if (ac["lo"] > 0 or ac["hi"] < 0) and max(ac["pos"], ac["neg"]) >= 6:
    vb = "MUDA"
elif -7 <= ac["lo"] and ac["hi"] <= 7:
    vb = "NÃO MUDA"
else:
    vb = "INCONCLUSIVO"
p("   veredito (b):", vb)
RES["veredito_b"] = vb

p("\n== Referências (sem frase de causa): A3 - A1+P e A3 - A1, acerto e números e datas")
for g1, g2 in (("A3", "A1+P"), ("A3", "A1"), ("A1+P", "A1")):
    for k in ("acerto", "numeros_e_datas_100"):
        x = dif(g1, g2, k)
        RES.setdefault("referencias", {})[f"{g1} - {g2} | {k}"] = x
        p(f"   {g1} - {g2} | {k:20s}", fmt(x))

(DD / "159_avaliar_n2_pt.json").write_text(json.dumps(RES, ensure_ascii=False, indent=1), encoding="utf-8")
(DD / "159_avaliar_n2_saida.txt").write_text("\n".join(out_txt), encoding="utf-8")
