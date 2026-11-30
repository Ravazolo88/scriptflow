# Mensagens enviadas ao gerador (modelos)

Este documento reúne as mensagens do usuário de cada arquitetura e as instruções dos especialistas da A3, como o código as monta na rodada final (versão das instruções `p12`, registrada no campo `prompt` de cada roteiro). As instruções de sistema ficam nos arquivos de `prompts/p12/` e em `prompts/supervisor.md`; aqui aparecem as mensagens que o código acrescenta. Onde o texto original traz material das transcrições, o modelo mostra um marcador entre chaves. As chaves duplas `{{IDIOMA}}` e `{{ESCRITA}}` dos arquivos de prompt são substituídas pelo código ("português" e pela instrução de escrita comum, abaixo). O idioma de saída é o português.

## Marcadores usados

| Marcador | O que é |
|---|---|
| `{tema}` | O tema do roteiro (seis temas neutros; ver `docs/relatorios_de_pesquisa/`). |
| `{criador}` | Nome do criador, como aparece nos dados (por exemplo, `Nerdologia`). |
| `{tamanho típico}` | `Tamanho típico dos vídeos de {criador}: de {P10} a {P90} palavras (mediana {M}). Escreva perto desse tamanho.` Os três números vêm do 10º e do 90º percentil e da mediana das 12 transcrições lidas. |
| `{números de abertura e fechamento}` | `Como {criador} abre e fecha os vídeos (medido nos vídeos dele): {a}% abrem com uma pergunta; {b}% abrem com fórmula pronta ("Você sabia...", "Já parou para pensar..."); {c}% terminam pedindo comentário, curtida, inscrição ou se despedindo. Siga essas proporções: o que ele faz em menos da metade dos vídeos, não faça neste roteiro.` |
| `{transcrições dos 12 vídeos lidos}` | As 12 transcrições que o gerador lê de cada criador. Não estão no repositório. |
| `{relatório de pesquisa}` | O relatório do tema (`docs/relatorios_de_pesquisa/`). |
| `{ficha de estilo}` | A ficha escrita pelo estilista da A3 a partir das transcrições. Traz citações literais e não está no repositório. |

## Instrução de escrita comum às três arquiteturas (`prompts/p12/escrita.md`)

```text
Escreva um roteiro completo no tamanho típico dos vídeos do criador, indicado no pedido. Siga
as transcrições do criador também na forma do vídeo: abra do jeito que ele abre os dele e termine
do jeito que ele termina. Se ele não costuma abrir com pergunta, não abra com pergunta; se ele não
costuma terminar pedindo comentário, curtida ou seguidor, ou se despedindo, não termine assim.
Reproduza, a partir do material sobre o criador:

- o tamanho das frases e a alternância entre frases curtas e longas;
- o vocabulário e as expressões que se repetem;
- o tom e o grau de formalidade;
- o modo de se dirigir a quem assiste, de abrir e de encerrar o vídeo.

O conteúdo vem do tema e da pesquisa, quando houver. O jeito de dizer vem do criador.
Não invente números, datas ou citações que você não possa sustentar.
```

Na condição A1 sem a lista, os quatro itens e a frase que os introduz são trocados por "Escreva no jeito de falar do criador, a partir do material sobre ele." Em todas as condições da rodada final, o código acrescenta ao fim: "Não use a construção "não é X, é Y" nem "não é só X, é também Y" se o criador não costuma usá-la nas transcrições."

## A1: LLM em modo few-shot (uma chamada, sem ferramentas)

Mensagem de sistema: `prompts/p12/fewshot.md`. Mensagem do usuário:

```text
Criador: {criador}
Tema: {tema}

{tamanho típico}
{números de abertura e fechamento}

Transcrições do criador:
Transcrição 1:
{transcrição do 1º vídeo lido}

(...)

Transcrição 12:
{transcrição do 12º vídeo lido}

Escreva o roteiro agora, em português. Devolva apenas o roteiro.
```

Variações da rodada final:

- **Roteiro genérico** (controle, mesmo pedido sem exemplos): o bloco de transcrições é trocado por `Nenhuma transcrição foi fornecida. Use o que você sabe sobre esse criador e esse nicho.` O nome do criador, o tamanho típico e os números de abertura e fechamento continuam no pedido.
- **A1 com pesquisa** (condição adicional `com_pesquisa`): entre o tema e o guia entra `Pesquisa sobre o tema:` seguido de `{relatório de pesquisa}`.
- **A1 sem a lista** (controle): só muda a instrução de escrita, como descrito acima.
- **Controle sem informação do criador** (experimento 179, fora da rodada principal): mensagem de sistema `prompts/p12/fewshot_neutro.md` e usuário `Tema: {tema}` seguido de `Escreva o roteiro agora, em português. Devolva apenas o roteiro.`

## A2: agente único com ferramentas (um contexto que cresce)

Mensagem de sistema: `prompts/p12/copywriter.md`. Mensagens do usuário, na ordem em que o código as acrescenta ao mesmo contexto. Na rodada, a pesquisa é a congelada: a etapa 1 é registrada com o relatório do tema como resposta do modelo, sem nova busca, e a etapa 2 (lista de criadores) não gera mensagem, porque o criador é informado direto.

```text
[etapa 1, registrada com o relatório congelado como resposta]
ETAPA 1 — SÓ PESQUISA. Tema: '{tema}'. Use tavily_search quantas vezes precisar e apresente o relatório final em markdown, com os links das fontes, em português. Não liste criadores e não escreva ganchos nem roteiro. Pare depois do relatório.

[aprovação]
O relatório foi aprovado. Pode seguir.

[escolha do criador]
Escolho o criador '{criador}'. Siga para os ganchos na próxima etapa.

[etapa 3: ganchos]
ETAPA 3 — Chame get_creator_transcriptions('{criador}'), estude o estilo e proponha PELO MENOS 10 ganchos em português, numerados de 1 a N, um por linha, no jeito como o criador costuma abrir os vídeos. Só os ganchos, sem roteiro.

{tamanho típico}
{números de abertura e fechamento}

[a ferramenta devolve: {transcrições dos 12 vídeos lidos}]

[etapa 4: roteiro; o gancho é o nº 1 da lista]
ETAPA 4 — Escreva o roteiro completo em português usando o gancho nº 1: "{gancho}". Siga as instruções de escrita do início, no estilo de {criador}. Devolva apenas o roteiro.

{tamanho típico}
{números de abertura e fechamento}
```

## A3: supervisor e especialistas

O grafo é o descrito no Capítulo 5 da monografia: o supervisor propõe o próximo especialista, o código confere a proposta com a rota admissível e, se divergir, vale a rota do código. Cada especialista roda num contexto próprio (mensagem de sistema com o papel e uma mensagem do usuário com a instrução). Na rodada, as confirmações são respondidas pelo código (criador informado, gancho nº 1) e a pesquisa é a congelada, entregue ao grafo já pronta.

### Supervisor

Mensagem de sistema: `prompts/supervisor.md`. Mensagem do usuário, montada pelo código a cada passo:

```text
Tema: {tema}
Relatório de pesquisa: pronto | faltando
Criadores listados: sim | não
Criador escolhido: {criador} | (nenhum)
Ficha de estilo: pronta | faltando | não usada
Ganchos: {n} propostos, gancho escolhido: {gancho} | (nenhum)
Roteiro: escrito | faltando
Já entregaram: {especialistas que já entregaram} | (ninguém)
Rejeitado e a refazer: {n} vez(es)

Quem trabalha agora?
```

### Pesquisador (fora da rodada, que usa a pesquisa congelada)

```text
[sistema] Você pesquisa temas para vídeos curtos. Reúne fatos, dados e exemplos verificáveis e cita as fontes.

[usuário] Pesquise o tema '{tema}'. Use tavily_search quantas vezes precisar e entregue um relatório em markdown, com os links das fontes, em português. O relatório traz uma explicação geral, fatos e exemplos concretos e as limitações do tema. Não escreva ganchos nem roteiro.
```

### Curador

```text
[sistema] Você organiza a base de transcrições. Só lista o que existe.

[usuário] Chame list_available_creators e apresente as opções.
```

### Estilista

```text
[sistema] Você analisa a voz de um criador. Descreve como ele fala, nunca sobre o que ele deveria falar.

[usuário] Chame get_creator_transcriptions('{criador}') e escreva uma ficha de estilo em português: tamanho típico das frases e alternância entre curtas e longas, vocabulário e expressões que se repetem, tom e grau de formalidade, modo de se dirigir a quem assiste, de abrir e de encerrar. Seja concreto e cite trechos curtos.

Números medidos nos vídeos de {criador}, para pôr na ficha como estão: {a}% abrem com uma pergunta; {b}% abrem com fórmula pronta ("Você sabia...", "Já parou para pensar..."); {c}% terminam pedindo comentário, curtida, inscrição ou se despedindo. Diga na ficha que o roteiro deve seguir essas proporções: o que ele faz em menos da metade dos vídeos, não faça neste roteiro.

[a ferramenta devolve: {transcrições dos 12 vídeos lidos}]
```

A ficha entregue traz citações literais das transcrições e por isso não consta do repositório.

### Estrategista

```text
[sistema] Você escreve a primeira frase de vídeos curtos no jeito de um criador. Nada além disso.

[usuário] Tema: {tema}

PESQUISA:
{relatório de pesquisa}

FICHA DE ESTILO de {criador}:
{ficha de estilo}

{tamanho típico}

Proponha PELO MENOS 10 ganchos em português, numerados de 1 a N, um por linha, no jeito como o criador costuma abrir os vídeos. Só os ganchos.
```

### Redator

```text
[sistema] Você escreve roteiros de vídeo curto na voz de outra pessoa.

[usuário] Escreva o roteiro completo em português usando este gancho: "{gancho}".

PESQUISA:
{relatório de pesquisa}

FICHA DE ESTILO de {criador}:
{ficha de estilo}

{tamanho típico}

{instrução de escrita comum, acima}

Devolva apenas o roteiro.
```

Na condição adicional `a3_transcricoes`, o redator recebe também `TRANSCRIÇÕES DE {criador} (escreva como ele fala nelas):` seguido de `{transcrições dos 12 vídeos lidos}`. Na condição `a3_sem_ficha`, o estilista não roda e o bloco da ficha vira `Criador a imitar: {criador}. Não há ficha de estilo; use o que você já sabe sobre esse criador.` Se o roteiro reprovar na guarda de saída, o redator recebe a mesma mensagem acrescida de `A tentativa anterior foi rejeitada. Corrija: {motivo}`.

### Revisor

O revisor é código (`core/guardrails.py`) e não chama o modelo.
