# ScriptFlow

Código e roteiros gerados do Trabalho de Conclusão de Curso de Pedro Ravazolo da Rosa (Ciência da Computação, UFPel, 2026).

## O que é

O ScriptFlow é uma ferramenta de estudo. Ela automatiza a geração de roteiros de vídeo curto no estilo de criadores de conteúdo que já têm relevância no nicho de divulgação científica e propõe uma forma de verificar se o texto gerado adere ao padrão comunicativo de cada criador. O trabalho tem duas contribuições de peso igual: a automação da geração de roteiro, em três arquiteturas, e a proposta de avaliação da aderência ao estilo.

As três arquiteturas usam o mesmo modelo gerador e diferem só na orquestração:

- **A1**: um modelo de linguagem em modo few-shot, que recebe o tema e as transcrições do criador em uma chamada, sem ferramentas;
- **A2**: um agente único, com ferramentas (busca na web e leitura das transcrições), que trabalha em etapas num só contexto;
- **A3**: um sistema multiagente com supervisor, em que especialistas (pesquisador, estilista, estrategista, redator) trabalham em contextos separados e o código impõe a ordem das etapas.

A aderência ao estilo é medida por uma régua calculada por código (quatro famílias de traços contados nos textos) e, como medida complementar, por um modelo de linguagem usado como juiz cego (Claude Sonnet 5.5, chamado por `claude -p`).

## O que não é

- Não promete que o vídeo viralize, ganhe tração ou engaje mais do que um roteiro humano. Viralização não é função só da qualidade da fala, e nada neste repositório mede engajamento em plataforma.
- Não afirma que o roteiro gerado é bom ou serve a qualquer situação. O que se mede é a aderência ao padrão de fala de cada criador.
- Não serve para publicar roteiro como fala de criador. Os roteiros são textos de um sistema automático no estilo de cada criador e não são falas deles. Não devem ser atribuídos a eles nem usados em nome deles.

## Estrutura de pastas

```text
agents/          as três arquiteturas (a1_fewshot.py, a2_react.py, a3_supervisor.py)
core/            núcleo comum: configuração, chamada ao modelo, provedores, corpus, guardas,
                 métricas e rastro de execução
prompts/         instruções de sistema; a versão usada na rodada final é prompts/p12/
interface/       aplicação web local (servidor FastAPI em Python e tela em TypeScript/React)
experimentos/    scripts numerados que geraram e avaliaram a rodada final: régua, juiz,
                 conferências e metadados
dados/           roteiros gerados da rodada final, notas do juiz e resultados agregados
docs/            documentação: campos do registro de execução, modelos das mensagens
                 enviadas ao gerador e ao juiz, relatórios de pesquisa, versões
cli_*.py         drivers de terminal das três arquiteturas (cli_a1pt.py etc. em português)
collector.py     coleta de áudio a partir de listas de links
transcripter.py  transcrição do áudio (Whisper)
test_*.py        testes sem chave de API e sem custo (modelo dublado)
```

## Dados incluídos

`dados/roteiros/` traz, em JSON, os 2.100 roteiros da rodada final (3 condições, 10 amostras cada: 1.260 das três arquiteturas, 420 do controle genérico e 420 do controle A1 sem a lista), com a nota e a justificativa do juiz, o registro de execução resumido (tempo, chamadas, tokens, custo, provedores, resumo por etapa) e a configuração de cada geração. Em `dados/roteiros/adicionais/` estão as condições adicionais (2.016 roteiros). A A1 e a A3 geradas de novo no provedor alternativo servem de par para o teste com o tema de vídeos reais, relatado na monografia. As demais foram geradas no estudo e não são relatadas na monografia: A1 com pesquisa, A3 com transcrições no redator, A3 sem ficha de estilo (4 amostras completas) e A3 sem pesquisa (3 amostras). `dados/indice_roteiros.csv` lista todos em uma tabela, e `dados/resultados/` guarda os resultados agregados (régua, controles e conferências do juiz). Os campos estão descritos em `docs/campos_registro_execucao.md`.

Os roteiros estão **mascarados** nos dois pontos em que poderiam reproduzir fala de criador:

- frases em que o texto se apresenta como a pessoa (por exemplo, "eu sou fulano") são removidas ou reduzidas pela função `mascarar_pessoa` de `interface/autoidentificacao.py`;
- toda sequência de 8 palavras ou mais copiada literalmente de uma transcrição é trocada por `[trecho de fala omitido]`.

Nos 2.100 roteiros da rodada principal houve 105 roteiros alterados: 1 pelo primeiro tipo (1 frase) e 104 pelo segundo (107 trechos). Nas condições adicionais, 163 roteiros (174 trechos). O mesmo critério de 8 palavras foi aplicado às justificativas do juiz (60 trocas nas justificativas dos 2.100 roteiros). As contagens por condição estão em `dados/mascaramento.json`.

## O que não está incluído, e por quê

Transcrições, áudios, vídeos, legendas e listas de links ou identificadores de vídeos **não estão neste repositório**. Os áudios dos *Shorts* foram baixados sem autorização do YouTube e sem contato com os criadores, e os Termos de Serviço da plataforma não amparam essa coleta. Por isso o material ficou restrito ao estudo: áudios e transcrições permanecem em disco local do autor e não são redistribuídos. As falas transcritas são obras dos criadores e continuam sob os direitos deles. Também ficaram de fora as fichas de estilo da A3 (trazem citações literais das transcrições), os prompts completos enviados ao gerador (trazem as transcrições) e os bancos de contas da interface.

Sem esse material, os scripts de `experimentos/` e a interface não rodam por completo: eles esperam, em disco, o `corpus/` e os arquivos de `experimentos/dados/` do autor. Quem quiser repetir o estudo precisa montar o próprio corpus, com a autorização e o cuidado legal cabíveis. Alguns scripts de rótulos de oratória (47, 48, 72 e os que dependem deles) também usam código de taxonomia do coorientador, que não faz parte deste repositório.

## Como rodar

Requisitos: Python 3.12 ou superior; [uv](https://docs.astral.sh/uv/) (recomendado); Node 18 ou superior, só para compilar a tela da interface; `ffmpeg`, para a transcrição de áudio.

```bash
uv sync                      # instala as dependências de pyproject.toml / uv.lock
# alternativa: pip install -r requirements.txt
```

Testes sem chave de API e sem custo (o modelo é dublado):

```bash
uv run python test_guardrails.py
uv run python test_a3.py
uv run python test_rastro.py
uv run python test_autoidentificacao.py
```

### Variáveis de ambiente

As chaves vão num arquivo `.env` na raiz (que o `.gitignore` já ignora), só pelo nome:

| Variável | Para que serve |
|---|---|
| `OPENROUTER_API_KEY` | gerador (DeepSeek V4.1 Flash, via OpenRouter) |
| `OPENAI_API_KEY` | modelos da OpenAI usados em experimentos auxiliares |
| `TAVILY_API_KEY` | busca na web usada pelo pesquisador (A2 e A3) |
| `GROQ_API_KEY` | transcrição de áudio (`transcripter.py`), se usada a API da Groq |
| `LANGSMITH_API_KEY`, `LANGSMITH_TRACING`, `LANGSMITH_PROJECT` | rastro opcional das gerações |

Variáveis de configuração relevantes (valores da rodada final): `GERADOR=deepseek/deepseek-v4.1-flash`, `PROMPT_VERSAO=p12`, `GEN_TEMPERATURE=0.7`. As demais estão comentadas em `core/config.py`.

### Gerar um roteiro (com o corpus local montado)

```bash
uv run python cli_a1pt.py    # A1
uv run python cli_a2pt.py    # A2
uv run python cli_a3pt.py    # A3
```

### Interface

```bash
bash interface/rodar.sh      # compila a tela na primeira vez e sobe em http://localhost:8000
```

A interface guarda contas e execuções em arquivos locais (`results/`, ignorados pelo git) e precisa do corpus e dos arquivos de dados locais descritos acima. O teto de gasto vem de `TETO_INTERFACE_USD`.

### Formato esperado do corpus local

Para repetir o estudo com outro material, `corpus/pt/transcriptions.json` deve ter um objeto por criador, com uma lista de vídeos:

```json
{
  "NomeDoCriador": [
    {"video": "<identificador>.m4a", "transcription": "<texto transcrito>", "language": "pt",
     "segments": [{"inicio_s": 0.0, "fim_s": 5.1, "texto": "<trecho>"}]}
  ]
}
```

Os vídeos reservados para a avaliação ficam em arquivos separados (`holdout.json`, `reserva2.json`, `reserva3.json`), que nenhuma arquitetura lê. Detalhes em `core/corpus.py`.

## Documentação

- `docs/campos_registro_execucao.md`: campos do registro de execução e dos arquivos de dados;
- `docs/mensagens_ao_gerador.md`: modelos das mensagens enviadas ao gerador e das instruções dos especialistas da A3, com marcadores no lugar das transcrições;
- `docs/pedido_do_juiz.md`: pedido completo do juiz, como modelo;
- `docs/relatorios_de_pesquisa/`: os seis relatórios de pesquisa da rodada;
- `docs/versoes.md`: versões de Python, bibliotecas e modelos, e a versão do código.

## Como citar

Pedro Ravazolo da Rosa. *Formas de orquestrar a geração de roteiros de vídeos curtos com modelos de linguagem: reprodução e verificação do estilo de criadores de conteúdo*. Trabalho de Conclusão de Curso, Ciência da Computação, Universidade Federal de Pelotas (UFPel), 2026.

## Licença

Código sob a licença MIT (arquivo `LICENSE`). Roteiros, notas e resultados em `dados/` sob CC BY 4.0 (arquivo `dados/LICENCA_DADOS.md`).

## Metadados dos canais

`dados/metadados_canais.csv` traz, por criador, os inscritos do canal e as medianas de visualizações, curtidas e comentários por vídeo entre os vídeos lidos e reservados, coletados em novembro de 2026. Esses números caracterizam o alcance dos canais e não entraram na escolha dos vídeos nem na avaliação dos roteiros.
