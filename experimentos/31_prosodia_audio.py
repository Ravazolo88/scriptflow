"""Prosódia medida no ÁUDIO: entonação, ênfase e pausa acústica.

Pergunta: o que a voz gravada diz sobre o criador que o texto não diz, e vale
a pena colocar isso na taxonomia?

Até aqui o ritmo entrava de duas formas: contagem sobre o texto (15) e
carimbos de tempo da transcrição (12). Nenhuma das duas ouve a voz. Este
script lê o .m4a de cada vídeo com o Praat (parselmouth) e extrai:

  f0_mediana       altura típica da voz, em Hz. É fisiologia, identifica a
                   PESSOA, não o estilo; fica separado dos demais
  f0_amplitude     faixa de entonação, p90 − p10, em semitons relativos à
                   mediana do próprio vídeo (independe de a voz ser grave)
  f0_variacao      desvio-padrão da entonação, em semitons
  f0_movimento     quanto a entonação se move de um quadro para o seguinte
  pico_agudo       proporção do tempo vozeado acima de mediana + 4 semitons
  energia_variacao desvio-padrão da intensidade nos trechos vozeados, em dB
  enfase_prop      proporção das sílabas (picos de intensidade) que ficam
                   4 dB ou mais acima do pico típico do vídeo
  pausas_min       pausas acústicas (silêncio ≥ 200 ms) por minuto
  pausa_acustica   duração média dessas pausas
  vozeado_prop     proporção do vídeo com voz detectada

Controle de qualidade, não traço: harmonicidade (HNR). Música de fundo
baixa a HNR e contamina F0 e pausa; o valor por criador sai na tabela.

Testes, os mesmos das outras camadas:
  1. razão discriminativa por traço (desvio entre médias / desvio dentro)
  2. atribuição por centroide mais próximo, deixando um vídeo de fora,
     com e sem prosódia, em 7 criadores e em 5 do mesmo domínio
  3. quanto da prosódia o texto já carrega (maior correlação de cada traço
     de áudio com algum traço de ritmo textual)

Sem API, sem custo.

Uso:
    python 31_prosodia_audio.py            # extrai (cacheia) e testa
    python 31_prosodia_audio.py --refazer  # reextrai o áudio
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import statistics
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
SAIDA = DADOS / "prosodia_audio_pt.json"

ESTILO = ["f0_amplitude", "f0_variacao", "f0_movimento", "pico_agudo",
          "energia_variacao", "enfase_prop", "pausas_min", "pausa_acustica", "vozeado_prop"]
IDENTIDADE = ["f0_mediana"]
CADENCIA = ["velocidade", "pausa_media", "pausa_max", "pausa_pos", "silencio_prop",
            "unidade", "unidade_palavras", "variacao", "aceleracao", "densidade_inicio"]
DOMINIO = ["CienciaTodoDia", "ManualDoMundo", "VoceSabia", "Nerdologia", "AtilaIamarino"]


def _mod(nome: str, arquivo: str):
    spec = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def extrair(caminho: str, piso: float = 75, teto: float = 500) -> dict | None:
    import imageio_ffmpeg
    import parselmouth
    from scipy.signal import find_peaks

    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
                        "-i", caminho, "-ac", "1", "-ar", "16000", tmp.name], check=True)
        snd = parselmouth.Sound(tmp.name)

    passo = 0.01
    pitch = snd.to_pitch_ac(time_step=passo, pitch_floor=piso, pitch_ceiling=teto)
    f0 = pitch.selected_array["frequency"]
    tempos_f0 = pitch.xs()
    voz = f0 > 0
    if voz.sum() < 200:
        return None
    mediana = float(np.median(f0[voz]))
    st = np.full_like(f0, np.nan)
    st[voz] = 12 * np.log2(f0[voz] / mediana)
    sv = st[voz]
    delta = np.abs(np.diff(st))
    delta = delta[~np.isnan(delta)]

    inten = snd.to_intensity(time_step=passo)
    db = inten.values[0]
    tempos_db = inten.xs()
    vozeado_db = np.interp(tempos_db, tempos_f0, voz.astype(float)) > 0.5

    picos, _ = find_peaks(db, prominence=3, distance=int(0.1 / passo))
    picos = [p for p in picos if vozeado_db[p]]
    alturas = db[picos] if picos else np.array([0.0])
    enfase = float(np.mean(alturas >= np.median(alturas) + 4)) if picos else 0.0

    limiar = np.percentile(db, 95) - 25
    silencio = db < limiar
    pausas, run = [], 0
    for s in silencio:
        if s:
            run += 1
        else:
            if run * passo >= 0.2:
                pausas.append(run * passo)
            run = 0
    duracao = snd.get_total_duration()

    hnr = snd.to_harmonicity_cc(time_step=passo).values[0]
    hnr = hnr[hnr > -200]

    return {
        "f0_mediana": mediana,
        "f0_amplitude": float(np.percentile(sv, 90) - np.percentile(sv, 10)),
        "f0_variacao": float(np.std(sv)),
        "f0_movimento": float(np.mean(delta)) if len(delta) else 0.0,
        "pico_agudo": float(np.mean(sv > 4)),
        "energia_variacao": float(np.std(db[vozeado_db])),
        "enfase_prop": enfase,
        "pausas_min": len(pausas) / (duracao / 60),
        "pausa_acustica": float(np.mean(pausas)) if pausas else 0.0,
        "vozeado_prop": float(voz.mean()),
        "hnr": float(np.mean(hnr)) if len(hnr) else 0.0,
        "duracao_s": duracao,
    }


def _tarefa(item):
    criador, particao, video = item
    caminho = RAIZ / "videos" / criador / particao / video
    try:
        return item, extrair(str(caminho))
    except Exception as e:  # noqa: BLE001
        return item, {"erro": str(e)}


def razao(por_criador: dict[str, list[float]]) -> float:
    medias = [statistics.fmean(v) for v in por_criador.values()]
    dentro = statistics.fmean([statistics.stdev(v) for v in por_criador.values()])
    return statistics.pstdev(medias) / max(dentro, 1e-9)


def atribuicao(linhas: list[dict], tracos: list[str], criadores: list[str]) -> float:
    """Deixa um vídeo de fora, monta centroides com o resto, acerta o criador?"""
    sub = [l for l in linhas if l["criador"] in criadores]
    X = np.array([[l[t] for t in tracos] for l in sub], dtype=float)
    y = [l["criador"] for l in sub]
    acertos = 0
    for i in range(len(sub)):
        treino = np.delete(np.arange(len(sub)), i)
        mu, sd = X[treino].mean(0), X[treino].std(0) + 1e-9
        Z = (X - mu) / sd
        cent = {c: Z[[j for j in treino if y[j] == c]].mean(0) for c in criadores}
        prev = min(cent, key=lambda c: np.linalg.norm(Z[i] - cent[c]))
        acertos += prev == y[i]
    return acertos / len(sub)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--refazer", action="store_true")
    args = p.parse_args()

    itens, textos, cad_segs = [], {}, {}
    cad = _mod("cad", "12_cadencia.py")
    for arquivo, particao in (("transcriptions.json", "corpus"), ("holdout.json", "holdout")):
        corpus = json.loads((RAIZ / "corpus" / "pt" / arquivo).read_text(encoding="utf-8"))
        for criador, videos in corpus.items():
            for v in videos:
                chave = (criador, particao, v["video"])
                itens.append(chave)
                textos[chave] = v.get("transcription") or ""
                cad_segs[chave] = cad.perfil_cadencia(v.get("segments") or [])

    cache = {}
    if SAIDA.exists() and not args.refazer:
        for l in json.loads(SAIDA.read_text(encoding="utf-8"))["videos"]:
            cache[(l["criador"], l["particao"], l["video"])] = l["audio"]
    faltam = [i for i in itens if i not in cache]
    if faltam:
        print(f"extraindo áudio de {len(faltam)} vídeos...")
        with ProcessPoolExecutor(max_workers=12) as ex:
            for item, feat in ex.map(_tarefa, faltam):
                cache[item] = feat

    ritmo = _mod("instr", "15_instrumento.py")
    linhas, falhas = [], []
    for chave in itens:
        a = cache.get(chave)
        if not a or "erro" in a or not cad_segs[chave]:
            falhas.append(chave)
            continue
        t = ritmo.ritmo_textual(textos[chave])
        linhas.append({"criador": chave[0], "particao": chave[1], "video": chave[2],
                       "audio": a, **a, **cad_segs[chave], **{f"txt_{k}": v for k, v in t.items()}})
    TEXTO = [f"txt_{k}" for k in ritmo._CHAVES_RITMO]
    criadores = sorted({l["criador"] for l in linhas})
    print(f"{len(linhas)} vídeos com áudio medido | falhas: {len(falhas)}")

    # 1. razão discriminativa
    print(f"\n{'traço':<18}{'razão':>8}   médias por criador")
    razoes = {}
    for t in IDENTIDADE + ESTILO + ["hnr"]:
        por = {c: [l[t] for l in linhas if l["criador"] == c] for c in criadores}
        razoes[t] = razao(por)
        med = "  ".join(f"{c[:6]}={statistics.fmean(v):.2f}" for c, v in por.items())
        print(f"{t:<18}{razoes[t]:>8.2f}   {med}")

    # 2. atribuição
    conjuntos = {
        "texto (ritmo textual)": TEXTO,
        "carimbos de tempo (cadência)": CADENCIA,
        "áudio: prosódia de estilo": ESTILO,
        "áudio: estilo + altura da voz": ESTILO + IDENTIDADE,
        "texto + carimbos": TEXTO + CADENCIA,
        "texto + prosódia de estilo": TEXTO + ESTILO,
        "texto + carimbos + prosódia": TEXTO + CADENCIA + ESTILO,
    }
    print(f"\n{'conjunto de traços':<34}{'7 criadores':>13}{'5 mesmo domínio':>17}")
    print(f"{'(acaso)':<34}{1/7:>13.1%}{1/5:>17.1%}")
    atrib = {}
    for nome, tr in conjuntos.items():
        a7 = atribuicao(linhas, tr, criadores)
        a5 = atribuicao(linhas, tr, DOMINIO)
        atrib[nome] = {"7": a7, "5": a5, "n_tracos": len(tr)}
        print(f"{nome:<34}{a7:>13.1%}{a5:>17.1%}")

    # 3. quanto o texto já carrega de cada traço de áudio
    print(f"\n{'traço de áudio':<18}{'maior |r| com texto':>21}  traço textual")
    redundancia = {}
    for t in ESTILO:
        a = np.array([l[t] for l in linhas])
        melhor = max(TEXTO, key=lambda k: abs(np.corrcoef(a, [l[k] for l in linhas])[0, 1]))
        r = float(np.corrcoef(a, [l[melhor] for l in linhas])[0, 1])
        redundancia[t] = {"r": r, "traco_texto": melhor}
        print(f"{t:<18}{abs(r):>21.2f}  {melhor}")

    DADOS.mkdir(exist_ok=True)
    SAIDA.write_text(json.dumps({
        "videos": [{"criador": l["criador"], "particao": l["particao"], "video": l["video"],
                    "audio": l["audio"]} for l in linhas],
        "razoes": razoes, "atribuicao": atrib, "redundancia_texto": redundancia,
        "hnr_por_criador": {c: statistics.fmean(l["hnr"] for l in linhas if l["criador"] == c)
                            for c in criadores},
        "falhas": [list(f) for f in falhas],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nsalvo em {SAIDA.relative_to(AQUI)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
