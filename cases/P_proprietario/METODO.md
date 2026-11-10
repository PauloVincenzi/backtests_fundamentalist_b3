# Estudo P — método

> O método do estudo, congelado na nº272 antes do código e de qualquer resultado do P, a partir da proposta da nº270 e
> das decisões do usuário (D1–D4). É uma mudança de direção **posterior** aos resultados de A–K (nº268): reaproveita as
> definições congeladas antes deles (o QMJ do J, nº244/nº247; o valor justo combinado do I, nº230; o grupo e a entrada
> do K, nº249; o motor de tese, nº224) e muda só o que a tese pede — a venda e a alocação. A implementação
> (`tese.py`, `portfolio.py`, `deslistagem.py`, `estudo.py`) e o `config.yaml` seguem este texto. Sem resultados; o
> histórico de cada escolha está em `DECISOES.md` (seção 11). Muda junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 trajetória por cenário (como o I e o K).
- **Abordagem**: **proprietário permanente** de empresas de qualidade (nº268): a entrada fundamentalista sistemática do
  K (qualidade absoluta e valor justo empresa a empresa, caixa no CDI quando nada passa) e **nenhuma venda por regra**.
  É a exceção registrada à venda pela tese da nº195.
- **Mecanismo**: o motor de tese (`portfolio.simular_carteira_tese`) com o decisor **proprietário** (sem venda, sem
  limite de número de empresas) e a **alocação 1/n** (seção 4.3) no lugar do teto de 1/N; o fim de série do tipo (c)
  sai **ao último preço** (seção 5).
- **Pergunta**: comprar empresas aprovadas em qualidade só com o preço abaixo do valor justo, nunca vender e
  reequilibrar só pelos aportes bate o aleatório no mesmo grupo com a mesma agenda, a qualidade comprada sem olhar
  preço com a mesma agenda e o CDI?

## 2. Universo

- **O do K, sem mudança** (`cases/K_qualidade_valor/METODO.md`, seção 2): universo NEFIN (nº191), 1 classe por empresa
  (nº150).
- **Grupo elegível** no mês: grupo com confiança do I (k ≥ 2, cenários em ordem, D ≤ 3, L ≤ 1) ∩ aprovadas no QMJ
  completo do J (`estudo.grupo_k`). Bancos e seguradoras ficam fora (o J não os avalia); a empresa sem exercício
  divulgado também.
- **Janela**: **2001-01 a 2025-12**, a do H, do I, do J e do K.

## 3. Sinal

- **Qualidade**: o QMJ completo do J (seções 3.1–3.4 do `METODO.md` do J), sem cópia (`Contexto.qualidade()`).
- **Valor justo**: o combinado do I com confiança (seções 3.1–3.5 do `METODO.md` do I), sem cópia
  (`Contexto.valor_combinado()`): V_cons,I, V_base,I e V_otim,I.
- Point-in-time, decisão no fechamento do último pregão do mês (nº235, nº239), como no K.

## 4. Regra de compra

### 4.1 Candidata

- **Principal (`P`)**: no grupo elegível, com o preço bruto do mês (houve negócio), **P < V_cons,I** e margem
  1 − P/V_cons,I **≤ 90%** — a candidata do K.
- **Variante (`P_BASE`, a única; D1)**: no grupo elegível, com o preço bruto do mês, **P ≤ V_base,I** e a mesma guarda
  de margem sobre V_cons,I ≤ 90% (P ≥ 0,1 · V_cons,I). Toda candidata do principal é candidata da variante.
- Ser candidata vale empresa a empresa e mês a mês; a candidata pode estar fora ou dentro da carteira.

### 4.2 O alvo da rodada

- **Alvo** = todas as candidatas da rodada, com preço no mês: as que já estão na carteira (reforço) e as novas. **Não há
  N**: nenhum limite de número de empresas, e nenhuma ordem entre as candidatas (todas recebem pela seção 4.3).
- Posição em carteira que **não** é candidata no mês (por preço, por sair do grupo do I, por perder a aprovação no QMJ
  ou por não ter negócio) **fica** na carteira e **não recebe** caixa.
- Rodadas: `Q` nos meses 3, 6, 9 e 12; `M` todo mês. Aporte por rodada = aporte anual ÷ 4 (`Q`) ou ÷ 12 (`M`).

### 4.3 Alocação 1/n

Na rodada, com o **caixa disponível** C = aporte + provento creditado (tratamento `carteira`) + líquido das saídas
forçadas + caixa parado, e o **patrimônio** W = Σ (unidades × preço do mês) das posições + C:
- **n** = número de posições na carteira **depois** da compra = as posições abertas (todas, candidatas ou não) ∪ as
  candidatas do alvo; **alvo de peso** = W ÷ n.
- **(i)** C vai em **partes iguais** às candidatas cujo valor (unidades × preço) está abaixo de W ÷ n, cada uma
  **até** W ÷ n: quem receberia mais do que falta recebe só o que falta, e a sobra é redividida em partes iguais entre
  as outras, até acabar o caixa ou o espaço (a divisão de `portfolio.alocar_com_teto`, nº224).
- **(ii)** O que sobrar de (i) vai em **partes iguais a todas as candidatas do alvo**, mesmo acima de W ÷ n
  (desequilíbrio permitido na oportunidade).
- **Sem candidata**, C fica no CDI e entra inteiro na rodada seguinte.
- **Nunca** há venda por peso nem rebalanceamento por venda: o reequilíbrio vem só dos aportes. Não há peso máximo.
- Corretagem por ordem como no K (cenário `corretagem`): a parte de cada candidata paga a corretagem da ordem e o
  resto compra ações; a parte que não cobre a corretagem mínima não vira ordem e fica no caixa (CDI).
- Consequência mecânica, sem regra própria ("aportar mais nas quedas"): a posição que cai fica abaixo de W ÷ n e, se
  continua candidata, recebe primeiro pelo passo (i); com preços caídos, mais aprovadas viram candidatas.

## 5. Venda e saídas forçadas

- **Nenhuma venda por regra**: nem tese realizada, nem tese quebrada, nem perda da aprovação, nem peso.
- **Saídas forçadas** (nº180, avaliadas todo mês, antes da rodada):
  - (a) papel renomeado: migra a posição (não é venda);
  - (b) outra classe da mesma empresa: vende ao último preço;
  - (c) deslistagem de verdade: **vende ao último preço**, como a (b) (D2; a opção `deslistagem:
    sucessao_ultimo_preco` do motor, desligada por padrão — em A–K a (c) continua perda total). O dinheiro que a base
    registra no fim da série (o resgate de fator 1, o provento depois do último preço) não se soma: o último preço com
    direito já o paga (nº298).
  - Na venda (b) ou (c): unidades × o preço do último mês com preço; paga a corretagem de venda no cenário
    `corretagem`; realiza ganho ou perda contra o custo de aquisição, que entra no **imposto do mês** (15% sobre o
    ganho líquido do mês, com compensação de prejuízo, nº187); o líquido volta ao caixa e é reaplicado pela seção 4.3
    na rodada (no mesmo mês, se for rodada; senão espera no CDI).

## 6. Dividendos

Os do K: `nenhum`, `acao` e `carteira` (provento creditado no mês da data-ex e aplicado na 1ª rodada a partir dele,
pela seção 4.3; sem candidata, fica no CDI). Dividendo isento; JCP líquido do IR retido (nº188).

## 7. Custos e imposto

Os do K: corretagem por ordem no cenário `corretagem` (nº189–nº190), em cada aporte da grade (nº219); custo do mês
medido contra o capital do instante (nº227); 15% sobre o ganho líquido do mês com compensação de prejuízo (nº187) — no
P, só nas saídas forçadas vendidas. O caixa rende o CDI e, no cenário com corretagem, paga o carregamento do CDI investível, a mesma régua (nº298, revisa a nº160).

## 8. Réguas, inferência e hipóteses

### 8.1 Variantes, cenários e janela

- **O P** (principal) e **a variante `P_BASE`** (seção 4.1). Nada mais.
- **Cenário principal**: `Q_carteira_corretagem_a12000`; os 30 cenários de A–K (frequência × dividendo × custo ×
  aporte) como robustez. **Sem grade de N**: o P não tem N; tudo roda só no N do config (10), que só vale para o K e o
  `A_ref` de referência.

### 8.2 Réguas (todas rodadas dentro do P: mesma base, janela, cenário e saída (c) ao último preço)

- **Agenda** de uma trajetória do P (ou da `P_BASE`), por rodada: o número de **compras novas** executadas, o número
  de **reforços** executados (posições já abertas que receberam ordem) e a **fração investida** (o investido ÷ C).
- **`CX_P`** (e `CX_P_BASE`) — o aleatório com a mesma agenda, 500 simulações: em cada rodada sorteia, entre as
  posições abertas **com negócio no mês**, tantos reforços quantos o P fez, e, entre as empresas do **grupo elegível**
  (sem olhar margem) fora da carteira, com negócio e preço no mês, tantas novas quantas o P comprou (menos, se não
  houver); investe a mesma fração de C nesse alvo pela alocação 1/n; nunca vende; as mesmas saídas forçadas. P − CX_P
  = o valor de escolher pela margem dentro do grupo, com o tempo em caixa igual.
- **`QN_P`** (e `QN_P_BASE`) — a qualidade sem preço com a mesma agenda (D3), 500 simulações: igual à `CX_P`, com as
  novas sorteadas entre as **aprovadas no QMJ** completo do J (no universo, com negócio e preço; sem o grupo do I e sem
  olhar preço). P − QN_P = a disciplina de preço e o filtro de confiança do I, com o tempo em caixa igual.
- **`K_REF`** — o K (N = 10, com venda, teto de 1/N; `cases/K_qualidade_valor/METODO.md`) rodado dentro do P, com a
  saída (c) ao último preço: **difere do K exportado** por essa saída. Determinístico, referência descritiva.
- **`A_ref`** (500 simulações, N = 10, com a saída (c) ao último preço; no motor do A, que não tem imposto, a (c) é como
  a (b) dele), **CDI** e **Ibovespa** (investíveis com corretagem, nº219).

### 8.3 Inferência (nº192)

Bootstrap estacionário studentizado, como no K. O P e a `P_BASE` em famílias separadas (`proprietario` e
`proprietario_variante`): cada família tem uma estratégia, e o p de Romano-Wolf coincide com o p bruto. Contra a
`CX_` e a `QN_` da própria variante (pareadas, com o p de aleatorização), o CDI, o Ibovespa (no notebook) e o
`A_ref`. A exportação grava `robustez_vs_cx`, `robustez_vs_qualidade`, `robustez_vs_cdi` e `robustez_vs_aleatorio`
por aporte.

### 8.4 Hipóteses (registradas antes de rodar, nº272)

No cenário principal, sobre o P. Cada uma: excesso anualizado (log) > 0 com p < 5% (unicaudal), pelo bootstrap da seção
8.3; **confirmada** se as duas condições valem, **refutada** no resto. Robustez reportada, sem virar critério: a
fração dos 30 cenários com excesso > 0.
- **HP1** — o P supera a `CX_P`.
- **HP2** — o P supera a `QN_P`.
- **HP4** — o P supera o CDI.
- **P − K** (o `K_REF`) e tudo o que é da `P_BASE`: descritivos, sem teste.
- O excesso mínimo detectável e o poder, registrados antes (nº270, nº272): o desfecho mais provável de cada hipótese
  é "refutada" mesmo com efeito real.

### 8.5 Leituras descritivas pré-registradas (sem teste; `results/P_proprietario/`)

Na trajetória do P e da `P_BASE`, no cenário principal (P − K em todos os cenários):
- **Por posição e por safra** (ano da 1ª compra): o **retorno anualizado** da ação — a série `AJUSTADO` (preço com os
  proventos reinvestidos), do mês da 1ª compra ao fim da janela ou ao último preço da saída forçada, anualizado pelos
  meses — ao lado do **ROE médio** da empresa no mesmo período (a média, nos meses, do LL ÷ PL do último exercício
  divulgado, com PL > 0, os campos do J); a correlação de Pearson e de Spearman entre os dois, nas posições com 12
  meses ou mais (a leitura descritiva da frase de Munger, nº268); por safra, as medianas e o número de posições.
- **Carteira no tempo** (mês a mês): número de posições, número de posições que não são candidatas, N efetivo
  (1 ÷ Σ w², w = pesos a mercado das posições), peso da maior posição e das 5 maiores no patrimônio, fração em caixa.
- **Permanência**: meses da 1ª compra à saída forçada ou ao fim da janela; média, mediana e a fração ainda na carteira
  no fim.
- **Saídas forçadas**: cada uma com o tipo (a, b, c), o mês, o valor de saída, a fração do patrimônio do mês anterior e
  o ganho ou a perda contra o custo.
- **Concentração do ganho**: a contribuição de cada empresa (soma, nos meses, do peso no fim do mês anterior × o
  retorno total da ação no mês, nº262 1.4) e a fração do total trazida pelas 5 maiores.
- **P − K**: CAGR, drawdown e fração em caixa do P e do `K_REF`, por cenário.
- **Cobertura sem retorno**: por mês, as candidatas do P e da `P_BASE` e o grupo elegível.

## 9. Parâmetros e onde mudar

Nenhum parâmetro próprio: os da qualidade em `qualidade.py`, os do valor justo em `valor_justo.py` e no `config.yaml`
(os do I); a saída (c) em `deslistagem: sucessao_ultimo_preco` no `config.yaml`; `periodo_inicio`, `periodo_fim`, `n`
(só do `K_REF` e do `A_ref`), `aporte_anual`, `seed_base` e `n_sims` no `config.yaml`.

## 10. Limitações próprias do estudo

- **Construção concentrada, aceita como fiel à tese** (nº272): o grupo do K quase não tem candidata até 2008; o caixa
  acumulado vai inteiro às primeiras candidatas. No diagnóstico sem retorno (nº269, pesos a custo), o principal passa
  81 meses com uma posição acima de 50% do patrimônio e 57 meses com uma empresa só.
- **Muitas empresas no fim**: nada sai por regra; no diagnóstico, 54 empresas em 2025-12 (N efetivo a custo ~20), acima
  da preferência de 15–20 do usuário. O número de empresas é resultado, não parâmetro.
- **Saída (c) ao último preço**: aproxima o valor pago numa OPA ou incorporação; numa falência com negociação até o fim,
  o último preço já reflete o colapso; o caso sem negociação perto do fim fica superestimado. A–K usam a perda total.
- **Troca de classe e incorporação por troca de ações saem ao último preço** (nº276, nº277): numa conversão de classe
  da mesma empresa ou numa incorporação paga em ações de um papel listado, o acionista recebe o papel de destino pela
  razão de troca; o P vende ao último preço e reaplica o valor pela regra 1/n, porque a base não tem a razão de troca
  (nem a parte em dinheiro dos eventos mistos) e o fator implícito nos preços não é documentado (nº180). A posição deixa
  de seguir o papel de destino, e a venda paga corretagem e imposto que a troca não pagaria. A robustez posterior
  `P_MIG`/`P_BASE_MIG` (nº280; não muda o P nem tem hipótese própria) roda o mesmo P com a opção
  `eventos_societarios: migrar`: os eventos de `data/eventos_societarios.csv`, uma tabela escrita à mão com a razão e a
  fonte de cada evento, migram a posição para o destino pela razão documentada (o custo e o mês da 1ª compra vão
  junto; a parte em dinheiro dos mistos vai ao caixa e só ela realiza ganho), com as réguas na mesma regra; evento sem
  documento continua saindo ao último preço.
- **Nunca vende**: a carteira guarda empresas que perderam a aprovação ou a margem.
- **Teste posterior aos resultados de A–K** (nº268): o P não é independente das escolhas já vistas.
- Todas as do K (seção 10), menos as da venda.
- **Imposto assimétrico** (limitação registrada, nº298): o P paga o imposto de ganho de capital nas saídas forçadas vendidas; o CDI, o Ibovespa e o aleatório A rodado no motor que nunca vende, não. O arrasto joga contra o P e é medido pela robustez posterior sem imposto (`--sem-imposto`).

## 11. Decisões que definem o estudo

As do K (seção 11 do `METODO.md` do K); nº268 (a mudança de direção), nº269 (o diagnóstico sem retorno), nº270 (a
proposta) e nº272 (o congelamento: D1 a variante P ≤ V_base,I, D2 a saída (c) ao último preço, D3 a qualidade sem preço
com a agenda do P, D4 as hipóteses); nº277 (as saídas por troca de classe e incorporação ficam ao último preço, como
limitação); nº280 (a tabela das trocas documentadas e a robustez posterior `P_MIG`, que não muda o P); nº281 (a
sensibilidade à data de início, descritiva).
