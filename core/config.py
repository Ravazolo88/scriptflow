"""Configuração central: variáveis de ambiente, modelo e tabela de preços.

Ponto único onde o modelo é fixado — assim A1/A2/A3 usam exatamente o mesmo LLM
(decisão 7 do TCC: só a orquestração varia entre as arquiteturas).
"""
import os

from dotenv import load_dotenv

load_dotenv()

# Modelo constante em todas as arquiteturas. GERADOR troca o modelo das três ao mesmo tempo (14/10:
# reunião com o coorientador decidiu regerar com o DeepSeek V4.1 Flash). Nome com "/" é um modelo do
# OpenRouter (ver core/llm.py); sem GERADOR, continua o gpt-4.1-mini de todas as rodadas anteriores.
MODEL = os.getenv("GERADOR", "gpt-4.1-mini")
OPENROUTER_BASE = "https://openrouter.ai/api/v1"
USA_OPENROUTER = "/" in MODEL

# Preço em USD por 1 milhão de tokens (estimativa de custo do TCC).
# Atualize aqui num só lugar se o preço mudar.
PRICING = {
    "gpt-4.1-mini": {"prompt": 0.40, "completion": 1.60},
    # 17/10: a entrada estava em 0,0093 (o preço de cache), e a estimativa saía ~40% abaixo do cobrado.
    # 0,15/0,60 é o preço do provedor DeepSeek; cada provedor do OpenRouter cobra o seu (ver
    # OPENROUTER_PROVEDOR abaixo). O custo dos transcripts agora vem do que a API cobrou (usage.cost).
    "deepseek/deepseek-v4.1-flash": {"prompt": 0.15, "completion": 0.60},    # OpenRouter, 17/10
    "liquid/lfm-2.5-2.6b:free": {"prompt": 0.0, "completion": 0.0},          # OpenRouter, grátis (16/10)
    "liquid/lfm-2.5-24b-a2b": {"prompt": 0.05, "completion": 0.70},          # OpenRouter, 16/10
}


def preco(modelo: str | None = None) -> dict:
    """Preço do modelo (o vigente, se nenhum for dado); cai no do gpt-4.1-mini se não houver na tabela.
    Modelo ":free" do OpenRouter custa zero."""
    m = modelo or MODEL
    if m.endswith(":free"):
        return {"prompt": 0.0, "completion": 0.0}
    return PRICING.get(m, PRICING["gpt-4.1-mini"])


# --------------------------------------------------------------------------- #
# Modelo por etapa (16/10)
# --------------------------------------------------------------------------- #
# Por padrão todas as etapas usam MODEL (a regra do estudo: só a orquestração varia).
# MODELO_<ETAPA> no ambiente troca o modelo de uma etapa só, para mesclar modelos: por
# exemplo MODELO_PESQUISA=liquid/lfm-2.5-2.6b:free. Vale para as etapas da A2 e da A3 (a A1
# não tem etapas). Execuções com mescla não são comparáveis às rodadas de modelo único.
# Nome com "/" é um modelo do OpenRouter (OPENROUTER_API_KEY); sem "/", da OpenAI.
ETAPAS = ("pesquisa", "criadores", "estilo", "ganchos", "roteiro", "supervisao")
_APELIDOS = {"pesquisa_revisada": "pesquisa", "hooks": "ganchos", "reparo": "roteiro"}


def etapa_canonica(etapa: str) -> str:
    return _APELIDOS.get(etapa, etapa)


def modelo_da_etapa(etapa: str = "") -> str:
    e = etapa_canonica(etapa or "")
    return (os.getenv(f"MODELO_{e.upper()}", "").strip() or MODEL) if e else MODEL


def modelos_por_etapa() -> dict[str, str]:
    """Só as etapas que fogem do modelo padrão."""
    return {e: modelo_da_etapa(e) for e in ETAPAS if modelo_da_etapa(e) != MODEL}

# --------------------------------------------------------------------------- #
# Idioma e corpus
# --------------------------------------------------------------------------- #

# Idioma do estudo. Governa três coisas ao mesmo tempo: em que língua os agentes
# escrevem, qual corpus eles leem e o que a guarda de saída considera correto.
# Trocar para "pt" é o que faz a migração para criadores brasileiros — não há
# tradução envolvida, é outro corpus.
#
# A variável de ambiente ganha do valor escrito aqui. Isso existe para rodar uma
# execução em outro idioma sem editar arquivo e sem esquecer de desfazer depois:
#
#     OUTPUT_LANGUAGE=pt uv run python cli_a3.py
#
# O valor precisa estar resolvido antes de qualquer módulo importar esta
# constante, o que na prática significa: no ambiente, não em tempo de execução.
OUTPUT_LANGUAGE = os.getenv("OUTPUT_LANGUAGE", "en")

# Nome do idioma como ele aparece dentro dos prompts (marcador {{IDIOMA}}).
LANGUAGE_NAMES = {
    "en": "English",
    "pt": "português do Brasil",
}

# Raiz do corpus. Estrutura: corpus/<idioma>/transcriptions.json (o que os
# agentes leem) e corpus/<idioma>/holdout.json (reserva intocada, usada como
# teto da similaridade de cosseno — nenhum agente enxerga esta partição).
# 03/11 (P53): CORPUS_ROOT aponta para outra pasta de corpus (por exemplo, a cópia da base antes da padronização em
# mp3), para refazer um teste na mesma base das amostras de comparação. Padrão: o corpus do repositório.
CORPUS_ROOT = os.getenv("CORPUS_ROOT", "corpus").strip() or "corpus"

# --------------------------------------------------------------------------- #
# Guardrails (core/guardrails.py) — valem igualmente para A1, A2 e A3
# --------------------------------------------------------------------------- #

# Como a guarda de entrada decide se o pedido é do escopo da ferramenta:
#   "rules" — só padrões determinísticos (nenhuma chamada extra ao modelo)
#   "llm"   — classificador por modelo de linguagem (uma chamada por geração)
#   "both"  — regras primeiro, classificador depois
SCOPE_GUARD_MODE = "rules"

# Quantas vezes o roteiro reprovado pode ser reescrito antes de a ferramenta
# devolver a mensagem de contorno. Precisa ser o mesmo nas três arquiteturas.
GUARDRAIL_MAX_REPAIRS = 1


# --------------------------------------------------------------------------- #
# Versão dos prompts e parâmetros de geração (05/10)
# --------------------------------------------------------------------------- #
# Desde 17/10 o padrão é "p12" (teste T100): o tamanho típico do criador no lugar de 150 a 250
# palavras, e abrir e fechar como ele, sem o molde de "Reels e Shorts". Lê prompts/p12/ e o
# sistema acrescenta ao pedido o tamanho típico do criador (core/prompting.guia_criador).
# PROMPT_VERSAO=v2 volta à versão de todas as rodadas de 01 a 17/10 (tag v2-avaliacao-0510);
# "v3" lê prompts/v3/ e fixa a temperatura. Vale igual para A1, A2 e A3.
PROMPT_VERSAO = os.getenv("PROMPT_VERSAO", "p12")
# 19/10 (item 18, teste P15): GUIA_VOZ=1 acrescenta ao pedido a velocidade de fala e a duração típica do
# criador (corpus/<idioma>/voz_criadores.json, experimentos/105), igual nas três arquiteturas ("p12 +voz").
GUIA_VOZ = os.getenv("GUIA_VOZ", "").strip() not in ("", "0")
# 22/10 (item 33, teste P22): PROMPT_FORMATO=xml organiza o pedido de escrita das três arquiteturas em
# <context>, <examples> e <instructions>, com a proibição explícita de copiar os exemplos (reunião de 21/10).
# Vazio = o pedido em texto corrido de sempre. Variantes: xml_forte (proibição mais detalhada) e xml_ficha (na A3,
# a ficha de estilo vai dentro de <instructions>, como regra a seguir, e não num bloco <style> à parte).
PROMPT_FORMATO = os.getenv("PROMPT_FORMATO", "").strip().lower()
# 23/10 (P25): os números de abertura e fechamento do criador (que a ficha da A3 recebe desde 17/10, P11) no pedido
# de ganchos e de roteiro. FORMA_NUMEROS diz em quais arquiteturas: padrão "a2" (no P25 a A2 passou: régua 46% para
# 63%, abertura com pergunta 66% para 46%, juiz +0,09; a A1 reprovou, régua -11); "1" = A1 e A2; "0" = nenhuma (para
# refazer os testes da A2 de antes de 23/10). A1_TIPICOS=k usa na A1 os k vídeos mais típicos do criador, escolhidos
# só entre os 12 de exemplo (corpus/pt/exemplos_tipicos.json, experimentos/108), no lugar dos 12 (reprovou no P25).
# 03/11 (D5): padrão passa de "a2" para "1" (A1 e A2; a A3 recebe os números pela ficha). As três arquiteturas são
# comparadas como pacotes de informação e orquestração, e os números de forma são informação sobre o criador, calculada
# dos mesmos 12 vídeos: vão às três. FORMA_NUMEROS=a2 refaz as condições anteriores a 03/11.
_forma = os.getenv("FORMA_NUMEROS", "1").strip().lower()
FORMA_NUMEROS = {"1": {"a1", "a2"}, "0": set(), "": set()}.get(_forma, {x.strip() for x in _forma.split(",") if x.strip()})
A1_TIPICOS = int(os.getenv("A1_TIPICOS", "0").strip() or 0)
# 24/10 (P26): MARCAS_ALVO=1 põe no pedido das três arquiteturas a taxa real das marcas de fala do criador ("né", "a
# gente", "pra") e as marcas que ele não usa, para o roteiro chegar perto da frequência real em vez de exagerar
# (caricatura). Instrui a família "marcas de fala" da régua v2; os traços nunca instruídos seguem de fora.
# 24/10 (P27): MARCAS_ALVO=2 é a versão corrigida (core/prompting.py, marcas_alvo): sem as marcas que abrem frase
# ("então", "aí", "só que", "e aí", que são traço selado), sem forçar 1 vez marca rara, "não use" só para as marcas
# que o gerador usou sem o criador usar, e a ressalva de manter humor, apartes e expressões próprias.
MARCAS_ALVO_MODO = os.getenv("MARCAS_ALVO", "").strip()
MARCAS_ALVO = MARCAS_ALVO_MODO not in ("", "0")
# 24/10 (P28): SELADOS_NO_PEDIDO=1 põe no pedido os números dos traços selados do criador (vírgulas, tamanho das
# palavras, palavras por vírgula, frases que começam com conjunção). Só para medir o trade-off: com isso, os traços
# nunca instruídos deixam de ser uma medida independente; sobra só a régua das letras com o assunto apagado.
SELADOS_NO_PEDIDO = os.getenv("SELADOS_NO_PEDIDO", "").strip() not in ("", "0")

# Temperatura e semente da geração. Na v2 não eram enviadas (a API usa 1,0, o valor de maior
# variação). Na v3 a temperatura padrão é 0,7; GEN_TEMPERATURE e GEN_SEED sobrescrevem.
_temp = os.getenv("GEN_TEMPERATURE")
GEN_TEMPERATURE = float(_temp) if _temp else (0.7 if PROMPT_VERSAO == "v3" else None)
_seed = os.getenv("GEN_SEED")
GEN_SEED = int(_seed) if _seed else None


# Roteamento de provedor no OpenRouter (17/10). Sem isso, o OpenRouter espalhou as chamadas do
# DeepSeek por 28 provedores em 16-17/10, com preço de saída de US$ 0,18 a 2,40 por milhão de tokens.
#   "preco" (padrão)  o mais barato primeiro, sem quantização de 4 bits (fp4/int4), com fallback
#   "livre"           o roteamento do OpenRouter, como em todas as rodadas até 17/10
#   "a,b,c"           só esses provedores, nessa ordem (slugs do OpenRouter, ex. deepinfra,morph)
_QUANT_OK = ["fp8", "fp16", "bf16", "fp32", "unknown"]  # "unknown" inclui o próprio DeepSeek


def provedor_openrouter() -> dict | None:
    # 04/11 (D8): provedor único fixado para a rodada final: Morph (fp8), a mais barata sem quantização de
    # 4 bits e a que mais serviu nos testes (rodada ~US$ 1,6). No teste a seco de 04/11 a Morph devolveu 429
    # "service_overloaded" por minutos seguidos; antes de rodar, conferir se ela está estável.
    # PLANO B: OPENROUTER_PROVEDOR=deepinfra/fp8 (respondeu na hora no teste a seco; rodada ~US$ 4,5, e aí o
    # TETO_TOTAL do 101 precisa subir). A rodada inteira usa UM dos dois, nunca os dois misturados.
    # Sem fallback: se o provedor cair, a chamada falha e a rodada é retomada depois. "preco" volta ao anterior.
    v = os.getenv("OPENROUTER_PROVEDOR", "morph").strip().lower()
    if v in ("", "livre"):
        return None
    if v == "preco":
        return {"sort": "price", "quantizations": _QUANT_OK, "allow_fallbacks": True}
    return {"order": [x.strip() for x in v.split(",") if x.strip()], "allow_fallbacks": False}


OPENROUTER_PROVEDOR = provedor_openrouter()

# Checkpoint fixado (17/10): o TCC segue com o DeepSeek V4.1 Flash de 10/09 até o fim, para os números
# continuarem comparáveis. No OpenRouter, "deepseek/deepseek-v4.1-flash" ainda é esse checkpoint; o de
# 17/10 tem nome próprio (deepseek/deepseek-v4.1-flash-1017). Se a resposta vier de outra data,
# core/llm.py interrompe a rodada. Na API direta da DeepSeek o nome antigo já responde com o 1017.
CHECKPOINT = {"deepseek/deepseek-v4.1-flash": "20260910"}

# 19/10: raciocínio do modelo (thinking). Pelo OpenRouter, o DeepSeek raciocina por padrão sem o código pedir
# (182 dos 241 tokens de saída num pedido curto, experimentos/104), e todos os testes até 19/10 rodaram assim.
# A reunião de 19/10 decidiu tirar o raciocínio, mas o teste P16 mostrou que, sem ele, a régua da A3 cai 26
# pontos e o roteiro perde o tamanho do criador. Até a decisão de 21/10 o padrão segue COM raciocínio (o
# comportamento de sempre); GEN_RACIOCINIO=0 desliga de forma explícita e GEN_RACIOCINIO=baixo pede raciocínio
# curto (reasoning.effort=low; contrateste do P16).
GEN_RACIOCINIO_MODO = os.getenv("GEN_RACIOCINIO", "1").strip().lower() or "1"
GEN_RACIOCINIO = GEN_RACIOCINIO_MODO != "0"

# 03/11 (P51, adotado): a instrução de escrita única pede para não usar "não é X, é Y" se o criador não costuma usar.
# Com 3 amostras por arquitetura, o tique caiu nas três sem custo para a régua. SEM_NAO_E=0 refaz as condições anteriores.
SEM_NAO_E = os.getenv("SEM_NAO_E", "1").strip() != "0"


# Busca web das ferramentas da A2 e da A3 (core/tools.py). "tavily" é o padrão das rodadas até
# 16/10; "openrouter" usa um modelo pequeno com o plugin "web" do OpenRouter. O LFM é grátis,
# mas a busca é cobrada por requisição: Parallel "fast" US$ 0,001, Exa "auto" US$ 0,007 (16/10).
BUSCA_WEB = os.getenv("BUSCA_WEB", "tavily").strip().lower()
BUSCA_MODELO = os.getenv("BUSCA_MODELO", "liquid/lfm-2.5-2.6b:free")
BUSCA_MOTOR = os.getenv("BUSCA_MOTOR", "parallel")
BUSCA_MODO = os.getenv("BUSCA_MODO", "fast")
BUSCA_MAX = int(os.getenv("BUSCA_MAX", "5"))

# Quantos ganchos a A2 e a A3 propõem. Vazio (padrão) mantém a instrução original, "PELO MENOS
# 10", de todas as rodadas; com um número N, as duas pedem os N melhores, do mais forte para o
# mais fraco, e guardam só N. A interface usa 5.
_ng = os.getenv("N_GANCHOS", "").strip()
N_GANCHOS = int(_ng) if _ng.isdigit() and int(_ng) > 0 else None


def get_key(name: str) -> str:
    """Lê uma chave de ambiente ou levanta erro claro nomeando a variável ausente."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Variável de ambiente '{name}' ausente. "
            f"Crie um arquivo .env na raiz com {name}=..."
        )
    return value
