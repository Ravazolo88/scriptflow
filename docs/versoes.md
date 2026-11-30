# Versões usadas na rodada final

A rodada final foi gerada em 08 e 09/11/2026 e julgada em 09/11/2026. As versões abaixo foram coletadas em 23/11/2026, no ambiente em que o trabalho foi feito; as bibliotecas vêm de `uv.lock`, que fixa as versões resolvidas.

## Linguagens e ferramentas

| Item | Versão |
|---|---|
| Python do ambiente virtual (gerador e régua, em WSL) | 3.12.3 |
| Python do Windows (chamada do juiz) | 3.12.10 |
| uv | 0.10.0 |
| Node (interface web; só para compilar a tela) | 18 ou superior |
| `claude` (linha de comando que chama o juiz) | 2.1.280 em 23/11/2026; a versão usada em 09/11 não foi gravada |

## Bibliotecas de `uv.lock` (as principais)

| Pacote | Versão |
|---|---|
| openai | 1.99.2 |
| langgraph | 1.2.11 |
| langgraph-checkpoint | 4.2.0 |
| langsmith | 0.12.4 |
| tavily-python | 0.7.10 |
| numpy | 2.5.3 |
| fastapi | 0.142.2 |
| uvicorn | 0.54.0 |
| pydantic | 2.11.7 |
| httpx | 0.28.1 |
| requests | 2.32.4 |
| tiktoken | 0.10.0 |
| groq | 0.31.0 |
| python-dotenv | 1.1.1 |
| yt-dlp | 2026.8.19 |

As dependências declaradas estão em `pyproject.toml`; `requirements.txt` repete as principais com essas versões.

## Modelos

- Gerador: DeepSeek V4.1 Flash, checkpoint de 10/09/2026, pelo OpenRouter, com o provedor fixo (Morph, fp8; plano B DeepInfra, fp8, usado só na condição adicional `padrao_deepinfra`). Temperatura 0,7. O checkpoint é verificado em `core/config.py` e `core/llm.py`, que interrompem a rodada se vier outro. As versões servidas em cada chamada estão no campo `modelos_servidos` de cada roteiro.
- Juiz: Claude Sonnet 5.5 (`claude-sonnet-5-5`), pela linha de comando `claude -p`, sem ferramentas, de uma pasta vazia. Os parâmetros de amostragem não são ajustáveis nessa via e ficaram nos padrões da ferramenta.
- Rótulos de estrutura usados em experimentos anteriores à rodada final: gpt-6-luna (OpenAI).

## Versão do código

O código desta cópia é o do repositório de trabalho em 28/11/2026. O repositório de trabalho não tem commit em 08 ou 09/11: todos os arquivos da rodada foram commitados em lote em 21/11/2026, no commit `5975a4a` ("Rodada final: roteiros, régua e juiz das três arquiteturas, 5 temas e 10 amostras"). Esse é o commit que reúne o código da rodada. Entre ele e esta cópia mudaram em `agents/`, `core/` e `prompts/`:

- `agents/a1_fewshot.py`: o caminho `sem_criador`, usado no controle sem informação do criador (experimento 179), que não faz parte da rodada principal; o caminho normal não mudou;
- `prompts/p12/fewshot_neutro.md`: arquivo novo, do mesmo controle;
- `core/guardrails.py`: o texto das mensagens de contorno e o texto do classificador de escopo (mudanças de redação, sem alterar as regras).

O pedido enviado ao gerador na rodada final não depende de nenhuma dessas mudanças. Os arquivos de `interface/` mudaram depois da rodada e não participam da geração nem da régua.
