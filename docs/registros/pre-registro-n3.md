# Pré-registro do N3: a A3 com o redator lendo também as transcrições

Escrito em 16/11/2026 às 00:24. Escrito antes de gerar qualquer roteiro do N3.

O arquivo `pre-registro-e-enquadramento.md` está congelado e **não foi alterado**. Este é um adendo, com hash
próprio (registrar o SHA-256 dele em `pre-registro.sha256` antes de rodar). Valem aqui as nove regras da seção 0
daquele arquivo, sem exceção, e o desvio de provedor de `desvio-n2-provedor.md`.

**Por que o descarte deixa de valer.** O N3 tinha sido descartado por três motivos: seriam 126 roteiros (3 amostras),
com "inconclusivo" como resultado esperado; exigiria validar uma configuração nova; e a diferença que ele explicaria
(A3 − A1 = +6,0 no acerto) não é estável. Os dois primeiros caem com os fatos novos: a variável
`A3_TRANSCRICOES_REDATOR=1` existe no código desde 16/10, sem mudança a fazer, e custo e tempo permitem 10 amostras.
O terceiro continua verdadeiro, e por isso o N3 **não pergunta pelo acerto como questão principal**: pergunta pela
diferença de ritmo em relação aos outros criadores (+0,151; 0,082 a 0,222) e pelo travessão (47,1% contra menos de
1%), que são estáveis. Fica uma ressalva: o teste registrado como trabalho futuro era "transcrições no lugar da
ficha"; o que roda aqui é "transcrições além da ficha", e a frase de trabalhos futuros continua no texto (ver seção 6).

---

## 1. Desenho

| Condição | Provedor | O que é | Roteiros |
|---|---|---|---|
| **A3+T** | DeepInfra | A A3 da rodada com `A3_TRANSCRICOES_REDATOR=1`: o redator recebe a ficha de estilo, a pesquisa, o gancho, a instrução de escrita **e as 12 transcrições** | 420 (10 amostras) |
| **A3-D** | DeepInfra | A A3 da rodada, sem nenhuma mudança | 420 (10 amostras) |

**Por que a A3-D entra.** A A3 da rodada foi gerada na Morph. Comparar a A3+T só com ela misturaria o efeito das
transcrições com o do provedor, o mesmo problema que levou à A1-D no N2. Toda pergunta abaixo compara **A3+T com
A3-D**; a A3 da Morph aparece ao lado, sem critério.

**Por que 10 amostras.** Com 3, cada criador teria 18 roteiros por condição e a oscilação entre amostras, sozinha,
alargaria a faixa a ponto de o resultado esperado ser "inconclusivo", que foi o motivo do descarte. São 840 roteiros,
entre US$ 2,50 e US$ 4,20, cerca de 4 horas com 6 em paralelo, sem trabalho manual. A régua roda em minutos.

**Regras de execução, fixadas agora.**

- A geração do N3 só começa depois de terminada a geração da A1+P e da A1-D, para não disputar o limite do provedor.
- Gera-se **por amostra**: a amostra 1 das duas condições, depois a 2, e assim até a 10. Qualquer interrupção deixa
  amostras completas.
- A análise usa **todas as amostras completas nas duas condições às 12h de 17/11 e nenhuma parcial**. Com menos de 3
  amostras completas, todas as perguntas ficam "inconclusivo".
- Antes de gerar, um teste a seco com 2 roteiros da A3+T confere três coisas: o pedido do redator contém o bloco
  "TRANSCRIÇÕES DE <criador>" com as 12 transcrições, contém a ficha de estilo, e o *checkpoint* servido é o da
  rodada. Os 2 roteiros do teste a seco não entram em medida nenhuma. Se o bloco não estiver lá, o N3 não roda e
  volta a trabalhos futuros.
- Nada no pedido, na ficha ou na instrução de escrita é ajustado depois de ver saída.
- Pesquisa: o mesmo relatório fixo por tema da rodada, nas duas condições.
- Os scripts de análise precisam reproduzir, antes de receber dado novo: 64,8% (acerto da A3), 43,6% (A3 com o ritmo
  sem pontuação), +0,151 (distância de ritmo aos outros criadores, A3 − A1) e 47,1% (roteiros da A3 com travessão).
- Pareamento por célula (criador, tema, amostra) entre A3+T e A3-D. Unidade: o criador; faixa e contagem "k de 7"
  como na regra 4.

**Ordem de corte se o tempo apertar** (completa a do pré-registro): N5; o juiz do N3; as amostras 4 a 10 do N3; as
amostras 4 a 10 do juiz. O N1 e a sessão mínima do juiz para o N2 e o N4 não se cortam por causa do N3.

---

## 2. Conferência prévia: os provedores e o objeto de cada pergunta

Lida antes das perguntas, com critério fixado agora.

**Equivalência dos provedores na A3.** A3-D menos A3 da Morph, no acerto da régua, com o mesmo critério do desvio do
N2: **equivalentes** se a faixa inteira ficar dentro de ±7 pontos; **diferentes** se a faixa ficar inteira de um lado
do zero com ao menos 6 de 7 criadores no mesmo sentido; **inconclusivo** nos demais casos. Em qualquer resultado, as
conclusões do N3 ficam restritas a A3+T contra A3-D. Reportar ao lado, sem critério, o travessão e a distância de
ritmo aos outros criadores na A3-D e na A3 da Morph.

**A diferença de ritmo existe na DeepInfra?** A3-D menos A1-D, na família ritmo, distância média aos perfis dos
outros seis criadores (referência na Morph: +0,151; 0,082 a 0,222). Se a faixa não ficar inteira acima de zero, a
pergunta 1 fica **sem objeto** e é escrita assim: "Gerada em outro provedor, a diferença de ritmo entre a A3 e a A1
foi de [x] ([a] a [b]) e não se manteve separada de zero." No livro, A6 desce de "Indica" para "Não permite" e ganha
a ressalva do provedor.

**O travessão existe na DeepInfra?** Se menos de 20% dos roteiros da A3-D tiverem travessão, a pergunta 3 fica sem
objeto e só os números são reportados.

---

## 3. As cinco perguntas

### Pergunta 1 (principal). A diferença de ritmo da A3 muda quando o redator lê a fala real?

**Medida.** Na família ritmo, distância média do roteiro aos perfis dos outros seis criadores, A3+T menos A3-D, por
criador. É a medida em que a A3 se separa da A1 (A6 do livro). O limiar de 0,075 é metade da diferença original.

| Resultado | Critério | Frase para a monografia | Livro de afirmações |
|---|---|---|---|
| **Diminui** | Diferença ≤ −0,075, com a faixa inteira abaixo de zero **e** ao menos 6 de 7 criadores no mesmo sentido | "Quando o redator da A3 recebe também as transcrições dos vídeos de exemplo, a distância de ritmo em relação aos outros criadores diminui [x] ([a] a [b]), em [k] dos 7 criadores. Os dados indicam que essa marca da A3 está ligada ao fato de o redator escrever sem as transcrições." | Nova linha A13, Indica. A6 ganha a remissão. P6 continua com o "não escrever" (a ficha seguia no pedido) |
| **Não muda** | Faixa inteira dentro de ±0,075 | "Entregar as transcrições ao redator da A3, além da ficha de estilo, não mudou a distância de ritmo em relação aos outros criadores ([x]; [a] a [b]). A marca de ritmo da A3 se mantém mesmo com a fala real à vista de quem escreve, e sua origem, entre a ficha, a instrução de escrita e o encadeamento das etapas, não foi isolada." | A13, Firme (o empate). Sai da lista de hipóteses "o redator não vê a fala real" como explicação do ritmo |
| **Aumenta** | Diferença ≥ +0,075, com a faixa inteira acima de zero **e** ao menos 6 de 7 | "Com as transcrições entregues também ao redator, a distância de ritmo da A3 em relação aos outros criadores aumentou [x] ([a] a [b])." Sem frase de causa | A13, Firme (o número); causa "Não permite" |
| **Inconclusivo** | Qualquer outro caso, ou pergunta sem objeto pela seção 2 | "A diferença foi de [x] ([a] a [b]), e a faixa não permite afirmar que a marca de ritmo muda nem que se mantém." | A13, Não permite |

**Secundárias declaradas**, em uma tabela, sem frase de causa: a distância de ritmo ao criador pedido (referência
A3 − A1: +0,013); o acerto com o ritmo medido sem ponto nem vírgula, para A1-D, A3-D e A3+T (referências na Morph:
A1 44,9%, A3 43,6%); A3+T menos A1-D na distância aos outros criadores. Em qualquer resultado, a frase de A6b vai ao
lado: a diferença de ritmo depende da pontuação, e uma mudança aqui pode ser mudança no hábito de pontuar.

### Pergunta 2. O acerto da régua e a proximidade ao perfil mudam?

**Medida.** Acerto da A3+T menos o da A3-D, por criador, com os mesmos limiares da pergunta (b) do N2.

| Resultado | Critério | Frase | Livro |
|---|---|---|---|
| **Muda** | Faixa inteira de um lado do zero **e** ao menos 6 de 7 criadores no mesmo sentido | "Com as transcrições entregues também ao redator, o acerto da A3 passou de [x]% para [y]% ([a] a [b] pontos de diferença), em [k] dos 7 criadores." | Nova linha A14, Firme. A1 do livro (não se separam) ganha a remissão |
| **Não muda** | Faixa inteira dentro de ±7 pontos | "O acerto da A3 não mudou quando o redator recebeu também as transcrições ([x] ponto; [a] a [b])." | A14, Firme (o empate) |
| **Inconclusivo** | Qualquer outro caso | "A diferença foi de [x] pontos ([a] a [b]), e a faixa não permite afirmar que o acerto muda nem que se mantém." | A14, Não permite |

Dada a instabilidade já vista (A3 do livro: a diferença entre A3 e A1 muda de +0,6 a +11,9 conforme o criador
retirado), o resultado esperado aqui é "inconclusivo". Ele não é a pergunta principal.

**Secundárias declaradas**, em tabela, sem frase de causa: a distância ao perfil do criador pedido somando as quatro
famílias (referência A3 − A1: −0,144; −0,302 a +0,032), marcada como exploratória, como A3b; o acerto na régua só de
palavras (referências: A1 46,5%, A3 38,3%); A3+T menos A1-D nas três réguas. Se acerto e proximidade andarem em
sentidos diferentes, isso é escrito como em A3b e nenhum dos dois vira "adere mais".

### Pergunta 3. O travessão e o negrito diminuem?

**Medida.** Porcentagem de roteiros com ao menos um travessão, A3+T menos A3-D, por criador. O negrito segue a mesma
conta (roteiros com marcação de negrito), e o critério vale para cada um em separado.

| Resultado | Critério | Frase | Livro |
|---|---|---|---|
| **Diminui** | A3+T com no máximo metade da porcentagem da A3-D, faixa da diferença inteira abaixo de zero **e** queda em ao menos 6 de 7 criadores | "Com as transcrições entregues também ao redator, os roteiros da A3 com travessão passaram de [x]% para [y]% ([a] a [b] pontos). A ficha de estilo continuava no pedido; sua presença, portanto, não basta para produzir o travessão quando quem escreve tem a fala real à vista." | P7 ganha a linha, Firme (a contagem). A causa continua "Hipótese", e o "não escrever" de P7 fica |
| **Não diminui** | Faixa da diferença inteira dentro de ±10 pontos | "Entregar as transcrições ao redator não reduziu o travessão nos roteiros da A3 ([x]% contra [y]%; [a] a [b] pontos)." Sem frase de causa | P7 ganha a linha, Firme (a contagem). Nada muda na causa |
| **Inconclusivo** | Qualquer outro caso, ou sem objeto pela seção 2 | Só os dois números | P7 ganha os números |

**Atenção ao que este teste alcança.** Como a ficha continua no pedido, **nenhum resultado permite escrever "a ficha
é a origem do travessão"**. Se o travessão não diminui, o resultado é compatível com a ficha como origem e também com
a pesquisa, que já se sabe pesar (de 50,8% para 17,5% sem ela). Se diminui, o que se mostra é o contrário do que a
hipótese pediria: a ficha estava lá e o travessão caiu.

### Pergunta 4. A nota do juiz da A3 sobe?

**Medida.** dT = A3+T − A3-D, na sessão única, nos blocos em que o N3 entra (seção 4). Mesma conta e mesmo limiar de
0,20 do N4. Lida **depois** dos resultados J0 a J4 do pré-registro.

**Condição de objeto.** A pergunta só tem objeto se a A3-D ficar abaixo da A1-D na mesma sessão e nos mesmos blocos
(dD = A3-D − A1-D com a faixa inteira abaixo de zero). Com três blocos, isso pode não aparecer mesmo que a diferença
exista; nesse caso o resultado é "inconclusivo".

| Resultado | Critério | Frase | Livro |
|---|---|---|---|
| **Sobe** | dD com faixa abaixo de zero; dT ≥ +0,20 com a faixa inteira acima de zero | "Quando o redator da A3 recebe também as transcrições, a nota sobe [x] ponto ([a] a [b])." Se A3+T − A1-D tiver faixa incluindo o zero, acrescentar: "e deixa de se separar da nota da A1 ([y]; [c] a [d])". Fecho: "Os dados indicam que parte da nota menor da A3 acompanha o fato de o redator escrever sem as transcrições." | A7 ganha a linha, Indica. J5 continua "Hipótese". A10 mantém o "não escrever" |
| **Não muda** | dD com faixa abaixo de zero; dT entre −0,10 e +0,10 com a faixa incluindo o zero | "Entregar as transcrições ao redator não mudou a nota da A3 ([x]; [a] a [b]). A nota menor se mantém com a fala real à vista de quem escreve, e sua origem não foi isolada." | A7 ganha a linha, com verbo "Não permite" para a causa |
| **Cai** | dD com faixa abaixo de zero; dT ≤ −0,20 com a faixa inteira abaixo de zero | "Com as transcrições entregues também ao redator, a nota da A3 caiu [x] ponto ([a] a [b])." Sem frase de causa | A7 ganha a linha, Firme (o número) |
| **Inconclusivo** | Qualquer outro caso, inclusive dD com faixa incluindo o zero, J0 no pré-registro, ou menos de 3 blocos com o N3 | "Com as transcrições entregues também ao redator, a diferença de nota foi de [x] ponto ([a] a [b]), e a faixa não permite afirmar que a nota muda." | A7 como estiver depois do N4; acrescentar que o teste foi feito e não separou |

Reportar dT por criador e a versão sem Você Sabia? e Drauzio, onde a diferença original se concentra (A8).

### Pergunta 5. A cópia literal dos vídeos de exemplo aumenta?

**Medida.** A mesma medida de sobreposição literal com os vídeos de exemplo do criador usada na rodada (K1 a K3),
aplicada a A3+T, A3-D e A1-D. Referências: 0,19% a 0,24% nos roteiros; 0,09% a 0,15% entre dois vídeos reais do mesmo
criador; um roteiro em 2.099 acima de 5%.

| Resultado | Critério | Frase | Livro |
|---|---|---|---|
| **Mantém** | Sobreposição média da A3+T ≤ 0,30% **e** menos de 1% dos roteiros acima de 5% | "Com as transcrições entregues também ao redator, os roteiros da A3 repetem literalmente [x]% dos vídeos de exemplo, na mesma ordem de grandeza das demais condições." | K1 ganha a linha, Firme. K5 fica como está |
| **Aumenta** | Sobreposição média ≥ 0,50% **ou** 2% ou mais dos roteiros acima de 5%, **e** aumento em relação à A3-D em ao menos 6 de 7 criadores | "Com as transcrições entregues também ao redator, a repetição literal dos vídeos de exemplo passou de [x]% para [y]%, e [n] roteiros passaram de 5%." | K1 ganha a linha, Firme. K5 passa a valer só para as cinco condições da rodada, dito na frase |
| **Inconclusivo** | Qualquer outro caso | Reportar os números das três condições, sem a frase de ordem de grandeza | K1 ganha os números |

Secundária declarada: a contagem de trechos de 9 palavras ou mais em comum, separando a fórmula de fechamento do
Paulo Jubilut (K4), e as sequências de 5 palavras do roteiro que estão nos vídeos de exemplo e na ficha (referência
da A3: 0,390% e 0,316%), marcadas como exploratórias.

---

## 4. Como o N3 entra na sessão única do juiz (N4)

- A A3+T e a A3-D entram **só nos blocos das amostras 1, 2 e 3**, como a A3 sem pesquisa. São 84 chamadas a mais por
  bloco: os três primeiros blocos passam a 294 chamadas cada (A1, A1-D, A1+P, A3, A3 sem pesquisa, A3-D, A3+T), e os
  blocos 4 a 10 ficam com 168, como estavam depois do desvio de provedor. Mínimo da sessão: 882 chamadas.
- Só três blocos porque a cota do juiz é o recurso escasso e as perguntas do N2 e do N4, já registradas, têm
  prioridade. O custo disso está declarado na pergunta 4: com três blocos, "inconclusivo" é provável.
- Dentro do bloco, todas as chamadas, as do N3 incluídas, são embaralhadas juntas com a semente 20261116. O juiz não
  recebe a condição do roteiro.
- **A sessão não começa o bloco 1 antes de existirem as amostras 1 a 3 da A3+T e da A3-D** (cerca de 1 h 15 min de
  geração). Um bloco só entra na análise do N3 se tiver as duas condições completas.
- Se, quando este arquivo for congelado, a sessão já tiver começado, o N3 entra nos três primeiros blocos ainda não
  iniciados, e não se reabre bloco concluído. Se sobrarem menos de três, a pergunta 4 fica "inconclusivo".
- As 252 chamadas a mais dependem da autorização do Pedro, como o restante da cota. Sem autorização, o N3 roda só
  com a régua e a pergunta 4 não é respondida, o que é escrito assim.
- Nenhuma nota é olhada antes do corte de 17/11, 12h. As medidas dA, dP, dR e dS do pré-registro não mudam de
  definição; a única mudança para elas é a ordem das chamadas dentro dos três primeiros blocos.
- Medidas novas: dT = A3+T − A3-D; dD = A3-D − A1-D; A3+T − A1-D; e, só descritiva, A3-D − A3 da Morph (o efeito do
  provedor na nota).

---

## 5. O que não se conclui nem com o melhor resultado

- **"Além da ficha" não testa "no lugar da ficha".** Nas duas condições a ficha está no pedido do redator. O N3 mede
  o efeito de acrescentar as transcrições; nada diz sobre o que a ficha faz sozinha, nem se ela é dispensável.
- **A origem do ritmo, do travessão ou da nota continua sem ser isolada.** Entre a ficha, a instrução de escrita, o
  gancho, a pesquisa e o encadeamento das etapas, nenhum é retirado aqui. "O ritmo vem da ficha" e "o travessão vem
  da ficha" continuam proibidos.
- **O redator da A3+T lê mais texto.** O pedido dele passa de cerca de 7.500 para cerca de 13.000 *tokens*, e a fala
  do criador aparece duas vezes (inteira nas transcrições e em trechos na ficha). Um efeito pode vir do tamanho do
  pedido ou da repetição, e não de "ver a fala real".
- **Mudança de ritmo pode ser mudança de pontuação.** A família ritmo depende do ponto e da vírgula, que nos vídeos
  vêm do transcritor e nos roteiros, do gerador (A6b).
- **A A3+T não é uma quarta arquitetura** e não entra na comparação principal nem nas tabelas de custo. É uma
  condição adicional sobre a A3, como a A1 com pesquisa é sobre a A1.
- **Nada ordena as arquiteturas** nem diz qual roteiro é melhor. A instabilidade da régua entre combinações de
  famílias (A4 e A5) continua valendo.
- Vale para um provedor (DeepInfra), um gerador, seis temas e um relatório de pesquisa por tema. A A3 da rodada foi
  gerada em outro provedor, e a comparação com ela é só de referência.
- A nota do juiz mede semelhança com os vídeos de referência segundo o juiz. Se subir, não se escreve que o roteiro
  "melhorou"; e a justificativa do juiz não serve de evidência do motivo (J4).

---

## 6. O que muda no texto em qualquer resultado

- **Trabalhos futuros.** A frase do pré-registro é trocada por: "Foi testada a entrega das transcrições ao redator da
  arquitetura multiagente em conjunto com a ficha de estilo. A substituição da ficha pelas transcrições, que
  permitiria isolar o efeito da ficha, não foi testada."
- **M9** ganha uma frase a mais: "Outra condição adicional entrega ao redator da A3 as transcrições dos vídeos de
  exemplo, além da ficha de estilo."
- **Capítulo 5.** A descrição do redator ("não recebe as transcrições; recebe a ficha, que descreve o estilo e cita
  trechos curtos dos vídeos") vale para a A3 da rodada; a condição adicional é descrita à parte.
- A conta D4 (tamanho de frase declarado nas fichas contra o do roteiro) continua a ser feita. Ela não gera nada e
  olha a ficha por outro caminho.
- Os códigos N3, A3+T e A3-D não vão à monografia.

---

## 7. Cronograma do N3

| Quando | O quê |
|---|---|
| 16/11, antes de gerar | Congelar este arquivo (hash); scripts conferidos nos quatro números antigos; teste a seco de 2 roteiros da A3+T |
| 16/11, depois de terminar a A1+P e a A1-D | Gerar as amostras 1 a 3 das duas condições (cerca de 1 h 15 min); em seguida, as amostras 4 a 10 (cerca de 3 h) |
| 16/11, quando as amostras 1 a 3 existirem | A sessão do juiz pode começar o bloco 1 |
| 17/11, 12h | Corte único: régua com as amostras completas, juiz com os blocos completos. Preencher as frases |
| 17 e 18/11 | Escrita. Nenhum teste novo |
