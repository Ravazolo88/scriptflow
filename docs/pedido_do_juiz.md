# Pedido do juiz da rodada final (modelo)

O juiz é o Claude Sonnet 5.5, chamado uma vez por roteiro, de uma pasta vazia, pela linha de comando `claude -p`. Ele é o objeto de estudo da segunda contribuição do trabalho (a forma de verificar a aderência ao estilo de cada criador). O código está em `experimentos/101_rodada_final.py` (função `juiz`) e em `experimentos/98_divergencias_tags_voz.py` (`SIS_SIM`, `_prompt`, `sonnet`).

## Como a chamada é feita

```text
claude -p --model claude-sonnet-5-5 --tools "" --setting-sources "" --strict-mcp-config --no-session-persistence --output-format json --system-prompt-file <arquivo com a mensagem de sistema>
```

- execução em pasta vazia (diretório temporário `juiz_claude_vazio`), com o pedido do usuário pela entrada padrão;
- tempo limite de 300 s, até 3 tentativas e 6 chamadas em paralelo;
- temperatura e demais parâmetros de amostragem não são ajustáveis pelo `claude -p`: valem os padrões da ferramenta, que não ficaram registrados;
- a versão do `claude` usada na rodada de 09/11/2026 não foi gravada (ver `docs/versoes.md`).

## Mensagem de sistema

```text
Você avalia se um roteiro de vídeo curto soa como UM criador de conteúdo específico. Você recebe textos reais desse criador e um roteiro escrito para soar como ele. Julgue só o ESTILO de fala, comparando com os textos reais: jeito de abrir o vídeo, ritmo e tamanho das frases, como fala com quem assiste, expressões e marcas de fala, e a estrutura (como conduz e fecha). Não julgue o assunto nem se o roteiro é bom. Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.
```

## Mensagem do usuário (modelo)

O nome do criador é trocado por "Criador X" (juiz cego). As referências são os 12 primeiros vídeos que nenhum gerador leu (reservados para a avaliação: `holdout.json`, `reserva2.json` e `reserva3.json`, nessa ordem) do criador do roteiro, sem etiquetas. Essas transcrições não estão no repositório; no modelo aparecem como marcadores.

```text
Criador: Criador X

Texto real 1 de Criador X:
{transcrição do 1º vídeo reservado para a avaliação}

Texto real 2 de Criador X:
{transcrição do 2º vídeo reservado para a avaliação}

(...)

Texto real 12 de Criador X:
{transcrição do 12º vídeo reservado para a avaliação}

### Roteiro escrito para soar como Criador X
{roteiro gerado}

O quanto este roteiro soa como Criador X?
```

## Resposta esperada

Um objeto JSON com `nota_geral` (de 1 a 10) e `justificativa` (uma frase). As notas e as justificativas da rodada estão em `dados/roteiros/` (campos `juiz_nota_geral` e `juiz_justificativa`). As justificativas citam trechos dos textos de referência; os trechos de 8 palavras ou mais foram substituídos por "[trecho de fala omitido]".
