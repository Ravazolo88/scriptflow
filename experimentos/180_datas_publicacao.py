"""180 (C58/C69): completa as datas de publicação dos 104 vídeos sem data local (ver 177e) com yt-dlp (só metadados,
--skip-download) e o arquivo de cookies exportado pelo autor (o conteúdo do arquivo nunca é lido; só o caminho é passado).
Depois repete a análise do item 4: por criador, mediana de data de lidos × reservados.
Uso: python experimentos/180_datas_publicacao.py "<caminho dos cookies>" """
import datetime as dt, json, pathlib, statistics, subprocess, sys, time, collections
EXP = pathlib.Path(__file__).resolve().parent; DD = EXP / "dados"
COOK = sys.argv[1]
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
a = json.loads((DD / "177e_datas_videos_pt.json").read_text(encoding="utf-8"))
out_p = DD / "180_datas_publicacao_pt.json"
try: reg = json.loads(out_p.read_text(encoding="utf-8"))["videos"]
except Exception: reg = {}
for i, x in a["datas"].items():
    reg.setdefault(i, {"id": i, "criador": x["criador"], "grupo": x["parte"], "data": x["data"], "fonte": x["fonte"]})
# criador dos sem data: vem do corpus
import os
RAIZ = EXP.parent
PART = {"transcriptions": "lidos", "holdout": "reservados", "reserva2": "reservados", "reserva3": "reservados", "n1": "novos"}
vids = {}
for arq, part in PART.items():
    for c, vs in json.loads((RAIZ / "corpus" / "pt" / f"{arq}.json").read_text(encoding="utf-8")).items():
        for v in vs:
            if c in SETE: vids[os.path.splitext(v["video"])[0]] = (c, part)
falta = [i for i in vids if i not in reg or not reg[i].get("data")]
print("a obter:", len(falta))
for k, i in enumerate(falta):
    r = subprocess.run(["yt-dlp", "--cookies", COOK, "--skip-download", "--ignore-no-formats-error", "--no-warnings",
                        "--print", "%(id)s\t%(upload_date)s", f"https://www.youtube.com/watch?v={i}"], capture_output=True, text=True, encoding="utf-8")
    d = None
    for ln in r.stdout.splitlines():
        p = ln.split("\t")
        if len(p) == 2 and p[0] == i and p[1].isdigit() and len(p[1]) == 8: d = p[1]
    reg[i] = {"id": i, "criador": vids[i][0], "grupo": vids[i][1], "data": d, "fonte": "yt-dlp+cookies" if d else None}
    if not d: print("falhou", i, r.stderr.strip()[-150:])
    if k % 10 == 0: out_p.write_text(json.dumps({"videos": reg}, ensure_ascii=False, indent=1), encoding="utf-8")
    time.sleep(2 + (k % 3) * 0.5)
D = lambda s: dt.date(int(s[:4]), int(s[4:6]), int(s[6:]))
res = {}
for c in SETE:
    res[c] = {}
    for g in ("lidos", "reservados", "novos"):
        tot = [i for i in vids if vids[i] == (c, g)]
        ds = sorted(D(reg[i]["data"]) for i in tot if reg.get(i, {}).get("data"))
        res[c][g] = {"n": len(tot), "com_data": len(ds),
                     "mediana": str(dt.date.fromordinal(int(statistics.median(x.toordinal() for x in ds)))) if ds else None,
                     "min": str(ds[0]) if ds else None, "max": str(ds[-1]) if ds else None}
    r = res[c]
    if r["lidos"]["mediana"] and r["reservados"]["mediana"]:
        r["reservados_menos_lidos_dias"] = (dt.date.fromisoformat(r["reservados"]["mediana"]) - dt.date.fromisoformat(r["lidos"]["mediana"])).days
    print(c, {g: (v["com_data"], v["n"], v["mediana"], v["min"], v["max"]) for g, v in r.items() if isinstance(v, dict)}, r.get("reservados_menos_lidos_dias"))
cob = {g: {"n": sum(1 for i in vids if vids[i][1] == g), "com_data": sum(1 for i in vids if vids[i][1] == g and reg.get(i, {}).get("data"))} for g in ("lidos", "reservados", "novos")}
print(cob)
out_p.write_text(json.dumps({"cobertura": cob, "por_criador": res, "videos": reg}, ensure_ascii=False, indent=1), encoding="utf-8")
