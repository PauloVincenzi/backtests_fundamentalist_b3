# Estudo P — método (RASCUNHO, não congelado)

> **Rascunho da nº270, aguardando a confirmação do usuário.** Proposta de especificação posterior aos resultados de A–K
> (a mudança de direção da nº268), feita antes de qualquer resultado do P. Reaproveita as definições congeladas antes dos
> resultados (o QMJ do J, nº244/nº247; o valor justo combinado do I, nº230; o grupo e a entrada do K, nº249; o motor de
> tese, nº224) e muda só o que a tese pede: a venda e a alocação. Os pontos marcados **[decisão]** dependem do usuário
> (nº270, "Decisões que precisam do usuário"). Sem resultados; o histórico de cada escolha está em `DECISOES.md`
> (seção 11). Muda junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 trajetória por cenário (como o I e o K).
- **Abordagem**: **proprietário permanente** de empresas de qualidade (nº268) — a entrada fundamentalista sistemática do
  K (qualidade absoluta e valor justo empresa a empresa, caixa no CDI quando nada passa) e **nenhuma venda por regra**.
  Diverge da venda pela tese da nº195 de propósito: é a tese do usuário registrada na nº268.
- **Mecanismo**: o motor de tese do H, do I e do K (`portfolio.simular_carteira_tese`) com um decisor sem venda e a
  **alocação 1/n** (seção 4.2) no lugar do teto de 1/N.
- **Pergunta**: comprar empresas aprovadas em qualidade só com margem sobre o valor justo, nunca vender e reequilibrar
  só pelos aportes bate o aleatório no mesmo grupo com a mesma agenda, a qualidade comprada sem olhar preço com a mesma
  agenda e o CDI?

## 2. Universo

- **O do K, sem mudança** (`cases/K_qualidade_valor/METODO.md`, seção 2): universo NEFIN (nº191), 1 classe por empresa
  (nº150); **grupo elegível** = grupo com confiança do I (k ≥ 2, cenários em ordem, D ≤ 3, L ≤ 1) ∩ aprovadas no QMJ
  completo do J (`estudo.grupo_k`). Bancos e seguradoras fora (o J não os avalia).
- **Janela**: **2001-01 a 2025-12**, a do H, do I, do J e do K.

## 3. Sinal

- **Qualidade**: o QMJ completo do J (seções 3.1–3.4 do `METODO.md` do J), sem cópia (`Contexto.qualidade()`).
- **Valor justo**: o combinado do I com confiança (seções 3.1–3.5 do `METODO.md` do I), sem cópia
  (`Contexto.valor_combinado()`).
- Point-in-time, data de decisão no último pregão do mês (nº235, nº239), como no K.

## 4. Regra de compra

### 4.1 Candidata

- **Principal**: no grupo elegível, com negócio no mês, **P < V_cons,I** e margem sobre V_cons,I ≤ 90% — a candidata do
  K (`ValorCombinado.candidata(True)` ∩ aprovada no QMJ).
- **Variante [decisão, 4.8 da nº270]**: (a) **P ≤ V_base,I** (o preço justo), com a mesma guarda de margem ≤ 90% sobre
  V_cons,I; ou (b) a entrada do principal com o **teto de 10%** da seção 4.3.
- Toda candidata da rodada recebe caixa pela seção 4.2: as novas e as já em carteira (reforço). **Não há N**: nenhum
  limite de número de empresas. Posição em carteira que deixou de ser candidata (por preço, por sair do grupo do I ou
  por perder a aprovação no QMJ) fica na carteira e não recebe caixa.

### 4.2 Alocação 1/n

Em cada rodada (`Q`: meses 3, 6, 9 e 12; `M`: todo mês), com o caixa da rodada C (aporte + provento creditado no
tratamento `carteira` + caixa de saída forçada + caixa parado) e o patrimônio W (posições a preço do mês + C):
- **n** = número de empresas na carteira depois da compra da rodada: as posições abertas (todas, inclusive as que não
  são candidatas) ∪ as candidatas da rodada; **alvo** = W ÷ n.
- **(i)** C vai em partes iguais às candidatas cujo valor está abaixo do alvo, cada uma até o alvo (a divisão de
  `portfolio.alocar_com_teto`: quem bateria o alvo recebe só até ele, a sobra é redividida);
- **(ii)** o que sobrar vai em partes iguais a todas as candidatas da rodada, mesmo acima do alvo (desequilíbrio
  permitido na oportunidade).
- Sem candidata, C fica no CDI e entra inteiro na rodada seguinte. Nunca há venda por peso nem rebalanceamento por
  venda: o reequilíbrio vem só dos aportes. Não há peso máximo no principal.
- Corretagem por ordem como no K: a parte que não cobre a corretagem mínima não vira ordem e fica no caixa.

### 4.3 Teto (só na variante (b), se escolhida)

Nenhuma compra leva uma posição acima de **10% do patrimônio** W da rodada (Resolução CVM 175, Anexo Normativo I,
art. 44, II: classe de cotas, até 10% do PL por emissor companhia aberta; UCITS, Diretiva 2009/65/CE, art. 52(2): até
10% por emissor, com condição agregada de 40% não adotada); a posição que passa do teto pelo preço não é vendida e não
recebe caixa; o que não couber fica no CDI.

## 5. Venda

- **Nenhuma por regra**: nem tese realizada, nem tese quebrada, nem perda da aprovação, nem peso.
- Só as **saídas forçadas** do motor (nº180): papel renomeado migra; outra classe da mesma empresa sai ao último preço
  (venda: imposto de 15% sobre o ganho, com compensação) e o caixa volta pela seção 4.2; deslistagem de verdade (c):
  **[decisão]** perda total, como em A–K (nº180), ou saída ao último preço (seção 10 e nº270).

## 6. Dividendos

Os do K: `nenhum`, `acao` e `carteira` (provento creditado no mês da data-ex e aplicado na 1ª rodada a partir dele,
pela seção 4.2; sem candidata, fica no CDI). Dividendo isento; JCP líquido do IR retido (nº188).

## 7. Custos e imposto

Os do K: corretagem por ordem no cenário `corretagem` (nº189–nº190), custo do mês medido contra o capital do instante
(nº227), 15% sobre o ganho líquido do mês com compensação de prejuízo (nº187) — no P, só nas saídas forçadas vendidas.
O caixa rende o CDI sem custo (nº160).

## 8. Réguas, inferência e hipóteses

### 8.1 Variantes, cenários e janela

- **O P** (principal) e **1 variante** (seção 4.1, a escolher). Nada mais.
- **Cenário principal**: `Q_carteira_corretagem_a12000`; os 30 cenários de A–K (frequência × dividendo × custo ×
  aporte) como robustez. **Sem grade de N** (o P não tem N; o payload da interface leva o N padrão do config só para a
  referência do K).

### 8.2 Réguas (todas rodadas dentro do P, na mesma base, janela e cenário, com a alocação 1/n e a agenda do P)

- **`CX_P`** — aleatório no grupo elegível, nunca vende, 500 simulações: em cada rodada copia da trajetória do P o
  número de compras novas, o número de reforços e a fração do caixa investida; sorteia as novas no grupo elegível (fora
  da carteira) e os reforços entre as posições abertas com negócio; aplica a alocação 1/n. P − CX_P = o valor de
  escolher pela margem dentro do grupo, com o tempo em caixa igual.
- **`Q_nunca`** — **[decisão]** qualidade sem preço, nunca vende: (proposta) a mesma agenda do P, com as novas sorteadas
  entre as aprovadas no QMJ (sem o grupo do I e sem olhar preço), 500 simulações. P − Q_nunca = a disciplina de preço
  (e o filtro de confiança do I), com o tempo em caixa igual.
- **O K** (N = 10, com venda), determinístico, só como referência descritiva: P − K mistura a regra de venda, a de
  alocação e o tempo em caixa.
- **`A_ref`** (500 simulações), **CDI** e **Ibovespa** (investíveis com corretagem, nº219).

### 8.3 Inferência (nº192)

Bootstrap estacionário studentizado, como no K. Família **`proprietario`**: o P contra a `CX_P` (pareado, com o p de
aleatorização), a `Q_nunca` (a quota mediana das simulações) e o CDI; uma só estratégia, o p de Romano-Wolf coincide
com o p bruto. A exportação grava `robustez_vs_cx`, `robustez_vs_qualidade`, `robustez_vs_cdi` e
`robustez_vs_aleatorio` por aporte.

### 8.4 Hipóteses (a registrar antes de rodar)

No cenário principal; cada uma: excesso anualizado > 0 com p < 5% unicaudal; **confirmada** se as duas condições
valem, **refutada** no resto; robustez reportada sem virar critério (a fração dos 30 cenários com excesso > 0).
- **HP1** — o P supera a `CX_P`.
- **HP2** — o P supera a `Q_nunca`.
- **HP4** — o P supera o CDI.
- **P − K**: comparação descritiva, sem teste.
- O excesso mínimo detectável e o poder para 1, 2 e 3 pp, registrados antes (nº270): o desfecho mais provável é
  "refutada" mesmo com efeito real.

### 8.5 Leituras descritivas pré-registradas (sem teste)

- **Por safra** (ano da 1ª compra): o retorno anualizado de cada posição até o fim da janela (ou até a saída forçada)
  ao lado do ROE médio da empresa no mesmo período (LL ÷ PL médio dos exercícios divulgados, os campos do J), e a
  correlação entre os dois — a leitura descritiva da frase de Munger (nº268).
- O número de empresas, o N efetivo (1 ÷ Σ w²) e a distribuição dos pesos ao longo do tempo, comparados à literatura de
  diversificação (nº268) e à preferência de 15–20 do usuário; a fração do patrimônio em caixa.
- O tempo de permanência; as saídas forçadas por tipo, com o valor perdido nas de tipo (c).
- A fração do ganho trazida pelas 5 maiores posições (a contribuição da nº262, 1.4).

## 9. Parâmetros e onde mudar

Nenhum parâmetro próprio no principal: os da qualidade em `qualidade.py`, os do valor justo em `valor_justo.py` e no
`config.yaml` (os do I); `periodo_inicio`, `periodo_fim`, `aporte_anual`, `seed_base`, `n_sims` no `config.yaml`. A
variante (b) teria o teto de 10% (fonte regulatória, seção 4.3).

## 10. Limitações próprias do estudo

- **Fase de construção concentrada**: o grupo do K quase não tem candidata em 2001–07; sem teto, o caixa acumulado vai
  inteiro para as primeiras candidatas (o diagnóstico sem retorno da nº269).
- **Deslistagem (c) como perda total** (nº180): numa carteira que nunca vende, as incorporações e OPAs das posições
  antigas viram perda total; o efeito é maior que em A–K (nº269). **[decisão]**
- **Nunca vende**: a carteira acumula empresas que deixaram de ser aprovadas ou de ter margem; o número de empresas é
  resultado, não parâmetro.
- **Teste posterior aos resultados de A–K** (nº268): o P não é independente das escolhas já vistas.
- Todas as do K (seção 10), menos as da venda.

## 11. Decisões que definem o estudo

As do K (seção 11 do `METODO.md` do K); nº268 (a mudança de direção), nº269 (o diagnóstico de acumulação, sem
retorno) e nº270 (esta proposta).
