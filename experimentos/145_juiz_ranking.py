"""12/11 (item 9 da revisão interna, P6/P7): juiz em ranking, com justificativa curta.

Juiz: Sonnet pela linha de comando claude -p (cota da conta; nunca pelo OpenRouter nem por chave de API), a mesma
chamada do 98_divergencias_tags_voz.sonnet (sem ferramentas, sem sessão, pasta vazia).

FORMA R1 (uma chamada por texto). O juiz recebe 3 vídeos de referência de cada um dos 7 criadores (os 3 primeiros
vídeos de referência de cada um, que são os 3 do holdout e também os 3 primeiros das 12 referências do juiz da
rodada final), rotulados "Criador A" a "Criador G" numa ordem embaralhada a cada chamada (semente = chave da
chamada; o nome real nunca aparece), e o texto a classificar. Responde JSON {"ranking": [7 letras, do mais provável
ao menos], "justificativa": "uma frase curta"}, com o ranking antes da justificativa.
FORMA R2 (7 chamadas por texto). O juiz da rodada final (12 referências, "Criador X", nota 1 a 10 e justificativa)
aplicado a cada um dos 7 criadores; o ranking sai das 7 notas. A nota do criador pedido é reaproveitada do reteste do
item 8 (dados/144_juiz_normalizado_e_reteste_pt.json, mesma configuração, mesmo texto, julgado em 12/11); as outras 6
são chamadas novas.

CRITÉRIOS, ESCRITOS ANTES DE RODAR (12/11, antes da primeira chamada deste script):
  V. Validação de R1 em vídeo real, antes de qualquer roteiro.
     V1. 28 vídeos: os 4 últimos vídeos da reserva 3 de cada criador (nenhum deles está entre as 3 referências de R1).
         Medidas: acerto do 1º lugar (criador verdadeiro em 1º), acerto entre os 2 primeiros e posição média do
         criador verdadeiro. Faixa de 95% por reamostragem de criadores (10.000 reamostras, semente fixa).
         Comparação nos mesmos 28 vídeos com a régua v2 deixando um de fora (perfil nos 104 vídeos de referência
         menos o próprio vídeo; script em modo --regua, no WSL) e com o acaso (14,3% e 28,6%).
     V2. R1 PASSA na validação se acertar o 1º lugar em pelo menos 50% dos 28 vídeos (14 ou mais) E o limite inferior
         da faixa por criador ficar acima de 14,3% (o acaso). Só se passar, R1 roda nos 126 roteiros.
     V3. Repetição: os mesmos 28 vídeos de novo, com outra ordem de letras. "Repete" se o 1º lugar coincidir em pelo
         menos 70% dos vídeos. Relatado junto; não bloqueia a rodada nos roteiros.
     V4. Viés de posição: em que letra e em que posição do bloco de referências estava o criador posto em 1º.
  R. R1 nos 126 roteiros da subamostra do item 8 (dados/144_subamostra_pt.json: amostra 1 da condição padrão,
     7 criadores × 6 temas × A1, A2, A3).
     R1. Acerto do 1º lugar e entre os 2 primeiros (criador pedido), por arquitetura e por criador, com faixa por
         criador; a régua nos mesmos 126 roteiros (dados/134_itens_rodada_final_pt.json, amostra 1, dist_7).
     R2. Concordância R1 × régua: mesmo 1º lugar, mesmo veredito (acertou/errou), correlação entre as posições do
         criador pedido.
     R3. Diferenças entre arquiteturas no acerto do 1º lugar (A3 − A1, A3 − A2, A2 − A1, pares criador × tema,
         faixa por criador), em R1 e na régua. Só "indica" quando a faixa não incluir o zero.
     R4. Exploratório: correlação entre a posição do criador pedido em R1 e a nota do juiz da rodada final.
  C. R2 em 42 roteiros (A1 e A3, os 3 primeiros temas em ordem alfabética: cartao_credito, curriculo, emoji ×
     7 criadores), se a cota permitir; roda depois de R1. Ranking derivado das 7 notas. Empate: crédito fracionado
     (posição sorteada entre os empatados): 1º lugar = 1/k se o criador pedido divide o topo com k − 1 outros;
     entre os 2 primeiros = probabilidade de cair na 1ª ou 2ª posição; posição média = média das posições
     empatadas. Comparar R1, R2 e régua nos mesmos 42: acerto do 1º lugar, entre os 2 primeiros, mesmo 1º lugar,
     quantos empates no topo.
  Recomendação: ADOTAR R1 como forma do juiz se V2 e V3 passarem; TRABALHO FUTURO se V2 passar e V3 não;
  NÃO ADOTAR se V2 não passar. Tudo é posterior aos dados da rodada final e, portanto, exploratório. Um reteste só.

Uso:
  WSL (venv):  COM_RESERVA3=1 OUTPUT_LANGUAGE=pt .venv/bin/python experimentos/145_juiz_ranking.py --regua
  Windows:     python experimentos/145_juiz_ranking.py [--max N] [--resumo] [--sem-r2]
Saídas: dados/145_regua_validacao_pt.json (modo --regua), dados/145_juiz_ranking_pt.json (grava a cada 20;
        retomável), dados/145_gasto_sonnet_preco_tabela.json (custo de tabela do claude -p; a cota não é cobrada)
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import pathlib
import random
import statistics as st
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
RAIZ = EXP.parent
DADOS = EXP / "dados"
SAIDA = DADOS / "145_juiz_ranking_pt.json"
REGUA_VAL = DADOS / "145_regua_validacao_pt.json"
GASTO = DADOS / "145_gasto_sonnet_preco_tabela.json"
SUBAMOSTRA = DADOS / "144_subamostra_pt.json"
JUIZ144 = DADOS / "144_juiz_normalizado_e_reteste_pt.json"
ITENS134 = DADOS / "134_itens_rodada_final_pt.json"
ROTEIROS = DADOS / "rodada_final_roteiros_padrao_a1_pt.json"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
LETRAS = "ABCDEFG"
N_REFS_R1 = 3
N_REFS_R2 = 12
MODELO = "claude-sonnet-5-5"
B = 10000
SEMENTE = 20261112
TEMAS_R2 = ("cartao_credito", "curriculo", "emoji")
_trava = threading.Lock()

SIS_R1 = ("Você recebe textos reais de sete criadores de conteúdo de vídeos curtos, identificados só por letras "
          "(Criador A a Criador G), três textos de cada um, e depois um texto a classificar. Ordene os sete criadores "
          "do que mais provavelmente falaria desse jeito ao que menos provavelmente falaria. Julgue só o ESTILO de "
          "fala, comparando com os textos reais: jeito de abrir o vídeo, ritmo e tamanho das frases, como fala com "
          "quem assiste, expressões e marcas de fala, e a estrutura (como conduz e fecha). Não julgue o assunto nem "
          "se o texto é bom. Responda só em JSON, nesta ordem: {\"ranking\": [\"as 7 letras, da mais provável à "
          "menos provável\"], \"justificativa\": \"uma frase curta\"}.")


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _gravar(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _mod(nome, arq):
    sp = importlib.util.spec_from_file_location(nome, EXP / arq)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _refs():
    """Vídeos de referência de cada criador na ordem do juiz da rodada final: holdout, reserva2, reserva3."""
    refs = {}
    for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            refs.setdefault(c, []).extend({"video": v["video"], "sem": v["transcription"].strip()}
                                          for v in vs if v["transcription"].strip())
    return refs


def validacao():
    """Os 4 últimos vídeos (não vazios) da reserva 3 de cada criador."""
    r3 = _ler(RAIZ / "corpus" / "pt" / "reserva3.json", {})
    out = []
    for c in SETE:
        vs = [v for v in r3[c] if v["transcription"].strip()][-4:]
        assert len(vs) == 4, c
        out += [{"id": f"{c}|{v['video']}", "criador": c, "video": v["video"], "texto": v["transcription"].strip()} for v in vs]
    return out


# ------------------------------------------------------------------ régua (WSL, venv com numpy)

def modo_regua() -> int:
    import numpy as np
    sys.path.insert(0, str(RAIZ))
    argv, sys.argv = sys.argv, [sys.argv[0]]
    m = _mod("m119", "119_assunto_obediencia.py")
    sys.argv = argv
    fams = list(m.REGUAS[m.V2])
    R = [m.prep(d["texto"], d["criador"], video=d["video"], part=d["part"]) for d in m.reais()]
    nv = [d for d in R if d["part"] == "nv"]
    vis = [d for d in R if d["part"] == "visto"]
    aj, y = m.ajustar(fams, nv)
    dv = {f: m.dist_familia(aj, y, f, vis) for f in fams}
    esc = {f: float(np.median([dv[f][i, m.IDX[d["criador"]]] for i, d in enumerate(vis)])) for f in fams}
    out = {}
    for i, d in enumerate(nv):  # deixa um de fora, como no 135/136
        aj_i, y_i = m.ajustar(fams, [x for j, x in enumerate(nv) if j != i])
        tot = sum(m.dist_familia(aj_i, y_i, f, [d])[0] / esc[f] for f in fams)
        ordem = [m.SETE[k] for k in np.argsort(tot)]
        out[f"{d['criador']}|{d['video']}"] = {"criador": d["criador"], "ranking": ordem,
                                               "dist_7": {m.SETE[k]: round(float(tot[k]), 6) for k in range(7)}}
    val = {v["id"] for v in validacao()}
    assert val <= set(out), "vídeo de validação fora dos 104"
    acerto104 = 100 * st.mean(v["ranking"][0] == v["criador"] for v in out.values())
    acerto28 = 100 * st.mean(out[k]["ranking"][0] == out[k]["criador"] for k in val)
    _gravar(REGUA_VAL, {"descricao": "Régua v2, deixando um de fora: perfil nos 104 vídeos de referência menos o próprio "
                                     "vídeo; escala = mediana nos 84 lidos (como no 135/136). Ranking = soma das 4 "
                                     "distâncias de família divididas pela escala, da menor à maior.",
                        "escala": esc, "n": len(out), "acerto_1o_104_pct": round(acerto104, 2),
                        "acerto_1o_28_validacao_pct": round(acerto28, 2), "videos": out})
    print(f"régua deixa-um-de-fora: 1º lugar nos 104 = {acerto104:.1f}% | nos 28 de validação = {acerto28:.1f}%")
    return 0


# ------------------------------------------------------------------ montagem dos pedidos

def _embaralhar(chave):
    ordem = SETE[:]
    random.Random(f"{SEMENTE}|{chave}").shuffle(ordem)
    return {LETRAS[i]: c for i, c in enumerate(ordem)}


def pedido_r1(chave, texto, refs):
    rot = _embaralhar(chave)
    blocos = []
    for L in LETRAS:
        c = rot[L]
        rs = refs[c][:N_REFS_R1]
        assert len(rs) == N_REFS_R1
        blocos.append("\n\n".join(f"Texto real {i + 1} do Criador {L}:\n{x['sem']}" for i, x in enumerate(rs)))
    usr = ("\n\n".join(blocos) + f"\n\n### Texto a classificar\n{texto}\n\n"
           "Ordene os sete criadores (A a G) do que mais provavelmente falaria assim ao que menos provavelmente falaria.")
    return usr, rot


def _ranking(d):
    r = d.get("ranking")
    if not isinstance(r, list):
        raise ValueError("sem ranking")
    letras = [str(x).replace("Criador", "").strip().upper()[:1] for x in r]
    if sorted(letras) != list(LETRAS):
        raise ValueError(f"ranking inválido: {r}")
    return letras


# ------------------------------------------------------------------ contas (sem chamada)

def _faixa(valores, grupos):
    """Faixa de 95% por reamostragem dos grupos (criadores)."""
    if not valores:
        return None
    rng = random.Random(SEMENTE)
    por = {}
    for v, g in zip(valores, grupos):
        por.setdefault(g, []).append(v)
    gs = list(por)
    bs = sorted(st.mean([x for _ in gs for x in por[gs[rng.randrange(len(gs))]]]) for _ in range(B))
    return [round(bs[int(0.025 * B)], 3), round(bs[int(0.975 * B) - 1], 3)]


def _pos(scores, alvo):
    """scores: {criador: valor, maior = mais provável}. Posição com empate sorteado: (p1, p_top2, posição média)."""
    v = scores[alvo]
    g = sum(1 for s in scores.values() if s > v)
    e = sum(1 for s in scores.values() if s == v)
    p1 = (1 / e) if g == 0 else 0.0
    p2 = max(0, min(2, g + e) - g) / e
    return p1, p2, g + (e + 1) / 2


def _de_ranking(ranking):
    """lista de criadores em ordem -> scores (maior = melhor)."""
    return {c: 7 - i for i, c in enumerate(ranking)}


def _postos(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def _pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    return round(sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy), 3) if sx and sy else None


def _corr_ord(x, y):
    return _pearson(_postos(x), _postos(y)) if len(x) > 2 else None


def _bloco(linhas, grupos):
    """linhas: lista de (p1, p2, pos). Devolve acertos com faixa por criador."""
    if not linhas:
        return {"n": 0}
    p1 = [x[0] for x in linhas]
    p2 = [x[1] for x in linhas]
    pos = [x[2] for x in linhas]
    return {"n": len(linhas), "acerto_1o_pct": round(100 * st.mean(p1), 1),
            "faixa_1o_criadores": [round(100 * v, 1) for v in _faixa(p1, grupos)],
            "acerto_top2_pct": round(100 * st.mean(p2), 1),
            "faixa_top2_criadores": [round(100 * v, 1) for v in _faixa(p2, grupos)],
            "posicao_media": round(st.mean(pos), 2)}


def _rot_r1(est, chave):
    v = est.get(chave)
    if not v or "ranking_criadores" not in v:
        return None
    return v["ranking_criadores"]


def resumo(est, sub, val, regua_val, itens134, nota144):
    out = {"acaso": {"acerto_1o_pct": 14.3, "acerto_top2_pct": 28.6, "posicao_media": 4.0}}
    # ---------------- V: validação
    V = {}
    for nome, pref in (("r1", "val|"), ("r1_repeticao", "valrep|")):
        ls, gs = [], []
        for v in val:
            r = _rot_r1(est, pref + v["id"])
            if r:
                ls.append(_pos(_de_ranking(r), v["criador"]))
                gs.append(v["criador"])
        V[nome] = _bloco(ls, gs)
    if regua_val:
        ls = [_pos({c: -d for c, d in regua_val["videos"][v["id"]]["dist_7"].items()}, v["criador"]) for v in val]
        V["regua_deixa_um_de_fora"] = _bloco(ls, [v["criador"] for v in val])
        V["regua_acerto_1o_104_pct"] = regua_val["acerto_1o_104_pct"]
    por_c = {}
    for v in val:
        r = _rot_r1(est, "val|" + v["id"])
        rr = _rot_r1(est, "valrep|" + v["id"])
        reg = regua_val["videos"][v["id"]]["ranking"][0] if regua_val else None
        x = por_c.setdefault(v["criador"], {"n": 0, "r1_1o": 0, "rep_1o": 0, "regua_1o": 0, "r1_apontados": []})
        if r:
            x["n"] += 1
            x["r1_1o"] += r[0] == v["criador"]
            x["r1_apontados"].append(r[0])
        if rr:
            x["rep_1o"] += rr[0] == v["criador"]
        if reg:
            x["regua_1o"] += reg == v["criador"]
    V["por_criador"] = por_c
    pares = [(est["val|" + v["id"]], est["valrep|" + v["id"]]) for v in val
             if _rot_r1(est, "val|" + v["id"]) and _rot_r1(est, "valrep|" + v["id"])]
    if pares:
        V["repeticao"] = {"n": len(pares),
                          "mesmo_1o_pct": round(100 * st.mean(a["ranking_criadores"][0] == b["ranking_criadores"][0] for a, b in pares), 1),
                          "mesmo_top2_conjunto_pct": round(100 * st.mean(set(a["ranking_criadores"][:2]) == set(b["ranking_criadores"][:2]) for a, b in pares), 1),
                          "corr_ordenacoes_media": round(st.mean(_corr_ord([7 - a["ranking_criadores"].index(c) for c in SETE],
                                                                           [7 - b["ranking_criadores"].index(c) for c in SETE]) for a, b in pares), 3)}
    # viés de posição (letra do 1º lugar e letra do criador verdadeiro)
    letra1, letra_vdd = {L: 0 for L in LETRAS}, {L: 0 for L in LETRAS}
    for v in val:
        for pref in ("val|", "valrep|"):
            e = est.get(pref + v["id"])
            if e and "ranking" in e:
                letra1[e["ranking"][0]] += 1
                letra_vdd[{c: L for L, c in e["rotulos"].items()}[v["criador"]]] += 1
    V["vies_posicao"] = {"letra_posta_em_1o": letra1, "letra_do_criador_verdadeiro": letra_vdd}
    r1v = V["r1"]
    if r1v.get("n") == len(val):
        V["veredito_V2_passa"] = r1v["acerto_1o_pct"] >= 50 and r1v["faixa_1o_criadores"][0] > 14.3
    if V.get("repeticao", {}).get("n") == len(val):
        V["veredito_V3_repete"] = V["repeticao"]["mesmo_1o_pct"] >= 70
    out["V_validacao"] = V

    # ---------------- R: R1 nos 126 roteiros
    def regua_scores(s):
        it = itens134.get((s["arq"], s["criador"], s["tema_id"]))
        return {c: -d for c, d in it["dist_7"].items()} if it else None

    R = {}
    linhas = {"r1": [], "regua": []}
    for s in sub:
        r = _rot_r1(est, "r1|" + s["id"])
        rg = regua_scores(s)
        if r and rg:
            linhas["r1"].append((s, _pos(_de_ranking(r), s["criador"]), r))
            linhas["regua"].append((s, _pos(rg, s["criador"]), sorted(rg, key=lambda c: -rg[c])))
    if linhas["r1"]:
        for fonte in ("r1", "regua"):
            R[fonte] = {"todas": _bloco([x[1] for x in linhas[fonte]], [x[0]["criador"] for x in linhas[fonte]])}
            for arq in ("A1", "A2", "A3"):
                xs = [x for x in linhas[fonte] if x[0]["arq"] == arq]
                R[fonte][arq] = _bloco([x[1] for x in xs], [x[0]["criador"] for x in xs])
            R[fonte]["por_criador_1o_pct"] = {c: round(100 * st.mean(x[1][0] for x in linhas[fonte] if x[0]["criador"] == c), 1)
                                              for c in SETE if any(x[0]["criador"] == c for x in linhas[fonte])}
            R[fonte]["por_criador_arq_1o_pct"] = {c: {a: round(100 * st.mean(x[1][0] for x in linhas[fonte] if x[0]["criador"] == c and x[0]["arq"] == a), 1)
                                                      for a in ("A1", "A2", "A3") if any(x[0]["criador"] == c and x[0]["arq"] == a for x in linhas[fonte])}
                                                  for c in SETE}
        pr = list(zip(linhas["r1"], linhas["regua"]))
        R["concordancia_r1_regua"] = {
            "n": len(pr),
            "mesmo_1o_pct": round(100 * st.mean(a[2][0] == b[2][0] for a, b in pr), 1),
            "mesmo_veredito_pct": round(100 * st.mean((a[1][0] == 1) == (b[1][0] == 1) for a, b in pr), 1),
            "os_dois_acertam": sum(a[1][0] == 1 and b[1][0] == 1 for a, b in pr),
            "so_r1_acerta": sum(a[1][0] == 1 and b[1][0] != 1 for a, b in pr),
            "so_regua_acerta": sum(a[1][0] != 1 and b[1][0] == 1 for a, b in pr),
            "nenhum_acerta": sum(a[1][0] != 1 and b[1][0] != 1 for a, b in pr),
            "corr_posicao_criador_pedido": _corr_ord([a[1][2] for a, b in pr], [b[1][2] for a, b in pr])}
        # diferenças entre arquiteturas no acerto do 1º lugar, pares criador × tema
        dif = {}
        for fonte in ("r1", "regua"):
            ac = {(x[0]["arq"], x[0]["criador"], x[0]["tema_id"]): x[1][0] for x in linhas[fonte]}
            dif[fonte] = {}
            for a, b in (("A3", "A1"), ("A3", "A2"), ("A2", "A1")):
                ks = [(c, t) for (arq, c, t) in ac if arq == a and (b, c, t) in ac]
                d = [ac[(a, c, t)] - ac[(b, c, t)] for c, t in ks]
                if d:
                    f = _faixa(d, [c for c, t in ks])
                    dif[fonte][f"{a}-{b}"] = {"n_pares": len(d), "dif_pontos_pct": round(100 * st.mean(d), 1),
                                              "faixa_criadores": [round(100 * f[0], 1), round(100 * f[1], 1)]}
        R["diferencas_arquiteturas_1o"] = dif
        # exploratório: posição em R1 × nota do juiz da rodada
        xs = [(x[1][2], x[0]["nota_rodada"]) for x in linhas["r1"] if x[0].get("nota_rodada") is not None]
        R["corr_posicao_r1_x_nota_rodada"] = _corr_ord([-p for p, _ in xs], [n for _, n in xs])
        # quem R1 aponta quando erra
        erros = {}
        for s, p, r in linhas["r1"]:
            if p[0] != 1:
                erros[r[0]] = erros.get(r[0], 0) + 1
        R["r1_apontado_quando_erra"] = dict(sorted(erros.items(), key=lambda kv: -kv[1]))
        erros = {}
        for s, p, r in linhas["regua"]:
            if p[0] != 1:
                erros[r[0]] = erros.get(r[0], 0) + 1
        R["regua_apontado_quando_erra"] = dict(sorted(erros.items(), key=lambda kv: -kv[1]))
    out["R_roteiros_r1"] = R

    # ---------------- C: R2 em 42 roteiros
    C = {}
    sub42 = [s for s in sub if s["arq"] in ("A1", "A3") and s["tema_id"] in TEMAS_R2]
    completos, empates_topo = [], 0
    for s in sub42:
        notas = {}
        for c in SETE:
            if c == s["criador"]:
                notas[c] = nota144.get("reteste|" + s["id"])
            else:
                v = est.get(f"r2|{s['id']}|{c}")
                notas[c] = v.get("nota_geral") if v else None
        if all(isinstance(n, (int, float)) for n in notas.values()):
            completos.append((s, notas))
    C["n_completos"] = len(completos)
    C["n_previstos"] = len(sub42)
    if completos:
        for fonte in ("r2", "r1", "regua"):
            ls = []
            for s, notas in completos:
                if fonte == "r2":
                    sc = notas
                elif fonte == "r1":
                    r = _rot_r1(est, "r1|" + s["id"])
                    if not r:
                        continue
                    sc = _de_ranking(r)
                else:
                    sc = regua_scores(s)
                ls.append((s["arq"], s["criador"], _pos(sc, s["criador"])))
            C[fonte] = {"todas": _bloco([x[2] for x in ls], [x[1] for x in ls])}
            for arq in ("A1", "A3"):
                xs = [x for x in ls if x[0] == arq]
                C[fonte][arq] = _bloco([x[2] for x in xs], [x[1] for x in xs])
        for s, notas in completos:
            mx = max(notas.values())
            empates_topo += sum(1 for n in notas.values() if n == mx) > 1
        C["roteiros_com_empate_no_topo_r2"] = empates_topo
        C["nota_media_pedido_r2"] = round(st.mean(n[s["criador"]] for s, n in completos), 2)
        C["nota_media_outros_r2"] = round(st.mean(v for s, n in completos for c, v in n.items() if c != s["criador"]), 2)
        C["roteiros_pedido_estritamente_acima_dos_6"] = sum(all(n[s["criador"]] > v for c, v in n.items() if c != s["criador"]) for s, n in completos)
        top_r2 = []
        for s, notas in completos:
            r = _rot_r1(est, "r1|" + s["id"])
            mx = max(notas.values())
            tops = [c for c, n in notas.items() if n == mx]
            if r:
                top_r2.append(r[0] in tops)
        if top_r2:
            C["r1_1o_entre_os_mais_bem_notados_r2_pct"] = round(100 * st.mean(top_r2), 1)
        C["por_roteiro"] = [{"id": s["id"], "notas": notas} for s, notas in completos]
    out["C_r2_42"] = C
    if "veredito_V2_passa" in V and "veredito_V3_repete" in V:
        out["recomendacao_pelo_criterio"] = ("ADOTAR" if V["veredito_V2_passa"] and V["veredito_V3_repete"] else
                                             "TRABALHO FUTURO" if V["veredito_V2_passa"] else "NÃO ADOTAR")
    return out


# ------------------------------------------------------------------ chamadas

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--regua", action="store_true", help="só a régua deixa-um-de-fora (WSL, venv)")
    ap.add_argument("--max", type=int, default=0, help="no máximo N chamadas nesta execução (0 = todas)")
    ap.add_argument("--resumo", action="store_true", help="só recalcula o resumo, sem chamada")
    ap.add_argument("--sem-r2", action="store_true", help="não roda a forma R2")
    a = ap.parse_args()
    if a.regua:
        return modo_regua()

    refs = _refs()
    val = validacao()
    nomes_r1 = {c: [x["video"] for x in refs[c][:N_REFS_R1]] for c in SETE}
    assert not any(v["video"] in nomes_r1[v["criador"]] for v in val), "vídeo de validação entre as referências de R1"
    regua_val = _ler(REGUA_VAL, None)
    assert regua_val, "rode antes o modo --regua no WSL"
    sub = _ler(SUBAMOSTRA, {"itens": []})["itens"]
    assert len(sub) == 126
    textos = {f"{r['arq']}|{r['criador']}|{r['tema_id']}": r["roteiro"]
              for r in _ler(ROTEIROS, {"roteiros": []})["roteiros"] if r.get("stage") == "done"}
    itens134 = {(i["grupo"], i["criador"], i["tema"]): i for i in _ler(ITENS134, [])
                if int(i["amostra"]) == 1 and i["grupo"] in ("A1", "A2", "A3")}
    nota144 = {k: v.get("nota_geral") for k, v in _ler(JUIZ144, {}).get("julgamentos", {}).items()}
    salvo = _ler(SAIDA, {})
    est = salvo.get("julgamentos", {})

    def gravar():
        _gravar(SAIDA, {"criterio": __doc__, "modelo": MODELO, "n_refs_r1": N_REFS_R1, "n_refs_r2": N_REFS_R2,
                        "cego": True, "sistema_r1": SIS_R1,
                        "validacao_videos": [{k: v[k] for k in ("id", "criador", "video")} for v in val],
                        "referencias_r1": nomes_r1, "julgamentos": est,
                        "resumo": resumo(est, sub, val, regua_val, itens134, nota144)})

    if a.resumo:
        gravar()
        print(json.dumps(_ler(SAIDA, {})["resumo"], ensure_ascii=False, indent=1))
        return 0

    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m98.GASTO = GASTO  # custo de tabela num arquivo deste script
    m98.VAZIA.mkdir(exist_ok=True)
    arq_r1 = m98.VAZIA / "sis_145_r1.txt"
    arq_r1.write_text(SIS_R1, encoding="utf-8")
    sis_r2 = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    arq_r2 = m98.VAZIA / "sis_145_r2_12refs.txt"
    arq_r2.write_text(sis_r2, encoding="utf-8")
    s144 = m98.VAZIA / "sis_144_12refs.txt"
    if s144.exists():
        assert s144.read_text(encoding="utf-8") == sis_r2, "sistema de R2 diferente do juiz do item 8"
    limite = threading.Event()
    contador = [0]

    def rodar(tarefas):
        if a.max:
            tarefas = tarefas[:max(0, a.max - contador[0])]

        def um(t):
            chave, sis, usr, rot = t
            if limite.is_set():
                return
            for _ in range(3):
                try:
                    d = m98.sonnet(sis, usr)
                    reg = {**d, "cego": True, "quando": dt.datetime.now().isoformat(timespec="seconds")}
                    if rot is not None:
                        letras = _ranking(d)
                        reg.update(ranking=letras, rotulos=rot, ranking_criadores=[rot[L] for L in letras])
                    with _trava:
                        est[chave] = reg
                        contador[0] += 1
                        if len(est) % 20 == 0:
                            gravar()
                    return
                except Exception as e:
                    if "limit" in str(e).lower():
                        limite.set()
                        print(f"  LIMITE DE USO: {str(e)[:160]}", flush=True)
                        return
                    print(f"  erro em {chave}: {str(e)[:120]}", flush=True)
            print(f"  FALHOU {chave}", flush=True)

        with ThreadPoolExecutor(4) as ex:
            list(ex.map(um, tarefas))
        with _trava:
            gravar()

    # etapa 1: validação + repetição
    t = []
    for v in val:
        for pref in ("val|", "valrep|"):
            if pref + v["id"] not in est:
                usr, rot = pedido_r1(pref + v["id"], v["texto"], refs)
                t.append((pref + v["id"], arq_r1, usr, rot))
    print(f"validação: {len(t)} chamadas | {len(est)} já gravadas", flush=True)
    rodar(t)
    rs = _ler(SAIDA, {})["resumo"]["V_validacao"]
    print(f"  R1 em vídeo real: {rs.get('r1')} | régua: {rs.get('regua_deixa_um_de_fora')} | "
          f"repetição: {rs.get('repeticao')} | V2 passa: {rs.get('veredito_V2_passa')}", flush=True)
    if limite.is_set() or "veredito_V2_passa" not in rs:
        print("parou antes de fechar a validação", flush=True)
        return 0

    # etapa 2: R1 nos 126 roteiros (só se V2 passar)
    if rs["veredito_V2_passa"]:
        t = []
        for s in sub:
            k = "r1|" + s["id"]
            if k not in est:
                usr, rot = pedido_r1(k, textos[s["id"]], refs)
                t.append((k, arq_r1, usr, rot))
        print(f"R1 nos roteiros: {len(t)} chamadas", flush=True)
        rodar(t)
    else:
        print("R1 não passou na validação: não roda nos roteiros", flush=True)
    if limite.is_set():
        print("parou no limite de uso", flush=True)
        return 0

    # etapa 3: R2 em 42 roteiros (o juiz atual aplicado aos outros 6 criadores)
    if not a.sem_r2:
        t = []
        for s in sub:
            if s["arq"] in ("A1", "A3") and s["tema_id"] in TEMAS_R2:
                assert isinstance(nota144.get("reteste|" + s["id"]), (int, float)), s["id"]
                for c in SETE:
                    k = f"r2|{s['id']}|{c}"
                    if c != s["criador"] and k not in est:
                        t.append((k, arq_r2, m98._prompt("Criador X", refs[c][:N_REFS_R2], "sem", textos[s["id"]]), None))
        print(f"R2: {len(t)} chamadas", flush=True)
        rodar(t)
    print(f"fim: {len(est)} julgamentos gravados" + (" (parou no limite de uso)" if limite.is_set() else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
