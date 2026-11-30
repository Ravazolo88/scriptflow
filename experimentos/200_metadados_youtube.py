"""Coleta metadados públicos do YouTube (visualizações, curtidas, comentários,
inscritos do canal, duração, data) de todos os vídeos listados em sources/.

Usa o yt-dlp sem baixar mídia e sem chave de API. Saída:
experimentos/dados/200_metadados_youtube.json (um registro por vídeo, com o
criador e o conjunto: corpus = lidos pelo gerador, holdout/reserva = reservados).
Os números são os do dia da coleta, não os do dia da seleção.

Uso: python 200_metadados_youtube.py
"""
import json, pathlib, re, subprocess, sys, datetime

AQUI = pathlib.Path(__file__).resolve().parent
SRC = AQUI.parent / "sources"
OUT = AQUI / "dados" / "200_metadados_youtube.json"
CAMPOS = ["id", "title", "channel", "channel_follower_count", "view_count", "like_count",
          "comment_count", "duration", "upload_date"]

itens = []
for pasta in sorted(p for p in SRC.iterdir() if p.is_dir()):
    for lista in sorted(pasta.glob("*.txt")):
        for linha in lista.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "youtu" in linha:
                itens.append((pasta.name, lista.stem, linha.split()[0]))

res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"videos": []}
feitos = {v["url"] for v in res["videos"] if "erro" not in v}
res["videos"] = [v for v in res["videos"] if v["url"] in feitos]
for i, (criador, conjunto, url) in enumerate(itens, 1):
    if url in feitos:
        continue
    r = subprocess.run([sys.executable, "-m", "yt_dlp", "-j", "--skip-download", "--no-warnings", url],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    reg = {"criador": criador, "conjunto": conjunto, "url": url}
    if r.returncode == 0:
        d = json.loads(r.stdout)
        reg.update({k: d.get(k) for k in CAMPOS})
    else:
        reg["erro"] = (r.stderr or "").strip()[-300:]
    res["videos"].append(reg)
    print(f"{i}/{len(itens)} {criador} {conjunto} {'ok' if 'erro' not in reg else 'ERRO'}", flush=True)
    res["coletado_em"] = datetime.date.today().isoformat()
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print("total", len(res["videos"]), "erros", sum("erro" in v for v in res["videos"]))
