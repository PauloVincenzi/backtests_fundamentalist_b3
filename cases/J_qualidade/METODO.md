# Estudo J — método

> O método do estudo, congelado na nº244 antes do código e de qualquer resultado do J, a partir da proposta da nº243
> e das respostas do usuário, com a janela e o dado parcial da nº247. A implementação (`src/engine/qualidade.py`, `tese.py`, `portfolio.py`, `estudo.py`) e o
> `config.yaml` seguem este texto. Sem resultados; o histórico de cada escolha está em `DECISOES.md` (seção 11). Muda
> junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: aleatório condicionado — 500 simulações por estratégia (100 nos outros N); cada simulação sorteia entre
  as empresas aprovadas.
- **Abordagem**: **fundamentalista sistemático** (nº195) — critério de qualidade **absoluto**, empresa a empresa
  (nº201, nº242); caixa no CDI quando nenhuma empresa passa.
- **Mecanismo**: o motor de tese do H (`portfolio.simular_carteira_tese`) com um decisor que sorteia entre as aprovadas
  e vende quando a empresa perde a aprovação (a variante principal); na variante "nunca vende", o motor do A
  (`portfolio.simular_carteira`). **Não olha preço**: nenhum múltiplo e nenhum valor justo.
- **Pergunta**: investir só em empresas de qualidade, aprovadas por um critério absoluto da literatura, sem olhar
  preço, bate o aleatório com a mesma mecânica e a mesma exigência de dado, e o CDI? Uma aba por estratégia: os 4
  componentes do QMJ isolados, o QMJ completo e o F-score.

## 2. Universo

- **O de A–I**: investível pelo critério do NEFIN (nº191, limiar nominal), com preço nas três séries no mês e 1 classe
  por empresa (nº150).
- **Grupo avaliável** de cada estratégia: as empresas do universo com o mínimo de sinais da estratégia calculável no
  mês (seção 3.4). **Bancos e seguradoras** (`Format` "Banco Bra" e "Insur Bra", a regra do H) nunca são avaliáveis,
  pelo `Format` do último exercício já divulgado no mês; a empresa sem exercício divulgado também não; **holdings**
  são avaliáveis como as não financeiras.
- **Janela**: seção 8.1.

## 3. Sinal / regra de decisão

### 3.1 Dado e point-in-time

- Exercícios **anuais** (balanço de dezembro, 12 meses) já divulgados na decisão — `DATA_DISPONIVEL` estritamente
  antes do fechamento do último pregão da B3 no mês (nº235, nº239) —, pela janela de exercícios do H
  (`valor_justo._janela`, com os campos do J e 7 exercícios): o exercício **t** é o mais novo já divulgado; t−1…t−6 só
  contam se também já divulgados.
- Razões em R$ correntes de cada exercício (uma razão não precisa de correção monetária).
- **Quantidade de ações** de dezembro de cada ano da janela, da extração de quantidade, ÷ ações por unit, na base
  invariante a evento estrutural (÷ a razão EX/BRUTO do mês, o padrão de `valor_justo._quantidade`). É uma série à
  parte: a de dezembro de t−1 vale mesmo sem o exercício t−1 na janela, mas a de cada ano só entra depois de pública
  pela regra da base final — a `DATA_DISPONIVEL` do balanço de dezembro daquele ano, ou, sem ele, 31/12 + 140 dias
  (nº143).
- **Caixa** = dívida bruta − dívida líquida (caixa + aplicações, o CHE de AFP), em toda a janela.
- **β** = o de 60 meses da Economatica (`beta_mensal`, nº215) do mês da decisão.
- **Premissas**: ke e inflação de `premissas_mercado_mensal` do mês da decisão (emitidas até o último pregão, nº239):
  a inflação que leva o ke a nominal é o IPCA esperado de 12 meses do Focus e, antes do Focus (até 2001-11), o IPCA
  de 12 meses já divulgado — a cadeia do juro real do H (nº204); rf de cada exercício = o CDI acumulado no
  ano-calendário do exercício.

### 3.2 Campos (do exercício)

| Campo | Coluna (na falta, a seguinte) |
|---|---|
| LL (lucro) | `Net Income__12m`; `Consol Net Inc__12m` |
| AT (ativo) | `Total Assets` |
| PL | `Stock Eq Par`; `Stock Eq Total` |
| REC (receita) | `Revenues__12m` |
| LB (lucro bruto) | `Gross Profit__12m`; `Revenues__12m` − `Cost Goods Sold__12m` |
| AC, PC (circulantes) | `Curr Assets`, `Curr Liab` |
| PT (passivo total) | `Curr Liab` + (`NCurLiab`; `LT Liab`); AT − `Stock Eq Total` |
| DCP (dívida de curto prazo) | `TotDebtST`; `ST Debt` + `ST Debent` (a parcela que falta vale 0) |
| DLP (dívida de longo prazo) | `TotDebtLT`; `LT Debt` + `LT Total Bonds` (a parcela que falta vale 0) |
| DB, DL (dívida bruta e líquida) | `TtDebtGr`, `TtNetDebt` (Indicadores Financeiros) |
| FCO (fluxo de caixa operacional) | `Tot Cash Ope Act__12m` (DFC; sem substituto) |
| DA (depreciação e amortização) | `DepAmortDepl__12m`; `DeprecAmorDepl__12m`; `Depr & Amor__12m` |
| CAPEX | −`Net Pu Per Ast__12m`; `Purc Fxd Ast__12m`; `Capex__12m` |
| EBIT | `EBIT__12m` |
| CS (capital social) | `Capital Stock` |

- ΔWC_t = [(AC − caixa) − (PC − DCP)]_t − [(AC − caixa) − (PC − DCP)]_{t−1} (Sloan, 1996; AFP), sem o IR a pagar
  (não extraído).
- FC_t (o fluxo de caixa de AFP) = LL_t + DA_t − ΔWC_t − CAPEX_t.
- Lucros retidos = PL − CS (reservas e lucros acumulados; a extração do campo próprio fica como proposta futura).

### 3.3 As 6 estratégias (cada sinal vale 1 se passa, 0 se não passa)

**F-score** (Piotroski, 2000) — os 9 sinais; **aprovada com sinais aprovados ÷ sinais calculáveis ≥ 8/9** (o F ≥ 8,
o "high" do artigo, com os 9; 8 de 8; 7 de 7), com **pelo menos 7 sinais calculáveis** (antes do fluxo de caixa da
DFC, sem CFO e ACCRUAL, os outros 7). O substituto do fluxo de caixa pelo balanço não é usado (nº241). Os sinais pedem
t, t−1 e t−2:

| Sinal | Passa se |
|---|---|
| ROA | LL_t ÷ AT_{t−1} > 0 |
| CFO | FCO_t ÷ AT_{t−1} > 0 |
| ΔROA | LL_t ÷ AT_{t−1} > LL_{t−1} ÷ AT_{t−2} |
| ACCRUAL | FCO_t > LL_t (com AT_{t−1}, o denominador do artigo, existente) |
| ΔLEVER | DLP_t ÷ média(AT_t, AT_{t−1}) < DLP_{t−1} ÷ média(AT_{t−1}, AT_{t−2}) (caiu) |
| ΔLIQUID | AC_t ÷ PC_t > AC_{t−1} ÷ PC_{t−1} |
| EQ_OFFER | não emitiu: log(Q_t ÷ Q_{t−1}) ≤ 10⁻⁴ (Q = quantidade de dezembro na base invariante) |
| ΔMARGIN | LB_t ÷ REC_t > LB_{t−1} ÷ REC_{t−1}; com REC ≤ 0 num dos dois anos, vale 0 (a margem não existe) |
| ΔTURN | REC_t ÷ AT_{t−1} > REC_{t−1} ÷ AT_{t−2} (o ativo do início do ano, como no texto do artigo) |

**QMJ traduzido (absoluto)** — os indicadores de Asness, Frazzini & Pedersen (2019; o payout pela definição
alternativa do apêndice, `Quality_alt`), cada um binário contra o seu limite econômico; dentro do componente, a média
simples dos indicadores **calculáveis** para a empresa no mês, com pelo menos 1 (a regra de AFP: "we simply average
the remaining ones"); **componente aprovado com a média > ½**:

| Componente | Sinal | Passa se |
|---|---|---|
| Rentabilidade (6) | GPOA | LB_t ÷ AT_t > 0 |
| | ROE | PL_t > 0 e LL_t ÷ PL_t > ke nominal = (1 + juro real + 5%)·(1 + π) − 1, π = o IPCA esperado de 12 meses (antes do Focus, o de 12 meses já divulgado; o ke base do H, nº224) |
| | ROA | LL_t ÷ AT_t > 0 |
| | CFOA | FC_t ÷ AT_t > 0 |
| | GMAR | REC_t > 0 e LB_t ÷ REC_t > 0 |
| | ACC | −(ΔWC_t − DA_t) ÷ AT_t ≥ 0 (accrual ≤ 0) |
| Crescimento (5) | ΔGPOA | (LB_t − rf_t·AT_{t−1}) ÷ Q_t > (LB_{t−5} − rf_{t−5}·AT_{t−6}) ÷ Q_{t−5} |
| | ΔROE | (LL_t − rf_t·PL_{t−1}) ÷ Q_t > (LL_{t−5} − rf_{t−5}·PL_{t−6}) ÷ Q_{t−5} |
| | ΔROA | (LL_t − rf_t·AT_{t−1}) ÷ Q_t > (LL_{t−5} − rf_{t−5}·AT_{t−6}) ÷ Q_{t−5} |
| | ΔCFOA | (FC_t − rf_t·AT_{t−1}) ÷ Q_t > (FC_{t−5} − rf_{t−5}·AT_{t−6}) ÷ Q_{t−5} |
| | ΔGMAR | LB_t ÷ Q_t > LB_{t−5} ÷ Q_{t−5} |
| Segurança (3) | BAB | β < 1 |
| | Z (Altman) | EM Score = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4 ≥ **5,65** (o EM Score médio da classe BBB−, o último grau de investimento, Altman 2000, Tabela 7; a tabela dá médias por classe, não fronteiras); X1 = (AC − PC) ÷ AT, X2 = lucros retidos ÷ AT, X3 = EBIT ÷ AT, X4 = PL ÷ PT (PL contábil, sem preço) |
| | Estabilidade | LL < 0 em no máximo 1 dos exercícios t−4…t (os 5 exigidos; o critério absoluto da nº201, no lugar do EVOL) |
| Payout (3) | EISS | não emitiu ações: log(Q_t ÷ Q_{t−1}) ≤ 10⁻⁴ |
| | DISS | não emitiu dívida: DB_t ≤ DB_{t−1} |
| | NPOP | Σ_{t−4…t} LB > 0 e Σ_{t−4…t} LL − (PL_t − PL_{t−5}) > 0 |

- **Fora** da tradução: o LEV (sem limite natural) e o O-score de Ohlson (o corte absoluto depende da unidade do
  ativo no termo de tamanho, não conferida no original; nº244). A alavancagem fica no X4 do Z.
- **QMJ completo**: a média simples das médias dos componentes **calculáveis** para a empresa no mês, com pelo
  menos 1; aprovado com a média > ½. A composição muda no tempo, empresa a empresa e point-in-time, sem nenhuma data
  fixada à mão: entram os componentes que o histórico de cada empresa permite (o crescimento pede 7 exercícios; a
  estabilidade e o NPOP, 5; o β, ~5 anos de preço). A rentabilidade e a segurança (pelo EM Score, dos mesmos campos de
  balanço) são calculáveis juntas.

### 3.4 Avaliável e aprovada

- **Avaliável** pela estratégia: empresa não financeira (ou holding) com, no mês, pelo menos 1 indicador calculável
  (componente), pelo menos 1 componente calculável (QMJ completo) ou pelo menos 7 sinais calculáveis (F-score). Sinal
  calculável = todos os campos dele existem nos exercícios pedidos e os denominadores (AT, PC, PT, a quantidade) são
  positivos; as exceções são o ROE (PL ≤ 0), o GMAR e o ΔMARGIN (REC ≤ 0), que valem 0.
- **Aprovada**: avaliável e acima do corte (F-score: aprovados ÷ calculáveis ≥ 8/9; componente e QMJ: média > ½). Sem
  dado suficiente, não avaliável e nunca aprovada ("na dúvida, não aprova"); sem aprovada, o caixa fica no CDI.

## 4. Regra de compra

### 4.1 Variante principal (motor de tese)

- **Candidata**: aprovada no mês, no universo, com negócio e preço no mês (nunca ao preço carregado).
- **Alvo**: as posições abertas que continuam aprovadas, mais novas aprovadas **sorteadas** (sem reposição), até
  **N = 10** posições; sem obrigação de completar N.
- **Peso máximo** de 1/N do patrimônio na rodada (`portfolio.alocar_com_teto`); o que não couber fica no CDI.
- Sem aprovada, nada é comprado e o caixa rende o CDI.
- Posição aberta que deixou de ser aprovada é mantida até a venda (seção 5) e não recebe caixa; a posição sem negócio
  no mês, ou fora do universo do mês, também não recebe caixa (a candidata do H).
- Rodadas (`Q` nos meses 3, 6, 9 e 12; `M` todo mês), aporte e momento (fechamento do último pregão) como no H.

### 4.2 Variante "nunca vende" (o motor do A)

- Em cada rodada, o caixa (aporte, provento creditado e caixa parado) vai em partes iguais para até **N aprovadas
  sorteadas**; com menos de N aprovadas, para as que houver; sem aprovada, o caixa fica no CDI e entra inteiro na
  próxima rodada com aprovada. Sem peso máximo (a regra do A).
- Nunca vende; só o fim de série (nº180).

## 5. Regra de venda (variante principal)

- **Perda da aprovação** (inclusive por deixar de ser avaliável): vende por inteiro, só depois de **12 meses** desde a
  1ª compra (a permanência do H, nº224 ponto 18); antes disso, fica sem reforço.
- Não há tese realizada: o J não olha preço.
- Sem negócio no mês, a venda espera a próxima rodada (nº167). **Fim de série** pela nº180, ignorando o prazo.

## 6. Dividendos

Os do H: `nenhum`, `acao` e `carteira`; dividendo isento; JCP líquido do IR retido (nº188).

## 7. Custos e imposto

Os do H: 15% sobre o ganho líquido do mês com compensação de prejuízo, custo medido contra o capital do instante
(nº187, nº227); corretagem por ordem no cenário `corretagem` (nº189–nº190), nos 4 aportes (nº219). A variante "nunca
vende" paga a corretagem como o A. O caixa rende o CDI e, no cenário com corretagem, paga o carregamento do CDI
investível, a mesma régua (nº298, revisa a nº160).

## 8. Réguas, inferência e hipóteses

### 8.1 Variantes e janela

- **Variantes**: as 6 estratégias na regra principal (seção 4.1 e 5) e as mesmas 6 na regra "nunca vende" (seção
  4.2; **variante**, nunca a principal).
- **Cenário principal**: `Q_carteira_corretagem_a12000`, N = 10, a regra principal; o resto é robustez. Os 30
  cenários e a grade de N, como nos outros estudos. Sem sensibilidade.
- **Janela**: **2001-01 a 2025-12** para as 6 estratégias, a do H e do I (nº247); cada estratégia fica no CDI até
  haver empresa aprovada.
- **Leitura descritiva pré-registrada** (sem teste e sem critério): por subperíodo (2001–04, 2005–08, 2009–15,
  2016–25), o CAGR e o drawdown de cada estratégia, das réguas e das referências, no cenário principal e no N padrão
  (`subperiodos.csv`), ao lado da composição média do período. Nenhuma hipótese muda por ela.

### 8.2 Réguas

- **`CX_<estratégia>`** (só na regra principal): para cada simulação do J, o espelho (`tese.DecisorEspelhoPorSimulacao`,
  que monta o `tese.DecisorEspelho` do H) copia a agenda **daquela** simulação — quantas vendas, quantas posições e a
  fração investida em cada rodada, ou seja, o mesmo caixa e o mesmo giro — e sorteia no **grupo avaliável** da
  estratégia no mês (as mesmas empresas que ela avalia), com o teto de 1/N; o sorteio usa um fluxo próprio da semente
  (não o da estratégia, para o pareamento ficar independente); mesmos custos, imposto, dividendo e fim de série. As
  condições são as da `CX_ref` do H: as vendas são sorteadas entre as posições com negócio no mês, sem a permanência
  de 12 meses, e o reforço vale para toda posição aberta com negócio, mesmo fora do universo ou do grupo avaliável.
  J − CX = o efeito da aprovação com a mesma exigência de dado, o mesmo giro e o mesmo caixa.
- **`A_ref`** (universo inteiro, nunca vende): a régua natural da variante "nunca vende" (J_nunca − A = o efeito da
  qualidade no buy and hold).
- **CDI** e **Ibovespa** (investíveis com corretagem, nº219).
- **H e I como referência**, na mesma janela 2001–2025, fora das famílias, só no N padrão: o núcleo do H (LR, Gordon e
  DCF, venda no V_base) e o I principal (com confiança, venda no V_base).

### 8.3 Inferência (nº192)

Bootstrap estacionário studentizado e Romano-Wolf, dentro do cenário e global por aporte, sobre a quota mediana das
simulações (como nos estudos aleatórios B e C):
- família **`qualidade`** (a principal): as 6 estratégias na regra principal, contra a `CX` própria (pareada), CDI,
  Ibovespa e `A_ref`;
- família **`nunca_vende`**: as 6 na regra "nunca vende", contra `A_ref`, CDI e Ibovespa.
H e I: p bruto, fora das famílias (o p de Romano-Wolf que as tabelas de robustez mostram para as famílias de
referência, `referencia_h` e `referencia_i`, não é usado).

### 8.4 Hipóteses (registradas antes de rodar, nº244; janela da nº247)

No cenário principal e na janela 2001–2025. O QMJ completo muda de composição no tempo (seção 3.3), e a leitura por
subperíodo mostra a composição de cada período.
- **Hj1 (do usuário)** — o QMJ completo supera a sua `CX` e o CDI: excesso anualizado > 0 sobre cada uma, com p de
  Romano-Wolf < 5% (unicaudal) na família `qualidade` do cenário. Confirmada se as duas; parcial se uma; refutada se
  nenhuma.
- **Hj2** — o mesmo para o F-score.
- **Hj3** — o CAGR do QMJ completo > a mediana dos CAGR dos 4 componentes isolados (regra principal). Estimativa
  pontual, sem teste: confirmada se maior, refutada se menor ou igual. Robustez reportada: a fração dos 30 cenários
  em que vale.
- **Hj4** — na regra "nunca vende", o QMJ completo e o F-score superam o `A_ref`: excesso anualizado > 0 com p de
  Romano-Wolf < 5% (unicaudal) na família `nunca_vende` do cenário. Confirmada se os dois; parcial se um; refutada se
  nenhum.
- **Leitura, sem critério**: J − J_nunca (a diferença de CAGR entre a regra principal e a "nunca vende", por
  estratégia) — o efeito da regra de venda, como o F − E no quant.
- **Expectativa do usuário**, sem ser critério: resultado menor que o de valor (H e I), mas positivo.
- **Fora de critério e proibido**: o melhor componente escolhido depois como referência ou como filtro do K; escolher
  a regra de venda do K pelo resultado do J.
- Implementação: `estudo.tabela_hipoteses_j` grava `hipoteses.csv` (uma linha por parte de cada hipótese: critério, o
  número, a referência, p e o veredito).

### 8.5 Métricas próprias

As do motor (fração em caixa, posições médias, giro, imposto, corretagem, vendas pela perda da aprovação,
permanência) e, sem retorno:
- a **cobertura** (`cobertura.csv`): por mês e estratégia, empresas do universo, não financeiras (e, entre elas, as
  sem exercício divulgado), avaliáveis e aprovadas, e a composição — por componente, quantas com 1…n indicadores calculáveis; no QMJ, com 1, 2, 3 e 4
  componentes; no F-score, com 7, 8 e 9 sinais;
- a **composição do QMJ** (`composicao_qmj.csv`): por mês, quantas empresas avaliáveis com cada combinação de
  componentes.

## 9. Parâmetros e onde mudar

| Chave do `config.yaml` | Efeito |
|---|---|
| `estrategias` | as estratégias rodadas (as 6) |
| `regras` | as regras de compra e venda (`principal`, `nunca_vende`) |
| `referencias_h`, `referencia_i` | os métodos do H e a variante do I rodados como referência |
| `periodo_inicio`, `periodo_fim`, `n`, `aporte_anual` | a janela (2001-01 a 2025-12), N e aporte |
| `seed_base`, `n_sims` | semente e simulações |
| `aliquota_ganho_capital`, `histerese_liquidez`, `remunerar_caixa_cdi`, `deslistagem` | como no H |

Os cortes (8/9 dos sinais do F-score com pelo menos 7 calculáveis, ½, pelo menos 1 indicador e 1 componente, β = 1,
o EM Score de 5,65, a tolerância de emissão de 10⁻⁴, 1 prejuízo em 5) ficam em `qualidade.py`; o prazo da venda, em `tese.PERMANENCIA_QUEBRADA_MESES`.

## 10. Limitações próprias do estudo

- **Composição que muda no tempo**: o crescimento de 5 anos pede 7 exercícios e o β, ~5 anos de preço; no começo da
  janela o QMJ completo tem mais empresas com 3 componentes (sem o crescimento) e menos indicadores por componente, e
  o F-score tem só 7 sinais (sem CFO e ACCRUAL) até o fluxo de caixa da DFC (2006). O resultado de 2001–2008 não mede
  exatamente a mesma coisa que o de 2016–2025.
- **F-score sem aprovada** por meses seguidos no começo da janela (a regra é 7 de 7): a estratégia fica no CDI.
- **QMJ sem a rentabilidade**: a regra de pelo menos 1 componente admite o QMJ só com o payout, ou com a segurança
  (só o β) e o payout, na empresa sem os campos da rentabilidade e do EM Score — poucas dezenas de empresa-mês.
- **Balanço individual no trimestre sem consolidado**: a base usa o consolidado e, no trimestre em que a empresa só
  publicou o individual, o individual inteiro (valores e data de divulgação do mesmo balanço; nº249–nº254). A
  empresa sem nenhum exercício divulgado não é avaliável em nenhuma estratégia.
- **Poucas avaliáveis no começo**: em 2001–2004 o universo tem ~30–40 empresas não financeiras, e cada estratégia
  avalia uma parte delas; a estratégia fica no CDI quando nenhuma é aprovada.
- **Sem limite de idade do exercício t**, como no H: algumas dezenas de empresa-mês avaliáveis têm o exercício t de 4
  a 10 anos antes da decisão.
- **QMJ traduzido**: só o sinal de cada indicador conta (perde-se a intensidade); GPOA > 0 e GMAR > 0 dizem quase o
  mesmo (lucro bruto positivo); o LEV e o O-score ficam fora.
- **Crescimento com rf nominal**: a queda da Selic aumenta o lucro residual sem mudança na empresa (viés para cima no
  sinal absoluto).
- **F-score fora das ações de valor**: o artigo só o testa no quintil de maior BM; sinais pensados para empresas em
  dificuldade (mais dívida ou emissão não é sempre ruim numa empresa saudável); o ΔLEVER exige queda estrita (a empresa
  sem dívida nos dois anos não pontua).
- **Poucas aprovadas** no F-score (com F ≥ 8, de 3 a 27 empresas por ano em 2015–2025, nº241): o J fica em parte no CDI por regra;
  na variante "nunca vende", com menos de N aprovadas, o aporte se concentra nelas (sem o teto de 1/N, a regra do A).
- **β** usa preço (risco de mercado, não valuation).
- Seguradoras com `Format` de não financeira (PSSA3, SULA11, CXSE3) são avaliáveis se os sinais forem calculáveis.
- Lucros retidos aproximados por PL − capital social (inclui reservas de capital e ajustes de avaliação).
- **Imposto assimétrico** (limitação registrada, nº298): o imposto de ganho de capital é pago por este estudo e não pelo CDI, pelo Ibovespa nem pelas carteiras que nunca vendem (A, E e o J "nunca vende"); o arrasto joga contra a estratégia e é medido pela robustez posterior sem imposto (`--sem-imposto`).

## 11. Decisões que definem o estudo

nº195 (filosofia), nº196 (`METODO.md`), nº201 (roteiro: J com critérios absolutos), nº202 (ponto 8), nº224 (ke,
permanência, motor de tese), nº235 e nº239 (data de decisão), nº240 (literatura), nº241 (medição do dado), nº242
(absoluta × relativa), nº243 (a proposta), nº244 (a especificação congelada, com a variante "nunca vende"), nº245
(a implementação) e nº247 (a janela 2001–2025 e o dado parcial).
