# Campos do registro de execução

O registro de execução é a lista ordenada de eventos que cada geração produz (`core/rastro.py`). Todo evento traz o número de ordem (`n`), o tempo em segundos desde o início da geração (`t_s`), o tipo e a etapa em que ocorreu. Os demais campos dependem do tipo.

## Campos de cada tipo de evento

| Tipo | Campos |
|---|---|
| Chamada ao modelo (`modelo`) | modelo; tokens de entrada; tokens de saída, contados com o raciocínio interno; tempo em milissegundos; custo cobrado em dólares; ferramentas pedidas na resposta |
| Ferramenta (`ferramenta`) | nome da ferramenta; o que foi pedido (a consulta da busca ou o criador); tamanho do que voltou; na busca, o número de links devolvidos; indicação de erro |
| Etapa (`etapa`) | o que a etapa fez; tamanho, em caracteres, de cada entrada recebida; tamanho do que entregou; os primeiros 240 caracteres do que entregou |
| Decisão do supervisor, só na A3 (`decisao`) | especialista proposto pelo modelo; rota que valeu, igual à proposta ou à rota admissível calculada pelo código; justificativa do modelo |

## Campos gravados para cada roteiro da rodada

Nos arquivos de `dados/roteiros/`, cada roteiro traz os campos abaixo. Em vez da lista completa de eventos, o arquivo guarda um resumo por etapa (`rastro`): número de chamadas, maior contexto lido em tokens, tokens de saída, ferramentas usadas com o número de usos e tamanho do que foi entregue, em caracteres. Os links de busca que levam a vídeo ou a página de transcrição ou legenda ficam marcados à parte, nas métricas da sessão, e não constam do repositório.

| Grupo | Campos |
|---|---|
| Identificação | `id` (composto: condição, amostra, arquitetura, criador e tema); `arq` (A1, A2 ou A3); `criador`; `tema_id` e `tema`; `condicao`; `amostra` |
| Configuração | `prompt` (versão das instruções, `p12`); `temperatura` (0,7); `raciocinio` (modo de raciocínio interno do gerador; `1` é o padrão, ligado); `formato` (vazio: pedido em texto corrido); `forma_numeros` (arquiteturas em que o pedido traz os números de abertura e fechamento do criador); `a1_tipicos`; `marcas_alvo`; `sem_nao_e` (regra contra a construção "não é X, é Y" ligada); `escrita_sem_lista` (condição A1 sem a lista de dimensões); `corpus_root`; `pedido_fim_regra`; `sem_tamanho`; `regra_forma`; `a3_ficha_numeros`; `a3_regra_proporcoes` |
| Saída | `roteiro` (texto, com os trechos de fala mascarados: ver `dados/mascaramento.json` e o README); `stage` (`done`, geração concluída, ou `blocked`, barrada pelas guardas); `mascara` (contagem de frases de autoapresentação e de trechos de 8 palavras trocados naquele roteiro) |
| Execução | `segundos` (tempo de relógio); `chamadas` (chamadas ao gerador); `tokens_prompt` e `tokens_saida`; `custo_usd`; `provedores` (quem atendeu, com o número de chamadas); `modelos_servidos` (versões do modelo que responderam, com o número de chamadas); `rastro` (resumo por etapa) |
| Avaliação pelo juiz (condições `padrao`, `generico` e `sem_lista`) | `juiz_nota_geral` (de 1 a 10); `juiz_justificativa` (uma frase, com trechos de 8 palavras ou mais dos textos de referência trocados por "[trecho de fala omitido]"); `juiz_cego` (o pedido trouxe "Criador X" no lugar do nome) |

## O que não consta do repositório

- A ficha de estilo da A3 e a lista de trechos que a ficha cita (campos `ficha` e `ficha_acusa` do arquivo original), porque trazem citações literais das transcrições.
- O prompt completo enviado ao gerador, que inclui as transcrições. Os modelos das mensagens, com marcadores no lugar das transcrições, estão em `docs/mensagens_ao_gerador.md`.
- Os links de busca marcados como vídeo ou transcrição (`web_alerts`).
