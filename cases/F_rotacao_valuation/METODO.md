# Estudo F — método

> O método atual do estudo, escrito a partir do código (`src/engine/`) e do
> `config.yaml`. Sem resultados; o histórico de cada escolha está em
> `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do
> estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 simulação por cenário.
- **Abordagem**: quant/fatorial (fator valor) — **estudo quant de
  comparação**, não o caminho final do projeto (nº195).
- **Mecanismo**: rotativo — vende o que sai do top N e paga imposto de ganho
  de capital.
- **Pergunta**: girar a carteira para manter só as N mais baratas, em vez de
  nunca vender, melhora o ranking do E? E o que o sinal de valuation acrescenta
  ao efeito mecânico de girar (contra a rotação sorteada)?

## 2. Universo

- **Investível, pelo critério do NEFIN** (nº191), com preço nas três séries
  no mês e 1 classe por empresa (nº150) — o mesmo do A e do E.
- **Recorte próprio**: as empresas com a métrica calculável no mês, como no E
  (ver o `METODO.md` do E, seção 2).

## 3. Sinal / regra de decisão

O mesmo do E, sem nenhuma diferença: as 8 métricas na forma de rendimento,
com as mesmas colunas, cascatas, gates, pisos e tetos (ver o `METODO.md` do E,
seção 3); top N do ranking do mês, empate pela ordem do ticker; DCF e NAV
fora do estudo (o DCF está no H; o NAV não tem dado — nº222). A única
diferença para o E é o mecanismo da carteira (seções 4–5).

## 4. Regra de compra

- **Rodadas**: `Q` nos meses 3, 6, 9 e 12; `M` todo mês. Janela 1997-01 a
  2025-12, medida a partir do 1º mês de rodada.
- **Aporte**: dimensão de cenário (nº219) — R$ 4.000 (o nome de sempre, sem
  sufixo), 12.000 (o do cenário principal), 36.000 ou 60.000 por ano, dividido
  pelas rodadas (no `Q`, um quarto por rodada; no `M`, um doze avos). No bruto
  a quota não depende do aporte (nº218): os 6 brutos rodam só no aporte do config, e a
  interface reescala o R$ (nº219); com corretagem, cada aporte é um cenário (`_a<aporte>`).
- **Alvo da rodada**: o top N = 10 do ranking do mês (menos, se menos empresas
  têm a métrica).
- **Caixa da rodada** = aporte + provento creditado (só no `carteira`) + o
  valor das vendas da rodada, já sem corretagem e sem imposto + caixa parado.
- **Peso**: o caixa é dividido em partes iguais entre **todas** as empresas do
  alvo — as que já estavam na carteira e continuam no top N recebem a sua
  parte (a posição cresce), e as novas entram com a mesma parte. Não há
  rebalanceamento: a posição mantida não é vendida para igualar pesos.
- **Alvo vazio** (nenhuma empresa com a métrica): nada é comprado e o caixa
  espera, rendendo CDI.
- **Momento**: sinal e compra no fechamento do mesmo mês.

## 5. Regra de venda

- **Sair do top N** (`portfolio.simular_carteira_rotativa`, regra de venda padrão
  `RegraVenda()`, nº220): na rodada, toda
  posição fora do alvo é vendida **por inteiro**, ao preço do mês — exceto se o
  papel não teve negócio no mês: sem negócio não há preço para vender, e a
  posição espera a próxima rodada (nº167). Com o alvo vazio, todas as posições
  com negócio são vendidas.
- Fora das rodadas, nada é vendido por regra.
- **Fim da série de preço** (nº180), antes das vendas da rodada: (a) mesmo
  papel renomeado — migra com o custo de aquisição, não é venda; (b) outra
  classe da mesma empresa continua — venda ao último preço, que realiza ganho
  ou perda e entra no imposto do mês (fora de mês de rodada, o líquido espera
  a rodada em caixa); (c) sem sucessor — perda total, com o dinheiro que a base registra entrando
  como venda (nº298, como no A), e o custo de aquisição perdido vira prejuízo
  compensável.

## 6. Dividendos

Os 3 tratamentos do A: `nenhum` (série `EX_DIVIDENDO`, provento retirado),
`acao` (série `AJUSTADO`, reinvestido na própria ação) e `carteira` (série
`EX_DIVIDENDO`, provento creditado no mês da data-ex e aplicado na 1ª rodada a
partir desse mês, no alvo). Dividendo isento; JCP líquido do IR retido na
fonte (nº188), sem efeito no imposto de ganho de capital.

## 7. Custos e imposto

- **Imposto de ganho de capital** (nº48, nº187): 15% sobre o resultado
  líquido das vendas do mês (rodada e fim de série), depois de abater o
  prejuízo acumulado, sem limite de tempo; mês com prejuízo líquido não paga e
  acumula o prejuízo. Ganho de cada venda = valor vendido − corretagem da
  venda − custo de aquisição. Sem a isenção de R$ 20 mil por mês e sem
  day-trade. O imposto é **custo do mês** na quota (sai do valor antes do
  aporte), não um saque; ele e a corretagem são medido contra o capital do instante da rodada, carteira + aporte (nº227).
- **`bruto`**: sem custo de transação; **`corretagem`** (nº189/nº190): cada
  venda e cada compra de um ticker na rodada é 1 ordem (até 2N ordens por
  rodada); a corretagem de compra entra no custo de aquisição, a de venda
  reduz o valor de venda na apuração do ganho; tabela da Bovespa até 1999,
  R$ 20 em 2000–2009, R$ 10 em 2010–2018/08, zero depois, mais 5% de ISS; só
  em cada um dos 4 aportes da grade (nº219).
- Fora do modelo: emolumentos, spread, impacto e custódia — pesam mais aqui,
  que gira a carteira.

## 8. Réguas e inferência

- **`A_ref`**: o aleatório do A, que nunca vende (500 simulações).
- **`ROT_ref` — a rotação sorteada** (nº181): o mesmo motor rotativo, o mesmo
  N, a mesma regra de saída, o mesmo imposto e a mesma corretagem, com a ordem
  do ranking sorteada a cada rodada (o top N de uma ordem aleatória é um
  sorteio de N empresas no universo do A); 500 simulações. Separa o valor do
  sinal do efeito mecânico de girar. **Fração mecânica** = (rotação sorteada −
  A) ÷ (F − A).
- **F − E**: o CAGR do F menos o do E, na mesma métrica e no mesmo cenário (o
  E lido de `results/E_ranking_valuation/resumo_cenarios.csv`) — o efeito da
  rotação sobre o mesmo ranking.
- CDI e Ibovespa.
- **Inferência** (nº192): como no E, contra o A, a rotação sorteada e o CDI (o
  Ibovespa fica como régua descritiva); Romano-Wolf entre as 8 métricas do cenário e global; aleatorização
  contra as 500 simulações de cada régua aleatória. Sensibilidade do ranking
  como no E (sinal defasado, sem saltos de 3×, só 2010+).
- **CDI e Ibovespa**: no bruto, os índices, sem custo; no cenário com
  corretagem, as **réguas investíveis** (nº219), com os mesmos aportes e o
  custo que a pessoa física pagava para ter cada uma — o CDI pelo fundo DI de
  varejo até 2001 (3% a.a.) e pelo Tesouro Selic depois (custódia de 0,5% a
  0,2% a.a.); o Ibovespa pelo fundo indexado até 2008-11 (1,5% a.a.) e pelo
  BOVA11 depois (0,54% a 0,10% a.a., mais a corretagem da ordem de compra). O
  caixa parado da estratégia paga o mesmo carregamento do CDI investível (nº298, revisa a nº160).
- **Cenário principal** (nº219): `Q_carteira_corretagem_a12000`, N = 10 —
  trimestral, dividendo na carteira, com corretagem, R$ 12.000 por ano; os
  outros cenários, aportes e N são robustez. A inferência tem uma família de
  Romano-Wolf por aporte.

## 9. Parâmetros e onde mudar

| Chave do `config.yaml` | Efeito |
|---|---|
| `aliquota_ganho_capital` | alíquota do imposto (0,15) |
| `mecanismo_carteira` | gravado no `config_usado.json`; o motor rotativo vem de `tipo: ranking_rotativo` |
| `metricas` | as métricas rodadas |
| `dedupe_empresa` | `antes` (padrão) ou `depois` do ranking |
| `periodo_inicio`, `periodo_fim`, `n`, `aporte_anual` | como no E |
| `seed_base`, `n_sims` | semente e simulações (das réguas; o ranking roda 1) |
| `histerese_liquidez`, `remunerar_caixa_cdi`, `deslistagem` | como no A |

A compensação de prejuízo fica em `portfolio._liquidar_imposto_periodo`; a
venda bloqueada sem negócio usa `DadosPainelVetorizado.preco_negociado`.

## 10. Limitações próprias do estudo

- **A régua é uma só para as 8 métricas**, no universo do A: não reproduz a
  cobertura de cada métrica (o FCF Yield fica em caixa até 2006-05; a régua
  não) e, sorteando a cada rodada, gira quase a carteira inteira, contra o
  giro bem menor do ranking — paga mais imposto e mais corretagem.
- **Vender ao sair do top N** vende por qualquer motivo: preço que subiu (a
  tese se realizando), balanço novo, ou a empresa que saiu do universo — o F
  não distingue (a medição da nº200 separa esses casos).
- **Ranking relativo**, como no E: sempre há um alvo de N empresas, sem limiar
  absoluto.
- Imposto simplificado: 15% fixo, sem a isenção de R$ 20 mil, perda por
  deslistagem tratada como prejuízo comum.
- A venda espera o negócio: papel sem negócio no mês fica até a próxima
  rodada.
- As do E: gate de denominador, PEG e EV/Receita não são valuation, Lucro
  Residual em R$, universo pequeno em 1997–2000.
- **Imposto assimétrico** (limitação registrada, nº298): o imposto de ganho de capital é pago por este estudo e não pelo CDI, pelo Ibovespa nem pelas carteiras que nunca vendem (A, E e o J "nunca vende"); o arrasto joga contra a estratégia e é medido pela robustez posterior sem imposto (`--sem-imposto`).

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README); nº48–nº49 (motor rotativo e imposto),
nº167 (venda espera o negócio), nº181 (rotação sorteada), nº187 (imposto como
custo do mês na quota), nº190 (corretagem no custo de aquisição e na venda); as
do E (nº42–nº47, nº143, nº147, nº161, nº172, nº176, nº179); nº150, nº157,
nº159, nº160, nº168, nº169, nº170 (hipótese), nº180, nº188–nº192, nº195–nº196,
nº199–nº200 (F mantido; o G como próximo passo quant).

Aporte como dimensão de cenário, réguas investíveis e cenário principal: nº218–nº219; a regra de venda
como parâmetro do motor rotativo (o F é o padrão) e o G, a mesma estratégia com outra regra: nº220.
