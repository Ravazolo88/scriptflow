"""Padroniza o corpus num caminho só até o Whisper: mp3 mono de 16 kHz (03/11, depois do P52). Sem API.

Os 75 vídeos de transcriptions.json e holdout.json que foram ao Whisper em m4a (coleta original) recebem a
transcrição feita pelo caminho mp3 no script 128 (dados/128_retranscricao_mp3_pt.json), o mesmo das trocas de 05/10
e das reservas. O P52 mostrou que o formato não muda a transcrição (mesmo vídeo: frases iguais, palavras 99,4%
iguais); a troca deixa a base inteira com um caminho só. Antes de gravar, copia os dois arquivos para
corpus/pt/_antes_0311/. Cada entrada trocada ganha "audio_whisper": "mp3 mono 16 kHz"; as que já vinham por esse
caminho também, para o campo existir em toda a base.

Uso: python experimentos/129_padronizar_corpus_mp3.py
"""
from __future__ import annotations

import json
import pathlib
import shutil
import sys

AQUI = pathlib.Path(__file__).resolve().parent
PT = AQUI.parent / "corpus" / "pt"
NOVO = json.loads((AQUI / "dados" / "128_retranscricao_mp3_pt.json").read_text(encoding="utf-8"))


def main() -> int:
    copia = PT / "_antes_0311"
    copia.mkdir(exist_ok=True)
    trocados = 0
    for arq in ("transcriptions", "holdout", "reserva2", "reserva3"):
        p = PT / f"{arq}.json"
        if arq in ("transcriptions", "holdout") and not (copia / p.name).exists():
            shutil.copy2(p, copia / p.name)
        d = json.loads(p.read_text(encoding="utf-8"))
        for c, vs in d.items():
            for v in vs:
                k = f"{c}|{arq}|{v['video']}"
                if k in NOVO:
                    v["transcription"], v["segments"] = NOVO[k]["transcription"], NOVO[k]["segments"]
                    trocados += 1
                v["audio_whisper"] = "mp3 mono 16 kHz"
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{trocados} transcrições trocadas; cópia dos arquivos anteriores em {copia}")
    return 0 if trocados == len(NOVO) else 1


if __name__ == "__main__":
    sys.exit(main())
