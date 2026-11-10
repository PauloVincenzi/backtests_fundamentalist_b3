# Estudo E — método

> O método atual do estudo, escrito a partir do código (`src/engine/`) e do
> `config.yaml`. Sem resultados; o histórico de cada escolha está em
> `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do
> estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 simulação por cenário (o ranking não
  sorteia).
- **Abordagem**: quant/fatorial (fator valor) — **estudo quant de
  comparação**, não o caminho final do projeto (nº195).
- **Mecanismo**: nunca vende.
- **Pergunta**: comprar a cada rodada as N empresas mais baratas por **uma**
  métrica de valuation bate o sorteio do A? Ou seja: ser barato por essa
  métrica prevê retorno? Uma variante por métrica.

## 2. Universo

- **Investível, pelo critério do NEFIN** (nº191), com preço nas três séries
  no mês e 1 classe por empresa (nº150) — o mesmo do A (ver o `METODO.md` do
  A, seção 2).
- **Recorte próprio**: só as empresas com a métrica calculável no mês (valor
  não `NaN`, seção 3). Com `dedupe_empresa: antes` (padrão), a classe da
  empresa é escolhida antes do ranking (nº161).
- As métricas são calculadas sobre as linhas do universo desde
  `inicio_metricas` (= 1997-01), com os fundamentos point-in-time da
  `base_final`: em cada mês, o balanço de maior data entre os já divulgados
  (nº147); antes de 2010, a data de divulgação é estimada em 90 dias (ITR) ou
  140 dias (DFP) depois do balanço quando falta a observada (nº143).

## 3. Sinal / regra de decisão

**Insumos** (`valuation.preparar_insumos`): valor de mercado VM = preço
**bruto** do mês × `QTD__QTD_ACOES_VIGENTE` ÷ ações por unit (VM ≤ 0 → ausente);
EV = VM + `IFIN__TtNetDebt` (EV ≤ 0 → ausente).

**As 8 métricas**, cada uma guardada na **forma de ranking** — um rendimento,
maior = melhor (nº179); a cascata de variantes só desce onde o numerador da
anterior **falta**:

| Métrica (chave) | Forma de ranking | Colunas e cascata | Fora do ranking (`NaN`) | Fica, no fim do ranking |
|---|---|---|---|---|
| P/L (`P_L`) | E/P = lucro 12m ÷ VM | `DEM__Net Income__12m` (controladores) → `DEM__Consol Net Inc__12m` | VM ausente; E/P ≥ 1 (P/L ≤ 1) | lucro ≤ 0 |
| EV/EBITDA (`EV_EBITDA`) | EBITDA/EV | `IFIN__EBITDA__12m` → `DEM__EBIT__12m` + `DEM__DepAmortDepl__12m` → `DEM__EBIT__12m` | EV ≤ 0 ou ausente | EBITDA ≤ 0 |
| P/VPA (`P_VPA`) | VPA/P = PL ÷ VM | `DEM__Stock Eq Par` → `DEM__Stock Eq Total` | VM ausente; PL ≤ 0; VPA/P ≥ 10 (P/VPA ≤ 0,1) | — |
| Dividend Yield (`DIVIDEND_YIELD`) | proventos brutos de 12 meses (data-com) ÷ preço `EX_DIVIDENDO` | Proventos da Economatica (nº167) | DY ≥ 100% | DY = 0 (válido) |
| EV/Receita (`EV_RECEITA`) | Receita/EV | `DEM__Revenues__12m` | EV ≤ 0 ou ausente | receita ≤ 0 |
| FCF Yield (`FCF_YIELD`) | FCF/VM | `IFIN__FCF__12m` (o FCF do `FCF/Mkt Cap` da Economatica) | VM ausente; FCF/VM ≥ 5 | FCF < 0 |
| PEG (`PEG`) | 100·g·E/P (o inverso do PEG) | g = lucro 12m ÷ lucro 12m do balanço de um ano antes − 1 | E/P ≤ 0; lucro de um ano antes ≤ 0 ou ainda não público na decisão; g ≤ 0; g > 5 | — |
| Lucro Residual (`LUCRO_RESIDUAL`) | lucro 12m − Ke × PL, em R$ | `DEM__Net Income__12m`, `DEM__Stock Eq Par`; Ke do mês = mediana do E/P > 0 das classes escolhidas (sem E/P positivo, o CDI do mês anualizado) | lucro ou PL ausente | lucro residual negativo |

- **Ranking** (`selection.selecionar_top_n_ranking`): ordena os elegíveis do
  mês com a métrica pelo valor, do maior para o menor; empate pela ordem do
  ticker (ordenação estável). `NaN` nunca é selecionável nem substituído.
- **Dedupe** `depois` (opção, nº161): ranqueia todas as classes, pula a
  empresa que já entrou e desempata pelo volume de 12 meses.
- **DCF e NAV**: fora do estudo (nº222). O DCF por value drivers é método de
  valor justo e está no H (nº205); no ranking, com ke e g comuns, seria uma
  transformação das razões já usadas (nº199). O NAV não tem dado
  (participação por investida e ativos a valor de mercado, nº216), e o
  substituto contábil seria o P/VPA com outro nome.
- **Momento**: a métrica é a do mês da rodada (preço e balanço vigentes no
  fechamento), e a compra é ao fechamento do mesmo mês; o sinal defasado 1 mês
  é uma sensibilidade (seção 8).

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
- **N e peso**: o top N = 10 do ranking; o caixa da rodada é dividido em partes
  iguais entre eles, com compra fracionária.
- **Menos de N com a métrica**: compra as que houver; nenhuma: o caixa espera
  a próxima rodada, rendendo CDI.
- **Recompra**: **o ranking recompra a cada rodada quem continua barato** — a
  empresa que já está na carteira e segue no top N recebe outra parte do caixa,
  e a posição cresce. O aporte se concentra em quem permanece barato.

## 5. Regra de venda

- **Nunca vende** por regra de seleção: a empresa que sai do top N fica na
  carteira, mesmo que deixe de ser barata.
- **Fim da série de preço** (nº180): migra (mesmo papel renomeado), vende ao
  último preço com o caixa voltando ao ranking (outra classe da mesma empresa
  continua) ou perda total (sem sucessor), com o dinheiro que a base registra creditado
  (nº298, como no A).

## 6. Dividendos

Os 3 tratamentos do A: `nenhum` (série `EX_DIVIDENDO`, provento retirado),
`acao` (série `AJUSTADO`, reinvestido na própria ação) e `carteira` (série
`EX_DIVIDENDO`, provento creditado no mês da data-ex e aplicado na 1ª rodada a
partir desse mês, no top N do ranking). JCP líquido do IR retido na fonte no
caixa (nº188); o DY do sinal usa o provento bruto.

## 7. Custos e imposto

- **`bruto`**: sem custo; **`corretagem`**: a corretagem histórica por ordem
  (tabela da Bovespa até 1999; R$ 20 em 2000–2009; R$ 10 em 2010–2018/08; zero
  depois; mais 5% de ISS), custo do mês na quota (medido contra o capital do instante da rodada, carteira + aporte (nº227)), em cada um dos 4 aportes da grade (nº219)
  (nº189/nº190). O E paga só as ordens de compra (e as vendas por fim de
  série).
- **Imposto**: nenhum (não vende por regra; a venda por fim de série não paga
  imposto no motor que nunca vende).
- Fora do modelo: emolumentos, spread, impacto e custódia.

## 8. Réguas e inferência

- **`A_ref`** (500 simulações) na mesma janela e nos mesmos cenários; CDI e
  Ibovespa.
- **Inferência** (nº192): excesso de cada métrica sobre o A e o CDI (o
  Ibovespa fica como régua descritiva, pelo CAGR) — bootstrap estacionário studentizado (Newey-West, H0 imposta),
  IC, menor excesso detectável; Romano-Wolf entre as 8 métricas do cenário e
  na família global (8 métricas × 12 cenários), Holm como conferência;
  **aleatorização**: p = (1 + simulações do A com CAGR ≥ o da métrica) ÷ (1 +
  500), e o percentil da métrica na distribuição do A. Blocos de 12 meses
  vencidos.
- **Sensibilidade do ranking** (`estudo.sensibilidade_ranking`, no
  `Q_carteira`, nº172): o excesso sobre o A com o sinal defasado 1 mês; com
  todo salto de preço de 3× ou mais tratado como mudança de unidade (o A
  também); só de 2010 em diante (data de divulgação observada); e os dois
  últimos juntos.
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
| `metricas` | as métricas rodadas (uma variante cada) |
| `dedupe_empresa` | `antes` (padrão) ou `depois` do ranking |
| `periodo_inicio`, `periodo_fim` | janela |
| `n` | tamanho do top N por rodada |
| `aporte_anual` | R$ por ano |
| `seed_base`, `n_sims` | semente e simulações (do `A_ref`; o ranking roda 1) |
| `histerese_liquidez`, `remunerar_caixa_cdi`, `deslistagem` | como no A |

Pisos e tetos (`valuation._PISO_P_L`, `_PISO_P_VPA`, `_TETO_DIVIDEND_YIELD`,
`_TETO_FCF_YIELD`, `_TETO_G_PEG`) e as colunas (`valuation.COL_*`) ficam em
`valuation.py`. As sensibilidades `defasagem_sinal` e `neutralizar_saltos`
entram por `Contexto.com_extra`, não pelo `config.yaml`.

## 10. Limitações próprias do estudo

- **Ranking relativo**: sempre compra o top N, mesmo com o mercado inteiro
  caro; não há limiar absoluto nem caixa por falta de candidata barata (é o
  que separa o E da fase fundamentalista, nº195).
- **Gate de denominador** (EV, VM ou PL ≤ 0 fora): definição da estratégia que
  deixa de fora empresas com caixa líquido maior que o valor de mercado e com
  PL negativo — um filtro implícito de balanço "normal" (nº179).
- **PEG e EV/Receita não são valuation** (nº199): o PEG é heurística de
  crescimento, sem teoria de valor; a receita não é do acionista e depende da
  margem.
- **Lucro Residual** é um fluxo em R$, não um valor por ação: o ranking em R$
  favorece empresa grande; o Ke é o earnings yield mediano do mercado, não o
  da empresa.
- **Cobertura**: FCF Yield só tem dado amplo a partir de meados dos anos 2000
  (o aporte espera em caixa até lá); o PEG exige dois lucros positivos, e a
  cobertura é a menor das 8.
- **Universo pequeno** em 1997–2000 (12 a 26 empresas por ano): o top 10 é boa
  parte do universo, e o resultado de uma métrica depende de poucos nomes.
- Determinístico: 1 trajetória por métrica, sem distribuição própria.
- As do A: perda total em incorporação, sem imposto na venda por fim de série;
  pisos e tetos são escolha de design (nº44, nº167).

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README); nº42–nº47 (as 10 métricas, cascata,
pisos e tetos, PEG), nº143 e nº147 (point-in-time dos balanços), nº161
(dedupe antes do ranking), nº167 (métricas na base Economatica), nº172
(sensibilidades do ranking), nº176 (cascata só onde falta), nº179 (forma de
rendimento e gate de denominador), nº150, nº157, nº159, nº160, nº168, nº169,
nº170 (hipótese), nº180, nº187–nº192, nº195–nº196, nº199 (E mantido como
está).

Aporte como dimensão de cenário, réguas investíveis e cenário principal: nº218–nº219.
