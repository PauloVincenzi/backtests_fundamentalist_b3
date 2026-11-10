# Estudo D — método

> O método atual do estudo, escrito a partir do código (`src/engine/`) e do
> `config.yaml`. Sem resultados; o histórico de cada escolha está em
> `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do
> estudo (nº196).

## 1. Rótulo

- **Natureza**: aleatório — 500 simulações Monte Carlo.
- **Abordagem**: condicionamento (timing pelo valuation do mercado agregado).
- **Mecanismo**: nunca vende.
- **Pergunta**: comprar só quando o mercado está "barato", e esperar em CDI
  quando está "caro", melhora o sorteio do A?

## 2. Universo

- **Investível, pelo critério do NEFIN** (nº191), com preço nas três séries
  no mês e 1 classe por empresa (nº150) — o mesmo do A (ver o `METODO.md` do
  A, seção 2).
- **Recorte próprio**: nenhum por empresa; o recorte é no tempo — nos meses
  "caros" ninguém é elegível.
- **Janela**: a simulação começa em **1999-01**; o sinal usa métricas desde
  1997-01 (`inicio_metricas`) e exige 24 meses de histórico antes da 1ª
  classificação (nº169). O `A_ref` roda na mesma janela de 1999.

## 3. Sinal / regra de decisão

- **Earnings yield mediano do mercado** (`timing.construir_serie_spread`):
  em cada mês, a mediana do E/P (lucro de 12 meses dos controladores ÷ valor
  de mercado — a coluna `valor_P_L` do motor, nº179) entre as empresas
  escolhidas do mês com E/P > 0. O piso do P/L (P/L ≤ 1, ou E/P ≥ 1, fica fora)
  vale aqui também.
- **Spread** = earnings yield mediano − CDI do mês anualizado
  ((1 + CDI do mês)¹² − 1).
- **Classificação** (`timing.classificar_mercado_barato`): o mês é "barato"
  quando o spread é ≥ à mediana expansível dos spreads **estritamente
  anteriores** (de 1997-01 até o mês anterior), com pelo menos 24 meses de
  histórico; caso contrário, "caro". Mês não classificável (sem spread ou sem
  histórico) conta como caro. O limiar se recalcula a cada mês com o que já se
  sabia — nunca um valor fixo, nunca o futuro.
- Ibovespa (não tem lucro) e Selic isolada (não mede o desconto das ações) não
  entram (nº40).
- Nas rodadas baratas, sorteio uniforme do A (`selection.selecionar_aleatorio`,
  sementes `seed_base + i`).

## 4. Regra de compra

- **Rodadas**: `Q` nos meses 3, 6, 9 e 12; `M` todo mês. Só a classificação
  do mês da rodada importa.
- **Rodada barata**: o caixa da rodada (aporte + provento creditado no
  `carteira` + caixa parado, inclusive o acumulado nas rodadas caras) é
  dividido igualmente entre até N = 10 empresas sorteadas; recompra aumenta a
  posição; menos de N elegíveis: divide entre as que houver.
- **Rodada cara**: nenhuma compra; o aporte (e, no `carteira`, o provento)
  espera em caixa, rendendo CDI, até a próxima rodada barata, que aplica tudo.
- **Aporte**: dimensão de cenário (nº219) — R$ 4.000 (o nome de sempre, sem
  sufixo), 12.000 (o do cenário principal), 36.000 ou 60.000 por ano, dividido
  pelas rodadas (no `Q`, um quarto por rodada; no `M`, um doze avos). No bruto
  a quota não depende do aporte (nº218): os 6 brutos rodam só no aporte do config, e a
  interface reescala o R$ (nº219); com corretagem, cada aporte é um cenário (`_a<aporte>`).
- **Momento**: sinal e compra no fechamento do mesmo mês.

## 5. Regra de venda

- **Nunca vende**: a carteira já comprada fica nos meses caros; o timing só
  decide quando o dinheiro novo entra.
- **Fim da série de preço** (nº180): migra, vende ao último preço (o caixa
  volta à próxima rodada barata) ou perda total — como no A.

## 6. Dividendos

Os 3 tratamentos do A: `nenhum` (série `EX_DIVIDENDO`, provento retirado),
`acao` (série `AJUSTADO`, reinvestido na própria ação, independente do sinal)
e `carteira` (série `EX_DIVIDENDO`, provento creditado no mês da data-ex e
aplicado na 1ª rodada **barata** a partir desse mês). JCP líquido do IR retido
na fonte (nº188).

## 7. Custos e imposto

- **`bruto`**: sem custo; **`corretagem`**: a corretagem histórica por ordem,
  custo do mês na quota (medido contra o capital do instante da rodada, carteira + aporte (nº227)), em cada um dos 4 aportes da grade (nº219) (nº189/nº190). Esperar em caixa
  junta o aporte em menos ordens, maiores.
- **Imposto**: nenhum (não vende por regra).
- Fora do modelo: emolumentos, spread, impacto e custódia.

## 8. Réguas e inferência

- **`A_ref`** na mesma janela (1999-01 a 2025-12) e nos mesmos cenários; CDI e
  Ibovespa. O D difere do A só no momento das compras.
- **Inferência** (nº192): excesso do D sobre o A e o CDI (o Ibovespa fica como régua descritiva, pelo CAGR) —
  bootstrap estacionário studentizado (Newey-West, H0 imposta), IC, menor
  excesso detectável; Romano-Wolf na família global (o D nos 12 cenários),
  Holm como conferência. Blocos de 12 meses vencidos. O diagnóstico mostra o
  caixa parado médio (quanto tempo o dinheiro esperou no CDI).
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
| `periodo_inicio` | início da simulação (1999-01) |
| `inicio_metricas` | início da série do spread (1997-01) |
| `minimo_historico_spread` | meses de spread antes da 1ª classificação (24) |
| `periodo_fim` | fim da janela |
| `n`, `aporte_anual`, `seed_base`, `n_sims` | como no A |
| `histerese_liquidez`, `remunerar_caixa_cdi`, `deslistagem` | como no A |

A regra do limiar (mediana expansível, `>=`) fica em `timing.py`; o E/P, em
`valuation.calcular_p_l`.

## 10. Limitações próprias do estudo

- O sinal é agregado (o mercado inteiro), não da empresa sorteada.
- O earnings yield é de 12 meses, sem normalização: em recessão o lucro cai e
  o mercado parece caro justamente quando o preço caiu.
- O spread compara um rendimento de lucro (que acompanha a inflação) com o CDI
  nominal de curto prazo.
- A mediana expansível começa com os spreads de 1997–1998, anos de juro muito
  alto; o limiar dos primeiros anos vem de um histórico curto.
- Em 1999–2000 o universo do NEFIN tem poucas empresas: a mediana do E/P sai
  de uma amostra pequena.
- As do A: perda total em incorporação, sem imposto na venda por fim de série.

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README); nº40–nº41 (timing pelo earnings yield do
painel menos o CDI, mediana expansível), nº169 (janela de 1999), nº179 (E/P na
forma de rendimento, o mesmo conjunto da antiga mediana de 1/P/L), nº150,
nº157, nº159, nº160, nº168, nº170 (hipótese), nº180, nº187–nº192,
nº195–nº196.

Aporte como dimensão de cenário, réguas investíveis e cenário principal: nº218–nº219.
