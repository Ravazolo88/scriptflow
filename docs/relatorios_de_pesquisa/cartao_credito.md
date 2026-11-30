# Relatório de pesquisa: O funcionamento do cartão de crédito

Identificador do tema na rodada: `cartao_credito`. Relatório produzido uma vez por tema, pelo pesquisador do sistema (gerador mais a busca Tavily), e usado igual pela A2 e pela A3 (a A1 não pesquisa, exceto na condição adicional `com_pesquisa`). São textos da web, não falas de criadores. Links que levam a vídeos foram retirados.

## Buscas feitas

- como funciona o cartão de crédito passo a passo
- cartão de crédito taxa de juros rotativo Brasil média 2024
- bandeiras de cartão de crédito como funciona rede adquirente emissor
- taxa de intercâmbio MDR parcelamento sem juros cartão de crédito custo lojista Brasil
- história do cartão de crédito Diners Club 1950 Frank McNamara origem
- fatura fechamento vencimento ciclo cartão de crédito limite rotativo parcelado diferença
- Abecs 2025 volume transacionado cartões crédito participação no consumo Brasil dados
- estudo comportamento gasto cartão de crédito dor de pagar Prelec Simester psicologia consumo
- fraude cartão de crédito chargeback segurança chip tokenização Banco Central perdas
- IOF cartão de crédito rotativo alíquota 2025 imposto sobre operações financeiras parcelado
- juros rotativo cartão 2025 2026 Banco Central média anual dados recentes
- CET custo efetivo total cartão de crédito anuidade tarifas resolução Banco Central
- parcelamento sem juros peculiaridade brasileira origem cartão de crédito por que só no Brasil
- Peic CNC endividamento famílias 2025 cartão de crédito principal tipo de dívida percentual

## Relatório

# O funcionamento do cartão de crédito — relatório de pesquisa

## 1. Explicação geral

### 1.1 O que é, na prática
O cartão de crédito é um **meio de pagamento que embute uma linha de crédito pré-aprovada**. O banco (ou instituição de pagamento) define um limite que o portador pode gastar ao longo de um ciclo; as compras são acumuladas em uma fatura mensal, que deve ser paga até a data de vencimento. Se o pagamento for integral e pontual, **não há juros** — o custo é apenas o tempo entre a compra e o vencimento (na prática, algo entre ~30 e 40 dias, dependendo do dia da compra em relação ao fechamento do ciclo). Se o pagamento for parcial, o saldo restante é financiado a juros.

Fontes: [Serasa](https://www.serasa.com.br/credito/blog/cartao-de-credito-o-que-e-e-como-funciona), [Nubank](https://blog.nubank.com.br/cartao-de-credito-como-funciona), [Meu Bolso em Dia](https://meubolsoemdia.com.br/Materias/parcelamento-no-cartao-de-credito).

### 1.2 O modelo de quatro partes
O mercado funciona em um **arranjo de pagamento** com quatro papéis (e um quinto opcional, o processador/subadquirente):

| Participante | Papel |
|---|---|
| **Portador** | Quem usa o cartão; tem relação contratual com o emissor |
| **Emissor** | Banco/fintech que emite o cartão, define limite, aprova ou nega compras e cobra a fatura |
| **Bandeira** | Dona do arranjo (Visa, Mastercard, Elo, Amex); define regras e opera a rede que conecta emissores e adquirentes — não processa o pagamento diretamente |
| **Adquirente (credenciadora)** | Contrata o lojista, fornece a maquininha, processa a transação e liquida a venda perante o emissor, repassando o dinheiro ao lojista |

Fonte: [TKI Tecnologia](https://tkitecnologia.io/blog/o-que-e-adquirencia), [InfinitePay](https://www.infinitepay.io/blog/bandeiras-de-cartao).

### 1.3 O fluxo de uma compra
1. **Captura**: o cartão é inserido, aproximado (NFC) ou digitado no checkout.
2. **Roteamento**: a adquirente identifica a bandeira e encaminha o pedido pela rede dela.
3. **Autorização**: o emissor confere limite, regras antifraude e status do cartão, e devolve "aprovada" ou "negada".
4. **Confirmação**: a resposta volta pelo mesmo caminho até o terminal.
5. **Liquidação**: dias depois, o emissor paga a adquirente, que credita o lojista descontando sua remuneração.

O ciclo de autorização leva, em média, **cerca de dois segundos**. O chip (circuito integrado) armazena dados e faz as verificações de segurança; a senha autoriza o acesso a essas informações.

Fontes: [Nubank](https://blog.nubank.com.br/cartao-de-credito-como-funciona), [Wikipédia](https://pt.wikipedia.org/wiki/Cart%C3%A3o_de_cr%C3%A9dito), [TKI](https://tkitecnologia.io/blog/o-que-e-adquirencia).

### 1.4 O ciclo da fatura e as três formas de pagar
- **Fatura aberta**: recebe compras do ciclo atual. **Fatura fechada**: valor consolidado; compras posteriores caem na fatura seguinte.
- No vencimento, o portador escolhe: **valor total** (sem juros), **valor mínimo** (o restante entra no **crédito rotativo**) ou **parcelamento da fatura** (parcelas fixas, juros em geral menores que o rotativo).
- O limite é liberado proporcionalmente ao que foi pago: fatura de R$ 1.000 com pagamento de R$ 700 libera R$ 700 e mantém R$ 300 em rotativo, com juros.

Fonte: [Nubank – fatura](https://blog.nubank.com.br/fatura-do-cartao-de-credito-como-ler-a-sua), [Nubank – mínimo e parcelamento](https://blog.nubank.com.br/parcelar-minimo-cartao), [Serasa](https://www.serasa.com.br/credito/blog/cartao-de-credito-o-que-e-e-como-funciona).

### 1.5 De onde vem o dinheiro do emissor
O emissor ganha principalmente com: (a) **juros** do rotativo e do parcelamento; (b) **anuidade** e tarifas; (c) **tarifa de intercâmbio** (parte da MDR paga pelo lojista); (d) **IOF** e outros encargos repassados; (e) receitas de antecipação de recebíveis e de produtos associados. O lojista paga a **MDR** (Merchant Discount Rate), descontada no momento da liquidação — o lojista simplesmente recebe menos do que vendeu, não uma fatura separada.

Fonte: [TKI – MDR](https://tkitecnologia.io/blog/o-que-e-taxa-mdr), [Cora](https://www.cora.com.br/blog/taxa-mdr).

---

## 2. Fatos e exemplos concretos

### 2.1 Escala do mercado brasileiro (dados Abecs)
- Em **2025**, os cartões (crédito, débito e pré-pago) movimentaram **R$ 4,5 trilhões**, alta de 10,1% sobre 2024, em **48,1 bilhões de transações** — média de **132 milhões de operações por dia**.
- O **crédito** concentrou **R$ 3,1 trilhões** (+14,5%), contra R$ 1 trilhão no débito e R$ 397 bilhões no pré-pago.
- **Pagamento por aproximação**: R$ 1,9 trilhão (+31%), equivalente a **73,6% das compras** com cartão — em dezembro de 2020 era apenas 5,4%.
- **Parcelado sem juros** respondeu por **42,6% do valor transacionado no crédito**; 64,2% das compras parceladas foram em até seis vezes.
- **Inadimplência do cartão de crédito** em 9% (dez/2025), contra ~7% da carteira total de pessoas físicas.
- Número de cartões ativos no Brasil: **~463 milhões** (235 mi de crédito, 154 mi de débito, 74 mi pré-pagos), com 45,7 bilhões de transações (dados BCB citados pela InfinitePay).

Fontes: [Abecs (release PDF)](https://abecs.org.br/storage/releases/26/01KH6JE3264GSN5Q3PDGEC909D.pdf), [Panorama Abecs](https://panoramaabecs.com.br/economia-pagamentos-cartoes-brasil-2025-dados-abecs), [Finsiders](https://finsidersbrasil.com.br/estudos-e-relatorios/cartoes-movimentam-r-45-tri-em-2025-alta-de-101-ante-2024-diz-abecs), [Abecs 3T25 (PDF)](https://abecs.org.br/storage/sector_balances/23/01KABN6058KGHQGZQAZ6RHBFGR.pdf), [InfinitePay](https://www.infinitepay.io/blog/bandeiras-de-cartao).

### 2.2 O custo do crédito rotativo
- **Setembro de 2024**: juros médios do rotativo para pessoas físicas a **438,42% ao ano** — maior patamar do ano; dezembro de 2023 havia registrado 442,1%.
- **Agosto de 2025**: **451,5% ao ano** (+5,3 p.p. no mês), segundo o Banco Central.
- **Novembro (dados BC)**: rotativo a **440,5% a.a.** e parcelado a **181,2% a.a.**; juro total do cartão em 91,2% a.a.
- Referências mais recentes de série do BC apontam rotativo em torno de **451,7% a.a. (15,29% ao mês)** e parcelamento em **193% a.a. (9,37% ao mês)**.

Fontes: [Agência Brasil](https://agenciabrasil.ebc.com.br/economia/noticia/2024-10/juros-do-cartao-de-credito-rotativo-sobem-para-4384-ao-ano), [CNN Brasil](https://www.cnnbrasil.com.br/economia/macroeconomia/taxa-de-juros-do-cartao-de-credito-alcanca-maior-patamar-de-2024-para-cliente-rotativo), [Agência Brasil 2025](https://agenciabrasil.ebc.com.br/economia/noticia/2025-09/juros-do-cartao-de-credito-rotativo-avancam-e-chegam-4515-ao-ano), [CNN – 440,5%](https://www.cnnbrasil.com.br/economia/money/macroeconomia/juro-medio-do-rotativo-do-cartao-de-credito-sobe-a-4405-ao-ano-diz-bc), [Money Care](https://moneycare.studiomoob.com/blog/juros-do-cartao-de-credito).

### 2.3 O teto de 100% (Lei 14.690/2023, vigente desde jan/2024)
A lei do Desenrola estabeleceu que o **total da dívida (juros + encargos) não pode ultrapassar 100% do valor original** — se a dívida era R$ 100, o máximo é R$ 200. Não vale para dívidas anteriores a janeiro de 2024. O BC esclarece que taxas anuais de 400%+ são **extrapolação estatística do juro mensal**, não descumprimento da lei.

Fontes: [Idec](https://idec.org.br/dicas-e-direitos/teto-de-juros-do-cartao-de-credito-conheca-mudancas-nos-limites-do-rotativo), [Times Brasil/CNBC](https://timesbrasil.com.br/brasil/bc-juro-medio-do-rotativo-do-cartao-de-credito-cai-a-4245-ao-ano-em-janeiro), [CNN](https://www.cnnbrasil.com.br/economia/money/macroeconomia/juro-medio-do-rotativo-do-cartao-de-credito-sobe-a-4405-ao-ano-diz-bc).

### 2.4 Exemplo numérico de custo para o lojista
Numa venda de **R$ 300 em 6x sem juros** com MDR de 4,99%, a maquininha retém R$ 14,97; se o lojista antecipar os recebíveis a 1,99% ao mês, o custo sobe para **R$ 34,82 (11,6% da venda)**. Faixas típicas de MDR: débito 0,8%–1,5%; crédito à vista 2%–4%; parcelado 3,5% a mais de 6%. Médias observadas pelo BC no 2º semestre de 2025: **2,10% no crédito e 1,08% no débito**.

Fontes: [VendaSimples](https://vendasimples.com.br/blog/vender-parcelado-sem-juros-compensa), [Vindi](https://blog.vindi.com.br/mdr-a-taxa-das-credenciadoras-que-virou-comodity), [Cora](https://www.cora.com.br/blog/taxa-mdr), [TKI](https://tkitecnologia.io/blog/o-que-e-taxa-mdr).

### 2.5 O parcelado sem juros é uma peculiaridade brasileira
Surgiu nos anos 1990 como substituto do **cheque pré-datado**, herdeiro do crediário dos anos 1950 e de um ambiente de inflação alta. O **"parcelado lojista"** é financiado pela loja (que paga MDR maior e espera as parcelas); no **"parcelado emissor"**, quem financia é o banco do cliente, que cobra juros dele. Dados: 75% dos brasileiros já usaram parcelamento sem juros (Datafolha, 2022); a CNC estima que ~90% do faturamento médio anual do varejo passe pelo parcelado sem juros (cerca de R$ 2,8 trilhões).

Fontes: [UOL Economia](https://economia.uol.com.br/noticias/redacao/2023/08/21/como-parcelamento-sem-juros-surgiu-no-brasil.htm), [Meu Bolso em Dia](https://meubolsoemdia.com.br/Materias/parcelamento-no-cartao-de-credito), [Portal do Comércio/CNC](https://portaldocomercio.org.br/parcelamentosemjuros), [VendaSimples](https://vendasimples.com.br/blog/vender-parcelado-sem-juros-compensa).

### 2.6 História
O **Diners Club** foi lançado em **8 de fevereiro de 1950** por Frank McNamara, Ralph Schneider, Matty Simmons e Alfred Bloomingdale, depois que McNamara esqueceu a carteira em um restaurante de Nova York — o primeiro cartão de uso múltiplo do mundo. No Brasil, a marca chegou em **1957** (filial do Diners) e o primeiro cartão com crédito rotativo foi lançado em **1968 pelo Bradesco** (cartão ELO).

Fontes: [Diners Club](https://www.dinersclub.com/about-us/history), [Diners Club US](https://www.dinersclubus.com/home/about/dinersclub/story), [Cadernos Jurídicos TJSP (PDF)](https://www.tjsp.jus.br/download/EPM/Publicacoes/CadernosJuridicos/06cad69.pdf?d=639015213428469362).

### 2.7 Comportamento: a "dor de pagar"
A literatura de economia comportamental mostra que o cartão **dissocia o momento do consumo do momento do pagamento**, reduzindo o desconforto psicológico ("pain of paying", Prelec & Loewenstein, 1998) e produzindo o "monopoly money effect" (Raghubir & Srivastava, 2008). Prelec & Simester (2001) e um estudo do MIT citado na literatura indicam que consumidores gastam **12% a 18% mais** com cartão do que com dinheiro no mesmo supermercado.

Fontes: [ANPEC (PDF)](https://www.anpec.org.br/sul/2026/submissao/files_I/i6-685771d2199320c73c7f6935be300157.pdf), [Be Budget Today](https://bebudgettoday.com/pt/a-dor-de-pagar).

### 2.8 Endividamento das famílias
A PEIC/CNC aponta **82% das famílias endividadas** (ago/2026, recorde da série iniciada em 2010) e **85% das famílias endividadas citando o cartão de crédito** como uma de suas dívidas (fev/2026). A Serasa registrou **81,3 milhões de inadimplentes**, dos quais 26,3% com dívidas bancárias e de cartão.

Fontes: [G1/CNC](https://g1.globo.com/economia/noticia/2026/08/06/endividamento-das-familias-bate-recorde-pelo-6o-mes-seguido-e-chega-a-82percent-diz-cnc.ghtml), [Portal do Comércio](https://portaldocomercio.org.br/economia/cnc-endividamento-das-familias-bate-novo-recorde-historico-em-fevereiro), [Blog do IBRE/FGV](https://blogdoibre.fgv.br/posts/expansao-mais-cara-do-credito-familias), [Serasa](https://www.serasa.com.br/credito/blog/cartao-de-credito-o-que-e-e-como-funciona).

### 2.9 Segurança, contestação e chargeback
O **chargeback** é a reversão de uma transação após contestação do titular — por fraude, compra não reconhecida, produto não entregue, item divergente ou cobrança duplicada. Envolve banco, bandeira, adquirente e lojista, e pode levar semanas ou meses. Os prazos atuais ficam a cargo dos instituidores de arranjo, com brechas que chegam a **540 dias**; o Banco Central abriu consulta pública (encerrada em novembro) para rever as regras, incluindo casos de falência e recuperação judicial. Para o lojista, o chargeback gera perda de receita, taxas, multas e risco de descredenciamento pelas bandeiras.

Fontes: [Finsiders](https://finsidersbrasil.com.br/reportagem-exclusiva-fintechs/novas-regras-de-chargebacks-de-cartoes-de-credito-dividem-bancos-e-bandeiras), [Stark Bank](https://blog.starkbank.com/o-que-e-chargeback), [SPC Brasil](https://www.spcbrasil.com.br/blog/chargeback), [Serasa Experian](https://www.serasaexperian.com.br/conteudos/chargeback-e-a-mais-nova-camada-de-protecao-em-transacoes-feitas-via-cartao).

### 2.10 Transparência de custo e impostos
- **CET (Custo Efetivo Total)**: obrigatório desde a Resolução CMN 3.517/2007, consolidada pela **Resolução CMN 4.881/2020** (vigente desde 1º/2/2021). Deve incluir juros, tarifas, tributos, seguros e demais despesas, ser informado antes da contratação e detalhado por componente.
- **IOF**: no rotativo/cheque especial, **0,38% + 0,0082% ao dia**; compras internacionais no cartão, **3,5%** (alíquota elevada de 3,38% para 3,5% em 2025, com a redução gradual até 2028 interrompida).

Fontes: [Resolução BCB 3.517 (PDF)](https://www.bcb.gov.br/pre/normativos/res/2007/pdf/res_3517_v2_l.pdf), [Resolução CMN 4.881 – resumo](https://pt.linkedin.com/pulse/resolu%C3%A7%C3%A3o-cmn-4881-custo-efetivo-total-cet-nas-de-cr%C3%A9dito-lacerda), [ABBC](https://abbc.org.br/in-bcb-no-83-esclarece-sobre-o-calculo-do-custo-efetivo-total-cet), [Nubank – IOF](https://blog.nubank.com.br/qual-valor-do-iof), [Barbieri Advogados](https://www.barbieriadvogados.com/iof).

---

## 3. Limitações do tema e das fontes

1. **Taxas médias ≠ taxa do seu cartão.** Os 400%+ ao ano do rotativo são médias do sistema e extrapolações de juros mensais para o ano; a taxa efetiva está na fatura de cada cliente e pode variar enormemente (cartões de loja e financeiras chegam a patamares acima de 1.000% a.a. segundo o Idec). Usar a média como se fosse universal distorce o argumento.
2. **Extrapolação anual exagera a percepção.** Como o BC registra, o consumidor costuma ficar no rotativo por dias ou semanas, não 12 meses. A taxa anualizada serve como referência de velocidade, não como custo típico realizado.
3. **Dados de mercado são agregados e mudam rápido.** Os números da Abecs e do BC são revisados e atualizados mensalmente; qualquer cifra precisa ser datada. Além disso, parte das fontes consultadas traz projeções e datas posteriores à coleta, exigindo checagem na fonte primária (BCB, Abecs).
4. **MDR e intercâmbio não têm tabela única.** Variam por contrato, bandeira, porte do lojista, modalidade e negociação — os intervalos citados são faixas de mercado, não tarifas reguladas (exceção: teto de 0,5% no débito e 0,7% no pré-pago desde 2023).
5. **Causalidade entre cartão e endividamento é discutível.** A própria Abecs argumenta que o parcelado sem juros tem baixa participação no saldo da carteira e que a inadimplência do cartão (9%) está próxima da média de outras modalidades. A correlação "85% dos endividados citam o cartão" não prova que o cartão seja a causa do superendividamento — pode ser o instrumento por onde dívidas de outras origens passam.
6. **O teto de 100% tem escopo limitado.** Não retroage a dívidas anteriores a jan/2024 e não impede que o custo total ainda dobre o valor original; além disso, o parcelamento da fatura pode ser mais barato, mas também consome limite e prolonga a dívida.
7. **Efeitos comportamentais são experimentais.** Os estudos de "dor de pagar" medem disposição a pagar em contextos específicos; transportar os 12%–18% de diferença para o consumo cotidiano brasileiro é uma extrapolação.
8. **Regulação em movimento.** As regras de chargeback estão em revisão no BC, e o IOF sofreu alterações em 2025 com disputa judicial (STF). Normas citadas podem estar defasadas rapidamente.
9. **Assimetria de perspectivas.** Boa parte do material disponível é produzido por emissores, adquirentes e entidades setoriais (Nubank, InfinitePay, Abecs, Vindi), com interesse comercial no tema. Dados de órgãos públicos (BCB, CMN) e de entidades de defesa do consumidor (Idec) ajudam a equilibrar, mas ainda há pouca literatura acadêmica brasileira independente e atualizada sobre o assunto.
10. **O tema não se esgota no cartão "clássico".** Cartões de loja, cartões consignados, pré-pagos, carteiras digitais e BNPL têm regras e custos distintos, e generalizações a partir do cartão bancário tradicional podem induzir a erro.
