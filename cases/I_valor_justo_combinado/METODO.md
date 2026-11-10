# Estudo I — método

> O método do estudo, congelado na nº230 antes do código e de qualquer resultado do I, com as réguas e as hipóteses
> do H_ord da nº232. A implementação (`src/engine/valor_justo.py`, `tese.py`, `portfolio.py`, `estudo.py`) e o
> `config.yaml` seguem este texto. Sem resultados; o histórico de cada escolha está em `DECISOES.md` (seção 11). Muda
> junto com qualquer mudança de regra do estudo (nº196).

## 1. Rótulo

- **Natureza**: determinístico — 1 trajetória por variante e cenário.
- **Abordagem**: **fundamentalista sistemático** (nº195) — valor justo
  estimado empresa a empresa, decisão absoluta, caixa quando nada passa.
- **Mecanismo**: o motor de tese do H (`portfolio.simular_carteira_tese`,
  `tese.DecisorTese`), sobre o valor justo **combinado** dos métodos do núcleo.
- **Pergunta**: comprar abaixo do valor justo conservador combinado (a mediana,
  por cenário, dos métodos do núcleo aplicáveis à empresa), ficar em caixa (CDI)
  quando nada passa e vender pela tese bate o método típico do H (a mediana dos
  3 métodos do núcleo), o aleatório com a mesma regra de caixa e o CDI? E exigir
  que os métodos concordem e que a faixa entre os cenários seja estreita
  acrescenta valor à escolha? Uma aba por variante de seleção (com confiança e
  sem confiança).

## 2. Universo

- **O do H**: investível pelo critério do NEFIN (nº191, limiar nominal), com
  preço nas três séries no mês e 1 classe por empresa (nº150).
- **Recorte próprio**: em cada mês, o **grupo elegível** da variante (seção
  3.5).
- **Janela**: 2001-01 a 2025-12, a do H (nº224, ponto 21).

## 3. Sinal / regra de decisão

### 3.1 Os valores de cada método

Os do H, sem mudança: lucro residual (LR), Gordon e DCF por value drivers, nos
3 cenários, com as convenções, as fórmulas, a matriz de aplicabilidade e a
tabela de cenários de `cases/H_valor_justo/METODO.md` (seções 3.1–3.4, 3.7 e
3.8; `valor_justo.calcular`). Um método entra no I no mês só onde a matriz o
aplica (`ValoresJustos.aplicavel`), nunca só porque o valor é finito.

Ficam fora: o EPV (o DCF com g = 0, contaria o mesmo método duas vezes, nº205),
Bazin e Graham (nº197, nº201) e os comparáveis setoriais (nº201: valor
relativo, com 2 parâmetros próprios e EBITDA só desde ~2008, nº216).

### 3.2 Métodos aplicáveis e mínimo

- k = o número de métodos do núcleo aplicáveis à empresa no mês (0 a 3).
- **Avaliável pelo I: k ≥ 2.** Com 1 método a empresa fica fora (seria o H);
  empresas com 3 métodos entram.
- Pela matriz do H:

| Empresa | Métodos | k | No I |
|---|---|---|---|
| não financeira, pagadora regular, com lucro normalizado | LR, Gordon, DCF | 3 | ✔ |
| não financeira não pagadora, ou com prejuízo normalizado e EBIT_norm > 0 | LR, DCF | 2 | ✔ |
| banco, seguradora ou holding, pagadora regular, com lucro | LR, Gordon | 2 | ✔ |
| banco, seguradora ou holding não pagadora ou com prejuízo | LR | 1 | ✘ |
| qualquer uma com PL ≤ 0, sem Q ou com menos de 3 exercícios | — | 0 | ✘ |

As linhas valem quando cada método passa nas suas outras condições (V_cons > 0,
ke − g > 0 no Gordon, RONIC₀ > 0 e capital investido > 0 no DCF etc.). Bancos,
seguradoras e holdings ficam só com LR + Gordon, e a mediana de 2 valores é a
média deles.

### 3.3 Combinação por cenário (nº206)

Para cada cenário s ∈ {conservador, base, otimista}:
**V_s,I = mediana dos V_s dos métodos aplicáveis.**

### 3.4 Ordem dos cenários (coerência, em todas as variantes)

- Cada método aplicável precisa ter **V_cons ≤ V_base ≤ V_otim** no mês. O H
  não exige isso por método: no LR com lucro anormal negativo, um ω maior baixa
  o valor; no DCF com RONIC₀ < WACC, crescer mais baixa o valor.
- A mediana é monótona: com todos os métodos em ordem, o combinado também fica
  em ordem, V_cons,I ≤ V_base,I ≤ V_otim,I.
- A empresa com algum método aplicável fora de ordem **não é candidata** no mês.

### 3.5 Confiança e grupo elegível (nº201, nº206)

- **Divergência entre métodos**: D = máximo ÷ mínimo dos V_base dos métodos
  aplicáveis (com algum V_base ≤ 0, D = ∞). **Limite: D ≤ 3.**
- **Largura entre cenários**: L = (V_otim,I − V_cons,I) ÷ V_base,I (com
  V_base,I ≤ 0, L = ∞; só ocorre fora de ordem). **Limite: L ≤ 1.**
- **Uma só tolerância**: a dispersão não passa do valor central. Na largura,
  V_otim − V_cons ≤ V_base. Entre métodos, máximo − mínimo ≤
  (máximo + mínimo)/2, que é o mesmo que D ≤ 3; com 2 métodos, é exatamente
  máximo − mínimo ≤ a média deles.
- **Grupo elegível** no mês:
  - **sem confiança**: no universo, k ≥ 2 e todos os métodos aplicáveis em
    ordem;
  - **com confiança** (a principal): o grupo sem confiança, com D ≤ 3 e L ≤ 1.
- Implementação: `valor_justo.combinar` (o `ValorCombinado`: k, valores por
  cenário, ordem, D, L, `grupo`, `candidata`) sobre o `ValoresJustos` do H, mês
  a mês, sem nenhuma conta que misture meses.
- A empresa fora do grupo elegível não é comprada nem recebe caixa. A posição
  aberta que sai do grupo é mantida e não é vendida por isso: os filtros valem
  só na entrada.

## 4. Regra de compra (`tese.DecisorTese`)

As do H (`cases/H_valor_justo/METODO.md`, seção 4), sobre o valor combinado:
- **Candidata**: no grupo elegível da variante, com **P < V_cons,I** e margem
  sobre V_cons,I **≤ 90%** (P ≥ 0,1·V_cons,I).
- **Alvo de compra**: as posições abertas que continuam candidatas, mais as
  novas candidatas em ordem de **maior margem sobre V_cons,I** (empate pela
  ordem do ticker), até **N = 10** empresas; sem obrigação de completar N; sem
  candidata, nada é comprado. Uma posição vendida na rodada não é recomprada na
  mesma rodada.
- **Peso máximo** de 1/N do patrimônio (posições + caixa) na rodada
  (`portfolio.alocar_com_teto`); o que não couber fica no CDI.
- Posição aberta que deixou de ser candidata é mantida e não recebe caixa.
- Rodadas (`Q` nos meses 3, 6, 9 e 12; `M` todo mês), aporte (dimensão de
  cenário, nº219), caixa da rodada e momento (decisão no fechamento do último
  pregão da B3 no mês, nº235; valor, sinal e compra no
  fechamento do mesmo mês) como no H.

## 5. Regra de venda

Avaliada nas rodadas, sempre por inteiro, ao preço do mês; sem negócio no mês,
a venda espera a próxima rodada (nº167). Nunca pelo ranking.
- **Tese realizada**: a empresa tem k ≥ 2 no mês e **P ≥ V_base,I** (venda no
  V_base) ou **P ≥ V_otim,I** (venda no V_otim), com o V do mês. Vende assim que
  acontece.
- **Tese quebrada**: (a) **k < 2** no mês; ou (b) **V_base,I do mês < V_cons,I
  da 1ª compra** da posição aberta. Só depois de **12 meses** desde a 1ª
  compra (recompra não reinicia o prazo; venda por inteiro reinicia; a migração
  do papel renomeado leva o prazo e o V_cons,I da compra); antes disso, a
  tese quebrada não é avaliada: a posição fica e recebe caixa só se continuar
  candidata, como qualquer posição aberta (seção 4; a regra do H, nº234).
- A troca do conjunto de métodos aplicáveis (de 3 para 2 ou de 2 para 3) muda o
  valor combinado do mês e não é, por si, tese quebrada.
- Ordem dos cenários, divergência e largura não vendem.
- **Fim da série de preço** (nº180): migra, vende ao último preço ou perda
  total (com o dinheiro que a base registra, nº298), ignorando o prazo.

## 6. Dividendos

Os do H: `nenhum` (série `EX_DIVIDENDO`, provento retirado), `acao` (série
`AJUSTADO`, reinvestido na própria ação) e `carteira` (provento creditado no
mês da data-ex e aplicado na 1ª rodada a partir desse mês, pela regra de
compra; sem candidata, fica no CDI). Dividendo isento; JCP líquido do IR retido
(nº188).

## 7. Custos e imposto

Os do H: 15% sobre o ganho líquido do mês com compensação de prejuízo, custo do
mês na quota medido contra o capital do instante da rodada, carteira + aporte
(nº187, nº227); corretagem por ordem no cenário `corretagem` (nº189–nº190), no
custo de aquisição e na venda, em cada aporte da grade (nº219). Fora do modelo:
emolumentos, spread, impacto e custódia. O caixa rende o CDI e, no cenário com corretagem, paga o carregamento do CDI investível, a mesma régua (nº298, revisa a nº160).

## 8. Réguas, inferência e hipóteses

### 8.1 Variantes

{com confiança, sem confiança} × {venda no V_base, venda no V_otim} = 4
estratégias. **Cenário principal**: com confiança, venda no V_base,
`Q_carteira_corretagem_a12000`, N = 10; o resto é robustez. Os 30 cenários de
A–H (frequência × dividendo × custo × aporte 4.000/12.000/36.000/60.000) e a
grade de N, como no H. Sem sensibilidade de premissa.

### 8.2 Réguas

- **`CX_<variante>` — aleatório com a mesma regra de caixa**
  (`tese.DecisorEspelho`), **uma por variante**, 500 simulações (100 nos outros
  N): copia da trajetória da variante as vendas, as posições e a fração do caixa
  investida em cada rodada, e sorteia as compras **no grupo elegível da mesma
  variante** (seção 3.5), com o teto de 1/N; a posição sem negócio no mês fica,
  sem caixa, como na variante (nº235). Mesmos custos, imposto, dividendo
  e fim de série. A variante − a sua `CX` é o valor da escolha pela margem
  dentro do grupo.
- **O núcleo do H como referência**: LR, Gordon e DCF do H, com venda no V_base
  e no V_otim, rodados dentro do I, na mesma janela e cenário, só no N padrão,
  fora das famílias de teste, sem a `CX` deles.
- **O H_ord como referência** (nº232): o mesmo núcleo do H com a ordem dos
  cenários exigida na compra — o método só compra (abre ou reforça a posição) a
  empresa no mês em que os 3 cenários **dele** estão em ordem, V_cons ≤ V_base ≤
  V_otim; a posição que sai de ordem é mantida, não é vendida por isso e não
  recebe caixa. É a regra da seção 3.4 aplicada a um método só; o resto é o H.
  LR, Gordon e DCF, venda no V_base e no V_otim, só no N padrão, fora das
  famílias, sem a `CX`. O Gordon nunca inverte os cenários, então o Gordon do
  H_ord é o do H.
- **Leitura das diferenças**: I − H_ord isola o efeito da combinação (os dois
  exigem a ordem por método na compra); I − H mistura a combinação e a correção
  da ordem.
- **`A_ref`** (500 simulações), **CDI** e **Ibovespa** (investíveis no custo com
  corretagem, nº219).
- **E, F e G não rodam no I**: a comparação quant está no `comparacao_quant.csv`
  do H, na mesma janela.

### 8.3 Inferência (nº192)

Bootstrap estacionário studentizado, Romano-Wolf e aleatorização. Famílias,
dentro do cenário e global por aporte, contra a `CX` própria (pareado, com o p
de aleatorização), CDI, Ibovespa e `A_ref`:
- **`combinado_base`** (a principal): com e sem confiança, venda no V_base;
- **`combinado_otimista`**: com e sem confiança, venda no V_otim.
O núcleo do H e o H_ord dentro do I: p bruto, fora das famílias (cada um na sua
família de referência, `referencia_h` e `referencia_h_ord`). Como no H, a
exportação grava `robustez_vs_cx`, `robustez_vs_cdi` e `robustez_vs_aleatorio`
(com o sufixo do aporte fora do de R$ 4.000); o Ibovespa fica no notebook.

### 8.4 Hipóteses (registradas antes de rodar, nº230 e nº232)

No cenário principal, salvo onde dito. "H" é o núcleo do H rodado dentro do I;
"H_ord", o núcleo do H com a ordem na compra (seção 8.2).
- **Hi1** — combinar bate o método típico: o CAGR do principal > a mediana dos
  CAGR de LR, Gordon e DCF do H com venda no V_base. Confirmada se maior;
  refutada se menor ou igual. Robustez reportada: a fração dos 30 cenários em
  que vale, e a mesma comparação com venda no V_otim. A Hi1 mistura a escolha e
  o caixa: o I pode perder só por ficar no CDI em 2001–07; a escolha isolada
  está na Hi3.
- **Hi2** — combinar reduz o risco:
  - **Hi2a**: o drawdown máximo do principal < a mediana dos drawdowns máximos
    de LR, Gordon e DCF do H (venda no V_base);
  - **Hi2b**: o desvio-padrão do CAGR do I (com confiança, venda no V_base,
    N = 10) entre os 30 cenários < a mediana dos desvios-padrão de LR, Gordon e
    DCF do H (venda no V_base) entre os mesmos 30;
  - confirmada se as duas valem, parcial se uma, refutada se nenhuma. Reportado
    sem virar critério: o intervalo de 95% por bootstrap estacionário (bloco
    médio de 12 meses, nº192) da diferença de volatilidade anualizada e de
    drawdown máximo entre o principal e a mediana do núcleo do H — em cada
    réplica, a estatística de cada método e a mediana delas; intervalo pelo
    percentil (`robustez.ic_diferenca_mediana`);
  - o drawdown é comparado em módulo (o menor em módulo é o menor drawdown); o
    desvio-padrão dos CAGR entre os cenários é o amostral (ddof = 1), o mesmo
    nos dois lados.
- **Hi3** — a escolha pela margem tem valor: o excesso anualizado do principal
  sobre a sua `CX` e sobre o CDI > 0, com p de Romano-Wolf < 5% (unicaudal) na
  família `combinado_base`. Confirmada se as duas valem, parcial se uma,
  refutada se nenhuma. O p é o Romano-Wolf da família dentro do cenário
  principal (as duas variantes de venda no V_base); o global do aporte de
  R$ 12.000 fica ao lado, sem ser o critério.
- **Hi4** — a confiança acrescenta valor: o excesso anualizado sobre a própria
  `CX` da variante com confiança > o da variante sem confiança (as duas com
  venda no V_base), pelo bootstrap pareado da nº192 (a diferença dos dois
  excessos, H0: diferença ≤ 0), p < 5% unicaudal. Confirmada se a diferença é
  positiva com p < 5%; refutada no resto.
- **Hi1-ord** — a Hi1 contra o H_ord: o CAGR do principal > a mediana dos CAGR
  de LR, Gordon e DCF do H_ord com venda no V_base. Confirmada se maior;
  refutada se menor ou igual. Robustez reportada: a fração dos 30 cenários em
  que vale, e a mesma comparação com venda no V_otim.
- **Hi2-ord** — a Hi2 contra o H_ord: **Hi2a-ord**, o drawdown máximo do
  principal < a mediana dos drawdowns máximos de LR, Gordon e DCF do H_ord
  (venda no V_base); **Hi2b-ord**, o desvio-padrão do CAGR do I (com confiança,
  venda no V_base, N = 10) entre os 30 cenários < a mediana dos desvios-padrão
  de LR, Gordon e DCF do H_ord (venda no V_base) entre os mesmos 30. Confirmada
  se as duas valem, parcial se uma, refutada se nenhuma. Reportado sem virar
  critério: o intervalo de 95% por bootstrap estacionário da diferença de
  volatilidade e de drawdown máximo entre o principal e a mediana do H_ord.
- As Hi1 e Hi2 valem contra o H; as Hi1-ord e Hi2-ord, contra o H_ord. Nenhuma
  substitui a outra.
- **Não esperado e fora de critério**: superar o melhor método do H escolhido
  depois (viés de seleção).
- **Leitura descritiva pré-registrada**, sem teste e sem critério: os mesmos
  números também na sub-janela 2008-01 a 2025-12 (base em dezembro de 2007;
  sem o p de aleatorização). Nenhuma hipótese muda por ela.
- Implementação: `estudo.tabela_hipoteses_i` grava `hipoteses.csv` (uma linha
  por parte de cada hipótese: critério, o número, a referência, p, p global e o
  veredito; as linhas da sub-janela com "descritiva" no veredito).

### 8.5 Métricas próprias

As do H (`estudo.tabela_operacional`: fração em caixa, meses sem posição,
posições médias, margem média na compra, giro, imposto, corretagem, vendas pela
tese realizada e pela tese quebrada, permanência), mais o número de métodos
aplicáveis, a divergência e a largura na compra (médias das compras novas:
`metodos_media_compra`, `divergencia_media_compra`, `largura_media_compra`).
`comparacao_h.csv`: por cenário, o CAGR e o drawdown de cada variante do I e
da `CX` dela e a mediana dos do núcleo do H e do H_ord, por venda. Os
intervalos da Hi2 comparam o drawdown em módulo, como a Hi2a (diferença
negativa: o I com o drawdown menor).
**Cobertura** sem retorno
(`cobertura.csv`): por mês, empresas do universo, com 0, 1, 2 e 3 métodos,
avaliáveis, em ordem, no grupo elegível de cada variante e candidatas.

## 9. Parâmetros e onde mudar

| Chave do `config.yaml` | Efeito |
|---|---|
| `selecoes` | as variantes de seleção (`com_confianca`, `sem_confianca`), uma aba cada |
| `vendas` | as variantes de venda (`base`, `otimista`) |
| `minimo_metodos` | o mínimo de métodos aplicáveis (2) |
| `limite_divergencia`, `limite_largura` | os limites da confiança (3 e 1) |
| `referencias_h` | os métodos do H rodados como referência dentro do I |
| `referencias_h_ord` | os métodos do H_ord (o H com a ordem na compra) rodados como referência dentro do I |
| `periodo_inicio`, `periodo_fim`, `n`, `aporte_anual` | janela, N (máximo de empresas e peso de 1/N) e aporte |
| `seed_base`, `n_sims` | semente e simulações das réguas aleatórias |
| `aliquota_ganho_capital`, `histerese_liquidez`, `remunerar_caixa_cdi`, `deslistagem` | como no H |

As constantes de cada método ficam em `valor_justo.py`; o prazo da tese
quebrada, em `tese.PERMANENCIA_QUEBRADA_MESES`.

## 10. Limitações próprias do estudo

- **Começo da janela**: em 2001 o DCF se aplica a 15% das empresas do universo
  e o Gordon a 34% (nº225); com k ≥ 2, a ordem dos cenários e a confiança, quase
  nenhuma empresa é candidata em 2001–07, e o I fica em caixa por regra.
- **Bancos, seguradoras e holdings só com LR + Gordon**: a mediana de 2 é a
  média, e o V_cons do Gordon (mínimo dos proventos, g = 0, prêmio de 6%) puxa o
  V_cons combinado para baixo.
- **A ordem dos cenários** tira as empresas com lucro anormal negativo no LR e
  com RONIC₀ abaixo do WACC no DCF, onde os cenários do H invertem.
- **Salto do valor combinado** quando o conjunto de métodos aplicáveis muda de
  um mês para outro, sem mudança de fundamento; ele pode disparar a tese
  quebrada (b).
- **D com 2 ou 3 valores** é uma medida grosseira da divergência.
- **Sem limite de idade da janela de normalização**, como no H (pendente,
  nº225).
- Todas as do H (seção 10 do `METODO.md` do H).
- **Imposto assimétrico** (limitação registrada, nº298): o imposto de ganho de capital é pago por este estudo e não pelo CDI, pelo Ibovespa nem pelas carteiras que nunca vendem (A, E e o J "nunca vende"); o arrasto joga contra a estratégia e é medido pela robustez posterior sem imposto (`--sem-imposto`).

## 11. Decisões que definem o estudo

As do H (seção 11 do `METODO.md` do H); nº195–nº197 (filosofia, `METODO.md`,
métodos), nº201 (roteiro), nº205 (EPV fora da combinação), nº206 (combinação
por cenário e confiança), nº210, nº224 (o H congelado; ponto 19: a largura
entra no I), nº225–nº228 (implementação e exportação do H), nº229 (estado antes
do I), nº230 (especificação congelada), nº231 (as compras do H com os cenários
fora de ordem) e nº232 (o H_ord e as hipóteses Hi1-ord e Hi2-ord).
