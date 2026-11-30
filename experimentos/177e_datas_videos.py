"""177e (C58/C69): datas de publicação dos vídeos da base (lidos, reservados, novos) a partir dos metadados locais:
videos/*/*/*.info.json (yt-dlp), dados/auditoria_metadados.json e dados/156_videos_novos_candidatos.json. SEM rede.
Os vídeos sem data local ficam listados; o yt-dlp (só metadados) foi tentado e o YouTube exigiu login (sem arquivo de cookies
em 04_Administrativo), então não foram completados.
Uso: python experimentos/177e_datas_videos.py"""
import collections, datetime as dt, glob, json, os, pathlib, statistics
EXP = pathlib.Path(__file__).resolve().parent; RAIZ = EXP.parent; DD = EXP / "dados"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
PART = {"transcriptions": "lidos", "holdout": "reservados", "reserva2": "reservados", "reserva3": "reservados", "n1": "novos"}
vids = {}
for arq, part in PART.items():
    for c, vs in json.loads((RAIZ / "corpus" / "pt" / f"{arq}.json").read_text(encoding="utf-8")).items():
        for v in vs:
            if c in SETE: vids[os.path.splitext(v["video"])[0]] = (c, part, arq)
datas, fonte = {}, {}
for p in glob.glob(str(RAIZ / "videos" / "*" / "*" / "*.info.json")):
    j = json.loads(pathlib.Path(p).read_text(encoding="utf-8")); i = os.path.basename(p)[:-10]
    if j.get("upload_date") and i not in datas: datas[i] = j["upload_date"]; fonte[i] = "info.json"
for k, v in json.loads((DD / "auditoria_metadados.json").read_text(encoding="utf-8")).items():
    if v.get("data") and k not in datas: datas[k] = v["data"]; fonte[k] = "auditoria_metadados.json"
for v in json.loads((DD / "156_videos_novos_candidatos.json").read_text(encoding="utf-8")).values():
    for x in v:
        if x["data"] and x["id"] not in datas: datas[x["id"]] = x["data"]; fonte[x["id"]] = "156_videos_novos_candidatos.json"
D = lambda s: dt.date(int(s[:4]), int(s[4:6]), int(s[6:]))
res = {"cobertura": {}, "por_criador": {}, "sem_data": {}}
for part in ("lidos", "reservados", "novos"):
    tot = [i for i, (c, p, a) in vids.items() if p == part]
    res["cobertura"][part] = {"n": len(tot), "com_data": sum(i in datas for i in tot)}
    res["sem_data"][part] = sorted(i for i in tot if i not in datas)
for c in SETE:
    res["por_criador"][c] = {}
    for part in ("lidos", "reservados", "novos"):
        ds = sorted(D(datas[i]) for i, (cc, p, a) in vids.items() if cc == c and p == part and i in datas)
        n = sum(1 for i, (cc, p, a) in vids.items() if cc == c and p == part)
        res["por_criador"][c][part] = {"n": n, "com_data": len(ds),
            "mediana": str(dt.date.fromordinal(int(statistics.median(x.toordinal() for x in ds)))) if ds else None,
            "min": str(ds[0]) if ds else None, "max": str(ds[-1]) if ds else None}
    pc = res["por_criador"][c]
    if pc["lidos"]["mediana"] and pc["reservados"]["mediana"]:
        pc["reservados_menos_lidos_dias"] = (dt.date.fromisoformat(pc["reservados"]["mediana"]) - dt.date.fromisoformat(pc["lidos"]["mediana"])).days
    print(c, {k: (v["com_data"], v["n"], v["mediana"], v["min"], v["max"]) for k, v in pc.items() if isinstance(v, dict)}, pc.get("reservados_menos_lidos_dias"))
print(res["cobertura"])
(DD / "177e_datas_videos_pt.json").write_text(json.dumps({**res, "datas": {i: {"data": datas[i], "criador": vids[i][0], "parte": vids[i][1], "fonte": fonte[i]} for i in datas if i in vids}}, ensure_ascii=False, indent=1), encoding="utf-8")
