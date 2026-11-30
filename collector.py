"""Coleta os vídeos curtos de cada criador a partir de listas de links.

Baixa apenas o áudio, que é tudo o que a transcrição precisa: um Short de um
minuto sai em torno de 1 MB em vez de 15 MB, e o download de dezenas de vídeos
deixa de ser um problema.

Estrutura das listas, um link por linha, linhas iniciadas por `#` ignoradas:

    sources/<criador>/corpus.txt     vídeos que ensinam o estilo ao agente
    sources/<criador>/holdout.txt    reserva que nenhum agente vê

Os dois arquivos existem separados de propósito. A reserva de holdout é o que
permite calcular o teto da similaridade de cosseno, medindo roteiros reais do
criador contra o corpus dele. Se essa divisão for feita depois da coleta, já não
vale: qualquer vídeo retirado do corpus a posteriori já terá influenciado os
roteiros gerados.

O download é idempotente (mantém um arquivo de controle por criador) e guarda os
metadados de cada vídeo em `.info.json`, que servem para descrever o corpus na
monografia: título, duração, data de publicação e canal.

    python collector.py                       # baixa tudo o que estiver em sources/
    python collector.py --creator nomedocriador
    python collector.py --list                # só mostra o que está planejado
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from core import corpus

_ROOT = Path(__file__).resolve().parent
SOURCES_DIR = _ROOT / "sources"
VIDEOS_DIR = _ROOT / "videos"
PARTITIONS = (corpus.CORPUS, corpus.HOLDOUT)


def read_links(path: Path) -> list[str]:
    """Links de um arquivo de lista, ignorando comentários e linhas vazias."""
    if not path.exists():
        return []
    linhas = []
    for linha in path.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#"):
            linhas.append(linha)
    return linhas


def plan(only_creator: str | None = None) -> dict[str, dict[str, list[str]]]:
    """Mapeia criador -> partição -> links declarados nas listas."""
    if not SOURCES_DIR.is_dir():
        return {}
    planejado = {}
    for creator_dir in sorted(SOURCES_DIR.iterdir()):
        if not creator_dir.is_dir():
            continue
        if only_creator and creator_dir.name != only_creator:
            continue
        por_particao = {
            p: read_links(creator_dir / f"{p}.txt") for p in PARTITIONS
        }
        planejado[creator_dir.name] = por_particao
    return planejado


AUDIO_EXT = (".m4a", ".webm", ".mp3", ".opus", ".ogg")


def _count_audio(directory: Path) -> int:
    return sum(1 for p in directory.glob("*") if p.suffix.lower() in AUDIO_EXT)


def download(creator: str, partition: str, links: list[str]) -> int:
    """Baixa o áudio dos links de uma partição. Devolve quantos foram baixados."""
    destino = VIDEOS_DIR / creator / partition
    destino.mkdir(parents=True, exist_ok=True)
    archive = destino / ".baixados.txt"
    antes = _count_audio(destino)

    cmd = [
        sys.executable, "-m", "yt_dlp",
        # Pega a faixa de áudio que o YouTube já serve pronta, em vez de baixar
        # vídeo e converter. Sem conversão, o FFmpeg deixa de ser necessário
        # para coletar; ele só entra se houver material antigo em vídeo.
        "--format", "bestaudio[ext=m4a]/bestaudio",
        "--download-archive", str(archive),   # não rebaixa o que já veio
        "--write-info-json",                  # metadados para descrever o corpus
        "--no-playlist",
        "--output", str(destino / "%(id)s.%(ext)s"),
        "--quiet", "--no-warnings", "--progress",
        *links,
    ]
    subprocess.run(cmd, check=False)
    return _count_audio(destino) - antes


def describe(creator: str) -> None:
    """Imprime o que foi coletado, lendo os metadados baixados."""
    for partition in PARTITIONS:
        destino = VIDEOS_DIR / creator / partition
        infos = sorted(destino.glob("*.info.json")) if destino.is_dir() else []
        if not infos:
            continue
        print(f"  {partition} ({len(infos)} vídeo[s])")
        for info_path in infos:
            try:
                info = json.loads(info_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            dur = info.get("duration") or 0
            titulo = (info.get("title") or "")[:58]
            print(f"    {dur:>4.0f}s  {info.get('upload_date', '········')}  {titulo}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Baixa o áudio dos vídeos listados em sources/.")
    ap.add_argument("--creator", default=None, help="processa só este criador")
    ap.add_argument("--list", action="store_true",
                    help="mostra o que está planejado, sem baixar nada")
    args = ap.parse_args()

    planejado = plan(args.creator)
    if not planejado:
        raise SystemExit(
            f"Nenhuma lista encontrada em {SOURCES_DIR}.\n"
            f"Crie sources/<criador>/corpus.txt e sources/<criador>/holdout.txt "
            f"com um link por linha."
        )

    for creator, por_particao in planejado.items():
        n_corpus = len(por_particao[corpus.CORPUS])
        n_holdout = len(por_particao[corpus.HOLDOUT])
        print(f"\n{creator}: {n_corpus} no corpus, {n_holdout} no holdout")
        if n_corpus == 0 and n_holdout == 0:
            print(f"  listas vazias — cole os links em sources/{creator}/")
            continue
        if n_holdout == 0:
            print("  aviso: sem holdout este criador não terá teto de "
                  "similaridade na avaliação")

        if args.list:
            continue

        for partition in PARTITIONS:
            links = por_particao[partition]
            if links:
                novos = download(creator, partition, links)
                print(f"  {partition}: {novos} novo(s) de {len(links)} link(s)")
        describe(creator)

    if not args.list:
        print("\nPróximo passo: python transcripter.py --language pt")


if __name__ == "__main__":
    main()
