"""182 — Base comum da investigação das anomalias (25/11). Só cálculo local: sem API, sem modelo, sem .env.

Reaproveita a régua do 101._base (perfil = 104 vídeos reservados; escala global por família = mediana, nos 84 lidos,
da distância ao próprio criador). Carrega todos os conjuntos usados nos scripts 183 em diante e oferece:
  famD(docs)  -> {família: matriz (n, 7) de distâncias JÁ divididas pela escala}
  soma(Dd, sem=None), atrib(tot), tracos(doc)
Uso: from importlib import util; ou importar via _mod("b182", "182_base_anomalias.py").
"""
from __future__ import annotations
import collections, importlib.util, json, pathlib, re, sys
import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
sys.path.insert(0, str(RAIZ))


def _mod(n, a):
    s = importlib.util.spec_from_file_location(n, AQUI / a)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


m101 = _mod("m101", "101_rodada_final.py")
B = m101._base()
m93, IDX, prep, aj, y, escala, SETE = B["m93"], B["IDX"], B["prep"], B["aj"], B["y"], B["escala"], m101.SETE
ex = _mod("ext182", "extrator_deterministico.py")
REG = B["rs"]["régua"]
FAMS = list(REG)
ABR = {"palavras do corpus 200": "palavras", "letras 3 mascaradas": "letras", "ritmo": "ritmo", "marcas de fala": "marcas"}
CURTO = {"CienciaTodoDia": "CTD", "Nerdologia": "Nerd", "AtilaIamarino": "Atila", "DrauzioVarella": "Drauzio",
         "PauloJubilut": "Paulo", "ManualDoMundo": "Manual", "VoceSabia": "VSabia"}


def ler_corpus(arq):
    return json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8"))


def _reais():
    vis, nv = [], []
    for arq, dest, part in (("transcriptions.json", vis, "lido"), ("holdout.json", nv, "holdout"),
                            ("reserva2.json", nv, "reserva2"), ("reserva3.json", nv, "reserva3")):
        for c, vs in ler_corpus(arq).items():
            dest += [prep({"criador": c, "video": v["video"], "part": part, "texto": v["transcription"].strip()})
                     for v in vs if c in SETE and v["transcription"].strip()]
    n1 = [prep({"criador": c, "video": v["video"], "part": "novo", "texto": v["transcription"].strip()})
          for c, vs in ler_corpus("n1.json").items() for v in vs if v["transcription"].strip()]
    return vis, nv, n1


VIS, NV, N1 = _reais()
assert len(VIS) == 84 and len(NV) == 104 and len(N1) == 30


def _rot(arq_glob_cond, nomes):
    out = []
    for cond, rot in nomes:
        for a in range(1, 11):
            f = DADOS / f"rodada_final_roteiros_{cond}_a{a}_pt.json"
            if not f.exists():
                continue
            for r in json.loads(f.read_text(encoding="utf-8"))["roteiros"]:
                if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                    d = prep({"criador": r["criador"], "texto": r["roteiro"], "tema": r["tema_id"], "amostra": int(r["amostra"])})
                    d["cond"] = rot or r["arq"]
                    d["ficha"] = r.get("ficha") if isinstance(r.get("ficha"), str) else None
                    out.append(d)
    return out


def rodada():
    return _rot(None, [("padrao", None), ("generico", "genérico"), ("sem_lista", "A1 sem lista")])


def extras():
    return _rot(None, [("padrao_deepinfra", None), ("a3_sem_ficha", "A3-SF"), ("a3_transcricoes", "A3+T"), ("com_pesquisa", "A1+P")])


def tema_real():
    out = []
    for a in range(1, 6):
        for r in json.loads((DADOS / f"163_roteiros_a{a}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and (r.get("roteiro") or "").strip():
                d = prep({"criador": r["criador"], "texto": r["roteiro"], "tema": r["tema_id"], "amostra": int(r["amostra"])})
                d["cond"] = r["arq"]
                out.append(d)
    return out


def neutros():
    return [prep({"criador": None, "texto": r["roteiro"], "tema": r["tema_id"]})
            for r in json.loads((DADOS / "179_controle_neutro_pt.json").read_text(encoding="utf-8"))["roteiros"]
            if r.get("stage") == "done"]


def famD(docs, aj_=None, y_=None):
    aj_ = aj_ or aj
    y_ = y if y_ is None else y_
    out = {}
    for f in FAMS:
        t, z, ztr = aj_[f]
        out[f] = m93.distancias(REG[f], ztr, y_, z(np.vstack([t(d) for d in docs]))) / (escala[f] + 1e-12)
    return out


def soma(Dd, sem=None, so=None):
    fs = [f for f in FAMS if f != sem and (so is None or f in so)]
    return sum(Dd[f] for f in fs)


def atrib(tot):
    return [SETE[int(i)] for i in np.argmin(tot, axis=1)]


def loo_nv():
    """Distâncias dos 104 reservados deixando o próprio de fora do perfil (como no 166). Devolve {fam: (104,7)}."""
    out = {f: np.zeros((len(NV), 7)) for f in FAMS}
    FAM, _ = m93.familias(ex)
    for i, d in enumerate(NV):
        tr = NV[:i] + NV[i + 1:]
        aj_i, y_i = m93.ajustar(FAM, FAMS, tr)
        Dd = famD([d], aj_i, y_i)
        for f in FAMS:
            out[f][i] = Dd[f][0]
    return out


_FR = re.compile(r"(?<=[.!?…])\s+")
_MARCAS1 = set(ex.ORAIS_1)


def tracos(d):
    t = d["texto"]
    ws = d["ws"]
    n = max(len(ws), 1)
    fs = [f for f in _FR.split(t.strip()) if f.strip()]
    F = d["F"]
    fala = sum(v for k, v in F.items() if k.startswith("fala_"))
    return {
        "palavras": len(ws),
        "pal_por_frase": n / max(len(fs), 1),
        "frases_100": 100 * len(fs) / n,
        "virgulas_100": 100 * t.count(",") / n,
        "travessao_100": 100 * (t.count("—") + t.count("–")) / n,
        "interrog_100": 100 * t.count("?") / n,
        "exclam_100": 100 * t.count("!") / n,
        "marcas_fala_100": fala,
        "enderecamento": F["enderecamento"],
        "automencao": F["automencao"],
        "tam_palavra": float(np.mean([len(w) for w in ws])) if ws else 0.0,
        "negrito_titulo": float("**" in t or t.lstrip().startswith("#")),
    }


def pct(a, b):
    return round(100 * a / b, 1) if b else None


def salvar(nome, obj, log=None):
    (DADOS / f"{nome}_pt.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    if log is not None:
        (DADOS / f"{nome}_saida.txt").write_text("\n".join(log), encoding="utf-8")
