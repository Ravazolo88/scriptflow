"""Métricas de comportamento operacional de uma geração.

Alimenta a frente de "comportamento técnico" do TCC: tempo, número de chamadas ao
LLM, tokens e custo aproximado. É serializada dentro do transcript (auditoria).
"""
import time
from dataclasses import dataclass, field

from core.config import MODEL, PRICING, preco

# Trechos de URL que indicam vídeo ou transcrição: se a busca abrir um desses, o
# roteiro pode ter sido escrito com a fala original do criador à mão.
_MARCAS_DE_VAZAMENTO = ("youtube.com", "youtu.be", "transcri", "legenda", "caption", "subtitle")


@dataclass
class Metrics:
    elapsed_s: float = 0.0
    n_llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    tool_calls: dict = field(default_factory=dict)  # {nome_da_tool: contagem}
    n_repair_calls: int = 0        # chamadas gastas reescrevendo saída reprovada
    guardrail_events: list = field(default_factory=list)  # disparos de guardrail
    # Fontes abertas pela busca web: [{"query", "urls"}]. Existe para provar que um acerto
    # não veio de a busca achar a transcrição original do vídeo (pedido de 30/09).
    web_sources: list = field(default_factory=list)
    web_alerts: list = field(default_factory=list)  # links de vídeo ou de transcrição
    # Custo da busca web cobrada pelo OpenRouter (BUSCA_WEB=openrouter). Fica fora de cost_usd,
    # que é só o gerador, para continuar comparável com as rodadas anteriores (Tavily não entrava).
    web_cost_usd: float = 0.0
    # Tokens por modelo, para o custo sair certo quando as etapas usam modelos diferentes
    # (MODELO_<ETAPA>): {modelo: {"chamadas", "prompt", "completion"}}. Vazio nos transcripts antigos.
    por_modelo: dict = field(default_factory=dict)
    # 17/10: o que o OpenRouter cobrou de fato (usage.cost), somado chamada a chamada, e quantas
    # chamadas cada provedor atendeu. Com custo cobrado, cost_usd usa ele em vez da tabela.
    custo_cobrado_usd: float = 0.0
    chamadas_cobradas: int = 0
    provedores: dict = field(default_factory=dict)
    # 17/10: nome que a API devolve em cada resposta (para conferir o checkpoint fixado do gerador)
    modelos_servidos: dict = field(default_factory=dict)
    # 19/10: o caminho da geração, evento a evento (core/rastro.py): chamadas, ferramentas, entregas
    # de cada etapa e decisões do supervisor. rastro_t0 é o instante do 1º evento (tempo relativo).
    rastro: list = field(default_factory=list)
    rastro_t0: float = 0.0

    def __post_init__(self):
        # Atributo de relógio, NÃO é campo do dataclass — fica fora do asdict/JSON.
        self._t0 = None

    def start(self) -> None:
        self._t0 = time.perf_counter()

    def stop(self) -> None:
        if self._t0 is not None:
            self.elapsed_s += time.perf_counter() - self._t0
            self._t0 = None

    def record_call(self, prompt_tokens: int, completion_tokens: int, modelo: str | None = None,
                    custo: float | None = None, provedor: str | None = None) -> None:
        self.n_llm_calls += 1
        if custo is not None:
            self.custo_cobrado_usd += float(custo)
            self.chamadas_cobradas += 1
        if provedor:
            self.provedores[provedor] = self.provedores.get(provedor, 0) + 1
        self.prompt_tokens += prompt_tokens
        self.completion_tokens += completion_tokens
        m = self.por_modelo.setdefault(modelo or MODEL, {"chamadas": 0, "prompt": 0, "completion": 0})
        m["chamadas"] += 1
        m["prompt"] += prompt_tokens
        m["completion"] += completion_tokens

    def record_tool(self, name: str) -> None:
        self.tool_calls[name] = self.tool_calls.get(name, 0) + 1

    def record_web(self, query: str, urls: list[str]) -> None:
        """Registra uma busca web e marca os links que podem conter a fala do vídeo.

        Alerta = link do YouTube ou página que se apresenta como transcrição ou
        legenda. Um alerta não prova vazamento; indica onde olhar no transcript.
        """
        self.web_sources.append({"query": query, "urls": list(urls)})
        for u in urls:
            low = u.lower()
            if any(m in low for m in _MARCAS_DE_VAZAMENTO) and u not in self.web_alerts:
                self.web_alerts.append(u)

    def record_guardrail(self, phase: str, rule: str, detail: str = "") -> None:
        """Registra um disparo de guardrail (entrada ou saída).

        O log é o que permite relatar, na monografia, quantas vezes cada
        arquitetura foi barrada e por qual regra.
        """
        self.guardrail_events.append(
            {"phase": phase, "rule": rule, "detail": detail})

    def record_repair(self, rule: str = "") -> None:
        """Contabiliza uma reescrita motivada por reprovação na saída.

        Fica separado de `n_llm_calls` de propósito: a chamada de correção entra
        no total (e no custo), mas a contagem à parte mantém comparável o número
        de chamadas de geração entre A1, A2 e A3.
        """
        self.n_repair_calls += 1
        self.guardrail_events.append(
            {"phase": "reparo", "rule": rule, "detail": "nova tentativa"})

    @property
    def cost_usd(self) -> float:
        """Custo cobrado pela API quando todas as chamadas o devolveram; senão, a tabela."""
        if self.n_llm_calls and self.chamadas_cobradas == self.n_llm_calls:
            return round(self.custo_cobrado_usd, 6)
        return self.custo_tabela_usd

    @property
    def custo_tabela_usd(self) -> float:
        if self.por_modelo:  # soma cada modelo pelo seu preço
            return round(sum(v["prompt"] / 1e6 * preco(k)["prompt"] + v["completion"] / 1e6 * preco(k)["completion"]
                             for k, v in self.por_modelo.items()), 6)
        pr = PRICING.get(MODEL, {"prompt": 0.0, "completion": 0.0})
        return round(
            self.prompt_tokens / 1e6 * pr["prompt"]
            + self.completion_tokens / 1e6 * pr["completion"],
            6,
        )
