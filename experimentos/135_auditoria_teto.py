"""12/11 (reunião de 11/11, ponto 1): auditoria do teto e das duas amostras de vídeos reais. Sem API.

Perguntas:
  A. O acerto dos nunca vistos (76,9%) depende dos vídeos usados no desenho da régua (15/10)? A reserva 3 (48 vídeos)
     entrou depois do desenho; holdout + reserva 2 (56) entraram no desenho. Se a régua tivesse sido ajustada a eles,
     a reserva 3 acertaria bem menos.
  B. A escala que pesa as 4 famílias é a mediana das distâncias nos 84 lidos, a mesma amostra do teto (71,4%).
     Trocando a escala por uma calculada só nos nunca vistos (ou por pesos iguais), o teto e o resultado das
     arquiteturas mudam? Se a escala dos lidos favorecesse a A3, a vantagem dela mudaria.
  C. Por que 76,9% contra 71,4%? Efeito de amostra: cada lote é mais parecido consigo mesmo? Mede o acerto dos lidos
     com deixar-um-de-fora dentro dos lidos (perfil feito com os outros lidos), e o dos nunca vistos contra um perfil
     feito com os lidos.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/135_auditoria_teto.py
Saída: dados/135_auditoria_teto_pt.json"""
import collections, importlib.util, json, pathlib, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2])
CORP = EXP.parent / "corpus" / "pt"
origem = {}
for arq in ("holdout", "reserva2", "reserva3"):
    for c, vs in json.loads((CORP / f"{arq}.json").read_text(encoding="utf-8")).items():
        for v in vs:
            origem[(c, v["video"])] = arq
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
for d in NV:
    d["origem"] = origem.get((d["criador"], d["video"]), "?")
rng = np.random.default_rng(20261112)


def faixa(a, B=5000):
    a = np.asarray(a, float)
    bs = a[rng.integers(0, len(a), (B, len(a)))].mean(1)
    return [round(100 * a.mean(), 1), round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1), len(a)]


def acerto(D, esc, docs):
    tot = sum(D[f] / (esc[f] + 1e-12) for f in FAMS)
    return [m.SETE[int(i)] == d["criador"] for i, d in zip(tot.argmin(1), docs)]


def loo(base):
    D = {f: np.zeros((len(base), 7)) for f in FAMS}
    for i, d in enumerate(base):
        aj, y = m.ajustar(FAMS, [x for j, x in enumerate(base) if j != i])
        for f in FAMS:
            D[f][i] = m.dist_familia(aj, y, f, [d])[0]
    return D


AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC_L = {f: float(np.median([DV[f][i, m.IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
DN = loo(NV)
ESC_N = {f: float(np.median([DN[f][i, m.IDX[d["criador"]]] for i, d in enumerate(NV)])) for f in FAMS}
ESC_1 = {f: 1.0 for f in FAMS}
out = {"escalas": {"lidos (atual)": ESC_L, "nunca vistos": ESC_N}}

# A. reserva 3 contra holdout + reserva 2 (régua atual)
aN = acerto(DN, ESC_L, NV)
out["A_por_origem"] = {o: faixa([a for a, d in zip(aN, NV) if d["origem"] == o]) for o in ("holdout", "reserva2", "reserva3")}
out["A_desenho_vs_depois"] = {"holdout+reserva2 (no desenho)": faixa([a for a, d in zip(aN, NV) if d["origem"] != "reserva3"]),
                              "reserva3 (depois do desenho)": faixa([a for a, d in zip(aN, NV) if d["origem"] == "reserva3"]),
                              "todos os 104": faixa(aN)}
# B. troca da escala
out["B_teto_lidos"] = {k: faixa(acerto(DV, e, VIS)) for k, e in (("escala dos lidos (atual)", ESC_L), ("escala dos nunca vistos", ESC_N), ("pesos iguais", ESC_1))}
out["B_nunca_vistos"] = {k: faixa(acerto(DN, e, NV)) for k, e in (("escala dos lidos (atual)", ESC_L), ("escala dos nunca vistos", ESC_N), ("pesos iguais", ESC_1))}
DD = EXP / "dados"
rot = collections.defaultdict(list)
for cond, arqs in (("padrao", ("A1", "A2", "A3")), ("generico", ("A1",))):
    for k in range(1, 11):
        for r in json.loads((DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in arqs and (r.get("roteiro") or "").strip():
                rot["Genérico" if cond == "generico" else r["arq"]].append(r)
out["B_rodada"] = {}
for g, L in rot.items():
    docs = [m.prep(r["roteiro"], r["criador"]) for r in L]
    Dg = {f: m.dist_familia(AJ, Y, f, docs) for f in FAMS}
    out["B_rodada"][g] = {k: faixa(acerto(Dg, e, docs)) for k, e in (("escala dos lidos (atual)", ESC_L), ("escala dos nunca vistos", ESC_N), ("pesos iguais", ESC_1))}
# C. efeito de amostra
DL = loo(VIS)
ESC_LL = {f: float(np.median([DL[f][i, m.IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
AJL, YL = m.ajustar(FAMS, VIS)
DNL = {f: m.dist_familia(AJL, YL, f, NV) for f in FAMS}
out["C_amostra"] = {"nunca vistos, perfil nos nunca vistos (deixa um de fora) [76,9%]": faixa(acerto(DN, ESC_L, NV)),
                    "lidos, perfil nos nunca vistos [teto 71,4%]": faixa(acerto(DV, ESC_L, VIS)),
                    "lidos, perfil nos lidos (deixa um de fora)": faixa(acerto(DL, ESC_LL, VIS)),
                    "nunca vistos, perfil nos lidos": faixa(acerto(DNL, ESC_LL, NV))}
out["C_por_criador"] = {c: {"nunca vistos": faixa([a for a, d in zip(aN, NV) if d["criador"] == c]),
                            "lidos": faixa([a for a, d in zip(acerto(DV, ESC_L, VIS), VIS) if d["criador"] == c])} for c in m.SETE}
(DD / "135_auditoria_teto_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "escalas"}, ensure_ascii=False, indent=1))
print("escalas", json.dumps(out["escalas"], ensure_ascii=False))
