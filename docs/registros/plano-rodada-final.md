# Plano da rodada final: opções, custo e tempo

Escrito para a reunião com o orientador, para decidir **quantos temas e quantas amostras** e **como o juiz avalia**. Custos medidos nos testes, na configuração atual (provedor Morph):

| Arquitetura | Custo por roteiro | Tempo por roteiro (mediana) |
|---|---|---|
| A1 · LLM com exemplos | US$ 0,0007 | 9 a 16 s |
| A2 · Agente único | US$ 0,002 | 30 a 34 s |
| A3 · Multiagente | US$ 0,0035 | 73 a 76 s |
| Controles (genérico, sem a lista) | US$ 0,0005 | 17 a 18 s |

Uma combinação criador × tema × amostra nas três arquiteturas custa cerca de **US$ 0,006**.

Os 10 temas atuais já têm pesquisa congelada. Se a opção for 5 temas, eles saem dos 10, sem gasto novo de pesquisa.

## 1. Temas × amostras (7 criadores, 3 arquiteturas)

| Opção | Roteiros das arquiteturas | Controles (3 amostras) | Geração (Morph) | Plano B (DeepInfra, ≈ 2,9×) | Tempo de geração |
|---|---|---|---|---|---|
| A · 10 temas × 3 amostras (desenho atual) | 630 | 420 | ≈ US$ 1,5 | ≈ US$ 4,4 | ≈ 1h15 |
| B · 10 temas × 5 amostras | 1.050 | 420 | ≈ US$ 2,3 | ≈ US$ 6,7 | ≈ 2h |
| C · 5 temas × 10 amostras (sugestão do coorientador) | 1.050 | 210 | ≈ US$ 2,2 | ≈ US$ 6,4 | ≈ 2h |

- **A:** mais variedade de assunto, menos repetições de cada geração; com 3 amostras, a oscilação de cerca de 20 pontos entre amostras fica pouco medida.
- **B:** as duas coisas, ao custo de mais roteiros para o juiz.
- **C:** mede melhor a consistência de cada geração (é o que o coorientador quer saber); o resultado vale para 5 assuntos.

## 2. Juiz

O Sonnet, pelo uso da conta, não permite fixar a temperatura. O coorientador sugeriu temperatura 0 e **10 avaliações por texto, com média**.

| Opção | Chamadas na opção A | Na opção B | Na opção C | Observação |
|---|---|---|---|---|
| Juiz 1× em cada roteiro das arquiteturas + genérico | 840 | 1.260 | 1.155 | o desenho atual |
| Juiz 10× em todos | 8.400 | 12.600 | 11.550 | **estoura a cota de uso**: a conta bateu o limite de 5 horas com bem menos que isso |
| **Juiz 10× numa amostra e 1× no resto (recomendado)** | 840 + 1.890 | 1.260 + 1.890 | 1.155 + 1.890 | 10× nos 210 roteiros de uma amostra (1 por criador × tema × arquitetura), como na conta do coorientador (70 textos × 10); mede a variação do juiz e cabe na cota em dois ou três dias |
| Modelo por API com temperatura 0 | 840 a 1.260 | — | — | custa, precisa ser de outra família que o gerador e exige refazer a validação do juiz |

## 3. Calendário

- **Sexta à tarde:** ajustar o script à opção escolhida (o número de amostras é um parâmetro; temas é uma lista).
- **Sábado:** geração em lotes, um por vez (A: ≈ 1h15; B ou C: ≈ 2h), e as contas do capítulo 6, sem custo.
- **Sábado e domingo:** juiz em lotes, respeitando a cota.
- **Segunda:** resultados para escrever o capítulo 6.

## 4. O que já está pronto

- Contas do capítulo 6 pré-registradas no script, testadas num ensaio de 6 roteiros.
- Pesquisa congelada dos 10 temas.
- Provedor único (Morph), com o plano B testado.
- Temperatura 0,7 justificada pela varredura de 0,0 a 1,3.
