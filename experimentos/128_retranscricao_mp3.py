"""T1 (03/11): os vídeos transcritos direto do m4a passam pelo mesmo caminho das trocas de 05/10 e das reservas.

Por que: a base mistura dois caminhos até o Whisper. Os vídeos da coleta original (collector.py + transcripter.py)
foram enviados em m4a; as trocas de 05/10 (campo "substitui", 65_substituir.py) e as reservas (59) foram
convertidas antes para mp3 mono de 16 kHz. Nos vídeos de hoje, o m4a dá frases mais longas em 6 dos 7 criadores
(17,6 contra 16,1 palavras por frase), e os 4 vídeos m4a do Drauzio erram todos na régua. Com os vídeos diferentes
nos dois formatos, não dá para separar formato de vídeo; aqui o MESMO vídeo é transcrito de novo pelo caminho mp3.

O que faz: para cada vídeo de transcriptions.json e holdout.json sem "substitui" (os que foram em m4a), converte
o m4a em mp3 mono de 16 kHz (mesmo comando do 65) e transcreve com o mesmo modelo e as mesmas opções
(transcripter.transcribe_audio: whisper-large-v3 pela Groq, verbose_json, idioma pt). Não mexe no corpus: grava em
dados/128_retranscricao_mp3_pt.json. Retoma de onde parou.

Uso (WSL, venv do projeto, .env carregado pelo transcripter):
  .venv/bin/python experimentos/128_retranscricao_mp3.py
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
SAIDA = AQUI / "dados" / "128_retranscricao_mp3_pt.json"
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
PASTA = {"transcriptions": "corpus", "holdout": "holdout"}
TETO_MIN = 120  # minutos de áudio; a Groq cobra cerca de US$ 0,111 por hora no whisper-large-v3


def main() -> int:
    sys.path.insert(0, str(RAIZ))
    import transcripter as tr
    from groq import Groq
    cli = Groq(api_key=os.getenv("GROQ_API_KEY"))
    out = json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {}
    minutos = sum(v.get("duracao_s", 0) for v in out.values()) / 60
    faltam = []
    for arq, pasta in PASTA.items():
        for c, vs in json.loads((RAIZ / "corpus" / "pt" / f"{arq}.json").read_text(encoding="utf-8")).items():
            for v in vs:
                if v.get("substitui"):
                    continue
                k = f"{c}|{arq}|{v['video']}"
                if k in out:
                    continue
                m4a = RAIZ / "videos" / c / pasta / v["video"]
                if not m4a.exists():
                    print("sem áudio:", k, flush=True)
                    continue
                faltam.append((k, m4a))
    print(f"{len(faltam)} vídeos a transcrever; {minutos:.1f} min já feitos", flush=True)
    for k, m4a in faltam:
        if minutos >= TETO_MIN:
            print("TETO de minutos atingido. Parando.", flush=True)
            break
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            mp3 = tmp.name
        subprocess.run([FFMPEG, "-i", str(m4a), "-vn", "-acodec", "mp3", "-ar", "16000", "-ac", "1", mp3, "-y"],
                       check=True, capture_output=True)
        texto, segs = tr.transcribe_audio(mp3, cli, "pt")
        os.unlink(mp3)
        dur = max((s["fim_s"] for s in segs), default=0.0)
        out[k] = {"transcription": texto.strip(), "segments": segs, "duracao_s": dur, "caminho": "mp3 mono 16 kHz"}
        minutos += dur / 60
        SAIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  {k}: {len(texto.split())} palavras, {dur:.0f} s", flush=True)
    print(f"fim: {len(out)} vídeos, {minutos:.1f} min de áudio (cerca de US$ {minutos / 60 * 0.111:.3f})", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
