"""Etapa offline: vídeos -> áudio -> Whisper -> corpus JSON.

Estrutura esperada em `videos/`:

    videos/<criador>/corpus/*.mp4     entram no corpus que os agentes leem
    videos/<criador>/holdout/*.mp4    reserva intocada (teto do cosseno)
    videos/<criador>/*.mp4            sem subpasta: tratados como corpus, com aviso

A reserva de holdout precisa ser decidida aqui, na coleta. Depois que um vídeo
entra no corpus, ele influencia todos os roteiros gerados, e retirá-lo mais
tarde não recupera a independência exigida pelo teto da similaridade.

Três diferenças em relação à primeira versão, todas por causa da migração para o
português:

  - o idioma vai explícito ao Whisper, o que melhora bastante a transcrição de
    fala rápida em português;
  - o resultado é gravado em `corpus/<idioma>/`, então o corpus em inglês do
    protótipo não é destruído quando o brasileiro for montado;
  - vídeo já transcrito é pulado, e não retranscrito — a execução é idempotente
    e não se paga duas vezes pelo mesmo áudio.

    python transcripter.py                 # idioma de core/config.py
    python transcripter.py --language pt
    python transcripter.py --language pt --creator nomedocriador --force
"""
import argparse
import os
import subprocess
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from core import corpus
from core.config import OUTPUT_LANGUAGE

load_dotenv()

MODEL = "whisper-large-v3"
_ROOT = Path(__file__).resolve().parent
_PARTITION_DIRS = {corpus.CORPUS: "corpus", corpus.HOLDOUT: "holdout"}

# O collector baixa só o áudio, então na maior parte dos casos não há vídeo para
# converter. Os formatos de vídeo continuam aceitos para o material antigo.
_AUDIO_EXT = {".m4a", ".mp3", ".wav", ".ogg", ".flac", ".webm"}
_VIDEO_EXT = {".mp4", ".mov", ".mkv"}


def _temp_mp3() -> str:
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        return tmp.name


def extract_audio(video_path: str, audio_path: str) -> None:
    """Extrai faixa de áudio mono 16 kHz — o formato que o Whisper espera."""
    cmd = [
        "ffmpeg", "-i", video_path,
        "-vn", "-acodec", "mp3",
        "-ar", "16000", "-ac", "1", audio_path, "-y",
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def transcribe_audio(audio_path: str, client: Groq, language: str) -> tuple[str, list]:
    """Transcreve um arquivo de áudio e devolve o texto e os segmentos.

    Pede `verbose_json` em vez de texto puro para trazer junto o instante de
    início e fim de cada trecho. São esses instantes que permitem depois montar
    a revisão em blocos de tempo, casando o que foi dito com quando foi dito;
    sem eles, a transcrição vira um bloco corrido impossível de conferir contra
    o vídeo.
    """
    with open(audio_path, "rb") as audio_file:
        resposta = client.audio.transcriptions.create(
            model=MODEL,
            file=audio_file,
            response_format="verbose_json",
            language=language,
        )
    texto = getattr(resposta, "text", "") or ""
    brutos = getattr(resposta, "segments", None) or []
    segmentos = [
        {
            "inicio_s": round(float(s.get("start", 0.0)), 2),
            "fim_s": round(float(s.get("end", 0.0)), 2),
            "texto": (s.get("text") or "").strip(),
        }
        for s in brutos
        if isinstance(s, dict)
    ]
    return texto, segmentos


def _media_files(directory: Path) -> list[Path]:
    """Arquivos de mídia de um diretório, um por vídeo, em ordem estável.

    O nome do arquivo é o identificador do vídeo, então o mesmo vídeo baixado em
    dois formatos (`.webm` e `.m4a`, por exemplo) apareceria duas vezes e seria
    transcrito duas vezes. Duplicata no corpus não é detalhe: ela dá peso dobrado
    ao vídeo entre os exemplos que ensinam o estilo e distorce a linha de base da
    similaridade. Aqui fica um arquivo por identificador, com preferência pela
    extensão que vier antes na ordem de `_PREFERENCIA`.
    """
    candidatos = [
        p for p in directory.glob("*")
        if p.suffix.lower() in (_AUDIO_EXT | _VIDEO_EXT)
    ]
    escolhido: dict[str, Path] = {}
    for p in sorted(candidatos):
        atual = escolhido.get(p.stem)
        if atual is None or _rank(p) < _rank(atual):
            escolhido[p.stem] = p
    return [escolhido[k] for k in sorted(escolhido)]


# Ordem de preferência quando o mesmo vídeo existe em mais de um formato.
_PREFERENCIA = (".m4a", ".mp3", ".wav", ".webm", ".ogg", ".flac", ".mp4", ".mov", ".mkv")


def _rank(path: Path) -> int:
    suf = path.suffix.lower()
    return _PREFERENCIA.index(suf) if suf in _PREFERENCIA else len(_PREFERENCIA)


def _videos_by_partition(creator_dir: Path) -> dict[str, list[Path]]:
    """Mapeia partição -> arquivos, aceitando também a estrutura antiga."""
    found = {}
    for partition, subdir in _PARTITION_DIRS.items():
        d = creator_dir / subdir
        if d.is_dir():
            found[partition] = _media_files(d)

    return found


def _legacy_files(creator_dir: Path) -> list[Path]:
    """Arquivos soltos na pasta do criador, fora de corpus/ e holdout/.

    É a estrutura antiga, do corpus em inglês do protótipo. Só é processada
    quando o criador é nomeado com --creator, para que uma rodada num idioma não
    saia varrendo o material do outro.
    """
    return _media_files(creator_dir)


def process_videos(language: str, only_creator: str | None = None,
                   force: bool = False, videos_dir: Path | None = None) -> None:
    videos_dir = videos_dir or (_ROOT / "videos")
    if not videos_dir.is_dir():
        raise SystemExit(f"Diretório de vídeos não encontrado: {videos_dir}")

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    # Carrega o que já existe: transcrever é a parte cara, não se refaz à toa.
    dados = {p: corpus.load(p, language) for p in _PARTITION_DIRS}
    novos = falhas = pulados = 0

    for creator_dir in sorted(videos_dir.iterdir()):
        if not creator_dir.is_dir() or creator_dir.name.startswith("__"):
            continue
        if only_creator and creator_dir.name != only_creator:
            continue

        por_particao = _videos_by_partition(creator_dir)
        if not por_particao:
            # Sem corpus/ nem holdout/: material da estrutura antiga. Entra só
            # se o criador tiver sido pedido explicitamente.
            soltos = _legacy_files(creator_dir)
            if not soltos:
                continue
            if not only_creator:
                print(f"\n{creator_dir.name}: {len(soltos)} arquivo(s) na "
                      f"estrutura antiga, ignorado (use --creator "
                      f"{creator_dir.name} para processar)")
                continue
            por_particao = {corpus.CORPUS: soltos}

        print(f"\n{creator_dir.name}")
        for partition, videos in por_particao.items():
            entradas = dados[partition].setdefault(creator_dir.name, [])
            # Compara pelo identificador do vídeo, não pelo nome do arquivo: o
            # mesmo vídeo rebaixado noutro formato não pode ser transcrito de novo.
            ja_feitos = {Path(e["video"]).stem for e in entradas}

            for video_file in videos:
                if video_file.stem in ja_feitos and not force:
                    pulados += 1
                    continue

                print(f"  [{partition}] {video_file.name}")
                # 03/11: todo arquivo, áudio ou vídeo, passa pelo FFmpeg e vai ao
                # Whisper como mp3 mono de 16 kHz, o mesmo caminho das trocas de
                # 05/10 e das reservas. Antes, o m4a do collector ia direto.
                audio_path = _temp_mp3()
                try:
                    extract_audio(str(video_file), audio_path)
                    texto, segmentos = transcribe_audio(audio_path, client, language)
                    entradas[:] = [
                        e for e in entradas
                        if Path(e["video"]).stem != video_file.stem
                    ]
                    entradas.append({
                        "video": video_file.name,
                        "transcription": texto,
                        "language": language,
                        "segments": segmentos,
                    })
                    novos += 1
                except Exception as e:
                    print(f"    erro: {e}")
                    falhas += 1
                finally:
                    if audio_path:
                        os.unlink(audio_path)

    for partition, conteudo in dados.items():
        # Criador sem nenhuma transcrição não entra no arquivo: entrada vazia
        # aparece na listagem de criadores e confunde o agente.
        conteudo = {k: v for k, v in conteudo.items() if v}
        if conteudo:
            print(f"\ngravado: {corpus.save(conteudo, partition, language)}")

    print(f"\n{novos} nova(s) transcrição(ões), {pulados} pulada(s), {falhas} falha(s)")
    resumo = corpus.summary(language)
    if resumo:
        print(f"\ncorpus '{language}':")
        for nome, contagem in resumo.items():
            print(f"  {nome:<24} corpus: {contagem[corpus.CORPUS]:>3}  "
                  f"holdout: {contagem[corpus.HOLDOUT]:>3}")
        sem_reserva = [n for n, c in resumo.items() if c[corpus.HOLDOUT] == 0]
        if sem_reserva:
            print("\n  aviso: sem holdout, estes criadores não terão teto de "
                  "similaridade na avaliação: " + ", ".join(sem_reserva))


def main() -> None:
    ap = argparse.ArgumentParser(description="Transcreve os vídeos para o corpus.")
    ap.add_argument("--language", default=OUTPUT_LANGUAGE,
                    help="idioma da transcrição (padrão: o de core/config.py)")
    ap.add_argument("--creator", default=None, help="processa só este criador")
    ap.add_argument("--force", action="store_true",
                    help="retranscreve vídeos que já estão no corpus")
    args = ap.parse_args()
    process_videos(args.language, args.creator, args.force)


if __name__ == "__main__":
    main()
