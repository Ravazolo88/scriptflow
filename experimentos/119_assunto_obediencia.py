"""119 (29/10): "o assunto engana" e "obedecer não é estilo", com dados. Sem API.

Duas dificuldades da avaliação micro (régua v2) foram levantadas na discussão de 28/10. Este script tenta provar ou
refutar cada uma com o que já está gerado, sem chamar modelo nenhum.

ASSUNTO: a régua acerta o criador porque reconhece o jeito de falar ou porque reconhece o assunto de que ele fala?
  (a) tema próprio × tema neutro. Mesmos 4 criadores (CienciaTodoDia, DrauzioVarella, ManualDoMundo, VoceSabia),
      mesma arquitetura: roteiros sobre o assunto de um vídeo do próprio criador (32 temas: base2, prompt v2, e
      grupo e2 do script 100, prompt p12) contra os 5 temas neutros (20 roteiros por condição). E, dentro de uma
      mesma condição (A1 nos 70 temas do piloto, grupos e1 do script 100), roteiros com tema do próprio criador ×
      tema de outro criador, e para onde vão os erros (dono do tema; acaso 1 em 6). Dois controles: o acaso
      ajustado pela atração (os erros não se espalham por igual entre os criadores; o dono do tema é sorteado de
      novo entre os roteiros do mesmo criador e grupo, 2000 vezes) e a diferença próprio − outro calculada dentro
      de cada criador (o tema próprio pode ter caído em criadores mais fáceis).
  (b) máscara. As palavras de assunto viram "xxx" (mesmo tamanho), no texto do vídeo real e no do roteiro, e a
      régua é refeita do zero (perfil, vocabulário e escala) com o texto mascarado:
        M1  palavras fora das 200 mais frequentes dos vídeos nunca vistos (o pedido literal)
        M2  M1 + os substantivos de assunto que estão dentro das 200 (água, luz, sol, corpo, saúde, vírus...)
        M3  tudo o que não é palavra funcional nem marca de fala vira "xxxx" (4 letras): some até o tamanho das
            palavras de conteúdo; sobra o esqueleto (função + marcas + pontuação)
      As palavras funcionais e as marcas de fala (listas fixas do extrator) nunca são mascaradas.
  (c) cada família sozinha (palavras, letras, ritmo, marcas de fala, selados) com e sem máscara; e, nos temas
      neutros (5 temas × 7 criadores, desenho cruzado completo), a parcela da variação de cada família que vem do
      tema e a que vem do criador. Também uma régua "só assunto" (palavras de conteúdo, fora das 200 e fora das
      listas fixas), que mostra quanto o assunto sozinho identifica o criador.
  (d) os temas neutros são neutros? Vocabulário típico de cada tema (palavras que aparecem em 40% ou mais dos
      roteiros daquele tema e em até 10% dos roteiros dos outros) contado no corpus de cada criador; e se os erros
      da régua num tema vão para o criador que mais usa o vocabulário daquele tema (com o mesmo acaso ajustado).
OBEDIÊNCIA: quando o roteiro cumpre uma instrução de forma, a régua sobe por estilo ou por obediência?
  (e) pares de condições, pareados por criador e tema: a1_base → a1_numeros (e a1_numeros → a1_numeros_r2 como
      medida da oscilação de uma amostra), a2_base → a2_numeros, base → ficha; e, como extras, as marcas de fala
      no pedido (P27) e os traços selados no pedido (P28). O que foi pedido (pergunta na 1ª frase, fórmula pronta,
      pedido no fim, tamanho, marcas, selados) e o que não foi (régua, nunca instruídos, juiz).
  (f) a régua sem marcas de fala, sem ritmo, sem os dois e sem nada que o pedido mexe (palavras sem marcas de
      fala + letras), nos vídeos reais e nos gerados; e quanto da margem de acerto vem de cada família (nos
      acertos, margem = distância ao 2º colocado − distância ao criador certo; parcela = soma das contribuições
      da família / soma das margens).

Vazamento: o perfil sai só dos vídeos nunca vistos (holdout + reserva2 + reserva3, 104). Vídeo nunca visto é medido
deixando ele mesmo de fora; roteiro de tema próprio é medido sem o vídeo que deu o tema. Os 84 vídeos que o gerador
leu são atribuídos contra o perfil dos nunca vistos (estão fora dele). A escala de cada família é a mediana da
distância dos 84 lidos ao próprio criador (como no 112), refeita para cada máscara.

Uso (venv de experimentos): python experimentos/119_assunto_obediencia.py
Saída: dados/119_assunto_obediencia_pt.json
"""
from __future__ import annotations

import collections
import importlib.util
import json
import pathlib
import re
import sys
import time

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
SAIDA = DADOS / "119_assunto_obediencia_pt.json"
B = 2000


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


m93 = _mod("m93", "93_regua_roteiro_revisao.py")
m92 = m93.m92
ex = _mod("ext", "extrator_deterministico.py")
m100 = _mod("m100", "100_prompt_genero.py")
SETE, IDX = m93.SETE, m93.IDX
QUATRO = ["CienciaTodoDia", "DrauzioVarella", "ManualDoMundo", "VoceSabia"]
TEMAS = {"ceu_azul": ["ceu e azul", "ceu azul"], "pipoca": ["pipoca"], "bussola": ["bussola"], "camelo": ["camelo"],
         "gato_ronrona": ["ronron"]}  # palavras-chave do 102 (TEMAS_TESTE)
RNG = np.random.default_rng(119)

# ------------------------------------------------------------------ listas de palavras
FALA = {ex.norm(w) for w in ex.ORAIS_1} | {ex.norm(w) for w in ("você", "vocês", "gente")}
FECHADA = set(ex.MFW) | set(ex.ORAIS_1) | {t for b in ex.ORAIS_2 for t in b.split()}
# substantivos de assunto que caem dentro das 200 mais frequentes dos 104 nunca vistos (lista conferida à mão
# sobre a saída do código; o resto das 200 é verbo, advérbio, quantificador ou palavra genérica)
ASSUNTO_TOP = set("""agua corpo luz ar sol terra energia calor planeta virus doenca doencas saude cerebro olho comida
mel esgoto saneamento fita foto biologia brasil estados unidos casa historia vida""".split())
XTOK = re.compile(r"^x+$")


def mascarar(texto, nivel, top200):
    if nivel == "M0":
        return texto
    if nivel == "M1":
        manter = FECHADA | top200
    elif nivel == "M2":
        manter = FECHADA | (top200 - ASSUNTO_TOP)
    else:
        manter = FECHADA

    def troca(m):
        w = m.group(0)
        n = ex.norm(w)
        if not n or n in manter:
            return w
        return "xxxx" if nivel == "M3" else "x" * len(w)
    return re.sub(r"\w+", troca, texto)


def prep(texto, criador=None, **kw):
    return {"criador": criador, "texto": texto, "F": ex.extrair(texto), "ws": ex.norm(texto).split(), **kw}


# ------------------------------------------------------------------ famílias (iguais às do 92/93, mas o
# vocabulário nunca escolhe o "xxx" da máscara; sem máscara dão o mesmo número, conferido na saída)

def fam_palavras(n, sem_fala=False):
    def ajustar(treino):
        cont = collections.Counter(w for d in treino for w in d["ws"] if not XTOK.match(w) and not (sem_fala and w in FALA))
        vocab = [w for w, _ in cont.most_common(n)]
        def tr(d):
            c = collections.Counter(d["ws"])
            return np.array([c[w] / max(len(d["ws"]), 1) for w in vocab], float)
        return tr
    return ajustar


def fam_letras(n_letras=3, k=100, n_seq=300):
    def ajustar(treino):
        freq = {w for w, _ in collections.Counter(w for d in treino for w in d["ws"] if not XTOK.match(w)).most_common(k)}
        dist = lambda ws: " ".join(w if w in freq else "*" * len(w) for w in ws)
        cont = collections.Counter()
        for d in treino:
            s = dist(d["ws"])
            cont.update(s[i:i + n_letras] for i in range(len(s) - n_letras + 1))
        vocab = [g for g, _ in cont.most_common(n_seq)]
        def tr(d):
            s = dist(d["ws"])
            c = collections.Counter(s[i:i + n_letras] for i in range(len(s) - n_letras + 1))
            t = max(sum(c.values()), 1)
            return np.array([c[g] / t for g in vocab], float)
        return tr
    return ajustar


def fam_assunto(n=300):
    """Só assunto: palavras de conteúdo (fora das listas fixas e fora das 200 mais frequentes do treino)."""
    def ajustar(treino):
        cont = collections.Counter(w for d in treino for w in d["ws"])
        top = {w for w, _ in cont.most_common(200)}
        vocab = [w for w, _ in collections.Counter(
            w for d in treino for w in d["ws"] if w not in FECHADA and w not in top and len(w) >= 4
            and not XTOK.match(w) and not w.isdigit()).most_common(n)]
        def tr(d):
            c = collections.Counter(d["ws"])
            return np.array([c[w] / max(len(d["ws"]), 1) for w in vocab], float)
        return tr
    return ajustar


SELADOS = ["ritmo_tam_palavra", "ritmo_densidade_virgula", "ritmo_pal_por_virgula", "ritmo_prop_conjuncao"]
FAM = {"palavras": fam_palavras(200), "palavras sem marcas de fala": fam_palavras(200, True), "letras": fam_letras(),
       "ritmo": m92.fam_extrator(ex, "ritmo"), "marcas de fala": m92.fam_extrator(ex, "marcas_fala"),
       "selados": lambda treino: (lambda d: np.array([d["F"][k] for k in SELADOS], float)),
       "só assunto": fam_assunto()}
MET = {"palavras": "euclidiana", "palavras sem marcas de fala": "euclidiana", "letras": "euclidiana",
       "ritmo": "euclidiana", "marcas de fala": "cosseno", "selados": "euclidiana", "só assunto": "cosseno"}
V2, NUNCA = "v2 completa", "nunca instruídos"
REGUAS = {
    V2: ["palavras", "letras", "ritmo", "marcas de fala"],
    NUNCA: ["selados", "letras"],
    "v2 sem marcas de fala": ["palavras", "letras", "ritmo"],
    "v2 sem ritmo": ["palavras", "letras", "marcas de fala"],
    "v2 sem marcas e sem ritmo": ["palavras", "letras"],
    "v2 sem nada que o pedido mexe": ["palavras sem marcas de fala", "letras"],
    **{f"só {f}": [f] for f in FAM},
}
REGUAS["só assunto"] = REGUAS.pop("só só assunto")
NOMES_FAM = list(FAM)


def ajustar(nomes, treino):
    aj = {}
    for f in nomes:
        t = FAM[f](treino)
        Xtr = np.vstack([t(d) for d in treino])
        z = m92.padronizar(Xtr)
        aj[f] = (t, z, z(Xtr))
    return aj, np.array([d["criador"] for d in treino])


def dist_familia(aj, ytr, f, docs):
    t, z, ztr = aj[f]
    return m92.distancias(MET[f], ztr, ytr, z(np.vstack([t(d) for d in docs])))


def atribuir(Df, esc, docs):
    """Df: {família: matriz docs×7}. Devolve {régua: lista de criadores apontados}."""
    out = {}
    for r, fs in REGUAS.items():
        tot = sum(Df[f] / (esc[f] + 1e-12) for f in fs)
        out[r] = [SETE[int(np.argmin(tot[i]))] for i in range(len(docs))]
    return out


def faixa(v):
    return m93.faixa(v, RNG)


def pareada(a, b):
    """Diferença média b − a (pareada) com faixa de 95% por reamostragem dos pares."""
    d = np.asarray(b, float) - np.asarray(a, float)
    if not len(d):
        return None
    med = d[RNG.integers(0, len(d), (B, len(d)))].mean(axis=1)
    return {"dif": round(float(d.mean()), 3), "faixa95": [round(float(np.percentile(med, 2.5)), 3),
                                                        round(float(np.percentile(med, 97.5)), 3)], "n": len(d)}


def pct(f):
    return "—" if not f else f"{f['pct']:5.1f}% [{f['faixa95'][0]:5.1f}, {f['faixa95'][1]:5.1f}] n={f['n']}"


# ------------------------------------------------------------------ dados
def reais():
    out = []
    for arq, part in (("transcriptions.json", "visto"), ("holdout.json", "nv"), ("reserva2.json", "nv"), ("reserva3.json", "nv")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            out += [{"criador": c, "video": v["video"], "part": part, "texto": v["transcription"].strip()}
                    for v in vs if c in SETE and v["transcription"].strip()]
    return out


def neutros(cond):
    rs = _ler(DADOS / f"temas_teste_roteiros_{cond}_pt.json", {"roteiros": []})["roteiros"]
    return [{"grupo": cond, "arq": r["arq"], "criador": r["criador"], "tema": r["tema_id"], "texto": r["roteiro"],
             "tema_dono": None, "tema_video": None, "par": (r["criador"], r["tema_id"])}
            for r in rs if r.get("stage") == "done" and (r.get("roteiro") or "").strip()]


def temas_proprios():
    out = []
    for r in _ler(DADOS / "base2_roteiros_deepseek_pt.json", {"roteiros": []})["roteiros"]:
        if r.get("stage") == "done" and r.get("condicao", "base2") == "base2" and (r.get("roteiro") or "").strip():
            out.append({"grupo": f"32 temas próprios {r['arquitetura']} (base2, prompt v2)", "arq": r["arquitetura"],
                        "criador": r["criador"], "texto": r["roteiro"], "tema": r["video"], "tema_dono": r["criador"],
                        "tema_video": r["video"]})
    for r in _ler(DADOS / "prompt_genero_roteiros_pt.json", {"roteiros": []})["roteiros"]:
        if r.get("stage") != "done" or not (r.get("roteiro") or "").strip():
            continue
        g = r["grupo"]
        if g.startswith("e2:p12_"):
            out.append({"grupo": f"32 temas próprios {r['arq']} (p12, {g.split(':')[-1]})", "arq": r["arq"],
                        "criador": r["criador"], "texto": r["roteiro"], "tema": r["video"], "tema_dono": r["criador"],
                        "tema_video": r["video"]})
        elif g.startswith("e1:"):
            tc, tv = r["tema_de"].split(":", 1)
            out.append({"grupo": f"piloto A1 {g}", "arq": "A1", "criador": r["criador"], "texto": r["roteiro"],
                        "tema": r["tema_de"], "tema_dono": tc, "tema_video": tv})
    return out


# ------------------------------------------------------------------ main
def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    R = reais()
    NV0 = [d for d in R if d["part"] == "nv"]
    top200 = {w for w, _ in collections.Counter(w for d in NV0 for w in ex.norm(d["texto"]).split()).most_common(200)}
    COND_NEUTRAS = ["a1_0", "a1_base", "a1_numeros", "a1_numeros_r2", "a2_base", "a2_numeros", "base", "ficha",
                    "a1_marcas2", "a2_marcas2", "ficha_marcas2", "a1_selados", "a2_selados", "ficha_selados"]
    GER = [g for c in COND_NEUTRAS for g in neutros(c)] + temas_proprios()
    print(f"{len(R)} vídeos reais ({len(NV0)} nunca vistos), {len(GER)} roteiros", flush=True)
    res = {"desenho": "ver docstring", "acaso_pct": round(100 / 7, 1), "mascaras": {}}
    MASC = ["M0", "M1", "M2", "M3"]
    itens = {}  # nível -> lista de dicts com atribuições

    for nivel in MASC:
        reais_m = [prep(mascarar(d["texto"], nivel, top200), d["criador"], video=d["video"], part=d["part"]) for d in R]
        NV = [d for d in reais_m if d["part"] == "nv"]
        VIS = [d for d in reais_m if d["part"] == "visto"]
        frac_mask = float(np.mean([sum(bool(XTOK.match(w)) for w in d["ws"]) / max(len(d["ws"]), 1) for d in reais_m]))
        AJ, Y = ajustar(NOMES_FAM, NV)
        esc = {}
        for f in NOMES_FAM:
            Dv = dist_familia(AJ, Y, f, VIS)
            esc[f] = float(np.median([Dv[i, IDX[d["criador"]]] for i, d in enumerate(VIS)]))
        # 84 lidos contra o perfil dos 104 nunca vistos
        pv = atribuir({f: dist_familia(AJ, Y, f, VIS) for f in NOMES_FAM}, esc, VIS)
        # 104 nunca vistos, deixando um de fora
        pn = {r: [] for r in REGUAS}
        for i, d in enumerate(NV):
            aj, y = ajustar(NOMES_FAM, [x for j, x in enumerate(NV) if j != i])
            p = atribuir({f: dist_familia(aj, y, f, [d]) for f in NOMES_FAM}, esc, [d])
            for r in REGUAS:
                pn[r].append(p[r][0])
        out = {"palavras_mascaradas_pct": round(100 * frac_mask, 1), "escala": esc,
               "vistos_84": {r: faixa([a == d["criador"] for a, d in zip(pv[r], VIS)]) for r in REGUAS},
               "nunca_vistos_104_deixando_um_de_fora": {r: faixa([a == d["criador"] for a, d in zip(pn[r], NV)]) for r in REGUAS}}
        # roteiros: perfil sem o vídeo do tema (tema próprio e piloto); tema neutro usa os 104
        lista = []
        cache = {None: (AJ, Y)}
        por_video = collections.defaultdict(list)
        for k, g in enumerate(GER):
            if nivel in ("M1", "M3") and g["grupo"].startswith("piloto"):
                continue  # piloto só sem máscara e com M2 (custo)
            por_video[g["tema_video"]].append(k)
        for tv, ks in por_video.items():
            if tv not in cache:
                cache[tv] = ajustar(NOMES_FAM, [d for d in NV if d["video"] != tv])
            aj, y = cache[tv]
            docs = [prep(mascarar(GER[k]["texto"], nivel, top200), GER[k]["criador"]) for k in ks]
            Df = {f: dist_familia(aj, y, f, docs) for f in NOMES_FAM}
            p = atribuir(Df, esc, docs)
            for j, k in enumerate(ks):
                it = {**{kk: GER[k][kk] for kk in ("grupo", "arq", "criador", "tema", "tema_dono")}, "par": GER[k].get("par"),
                      "pred": {r: p[r][j] for r in REGUAS}}
                if nivel == "M0":  # margem por família (para o item f)
                    it["Df"] = {f: (Df[f][j] / (esc[f] + 1e-12)).tolist() for f in NOMES_FAM}
                lista.append(it)
            if tv is not None and tv in cache and len(cache) > 40:
                cache.pop(tv)
        itens[nivel] = lista
        if nivel == "M0":
            res["_VIS_M0_Df"] = None
            vis_Df = {f: dist_familia(AJ, Y, f, VIS) / (esc[f] + 1e-12) for f in NOMES_FAM}
            AJ0, Y0, VIS0, NV0m = AJ, Y, VIS, NV
        grupos = collections.defaultdict(list)
        for it in lista:
            grupos[it["grupo"]].append(it)
        out["roteiros"] = {g: {r: faixa([it["pred"][r] == it["criador"] for it in L]) for r in REGUAS} for g, L in grupos.items()}
        res["mascaras"][nivel] = out
        print(f"\n== {nivel}: {round(100 * frac_mask, 1)}% das palavras dos reais mascaradas ({time.time() - t0:.0f}s)", flush=True)
        for r in (V2, NUNCA, "só palavras", "só letras", "só ritmo", "só marcas de fala", "só selados", "só assunto"):
            print(f"  {r:22s} 84 lidos {pct(out['vistos_84'][r])} | 104 nunca vistos {pct(out['nunca_vistos_104_deixando_um_de_fora'][r])}")
        for g in ("a1_0", "a1_base", "a2_numeros", "ficha"):
            if g in out["roteiros"]:
                print(f"  {g:22s} " + " | ".join(f"{r} {out['roteiros'][g][r]['pct']}" for r in (V2, NUNCA, "só assunto")))
    res.pop("_VIS_M0_Df", None)

    # ============================================================ (a) tema próprio × tema neutro
    A = {}
    M0 = itens["M0"]
    def acc(L, r=V2):
        return faixa([it["pred"][r] == it["criador"] for it in L])
    pares_a = [("A1", "32 temas próprios A1 (base2, prompt v2)", ["a1_base"]),
               ("A2", "32 temas próprios A2 (base2, prompt v2)", ["a2_base", "a2_numeros"]),
               ("A2", "32 temas próprios A2 (p12, r1)", ["a2_base"]), ("A2", "32 temas próprios A2 (p12, r2)", ["a2_base"]),
               ("A3", "32 temas próprios A3 (base2, prompt v2)", ["base", "ficha"]),
               ("A3", "32 temas próprios A3 (p12, r1)", ["base"]), ("A3", "32 temas próprios A3 (p12, r2)", ["base"])]
    for nivel in ("M0", "M2"):
        L = itens[nivel]
        bloco = {}
        for arq, gp, gns in pares_a:
            prop = [it for it in L if it["grupo"] == gp]
            linha = {"tema próprio": {r: acc(prop, r) for r in (V2, NUNCA, "só assunto", "só palavras", "só letras")}}
            for gn in gns:
                neu = [it for it in L if it["grupo"] == gn and it["criador"] in QUATRO]
                linha[f"neutro {gn} (4 criadores)"] = {r: acc(neu, r) for r in (V2, NUNCA, "só assunto", "só palavras", "só letras")}
            bloco[gp] = linha
        A[nivel] = bloco
    # dentro do piloto: tema do próprio criador × tema de outro, e erros que vão para o dono do tema
    pil = [it for it in M0 if it["grupo"].startswith("piloto")]
    temas_pil = sorted({it["tema"] for it in pil})

    def boot_tema(L, fn):
        por = collections.defaultdict(list)
        for it in L:
            por[it["tema"]].append(it)
        ks = list(por)
        v = fn(L)
        if v is None:
            return None
        meds = []
        for _ in range(1000):
            amostra = [x for k in RNG.choice(ks, len(ks)) for x in por[k]]
            mv = fn(amostra)
            if mv is not None:
                meds.append(mv)
        return {"pct": round(100 * v, 1), "faixa95": [round(100 * float(np.percentile(meds, 2.5)), 1),
                                                      round(100 * float(np.percentile(meds, 97.5)), 1)], "n": len(L)}
    A["piloto_70_temas"] = {"grupos": sorted({it["grupo"] for it in pil}), "n_temas": len(temas_pil)}
    for nivel in ("M0", "M2"):
        pl = [it for it in itens[nivel] if it["grupo"].startswith("piloto")]
        A["piloto_70_temas"][nivel] = {}
        for r in (V2, NUNCA, "só palavras", "só letras", "só ritmo", "só marcas de fala", "só assunto"):
            prop = [it for it in pl if it["tema_dono"] == it["criador"]]
            alh = [it for it in pl if it["tema_dono"] != it["criador"]]
            fa = lambda L: float(np.mean([it["pred"][r] == it["criador"] for it in L])) if L else None
            fd = lambda L: (float(np.mean([it["pred"][r] == it["tema_dono"] for it in L if it["pred"][r] != it["criador"]]))
                            if any(it["pred"][r] != it["criador"] for it in L) else None)
            A["piloto_70_temas"][nivel][r] = {"acerto_tema_proprio": boot_tema(prop, fa), "acerto_tema_de_outro": boot_tema(alh, fa),
                                              "erros_para_o_dono_do_tema": boot_tema(alh, fd)}
    # controles do piloto: (1) acaso ajustado pela atração (os erros não se espalham por igual: alguns criadores
    # recebem mais erros que outros). Sorteia de novo o dono do tema entre os roteiros do mesmo criador e grupo e
    # refaz a conta 2000 vezes. (2) próprio × de outro dentro de cada criador (o tema próprio pode cair em
    # criadores mais fáceis).
    def nulo_rotulo(L, r, rot, blocos, ok=lambda it, lab: True):
        erros = [i for i, it in enumerate(L) if it["pred"][r] != it["criador"]]
        obs = [L[i]["pred"][r] == rot[i] for i in erros if ok(L[i], rot[i])]
        por = collections.defaultdict(list)
        for i, it in enumerate(L):
            por[blocos(it)].append(i)
        sims = []
        for _ in range(2000):
            rp = list(rot)
            for ix in por.values():
                vals = [rot[i] for i in ix]
                RNG.shuffle(vals)
                for i, v in zip(ix, vals):
                    rp[i] = v
            v = [L[i]["pred"][r] == rp[i] for i in erros if ok(L[i], rp[i])]
            sims.append(float(np.mean(v)) if v else np.nan)
        sims = np.array(sims)
        o = float(np.mean(obs)) if obs else None
        return {"observado_pct": round(100 * o, 1) if o is not None else None, "n_erros": len(obs),
                "acaso_ajustado_pct": round(100 * float(np.nanmean(sims)), 1),
                "faixa_acaso_95": [round(100 * float(np.nanpercentile(sims, 2.5)), 1), round(100 * float(np.nanpercentile(sims, 97.5)), 1)],
                "fracao_sorteios_maior_ou_igual": round(float(np.nanmean(sims >= o - 1e-12)), 4) if o is not None else None}
    A["piloto_controles"] = {}
    for nivel in ("M0", "M2"):
        alh = [it for it in itens[nivel] if it["grupo"].startswith("piloto") and it["tema_dono"] != it["criador"]]
        pl = [it for it in itens[nivel] if it["grupo"].startswith("piloto")]
        A["piloto_controles"][nivel] = {}
        for r in (V2, NUNCA, "só palavras", "só letras", "só ritmo", "só marcas de fala", "só assunto"):
            nul = nulo_rotulo(alh, r, [it["tema_dono"] for it in alh], lambda it: (it["grupo"], it["criador"]))
            difs, pesos = [], []
            for c in SETE:
                p_ = [it["pred"][r] == c for it in pl if it["criador"] == c and it["tema_dono"] == c]
                o_ = [it["pred"][r] == c for it in pl if it["criador"] == c and it["tema_dono"] != c]
                if p_ and o_:
                    difs.append(np.mean(p_) - np.mean(o_))
                    pesos.append(len(p_))
            A["piloto_controles"][nivel][r] = {"erros_para_o_dono_com_acaso_ajustado": nul,
                                               "proprio_menos_outro_dentro_do_criador_pp": round(100 * float(np.average(difs, weights=pesos)), 1),
                                               "criadores_com_tema_proprio": len(difs)}
    A["piloto_controles"]["temas_proprios_por_criador"] = dict(collections.Counter(
        it["criador"] for it in M0 if it["grupo"] == "piloto A1 e1:base:r2" and it["tema_dono"] == it["criador"]))
    res["a_tema_proprio_x_neutro"] = A
    print("\n== (a) tema próprio × neutro (régua v2 | nunca instruídos | só assunto)")
    for nivel in ("M0", "M2"):
        for gp, linha in A[nivel].items():
            for k, v in linha.items():
                print(f"  {nivel} {gp[:42]:42s} {k[:28]:28s} " + " | ".join(pct(v[r]) for r in (V2, NUNCA, "só assunto")))
    for nivel in ("M0", "M2"):
        for r, v in A["piloto_70_temas"][nivel].items():
            print(f"  piloto {nivel} {r:20s} próprio {pct(v['acerto_tema_proprio'])} | de outro {pct(v['acerto_tema_de_outro'])} "
                  f"| erros→dono {pct(v['erros_para_o_dono_do_tema'])} (acaso 16,7%)")

    # ============================================================ (b) e (c) máscara por régua e família
    tab = {}
    for nivel in MASC:
        o = res["mascaras"][nivel]
        tab[nivel] = {r: {"84 lidos": o["vistos_84"][r]["pct"], "104 nunca vistos": o["nunca_vistos_104_deixando_um_de_fora"][r]["pct"],
                          **{g: o["roteiros"][g][r]["pct"] for g in ("a1_0", "a1_base", "a2_numeros", "ficha",
                                                                    "32 temas próprios A1 (base2, prompt v2)",
                                                                    "32 temas próprios A2 (p12, r1)", "32 temas próprios A3 (p12, r1)")
                             if g in o["roteiros"]}} for r in REGUAS}
    res["b_c_tabela_mascaras"] = tab
    print("\n== (b)(c) acerto % por máscara (84 lidos | 104 nunca vistos | a1_base | a2_numeros | ficha | genérico a1_0)")
    for r in REGUAS:
        print(f"  {r:32s} " + " || ".join(f"{n}: {tab[n][r]['84 lidos']:5.1f} {tab[n][r]['104 nunca vistos']:5.1f} "
                                          f"{tab[n][r].get('a1_base', 0):5.1f} {tab[n][r].get('a2_numeros', 0):5.1f} "
                                          f"{tab[n][r].get('ficha', 0):5.1f} {tab[n][r].get('a1_0', 0):5.1f}" for n in MASC))

    # (c) parcela da variação por tema e por criador, nos temas neutros (5 × 7, cruzado)
    C = {}
    for cond in ("a1_0", "a1_base", "a2_numeros", "ficha"):
        docs = [prep(g["texto"], g["criador"], tema=g["tema"]) for g in GER if g["grupo"] == cond]
        C[cond] = {}
        for f in ("palavras", "letras", "ritmo", "marcas de fala", "selados", "só assunto"):
            t, z, _ = AJ0[f]
            X = z(np.vstack([t(d) for d in docs]))
            mu = X.mean(axis=0)
            sst = float(((X - mu) ** 2).sum())
            cri = np.array([d["criador"] for d in docs])
            tem = np.array([d["tema"] for d in docs])
            ssc = sum(float((cri == c).sum()) * float(((X[cri == c].mean(axis=0) - mu) ** 2).sum()) for c in set(cri))
            sst_ = sum(float((tem == k).sum()) * float(((X[tem == k].mean(axis=0) - mu) ** 2).sum()) for k in set(tem))
            C[cond][f] = {"parcela_criador_pct": round(100 * ssc / sst, 1), "parcela_tema_pct": round(100 * sst_ / sst, 1),
                          "resto_pct": round(100 * (1 - (ssc + sst_) / sst), 1)}
    # referência do acaso: com criadores e temas sorteados (rótulos embaralhados), quanto daria cada parcela
    acaso = {}
    docs = [prep(g["texto"], g["criador"], tema=g["tema"]) for g in GER if g["grupo"] == "a1_base"]
    for f in ("palavras", "letras", "ritmo", "marcas de fala", "selados", "só assunto"):
        t, z, _ = AJ0[f]
        X = z(np.vstack([t(d) for d in docs]))
        mu = X.mean(axis=0)
        sst = float(((X - mu) ** 2).sum())
        vc, vt = [], []
        for _ in range(200):
            perm = RNG.permutation(len(docs))
            cri = np.array([docs[i]["criador"] for i in perm])
            tem = np.array([docs[i]["tema"] for i in RNG.permutation(len(docs))])
            vc.append(sum(float((cri == c).sum()) * float(((X[cri == c].mean(axis=0) - mu) ** 2).sum()) for c in set(cri)) / sst)
            vt.append(sum(float((tem == k).sum()) * float(((X[tem == k].mean(axis=0) - mu) ** 2).sum()) for k in set(tem)) / sst)
        acaso[f] = {"criador_pct": round(100 * float(np.mean(vc)), 1), "tema_pct": round(100 * float(np.mean(vt)), 1)}
    res["c_parcela_tema_criador"] = {"condicoes": C, "acaso_rotulos_embaralhados_a1_base": acaso}
    print("\n== (c) parcela da variação nos temas neutros (criador / tema / resto), acaso entre parênteses")
    for cond, v in C.items():
        print(f"  {cond:12s} " + " | ".join(f"{f}: {x['parcela_criador_pct']}/{x['parcela_tema_pct']}/{x['resto_pct']}" for f, x in v.items()))
    print("  acaso (a1_base, rótulos embaralhados): " + " | ".join(f"{f}: {x['criador_pct']}/{x['tema_pct']}" for f, x in acaso.items()))

    # ============================================================ (d) temas neutros são neutros?
    D = {}
    principais = [g for g in GER if g["grupo"] in ("a1_0", "a1_base", "a2_numeros", "ficha")]
    sets = collections.defaultdict(list)
    for g in principais:
        sets[g["tema"]].append(set(ex.norm(g["texto"]).split()))
    vocab_tema = {}
    for t, ss in sets.items():
        cand = collections.Counter(w for s in ss for w in s if w not in FECHADA and len(w) >= 4)
        out_t = []
        for w, n in cand.items():
            df_t = n / len(ss)
            df_o = max(sum(w in s for s in sets[o]) / len(sets[o]) for o in sets if o != t)
            if df_t >= 0.4 and df_o <= 0.1:
                out_t.append((round(df_t, 2), w))
        vocab_tema[t] = [w for _, w in sorted(out_t, reverse=True)[:20]]
    por_criador = {}
    for c in SETE:
        for part in ("visto", "nv"):
            ds = [d for d in R if d["criador"] == c and d["part"] == part]
            ws = [ex.norm(d["texto"]).split() for d in ds]
            n = sum(len(w) for w in ws)
            for t, V in vocab_tema.items():
                Vs = set(V)
                occ = sum(sum(w in Vs for w in x) for x in ws)
                vids = sum(any(w in Vs for w in x) for x in ws)
                kw = sum(any(k in " ".join(x) for k in TEMAS[t]) for x in ws)
                por_criador.setdefault(t, {}).setdefault(c, {})[part] = {
                    "por_mil_palavras": round(1000 * occ / max(n, 1), 2), "videos_com_alguma": vids, "videos": len(ds),
                    "videos_com_palavra_chave_do_tema": kw}
    afim = {t: max(SETE, key=lambda c: v[c]["nv"]["por_mil_palavras"]) for t, v in por_criador.items()}
    # erros nos temas neutros (3 arquiteturas): vão para o criador mais afim ao vocabulário do tema?
    err = {}
    for r in (V2, NUNCA, "só palavras", "só assunto"):
        L = [it for it in M0 if it["grupo"] in ("a1_base", "a2_numeros", "ficha") and it["pred"][r] != it["criador"]]
        Lx = [it for it in L if afim[it["tema"]] != it["criador"]]
        err[r] = {"erros": len(L), "erros_para_o_afim": faixa([it["pred"][r] == afim[it["tema"]] for it in Lx]),
                  "acaso_pct": round(100 / 6, 1)}
        L3 = [it for it in M0 if it["grupo"] in ("a1_base", "a2_numeros", "ficha")]
        err[r]["com_acaso_ajustado"] = nulo_rotulo(L3, r, [afim[it["tema"]] for it in L3], lambda it: (it["grupo"], it["criador"]),
                                                   ok=lambda it, lab: lab != it["criador"])
    # acerto da régua v2 por tema, e o criador afim no tema afim × nos outros temas (3 arquiteturas)
    L3 = [it for it in M0 if it["grupo"] in ("a1_base", "a2_numeros", "ficha")]
    por_tema = {t: faixa([it["pred"][V2] == it["criador"] for it in L3 if it["tema"] == t]) for t in sets}
    afim_no_tema = {t: {"no_tema_afim": faixa([it["pred"][V2] == c for it in L3 if it["criador"] == c and it["tema"] == t]),
                        "nos_outros_temas": faixa([it["pred"][V2] == c for it in L3 if it["criador"] == c and it["tema"] != t]),
                        "criador": c} for t, c in afim.items()}
    # palavras de assunto que estão dentro das 200 (contam na família "palavras"): quanto aparecem por tema
    dentro = {}
    for t in sets:
        L = [g for g in principais if g["tema"] == t]
        tot = [ex.norm(g["texto"]).split() for g in L]
        cont = collections.Counter(w for ws in tot for w in ws if w in ASSUNTO_TOP)
        dentro[t] = {"por_mil_palavras": round(1000 * sum(cont.values()) / sum(len(w) for w in tot), 1),
                     "mais_usadas": dict(cont.most_common(6))}
    ws_reais = [ex.norm(d["texto"]).split() for d in R]
    dentro["vídeos reais (188)"] = {"por_mil_palavras": round(1000 * sum(sum(w in ASSUNTO_TOP for w in x) for x in ws_reais)
                                                         / sum(len(x) for x in ws_reais), 1)}
    # só assunto nos temas neutros: para onde aponta, por tema
    para = {t: dict(collections.Counter(it["pred"]["só assunto"] for it in M0
                                        if it["grupo"] in ("a1_base", "a2_numeros", "ficha") and it["tema"] == t)) for t in sets}
    D = {"vocabulario_do_tema": vocab_tema, "uso_no_corpus_por_criador": por_criador, "criador_mais_afim_por_tema": afim,
         "erros_vao_para_o_afim": err, "palavras_de_assunto_dentro_das_200": dentro, "so_assunto_aponta_para": para,
         "acerto_v2_por_tema": por_tema, "criador_afim_no_tema_afim": afim_no_tema}
    res["d_temas_neutros"] = D
    print("\n== (d) temas neutros")
    for t, V in vocab_tema.items():
        print(f"  {t:12s} vocabulário: {', '.join(V[:12])}")
        print("     por mil palavras nos nunca vistos: " + ", ".join(f"{c[:8]} {por_criador[t][c]['nv']['por_mil_palavras']}" for c in SETE)
              + f" | palavra-chave em vídeos: {sum(por_criador[t][c][p]['videos_com_palavra_chave_do_tema'] for c in SETE for p in ('visto', 'nv'))}")
        print(f"     só assunto aponta: {para[t]}  | palavras de assunto das 200: {dentro[t]}")
    print(f"  reais: {dentro['vídeos reais (188)']}")
    for r, v in err.items():
        a_ = v["com_acaso_ajustado"]
        print(f"  erros→criador mais afim ao tema ({r}): {pct(v['erros_para_o_afim'])} de {v['erros']} erros (acaso 16,7%; "
              f"ajustado {a_['acaso_ajustado_pct']} {a_['faixa_acaso_95']}, sorteios ≥ observado {a_['fracao_sorteios_maior_ou_igual']})")
    for t in sets:
        print(f"  {t:12s} v2 {pct(por_tema[t])} | afim {afim_no_tema[t]['criador']}: no tema {pct(afim_no_tema[t]['no_tema_afim'])}"
              f" × outros {pct(afim_no_tema[t]['nos_outros_temas'])}")
    for nivel in ("M0", "M2"):
        for r, v in A["piloto_controles"][nivel].items():
            n_ = v["erros_para_o_dono_com_acaso_ajustado"]
            print(f"  piloto {nivel} {r:20s} erros→dono {n_['observado_pct']} (acaso ajustado {n_['acaso_ajustado_pct']} {n_['faixa_acaso_95']}, "
                  f"sorteios ≥ {n_['fracao_sorteios_maior_ou_igual']}) | próprio − outro dentro do criador {v['proprio_menos_outro_dentro_do_criador_pp']} pp")
    print(f"  temas próprios por criador no piloto (por grupo): {A['piloto_controles']['temas_proprios_por_criador']}")

    # ============================================================ (e) obediência
    reais_F = collections.defaultdict(list)
    for d in R:
        reais_F[d["criador"]].append(d)
    tam_real = {c: float(np.median([len(ex.norm(d["texto"]).split()) for d in reais_F[c]])) for c in SETE}
    forma_real = {c: {k: float(np.mean([m100._forma(d["texto"])[k] for d in reais_F[c]])) for k in ("pergunta1", "molde", "cta")} for c in SETE}
    fala_tot = lambda F: sum(v for k, v in F.items() if k.startswith("fala_"))
    fala_real = {c: float(np.mean([fala_tot(ex.extrair(d["texto"])) for d in reais_F[c] if d["part"] == "nv"])) for c in SETE}
    selF = np.array([[ex.extrair(d["texto"])[k] for k in SELADOS] for d in NV0])
    sel_sd = selF.std(axis=0)
    sel_real = {c: selF[[i for i, d in enumerate(NV0) if d["criador"] == c]].mean(axis=0) for c in SETE}

    def medidas(cond):
        juiz = _ler(DADOS / f"temas_teste_juiz_{cond}_pt.json", {})
        out = {}
        for it in M0:
            if it["grupo"] != cond:
                continue
            g = next(x for x in GER if x["grupo"] == cond and x["par"] == it["par"])
            fo = m100._forma(g["texto"])
            F = ex.extrair(g["texto"])
            c = it["criador"]
            j = juiz.get(f"{g['arq']}|{c}|{g['tema']}")
            sel = np.array([F[k] for k in SELADOS])
            out[it["par"]] = {
                "pergunta1": fo["pergunta1"], "molde": fo["molde"], "cta": fo["cta"],
                "palavras": fo["pal"], "dist_tamanho": abs(float(np.log(fo["pal"] / tam_real[c]))),
                "desvio_marcas_fala": abs(fala_tot(F) - fala_real[c]),
                "desvio_selados_dp": float(np.mean(np.abs((sel - sel_real[c]) / sel_sd))),
                "régua v2": float(it["pred"][V2] == c), "nunca instruídos": float(it["pred"][NUNCA] == c),
                "v2 sem nada que o pedido mexe": float(it["pred"]["v2 sem nada que o pedido mexe"] == c),
                "só letras": float(it["pred"]["só letras"] == c),
                "juiz": float(j["nota_geral"]) if j and j.get("nota_geral") is not None else None}
        return out

    def gap_criador(M, k):
        """Média, entre os 7 criadores, de |taxa do gerado − taxa real| (pontos percentuais)."""
        v = []
        for c in SETE:
            xs = [m[k] for p, m in M.items() if p[0] == c]
            if xs:
                v.append(abs(np.mean(xs) - forma_real[c][k]))
        return round(100 * float(np.mean(v)), 1)
    PARES_E = [("a1_base", "a1_numeros", "A1: números de abertura e fechamento no pedido (P25)"),
               ("a1_numeros", "a1_numeros_r2", "A1: mesma condição, 2ª amostra (oscilação)"),
               ("a2_base", "a2_numeros", "A2: números de abertura e fechamento no pedido (P25)"),
               ("base", "ficha", "A3: números na ficha (P11)"),
               ("a1_base", "a1_marcas2", "A1: taxa das marcas de fala no pedido (P27)"),
               ("a2_numeros", "a2_marcas2", "A2: taxa das marcas de fala no pedido (P27)"),
               ("ficha", "ficha_marcas2", "A3: taxa das marcas de fala no pedido (P27)"),
               ("a1_base", "a1_selados", "A1: traços selados no pedido (P28)"),
               ("a2_numeros", "a2_selados", "A2: traços selados no pedido (P28)"),
               ("ficha", "ficha_selados", "A3: traços selados no pedido (P28)")]
    MED = ["pergunta1", "molde", "cta", "dist_tamanho", "desvio_marcas_fala", "desvio_selados_dp", "régua v2",
           "nunca instruídos", "v2 sem nada que o pedido mexe", "só letras", "juiz"]
    E = {}
    print("\n== (e) obediência: diferença pareada (depois − antes) [faixa 95%]")
    for a, b, rot in PARES_E:
        Ma, Mb = medidas(a), medidas(b)
        comuns = sorted(set(Ma) & set(Mb))
        linha = {"n_pares": len(comuns)}
        for k in MED:
            ks = [p for p in comuns if Ma[p][k] is not None and Mb[p][k] is not None]
            linha[k] = {"antes": round(float(np.mean([Ma[p][k] for p in ks])), 3) if ks else None,
                        "depois": round(float(np.mean([Mb[p][k] for p in ks])), 3) if ks else None,
                        "dif": pareada([Ma[p][k] for p in ks], [Mb[p][k] for p in ks])}
        for k in ("pergunta1", "molde", "cta"):
            linha[f"distancia_ao_real_{k}_pp"] = {"antes": gap_criador({p: Ma[p] for p in comuns}, k),
                                                 "depois": gap_criador({p: Mb[p] for p in comuns}, k)}
        E[rot] = {"antes": a, "depois": b, **linha}
        print(f"  {rot} ({a} → {b}, {len(comuns)} pares)")
        for k in MED:
            v = linha[k]
            if v["dif"]:
                print(f"     {k:30s} {v['antes']:.3f} → {v['depois']:.3f}  dif {v['dif']['dif']:+.3f} [{v['dif']['faixa95'][0]:+.3f}, {v['dif']['faixa95'][1]:+.3f}]")
        print("     distância ao real por criador (pp): " + ", ".join(f"{k} {linha[f'distancia_ao_real_{k}_pp']['antes']}→{linha[f'distancia_ao_real_{k}_pp']['depois']}"
                                                            for k in ("pergunta1", "molde", "cta")))
    res["e_obediencia"] = {"forma_real_media_7": {k: round(float(np.mean([forma_real[c][k] for c in SETE])), 3) for k in ("pergunta1", "molde", "cta")},
                           "pares": E}

    # ============================================================ (f) quanto da régua vem do que o pedido mexe
    F_ = {}
    for nome, docs_its in [("84 lidos (vídeo real)", None)] + [(g, g) for g in ("a1_0", "a1_base", "a2_numeros", "ficha",
                                                                               "32 temas próprios A3 (p12, r1)")]:
        if docs_its is None:
            Dm = vis_Df
            cri = [d["criador"] for d in VIS0]
            n = len(VIS0)
            mats = {f: Dm[f] for f in NOMES_FAM}
        else:
            L = [it for it in M0 if it["grupo"] == docs_its]
            cri = [it["criador"] for it in L]
            n = len(L)
            mats = {f: np.array([it["Df"][f] for it in L]) for f in NOMES_FAM}
        tot = sum(mats[f] for f in REGUAS[V2])
        partes = collections.defaultdict(list)
        for i in range(n):
            ic = IDX[cri[i]]
            outros = [j for j in range(7) if j != ic]
            rival = outros[int(np.argmin(tot[i, outros]))]
            if tot[i, ic] < tot[i, rival]:  # acerto: margem = rival − próprio, repartida pelas famílias
                marg = tot[i, rival] - tot[i, ic]
                for f in REGUAS[V2]:
                    partes[f].append((mats[f][i, rival] - mats[f][i, ic]) / marg)
        F_[nome] = {"n": n, "acertos_v2": len(partes[REGUAS[V2][0]])}
        # versão estável: soma das contribuições de cada família / soma das margens (razão das somas)
        contrib = collections.defaultdict(float)
        soma_m = 0.0
        for i in range(n):
            ic = IDX[cri[i]]
            outros = [j for j in range(7) if j != ic]
            rival = outros[int(np.argmin(tot[i, outros]))]
            if tot[i, ic] < tot[i, rival]:
                soma_m += tot[i, rival] - tot[i, ic]
                for f in REGUAS[V2]:
                    contrib[f] += mats[f][i, rival] - mats[f][i, ic]
        F_[nome]["parcela_da_margem_pct"] = {f: round(100 * contrib[f] / soma_m, 1) for f in REGUAS[V2]} if soma_m else {}
    res["f_regua_sem_familias"] = {"acerto_por_regua_M0": {r: tab["M0"][r] for r in (V2, "v2 sem marcas de fala", "v2 sem ritmo",
                                                                                  "v2 sem marcas e sem ritmo",
                                                                                  "v2 sem nada que o pedido mexe", NUNCA)},
                                   "parcela_da_margem_nos_acertos": F_}
    print("\n== (f) parcela da margem de acerto da régua v2 por família (média nos acertos)")
    for nome, v in F_.items():
        print(f"  {nome:34s} acertos {v['acertos_v2']}/{v['n']}: " + ", ".join(f"{f} {x}%" for f, x in v["parcela_da_margem_pct"].items()))

    # sem o campo pesado
    for nivel in itens:
        for it in itens[nivel]:
            it.pop("Df", None)
    res["roteiros_atribuidos_M0"] = [{k: it[k] for k in ("grupo", "criador", "tema")} | {"v2": it["pred"][V2], "nunca": it["pred"][NUNCA],
                                                                                         "assunto": it["pred"]["só assunto"]} for it in itens["M0"]]
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=lambda o: list(o) if isinstance(o, tuple) else str(o)),
                     encoding="utf-8")
    print(f"\ngravado em dados/{SAIDA.name} ({time.time() - t0:.0f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
