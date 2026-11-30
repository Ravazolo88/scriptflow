"""Divisão da transcrição em blocos de tempo, para revisão humana.

Whisper devolve segmentos curtos e irregulares, de um fôlego de fala cada. Bons
para o modelo, ruins para uma pessoa conferir: são dezenas de fragmentos soltos
por vídeo. Aqui eles são reagrupados em blocos de duração fixa, o que dá à
revisão uma unidade estável — a pessoa ouve vinte segundos do vídeo e confere um
parágrafo, em vez de caçar onde cada fragmento começa.

O agrupamento respeita a fronteira dos segmentos: um bloco nunca corta uma frase
no meio, ele termina no último segmento que começou dentro da janela. Por isso a
duração real de um bloco varia um pouco em torno da nominal.
"""
from dataclasses import dataclass, field

TAMANHO_BLOCO_S = 20


@dataclass
class Bloco:
    indice: int
    inicio_s: float
    fim_s: float
    texto: str
    n_segmentos: int = 0

    @property
    def duracao_s(self) -> float:
        return round(self.fim_s - self.inicio_s, 2)

    @property
    def palavras(self) -> int:
        return len(self.texto.split())

    def to_dict(self) -> dict:
        return {
            "indice": self.indice,
            "inicio_s": self.inicio_s,
            "fim_s": self.fim_s,
            "duracao_s": self.duracao_s,
            "texto": self.texto,
            "palavras": self.palavras,
            "n_segmentos": self.n_segmentos,
        }


def montar_blocos(segmentos: list[dict],
                  tamanho_s: int = TAMANHO_BLOCO_S) -> list[Bloco]:
    """Agrupa os segmentos do Whisper em blocos de duração aproximada."""
    if not segmentos:
        return []

    blocos: list[Bloco] = []
    atual: list[dict] = []
    inicio = float(segmentos[0].get("inicio_s", 0.0))

    for seg in segmentos:
        s_inicio = float(seg.get("inicio_s", 0.0))
        # O corte só acontece quando o segmento SEGUINTE já nasce fora da
        # janela: assim a frase em curso termina dentro do bloco a que pertence.
        if atual and s_inicio - inicio >= tamanho_s:
            blocos.append(_fechar(blocos, atual, inicio))
            atual = []
            inicio = s_inicio
        atual.append(seg)

    if atual:
        blocos.append(_fechar(blocos, atual, inicio))

    # A última janela quase nunca fecha redonda, e sobra um fragmento de um ou
    # dois segundos no fim de todo vídeo. Fragmento assim não é unidade de
    # revisão, é lixo de borda: vai junto do bloco anterior.
    if len(blocos) > 1 and blocos[-1].duracao_s < tamanho_s * 0.25:
        cauda = blocos.pop()
        anterior = blocos[-1]
        anterior.texto = f"{anterior.texto} {cauda.texto}".strip()
        anterior.fim_s = cauda.fim_s
        anterior.n_segmentos += cauda.n_segmentos

    return blocos


def _fechar(blocos: list, segmentos: list[dict], inicio: float) -> Bloco:
    texto = " ".join(s.get("texto", "").strip() for s in segmentos).strip()
    fim = float(segmentos[-1].get("fim_s", inicio))
    return Bloco(
        indice=len(blocos) + 1,
        inicio_s=round(inicio, 2),
        fim_s=round(fim, 2),
        texto=texto,
        n_segmentos=len(segmentos),
    )


def marcar_suspeitos(blocos: list[Bloco]) -> list[dict]:
    """Aponta blocos que provavelmente precisam de atenção na revisão.

    Não decide nada: apenas ordena o trabalho de quem revisa, para que a
    conferência comece pelo que tem mais chance de estar errado. Os critérios
    são os defeitos típicos de transcrição automática de fala rápida.
    """
    saida = []
    for b in blocos:
        motivos = []
        if b.duracao_s > 0:
            ritmo = b.palavras / b.duracao_s
            if ritmo < 1.2:
                motivos.append("fala esparsa: pode haver trecho não transcrito")
            elif ritmo > 5.0:
                motivos.append("fala densa demais: possível repetição do modelo")
        if b.palavras < 5:
            motivos.append("bloco quase vazio")
        if b.texto and b.texto[-1] not in ".!?…":
            motivos.append("termina sem pontuação final")
        registro = b.to_dict()
        registro["suspeitas"] = motivos
        saida.append(registro)
    return saida


def resumo(blocos: list[Bloco]) -> dict:
    """Números agregados de um vídeo, úteis para caracterizar o corpus."""
    if not blocos:
        return {"n_blocos": 0}
    return {
        "n_blocos": len(blocos),
        "duracao_total_s": round(blocos[-1].fim_s - blocos[0].inicio_s, 2),
        "palavras": sum(b.palavras for b in blocos),
        "palavras_por_bloco": round(
            sum(b.palavras for b in blocos) / len(blocos), 1),
    }
