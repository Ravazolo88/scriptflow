# Variantes de prompt (16/10, experimentos/100)

Ligadas por PROMPT_VERSAO=p1, p2, p3 ou p123. Só os arquivos presentes aqui substituem os de prompts/.
Cada uma muda uma coisa em relação à v2:

- p1: tamanho do roteiro = o típico do criador (informado no pedido), no lugar do 150 a 250 fixo;
- p2: sem o molde de vídeo de rede social ("Reels e Shorts"); abrir e fechar como o criador abre e fecha;
- p3: humor, ironia, analogias, apartes e comentários sobre si entram na lista do que reproduzir;
- p123: as três juntas.
- p12: p1 + p2, sem o p3 (escolhida para a A2 e a A3 depois da etapa 1: o p3 não mostrou ganho).

## Nome das versões (17/10)

Uma versão se chama **base + acréscimos** (ex.: "p12", "v2 +tags +cartão"), e a arquitetura vem à parte.
O piloto de 07/10 usava outro sistema: C0a/C0b = v2; C2 = v2 +tags +cartão com saída com tags; C7 = v2
+tags +cartão; C8 = C7 +expressões. A tabela completa está em `acompanhamento/ACOMPANHAMENTO.md`, aba Contexto.
Antes de rodar qualquer versão nova: `python experimentos/checar_nunca_instruidos.py` (nenhum prompt pode
pedir os traços selados).
