"""Gerar só com a estrutura do criador e avaliar só pela estrutura (21/10, item 17, testes P14 e P17).

Reunião de 19/10 e mensagem do coorientador de 20/10: "só passar a estrutura permite que o modelo consiga gerar um
texto nessa mesma estrutura mas sem copiar textos" e "remover a avaliação do texto, apenas comparar a estrutura".

P17 (sem custo)  parecença de estrutura nos vídeos reais. Cosseno entre o perfil de estrutura de um vídeo (proporção
                 das 6 funções e dos 10 recursos da taxonomia, anotados pelo luna, maioria das 3 passadas) e o perfil
                 médio de cada criador (sem o próprio vídeo). Pergunta: a parecença ao próprio criador é maior que a
                 parecença aos outros? Se as duas forem altas e parecidas, um número como "84% de similaridade
                 estrutural" não diz que o roteiro tem o estilo daquele criador; diz que tem a forma de vídeo curto.
P14 (com custo)  a A1 nos temas de teste em três versões do que ela recebe sobre o criador, o resto igual (p12,
                 temperatura 0,7, raciocínio normal):
                   a1_base            as 12 transcrições, como hoje
                   a1_estrutura       só a estrutura de cada um dos 12 vídeos: sequência das funções, contagem dos
                                      recursos, número de palavras e de frases; nenhuma palavra do criador. As
                                      definições da taxonomia vão junto, sem os exemplos (que são falas de criadores)
                   a1_estrutura_texto as 12 transcrições com as tags da taxonomia em XML
                 Medidas: régua v2, traços nunca instruídos, forma, cópia literal (sequências de 5 palavras do roteiro
                 que estão nos 12 vídeos do criador) e, depois de o luna rotular os roteiros (OpenAI), a parecença de
                 estrutura ao próprio criador contra os outros.

Leitura conferida: só entram os 12 vídeos de cada criador da base atual (corpus/pt/transcriptions.json); o script 50
lia o corpus de antes da correção de 05/10.

Uso:
  ~/tcc-estilo/.venv/bin/python experimentos/106_so_estrutura.py --reais            (P17, sem custo)
  A1_EXEMPLOS=estrutura|xml ... experimentos/102_temas_de_teste.py --gerar --arq A1 --condicao a1_...
  ... experimentos/47_anotar_oratoria.py --fonte temas_teste --passadas 3 --teto ...
  ~/tcc-estilo/.venv/bin/python experimentos/106_so_estrutura.py --roteiros         (P14, estrutura e cópia)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import sys
from collections import Counter
from functools import lru_cache

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
ANOT = DADOS / "oratoria_coorientador_pt.json"
SAIDA = DADOS / "so_estrutura_pt.json"
CONDS_A1 = ("a1_base", "a1_estrutura", "a1_estrutura_texto")


def _tx():
    s = importlib.util.spec_from_file_location("taxonomia_shorts", RAIZ.parent / "coorientador" / "codigo" / "taxonomia_shorts.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _corpus_atual() -> dict[str, list[str]]:
    d = json.loads((RAIZ / "corpus" / "pt" / "transcriptions.json").read_text(encoding="utf-8"))
    return {c: [v["video"] for v in vs] for c, vs in d.items()}


def _maioria(passadas, chave):
    out = []
    for votos in zip(*[p[chave] for p in passadas[:3]]):
        c = Counter(votos).most_common()
        topo = [r for r, n in c if n == c[0][1]]
        out.append(votos[0] if votos[0] in topo else topo[0])
    return out


# --------------------------------------------------------------- exemplos da A1 ---
def nota_estrutura() -> str:
    tx = _tx()
    macro = "; ".join(f"{k} ({v['definicao']})" for k, v in tx.MACRO.items())
    micro = "; ".join(f"{k} ({v['definicao']})" for k, v in tx.MICRO.items())
    return ("Em vez das transcrições, você recebe a ESTRUTURA de cada vídeo do criador, sem nenhuma palavra dele: a "
            "sequência das funções das frases e quantas vezes cada recurso de oratória aparece. Funções: " + macro +
            ". Recursos: " + micro + ". Escreva um roteiro novo que siga essa estrutura e esses recursos, com as suas "
            "palavras. O roteiro sai em texto corrido, sem nenhuma tag nem nome de função.\n\n")


def _compacta(seq):
    out = []
    for x in seq:
        if out and out[-1][0] == x:
            out[-1][1] += 1
        else:
            out.append([x, 1])
    return " → ".join(f"{x} ×{n}" if n > 1 else x for x, n in out)


NOTA_MASCARA = ("Nas transcrições abaixo, as palavras de assunto foram trocadas por … (só ficaram as palavras mais "
                "comuns da fala). Use-as só para pegar o jeito de falar do criador: ritmo, ligações, expressões, como "
                "abre e fecha. O conteúdo vem do tema. O roteiro sai completo, sem nenhum …\n\n")
NOTA_TRECHOS = ("Em vez das transcrições inteiras, você recebe, de cada vídeo do criador, a estrutura e só as frases "
                "de abertura e de fechamento, nas palavras dele. Use-as para pegar como ele abre, conduz e fecha; "
                "escreva o resto com as suas palavras.\n\n")


@lru_cache(maxsize=1)
def vocabulario_comum(n: int = 300) -> frozenset:
    """As n palavras mais frequentes dos 84 vídeos de exemplo (sobretudo palavras de ligação e da fala)."""
    d = json.loads((RAIZ / "corpus" / "pt" / "transcriptions.json").read_text(encoding="utf-8"))
    cont = Counter(w for vs in d.values() for v in vs for w in _norm(v["transcription"]))
    return frozenset(w for w, _ in cont.most_common(n))


def mascarar(texto: str) -> str:
    """Troca por … toda palavra fora das 300 mais comuns do corpus; pontuação e palavras comuns ficam."""
    voc = vocabulario_comum()
    def troca(m):
        w = m.group(0)
        return w if (_norm(w) and _norm(w)[0] in voc) else "…"
    out = re.sub(r"[\wÀ-ÿ]+", troca, texto)
    return re.sub(r"…(\s*…)+", "…", out)


def molde_estrutura(criador: str, chave: str) -> str:
    """A3_MOLDE=1: a sequência de funções de um vídeo real do criador, escolhido pelo tema (sempre o mesmo)."""
    import zlib
    anot = json.loads(ANOT.read_text(encoding="utf-8"))["reais"]
    videos = _corpus_atual()[criador]
    r = anot[f"{criador}|corpus|{videos[zlib.crc32(chave.encode()) % len(videos)]}"]
    macro = [x for x in _maioria(r["passadas"], "macro") if x != "O"]
    return (f"MOLDE DE ESTRUTURA (de um vídeo real de {criador}, sem as palavras dele): {_compacta(macro)}. "
            f"Siga essa ordem de funções no roteiro (gancho = abertura que prende; contexto = cenário; desenvolvimento "
            f"= explicação; virada = revelação; arremate = fechamento; cta = pedido de interação), sem escrever o nome "
            f"das funções.")


def exemplos_a1(criador: str, modo: str) -> tuple[list[str] | None, str]:
    """Os 12 exemplos da A1 em outra forma (A1_EXEMPLOS=estrutura|xml|mascarado|trechos); (None, "") = como sempre."""
    if modo == "mascarado":
        d = json.loads((RAIZ / "corpus" / "pt" / "transcriptions.json").read_text(encoding="utf-8"))
        return [mascarar(v["transcription"]) for v in d[criador]], NOTA_MASCARA
    if modo not in ("estrutura", "xml", "trechos"):
        return None, ""
    anot = json.loads(ANOT.read_text(encoding="utf-8"))["reais"]
    videos = _corpus_atual()[criador]
    regs = [anot[f"{criador}|corpus|{v}"] for v in videos]  # KeyError = vídeo da base sem anotação: para
    if modo == "xml":
        s = importlib.util.spec_from_file_location("m50", AQUI / "50_a1_exemplos_xml.py")
        m50 = importlib.util.module_from_spec(s)
        s.loader.exec_module(m50)
        return [m50.render(r, True) for r in regs], m50.NOTA_XML
    if modo == "trechos":
        out = []
        for r in regs:
            mac = _maioria(r["passadas"], "macro")
            fr = r["frases"]
            ab = [fr[i] for i in range(min(len(fr), len(mac))) if mac[i] == "gancho"][:2] or fr[:1]
            fe = [fr[i] for i in range(min(len(fr), len(mac))) if mac[i] in ("arremate", "cta")][-2:] or fr[-1:]
            seq = _compacta([x for x in mac if x != "O"])
            out.append(f"Estrutura: {seq}\nAbertura: {' '.join(ab)}\nFechamento: {' '.join(fe)}")
        return out, NOTA_TRECHOS
    out = []
    for r in regs:
        macro = [x for x in _maioria(r["passadas"], "macro") if x != "O"]
        micro = Counter(x for x in _maioria(r["passadas"], "micro") if x != "O")
        rec = ", ".join(f"{k} {n}" for k, n in micro.most_common()) or "nenhum"
        out.append(f"({len(r['palavras'])} palavras, {len(r['frases'])} frases)\nSequência das funções: {_compacta(macro)}\n"
                   f"Recursos de oratória (quantas palavras marcadas): {rec}")
    return out, nota_estrutura()


# ---------------------------------------------------------------- perfis ---
def _perfil(micro, macro):
    import numpy as np
    s = importlib.util.spec_from_file_location("m48", AQUI / "48_analisar_oratoria.py")
    if "m48" not in sys.modules:
        m = importlib.util.module_from_spec(s)
        sys.modules["m48"] = m
        s.loader.exec_module(m)
    m48 = sys.modules["m48"]
    return np.asarray(m48.vetor(m48.perfil(micro, macro)), float)


def _cos(a, b):
    import numpy as np
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def perfis_reais():
    """Vetor de cada vídeo real da base atual (maioria das passadas): {chave: (criador, vetor)}."""
    todas = json.loads(ANOT.read_text(encoding="utf-8"))
    base = {}
    for arq in ("transcriptions.json", "holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8")).items():
            for v in vs:
                base[v["video"]] = c
    out = {}
    for fonte in ("reais", "reserva3"):
        for k, r in todas.get(fonte, {}).items():
            c, _, video = k.split("|")
            if base.get(video) == c and r.get("passadas"):
                out[k] = (c, _perfil(_maioria(r["passadas"], "micro"), _maioria(r["passadas"], "macro")))
    return out


def parecenca(v, perfis, criador, excluir=None):
    import numpy as np
    cen = {c: np.mean([x for k, (cc, x) in perfis.items() if cc == c and k != excluir], axis=0)
           for c in sorted({cc for cc, _ in perfis.values()})}
    sims = {c: _cos(v, m) for c, m in cen.items()}
    outros = [s for c, s in sims.items() if c != criador]
    return {"proprio": sims[criador], "outros_media": float(np.mean(outros)), "outro_maximo": max(outros),
            "proprio_e_o_mais_parecido": sims[criador] >= max(outros)}


def _resumo(lista):
    import numpy as np
    return {"n": len(lista), "parecenca_ao_proprio_pct": round(100 * float(np.mean([x["proprio"] for x in lista])), 1),
            "parecenca_aos_outros_pct": round(100 * float(np.mean([x["outros_media"] for x in lista])), 1),
            "diferenca_pontos": round(100 * float(np.mean([x["proprio"] - x["outros_media"] for x in lista])), 1),
            "proprio_e_o_mais_parecido_pct": round(100 * float(np.mean([x["proprio_e_o_mais_parecido"] for x in lista])), 1)}


def reais() -> dict:
    perfis = perfis_reais()
    res = [parecenca(v, perfis, c, excluir=k) for k, (c, v) in perfis.items()]
    por = {}
    for (k, (c, _)), r in zip(perfis.items(), res):
        por.setdefault(c, []).append(r)
    out = {"todos": _resumo(res), "por_criador": {c: _resumo(v) for c, v in sorted(por.items())}, "acaso_mais_parecido_pct": round(100 / 7, 1)}
    print("P17, vídeos reais (perfil de cada criador sem o próprio vídeo):", json.dumps(out["todos"], ensure_ascii=False))
    for c, v in out["por_criador"].items():
        print(f"  {c:16s} {v}")
    return out


# --------------------------------------------------------------- roteiros ---
def _ng(ws, n=5):
    return {tuple(ws[i:i + n]) for i in range(len(ws) - n + 1)}


def _norm(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return re.findall(r"[a-z0-9]+", t)


def roteiros(conds) -> dict:
    perfis = perfis_reais()
    transc = json.loads((RAIZ / "corpus" / "pt" / "transcriptions.json").read_text(encoding="utf-8"))
    ex5 = {c: set().union(*(_ng(_norm(v["transcription"])) for v in vs)) for c, vs in transc.items()}
    anot = json.loads(ANOT.read_text(encoding="utf-8")).get("temas_teste", {})
    out = {}
    for cond in conds:
        arq = DADOS / f"temas_teste_roteiros_{cond}_pt.json"
        if not arq.exists():
            continue
        rs = [r for r in json.loads(arq.read_text(encoding="utf-8"))["roteiros"] if r.get("stage") == "done"]
        copias = [len(_ng(_norm(r["roteiro"])) & ex5[r["criador"]]) / max(len(_ng(_norm(r["roteiro"]))), 1) for r in rs]
        estr = []
        for r in rs:
            a = anot.get(f"{cond}|{r['criador']}|{r['tema_id']}")
            if a and a.get("passadas"):
                v = _perfil(_maioria(a["passadas"], "micro"), _maioria(a["passadas"], "macro"))
                estr.append(parecenca(v, perfis, r["criador"]))
        out[cond] = {"n": len(rs), "copia_5gramas_pct": round(100 * sum(copias) / max(len(copias), 1), 2),
                     "palavras_mediana": sorted(len(r["roteiro"].split()) for r in rs)[len(rs) // 2] if rs else None,
                     "estrutura": _resumo(estr) if estr else None}
        print(f"  {cond:22s} {json.dumps(out[cond], ensure_ascii=False)}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reais", action="store_true")
    ap.add_argument("--roteiros", action="store_true")
    ap.add_argument("--mostrar", help="mostra os exemplos de um criador: CRIADOR:estrutura|xml")
    a = ap.parse_args()
    res = json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {}
    if a.mostrar:
        c, m = a.mostrar.split(":")
        exs, nota = exemplos_a1(c, m)
        print(nota + "\n\n".join(exs[:2]))
        return 0
    if a.reais:
        res["P17_reais"] = reais()
    if a.roteiros:
        res["P14_roteiros"] = roteiros(list(CONDS_A1) + ["ficha", "a1_mascarado", "a1_trechos", "a1_0", "a1_1", "a1_3", "a1_3_sorteado", "ficha_molde", "a1_xml", "a1_xml_forte", "ficha_xml", "ficha_xml_forte", "ficha_xml_ficha", "a2_base", "a2_xml", "ficha_xml_gancho", "a2_xml_gancho"])
    SAIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
