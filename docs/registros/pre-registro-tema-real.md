# Pré-registro: roteiro e vídeo original no mesmo tema (pergunta do orientador)

Escrito em 16/11/2026, **antes de fazer a pesquisa e de gerar qualquer roteiro deste teste**. Congelado por hash em
`pre-registro.sha256`.

## Pergunta

Sobre um tema que o criador de fato tratou, o roteiro gerado é atribuído ao criador tantas vezes quanto o vídeo
original sobre esse tema? O assunto ajuda os dois textos igualmente; a diferença que sobra entre eles é de estilo.

## Material

- Os 30 vídeos do N1 (6 criadores, 5 cada; o Átila não tem vídeo novo). Nenhum deles participou da construção da
  régua, da geração ou do julgamento: não estão nos vídeos de exemplo nem nos de referência, e o código confere isso.
- Um tema por vídeo, em `implementacao/experimentos/dados/163_temas_reais.json`, escrito como assunto neutro, sem
  expressões do vídeo. Conferido por código: **nenhuma sequência de 4 palavras em comum** entre o tema e a transcrição;
  as sequências de 3 palavras em comum são nomes próprios ou termos do assunto (por exemplo, "bernie madoff",
  "câncer de mama", "erro 404").
- O gerador não sabe que o vídeo existe: recebe só o tema e o nome do criador, como na rodada.

## Geração

A1, A2 e A3 da rodada, sem mudança, na DeepInfra (o provedor da rodada não serve mais o modelo; a equivalência entre
provedores foi conferida no N2), temperatura 0,7, **5 amostras**: 30 temas × 3 arquiteturas × 5 = 450 roteiros. Cada
tema é pedido só para o criador do vídeo. A pesquisa de cada tema é feita uma vez e entregue igual à A2 e à A3.

## Controles de vazamento (aplicados antes da geração e depois dela)

1. **Pesquisa.** Para cada tema, a pesquisa é feita antes de gerar. Ela é **refeita** (uma vez, com o canal do criador
   excluído da consulta) se: (a) algum link devolvido for do YouTube, do site ou das redes do criador, ou de página de
   transcrição ou legenda; ou (b) a contenção do relatório na transcrição do vídeo original (impressões digitais de
   5 palavras, como no cap. 4) passar de 2%. Se persistir depois de refeita, o tema sai das condições A2 e A3 e isso é
   registrado.
2. **Roteiros.** Depois de gerar: contenção de cada roteiro na transcrição do vídeo original. Referência: a
   sobreposição natural entre vídeos reais do mesmo criador (0,09% a 0,15%). Se a média de uma arquitetura passar de
   1% ou mais de 2% dos roteiros passarem de 5%, a leitura do teste ganha a ressalva de que houve cópia do original, e
   os roteiros acima de 5% são listados.

## Medidas (régua de quatro famílias, perfil dos 104 vídeos de referência; os 30 vídeos não estão no perfil)

- Acerto do vídeo original (30 vídeos) e acerto dos roteiros de cada arquitetura (150 por arquitetura).
- Diferença roteiro − original, por criador (média dos 5 temas; cada tema é a média das 5 amostras), com faixa de 95%
  reamostrando os 6 criadores e a contagem de criadores em cada sentido.
- Secundária, descritiva: o mesmo na régua só de palavras.

## Leitura

| Resultado | Critério (por arquitetura) | Frase |
|---|---|---|
| **Perto do original** | Faixa de roteiro − original inclui o zero **e** média ≥ −10 pontos | "No mesmo tema, os roteiros da [arquitetura] foram atribuídos ao criador em [x]%, e o vídeo original em [y]%; a diferença ([d]; [a] a [b]) não se separa de zero." |
| **Abaixo do original** | Faixa inteira abaixo de zero | "No mesmo tema, os roteiros da [arquitetura] foram atribuídos ao criador menos vezes que o vídeo original ([d]; [a] a [b]), em [k] dos 6 criadores." |
| **Inconclusivo** | Qualquer outro caso | Os dois números e a faixa, sem frase de causa |

A comparação entre arquiteturas neste teste é só descritiva: com 6 criadores, nenhuma ordem entre elas é afirmada.

## O que não se conclui

- Nada sobre o Átila.
- Que o roteiro "imita bem" o vídeo: o teste mede atribuição ao criador, não semelhança de conteúdo.
- Nada sobre o juiz: este teste não passa pelo juiz (fica para depois, se houver cota).
