"""170: conferência independente do Delta de Burrows nas palavras (só leitura/cálculo, sem API).

Reimplementa do zero (sem usar as funções do 92) a atribuição deixando um de fora, entre os 7 criadores,
com as N palavras mais frequentes do treino: z-escore de cada palavra pela média e desvio dos vídeos de treino;
perfil do criador = média dos z dos vídeos dele; distâncias euclidiana, Delta de Burrows (média das diferenças
absolutas) e Cosine Delta. Variante B: perfil por texto único (frequência do criador com os vídeos
concatenados, z pela média e desvio entre perfis de criadores, como no Delta original de 2002).
Uso: python experimentos/170_conferencia_delta_palavras.py [saida.json]
"""
import collections, json, pathlib, sys, importlib.util
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
sp = importlib.util.spec_from_file_location("ext", AQUI / "extrator_deterministico.py")
ex = importlib.util.module_from_spec(sp); sp.loader.exec_module(ex)


def ler(arq):
    out = []
    d = json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8"))
    for c, vs in d.items():
        for v in vs:
            t = v["transcription"].strip()
            if c in SETE and t:
                out.append((c, ex.norm(t).split()))
    return out


def loo(docs, N, variante):
    y = np.array([c for c, _ in docs]); n = len(docs)
    acertos = {"euclidiana": 0, "burrows": 0, "cosseno": 0}
    for i in range(n):
        tr = [j for j in range(n) if j != i]
        cont = collections.Counter(w for j in tr for w in docs[j][1])
        vocab = [w for w, _ in cont.most_common(N)]
        ix = {w: k for k, w in enumerate(vocab)}

        def freq(ws):
            v = np.zeros(N)
            for w in ws:
                k = ix.get(w)
                if k is not None:
                    v[k] += 1
            return v / max(len(ws), 1)
        X = np.vstack([freq(docs[j][1]) for j in tr]); ytr = y[tr]; x = freq(docs[i][1])
        if variante == "A":  # z pelos vídeos de treino, perfil = média dos z
            mu, sd = X.mean(0), X.std(0)
            ok = sd > 1e-9
            Z = (X[:, ok] - mu[ok]) / sd[ok]; z = (x[ok] - mu[ok]) / sd[ok]
            cen = np.vstack([Z[ytr == c].mean(0) for c in SETE])
        else:  # B: perfil de criador = vídeos concatenados; z entre os 7 perfis
            P = np.vstack([freq([w for j in tr if y[j] == c for w in docs[j][1]]) for c in SETE])
            mu, sd = P.mean(0), P.std(0)
            ok = sd > 1e-9
            cen = (P[:, ok] - mu[ok]) / sd[ok]; z = (x[ok] - mu[ok]) / sd[ok]
        dist = {"euclidiana": np.linalg.norm(cen - z, axis=1), "burrows": np.abs(cen - z).mean(1),
                "cosseno": 1 - (cen @ z) / (np.linalg.norm(cen, axis=1) * np.linalg.norm(z) + 1e-12)}
        for m, d in dist.items():
            acertos[m] += SETE[int(np.argmin(d))] == y[i]
    return {m: round(100 * a / n, 1) for m, a in acertos.items()}


if __name__ == "__main__":
    b140 = ler("transcriptions.json") + ler("holdout.json") + ler("reserva2.json")
    b188 = b140 + ler("reserva3.json")
    # reprodução do número do Apêndice A: corpus anterior à retranscrição em mp3 (corpus/pt/_antes_0311, 03/11)
    d_ant = json.loads((RAIZ / "corpus" / "pt" / "_antes_0311" / "transcriptions.json").read_text(encoding="utf-8"))
    h_ant = json.loads((RAIZ / "corpus" / "pt" / "_antes_0311" / "holdout.json").read_text(encoding="utf-8"))
    antes = [(c, ex.norm(v["transcription"].strip()).split()) for dd in (d_ant, h_ant) for c, vs in dd.items()
             for v in vs if c in SETE and v["transcription"].strip()] + ler("reserva2.json")
    r_ant = loo(antes, 200, "A")
    print("base140_antes_0311 (m4a) varA N=200", r_ant, flush=True)
    res = {"base140_antes_0311_varA_N200": r_ant}
    for nome, docs in (("base140", b140), ("base188", b188)):
        res[nome] = {"n": len(docs)}
        for var in ("A", "B"):
            for N in (50, 100, 200, 500, 1000):
                if var == "B" and N not in (200, 1000):
                    continue
                r = loo(docs, N, var)
                res[nome][f"var{var}_N{N}"] = r
                print(nome, len(docs), f"var{var}", f"N={N}", r, flush=True)
    if len(sys.argv) > 1:
        pathlib.Path(sys.argv[1]).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
