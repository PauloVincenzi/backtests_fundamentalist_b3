# Métodos de valor justo por ação — pesquisa para a fase fundamentalista

> Relatório de 07/10/2026 (`DECISOES.md`, nº197 e nº198), revisto em
> 08/10/2026 (nº204–nº209: premissas, cenários, DCF por value drivers, séries
> da Economatica) e em 10/10/2026 (nº224, nº225: o Estudo H implementa os
> métodos da seção 4 com os parâmetros congelados na nº224, antes de qualquer
> resultado). O método do H, como está no código, fica em
> `cases/H_valor_justo/METODO.md`.

## 1. Objetivo e convenções

O objetivo é um **valor justo por ação, em R$**, para comparar com o preço do
mês: margem = 1 − P/V. O preço P é o preço **bruto** de fechamento do mês
(`COT__PRECO_FECHAMENTO_BRUTO`), o mesmo do valor de mercado do motor (nº159).
O conjunto tem de ser enxuto (cada setor admite só alguns métodos) e cada
método precisa de fundamento teórico ou de uso de mercado amplo.

| Símbolo | Significado | Coluna da `base_final` |
|---|---|---|
| Q | ações da empresa (todas as classes) | `QTD__QTD_ACOES_VIGENTE` (÷ ações por unit, `units.py`) |
| LL | lucro líquido dos controladores, 12 meses | `DEM__Net Income__12m` (consolidado `DEM__Consol Net Inc__12m` só onde falta) |
| PL | patrimônio líquido dos controladores | `DEM__Stock Eq Par` (total `DEM__Stock Eq Total` só onde falta) |
| LPA, VPA | LL ÷ Q, PL ÷ Q | — |
| D | proventos em dinheiro por ação, 12 meses | `proventos_estruturados.parquet` (nº188); `PROV__DINHEIRO_TOTAL_RS_POR_ACAO` por mês |
| EBIT, EBITDA, receita | 12 meses | `DEM__EBIT__12m`, `IFIN__EBITDA__12m`, `DEM__Revenues__12m` |
| DL | dívida líquida | `IFIN__TtNetDebt` |
| MI | participação de minoritários no PL | `DEM__MinInt` |
| t | alíquota de IR efetiva | `DEM__Income Tax__12m` (+ `DEM__DeInTa__12m`) ÷ `DEM__Pretax Income__12m` |
| ke | custo do capital próprio (real) | externo (seção 7) |
| g | crescimento de longo prazo (real) | Focus, PIB esperado, teto 3% (seção 8) |
| ω | persistência do lucro anormal | literatura (seção 3.1) |

Convenções (as premissas completas estão na seção 8):
- **Normalização**: média dos últimos 5 anos (20 trimestres de balanço
  divulgado), cada ano trazido a R$ do mês pelo IPCA; mínimo de 3 anos para a
  empresa ser avaliada. O balanço de cada mês é o vigente na data de decisão
  (nº147), então a média também é point-in-time.
- **ke real e g real**: com fundamentos em R$ do mês, tudo é em termos reais
  (Gordon nominal com g = inflação: D·(1 + π)/(k − π) ≈ D/k_real). O g de
  longo prazo do cenário base é o PIB esperado do Focus (teto 3%); o
  conservador usa 0 (nº204, nº206).
- **Por ação**, na quantidade vigente da empresa e com o preço da classe
  escolhida (a convenção da Economatica para empresa multiclasse, nº159).

## 2. Por que muitas fórmulas dão o mesmo ranking

Com ke e g iguais para todas as empresas, o valor justo de cada método, dividido
pelo preço, é uma função dos mesmos rendimentos que o E e o F já ranqueiam:

| Método (ke, g comuns) | V ÷ P | Ranking pela margem é o ranking por |
|---|---|---|
| Bazin | DY ÷ 0,06 | DY normalizado |
| Gordon com g = 0 | DY ÷ ke | DY normalizado |
| P/L justificado com g = 0 | payout·E/P ÷ ke | DY normalizado (= payout·E/P) |
| P/VPA justificado com g = 0 | E/P ÷ ke | E/P normalizado |
| Lucro residual com persistência ω | [1 − ω·ke/(1 + ke − ω)]·VPA/P + [ω/(1 + ke − ω)]·E/P | combinação linear fixa de VPA/P e E/P |
| Número de Graham | √(22,5·E/P·VPA/P) | média geométrica de E/P e VPA/P |
| EPV | [EBIT·(1 − t)/WACC − DL − MI] ÷ VM | um rendimento operacional sobre o EV, ajustado pela estrutura de capital |
| DCF por value drivers | [NOPAT·f(g, RONIC, WACC) − DL − MI] ÷ VM | o mesmo rendimento operacional, ponderado pelo crescimento e pelo retorno da própria empresa |
| Comparáveis setoriais | (m_setor·EBITDA − DL − MI) ÷ VM | EBITDA/EV relativo à mediana do setor |

Consequências:
1. Valor justo = métrica × constante ⇒ o top N pela margem é o top N pela
   métrica: continua sendo quant (nº195).
2. As formas fechadas mais ricas (lucro residual, Graham) são compostos de
   rendimentos — compostos quant, se ranqueados.
3. A diferença de verdade vem de: fundamento normalizado (a média de 5 anos
   não é o último 12 meses); múltiplo justificado por fundamento da empresa
   (ROE, payout); matriz de aplicabilidade (cada empresa só nos métodos que
   valem para ela); combinação de métodos com penalidade por divergência; e,
   sobretudo, a **decisão absoluta** — limiar, caixa quando nada passa, venda
   em V·(1 + prêmio) ou pela tese quebrada, nunca pelo ranking.
4. ke por empresa (beta) também diferenciaria os métodos, mas é o insumo mais
   ruidoso; entra só como sensibilidade (seção 7).

## 3. Os métodos

Cada método: fórmula; insumos e colunas; tipo; onde se aplica e onde não;
distorções contábeis; parâmetros livres (risco de sobreajuste); uso de mercado
e evidência; veredito.

### 3.1 Lucro residual / EBO (Ohlson)

- **Fórmula**: V₀ = PL₀ + Σₜ (LLₜ − ke·PLₜ₋₁)/(1 + ke)ᵗ. Com o lucro anormal
  xᵃ = LL − ke·PL₋₁ seguindo xᵃₜ₊₁ = ω·xᵃₜ (a dinâmica linear de Ohlson, 1995,
  sem a "outra informação"): **V = PL + ω/(1 + ke − ω)·xᵃ**. Regime estável com
  crescimento g: V = PL + (ROE − ke)·PL/(ke − g).
- **Insumos**: LL normalizado, PL de abertura (12 meses antes), ke, ω. Colunas:
  `DEM__Net Income__12m`, `DEM__Stock Eq Par`. Cobertura de LL: 61% das linhas
  em 1997, 88% em 2005, 95% desde 2010.
- **Tipo**: intrínseco (ke; ω no lugar de g).
- **Aplica**: não financeiras, **bancos e seguradoras** (é o método natural para
  financeiras, cujo ativo e passivo estão a valor de mercado ou perto dele e
  cujo fluxo de caixa não se define — Damodaran, cap. 21), não pagadoras,
  prejuízo (xᵃ < 0 dá V < PL, uma leitura válida). **Não aplica**: PL ≤ 0.
  Holding: lucro é equivalência patrimonial, com ressalva.
- **Distorções**: violação do *clean surplus* (ajustes de avaliação patrimonial
  direto no PL desde 2008; reserva de reavaliação antes); recompra e emissão;
  conservadorismo (intangível gerado internamente não está no PL, o que infla o
  ROE); a correção monetária de balanço foi extinta em 1996 (Lei 9.249/95), e o
  PL de 1995–1996 não é comparável ao seguinte.
- **Parâmetros livres**: ke, ω, janela de normalização (3). ω vem da
  literatura: Dechow, Hutton & Sloan (1999) estimam a persistência do lucro
  anormal em 0,62 nos EUA (a persistência média do lucro residual; conferida na
  nº224, citada em Dechow & Schrand, CFA Research Foundation, 2004).
  ω = 1 é a forma estável com g = 0 (V = LL/ke); ω = 0 é V = PL.
- **Uso e evidência**: base da avaliação contábil (Ohlson, 1995; Penman); erros
  de avaliação menores que DCF e DDM em horizonte finito (Penman & Sougiannis,
  1998; Francis, Olsson & Oswald, 2000); o V/P de lucro residual prevê retorno
  por até 3 anos, sem ser explicado por beta, B/P ou tamanho (Frankel & Lee,
  1998, com previsão de analista — aqui não há). No mercado, é a lógica de P/VPA
  × ROE dos bancos e do EVA.
- **Veredito**: **entra, núcleo** da Fase 2 (o método com maior cobertura e o
  único que vale para financeiras e para prejuízo).

### 3.2 P/VPA justificado

- **Fórmula**: P/VPA = (ROE − g)/(ke − g) ⇒ V = VPA·(ROE − g)/(ke − g). É o
  lucro residual em regime estável; com g = 0, V = LPA/ke.
- **Insumos**: ROE normalizado (`IFIN__ROE (avg)__12m`, ~90% desde 2005, ou
  LL ÷ PL médio), VPA, ke, g.
- **Tipo**: intrínseco. **Aplica/não aplica**: como 3.1.
- **Distorções**: as do 3.1; ROE alto de PL pequeno explode o múltiplo.
- **Parâmetros livres**: ke, g, janela.
- **Uso**: forma padrão de avaliar bancos (sell-side, CFA).
- **Veredito**: **funde-se com o 3.1** (é o 3.1 com ω = 1); não entra como
  método separado na combinação.

### 3.3 Desconto de dividendos (Gordon)

- **Fórmula**: V = D₁/(ke − g) = D₀·(1 + g)/(ke − g). Com g = 0 real (cenário
  conservador) e D em R$ do mês: V = D/ke; no base, g = PIB esperado (≤ 3%).
- **Insumos**: D normalizado (média de 5 anos dos proventos em dinheiro por
  ação, em R$ constantes, líquido do IR do JCP (nº188, nº224), o que o acionista
  pessoa física recebe, nº188); ke, g. Proventos cobrem toda a janela
  (`proventos_estruturados`).
- **Tipo**: intrínseco.
- **Aplica**: pagadoras regulares (proventos em pelo menos 3 dos últimos 5
  anos), bancos, seguradoras, holdings (o dividendo da holding é o fluxo do
  acionista), utilidades. **Não aplica**: não pagadoras; prejuízo (o
  dividendo de quem tem prejuízo não se sustenta).
- **Distorções**: dividendo extraordinário (a média de 5 anos atenua);
  política de distribuição não é valor — empresa que retém com ROE > ke fica
  subavaliada (o caso que o 3.1 cobre); no Brasil, o dividendo obrigatório
  (Lei 6.404/76, art. 202; em geral 25% do lucro ajustado) põe um piso no
  payout, e o JCP mistura distribuição e benefício fiscal.
- **Parâmetros livres**: ke, g, janela. O valor explode quando ke − g → 0
  (por isso o teto de 3% no g).
- **Uso**: método de livro-texto (Gordon, 1962); preferido para financeiras
  quando o fluxo de caixa não se estima (Damodaran, cap. 21); a estratégia de
  dividendos é muito popular no varejo brasileiro.
- **Veredito**: **entra, núcleo** (pagadoras), e absorve o P/L justificado
  (3.5).

### 3.4 Preço-teto de Bazin

- **Fórmula**: V = D ÷ 0,06, com D = média dos proventos dos últimos anos
  (prática: 3 a 5 anos). P ≤ V ⇔ DY ≥ 6%.
- **Insumos**: D (bruto, como na prática de mercado).
- **Tipo**: prática de mercado — é Gordon com g = 0 e ke **nominal fixo** de 6%.
- **Aplica/não aplica**: como 3.3 (só pagadoras regulares).
- **Fundamento**: o 6% era, quando o livro foi escrito (Bazin, *Faça Fortuna
  com Ações*), um rendimento competitivo com a renda fixa. Não acompanha o
  juro: de 1997 a 2025 a Selic foi de 2% a mais de 40%; com CDI acima de 15%,
  um DY de 6% não é "barato" contra a renda fixa. É um limiar absoluto de DY,
  não uma avaliação.
- **Parâmetros livres**: 1 (os 6%, fixados pelo livro — sem risco de
  sobreajuste, mas sem teoria) e a janela de D.
- **Uso**: muito usado no varejo brasileiro (rankings de "preço-teto Bazin" em
  Investidor10, calculadoras, InfoMoney).
- **Veredito**: **entra como variante reportada** (prática de mercado, para
  medir o que o investidor de varejo usa), **fora da combinação principal**
  (é o 3.3 com um ke arbitrário).

### 3.5 P/L justificado

- **Fórmula**: P/L = payout·(1 + g)/(ke − g) ⇒ V = LPA·payout·(1 + g)/(ke − g),
  com g sustentável = ROE·(1 − payout).
- **Insumos**: LPA e payout normalizados (payout calculável por proventos ÷
  lucro desde 1997; `IFIN__Contr. payout__12m` só desde 2011), ROE, ke.
- **Tipo**: intrínseco.
- **Distorções**: g = ROE·(1 − payout) passa de ke com facilidade (ROE 30%,
  retenção 70% ⇒ g = 21%), e o valor explode; com g limitado ao crescimento de
  longo prazo da economia, o método volta a ser o 3.3.
- **Parâmetros livres**: ke, g (ou o teto de g), janela.
- **Veredito**: **funde-se com o 3.3** (D = payout × LPA); não entra separado.

### 3.6 Número de Graham (e a fórmula revisada)

- **Fórmula**: V = √(22,5 × LPA × VPA). O 22,5 = 15 × 1,5: o investidor
  defensivo de *The Intelligent Investor* não paga mais de 15 vezes o lucro
  médio de 3 anos nem mais de 1,5 vez o patrimônio, e Graham aceita o produto
  dos dois até 22,5. A fórmula como número é das plataformas, não do livro.
- **Revisada (1974)**: V = LPA·(8,5 + 2g)·4,4/Y, com g = crescimento esperado
  de 7 a 10 anos e Y = taxa dos títulos corporativos AAA (4,4% era a taxa de
  1962).
- **Insumos**: LPA (média de 3 anos, como no critério do investidor

  defensivo), VPA.
- **Tipo**: prática de mercado; relativo (as constantes fixam um múltiplo-alvo).
- **Aplica**: lucro e PL > 0. **Não aplica**: prejuízo ou PL ≤ 0 (raiz de
  número negativo); financeiras com ressalva (VPA de banco não é comparável).
- **Fora do contexto original**: as constantes são dos EUA de 1949–1973, com
  juro de longo prazo de 2% a 8%; no Brasil de juro real de 5% a 20%, 15 vezes
  o lucro não é barato, e a fórmula não reage ao juro. A revisada tenta
  corrigir isso, mas pede g de analista e uma taxa AAA brasileira que não
  existe com a mesma história.
- **Parâmetros livres**: 0 no número (constantes do livro); 2 na revisada (g,
  Y) mais as constantes calibradas.
- **Uso**: muito popular no varejo brasileiro ("preço justo de Graham" em
  Investidor10 e Status Invest); estudos acadêmicos brasileiros testam os
  critérios de Graham (ex.: repositório da UFU) com resultados favoráveis em
  janelas de 10 a 15 anos, sem universo point-in-time.
- **Veredito**: o número **entra como variante reportada**, fora da
  combinação principal; a fórmula revisada **sai**.

### 3.7 Earnings Power Value (Greenwald)

- **Fórmula**: EPV da firma = NOPAT normalizado ÷ WACC, NOPAT = EBIT
  normalizado × (1 − t); V = (EPV − DL − MI) ÷ Q. EBIT normalizado = margem EBIT
  normalizada × receita atual (a receita sustentável de Greenwald). Greenwald
  soma o excesso de depreciação sobre o capex de manutenção; aqui D&A ≈ capex
  de manutenção (simplificação registrada).
- **WACC**: ke·PL/(PL + DB) + kd·(1 − t)·DB/(PL + DB), pesos **contábeis**
  (pesos a mercado poriam o preço dentro do valor); kd, t e ke pelas premissas
  da seção 8.
- **Insumos**: `DEM__EBIT__12m` (49% em 1997, 84% em 2005, ~90% depois),
  `DEM__Revenues__12m`, t efetiva, `IFIN__TtDebtGr`, `IFIN__TtNetDebt`,
  `DEM__MinInt`, PL, `DEM__Financ Exp__12m`.
- **Tipo**: intrínseco, **sem crescimento**: é o DCF por value drivers (3.8)
  com g = 0.
- **Aplica**: não financeiras com EBIT normalizado > 0. **Não aplica**: bancos
  e seguradoras (EBIT e dívida não têm o mesmo sentido; a Economatica não
  calcula EV nem os múltiplos de EV para Banco Bra e Insur Bra — catálogo,
  8.2), holdings, PL ≤ 0.
- **Distorções**: EBIT com itens não recorrentes (a normalização atenua);
  arrendamento (IFRS 16, 2019+) muda EBIT e dívida; alíquota efetiva volátil.
- **Parâmetros livres**: os da seção 8 (nenhum próprio).
- **Uso**: tradição de Columbia (Greenwald et al., 2001); pouco difundido no
  varejo brasileiro.
- **Veredito** (nº205): **referência reportada, fora da combinação** — é o
  mesmo modelo que o DCF por value drivers com g = 0; contá-lo junto contaria o
  mesmo método duas vezes. Fica como o valor "sem crescimento" de cada empresa,
  em 3 cenários.

### 3.8 DCF

**DCF por value drivers (Koller, Goedhart & Wessels) — entra, núcleo (nº205)**

- **Fundamento**: DDM, DCF e lucro residual dão o mesmo valor sob premissas
  consistentes (Penman; Lundholm & O'Keefe, 2001); a diferença é o que se
  projeta e quão robusto é projetá-lo a partir do histórico. Aqui se projetam
  lucro operacional, retorno sobre o capital novo (RONIC) e crescimento — não o
  FCF da DFC.
- **Fórmula de regime estável**: valor da firma = NOPAT₁ × (1 − g/RONIC) ÷
  (WACC − g), NOPAT = EBIT normalizado × (1 − t); o termo g/RONIC é a taxa de
  reinvestimento.
- **Dois estágios**, em termos reais:
  - estágio 1, 10 anos: g parte do g do estágio 1 da empresa e RONIC do ROIC
    médio da empresa; os dois convergem linearmente para o g de longo prazo e
    para o WACC (no prazo de convergência do cenário). A cada ano:
    NOPATₜ₊₁ = NOPATₜ·(1 + gₜ), FCFₜ = NOPATₜ·(1 − gₜ/RONICₜ);
  - estágio 2: RONIC = WACC; valor terminal = NOPAT₁₁ ÷ WACC (crescer com
    retorno igual ao custo não cria valor, e o terminal não depende de g);
  - valor da firma = Σₜ FCFₜ/(1 + WACC)ᵗ + terminal/(1 + WACC)¹⁰; V = (valor da
    firma − DL − MI) ÷ Q.
- **Leitura**: crescer com RONIC abaixo do WACC reduz o valor (o FCF cai mais
  do que o NOPAT sobe) — economicamente certo, não um defeito.
- **Insumos**, todos na `base_final` (sem DFC): `DEM__EBIT__12m`,
  `DEM__Revenues__12m`, `DEM__Income Tax__12m`, `DEM__Pretax Income__12m`,
  `DEM__Stock Eq Par`, `IFIN__TtDebtGr`, `IFIN__TtNetDebt`, `DEM__MinInt`,
  `DEM__Financ Exp__12m`; cobertura da seção 7.1.
- **Aplica**: não financeiras com EBIT normalizado > 0 e capital investido (PL
  + DL + MI) > 0. **Não aplica**: bancos, seguradoras, holdings, PL ≤ 0.
- **Parâmetros**: os da seção 8 — de mercado (juro real, prêmio, g de longo
  prazo), da empresa (g do estágio 1, RONIC, kd, t, pesos) e de método
  (horizonte, prazo de convergência, RONIC = WACC no estágio 2); nenhum livre
  por empresa.
- **Uso**: o DCF é dominante no sell-side e nos laudos de avaliação; a forma
  por value drivers é a de Koller et al. (McKinsey).

**DCF com FCF explícito da DFC (FCFE/FCFF) — continua fora**

- V = Σ FCₜ/(1 + k)ᵗ + VT/(1 + k)ⁿ, VT = FCₙ₊₁/(k − g), com `IFIN__FCF__12m`,
  `IFIN__FCFCo__12m`, `DEM__Tot Cash Ope Act__12m`, `IFIN__Capex__12m`.
- Fora porque a cobertura passa de 50% só em 2007 (DFC obrigatória pela Lei
  11.638/07), o FCF é negativo em quem investe e o capex é irregular; o valor
  terminal depende de k − g.

### 3.9 EV/EBITDA justificado ou por comparáveis setoriais

- **Comparáveis**: m = mediana de EV/EBITDA das empresas do mesmo setor macro
  no mês (classe escolhida, EV > 0, EBITDA > 0, a própria fora, mínimo de 5
  pares); V = (m × EBITDA − DL − MI) ÷ Q. Financeiras: P/L setorial × LPA.
- **Justificado**: EV/EBITDA = (1 − t)·(1 − taxa de reinvestimento)·(1 + g)/
  (WACC − g) × (EBIT/EBITDA) — depende de reinvestimento e D&A projetados:
  é um DCF em forma de múltiplo.
- **Insumos**: `IFIN__EBITDA__12m`, `IFIN__TtNetDebt`, `DEM__MinInt`, setor
  macro (`setores.py`, cadastro de hoje).
- **Tipo**: comparáveis = **relativo** (o valor anda com o preço do setor);
  justificado = intrínseco.
- **Aplica**: não financeiras com EBITDA > 0 e setor com pares suficientes.
  **Não aplica**: holdings (sem pares), setores pequenos.
- **Distorções**: em setor caro, todas parecem justas; EBITDA ignora capex e
  IR; setor pelo cadastro atual (nº153).
- **Parâmetros livres**: mínimo de pares, estatística do setor (mediana).
- **Uso**: o múltiplo mais usado no sell-side brasileiro.
- **Veredito**: comparáveis **ficam fora do H** (nº224): não é valor individual
  pelos fundamentos da empresa, o EBITDA só tem cobertura a partir de ~2008 e o
  método traz 2 parâmetros próprios; ficam como candidatos ao I. O justificado
  **sai** (vira DCF).

### 3.10 NAV / soma das partes

- **Fórmula**: V = [Σᵢ participaçãoᵢ × valor de mercado da investida i +
  outros ativos a valor contábil − dívida e passivos da holding] ÷ Q. O
  desconto de holding (1 − P/V) tem causas estruturais (custo da holding,
  ineficiência tributária) e é acompanhado pelas próprias holdings (a Itaúsa
  publica o seu todo mês).
- **Insumos**: a lista de participações e o percentual de cada uma por data —
  **ausente** da base (viria dos formulários da CVM ou de uma extração ainda
  não identificada na Economatica); `DEM__Investm` (participações a valor
  contábil) só desde 2011, e valor contábil não é NAV (nº42).
- **Tipo**: intrínseco, para holdings com investidas listadas.
- **Veredito**: **fora** (nº216, nº222): a participação por investida, por
  data, não existe na base nem tem fonte identificada.

## 4. Conjunto recomendado (Fase 2)

| Método | Papel | Cenários | Onde vale |
|---|---|---|---|
| Lucro residual com persistência (3.1, absorve 3.2) | núcleo da combinação | 3 | todas, salvo PL ≤ 0 |
| Gordon sobre proventos normalizados (3.3, absorve 3.5) | núcleo da combinação | 3 | pagadoras regulares |
| DCF por value drivers (3.8) | núcleo da combinação | 3 | não financeiras com EBIT > 0 e capital investido > 0 |
| EPV (3.7) | referência reportada, fora da combinação (= DCF com g = 0) | 3 | não financeiras com EBIT > 0 |
| Bazin (3.4) | variante reportada, fora da combinação | valor único | pagadoras regulares |
| Número de Graham (3.6) | variante reportada, fora da combinação | valor único | lucro e PL > 0 |
| Comparáveis setoriais (3.9) | fora do H (nº224); candidato ao I | — | não financeiras com pares |
| NAV (3.10) | fora: sem dado (nº216) | — | holdings |

Saem: DCF com FCF explícito da DFC (3.8), Graham revisado (3.6), EV/EBITDA
justificado (3.9). Na combinação (fase 2b), uma empresa não financeira
pagadora tem 3 métodos do núcleo; um banco pagador, 2 (lucro residual e
Gordon); uma não pagadora, 1 ou 2 — e a divergência só se mede com pelo menos 2.
A combinação é feita por cenário (nº206).

### 4.1 Cenários (nº206; congelados na nº224)

Cada cenário é um deslocamento conjunto das premissas, nunca uma grade
combinatória:

| Premissa | Conservador | Base | Otimista |
|---|---|---|---|
| Prêmio de risco | 6% | 5% | 4% |
| g de longo prazo | 0% | Focus PIB de longo prazo (teto 3%) | Focus + 0,5 pp (teto 3%) |
| g do estágio 1 | metade do histórico (com teto) | histórico (com teto) | histórico, teto 1,5× |
| Convergência do RONIC para o WACC | 5 anos | 10 anos | 15 anos |
| Lucro, margem e EBIT normalizados | percentil 25 dos 5 anos | média dos 5 anos | 2º maior (mediana dos 3 maiores) |
| ω (lucro residual) | 0,42 | 0,62 | 0,82 |
| Dividendo (Gordon) | mínimo dos 5 anos | média dos 5 anos | média dos 5 anos |

Usos (nº224): compra com P < V_conservador, sem limiar adicional (o cenário
conservador já é a margem), e margem até 90%; venda pela tese realizada em
P ≥ V_base (variante 1) ou P ≥ V_otimista (variante 2), declaradas antes; a
largura (V_otimista − V_conservador) ÷ V_base é reportada, sem limite no H — o
limite, somado à divergência entre métodos, fica para o I.

## 5. Matriz de aplicabilidade (congelada na nº224)

| Condição | Lucro residual | Gordon | DCF value drivers | EPV (ref.) | Bazin | Graham | Comparáveis | NAV |
|---|---|---|---|---|---|---|---|---|
| não financeira, lucro e PL > 0, pagadora regular | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | — |
| não pagadora | ✔ | ✘ | ✔ | ✔ | ✘ | ✔ | ✔ | — |
| banco | ✔ (preferido) | ✔ | ✘ | ✘ | ✔ | ⚠ | ⚠ P/L ou P/VPA setorial | — |
| seguradora | ✔ | ✔ | ✘ | ✘ | ✔ | ⚠ | ⚠ P/L setorial | — |
| holding | ⚠ lucro = equivalência | ✔ | ✘ | ✘ | ✔ | ⚠ | ✘ | ✔ com dado |
| prejuízo normalizado | ✔ (V < VPA) | ✘ | só com EBIT > 0 | só com EBIT > 0 | ✘ | ✘ | ✘ (EV/EBITDA só com EBITDA > 0) | — |
| capital investido (PL + DL + MI) ≤ 0 | ⚠ | ⚠ | ✘ | ✘ | ⚠ | ⚠ | ⚠ | — |
| PL ≤ 0 | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ |
| cíclica | ✔ normalizado | ✔ normalizado | ✔ normalizado | ✔ normalizado | ✔ | ⚠ | ⚠ | — |
| abaixo da janela mínima de demonstrativos | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ | ✘ |

✔ aplica; ⚠ aplica com a ressalva da seção 3; ✘ não aplica; — não é o caso.

No H (nº224), ⚠ aplica com a ressalva; a linha do capital investido tira só o
DCF e o EPV; cíclicas não têm regra própria (todo método já normaliza). Como
cada condição sai da base:
- **banco / seguradora**: `DEM__Format` = `Banco Bra` / `Insur Bra` (uma seguradora com `Format` de não financeira,
  como a PSSA3, passa como não financeira); os bancos vêm em BRGAAP (Lei das S.A./COSIF) e as não financeiras em
  IFRS consolidado, como a extração os traz (nº298);
- **holding**: setor NAICS "Administração de empresas e empreendimentos"
  (o "Não Classificado" do `setores.py`); o critério por participações ÷ PL
  (só desde 2011) não é usado;

- **pagadora regular**: provento em dinheiro em pelo menos 3 dos últimos 5
  anos;
- **prejuízo normalizado**: média de 5 anos do LL ≤ 0; **PL ≤ 0**:
  `DEM__Stock Eq Par` ≤ 0;
- **capital investido**: `DEM__Stock Eq Par` + `IFIN__TtNetDebt` +
  `DEM__MinInt`;
- **cíclica**: setor macro Materiais Básicos ou Petróleo, Gás e
  Biocombustíveis (lista fechada antes);
- **janela mínima**: menos de 3 anos de balanços divulgados.

## 6. As 10 métricas atuais na fase fundamentalista

| Métrica | Produz valor justo? | Na fase fundamentalista | Entra no lugar |
|---|---|---|---|
| P/L | só com múltiplo justificado | sai como métrica | Gordon (P/L justificado) e lucro residual |
| EV/EBITDA | só com comparáveis ou múltiplo justificado | sai como métrica | comparáveis setoriais (reportado) e EPV |
| P/VPA | só com múltiplo justificado | sai como métrica | lucro residual (P/VPA justificado) |
| Dividend Yield | só com múltiplo justificado | sai como métrica | Gordon e Bazin |
| EV/Receita | só indicador relativo | sai | — |
| FCF Yield | só com múltiplo justificado | sai | — (o FCF vai para a Fase 3, qualidade do lucro) |
| PEG | só indicador relativo | sai | — |
| Lucro Residual (o do E: fluxo em R$) | só descontado e somado ao PL | sai na forma atual | lucro residual com persistência |
| DCF | sim | o FCF explícito sai; entra o DCF por value drivers (nº205) | DCF por value drivers |
| NAV | sim (holdings) | fora: sem dado (nº216) | — |

Nos estudos E, F e G as 8 métricas continuam como estão (nº199); DCF e NAV
saíram da lista deles (nº222).

## 7. Insumos de custo de capital e de crescimento

Reescrita na nº207–nº208: a Economatica tem juro real, expectativas Focus,
índices e beta (catálogo, seção 9), o que a primeira versão desta seção não
sabia — o catálogo só cobria o que tinha sido capturado.

### 7.1 Dado observado já no projeto

Na `base_final` (fração das linhas do universo NEFIN com o campo preenchido):

| Coluna | 1997 | 2000 | 2005 | 2010 | 2015 | 2020 | 2025 |
|---|---|---|---|---|---|---|---|
| `DEM__Net Income__12m` | 0,61 | 0,73 | 0,88 | 0,95 | 0,96 | 0,98 | 0,99 |
| `DEM__Stock Eq Par` | 0,71 | 0,81 | 0,93 | 0,97 | 0,97 | 0,99 | 1,00 |
| `IFIN__ROE (avg)__12m` | 0,46 | 0,73 | 0,87 | 0,94 | 0,93 | 0,93 | 0,95 |
| `DEM__Income Tax__12m` | 0,61 | 0,73 | 0,88 | 0,95 | 0,92 | 0,92 | 0,97 |
| `DEM__EBIT__12m` | 0,49 | 0,65 | 0,84 | 0,87 | 0,90 | 0,90 | 0,93 |
| `IFIN__TtNetDebt` | 0,57 | 0,68 | 0,89 | 0,90 | 0,91 | 0,90 | 0,93 |
| `DEM__MinInt` | 0,71 | 0,81 | 0,93 | 0,97 | 0,97 | 0,99 | 1,00 |
| `IFIN__Contr. payout__12m` | 0 | 0 | 0 | 0 | 0,90 | 0,90 | 0,93 |
| `IFIN__FCF__12m` | 0 | 0 | 0 | 0,78 | 0,89 | 0,88 | 0,92 |
| `DEM__Investm` | 0 | 0 | 0,01 | 0 | 0,92 | 0,91 | 0,94 |

Primeiro ano com cobertura ≥ 50%: payout da Economatica 2011; FCF, FCF da
firma e dividendos pagos da DFC 2007; participações 2011; ROE 2000. O payout
por proventos ÷ lucro cobre a janela inteira. O universo tem 6,6% das linhas
em `Banco Bra` e 0,6% em `Insur Bra`; 17,5% das linhas com lucro têm lucro
≤ 0, e 1,9% das com PL têm PL ≤ 0. Também na base: `DEM__Financ Exp__12m`
(kd), `IFIN__TtDebtGr`, `DEM__Revenues__12m`, `DEM__Pretax Income__12m`.

Fora da base, em `data/series_macro_economatica/` (nº215, nº216): CDI e
Selic diários, IPCA mensal e Ibovespa diário da Economatica, que o motor lê
como benchmarks; premissas de mercado mensais (juro real, IPCA esperado, g de
longo prazo) e o beta de 60 meses.

### 7.2 Séries de mercado: fonte e termo (nº211, nº215)

Extraídas por `src/scripts/_extrair_series_macro_economatica.ipynb`; termos
confirmados no Add-in (catálogo da Economatica, seção 9.9) e cobertura da
sonda de 09/10/2026.

| # | Série | Fonte | Código / ativo | Termo | Desde | Uso |
|---|---|---|---|---|---|---|
| 1 | IPCA esperado 12 meses | BCB, Focus (dados abertos, download manual); Economatica só confere (desde 2020) | `ExpectativasMercadoInflacao12Meses`: `IPCA`, suavizada, base 0 (`IPCA12MD30S<BCB>` na Economatica) | `Mediana` (`ExpMedian`) | 2001-12 | juro real antes da NTN-B |
| 2 | PIB Total esperado por ano | BCB, Focus (idem) | `ExpectativasMercadoAnuais`: `PIB Total`, base 0, por `DataReferencia` (`PIBT<AAAA>D30<BCB>`) | `Mediana` (`ExpMedian`) | 1999-07 | g de longo prazo |
| 3 | Juro real | Economatica (Anbima) | ISIN `<BraANB>` de toda NTN-B `760199` e `760100`, inclusive vencidas | `YTM`, `Maturity date`, `Name` | 2004-01 | juro real ~10 anos |
| 4 | CDI | Economatica | `CDI Acumulado<BraNa>` | `Close` | 1986-03 | benchmark e caixa |
| 5 | Selic | Economatica | `LFT Acumulado<BraNa>`; `PAN12TJOVER12` (conferência) | `Close` | 1986-06 | juro real 1997–2003 |
| 6 | Ibovespa | Economatica | `IBOV` | `Close` | 1968-01 (mensal); 1986-01 (diário) | benchmark e beta |
| 7 | Beta | Economatica | ticker do universo de extração | `Beta`, `"60m"` | 1995 | sensibilidade do ke; = MQO de 60 retornos mensais até t |
| 8 | IPCA realizado | Economatica (IBGE) | `IPCAIBGE<IBGE>` (número-índice) | `Close` | 1979-12 | deflator; juro real antes do Focus |

### 7.3 Fora da Economatica

| Fonte | Série | Papel |
|---|---|---|
| BCB, Focus (2 CSV em `data/series_macro_economatica/bcb_focus/`, nº215) | IPCA esperado 12 meses e PIB esperado por ano | itens 1 e 2 da 7.2 |
| Damodaran (`histimpl`, `ctryprem`) | prêmio implícito e de risco país | referência bibliográfica do prêmio, sem série no modelo |
| Ipeadata | EMBI+ (1994 a jul/2024, descontinuado) | referência; risco-país não se soma ao ke |

### 7.4 Calculado internamente

| Insumo | Regra | Point-in-time |
|---|---|---|
| beta interno | retorno mensal da série `AJUSTADO` contra o Ibovespa, 60 meses até t | por construção |
| juro real de 10 anos | interpolação linear das NTN-B (760199 e 760100, sem as de menos de 1 ano até o vencimento) entre o vencimento logo abaixo e o logo acima de 10 anos; sem os dois, o mais próximo, marcado | taxa do último dia útil do mês, desde 2004-01 |
| juro real antes da NTN-B | Selic − IPCA esperado (Focus BCB); antes, Selic − IPCA de 12 meses divulgado; forma exata (1 + i)/(1 + π) − 1 | Focus no 1º dia útil da semana seguinte; IPCA após a divulgação |
| g de longo prazo | PIB Total do ano mais distante com valor (até t+4), teto 3% | Focus no 1º dia útil da semana seguinte; ano e horizonte registrados |
| premissas da empresa | seção 8 | balanços divulgados até a data |

### 7.5 Premissa decidida

As premissas e a tabela de cenários estão na seção 8 e na 4.1. Consequência
registrada, não corrigida: o juro real de curto prazo entre 15% e 25% a.a. em
1997–1999 dá ke de 20% a 30%, poucas empresas com margem e muito caixa — o que
um investidor exigindo esse retorno faria na época.

## 8. Premissas

Regras (nº204, também no `CLAUDE.md`):
- (a) premissa de mercado é igual para todas as empresas na mesma data e varia
  no tempo onde há série point-in-time;
- (b) premissa da empresa vem do histórico dela, por regra escrita antes;
  nunca um valor único para todas;
- (c) nenhuma premissa é escolhida pelo retorno do backtest;
- (d) g de longo prazo = PIB esperado do Focus (ano mais distante até t+4),
  teto 3%, 0% antes do Focus;
- (e) premissas macro são nacionais, nunca setoriais (a perpetuidade de nenhum
  setor cresce acima da economia; setores do IBGE ≠ setores macro do projeto;
  séries setoriais realizadas são revisadas; cada série é mais um parâmetro);
- (f) juro real livre de risco: NTN-B ~10 anos → Selic − IPCA esperado →
  Selic − IPCA de 12 meses divulgado; prêmio fixo; risco-país não se soma.

| Premissa | Tipo | Fonte ou regra | Série ou coluna | Point-in-time | Base |
|---|---|---|---|---|---|
| juro real livre de risco | de mercado | NTN-B ~10 anos; antes, Selic − IPCA esperado; antes, Selic − IPCA 12m divulgado | itens 3, 1, 5 e 8 da 7.2 | último dia útil do mês; Focus no 1º dia útil da semana seguinte; IPCA após divulgação; coluna de origem por mês | a série do mês |
| prêmio de risco | de método | Damodaran (EUA, ~2% a ~6,5% em 1997–2025); implícito brasileiro ~6% (Insper) | constante | fixo | 5% |
| ke real | de mercado | juro real + prêmio | — | herda | juro real + 5% |
| g de longo prazo | de mercado | Focus PIB Total (BCB), ano mais distante até t+4, teto 3%; 0% antes do Focus | item 2 da 7.2 | 1º dia útil da semana seguinte; último valor antes da decisão; ano e horizonte registrados | Focus (≤ 3%) |
| IPCA realizado | de mercado | número-índice | item 8 da 7.2 (ou CSV do BCB) | a partir da divulgação (dia 15 do mês seguinte) | — |
| beta | da empresa (só sensibilidade) | 60 meses × Ibovespa; encolhido para 1 (Blume) | item 7 da 7.2 | 60 retornos mensais até t (conferido na sonda, nº215) | fora do base |
| g do estágio 1 | da empresa | CAGR real da receita em 5 anos, piso 0, teto | `DEM__Revenues__12m` ÷ IPCA | balanços divulgados | histórico, teto 10% |
| RONIC | da empresa | ROIC médio de 5 anos; ROIC = NOPAT ÷ (PL + DL + MI) | `DEM__EBIT__12m`, t, `DEM__Stock Eq Par`, `IFIN__TtNetDebt`, `DEM__MinInt` | balanços divulgados | histórico |
| kd | da empresa | despesa financeira ÷ dívida bruta média, real, entre o juro real e o teto | `DEM__Financ Exp__12m`, `IFIN__TtDebtGr` | balanços divulgados | histórico, teto juro real + 8 pp |
| alíquota de IR | da empresa | efetiva, média de 5 anos, [0; 40%], 34% na falta | `DEM__Income Tax__12m` (+ `DEM__DeInTa__12m`) ÷ `DEM__Pretax Income__12m` | balanços divulgados | histórico |
| payout | da empresa | proventos ÷ lucro, 5 anos | `proventos_estruturados`, `DEM__Net Income__12m` | data-com e balanços divulgados | histórico |
| pesos do WACC | da empresa | contábeis: PL e dívida bruta | `DEM__Stock Eq Par`, `IFIN__TtDebtGr` | balanço vigente | balanço vigente |
| fundamentos normalizados | da empresa | lucro, margem EBIT, EBIT e dividendo de 5 anos em R$ constantes (mínimo 3 anos) | colunas da 7.1 | balanços divulgados | média de 5 anos |
| ω | de método | Dechow, Hutton & Sloan (1999) | constante | fixo | 0,62 |
| horizonte do estágio 1 | de método | Koller et al. | constante | fixo | 10 anos |
| convergência do RONIC → WACC | de método | Koller et al. | constante | fixo | 10 anos |
| RONIC no estágio 2 | de método | Koller et al. | — | — | = WACC |
| constantes de Bazin e de Graham | de método | os livros | constante | fixo | 6%; 22,5 |

Os cenários conservador e otimista deslocam essas premissas em conjunto (4.1).

## 9. Fontes

Literatura:
- Ohlson, J. (1995). Earnings, book values, and dividends in equity valuation.
  *Contemporary Accounting Research*, 11(2), 661–687.
- Dechow, P., Hutton, A., Sloan, R. (1999). An empirical assessment of the
  residual income valuation model. *Journal of Accounting and Economics*,
  26(1–3), 1–34. https://ideas.repec.org/a/eee/jaecon/v26y1999i1-3p1-34.html
- Frankel, R., Lee, C. (1998). Accounting valuation, market expectation, and
  cross-sectional stock returns. *Journal of Accounting and Economics*, 25(3),
  283–319.
- Lee, C., Myers, J., Swaminathan, B. (1999). What is the intrinsic value of
  the Dow? *Journal of Finance*, 54(5), 1693–1741.
- Penman, S., Sougiannis, T. (1998). A comparison of dividend, cash flow, and
  earnings approaches to equity valuation. *Contemporary Accounting Research*,
  15(3), 343–383. https://ideas.repec.org/a/wly/coacre/v15y1998i3p343-383.html
- Francis, J., Olsson, P., Oswald, D. (2000). Comparing the accuracy and
  explainability of dividend, free cash flow, and abnormal earnings equity
  value estimates. *Journal of Accounting Research*, 38(1), 45–70.
- Gordon, M. (1962). *The Investment, Financing, and Valuation of the
  Corporation*. Irwin.
- Graham, B. (1949; ed. revista 1973). *The Intelligent Investor*. Harper.
  Graham, B., Dodd, D. (1934). *Security Analysis*. McGraw-Hill.
- Koller, T., Goedhart, M., Wessels, D. *Valuation: Measuring and Managing
  the Value of Companies*. McKinsey & Company / Wiley (value drivers, RONIC,
  valor terminal com RONIC = WACC).
- Lundholm, R., O'Keefe, T. (2001). Reconciling value estimates from the
  discounted cash flow model and the residual income model. *Contemporary
  Accounting Research*, 18(2), 311–335.
- Greenwald, B., Kahn, J., Sonkin, P., van Biema, M. (2001). *Value Investing:
  From Graham to Buffett and Beyond*. Wiley.
- Damodaran, A. *Investment Valuation*, 3ª ed. — cap. 21 (empresas
  financeiras): https://pages.stern.nyu.edu/~adamodar/pdfiles/val3ed/c21.pdf;
  dados arquivados: https://pages.stern.nyu.edu/~adamodar/New_Home_Page/dataarchived.html
- Blume, M. (1975). Betas and their regression tendencies. *Journal of
  Finance*, 30(3), 785–795.
- Bazin, D. *Faça Fortuna com Ações, antes que seja tarde*.
- Assaf Neto, A., Lima, F., Araújo, A. (2008). Uma proposta metodológica para o
  cálculo do custo de capital no Brasil. *Revista de Administração (RAUSP)*,
  43(1).
- Avaliação da robustez do uso do prêmio por risco país no cálculo do custo de
  capital próprio no Brasil (discute Sanvicente, 2015):
  https://periodicos.ufpb.br/index.php/recfin/article/view/55919
- Análise do prêmio de risco implícito e realizado brasileiro (Insper):
  https://repositorio.insper.edu.br/handle/11224/8301
- Estratégias de Graham no mercado brasileiro (repositório da UFU):
  https://repositorio.ufu.br/bitstream/123456789/30628/3/Aplica%c3%a7%c3%a3oDasEstrat%c3%a9gias.pdf

Mercado e dados:
- Preço-teto de Bazin: InfoMoney, https://www.infomoney.com.br/?p=1982816;
  rankings em https://investidor10.com.br/acoes/rankings/acoes-mais-baratas-bazin/
- Número de Graham no varejo: https://blog.toroinvestimentos.com.br/bolsa/formula-de-graham/;
  https://investidor10.com.br/stocks/rankings/stocks-mais-baratas-benjamin-graham
- Fórmula revisada de Graham: https://www.valueresearchonline.com/stories/27759/the-ben-graham-way/
- Earnings Power Value: https://www.oldschoolvalue.com/?p=103
- Desconto de holding (Itaúsa): https://ri.itausa.com.br/en/financial-information/portfolio-value-and-discount/
- Múltiplos justificados (P/VPA e P/L): https://analystprep.com/study-notes/cfa-level-2/residual-income-valuation-vs-justified-p-b-ratio/
- BCB, Expectativas de Mercado: https://dadosabertos.bcb.gov.br/dataset/expectativas-mercado
- Características da NTN-B (BCB): https://www.bcb.gov.br/htms/demab/CaracteristicaTitulos.pdf
- Tesouro Direto, histórico de preços e taxas: https://www.tesourodireto.com.br/produtos/dados-sobre-titulos/historico-de-precos-e-taxas
- Fim do EMBI+ (jul/2024): https://www.infomoney.com.br/?p=2787372
