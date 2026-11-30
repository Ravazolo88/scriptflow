"""N4 (pré-registro de 16/11; desvio-n2-provedor.md; pre-registro-n3.md, seção 4): sessão única do juiz.

O juiz é o mesmo da rodada final (101_rodada_final.juiz): Sonnet pelo `claude -p` isolado (98.sonnet), mesmo sistema,
12 vídeos de referência por criador (holdout + reserva2 + reserva3, os 12 primeiros), pedido cego ("Criador X"),
resposta "nota geral e depois justificativa". Nenhuma nota antiga é reaproveitada: todos os grupos são julgados de
novo, juntos, nesta sessão.

Blocos = amostras, na ordem 1, 2, 3, ..., 10. Em cada bloco, as 42 células (7 criadores x 6 temas) de cada grupo:
  sempre:            A1 (Morph), A1+P e A1-D (DeepInfra), A3 (Morph)
  só nos blocos 1-3: A3 sem pesquisa (147), A3+T e A3-D (N3, DeepInfra)
Ordem das chamadas embaralhada dentro do bloco com a semente 20261116. Um bloco só começa quando o anterior terminou e
todos os seus roteiros existem; um roteiro que falte para o bloco faz o script parar e avisar.
O script não imprime nenhuma nota (nada se olha antes do corte de 17/11, 12h): só contagens.

Uso (Windows, `claude` no PATH):  python experimentos/161_juiz_sessao_unica.py [--blocos 1 2 3]
Saída: dados/161_juiz_sessao_unica_pt.json  {"grupo|amostra|criador|tema": {"nota_geral", "justificativa", "ordem", ...}}
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

EXP = pathlib.Path(__file__).resolve().parent
DD = EXP / "dados"
RAIZ = EXP.parent
SAIDA = DD / "161_juiz_sessao_unica_pt.json"
SEMENTE = 20261116
_trava = threading.Lock()


def _mod(nome, arquivo):
    sp = importlib.util.spec_from_file_location(nome, EXP / arquivo)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def ler(p, padrao=None):
    p = pathlib.Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def gravar(d):
    tmp = SAIDA.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(SAIDA)


# grupo -> (arquivo da amostra n, arquitetura no registro)
FONTES = {
    "A1": (lambda n: DD / f"rodada_final_roteiros_padrao_a{n}_pt.json", "A1"),
    "A3": (lambda n: DD / f"rodada_final_roteiros_padrao_a{n}_pt.json", "A3"),
    "A1+P": (lambda n: DD / f"rodada_final_roteiros_com_pesquisa_a{n}_pt.json", "A1"),
    "A1-D": (lambda n: DD / f"rodada_final_roteiros_padrao_deepinfra_a{n}_pt.json", "A1"),
    "A3 sem pesquisa": (lambda n: DD / f"147_a3_sem_pesquisa_roteiros_a{n}_pt.json", "A3"),
    "A3+T": (lambda n: DD / f"rodada_final_roteiros_a3_transcricoes_a{n}_pt.json", "A3"),
    "A3-D": (lambda n: DD / f"rodada_final_roteiros_padrao_deepinfra_a{n}_pt.json", "A3"),
}
SEMPRE = ("A1", "A1+P", "A1-D", "A3")
SO_1A3 = ("A3 sem pesquisa", "A3+T", "A3-D")


def tarefas_do_bloco(n, m98, refs, nome):
    grupos = SEMPRE + (SO_1A3 if n <= 3 else ())
    out, faltam = [], []
    for g in grupos:
        f, arq = FONTES[g]
        rs = [r for r in (ler(f(n), {"roteiros": []}) or {"roteiros": []})["roteiros"]
              if r.get("arq") == arq and r.get("stage") == "done" and (r.get("roteiro") or "").strip()]
        if len(rs) < 42 and not (g == "A1" and len(rs) >= 41):  # a A1 da rodada tem 1 roteiro barrado (amostra 7)
            faltam.append(f"{g} a{n}: {len(rs)} de 42")
        for r in rs:
            k = f"{g}|{n}|{r['criador']}|{r['tema_id']}"
            out.append((k, m98._prompt(nome(r["criador"]), refs[r["criador"]], "sem", r["roteiro"])))
    random.Random(f"{SEMENTE}|{n}").shuffle(out)
    return out, faltam


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocos", type=int, nargs="+", default=list(range(1, 11)))
    a = ap.parse_args()
    sys.argv = [sys.argv[0]]
    m98 = _mod("m98", "98_divergencias_tags_voz.py")
    m101 = _mod("m101", "101_rodada_final.py")
    m98.VAZIA.mkdir(exist_ok=True)
    sis = m98.SIS_SIM + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'
    arq_sis = m98.VAZIA / "sis_161_sessao_unica.txt"
    arq_sis.write_text(sis, encoding="utf-8")
    refs = {}
    for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
        for c, vs in ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            refs.setdefault(c, []).extend({"sem": v["transcription"].strip()} for v in vs if v["transcription"].strip())
    refs = {c: v[:m101.N_REFS_JUIZ] for c, v in refs.items()}
    nome = lambda c: "Criador X"
    est = ler(SAIDA, {}) or {}
    limite = threading.Event()
    for n in a.blocos:
        tarefas, faltam = tarefas_do_bloco(n, m98, refs, nome)
        if faltam:
            print(f"bloco {n} PARADO: faltam roteiros ({'; '.join(faltam)})", flush=True)
            return 1
        pend = [(i, k, u) for i, (k, u) in enumerate(tarefas) if k not in est]
        print(f"bloco {n}: {len(tarefas)} chamadas, {len(pend)} pendentes ({time.strftime('%d/%m %H:%M')})", flush=True)

        def f(t):
            i, k, usr = t
            if limite.is_set():
                return
            for tent in range(3):
                try:
                    d = m98.sonnet(arq_sis, usr)
                    with _trava:
                        est[k] = {**(d if isinstance(d, dict) else {"bruto": d}), "ordem": i, "bloco": n,
                                  "hora": time.strftime("%Y-%m-%d %H:%M:%S")}
                        if len(est) % 20 == 0:
                            gravar(est)
                    return
                except Exception as e:
                    # 16/11: "delimiter" (erro de JSON) contém "limit"; só para em limite de uso de verdade
                    if re.search(r"(usage|rate|session|weekly)\s*limit|limit (reached|exceeded)|hit your limit", str(e), re.I):
                        limite.set()
                        print("LIMITE da conta:", str(e)[:160], flush=True)
                        return
                    time.sleep(5 * (tent + 1))
            print("falhou", k, flush=True)

        with ThreadPoolExecutor(6) as ex:
            list(ex.map(f, pend))
        gravar(est)
        feitos = sum(1 for k, _ in tarefas if k in est)
        print(f"bloco {n}: {feitos} de {len(tarefas)} julgados ({time.strftime('%d/%m %H:%M')})", flush=True)
        if limite.is_set() or feitos < len(tarefas):
            print("parado antes de completar o bloco; rode de novo para retomar", flush=True)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
