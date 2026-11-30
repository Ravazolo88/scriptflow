"""12/11 (reunião de 11/11, ponto 1, item 1 da revisão interna): auditoria da referência de vídeo real, versão 2.
Sem API. Substitui o argumento principal do 135 (reserva 3 com 83,3%) por testes que não dependem da dificuldade de
um lote, e completa a linha do tempo das decisões sobre a régua.

Nomes fixos dos três conjuntos (os mesmos da monografia):
  exemplos (os "lidos")   84 vídeos, 12 por criador (corpus/pt/transcriptions.json). O gerador lê; a régua usa só
                          como referência de vídeo real e para a escala.
  referência              104 vídeos (holdout 21 + reserva 2 35 + reserva 3 48; 15 por criador, 14 no Manual do
                          Mundo). O gerador nunca lê; a régua monta o perfil com eles; o juiz recebe os 12 primeiros.
  avaliados               2.100 roteiros da rodada final (134_itens_rodada_final_pt.json; 2.099 com régua).

Testes (a régua é a v2 do 93, reimplementada no 119 com o mesmo resultado; ver "conferencia_119_93"):
  (a) rótulos embaralhados. Os criadores da referência são embaralhados (mesma quantidade por criador) e o
      procedimento inteiro é refeito: perfil, escala e atribuição. Nos exemplos o acerto é contra o criador
      verdadeiro; na referência (deixa-um-de-fora) é contra o rótulo embaralhado. O vocabulário, as máscaras e a
      padronização não dependem do rótulo, só de quais vídeos estão no perfil; por isso são calculados uma vez por
      vídeo deixado de fora e reaproveitados em cada embaralhamento (conferido: com os rótulos verdadeiros, o
      atalho dá exatamente o número oficial).
  (b) divisões limpas, sem deixa-um-de-fora. Divisão 1: perfil em holdout + reserva 2 (56), teste na reserva 3 (48)
      e nos exemplos (84). Divisão 2 (o inverso): perfil na reserva 3 (48), teste em holdout + reserva 2 (56) e nos
      exemplos (84). Escala calculada só dentro do perfil (deixa-um-de-fora nele), para que nenhum vídeo de teste
      entre em nada. As 15 combinações de famílias em cada divisão e a posição da v2. Variante: escala nos exemplos
      (como na régua oficial), só quando o teste não são os exemplos.
  (c) referência de vídeo real com os exemplos cortados em 150, 200 e 250 palavras (início do vídeo e janela
      sorteada, 20 sorteios), perfil e escala oficiais; variante com a escala refeita no texto cortado. Também por
      criador.
  (d) a pista do Drauzio: por criador, tamanho, duração, palavras por minuto, data aproximada do arquivo de áudio
      (campo de criação do contêiner m4a, lido do cabeçalho mvhd; conferido contra a data de publicação onde ela
      existe), posição na listagem do canal guardada em 05/10 (0 = mais recente), troca de 05/10, títulos e começo
      do texto dos 12 exemplos e dos 15 de referência do Drauzio, acerto de cada família sozinha.
  (e) tabela por criador: referência de vídeo real (exemplos), referência (deixa-um-de-fora) e as cinco condições da
      rodada final, com o número de criadores em que cada condição passa da referência de vídeo real.
  (f) linha do tempo: git log, data do arquivo e se o arquivo mudou desde o último commit, para os scripts que
      definem ou conferiram a régua.

Faixas de 95% por reamostragem dos vídeos (5.000 reamostras, semente 20261112); nas diferenças, reamostragem pareada.
Uso (WSL): COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/141_auditoria_teto_v2.py
Saída: dados/141_auditoria_teto_v2_pt.json"""
import ast, collections, datetime, hashlib, importlib.util, itertools, json, os, pathlib, re, struct, subprocess, sys, time
import numpy as np

T0 = time.time()
EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
sys.path.insert(0, str(RAIZ)); sys.argv = [sys.argv[0]]
sp = importlib.util.spec_from_file_location("m119", EXP / "119_assunto_obediencia.py")
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
FAMS = list(m.REGUAS[m.V2])
SETE, IDX = m.SETE, m.IDX
dist = m.m92.distancias
CORP = RAIZ / "corpus" / "pt"; DD = EXP / "dados"
SAIDA = DD / "141_auditoria_teto_v2_pt.json"
B = 5000
N_PERM = 1000
rng = np.random.default_rng(20261112)

origem = {}
for arq in ("holdout", "reserva2", "reserva3"):
    for c, vs in json.loads((CORP / f"{arq}.json").read_text(encoding="utf-8")).items():
        for v in vs:
            origem[(c, v["video"])] = arq
R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
NV = [d for d in R if d["part"] == "nv"]; EXE = [d for d in R if d["part"] == "visto"]
for d in NV:
    d["origem"] = origem.get((d["criador"], d["video"]), "?")
R3 = [d for d in NV if d["origem"] == "reserva3"]; HR2 = [d for d in NV if d["origem"] != "reserva3"]
print(f"exemplos {len(EXE)}, referência {len(NV)} (holdout+reserva2 {len(HR2)}, reserva3 {len(R3)})", flush=True)


def faixa(a):
    a = np.asarray(a, float)
    bs = a[rng.integers(0, len(a), (B, len(a)))].mean(1)
    return {"pct": round(100 * a.mean(), 1), "faixa95": [round(100 * float(np.percentile(bs, 2.5)), 1),
                                                       round(100 * float(np.percentile(bs, 97.5)), 1)], "n": len(a)}


def pareada(a, b):
    """b − a em pontos, pareada por vídeo."""
    d = np.asarray(b, float) - np.asarray(a, float)
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return {"pontos": round(100 * d.mean(), 1), "faixa95": [round(100 * float(np.percentile(bs, 2.5)), 1),
                                                           round(100 * float(np.percentile(bs, 97.5)), 1)]}


def dists(perfil, teste, fams=FAMS):
    aj, y = m.ajustar(fams, perfil)
    return {f: m.dist_familia(aj, y, f, teste) for f in fams}


def loo(base, fams=FAMS):
    D = {f: np.zeros((len(base), 7)) for f in fams}
    for i, d in enumerate(base):
        aj, y = m.ajustar(fams, [x for j, x in enumerate(base) if j != i])
        for f in fams:
            D[f][i] = m.dist_familia(aj, y, f, [d])[0]
    return D


def escala(D, rotulos):
    return {f: float(np.median([D[f][i, IDX[c]] for i, c in enumerate(rotulos)])) for f in D}


def ac(D, esc, rotulos, fams=FAMS):
    tot = sum(D[f] / (esc[f] + 1e-12) for f in fams)
    return np.array([SETE[int(i)] == c for i, c in zip(tot.argmin(1), rotulos)], float)


def crit(docs):
    return [d["criador"] for d in docs]


COMBOS = [fs for k in range(1, 5) for fs in itertools.combinations(FAMS, k)]
out = {"conjuntos": {"exemplos (lidos)": len(EXE), "referência": len(NV), "referência: holdout + reserva 2": len(HR2),
                     "referência: reserva 3": len(R3)}, "acaso_pct": round(100 / 7, 1)}

# ------------------------------------------------------------------ oficial (para conferir)
AJ, Y = m.ajustar(FAMS, NV)
DV = {f: m.dist_familia(AJ, Y, f, EXE) for f in FAMS}
ESC = escala(DV, crit(EXE))
acE = ac(DV, ESC, crit(EXE))
DN = loo(NV)
acN = ac(DN, ESC, crit(NV))
out["oficial"] = {"referencia_de_video_real_exemplos": faixa(acE), "referencia_deixa_um_de_fora": faixa(acN),
                  "escala": {f: round(v, 4) for f, v in ESC.items()}}
print("oficial", out["oficial"], f"{time.time() - T0:.0f}s", flush=True)

# conferência 119 × 93 (a régua da rodada final usa o 93): mesmo acerto nos exemplos?
try:
    m93 = m.m93
    FAM93, REG93 = m93.familias(m.ex)
    r93 = REG93["v2 completa (palavras + letras + ritmo + marcas de fala)"]
    aj93, y93 = m93.ajustar(FAM93, list(r93), NV)
    esc93 = {}
    for f, mm in r93.items():
        t, z, ztr = aj93[f]
        Dx = m93.distancias(mm, ztr, y93, z(np.vstack([t(d) for d in EXE])))
        esc93[f] = float(np.median([Dx[i, IDX[d["criador"]]] for i, d in enumerate(EXE)]))
    MR = m93.dist_regua(aj93, y93, r93, esc93, EXE)
    a93 = np.array([SETE[int(i)] == d["criador"] for i, d in zip(MR.argmin(1), EXE)], float)
    out["conferencia_119_93"] = {"acerto_93_exemplos": faixa(a93)["pct"], "acerto_119_exemplos": faixa(acE)["pct"],
                                 "atribuicoes_iguais": int((MR.argmin(1) == sum(DV[f] / ESC[f] for f in FAMS).argmin(1)).sum())}
except Exception as e:  # noqa: BLE001
    out["conferencia_119_93"] = {"erro": repr(e)}
print("conferência 119×93", out["conferencia_119_93"], flush=True)

# ------------------------------------------------------------------ (a) rótulos embaralhados
# atalho: transformação e padronização de cada perfil-sem-um, calculadas uma vez (não dependem de rótulo)
PRE = []
for i, d in enumerate(NV):
    aj, _ = m.ajustar(FAMS, [x for j, x in enumerate(NV) if j != i])
    PRE.append({f: (aj[f][2], aj[f][1](aj[f][0](d)[None])) for f in FAMS})
ZE = {f: AJ[f][1](np.vstack([AJ[f][0](d) for d in EXE])) for f in FAMS}  # exemplos, perfil = 104
ZN = {f: AJ[f][2] for f in FAMS}
yN = np.array(crit(NV)); yE = crit(EXE)


def loo_rotulos(y):
    D = {f: np.zeros((len(NV), 7)) for f in FAMS}
    for i in range(len(NV)):
        ytr = np.delete(y, i)
        for f in FAMS:
            ztr, zte = PRE[i][f]
            D[f][i] = dist(m.MET[f], ztr, ytr, zte)[0]
    return D


Dchk = loo_rotulos(yN)
assert all(np.allclose(Dchk[f], DN[f]) for f in FAMS), "atalho não reproduz o deixa-um-de-fora oficial"
res_E, res_N = [], []
for s in range(N_PERM):
    yp = rng.permutation(yN)
    DVp = {f: dist(m.MET[f], ZN[f], yp, ZE[f]) for f in FAMS}
    escp = escala(DVp, yE)
    res_E.append(ac(DVp, escp, yE).mean())
    DNp = loo_rotulos(yp)
    res_N.append(ac(DNp, escp, list(yp)).mean())
    if s % 100 == 99:
        print(f"  embaralhamento {s + 1}/{N_PERM} {time.time() - T0:.0f}s", flush=True)


def resumo_perm(v, obs):
    v = 100 * np.asarray(v)
    return {"n_embaralhamentos": len(v), "media_pct": round(float(v.mean()), 1), "p95_pct": round(float(np.percentile(v, 95)), 1),
            "p99_pct": round(float(np.percentile(v, 99)), 1), "max_pct": round(float(v.max()), 1),
            "observado_pct": round(100 * float(obs), 1), "embaralhamentos_com_acerto_ao_menos_o_observado": int((v >= 100 * obs - 1e-9).sum())}


out["a_rotulos_embaralhados"] = {"exemplos (84, contra o criador verdadeiro)": resumo_perm(res_E, acE.mean()),
                                 "referência (104, deixa-um-de-fora, contra o rótulo embaralhado)": resumo_perm(res_N, acN.mean())}
print("(a)", json.dumps(out["a_rotulos_embaralhados"], ensure_ascii=False), flush=True)

# ------------------------------------------------------------------ (b) divisões limpas
def divisao(nome, perfil, testes):
    Dp = loo(perfil); esc_p = escala(Dp, crit(perfil))
    esc_ex = escala(dists(perfil, EXE), crit(EXE))
    r = {"perfil": nome, "n_perfil": len(perfil), "escala_dentro_do_perfil": {f: round(v, 4) for f, v in esc_p.items()},
         "escala_nos_exemplos": {f: round(v, 4) for f, v in esc_ex.items()}, "testes": {}}
    for tn, T in testes:
        D = dists(perfil, T)
        variantes = [("escala dentro do perfil", esc_p)] + ([("escala nos exemplos (como na régua)", esc_ex)] if tn != "exemplos" else [])
        rt = {}
        for vn, esc in variantes:
            linhas = []
            v2 = ac(D, esc, crit(T))
            for fs in COMBOS:
                a = ac(D, esc, crit(T), fs)
                linhas.append({"familias": " + ".join(fs), "n_familias": len(fs), **faixa(a),
                               "v2_menos_esta": None if len(fs) == 4 else pareada(a, v2)})
            linhas.sort(key=lambda x: -x["pct"])
            pv2 = next(x["pct"] for x in linhas if x["n_familias"] == 4)
            rt[vn] = {"posicao_da_v2": 1 + sum(x["pct"] > pv2 + 1e-9 for x in linhas),
                      "empatadas_com_a_v2": sum(abs(x["pct"] - pv2) < 1e-9 for x in linhas) - 1,
                      "um_video_vale_pontos": round(100 / len(T), 1), "combinacoes": linhas}
        r["testes"][f"{tn} ({len(T)})"] = rt
    return r


out["b_divisoes_limpas"] = [
    divisao("holdout + reserva 2 (56)", HR2, [("reserva 3", R3), ("exemplos", EXE)]),
    divisao("reserva 3 (48)", R3, [("holdout + reserva 2", HR2), ("exemplos", EXE)]),
]
for dv in out["b_divisoes_limpas"]:
    for tn, rt in dv["testes"].items():
        for vn, x in rt.items():
            top = x["combinacoes"][:3]
            print(f"(b) perfil {dv['perfil']} -> {tn} [{vn}]: v2 em {x['posicao_da_v2']}º "
                  f"(empates {x['empatadas_com_a_v2']}); topo: " + "; ".join(f"{t['familias']} {t['pct']}" for t in top), flush=True)
print(f"  {time.time() - T0:.0f}s", flush=True)


# ------------------------------------------------------------------ (c) exemplos cortados
def corta(d, n, ini=0):
    toks = d["texto"].split()
    if len(toks) <= n:
        return m.prep(d["texto"], d["criador"])
    ini = min(ini, len(toks) - n)
    return m.prep(" ".join(toks[ini:ini + n]), d["criador"])


def por_criador(a, docs):
    return {c: round(100 * float(np.mean([x for x, d in zip(a, docs) if d["criador"] == c])), 1) for c in SETE}


out["c_exemplos_cortados"] = {"inteiro": {**faixa(acE), "por_criador": por_criador(acE, EXE),
                                          "palavras_mediana": float(np.median([len(d["ws"]) for d in EXE]))}}
N_SORT = 20
for n in (150, 200, 250):
    docs = [corta(d, n) for d in EXE]
    D = {f: m.dist_familia(AJ, Y, f, docs) for f in FAMS}
    a0 = ac(D, ESC, yE)
    a0r = ac(D, escala(D, yE), yE)
    sort, sort_pc = [], []
    for s in range(N_SORT):
        docs_s = [corta(d, n, int(rng.integers(0, max(1, len(d["texto"].split()) - n + 1)))) for d in EXE]
        Ds = {f: m.dist_familia(AJ, Y, f, docs_s) for f in FAMS}
        a = ac(Ds, ESC, yE); sort.append(a.mean()); sort_pc.append(por_criador(a, EXE))
    out["c_exemplos_cortados"][f"{n} palavras"] = {
        "videos_mais_curtos_que_o_corte": sum(len(d["texto"].split()) <= n for d in EXE),
        "inicio": {**faixa(a0), "por_criador": por_criador(a0, EXE), "contra_inteiro": pareada(acE, a0)},
        "inicio_escala_refeita_no_cortado": faixa(a0r)["pct"],
        "janela_sorteada": {"sorteios": N_SORT, "media_pct": round(100 * float(np.mean(sort)), 1),
                            "min_pct": round(100 * float(min(sort)), 1), "max_pct": round(100 * float(max(sort)), 1),
                            "por_criador_media": {c: round(float(np.mean([p[c] for p in sort_pc])), 1) for c in SETE}}}
    print(f"(c) {n}: início {faixa(a0)['pct']} | sorteada {100 * np.mean(sort):.1f} [{100 * min(sort):.1f}; {100 * max(sort):.1f}]", flush=True)
ROT_TAM = {}
for cond, arqs in (("padrao", ("A1", "A2", "A3")), ("generico", ("A1",))):
    for k in range(1, 11):
        for r in json.loads((DD / f"rodada_final_roteiros_{cond}_a{k}_pt.json").read_text(encoding="utf-8"))["roteiros"]:
            if r.get("stage") == "done" and r["arq"] in arqs and (r.get("roteiro") or "").strip():
                ROT_TAM.setdefault("Genérico" if cond == "generico" else r["arq"], []).append(len(r["roteiro"].split()))
out["c_exemplos_cortados"]["tamanho_dos_roteiros_palavras_mediana"] = {g: float(np.median(v)) for g, v in ROT_TAM.items()}
out["c_exemplos_cortados"]["tamanho_dos_videos_palavras_mediana"] = {
    "exemplos": float(np.median([len(d["texto"].split()) for d in EXE])), "referência": float(np.median([len(d["texto"].split()) for d in NV]))}


# ------------------------------------------------------------------ (d) a pista do Drauzio
def mvhd(path):
    """(data de criação, duração em s) do cabeçalho mvhd de um m4a; None se não achar."""
    try:
        with open(path, "rb") as fh:
            fim = os.path.getsize(path)

            def caixas(ini, fim_):
                pos = ini
                while pos + 8 <= fim_:
                    fh.seek(pos)
                    tam, tipo = struct.unpack(">I4s", fh.read(8)); cab = 8
                    if tam == 1:
                        tam = struct.unpack(">Q", fh.read(8))[0]; cab = 16
                    elif tam == 0:
                        tam = fim_ - pos
                    if tam < cab:
                        return
                    yield tipo, pos, cab, tam
                    pos += tam
            for tipo, pos, cab, tam in caixas(0, fim):
                if tipo == b"moov":
                    for t2, p2, c2, s2 in caixas(pos + cab, pos + tam):
                        if t2 == b"mvhd":
                            fh.seek(p2 + c2)
                            ver = fh.read(4)[0]
                            if ver == 1:
                                cri, _, esc_t, dur = struct.unpack(">QQIQ", fh.read(28))
                            else:
                                cri, _, esc_t, dur = struct.unpack(">IIII", fh.read(16))
                            data = datetime.datetime(1904, 1, 1) + datetime.timedelta(seconds=cri)
                            return data.date().isoformat(), round(dur / esc_t, 1) if esc_t else None
    except Exception:  # noqa: BLE001
        return None
    return None


meta_tit, meta_pub = {}, {}
for k, v in json.loads((DD / "auditoria_metadados.json").read_text(encoding="utf-8")).items():
    meta_tit.setdefault(k, v.get("titulo")); meta_pub[k] = v.get("data")
for arq in ("auditoria_fichas.json", "substitutos_fichas.json", "reserva3_fichas.json"):
    for v in json.loads((DD / arq).read_text(encoding="utf-8")):
        meta_tit.setdefault(v["id"], v.get("titulo"))
EST = json.loads((DD / "substitutos_estado.json").read_text(encoding="utf-8"))
for c, e in EST.items():
    for k, v in e["candidatos"].items():
        meta_tit.setdefault(k, v.get("titulo"))
LIST = {c: {k: i for i, k in enumerate(e["listagem"])} for c, e in EST.items()}
TROCA = {(t["criador"], t["entra"]): t["particao"] for t in json.loads((DD / "substitutos_plano.json").read_text(encoding="utf-8"))["trocas"]}
SEG = {}
for arq in ("transcriptions", "holdout", "reserva2", "reserva3"):
    for c, vs in json.loads((CORP / f"{arq}.json").read_text(encoding="utf-8")).items():
        for v in vs:
            try:
                s = v.get("segments"); s = ast.literal_eval(s) if isinstance(s, str) else s
                SEG[(c, v["video"])] = float(s[-1]["fim_s"]) if s else None
            except Exception:  # noqa: BLE001
                SEG[(c, v["video"])] = None


def ficha(d, conj):
    vid = d["video"].rsplit(".", 1)[0]
    pasta = {"visto": "corpus"}.get(d["part"], d.get("origem"))
    mv = mvhd(RAIZ / "videos" / d["criador"] / pasta / d["video"]) if pasta else None
    seg = SEG.get((d["criador"], d["video"]))
    npal = len(d["texto"].split())
    return {"conjunto": conj, "video": vid, "titulo": meta_tit.get(vid), "palavras": npal,
            "duracao_s": seg, "palavras_por_minuto": round(60 * npal / seg, 1) if seg else None,
            "data_arquivo_audio": mv[0] if mv else None, "publicacao": meta_pub.get(vid),
            "posicao_na_listagem_0510": LIST.get(d["criador"], {}).get(vid), "entrou_na_troca_0510": (d["criador"], vid) in TROCA,
            "inicio": " ".join(d["texto"].split()[:18])}


FIC = {"exemplos": [ficha(d, "exemplos") for d in EXE], "referência": [ficha(d, d["origem"]) for d in NV]}
# conferência da data do arquivo contra a data de publicação (onde existe)
dif = []
for L in FIC.values():
    for f in L:
        if f["data_arquivo_audio"] and f["publicacao"]:
            p = datetime.date(int(f["publicacao"][:4]), int(f["publicacao"][4:6]), int(f["publicacao"][6:8]))
            dif.append((datetime.date.fromisoformat(f["data_arquivo_audio"]) - p).days)
dif = np.array(dif)
out["d_data_do_arquivo_contra_publicacao"] = {"n": len(dif), "diferenca_dias_mediana": float(np.median(dif)) if len(dif) else None,
                                              "ate_7_dias_pct": round(100 * float(np.mean(np.abs(dif) <= 7)), 1) if len(dif) else None,
                                              "ate_60_dias_pct": round(100 * float(np.mean(np.abs(dif) <= 60)), 1) if len(dif) else None,
                                              "min": int(dif.min()) if len(dif) else None, "max": int(dif.max()) if len(dif) else None}


def med(v):
    v = [x for x in v if x is not None]
    return float(np.median(v)) if v else None


def resumo_lote(L):
    datas = sorted(x["data_arquivo_audio"] for x in L if x["data_arquivo_audio"])
    return {"n": len(L), "palavras_mediana": med([x["palavras"] for x in L]), "duracao_s_mediana": med([x["duracao_s"] for x in L]),
            "palavras_por_minuto_mediana": med([x["palavras_por_minuto"] for x in L]),
            "data_audio_mediana": datas[len(datas) // 2] if datas else None, "data_audio_min": datas[0] if datas else None,
            "data_audio_max": datas[-1] if datas else None,
            "posicao_listagem_mediana": med([x["posicao_na_listagem_0510"] for x in L]),
            "na_listagem": sum(x["posicao_na_listagem_0510"] is not None for x in L),
            "entraram_na_troca_0510": sum(x["entrou_na_troca_0510"] for x in L)}


crit_E = crit(EXE); crit_N = crit(NV)
out["d_por_criador"] = {}
for c in SETE:
    fe = [f for f, d in zip(FIC["exemplos"], EXE) if d["criador"] == c]
    fn = [f for f, d in zip(FIC["referência"], NV) if d["criador"] == c]
    sozinha = {}
    for f in FAMS:
        aE = ac(DV, ESC, crit_E, (f,)); aN = ac(DN, ESC, crit_N, (f,))
        sozinha[f] = {"exemplos": round(100 * float(np.mean([a for a, d in zip(aE, EXE) if d["criador"] == c])), 1),
                      "referência": round(100 * float(np.mean([a for a, d in zip(aN, NV) if d["criador"] == c])), 1)}
    out["d_por_criador"][c] = {"exemplos": resumo_lote(fe), "referência": resumo_lote(fn),
                               "acerto_v2": {"exemplos": por_criador(acE, EXE)[c], "referência": por_criador(acN, NV)[c]},
                               "acerto_familia_sozinha": sozinha}
totE = sum(DV[f] / ESC[f] for f in FAMS); totN = sum(DN[f] / ESC[f] for f in FAMS)
dr = "DrauzioVarella"
lista = []
for i, d in enumerate(EXE):
    if d["criador"] == dr:
        lista.append({**FIC["exemplos"][i], "atribuido_v2": SETE[int(totE[i].argmin())]})
for i, d in enumerate(NV):
    if d["criador"] == dr:
        lista.append({**FIC["referência"][i], "atribuido_v2": SETE[int(totN[i].argmin())]})
out["d_drauzio_videos"] = lista
# o Drauzio nos exemplos: tirando o vídeo mais longo ou os da troca, o acerto muda?
idx_dr = [i for i, d in enumerate(EXE) if d["criador"] == dr]
out["d_drauzio_erros_para"] = dict(collections.Counter(SETE[int(totE[i].argmin())] for i in idx_dr if SETE[int(totE[i].argmin())] != dr))
out["d_drauzio_exemplos_trocados_x_originais"] = {
    "trocados_em_0510": {"n": sum(FIC["exemplos"][i]["entrou_na_troca_0510"] for i in idx_dr),
                         "acerto_pct": round(100 * float(np.mean([acE[i] for i in idx_dr if FIC["exemplos"][i]["entrou_na_troca_0510"]] or [np.nan])), 1)},
    "originais": {"n": sum(not FIC["exemplos"][i]["entrou_na_troca_0510"] for i in idx_dr),
                  "acerto_pct": round(100 * float(np.mean([acE[i] for i in idx_dr if not FIC["exemplos"][i]["entrou_na_troca_0510"]] or [np.nan])), 1)}}
print("(d)", json.dumps({c: (v["exemplos"]["palavras_mediana"], v["referência"]["palavras_mediana"], v["exemplos"]["data_audio_mediana"],
                             v["referência"]["data_audio_mediana"]) for c, v in out["d_por_criador"].items()}, ensure_ascii=False), flush=True)

# ------------------------------------------------------------------ (e) tabela por criador
IT = json.loads((DD / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))
GR = ["A1", "A2", "A3", "Genérico", "A1 sem lista"]
tab = {}
for c in SETE:
    linha = {"referência de vídeo real (exemplos)": por_criador(acE, EXE)[c], "referência (deixa-um-de-fora)": por_criador(acN, NV)[c]}
    for g in GR:
        L = [bool(i["regua"]) for i in IT if i["grupo"] == g and i["criador"] == c]
        linha[g] = round(100 * float(np.mean(L)), 1)
    tab[c] = linha
tot_l = {"referência de vídeo real (exemplos)": faixa(acE)["pct"], "referência (deixa-um-de-fora)": faixa(acN)["pct"]}
for g in GR:
    tot_l[g] = round(100 * float(np.mean([bool(i["regua"]) for i in IT if i["grupo"] == g])), 1)
tab["total"] = tot_l
out["e_tabela_por_criador"] = tab
out["e_sem_um_criador"] = {c: {"exemplos": faixa([a for a, d in zip(acE, EXE) if d["criador"] != c])["pct"],
                               "referência": faixa([a for a, d in zip(acN, NV) if d["criador"] != c])["pct"]} for c in SETE}
out["e_condicao_acima_da_referencia_de_video_real"] = {
    g: [c for c in SETE if tab[c][g] > tab[c]["referência de vídeo real (exemplos)"]] for g in GR}
print("(e)", json.dumps(out["e_condicao_acima_da_referencia_de_video_real"], ensure_ascii=False), flush=True)

# ------------------------------------------------------------------ (f) linha do tempo (git e arquivos)
ARQS = ["52_regua_v3_etapa_a.py", "88_marcas_dimensoes_obediencia.py", "92_regua_roteiro_v2.py", "93_regua_roteiro_revisao.py",
        "95_reserva3.py", "extrator_deterministico.py", "101_rodada_final.py", "114_aderencia_proprio_criador.py",
        "117_familias_candidatas.py", "119_assunto_obediencia.py", "128_retranscricao_mp3.py", "129_padronizar_corpus_mp3.py",
        "130_ablacao_regua_reais.py", "130_ablacao_regua_gerados.py", "135_auditoria_teto.py", "136_regua_por_que_a3.py"]


def git(*a):
    try:
        # no WSL o repositório (criado no Windows) aparece todo modificado por causa do fim de linha (CRLF) e do modo
        # dos arquivos; core.autocrlf e core.filemode iguais aos do Windows evitam esse falso "modificado"
        r = subprocess.run(["git", "-c", "safe.directory=*", "-c", "core.autocrlf=true", "-c", "core.filemode=false", "-C", str(RAIZ), *a],
                           capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else f"(git: {r.stderr.strip()[:120]})"
    except Exception as e:  # noqa: BLE001
        return f"(git indisponível: {e!r})"


tl = {}
for a in ARQS:
    p = EXP / a
    if not p.exists():
        continue
    rel = f"experimentos/{a}"
    st = git("status", "--porcelain", "--", rel)
    if not st.startswith("??") and not st.startswith("(git"):
        st = git("diff", "--ignore-cr-at-eol", "--stat", "HEAD", "--", rel)
    tl[a] = {"git_log": git("log", "--format=%h %ad %s", "--date=short", "--", rel).splitlines(),
             "situacao_no_git": "sem mudança desde o último commit" if st == "" else ("fora do git (não rastreado)" if st.startswith("??") else "modificado: " + st.splitlines()[-1].strip()),
             "data_do_arquivo": datetime.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
             "sha256_12": hashlib.sha256(p.read_bytes()).hexdigest()[:12]}
tl["_corpus"] = {a: {"git_log": git("log", "--format=%h %ad %s", "--date=short", "--", f"corpus/pt/{a}").splitlines(),
                     "situacao_no_git": git("diff", "--ignore-cr-at-eol", "--stat", "HEAD", "--", f"corpus/pt/{a}") or "sem mudança"}
                 for a in ("transcriptions.json", "holdout.json", "reserva2.json", "reserva3.json")}
tl["_ultimo_commit_do_repositorio"] = git("log", "-1", "--format=%h %ad %s", "--date=short")
out["f_linha_do_tempo_git"] = tl
out["tempo_s"] = round(time.time() - T0)
SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)),
                 encoding="utf-8")
print("gravado", SAIDA, f"{time.time() - T0:.0f}s")
