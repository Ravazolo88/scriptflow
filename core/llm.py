"""Ponto único de chamada ao LLM.

Toda arquitetura (A1/A2/A3) passa por aqui — garante o mesmo modelo e a contagem
correta de chamadas/tokens. Uma chamada por invocação; o laço ReAct vive na
arquitetura, não aqui.
"""
import time

from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)

import re

from core import provedores, rastro
from core.config import CHECKPOINT, GEN_RACIOCINIO_MODO, GEN_SEED, GEN_TEMPERATURE, modelo_da_etapa
from core.metrics import Metrics

_RETRYABLE = (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError)
# 19/10: o cliente de cada provedor (OpenAI ou OpenRouter) vem de core/provedores.py, o único
# lugar que decide de onde vem cada modelo e que recusa modelos da Anthropic.


def _normalize_assistant(msg) -> dict:
    """Converte a mensagem do SDK em dict JSON puro (nunca objeto do SDK).

    Mantém o formato que a própria API espera na próxima requisição, então o
    round-trip para o front web é lossless.
    """
    d = {"role": "assistant", "content": msg.content or ""}
    if msg.tool_calls:
        d["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments or "{}",
                },
            }
            for tc in msg.tool_calls
        ]
    return d


def chat(messages: list[dict], tools: list[dict] | None, metrics: Metrics,
         tool_choice: str = "auto", trace: dict | None = None, etapa: str = "", rotulo: str = "") -> dict:
    """Uma chamada ao modelo. Devolve o assistant normalizado; acumula usage.

    `trace` são os rótulos de auditoria (arquitetura, sessão, etapa) montados em
    `core/observability.rotulos`. Vem vazio quando não há Langfuse ligado, e aí
    a chamada é idêntica à de antes.

    `etapa` escolhe o modelo (MODELO_<ETAPA> em core/config.py); sem configuração, é MODEL.
    `rotulo` só nomeia a chamada no rastro (core/rastro.py) quando `etapa` vem vazia (a A1).
    """
    modelo = modelo_da_etapa(etapa)
    kwargs = {"model": modelo, "messages": messages}
    if GEN_TEMPERATURE is not None:  # v3: geração com temperatura fixa (ver core/config.py)
        kwargs["temperature"] = GEN_TEMPERATURE
    if GEN_SEED is not None:
        kwargs["seed"] = GEN_SEED
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = tool_choice
    if trace:
        kwargs.update(trace)
    extra = provedores.corpo_extra(modelo, kwargs.get("extra_body"))  # 17/10: OpenRouter mais barato, custo cobrado
    if extra is not None and provedores.provedor(modelo) == "openrouter" and GEN_RACIOCINIO_MODO in ("0", "baixo"):
        # 19/10: raciocínio do modelo desligado ou curto (core/config.py); "1" não manda nada, como sempre foi
        extra["reasoning"] = {"enabled": False} if GEN_RACIOCINIO_MODO == "0" else {"effort": "low"}
    if extra:
        kwargs["extra_body"] = extra

    last_err = None
    t0 = time.perf_counter()
    # 04/11: com o provedor fixado sem fallback (D8), a Morph às vezes responde 429 "service_overloaded" (fila
    # compartilhada do provedor, não limite da conta). Em vez de desistir em ~9 s, espera mais: 8 tentativas,
    # respeitando o Retry-After, com espera crescente até 60 s (cerca de 4 min no pior caso).
    for attempt in range(8):
        try:
            resp = provedores.cliente(modelo).chat.completions.create(**kwargs)
            break
        except _RETRYABLE as e:
            last_err = e
            espera = min(60.0, 2.0 * 2 ** attempt)
            try:
                espera = max(espera, float(e.response.headers.get("retry-after", 0)))
            except Exception:
                pass
            time.sleep(espera)
    else:
        raise RuntimeError(f"Chamada ao modelo {modelo} falhou após retries: {last_err}")

    servido = getattr(resp, "model", None) or ""
    data = re.search(r"(20\d{6})", servido)
    # 19/10: o checkpoint novo vem como "...-1017", sem data de 8 dígitos; agora qualquer nome servido que
    # não seja o pedido nem traga a data fixada também interrompe
    if modelo in CHECKPOINT and servido and ((data and data.group(1) != CHECKPOINT[modelo])
                                             or (not data and servido != modelo)):
        raise RuntimeError(f"{modelo} respondeu com o checkpoint {servido}, não o {CHECKPOINT[modelo]} fixado "
                           "(core/config.py, CHECKPOINT). Rodada interrompida para não misturar versões.")
    if servido:
        metrics.modelos_servidos[servido] = metrics.modelos_servidos.get(servido, 0) + 1
    usage = resp.usage
    cobrado = provedores.custo_cobrado(resp)
    if usage is not None:
        metrics.record_call(usage.prompt_tokens, usage.completion_tokens, modelo,
                            custo=cobrado, provedor=provedores.provedor_servido(resp))
    msg = _normalize_assistant(resp.choices[0].message)
    rastro.registrar(metrics, "modelo", etapa or rotulo, modelo=modelo,
                     entrada_tokens=getattr(usage, "prompt_tokens", None),
                     saida_tokens=getattr(usage, "completion_tokens", None),
                     ms=round(1000 * (time.perf_counter() - t0)), custo_usd=cobrado,
                     pediu=[tc["function"]["name"] for tc in msg.get("tool_calls", [])] or None)
    return msg
