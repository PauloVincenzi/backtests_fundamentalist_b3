# Estudo A — método

> O método atual do estudo, escrito a partir do código (`src/engine/`) e do
> `config.yaml`. Sem resultados; o histórico de cada escolha está em
> `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do
> estudo (nº196).

## 1. Rótulo

- **Natureza**: aleatório — 500 simulações Monte Carlo.
- **Abordagem**: régua.
- **Mecanismo**: nunca vende.
- **Pergunta**: um sorteio uniforme de N empresas por rodada, sem nenhum
  critério, bate o CDI e o Ibovespa? É o chão de comparação do projeto: os
  outros estudos são medidos pelo excesso sobre ele, na mesma janela e no mesmo
  cenário.

## 2. Universo

- **Investível, pelo critério do NEFIN** (nº191): no ano t, as ações com
  volume diário acima de R$ 500 mil (nominais) em mais de 80% dos pregões de
  t−1 (a janela começa na listagem, se ela foi em t−1), com o 1º pregão antes
  de dezembro de t−1. A lista do ano usa só dados de t−1; vem da Etapa D do
  notebook do universo e define as linhas da `base_final`.
- **No mês**: linha na `base_final`, `COT__SITUACAO_PRECO = com_preco` e preço
  > 0 nas três séries (bruto, ex-dividendo e ajustado) — o mesmo universo nos
  três tratamentos de dividendo (`universe.construir_universo`).
- **1 classe por empresa** (nº150): entre as classes elegíveis da empresa
  (`CAD__ID_EMPRESA`), a de maior volume financeiro nos 12 meses que terminam
  no mês; empate pelo ticker em ordem alfabética; a classe do mês anterior só
  é trocada quando outra a supera em mais de 1,5× (histerese). Calculada uma
  vez sobre a base inteira (`universe.escolher_classe_por_empresa`).
- **Recorte próprio**: nenhum — o universo inteiro.

## 3. Sinal / regra de decisão

Nenhum sinal. Sorteio uniforme, sem reposição dentro da rodada, entre as
empresas elegíveis do mês (`selection.selecionar_aleatorio`). A simulação i
usa a semente `seed_base + i`; a simulação ilustrativa (composição e
auditoria), a `seed_base`.

## 4. Regra de compra

- **Rodadas**: `Q` nos meses 3, 6, 9 e 12; `M` todo mês
  (`portfolio.calendario_rodadas`). Janela 1997-01 a 2025-12; cada cenário é
  medido a partir do seu 1º mês de rodada (no `Q`, março de 1997).
- **Aporte**: dimensão de cenário (nº219) — R$ 4.000 (o nome de sempre, sem
  sufixo), 12.000 (o do cenário principal), 36.000 ou 60.000 por ano, dividido
  pelas rodadas (no `Q`, um quarto por rodada; no `M`, um doze avos). No bruto
  a quota não depende do aporte (nº218): os 6 brutos rodam só no aporte do config, e a
  interface reescala o R$ (nº219); com corretagem, cada aporte é um cenário (`_a<aporte>`).
- **Caixa da rodada** = aporte + provento creditado (só no `carteira`) + caixa
  parado + venda ao último preço por fim de série (seção 5).
- **N e peso**: sorteia até N = 10 empresas e divide o caixa da rodada em
  partes iguais entre elas, com compra fracionária.
- **Menos de N elegíveis**: divide entre as que houver; nenhuma: o caixa espera
  a próxima rodada com elegível.
- **Recompra**: empresa sorteada que já está na carteira recebe a sua parte, e
  a posição cresce.
- **Caixa parado** rende o CDI (`remunerar_caixa_cdi: true`): o caixa do fim
  de um mês rende o CDI do mês seguinte; no cenário com corretagem, menos o
  carregamento do CDI investível sobre o saldo do início do mês, a mesma conta
  da régua (nº298).
- **Momento**: o sorteio usa o universo do mês, e a compra é ao preço de
  fechamento do mesmo mês.

## 5. Regra de venda

- **Nunca vende** por regra de seleção (decisão de design nº1): a carteira
  cresce a cada rodada.
- **Fim da série de preço** (nº180, `deslistagem.py`), no mês seguinte ao
  último preço da Economatica: (a) mesmo papel com ticker renomeado — a posição
  migra para o ticker novo pelo valor ao último preço; (b) outra classe da
  mesma empresa segue negociando por mais de 3 meses — venda ao último preço, e
  o caixa volta à rodada pelo sorteio; (c) sem sucessor (falência, fechamento
  de capital, incorporação por outra empresa) — perda total, com o dinheiro que
  a base registra creditado em caixa: a amortização ou restituição de fator 1
  com data-ex do último mês com preço a 3 meses depois (até 1,05 × o preço) e
  os proventos com data-ex até 3 meses depois do último preço (nº298); na
  auditoria da simulação, `saida_resgate_periodo` registra o total recebido, e a
  parte de provento também aparece em `dividendos_periodo` (o caixa a recebe uma
  vez só). A
  classificação (b) olha a classe irmã até 3 meses depois do mês da saída, um
  substituto do tipo do evento, que o investidor conhecia na data. Mês sem negócio
  dentro da vida do ticker não é saída: a posição fica marcada pelo último
  preço.

## 6. Dividendos

| | `nenhum` | `acao` | `carteira` |
|---|---|---|---|
| série de preço | `EX_DIVIDENDO` | `AJUSTADO` | `EX_DIVIDENDO` |
| provento em dinheiro | registrado e retirado; a quota mede só o preço | reinvestido na própria ação, pela série | creditado em caixa no mês da data-ex e aplicado na 1ª rodada a partir desse mês (no `M`, no próprio mês), pelo sorteio |

- Provento em dinheiro: dividendo, JCP, amortização, restituição e rendimento.
  Mês da data-ex = o do 1º pregão da B3 depois da data-com (`DATA_EX_1`; os
  dias com Ibovespa, nº298). O valor por ação é conferido contra o fator de
  ajuste da Economatica (nº168; na unit sem k, a BBTG11, vale sempre o
  implícito no fator) e convertido para a base de unidades da série pela razão
  EX/BRUTO do dia da data-com: a do fim do mês vezes o fator dos eventos
  estruturais do mês com data-ex depois da data-com (nº159, nº298). A razão
  inclui a cisão e a subscrição, a convenção da série: o provento anterior a
  uma cisão é reduzido pela fração de valor que ficou na empresa. No mês sem
  negócio vale a razão do último mês com negócio, dividida pelos fatores dos
  eventos com data-ex entre o fim dele e a data-com (a razão carregada já leva os
  eventos posteriores); provento com data-ex depois do último preço só entra no
  dinheiro da perda total (seção 5).
- **JCP líquido** do IR retido na fonte (nº188): 15%, e 17,5% para data-com a
  partir de 2026-01-01; no `acao`, a posição é corrigida no mês da data-ex por
  c = 1 − alíquota × (1 − fator do evento). Dividendo é isento.
- Eventos estruturais já estão nas séries; cisão e subscrição não viram
  posição nem aporte próprios (nº152).

## 7. Custos e imposto

- **`bruto`**: sem custo de transação.
- **`corretagem`** (nº189/nº190, `custos.py`): cada compra de um ticker na
  rodada, e cada venda por fim de série (b), é 1 ordem. Corretagem pelo mês da
  ordem, mais 5% de ISS: tabela da Bovespa até 1999-12; R$ 20 por ordem de
  2000-01 a 2009-12; R$ 10 de 2010-01 a 2018-08; zero a partir de 2018-09. Na
  compra, a parte do ticker paga a corretagem e o resto compra ações
  (V + corretagem(V) = parte); parte que não cobre a corretagem não vira ordem,
  e o dinheiro espera em caixa. Com a parte fixa, o resultado depende do aporte: o cenário com
  corretagem roda nos 4 aportes da grade (nº219). Na quota, a corretagem é custo do mês, medido contra o capital do instante da rodada, carteira + aporte (nº227).
- **Imposto**: nenhum. O A não vende por regra, e a venda ao último preço por
  fim de série (b) não paga imposto de ganho de capital no motor que nunca
  vende.
- Fora do modelo: emolumentos e taxa de liquidação da B3, spread, impacto de
  mercado e custódia.
- **Quota**: retorno do mês = valor antes do aporte (já sem os custos do mês,
  com o provento reinvestido no `carteira`) ÷ valor depois do aporte do mês
  anterior (nº168, nº187).

## 8. Réguas e inferência

- O A é a régua dos outros estudos: o runner o roda dentro de cada um como
  `A_ref`. Aqui ele é comparado com CDI e Ibovespa (retorno total; com corretagem,
  as réguas investíveis, abaixo).
- Distribuição das 500 simulações: mediana e p10/p90 da quota; CAGR,
  volatilidade, drawdown, Sharpe, Sortino e Calmar saem da quota mediana, a
  partir do 1º mês de rodada.
- **Inferência** (nº192): excesso de log-retorno mensal da quota mediana sobre
  a referência, anualizado; bootstrap estacionário (bloco médio de 12 meses,
  10.000 réplicas, os mesmos índices para todas as séries), studentizado pelo
  erro de Newey-West (12 defasagens), H0 imposta por centragem, p unilateral;
  t de Newey-West pela normal como conferência; IC de 90% e 95%; menor excesso
  detectável com 80% de poder; Romano-Wolf no cenário e global, Holm como
  conferência; janela comum aos 12 cenários. Também os blocos de 12 meses não
  sobrepostos vencidos.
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
| `periodo_inicio`, `periodo_fim` | janela da simulação |
| `n` | empresas sorteadas por rodada (1 a 40) |
| `aporte_anual` | R$ por ano, dividido pelas rodadas |
| `seed_base`, `n_sims` | sementes e número de simulações |
| `histerese_liquidez` | histerese da escolha de classe por empresa |
| `remunerar_caixa_cdi` | caixa parado rende CDI |
| `deslistagem` | `sucessao` (nº180) ou `perda_total` (sensibilidade) |
| `dedupe_empresa` | sem efeito no sorteio (só no ranking do E e do F) |

Os 12 cenários vêm de `config.CENARIOS` (frequência × dividendo × custo).
Constantes no código: `universe.JANELA_LIQUIDEZ_MESES`;
`deslistagem.JANELA_RENOMEACAO_MESES`, `RAZAO_PRECO_RENOMEACAO`,
`SOBREVIDA_MINIMA_MESES`; `custos.REGIMES_HISTORICOS`, `custos.ISS`;
`portfolio.ALIQUOTAS_IR_JCP`; `robustez.N_BOOTSTRAP`, `BLOCO_MEDIO`,
`DEFASAGENS_NW`. O critério do NEFIN (`NEFIN_LIMIAR_VOLUME_DIA`,
`NEFIN_FRACAO_PREGOES`, `NEFIN_CORRIGIR_IPCA`, `NEFIN_PRIMEIRO_ANO`) fica no
notebook do universo: mudá-lo exige refazer a Etapa D e a consolidação.

## 10. Limitações próprias do estudo

- Universo pequeno em 1997–2000 (12 a 26 empresas por ano no NEFIN nominal): N
  = 10 cobre boa parte dele, e as simulações se parecem nesses anos.
- Sorteio uniforme por empresa: a pequena pesa como a grande, e o A não é o
  Ibovespa.
- Nunca vende: a carteira chega a centenas de posições e se aproxima de um
  índice de pesos iguais por data de compra.
- Incorporação por outra empresa é perda total quando a base não registra o
  pagamento (a base não traz o tipo do evento; o dinheiro que ela registra é
  creditado, nº298) — conservador. A versão com a (c) ao último preço é
  robustez posterior (nº282, nº298), sem veredito próprio.
- A empresa (e a regra de 1 classe por empresa) segue o cadastro de hoje.
- Sem imposto na venda por fim de série (b); corretagem com parte fixa, calculada em cada aporte da grade (nº219).

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README); nº149 (frequências), nº150 (1 classe por
empresa), nº155 (R$ constantes), nº157 (A como régua), nº159 (séries de preço),
nº160 (tratamentos de dividendo), nº167–nº168 (motor na base Economatica,
quota), nº169 (janela), nº170 (hipótese), nº172 (guarda de ajuste
inconsistente), nº180 (fim de série), nº187–nº192 (imposto e custo na quota,
JCP líquido, corretagem, universo NEFIN, inferência), nº195–nº196 (rótulo e
este arquivo).

Aporte como dimensão de cenário, réguas investíveis e cenário principal: nº218–nº219.
