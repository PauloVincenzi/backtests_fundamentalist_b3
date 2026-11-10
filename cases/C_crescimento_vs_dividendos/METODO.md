# Estudo C — método

> O método atual do estudo, escrito a partir do código (`src/engine/`) e do
> `config.yaml`. Sem resultados; o histórico de cada escolha está em
> `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do
> estudo (nº196).

## 1. Rótulo

- **Natureza**: aleatório — 500 simulações Monte Carlo por bucket.
- **Abordagem**: régua condicionada (bucket de dividend yield).
- **Mecanismo**: nunca vende.
- **Pergunta**: sortear só entre as pagadoras de dividend yield alto — ou só
  entre as demais — muda o resultado do A? É o efeito do estilo de dividendo,
  isolado.

## 2. Universo

- **Investível, pelo critério do NEFIN** (nº191), com preço nas três séries
  no mês e 1 classe por empresa (nº150) — o mesmo do A (ver o `METODO.md` do
  A, seção 2).
- **Recorte próprio**: o bucket do mês (seção 3). A classificação é refeita
  todo mês, entre as classes escolhidas (1 por empresa); uma empresa pode
  mudar de bucket de um mês para o outro.

## 3. Sinal / regra de decisão

- **Dividend yield de 12 meses** (`valuation.dividend_yield_12m`): soma dos
  proventos em dinheiro **brutos** (sem descontar o IR do JCP — o sinal é a
  medida de mercado, não o caixa do investidor, nº188) com data-com nos 12
  meses até o mês, inclusive, cada um convertido para a base de unidades da
  série `EX_DIVIDENDO` no mês do evento, ÷ preço `EX_DIVIDENDO` do mês. A
  razão não depende de eventos futuros (nº167). Empresa listada há menos de 12
  meses tem a soma desde a listagem.
- **Buckets** (`universe.classificar_crescimento_dividendos`), entre as
  empresas do mês com DY conhecido:
  - mediana do DY entre as **pagadoras** (DY > 0);
  - **Dividendos** = DY > 0 e DY ≥ essa mediana;
  - **Crescimento** = DY = 0 **ou** DY abaixo da mediana das pagadoras;
  - DY ausente (sem preço) = fora dos dois.
- **"Crescimento" é só um rótulo**: significa "não pagou provento em dinheiro
  em 12 meses, ou pagou abaixo da mediana das pagadoras". **Nenhum crescimento
  é medido** — nem de lucro, nem de receita, nem de patrimônio.
- Em cada variante, sorteio uniforme, sem reposição dentro da rodada, entre as
  empresas do bucket no mês (`selection.selecionar_aleatorio`). Sementes
  `seed_base + i`; ilustrativa em `seed_base`.

## 4. Regra de compra

- **Rodadas**: `Q` nos meses 3, 6, 9 e 12; `M` todo mês. Janela 1997-01 a
  2025-12, medida a partir do 1º mês de rodada.
- **Aporte**: dimensão de cenário (nº219) — R$ 4.000 (o nome de sempre, sem
  sufixo), 12.000 (o do cenário principal), 36.000 ou 60.000 por ano, dividido
  pelas rodadas (no `Q`, um quarto por rodada; no `M`, um doze avos). No bruto
  a quota não depende do aporte (nº218): os 6 brutos rodam só no aporte do config, e a
  interface reescala o R$ (nº219); com corretagem, cada aporte é um cenário (`_a<aporte>`).
- **Caixa da rodada** = aporte + provento creditado (só no `carteira`) + caixa
  parado + venda ao último preço por fim de série.
- **N e peso**: até N = 10 empresas do bucket, partes iguais, compra
  fracionária; menos de N: divide entre as que houver; nenhuma: o caixa espera,
  rendendo CDI.
- **Recompra**: sorteada que já está na carteira recebe a sua parte.
- **Momento**: o bucket usa o DY do mês da rodada, e a compra é ao fechamento
  do mesmo mês.

## 5. Regra de venda

- **Nunca vende** por regra de seleção: a empresa comprada no bucket
  Dividendos fica na carteira mesmo que passe para Crescimento depois (e vice-
  versa).
- **Fim da série de preço** (nº180): migra, vende ao último preço (o caixa
  volta ao sorteio do bucket) ou perda total — como no A.

## 6. Dividendos

Os 3 tratamentos do A: `nenhum` (série `EX_DIVIDENDO`, provento retirado),
`acao` (série `AJUSTADO`, reinvestido na própria ação) e `carteira` (série
`EX_DIVIDENDO`, provento creditado no mês da data-ex e aplicado na 1ª rodada a
partir desse mês, pelo sorteio no bucket). JCP líquido do IR retido na fonte
no caixa (nº188), DY bruto no sinal. É o estudo em que o tratamento mais pesa:
no `nenhum`, o bucket Dividendos perde exatamente a parte do retorno que o
define.

## 7. Custos e imposto

- **`bruto`**: sem custo; **`corretagem`**: a corretagem histórica por ordem,
  custo do mês na quota (medido contra o capital do instante da rodada, carteira + aporte (nº227)), em cada um dos 4 aportes da grade (nº219) (nº189/nº190).
- **Imposto**: nenhum (não vende por regra).
- Fora do modelo: emolumentos, spread, impacto e custódia.

## 8. Réguas e inferência

- **`A_ref`** na mesma janela e nos mesmos cenários; CDI e Ibovespa.
- **Inferência** (nº192): excesso de cada bucket sobre o A e o CDI (o
  Ibovespa fica como régua descritiva, pelo CAGR) — bootstrap estacionário studentizado (Newey-West, H0 imposta),
  IC, menor excesso detectável; Romano-Wolf entre os 2 buckets do cenário e na
  família global (2 buckets × 12 cenários), Holm como conferência. Blocos de 12
  meses vencidos.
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
| `periodo_inicio`, `periodo_fim` | janela |
| `n` | empresas sorteadas por rodada |
| `aporte_anual` | R$ por ano |
| `seed_base`, `n_sims` | sementes e simulações |
| `histerese_liquidez` | histerese da escolha de classe |
| `remunerar_caixa_cdi` | caixa no CDI |
| `deslistagem` | `sucessao` ou `perda_total` |

A regra dos buckets fica em `universe.classificar_crescimento_dividendos`
(mediana das pagadoras do mês) e os nomes em `universe.BUCKETS_C`. O
`descricao` do `config.yaml` diz "acima da mediana"; a regra do código é DY ≥
mediana.

## 10. Limitações próprias do estudo

- "Crescimento" não mede crescimento (seção 3).
- O corte é relativo: a mediana das pagadoras do próprio mês, não um DY
  absoluto.
- DY de 12 meses por data-com: um dividendo extraordinário põe a empresa em
  Dividendos por 12 meses; empresa listada há menos de 12 meses tende a cair
  em Crescimento.
- Nunca vende: a carteira de cada bucket guarda empresas que já mudaram de
  bucket.
- As do A: universo pequeno em 1997–2000, perda total em incorporação, sem
  imposto na venda por fim de série.

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README); nº2 (crescimento × dividendos), nº37
(sem valor de referência fixo de DY; empresa sem DY fora dos dois buckets),
nº167 (DY dos Proventos da Economatica), nº188 (DY bruto no sinal), nº150,
nº157, nº159, nº160, nº168, nº169, nº170 (hipótese), nº180, nº187–nº192,
nº195–nº196.

Aporte como dimensão de cenário, réguas investíveis e cenário principal: nº218–nº219.
