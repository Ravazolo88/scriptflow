"""Ablação completa da régua v2 (04/11): cada família sozinha e todas as combinações (15), nos vídeos reais da base
em mp3. Lidos = 84 vídeos que o gerador lê (perfil feito nos nunca vistos); nunca vistos = deixa-um-de-fora.
Também guarda, para a régua completa, a posição do criador certo no ranking das 7 distâncias. Sem API.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt ~/tcc-estilo/.venv/bin/python experimentos/130_ablacao_regua_reais.py <experimentos> experimentos/dados/130_ablacao_regua_mp3_pt.json"""
import importlib.util, itertools, json, sys, collections
import numpy as np

EXP, SAIDA = sys.argv[1], sys.argv[2]
sys.path.insert(0, EXP + "/.."); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP + "/119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)

FAMS = list(m.REGUAS[m.V2])  # palavras, letras, ritmo, marcas de fala
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; VIS = [d for d in R if d["part"] == "visto"]
print(f"famílias {FAMS} | nunca vistos {len(NV)} | lidos {len(VIS)}", flush=True)

AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, VIS) for f in FAMS}                 # lidos × 7
ESC = {f: float(np.median([DV[f][i, m.IDX[d["criador"]]] for i, d in enumerate(VIS)])) for f in FAMS}
DN = {f: np.zeros((len(NV), 7)) for f in FAMS}                          # nunca vistos, deixa-um-de-fora
for i, d in enumerate(NV):
    aj, y = m.ajustar(FAMS, [x for j, x in enumerate(NV) if j != i])
    for f in FAMS:
        DN[f][i] = m.dist_familia(aj, y, f, [d])[0]

rng = np.random.default_rng(20261104)
def faixa(acertos, B=5000):
    a = np.array(acertos, float)
    bs = a[rng.integers(0, len(a), (B, len(a)))].mean(1)
    return [round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)]

def avaliar(fs, D, docs):
    tot = sum(D[f] / (ESC[f] + 1e-12) for f in fs)
    verdade = np.array([m.IDX[d["criador"]] for d in docs])
    pred = tot.argmin(1)
    rank = (tot < tot[np.arange(len(docs)), verdade][:, None]).sum(1) + 1   # 1 = criador certo é o mais perto
    return pred, verdade, rank

out = {"familias": FAMS, "n_lidos": len(VIS), "n_nunca_vistos": len(NV), "combinacoes": []}
for k in range(1, 5):
    for fs in itertools.combinations(FAMS, k):
        linha = {"familias": list(fs), "n_familias": k}
        for nome, D, docs in (("lidos", DV, VIS), ("nunca_vistos", DN, NV)):
            pred, verd, rank = avaliar(fs, D, docs)
            ac = (pred == verd)
            por = collections.defaultdict(list)
            for a, d in zip(ac, docs): por[d["criador"]].append(a)
            linha[nome] = {"acerto": round(100 * ac.mean(), 1), "faixa95": faixa(ac),
                           "entre_2_primeiros": round(100 * (rank <= 2).mean(), 1),
                           "posicao_media_do_certo": round(float(rank.mean()), 2),
                           "por_criador": {c: round(100 * np.mean(v), 1) for c, v in por.items()}}
        out["combinacoes"].append(linha)
        print(f"{' + '.join(fs):45s} lidos {linha['lidos']['acerto']:5.1f} {linha['lidos']['faixa95']} | "
              f"nunca vistos {linha['nunca_vistos']['acerto']:5.1f} {linha['nunca_vistos']['faixa95']}", flush=True)

# régua completa: diferença pareada de cada combinação contra ela (mesmos vídeos), e o ranking do criador certo
def ac_de(fs, D, docs):
    p, v, _ = avaliar(fs, D, docs); return (p == v).astype(float)
for nome, D, docs in (("lidos", DV, VIS), ("nunca_vistos", DN, NV)):
    base = ac_de(FAMS, D, docs)
    for linha in out["combinacoes"]:
        dif = ac_de(linha["familias"], D, docs) - base
        bs = dif[rng.integers(0, len(dif), (5000, len(dif)))].mean(1)
        linha[nome]["contra_completa"] = {"pontos": round(100 * dif.mean(), 1),
                                          "faixa95": [round(100 * float(np.percentile(bs, 2.5)), 1),
                                                      round(100 * float(np.percentile(bs, 97.5)), 1)]}
    pred, verd, rank = avaliar(FAMS, D, docs)
    det = {}
    for c in m.SETE:
        ii = [i for i, d in enumerate(docs) if d["criador"] == c]
        det[c] = {"posicao_do_certo": dict(sorted(collections.Counter(int(rank[i]) for i in ii).items())),
                  "atribuido_quando_erra": dict(collections.Counter(m.SETE[int(pred[i])] for i in ii if pred[i] != verd[i]))}
    out[f"ranking_regua_completa_{nome}"] = det

json.dump(out, open(SAIDA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("gravado", SAIDA)
