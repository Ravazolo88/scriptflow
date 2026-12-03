# Pré-registro do N5: a A3 sem a ficha de estilo

Escrito em 17/11/2026 às 00:45. Escrito antes de gerar qualquer roteiro do N5 (existe só o teste de 2 roteiros da seção 1,
descartado).

O arquivo `pre-registro-e-enquadramento.md` está congelado e **não foi alterado**, e o `pre-registro-n3.md` também não. Este é
um adendo, com hash próprio registrado em `pre-registro.sha256` antes de rodar. Valem aqui as regras de execução do
`pre-registro-n3.md` (seções 1 e 2), o desvio de provedor de `desvio-n2-provedor.md` e o critério de faixa do N3.

**Por que o N5 existe.** O N3 deu à A3 as transcrições **além** da ficha e deixou explícito que isso não testa "no lugar da
ficha" (seção 5 do N3). O N5 é o teste que faltava: o estilista não roda, nenhuma ficha existe, e o redator lê as 12
transcrições, como a A1 lê. Se o roteiro da A3 ficar igual ao da A1 na régua, o que separava as duas vinha da ficha. Se
continuar diferente, vinha do resto da estrutura de vários agentes (pesquisa fixa, gancho escolhido, supervisor, instrução
de escrita, revisor).

---

## 1. Desenho

| Condição | Provedor | O que é | Roteiros |
|---|---|---|---|
| **A3-SF** | DeepInfra | A A3 da rodada **sem o estilista**: o nó sai do grafo (`construir(..., com_estilo=False)`, ablação que já existia) e o redator recebe as 12 transcrições (`A3_TRANSCRICOES_REDATOR=1`) no mesmo bloco "TRANSCRIÇÕES DE <criador>" da A3+T | até 420 (10 amostras; ver seção 4) |
| **A3-D** | DeepInfra | A A3 da rodada, sem mudança (controle). Já gerada no N3 | 420 já existentes |
| **A1-D** | DeepInfra | A A1 da rodada, sem mudança (controle). Já gerada no N2 | 420 já existentes |

Tudo o mais é idêntico à A3-D: gerador `deepseek/deepseek-v4.1-flash`, provedor `deepinfra/fp8`, temperatura 0,7, prompt
`p12`, saída em português, os mesmos 6 temas, o mesmo relatório de pesquisa fixo por tema, os 7 criadores, a mesma instrução
de escrita (`escrita.md`), o mesmo revisor. A3-D e A1-D não são regeradas: o N5 só gera a A3-SF. Pareamento por célula
(criador, tema, amostra).

**O que muda no pedido, exatamente** (conferido no teste da seção 1 abaixo):

- o estilista não roda, então `style_notes` fica vazio e **nenhuma ficha chega a nenhum agente**;
- o bloco de estilo, que na A3-D traz "FICHA DE ESTILO de <criador>: ...", passa a ser a frase fixa do código "Criador a
  imitar: <criador>. Não há ficha de estilo; use o que você já sabe sobre esse criador." (ela existe no código para a
  ablação sem estilo e **não foi alterada**). Vale para o estrategista (que escreve os ganchos) e para o redator. A frase
  convida o modelo a usar o que já sabe do criador, o que a A1 não faz; é uma diferença do pedido, anotada na seção 5;
- o redator recebe as 12 transcrições, o gancho e a pesquisa. O estrategista **não** recebe as transcrições (na A3 da
  rodada ele via só a ficha): os ganchos da A3-SF são escritos sem a fala do criador;
- o supervisor continua sendo um modelo que decide a rota; só deixa de ter o estilista entre as opções.

**Teste de 1 criador e 2 temas (descartado).** Feito em modo `--seco` (ManualDoMundo, temas "frango" e "emoji", arquivos
`_seco`, contador de gasto do seco). Conferido no pedido do redator: bloco "TRANSCRIÇÕES DE ManualDoMundo" com 12
transcrições; nenhuma ocorrência de "FICHA DE ESTILO"; a frase "Não há ficha de estilo" presente; campo `ficha` do
registro vazio. Os 2 roteiros terminaram (`stage = done`), DeepInfra em todas as chamadas, 11 chamadas por roteiro, custo
US$ 0,0097 e US$ 0,0121. Foram apagados e não entram em medida nenhuma. Prova em
`implementacao/experimentos/dados/165_teste_pedido_redator.txt` (pedido do redator do último teste).

---

## 2. Perguntas, medidas e critérios

Unidade: o criador. Faixa de 95% por reamostragem dos 7 criadores (10.000 vezes, semente 20261116), contagem "k de 7",
como no N3. Mesma régua, mesma escala e mesmas medidas por roteiro do `164_avaliar_n3.py`. O script de análise
(`165_avaliar_n5.py`) reproduz, antes de ler dado novo, os números de referência do N3: 64,8% (acerto da A3 da Morph),
43,6% (A3 com o ritmo sem pontuação), +0,151 (ritmo A3 − A1, concorrente mais perto) e 47,1% (A3 com travessão).

### Pergunta 1 (principal). O acerto da régua da A3 sem ficha fica igual ao da A1?

**Medida.** Acerto da régua completa, A3-SF menos A1-D, por criador. Ao lado, A3-SF menos A3-D (o que a ficha e a estrutura
faziam sobre o acerto).

| Resultado | Critério | Frase para a monografia |
|---|---|---|
| **Igual** | Faixa inteira dentro de ±7 pontos (e não "diferente") | "Sem a ficha de estilo e com as transcrições entregues ao redator, o acerto da A3 foi de [x]%, contra [y]% da A1 ([a] a [b] pontos de diferença), em [k] dos 7 criadores. Os dados não separam as duas." Sem frase de causa além de: "a diferença de acerto entre as arquiteturas não se sustenta quando o redator da A3 lê a fala real." |
| **Diferente** | Faixa inteira de um lado do zero **e** ao menos 6 de 7 criadores no mesmo sentido | "Mesmo sem a ficha, o acerto da A3 ficou [x] pontos [acima/abaixo] do da A1 ([a] a [b])." Sem frase de causa: o resto da estrutura não foi isolado |
| **Inconclusivo** | Qualquer outro caso, ou menos de 3 amostras completas | "A diferença foi de [x] pontos ([a] a [b]), e a faixa não permite afirmar que o acerto é igual nem que difere." |

A ordem de checagem é a do N3: "diferente" antes de "igual". A comparação com a A3-D usa os mesmos três resultados e diz o
que a retirada da ficha fez no acerto.

**Secundárias declaradas** (exploratórias, sem frase de causa): acerto com o ritmo sem pontuação e na régua só de palavras,
A3-SF contra A1-D e contra A3-D; proximidade ao perfil do criador pedido somando as quatro famílias (menor = mais perto). Se
acerto e proximidade andarem em sentidos diferentes, é escrito como em A3b e nenhum dos dois vira "adere mais".

### Pergunta 2. A distância de ritmo da A3 em relação aos outros criadores some sem a ficha?

**Medida.** Distância média de ritmo aos perfis dos outros seis criadores, A3-SF menos A1-D e A3-SF menos A3-D, por criador.
Limiar de 0,075 (o do N3). Conferência com a medida do 136 (concorrente mais perto) e a distância ao criador pedido.

| Resultado | Critério |
|---|---|
| **Igual** | Faixa inteira dentro de ±0,075 |
| **Maior / Menor** | Diferença de módulo ≥ 0,075, faixa inteira de um lado do zero **e** ao menos 6 de 7 no mesmo sentido |
| **Inconclusivo** | Qualquer outro caso |

Frase para "igual à A1" (A3-SF − A1-D): "Sem a ficha, a distância de ritmo da A3 em relação aos outros criadores ficou em
[x] da distância da A1 ([a] a [b]), e não se separou." Para "menor que a A3-D": "...caiu [x] em relação à A3 com ficha
([a] a [b]), em [k] dos 7 criadores." Nenhum dos dois permite "o ritmo vem da ficha" sem a ressalva da seção 5. No N3, a
diferença A3-D − A1-D na distância aos outros seis não se separou de zero (+0,077; −0,015 a +0,170); isso é reportado ao
lado e pesa na leitura: se a A3-D já não se separava da A1-D, "igual" aqui tem pouco a dizer sobre a ficha. Em
qualquer resultado vale a ressalva A6b (ritmo depende da pontuação).

### Pergunta 3. O travessão e o negrito ficam como na A1?

**Medida.** Porcentagem de roteiros com ao menos um travessão (e, em separado, com negrito). Duas comparações:

- **contra a A3-D** (a ficha estava lá): como no N3, "diminui" se a A3-SF tiver no máximo metade da porcentagem da A3-D,
  faixa da diferença abaixo de zero **e** queda em ao menos 6 de 7; "não diminui" se a faixa ficar dentro de ±10 pontos;
  "inconclusivo" nos demais casos;
- **contra a A1-D** (referência de 0,5%): "na faixa da A1-D" se a faixa da diferença ficar dentro de ±10 pontos; "acima da
  A1-D" se a faixa ficar acima de zero **e** 6 de 7 no mesmo sentido; "inconclusivo" nos demais.

Referências: A3-D 38,3% de roteiros com travessão; A3+T 12,4% (N3); A1-D 0,5%. Como a A3+T já mostrou queda com a ficha
presente, o N5 pergunta se a queda continua e chega ao nível da A1 quando a ficha sai. Negrito: a linha de base da
DeepInfra já é de 1,4% na A3-D; só os números são reportados se o critério de ±10 pontos valer sem objeto.

### Pergunta 4. A cópia literal dos vídeos de exemplo muda?

**Medida.** A mesma sobreposição literal da rodada (contenção sem bordões no criador pedido, *winnowing* 5/4) aplicada à
A3-SF, com A3-D, A1-D e A3 da Morph ao lado. Critério do N3: **mantém** se a média da A3-SF for ≤ 0,30% e menos de 1% dos
roteiros passarem de 5%; **aumenta** se a média for ≥ 0,50% ou 2% ou mais dos roteiros passarem de 5% e a cópia subir em
relação à A3-D em ao menos 6 de 7; **inconclusivo** nos demais. Secundária: trecho contínuo de 9 palavras ou mais com os
vídeos do criador pedido. Referência: 0,308% na A3+T, 0,290% na A3-D, 0,144% na A1-D.

### O que não é medido

A **nota do juiz** não é medida no N5: não há sessão do juiz prevista para ele, e nenhuma chamada de juiz, OpenAI ou
Anthropic é feita. Nada se escreve sobre nota.

---

## 3. Regras de execução, fixadas agora

- Nada no pedido, na ficha (inexistente aqui), na instrução de escrita, no revisor ou no supervisor é ajustado depois de ver
  saída.
- A geração é feita **por amostra**: a amostra 1 inteira (42 roteiros), depois a 2, e assim por diante. Qualquer interrupção
  deixa amostras completas.
- Paralelismo de no máximo 4 chamadas simultâneas (`RF_PARALELO=4`), com uma amostra por vez.
- A análise usa **todas as amostras completas nas três condições no momento da parada e nenhuma parcial**. Com menos de 3
  amostras completas, todas as perguntas ficam "inconclusivo".
- A parada por custo vale em dois níveis: um laço de gerar só começa uma amostra se o gasto acumulado do N5 mais o maior custo
  de amostra já observado (0,35 antes da primeira) couber em US$ 2,50; e o próprio gerador para ao chegar a US$ 2,50
  (contador próprio `dados/gasto_165_n5.json`, separado do da rodada e do do tema real).
- A geração do tema real (163) roda ao mesmo tempo, no mesmo provedor; o N5 não grava em arquivo dele.
- A3-D e A1-D entram só nas amostras em que as **três** condições têm os 42 roteiros terminados.

## 4. Custo estimado

Teste: US$ 0,0097 e US$ 0,0121 por roteiro (2 roteiros, a frio). Referência de outras condições da mesma A3 na DeepInfra:
A3+T US$ 0,0073 por roteiro (com estilista) e A3-D US$ 0,0064. Sem o estilista o pedido do redator é o da A3+T menos a ficha, e
o ganho de uma chamada (estilista) pode ser compensado por menos cache entre chamadas. Faixa esperada: **US$ 0,0073 a
0,011 por roteiro, ou US$ 0,31 a 0,46 por amostra de 42**. Os 420 roteiros custariam **US$ 3,1 a 4,6, acima do teto de US$
2,50**. O teto, portanto, é a regra que decide: **espera-se terminar com 5 a 8 amostras completas**, e não com 10. Isso é
declarado agora e não é falha do teste. Menos amostras alargam as faixas; se a faixa de uma pergunta ficar larga, o resultado
é "inconclusivo" pelo critério, sem reinterpretação.

## 5. O que não se conclui nem com o melhor resultado

- **"Igual à A1" não prova que a ficha era a diferença.** A A3-SF ainda difere da A1 por: pesquisa fixa por tema (a A1-D não
  recebe pesquisa), gancho escolhido pelo estrategista, supervisor, instrução de escrita (`escrita.md`), revisor e papéis
  diferentes no sistema. O N5 retira só a ficha. Para separar a pesquisa, a A1 com pesquisa (N2) é a comparação a ler ao
  lado, e não é parte dos critérios.
- **A frase "use o que você já sabe sobre esse criador"** está no pedido do redator e do estrategista da A3-SF e não está
  no da A1. É uma diferença de pedido que pode empurrar o redator para o conhecimento prévio do criador.
- **O estrategista também fica sem ficha**, e escreve os ganchos sem ver a fala do criador. O que muda na A3-SF é a ficha
  nos dois agentes, não só no redator.
- **O redator da A3-SF lê as 12 transcrições** (cerca de 13.000 *tokens* a mais que o da A3-D): efeito de tamanho de pedido
  não é separado.
- **Mudança de ritmo pode ser mudança de pontuação** (A6b).
- **A A3-SF não é uma quarta arquitetura** e não entra na comparação principal nem nas tabelas de custo; é uma condição
  adicional da A3, como a A3+T e a A1 com pesquisa.
- **Nada ordena as arquiteturas** nem diz qual roteiro é melhor. Vale para um provedor, um gerador, seis temas e um
  relatório de pesquisa por tema.
- Os códigos N5, A3-SF, A3-D não vão à monografia.

## 6. O que muda no texto em qualquer resultado

- **Trabalhos futuros.** A frase do N3 ("A substituição da ficha pelas transcrições, que permitiria isolar o efeito da
  ficha, não foi testada.") deixa de valer e é trocada por: "Foi testada, em condição adicional, a substituição da ficha de
  estilo pelas transcrições no redator da arquitetura multiagente." seguida do resultado, nas palavras do critério
  acima.
- **M9** ganha: "Outra condição adicional retira o estilista da A3 e entrega ao redator as transcrições dos vídeos de
  exemplo, sem ficha."
- O capítulo 5 descreve a condição à parte.

## 7. Comandos

Geração: `experimentos/165_n5_gerar.sh` (em segundo plano, log em `experimentos/dados/165_n5.log`). Avaliação, quando a
geração parar: `COM_RESERVA3=1 .venv/bin/python experimentos/165_avaliar_n5.py`, que grava `dados/165_n5_resultado.json` e
`dados/165_n5_saida.txt`.
