"""172: correlação entre as distâncias das 4 famílias da régua v2 e contribuição de cada família (só cálculo local, sem API).

Reaproveita a régua do 136 (perfil dos 104 nunca vistos, escala = mediana, nos 84 lidos, da distância de cada vídeo
ao próprio criador). Calcula, nos 84 lidos, nos 104 reservados (deixando um de fora) e nos roteiros da rodada final:
  (a) correlação (Pearson e Spearman) entre as famílias, usando a distância normalizada ao criador CERTO (nos
      roteiros, ao pedido);
  (b) idem para a distância normalizada ao VENCEDOR (criador de menor soma);
  (c) idem para a margem por família (rival mais próximo − próprio), que é o que decide;
  (d) correlação com as 7 distâncias de cada texto centradas na média do próprio texto (tira o efeito de tamanho/escala do texto);
  (e) contribuição: acerto de cada família sozinha; em quantos textos a família sozinha indica o mesmo criador que a soma;
      acerto da soma sem cada família.
Uso: python experimentos/172_correlacao_familias_regua.py saida.json
"""
import collections, importlib.util, json, pathlib, sys
import numpy as np

EXP = pathlib.Path(__file__).resolve().parent
SAIDA = sys.argv[1] if len(sys.argv) > 1 else None
sys.path.insert(0, str(EXP.parent)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2]); SETE, IDX = m.SETE, m.IDX
DD = EXP / "dados"
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}
ESC = {f: float(np.median([DV[f][i, IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
NVn = {f: np.zeros((len(NV), 7)) for f in FAMS}
for i, d in enumerate(NV):
    aj, y = m.ajustar(FAMS, [x for j, x in enumerate(NV) if j != i])
    for f in FAMS:
        NVn[f][i] = m.dist_familia(aj, y, f, [d])[0]


def rank(a):
    o = a.argsort(); r = np.empty(len(a)); r[o] = np.arange(len(a)); 
    for v in np.unique(a):  # empates: posto médio
        ix = a == v
        if ix.sum() > 1: r[ix] = r[ix].mean()
    return r


def corr(M, spearman=False):
    X = np.column_stack([rank(M[:, k]) if spearman else M[:, k] for k in range(M.shape[1])])
    return np.corrcoef(X.T)


def tabela(C):
    return {FAMS[i]: {FAMS[j]: round(float(C[i, j]), 2) for j in range(len(FAMS))} for i in range(len(FAMS))}


def analisar(N, pedido):
    """N: dict família -> (n × 7) distâncias já divididas pela escala; pedido: índice do criador certo/pedido."""
    n = len(pedido); ii = np.arange(n)
    TOT = sum(N[f] for f in FAMS)
    venc = TOT.argmin(1)
    T2 = TOT.copy(); T2[ii, pedido] = np.inf; rival = T2.argmin(1)
    own = np.column_stack([N[f][ii, pedido] for f in FAMS])
    win = np.column_stack([N[f][ii, venc] for f in FAMS])
    marg = np.column_stack([N[f][ii, rival] - N[f][ii, pedido] for f in FAMS])
    cen = np.concatenate([np.column_stack([(N[f] - N[f].mean(1, keepdims=True)).ravel() for f in FAMS])]) 
    out = {"n": n, "acerto_soma_pct": round(100 * float(np.mean(venc == pedido)), 1)}
    for nome, M in (("distancia_ao_criador_certo", own), ("distancia_ao_vencedor", win), ("margem_por_familia", marg),
                    ("distancias_centradas_no_texto_7_criadores", cen)):
        out[nome] = {"pearson": tabela(corr(M)), "spearman": tabela(corr(M, True))}
    solo = {}
    for k, f in enumerate(FAMS):
        a = N[f].argmin(1)
        sem = sum(N[g] for g in FAMS if g != f).argmin(1)
        solo[f] = {"acerto_sozinha_pct": round(100 * float(np.mean(a == pedido)), 1),
                   "concorda_com_a_soma_pct": round(100 * float(np.mean(a == venc)), 1),
                   "acerto_soma_sem_ela_pct": round(100 * float(np.mean(sem == pedido)), 1),
                   "soma_sem_ela_muda_o_vencedor_pct": round(100 * float(np.mean(sem != venc)), 1),
                   "margem_media": round(float(marg[:, k].mean()), 3),
                   "participacao_na_margem_pct": round(100 * float(marg[:, k].mean() / marg.sum(1).mean()), 1)}
    out["contribuicao"] = solo
    cc = collections.Counter(sum(int(N[f].argmin(1)[i] == venc[i]) for f in FAMS) for i in range(n))
    out["quantas_familias_concordam_com_a_soma"] = {str(k): round(100 * v / n, 1) for k, v in sorted(cc.items())}
    return out


res = {"escala": ESC}
res["lidos_84"] = analisar({f: DV[f] / ESC[f] for f in FAMS}, np.array([IDX[d["criador"]] for d in VIS]))
res["reservados_104_deixando_um_de_fora"] = analisar({f: NVn[f] / ESC[f] for f in FAMS}, np.array([IDX[d["criador"]] for d in NV]))
# rodada final (mesmos grupos do 136)
COND = {"padrao": ("A1", "A2", "A3"), "generico": ("A1",), "sem_lista": ("A1",)}
NOME = {"generico": "Genérico", "sem_lista": "A1 sem lista"}
ROT = []
for cond, arqs in COND.items():
    for k in range(1, 11):
        for r in json.loads((DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in arqs and (r.get("roteiro") or "").strip():
                d = m.prep(r["roteiro"], r["criador"]); d["grupo"] = NOME.get(cond, r["arq"]); ROT.append(d)
DG = {f: m.dist_familia(AJ, Y, f, ROT) / ESC[f] for f in FAMS}
ped = np.array([IDX[d["criador"]] for d in ROT]); grp = np.array([d["grupo"] for d in ROT])
res["rodada_todos"] = analisar(DG, ped)
for g in ("A1", "A2", "A3", "A1 sem lista", "Genérico"):
    ix = grp == g
    res[f"rodada_{g}"] = analisar({f: DG[f][ix] for f in FAMS}, ped[ix])
if SAIDA:
    pathlib.Path(SAIDA).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
def p(nome, C):
    print(nome); 
    for f in FAMS: print("  %-26s" % f, " ".join("%5.2f" % C[f][g] for g in FAMS))
for k in ("lidos_84", "reservados_104_deixando_um_de_fora", "rodada_todos"):
    r = res[k]; print("==", k, "n", r["n"], "acerto soma", r["acerto_soma_pct"])
    for t in ("distancia_ao_criador_certo", "distancia_ao_vencedor", "margem_por_familia", "distancias_centradas_no_texto_7_criadores"):
        p(t + " pearson", r[t]["pearson"]); p(t + " spearman", r[t]["spearman"])
    for f, v in r["contribuicao"].items(): print("  ", f, v)
    print("  nº de famílias que concordam com a soma:", r["quantas_familias_concordam_com_a_soma"])
