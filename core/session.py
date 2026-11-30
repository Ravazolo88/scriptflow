"""Objeto de estado explícito carregado pelas funções de etapa.

`messages` guarda SEMPRE dicts JSON puros (nunca objetos do SDK), então to_dict()
é JSON serializável e o mesmo estado atravessa uma requisição HTTP no front web.
`stage` diz a um backend stateless qual etapa chamar em seguida.
"""
import uuid
from dataclasses import asdict, dataclass, field, fields
from typing import Any

from core import observability as obs
from core.metrics import Metrics


@dataclass
class Session:
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    architecture: str = "A2"
    shot_regime: str = ""  # A1: zero-shot|one-shot|few-shot (vazio nas demais)
    language: str = ""     # idioma do corpus e da saída desta geração
    topic: str = ""
    messages: list[dict[str, Any]] = field(default_factory=list)  # O contexto único
    stage: str = "init"  # init|research|research_confirmed|creator_listed|creator_chosen|hooks_ready|done
    research_report: str = ""
    available_creators: list[str] = field(default_factory=list)
    chosen_creator: str = ""
    style_notes: str = ""  # A3: ficha de estilo produzida pelo especialista
    # 16/10 (experimentos/97): texto extra sobre o estilo que vai junto do pedido de escrita na A2 e na A3
    # (ex.: o cartão do criador). Vazio = comportamento de sempre.
    style_extra: str = ""
    # De onde veio a voz do criador nesta geração: "corpus" quando as
    # transcrições foram lidas, "nenhuma" na condição de ablação, em que só o
    # nome do criador chega ao redator. É o rótulo que separa os dois braços na
    # hora de analisar os resultados.
    style_source: str = ""
    hooks: list[str] = field(default_factory=list)
    chosen_hook: str = ""
    final_script: str = ""
    # A3: cada decisão de roteamento do supervisor, com a rota que ele propôs e
    # a que de fato valeu. É o que permite relatar quantas vezes o supervisor
    # saiu da rota legal — número que não existe em A1 nem em A2.
    supervisor_log: list[dict[str, Any]] = field(default_factory=list)
    metrics: Metrics = field(default_factory=Metrics)

    def trace(self, etapa: str) -> dict:
        """Rótulos de auditoria desta sessão para uma etapa.

        Fica na Session porque as três arquiteturas identificam a chamada da
        mesma forma — arquitetura, sessão, etapa e idioma —, e é isso que torna
        os painéis comparáveis entre A1, A2 e A3.
        """
        return obs.rotulos(self.architecture, self.session_id, etapa,
                           self.language)

    def contem(self, texto: str) -> list[str]:
        """Quais insumos desta sessão estão dentro de um texto (pedido de uma etapa), para o rastro.

        Confere pelo começo de cada insumo. Serve para mostrar o que cada etapa viu e o que ficou
        de fora (a perda de contexto da A3).
        """
        from core import corpus
        insumos = [("pesquisa", self.research_report), ("ficha de estilo", self.style_notes),
                   ("gancho", self.chosen_hook), ("texto extra de estilo", self.style_extra)]
        if self.chosen_creator:
            ts = corpus.transcripts(self.chosen_creator)
            insumos.append(("transcrições do criador", ts[0] if ts else ""))
        return [n for n, t in insumos if t and t.strip()[:120] in texto]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Session":
        d = dict(d)

        # Reconstrói Metrics filtrando chaves desconhecidas (ex.: cost_usd é property).
        metric_fields = {f.name for f in fields(Metrics)}
        m = {k: v for k, v in dict(d.get("metrics", {})).items() if k in metric_fields}
        d["metrics"] = Metrics(**m)

        # Ignora chaves extras no nível da sessão (ex.: finished_at gravado no transcript).
        session_fields = {f.name for f in fields(cls)}
        d = {k: v for k, v in d.items() if k in session_fields}
        return cls(**d)
