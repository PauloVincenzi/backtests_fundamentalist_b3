# Estudo H — método

> O método atual do estudo, escrito a partir do código (`src/engine/valor_justo.py`, `tese.py`, `portfolio.py`,
> `estudo.py`) e do `config.yaml`. Sem resultados; o histórico de cada escolha está em `DECISOES.md` (seção 11).
> Muda junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 trajetória por variante e cenário.
- **Abordagem**: **fundamentalista sistemático** (nº195) — valor justo
  estimado empresa a empresa, decisão absoluta, caixa quando nada passa.
- **Mecanismo**: motor de tese (`portfolio.simular_carteira_tese`) — compra
  condicionada à margem de segurança, venda pela tese (realizada ou quebrada),
  nunca pelo ranking.
- **Pergunta**: comprar abaixo do valor justo conservador de **um** método por
  vez, ficar em caixa (CDI) quando nada passa e vender pela tese bate o
  aleatório com a mesma regra de caixa, o CDI e os estudos quant (E, F, G)?
  Uma aba por método.

## 2. Universo

- **Investível, pelo critério do NEFIN** (nº191, limiar nominal), com preço
  nas três séries no mês e 1 classe por empresa (nº150) — o mesmo de A–G.
- **Recorte próprio**: em cada mês, as empresas **avaliáveis pelo método**
  (matriz de aplicabilidade, seção 3.7).
- **Janela**: 2001-01 a 2025-12 — exceção técnica, como a do D: com o mínimo
  de 3 exercícios anuais, menos de 55% das empresas são avaliáveis até 2000,
  74% em 2001 e 86% ou mais desde 2003 (nº216).

## 3. Sinal / regra de decisão

### 3.1 Convenções

- **Valor justo V por ação, em R$ do mês**, comparado com o preço **bruto** P
  do mês da classe escolhida (a convenção multiclasse da nº159). Margem =
  1 − P/V.
- **Q** = `QTD__QTD_ACOES_VIGENTE` ÷ ações por unit (`units.py`), a quantidade
  da empresa na data, só se divulgada (`QTD__DATA_DISPONIVEL`) estritamente
  antes do último pregão do mês (nº235). Sem ela — no mês em que o ticker não
  está na base final (a empresa saiu do universo com a posição aberta), ou com
  a quantidade divulgada só no último pregão ou depois —, a última conhecida,
  levada pelos eventos estruturais: Q ÷ (EX_DIVIDENDO/BRUTO) não muda sem
  emissão.
- **Exercícios anuais**: o balanço de dezembro, com os valores de 12 meses, da
  extração de demonstrativos (`data_io.load_demonstrativos`), com a dívida
  bruta e a líquida dos indicadores financeiros — o histórico da empresa
  inteiro, inclusive os anos fora do universo. A janela do mês é a dos
  **5 últimos** exercícios y*−4…y*, em que y* é o último exercício cuja janela
  inteira já foi divulgada na decisão (`DATA_DISPONIVEL` < data da decisão: a
  observada desde ~2011; antes, balanço + 140 dias para a DFP, nº143; a decisão
  é o fechamento do último pregão da B3 no mês, nº235). Cada
  série normalizada precisa de pelo menos **3** valores.
- **R$ do mês**: cada exercício × índice do IPCA do último mês divulgado na
  decisão ÷ índice de dezembro do exercício (o IPCA de m vale a partir do dia
  15 de m+1). π_y = a inflação do ano y.
- **Balanço vigente** (PL, dívida bruta e líquida, minoritários): o de maior
  data entre os já divulgados (trimestral ou anual, nº147).
- **Proventos**: em dinheiro, por ação, em 5 blocos de 12 meses até o mês da
  decisão (pela data-ex, o 1º pregão depois da data-com, nº298), levados à
  base de ações do mês pela série EX_DIVIDENDO (nº159; cada provento pela razão
  do dia da data-com, nº298) e a R$ do mês pelo IPCA do mês anterior ao da
  data-ex. A razão EX/BRUTO inclui a cisão e a subscrição: o provento anterior
  a uma cisão é reduzido pela fração de valor que ficou na empresa, a
  convenção da série (nº298). Cada bloco é a soma dos seus 12 meses.
  Gordon usa o JCP líquido do IR retido (nº188); Bazin, o provento bruto.
  Pagadora regular: provento em pelo menos 3 dos 5 blocos. Como o D do
  conservador é o mínimo dos 5 blocos e o método só se aplica com V_cons > 0,
  o Gordon pede, na prática, provento nos 5 blocos (nº298).
- **Premissas de mercado** (`data_io.load_premissas_mercado`, nº215–nº216),
  no mês da decisão: juro real r = `juro_real_10a` (NTN-B ~10 anos desde
  2004-01; antes, Selic − Focus; antes, Selic − IPCA de 12 meses divulgado) e
  g de longo prazo g_LP = `g_longo_prazo` (Focus PIB do ano mais distante até
  t+4, teto de 3%; 0% antes de 1999-07). **ke = r + prêmio do cenário.**
- **Termos reais**: fundamentos em R$ do mês, ke e g reais. O lucro contábil é
  nominal: o custo do patrimônio de abertura no ano y é o nominal,
  (1 + ke)(1 + π_y) − 1, e ROIC e kd de cada ano são trazidos a termos reais
  por (1 + taxa nominal)/(1 + π_y) − 1.

### 3.2 Lucro residual com persistência (Ohlson) — núcleo

- Lucro anormal do exercício y: xᵃ_y = [LL_y − ((1 + ke)(1 + π_y) − 1)·PL_{y−1}]
  em R$ do mês (`DEM__Net Income__12m` e `DEM__Stock Eq Par` do fim do
  exercício anterior; o consolidado/total só onde o dos controladores falta).
- xᵃ normalizado = a estatística do cenário sobre os xᵃ_y (seção 3.8).
- **V = (PL vigente + ω/(1 + ke − ω) · xᵃ_norm) ÷ Q.**

### 3.3 Gordon sobre proventos normalizados — núcleo

- D = estatística do cenário sobre os 5 blocos (JCP líquido).
- **V = D·(1 + g)/(ke − g)**, g = o g de longo prazo do cenário. Com
  ke − g ≤ 0, o método não se aplica no mês.

### 3.4 DCF por value drivers, 2 estágios — núcleo

- **Margem EBIT** por exercício = `DEM__EBIT__12m` ÷ `DEM__Revenues__12m`
  (receita > 0); **EBIT_norm** = margem normalizada (estatística do cenário) ×
  receita do último exercício com dado, em R$ do mês.
- **t** = alíquota efetiva média dos exercícios com LAIR > 0: (`DEM__Income
  Tax__12m` + `DEM__DeInTa__12m`) ÷ `DEM__Pretax Income__12m` (a soma é o total
  de IR e contribuição social da Economatica), limitada a [0; 40%]; 34% na
  falta. **NOPAT₁** = EBIT_norm × (1 − t).
- **Capital investido** = PL + dívida líquida (`IFIN__TtNetDebt`) +
  minoritários (`DEM__MinInt`; ausente = 0). **RONIC₀** = média do ROIC real dos
  exercícios (pelo menos 3), ROIC_y = (1 + EBIT_y·(1 − t) ÷ capital investido do
  fim do exercício anterior)/(1 + π_y) − 1.
- **g₁** = CAGR real da receita entre o 1º e o último exercício da janela com
  receita (pelo menos 3), piso 0, com o teto e o fator do cenário.
- **kd** = |`DEM__Financ Exp__12m`| ÷ dívida bruta média (`IFIN__TtDebtGr`, fim
  do exercício e do anterior), real pela inflação do ano, média dos
  exercícios, limitada a [r; r + 8 pp]; sem dado, r + 8 pp.
- **WACC** = ke·PL/(PL + DB) + kd·(1 − t)·DB/(PL + DB), PL e DB do balanço
  vigente (pesos contábeis).
- **Estágio 1** (t = 1…10): gₜ = g₁ + (g_LP − g₁)·t/10; RONICₜ = RONIC₀ +
  (WACC − RONIC₀)·min(t/T, 1), T = prazo de convergência do cenário;
  FCFₜ = NOPATₜ·(1 − gₜ/RONICₜ) e NOPATₜ₊₁ = NOPATₜ·(1 + gₜ).
- **Estágio 2**: RONIC = WACC; valor terminal = NOPAT₁₁ ÷ WACC.
- Valor da firma = Σₜ FCFₜ/(1 + WACC)ᵗ + terminal/(1 + WACC)¹⁰.
- **V = (valor da firma − dívida líquida − minoritários) ÷ Q.**

### 3.5 EPV (Greenwald) — referência reportada

- **V = (NOPAT₁/WACC − dívida líquida − minoritários) ÷ Q**, com o NOPAT₁ e o
  WACC da seção 3.4 — o DCF com g = 0.

### 3.6 Bazin e número de Graham — variantes reportadas (valor único)

- **Bazin**: V = D_bruto ÷ 0,06, D_bruto = média dos 5 blocos (provento bruto).
- **Graham**: V = √(22,5 × LPA₃ × VPA), LPA₃ = média dos 3 últimos exercícios
  (os 3 com lucro) em R$ do mês ÷ Q, VPA = PL vigente ÷ Q; só com LPA₃ > 0 e
  VPA > 0.
- Valor único: V_cons = V_base = V_otim = V, e as duas variantes de venda
  coincidem (só a do V_base roda).

### 3.7 Matriz de aplicabilidade (`valor_justo.calcular`)

| Condição | LR | Gordon | DCF | EPV | Bazin | Graham |
|---|---|---|---|---|---|---|
| não financeira, lucro e PL > 0, pagadora regular | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| não pagadora (provento em menos de 3 dos 5 blocos) | ✔ | ✘ | ✔ | ✔ | ✘ | ✔ |
| banco (`Format` = `Banco Bra`) | ✔ | ✔ | ✘ | ✘ | ✔ | ✔ (ressalva) |
| seguradora (`Insur Bra`) | ✔ | ✔ | ✘ | ✘ | ✔ | ✔ (ressalva) |
| holding (NAICS "Administração de empresas e empreendimentos") | ✔ (ressalva: lucro de equivalência) | ✔ | ✘ | ✘ | ✔ | ✔ (ressalva) |
| prejuízo normalizado (média dos LL ≤ 0) | ✔ (V < VPA) | ✘ | só com EBIT_norm > 0 | só com EBIT_norm > 0 | ✘ | ✘ |
| NOPAT₁ ≤ 0, RONIC₀ ≤ 0 ou capital investido ≤ 0 | — | — | ✘ | ✘ | — | — |
| dívida bruta ou líquida vigente ausente | — | — | ✘ | ✘ | — | — |
| PL vigente ≤ 0, ou sem Q | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ |
| menos de 3 exercícios anuais na janela | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ |
| V ≤ 0 (ou sem valor) no cenário conservador | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ |

✔ aplica; ✘ não aplica; — a condição não muda o método. O formato é o do
último exercício da janela; o setor NAICS é o do cadastro de hoje (ressalva,
seção 10). Cíclicas não têm regra própria: todo método já usa fundamento
normalizado. Banco e seguradora são marcados pelo `Format` do balanço: a
seguradora com `Format` de não financeira (PSSA3, nº241) recebe DCF e EPV. Os
bancos vêm em BRGAAP (Lei das S.A./COSIF) e as não financeiras em IFRS
consolidado, como a extração os traz (nº298).

### 3.8 Cenários (`valor_justo.CENARIOS`; deslocamento conjunto, nunca grade)

| Premissa | Conservador | Base | Otimista |
|---|---|---|---|
| Prêmio de risco | 6% | 5% | 4% |
| g de longo prazo | 0% | g_LP (Focus, teto 3%) | g_LP + 0,5 pp (teto 3%) |
| g₁ do DCF | metade do histórico (teto 10%) | histórico, teto 10% | histórico, teto 15% |
| Convergência T do RONIC (DCF) | 5 anos | 10 anos | 15 anos |
| xᵃ (LR), margem EBIT (DCF, EPV) | percentil 25 dos exercícios | média | 2º maior (mediana dos 3 maiores) |
| ω (LR) | 0,42 | 0,62 | 0,82 |
| D (Gordon) | mínimo dos 5 blocos | média | média |

Largura de confiança = (V_otim − V_cons)/V_base (`ValoresJustos.largura`):
reportada, sem limite no H.

## 4. Regra de compra (`tese.DecisorTese`)

- **Rodadas**: `Q` nos meses 3, 6, 9 e 12; `M` todo mês. A medição começa no
  1º mês de rodada.
- **Aporte**: dimensão de cenário (nº219) — R$ 4.000 (o nome de sempre, sem
  sufixo), 12.000 (o principal), 36.000 ou 60.000 por ano, dividido pelas
  rodadas. No bruto a quota não depende do aporte e o R$ é reescalado.
- **Candidata**: no universo do mês (1 classe por empresa), avaliável pelo
  método, com **P < V_cons** e margem sobre V_cons **≤ 90%** (P ≥ 0,1·V_cons, o
  mesmo piso de 10× do E).
- **Alvo de compra**: as posições abertas que continuam candidatas, mais as
  novas candidatas em ordem de **maior margem sobre V_cons** (empate pela
  ordem do ticker), até a carteira ter **N = 10** empresas. Sem obrigação de
  completar N; sem candidata, nada é comprado. Uma posição vendida na rodada
  não é recomprada na mesma rodada.
- **Caixa da rodada** = aporte + provento creditado (`carteira`) + vendas da
  rodada (líquidas de corretagem e imposto) + caixa parado.
- **Peso máximo** (`portfolio.alocar_com_teto`): nenhuma posição passa de
  **1/N = 10%** do patrimônio (posições + caixa, na rodada) com a compra. O
  caixa vai em partes iguais ao alvo; a posição que chegaria ao teto recebe só
  até ele, e a sobra é redividida entre as outras; o que não couber fica no
  CDI. A posição que passa do teto pelo preço não é vendida por isso nem recebe
  compra.
- Posição aberta que deixou de ser candidata é mantida e não recebe caixa.
- **Momento**: valor justo, sinal e compra no fechamento do mesmo mês.

## 5. Regra de venda

Avaliada nas rodadas, sempre por inteiro, ao preço do mês; sem negócio no mês,
a venda espera a próxima rodada (nº167). Nunca pelo ranking.
- **Tese realizada**: o método se aplica no mês e **P ≥ V_base** (variante
  principal) ou **P ≥ V_otim** (variante 2), com o V do mês. Vende assim que
  acontece.
- **Tese quebrada**: (a) o método deixou de se aplicar à empresa (seção 3.7);
  ou (b) **V_base do mês < V_cons da 1ª compra** da posição aberta. Só depois
  de **12 meses** desde a 1ª compra (recompra não reinicia o prazo; venda por
  inteiro reinicia; a migração do papel renomeado leva o prazo e o V_cons da
  compra); antes disso, a tese quebrada não é avaliada: a posição fica e
  recebe caixa só se continuar candidata, como qualquer posição aberta (seção
  4; nº234).
- **Fim da série de preço** (nº180): migra, vende ao último preço ou perda
  total (com o dinheiro que a base registra, nº298), ignorando o prazo.

## 6. Dividendos

Os 3 tratamentos: `nenhum` (série `EX_DIVIDENDO`, provento retirado), `acao`
(série `AJUSTADO`, reinvestido na própria ação, independente da tese) e
`carteira` (série `EX_DIVIDENDO`, provento creditado no mês da data-ex e
aplicado na 1ª rodada a partir desse mês, pela regra de compra; sem candidata,
fica no CDI). Dividendo isento; JCP líquido do IR retido (nº188).

## 7. Custos e imposto

Os do motor rotativo (F, G): 15% sobre o ganho líquido do mês com compensação
de prejuízo, custo do mês na quota (nº187), medido contra o capital do instante da rodada, carteira + aporte (nº227), como a corretagem; corretagem por ordem no cenário
`corretagem` (nº189–nº190), no custo de aquisição e na venda, em cada aporte
da grade (nº219). Fora do modelo: emolumentos, spread, impacto e custódia. O caixa rende o CDI e, no cenário com corretagem, paga o carregamento do CDI investível, a mesma régua (nº298, revisa a nº160).

## 8. Réguas e inferência

- **`CX_<variante>` — aleatório com a mesma regra de caixa** (`tese.DecisorEspelho`),
  uma por variante, 500 simulações (100 nos outros N da grade): em cada rodada,
  lê da trajetória do H na mesma variante, cenário e N o número de vendas, o
  número de posições depois da rodada e a fração do caixa investida; vende o
  mesmo número de posições sorteadas (com negócio no mês), compra empresas
  sorteadas entre as avaliáveis pelo mesmo método no mês até ter o mesmo
  número de posições e investe a mesma fração do caixa disponível, em partes
  iguais entre as posições com negócio no mês (a sem negócio fica, sem caixa,
  como na variante; nº235), com o teto de 1/N. Mesmos custos, imposto,
  dividendo e fim de série.
  H − `CX` é o valor da escolha pela margem.
- **`A_ref`** (500 simulações), **CDI** e **Ibovespa** (investíveis no custo
  com corretagem, nº219).
- **E, F e G** (`QE_`, `QF_`, `QG_`): as 8 métricas de cada um rodadas dentro do
  H, na mesma janela e cenário, só no N padrão, como variantes de referência
  fora das famílias de teste. `comparacao_quant.csv` traz, por cenário, a
  mediana dos CAGR do núcleo, a média dos CAGR de cada estudo quant e os
  drawdowns.
- **Inferência** (nº192): bootstrap estacionário studentizado, Romano-Wolf e
  aleatorização. Famílias: `nucleo_base` (os 3 do núcleo com venda no V_base,
  a principal), `nucleo_otimista`, `reportado_base` e `reportado_otimista`
  (EPV, Bazin, Graham) e `sensibilidade_beta`, dentro do cenário e global por
  aporte; contra `CX` (pareado por variante, com o p de aleatorização), CDI,
  Ibovespa e `A_ref`.
- **Sensibilidade única** (`sensibilidade_beta`): ke = r + β_Blume·prêmio (β de
  60 meses da Economatica, `data_io.load_beta_mensal`; β_Blume = ⅔β + ⅓; β = 1
  sem dado), nos 3 métodos do núcleo com venda no V_base, só no cenário
  principal e no N padrão.
- **Cenário principal**: `Q_carteira_corretagem_a12000`, N = 10, venda no
  V_base; o resto é robustez.
- **Métricas próprias** (`estudo.tabela_operacional`): fração do patrimônio em
  caixa, meses sem posição, posições médias, margem média na compra, giro,
  imposto, corretagem, vendas pela tese realizada e pela tese quebrada, prazo
  de permanência. **Cobertura** sem retorno (`cobertura.csv`): por mês,
  empresas do universo, avaliáveis por método e que passam na regra de compra.

## 9. Parâmetros e onde mudar

| Chave do `config.yaml` | Efeito |
|---|---|
| `metodos` | os métodos rodados (uma aba cada) |
| `vendas` | as variantes de venda (`base`, `otimista`) |
| `sensibilidade_beta` | roda a sensibilidade de beta no núcleo (cenário principal) |
| `referencias_quant`, `metricas_quant` | os estudos quant e as métricas rodados na janela do H |
| `periodo_inicio`, `periodo_fim`, `n`, `aporte_anual` | janela, N (máximo de empresas e peso de 1/N) e aporte |
| `seed_base`, `n_sims` | semente e simulações das réguas aleatórias |
| `aliquota_ganho_capital` | alíquota do imposto (0,15) |
| `histerese_liquidez`, `remunerar_caixa_cdi`, `deslistagem` | como no A |

As constantes do método (prêmios, ω, tetos de g₁ e kd, janela e mínimo de
exercícios, teto de margem, constantes de Bazin e Graham, holding, formatos)
ficam em `valor_justo.py`; o prazo da tese quebrada, em
`tese.PERMANENCIA_QUEBRADA_MESES`.

## 10. Limitações próprias do estudo

- **Universo pequeno no início** (36 a 43 empresas por ano em 2001–2004,
  nº191) e juro real alto em 2001–2005: muito caixa no começo, por premissa e
  não por erro.
- **ke comum a todas as empresas** (sem beta no base): o valor reage ao juro
  real, e a tese quebrada (b) também dispara por alta de juro, não só por
  fundamento.
- **Setor e holding pelo cadastro de hoje**; NAV ausente, e o DCF não se
  aplica a holdings.
- **Normalização anual** com fundamentos contábeis: as distorções do
  relatório (clean surplus, IFRS 16, D&A ≈ capex de manutenção no EPV); a
  despesa financeira negativa entra pelo valor absoluto no kd.
- **Q fora do universo** levada só pelos eventos estruturais (emissão no
  período não entra).
- **N = 1** (na grade de N): a carteira é uma empresa só, e uma deslistagem sem
  sucessor zera o patrimônio; a quota fica em 0 e o CAGR em −100%.
- Data de divulgação estimada antes de ~2011 (nº143).
- As de A–G: perda total em incorporação, imposto simplificado, emolumentos
  fora.
- **Imposto assimétrico** (limitação registrada, nº298): o imposto de ganho de capital é pago por este estudo e não pelo CDI, pelo Ibovespa nem pelas carteiras que nunca vendem (A, E e o J "nunca vende"); o arrasto joga contra a estratégia e é medido pela robustez posterior sem imposto (`--sem-imposto`).
- **Fundamento sem limite de idade**: o balanço vigente é o último divulgado, sem prazo máximo; com balanços reapresentados, a base guarda só a versão nova, e o último já divulgado pode ter vários anos (nº147, nº298).

## 11. Decisões que definem o estudo

Decisões de design nº1–nº8 (README; no H, N é o máximo de empresas na
carteira, como o alvo do F); nº143, nº147, nº150, nº159, nº160, nº167, nº180,
nº187–nº192; nº195–nº198 (filosofia, `METODO.md`, métodos, insumos); nº201
(roteiro), nº204–nº206 (premissas, DCF por value drivers, cenários), nº210,
nº215–nº216 (séries e dado); nº219 (aporte e principal); nº222 (DCF e NAV fora
do E/F/G); nº224 (especificação congelada); nº225 (implementação).
