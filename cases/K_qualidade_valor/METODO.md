# Estudo K — método

> O método do estudo, congelado na nº249 antes do código e de qualquer leitura de resultado do J e do K, a partir do
> roteiro da nº201 (K: valor justo só entre as empresas aprovadas em qualidade), do I congelado (nº230, nº232) e do J
> congelado (nº244, nº247). A implementação (`tese.decisor_k`, `estudo.py`) e o `config.yaml` seguem este texto.
> Sem resultados; o histórico de cada escolha está em `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 trajetória por cenário (como o I).
- **Abordagem**: **fundamentalista sistemático** (nº195) — qualidade absoluta e valor justo empresa a empresa,
  decisão absoluta, caixa no CDI quando nada passa.
- **Mecanismo**: o motor de tese do H e do I (`portfolio.simular_carteira_tese`, `tese.DecisorTese`) sobre o valor
  justo **combinado** do I principal, com a entrada restrita às empresas **aprovadas no QMJ completo** do J.
- **Pergunta**: escolher pela margem sobre o valor justo só entre as empresas de qualidade bate o aleatório no mesmo
  grupo com a mesma regra de caixa, o mesmo valor justo sem o filtro de qualidade (o I principal), a qualidade sem
  preço (o J principal) e o CDI?

## 2. Universo

- **O de A–J**: investível pelo critério do NEFIN (nº191, limiar nominal), com preço nas três séries no mês e 1 classe
  por empresa (nº150).
- **Grupo elegível do K** no mês: as empresas do universo no **grupo com confiança do I** (`ValorCombinado.grupo(True)`:
  k ≥ 2, todos os métodos aplicáveis com os cenários em ordem, D ≤ 3, L ≤ 1) **e aprovadas no QMJ completo do J**
  (`Qualidade.aprovada["QMJ"]`).
- **Bancos e seguradoras ficam fora**: o J não os avalia (`Format` do último exercício divulgado), embora o I os avalie
  por LR + Gordon. A empresa sem exercício divulgado também fica fora.
- **Janela**: **2001-01 a 2025-12**, a do H, do I e do J (nº224 ponto 21, nº230, nº247).

## 3. Sinal / regra de decisão

### 3.1 Qualidade (o principal do J, sem mudança)

O **QMJ completo** do J, como declarado antes dos resultados (`cases/J_qualidade/METODO.md`, seções 3.1–3.4; nº244,
nº247): os indicadores de Asness, Frazzini & Pedersen traduzidos em sinais binários contra limites econômicos; em
cada componente, a média dos indicadores calculáveis (pelo menos 1); no QMJ, a média dos componentes calculáveis
(pelo menos 1); **aprovada com a média > ½**. Sem dado suficiente, a empresa não é aprovada. Point-in-time como no J
(exercícios com `DATA_DISPONIVEL` antes do último pregão do mês; quantidade só depois de pública; β e premissas do
mês). Implementação: `Contexto.qualidade()`, sem cópia.

### 3.2 Valor justo (o principal do I, sem mudança)

O valor justo **combinado** do I com confiança (`cases/I_valor_justo_combinado/METODO.md`, seções 3.1–3.5; nº230):
em cada cenário, a mediana dos V dos métodos do núcleo do H aplicáveis (LR, Gordon, DCF); k ≥ 2; os cenários em
ordem em cada método aplicável; D = máximo ÷ mínimo dos V_base ≤ 3; L = (V_otim,I − V_cons,I) ÷ V_base,I ≤ 1.
Implementação: `Contexto.valor_combinado()`, sem cópia.

### 3.3 Ordem das regras

A qualidade é **filtro de entrada** — decide se a empresa pode ser comprada (ou receber caixa) no mês — e **fundamento
da tese**: o valor justo decide a compra (a margem), a ordem de compra e a venda pela tese realizada; a **perda da
aprovação no QMJ é tese quebrada**, com a mesma permanência mínima de 12 meses do H e do I (seção 5). É a venda "pela
tese, ou fundamento pior" da filosofia (nº195) e a mesma saída do J principal, que vende quando a empresa perde a
aprovação. Nenhum parâmetro novo.

## 4. Regra de compra (`tese.DecisorTese`, a do I)

- **Candidata**: no grupo elegível do K, com **P < V_cons,I** e margem sobre V_cons,I **≤ 90%** (P ≥ 0,1·V_cons,I).
- **Alvo de compra**: as posições abertas que continuam candidatas, mais as novas candidatas em ordem de **maior
  margem sobre V_cons,I** (empate pela ordem do ticker), até **N = 10** empresas na carteira (toda posição aberta
  ocupa uma vaga, candidata ou não, como no I); sem obrigação de completar N; sem
  candidata, nada é comprado. Uma posição vendida na rodada não é recomprada na mesma rodada.
- **Peso máximo** de 1/N do patrimônio (posições + caixa) na rodada (`portfolio.alocar_com_teto`); o que não couber
  fica no CDI.
- Posição aberta que deixou de ser candidata (por preço, por sair do grupo do I ou por perder a aprovação no QMJ) é
  mantida e não recebe caixa.
- Rodadas (`Q` nos meses 3, 6, 9 e 12; `M` todo mês), aporte (dimensão de cenário, nº219), caixa da rodada e momento
  (decisão no fechamento do último pregão da B3 no mês, nº235) como no I.

## 5. Regra de venda (a do I, sem mudança)

Avaliada nas rodadas, sempre por inteiro, ao preço do mês; sem negócio no mês, a venda espera a próxima rodada
(nº167). Nunca pelo ranking.
- **Tese realizada**: k ≥ 2 no mês e **P ≥ V_base,I** do mês; é conferida antes da tese quebrada e, valendo, é o motivo
  da venda.
- **Tese quebrada**: (a) **k < 2** no mês; (b) **V_base,I do mês < V_cons,I da 1ª compra**; ou (c) **a empresa não
  está aprovada no QMJ no mês** (perdeu a aprovação; sem dado suficiente para avaliar também não é aprovada, como no
  J). Só depois de **12 meses** desde a 1ª compra (a regra do H e do I, nº234: recompra não reinicia o prazo; venda
  por inteiro reinicia; a migração do papel renomeado leva o prazo); antes disso, a posição fica e recebe caixa só se
  continuar candidata.
- A ordem dos cenários, a divergência e a largura **não vendem** (os filtros de entrada do I).
- **Fim da série de preço** (nº180): migra, vende ao último preço ou perda total (com o dinheiro que a base registra,
  nº298), ignorando o prazo.

## 6. Dividendos

Os do H e do I: `nenhum`, `acao` e `carteira` (provento creditado no mês da data-ex e aplicado na 1ª rodada a partir
desse mês, pela regra de compra; sem candidata, fica no CDI). Dividendo isento; JCP líquido do IR retido (nº188).

## 7. Custos e imposto

Os do H e do I: 15% sobre o ganho líquido do mês com compensação de prejuízo, custo do mês na quota medido contra o
capital do instante da rodada (nº187, nº227); corretagem por ordem no cenário `corretagem` (nº189–nº190), em cada
aporte da grade (nº219). Fora do modelo: emolumentos, spread, impacto e custódia. O caixa rende o CDI e, no cenário com corretagem, paga o carregamento do CDI investível, a mesma régua (nº298, revisa a nº160).

## 8. Réguas, inferência e hipóteses

### 8.1 Variantes e janela

- **Uma só estratégia**: o K (QMJ completo × I com confiança, venda no V_base). **Sem variante** de filtro, de valor ou
  de venda.
- **Cenário principal**: `Q_carteira_corretagem_a12000`, N = 10; os 30 cenários de A–J (frequência × dividendo × custo
  × aporte) e a grade de N como robustez. Sem sensibilidade de premissa.

### 8.2 Réguas (todas rodadas dentro do K, na mesma base, janela e cenário)

- **`CX_K`** — aleatório com a mesma regra de caixa (`tese.DecisorEspelho`), 500 simulações (100 nos outros N): copia
  da trajetória do K as vendas, as posições e a fração investida em cada rodada e sorteia as compras no **grupo
  elegível do K** (o mesmo grupo: aprovadas no QMJ e no grupo com confiança do I), com o teto de 1/N, como a `CX` do I.
  K − CX_K = o valor da escolha pela margem dentro do grupo de qualidade.
- **O I principal** (com confiança, venda no V_base) — o mesmo valor justo sem o filtro de qualidade —, determinístico,
  só no N padrão. K − I = o efeito da qualidade sobre o valor: **mistura o filtro de entrada, a regra de saída pela
  perda da aprovação (tese quebrada c) e o tempo em caixa**, e inclui a exclusão de bancos e seguradoras (o I os
  avalia; o J, não).
- **O J principal** (o QMJ completo na regra principal do J: sorteio entre as aprovadas, venda ao perder a aprovação
  depois de 12 meses), 500 simulações, só no N padrão. K − J = o efeito do preço dentro da qualidade (mistura a
  escolha e o tempo em caixa).
- **`A_ref`** (500 simulações), **CDI** e **Ibovespa** (investíveis no custo com corretagem, nº219).

### 8.3 Inferência (nº192)

Bootstrap estacionário studentizado e Romano-Wolf, dentro do cenário e global por aporte. Família **`qualidade_valor`**:
o K contra a `CX_K` (pareado, com o p de aleatorização, como no I), o I principal, o J principal (a quota mediana das
simulações), CDI, Ibovespa e `A_ref`. A exportação grava `robustez_vs_cx`, `robustez_vs_i`, `robustez_vs_j`,
`robustez_vs_cdi` e `robustez_vs_aleatorio` por aporte; o Ibovespa fica no notebook, como no I. Com uma só
estratégia, o p de Romano-Wolf da família coincide com o p bruto.

### 8.4 Hipóteses (registradas antes de rodar, nº249)

No cenário principal. Cada uma: excesso anualizado do K sobre a referência > 0 com p < 5% (unicaudal) pelo bootstrap
da seção 8.3; **confirmada** se as duas condições valem, **refutada** no resto. Robustez reportada, sem virar
critério: a fração dos 30 cenários com excesso > 0.
- **Hk1** — o K supera a `CX_K` (escolher pelo valor dentro da qualidade vale).
- **Hk2** — o K supera o I principal (o filtro de qualidade acrescenta ao valor).
- **Hk3** — o K supera o J principal (o preço acrescenta à qualidade).
- **Hk4** — o K supera o CDI.
- As Hk2 e Hk3 **misturam a escolha e o tempo em caixa**, como a Hi1: o K, o I e o J ficam em caixa em meses
  diferentes; a Hk2 mistura também a saída pela perda da aprovação e a exclusão de bancos e seguradoras. A escolha
  isolada está na Hk1.
- **Leitura descritiva pré-registrada**, sem teste e sem critério: os mesmos números na sub-janela 2008-01 a 2025-12
  (base em dezembro de 2007), como no I. Nenhuma hipótese muda por ela.

### 8.5 Métricas próprias

As do I (`estudo.tabela_operacional`: fração em caixa, meses sem posição, posições médias, margem média na compra,
giro, imposto, corretagem, vendas pela tese realizada e pela tese quebrada — esta com a (c) à parte,
`vendas_quebrada_qualidade` —, permanência) e, em `aprovacao_k.csv` (`estudo.tabela_aprovacao_k`, na trajetória do K),
as vendas pela perda da aprovação no QMJ (tese quebrada c; com (a) ou (b) no mesmo mês, o motivo registrado é a
quebrada do I, e a venda conta só nela), as empresas que ficaram em carteira sem a aprovação (dentro dos 12 meses,
esperando a rodada ou esperando negócio) e os posição-mês sem aprovação. **Cobertura** sem retorno
(`cobertura.csv`, `estudo.cobertura_k`): por mês, empresas do universo, no grupo com confiança do I, aprovadas no QMJ, no grupo do K, candidatas do I, candidatas do K e
candidatas do I sem QMJ avaliável.

## 9. Parâmetros e onde mudar

Nenhum parâmetro próprio: os da qualidade ficam em `qualidade.py` (os do J), os do valor justo em `valor_justo.py` e
no `config.yaml` (`minimo_metodos`, `limite_divergencia`, `limite_largura`: os do I), o prazo da tese quebrada em
`tese.PERMANENCIA_QUEBRADA_MESES`; `periodo_inicio`, `periodo_fim`, `n`, `aporte_anual`, `seed_base`, `n_sims` no
`config.yaml`, como no I; `referencia_i` (`com_confianca`) e `referencia_j` (`QMJ`) ligam as réguas do I e do J.

## 10. Limitações próprias do estudo

- **Caixa no começo da janela**: o I quase não tem candidata em 2001–07, e o K, que é um subconjunto dele, também
  não; o K fica no CDI por regra nesse período.
- **Poucas candidatas**: o grupo do K é a interseção de dois filtros; a carteira fica com poucas posições e o
  resultado depende de poucas empresas.
- **Sem bancos e seguradoras** (excluídos pelo J), ao contrário do I: a diferença K − I inclui essa exclusão.
- **K − I não isola o filtro de entrada**: mistura a entrada, a saída pela perda da aprovação e o tempo em caixa.
- **Saída pela qualidade**: a perda da aprovação no QMJ (que muda de composição no tempo) pode vender uma posição
  ainda abaixo do valor justo.
- **QMJ com composição que muda no tempo** (seção 10 do J) e **valor combinado que salta** quando o conjunto de
  métodos muda (seção 10 do I).
- **Balanço individual no trimestre sem consolidado**: o valor justo e a qualidade usam o consolidado e, no trimestre
  em que a empresa só publicou o individual, o individual inteiro (nº249–nº254).
- Todas as do I e do J.
- **Imposto assimétrico** (limitação registrada, nº298): o imposto de ganho de capital é pago por este estudo e não pelo CDI, pelo Ibovespa nem pelas carteiras que nunca vendem (A, E e o J "nunca vende"); o arrasto joga contra a estratégia e é medido pela robustez posterior sem imposto (`--sem-imposto`).

## 11. Decisões que definem o estudo

As do I e do J (seção 11 de cada `METODO.md`); nº195 (filosofia), nº196 (`METODO.md`), nº201 (roteiro: o K), nº202,
nº230 e nº232 (o I congelado), nº244 e nº247 (o J congelado) e nº249 (o K congelado: sem variante, a perda da
aprovação como tese quebrada, Hk1–Hk4 testadas, bancos e seguradoras fora).
