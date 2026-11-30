"""Roteiro e vídeo original no mesmo tema (pré-registro: reunioesAcompanhamentoTCC/16_Novembro/pre-registro-tema-real.md).

Etapas:
  --pesquisa   pesquisa de cada um dos 30 temas (uma vez, pelo pesquisador da A3, como na rodada)  -> dados/163_pesquisa_pt.json
  --checar     controle de vazamento da pesquisa: links (YouTube, canal do criador, transcrição) e contenção do relatório
               na transcrição do vídeo original (impressões digitais de 5 palavras, w=4); lista o que precisa ser refeito
  --gerar      A1, A2 e A3 da rodada, 5 amostras, cada tema só para o criador do vídeo -> dados/163_roteiros_a{n}_pt.json
Usa as funções do 101 sem mudar o desenho (gerador, prompt p12, temperatura 0,7), na DeepInfra.

Uso (WSL, venv do projeto, a partir de implementacao/):
  OPENROUTER_PROVEDOR=deepinfra/fp8 GERADOR=deepseek/deepseek-v4.1-flash PROMPT_VERSAO=p12 GEN_TEMPERATURE=0.7 \
  OUTPUT_LANGUAGE=pt LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false .venv/bin/python experimentos/163_tema_real.py --pesquisa
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
import types

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
RAIZ = EXP.parent
sys.path.insert(0, str(RAIZ))
TEMAS_ARQ = DD / "163_temas_reais.json"
PESQ = DD / "163_pesquisa_pt.json"
CHECAGEM = DD / "163_checagem_pesquisa_pt.json"
AMOSTRAS = (1, 2, 3, 4, 5)
CANAL = {"CienciaTodoDia": ["cienciatododia", "pedro loos"], "VoceSabia": ["vocesabia", "voce sabia", "lucas viana"],
         "ManualDoMundo": ["manualdomundo", "manual do mundo", "iberê", "ibere"], "Nerdologia": ["nerdologia"],
         "DrauzioVarella": ["drauziovarella", "drauzio"], "PauloJubilut": ["paulojubilut", "jubilut", "aprova total", "biologia total"]}


def _mod(nome, arquivo):
    sp = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def ler(p, padrao=None):
    p = pathlib.Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def temas():
    T = ler(TEMAS_ARQ)
    return {vid: (tema, c) for c, d in T.items() for vid, tema in d.items()}


def m101_preparado():
    sys.argv = [sys.argv[0]]
    m = _mod("m101", "101_rodada_final.py")
    TT = temas()
    m.TEMAS = {vid: (tema, []) for vid, (tema, c) in TT.items()}
    m.PESQUISA = PESQ
    m.GASTO = DD / "gasto_163.json"
    m.PARES = {(c, vid) for vid, (tema, c) in TT.items()}
    return m


def funcoes_138():
    arq = EXP / "138_plagio_winnowing.py"
    arvore = ast.parse(arq.read_text(encoding="utf-8"))
    quero = {"h64", "kgramas", "winnow"}
    corpo = [n for n in arvore.body if (isinstance(n, ast.FunctionDef) and n.name in quero)
             or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "PRINCIPAL" for t in n.targets))]
    mod = types.ModuleType("m138")
    mod.__dict__["hashlib"] = hashlib
    exec(compile(ast.Module(body=corpo, type_ignores=[]), str(arq), "exec"), mod.__dict__)
    return mod


def checar():
    m138 = funcoes_138()
    m51 = _mod("m51", "51_regua_completa_e_dele.py")
    UNI, K, W = m138.PRINCIPAL
    n1 = ler(RAIZ / "corpus" / "pt" / "n1.json")
    pesq = ler(PESQ, {})
    TT = temas()
    out, refazer = {}, []
    for vid, (tema, c) in TT.items():
        if vid not in pesq:
            refazer.append((vid, "sem pesquisa"))
            continue
        v = [x for x in n1[c] if vid in x["video"]][0]
        fp_v = set(m138.winnow(m138.kgramas(m51._norm(v["transcription"]), UNI, K), W))
        fp_p = m138.winnow(m138.kgramas(m51._norm(pesq[vid]["pesquisa"]), UNI, K), W)
        cont = 100 * len(set(fp_p) & fp_v) / max(1, len(fp_p))
        links = " ".join(str(x) for x in (pesq[vid].get("fontes") or [])) + " " + pesq[vid]["pesquisa"]
        suspeitos = sorted(set(re.findall(r"https?://[^\s)\]]+", links)))
        # 17/11: link liberado à mão, conferido: transcrição das fitas de Nixon (1972), sem relação com o criador;
        # caiu no filtro só pela palavra 'transcript'. Contenção do tema: 0,04%.
        LIBERADOS = {"https://docest.com/doc/108179/primary-source-14-transcript-of-white-house-tapes-june-23-1972"}
        suspeitos = [u for u in suspeitos if u.rstrip("'\".,;") not in LIBERADOS]
        # tema de Watergate: "transcript" nos links são as fitas de Nixon; nesse tema só youtube/canal contam
        if vid == "<id omitido>":
            suspeitos = [u for u in suspeitos if re.search(r"youtube\.com|youtu\.be", u, re.I) or any(k.replace(" ", "") in u.lower() for k in CANAL[c])]
        # encyclopedia.com tem a seção "encyclopedias-almanacs-transcripts-and-maps" no caminho de todo verbete
        suspeitos = [u.replace("almanacs-transcripts-and-maps", "almanacs-and-maps") if "encyclopedia.com" in u else u for u in suspeitos]
        ruins = [u for u in suspeitos if re.search(r"youtube\.com|youtu\.be|transcri|legenda|subtitle|caption", u, re.I)
                 or any(k.replace(" ", "") in u.lower() for k in CANAL[c])]
        out[vid] = {"criador": c, "tema": tema, "contencao_pct": round(cont, 3), "links_suspeitos": ruins,
                    "alertas": pesq[vid].get("alertas"), "n_links": len(suspeitos)}
        if ruins or cont > 2.0:
            refazer.append((vid, f"contenção {cont:.2f}% ; links {ruins}"))
    CHECAGEM.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"temas checados: {len(out)} | contenção máxima: {max((o['contencao_pct'] for o in out.values()), default=0):.2f}%")
    print("A REFAZER:" if refazer else "nenhum tema a refazer", refazer)
    return refazer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pesquisa", action="store_true")
    ap.add_argument("--checar", action="store_true")
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--amostras", type=int, nargs="+", default=list(AMOSTRAS))
    a = ap.parse_args()
    if a.pesquisa:
        m = m101_preparado()
        m.pesquisa()
    if a.checar:
        if checar():
            return 1
    if a.gerar:
        if checar():
            print("pesquisa com vazamento: não gero")
            return 1
        for n in a.amostras:
            for arq in ("A1", "A2", "A3"):
                m = m101_preparado()
                m.CONDICAO, m.AMOSTRA = "tema_real", n
                m.ROTEIROS = DD / f"163_roteiros_a{n}_pt.json"
                m.gerar(arq, 2.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
