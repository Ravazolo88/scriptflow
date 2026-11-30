"""177c (C12): faixa de palavras que o código põe no pedido a cada criador (core.prompting.tamanho_criador, calculada sobre
core.corpus.transcripts, as 12 lidas), vídeos acima de 450 palavras (teto da guarda de saída, core.guardrails) por
criador e roteiros da rodada que bateram no teto (ou no piso). SEM API.
Uso (WSL): .venv/bin/python experimentos/177c_faixa_palavras.py"""
import glob, json, pathlib, statistics, sys, collections
EXP = pathlib.Path(__file__).resolve().parent; RAIZ = EXP.parent
import os; os.environ["OUTPUT_LANGUAGE"] = "pt"  # idioma da rodada final
sys.path.insert(0, str(RAIZ))
from core import corpus, guardrails, prompting
from core.guardrails import _words, SCRIPT_MAX_WORDS, SCRIPT_MIN_WORDS
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
out = {"teto": SCRIPT_MAX_WORDS, "piso": SCRIPT_MIN_WORDS, "criadores": {}, "roteiros": {}}
for c in SETE:
    ts = corpus.transcripts(c)
    n = sorted(len(t.split()) for t in ts)
    ng = [len(_words(t)) for t in ts]  # contagem pela regra da guarda (só letras)
    pedido = prompting.tamanho_criador(c)
    out["criadores"][c] = {"n_lidos": len(n), "palavras_split": n, "min": n[0], "mediana": statistics.median(n), "max": n[-1],
                           "texto_do_pedido": pedido, "lidos_acima_450_split": sum(x > 450 for x in n),
                           "lidos_acima_450_guarda": sum(x > 450 for x in ng), "max_guarda": max(ng)}
    print(c, len(n), "min", n[0], "med", statistics.median(n), "max", n[-1], "| >450:", sum(x > 450 for x in n), "|", pedido)
# todos os vídeos reais por criador (lidos, reservados, novos)
tot = collections.defaultdict(lambda: collections.defaultdict(list))
for arq, part in (("transcriptions.json", "lidos"), ("holdout.json", "reservados"), ("reserva2.json", "reservados"),
                  ("reserva3.json", "reservados"), ("n1.json", "novos")):
    for c, vs in json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8")).items():
        for v in vs:
            t = v["transcription"].strip()
            if t and c in SETE: tot[c][part].append(len(_words(t)))
out["todos_os_videos_reais_guarda"] = {c: {p: {"n": len(x), "acima_450": sum(i > 450 for i in x), "max": max(x), "mediana": statistics.median(x)}
                                           for p, x in tot[c].items()} for c in SETE}
for c in SETE: print(c, {p: (len(x), sum(i > 450 for i in x), max(x)) for p, x in tot[c].items()})
# roteiros
G = collections.defaultdict(lambda: {"n": 0, "acima": 0, "abaixo": 0, "max": 0, "min": 9999, "bloqueados": 0, "motivos": []})
for f in sorted(glob.glob(str(EXP / "dados" / "rodada_final_roteiros_*_pt.json"))):
    nome = pathlib.Path(f).name[len("rodada_final_roteiros_"):-len("_pt.json")]
    # arquivos da rodada: padrao/generico/sem_lista _a1..a10; os demais são testes adicionais
    if nome.endswith("_seco"): continue  # ensaio a seco (2 itens por condição), fora da rodada
    cond = nome.rsplit("_a", 1)[0]
    grupo = "rodada" if cond in ("padrao", "generico", "sem_lista") else "teste_extra:" + cond
    for r in json.loads(pathlib.Path(f).read_text(encoding="utf-8"))["roteiros"]:
        g = G[grupo]
        if r.get("stage") != "done":
            g["bloqueados"] += 1; g["motivos"].append([nome, r["arq"], r["criador"], r["tema_id"], r["roteiro"][:70]]); continue
        k = len(_words(r["roteiro"])); g["n"] += 1
        g["acima"] += k > SCRIPT_MAX_WORDS; g["abaixo"] += k < SCRIPT_MIN_WORDS; g["max"] = max(g["max"], k); g["min"] = min(g["min"], k)
out["roteiros"] = G
for k, v in G.items(): print(k, {a: b for a, b in v.items() if a != "motivos"}, v["motivos"])
(EXP / "dados" / "177c_faixa_palavras_pt.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
