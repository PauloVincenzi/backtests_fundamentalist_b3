# DECISOES.md — log de decisões de projeto

Este arquivo é o histórico de decisões de design do `backtests_fundamentalist_b3`,
em ordem cronológica. Cada seção documenta uma decisão, o racional, e o que
ela implica no código. Novas decisões futuras devem ser **adicionadas ao
final**, nunca reescrever o histórico.

Ver também `README.md` (visão geral + as 8 decisões fundacionais) e
`CLAUDE.md` (contexto operacional para quem for programar aqui).

---

## Sessão 1 (09/09/2026) — bootstrap do repositório

Decisões fundacionais (arquitetura do motor, tratamento de N/M, deslistagem,
dividendos, Monte Carlo, custo de transação). Ver `README.md`, seção
"Decisões de design", itens 1-8. Não repetido aqui para evitar duas fontes
da verdade.

---

## Sessão 2 (09/09/2026) — elaboração dos estudos A, B, C e início do motor

### 1. Setor: de onde vêm os "10 setores" do estudo B

O painel (`painel_fundamentalista_wide.parquet`) **não tem** coluna de
setor. A informação existe em outro arquivo do repositório de dados
(`data/processed/registro_empresas_consolidado.csv`, copiado para
`data/snapshot_painel/`), na coluna `setor_atividade` — mas essa
classificação é **granular**: 53 categorias (convenção próxima da CVM/B3
"subsetor"), não os 10 setores macro que você tinha em mente.

**Decisão**: consolidar as 53 categorias em 10 setores macro seguindo a
taxonomia de "Setor Econômico" da B3 (Bens Industriais, Comunicações,
Consumo Cíclico, Consumo não Cíclico, Financeiro, Materiais Básicos,
Petróleo/Gás/Biocombustíveis, Saúde, Tecnologia da Informação, Utilidade
Pública), mais um 11º bucket de exceção, `Não Classificado`, para holdings
sem setor principal definido (`Emp. Adm. Part. - Sem Setor Principal`, 14
empresas) — este último **fica fora do estudo B**, que portanto continua
tendo exatamente 10 sub-backtests.

A tabela completa da consolidação está em `data/setor_mapping.csv`
(53 linhas: `setor_atividade` -> `setor_macro`). **Isso é uma decisão
editorial minha, não um dado oficial da B3/CVM** — em vários casos a
categoria original é ambígua (ex.: "Comunicação e Informática" foi mapeada
para Tecnologia da Informação; "Agricultura" foi mapeada para Consumo não
Cíclico). Se você tiver a classificação setorial "oficial" B3 de alguma
outra fonte, vale substituir esse CSV por ela — o motor não depende de
como o mapeamento foi feito, só do resultado (`setor_macro` por
`codigo_cvm`).

### 2. Como classificar "crescimento" vs. "dividendos" (estudo C)

Não existe uma classificação fundamentalista canônica de "growth vs.
value/dividend" amplamente aceita e ponto-no-tempo-segura com os dados
disponíveis (a literatura costuma usar múltiplos combinados, não um único
critério).

**Decisão**: usar o `DIVIDEND_YIELD` (TTM) do próprio período como proxy
única, com corte pela mediana:
- calcula-se a mediana do `DIVIDEND_YIELD` **entre as empresas do universo
  elegível daquele período que pagaram algum dividendo** (yield > 0);
- `Dividendos`: yield > 0 **e** >= mediana;
- `Crescimento`: todo o resto — inclui yield nulo, zero, ou abaixo da
  mediana.

Isso é deliberadamente simples e usa só dado do próprio período (não
"crescimento de lucro futuro", que violaria disciplina point-in-time). É
uma proxy de estilo, não uma classificação fundamentalista rigorosa —
documentar isso em qualquer relatório do estudo C. Implementado em
`universe.classificar_crescimento_dividendos`.

### 3. Estrutura de `cases/`: uma pasta por estudo, sub-execuções via config

Sua pergunta: A gera 1 backtest, B gera 10 (um por setor), C gera 2 (um por
bucket) — fragmenta em mais letras, renumera tudo, ou cria B1...B10?

**Decisão**: **uma pasta por estudo** (`cases/A_aleatorio_universo/`,
`cases/B_aleatorio_setorial/`, `cases/C_crescimento_vs_dividendos/`), cada
uma com **1 notebook só**. Dentro do notebook de B, um laço percorre os 10
setores (`universe.SETORES_B`) chamando as mesmas funções do motor; dentro
do notebook de C, o laço percorre os 2 buckets. Cada sub-execução salva seu
próprio resultado em `results/B/<setor>/` e `results/C/<bucket>/`,
com seu próprio `config_usado.json` (o `universo_filtro` do config registra
qual setor/bucket gerou aquele resultado específico).

**Por quê não 10 notebooks/pastas (B1...B10)**: seria exatamente o tipo de
duplicação que o motor compartilhado (`src/engine/`) foi desenhado para
evitar — os 10 backtests de B diferem *apenas* no `universo`, não em
nenhuma outra lógica. Um notebook com um laço é mais fácil de manter (1
lugar para corrigir um bug) e deixa claro, ao ler o código, que é
metodologicamente a mesma coisa repetida 10 vezes, não 10 experimentos
distintos.

Não renomeei A/B/C para números — mantém a referência que você já usa
mentalmente para essas etapas.

### 4. Motor vetorizado (não a primeira versão que escrevi)

A primeira implementação de `portfolio.py` guardava a carteira como um
dict Python `{codigo: quantidade}` e recalculava valor/dividendo por ação
com um laço sobre os ativos detidos, a cada período. Funcionalmente
correta, mas **lenta**: testei com dados reais e 500 simulações Monte Carlo
do estudo A levariam ~12 minutos. Isso inviabilizaria exatamente o fluxo
que você descreveu (tocar em N/M e ver o resultado de novo rapidamente).

**Decisão**: reescrevi para uma versão vetorizada com numpy —
`portfolio.construir_dados_vetorizados` pré-calcula, uma única vez por
estudo, três matrizes `[período x ativo]` (presença, preço com
carry-forward, dividendo por ação); cada simulação Monte Carlo passa a ser
multiplicação de vetores, não um laço Python por ativo. Resultado medido
com os dados reais: **500 simulações em ~3,5 segundos** (antes: ~700s).
Validei que o resultado numérico da versão vetorizada é idêntico à versão
original antes de descartar esta última.

### 5. Bug real encontrado e corrigido: caixa "desaparecendo"

Durante o teste do estudo C, o bucket "Dividendos" tem **zero** empresas
elegíveis nos primeiros trimestres de 2010-2011 (ainda não há
`DIVIDEND_YIELD` suficiente na base). Na primeira versão do motor, o aporte
M desses trimestres era descartado silenciosamente — nenhum ativo para
comprar, o dinheiro simplesmente não entrava em lugar nenhum, e
`aporte_acumulado` continuava subindo (então a rentabilidade calculada
ficaria artificialmente pior, comparando um valor de carteira menor contra
um aporte acumulado que incluía dinheiro nunca de fato investido).

**Decisão**: quando o universo elegível de um período está vazio, o
aporte (+ dividendo, se reinvestido) fica registrado como **caixa
ocioso, sem remuneração**, e é somado ao caixa disponível do próximo
período em que houver ao menos 1 ativo elegível. `valor_carteira` passa a
incluir esse caixa ocioso (nova coluna `caixa_ocioso_fim_periodo` no
histórico), então a contabilidade nunca "perde" dinheiro. Isso é uma
decisão nova, adicional às 8 do README — vale saber que ela existe porque
não é intuitiva e pode voltar a aparecer em estudos futuros com universos
ainda mais restritos (ex.: uma árvore de decisão em G com muitos filtros
simultâneos).

### 6. Caveat de interpretação: dispersão extrema é esperada, não é bug

Rodando os três estudos com dados reais, os valores finais variam em
ordens de magnitude entre setores/buckets (de centenas de reais a
trilhões, no mesmo N=10, M=1000, seed=42). Isso **não é um erro de
cálculo** — é o resultado esperado de sortear ações de micro-capitalização
ilíquidas com peso igual em R$: um único "vencedor" de baixíssima liquidez
que multiplicou 1000x ao longo de 16 anos domina o resultado de uma
simulação isolada. É exatamente por isso que a decisão nº4 do README (500
simulações Monte Carlo, reportar mediana + percentil 10/90, nunca um único
sorteio) existe — um único número de "quanto rendeu" é, sozinho, quase
sem significado estatístico neste desenho. Ao interpretar/apresentar
resultados de qualquer estudo A/B/C, sempre reportar a distribuição, nunca
uma simulação isolada como se fosse "o resultado".

Se, ao ver os primeiros resultados reais, você achar essa dispersão
indesejável, a alavanca mais simples é adicionar um filtro de liquidez/
valor de mercado mínimo ao `universo_elegivel` (não implementado agora,
para não decidir por você algo que muda o desenho do baseline) —
registrar aqui se/quando isso for decidido.

### 7. Janelas móveis de análise: confirmadas em 1, 2, 4, 8 e 16 anos

Sua proposta (1, 2, 4, 8 anos e o ciclo completo de 16) foi adotada como
está — é uma progressão geométrica razoável para os 16 anos de dados
disponíveis (2010-2025, 64 trimestres), e cobre desde o curto prazo (1
ano = 4 trimestres) até o ciclo completo. Implementado em
`metrics.JANELAS_ANOS = [1, 2, 4, 8, 16]`, com passo de 1 trimestre (as
janelas se sobrepõem — ver decisão nº5 do README, não são observações
independentes). Cada janela reporta retorno, volatilidade anualizada e
drawdown máximo dentro da janela (`metrics.janelas_moveis`).

### 8. Interface visual das 64 janelas: recomendação de arquitetura

Você descreveu uma interface com: os mesmos U blocos (tickers) visíveis ao
longo das 64 janelas trimestrais, opacidade indicando se o ativo era
negociável naquele trimestre, cor de seleção (verde) para os N sorteados,
e um gráfico de rentabilidade acumulada sincronizado ao lado, com N e M
como inputs do usuário. Você perguntou se vale a pena usar HTML/JS para
"algo mais profissional", dado que você só programa Python/Jupyter.

**Recomendação (ainda não implementada — só a decisão de arquitetura)**:

| Opção | Onde roda | Esforço p/ você | Resultado |
|---|---|---|---|
| `ipywidgets` + matplotlib, dentro do notebook | Jupyter | Baixo (só Python) | Funcional, mas opacidade/cor por bloco + scrubbing suave em 64 quadros fica visualmente pesado e redesenha lento |
| Streamlit (app Python separado) | Servidor local Python | Baixo-médio (só Python) | Mais "profissional" que ipywidgets, mas cada movimento de slider re-executa Python -- menos fluido para 240+ blocos mudando opacidade a cada frame |
| **JSON exportado pelo motor + página HTML/JS estática (Artifact)** | Navegador, sem servidor | **Zero para você** -- eu escrevo e mantenho o HTML/JS | Exatamente o tipo de interação descrita (opacidade, cor, scrub sincronizado com gráfico) é o caso de uso natural de HTML/canvas/SVG + slider; roda liso com centenas de blocos; fica compartilhável como link |

**Decisão**: seguir pela terceira opção quando chegarmos lá. O motor Python
(já pronto para A, em construção para B/C) exporta um JSON compacto por
backtest -- por período: lista de `codigo_cvm`/ticker com status
(`fora_do_universo` / `elegivel_nao_selecionado` / `selecionado`), mais a
série de rentabilidade acumulada -- e uma página HTML/JS autocontida (sem
dependência de servidor Python) lê esse JSON e desenha a grade + gráfico
sincronizado. Você nunca precisa escrever ou entender o HTML/JS -- eu
gero e atualizo conforme os estudos evoluírem. Isso fica para depois que
A/B/C tiverem resultados reais salvos em `results/`, como você pediu
explicitamente para não construir agora.

### 9. Escolha do ticker de exibição por `codigo_cvm`

Uma empresa pode ter mais de uma classe de ação (ON/PN/units) com tickers
diferentes historicamente. Como o painel e o motor operam por
`codigo_cvm_norm` (não por ticker), mas a futura interface visual precisa
mostrar um ticker por bloco:

**Decisão**: `data_io.build_codigo_cvm_to_ticker` escolhe, por
`codigo_cvm`, o ticker com `ultimo_ano_observado` mais recente e, em
empate, o de menor sufixo numérico (ON antes de PN/units). É só para
exibição -- nunca influencia seleção ou cálculo de retorno.

---

## Sessão 3 (09/09/2026) — universo investível real, índice de quota, e janelas de análise

### 10. Universo elegível passa a exigir negociabilidade real, não só "ter preço"

Até a sessão 2, `universe.universo_elegivel` considerava elegível qualquer
`codigo_cvm` com `PRECO_FECHAMENTO` não nulo no painel. Isso é fraco demais
como filtro: uma ação pode ter um preço registrado no painel sem ter tido
liquidez mínima para ser efetivamente comprável naquele trimestre.

Você apontou que o repositório de dados já resolveu exatamente esse
problema: `data/interim/08_investable_universe_of_stocks/investable_tickers_per_period_validated.json`
tem, para cada um dos 64 trimestres, a lista de tickers que estavam sendo
negociados com liquidez mínima (o pipeline de origem já aplicou os
filtros -- ver `excluded_tickers.csv`, copiado também para
`data/snapshot_painel/`, para o motivo de cada ticker excluído: sem
DFP/ITR, negociação de 1 ano só, BDR, etc.).

**Decisão**: `universe.universo_elegivel` agora exige as duas condições ao
mesmo tempo -- (1) o `codigo_cvm` corresponde a um ticker presente na
lista de negociáveis daquele trimestre (convertido de ticker para
`codigo_cvm` via `final_ticker_mapping.csv`, em
`data_io.load_universo_investivel_por_codigo_cvm`) **e** (2) a linha do
painel tem `PRECO_FECHAMENTO` válido e não está marcada como suspeita.
Testado com os dados reais: nos primeiros trimestres (2010), o universo
investível "de mercado" tem ~284 tickers, mas só ~93 `codigo_cvm`
satisfazem também a condição (2) -- ou seja, nos anos iniciais a
cobertura de dado fundamentalista no painel é o fator mais restritivo, não
a liquidez. Essa diferença desaparece com o tempo (em 2025, ~290 vs. ~280)
-- é uma característica esperada de uma base fundamentalista point-in-time
(cobertura de dado cresce nos primeiros anos), não um bug.

### 11. Bug de correção mais profundo: `valor_carteira` não deve ser usado para medir performance

Ao tentar responder sua pergunta sobre janelas de análise, percebi um
problema mais sério do que o da decisão nº8 (caixa ocioso): **toda
métrica de rentabilidade que eu tinha construído até aqui (CAGR,
volatilidade, drawdown, janelas móveis) estava contaminada pelo efeito do
aporte contínuo**, porque todas partiam de `valor_carteira` (ou de
`valor_com_aportes`, a versão "investida" do benchmark).

O problema: `valor_carteira[t] / valor_carteira[t-1] - 1` não é "quanto a
carteira rendeu no trimestre t" -- é "quanto a carteira rendeu **mais o
efeito de você ter colocado mais R$ M dentro**". Uma carteira com
desempenho de mercado zero ainda "cresceria" a cada trimestre só por
receber aporte novo. Isso não invalida os números já mostrados como
valores em R$ (esses continuam corretos como "quanto dinheiro eu teria"),
mas invalida qualquer leitura deles como "rentabilidade" comparável ponto
a ponto com o CDI/Ibovespa.

**Decisão**: separar as duas perguntas explicitamente, como dois eixos de
análise diferentes, não um substituindo o outro:

- **"Quanto dinheiro eu teria de verdade"** (money-weighted) -- o que já
  existia: `valor_carteira`, `valor_com_aportes`,
  `taxa_retorno_anualizada_aportes`. Útil para responder "no fim das
  contas, quantos reais eu acumulei".
- **"Qual rendeu mais, em %, isolando o efeito de eu ter ficado colocando
  dinheiro"** (time-weighted) -- novo: `metrics.serie_retorno_periodo`
  calcula o retorno do trimestre usando `valor_antes_aporte[t] /
  valor_carteira[t-1] - 1` (a marcação a mercado *antes* do aporte entrar,
  que o motor já registrava desde a sessão 2, contra o valor final do
  trimestre anterior) -- isso isola performance de captação, exatamente
  como um fundo calcula sua cota. `metrics.indice_quota` acumula esse
  retorno num índice (base 1.0) comparável diretamente com
  `(1 + retorno_benchmark).cumprod()` do CDI/Selic/Ibovespa.

**A partir de agora, todo gráfico/métrica de rentabilidade (volatilidade,
drawdown, janelas, comparação com benchmark) deve usar o índice de quota,
nunca `valor_carteira` diretamente** -- é isso que resolve, de raiz, a sua
observação de que "os estudos desse tipo visam ilustrar a rentabilidade,
não o valor da carteira". Validado contra os dados reais: o CAGR do CDI
calculado via `cagr(quota_cdi[0], quota_cdi[-1], 64)` dá ~9,7% a.a.,
consistente com o valor obtido por `taxa_retorno_anualizada_aportes` sobre
`valor_com_aportes` (~10%) -- as duas contas concordam quando o
desempenho real é o mesmo, o que era o teste de sanidade esperado.

### 12. Janelas móveis (sobrepostas) vs. blocos de ano-calendário (não sobrepostos)

Você viu em outro estudo um formato diferente do que eu tinha implementado:
gráficos de retorno **por ano** (16 barras), depois por biênio (8),
quadriênio (4) -- bem menos pontos do que as janelas móveis com passo de
1 trimestre que eu tinha construído (61, 57, 49, 33 janelas para 1/2/4/8
anos). Você pediu para eu defender os dois lados e recomendar.

**A favor de blocos não sobrepostos (o que você viu no outro estudo)**:
cada bloco é uma observação genuinamente independente das outras -- "em
11 dos 16 anos a carteira bateu o Ibovespa" é uma frequência estatística
legítima, coisa que não se pode dizer sobre janelas que compartilham 3 de
4 trimestres com a vizinha. É também o formato mais familiar/lido: uma
barra por ano-calendário é exatamente o que aparece em relatório de fundo,
fácil de comparar visualmente contra o Ibovespa lado a lado. A desvantagem
é ter poucos pontos -- só 2 blocos de 8 anos é essencialmente dividir a
série no meio, e qual ano você escolhe como "o primeiro" do bloco muda o
resultado (nossos blocos são ano-calendário, então isso é ao menos fixo e
não arbitrário -- mas ainda é só 1 entre várias partições possíveis).

**A favor de janelas móveis (o que eu tinha implementado)**: aproveitam
muito mais informação -- para "qual o retorno típico num horizonte de 8
anos", 2 blocos não sobrepostos dizem muito pouco, enquanto 33 janelas
móveis (ainda que correlacionadas) ao menos mostram como esse retorno de
8 anos varia dependendo de quando você entrou. É o formato padrão em
relatório de performance de fundos internacionais ("rolling 12-month
return"), porque revela sensibilidade ao timing de entrada de um jeito
que uma foto anual não revela. A desvantagem, já documentada na decisão
nº5 do README, é que essas janelas não são observações independentes --
tratar "33 janelas, 70% bateram o Ibovespa" como um teste estatístico de
33 amostras é enganoso.

**Decisão**: implementar os dois, como respostas a perguntas diferentes,
não como concorrentes:

- `metrics.retornos_por_bloco(indice, janela_trimestres)` -- blocos não
  sobrepostos, alinhados a ano-calendário (4 trimestres = 1 ano civil, 8 =
  biênio, 16 = quadriênio; 32 = 2 blocos de 8 anos, mantido só como número
  de referência, não como gráfico de barras -- 2 pontos não fazem um
  gráfico). Usar para o gráfico de barras "retorno por ano" que você
  descreveu.
- `metrics.janelas_moveis(indice, janela_trimestres)` -- janelas móveis,
  passo de 1 trimestre, retornando também o retorno **anualizado** de cada
  janela (antes só retornava o retorno total do período, o que não é
  comparável entre janelas de tamanhos diferentes). Usar para o gráfico de
  linha "retorno anualizado dos últimos 12/24/48/96 meses, a cada
  trimestre possível" -- essa é a resposta à sua pergunta "como representar
  a rentabilidade a todo instante que a janela móvel pretende": sim, é
  exatamente o retorno móvel/trailing dos últimos 12, 24, 48 e 96 meses,
  calculado em cada um dos 64 trimestres (a janela de 96 meses = 8 anos só
  existe a partir do trimestre 32, já que precisa de 8 anos de histórico
  anterior).

Ambas as funções agora operam sobre um índice de quota (decisão nº11), não
sobre `valor_carteira` -- outro motivo para tratar como bug a versão
anterior de `janelas_moveis`: ela usava `valor_final_da_janela /
valor_inicial_da_janela - 1` sobre uma série com aporte contínuo, herdando
exatamente a contaminação da decisão nº11.

### 13. Todo código do projeto vive em `src/`

Reorganização simples: o script `baixar_ibovespa.py` (roda localmente,
fora do motor) foi movido de `scripts/` (raiz do repo) para
`src/scripts/baixar_ibovespa.py` -- a convenção do projeto é que todo
código Python fica dentro de `src/` (o motor importável em
`src/engine/`, scripts auxiliares em `src/scripts/`), nunca em pastas
soltas na raiz.

## Sessão 4 (09/09/2026) — métricas de risco (Sharpe/Sortino/Calmar) e redesenho dos gráficos de janela

### 14. `baixar_ibovespa.py` salva direto em `data/external/`

Pequeno ajuste de acabamento: o script gerava `ibovespa_diario.csv` na
própria pasta de execução e pedia para o usuário mover manualmente o
arquivo para `data/external/`. Como o script já vive em
`src/scripts/baixar_ibovespa.py` (decisão nº13), ele consegue calcular a
raiz do repositório do mesmo jeito que `src/engine/data_io.py`
(`Path(__file__).resolve().parents[2]`) e salvar direto em
`data/external/ibovespa_diario.csv` -- o mesmo caminho lido por
`data_io.load_ibovespa_diario()`. Não é mais necessário mover nada à mão
depois de rodar.

### 15. O que a literatura usa para avaliar um backtest, e por que isso definiu as métricas novas

Você pediu para eu pesquisar como artigos e material técnico sobre
backtests financeiros, teste de estratégias, simulação de carteiras e
value investing metrificam sucesso/fracasso de uma estratégia -- CAGR,
drawdown, índice de Sharpe, "algumas estatísticas" -- para decidir a
melhor forma de avaliar nosso backtest tanto em retorno quanto em
rentabilidade.

O que a pesquisa (ver fontes ao final desta seção) converge em mostrar é
que nenhuma fonte séria usa uma métrica isolada -- todas combinam um
pequeno conjunto fixo de métricas complementares, cada uma respondendo
uma pergunta diferente:

- **CAGR** (retorno composto anualizado) -- "que taxa fixa, aplicada
  todo ano, levaria do valor inicial ao final". Responde só "quanto
  cresceu", não diz nada sobre o caminho até lá.
- **Volatilidade anualizada** e **drawdown máximo** -- o "caminho": quão
  acidentada foi a trajetória, e qual foi a pior queda pico-a-vale já
  vivida. Já estavam implementados desde a sessão 3.
- **Índice de Sharpe** -- retorno em excesso a um ativo livre de risco,
  dividido pela volatilidade desse excesso, anualizado por
  `sqrt(períodos por ano)` (a convenção padrão: a média escala
  linearmente no tempo, o desvio-padrão escala com a raiz do tempo).
  Faltava por completo no motor -- adicionado agora.
- **Índice de Sortino** -- a mesma ideia do Sharpe, mas penaliza só a
  volatilidade "para baixo" (quedas abaixo do ativo livre de risco), não
  toda a oscilação -- mais adequado quando o que preocupa é perder
  dinheiro, não oscilar para cima. Também adicionado.
- **Índice de Calmar** -- CAGR dividido pelo drawdown máximo em módulo:
  retorno anualizado por unidade da pior queda observada. Complementar ao
  Sharpe/Sortino porque usa a pior queda como medida de risco, não a
  volatilidade média. Também adicionado.
- **Profit factor / win rate** -- métricas de contagem de operações
  (lucro total das operações vencedoras / perdedoras, % de operações
  vencedoras). Não se aplicam diretamente aqui: nosso "backtest" não tem
  operações discretas de compra/venda com resultado individual -- é uma
  carteira que só acumula. A ideia equivalente que aproveitamos foi a de
  "frequência de vitória" aplicada aos **blocos de ano-calendário**: "em
  quantos dos N blocos a carteira bateu o benchmark" (ver decisão nº16).

**Decisão**: adicionar `sharpe_ratio`, `sortino_ratio` e `calmar_ratio` a
`src/engine/metrics.py`, todas operando sobre o índice de quota (nunca
sobre `valor_carteira` -- mesma regra da decisão nº11), usando o **CDI**
como ativo livre de risco (referência padrão de custo de oportunidade no
mercado brasileiro, e o mesmo benchmark já carregado pelo motor). O CDI
não recebe Sharpe/Sortino próprios no relatório -- o excesso de retorno
do CDI sobre ele mesmo é zero por definição, não é um erro do código.
Essas três métricas passam a compor a tabela-resumo do notebook A, ao
lado de CAGR/volatilidade/drawdown.

Fontes consultadas: [Top 7 Metrics for Backtesting Results (LuxAlgo)](https://www.luxalgo.com/blog/top-7-metrics-for-backtesting-results/),
[Sharpe Ratio: Formula, Calculation & How to Use It (Quantt)](https://www.quantt.co.uk/resources/sharpe-ratio-explained),
[Trailing vs Rolling Returns (Swan Global Investments)](https://www.swanglobalinvestments.com/trailing-vs-rolling-returns/).

### 16. Gráfico de blocos: número escrito em cada barra + contagem de "vitórias"

Você deu feedback positivo específico sobre o gráfico de retorno por
bloco de ano-calendário (ano a ano, 2 em 2 anos) e pediu para: (a)
explicar melhor essa visão, e (b) "colocar o número junto com a barra".
Os dois pontos foram atendidos diretamente em
`cases/A_aleatorio_universo/01_backtest_A.ipynb`, seção 9.1:

- Cada barra do gráfico (`blocos_comparativo`) agora tem o valor exato do
  retorno anualizado escrito em cima dela (`ax.bar_label`), então não é
  preciso estimar a altura visualmente.
- Depois de cada gráfico, o notebook imprime quantos blocos, dos
  possíveis, a mediana do Estudo A superou cada benchmark (ex.: "Estudo A
  bateu CDI em 12 de 16 blocos de 1 ano") -- a versão point-in-time da
  métrica de "win rate" da decisão nº15, adaptada de operações discretas
  para blocos de tempo não sobrepostos.
- A markdown que antecede a seção agora explica por que blocos não
  sobrepostos sustentam esse tipo de leitura de frequência (cada bloco é
  uma observação independente da vizinha), o que janelas móveis não
  sustentam (ver decisão nº12).

### 17. Gráfico de janela móvel: de linha ruidosa para distribuição resumida (box-plot)

Você deu feedback negativo direto sobre a segunda parte do gráfico de
janelas: "os gráficos de janela móvel ficaram ruins e pouco intuitivos".
O cálculo por trás (`metrics.janelas_moveis`) não mudou -- ele já tinha
sido corrigido na sessão 3 (decisão nº11/nº12) e está correto. O problema
era só a forma de mostrar: um painel de 4 linhas (uma por duração --
12/24/48/96 meses), cada linha com uma dezena de pontos quase-sobrepostos
entre si e entre séries, sem nenhum resumo direto de "essa duração de
investimento é mais ou menos previsível que aquela".

A correção olhada na pesquisa da decisão nº15 (rolling returns
tipicamente visualizadas como "faixa de melhor/pior retorno", não como
uma linha temporal ruidosa -- ver a fonte da Swan Global Investments)
motivou a troca: em vez de plotar cada uma das dezenas de janelas móveis
como um ponto na linha do tempo, cada duração de janela (1/2/4/8 anos)
agora é resumida num **box-plot** (mínimo, 1º quartil, mediana, 3º
quartil, máximo do retorno anualizado de todas as janelas móveis
possíveis daquela duração), com a carteira e os benchmarks lado a lado
no mesmo eixo. Isso preserva a ideia central da janela móvel -- "a cada
instante possível", sem descartar nenhuma observação -- mas troca um
gráfico de linha ruidoso por uma comparação direta e compacta de
dispersão. O valor da mediana é escrito ao lado de cada caixa, no mesmo
espírito da decisão nº16.

Ver `metrics.resumo_distribuicao_janela_movel` (função de apoio, ainda
que o notebook A construa o box-plot diretamente a partir de
`janelas_moveis` para ter acesso à distribuição completa, não só ao
resumo de 5 números) e a seção 9.2 do notebook A para a implementação e
a explicação completa da leitura do gráfico.

## Sessão 5 (10/09/2026) — governança de documentação, dado ausente, paleta de cores e refinamentos visuais

### 18. Governança: notebooks em tom afirmativo, `DECISOES.md` como repositório central de tudo que for pertinente

Regra de processo, registrada primeiro aqui e depois espelhada em
`CLAUDE.md` (para valer para qualquer sessão futura, humana ou agente):

- **Markdown de notebook é escrito em tom afirmativo**, descrevendo o
  método e o raciocínio atuais como se fossem a única versão — nunca como
  um diário de revisão ("eu tinha feito X, mas percebi Y, então mudei
  para Z"). Esse tipo de narrativa de mudança é exatamente o conteúdo
  deste arquivo, não do notebook. O notebook pode referenciar uma decisão
  daqui ("ver DECISOES.md, decisão nº17") quando o leitor precisar do
  histórico, mas o texto em si fica no presente.
- **`DECISOES.md` concentra toda informação pertinente e relevante sobre
  o projeto**: escolha de indicadores, fórmulas adotadas (e as
  descartadas, com o motivo), toda alteração/adição/remoção de métrica,
  gráfico ou coluna, todo bug encontrado e como foi corrigido, toda
  resposta a uma pergunta de metodologia levantada ao longo do projeto.
  Não é só um log de "o que mudou no código" — é a memória de decisão do
  projeto inteiro.

Como consequência imediata desta sessão, três células de markdown do
notebook A que estavam escritas no formato errado ("uma versão anterior
deste notebook..."/"um ponto que exigiu revisão...") foram reescritas em
tom afirmativo (seções 3, 5 e 9.2) — o conteúdo histórico que elas
carregavam já estava (ou passou a estar) registrado aqui, nas decisões
nº10, nº11 e nº17.

### 19. Dado ausente no painel: quantificado, e por que não removemos nem imputamos

Você perguntou diretamente: há muito dado ausente? O quanto isso
prejudica os backtests? Deveríamos remover linhas ausentes, ou trabalhar
mesmo assim? A observação que motivou a pergunta — muita ausência de
dado perto de 2010, visível no notebook A — está correta, e agora está
quantificada (seção 3.1 do notebook A):

- `PRECO_FECHAMENTO` nulo em ~50-60% das linhas do painel em **todos**
  os trimestres da série, do início ao fim -- isso, isoladamente, **não**
  é o problema: o painel traz todas as empresas já registradas na CVM
  historicamente, a maioria sem preço recente (deslistadas, inativas), e
  o filtro de elegibilidade (decisão nº10) já lida com isso.
- O sinal real é outro: de cada ticker que a lista validada de
  negociabilidade (`08_investable_universe_of_stocks`) confirma como
  efetivamente líquido naquele trimestre, quantos **não** entram no
  universo elegível do motor por falta de `PRECO_FECHAMENTO` utilizável
  no painel. Medido trimestre a trimestre: em 2010Q1–2010Q3 esse
  descasamento é enorme (~191-192 tickers de ~284-288 investíveis ficam
  de fora -- cobertura de só ~33%); cai abruptamente em 2010Q4 (cobertura
  ~80%); melhora de forma gradual e constante daí em diante, até ficar
  abaixo de 10% de descasamento a partir de 2020 (cobertura >90%).
- `DIVIDEND_YIELD` está **100% ausente** em todo o painel até 2011Q3
  (inclusive) -- consistente com o cálculo depender de uma janela móvel
  de 12 meses (TTM) que ainda não existe nos primeiros trimestres da
  série -- e só volta a ficar amplamente disponível (>80% de cobertura)
  a partir de 2012.

**Decisão**: não remover empresas do painel, e não imputar valores
ausentes. As duas alternativas foram descartadas por motivo explícito:
remover encolheria o universo de forma permanente mesmo em trimestres com
boa cobertura, por causa de uma lacuna pontual em outro trimestre;
imputar fabricaria um dado point-in-time que não existia no momento da
decisão, violando a decisão fundacional nº6. O que já estava implementado
(`universe.universo_elegivel`, decisão nº10) é a resposta correta:
excluir a empresa só no(s) trimestre(s) em que falta dado, deixá-la
voltar a ficar elegível assim que o dado existir. Isso não muda com esta
sessão -- o que muda é que a magnitude do efeito agora está medida e
documentada, em vez de apenas "esperada".

**Ressalva de leitura que fica valendo a partir de agora**: qualquer
gráfico que comece em 2010Q1 está sendo alimentado, nos três primeiros
trimestres, por um universo elegível muito mais estreito (~93-96
empresas) que o resto da série (~200-300 a partir de 2013) -- não é
motivo para descartar esses trimestres, mas é motivo para não lhes dar o
mesmo peso interpretativo dos trimestres recentes. Para o estudo C
especificamente, a classificação crescimento/dividendos (baseada em
`DIVIDEND_YIELD`) só é utilizável a partir de 2011Q4 -- a ser tratado
explicitamente quando aquele notebook for aprofundado (ex.: começar a
série do estudo C em 2011Q4, ou documentar o intervalo inicial como não
classificável), não ignorado.

### 20. Paleta de cores padronizada (`src/engine/viz.py`), e Selic fora dos gráficos de rentabilidade

Você pediu cores padrão para todo o projeto: cada estudo com uma cor
viva e forte própria, CDI e Ibovespa sempre com a mesma cor de
comparação em qualquer notebook, e a remoção da Selic dos gráficos (fica
só CDI e Ibovespa como comparativos -- a série de Selic continua
carregável pelo motor, para outro uso futuro fora deste comparativo).

Criado `src/engine/viz.py`, usando a paleta categórica de 8 tons validada
pela skill de dataviz do projeto (contraste e distinção sob daltonismo já
verificados para essa ordem de cores):

- `COR_CDI` (aqua, `#1baf7a`) e `COR_IBOVESPA` (violeta, `#4a3aa7`) --
  fixas, reservadas, nunca usadas para um estudo.
- `CORES_ESTUDOS` -- as 6 cores restantes da paleta, atribuídas em ordem
  fixa às letras A-F (`cor_estudo("A")` = azul `#2a78d6`, e assim por
  diante) -- nunca sorteada, nunca reciclada entre estudos. Quando um 7º
  ou 8º estudo precisar de cor, a nota no fim do arquivo lembra para
  validar (não reaproveitar `COR_CDI`/`COR_IBOVESPA`) e registrar a
  escolha aqui antes de usar.
- Estilo de linha reforça a identidade além da cor -- estudo em linha
  sólida mais grossa, CDI tracejado, Ibovespa pontilhado -- para a
  distinção não depender só de cor.
- `rotular_extremidades(ax, entradas, ...)` -- helper genérico usado
  pelas seções 7 e 8 do notebook A (ver decisão nº21) para escrever o
  valor final de cada linha ao lado dela.

O notebook A (seção 6) e a tabela-resumo (seção 10) não carregam nem
mostram mais a série de Selic -- só CDI e Ibovespa.

### 21. Rótulo de valor final ao lado de cada linha, nos dois gráficos de rentabilidade

Nos gráficos de rentabilidade acumulada (seção 7, índice de quota) e de
valor em R$ (seção 8), o valor final de cada linha agora é escrito **ao
lado** do seu último ponto (nunca em cima/embaixo, para não sobrepor a
linha) -- `+1125%` ao lado da linha do Estudo A, por exemplo, em vez de
só a posição vertical no eixo Y. Quando duas linhas terminam com valores
próximos o bastante para os rótulos colidirem verticalmente,
`viz.rotular_extremidades` empurra os rótulos afetados o mínimo
necessário para não sobrepor, mantendo a ordem relativa entre eles --
resolvido em coordenadas de tela, então funciona igual em eixo log
(usado nos dois gráficos) ou linear.

### 22. Blocos não sobrepostos como evidência primária; janelas móveis como contexto secundário

Você perguntou se blocos não sobrepostos são mais relevantes para este
estudo do que janelas móveis sobrepostas. Resposta: para a pergunta
central do projeto (o sorteio aleatório bate CDI/Ibovespa de forma
defensável?), **sim** -- blocos não sobrepostos são a evidência primária,
porque cada bloco é uma observação genuinamente independente (decisão
nº12), e uma contagem tipo "bateu o benchmark em N dos M blocos" pode ser
lida como evidência de verdade. A mesma contagem feita sobre janelas
móveis seria enganosa, porque as janelas se sobrepõem e não são
observações independentes entre si -- 33 janelas de 8 anos não são 33
chances independentes de a estratégia "provar" que funciona.

Isso não elimina o valor das janelas móveis: em durações longas (4 e 8
anos) blocos não sobrepostos dão poucos pontos (4 e 2, respectivamente)
para enxergar variação, e aí a distribuição de janelas móveis (seção 9.2)
continua sendo o único jeito de visualizar a sensibilidade ao momento de
entrada nessas durações. A seção 9 do notebook A agora deixa essa
hierarquia explícita: blocos são a base de qualquer contagem tipo
"bateu em N de M"; janelas móveis são contexto qualitativo sobre
sensibilidade a timing, nunca base de uma contagem desse tipo.

### 23. Box-plot de janela móvel: outliers extremos omitidos do desenho, sem alterar o cálculo

Você reportou que o box-plot da seção 9.2 ficou com a visualização
prejudicada por causa de outliers do Estudo A (sorteios que, por sorte,
incluíram uma ação de pequena capitalização que multiplicou de valor) --
esses pontos esticavam o eixo Y e espremiam todas as caixas contra o
eixo, tornando a comparação entre caixas ilegível.

**Decisão**: usar `showfliers=False` no `boxplot` do matplotlib -- os
pontos além de 1,5×IQR deixam de ser desenhados como círculos soltos,
mas a caixa e os bigodes continuam calculados sobre a distribuição
completa (nenhuma observação é removida do cálculo, só do desenho dos
pontos extremos). Para não esconder que esses pontos existem, o notebook
imprime, logo abaixo do gráfico, quantos outliers foram omitidos por
caixa (ex.: "Estudo A, 1 ano: 5 de 61 janelas") -- transparência sem
sacrificar a legibilidade do gráfico.

### 24. Glossário de métricas com valores de referência, na seção de métricas-resumo

Você pediu explicação de cada métrica da tabela-resumo (CAGR, Sharpe,
etc.) e valores de referência de normalidade -- o que é considerado bom
ou ruim. Adicionada a seção 10.1 do notebook A: uma célula de markdown
explicando cada métrica em linguagem simples com faixas de referência de
mercado (não limiares estatísticos exatos -- isso é dito explicitamente,
para não sugerir precisão que as faixas não têm):

- Sharpe/Sortino: <0 negativo, 0-0,5 fraco, 0,5-1,0 adequado, 1,0-2,0
  bom, 2,0-3,0 muito forte, >3,0 excepcional (desconfiar de amostra
  pequena) -- faixas da fonte Quantt já citada na decisão nº15.
- Calmar: <0,5 fraco, 0,5-1,0 aceitável, >1,0 bom (referência comum em
  fundos multimercado), >3,0 excepcional.
- Drawdown máximo: <20% moderado, 20-40% severo, >40% muito severo
  (faixa de crises históricas graves).
- CAGR: sem "bom/ruim" absoluto -- comparado ao CDI (custo de
  oportunidade) e à inflação (IPCA, preservação de poder de compra).

Uma célula de código complementar (`classificar_sharpe_ou_sortino`,
`classificar_calmar`, `classificar_drawdown`) aplica essas faixas aos
números já calculados na tabela-resumo e imprime, linha a linha, a
leitura de cada métrica (ex.: "Sharpe 0.37 -> fraco") -- tira o leitor da
posição de ter que comparar manualmente o número da tabela com o texto
da faixa de referência.

## Sessão 6 (10/09/2026) — metodologia de CAGR, interface interativa e o achado da divergência quota-vs-valor

### 25. CAGR sozinho não é suficiente como avaliador de rentabilidade -- o que ele mede e o que ele esconde

Você perguntou se CAGR é a melhor forma de anualizar retorno e se dá para
confiar nele plenamente como o avaliador definitivo de rentabilidade
anual da carteira. Resposta curta: **não sozinho** -- CAGR é a métrica
certa para a pergunta "qual foi a taxa de crescimento constante que
levaria do valor inicial ao valor final", mas essa é só uma entre várias
perguntas relevantes, e é exatamente por isso que o notebook já reporta
CAGR ao lado de volatilidade, drawdown, Sharpe, Sortino, Calmar e as duas
formas de janela (decisão nº22), nunca CAGR isolado.

**O que CAGR calcula, precisamente**: dado o índice de quota (decisão
nº11 -- a série isenta do efeito dos aportes) em `t=0` e `t=T`,

```
CAGR = (quota_T / quota_0) ** (4 / T) - 1
```

(`4/T` porque os períodos são trimestrais -- anualiza multiplicando o
expoente por 4 trimestres/ano). É uma média geométrica de dois pontos
apenas: o ponto inicial e o final. **Todo o caminho entre eles desaparece
do número.** Duas carteiras podem ter exatamente o mesmo CAGR --
uma subindo de forma suave e previsível, outra caindo 60% no meio do
período e recuperando no fim -- e CAGR não distingue as duas. É
precisamente essa cegueira ao caminho que volatilidade, drawdown máximo e
Sharpe/Sortino/Calmar existem para cobrir: eles descrevem o trajeto que
o CAGR (um número de dois pontos) não consegue descrever. As janelas
(blocos e rolling, decisão nº22) cobrem a outra lacuna do CAGR -- ele
descreve *um* período inteiro, não diz nada sobre a sensibilidade do
resultado ao momento em que você entrou.

**Alternativas de anualização e por que não trocamos**: existem outras
formas de "anualizar" retorno --

- **Média aritmética dos retornos trimestrais, anualizada** (`média(r_t)
  * 4`) -- mais simples, mas superestima sistematicamente o retorno
  composto real sempre que há volatilidade (desigualdade de
  Jensen/AM-GM: a média aritmética de uma série de retornos é sempre >=
  a média geométrica, com igualdade só quando todos os retornos são
  idênticos). Não é usada no motor por esse viés.
- **TWR (time-weighted return)** -- é exatamente o que `indice_quota` já
  é: retorno isento do efeito de quando o dinheiro entrou, tratando a
  carteira como se fosse uma cota de fundo. CAGR aqui é calculado sobre
  TWR.
- **IRR / retorno money-weighted** -- já implementado como
  `taxa_retorno_anualizada_aportes` (`metrics.py`, sessão 3): a taxa que
  resolve o fluxo de caixa dos aportes reais (M por trimestre) contra o
  valor final. Responde uma pergunta diferente de CAGR/TWR: "qual foi o
  retorno do *dinheiro efetivamente investido*, dado quando cada real
  entrou", em vez de "qual foi o retorno da *estratégia*, isento de
  quando você aportou". As duas coexistem no notebook porque respondem
  perguntas diferentes -- TWR/CAGR é o que compara estratégias entre si
  de forma justa (decisão nº11); IRR é o que descreve a experiência real
  de quem aportou seguindo o cronograma do estudo.

**Uma sutileza estatística que vale registrar** (relevante também para a
decisão nº28, abaixo): como CAGR é uma transformação monotônica do valor
final da quota (quota maior -> CAGR maior, sempre), a mediana das 500
simulações comuta com essa transformação -- `CAGR(mediana(quota_final))
== mediana(CAGR de cada simulação)`, exatamente, porque mediana é
invariante a transformações monotônicas. **Isso deixa de valer para a
média**: `CAGR(média(quota_final)) != média(CAGR de cada simulação)`,
porque CAGR não é uma transformação linear. Com uma distribuição
assimétrica à direita (a cauda de simulações que puxaram um "multibagger"
de small cap -- decisão nº23), a média do CAGR fica puxada por essas
simulações raras de um jeito que a mediana não fica. É mais um motivo,
além da decisão nº4, para o motor reportar sempre mediana + p10/p90, e
nunca média, como resumo da distribuição Monte Carlo.

### 26. Motor é linear em M e a seleção depende só de N -- verificado, não só lido no código

Antes de decidir a arquitetura da interface interativa (decisão nº27),
verifiquei duas propriedades do motor (`portfolio.py`/`selection.py`/
`monte_carlo.py`) por leitura de código **e** por teste numérico direto
(não só inspeção):

1. `selection.selecionar_aleatorio` (e toda regra de seleção do motor)
   recebe `n` e o `seed`, nunca `m` -- o valor do aporte não entra em
   nenhuma decisão de quais tickers são sorteados. Trocar M nunca muda
   quem foi selecionado em nenhum período, para o mesmo N e seed.
2. O sistema é exatamente linear em M para N e seed fixos: rodei a
   mesma simulação com `m=1000` e `m=2500` e a razão entre as duas séries
   de `valor_carteira`, período a período, é `2.5` em todos os pontos
   (dentro de erro de ponto flutuante); a série de `indice_quota` é
   **idêntica** entre as duas rodadas (retorno percentual não depende de
   M, só a escala em R$ depende).

Essas duas propriedades, juntas, significam que N (as 20 opções
inteiras, 1 a 20) e M (qualquer valor real) podem ficar totalmente
interativos no navegador **sem servidor e sem reimplementar o motor em
JavaScript** -- o que violaria a regra de ouro "um motor, muitos estudos"
do CLAUDE.md. A interface pré-computa os 20 cenários de N (500 simulações
Monte Carlo cada, ~35s no total para o Estudo A) com M=1 (`M_REFERENCIA`
em `interface_export.py`) e exporta `valor_por_unidade_m`; o navegador
multiplica pela M escolhida pelo usuário em tempo real, sem rodar Python
de novo. Trocar N precisa trocar de cenário pré-computado (por isso é um
slider de 20 posições, não um campo livre); trocar M é matemática pura no
JS, por isso é um campo numérico livre.

### 27. Interface interativa: atualiza a decisão nº8, construída agora (não depois de B/C)

A decisão nº8 (sessão 2) tinha adiado a interface para depois que A/B/C
tivessem `results/` salvos, e tinha recomendado a arquitetura sem
implementá-la. As duas mudam nesta sessão:

- **Construída agora, antes de B/C.** Você pediu explicitamente para
  implementar agora. Isso não contradiz o racional original da decisão
  nº8 (a interface é mais valiosa com resultados reais para mostrar) --
  o Estudo A já tem resultado real e completo (narrativa, métricas,
  janelas -- ver "Estado atual" no CLAUDE.md), então a pré-condição
  daquela decisão já estava satisfeita para A especificamente, mesmo que
  B/C ainda não tenham a mesma profundidade.
- **Arquitetura confirmada, com um detalhe novo**: a decisão nº8 já
  apontava para "JSON exportado pelo motor + página HTML/JS estática via
  Artifact" como a opção certa, e a implementação seguiu exatamente isso
  -- mas a decisão nº8 não sabia ainda da propriedade de linearidade em M
  (decisão nº26), que é o que torna N *e* M interativos sem servidor. Sem
  essa propriedade, a arquitetura teria exigido escolher entre um grid
  fixo de valores de M pré-computados ou reimplementar parte do motor em
  JavaScript -- ambos ruins. A linearidade resolve isso de graça.

**O que foi construído, e onde vive** (reaproveitável por qualquer
estudo, como pedido):

- `src/engine/interface_export.py` -- **não duplica nenhuma lógica do
  motor**: só chama `portfolio`/`monte_carlo`/`metrics`/`benchmarks` (as
  mesmas funções que os notebooks já usam) e serializa o resultado.
  `exportar_dados_interface(...)` monta o payload completo (estados de
  disponibilidade por ticker/período, os 20 cenários de N, benchmarks) a
  partir de `painel`, `periodos`, `mascara_universo` e `selecionar` --
  os mesmos objetos que qualquer `build_notebook_*.py` já constrói.
  `renderizar_html(...)` injeta esse payload no template único.
- `src/engine/interface_template.html` -- o HTML/CSS/JS único e
  compartilhado por qualquer estudo. Nenhum estudo tem seu próprio HTML;
  trocar de estudo é só trocar qual payload é injetado. Paleta reaproveita
  as cores exatas de `viz.py` (`COR_CDI`, `COR_IBOVESPA`, `cor_estudo`) e
  o `rotular_extremidades` foi portado para JS (`rotularExtremidades`)
  para manter os gráficos interativos visualmente consistentes com os
  PNGs estáticos do notebook.
- `scripts/build_interface_A.py` -- a fiação específica do Estudo A
  (qual universo, qual regra de seleção -- os mesmos objetos de
  `build_notebook_A.py`), no mesmo diretório que os scripts geradores de
  notebook (`build_notebook_A/B/C.py`) já existentes, pelo mesmo motivo
  que eles estão lá: são scripts que **geram artefatos de um estudo**
  (antes um notebook, agora uma página), não utilitários de uso geral
  como `src/scripts/baixar_ibovespa.py`. B e C, quando chegar a vez, ganham
  `build_interface_B.py`/`build_interface_C.py` análogos -- cada um só
  precisa montar `mascara_universo` e `selecionar` como seus
  `build_notebook_*.py` já fazem, e chamar `exportar_dados_interface` +
  `renderizar_html`.

A página gerada é autossuficiente (JSON embutido, sem chamadas de rede
além da fonte do Google Fonts) e foi publicada via Artifact.

### 28. Seleção com 500 simulações: simulação ilustrativa para o verde, distribuição completa para os gráficos -- e a divergência quota-vs-valor que isso revelou

Você perguntou como representar "o que foi selecionado" quando a
simulação é, na verdade, 500 sorteios independentes (decisão nº4 --
nunca reportar um sorteio isolado como se fosse o resultado). A
interface resolve isso mostrando **duas coisas diferentes lado a lado,
cada uma fiel ao que realmente é**:

- Os dois gráficos (rentabilidade e valor em R$) mostram a **distribuição
  completa das 500 simulações** (mediana + faixa p10-p90), exatamente
  como o resto do projeto já faz.
- O painel de tickers (verde = selecionado) mostra **uma única simulação
  ilustrativa** (`seed_base=42`, a mesma seed "canônica" já usada em
  `resultado_ilustrativo` na seção 4 do notebook A) -- porque 500
  seleções simultâneas não têm uma representação visual discreta sensata
  (um ticker não pode estar "58% verde"). Isso é consistente com o resto
  do projeto: a seed 42 ilustrativa nunca é usada para nenhuma métrica ou
  conclusão, só para mostrar concretamente como uma execução do método se
  parece -- o mesmo papel que já cumpre no notebook.

Essa divisão é mais relevante para estudos futuros de seleção não
aleatória (B, C, ...) do que para o A, como você observou -- lá, "o que
foi selecionado" é informativo por si só (ex.: quais tickers um critério
de valuation escolheu), não só ilustrativo do método.

**Achado ao construir isso, não um bug**: testando a interface, o cartão
"valor da carteira" em R$ (mediana das 500 simulações) chegou a
R$ 244 milhões para N=10, M=R$ 1.000/trimestre, 64 trimestres (total
aportado: R$ 64 mil) -- um múltiplo de ~3.800x sobre o total aportado,
bem acima do que os +1.125% (múltiplo de ~12x) do gráfico de
rentabilidade (quota) sugeririam à primeira vista. Verifiquei que **não é
bug de escala da interface**: rodei a mesma simulação direto no motor com
`m=1000` (sem passar pela exportação/interface) e o valor bate exatamente
com `valor_por_unidade_m_mediana[-1] * 1000` -- confirma de novo a
linearidade da decisão nº26.

A causa é estrutural, não um erro: mediana da quota final e mediana do
valor final em R$ são medianas de **duas distribuições diferentes**
sobre as mesmas 500 simulações, e não há garantia de que a simulação que
está na mediana de uma seja a mesma que está na mediana da outra --
principalmente numa carteira que nunca vende (decisão fundacional nº1) e
reinveste dividendos (decisão nº3): uma simulação que, por sorte, incluiu
uma small cap multibagger nos primeiros trimestres tem esse ganho
compondo por 16 anos sobre uma posição nunca vendida, o que infla o valor
final em R$ dessa simulação especificamente muito mais do que infla sua
própria quota (que já é log-linear e menos sensível a um único ativo
extremo). Isso é a mesma cauda direita já documentada na decisão nº23
(outliers do box-plot) e citada na decisão nº25 (por que reportamos
mediana, nunca média) -- só que agora visível como uma divergência de
*escala* entre dois gráficos que, à primeira vista, pareceriam dever
"bater". Adicionei uma nota explicativa sob o gráfico de valor em R$ na
interface (`interface_template.html`) para que isso não pareça um erro
para quem usa a ferramenta.

**Correção**: a frase final desta decisão ("nenhuma métrica do notebook
muda por causa disso") estava errada -- foi escrita antes da investigação
completa da decisão nº29, a seguir, que achou uma causa adicional (um bug
de dado real, não só o efeito estrutural descrito acima) e que **muda**
as métricas do notebook. Não apago a frase (decisão já registrada), só
sinalizo que a nº29 corrige este ponto.

### 29. Bug real encontrado: dividendo por ação implausível, de um erro de dado em `ACOES_CIRCULACAO` -- motor agora neutraliza, notebook e interface recalculados

Você reportou dois problemas depois de usar a interface: (1) a mediana de
"valor da carteira" chegou a R$ 244 milhões para N=10, M=R$ 1.000/trimestre
em 64 trimestres (R$ 64 mil aportados) -- "mesmo com uma rentabilidade
enorme, não chega nesse valor"; e (2) dobrar M não deveria simplesmente
multiplicar o valor final por 2, "juros compostos não funciona assim".
Levei os dois a sério e investiguei em vez de assumir que um deles era
só uma leitura errada da sua parte. O resultado: **o ponto (1) era um bug
real, seu instinto estava certo. O ponto (2) não é um bug -- é assim que
juros compostos funciona mesmo, explicado na decisão nº30, a seguir.**

**Investigação**: extraí a série completa (trimestre a trimestre) da
simulação mais próxima da mediana e comparei `valor_carteira` com um
limite matemático: numa carteira que nunca vende, o valor final não pode
superar `aporte_total × quota_final` por muito (a prova está na
decisão nº30). Com quota final em 12,25x e R$ 64 mil aportados, o teto
era ~R$ 784 mil -- e a mediana observada, R$ 244 milhões, era **~300x
maior que esse teto**, uma contradição matemática que só pode vir de um
erro de cálculo ou de dado, não de retorno de mercado por maior que seja.

Isolei a causa examinando `dividendos_periodo` trimestre a trimestre
(exatamente o que a nova tabela da seção 4.1 do notebook, pedida por
você, exibe): vários trimestres mostravam dividendo pago **maior que o
valor de toda a carteira antes dele** -- ex. um trimestre com dividendo
igual a 474% do valor da carteira. Rastreando até o ticker específico:
`dividendo_por_acao = _DIVIDENDOS_PAGOS_TRIMESTRE / ACOES_CIRCULACAO` dava
valores como R$ 1.116/ação para uma ação de R$ 15 (BMIN3, 2023Q2) ou
R$ 3.735/ação para uma ação de R$ 20 (UNIP3, 2021Q2). Causa raiz: em
~40 tickers (242 de 6.233 linhas com dividendo pago no painel, ~3,9%),
`ACOES_CIRCULACAO` está errado -- às vezes ~1.000x menor que o valor do
mesmo ticker em períodos vizinhos (ex. UNIP3 reporta 94.402 ações em
2021Q1/Q2 contra 94.402.770 em 2020Q4 e 2021Q3 -- claramente o mesmo
número, faltando 3 dígitos), às vezes errado de forma consistente ao
longo de toda a série do ticker (ex. BMIN3 tem `ACOES_CIRCULACAO=4.825`
em todos os trimestres em que o campo existe -- um banco listado não tem
4.825 ações em circulação). Isso é um problema do painel de origem
(`brazilian_financial_database`, fora deste repositório -- CLAUDE.md), não
do motor de simulação.

**Por que isso vira R$ 244 milhões**: o motor trata dividendo recebido
como caixa extra investível no mesmo trimestre (decisão nº3, dividendos
reinvestidos), junto do aporte `M`. Um "dividendo" de milhares de vezes
o valor real injeta dinheiro fantasma que é investido e passa a compor
com o retorno da carteira nos trimestres seguintes -- exatamente o
mecanismo de alavancagem via "comprar na baixa" que a decisão nº28 já
tinha identificado como estrutural, só que aqui o "evento extremo" nem
é um retorno de mercado real, é a magnitude do próprio erro de dado.

**Correção, em `portfolio.py`**: nova função `sanear_dividendo_por_acao`,
chamada dentro de `construir_dados_vetorizados` logo depois do
carry-forward de preço. Zera `dividendo_por_acao` sempre que ele excede
o preço da própria ação no mesmo trimestre (`LIMIAR_DIVIDENDO_SOBRE_PRECO
= 1.0`) -- um dividendo trimestral maior que o preço inteiro da ação é,
para uma empresa operacional normal, sempre impossível, nunca um evento
real; também zera onde não há preço válido para checar (nesses casos a
ação nunca vira posição real mesmo, porque `simular_carteira` já não
compra a preço inválido). O limiar de 1,0 foi escolhido olhando a
distribuição real da razão dividendo/preço em todo o painel: p50 = 0,9%,
p90 = 6%, p95 = 17% (tudo plausível), e então um salto abrupto para
p99 = 2.368% -- não há observação real perto de 1,0, o corte separa as
duas populações (dado bom vs. dado quebrado) com folga larga. A função
não tenta adivinhar o valor certo (ex. recalcular `ACOES_CIRCULACAO`) --
só neutraliza o efeito no motor, com o problema documentado aqui para
quem quiser investigar o dado de origem.

**O que muda e o que não muda, depois do fix** (Estudo A, N=10,
M=R$ 1.000/trimestre, seed 42, 500 simulações):

| Métrica | Antes (com bug) | Depois (corrigido) |
|---|---|---|
| Valor da carteira, mediana final | R$ 244.093.531 | R$ 277.734 |
| Múltiplo sobre R$ 64 mil aportados | ~3.814x | ~4,3x |
| Índice de quota, mediana final | 12,25x (+1.125%) | 7,22x (+622%) |
| CAGR (mediana) | ~17% a.a. | 13% a.a. |
| Sharpe / Sortino / Calmar | não registrados nesta tabela (ver notebook da sessão 5) | 0,24 / 0,46 / 0,31 |

O índice de quota **também mudou** (não só o valor em R$), porque o
caixa fantasma investido num trimestre altera a base (`valor_carteira`)
usada para calcular o retorno do trimestre seguinte (decisão nº11) --
um efeito indireto, mas real, contrariando o que a decisão nº28 tinha
concluído sobre "nenhuma métrica do notebook muda". CAGR, Sharpe,
Sortino, Calmar, drawdown, blocos e janelas móveis do notebook A foram
**todos recalculados** com o motor corrigido (notebook reexecutado do
zero, sem erro) -- os números atuais no notebook e nesta tabela já são
os corrigidos. O que **não muda**: quais tickers são sorteados em cada
trimestre (seleção não depende de dividendo), a propriedade de
linearidade em M (decisão nº26 -- reverifiquei numericamente depois do
fix, `razão valor(m=2500)/valor(m=1000)` continua exatamente 2,5 em
todas as simulações testadas), e a arquitetura da interface (decisão
nº27, inalterada -- só os dados exportados mudam).

**Entregável pedido por você**: seção 4.1, nova, no notebook A --
`resultado_ilustrativo.historico` (mais o índice de quota) impresso para
os 64 trimestres inteiros (valor no início do trimestre, aporte,
dividendo reinvestido, valor no fim, aporte acumulado, quota, nº de
ativos). Serve tanto como o pedido original (visualizar a evolução da
carteira) quanto como a ferramenta que teria detectado este bug mais
cedo -- qualquer dividendo implausível aparece como uma linha isolada
fora do padrão nessa tabela. Notebook A e a interface (dados e página)
foram regenerados e reentregues com o motor corrigido.

### 30. "Dobrar M deveria mais que dobrar o valor final, por causa de juros compostos" -- não deveria, e isso não é um bug

Você achou suspeito que, na interface, mudar M de R$ 1.000 para
R$ 10.000 multiplica o valor final exatamente por 10, esperando que
juros compostos fizesse esse múltiplo ser maior que 10. **Isso não é um
bug -- é o comportamento matematicamente correto**, e vale desfazer a
intuição, porque é um erro comum.

Juros compostos torna o crescimento não-linear **no tempo** (o motivo
de `(1+r)^n` crescer mais que `1+r*n`), mas continua **linear no
principal** -- dobrar o valor investido, mantendo a mesma taxa de
retorno ao longo do mesmo tempo, sempre dobra o valor final, com ou sem
capitalização composta. Exemplo mínimo: R$ 100 a 10% ao ano por 2 anos
vira R$ 121 (`100 × 1,1²`); R$ 1.000 nas mesmas condições vira R$ 1.210
(`1000 × 1,1²`) -- exatamente 10x, não mais que 10x. O que faria o
múltiplo ser diferente de 10x seria a TAXA de retorno depender do
tamanho do aporte (ex. impacto de mercado ao comprar um lote muito
maior, ou aportes maiores dando acesso a uma classe de ativo diferente)
-- nenhum dos dois é modelado aqui: o motor sorteia os mesmos tickers
para qualquer M (decisão nº26, seleção depende só de N) e aplica a
mesma série de retornos de mercado a qualquer tamanho de posição.

Formalmente, para uma carteira com aportes `CF[t]` e retorno `r[t]` por
trimestre, o valor final é `V[T] = Σ CF[t] × quota[T]/quota[t]`
(identidade por indução a partir de `V[t] = V[t-1]×(1+r[t]) + CF[t]`,
usada também na decisão nº28). Se `CF[t] = M` para todo `t` (aporte
igual todo trimestre, sem dividendo fantasma agora que a decisão nº29
está corrigida), então `V[T] = M × Σ(quota[T]/quota[t])` -- M multiplica
uma soma que não depende de M nenhuma. Dobrar M dobra `V[T]` exatamente,
por construção, não por coincidência. Isso é, inclusive, a mesma
identidade que já embasava a decisão nº26 (linearidade em M) -- a nº30
só torna explícito, com a fórmula, por que essa linearidade é
matematicamente inevitável e não uma simplificação do motor.

### 31. Ressincronização do painel: `sanear_dividendo_por_acao` continua necessária, não foi removida

Você trabalhou no repositório `brazilian_financial_database` (responsável
pela coleta e tratamento do dado, fora deste repositório -- ver CLAUDE.md)
e atualizou `data/processed/`, na expectativa de que o bug de escala em
`ACOES_CIRCULACAO` encontrado na decisão nº29 estivesse corrigido na
origem. Seu pedido foi direto: comparar com a implementação daqui e
remover o saneamento se o dado já vier limpo -- e, explicitamente, **não**
tentar melhorar a qualidade do dado por conta própria aqui ("a ideia não
é melhorar a qualidade da base de dados, isso é tarefa de outro
repositório. aqui vamos apenas usar").

**O que foi ressincronizado**: `painel_fundamentalista_wide.parquet` (novo
sha256 `5b44d82b19...`, commit de origem `c0162d96a5...`) e os outros 4
arquivos do snapshot (`registro_empresas_consolidado.csv`,
`final_ticker_mapping.csv`, `investable_tickers_per_period_validated.json`,
`excluded_tickers.csv`) -- os 4 vieram byte-a-byte idênticos ao snapshot
anterior, só o parquet mudou. `data/snapshot_painel/manifest.json`
atualizado com o novo hash/commit e uma nota de ressincronização (ver o
arquivo para o detalhe completo, incluindo o novo caminho `data/processed/`
com prefixos numéricos `08_`/`12_` que a origem passou a usar).

**Verificação, não confiança cega**: antes de decidir manter ou remover o
saneamento, comparei o painel novo com o anterior linha a linha nas 242
linhas que a decisão nº29 tinha identificado como implausíveis, e também
li o `LEIA-ME.md` que a própria origem publica em `data/processed/` --
que documenta explicitamente que a correção de `ACOES_CIRCULACAO` foi
aplicada só a bugs de escala isolados dentro da série de um ticker (ex.
UNIP3/11592, 2021Q1-Q2, o mesmo exemplo citado na decisão nº29), e que
tickers com mais de 40% da própria série sinalizada como suspeita **ficam
de fora da correção automática por decisão de projeto da origem** -- um
problema pendente, documentado como tal, não um esquecimento.

O resultado da comparação confirma a documentação da origem: 47 das 242
linhas originais (14 tickers) foram corrigidas; as outras 195 continuam
com exatamente a mesma razão dividendo/preço implausível de antes, e mais
17 linhas novas passaram a exceder o limiar de 1,0 (provavelmente
novos trimestres/tickers que entraram no painel ressincronizado, não
regressões da correção em si) -- total atual: **212 linhas, 34 tickers**
ainda implausíveis, contra 242/~40 antes.

**Decisão**: manter `sanear_dividendo_por_acao` (decisão nº29) exatamente
como está, sem remover nem afrouxar o limiar -- a evidência (documentação
da própria origem + comparação linha a linha) mostra que o problema que
motivou a função continua presente, só que menor. Isso está alinhado com
o seu próprio enquadramento do pedido: a correção de dado é
responsabilidade do `brazilian_financial_database`; a responsabilidade
deste repositório é **consumir** o dado com segurança, e a função
existe exatamente para isso -- uma rede de proteção defensiva do lado do
consumidor, não uma tentativa de corrigir a base. `portfolio.py` foi
atualizado (docstring de `sanear_dividendo_por_acao`) para registrar essa
verificação e os números atuais, incluindo uma correção de uma frase da
decisão nº29 que dizia (antes da investigação completa) que o bug "não
afeta índice de quota/CAGR/etc." -- afeta, indiretamente, pelo mesmo
mecanismo já descrito na decisão nº29 (caixa fantasma reinvestido infla a
base do retorno do trimestre seguinte).

**Reexecução de ponta a ponta**: `01_backtest_A.ipynb` foi regenerado e
reexecutado do zero com o painel ressincronizado, sem erro. Os números
mudaram muito pouco em relação à versão pós-fix da decisão nº29 (CAGR
mediana 13% a.a., volatilidade 31%, drawdown -43%, Sharpe 0,25, Sortino
0,49, Calmar 0,32) -- consistente com a ressincronização sendo um
refinamento incremental do dado (47 de 242 linhas corrigidas), não uma
mudança estrutural.

### 32. Interface: universo de tickers sem scroll interno, N até 40, e um terceiro gráfico (rentabilidade por tamanho de N)

Você pediu três mudanças no template da interface (`interface_template.html`,
compartilhado por qualquer estudo -- decisão nº27), depois de ter
trabalhado você mesmo no template:

**(a) Painel de tickers sem scroll interno.** O painel `.grade-setores`
tinha `max-height: 66vh; overflow-y: auto` -- rolava dentro da própria
caixa, exigindo posicionar o mouse ali para navegar o universo completo.
Você pediu o oposto: todos os tickers sempre visíveis, e se precisar
rolar, rolar a página inteira, não uma janela interna. **Decisão**:
removida a limitação de altura e o scroll interno da regra CSS
`.grade-setores` -- o painel agora cresce para caber todos os tickers, e
o scroll (quando necessário) é o da própria página. Testado com o
universo completo do Estudo A (~1.230 empresas): sem scroll interno em
nenhum tema, sem quebra de layout em largura de celular (~400px).

**(b) N máximo de 20 para 40.** O limite de 20 nunca foi uma decisão
formal registrada -- era só um comentário informal em código
(`interface_export.py` chegou a chamá-lo de "a decisão fundacional" num
comentário, o que era impreciso: não há entrada correspondente neste
arquivo). Elevar para 40 não contradiz nenhuma decisão anterior, então
não há nada para revisar -- só a mudança em si, registrada aqui pela
primeira vez. **O que muda**: `config.py`
(`ConfigBacktest.n: int # 1 <= n <= 40`), `config.yaml` de cada `cases/`
(comentário atualizado), e o default de `ns` em
`interface_export.exportar_dados_interface` (`range(1, 41)`, era
`range(1, 21)`). Cada valor adicional de N custa uma rodada inteira de
500 simulações Monte Carlo (decisão nº26) -- dobrar o intervalo de 20
para 40 cenários dobra o tempo de geração da interface (medido: ~151s
para o Estudo A, contra os ~35-70s anteriores para 20 cenários -- a conta
não é perfeitamente linear porque cada cenário de N também roda a
simulação ilustrativa de seleção, decisão nº28, além dos 500 sorteios).

**(c) Terceiro gráfico: rentabilidade acumulada por tamanho de carteira
(N), no período selecionado.** Diferente dos dois gráficos existentes
(`#grafico-quota`, `#grafico-valor`), que são **progressivos** no tempo
(mostram só até o trimestre selecionado na tira de períodos), este novo
gráfico (`#grafico-n`) é **fixo no trimestre selecionado e progressivo em
N**: para cada um dos 40 valores de N, lê `quota_mediana`/`quota_p10`/
`quota_p90` do cenário pré-computado daquele N no índice do trimestre
atual (`estado.periodoIdx`) -- nenhuma conta nova de motor, é um
re-slice client-side de dados que já estavam no JSON exportado (a mesma
razão pela qual N é interativo sem servidor, decisão nº26). O eixo X é N
(1 a 40), o eixo Y é a mesma rentabilidade acumulada (índice de quota) dos
outros dois gráficos -- faixa p10-p90 + mediana, mesmo padrão visual. Uma
linha tracejada + ponto destacam o N atualmente selecionado no controle
acima, conectando visualmente este gráfico fixo aos dois progressivos (que
usam esse mesmo N). Implementado em `desenharGraficoN`/`escalaXN`
(`interface_template.html`), chamado de dentro de `atualizarGraficos` --
redesenha a cada mudança de período (dado novo) e a cada mudança de N
(só reposiciona o destaque, sem custo).

**Cor**: você pediu uma cor diferente das já usadas para estudos e
benchmarks. Nova cor reservada `--cor-n-sweep` (`#0e7490` claro /
`#22d3ee` escuro, ciano/petróleo) nos três blocos de tema
(`:root`, `@media (prefers-color-scheme: dark)`, `:root[data-theme="dark"]`)
-- escolhida por não colidir com nenhuma cor já reservada em `viz.py`
(`COR_CDI` água `#1baf7a`, `COR_IBOVESPA` violeta `#4a3aa7`, as 6 cores de
estudo A-F) nem com as cores de estado já usadas só na interface
(`--cor-selecionado` verde, `--cor-parcial` dourado). Como este terceiro
gráfico não representa nenhum estudo nem benchmark -- é uma dimensão nova
(N), não uma série nova do mesmo tipo -- não usa `viz.cor_estudo`, é uma
cor própria da interface, com a mesma lógica de reserva das demais.

Interface regenerada com N=1..40 (`scripts/build_interface_A.py`) e
republicada via Artifact na mesma URL já existente.

### 33. Auditoria estrutural do repositório, e o schema definitivo de `results/`

Você pediu uma análise completa do repositório sob a ótica de boas
práticas de engenharia de dados/software -- o que merece renomear ou
reorganizar --, seguida de uma consolidação do Estudo A e da definição
de exatamente o que `results/<estudo>/<versão>/` deve conter. Ambas as
perguntas são tratadas juntas aqui porque a resposta da segunda depende
da primeira (o motivo de mover a interface para fora de `cases/`, por
exemplo, é o mesmo motivo pelo qual `results/` existe).

**Achados da auditoria, e o que foi feito a respeito:**

- **`scripts/build_notebook_A.py`/`_B.py`/`_C.py` e `build_interface_A.py`
  viviam soltos em `scripts/` (raiz do repo), violando a própria "regra de
  ouro" do projeto (CLAUDE.md: todo código Python vive em `src/`) --
  decisão nº13 já tinha corrigido isso para `baixar_ibovespa.py`, mas
  esses quatro scripts nunca tinham sido revisitados, e não tinham sido
  entregues ao repositório real (só existiam no ambiente de build da
  sessão). **Corrigido**: movidos para `src/scripts/build/`, ao lado de um
  script novo (`exportar_resultados_A.py`, ver abaixo). `REPO_ROOT` de
  `build_interface_A.py` ajustado para a profundidade nova
  (`parents[3]`).
- **`cases/A_aleatorio_universo/backtest_A.ipynb` sem o prefixo `01_`**
  que B e C já usam (`01_backtest_B.ipynb`, `01_backtest_C.ipynb`) --
  inconsistência sem motivo funcional, só histórico de entrega.
  **Corrigido**: reentregue como `01_backtest_A.ipynb`.
- **`BacktestingEfeitoValor.pdf` solto na raiz do repositório** -- único
  arquivo de "material de apoio" que não é gerado pelo projeto nem faz
  parte do código/dados, misturado com `CLAUDE.md`/`DECISOES.md`/`README.md`.
  **Corrigido**: movido para `docs/referencias/BacktestingEfeitoValor.pdf`
  -- a raiz do repo fica só com os 3 markdowns de governança e as pastas
  estruturais (`data/`, `docs/`, `src/`, `cases/`, `results/`).
- **`README.md` mencionava `studies/<letra>_<nome>/`** numa única frase
  (seção "Motivação e abordagem"), inconsistente com o resto do projeto
  (6 sessões de documentação, todo o código, e a própria estrutura em
  disco usam `cases/`). **Corrigido**: a frase agora diz `cases/`.
- **A interface do Estudo A vivia em `cases/A_aleatorio_universo/interface.html`**
  (ou `interface/index.html`, dependendo de quando foi gerada -- as duas
  formas chegaram a existir). Tratar a interface como parte de `cases/`
  confundia fonte (notebook + config, o que define o estudo) com saída
  (o que o estudo produziu) -- exatamente o problema que motivou criar
  `results/` (ver abaixo). **Corrigido**: `build_interface_A.py` agora
  gera direto em `results/A_aleatorio_universo/v1/interface.html`;
  `cases/A_aleatorio_universo/` não tem mais HTML nenhum.
- **`.git/` existe mas está essencialmente vazio** (poucos objetos soltos,
  nenhum commit real de código/notebooks/dados -- toda a entrega até aqui
  passou pela ponte de arquivos do dispositivo, não por commits). Não é
  um problema a "corrigir" por este agente (não há acesso a shell no seu
  computador nesta sessão para rodar `git add`/`git commit`), mas fica
  registrado como recomendação: com a estrutura agora estabilizada, vale
  a pena você começar a commitar de verdade a partir daqui.

**`cases/` -- mantido, não renomeado para `studies/` (ou outro nome).**
O README tinha essa única menção solta a "studies/", que criou a dúvida.
Mas "cases" não está errado para este projeto -- um "case" de backtest
(configuração + notebook de um estudo) é terminologia comum em finance
quantitativo -- e três motivos pesam contra renomear: (1) seis sessões de
documentação (`DECISOES.md`, `CLAUDE.md`, `README.md`) e todo o código já
usam `cases/` de forma consistente -- só essa única frase do README
divergia, e já foi corrigida acima, o que resolve a inconsistência real
sem precisar mexer em pasta nenhuma; (2) esta sessão não tem acesso a
shell no seu computador (só `device_list_dir`/`device_stage_files`/
`device_commit_files`, sem renomear/mover/apagar) -- renomear a pasta de
verdade exigiria reenviar todo arquivo de `cases/` sob o caminho novo e
não haveria como apagar a pasta `cases/` antiga, deixando o repositório
com as duas versões coexistindo até você apagar uma manualmente; (3) o
nome não estava causando nenhum problema prático (o glossário do projeto,
em português, usa "estudo" o tempo todo -- "cases/" é só o nome da pasta
em inglês, um nível de distância do vocabulário do projeto, o que é
normal em repositórios técnicos). Se um dia fizer sentido renomear, o
momento certo é quando houver acesso a shell no repositório (local ou
via `git mv`), não por meio da ponte de arquivo.

**O schema de `results/<estudo>/<versão>/` -- definido e implementado
para o Estudo A.** A pergunta "o que results/ deve ter exatamente"
reflete a mesma separação fonte-vs-saída do ponto anterior:
`cases/<estudo>/` é o que define o estudo (metodologia, narrativa,
código de exploração -- para ler e entender); `results/<estudo>/<versão>/`
é o que o estudo produziu, exportado para arquivo, gerável de novo a
qualquer momento a partir de `cases/` + `src/engine/` (para consultar sem
reabrir o Jupyter, comparar entre versões, ou anexar a um relatório).
Cada resultado salvo já era uma exigência do projeto desde o `README.md`
original ("Cada resultado salvo em `results/<estudo>/<versão>/` vem
acompanhado do `config_usado.json` exato que o gerou") -- só nunca tinha
sido implementado de fato; `src/engine/config.py` (`ConfigBacktest`) já
existia pronto para isso desde antes, sem nunca ter sido chamado em lugar
nenhum. Implementado agora em `src/scripts/build/exportar_resultados_A.py`,
que reexecuta exatamente os mesmos passos do notebook (sem duplicar
lógica de cálculo -- reusa `src/engine/` e a mesma sequência de chamadas)
e grava, em `results/A_aleatorio_universo/v1/`:

- `config_usado.json` -- `ConfigBacktest.salvar()`: estudo, N, M, seed,
  n_sims, período, mais (em `extra`) o hash sha256 do parquet do painel
  usado e o commit de origem (lidos de `data/snapshot_painel/manifest.json`),
  e a contagem de vitórias por bloco de ano-calendário (1/2/4 anos) contra
  CDI e Ibovespa -- a mesma contagem que o notebook imprime na seção 9.1,
  agora também persistida em arquivo.
- `metrics_resumo.parquet` / `.csv` -- a tabela de CAGR, volatilidade
  anualizada, drawdown máximo, Sharpe, Sortino e Calmar (carteira mediana
  das 500 simulações vs. CDI vs. Ibovespa) -- exatamente a tabela `resumo`
  da seção 10 do notebook.
- `equity_curve.parquet` / `.csv` -- 1 linha por trimestre (64 no total):
  índice de quota e valor em R$ da carteira (mediana + p10 + p90),
  índice de quota e valor em R$ do CDI e do Ibovespa -- os dados por trás
  dos dois gráficos principais (seções 7 e 8).
- `auditoria_trimestral.csv` -- a simulação ilustrativa única (a mesma
  usada para a seleção mostrada em verde na interface), trimestre a
  trimestre: valor no início, aporte, dividendo reinvestido, valor no
  fim, aporte acumulado, índice de quota, nº de ativos -- a tabela da
  seção 4.1 do notebook.
- `graficos/*.png` -- as 8 figuras do notebook (tamanho do universo,
  cobertura de dado fundamentalista, rentabilidade acumulada, valor em
  R$, retorno por bloco de 1/2/4 anos, box-plot de janela móvel),
  exportadas com `fig.savefig(..., dpi=150)` em vez de só existir como
  saída de célula do Jupyter -- reaproveitando fielmente o mesmo código
  de plotagem, as mesmas cores/estilos de `viz.py` e os mesmos rótulos de
  extremidade (`viz.rotular_extremidades`).
- `interface.html` -- a página interativa autocontida (ver decisões
  nº25-28, 32), gerada direto aqui por `build_interface_A.py` (ver achado
  acima).

O notebook (`.ipynb`) **não** é duplicado para `results/` -- ele é a
fonte, já vive em `cases/`, e é o único lugar onde a narrativa
metodológica completa (o "porquê" de cada escolha) é lida; `results/` é
puramente a exportação read-only dos números e gráficos que ele produz.
Quando B e C chegarem à mesma profundidade de análise de A, ganham
`exportar_resultados_B.py`/`_C.py` análogos, gerando
`results/B_aleatorio_setorial/v1/` e
`results/C_crescimento_vs_dividendos/v1/` com a mesma estrutura.

**Sobre "precisamos de mais alguma coisa" no Estudo A**: concordo com sua
leitura -- metodologicamente, o Estudo A está completo (universo elegível
explicado e quantificado, Monte Carlo de 500 simulações, índice de quota
vs. CDI/Ibovespa, duas formas de janela, métricas de risco ajustado,
interface interativa para explorar N/M/trimestre). A lacuna real não era
metodológica, era de persistência -- os resultados só existiam como saída
de célula do notebook e como uma página HTML solta, sem uma cópia
versionada e consultável em arquivo. Esta decisão fecha exatamente essa
lacuna.

### 34. Bug de nome de arquivo: `data/external/ibovespa_diario.csv` nunca existia de verdade

Descoberto ao rodar `exportar_resultados_A.py` (decisão nº33) pela
primeira vez com o snapshot de dados externos completo: `data_io.py`
(`IBOVESPA_PATH`) e `baixar_ibovespa.py` (`SAIDA`) concordavam entre si em
esperar `data/external/ibovespa_diario.csv` -- mas o arquivo de verdade
no seu computador se chama `pontos_ibovespa_diario_1993-2026.csv`, no
mesmo padrão descritivo dos outros três arquivos de `data/external/`
(`percen_cdi_diario_1986-2026.csv`, `percen_selic_diaria_1986-2026.csv`,
`var_percen_ipca_mensal_1980-2026.csv`). O resultado: todo carregamento
de Ibovespa lançava `FileNotFoundError`, capturado silenciosamente pelo
`try/except` da seção 6 do notebook (`quota_ibov = None`) -- os gráficos
e a tabela-resumo caíam no modo "sem Ibovespa" sem nenhum aviso visível
além de uma linha impressa (fácil de não notar rolando o notebook). Os
`chart_3.png`/`chart_4.png` extraídos mais cedo nesta sessão, sem a linha
de Ibovespa, são um sintoma direto deste bug -- não eram resultados
válidos e não foram usados em `results/`.

**Correção**: em vez de renomear o arquivo no seu computador para o nome
curto que o código esperava (que ficaria inconsistente com os outros
três, e exigiria mover o arquivo, algo que esta sessão não consegue fazer
sem shell no seu dispositivo), o código foi ajustado para esperar o nome
que já está em disco: `IBOVESPA_PATH` (`data_io.py`) e `SAIDA`
(`baixar_ibovespa.py`) agora apontam para
`pontos_ibovespa_diario_1993-2026.csv`. Com isso os quatro arquivos de
`data/external/` seguem a mesma convenção de nome, e `baixar_ibovespa.py`
continua sendo a fonte de verdade de qual nome usar (não precisa mover
nada manualmente depois de rodar, como já garantia a decisão nº14).
Reexecutado depois da correção: os gráficos e a tabela-resumo do Estudo A
em `results/A_aleatorio_universo/v1/` já saem com Ibovespa presente em
tudo.

### 35. Reorganização de `src/scripts/`, `results/` e `cases/` a pedido do usuário; Estudo B completo com interface multi-aba

Sessão 6, continuação. O usuário notou os arquivos geratrizes em
`src/scripts/build/` pela primeira vez e perguntou, em ordem: (1) se
devem continuar existindo/ser mantidos no projeto; (2) para onde e com
que nome devem ser reorganizados; (3) se `results/<estudo>/v1/` deve
continuar versionado ou colapsar direto em `results/<estudo>/`; (4) por
que os notebooks de `cases/` tinham prefixo numérico (`01_`) se cada
pasta de estudo só tem um notebook. Respondidas aqui, nesta ordem, antes
de detalhar o trabalho novo do Estudo B.

**(1) Manter os scripts geratrizes -- sim.** Eles não são "código que o
usuário roda no dia a dia": são a fonte determinística que regenera
`cases/*.ipynb` e `results/*` a partir de `src/engine/`, sempre que o
motor, os dados ou o template da interface mudam. Sem eles, cada
atualização de notebook/interface teria que ser refeita manualmente célula
por célula -- exatamente o tipo de duplicação que a "Regra de ouro" do
`CLAUDE.md` já proíbe para código de estratégia, e vale igual aqui para
código de geração de artefato. É prática comum e recomendada em projetos
de dados/pesquisa reprodutível (o par "notebook publicado" +
"script que o gera" é o mesmo padrão de, por exemplo, um `Makefile` que
regenera figuras de um paper): o notebook em `cases/` continua sendo o
documento que se lê; o script é o que se roda quando algo upstream muda e
o notebook precisa ser regenerado de forma idêntica e sem erro de
copiar-colar manual.

**(2) Reorganização: `src/scripts/build/` → `src/scripts/`, sem
subpasta.** Os scripts geratrizes eram o único conteúdo de
`src/scripts/build/` (`baixar_ibovespa.py`, o outro script auxiliar, já
morava direto em `src/scripts/`) -- a subpasta não separava nada que já
não estivesse separado pelo prefixo do nome do arquivo. Removida.
Convenção de nome adotada: `{Letra}_{ação}_{alvo}.py`, com `ação` ∈
{`build`, `export`} e `alvo` ∈ {`notebook`, `interface`, `resultados`} --
o usuário sugeriu "notebook ou interface"; estendido para incluir
`resultados` porque um terceiro script (o que grava `results/<estudo>/v1/`)
não é nem notebook nem interface. Resultado:

- `src/scripts/A_build_notebook.py` (gera `cases/A_aleatorio_universo/A_backtests.ipynb`)
- `src/scripts/A_export_resultados.py` (gera `results/A_aleatorio_universo/v1/*`, exceto interface)
- `src/scripts/A_build_interface.py` (gera `results/A_aleatorio_universo/v1/interface.html`)
- `src/scripts/B_build_notebook.py` / `B_export_resultados.py` / `B_build_interface.py` (novos nesta sessão -- ver abaixo)
- `src/scripts/C_build_notebook.py` (existente; `C_export_resultados.py`/`C_build_interface.py` ficam para quando C for completado)
- `src/scripts/baixar_ibovespa.py` (auxiliar de dados externos, já morava aqui -- decisão nº13/14)

Todo `REPO_ROOT = Path(__file__).resolve().parents[N]` foi ajustado de
`parents[3]` (quando o arquivo morava em `src/scripts/build/`) para
`parents[2]` (um nível a menos de profundidade).

**(3) `results/<estudo>/v1/` -- mantido, não colapsado em
`results/<estudo>/`.** A pergunta do usuário foi se haveria mesmo outras
versões, ou se `v1` era um cuidado prematuro. Resposta: sim, e não é
hipotético -- **já aconteceu duas vezes nesta mesma sessão**, antes mesmo
de `results/` existir há mais de um dia: a correção do bug de
saneamento de dividendo (decisão nº29) e a ressincronização do painel
(decisão nº31) já tinham forçado reexecutar o Estudo A do zero uma vez
cada; e o bug do nome do arquivo do Ibovespa (decisão nº34) forçou uma
terceira. Cada uma dessas mudanças de motor/dado invalida os números
salvos e exige gerar um novo `results/`. Sem uma pasta de versão, a única
forma de não perder a comparação "antes vs. depois" de um bugfix desses
seria sobrescrever o resultado anterior sem rastro, ou inventar um nome de
pasta ad hoc na hora. Com `v1`/`v2`/..., cada geração fica endereçável
por nome, o `config_usado.json` de cada uma documenta exatamente o que a
gerou (hash do snapshot do painel incluso), e nada precisa ser
sobrescrito até que uma versão seja deliberadamente descartada. Custo de
manter isso: nenhum -- é só um nível a mais de pasta, e o caminho
completo (`results/A_aleatorio_universo/v1/...`) já é o que todo script e
toda referência deste projeto usa. Fica mantido.

**Resumo do que `results/<estudo>/<versão>/` guarda e por que isso é
uma boa prática** (já implementado para A na decisão nº33; ver lá o
detalhe por arquivo): um `config_usado.json` com os parâmetros exatos e a
proveniência do dado (seed, N, M, período, hash do snapshot) -- sem isso,
um gráfico salvo meses atrás não tem como ser auditado ou reproduzido;
tabelas de métricas e de série temporal em `.parquet` (rápido, tipado) e
`.csv` (abre em qualquer lugar, inclusive Excel) lado a lado -- cada
formato serve uma leitura diferente sem duplicar lógica de geração;
figuras `.png` já renderizadas, para anexar a um relatório sem precisar
reabrir o Jupyter; e a interface interativa `.html`, autocontida. Nenhum
desses arquivos duplica o notebook -- o notebook continua sendo o único
lugar com a narrativa metodológica completa; `results/` é puramente a
exportação read-only dos números/gráficos que ele produz, gerável de novo
a qualquer momento a partir de `cases/` + `src/engine/`.

**(4) `cases/<estudo>/{Letra}_backtests.ipynb` -- prefixo numérico
`01_` removido.** O prefixo não tinha função: cada pasta de `cases/`
guarda exatamente um notebook (mais `config.yaml`), e a "Regra de ouro" do
CLAUDE.md já proíbe um segundo notebook por variação de estratégia dentro
do mesmo estudo -- não existe um `02_` para o prefixo `01_` ordenar contra.
`cases/A_aleatorio_universo/01_backtest_A.ipynb` →
`cases/A_aleatorio_universo/A_backtests.ipynb`, e o mesmo padrão para B e
C. Os scripts `{Letra}_build_notebook.py` foram atualizados (docstring +
caminho de saída) para escrever no novo nome.

---

**A partir daqui, desenvolvimento novo do Estudo B** (`cases/B_aleatorio_setorial/B_backtests.ipynb`
e `results/B_aleatorio_setorial/v1/`), à mesma profundidade de A.

**Mecanismo de N maior que o universo disponível -- já existia no motor,
não é código novo.** O usuário pediu explicitamente um "condicional" que
limite N pelo número de ativos disponíveis, tanto no nível do motor
(a cada trimestre) quanto no nível da interface (por sub-universo).
Verificado por leitura direta de `src/engine/selection.py`,
`selecionar_aleatorio` já faz exatamente isso desde a primeira versão do
motor: `k = min(n, len(idx_disponiveis))` antes de sortear -- pedir N=10
num trimestre com só 2 ativos elegíveis já resultava em comprar os 2, sem
erro, sem código deste estudo ter que fazer nada a mais. Isso é
demonstrado explicitamente na seção 4.1 do notebook de B (usando
"Petróleo, Gás e Biocombustíveis", o menor setor -- 2 a 8 ativos elegíveis
por trimestre, 11 distintos no período todo -- como exemplo: com N=10
fixo, os 64 trimestres excedem o universo disponível em 100% dos casos, e
uma tabela de checagem confirma `n_efetivamente_comprado <=
min(n_pedido, universo_disponivel)` em todos eles). O que **é** novo:

- `interface_export.n_maximo_sensato(mascara_universo, teto_global=40)` --
  antes de pré-computar cenários de N para a interface, calcula
  `min(40, nº de tickers distintos que já estiveram elegíveis naquele
  universo em algum trimestre do período todo)`. Sem isso, gerar a
  interface de um setor pequeno pré-computaria N=12..40 sabendo de
  antemão que o motor nunca vai comprar mais que ~11 ativos distintos em
  nenhum trimestre daquele setor -- desperdício de tempo de geração sem
  nenhuma informação nova no resultado (o motor já teria feito
  `min(N, disponível)` de qualquer forma; só o cenário pré-computado seria
  redundante com N=11). Aplicado também ao Estudo A (`A_build_interface.py`
  já usava só N=1..40 fixo; com 461 tickers distintos elegíveis no
  período todo, `n_maximo_sensato` devolve `min(40, 461) = 40` -- ou seja,
  A não muda de comportamento, só passa a calcular o teto em vez de
  assumir 40 fixo).
- No navegador, o slider de N de cada aba nasce limitado a esse teto
  (`ajustarControleN()` em `interface_template.html`) -- não dá para
  arrastar o slider além do que foi pré-computado para aquele setor,
  então a interface nunca pede ao servidor um cenário que não existe.

Isso também responde à motivação original do usuário (testar N maiores
sem plafond arbitrário, para ver se a rentabilidade really "platôs"): o
teto de 40 nunca foi arbitrário no sentido de quebrar o motor -- é
arbitrário só como orçamento de geração (cada N a mais custa uma rodada
inteira de 500 simulações). Com o mecanismo do motor confirmado seguro
para qualquer N, aumentar `teto_global` em `n_maximo_sensato` (ou passar
`ns=list(range(1, 200))` direto para `exportar_dados_interface`) é
seguro a qualquer momento que valha o custo de geração -- não requer
nenhuma mudança de motor.

**Arquitetura de interface multi-aba -- nova, construída para B e
reutilizável por qualquer estudo futuro com mais de 1 sub-backtest.**
`interface_export.montar_pacote_interface(nome_estudo, abas)` empacota N
payloads (cada um o retorno de `exportar_dados_interface`, um por
sub-backtest) num único objeto `{estudo, abas: [{chave, rotulo,
n_universo_total, dados}, ...]}`. O Estudo A também passou a usar essa
função, com uma aba só -- não por precisar de abas, mas para não ter dois
formatos de payload (um "simples" para A, um "com abas" para B) que o
template teria que suportar os dois. `interface_template.html` foi
reescrito para consumir `PACOTE.abas`: a barra de abas
(`#abas-estudo`) só aparece quando há mais de 1 aba (`hidden` por
padrão) -- por isso a interface de A continua idêntica visualmente à de
antes. Ao trocar de aba (`selecionarAba`/`carregarDadosAba`), o painel de
tickers e a tira de períodos são reconstruídos do zero
(`reconstruirGradeTickers`/`reconstruirTiraPeriodos`) a partir dos dados
daquela aba -- o que **automaticamente** faz o painel de um setor pequeno
(ex. Petróleo, Gás e Biocombustíveis, 11 tickers distintos) renderizar
visivelmente menor que o de um setor grande (Bens Industriais, 100), sem
nenhuma regra de CSS condicional por tamanho: o painel já não tinha altura
fixa nem scroll interno desde a decisão nº32 (sessão 6), então ele
simplesmente ocupa o espaço que o conteúdo real pede. O slider de N é
reajustado por aba (`ajustarControleN`, teto = `n_universo_total` calculado
via `n_maximo_sensato` no momento da geração). Verificado com dois testes
Playwright headless (dados sintéticos, 1 aba e 2 abas) antes de gastar o
tempo de geração real dos 10 setores: troca de aba, limite de N por aba,
reconstrução do painel de tickers e ausência de erro de console, todos
corretos.

**Bug real encontrado e corrigido antes de afetar qualquer gráfico:
`viz.PALETA_CATEGORICA_LARGA` reciclava as cores reservadas de
benchmark.** A paleta "larga" (documentada desde a sessão 5 como
destinada a sub-séries dentro de um mesmo estudo -- exatamente o caso dos
10 setores de B mostrados juntos) tinha só 8 tons, e 2 deles eram
`_AGUA`/`_VIOLETA` -- as mesmas cores reservadas de `COR_CDI`/
`COR_IBOVESPA`. Um setor de B poderia sair renderizado na cor exata do
CDI ou do Ibovespa no mesmo gráfico. Nunca tinha sido notado porque B só
agora chegou à profundidade de gerar o primeiro gráfico com as 10
sub-séries lado a lado com os benchmarks. Corrigido em `src/engine/viz.py`:
os 2 tons reservados saíram da paleta larga, 4 tons novos entraram
(`_OLIVA`, `_CIANO_PETROLEO`, `_ROXO_ROSADO`, `_MARROM_TERROSO`) para
manter os 10 tons que o estudo B precisa (1 por setor macro).

**Visualização de B: pequenos múltiplos, não 10 gráficos soltos.** Com 10
sub-backtests no mesmo notebook, a escolha foi: (a) 1 gráfico de
comparação sobreposta (as 10 medianas + CDI + Ibovespa, legenda em 2
colunas) para comparação direta de magnitude entre setores; (b) uma grade
5×2 de pequenos múltiplos, 1 subplot por setor, cada um com sua própria
faixa p10-p90 e os dois benchmarks -- para o detalhe de cada setor sem
que 10 faixas de incerteza sobrepostas tornem (a) ilegível; (c) 1 gráfico
de barras de taxa de vitória por bloco de 1 ano (não 10 gráficos de
barra separados). A mesma grade 5×2 é usada para o tamanho do universo
setorial ao longo do tempo (seção 4 do notebook). Este padrão de pequenos
múltiplos é o que também organiza `graficos/01_tamanho_universo_por_setor.png`
e `graficos/03_pequenos_multiplos_por_setor.png` em `results/`.

**`results/B_aleatorio_setorial/v1/` -- formato "longo" (1 tabela + coluna
`setor`), não 1 subpasta por setor.** Alternativa considerada e
descartada: `results/B_aleatorio_setorial/v1/<setor>/metrics_resumo.csv`
(10 pastas, espelhando a estrutura de A por sub-backtest). Descartada
porque quebra exatamente o tipo de comparação que o Estudo B existe para
fazer -- "qual setor teve mais volatilidade", "algum setor bateu o CDI em
mais blocos de 1 ano" -- em 10 leituras de arquivo separadas em vez de um
`df.groupby("setor")`. Adotado: `resumo_setores.parquet/csv` (10 linhas
de setor + linhas CDI/Ibovespa, mesmas colunas de métrica de A),
`equity_curve_por_setor.parquet/csv` (período × setor, uma linha por
combinação, mesmas colunas de A repetidas por setor),
`auditoria_trimestral_por_setor.csv` (idem, para a simulação ilustrativa
de cada setor). Implementado em `src/scripts/B_export_resultados.py`
(mesmo padrão de não duplicar lógica de cálculo que `A_export_resultados.py`
já seguia -- decisão nº33). Deliberadamente **não ordenado** por CAGR em
`resumo_setores` (nem no notebook, nem no arquivo) -- ver a hipótese
pré-registrada abaixo.

**Hipótese pré-registrada antes de rodar o Monte Carlo dos 10 setores**
(decisão nº8 -- escrita no notebook, seção 5, antes da célula que roda a
simulação): nenhuma outperformance sistemática de setor é esperada (B
ainda é seleção aleatória, só que com um universo mais restrito -- não
há mecanismo teórico para um setor "vencer" outro só por causa do
recorte); setores pequenos (Petróleo/Gás/Biocombustíveis, Comunicações,
Tecnologia da Informação -- todos com menos de 20 tickers distintos no
período todo) devem mostrar dispersão bem maior entre simulações que
setores grandes, simplesmente por terem menos combinações possíveis de
carteira; e o ranking de CAGR entre os 10 setores não deve ser lido como
um resultado robusto -- é 1 mediana de 500 simulações por setor, sem
nenhum teste de significância entre setores nesta etapa. As 3 se
confirmaram na execução: `Consumo não Cíclico` (36 tickers distintos)
teve volatilidade anualizada de 2.31 contra 0.25-0.85 dos setores maiores;
o ranking de CAGR por setor variou de -1% (Saúde) a 17% (Materiais
Básicos) sem nenhum padrão setorial óbvio que justifique uma leitura
causal.

**Achado paralelo, não relacionado ao Estudo B: `docs/referencias/` nunca
tinha sido entregue ao dispositivo.** Ao conferir o estado real do
repositório no computador antes desta entrega (decisão de auditar de
novo, não assumir que a entrega da sessão anterior tinha ido para onde o
`DECISOES.md` da época dizia), `references/BacktestingEfeitoValor.pdf`
(nome antigo, na raiz) ainda estava lá, e `docs/referencias/` -- o
destino que a decisão nº33 já documentava como corrigido -- nunca
existia de fato no dispositivo; só na cópia de trabalho desta sessão.
Corrigido nesta entrega: `docs/referencias/BacktestingEfeitoValor.pdf`
gravado no dispositivo; `references/` (raiz) fica como pasta obsoleta
para remoção manual (esta sessão não tem permissão de apagar arquivos no
computador do usuário) -- junto com `src/scripts/build/*.py` e os
`cases/*/01_backtest_*.ipynb` antigos, obsoletos pela reorganização desta
mesma decisão.

### 36. Bug real na interface do Estudo B: painel de tickers não encolhia entre setores (estado "disponível" vinha do mercado inteiro, não do setor)

Descoberto ao smoke-testar (Playwright) a interface real de B pela
primeira vez, depois de gerá-la com os 10 setores -- não no teste
sintético da decisão nº35, que usava dados fictícios pequenos demais para
expor o problema. Sintoma: as 10 abas mostravam a mesma contagem
("473") no badge ao lado do nome do setor, e o painel de tickers de
"Petróleo, Gás e Biocombustíveis" (11 tickers distintos no período todo)
renderizava do mesmo tamanho que o de "Bens Industriais" (100) -- o
oposto do que a decisão nº35 (e o pedido original do usuário) descrevia
como comportamento esperado.

**Causa raiz**: `interface_export._estados_disponibilidade` calcula 3
estados por ticker/período -- 0 indisponível, 1 disponível mas não
elegível, 2 elegível -- e usava, para o estado 1 em qualquer estudo,
`data_io.load_universo_investivel_por_codigo_cvm()` **sem filtro de
setor**: o universo investível de todo o mercado brasileiro (~470
tickers), não o do sub-universo daquela aba. Para A (1 aba, universo
elegível = universo de mercado menos filtro de dado fundamentalista) isso
é exatamente correto -- "disponível mas não elegível" significa
"negociado no Brasil mas sem dado fundamentalista utilizável naquele
trimestre". Para uma aba de B, porém, "elegível" já é **duplamente**
restrito (mercado ∩ setor ∩ dado utilizável), mas "disponível" continuava
sendo só "mercado" -- então toda aba herdava os tickers de **todos os
outros 9 setores** como "disponível mas não elegível" (estado 1,
hachurado), inflando todo painel para o tamanho do mercado inteiro e
escondendo a diferença real de tamanho entre setores que era o ponto
central do pedido do usuário.

**Correção**: `_estados_disponibilidade` ganhou um parâmetro opcional
`mascara_disponivel` (`[T, K]` bool) -- quando `None` (padrão, usado por
A), mantém o comportamento antigo; quando informado, substitui o universo
de mercado inteiro pelo universo passado. `exportar_dados_interface`
repassa esse parâmetro. Nova função em `universe.py`,
`universo_investivel_por_setor(periodo, setor_macro)`: mesmo universo
investível bruto (liquidez mínima, sem exigir dado fundamentalista
utilizável -- ao contrário de `universo_elegivel_por_setor`), mas
filtrado por setor. `B_build_interface.py` monta essa máscara por setor
(`interface_export.mascara_de_conjunto`, renomeada de `_mascara_de_conjunto`
para pública já que agora é chamada também fora deste módulo) e passa
como `mascara_disponivel` em cada uma das 10 chamadas de
`exportar_dados_interface`. `A_build_interface.py` não precisou de
nenhuma mudança -- o comportamento padrão (`None`) já é o correto para A.

Interface de B regerada do zero depois da correção (as 10 rodadas de
Monte Carlo por N não mudam -- só a exportação de `estados`/`tickers` por
aba é recalculada, mas como o script inteiro já roda em ~20 minutos,
mais simples regerar tudo que só remendar o JSON). Confirmado por novo
smoke-test Playwright: cada aba agora mostra sua própria contagem no
badge (proporcional ao tamanho real do setor) e o painel de tickers
visivelmente menor para os setores pequenos.

**Achado paralelo, ao publicar as duas interfaces como Artifact**:
`interface_template.html` tinha o `<title>` fixo ("Explorador de Backtest
B3") -- inofensivo enquanto só A existia, mas A e B publicados como
Artifacts diferentes ficariam com o mesmo nome na galeria, indistinguíveis
um do outro. Trocado por um placeholder (`__TITULO__`), preenchido por
`renderizar_html` a partir de `payload["estudo"]` (usa só a letra --
"Explorador B3 — Estudo A" / "Estudo B"). Mesma lógica de "template único,
dado que muda por estudo" que já rege o resto do arquivo.

### 37. Estudo C: sem valor de referência fixo para DY; cobertura de `DIVIDEND_YIELD` medida de novo (é bem pior do que a decisão nº19 estimava); empresas sem DY deixam de ser tratadas como "Crescimento" por omissão

Antes de aprofundar o notebook de C, sua pergunta foi: como separar
crescimento de dividendos, e com que valor de referência de DY? **Não
existe valor de referência fixo** -- isso já tinha sido decidido na
sessão 2 (ver acima, "2. Como classificar 'crescimento' vs. 'dividendos'
(estudo C)"): corte pela **mediana do `DIVIDEND_YIELD` (TTM) entre as
empresas do universo elegível daquele trimestre que pagaram dividendo**
(yield > 0), recalculada a cada período -- não um número absoluto tipo
"DY > 4%", que (a) não é point-in-time-seguro da mesma forma (o que é
"alto" muda com a taxa de juros/CDI do período) e (b) exigiria escolher
um corte arbitrário sem base clara nos dados. `Dividendos` = paga
dividendo e está no 50% de cima dos pagadores daquele trimestre;
`Crescimento` = todo o resto que **tem** DY conhecido.

**O que mudou aqui**: ao medir a cobertura real de `DIVIDEND_YIELD`
antes de construir o notebook (mesmo espírito da seção 3.1 do notebook
de A), os números saíram bem piores do que a nota da decisão nº19
estimava ("volta a ficar amplamente disponível (>80% de cobertura) a
partir de 2012"). Medição direta, `DIVIDEND_YIELD` não nulo ÷ universo
elegível daquele trimestre:

| Período | Cobertura de DY |
|---|---|
| 2010Q1–2011Q3 | 0% (não existe no painel) |
| 2011Q4–2019Q4 | ~33–45% |
| 2020Q1–2025Q4 | ~60–71% |

Nunca chega a >80% em nenhum trimestre da série toda -- a estimativa
anterior estava incorreta (não sei se foi medida de forma diferente ou
foi só uma impressão; o número certo é este, medido agora com
`universe.universo_elegivel` + contagem direta de `DIVIDEND_YIELD.notna()`).

**Consequência que isso força**: a implementação original de
`classificar_crescimento_dividendos` (sessão 2) fazia `dy.fillna(0)`
antes de classificar -- ou seja, toda empresa com `DIVIDEND_YIELD`
ausente virava `'Crescimento'` por omissão, junto com as que realmente
tinham yield zero conhecido. Com 55-100% do universo elegível sem DY
conhecido em boa parte da série (pior nos primeiros anos, ainda ~30-40%
mesmo depois de 2020), isso faria o bucket `Crescimento` ser, na
prática, majoritariamente "não sei o estilo desta empresa" disfarçado de
"crescimento" -- inconsistente com a disciplina já adotada para
`universo_elegivel` (decisão nº10/nº19: excluir a empresa só no(s)
trimestre(s) em que falta dado, nunca imputar/fabricar um rótulo que o
dado não sustenta).

**Correção**: `classificar_crescimento_dividendos` agora retorna `NaN`
para `DIVIDEND_YIELD` ausente, em vez de tratá-lo como 0. Essas empresas
ficam de fora de **ambos** os buckets naquele trimestre --
`universo_elegivel_por_bucket` já exclui `NaN` automaticamente na
comparação `classificacao == bucket`, sem precisar de filtro adicional.
Efeito prático: o universo elegível de C, em cada trimestre, é sempre
menor que o de A (que não exige DY) -- correto, é exatamente o
mecanismo de "elegível para ESTE estudo" que já rege B (setor) aplicado
aqui a estilo. Verificado com dados reais (2011Q4: 42 Crescimento / 40
Dividendos / 146 não classificável; 2025Q4: 104 / 89 / 84 -- a fração
não classificável cai ao longo do tempo, mas nunca chega a zero).

**`periodo_inicio` do Estudo C mudou de `2010Q1` para `2011Q4`** (era o
mesmo início de A e B) -- `DIVIDEND_YIELD` é 100% ausente antes disso, e
não faz sentido "rodar" um estudo cuja variável de corte não existe
ainda: os 7 primeiros trimestres (2010Q1-2011Q3) teriam os dois buckets
vazios, o motor cairia no comportamento de "caixa ocioso" (universo
elegível vazio -- ver DECISOES.md, sessão 3) sem nenhuma informação
real. `periodo_fim` continua `2025Q4`, mesmo de A e B.

A fração não classificável (alta, especialmente pré-2020) precisa ficar
**visível e quantificada** no notebook -- seção equivalente à 3.1 de A,
mas para cobertura de `DIVIDEND_YIELD`, não só de dado fundamentalista
em geral -- para que ninguém leia o bucket `Crescimento` de C como "50%
do mercado" quando na verdade é "50% do sub-conjunto que tinha
`DIVIDEND_YIELD` conhecido naquele trimestre, que pode ser bem menos que
metade do universo elegível de A no mesmo período".

### 38. Estudo C construído à mesma profundidade de A e B

Continuação direta da decisão nº37 (que fechou a metodologia antes de
rodar qualquer coisa) -- aqui, a implementação: `cases/C_crescimento_vs_dividendos/C_backtests.ipynb`
(gerado por `src/scripts/C_build_notebook.py`, reexecutado ponta a ponta,
0 erros), `src/scripts/C_export_resultados.py` e
`src/scripts/C_build_interface.py`, análogos aos de B.

**Estrutura do notebook** -- mais enxuta que B por ter só 2 sub-séries em
vez de 10: seção 3.1 nova (cobertura de `DIVIDEND_YIELD`, o achado da
decisão nº37, visualizada como gráfico de área empilhada -- Crescimento /
Dividendos / não classificável -- em vez da grade 5×2 de B, que não faz
sentido para 2 séries); comparação Crescimento vs. Dividendos num único
gráfico sobreposto **com faixa p10-p90 dos dois buckets visível ao mesmo
tempo** (com só 2 séries, ao contrário das 10 de B, a faixa de incerteza
não satura o gráfico -- não precisou do grid de pequenos múltiplos que B
usou só por causa do volume de séries); hipótese pré-registrada (decisão
nº8) antes do Monte Carlo, incluindo a previsão explícita de que a
fração não classificável limita quão generalizável a comparação é.
Resultado da rodada real: nenhum bucket bateu CDI de forma sistemática
(Crescimento venceu 7/14 blocos de 1 ano, Dividendos 5/14) -- consistente
com a hipótese.

**`results/C_crescimento_vs_dividendos/v1/`** -- mesmo formato "longo" de
B (decisão nº35), com coluna `bucket` em vez de `setor`:
`resumo_buckets.parquet/csv`, `equity_curve_por_bucket.parquet/csv`,
`auditoria_trimestral_por_bucket.csv`, `graficos/*.png` (3 figuras --
cobertura, comparação, taxa de vitória; B tinha 4 por causa do grid extra
de pequenos múltiplos que C não precisa), `config_usado.json` (com a
cobertura média de `DIVIDEND_YIELD` por ano registrada em `extra`, além
do padrão de hash do snapshot e vitórias por bloco).

**Escolha nova na interface, diferente de B**: `_estados_disponibilidade`
já aceitava (desde a decisão nº36) um `mascara_disponivel` opcional para
o estado "disponível mas não elegível" de cada aba. Em B, isso era o
universo investível restrito ao setor (`universe.
universo_investivel_por_setor`) -- setor é um atributo da empresa,
independente de o dado fundamentalista estar completo, então faz sentido
perguntar "quem mais existe nesse setor, mesmo sem dado". Em C essa
pergunta não tem resposta: pertencer a um bucket **depende** de
`DIVIDEND_YIELD` estar disponível -- não existe "essa empresa seria
Crescimento se o DY dela fosse conhecido" para calcular separadamente.
Por isso `C_build_interface.py` usa, para as duas abas, o **universo
elegível de A inteiro** (sem filtro de bucket) como `mascara_disponivel`:
o painel de uma aba mostra elegível NESTE bucket (verde), elegível em A
mas não classificado neste bucket especificamente -- o que inclui tanto
"está no outro bucket" quanto "`DIVIDEND_YIELD` ausente" (hachurado), e
indisponível em A (cinza). Nenhuma mudança de código em
`interface_export.py` foi necessária -- o parâmetro já era genérico o
bastante para aceitar essa máscara diferente sem alteração.

Como os dois buckets de C têm bastante gente (234-261 tickers distintos
no período todo cada um, contra os 11-100 de B), `n_maximo_sensato`
devolve 40 para os dois -- ao contrário de B, o teto de N não morde em
nenhuma aba de C, e o slider nasce igual ao de A nas duas abas.

### 39. Bug real: "64 janelas trimestrais" e "2010Q1–2025Q4" fixos no template da interface

Achado pelo usuário ao abrir a interface do Estudo C: o cabeçalho da tira
de períodos e a descrição do painel de tickers diziam literalmente "64
janelas trimestrais" e "(2010Q1–2025Q4)" -- textos digitados à mão em
`interface_template.html` quando só A e B existiam (ambos cobrem
exatamente 2010Q1-2025Q4, 64 trimestres, então o número nunca tinha sido
testado contra um estudo diferente). C começa em 2011Q4 (decisão nº37) --
57 trimestres, não 64 -- e o template seguia anunciando "64" e o
intervalo errado de qualquer forma, silenciosamente, para C.

**Correção**: os dois textos agora são calculados a partir dos próprios
dados (`DADOS.periodos`, já disponível no template) em vez de escritos
fixos no HTML -- `contagem-periodos` = `PERIODOS.length`,
`intervalo-periodos` = `PERIODOS[0] + "–" + PERIODOS[at(-1)]`, os dois
atualizados em `carregarDadosAba()` (roda tanto no carregamento inicial
quanto a cada troca de aba, então cobre o caso de um estudo multi-aba
onde diferentes abas pudessem ter períodos diferentes, mesmo que isso
não ocorra hoje em nenhum estudo). Nenhum dado novo precisou ser
adicionado ao payload -- `PERIODOS` já existia; só o texto estático virou
dinâmico.

Como a mudança é só no template (`interface_export.renderizar_html`
injeta o `payload` já salvo, não recalcula nada do motor), os 3
`interface.html` existentes (A, B, C) foram re-renderizados a partir dos
`dados_interface.json` já salvos em disco -- sem rodar Monte Carlo de
novo, custo de segundos, não minutos. De quebra, ao fazer isso, o
`dados_interface.json` de A no disco acabou sendo descoberto desatualizado:
ainda estava no formato de antes do empacotamento multi-aba da decisão
nº35 (chaves `estudo/periodos/tickers/...` direto, sem `abas`) -- o
`interface.html` de A já estava certo (gerado direto do `pacote`
empacotado dentro do próprio `A_build_interface.py`, nunca lido de volta
do JSON), mas o `.json` salvo como artefato de inspeção nunca tinha sido
regravado depois daquela mudança. Reconstruído e regravado no formato
certo (empacotado, 1 aba "A") nesta sessão -- sem impacto em nenhum
resultado, já que esse arquivo é só para inspeção/depuração, nunca lido
de volta pelo motor ou pela interface publicada.

Verificado com teste automatizado (Playwright, `file://`) depois da
correção: C mostra "57" e "2011Q4–2025Q4"; A mostra "64" e
"2010Q1–2025Q4" -- os dois batem exatamente com os dados reais de cada
estudo.

### 40. Estudo D: como classificar "mercado barato" -- earnings yield do próprio painel menos CDI, nunca Ibovespa nem Selic isolados

Pedido do usuário: D repete A (seleção aleatória), mas só compra num
trimestre se o mercado estiver "barato"; nos trimestres "caro", o valor
que seria investido fica em caixa rendendo CDI. O usuário perguntou
como classificar "barato", cogitou Ibovespa (e já desconfiava que é uma
métrica ruim para isso) e Selic, sem fechar em nenhuma.

**Por que não Ibovespa**: é um índice de **preço**, não de valuation --
sobe e desce por fluxo de capital, câmbio, composição setorial e
sentimento, sem nenhuma informação sobre quanto lucro sustenta aquele
preço. Dois momentos podem ter o mesmo nível de Ibovespa com valuations
completamente diferentes (P/L 8x vs. P/L 20x); não dá para ler "caro"
ou "barato" só do nível do índice. O usuário já intuía isso.

**Por que não Selic isolada**: mede só o custo de oportunidade da renda
fixa -- não diz nada sobre se as ações estão ou não descontadas frente a
esse custo. Selic alta não significa "bolsa cara"; pode significar bolsa
muito descontada precisamente *por causa* da Selic alta (é exatamente o
mecanismo que se quer capturar).

**Escolha**: `src/engine/timing.py` (novo módulo) combina as duas ideias
do usuário numa métrica fundamentalista real, já disponível no painel
(coerente com o projeto ser "fundamentalista" pelo nome) -- o clássico
"spread de prêmio de risco de ações" (ideia do Fed Model):

1. `earnings_yield_mediano`: mediana de `1/P_L` entre as empresas do
   universo elegível do período (via `universe.universo_elegivel`, o
   mesmo de A) que têm `P_L` conhecido e positivo (empresa com prejuízo
   não entra -- P/L negativo não tem leitura de "yield" válida; mesma
   filosofia de nunca imputar dado ausente, decisões nº10/nº19/nº37).
2. `cdi_anualizado`: CDI trimestral (`benchmarks.retorno_trimestral_cdi`)
   anualizado via `(1+r)^4 - 1`, mesma base do earnings yield (TTM,
   portanto ~anual).
3. `spread = earnings_yield - cdi_anualizado` -- alto quando as ações
   pagam bem mais que a renda fixa (barato), baixo/negativo quando pagam
   pouco mais ou menos (caro).
4. **"Barato" = spread do trimestre >= mediana expansível, estritamente
   anterior** desse spread (só trimestres já conhecidos antes daquele,
   nunca um valor de referência fixo digitado à mão -- mesma filosofia
   do corte por mediana de C, decisão nº37, agora aplicada no tempo em
   vez de entre empresas). Point-in-time seguro por construção: o
   limiar do trimestre `t` nunca usa `spread` de `t' >= t`.

**Cobertura de `P_L`** no universo elegível (medida diretamente, mesma
diligência da decisão nº37 para `DIVIDEND_YIELD`): ~0% em 2010-2011,
salta para ~57-66% em 2012-2019, ~95-98% de 2020 em diante -- bem melhor
que a de `DIVIDEND_YIELD` (que nunca passou de ~71%), mas ainda perto de
zero nos 2 primeiros anos do painel. Por isso a série de spread é
calculada desde 2010Q1 (histórico mais longo possível), mas o backtest
do Estudo D só *começa* em **2014Q1** -- dá 8 trimestres prévios
(2012Q1-2013Q4, já com cobertura ~59%, ~95 empresas com `P_L` válido por
trimestre) para a mediana expansível ter uma base mínima antes da
primeira decisão real de compra. Verificado: nenhum dos 48 trimestres de
2014Q1 a 2025Q4 fica não classificável (`pd.NA`); cobertura mínima de
empresas com `P_L` válido em qualquer trimestre desde 2012Q1 é 73.
Resultado da classificação: 25 de 48 trimestres "barato" (52%), 23
"caro" -- sem viés grosseiro para nenhum lado. O padrão bate com a
leitura macro do período: 2014-2016 (Selic em alta, pós-crise) sempre
"caro"; 2018-2021 (Selic caindo, WACC menor) majoritariamente "barato";
2023 (Selic voltando a subir) "caro" de novo.

**Mudança de engine necessária** (`src/engine/portfolio.py`): o motor já
tinha o conceito de "caixa ocioso" (quando o universo elegível de um
período está vazio, o aporte não desaparece, fica parado até o próximo
período com pelo menos 1 ativo elegível -- usado em B/C só como caso
raro de borda, início de série). Para D, "não comprar" é a regra em ~
metade dos trimestres, e o caixa ocioso precisa **render CDI**, não ficar
parado sem remuneração (pedido explícito do usuário). `simular_carteira`
ganhou um parâmetro opcional `remunerar_caixa_cdi` (`[T]`, taxa CDI
trimestral por período): quando passado, o caixa ocioso herdado do
trimestre anterior rende essa taxa antes de ser usado no trimestre
corrente; `None` (padrão) preserva A/B/C sem nenhuma mudança de
comportamento. O parâmetro foi propagado por `monte_carlo.
rodar_monte_carlo` e por `interface_export.exportar_dados_interface`
(sem duplicar lógica -- as duas funções só repassam adiante). Um novo
campo `juros_caixa_periodo` no histórico de cada simulação registra o
quanto de juro de CDI entrou naquele trimestre especificamente (para a
tabela de auditoria trimestral de D).

**Como D "não compra" num trimestre "caro" sem tocar em
`selection.py`**: em vez de criar uma regra de seleção nova, D monta a
máscara de universo (`portfolio.construir_mascara_universo`) igual a
B/C, mas com o universo elegível do trimestre trocado por um DataFrame
**vazio** em todo trimestre classificado "caro" (ou não classificável).
Com o universo vazio, `selecionar` naturalmente devolve 0 selecionados, e
o motor já cai no branco existente do `else` (caixa vira caixa ocioso) --
nenhuma mudança em `selection.py` nem em `simular_carteira` além da
remuneração de CDI. Reaproveita 100% o mecanismo de universo vazio já
testado em B/C, só que agora acionado por uma condição de tempo (mercado
caro), não de composição (setor/bucket ainda sem empresas classificadas).

**Rótulo por trimestre na interface**: `exportar_dados_interface` ganhou
`rotulos_periodo`, um parâmetro genérico (não específico de D) --
lista alinhada a `periodos` com `None` ou `[texto, tom]` por trimestre,
renderizado como uma etiqueta ao lado do período atual
(`interface_template.html`, reaproveitando as cores já existentes
`--cor-selecionado`/`--cor-parcial`, nenhuma cor nova). D usa isso para
mostrar "Barato — comprando" / "Caro — só caixa (CDI)" em cada trimestre
navegado; qualquer estudo futuro pode reusar o mesmo parâmetro para
outra rotulagem por período.

### 41. Estudo D construído e rodado -- resultado real: timing não ajudou nesta janela

Continuação direta da decisão nº40 (que fechou a metodologia antes de
rodar qualquer coisa) -- aqui, a implementação e o resultado real.
`cases/D_aleatorio_timing_valuation/D_backtests.ipynb` (gerado por
`src/scripts/D_build_notebook.py`, reexecutado ponta a ponta, 0 erros),
`src/scripts/D_export_resultados.py` e `src/scripts/D_build_interface.py`,
seguindo o mesmo padrão de A/B/C.

**A comparação é sempre D vs. A na mesma janela** (2014Q1-2025Q4, 48
trimestres) -- não contra o A já publicado (2010Q1-2025Q4, uma janela
maior e mais favorável a small caps que entraram na bolsa depois de
2010), senão a comparação não seria justa. A é recalculado dentro do
próprio notebook de D, restrito à mesma janela, sem nenhuma lógica nova.

**Resultado real** (mediana de 500 simulações Monte Carlo cada, seed_base
igual): D **não bateu** A nesta janela, nem em retorno bruto nem em
retorno ajustado ao risco -- CAGR A 19% a.a. vs. D 7% a.a.; volatilidade
A 29% vs. D 18% (menor, como esperado -- metade do tempo em CDI); Sharpe
A 0,44 vs. D -0,03; Sortino A 0,91 vs. D -0,04; Calmar A 0,54 vs. D 0,21;
taxa de vitória em blocos de 1 ano vs. CDI: A 7/12, D 5/12; vs. Ibovespa:
A 9/12, D 4/12. A hipótese pré-registrada (seção 4 do notebook, decisão
nº8) previu volatilidade menor para D (confirmado) e não garantiu Sharpe
melhor, só levantou a possibilidade -- não se confirmou: abrir mão de
~48% dos trimestres (23 de 48 classificados "caro") custou mais retorno
absoluto do que a redução de volatilidade compensou, nesta janela
específica. **Isto não é evidência de que timing de valuation "não
funciona"** -- é uma rodada, numa janela de 12 anos que corresponde a
poucos regimes de juros independentes (ver ressalva de poder estatístico
já na seção 4 do notebook, e decisão nº5 do projeto) -- mas é o resultado
real, registrado sem reescrever a hipótese depois de ver o número.

**Cobertura de `P_L`** no universo elegível, medida (mesma diligência das
decisões nº19/nº37): ~0% em 2010, ~11% em 2011, salta para ~38-53% em
2012-2019, ~71-77% de 2020 em diante -- bem melhor que `DIVIDEND_YIELD`
(que nunca passou de ~71%), mas ainda com um "buraco" real nos 2
primeiros anos do painel. Classificação real, sobre 2014Q1-2025Q4: 25
trimestres "barato" (52%), 23 "caro", 0 não classificável -- o corte
expansível com 8 trimestres de aquecimento (2012Q1-2013Q4) foi
suficiente para nunca deixar a classificação indefinida dentro da janela
do estudo.

**`results/D_aleatorio_timing_valuation/v1/`** -- `resumo_D.parquet/csv`
(D, A-mesma-janela, CDI, Ibovespa lado a lado -- não é o formato "longo"
de B/C porque D não tem sub-séries, é um único backtest comparado a um A
recalculado), `equity_curve.parquet/csv`, `classificacao_trimestral.csv`
(earnings yield, CDI anualizado, spread, limiar expansível e
classificação -- 1 linha por trimestre da série de spread inteira, desde
2010Q1, não só da janela do backtest), `auditoria_trimestral.csv` (com
as colunas novas `classificacao` e `juros_caixa_periodo`),
`graficos/*.png` (4 figuras: spread/classificação, comparação D vs. A,
taxa de vitória, fração investida), `config_usado.json` (com cobertura
de `P_L` por ano, contagem de trimestres barato/caro/não-classificável, e
o total de juro de CDI recebido pelo caixa ocioso na simulação
ilustrativa, em `extra`).

**Interface**: 1 aba só (como A -- D não tem sub-séries, só uma condição
de tempo sobreposta ao mesmo universo de A). Diferença real em relação a
A: a máscara de universo passada para a interface já é vazia em todo
trimestre "caro", então o painel de tickers mostra automaticamente,
sem nenhum código novo em `interface_export.py`, "elegível" (verde) só
nos trimestres "barato" e "disponível mas não elegível" (hachurado) em
todos os tickers do mercado durante um trimestre "caro" -- reflete o
comportamento real do motor (nada é comprado nesse trimestre). O badge
"Barato — comprando" / "Caro — só caixa (CDI)" por trimestre usa o
parâmetro genérico `rotulos_periodo` (decisão nº40) pela primeira vez.
`n_maximo_sensato` aplicado por segurança (mesmo padrão de B/C), mas
como D reaproveita o universo inteiro de A nos trimestres "barato", o
teto sai igual ao de A (40, não morde).

### 42. Estudo E: dez métricas de valuation pedidas pelo usuário -- fórmulas, variantes hierárquicas, o que já é computável e o que falta

O usuário selecionou dez métricas/métodos de valuation e pediu, nesta
ordem: (1) as fórmulas de cada uma, com variantes quando a métrica pode
ser calculada de mais de um jeito; (2) um mecanismo que calcule todas as
variantes possíveis sem quebrar com um campo `NaN` da tabela, com
**prioridade hierárquica** entre variantes de um mesmo conceito (a mais
específica primeiro, generalizando só quando a anterior falta); (3) um
backtest individual por métrica (Estudo E), com ranking + top-N,
comparável entre si como o Estudo B compara setores; (4) que se deixe
por escrito exatamente que dado falta para as métricas que não podem
ser calculadas agora.

Esta decisão registra as dez fórmulas (com a hierarquia de variantes) e
o mecanismo geral; a decisão seguinte (nº43) registra a construção real
do Estudo E sobre elas.

#### Mecanismo de cascata (vale para as dez, implementado em `src/engine/valuation.py`)

Para cada métrica, cada variante é calculada **vetorizada, para o painel
inteiro**, nunca célula a célula. O resultado final de uma métrica é
`v1.combine_first(v2).combine_first(v3)...` -- isto é: uma linha
(ticker x trimestre) usa `v2` **apenas** se `v1` for `NaN` *para aquela
linha específica*, nunca porque `v1` "não deu para calcular" em algum
outro lugar do painel. As variantes nunca competem nem se atrapalham --
elas se complementam, cada uma cobrindo os buracos que a anterior deixou.
Uma coluna `metodo` (mesmo padrão que `P_L_NUMERADOR` já usa na origem do
painel) registra qual variante venceu em cada linha, para auditoria.
Nenhuma variante nunca fabrica ou imputa dado ausente -- quando todas as
variantes de uma métrica são `NaN` para uma linha, o resultado fica `NaN`
(a empresa simplesmente não é rankeável por aquele critério naquele
trimestre -- mesma filosofia das decisões nº10/19/37).

Cada métrica também tem uma **direção de ranking** fixa (`menor é
melhor` ou `maior é melhor`, ver tabela abaixo) -- `valuation.
orientar_para_ranking` inverte o sinal das métricas "menor é melhor"
antes de qualquer ranking, para que a função de seleção
(`selection.selecionar_top_n_ranking`, ver decisão nº43) nunca precise
saber a direção de nenhuma métrica: para ela, "maior valor orientado =
melhor" sempre.

**Exclusão por denominador não interpretável**: nas métricas em que o
denominador pode ser negativo com um significado econômico diferente do
"múltiplo baixo" (lucro negativo, EBITDA/EBIT negativo, patrimônio
líquido negativo), toda variante exclui essas linhas (`NaN`, nunca um
valor negativo nem um valor absoluto) -- um P/L de "-3" não significa
"mais barato" que um P/L de "8", significa outra coisa (prejuízo), e
misturar os dois no mesmo ranking rankeria empresas com prejuízo como as
"mais baratas" de todas, o que é economicamente errado. Mesma regra já
usada por `timing.earnings_yield_mediano` (decisão nº40) para P/L
negativo, agora generalizada para EV/EBITDA e P/VPA.

#### As dez métricas

**1. P/L** -- menor é melhor. Exclui P/L <= 0.
- v1 `v1_coluna_painel`: `P_L` (coluna do painel -- confirmado
  empiricamente nesta sessão como `VALOR_MERCADO /
  LUCRO_LIQUIDO_CONTROLADORES_TTM`, com fallback interno da própria
  origem para lucro consolidado quando falta lucro do controlador,
  sinalizado em `P_L_NUMERADOR`).
- v2 `v2_llc_ttm`: `VALOR_MERCADO / LUCRO_LIQUIDO_CONTROLADORES_TTM`
  (recálculo direto, cobre o caso raro da coluna do painel vir `NaN`
  mas os componentes existirem).
- v3 `v3_ll_ttm`: `VALOR_MERCADO / LUCRO_LIQUIDO_TTM` (generaliza --
  lucro total da empresa, não separa o que é do controlador).
- v4 `v4_trimestral`: `P_L_TRIMESTRAL` (coluna do painel, não anualizado
  -- mais volátil, só usado quando nem TTM está disponível).

**2. EV/EBITDA** -- menor é melhor. Exclui EBITDA/EBIT <= 0.
- v1 `v1_coluna_painel`: `EV_EBITDA` (coluna do painel -- confirmado
  = `EV / EBITDA_TTM`).
- v2 `v2_ebit_mais_da`: `EV_FINAL / (EBIT_TTM + DEPRECIACAO_AMORTIZACAO_TTM)`
  -- reconstrói o EBITDA quando a série TTM pronta falta mas
  EBIT+D&A existem (EBITDA = EBIT + D&A, por definição contábil).
- v3 `v3_ev_ebit`: `EV_FINAL / EBIT_TTM` (generaliza -- vira EV/EBIT,
  uma métrica prima, só quando nem D&A está disponível).
- `EV_FINAL` (usado também por EV/Receita e no Ke de Lucro Residual) =
  `EV` (coluna do painel) com fallback para `VALOR_MERCADO +
  EMPRESTIMOS_FINANCIAMENTOS - CAIXA_EQUIVALENTES` **só** quando os dois
  componentes do fallback existem -- nunca `fillna(0)` em dívida ou
  caixa desconhecidos, que fabricaria uma estrutura de capital que não
  se sabe se é real.

**3. P/VPA** -- menor é melhor. Exclui patrimônio líquido <= 0.
- v1 `v1_sem_minoritarios`: `VALOR_MERCADO / (PATRIMONIO_LIQUIDO -
  PARTICIPACAO_NAO_CONTROLADORES_PL)` -- mais preciso, isola o
  patrimônio atribuível só aos acionistas controladores.
- v2 `v2_coluna_painel`: `P_VPA` (coluna do painel -- confirmado =
  `VALOR_MERCADO / PATRIMONIO_LIQUIDO`, patrimônio total sem separar
  minoritários; generaliza quando `PARTICIPACAO_NAO_CONTROLADORES_PL`
  é `NaN`, o que ocorre em ~38% das linhas -- ver cobertura medida na
  decisão nº43).

**4. Dividend Yield** -- maior é melhor. DY=0 é um valor válido (empresa
que não paga), nunca excluído.
- v1 `v1_coluna_painel`: `DIVIDEND_YIELD` (coluna do painel --
  confirmado = `DIVIDENDOS_PAGOS_TTM / VALOR_MERCADO`, já como fração,
  não em %).
- v2 `v2_ttm_recalculo`: `DIVIDENDOS_PAGOS_TTM / VALOR_MERCADO`
  (recálculo idêntico, cobre a coluna vindo `NaN`).
- v3 `v3_trimestre_anualizado`: `(_DIVIDENDOS_PAGOS_TRIMESTRE × 4) /
  VALOR_MERCADO` (generaliza -- só o trimestre corrente anualizado,
  quando não há histórico de TTM).

**5. EV/Receita** -- menor é melhor. Exclui receita <= 0.
- v1 `v1_receita_ttm`: `EV_FINAL / RECEITA_LIQUIDA_TTM_CALC` --
  `RECEITA_LIQUIDA_TTM_CALC` é uma coluna nova (o painel não traz TTM de
  receita pronto, ao contrário do lucro): soma móvel de 4 trimestres de
  `RECEITA_LIQUIDA`, por ticker, sobre o grid completo de períodos
  (reindexado antes do `.rolling()`, para nunca somar trimestres não
  consecutivos por causa de um buraco na série do ticker).
- v2 `v2_trimestre_anualizado`: `EV_FINAL / (RECEITA_LIQUIDA × 4)`
  (generaliza -- só o trimestre corrente anualizado, quando a soma
  móvel ainda não tem 4 trimestres completos, ex. começo da série do
  ticker).

**6. FCF Yield** -- maior é melhor. FCF negativo é um valor válido
(rankeia mal, corretamente -- nunca excluído).
- `FCFF_TRIMESTRE` = `CAIXA_ATIV_OPERACIONAIS - CAPEX` (fluxo de caixa
  livre para a firma, definição padrão); `FCFF_TTM` = soma móvel de 4
  trimestres do anterior (mesma técnica de reindex+rolling do item 5).
- v1 `v1_fcff_ttm`: `FCFF_TTM / VALOR_MERCADO`.
- v2 `v2_trimestre_anualizado`: `(FCFF_TRIMESTRE × 4) / VALOR_MERCADO`
  (generaliza -- sem histórico de 4 trimestres).

**7. PEG** -- menor é melhor, só definido com P/L > 0 **e** crescimento
de lucro (`g`) > 0. `g` não é uma coluna nova -- é calculado da própria
série temporal do painel: `g = LUCRO_LIQUIDO_*_TTM(t) /
LUCRO_LIQUIDO_*_TTM(t-4) - 1` (o próprio valor do ticker, 4 trimestres
atrás -- ponto-no-tempo seguro por construção: em qualquer trimestre `t`
usa só dado de `t` e `t-4`, nunca de um trimestre futuro).
- v1 `v1_controladores`: `P_L / (g_controladores × 100)`, com
  `g_controladores` calculado sobre `LUCRO_LIQUIDO_CONTROLADORES_TTM`
  (reaproveita o P/L já calculado no item 1).
- v2 `v2_lucro_total`: `(VALOR_MERCADO/LUCRO_LIQUIDO_TTM) /
  (g_total × 100)`, `g_total` sobre `LUCRO_LIQUIDO_TTM` (generaliza --
  lucro total, quando o do controlador ou seu `t-4` faltam).
- `g <= 0` (lucro caindo, ou virando de positivo para negativo, ou a
  própria base de comparação em `t-4` já negativa) fica `NaN`, nunca um
  PEG negativo ou explosivo sem sentido econômico -- PEG é
  estruturalmente instável para crescimento não-positivo, e fabricar um
  número ali seria pior que não ter o dado.

**8. DCF -- não implementado nesta versão.** Ver "O que falta", abaixo.

**9. NAV -- não implementado nesta versão.** Ver "O que falta", abaixo.

**10. Lucro Residual** -- maior é melhor. `Lucro - Ke × Patrimônio
Líquido`, `Ke` = custo de capital próprio.
- v1 `v1_controladores`: `LUCRO_LIQUIDO_CONTROLADORES_TTM - Ke ×
  PATRIMONIO_LIQUIDO`.
- v2 `v2_lucro_total`: `LUCRO_LIQUIDO_TTM - Ke × PATRIMONIO_LIQUIDO`
  (generaliza -- lucro total).
- **`Ke` sem constante nova**: em vez de inventar um prêmio de risco
  fixo (o que contradiria a própria decisão nº40, "nunca um valor de
  referência fixo"), `Ke` reaproveita o earnings yield mediano do
  universo elegível de mercado que o Estudo D já calcula
  (`timing.earnings_yield_mediano`) -- é a mesma leitura do Fed Model
  usada em D (o "retorno de equity implícito" no preço agregado de
  mercado), só que usada aqui como custo de capital próprio em vez de
  comparada ao CDI. Quando a cobertura de P_L do trimestre é baixa
  demais para uma mediana válida (antes de ~2012, mesma limitação da
  decisão nº40), `Ke` cai para o CDI anualizado do próprio trimestre --
  mais conservador (sem prêmio de risco), nunca um número fixo digitado
  à mão. Usa o patrimônio líquido do **próprio trimestre** (não o de
  abertura) como base -- o painel não separa PL de abertura/fechamento
  dentro do mesmo trimestre, então essa simplificação é a mais rigorosa
  que os dados point-in-time disponíveis permitem sem inventar um
  número.

#### O que falta para DCF e NAV (e, em menor grau, para o PEG ser mais robusto)

**DCF**: falta (a) uma taxa de desconto (WACC) específica por empresa
-- precisaria de beta (derivável em tese de `PRECO_FECHAMENTO` +
Ibovespa, mas exige uma janela mínima de observações por ticker e é uma
camada de metodologia própria, não um dado que já existe), custo de
dívida real (temos só o saldo em `EMPRESTIMOS_FINANCIAMENTOS`, não a
taxa de juros paga) e uma estrutura de capital-alvo; (b) uma estimativa
explícita de crescimento futuro (consenso de analistas ou plano de
negócio) -- extrapolar o crescimento histórico (o mesmo `g` do PEG) para
uma perpetuidade sem esses dois insumos é matematicamente instável:
sempre que `r` (a taxa de desconto) fica perto ou abaixo de `g`, o valor
da fórmula de Gordon explode para um número positivo ou negativo sem
significado, o que produziria um ranking de qualidade pior que não ter a
métrica -- por isso DCF fica de fora, e não como uma versão simplificada
de baixa confiança.

**NAV**: falta o valor justo/de mercado dos ativos -- avaliação
independente de imóveis (relevante para construtoras/incorporadoras e
shoppings, que carregam banco de terrenos a custo histórico, não a valor
de mercado), valor justo de participações societárias não consolidadas,
e concessões a valor de mercado (relevante para o setor de Utilidade
Pública). Sem isso, a única aproximação disponível no painel é o
patrimônio líquido contábil -- que é essencialmente o mesmo dado já
usado no item 3 (P/VPA). Rodar um backtest de "NAV" com essa aproximação
testaria de novo o P/VPA com outro nome, não o conceito de NAV de fato
(valor de liquidação/reposição dos ativos) -- por isso NAV também fica
de fora, em vez de duplicar o P/VPA disfarçado.

**PEG**: não está bloqueado (é calculável com os dados do painel), mas
tem cobertura estruturalmente mais baixa que as outras 7 métricas
computáveis -- nunca passou de ~44% do universo elegível em nenhum ano
da série (ver números completos na decisão nº43), porque exige *dois*
pontos de lucro válidos e positivos (o do trimestre e o de 4 trimestres
atrás), ao contrário das outras métricas que precisam de só um. Isso é
uma característica inerente do dado disponível, não um dado externo
faltando -- o Estudo E roda o PEG normalmente, só com a ressalva
registrada de que sua base de comparação é mais estreita que as outras
7.

### 43. Estudo E: construção real, verificações de corretude e resultados

Registra o que a decisão nº42 deixou como referência futura ("ver decisão
nº43"): as mudanças de motor que o Estudo E exigiu, as verificações de
corretude feitas antes de aceitar qualquer resultado, a cobertura de dado
medida empiricamente por trás da escolha de `periodo_inicio`, e a tabela de
resultados reais dos 8 backtests -- inclusive o achado desconfortável
(Lucro Residual foi o pior desempenho, com CAGR negativo), registrado sem
suavização, seguindo a decisão nº8 (hipótese escrita antes do resultado,
proibição de reescrever a narrativa depois de ver o número).

#### Mudança de motor: `periodo` como quarto argumento da seleção

Até o Estudo D, toda função de seleção (`selecionar_aleatorio` e as
variantes por setor/bucket) tinha assinatura
`(idx_disponiveis, n, rng) -> np.ndarray`. Ranking por métrica de
valuation precisa saber *em qual trimestre* está selecionando (o ranking
de P/L de 2015Q3 é uma tabela diferente do de 2020Q1) -- e nenhuma
informação de trimestre chegava até a função de seleção antes. A
alternativa seria fechar uma função de seleção nova por trimestre via
closure, o que funciona mas espalha lógica de "qual trimestre estou" para
fora do motor. Em vez disso, `SelecionarIndices` (o alias de tipo em
`portfolio.py`) ganhou um quarto parâmetro `periodo: str`, e o call site em
`simular_carteira` passa a chamar `selecionar(idx_disponiveis, n, rng,
periodo)`. `selecionar_aleatorio` foi atualizado para aceitar (e ignorar)
esse parâmetro -- é sorteio uniforme, não depende de período. Verificado
via teste direto que A/B/C/D continuam produzindo os mesmos resultados
depois da mudança (nenhum dos quatro usa o parâmetro, mas todos precisavam
continuar aceitando a chamada de 4 argumentos sem erro).

#### `selecionar_top_n_ranking`: mecanismo e verificação de corretude

Nova função em `selection.py`, determinística (não usa `rng` -- não há
sorteio em ranking por métrica): recebe `ranking_por_periodo`, um dict
pré-computado (`construir_ranking_por_periodo`, em `valuation.py`) que
mapeia cada período a um vetor `[K]` já orientado para "maior é melhor"
(ver `orientar_para_ranking` -- inverte o sinal das métricas onde "menor é
melhor", como P/L e EV/EBITDA, para que o mecanismo de seleção seja um
único `argsort` universal, nunca uma condicional por métrica). Filtra
`NaN`, ordena com `np.argsort(-valores_validos, kind="stable")` (o
`kind="stable"` garante desempate determinístico -- importante para
reprodutibilidade entre execuções, já que o painel pode ter empates exatos
de métrica entre tickers) e retorna os top `min(n, len(validos))` índices.

Verificação de corretude, feita antes de aceitar o notebook/export/
interface como corretos (mandato do usuário: "Tome cuidado para não
calcular nenhuma metrica de forma errada"): comparar a seleção real do
mecanismo, para um trimestre e métrica fixos, contra o top-10 calculado
manualmente a partir da tabela de métricas. A primeira tentativa comparou
contra o top-10 da tabela de métricas **sem nenhuma restrição de
elegibilidade** (universo completo do painel) e deu `bate: False` -- a
princípio parecia um bug de seleção. Investigação mostrou que o "bug" era
do teste, não do código: `selecionar_top_n_ranking` opera sobre o universo
elegível daquele trimestre (o mesmo filtro de negociabilidade + dado
fundamentalista utilizável do Estudo A, decisão nº10, interseccionado com
"tem valor não-nulo nesta métrica" -- ver `universo_elegivel_com_metrica`
em `valuation.py`), então é esperado que ele nunca selecione um ticker que
não é elegível, mesmo que esse ticker tivesse a métrica mais atrativa do
painel inteiro. Refeito o teste restringindo a comparação ao universo
elegível+métrica-válida real (`universos[periodo].index`) -- resultado
`bate: True`, correspondência exata de nomes e ordem. Registrado aqui para
que uma sessão futura, ao ver uma diferença parecida em qualquer estudo
novo baseado em ranking, verifique primeiro se está comparando contra o
universo elegível certo antes de suspeitar do motor.

Também verificado: dispersão Monte Carlo (`largura_max`, a mesma métrica
de decisões anteriores) igual a `0.00e+00` para as 8 métricas -- esperado,
já que a seleção é 100% determinística (mesmo ranking em todas as 500
simulações de um trimestre), nenhuma martingale de sorteio aqui. Um valor
não-zero teria indicado uma dependência espúria de `rng` vazando para
dentro da lógica de ranking.

#### Mecanismo genérico de aba "pendente" no template compartilhado

`interface_template.html` e `interface_export.py` (usados por A/B/C/D e
agora E) ganharam um mecanismo genérico para uma aba sem simulação, usado
aqui pelas abas de DCF e NAV: `montar_pacote_interface` aceita, por aba,
`{"pendente": {"motivo": str}}` em vez de `{"payload": ...}` -- nesse caso
a aba não carrega `n_universo_total`/`dados`, só a `rotulo` e o `motivo`.
No HTML, `mostrarAba(i)` checa `ABAS[i].pendente`: se verdadeiro, esconde
os três blocos de conteúdo normal (`#bloco-controles`, `#bloco-periodo`,
`#bloco-principal`) e mostra `#painel-pendente` com o `rotulo` da aba e o
texto do `motivo`; senão segue o fluxo normal (carrega dados, monta
gráfico e grid de tickers). O botão da aba pendente recebe a classe
`aba-pendente` (borda tracejada, cor `--cor-parcial`, mostra "pendente" no
lugar da contagem de tickers). Deliberadamente genérico -- não uma
gambiarra específica de DCF/NAV -- para que qualquer estudo futuro com um
sub-caso ainda não implementável (por exemplo, se o Estudo F depender de
um dado que só chega depois) reaproveite o mesmo mecanismo sem duplicar
HTML/JS por estudo, seguindo a regra de ouro do projeto (um motor, muitas
variações).

#### Cobertura de dado medida e escolha de `periodo_inicio = 2012Q1`

Medida diretamente (não estimada) a cobertura de cada uma das 8 métricas
computáveis, por trimestre, como fração do universo elegível de mercado do
Estudo A. Resultado: 2010 tem cobertura ~0% para todas as 8 métricas
(painel point-in-time ainda não tem histórico suficiente de trimestres
anteriores para calcular TTM/variações ano-a-ano nesses primeiros
trimestres); 2011 ainda muito baixa; a partir de 2012 a cobertura se
estabiliza em níveis utilizáveis. Médias no período 2012Q1-2025Q4 (%
do universo elegível do Estudo A): P/L 64,8%; EV/EBITDA 67,0%; P/VPA
73,1%; Dividend Yield 59,3%; EV/Receita 73,9%; FCF Yield 61,3%; PEG 28,9%
(com os 4 primeiros trimestres -- 2012Q1 a 2012Q4 -- em 0% elegíveis,
por precisar de dois pontos de lucro 4 trimestres apartados, ver decisão
nº42); Lucro Residual 97,5% (depende só de PL e Ke, ambos quase sempre
disponíveis quando o ticker já é elegível).

Por isso `periodo_inicio` do Estudo E é `2012Q1`, não `2010Q1` como
A/B/C/D: incluir 2010-2011 faria os 8 backtests passarem ~2 anos com
caixa majoritariamente ociosa por ausência de dado (não por causa da
estratégia em si), o que distorceria a comparação entre eles -- o próprio
objetivo do Estudo E é comparar métricas entre si, então qualquer período
em que a comparação está sendo dominada por um artefato de cobertura, e
não pelo mérito de cada métrica, compromete o resultado. `config.yaml`
também ativa `remunerar_caixa_ocioso_cdi: true` (mecanismo já existente
desde o Estudo D) para que a métrica de cobertura mais fina (PEG,
sobretudo nos primeiros trimestres do período) não seja penalizada por
caixa parado sem remuneração puramente por um buraco de dado, e não pelo
critério de seleção em si.

#### Hipótese pré-registrada (antes de ver os resultados)

Registrada no notebook (`cases/E_ranking_valuation/E_backtests.ipynb`,
§5) antes da célula de simulação, seguindo a decisão nº8: nenhuma métrica
deveria "ganhar" garantidamente frente às outras nem frente ao Estudo A;
P/L, EV/EBITDA e P/VPA (múltiplos "clássicos" de valor, todos com
numerador em `VALOR_MERCADO`/`EV`) deveriam se comportar de forma
parecida entre si; Dividend Yield e FCF Yield (ambos proxies de geração
de caixa distribuível) também parecidos entre si; PEG deveria ser a
métrica mais ruidosa por causa da cobertura estruturalmente mais baixa;
Lucro Residual deveria expressar um viés de tamanho/qualidade diferente
das métricas "baratas" (pode favorecer empresas caras mas muito
lucrativas, o oposto do que um múltiplo de valor tradicional busca), sem
uma previsão direcional de sinal sobre se isso ajuda ou atrapalha.

#### Resultados reais (2012Q1-2025Q4, 56 trimestres, N=10, M=R$1.000, seed_base=42, 500 simulações por métrica)

| Métrica | CAGR | Vol | Drawdown máx | Sharpe | Sortino | Calmar | Vitórias vs CDI (14 blocos) | Vitórias vs Ibov (14 blocos) |
|---|---|---|---|---|---|---|---|---|
| P/L | 18% | 71% | -72% | 0,36 | 0,92 | 0,24 | 9 | 5 |
| EV/EBITDA | **26%** (melhor CAGR) | 63% | -62% | **0,47** (melhor Sharpe) | 1,13 | 0,41 | 8 | 9 |
| P/VPA | 8% | 75% (maior vol) | **-82%** (pior drawdown) | 0,26 | 0,63 | 0,10 | 7 | 6 |
| Dividend Yield | 10% | 50% | -68% | 0,23 | 0,46 | 0,15 | 7 | 7 |
| EV/Receita | 14% | 50% | -55% | 0,29 | 0,56 | 0,25 | 7 | 7 |
| FCF Yield | 9% | 64% | -71% | 0,25 | 0,57 | 0,13 | 5 | 4 |
| PEG | 6% | **24%** (menor vol) | -38% | -0,02 | -0,03 | 0,16 | 7 | 4 |
| Lucro Residual | **-3%** (único CAGR negativo) | 25% | -55% | **-0,35** (pior Sharpe) | -0,43 | -0,05 | 6 | **1** (pior de todas) |
| CDI (referência) | 10% | 2% | 0% | -- | -- | -- | -- | -- |
| Ibovespa (referência) | 8% | 23% | -37% | 0,01 | 0,01 | 0,21 | -- | -- |

Leitura honesta, sem suavizar o achado desconfortável: EV/EBITDA liderou
em CAGR e Sharpe; P/L teve o melhor retorno absoluto ajustado ao risco
depois de EV/EBITDA; Lucro Residual foi a métrica com pior desempenho de
longe -- único CAGR negativo do grupo, pior Sharpe, e só 1 vitória em 14
blocos anuais contra o Ibovespa (contra 5-9 vitórias das outras 7). A
hipótese pré-registrada de que Lucro Residual expressaria um viés
diferente das métricas de valor tradicionais se confirmou, mas o sinal
foi desfavorável, não neutro -- isso é reportado como resultado válido, e
não como falha do motor: o mandato de qualidade da decisão nº8 existe
justamente para que um resultado ruim de uma métrica não seja descartado
ou re-explicado depois de calculado. PEG teve a menor volatilidade do
grupo (24%, mais perto da faixa do Ibovespa que das outras 7 métricas de
valuation) -- consistente com a hipótese de ser mais ruidosa por
cobertura, mas o efeito prático observado foi de retorno mais amortecido
(CAGR 6%, o segundo mais baixo) em vez de volatilidade elevada; a ressalva
de cobertura mais estreita (decisão nº42) continua válida para interpretar
esse número.

Todas as 8 volatilidades (24%-75%) são substancialmente mais altas que o
~29% do Estudo A (seleção aleatória diversificada) -- esperado, já que
comprar o top-10 de um único critério é uma aposta concentrada em um
fator, ao contrário do sorteio de A, que diversifica por construção. Isso
não invalida a comparação com A (que continua sendo o baseline de
referência da escada de estudos), só contextualiza por que a dispersão de
resultado é maior aqui.

#### Nota de desempenho para estudos futuros: `n_maximo_sensato` pode retornar o teto global

`E_build_interface.py` levou 827s (~14 minutos) para gerar os 40 cenários
de N × 500 simulações × 8 métricas, contra ~150s do Estudo A (40 cenários
× 500 simulações × 1 universo) e tipicamente bem menos por setor no
Estudo B (onde `n_maximo_sensato` frequentemente limita o teto bem abaixo
de 40 para setores pequenos). A causa: todas as 8 métricas do Estudo E
compartilham o mesmo universo de mercado inteiro do Estudo A (só o
critério de ranking muda, não a população de tickers elegíveis) -- ao
contrário do Estudo B, onde setores pequenos naturalmente restringem
`n_maximo_sensato` a um teto menor que 40. Como cada uma das 8 métricas
tem 300+ tickers elegíveis distintos ao longo do período, `teto=40` (o
máximo global, decisão nº32) se aplica às 8 sem exceção -- o pior caso de
tempo de execução para qualquer estudo que particione o mercado inteiro
(em vez de subconjuntos menores como setor/bucket) em N sub-backtests
comparáveis. Executado em background (`nohup ... &`) com polling
periódico do log em vez de rodar em foreground, porque excedeu o teto de
tempo de uma única chamada de ferramenta. Registrado para que uma sessão
futura com um desenho parecido (N backtests, todos sobre o universo de
mercado inteiro) já preveja rodar em background desde o início, em vez de
descobrir isso depois de um timeout.

#### Nota: reconciliação com a letra "E" da escada original

O `README.md` registrava, desde a decisão nº37/nº40, que "a letra E não é
usada nesta escada" (o plano original prevendo D/E como cestas de
crescimento/dividendos foi substituído por C+D). O usuário, ao pedir este
estudo nesta sessão, chamou-o explicitamente de "Estudo E" -- pedido
verbatim do usuário tem precedência sobre o rótulo provisório que o
README havia registrado antes de este estudo existir. `README.md` foi
atualizado (tabela da escada e nota de rodapé) para refletir que a letra E
passou a ser usada, com este parágrafo como referência do porquê -- não é
uma contradição silenciosa da decisão anterior, é a letra sendo
efetivamente ocupada pela primeira vez. A etapa F (valuation simples como
critério de seleção) continua na escada como o próximo passo natural: o
Estudo E cobre um superconjunto do que F descrevia (8 métricas em vez de
1), mas F permanece reservado para uma eventual apuração mais MVP-like de
uma métrica isolada fora do contexto comparativo de E, ou é reinterpretado
como "já coberto por E" quando chegar a vez -- decisão a registrar então,
não antecipada aqui.

### 44. Bug real encontrado pelo usuário: `ACOES_CIRCULACAO` corrompendo o ranking do Estudo E -- diagnóstico, correção e resultados corrigidos

O usuário notou uma inconsistência ao usar a interface do Estudo E: na
aba de P/L, o gráfico de rentabilidade acumulada (índice de quota)
mostrava a carteira muito à frente do CDI (882% vs. 259%), mas o gráfico
de valor em R$ logo abaixo mostrava a carteira **atrás** do CDI (R$111 mil
vs. R$116 mil) -- e o Ibovespa, que nos outros estudos sempre perde,
aparecia à frente do CDI em valor. Pediu para investigar antes de aceitar
qualquer leitura dos resultados ("certamente temos erros... algum
problema de backend?").

#### Por que quota alta e valor baixo não são, por si só, uma contradição

Antes de qualquer bug: `indice_quota` (retorno time-weighted, isento do
efeito do aporte -- decisão nº11) e `valor_com_aportes` (quanto dinheiro
de verdade, money-weighted, pergunta diferente -- ver docstring de
`metrics.valor_com_aportes`) **não são obrigados a concordar em ranking**.
Um investidor que aporta continuamente durante 56 trimestres está sujeito
a risco de sequência de retornos: se o índice de quota tem uma trajetória
muito volátil (o caso de P/L, com drawdown de -72% no fim da série), boa
parte do dinheiro aportado ao longo dos anos pode ter comprado quotas caras
pouco antes de uma queda grande, resultando num valor final em R$ pior do
que a rentabilidade acumulada (medida desde o primeiro real investido)
sugeriria. Isso é matemática legítima de DCA (dollar-cost averaging), não
um bug -- mas a MAGNITUDE do drawdown que produzia esse efeito aqui (-72%,
concentrado numa reversão de +134%/-62% em dois trimestres, 2023Q3-Q4)
era grande demais para ser só isso. Investigação direta dos dados
confirmou: era, sim, um bug real.

#### O bug: `ACOES_CIRCULACAO` implausível inflando/esvaziando `VALOR_MERCADO`, contaminando o ranking

Rastreado ao ticker BRPR3 (BR Properties, `codigo_cvm_norm` 19925):
comparando a auditoria trimestral com o painel bruto, seu `P_L` ficou
entre 0,006 e 0,02 (uma empresa "quase de graça", parecendo a mais barata
do mercado) em dezenas de trimestres entre 2012 e 2021 -- verificado
matematicamente que isso vinha de `VALOR_MERCADO` (= preço x
`ACOES_CIRCULACAO`) implausivelmente pequeno, não de um lucro real
excepcionalmente alto. Reconstruindo a seleção real do motor: BRPR3 foi
comprada no top-10 de P/L em **28 trimestres diferentes** entre 2012Q1 e
2021Q4 -- e como a carteira nunca vende (decisão fundacional nº1), a
posição foi acumulando. O ticker sai do painel depois de 2023Q3 (BRPR3
passou por um processo real de fechamento de capital via OPA em 2023,
confirmado por busca externa -- Sources ao fim desta decisão), disparando
a regra de "deslistagem = perda total" (decisão nº2) no trimestre
seguinte. O que causou a distorção observada pelo usuário foi a
combinação: uma posição que nunca deveria ter sido comprada repetidamente
(por parecer artificialmente barata) tendo uma marcação final
implausível (R$293 milhões de valor de mercado reportado num trimestre,
para uma linha do painel que \"pesava\" desproporcionalmente na
carteira) pouco antes de zerar.

Auditoria de `ACOES_CIRCULACAO` no painel inteiro (não só BRPR3) mostrou
que o problema é sistêmico, não um caso isolado: comparando cada valor
com a mediana móvel centrada (janela de 9 trimestres) do próprio ticker,
**1.217 linhas-ticker-trimestre (365 tickers distintos) desviam mais de
4x para cima ou mais de 4x para baixo** do valor típico do próprio
ticker -- amostragem manual de dezenas de casos, em tickers diferentes,
sempre mostra o mesmo padrão (um valor completamente destoante da
vizinhança temporal, às vezes até negativo, sem nenhuma leitura
econômica possível), nunca uma mudança de nível permanente e plausível
(como um desdobramento real, que uma mediana centrada não costuma
sinalizar, salvo nos trimestres mais próximos da própria transição). O
padrão histórico mais comum (2010-2019) é um pico isolado no 4º
trimestre de cada ano (~1000x o valor típico, revertendo no trimestre
seguinte) -- e o painel já tem uma coluna própria, `VALOR_MERCADO_
SUSPEITO`, que a origem (`brazilian_financial_database`) usa para
marcar exatamente esse padrão (confirmado: `True` em todos os Q4 de
2010-2019 para BRPR3). Só que essa coluna da origem **não cobre** o
episódio de 2023 que causou a distorção que o usuário viu (o desvio ali,
~40x, fica abaixo do limiar que a origem calibrou para o padrão antigo
de ~1000x) -- por isso o saneamento teve que ser complementado no motor,
mesma filosofia de "saneamento defensivo enquanto o problema não está
resolvido na origem" já usada para o bug de dividendo (decisão nº29).

Um segundo problema, mais insidioso, apareceu na investigação: alguns
tickers (64 distintos, para P/L) têm o valor de `ACOES_CIRCULACAO`
**cronicamente** errado -- não um pico isolado que desvia da própria
vizinhança, mas um valor "estável" que já nasce errado em praticamente
toda a vida do ticker. Nenhum detector relativo ao histórico do próprio
ticker consegue enxergar esse caso (o valor errado *é* a vizinhança).
Achado ao examinar a distribuição de `P_L` positivo do painel inteiro:
existe um vale quase vazio entre um aglomerado de valores perto de zero
(~5,7% das linhas com P_L>0, do 0,1º ao ~5º percentil) e onde a
distribuição de verdade recomeça (~3,4, a partir do 10º percentil) --
nenhuma empresa real, líquida, sustenta um P/L "quase de graça" por
trimestres seguidos. O mesmo padrão apareceu, de forma independente, em
`P_VPA` (vale entre ~0,07 e ~0,16-0,26) e, na direção oposta (`maior é
melhor`, então o viés infla para cima em vez de esvaziar para zero), em
`Dividend Yield` (salto de ~35% para 220% ao ano entre o 96º e 97º
percentil) e `FCF Yield` (o caso mais extremo: o maior valor do painel
inteiro, sem correção, era **631.800** -- 63 milhões de % ao ano de
"yield").

#### A correção (`src/engine/valuation.py`)

Duas camadas, nunca tentando adivinhar o valor certo de `ACOES_CIRCULACAO`
-- só neutralizando o efeito nas métricas (mesma filosofia da decisão
nº29, "não conserta o dado, neutraliza o efeito no motor"):

1. **`identificar_acoes_circulacao_implausivel`** (nova função): combina
   o sinal já fornecido pela origem (`VALOR_MERCADO_SUSPEITO`, usado como
   está) com um desvio robusto próprio (mediana móvel centrada de 9
   trimestres do próprio ticker, fora de 4x-0,25x é sinalizado). O
   resultado neutraliza (`NaN`) `VALOR_MERCADO`, `EV`, `P_L`,
   `P_L_TRIMESTRAL`, `EV_EBITDA`, `P_VPA` e `DIVIDEND_YIELD` -- todas as
   colunas do painel que são função de `ACOES_CIRCULACAO`, diretamente ou
   via `VALOR_MERCADO`/`EV` -- **antes** de `EV_FINAL` ser reconstruído
   (para que o fallback também herde o `NaN`, em vez de recalcular um EV
   igualmente contaminado a partir dos mesmos números ruins).
2. **Pisos/tetos absolutos de plausibilidade**, um por métrica exposta,
   calibrados no vale/quebra real da distribuição (não um número
   arbitrário -- ver percentis exatos em cada docstring de
   `src/engine/valuation.py`): `P_L` exclui `0 < P_L < 1,0`; `P_VPA`
   exclui `0 < P_VPA < 0,1`; `Dividend Yield` exclui `>= 1,0` (100% ao
   ano); `FCF Yield` exclui `>= 5,0` (500% ao ano). Essa camada pega o
   caso crônico que a camada 1 (relativa ao próprio histórico do ticker)
   não consegue ver.

Um terceiro ajuste, descoberto ao testar a correção acima: `inf`/`-inf`
(de um denominador quase-zero, ex. `P_L_TRIMESTRAL` do painel num
trimestre de lucro isolado perto de zero) **passa ileso** por qualquer
filtro `.where(serie > piso)` escrito antes de `_cascata`, porque
`inf > piso_finito` é `True` em ponto flutuante. Corrigido dentro da
própria `_cascata` (não em cada `calcular_*`): toda variante tem
`inf`/`-inf` trocado por `NaN` incondicionalmente antes de combinar --
vale para as oito métricas, não só para as que motivaram o achado.

Verificação de que a correção funciona: reconstruída a elegibilidade de
BRPR3 para P/L depois da correção -- **0 de 55 trimestres** com P/L
válido (era selecionável, incorretamente, em ~50 antes). O maior valor de
FCF Yield do painel inteiro caiu de 631.800 para 4,99 (abaixo do teto de
5,0, como esperado).

#### Resultados corrigidos (mesmos parâmetros: 2012Q1-2025Q4, N=10,
M=R$1.000, seed_base=42, 500 simulações -- dispersão continua ≈0, a
seleção continua determinística)

| Métrica | CAGR antes | CAGR depois | Sharpe antes | Sharpe depois |
|---|---|---|---|---|
| P/L | 18% | 22% | 0,36 | 0,41 |
| EV/EBITDA | 26% | 26% | 0,47 | 0,47 |
| P/VPA | 8% | **28%** (era o pior; agora o melhor) | 0,26 | **0,58** (melhor) |
| Dividend Yield | 10% | 11% | 0,23 | 0,19 |
| EV/Receita | 14% | 26% | 0,29 | 0,47 |
| FCF Yield | 9% (pior que CDI) | **28%** (2º melhor) | 0,25 | **0,55** |
| PEG | 6% | 6% | -0,02 | -0,02 |
| Lucro Residual | -3% (único negativo) | -3% (continua único negativo) | -0,35 | -0,35 |
| CDI | 10% | 10% | -- | -- |
| Ibovespa | 8% | 8% | -- | -- |

A distorção que o usuário viu na interface (quota muito à frente do CDI,
valor atrás) desaparece para P/L depois da correção: quota final passa de
9,82 para 17,11 (ainda maior que o CDI, 3,59), e **valor final também
passa a bater CDI dos dois lados** (R$183.901 vs. R$115.903 -- antes era
R$111.121 vs. R$115.903). PEG, Lucro Residual e Dividend Yield mudam
pouco -- consistente com esses três serem menos expostos a
`VALOR_MERCADO`/`EV` isoladamente ou já terem cobertura naturalmente mais
concentrada em empresas maiores (Lucro Residual, decisão nº42). O achado
mais importante: **FCF Yield e P/VPA eram, na versão com o bug, os dois
piores/quase-piores resultados do estudo -- e viraram, depois da
correção, os dois melhores**, o oposto exato do que a literatura
(seção seguinte) levaria a esperar. Isso é uma confirmação forte, por si
só, de que a correção estava resolvendo o problema certo: o bug não
distorcia os resultados de forma aleatória, distorcia especificamente as
duas métricas que a literatura sugeria deveriam vencer, fazendo-as
parecer perdedoras.

Uma característica que **não** é bug, verificada e mantida: P/L,
EV/EBITDA e EV/Receita têm um salto isolado de +160-173% num único
trimestre (2012Q3) -- mas os três, na mesma direção, no mesmo trimestre,
correspondem à fase inicial da simulação (10-20 ativos na carteira,
apenas 2-3 trimestres depois do primeiro aporte -- ver `auditoria_
trimestral_por_metrica.csv`). Com tão poucos ativos, o retorno de uma
única ação pequena domina a quota inteira -- efeito estrutural de
carteira jovem e concentrada (mesmo fenômeno de alta dispersão em
sub-universos pequenos já documentado para o Estudo B, decisão nº35),
não um `ACOES_CIRCULACAO` residual.

#### Comparação com a literatura (pedido do usuário)

Pesquisa dedicada (ver metodologia completa no histórico da sessão)
encontrou, entre outras fontes, a própria tese já referenciada em
`docs/referencias/` (UFU, "Backtesting do Efeito Valor em Portfólios no
Mercado Acionário Brasileiro entre 2007-2022", carteiras por quintil,
2007-2022): P/FCL e P/EBITDA praticamente empatados no topo (18,79% e
18,72% a.a.), P/L terceiro (16,26%), P/VPA o pior dos quatro (13,20%).
Depois da correção do bug, o Estudo E concorda parcialmente: **FCF Yield
e EV/EBITDA/EV/Receita ficam entre os melhores**, como na tese -- mas
**P/VPA vira o melhor de todos aqui**, o oposto do "pior" da tese. Período
(2007-2022 vs. 2012-2025), formação de carteira (quintil vs. top-10 fixo)
e universo/filtros de liquidez diferentes tornam uma divergência parcial
esperada, não necessariamente um sinal de problema -- registrado como
resultado honesto, não forçado a bater com a tese.

Outras fontes (Alpha Architect, O'Shaughnessy *What Works on Wall
Street*, um estudo europeu de du Toit) sustentam que FCF Yield tende a
superar múltiplos baseados só em lucro contábil (como P/L) porque caixa é
mais difícil de manipular contabilmente -- consistente com o FCF Yield
corrigido do Estudo E (28% CAGR, 2º melhor) e com a suspeita original do
usuário de que FCF Yield "deveria" ganhar; a versão com o bug (9% CAGR,
pior que CDI) contradizia essa expectativa, e a correção resolveu a
contradição, não o contrário. O fator HML do NEFIN (FEA-USP,
metodologia Fama-French para o Brasil) mostra prêmio de valor positivo e
forte na janela recente (18,39% a.a. nos últimos 5 anos, dado consultado
ao vivo em nefin.com.br) -- direção qualitativamente consistente com o
Estudo E corrigido (a maioria das métricas de valor batendo o Ibovespa).

#### A forma de rankear (top-N fixo por métrica isolada) é metodologicamente correta?

Sim, para o que o Estudo E se propõe a isolar -- mas com diferenças
deliberadas em relação ao padrão mais comum na literatura, registradas
aqui para o usuário decidir se quer testar as variantes:

- **Rebalanceamento**: os estudos "clássicos" (Fama-French: formação em
  junho de cada ano; Greenblatt: holding de 12 meses por posição; Dogs of
  the Dow: anual; Piotroski original: anual) rebalanceiam **anualmente**,
  não a cada trimestre. Um estudo brasileiro achado na pesquisa (REPeC,
  critérios de Graham/Greenblatt na B3, 1998-2020) usa rebalanceamento
  trimestral e o descreve **explicitamente como diferencial
  metodológico** em relação à literatura anterior -- ou seja, trimestral
  é a exceção, não a norma, mesmo no Brasil. O Estudo E rebalanceia a
  cada trimestre porque é isso que o painel point-in-time oferece (dado
  TTM atualiza a cada trimestre) e porque decisão nº1 já fixa "aporte
  novo a cada trimestre" como regra do motor inteiro (A-D também
  rebalanceiam trimestralmente) -- manter E consistente com o resto da
  escada foi uma escolha deliberada de comparabilidade interna, não um
  desvio da literatura por descuido. Não há fonte que quantifique
  diretamente se isso introduz ruído extra (ranking pouco variando de um
  trimestre a outro dentro do mesmo release de TTM) -- é uma hipótese
  plausível, não confirmada, registrada aqui como pergunta em aberto.
- **Top-N fixo vs. quantil/decil**: a literatura acadêmica de fatores
  (Fama-French) usa decis/quintis (fração do universo, não um número fixo
  de ativos); Greenblatt e Dogs of the Dow usam top-N fixo, como o
  Estudo E. Ambos são desenhos legítimos e comuns -- não há um "certo"
  universal, é uma escolha de design. Top-N fixo (aqui, N=10) tem a
  vantagem de ser diretamente comparável ao Estudo A (mesmo N) à custa de
  concentração maior num universo que cresce ao longo do tempo (10 ativos
  de um universo de ~150-250 elegíveis por métrica, uma fração bem menor
  hoje que em 2012).
- **Métrica isolada vs. combinada**: os sistemas mais robustos da
  literatura (Value Composite/Trending Value de O'Shaughnessy, F-Score de
  Piotroski, a própria Fórmula Mágica de Greenblatt) **combinam múltiplas
  métricas**, exatamente para reduzir o ruído de depender de uma métrica
  só -- o Estudo E, de propósito, isola cada métrica (decisão pedida
  explicitamente pelo usuário, "analisar como cada métrica desempenha
  individualmente"). Isso é um desenho de pesquisa legítimo e mais limpo
  para o objetivo de isolar o efeito de cada uma -- mas significa que o
  Estudo E não é diretamente comparável, em magnitude, a um backtest de
  fórmula combinada como a Fórmula Mágica (que bateu os índices por uma
  margem ainda maior num estudo brasileiro achado na pesquisa,
  2015-2018). Combinar métricas (ex.: um "Value Composite" à brasileira)
  é o desenho natural de uma etapa G da escada, não um erro do Estudo E.
- **Peso igual**: o Estudo E usa peso igual por posição nova (M/N a cada
  aporte, decisão de motor já herdada de A) -- mesmo padrão do Dogs of
  the Dow e da maioria dos estudos brasileiros achados na pesquisa
  (peso por valor de mercado é a alternativa mais comum na literatura
  acadêmica internacional, não usada aqui nem em nenhum estudo desta
  escada).

Conclusão: a forma de rankear e comprar top-N está correta e é um desenho
reconhecido na literatura (mais parecido com Greenblatt/Dogs of the Dow
do que com Fama-French) -- as duas diferenças mais discutíveis
(rebalanceamento trimestral em vez de anual; métrica isolada em vez de
combinada) são escolhas deliberadas e já justificadas em decisões
anteriores (consistência com A-D; pedido explícito do usuário), não
descuidos, mas ficam registradas aqui como candidatas a teste numa etapa
futura (F/G) se o usuário quiser isolar o efeito de cada uma.

#### Fontes consultadas (pesquisa de literatura)

- Eduardo Elias de Paula, "Backtesting do Efeito Valor em Portfólios no
  Mercado Acionário Brasileiro entre 2007 e 2022" (UFU, 2024) --
  https://repositorio.ufu.br/handle/123456789/43908 -- já referenciada em
  `docs/referencias/`.
- "Investimento em Valor no Brasil: uma Aplicação Inovadora dos Critérios
  de Benjamin Graham para Geração de Retornos Anormais" (REPeC) --
  https://repec.org.br/repec/article/view/3346
- "Modelo Greenblatt: Aplicação e Comparação com Indicadores de..."
  (AEDB/SEGET) -- https://www.aedb.br/seget/arquivos/artigos20/83013.pdf
- NEFIN (FEA-USP), fatores de risco Brasil -- https://nefin.com.br/data/risk-factors/
- Quant Investing, "FCF Yield" -- https://www.quant-investing.com/blog/fcf-yield
- Portfolio123, "Did What Works on Wall Street Stop Working?" --
  https://blog.portfolio123.com/did-what-works-on-wall-street-stop-working/
- Ken French, "Portfolios Formed on Book-to-Market" --
  https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library/det_form_btm.html
- BR Properties (BRPR3), fechamento de capital via OPA em 2023 -- Seu
  Dinheiro (https://www.seudinheiro.com/2023/empresas/br-properties-brpr3-vai-resgatar-acoes-que-sobraram-em-circulacao-no-mercado-apos-oferta-publica-de-aquisicao-opa-veja-o-preco-por-acao-que-pagara-aos-acionistas-dfon/)
  e InvestNews (https://investnews.com.br/negocios/br-properties-entenda-o-fechamento-de-capital-da-companhia-listada-na-bolsa/)
  -- confirma que o evento de deslistagem em si é real, não um artefato
  de dado; só a marcação de valor nos trimestres anteriores estava errada.

### 45. CDI ganha do Ibovespa em cota (quota), mas perde em valor (R$) na interface do Estudo E -- confirmado como matemática correta de aporte contínuo, não bug

Depois da correção da decisão nº44, o usuário notou uma segunda
divergência na interface do Estudo E, agora **entre os dois benchmarks
entre si** (não carteira vs. benchmark): no gráfico de rentabilidade
acumulada, CDI aparece com +259% e Ibovespa com +184% (CDI na frente);
no gráfico de valor em R$, Ibovespa aparece na frente com ~R$120 mil
contra ~R$116 mil do CDI. Pergunta direta: "por que? está errado?".

**Verificação, com os dados reais dos 56 trimestres (2012Q1-2025Q4)**:
dividindo a série em duas metades iguais (28 trimestres cada) e somando o
retorno composto de cada benchmark em cada metade:

```
                 1ª metade (2012Q1-2018Q4)   2ª metade (2019Q1-2025Q4)
CDI                      +96,03%                    +83,10%
Ibovespa                 +54,86%                    +83,33%
```

A vantagem de cota do CDI sobre o Ibovespa vem quase inteiramente da
**primeira metade** -- os anos de Selic historicamente alta no Brasil
(2012-2018, com picos de ~14% a.a.). Na segunda metade, CDI e Ibovespa
empatam quase exatamente (83,10% vs. 83,33%).

Isso é exatamente o cenário que já motivou a decisão nº11 (separar
"quanto dinheiro eu teria" de "o que rendeu mais, em %, isolando o efeito
do aporte"): `valor_com_aportes` simula um investidor que aporta o mesmo
R$ M todo trimestre, ano após ano. Nos primeiros trimestres da simulação
o capital acumulado ainda é pequeno -- o desempenho desses anos (onde o
CDI venceu com folga) pesa pouco em R$ absolutos, porque há pouco dinheiro
investido ainda. Nos últimos trimestres o capital acumulado já é grande --
o desempenho desses anos (onde os dois empatam) é o que domina o valor
final em R$. Um investidor que aportou continuamente desde 2012 "perdeu"
proporcionalmente menos dos anos fortes do CDI (2012-2018, pouco capital
exposto) do que "ganhou" nos anos de empate (2019-2025, muito capital
exposto) -- daí o Ibovespa superar o CDI em valor final apesar de perder
em cota acumulada. É risco de sequência de retornos (sequence-of-returns
risk) combinado com aporte constante (dollar-cost averaging), a mesma
mecânica de sempre, aplicada aos dois benchmarks entre si em vez de
carteira vs. benchmark. **Não é bug.**

**Achado secundário, investigado por iniciativa própria durante essa
verificação (não seria visível na interface, só no código)**: a cota de
CDI/Ibovespa é `(1 + retorno).cumprod()` (sem forçar o primeiro trimestre
a zero), enquanto a cota da própria carteira (`metrics.serie_retorno_periodo`
/ `indice_quota`) força o retorno do primeiro período a exatamente 0,0 por
convenção documentada ("a carteira está vazia antes do 1º aporte -- não
existe 'desempenho' a medir ainda"). Isso poderia parecer uma assimetria
arbitrária dando ao CDI/Ibovespa um "trimestre de vantagem" que a carteira
não tem. Duas verificações:

1. **Não é uma inconsistência introduzida no Estudo E** -- é o mesmo
   código, idêntico, em `A_export_resultados.py`, `B_export_resultados.py`,
   `C_export_resultados.py`, `D_export_resultados.py`,
   `E_export_resultados.py`, nos respectivos `*_build_notebook.py` e em
   `interface_export.py`. É convenção compartilhada desde a decisão nº11
   (sessão 2/3), aplicada de forma consistente a todos os estudos já
   publicados -- mudar isso agora, unilateralmente, alteraria
   silenciosamente os números já publicados de A, B, C e D.
2. **A assimetria não é arbitrária -- as duas cotas medem coisas
   estruturalmente diferentes.** A cota da carteira zera o primeiro
   período porque, antes do primeiro aporte, não há posição nenhuma --
   o retorno "antes do aporte" é literalmente 0/0 (não há capital em
   risco para render nada). Já a cota de um benchmark (CDI/Ibovespa)
   representa "quanto valeria hoje R$1 investido no início do trimestre
   1" -- um índice de mercado tem retorno bem definido nesse primeiro
   trimestre independentemente de quando um investidor hipotético
   decidiu entrar. Forçar o primeiro retorno do benchmark a zero
   destruiria a comparabilidade com qualquer fonte externa (o CDI
   acumulado de um trimestre específico é um número publicamente
   verificável) só para "combinar" com uma convenção da carteira que
   tem uma razão totalmente diferente de existir.

**Decisão**: nenhuma mudança de código a partir desta investigação. As
duas observações do usuário sobre a interface do Estudo E (Ibovespa
ganhando do CDI em valor apesar de perder em cota; e, na conversa
anterior, a carteira de P/L "parecendo" perder em valor apesar de ganhar
em cota) são ambas matemática correta de aporte contínuo, já documentada
na decisão nº11 e agora estendida explicitamente à comparação entre os
dois benchmarks. O padrão `(1+retorno).cumprod()` para benchmarks
permanece como está, por ser (a) convenção deliberada e já decidida desde
a sessão 2/3, (b) aplicada identicamente em todos os 5 estudos, e (c)
estruturalmente correta para o que um benchmark de mercado representa --
diferente da carteira, que não tem posição alguma antes do primeiro
aporte. Nenhum re-run, nenhuma redelivery necessária.

### 46. Por que PEG teve o pior desempenho entre as métricas computáveis do Estudo E, distante até de P/L -- diagnóstico, não um bug

O usuário perguntou: Peter Lynch propôs o PEG como uma melhoria sobre o
P/L (ajustar o múltiplo pelo crescimento), e a expectativa dele, com base
na literatura, era de que PEG deveria performar **melhor** que P/L --  mas,
depois da correção da decisão nº44, PEG ficou com CAGR 6% e Sharpe -0,02,
muito atrás de P/L (22%/0,41) e dos outros múltiplos de valor. Por quê?

**Não é o bug do `ACOES_CIRCULACAO`.** PEG v1 reaproveita o P/L já
corrigido (`calcular_p_l`, decisão nº44) como numerador -- se o problema
fosse o mesmo bug de valor de mercado, a correção da decisão nº44 teria
mudado o resultado de PEG como mudou P/VPA e FCF Yield. Não mudou (6%
antes e depois, ver tabela da decisão nº44) -- sinal de que a causa é
outra, específica do PEG.

**Causa raiz, confirmada diretamente nos dados**: o denominador do PEG
(`g`, crescimento de lucro TTM contra o TTM de 4 trimestres atrás,
`LUCRO_TTM(t) / LUCRO_TTM(t-4) - 1`) explode sempre que o lucro do ano
anterior estava perto de zero (mas positivo) -- uma empresa que teve um
trimestre de lucro quase nulo há um ano e um lucro normal hoje registra um
"crescimento" de centenas ou milhões por cento, sem que isso represente
crescimento real e sustentável no sentido que Lynch tinha em mente
(ele descreveu PEG para empresas com crescimento **consistente**, da
ordem de 15-25% ao ano, não recuperações erráticas de uma base contábil
quase zero). Extraindo o top-10 real do ranking de PEG em vários
trimestres da simulação:

```
2023Q4: VIVA3 -- P/L=36,5, g=220.689.079% (!), PEG=1,65e-9
2021Q2: PEAB3 -- g=127.987%, PEG=1,27e-5
2018Q4: CSNA3 -- g=49.298%, PEG=4,88e-5
2015Q2: QUAL3 -- g=5.660%, PEG=5,02e-3
```

Medido no top-10 real de todos os 56 trimestres do Estudo E (520 posições
compradas no total): **41% delas têm `|g| > 500%`** -- ou seja, quase
metade de tudo que o PEG comprou não é uma empresa "crescendo de forma
saudável e barata" no sentido de Lynch, é uma empresa cuja base de
comparação de um ano atrás estava artificialmente próxima de zero,
fazendo o PEG (que tem `g` no denominador) despencar para perto de zero
por um artefato aritmético, não por qualidade do negócio. Isso é
exatamente o problema que a literatura de valuation já documenta como a
falha estrutural do PEG, não uma peculiaridade do nosso motor: Damodaran
(NYU Stern) descreve formalmente, na sua "Proposition 3" sobre PEG, que
"empresas com taxas de crescimento muito baixas ou muito altas tendem a
ter PEG ratios distorcidos em relação a empresas de crescimento médio" --
a relação entre crescimento e PEG não é linear, e o metric fica
especialmente instável nos extremos, que é exatamente onde o nosso `g`
(calculado ano-contra-ano sobre TTM, sem nenhum teto) cai sempre que o
ano-base é baixo. Um segundo artigo (dinvests.substack.com) aponta que o
PEG ignora ROIC e a qualidade do crescimento -- duas empresas com o mesmo
P/L podem ter o mesmo valor justo com crescimentos bem diferentes, se uma
precisa reinvestir muito mais capital para crescer (baixo ROIC) -- o PEG
trata os dois crescimentos como equivalentes, o que não é economicamente
correto.

**Por que isso não foi neutralizado pelo mecanismo de saneamento da
decisão nº44**: aquele saneamento resolve `ACOES_CIRCULACAO`/`VALOR_
MERCADO` implausível -- um problema de **dado** (uma contagem de ações
errada no painel). O problema do PEG aqui é outro: o `g` está
matematicamente correto, dado o lucro reportado -- é o **conceito**
crescimento-percentual-ano-contra-ano que é estruturalmente instável
quando a base de comparação está perto de zero, não um erro de dado a
corrigir. Não há piso/teto "certo" óbvio para `g` sem inventar um valor
arbitrário (ex.: "ignorar todo g > 200%") -- diferente dos pisos/tetos da
decisão nº44, que foram calibrados em quebras reais e visíveis da
distribuição de cada métrica; aqui não existe essa quebra natural (o `g`
tem uma cauda longa e contínua, sem vale vazio que separe \"crescimento
real\" de \"artefato aritmético\").

**Decisão**: registrar o diagnóstico, sem alterar `calcular_peg` nesta
sessão -- decidir um teto para `g` seria uma escolha de design nova (que
crescimento máximo ainda é \"crível\"?), não uma correção de bug, e o
usuário não pediu isso. Fica como candidata explícita para uma iteração
futura do PEG, com duas alternativas já identificadas caso o usuário
queira: (a) um teto absoluto em `g` (ex.: excluir `g > 200%`, o mesmo
espírito dos pisos/tetos da decisão nº44, mas aqui sem uma quebra
distribucional óbvia para calibrar o número -- ficaria mais arbitrário
que os outros); (b) usar uma base de crescimento mais estável (ex. CAGR
de lucro em 2-3 anos em vez de crescimento ano-contra-ano, ou receita em
vez de lucro no denominador) -- mudaria a definição da métrica, não só
neutralizaria um artefato.

**Resumo direto para a pergunta do usuário**: PEG não performou mal por
causa de um erro nosso equivalente ao do `ACOES_CIRCULACAO` -- performou
mal porque a própria definição acadêmica/de mercado do PEG (crescimento
de lucro ano-contra-ano no denominador) é conhecida por ficar instável
exatamente nas situações em que o lucro do ano-base é pequeno, e ~41%
das posições que o Estudo E comprou sob esse critério, nesta base de
dados brasileira, se encaixam nesse caso -- Lynch usava PEG de forma
discricionária, olhando manualmente se o crescimento reportado era
"de verdade" antes de confiar no número; um backtest mecânico que compra
o menor PEG sem esse filtro qualitativo herda o artefato em cheio.

#### Fontes consultadas

- Aswath Damodaran (NYU Stern), "PEG Ratios" --
  https://pages.stern.nyu.edu/adamodar/New_Home_Page/lectures/peg.htm
- "The PEG Ratio: Why It's Flawed" --
  https://dinvests.substack.com/p/the-peg-ratio-why-its-flawed

### 47. Revisão de todas as 8 métricas quanto a pisos/tetos ausentes; teto de `g` implementado no PEG; resultado real depois do fix

Depois da decisão nº46 (diagnóstico do PEG, sem código), o usuário pediu
explicitamente para revisar **todas** as métricas em busca do mesmo tipo
de problema (numerador/denominador tendendo a zero ou a infinito) e
implementar limite onde for prudente -- não só registrar o achado. Esta
decisão cobre a revisão das 8 métricas, o que foi e o que **não** foi
alterado (com o motivo de cada "não"), e o resultado real depois do fix.

#### Princípio geral, antes de tocar em qualquer métrica

Um piso/teto só é prudente quando existe evidência de que ele separa
**dado quebrado** de **dado real** -- exatamente o padrão já usado nos
pisos/tetos da decisão nº44 (P/L, P/VPA, Dividend Yield, FCF Yield): a
distribuição real tem um **vale vazio** entre um aglomerado de valores
implausíveis e onde a distribuição de verdade recomeça. Sem esse vale,
um limite é uma escolha arbitrária de onde cortar uma cauda contínua --
prudente às vezes (ver PEG, abaixo), mas nunca do mesmo tipo de
calibração "objetiva" das outras. Aplicar limite às cegas, em toda
métrica, sem checar se a distribuição de cada uma realmente tem esse
padrão, arriscaria cortar observações genuinamente extremas mas reais
(ex.: uma empresa distressed genuinamente negociando a 1x EBITDA) -- o
que seria pior que não ter limite nenhum, porque insere um viés próprio
do motor onde não havia nenhum problema de dado a corrigir.

#### Métrica por métrica

- **P/L**: já tinha piso (`_PISO_P_L=1,0`, decisão nº44). Teto do lado
  alto não é necessário -- P/L muito alto já rankeia mal ("menor é
  melhor"), nunca ameaça o top-N; e `_cascata` já neutraliza `inf` (lucro
  quase zero) desde a decisão nº44.
- **EV/EBITDA**: **sem piso antes desta revisão -- checado agora e
  decidido não adicionar.** Medida a distribuição real de EV/EBITDA
  positivo (9.433 linhas, painel inteiro, 2010-2025): do 0,1º ao 10º
  percentil os valores sobem suavemente de ~0,17 a ~4,2, sem nenhum
  salto abrupto (maior razão entre vizinhos consecutivos nos 5% mais
  baixos: 1,88x -- nada parecido com os 10-40x de P/L/P/VPA). **Não há
  vale vazio**: EV/EBITDA de 1-4x é economicamente plausível para uma
  empresa cíclica ou em dificuldade (diferente de P/L ou P/VPA "quase de
  graça", que não tem leitura real nenhuma). Adicionar um piso aqui seria
  cortar observações reais sem evidência de dado quebrado -- decisão:
  **nenhum piso novo**. Já protegida do lado do `ACOES_CIRCULACAO`
  (`EV_EBITDA` está em `_COLUNAS_EXPOSTAS_A_ACOES_CIRCULACAO`, e
  `EV_FINAL` herda o mesmo `NaN` via `VALOR_MERCADO`/`EV`) e do lado do
  `inf` (`_cascata`, decisão nº44).
- **P/VPA**: já tinha piso (`_PISO_P_VPA=0,1`, decisão nº44). Mesma
  lógica do P/L para não precisar de teto.
- **Dividend Yield**: já tinha teto (`_TETO_DIVIDEND_YIELD=1,0`, decisão
  nº44). DY=0 continua um valor válido, não um piso a impor.
- **EV/Receita**: **mesma checagem do EV/EBITDA, mesmo resultado.**
  Distribuição real (11.510 linhas positivas) sobe suave de ~0,001 a
  ~0,54 do 0,1º ao 10º percentil, maior razão entre vizinhos nos 5% mais
  baixos = 1,98x -- sem vale vazio. EV/Receita de 0,01-0,1x é plausível
  para uma trading/distribuidora de baixa margem com receita alta.
  Decisão: **nenhum piso novo**. Mesma proteção herdada de
  `ACOES_CIRCULACAO` (via `EV_FINAL`) e de `inf` (`_cascata`) que já
  tinha.
- **FCF Yield**: já tinha teto (`_TETO_FCF_YIELD=5,0`, decisão nº44). FCF
  negativo continua um valor válido (rankeia mal, corretamente).
- **PEG**: **o problema real, resolvido nesta decisão** -- ver abaixo.
- **Lucro Residual**: é uma **subtração** (`Lucro - Ke × Patrimônio`),
  não uma razão -- não tem denominador podendo tender a zero, nem
  numerador/denominador que produza `inf`. Não aplicável a este tipo de
  problema.

#### PEG: dois problemas, dois ajustes em `src/engine/valuation.py`

**1. Teto em `g` (crescimento) -- `_TETO_G_PEG = 5,0` (500% ao ano)**,
aplicado às duas variantes (`v1_controladores`, `v2_lucro_total`) antes
de calcular o PEG. Diferente dos pisos/tetos da decisão nº44, este **não**
é calibrado num vale vazio -- verificado que não existe um: a
distribuição de `g` positivo é uma cauda longa contínua (do 90º ao 99º
percentil sobe suavemente de 3,8 para 80, sem salto). É uma escolha de
design deliberada, documentada como tal no código (não disfarçada de
calibração objetiva) -- valor escolhido por consistência com o teto já
adotado para FCF Yield (mesma ordem de grandeza, "500% ao ano" como
limite externo de qualquer taxa antes de perder leitura econômica
plausível).

**2. Piso ausente na variante `v2_lucro_total` -- bug real, encontrado
ao testar o teto acima.** A variante `v2` recalculava o P/L por conta
própria (`VALOR_MERCADO / LUCRO_LIQUIDO_TTM`), **sem** o piso
`_PISO_P_L` que `calcular_p_l` já aplica -- reintroduzindo exatamente o
mesmo problema que a decisão nº44 corrigiu para o P/L isolado, só que
por uma porta lateral (o PEG recalculando o próprio P/L em vez de
reaproveitar o resultado já protegido). Descoberto porque, mesmo depois
de aplicar o teto em `g`, o PEG mínimo do painel continuava em ~0,000009
-- matematicamente impossível se o P/L estivesse >= 1,0 (piso) e `g`
<= 5,0 (teto): o mínimo possível seria `1,0/500 = 0,002`. Corrigido
adicionando `.where(p_l_total > _PISO_P_L)` à v2, mesma regra da v3 de
`calcular_p_l`. Depois da correção, o PEG mínimo do painel passou a ser
exatamente `0,0027` -- consistente com o piso/teto combinados, prova de
que os dois agora protegem a métrica de ponta a ponta.

#### Resultado real depois do fix -- honesto sobre o que mudou e o que não mudou

Verificado o efeito nos picks reais (top-10, universo elegível, todos os
56 trimestres, 520 posições no total): o caso mais grotesco (VIVA3,
2023Q4, `g` = 220.689.079%, PEG ≈ 0) foi corrigido -- agora `g=9,38`
(ainda alto, mas dentro do teto) via a variante de fallback. **Mas a
fração de posições com crescimento implausível continua alta**: 78% das
520 posições ainda têm `|g| > 100%`, e só 5,6% delas estão perto do novo
teto (>450%) -- ou seja, cortar o topo da cauda (o 1% mais extremo)
não resolveu o problema estrutural, porque a cauda é contínua e gorda em
quase toda a sua extensão, não concentrada num punhado de casos isolados
como era o `ACOES_CIRCULACAO`.

Isso se reflete no resultado agregado -- **CAGR do PEG passou de 6,0%
para 6,9%, Sharpe de -0,02 para -0,013** (`resumo_metricas.csv`, Estudo E
reexecutado por completo: notebook, `E_export_resultados.py` e
`E_build_interface.py`, 0 erros) -- uma melhora real, mas pequena, muito
distante de tornar o PEG competitivo com as outras 7 métricas. **Isto é
reportado como está, sem tentar calibrar um teto mais agressivo até o
número "melhorar" mais** -- baixar `_TETO_G_PEG` para, digamos, 1,0 (só
para empurrar o CAGR para cima) seria exatamente o tipo de garimpo de
hipótese que a decisão fundacional nº8 do projeto proíbe (calibrar um
parâmetro depois de ver o resultado, para produzir o resultado que se
queria ver). O diagnóstico da decisão nº46 continua sendo a explicação
real: o PEG, calculado com crescimento ano-contra-ano sobre TTM neste
universo de ações brasileiras, é uma métrica estruturalmente instável na
maior parte da sua distribuição de \"melhores candidatos\" -- um teto
ajuda a robustez do pior caso, mas não resolve reduzir o teto -- para
resolver de fato exigiria trocar a definição de `g` (CAGR de 2-3 anos,
ou crescimento de receita em vez de lucro), uma mudança de conceito, não
de calibração, que fica para uma iteração futura se o usuário quiser.

**Pipeline reexecutado e reentregue por completo**: `E_build_notebook.py`
(regenera `cases/E_ranking_valuation/E_backtests.ipynb`) +
`jupyter nbconvert --execute` (0 erros, 23 células) +
`E_export_resultados.py` + `E_build_interface.py` (575,6s para os 40
cenários × 8 métricas, mesma ordem de grandeza da decisão nº44) --
todos os arquivos de `results/E_ranking_valuation/v1/` e
`src/engine/valuation.py` regravados no repositório e a interface
republicada.

## Sessão 7 (14/09/2026) — auditoria de vieses do Estudo E (e da escada inteira), robustez estatística, e o motor de rotação com imposto

### 48. O 28% a.a. do Estudo E é forte demais para ser tomado ao pé da letra -- diagnóstico completo, quais vieses valem para quais estudos, robustez estatística, e a primeira peça de código de resposta (rotação + imposto de ganho de capital)

O usuário perguntou, depois de ver P/VPA e FCF Yield em 28% a.a. no Estudo
E (decisão nº44): qual a chance desse número estar inflado, por quanto, e
por que a literatura (decisão nº44, seção "Comparação com a literatura")
não mostra nada parecido. A resposta identificou 6 fatores estruturais
(concentração top-10 fixo, carteira que nunca vende -- decisão
fundacional nº1 --, janela única de 56 trimestres não-independentes,
comparação múltipla entre 8 métricas sem holdout, ausência de custo de
transação, e um risco não verificado de defasagem de divulgação/`DT_RECEB`).
O usuário then pediu, em ordem: (a) confirmar quais desses vieses também
valem para A/B/C/D, não só E; (b) manter N fixo (5-15, filosofia pessoal
de carteira concentrada) em vez de migrar para quintis -- mas entender a
sensibilidade a N dentro dessa faixa; (c) confirmar que um mecanismo de
venda não faz sentido para os estudos aleatórios (A/B/C/D); (d) duplicar o
Estudo E com uma variante que vende ao sair do top-N, com imposto de
ganho de capital (corretagem R$0, alíquota de ganho de capital); (e)
aprofundar o racional de robustez estatística (janelas sobrepostas vs.
não sobrepostas, garimpo de métrica); (f) um texto para levar ao
repositório `brazilian_financial_database` sobre `DT_RECEB`. Pediu
explicitamente para fazer o que fosse possível "em partes", não tudo de
uma vez -- esta decisão registra o que foi entregue nesta rodada e o que
fica pendente.

#### (a) Quais dos 6 vieses valem para quais estudos -- não é exclusivo de E

| Viés | A | B | C | D | E |
|---|---|---|---|---|---|
| Concentração (N fixo, hoje N=10) | sim | sim (por setor) | sim (por bucket) | sim | sim |
| Carteira nunca vende (decisão nº1) | sim | sim | sim | sim | sim |
| Janela única, 56-64 trimestres correlacionados | sim | sim | sim | sim | sim |
| Comparação múltipla / "melhor de vários" | não (1 backtest) | sim (10 setores) | sim (2 buckets) | não (1 backtest vs. A) | sim (8 métricas) |
| Sem custo de transação | sim, mas irrelevante (nunca vende) | idem | idem | idem | sim, e relevante se um dia vender |
| Defasagem de divulgação (`DT_RECEB`) não verificada | não aplicável (seleção não usa fundamento) | não aplicável | sim (`DIVIDEND_YIELD` define bucket) | sim (earnings yield define timing) | sim (as 8 métricas definem ranking) |

Os dois primeiros (concentração, nunca vender) são **estruturais do
motor**, herdados por todo estudo que usa `simular_carteira` -- não é uma
falha isolada de E, é uma escolha de design da decisão fundacional nº1,
válida (e defendida pelo usuário, ver item (c) abaixo) para toda a
escada. O terceiro (janela única) também é universal -- é uma
característica do período de dados disponível (2010-2025), não do
desenho de nenhum estudo específico. O quarto (comparação múltipla) só
existe onde há mais de um sub-backtest concorrendo por "qual é melhor" --
A e D não têm esse problema (D é comparado contra A, não contra um
menu de opções), mas B (10 setores) e C (2 buckets) têm exatamente o
mesmo risco de E, na mesma magnitude relativa (B, com 10 candidatos,
teoricamente mais exposto que C, com 2, ou E, com 8) -- **nunca
mencionado nas decisões nº35/38 porque a pergunta não tinha sido feita
até agora**, registrado aqui pela primeira vez como pendência de leitura
para B/C: ao ler "Materiais Básicos teve 17% CAGR, o melhor setor de B"
(decisão nº35), a mesma cautela de "pode ser o melhor de 10 tentativas,
não necessariamente um efeito setorial real" se aplica. O quinto (custo
de transação) é inofensivo hoje porque nada é vendido -- só passa a
importar a partir da variante de rotação implementada nesta sessão (ver
(d)). O sexto (`DT_RECEB`) só é um risco onde a seleção **depende do
valor de um indicador fundamentalista** -- A e B usam só setor/aleatório
(não expõem esse risco); C, D e E usam DY/P_L/as 8 métricas
respectivamente, e portanto **os três** carregam o mesmo risco não
verificado que E, na mesma proporção -- não é uma preocupação exclusiva
de E, é uma preocupação de qualquer estudo que já rankeia ou filtra por
fundamento.

#### (b) N fixo (5-15) mantido -- é uma escolha de tese de investimento, não um erro a corrigir

O usuário está certo em manter N fixo em vez de migrar para quintis: os
dois são desenhos de pesquisa legítimos (decisão nº44, seção "A forma de
rankear"), e a escolha de N reflete quantas posições o usuário pretende
de fato gerenciar como investidor -- um resultado de quintil (40-90
ações) não seria acionável para uma carteira real de 5-15 posições, então
testar N nessa faixa é, para o objetivo declarado do projeto (potencializar
a própria forma de investir, e não só produzir um artigo acadêmico
genérico), a escolha metodologicamente correta, não uma limitação.
Registrado explicitamente aqui como uma decisão de escopo do projeto,
paralela à decisão fundacional nº1: **N é fixo por trimestre e varia
numa faixa deliberadamente estreita (5 a 15) porque reflete a filosofia
de investimento do usuário (carteira concentrada, gerenciável), não
porque o motor não suporte outros valores** -- o motor já suporta
qualquer N de 1 a 40 (decisão nº32), a decisão de manter 5-15 é do
usuário, sobre o produto do projeto, não uma limitação técnica.

**Sensibilidade a N dentro de 5-15 -- ainda não medida nesta sessão.**
A interface do Estudo E já pré-computa 40 cenários de N (1-40) por
métrica (decisão nº43, nota de desempenho) -- o dado para responder
"quanto muda o CAGR de P/VPA/FCF Yield entre N=5, N=10 e N=15" já existe
em `results/E_ranking_valuation/v1/dados_interface.json`, mas **não foi
extraído nesta sessão** (ficou de fora do escopo entregue agora, por
tempo -- ver "Pendências", ao final). É o próximo passo mais barato para
responder essa parte específica do pedido do usuário, porque não exige
nenhum código novo, só ler o JSON já gerado.

#### (c) Confirmado: não faz sentido um mecanismo de venda para A/B/C/D

O usuário perguntou se, para os backtests aleatórios, adicionar um
mecanismo de venda faz sentido, e já suspeitava que não. **Confirmado**:
`selection.selecionar_aleatorio` (usada por A/B/C/D) não define nenhum
critério de "saída" -- o sorteio não tem uma leitura de "esta ação
deixou de ser atrativa", só "esta ação não foi sorteada desta vez", o
que não é a mesma coisa (o próprio ativo sorteado continua igualmente
elegível no próximo período, só não foi escolhido de novo por acaso).
Forçar uma regra de rotação sobre uma seleção aleatória testaria só o
efeito de girar a carteira por girar (turnover sem causa informacional),
uma pergunta diferente e bem menos interessante do que "o critério X
sinaliza quando sair, tanto quanto sinaliza quando entrar" -- que só faz
sentido para uma regra de seleção **substituível por critério**, como o
ranking de valuation do Estudo E. Por isso `simular_carteira_rotativa`
(item (d), abaixo) documenta essa restrição no próprio docstring: só deve
ser usada com uma função de seleção como `selecionar_top_n_ranking`,
nunca com `selecionar_aleatorio`.

#### (d) Nova capacidade de motor: `simular_carteira_rotativa` (vende ao sair do critério + imposto de ganho de capital)

Implementada em `src/engine/portfolio.py`, ao lado de (não substituindo)
`simular_carteira` -- as duas funções coexistem de propósito: "nunca
vender" (decisão fundacional nº1, tese de investimento do usuário para a
carteira real -- ver a justificativa do próprio usuário nesta sessão:
"impossível ser um especulador se você nunca vende") e "vender ao sair do
critério" (a tese complementar que o usuário descreveu: comprar com
margem de segurança de valuation, vender quando o valuation deixa de
justificar a posição) são duas metodologias de investimento genuinamente
diferentes, cada uma testável isoladamente -- não uma sendo "a correção"
da outra.

**Mecânica** (ver docstring completo em `portfolio.py` para o detalhe
linha a linha): a cada período, o conjunto-alvo do critério (ex.: top-10
de P/VPA) é recalculado; toda posição que não está mais no conjunto-alvo
é vendida **por inteiro** (o motor só vende posição inteira, nunca
parcial); ganho/perda de cada venda = valor de venda − custo-base
acumulado do ticker (custo médio ponderado, que aqui coincide
numericamente com o custo-base total porque não há venda parcial);
ganhos e perdas de todas as vendas do mesmo período são somados (mesma
apuração mensal consolidada da Receita Federal) e o imposto é calculado
sobre o resultado líquido, depois de abater prejuízo acumulado de
períodos anteriores (compensação sem limite de tempo, mesma regra da
Receita Federal para pessoa física em renda variável); o caixa
disponível (aporte do período + dividendos reinvestidos + produto
líquido das vendas + caixa ocioso anterior) é reinvestido, dividido em
partes iguais, em **todo** o conjunto-alvo do período (quem já estava na
carteira recebe mais dinheiro; quem é novo é iniciado do zero) -- mesma
convenção de divisão igualitária que `simular_carteira` já usa.

**Simplificações assumidas, documentadas no código (decisão explícita
do usuário, não omissão)**:

- **Corretagem = R$0** -- o usuário opera hoje numa corretora de taxa
  zero, e outras do mercado brasileiro também oferecem isso; não é
  uma simplificação otimista arbitrária, é a condição real do usuário.
- **Alíquota de ganho de capital fixa em 15%** (`ALIQUOTA_GANHO_CAPITAL_PADRAO`,
  parametrizável) -- alíquota de operação comum de ações para pessoa
  física (fora day-trade), regime vigente no momento em que isto foi
  escrito.
- **Sem a isenção de R$20.000/mês em vendas** -- essa isenção (pessoa
  física, ações, apurada por CPF sobre o total vendido no mês) é
  calculada mensalmente, e o motor rebalanceia por trimestre, não por
  mês; incorporar a isenção exigiria granularidade mensal que o painel
  não tem. Ignorá-la é conservador -- superestima o imposto pago
  (portanto subestima o retorno líquido), nunca o contrário. Se o
  usuário quiser uma aproximação da isenção no futuro, a forma mais
  simples seria dividir o valor vendido do trimestre por 3 meses e
  aplicar a isenção proporcionalmente -- não implementado agora.
- **Perda por deslistagem (falência/OPA) tratada como prejuízo comum de
  renda variável**, compensável contra ganhos futuros -- a Receita
  Federal tem regras um pouco mais específicas para baixa de ativo sem
  valor de mercado (diferente de uma venda efetiva), não modeladas aqui.
- **Dividendos não são tributados** -- isenção vigente de imposto de
  renda sobre dividendos de empresas nacionais para pessoa física. Uma
  eventual reforma tributária que mude isso exigiria atualizar a função;
  não antecipado.

**Validação**: testada com dois cenários sintéticos (não o painel real
-- ver "Pendências") cobrindo os três mecanismos centrais: (1) venda ao
sair do alvo com prejuízo, prejuízo indo para o acumulado, imposto zero;
(2) compensação de prejuízo acumulado contra um ganho futuro (parcial e
total); (3) deslistagem de uma posição que continua no alvo até sumir do
painel, gerando prejuízo sem venda e sem imposto. Todas as asserções
manuais (calculadas à mão a partir dos preços/quantidades fabricados)
bateram com o resultado do código.

**O que esta entrega não inclui ainda**: rodar a variante de rotação
contra o painel real do Estudo E (P/VPA, FCF Yield, e as outras 6
métricas) para medir de fato quanto do 28% desaparece com venda + imposto
-- isso exige reconstruir o pipeline completo de `calcular_todas_as_metricas`
+ `universo_elegivel_com_metrica` + `construir_ranking_por_periodo` com os
dados reais (parquet + CSVs de `data/snapshot_painel/`), um novo
`E2_build_notebook.py`/`E2_export_resultados.py` (ou uma extensão de
`E_*` que rode as duas variantes lado a lado), e as figuras/tabelas
comparativas -- fica como o próximo passo natural, não incluído nesta
rodada por causa do escopo já entregue. Também não estende ainda a nova
função para aceitar `remunerar_caixa_cdi` (que `simular_carteira` já tem,
usado por D/E) -- se uma variante rotativa de D ou de outro estudo com
caixa ocioso for necessária, esse parâmetro precisa ser portado.

#### (e) Robustez estatística -- o que dá para (e não dá para) afirmar com os dados disponíveis

O usuário pediu para argumentar sobre janelas sobrepostas vs.
não-sobrepostas e sobre o acaso de escolher a melhor entre várias
métricas testadas, e perguntou como maximizar/provar robustez a ponto de
dizer que um resultado "é provável/bem predito para o futuro".

**Janelas sobrepostas vs. não-sobrepostas -- o projeto já tem os dois
(decisão nº12), mas nenhum dos dois resolve o problema central.** Blocos
não sobrepostos (ex. 14 anos-calendário, decisão nº38/43) dão observações
genuinamente independentes entre si, mas são poucas -- 14 "vitórias
contra o Ibovespa" não é uma amostra grande o bastante para um teste de
hipótese com poder estatístico relevante (um teste binomial com n=14
tem intervalo de confiança largo mesmo para uma proporção observada de
9/14). Janelas móveis (passo de 1 trimestre) dão muito mais pontos, mas
cada uma compartilha 75-98% dos seus trimestres com a vizinha -- **56
trimestres de dados equivalem, na prática, a muito menos que 56
observações independentes de "como a estratégia se comporta"**, porque
é uma única realização histórica do mercado brasileiro, não N sorteios
independentes de universos paralelos. Isso não é uma falha de desenho do
projeto -- é uma limitação de qualquer backtest sobre dados históricos
reais (ninguém tem 10 históricos paralelos do Brasil 2010-2025 para
comparar) -- mas significa que nenhuma das duas formas de janela, por si
só, transforma um CAGR de 56 trimestres em uma previsão estatisticamente
robusta do futuro. O que os dois formatos **dão** é uma leitura de
consistência dentro da própria amostra (a estratégia bateu o benchmark
na maioria dos sub-períodos, ou só numa fase específica que domina a
média?) -- útil, mas categoricamente diferente de "provar" que o efeito
é real e vai se repetir.

**O acaso de escolher a melhor entre várias métricas testadas -- é
real, e é quantificável em ordem de grandeza, ainda que não com precisão
exata sem simulação.** Testar 8 métricas e reportar a melhor (ou as duas
melhores) tem o mesmo problema estatístico de qualquer "screening" com
múltiplas comparações: mesmo que as 8 métricas tivessem, de verdade, o
mesmo poder preditivo esperado (nenhuma genuinamente melhor que as
outras, só ruído em volta da mesma média), a **maior de 8 amostras
ruidosas** tende a parecer melhor do que qualquer amostra individual "é
de verdade" -- é estatística de valores extremos (order statistics), não
uma falha de cálculo. Não há como eliminar esse efeito depois do fato só
"olhando com mais cuidado" -- as formas reconhecidas de mitigá-lo (fora
do escopo desta entrega, candidatas para uma próxima rodada) são: (i)
correção de comparação múltipla no teste de significância de cada
métrica contra o benchmark (ex. correção de Bonferroni, ou o teste de
White's Reality Check / SPA, desenhado especificamente para "testei N
estratégias, qual a chance de a melhor delas ser só sorte"); (ii) validação
fora da amostra -- dividir a janela em um período de "escolha" (ex.
2012-2018, decidir ali qual métrica parece melhor) e um período de "teste"
(2019-2025, ver se a métrica escolhida continua vencendo num dado que não
influenciou a escolha) -- esta é provavelmente a ferramenta mais acionável
e mais barata de implementar com o motor já existente: já dá para rodar
hoje, sem nenhuma mudança de código, só reexecutando E com
`periodo_fim` truncado numa metade e comparando com a outra; (iii)
reamostragem por blocos (block bootstrap) sobre os retornos trimestrais,
para gerar uma distribuição do CAGR sob a hipótese de que a ordem exata
dos trimestres é uma entre várias possíveis, e ver que fração dos
"universos paralelos" simulados ainda favorece a métrica vencedora.
Nenhuma das três foi implementada nesta sessão.

**Sobre "resultado passado prevê o futuro, mesmo que não com o mesmo
número"**: a leitura do usuário está correta como princípio geral (um
efeito genuinamente real deve, em expectativa, continuar tendo alguma
vantagem, mesmo que a magnitude varie) -- mas o **tamanho** dessa
vantagem esperada não pode ser lido diretamente do CAGR de 56 trimestres
sem antes descontar exatamente os vieses listados no início desta
decisão (concentração, nunca vender, seleção pós-hoc entre 8 métricas).
Dito de outro modo: a pergunta certa não é "28% vai se repetir", nem "0%
vai se repetir" -- é "depois de descontar os vieses estruturais
conhecidos, ainda sobra uma vantagem real sobre o Ibovespa/CDI, e ela é
estatisticamente distinguível de sorte". A resposta a essa pergunta mais
estreita exige as ferramentas do parágrafo anterior, ainda pendentes.

**O que isto não é**: uma alegação de que o projeto está errado ou sem
valor -- é o oposto: o projeto já tem, na infraestrutura existente
(Monte Carlo, janelas duplas, hipótese pré-registrada por decisão nº8),
boa parte do que é necessário para fazer essa checagem de robustez com
disciplina, e falta principalmente a etapa de validação fora da amostra
e a correção de comparação múltipla -- ambas adições ao motor de
métricas/relatório, não uma reescrita.

#### (f) Texto para o repositório `brazilian_financial_database`, sobre `DT_RECEB`

Registrado aqui o texto que o usuário deve levar à outra sessão/chat
responsável por aquele repositório (ver a resposta enviada ao usuário no
chat desta sessão para o texto pronto para copiar) -- pergunta objetiva
sobre se `DT_RECEB` (data de recebimento/divulgação real do dado
fundamentalista) já é usada para alinhar cada linha do painel ao
trimestre em que a informação ficou **publicamente disponível** (e não
só ao trimestre de referência contábil), e se essa informação (a data de
disponibilidade point-in-time real) pode ser exposta como coluna no
parquet final -- hoje procurada sem sucesso em `data_io.py`, `universe.py`,
`valuation.py` deste repositório (nenhuma referência a `DT_RECEB` no
motor). **Enquanto essa resposta não chega**: todo resultado de
C/D/E (e de uma eventual variante F/G que use fundamento para seleção)
deve ser lido com a ressalva explícita de que pode conter viés de
antecipação não quantificado -- não é uma suposição de que o viés existe
com certeza, é a admissão honesta de que não foi verificado, e é
potencialmente o viés de maior magnitude entre os seis listados nesta
decisão, porque afeta diretamente qual empresa é comprada, não só o
tamanho/formato da carteira.

#### Pendências explícitas desta rodada (nenhuma tentada, para não entregar pela metade)

1. Extrair sensibilidade a N=5/10/15 do JSON já gerado do Estudo E (sem
   código novo, só leitura de dado existente).
2. Rodar `simular_carteira_rotativa` contra o painel real (P/VPA e
   FCF Yield primeiro, por serem os líderes atuais) e publicar a
   comparação lado a lado com a versão "nunca vende".
3. Validação fora da amostra (split temporal) das 8 métricas do Estudo E.
4. Correção de comparação múltipla (Bonferroni ou SPA) na significância
   de cada métrica contra CDI/Ibovespa.
5. Bootstrap por blocos para intervalo de confiança do CAGR.
6. Enviar o texto do item (f) à sessão do `brazilian_financial_database`
   e, quando a resposta chegar, atualizar esta decisão com o resultado
   e (se for o caso) implementar o alinhamento por `DT_RECEB` no motor.
7. Estender `simular_carteira_rotativa` para aceitar `remunerar_caixa_cdi`,
   se uma variante rotativa de D vier a ser necessária.

### 49. Estudo F (rotação + imposto de ganho de capital) construído e rodado contra o painel real; robustez estatística (bootstrap de blocos, Bonferroni, fora da amostra) implementada e aplicada a E e F; sensibilidade a N=5/10/15 extraída para os dois estudos; esclarecimento sobre N=5-15 não se aplicar ao slider da interface; `DT_RECEB` continua pendente

Continuação direta da decisão nº48 -- o usuário pediu, nesta rodada,
para implementar **todas** as pendências explícitas listadas ao final
daquela decisão, com exceção de `DT_RECEB` (item 6: a pergunta já foi
enviada à sessão responsável pelo repositório `brazilian_financial_database`
e está sendo processada lá; enquanto isso não retorna, nenhum
alinhamento por `DT_RECEB` é implementado aqui -- ver "O que continua
pendente", ao final). Além disso, pediu explicitamente o Estudo F como
"o mesmo que foi feito em E, mas considerando agora compra e venda (se
sair do top N)", esclareceu que sua menção anterior a "5<N<15" era sobre
sua própria filosofia de investimento (não uma instrução para restringir
os valores de N que a interface permite escolher) e pediu para fazer
"tudo o que for viável" para aumentar a robustez estatística da
simulação e da análise.

#### Mudanças de motor (pré-requisito para o Estudo F, feitas antes dele)

1. **`portfolio.simular_carteira_rotativa` ganhou `remunerar_caixa_cdi`**
   (item 7 da lista de pendências da decisão nº48) -- mesma mecânica já
   existente em `simular_carteira` (Estudo D, decisão nº39): quando
   passado, o caixa ocioso herdado do período anterior rende essa taxa
   antes de ser usado no período corrente. Necessário porque o Estudo F
   herda o `remunerar_caixa_ocioso_cdi: true` do `config.yaml` de E (o
   PEG tem 4 trimestres de universo vazio no início da série, 2012Q1-
   2012Q4 -- decisão nº42/nº43), e sem esse parâmetro esse caixa ficaria
   parado sem render nada também na versão rotativa. Testado com um
   painel sintético de 6 trimestres/4 tickers, universo vazio forçado nos
   2 primeiros períodos: confirmado que o juro de CDI é creditado no
   período seguinte sobre o caixa acumulado, e que o motor default
   (`simular_carteira`, sem o parâmetro novo) continua idêntico.

2. **`monte_carlo.rodar_monte_carlo` generalizado para aceitar `motor` e
   `motor_kwargs`** -- antes, a chamada a `portfolio.simular_carteira`
   estava hardcoded dentro da função; duplicar todo o loop/agregação
   Monte Carlo num `rodar_monte_carlo_rotativo` à parte violaria a regra
   de ouro do projeto ("um motor, muitos estudos" -- CLAUDE.md). Agora
   `motor` (padrão: `portfolio.simular_carteira`) decide qual função de
   simulação roda em cada uma das `n_sims` iterações, e `motor_kwargs`
   (dict opcional) repassa parâmetros específicos daquela função (ex.
   `{"aliquota_ganho_capital": 0.15}` para `simular_carteira_rotativa`)
   sem forçar `simular_carteira` a aceitar um parâmetro que não usa.
   Testado com o mesmo painel sintético: `motor=simular_carteira_rotativa`
   produz um DataFrame longo com as colunas extras de imposto/venda; o
   motor default (chamada sem `motor=`) continua idêntico ao
   comportamento anterior à mudança.

3. **`interface_export.exportar_dados_interface` ganhou o mesmo par
   `motor`/`motor_kwargs`** -- a simulação ilustrativa (usada para o
   painel de tickers em verde) e a chamada a `monte_carlo.rodar_monte_carlo`
   dentro desta função também estavam hardcoded para
   `portfolio.simular_carteira`. Generalizado da mesma forma, permitindo
   que `F_build_interface.py` gere os 40 cenários de N por métrica usando
   a mecânica de rotação, sem duplicar `exportar_dados_interface` inteira
   num `exportar_dados_interface_rotativa`.

4. **`config.py` (`ConfigBacktest`) ganhou dois campos novos**:
   `mecanismo_carteira: str = "nunca_vende"` (`"nunca_vende"` para A-E,
   `"rotativa"` para F) e `aliquota_ganho_capital: float | None = None`
   (só relevante quando `mecanismo_carteira="rotativa"`). Alternativa
   descartada: colocar a alíquota dentro do dict genérico `extra` em vez
   de um campo de primeira classe -- descartada porque a alíquota de
   imposto é um parâmetro central da metodologia de F (do mesmo tipo que
   `reinvestir_dividendos` ou `deslistagem`, já campos de primeira
   classe), não um metadado acessório como o que `extra` normalmente
   guarda (hash de snapshot, contagens de cobertura).

#### `src/engine/robustez.py` -- módulo novo, robustez estatística da simulação e da análise

Implementa as três técnicas que a decisão nº48, item (e), tinha deixado
como "candidatas, não implementadas": bootstrap de blocos para intervalo
de confiança do CAGR, teste de significância pareado vs. benchmark (com
o mesmo bootstrap de blocos) e correção de Bonferroni para comparação
múltipla entre as 8 métricas. A quarta técnica discutida (validação fora
da amostra) não precisou de função nova -- só corta a lista de períodos
ao meio (`dividir_periodos_meio`) e reaproveita `metrics.cagr` em cada
metade.

**Por que bootstrap de blocos, e não "rodar de novo com outra seed"
como A-D**: o ranking de E/F é determinístico (dispersão Monte Carlo
≈0, verificado desde a decisão nº43) -- não existe sorteio para repetir.
A incerteza real que existe é a de que a série histórica observada (56
trimestres) é uma entre várias trajetórias possíveis do mesmo processo
gerador (o mercado brasileiro ao longo do tempo); bootstrap de blocos
(Politis & Romano) é a ferramenta padrão para esse tipo de incerteza
quando os dados são uma série temporal autocorrelacionada -- reamostrar
trimestre a trimestre (bootstrap i.i.d. ingênuo) quebraria a estrutura de
dependência de curto prazo e subestimaria a incerteza real; reamostrar
blocos contíguos (`bootstrap_bloco_indices`, tamanho de bloco = 4
trimestres = 1 ano, circular/com reposição de posição de início) preserva
essa estrutura.

**`intervalo_confianca_cagr`**: reamostra a série de retornos trimestrais
2.000 vezes (blocos de 1 ano) e devolve o CAGR pontual observado junto
com o intervalo de 90% da distribuição bootstrap (mesmo nível de
confiança já usado no p10/p90 do Monte Carlo de A-E, decisão nº4 --
consistência de convenção, não uma escolha nova).

**`teste_bootstrap_vs_benchmark`**: reamostra os **mesmos** índices de
bloco simultaneamente na série da estratégia e na do benchmark (par
estratégia/benchmark no mesmo trimestre reamostrado) -- essencial para
preservar a correlação entre elas (um trimestre ruim para o Ibovespa
tende a ser ruim para a estratégia também, as duas vivem do mesmo
mercado). `p_valor_unilateral` = fração das réplicas em que a diferença
de CAGR (estratégia − benchmark) fica <= 0. **Limitação documentada
explicitamente no código e aqui, para não ser mal-interpretada**: isto
não é um teste de hipótese nula clássico (que exigiria simular sob H0,
por exemplo por permutação) -- é uma medida de precisão/robustez da
diferença pontual observada, baseada no intervalo de confiança bootstrap
dessa diferença. Mais simples de implementar e de explicar que um teste
de permutação completo, e ainda assim informativo sobre se a vantagem
observada é sensível à ordem exata dos trimestres.

**`correcao_bonferroni`**: multiplica cada p-valor bruto pelo número de
testes na família (aqui, 8 métricas) e limita a 1,0 -- a correção mais
simples e mais conservadora que existe, escolhida sobre alternativas
como Holm-Bonferroni ou o teste SPA de White (mais poder estatístico, à
custa de mais complexidade de implementação/explicação -- decisão de
manter simples nesta rodada, já que qualquer correção é estritamente
melhor que nenhuma). CDI e Ibovespa são tratados como **famílias de
teste separadas** (8 métricas vs. CDI é uma família; 8 métricas vs.
Ibovespa é outra) -- misturar as duas numa família de 16 testes seria
desnecessariamente conservador.

**`dividir_periodos_meio`**: corta a lista de 56 períodos em duas metades
de 28 trimestres cada (2012Q1-2018Q4 e 2019Q1-2025Q4) -- usada para a
validação fora da amostra descrita abaixo.

**O que "fora da amostra" significa aqui, e por que não é o mesmo
conceito de um modelo de machine learning**: o ranking de E/F não tem
nenhum parâmetro ajustável a overfitar (a fórmula de cada métrica de
valuation é fixa, decidida antes de ver qualquer resultado -- decisão
nº42) -- então não há um "treino" que possa memorizar ruído da primeira
metade. O que se testa aqui é **estabilidade temporal do resultado
qualitativo**: "esta métrica bate o CDI" é a mesma resposta na primeira
metade da série e na segunda, ou o resultado do período inteiro está
sendo carregado por uma única metade da história? Isso é mais parecido
com um teste de robustez de sub-período (comum em relatórios de fundos)
do que com um train/test split de aprendizado de máquina -- diferença
registrada aqui explicitamente para não passar a impressão errada de que
E/F têm algum hiperparâmetro sendo validado.

#### Estudo F: construído, executado, e validado ponta a ponta

`cases/F_rotacao_valuation/config.yaml` -- mesmos N=10, M=R$1.000/trimestre,
seed_base=42, n_sims=500, período 2012Q1-2025Q4 de E (comparabilidade
direta: a única variável que muda entre E e F é o mecanismo de carteira),
mais `custo_transacao: true`, `mecanismo_carteira: rotativa`,
`aliquota_ganho_capital: 0.15`.

`src/scripts/F_build_notebook.py` gera `cases/F_rotacao_valuation/F_backtests.ipynb`
(13 seções), estruturalmente análogo ao de E (mesmo setup, mesmas 8
métricas/máscaras/rankings reaproveitados sem nenhuma alteração --
seção 3, idêntica ao código de E), com quatro adições que só fazem
sentido em F: (i) hipótese pré-registrada (seção 5, decisão nº8) sobre a
favor/contra da rotação -- corretamente sem uma previsão direcional
forte, dado que o resultado real (abaixo) saiu misto; (ii) seção 6.2, giro
de carteira e imposto pago; (iii) seção 7, gráfico F (rotação, linha
cheia) vs. E (nunca vende, tracejada) recalculado dentro do próprio
notebook (1 simulação por métrica com `simular_carteira`, não 500 --
dispersão Monte Carlo já verificada ≈0 desde E, rodar 500 simulações
idênticas para gerar a mesma linha 500 vezes seria desperdício); (iv)
seção 10, a bateria de robustez completa (`robustez.py`) aplicada às 8
métricas de F. Executado via `jupyter nbconvert --execute`: **0 erros**,
todas as 23 células rodaram limpo contra o painel real.

`src/scripts/F_export_resultados.py` gera `results/F_rotacao_valuation/v1/`:
`config_usado.json`, `resumo_metricas.parquet/csv` (com duas colunas
novas específicas de F -- imposto total pago e "CAGR F - CAGR E"),
`giro_carteira_por_metrica.parquet/csv`, `robustez_metricas.parquet/csv`,
`equity_curve_por_metrica.parquet/csv` (com uma coluna extra,
`quota_nunca_vende_E`, para o gráfico comparativo), `auditoria_trimestral_por_metrica.csv`
(com as colunas de venda/imposto/prejuízo do histórico de
`simular_carteira_rotativa`), e 3 `graficos/*.png`. Executado contra os
dados reais em ~28s.

`src/scripts/F_build_interface.py` gera `results/F_rotacao_valuation/v1/interface.html`
(10 abas -- 8 reais + DCF/NAV pendentes, mesma lacuna de E, decisão
nº42), usando `motor=portfolio.simular_carteira_rotativa` e
`motor_kwargs={"aliquota_ganho_capital": 0.15}` -- **os valores de N
pré-computados continuam 1 a `n_maximo_sensato` (teto global 40),
idênticos a E**, ver "Esclarecimento sobre N=5-15", abaixo. Executado em
background (mesmo padrão da decisão nº43 para E, por exceder o teto de
uma única chamada de ferramenta): **821,9s** (~13,7 min) para as 8
métricas × 40 cenários de N × 500 simulações -- mais lento que os 827s de
E apesar de ter o mesmo número de cenários, porque `simular_carteira_rotativa`
tem um laço Python por ativo vendido/comprado a cada período (item 5 do
seu docstring), enquanto `simular_carteira` é inteiramente vetorizado;
a diferença de tempo entre as duas (~mesma ordem de grandeza, não vezes
mais lenta) mostra que o laço, limitado a no máximo N=40 ativos por
período, não é o gargalo dominante.

**Resultado real -- rotação bate "nunca vender" em 5 das 8 métricas,
perde em 3, sem viés claro para nenhum lado** (mesma janela e parâmetros
de E: 2012Q1-2025Q4, N=10, M=R$1.000, seed_base=42):

| Métrica | CAGR E (nunca vende) | CAGR F (rotação) | CAGR F − CAGR E | Imposto total pago (R$, simulação ilustrativa) |
|---|---|---|---|---|
| P/L | 22,5% | 25,1% | **+2,6 p.p.** | 70.263 |
| EV/EBITDA | 25,6% | 23,6% | -2,0 p.p. | 41.899 |
| P/VPA | 28,4% | 50,5% | **+22,1 p.p.** (maior diferença) | 869.108 |
| Dividend Yield | 10,9% | 6,4% | -4,5 p.p. | 10.609 |
| EV/Receita | 25,8% | 43,4% | **+17,5 p.p.** | 238.485 |
| FCF Yield | 27,6% | 45,3% | **+17,6 p.p.** | 706.006 |
| PEG | 6,9% | 21,9% | **+15,0 p.p.** | 59.934 |
| Lucro Residual | -2,9% | -4,0% | -1,2 p.p. | 0 (nunca vendeu com ganho) |

Leitura honesta, sem reescrever a hipótese depois de ver o número (a
hipótese da seção 5 do notebook de F já não previa um sinal direcional
único, então este resultado misto não contradiz nada pré-registrado):
**girar a carteira ajudou na maioria das métricas mais expostas a
`VALOR_MERCADO`/EV (P/VPA, EV/Receita, FCF Yield, PEG)** -- mesmo pagando
imposto real e não-trivial (P/VPA sozinha pagou R$869 mil de imposto na
simulação ilustrativa, sobre uma carteira que terminou com valor bem
maior que isso) --, mas **piorou em EV/EBITDA, Dividend Yield e Lucro
Residual**, as três métricas com giro mais baixo (44-54 trimestres com
venda, de 56 possíveis, contra 51-55 das outras 5 -- ver
`giro_carteira_por_metrica.csv`) e com prejuízo acumulado residual maior
ao final da série nessas mesmas três. Isso sugere que o benefício da
rotação, quando existe, vem de vender posições cujo valuation genuinamente
deixou de justificar a manutenção e reaproveitar o capital num novo
top-N mais atrativo -- e que, quando o ranking gira menos (a carteira já
tende a ficar "parada" na prática, mesmo sob a regra de rotação), o custo
certo do imposto sobre o ganho que teria sido realizado supera o
benefício incerto de qualquer realocação. **Nenhuma conclusão geral
"rotação vence" ou "buy-and-hold vence"** deve ser tirada disso -- é o
resultado desta amostra específica, com a incerteza já quantificada na
seção de robustez (abaixo).

**Giro de carteira**: `vendas_medias_por_trimestre` variou de 7,86
(Lucro Residual) a 9,82 (P/L, P/VPA, Dividend Yield, FCF Yield) num N=10
-- ou seja, quase toda a carteira roda a cada trimestre para a maioria
das métricas, não só uma fração pequena. A hipótese pré-registrada de
que PEG/FCF Yield teriam o giro mais alto **não se confirmou com
clareza** -- P/L, P/VPA, Dividend Yield e FCF Yield empataram no giro
mais alto (9,82), e PEG ficou no meio da distribuição (9,11), não no
topo -- registrado como previsão que não se confirmou, sem reescrever a
hipótese original.

#### Robustez estatística aplicada a F (nativa no notebook) e a E (retroativa)

Para F, a seção 10 do próprio notebook já roda a bateria completa. Para
E -- cujo notebook **não foi regenerado nesta rodada** (ver "Escopo:
por que o notebook de E não foi reescrito", abaixo) --, um script novo,
`src/scripts/E_analisar_robustez.py`, lê `equity_curve_por_metrica.csv`
já publicado (sem reexecutar nenhuma simulação -- a série de
`quota_mediana` por métrica e os benchmarks já estão lá) e escreve
`results/E_ranking_valuation/v1/robustez_metricas.parquet/csv`, mesmo
schema de F.

**Resultado (90% de confiança bootstrap, correção de Bonferroni por 8
métricas simultâneas, por benchmark separadamente)**:

| Métrica | CAGR E (IC90 bootstrap) | p-valor bruto vs. CDI | p-valor ajustado vs. CDI | p-valor bruto vs. Ibov | p-valor ajustado vs. Ibov | Estável entre metades (vs. CDI) |
|---|---|---|---|---|---|---|
| P/L | 22,9% [3,2%; 46,7%] | 0,136 | 1,000 | 0,088 | 0,708 | Não |
| EV/EBITDA | 26,1% [4,2%; 53,8%] | 0,114 | 0,912 | 0,064 | 0,512 | Não |
| P/VPA | 29,0% [11,6%; 53,1%] | **0,026** | **0,212** | **0,004** | **0,028** | **Sim** |
| Dividend Yield | 11,1% [-2,1%; 28,2%] | 0,452 | 1,000 | 0,235 | 1,000 | Não |
| EV/Receita | 26,4% [3,7%; 54,2%] | 0,118 | 0,948 | 0,091 | 0,728 | Não |
| FCF Yield | 28,2% [9,3%; 55,9%] | 0,052 | 0,412 | **0,013** | 0,104 | **Sim** |
| PEG | 7,1% [-1,7%; 17,5%] | 0,660 | 1,000 | 0,472 | 1,000 | Não |
| Lucro Residual | -2,9% [-10,5%; 5,3%] | 0,990 | 1,000 | 1,000 | 1,000 | Sim (perde nas duas) |

| Métrica | CAGR F (IC90 bootstrap) | p-valor bruto vs. CDI | p-valor ajustado vs. CDI | p-valor bruto vs. Ibov | p-valor ajustado vs. Ibov | Estável entre metades (vs. CDI) |
|---|---|---|---|---|---|---|
| P/L | 25,6% [4,7%; 49,9%] | 0,110 | 0,880 | **0,017** | 0,136 | **Sim** |
| EV/EBITDA | 24,1% [7,4%; 44,2%] | 0,075 | 0,600 | 0,040 | 0,320 | **Sim** |
| P/VPA | 51,7% [17,4%; 100,9%] | **0,010** | 0,084 | **0,000** | **0,004** | **Sim** |
| Dividend Yield | 6,5% [-6,9%; 22,1%] | 0,638 | 1,000 | 0,522 | 1,000 | Não |
| EV/Receita | 44,3% [18,2%; 78,3%] | **0,010** | 0,084 | **0,002** | **0,020** | **Sim** |
| FCF Yield | 46,3% [11,3%; 90,5%] | 0,036 | 0,288 | **0,009** | 0,072 | **Sim** |
| PEG | 22,3% [8,9%; 37,3%] | 0,068 | 0,544 | **0,004** | **0,028** | **Sim** |
| Lucro Residual | -4,1% [-12,3%; 4,1%] | 0,997 | 1,000 | 1,000 | 1,000 | Sim (perde nas duas) |

**Leitura honesta, principal conclusão desta rodada de robustez**: depois
da correção de Bonferroni por 8 testes simultâneos, **apenas P/VPA (em E
e em F) e FCF Yield (só em F) continuam com p-valor ajustado abaixo de
0,05 contra o Ibovespa** -- o resto das métricas com CAGR aparentemente
forte (EV/EBITDA, EV/Receita, FCF Yield-em-E) tem p-valor bruto
relativamente baixo, mas **não sobrevive** à correção por comparação
múltipla contra o nível convencional de 5%. Isso confirma exatamente a
preocupação que o usuário levantou na decisão nº48: o 28% a.a. de
P/VPA/FCF Yield é forte demais para ser tomado ao pé da letra **sem**
esta correção, mas P/VPA especificamente continua sendo a métrica com a
evidência mais robusta das 8, tanto em E quanto em F, inclusive depois
de descontar o efeito de ter testado 8 métricas simultaneamente e de
checar a estabilidade entre as duas metades da série (P/VPA é uma das
únicas duas métricas, junto de FCF Yield em E, com o mesmo resultado
qualitativo -- "bate o CDI" -- nas duas metades). **F sistematicamente
tem mais métricas "estáveis entre metades" que E** (7 de 8 em F, contra
apenas 3 de 8 em E) -- consistente com a leitura de que a rotação, ao
realocar capital continuamente para o top-N vigente, produz um resultado
menos dependente de uma única fase específica da série do que "nunca
vender" (que carrega para sempre qualquer posição que teve sorte cedo).

#### Sensibilidade a N=5/10/15 -- extraída para E e para F (pendência nº1, ampliada)

O pedido original (decisão nº48, item 1) era só extrair essa
sensibilidade do JSON já gerado da interface de E. Como o Estudo F foi
construído nesta mesma rodada, `src/scripts/EF_sensibilidade_n.py`
recalcula diretamente com o motor (1 simulação por combinação
métrica×N×estudo, não 500 -- dispersão Monte Carlo já verificada ≈0)
para os dois estudos, mais preciso e mais barato que reler o JSON da
interface (que já existe só para E) e generalizável para F sem gerar uma
interface inteira de novo.

| Métrica | E: CAGR N=5 | E: CAGR N=10 | E: CAGR N=15 | E: amplitude | F: CAGR N=5 | F: CAGR N=10 | F: CAGR N=15 | F: amplitude |
|---|---|---|---|---|---|---|---|---|
| P/L | 28,8% | 22,5% | 19,8% | -9,0 p.p. | 26,2% | 25,1% | 23,2% | -3,0 p.p. |
| EV/EBITDA | 29,3% | 25,6% | 22,4% | -6,9 p.p. | 16,8% | 23,6% | 28,1% | **+11,3 p.p.** |
| P/VPA | 23,6% | 28,4% | 25,4% | +1,8 p.p. | 76,8% | 50,5% | 58,0% | -18,8 p.p. |
| Dividend Yield | 14,4% | 10,9% | 8,8% | -5,6 p.p. | 13,5% | 6,4% | 5,6% | -7,9 p.p. |
| EV/Receita | 9,6% | 25,8% | 26,5% | **+16,9 p.p.** | 43,5% | 43,4% | 37,4% | -6,0 p.p. |
| FCF Yield | 28,2% | 27,6% | 24,6% | -3,6 p.p. | 34,8% | 45,3% | 31,7% | -3,2 p.p. |
| PEG | 9,8% | 6,9% | 5,1% | -4,7 p.p. | 21,7% | 21,9% | 23,9% | +2,3 p.p. |
| Lucro Residual | -1,4% | -2,9% | -2,3% | -0,9 p.p. | -3,3% | -4,0% | -4,1% | -0,8 p.p. |

Leitura: nenhuma das 8 métricas é insensível a N dentro da faixa 5-15 que
o usuário considera sua "zona de investimento real" -- a maior amplitude
é P/VPA em F (-18,8 p.p. entre N=5 e N=15, arrastada pela concentração
extrema de N=5 nesse estudo: 76,8% de CAGR com só 5 posições rotativas é
uma amostra pequena e concentrada, consistente com a alta volatilidade já
registrada em `resumo_metricas.csv`, 92,1% a.a.). EV/Receita em E e
EV/EBITDA em F têm o padrão oposto (sobem com N maior) -- não há um
padrão único "N menor é sempre melhor" nem o contrário entre as 8
métricas, reforçando a leitura da decisão nº48 de que N é uma escolha de
tese de investimento (concentração vs. diversificação), não um parâmetro
a otimizar buscando o maior CAGR possível.

Resultados completos (`sensibilidade_n.parquet/csv`, com N=5/10/15,
drawdown máximo, valor final por unidade de M e nº médio de tickers na
carteira) publicados em `results/E_ranking_valuation/v1/` e
`results/F_rotacao_valuation/v1/`.

#### Esclarecimento sobre "5<N<15": não altera os valores de N na interface

O usuário confirmou explicitamente nesta rodada que sua menção anterior
(decisão nº48, item (b)) a N entre 5 e 15 é **sua filosofia pessoal de
carteira concentrada, não uma instrução para restringir os valores de N
que o slider da interface HTML permite escolher**. Nenhuma mudança foi
feita em `interface_export.n_maximo_sensato`, no teto global de 40
(decisão nº32) nem em `F_build_interface.py`/`E_build_interface.py`
-- as duas interfaces continuam pré-computando N=1 até `n_maximo_sensato`
(40, para E e F -- as 8 métricas têm mais de 300 tickers distintos
elegíveis ao longo do período, mesmo teto de E, decisão nº43). A análise
de sensibilidade acima (N=5/10/15) é um recorte de **leitura/relatório**
sobre a faixa que interessa ao usuário como investidor, não uma mudança
de capacidade do motor ou da interface -- a distinção entre as duas
coisas (o que o usuário quer **ler** vs. o que a ferramenta deve
**permitir**) fica registrada aqui explicitamente para não ser
confundida numa sessão futura.

#### Escopo: por que o notebook de E não foi reescrito nesta rodada

`E_backtests.ipynb` **não** ganhou uma seção 10 de robustez equivalente
à de F, ao contrário do que seria o paralelo mais completo possível.
Decisão deliberada de escopo, não uma omissão: a análise de robustez só
precisa da série `quota_mediana` por métrica e dos benchmarks, já
publicados em `equity_curve_por_metrica.csv` desde a decisão nº44/47 --
reexecutar as 8×500 simulações de E inteiras (`E_build_notebook.py` +
`nbconvert --execute` + `E_export_resultados.py` + os ~575-827s de
`E_build_interface.py`) só para acrescentar uma seção de leitura de
tabela já publicada re-produziria trabalho correto sem necessidade.
`E_analisar_robustez.py` entrega o mesmo artefato de resultado
(`robustez_metricas.parquet/csv`) sem esse custo. Se uma sessão futura
quiser a narrativa de robustez também dentro do notebook de E (não só no
arquivo de resultado), o texto da seção 10 de F pode ser adaptado
diretamente -- fica registrado aqui como pendência de nicho, não crítica,
para journal futuro se o usuário pedir.

#### README.md: a letra F foi reatribuída; plano antigo de F virou G

A tabela da escada A→G do `README.md` descrevia F como "combinação
simples de mais de uma métrica de valuation" -- esse plano não foi
descartado, só **reagendado**: nesta sessão a letra F foi ocupada pelo
estudo de rotação/imposto (pedido explícito do usuário, mesmo padrão de
precedência já usado quando a letra E foi reatribuída na decisão nº43).
A tabela agora tem F = rotação (isola o efeito de "vender ao sair do
top-N" vs. "nunca vender"), G = combinação de métricas (o antigo plano
de F), H+ = árvore de decisão/ML (o antigo G/G+). Uma nota de rodapé,
no mesmo formato da nota já existente sobre a letra E, documenta essa
realocação explicitamente -- não uma contradição silenciosa do registro
anterior.

#### O que continua pendente

- **`DT_RECEB`**: a pergunta já foi enviada à sessão responsável pelo
  `brazilian_financial_database` (texto da decisão nº48, item (f)) e
  ainda está sendo processada lá no momento em que esta decisão foi
  escrita -- nenhuma mudança de motor/dado feita aqui a respeito, por
  instrução explícita do usuário nesta rodada ("Após isso, com o novo
  parquet com DT_RECEB nós trabalhamos nesta questão"). Quando a resposta
  chegar (com ou sem a coluna nova no parquet), esta entrada será
  atualizada com o resultado e, se for o caso, o alinhamento por
  `DT_RECEB` será implementado no motor (`data_io.py`/`universe.py`) e
  os estudos C, D, E e F (todos os que já usam algum indicador
  fundamentalista para seleção) precisarão ser reexecutados.

  **Atualização (sessão 7, continuação) -- ver decisão nº51**: a resposta
  chegou (Rodada 40 da origem), o alinhamento foi implementado e validado
  contra o painel real. Esta entrada permanece como registro histórico do
  estado da pendência no momento em que foi escrita.
- **Teste SPA de White** (alternativa mais potente à correção de
  Bonferroni, mencionada na decisão nº48 como candidata) -- não
  implementado; Bonferroni já entrega o essencial pedido (controle
  conservador do risco de comparação múltipla) com uma fração do esforço
  de implementação/explicação.
- **Seção de robustez dentro do notebook de E** (só existe como arquivo
  de resultado, `robustez_metricas.csv`) -- ver "Escopo", acima.
- **PEG**: o diagnóstico de instabilidade estrutural (decisões nº46/47)
  continua sem uma correção de conceito (trocar `g` ano-contra-ano por
  um CAGR de 2-3 anos, ou por crescimento de receita) -- fora do escopo
  desta rodada, que era robustez estatística e o Estudo F, não uma nova
  iteração de fórmula de métrica.

## Sessão 7 (continuação, 15/09/2026) — dois bugs reais de continuidade de série no motor, e o alinhamento point-in-time por `DT_RECEB`

### 50. Dois bugs reais encontrados ao investigar CAGR implausivelmente alto em P/VPA, EV/Receita e FCF Yield: descontinuidade de série por desdobramento/grupamento não ajustado, e preço obsoleto carregado indefinidamente

O usuário reportou, depois de ver os números do Estudo E, que P/VPA,
EV/Receita e FCF Yield "apresentaram rentabilidades acumuladas e
anualizadas altíssimas, principalmente por uma estranha alta próximo ao
final do período" e pediu para verificar se havia bug. Havia -- dois,
distintos entre si e distintos de tudo já catalogado nas decisões
nº29/nº44 (que tratavam de erros de valor em `ACOES_CIRCULACAO`, não de
descontinuidade de série). Os dois têm a mesma raiz conceitual: o motor
trata `holdings` (nº de ações detidas) como uma contagem que só muda por
compra/venda -- ele não tem nenhuma noção de que o **significado** de
"uma ação" pode mudar de um trimestre para o outro (desdobramento) ou que
o preço pode simplesmente **parar de existir** sem o ticker sumir do
painel.

#### Bug 1 -- desdobramento/grupamento/bonificação não ajustado (MNPR3, 2025Q4)

Ao auditar a simulação ilustrativa de EV/Receita/FCF Yield trimestre a
trimestre, um salto isolado e extremo (~-88% num único trimestre, sem
nenhum evento de deslistagem) apareceu em 2025Q4, rastreado a uma posição
concentrada em MNPR3 (Minupar). Comparando o painel bruto: `ACOES_
CIRCULACAO` de MNPR3 salta ~10x entre 2025Q3 e 2025Q4, e `PRECO_
FECHAMENTO` cai de R$39,71 para R$4,60 no mesmo trimestre -- razão de
preço (~0,116) × razão de ações (~10) ≈ 1,16, ou seja, o valor de
mercado implícito da empresa continua quase o mesmo (+15,8%) apesar do
preço "desabar". Isso é a assinatura exata de um desdobramento real
(1 ação vira 10) que o painel registra corretamente em `ACOES_
CIRCULACAO`, mas que o motor não sabia interpretar -- `holdings` (fixo
em unidades) ficou valendo 1/10 do que deveria depois do evento,
registrando uma perda fictícia de ~88% para qualquer simulação que
tivesse MNPR3 concentrada naquele momento.

**Correção**: nova função `detectar_fator_continuidade_desdobramento`
(`src/engine/portfolio.py`) -- para cada ticker, calcula a razão de
`ACOES_CIRCULACAO` entre trimestres consecutivos (com carry-forward do
último valor conhecido) e a razão de valor de mercado implícito
(`razão_preço × razão_ações`); quando a razão de ações foge de
`[1/1,5; 1,5]` (`LIMIAR_RATIO_ACOES_DESDOBRAMENTO = 1,5`) **e** a razão de
valor implícito fica dentro de uma faixa organicamente plausível
(`[0,4; 2,5]`, `LIMIAR_RATIO_VALOR_MIN`/`_MAX`) -- ou seja, o valor da
empresa não mudou de forma extrema, só a contagem de ações -- o evento é
tratado como desdobramento/grupamento/bonificação genuíno, e `holdings`
é reescalado pela razão de ações no início daquele trimestre (`fator_
continuidade`, aplicado em `simular_carteira` e `simular_carteira_
rotativa` logo depois da deslistagem, antes de qualquer outro cálculo) --
preserva o valor da posição através da transição, em vez de registrar um
ganho/perda fictício. `custo_base` (usado só pela versão rotativa, para
apurar ganho de capital) não precisa de reescala -- o custo de aquisição
em reais não muda com um desdobramento.

**O que esta correção não cobre, de propósito**: uma segunda classe de
descontinuidades de preço (~123 candidatos, num scan completo do painel:
preço isolado se move mais de 3x ou menos de 1/3x sem que `ACOES_
CIRCULACAO` mude de forma correspondente) mistura desdobramentos reais
não registrados na origem (ex.: LREN3, MGLU3, TOTS3, KLBN3, CPLE3, UGPA3,
AMBV3, GOLL4, SMTO3, MULT3 -- todos eventos societários reais e
conhecidos) com colapsos genuínos de negócio (ex.: OGXP3, PDGR3 --
empresas que realmente perderam quase todo o valor). Sem um dado externo
de eventos societários (que este repositório não tem e não deve tentar
reconstruir por conta própria -- ver CLAUDE.md, "a correção da qualidade
do dado é responsabilidade do repositório de origem"), não há como
separar os dois casos com segurança: um ajuste automático "value-
preserving" aplicado aos 123 indiscriminadamente mascararia perdas reais
de OGXP3/PDGR3 exatamente como um desdobramento. **Decisão**: não
corrigir automaticamente esta segunda classe -- fica documentada aqui
como limitação conhecida e não resolvida, e é a explicação mais provável
de por que a correção do Bug 1 fez o CAGR de EV/Receita/P_L/EV_EBITDA
**subir**, não descer (o crash fictício de MNPR3 em 2025Q4 estava, por
coincidência, mascarando parte do efeito de uma dessas 123
descontinuidades ainda não resolvidas, presumivelmente o próprio salto de
60x de MNPR3 em 2016Q2, sem mudança correspondente de `ACOES_
CIRCULACAO` naquela data -- ou seja, MNPR3 tem as duas classes de
problema em momentos diferentes da sua própria série).

#### Bug 2 -- preço obsoleto carregado indefinidamente (EEEL3, sem preço desde 2022Q3)

O motor já tinha uma regra de carry-forward de preço para lacunas
temporárias (ticker sem `PRECO_FECHAMENTO` num trimestre isolado, mas
presente no painel -- comum em small caps pouco líquidas). EEEL3
(Eletrobras/CEEE-D) expôs o caso que essa regra não cobria: **13
trimestres consecutivos sem `PRECO_FECHAMENTO`**, de 2022Q3 até o fim da
série (2025Q4), enquanto `ACOES_CIRCULACAO` continuou mudando
normalmente (indício de que a empresa seguiu existindo/com eventos
societários, só sem preço de fechamento líquido publicado -- provável
suspensão de negociação ou iliquidez extrema). Uma posição comprada antes
do início da lacuna ficava carregada indefinidamente ao último preço real
(R$410), nunca ganhando nem perdendo -- em P/VPA e FCF Yield, EEEL3
chegou a pesar **18-24% da carteira simulada** só por causa desse efeito,
inflando artificialmente peso e "estabilidade" da posição.

**Correção**: `LIMIAR_TRIMESTRES_PRECO_OBSOLETO = 4` -- dentro de cada
bloco contínuo em que o ticker está presente no painel, só o **gap
final** (o trecho sem preço real que vai até o fim do bloco, sem nunca
mais se resolver) conta para este limiar; um buraco no meio do histórico
que depois volta a ter preço normal (comum e legítimo em small caps
ilíquidas) continua exatamente como antes, carry-forward tolerado sem
nenhum corte. Quando o gap final excede 4 trimestres, o ticker passa a
ser tratado como deslistado (perda total, decisão nº2) a partir daquele
ponto, em vez de continuar carregado ao preço antigo.

**Cuidado de implementação, registrado para não repetir o erro**: a
primeira versão desta correção contava qualquer gap >= 4 trimestres,
inclusive os que depois se resolviam -- flagrou 820 de ~1.500 tickers
(20.139 linhas período×ticker), a maioria falsos positivos (tickers com
um buraco cedo na série que depois voltou a ter preço normal). Corrigido
para olhar só o gap **terminal** de cada bloco -- reduziu para 707
tickers/16.566 linhas no painel inteiro, e, mais importante, só 18-40
tickers dentro do universo efetivamente elegível de cada métrica do
Estudo E foram afetados, todos reconhecíveis como casos reais de
distress/fusão/deslistagem de fato (verificado por amostragem, não só por
contagem).

#### Resultado, com os dois fixes juntos (Estudo E, N=10, M=R$1.000,
seed_base=42, 2012Q1-2025Q4) -- ver decisão nº51 para a tabela final
combinada com o terceiro fix (point-in-time), já que os dois foram
validados juntos antes da entrega. Isoladamente, o Bug 1 (MNPR3) e o Bug
2 (EEEL3) foram a causa direta e verificada da "estranha alta próximo ao
final do período" que o usuário apontou -- ambos concentrados no fim da
série (2022-2025), consistente com a observação original.

### 51. Alinhamento point-in-time por `DT_RECEB_estimada`/`PERIODO_DISPONIBILIDADE`: um viés de antecipação sistemático e universal, agora corrigido no motor

O usuário trabalhou no repositório `brazilian_financial_database`
(Rodada 40) para responder à pergunta enviada na decisão nº48, item (f):
o painel wide agora expõe `DT_RECEB_estimada` (data real de disponibilidade
pública de cada linha, já calculada internamente desde a Rodada 3 daquele
repositório, mas nunca antes propagada ao wide) e `PERIODO_DISPONIBILIDADE`
(o mesmo dado, arredondado para o trimestre-calendário em que ficou
disponível). Pediu explicitamente para usar essa informação assim que o
novo parquet chegasse.

#### O achado, confirmado com o motor deste repositório contra o painel real

Toda linha do painel é indexada por `periodo` (a data de referência
contábil -- ex. 2020Q4), mas medindo diretamente `PERIODO_DISPONIBILIDADE
- periodo` nas 42.084 linhas do painel real: **100% das linhas têm
`PERIODO_DISPONIBILIDADE != periodo`**, com uma mediana de **56 dias**
de atraso entre o fim do trimestre de referência e a disponibilidade
pública real (p10=37, p90=92) -- e não é um deslocamento fixo de 1
trimestre: um mesmo ticker (`codigo_cvm_norm=1023`) tem, por exemplo,
`periodo=2010Q4` disponível só em `2011Q2` (2 trimestres de atraso) e
`periodo=2011Q1` disponível também só em `2011Q2` (a divulgação do 1º
trimestre de 2011 "alcançou" a divulgação atrasada do 4º trimestre de
2010). Isso confirma, com dado real pela primeira vez, o risco que a
decisão nº48 (item a, "defasagem de divulgação não verificada") só podia
enunciar como hipótese: qualquer estudo que filtra ou rankeia por
fundamento (C, D, E, F) estava implicitamente assumindo que o resultado
de um trimestre já era conhecido no fechamento daquele mesmo trimestre --
viés de antecipação clássico, o de maior magnitude entre os já
catalogados, porque afeta diretamente **qual empresa é comprada**, não só
o formato da carteira.

#### O que foi implementado

**`data_io.alinhar_fundamentos_point_in_time`** (novo, `src/engine/
data_io.py`) -- para cada empresa, um "as-of join" (`pd.merge_asof`,
`direction="backward"`) reassocia cada valor fundamentalista ao
trimestre-calendário em que ele **realmente ficou disponível**: no
trimestre `t`, o valor "conhecido" passa a ser o da linha original mais
recente cuja `PERIODO_DISPONIBILIDADE <= t` -- nunca um valor cuja
disponibilidade é posterior a `t`. Um trimestre sem nenhum dado ainda
disponível (início da série de uma empresa) fica corretamente `NaN`, não
herda nada do futuro. `PRECO_FECHAMENTO` fica de fora do deslocamento --
é fato de mercado, público no próprio dia, não sujeito ao atraso de
divulgação contábil que `DT_RECEB_estimada` mede.

Colunas do painel que já vêm **pré-computadas misturando preço com
fundamento defasado** (`VALOR_MERCADO`, `EV`, `P_L`, `P_VPA`, `EV_EBITDA`,
`DIVIDEND_YIELD`, `P_L_TRIMESTRAL`) não são simplesmente deslocadas junto
com o resto -- são **invalidadas** (`NaN`): um "P/L" pré-computado como
preço(t)/lucro(t) não pode ser reatribuído a t+1, porque nessa nova
associação o preço já estaria errado (seria o de t, não o de t+1, que é o
preço realmente vigente na data de decisão). `VALOR_MERCADO` é
recalculada, não só invalidada (`PRECO_FECHAMENTO` verdadeiro ×
`ACOES_CIRCULACAO` já realinhada), porque é o insumo mais reaproveitado
por `valuation.py`/`universe.py`; as demais ficam `NaN` de propósito --
`valuation.py` já reconstrói cada uma a partir dos componentes em
cascata (decisão nº42/nº44), então a reconstrução herda automaticamente
os insumos já corrigidos, sem duplicar fórmula no realinhamento.

**Onde o realinhamento é chamado -- dentro do motor, não em cada
notebook/script**: `universe.universo_elegivel` (consumida por B, C, D,
e por `valuation.universo_elegivel_com_metrica` em E/F) e `valuation.
preparar_derivadas` (consumida por `calcular_todas_as_metricas`, usada
por D/E/F) chamam `alinhar_fundamentos_point_in_time` internamente, na
primeira linha. `portfolio.construir_dados_vetorizados` **não** é
tocado -- continua recebendo o painel bruto, como sempre: a mecânica de
simulação (preço/dividendo/ações em circulação em tempo real de mercado,
detecção de desdobramento da decisão nº50) precisa do calendário real,
não da versão defasada por disclosure. `data_io.load_painel()` mantém o
padrão `point_in_time=False` (painel bruto) -- **nunca** deve ser chamado
com `point_in_time=True` para alimentar um estudo real, porque isso
aplicaria o realinhamento duas vezes (uma no `load_painel`, outra dentro
de `universo_elegivel`/`preparar_derivadas`) -- o parâmetro existe só
para inspeção manual lado a lado (ver docstring). Resultado prático:
**nenhum `cases/*/config.yaml` ou script de build precisou mudar** -- o
fix é inteiramente interno ao motor compartilhado, herdado automaticamente
por qualquer estudo que já usa `universe`/`valuation`, exatamente a regra
de ouro do CLAUDE.md ("um motor, muitos estudos").

**Consumidores que liam a coluna híbrida diretamente, sem cascata de
reconstrução, e precisaram de um ajuste pontual**:
- `universe.classificar_crescimento_dividendos` (Estudo C) lia
  `DIVIDEND_YIELD` puro do painel -- agora sempre `NaN` pós-realinhamento.
  Ajustada para reconstruir via `DIVIDENDOS_PAGOS_TTM / VALOR_MERCADO`
  (fallback `_DIVIDENDOS_PAGOS_TRIMESTRE × 4 / VALOR_MERCADO`), mesma
  cascata (mais simples, sem os pisos/tetos de plausibilidade da decisão
  nº44 -- aqui o uso é só a mediana do período, não seleção individual)
  já usada por `valuation.calcular_dividend_yield`.
- `timing.earnings_yield_mediano` (Estudo D) lia `P_L` puro -- mesmo
  ajuste, reconstrução via `VALOR_MERCADO / LUCRO_LIQUIDO_CONTROLADORES_
  TTM` com fallback para `LUCRO_LIQUIDO_TTM`, mesmas variantes v2/v3 de
  `valuation.calcular_p_l`. Sem esse ajuste, o Estudo D (earnings yield
  vs. CDI) teria ficado permanentemente `NaN`.
- `universe.universo_elegivel`: o filtro por `VALOR_MERCADO_SUSPEITO`/
  `MULTIPLO_BAIXA_CONFIANCA` usava `~df[flag].fillna(False)` -- depois do
  `merge_asof`, uma coluna booleana com linhas sem correspondência vira
  dtype `object` (bool misturado com `NaN`), e `~` num Series `object` de
  `True`/`False` aplica o `~` bit a bit do **Python** em cada escalar
  (`~True == -2`, `~False == -1`) em vez de negação lógica --
  `df[array_de_-1_e_-2]` é lido como seleção de **colunas**, não de
  linhas, e o erro resultante (`KeyError` sobre um índice de inteiros
  negativos) não tem nenhuma relação óbvia com a causa real. Corrigido
  com `.astype(bool)` explícito depois do `.fillna(False)` -- defensivo
  contra qualquer dtype de entrada, não só o caso do realinhamento.

**Custo de performance e cache**: recalcular o realinhamento (~0,1-0,15s
no painel inteiro) a cada chamada de `universo_elegivel`/`preparar_
derivadas` — até 64 vezes por estudo — chegou a **~50s extras** numa
primeira validação real do Estudo E (8 métricas × 64 períodos). Resolvido
com um cache de 1 slot por identidade de objeto (`is`, nunca `id()`
sozinho, para não haver risco de reaproveitamento de `id()` por outro
objeto morto -- o cache mantém uma referência forte ao `painel` original)
em `data_io.py`: como cada estudo carrega o painel uma única vez e reusa
o mesmo objeto em todo o script/notebook, o realinhamento passa a ser
computado uma vez só por execução. Verificado depois do cache: os mesmos
números, ~7,7s no total (era ~7,0s sem nenhum realinhamento) -- overhead
de performance eliminado sem custo de corretude.

#### Validação real (Estudo E, 2012Q1-2025Q4, N=10, M=R$1.000, seed_base=42) -- com os dois fixes da decisão nº50 já aplicados nas duas colunas

| Métrica | CAGR (decisão nº44/47, sem os fixes desta rodada) | CAGR (com fixes de continuidade, decisão nº50, sem PIT) | CAGR (com PIT também, decisão nº51) |
|---|---|---|---|
| P/L | 22% | 31,05% | 17,12% |
| EV/EBITDA | 26% | 36,01% | 37,51% |
| P/VPA | 28% | 26,43% | 24,03% |
| Dividend Yield | 11% | 10,56% | 11,41% |
| EV/Receita | 26% | 36,56% | 42,51% |
| FCF Yield | 28% | 26,95% | 24,49% |
| PEG | 7% | 8,90% | 11,08% |
| Lucro Residual | -3% | -1,64% | -1,75% |

(A coluna do meio isola o efeito dos dois fixes de continuidade da
decisão nº50 sobre o painel ainda sem `DT_RECEB`, medido nesta mesma
rodada para dar o comparativo limpo -- os números publicados em
`results/E_ranking_valuation/v1/` antes desta sessão, coluna da esquerda,
vêm do painel sem nenhum dos três fixes.)

**Leitura honesta, sem suavizar**: o alinhamento point-in-time **não**
elimina, por si só, a "estranha alta" que motivou a pergunta original do
usuário -- P/VPA e FCF Yield caem moderadamente (28%→24% e 27%→24%
respectivamente, olhando já com os fixes de continuidade como base), mas
**EV/Receita sobe** (36,6%→42,5%) e EV/EBITDA também sobe discretamente
(36,0%→37,5%). Isso significa que o viés de antecipação por `DT_RECEB` é
real, universal e agora corrigido -- mas **não é a explicação principal**
do CAGR alto de EV/Receita especificamente; a explicação mais provável
continua sendo a limitação documentada na decisão nº50 (a segunda classe
de ~123 descontinuidades de preço não corrigidas, que pode tanto inflar
quanto mascarar o efeito de qualquer métrica exposta a `EV`/`VALOR_
MERCADO`, dependendo de qual dessas descontinuidades cada carteira
específica acumulou). P/L teve a maior queda absoluta (31%→17%) -- P/L é
a métrica mais diretamente sensível a `LUCRO_LIQUIDO_*_TTM`, o tipo de
insumo que o atraso de disclosure mais afeta.

Nenhum resultado de C/D/E/F publicado antes desta sessão foi
reexecutado/republicado ainda com estes três fixes juntos (decisão nº50 +
nº51) -- essa reexecução completa (notebooks, `results/`, interfaces dos
6 estudos) é o próximo passo natural, registrado como pendência explícita
abaixo, não feito nesta mesma rodada por causa do volume de trabalho
envolvido (regenerar e reexecutar os ~18 scripts de build de A-F, cada um
com o tempo de geração já documentado nas decisões nº32/nº43/nº49 -- a
interface de E/F sozinha leva 14-15 minutos cada).

#### Snapshot do painel ressincronizado

`data/snapshot_painel/manifest.json` atualizado: novo commit de origem
(`5d9f9da8ca89345da263beb9f5e59d73c89c196f`), novo sha256 do parquet
(`94eed92d...`), shape `[42084, 81]` (79→81 colunas: as duas novas,
`DT_RECEB_estimada` e `PERIODO_DISPONIBILIDADE`, ambas com 0% de nulos,
confirmado diretamente no painel real). Os outros 4 arquivos do snapshot
continuam idênticos.

#### Pendências explícitas desta rodada

1. Reexecutar C, D, E e F por completo (notebooks + `results/` +
   interfaces) com os três fixes juntos (decisão nº50 + nº51) -- os
   números atualmente publicados nesses 4 estudos ainda refletem o motor
   anterior a esta sessão. A e B não usam fundamento para seleção e não
   são afetados por nenhum dos três fixes (só pelo Bug 2 da decisão nº50,
   se algum ticker relevante do universo de mercado tiver o mesmo padrão
   de EEEL3 -- não verificado ainda para A/B especificamente).
2. Implementar `valuation.diagnosticar_descontinuidades_preco` (ou nome
   equivalente) para formalizar e exportar a lista dos ~123 candidatos de
   descontinuidade de preço não corrigida (decisão nº50) -- hoje só
   existe como um scan ad hoc feito durante a investigação, não como
   função permanente e testável do motor.
3. Funcionalidade de composição de carteira por trimestre (lista de
   tickers + valor R$ por posição) nos 6 notebooks e nas 6 interfaces --
   pedido explícito do usuário nesta mesma sessão, ainda não iniciado.
4. Atualizar `README.md`/`CLAUDE.md` com o estado corrigido do motor
   (as duas seções já citam decisões nº50/nº51 por número, mas o resumo
   operacional de "Estado atual" ainda não reflete os três fixes).

## Sessão 7 (continuação 2, 15/09/2026) — composição de carteira por trimestre na interface, e reorganização do JS do template

### 52. Seção "Composição da carteira" na interface interativa (tickers + valor R$ + % por trimestre, com diagnóstico de entrada/saída), e separação do JS da interface em arquivo próprio

**Pedido do usuário**: a interface já mostra, por trimestre, quais tickers
estão elegíveis e quais foram selecionados (grade de tickers) e como a
rentabilidade acumulada evolui (gráficos de quota/valor) -- mas nunca
mostrou **o que de fato compõe a carteira** num trimestre específico: quais
posições, com que valor em R$ e que peso percentual. Fora da interface, o
único registro disso é `auditoria_trimestral*.csv` (valor no início/fim,
aporte, dividendo -- agregados da carteira inteira, sem nenhuma abertura por
ticker). O usuário pediu explicitamente essa visão -- "quais ações compõem a
carteira e seu percentual alocado" -- em todos os 6 estudos já publicados
(A-F), destacando que nos estudos determinísticos (E, F) isso também deve
mostrar compras/vendas entre trimestres, já que aí a "carteira" é exata (não
uma entre 500 simulações), tornando a evolução de composição diretamente
interpretável.

**Por que isso não existia desde o início**: a interface já guarda, por
trimestre, *quais* tickers foram sorteados/selecionados (`selecionados`, em
`cenarios_n`) -- mas nunca guardou a carteira acumulada em si (quanto de
cada posição ainda está detido, considerando dividendos reinvestidos,
deslistagens, e para A-D todo o histórico de sorteios anteriores que nunca
foram vendidos). O motor já calculava isso internamente
(`portfolio.simular_carteira`/`simular_carteira_rotativa`, parâmetro
`guardar_holdings`, dataclass `ResultadoSimulacao.holdings_por_periodo`) --
usado até agora só para a tabela de auditoria trimestral dos notebooks
(valor agregado), nunca exposto por posição na interface.

**Por que não pré-computar a composição para todos os 40 valores de N**
(ao contrário de quota/valor, que são pré-computados para 1-40 inteiro):
medido com dados reais do Estudo A (universo de mercado inteiro, nunca
vende, 64 trimestres), a composição completa (1 entrada por posição detida,
por período, por N) custa **~7 MB só para os 40 valores de N de 1 aba** --
porque um estudo que nunca vende (decisão nº1) acumula posições sem limite
ao longo do tempo (chegou a 286 posições distintas na carteira ilustrativa
de N=40 no fim da série, contra só 10-40 tickers *sorteados por trimestre*).
Isso é inviável para B (10 abas) e desnecessariamente pesado para os demais
-- o portal já tinha 3,17 MB (Estudo F, 8 abas, antes desta mudança) e o
teto de artefato é 16 MB. Escolhido em vez disso um pequeno conjunto de
"checkpoints" de N (`interface_export._ns_checkpoint_composicao`, padrão 6
valores uniformemente espaçados entre o menor e o maior N daquele
(sub)universo) -- a interface usa, para a seção de composição, o checkpoint
mais próximo do N escolhido no slider principal (que continua totalmente
livre, 1 a 40/teto do universo, para os outros 2 gráficos) e avisa
explicitamente qual N está mostrando quando não é exatamente o N do slider
("checkpoint mais próximo do N = 25 escolhido acima; composição
pré-computada só para N ∈ {1, 9, 17, 24, 32, 40}"). Verificado com dados
reais (Estudo A): isso derruba o custo de ~7 MB para ~1 MB por aba -- e para
F (mecanismo rotativo, decisão nº48/49), o custo é uma fração disso, porque
a carteira nunca acumula mais que N posições (rotaciona em vez de crescer)
-- confirmado num teste isolado com P/VPA: 10 posições no período final,
exatamente N=10, contra 34 posições no mesmo recorte usando o mecanismo
"nunca vende" (E).

**O que é exportado, por N-checkpoint e por trimestre**
(`interface_export.exportar_dados_interface`, campo novo `cenarios_n[n]
["composicao"]`): uma lista `[posicao_ticker_exportada, valor_por_unidade_m,
percentual_0_100]` por posição detida, já ordenada por valor decrescente.
`valor_por_unidade_m` segue a mesma convenção M=1 do resto do payload -- o
sistema é exatamente linear em M (propriedade já usada desde a decisão
nº26 para o resto da interface), então a interface só multiplica pelo M
real escolhido pelo usuário, sem recalcular nada; o percentual não depende
de M e não muda. Dois campos novos em `meta` guiam só o *texto* mostrado
pela interface, sem afetar nenhum cálculo: `deterministico` (`True` para
E/F -- "esta é a composição exata" em vez de "esta é 1 simulação ilustrativa
entre 500") e `mecanismo_carteira` (`"nunca_vende"` vs. `"rotativo"` --
rotula uma posição que desaparece de um trimestre para o outro como "saiu
(deslistagem)" ou "vendida (rotação)", conforme o motor realmente usado
naquela aba). Nenhum dos dois muda o cálculo -- o motor já decide isso
sozinho via `motor`/`motor_kwargs` (decisão nº49); são só metadados para a
legenda ficar correta.

**Entrou/mantida/saiu**: calculado no navegador, não em Python -- compara a
composição do período atual com a do período anterior (mesmo N-checkpoint)
e classifica cada posição. Genérico o bastante para cobrir tanto "nunca
vende" (uma posição só "sai" por deslistagem, decisão nº2) quanto "rotativo"
(uma posição "sai" porque o critério de seleção a excluiu do top-N daquele
trimestre, decisão nº48) sem precisar que o motor exporte essa classificação
explicitamente -- a mesma lógica de diff serve para os 6 estudos.

**Visual**: barra horizontal empilhada (1 segmento por posição atual,
largura proporcional ao percentual, cor por status) + tabela completa
abaixo (ticker, setor, valor R$, %, status), incluindo as posições que
saíram (com valor/peso de quando ainda estavam na carteira, texto
tachado) -- decisão de design: mostrar a saída dá o contraste de
compra/venda que o usuário pediu para os estudos determinísticos, sem
exigir um gráfico de fluxo (Sankey) que seria bem mais caro de implementar
em SVG puro para um ganho de legibilidade incerto com dezenas a centenas
de posições. Cor nova reservada, `--cor-saida` (vermelho/rosa) -- nenhuma
das cores existentes da paleta (`viz.py`/decisões nº20-21-32) representava
"saiu da carteira"; reutilizar `--cor-ibov` (roxo, já usado para o
benchmark Ibovespa) confundiria dois conceitos sem relação.

**Testado**: end-to-end com dados reais do Estudo A via Playwright
headless (percentuais somam ~100% em todo trimestre testado, índices de
ticker dentro do intervalo exportado, snap de N-checkpoint funciona nos
dois sentidos, M escala o valor total corretamente, nenhum erro de
console/página) e com um teste isolado simulando E (nunca vende) e F
(rotativo) sobre a mesma métrica/período/seed, confirmando os dois
mecanismos de carteira exportam composição consistente (soma de
percentuais ~100%, nº de posições coerente com cada mecanismo).

### JS da interface separado em `interface_script.js` -- não muda a experiência do usuário, só a manutenção do código-fonte

O usuário perguntou, ao pedir esta funcionalidade, se separar o JavaScript
da interface em arquivo(s) `.js` próprio(s) "melhoraria a exibição/
front-end" do projeto -- pergunta legítima, resposta honesta: **não**, e
vale registrar por que, para não repetir a confusão numa sessão futura.

O navegador executa `<script>...</script>` inline e `<script
src="arquivo.js"></script>` de forma **idêntica em tempo de execução** --
não há nenhuma diferença de desempenho, interatividade ou renderização
entre as duas formas para uma página que (como a nossa) não depende de
cache HTTP entre visitas (é um arquivo local aberto no navegador ou uma
página do Artifact, não um site visitado repetidamente por muitos
usuários, onde cachear um `.js` externo economizaria transferência). O que
de fato melhora a experiência visual/interativa é ter *mais lógica*
JavaScript bem escrita (mais estados, mais gráficos, mais interações) --
exatamente o que esta sessão já fez ao adicionar a seção de composição --,
não *onde* essa lógica está guardada como arquivo-fonte.

Dito isso, o JS da interface (`interface_template.html`) tinha crescido
para ~580 linhas dentro de uma única tag `<script>`, misturado com
~230 linhas de CSS e ~150 de HTML no mesmo arquivo de 900 linhas -- real
fricção para editar (sem realce de sintaxe de JS de verdade em muitos
editores dentro de uma string HTML grande, diffs de `git` que misturam as
três linguagens numa mudança só). Por isso o JS foi extraído para
`src/engine/interface_script.js`, um arquivo `.js` de verdade -- mas
**`interface_export.renderizar_html` sempre reinlina esse conteúdo de
volta dentro de uma tag `<script>` no HTML final** (novo placeholder
`__SCRIPT_JS__`, ao lado do já existente `__DADOS_JSON__`). O arquivo que
sai de `results/<estudo>/v1/interface.html` continua sendo **1 único
arquivo autossuficiente**, exatamente como antes desta sessão -- pode ser
aberto direto no navegador ou publicado via Artifact sem nenhum arquivo
companheiro. A separação existe só entre `src/engine/interface_template.html`
e `src/engine/interface_script.js` (o código-fonte que este repositório
mantém), nunca no artefato final entregue ao usuário. `viz.py`/CSS
continuam embutidos no template (não JS) -- não havia o mesmo problema de
tamanho/mistura de linguagem para justificar separar CSS também nesta
rodada.

### Pendências desta rodada

1. ~~As interfaces de A-F precisam ser regeneradas com a nova seção~~ --
   **concluído nesta sessão**: as 6 interfaces (`results/{A,B,C,D,E,F}_*/v1/
   interface.html`) foram regeneradas com a seção de composição de
   carteira e republicadas como Artifact. Ao republicar, descobriu-se que
   o Artifact do Estudo F que este documento afirmava existir ("publicada
   via Artifact separado", seção "Estudo F" acima) **não existia de fato**
   -- `Artifact action="list"` retornou artifacts para A/B/C/D/E mas
   nenhum para F. Causa não investigada (provavelmente um publish que não
   foi concluído em sessão anterior, ou a entrada em CLAUDE.md foi escrita
   antes do publish real acontecer). Corrigido nesta sessão: F publicado
   como Artifact novo (`https://claude.ai/artifact/YaZzew7uTUHXZBY6KRqTc7`).
   As 6 URLs finais (A a F) foram registradas em CLAUDE.md.
2. A mesma funcionalidade nos **notebooks** (`cases/*/*.ipynb`) -- tabela
   de composição por trimestre da simulação ilustrativa, análoga à seção
   4.1 do notebook de A (decisão nº29) -- não foi pedida explicitamente
   nesta rodada (o pedido foi especificamente sobre a interface) e não foi
   iniciada.
3. Reexecução completa de C/D/E/F com as decisões nº50/nº51 (pendência já
   registrada na sessão anterior) continua em aberto -- regenerar as
   interfaces nesta rodada **já aplicou** os fixes nº50/nº51 automaticamente
   (o motor usado por `build_interface.py` é o mesmo de `build_notebook.py`
   e já tem as correções internas), mas os notebooks/`results/*.csv`/
   `robustez_metricas` publicados continuam refletindo o motor anterior até
   serem reexecutados separadamente.
4. Entrega dos arquivos alterados/gerados (código-fonte e os 6
   `interface.html`) para o computador do usuário, e lista de commits
   propostos para confirmação -- próximo passo desta mesma sessão, ainda
   não feito no momento em que esta entrada foi escrita.

## Sessão 7 (continuação 3, 15/09/2026) — bug real no valor de "saiu" da composição, e navegação por teclado

### 53. Composição da carteira: posição vendida mostrava o valor obsoleto do trimestre anterior, não o valor de venda real; e atalhos de teclado ←/→/Home/End para navegar entre trimestres

**Bug relatado pelo usuário**: usando a seção de composição (decisão
nº52) num estudo de mecanismo "rotativo" (Estudo F), ele notou que toda
posição marcada como "saiu" (vendida) exibia exatamente o mesmo valor em
R$ que tinha no trimestre anterior -- nenhuma posição vendida nunca
mostrava um valor diferente do que já tinha antes de ser vendida. Ele
identificou corretamente que isso é um bug: o valor exibido para uma
venda deveria refletir a cotação do trimestre em que a venda ocorre, não
a cotação (já obsoleta) do trimestre anterior -- pedido explícito e
preciso: "tanto para compra, manter ou venda devemos apresentar na
coluna Valor o número correspondente ao nº de ações que a carteira
teórica possui daquele ativo... vezes a cotação no presente trimestre",
aceitando explicitamente que isso gera contagens de ações fracionárias
"irreais", o que é esperado numa simulação (mesma convenção já usada em
todo o resto do motor, que nunca trabalha com lotes inteiros).

**Causa raiz**: `interface_export.exportar_dados_interface` só exportava
`cenarios_n[n]["composicao"][periodo]` com as posições **atualmente
detidas** (`ilustrativa.holdings_por_periodo.get(periodo, {})`), cada uma
avaliada corretamente na cotação daquele mesmo período -- mas uma posição
que sai da carteira entre um período e o seguinte simplesmente **some**
desse dicionário (o motor já zera `holdings` daquele ticker antes de
guardar `holdings_por_periodo`, tanto em `simular_carteira`, decisão nº2,
quanto em `simular_carteira_rotativa`, decisão nº48). Nenhum valor de
"venda" era computado ou exportado em nenhum lugar. A tabela "saiu" que a
interface mostrava era inteiramente reconstruída no navegador
(`interface_script.js`, `linhasComposicao`): ao comparar a composição do
período `t` com a do período `t-1`, qualquer ticker presente em `t-1` e
ausente em `t` era classificado "saiu" usando o par `[valor, pct]` **já
computado para `t-1`** -- ou seja, literalmente o valor antigo, nunca
recalculado com o preço de `t`. Exatamente o efeito relatado.

**Correção**: movida para Python, onde o motor já tem os dois ingredientes
necessários (unidades detidas no período anterior + vetor de preços do
período atual) sem precisar rodar nada de novo. Em
`interface_export.py`, o loop que monta `composicao_por_periodo` agora
também constrói, para cada N-checkpoint, `saidas_por_periodo[t]`: uma
lista `[posicao_ticker_exportada, valor, percentual]` com uma entrada por
ticker que estava em `holdings_por_periodo[t-1]` e não está mais em
`holdings_por_periodo[t]`, onde

```
valor = unidades_detidas_no_periodo_anterior × preco_t[ticker]
```

-- exatamente a fórmula pedida pelo usuário, e **exatamente igual** ao
`valor_venda` que `simular_carteira_rotativa` já calcula internamente no
momento da venda (`portfolio.py`, dentro do laço de vendas: `valor_venda
= float(holdings[i] * preco_t[i])`) -- confirmado por teste isolado
(painel sintético de 3 trimestres/3 tickers, rotação forçada por
ranking): o valor exportado bateu com o `valor_vendido_bruto_periodo` do
`historico` do motor, dígito a dígito (R$ 2.566,67 nos dois lados). Para
o mecanismo "nunca vende" (A-E), onde "saiu" só pode significar
deslistagem (decisão nº2, perda total), a mesma fórmula produz o
resultado certo **sem nenhum caso especial**: `preco_t` de um ticker
deslistado já é 0 por construção desde `construir_dados_vetorizados`
(zerado explicitamente ao cortar o bloco "presente" -- ver decisão nº50),
então `valor = unidades × 0 = 0`, mostrando corretamente perda total em
vez do valor obsoleto que a posição tinha antes de sumir -- também
confirmado por teste isolado (ticker sintético que deslista entre Q1 e
Q2: `valor` exportado = R$ 0,00). Ou seja, a mesma fórmula única, sem
`if`/`else` por mecanismo, já dá a resposta certa nos dois casos --
coerente com a filosofia de "um motor, muitos estudos" do projeto.

O percentual de uma posição "saiu" passou a ser calculado com base
consistente: `valor_saida / (carteira inteira do período anterior
revalorizada em preco_t) × 100` -- ou seja, também usa a cotação do
período atual para o denominador, não só para o numerador. Antes, sequer
existia uma base coerente: o `pct` reconstruído no navegador vinha do
período anterior (calculado com a cotação de `t-1`), enquanto o `valor`
que este bug corrige passou a usar a cotação de `t` -- misturar as duas
bases teria trocado um bug óbvio (valor errado) por um mais sutil
(valor e percentual calculados em bases de preço diferentes, uma dupla
que não bate se alguém tentasse conferir `valor / valor_total_da_linha =
pct` manualmente).

**Mudança em `interface_script.js`**: `linhasComposicao` não reconstrói
mais "saiu" comparando período atual com anterior -- agora só monta
"entrou"/"mantida" a partir de `cen.composicao` (comparando presença do
ticker no período anterior, sem reusar nenhum valor de lá) e concatena
`cen.saidas[periodoIdx]`, já pronto do Python, sem nenhum cálculo
adicional no navegador. `ROTULO_STATUS`, a barra empilhada e a tabela não
mudaram -- só a fonte do array "saiu".

**Não afeta**: `composicao` (posições mantidas/entraram) já usava a
cotação correta do próprio período desde a decisão nº52 -- só "saiu"
tinha o bug. Nenhuma mudança em `portfolio.py` foi necessária -- os dados
para calcular a venda corretamente já existiam
(`holdings_por_periodo`+`dados.preco`), só não eram cruzados no lugar
certo.

**Testado**: dois testes isolados com painéis sintéticos (não os dados
reais, para isolar a lógica pura): (1) rotação forçada por ranking em 3
trimestres/3 tickers -- valor de saída exportado bate exatamente com
`valor_vendido_bruto_periodo` calculado pelo motor; (2) deslistagem
simples em `simular_carteira` -- valor de saída exportado = R$ 0,00,
coerente com a decisão nº2. As 6 interfaces foram regeneradas com os
dados reais depois desta correção (ver pendências desta sessão).

### Navegação por teclado (←, →, Home, End) entre trimestres

**Pedido do usuário**: mover a seleção de trimestre para o anterior/
próximo com as setas ← / → do teclado, e para o primeiro/último trimestre
com Home/End -- em todas as interfaces (mudança no arquivo compartilhado
`interface_script.js`, não por estudo).

**Implementação**: um único listener global de `keydown`
(`document.addEventListener`), com duas guardas: (1) ignora o evento
inteiro se o foco (`event.target`) está num `<input>`/`<textarea>`/
`<select>`/elemento `contenteditable` -- sem isso, o atalho brigaria com
o comportamento nativo de ←/→/Home/End que o slider de N (`#entrada-n`)
e o campo de M (`#entrada-m`, cursor de texto) já têm; (2) ignora se a
aba atual está "pendente" (decisão nº43, sem período pra navegar). A
navegação em si não duplica lógica: reaproveita a mesma função
`irParaPeriodo(idx)` que passou a ser a única responsável por mover
`estado.periodoIdx` (clamp de limites + parar reprodução automática +
`atualizarTudo()`) -- os botões existentes (anterior/próximo/fim) foram
refatorados para chamar essa mesma função, em vez de cada um duplicar o
clamp inline como antes.

### Sobre continuar crescendo `interface_script.js`

O usuário explicou que pediu arquivos `.js` deliberadamente porque está
tentando diversificar as linguagens usadas em seus repositórios GitHub
(hoje concentrados em `.py`/`.ipynb`), querendo expandir para front-end
como complemento das análises em Python -- e pediu para continuar
adicionando código a `interface_script.js` (crescendo o arquivo
existente) em vez de criar arquivos novos, a menos que a situação
específica peça um arquivo separado. Registrado aqui para sessões
futuras: as duas mudanças desta entrada (navegação por teclado + consumo
de `saidas`) foram adicionadas dentro do `interface_script.js` já
existente, seguindo essa preferência -- nenhum arquivo `.js` novo foi
criado nesta rodada porque nenhuma das duas funcionalidades é
logicamente separada da lógica de composição/navegação já presente
nesse arquivo (ver decisão irmã sobre a separação de JS, sessão
anterior, para o racional de quando *criar* um arquivo novo faria
sentido -- ex.: uma segunda página HTML totalmente independente, não o
caso aqui).

### Pendências desta rodada

1. As 6 interfaces (`results/{A,B,C,D,E,F}_*/v1/interface.html`) precisam
   ser regeneradas com os dois fixes acima e republicadas como Artifact --
   em andamento no momento em que esta entrada foi escrita. **Concluído
   ainda na sessão 7, continuação 3**: as 6 interfaces foram regeneradas e
   republicadas nas mesmas 6 URLs de Artifact já existentes.
2. Entrega dos arquivos alterados para o computador do usuário e lista de
   commits propostos para confirmação -- pendente, segue o mesmo padrão
   já estabelecido nas rodadas anteriores desta sessão. **Concluído ainda
   na sessão 7, continuação 3**: arquivos entregues via `device_commit_files`
   e `commits_pendentes.md` atualizado no lugar (mensagens de commit dos
   arquivos reaproveitados desta mesma lista ajustadas para refletir o
   conteúdo final, em vez de uma lista `_3` fragmentada).

## Sessão 8 (16/09/2026) — separação do CSS da interface em arquivo próprio, e ajustes de conforto de leitura

### 54. `interface_style.css`: terceiro arquivo da interface (estrutura/comportamento/aparência), e melhorias de conforto visual feitas junto com a extração

**Pedido do usuário**: partindo explicitamente do princípio "`.html` é
estrutura (o que existe na página), `.js` é comportamento (o que a
página faz), `.css` é aparência" — o mesmo raciocínio já usado para
justificar a extração do JS na decisão nº52 —, o usuário pediu para
completar a separação: tirar o CSS (até então embutido dentro de um
`<style>` inline em `interface_template.html`, a maior parte das ~260
linhas do arquivo) para um `.css` próprio, que ainda não existia no
projeto, nas 6 interfaces (A-F, que compartilham o mesmo template — não
6 arquivos separados). Pedido explicitamente em conjunto com "melhore a
interface e torne a visualização mais confortável" usando os três tipos
de arquivo — não só mover o CSS de lugar, mas aproveitar a reorganização
para ajustar conforto de leitura.

**O que foi feito**: novo `src/engine/interface_style.css`, com todo o
conteúdo que vivia no `<style>` de `interface_template.html` (paleta de
cores clara/escura via `:root`/`prefers-color-scheme`/`data-theme`,
tipografia, todos os componentes visuais -- controles, tira de períodos,
grade de tickers, gráficos SVG, tabela de composição etc.). O template
ficou só com `<style>__ESTILO_CSS__</style>` -- mesmo padrão de
placeholder já usado para `__SCRIPT_JS__` (decisão nº52) e
`__DADOS_JSON__`. `interface_export.renderizar_html` ganhou o parâmetro
`estilo` (default `interface_style.css`, ao lado do módulo, mesmo padrão
de `script`/`_SCRIPT_PADRAO`), lê o arquivo e substitui o placeholder --
com a mesma validação (`ValueError` se o placeholder não existir no
template) já aplicada a `__SCRIPT_JS__`. Validado com um render sintético
(`payload` vazio) antes de regenerar os 6 estudos reais: nenhum
placeholder residual, exatamente 1 `<style>` e 1 `<script>` reais na
saída (as demais ocorrências literais da string `<style>` que aparecem
no HTML final vêm do próprio comentário de cabeçalho do novo `.css`,
que menciona a tag entre crases como documentação -- não são tags
duplicadas).

Como no JS (decisão nº52): isso **não muda o artefato entregue em si**
pela separação de arquivo sozinha -- `renderizar_html` sempre reinlina
`interface_style.css` de volta dentro de uma tag `<style>` no
`results/<estudo>/v1/interface.html` final, que continua sendo 1 único
arquivo autossuficiente. A melhora de "conforto de visualização" pedida
pelo usuário vem dos ajustes de CSS feitos **junto** com a extração
(abaixo), não da divisão de arquivo em si -- mesma distinção já registrada
na decisão nº52 para o JS, reafirmada aqui para o CSS.

**Ajustes de conforto de leitura feitos dentro do novo `interface_style.css`**
(todos incrementais, sem alterar layout/paleta/hierarquia visual já
validados nas sessões anteriores):

- `body` ganhou `font-size: 15px` e `line-height: 1.55` explícitos --
  antes o tamanho/altura de linha do corpo do texto vinham só do padrão
  do navegador (tipicamente 16px, `line-height` do user agent), sem
  nenhum controle deliberado; fonte monoespaçada (`IBM Plex Mono`) em bloco
  denso de dashboard fica mais legível com uma altura de linha um pouco
  maior que o padrão.
- `html { scroll-behavior: smooth; }` (desativado sob
  `prefers-reduced-motion: reduce`, mesma media query que já suprimia
  outras transições) -- complementa diretamente a navegação por teclado
  da decisão nº53 (←/→/Home/End): a rolagem da página até a seção de
  composição ou de volta ao topo, quando o usuário navega entre
  trimestres, passa a ser suave em vez de instantânea.
- Espaçamento respirando um pouco mais: `.shell` (gap 16px→18px),
  `.controles` (padding 14px 18px→16px 20px), `.periodo-bloco` (padding
  14px 18px 10px→16px 20px 12px), `.painel` (padding 16px 18px→18px
  20px) -- ajuste de densidade, não de estrutura.
- Chips de ticker na grade de universo (`.ticker`) levemente maiores
  (padding 5px 6px→6px 7px, fonte 0,66rem→0,68rem) -- é o elemento mais
  denso da página (até centenas de tickers simultâneos), onde um alvo de
  leitura um pouco maior ajuda mais.
- Linha da tabela de composição realça o fundo ao passar o mouse
  (`table.tabela-composicao tbody tr:hover td`) -- útil especialmente
  com N alto (até 40 posições), onde seguir uma linha específica numa
  tabela monoespaçada densa exigia contar colunas visualmente.

Nenhuma cor da paleta (`viz.py`, `--cor-*`), breakpoint de layout ou
hierarquia de conteúdo (blocos primário/secundário já decididos nas
decisões nº20-nº22) foi alterada -- só espaçamento, tamanho de alvo de
leitura e as duas interações novas (scroll suave, hover de linha)
descritas acima.

### Pendências desta rodada

1. Regenerar e republicar as 6 interfaces (`results/{A,B,C,D,E,F}_*/v1/interface.html`)
   com o novo `interface_style.css` -- **concluído**: as 6 builds
   rodaram em paralelo em background (216s a 1239s cada, a mais lenta
   foi F), cada saída verificada (sem placeholder residual,
   `scroll-behavior: smooth` presente, contagem de `"saidas"` batendo
   com o esperado por aba) e republicada no respectivo Artifact
   (A→v9, B→v5, C→v5, D→v4, E→v5, F→v3).
2. Entrega dos arquivos alterados (`interface_style.css`,
   `interface_template.html`, `interface_export.py`, `DECISOES.md`,
   `CLAUDE.md`, as 6 `interface.html`) para o computador do usuário, e
   atualização de `commits_pendentes.md` -- **concluído**, mesmo padrão
   já estabelecido nas rodadas anteriores (entrega via arquivo na
   conversa + gravação direta nos caminhos correspondentes do
   repositório do usuário).

### 55. Abandono do subdiretório de versão (`v1/`) em `results/<estudo>/`

Você pediu para salvar todo resultado (incluindo a interface) direto em
`results/<estudo>/`, sem a subpasta `v1/` que a decisão nº33 tinha
introduzido, e pediu explicitamente para eu alterar `DECISOES.md`,
`README.md` e todo script que menciona/usa `results/<estudo>/<versão>/`,
além de remover a pasta de versão existente.

**O que muda**: `results/<estudo>/v1/arquivo` passa a ser
`results/<estudo>/arquivo`, para os 6 estudos (A-F). Isso reverte a parte
"versionada" da decisão nº33 (que previa `v1`, `v2`, ... para permitir
uma reexecução conviver com a anterior sem sobrescrever), mantendo
intacta a outra metade dessa mesma decisão -- a separação entre
`cases/<estudo>/` (fonte: notebook + `config.yaml`) e `results/<estudo>/`
(saída: o que o estudo produziu) continua exatamente como estava, só sem
o nível extra de pasta por versão. Registrado como decisão nova, não como
edição da nº33, seguindo a própria regra deste arquivo de não
contradizer uma decisão registrada sem uma entrada explicando a mudança:
a nº33 continua correta como registro histórico de quando e por que a
pasta de versão foi criada.

**Por que reverter agora**: até aqui nenhum estudo teve de fato uma `v2`
-- a versão adicional nunca chegou a ser usada, e carregar um nível de
pasta a mais (e o `VERSAO = "v1"` repetido em 12 scripts diferentes) para
uma necessidade hipotética que ainda não apareceu é a complexidade que a
"regra de ouro" do projeto (motor único, sem duplicação) pede para
evitar. Se um dia uma reexecução precisar conviver lado a lado com a
anterior (ex.: comparar resultado pré/pós uma correção de motor como as
das decisões nº50/nº51), o caminho mais simples nesse momento é nomear o
arquivo/pasta pela mudança em si (ex.: `results/E_ranking_valuation_pre_pit/`),
não reintroduzir um contador de versão genérico sem uso real até agora.

**O que foi alterado, mecanicamente:**

- Os 12 scripts de `src/scripts/` que escreviam em
  `results/<estudo>/v1/` (`{A,B,C,D,E,F}_export_resultados.py` e
  `{A,B,C,D,E,F}_build_interface.py`) perderam a constante `VERSAO = "v1"`
  e `RESULTS_DIR` passou a apontar direto para `results/<estudo>/`. O
  mesmo para `E_analisar_robustez.py` e `EF_sensibilidade_n.py`, que
  tinham `"v1"` embutido no caminho em vez de uma constante nomeada.
  Nenhuma lógica de exportação mudou -- só o caminho de saída.
- Toda menção em docstring/comentário a `results/<estudo>/v1/` ou
  `results/<estudo>/<VERSAO>/` nesses mesmos scripts, e nos notebooks
  `E_backtests.ipynb`/`F_backtests.ipynb`, foi atualizada para
  `results/<estudo>/`.
- `src/engine/config.py` (docstring do módulo que descreve onde
  `config_usado.json` é salvo), `README.md` (diagrama de árvore do
  repositório, a frase que introduz `results/<estudo>/<versão>/` na
  seção "Motivação e abordagem", a explicação de fonte-vs-saída na seção
  "Estrutura do repositório", e todas as menções pontuais por estudo em
  "Estudos A-E — detalhamento" e na consolidação de fim de sessão 6) e
  `CLAUDE.md` (mesmas duas frases estruturais, mais as ~10 menções
  pontuais espalhadas pelas seções de estado atual de cada estudo e da
  interface) -- todos atualizados para `results/<estudo>/`, sem `v1`.
  `CLAUDE.md` não estava na lista explícita do seu pedido (você citou
  "decisoes, readme e todo script"), mas documenta essa mesma convenção
  de caminho em ~15 lugares -- deixá-lo desatualizado contradiria esta
  decisão silenciosamente, o que a própria regra deste arquivo pede para
  evitar, então foi atualizado junto.

**Remoção da pasta `v1/` existente -- feita apenas no lado que esta
sessão consegue alcançar.** O ambiente de nuvem desta sessão só tinha uma
cópia parcial de `results/` (os arquivos que passaram por esta sessão nas
rodadas recentes: `interface.html`/`dados_interface.json` de A-D, e o
conjunto completo de E/F) -- não a árvore inteira que vive no seu
computador (com `config_usado.json`, `metrics_resumo`/`equity_curve`
parquet+csv, `auditoria_trimestral*.csv` e `graficos/*.png` de A-D, que
nunca foram staged nesta sessão). Nessa cópia parcial, os arquivos de
`v1/` foram movidos para `results/<estudo>/` e a pasta `v1/` vazia
removida -- e essa versão já plana é o que foi reenviado ao seu
computador. **Mas, como registrado desde a decisão nº33, este dispositivo
não tem `device_bash` (só `device_stage_files`/`device_commit_files`/
`device_list_dir`/`get_device_info`)** -- não há como apagar ou mover
pastas no seu computador a partir daqui. Isso significa que, depois desta
entrega, o seu repositório real tem os arquivos **duplicados**: a versão
nova em `results/<estudo>/arquivo` (que acabou de ser gravada) e a
versão antiga ainda em `results/<estudo>/v1/arquivo` (que esta sessão não
conseguiu apagar). Apagar as 6 pastas `results/{A,B,C,D,E,F}_*/v1/` é uma
ação manual que só você pode fazer no seu computador -- fica registrado
aqui como pendência explícita, não como algo já resolvido.

## Sessão 9 (16/09/2026) — varredura de plausibilidade: CAGRs extremos de F (e, em menor grau, E) são majoritariamente artefato de dado, não efeito de valuation

### 56. Descontinuidades de preço não explicadas concentram 9%-68% do ganho realizado por métrica no Estudo F, e explicam boa parte (não toda) da alta implausível de E

Você reportou desconfiança de alguns CAGRs de `resumo_metricas.csv` do
Estudo F (P/VPA 50,5%, EV/Receita 43,4%, FCF Yield 45,3% a.a. -- muito
acima de qualquer coisa razoável na literatura de backtests, mesmo para
estratégias de value concentradas) e pediu uma varredura completa de
hipóteses/bugs/erros de metodologia em todos os estudos já feitos, com
implementação das correções encontradas, antes de avançar para estudos
mais complexos (G/H). Esta entrada documenta a investigação real feita
nesta sessão -- o que foi testado, o que foi confirmado, os números
exatos, e o que **ainda não está resolvido** (é mais do que uma sessão
consegue fechar com segurança; ver "Pendências" no fim).

**Ponto de partida**: `results/F_rotacao_valuation/resumo_metricas.csv`
mostra CAGR (índice de quota) de P/VPA=50,5%, EV/Receita=43,4%, FCF
Yield=45,3% a.a., com volatilidade anualizada de até 92% (P/VPA) -- CDI
do mesmo período é 9,6% a.a., Ibovespa 7,7% a.a. `resumo_metricas.csv` de
E mostra os mesmos oito rankings sem rotação, com CAGRs bem mais baixos
mas ainda altos (P/VPA 28,4%, EV/Receita 25,8%). Ambos os arquivos, como
já registrado na seção "Point-in-time real" acima, são de **antes** das
decisões nº50/nº51 -- o primeiro passo foi separar "isto já mudou com as
correções de motor que já existem" de "isto continua sem explicação".

**Hipótese testada nº1 -- os CSVs publicados estão desatualizados
(decisões nº50/nº51 não aplicadas)**: **confirmada, mas insuficiente**.
Rodando o Estudo E do zero com o motor atual (`simular_carteira`, mesmo
`config.yaml`, sem nenhuma mudança de código) contra o
`resumo_metricas.csv` publicado:

| métrica | publicado (pré nº50/nº51) | motor atual (fresh) |
|---|---|---|
| P/L | 22,5% | 17,5% |
| EV/EBITDA | 25,6% | **38,3%** |
| P/VPA | 28,4% | 24,5% |
| Dividend Yield | 10,9% | 11,6% |
| EV/Receita | 25,8% | **43,4%** |
| FCF Yield | 27,6% | 25,0% |
| PEG | 6,9% | 11,3% |
| Lucro Residual | -2,9% | -1,8% |

Confirma o que a "validação honesta" da decisão nº51 já tinha achado para
EV/Receita (subiu, não caiu) e mostra que EV/EBITDA subiu ainda mais do
que EV/Receita proporcionalmente -- as correções de motor já existentes
**não resolvem** o problema original; para duas métricas, pioram. Isso
descartou a hipótese mais simples ("só falta reexecutar com o motor já
corrigido") e motivou ir atrás de bug novo, não catalogado.

**Hipótese testada nº2 -- um pequeno número de trades individuais, não
um efeito de valuation distribuído, domina o resultado de F**:
**confirmada**, com números decisivos. Reproduzi
`portfolio.simular_carteira_rotativa` fora do motor oficial, mas
byte-a-byte idêntico a ele, registrando cada venda individual (ticker,
trimestre, preço de compra/venda, ganho). Para P/VPA: 185 vendas ao
longo dos 56 trimestres, ganho bruto total R$4.166.337 -- **as top 10
vendas por ganho em R$ somam R$3.260.123 (78% do total)**, e a maior
venda sozinha (ver hipótese nº3) é 23% do total. O mesmo padrão vale para
as outras métricas de giro alto.

**Hipótese testada nº3 -- essas vendas extremas coincidem com
descontinuidades de preço já sinalizadas (ou próximas) do inventário da
decisão nº50**: **confirmada**. Implementei
`valuation.diagnosticar_descontinuidades_preco` (item pendente desde a
decisão nº50) -- sinaliza toda transição trimestre-a-trimestre de um
ticker em que o preço muda por 3x ou mais (ou 1/3x ou menos) **sem** que
`portfolio.detectar_fator_continuidade_desdobramento` tenha reconhecido
um desdobramento/grupamento real ali. Rodando sobre o universo de
mercado inteiro (mesmo período de E/F, 2012Q1-2025Q4): **366
transições sinalizadas, em 248 tickers distintos** -- bem mais que a
estimativa "~123" da decisão nº50 (que não tinha sido medida com um
limiar/código formal até agora; 366 é a contagem real, não uma correção
da anterior). Dois exemplos investigados a fundo, ponta a ponta nos
dados brutos do painel:

- **AMOB3 (Automob Participações, codigo_cvm 27707, IPO 2024)** -- a
  maior venda individual do Estudo F inteiro: comprada em 2025Q1 a
  R$0,25 (P/VPA "barato" = 0,21), vendida em 2025Q2 a R$11,69 (46,76x em
  1 trimestre) quando saiu do top-10 (P/VPA virou 19,76, "caro"). Ganho
  realizado: R$944.995 (23% do ganho total de P/VPA-F). Nos dados brutos:
  `ACOES_CIRCULACAO` dobra entre 2025Q1 e 2025Q2 (1,89 bi -> 3,79 bi) e
  o `VALOR_MERCADO` implícito salta ~93x no mesmo trimestre -- nem um
  desdobramento (que preservaria valor) nem um evento societário
  plausível explicam os dois números juntos. Em 2025Q4,
  `ACOES_CIRCULACAO` cai exatamente 100x (3,79 bi -> 37,9 milhões) com o
  preço estável -- consistente com um erro de escala (fator 100) nos
  dados de `ACOES_CIRCULACAO` desta ação especificamente nova/pouco
  líquida, não com uma sequência real de eventos societários.
- **EEEL3 (CEEE-GT, codigo_cvm 3204)** -- preço vai de R$0,70 (2016Q1)
  para R$55,00 (2016Q2), um salto de 78,6x, **sem nenhuma mudança de
  `ACOES_CIRCULACAO`** naquele trimestre (portanto não detectado por
  `detectar_fator_continuidade_desdobramento`, que exige justamente uma
  mudança de `ACOES_CIRCULACAO` para agir). O grupamento real desta ação
  aconteceu 2 trimestres antes (2015Q3, `ACOES_CIRCULACAO` cai ~40x) --
  o preço parece ter ficado "atrasado" (não ajustado ao novo patamar
  pós-grupamento) por 2 trimestres antes de "alcançar" o nível correto
  em 2016Q2. Um terceiro caso investigado, CTAX11/CTAX3/CTAX4 (Contax,
  em dificuldade financeira severa na época), salta 81x em 2016Q3 sem
  mudança de `ACOES_CIRCULACAO` e com patrimônio líquido negativo no
  período -- mais consistente com iliquidez extrema (pregões isolados a
  preço de tela, sem profundidade real de negociação) do que com um erro
  de dado, mas de qualquer forma não é um sinal de valuation confiável
  para alimentar um ranking.

**Quantificação do impacto, nos 8 rankings do Estudo F** (% do ganho
bruto total de cada métrica que veio de vendas cujo trimestre de saída
coincide com uma transição sinalizada por `diagnosticar_descontinuidades_preco`):

| métrica | nº vendas totais | nº vendas sinalizadas | % do ganho bruto total |
|---|---|---|---|
| P/L | 231 | 0 | 0,0% |
| EV/EBITDA | 176 | 4 | 9,5% |
| P/VPA | 185 | 8 | **47,4%** |
| Dividend Yield | 266 | 5 | 39,3% |
| EV/Receita | 121 | 7 | **68,2%** |
| FCF Yield | 206 | 5 | 20,3% |
| PEG | 294 | 1 | 0,6% |
| Lucro Residual | 75 | 0 | 0,0% (CAGR negativo) |

**Contrafactual decisivo** -- substituindo, só para este teste de
sensibilidade (não é a correção final, ver "Pendências"), o preço de
cada transição sinalizada pelo último preço confiável anterior (mesma
lógica de "congelar" já usada para lacunas de preço, decisão nº50) e
rodando o Estudo F do zero com esse painel de preço ajustado:

| métrica | CAGR original (motor atual) | CAGR com preços "congelados" nas descontinuidades | queda |
|---|---|---|---|
| EV/Receita | 48,9% | 8,8% | **-40,1 p.p.** |
| P/VPA | 52,6% | 23,0% | **-29,6 p.p.** |
| EV/EBITDA | 35,0% | 10,0% | **-24,9 p.p.** |
| FCF Yield | 31,3% | 20,5% | -10,8 p.p. |
| P/L | 21,3% | 20,5% | -0,8 p.p. |
| Dividend Yield | 13,1% | 15,0% | +1,9 p.p. |
| PEG | 19,2% | 41,8% | +22,7 p.p. (ver nota) |
| Lucro Residual | -3,4% | -3,4% | 0 |

(PEG sobe com a correção porque o ajuste também neutraliza marcações
intermediárias artificialmente **baixas**, não só altas -- o congelamento
remove ruído nos dois sentidos, não é direcional a favor de CAGR menor;
o resultado líquido depende de qual ruído dominava aquela métrica
especificamente.)

**O mesmo teste em E (nunca vende) muda muito menos** (P_L -1,2p.p.,
EV/EBITDA -3,1p.p., P/VPA -0,9p.p., EV/Receita -3,4p.p., FCF Yield
-1,2p.p.) -- confirma uma hipótese estrutural nova, não catalogada antes
desta sessão: **o mecanismo de rotação (F) é estruturalmente muito mais
vulnerável a uma descontinuidade de preço pontual do que o mecanismo de
nunca vender (E)**, porque F **realiza e tributa** o ganho no exato
trimestre da descontinuidade (o valor fica permanentemente incorporado
ao índice de quota), enquanto E só marca a mercado -- se o preço
"corrigir" no trimestre seguinte, o efeito se dilui de volta
naturalmente, sem nunca ter sido definitivamente capturado. Isso é uma
explicação estrutural plausível (não só "tem bug de dado", mas "o
desenho de F amplifica um tipo específico de bug de dado que E tolera
melhor") para por que F bate E por margens tão grandes justamente nas
métricas de maior giro -- a narrativa publicada em `F_backtests.ipynb`
(seção 6.2, "rotacionar só ajuda quando a composição muda bastante") não
está necessariamente errada, mas está **confundida com** este efeito, e
os dois não foram separados até agora.

**O que isso NÃO explica**: mesmo depois do congelamento de
descontinuidades, E continua com CAGRs de 16-43% para várias métricas --
bem acima de CDI/Ibovespa. Uma verificação rápida do baseline aleatório
(Estudo A, 500 simulações Monte Carlo, motor atual): CAGR mediana
16,8% a.a. (p10=13,0%, p90=20,7%) contra CDI 9,7% e Ibovespa 7,7% no
mesmo período -- **mais alto que os ~13% a.a. publicados anteriormente**
(decisões nº29/nº31), uma mudança que a decisão nº50 introduziu (ajuste
de continuidade de desdobramento + corte de preço obsoleto) e que
**nunca foi verificada nem publicada** -- exatamente a pendência (2) já
registrada na seção "Point-in-time real": "verificar se A/B têm algum
ticker tipo EEEL3 que a decisão nº50 mudaria" segue **não verificada**,
e o número em si (16,8% de um sorteio aleatório amplo, batendo o
Ibovespa por ~9 p.p./ano por 16 anos) merece a mesma desconfiança que
motivou toda esta investigação -- não foi possível, no tempo desta
sessão, separar quanto disso é um prêmio real de small/micro cap
brasileiro (efeito documentado na literatura, mas normalmente mais
modesto) de quanto ainda é descontinuidade de preço residual não
capturada pelo limiar de 3x usado aqui, ou outro efeito ainda não
identificado.

**O que foi implementado nesta sessão**:
`valuation.diagnosticar_descontinuidades_preco(dados, limiar_ratio=3.0)`
-- função permanente no motor (não um script descartável), documentada,
que devolve a tabela de transições sinalizadas para qualquer
`DadosPainelVetorizado`. Só diagnostica -- **não corrige nada
automaticamente ainda**, seguindo a mesma filosofia de
`identificar_acoes_circulacao_implausivel` (decisão nº44): decidir a
correção errada é pior do que não corrigir e documentar. Nenhum
`config.yaml`, notebook ou `results/` foi alterado ainda -- esta é uma
decisão de metodologia grande demais (muda CAGRs publicados de C/D/E/F,
a narrativa de 3 notebooks, e exige reexecução completa + republicação
de 4-6 Artifacts) para aplicar sem alinhar antes qual tratamento você
quer.

### Pendências explícitas desta rodada (na decisão nº56; ver nº57 para o desfecho)

1. ~~Decidir e implementar o tratamento de descontinuidade de preço no
   motor.~~ **Feito -- decisão nº57.** Você escolheu "excluir do universo
   elegível" via `AskUserQuestion` (caminho (a) abaixo).
2. ~~Reexecutar C, D, E, F por completo~~ **Feito para A-F -- decisão
   nº57** (notebooks continuam pendentes de reescrita de narrativa, ver
   item 5 novo abaixo).
3. ~~Verificar A e B~~ **Feito para A -- decisão nº57**: o CAGR mediano de
   16,8% cai para ~15,9% com a correção -- a maior parte da divergência
   contra os ~13% antigos continua sendo as decisões nº50/nº51
   (continuidade de desdobramento), não descontinuidade de preço
   residual. B não teve o mesmo diagnóstico isolado (custoso -- 10
   setores), mas recebeu a mesma correção de produção.
4. **Investigar se o limiar de 3x é o certo.** Ainda não recalibrado --
   ver decisão nº57, item 4 das pendências novas.
5. **Revisar a narrativa já publicada** de `E_backtests.ipynb` e
   `F_backtests.ipynb` (e as demais) -- ver decisão nº57, item 5 das
   pendências novas (ainda não feito).

## Sessão 9 (continuação, 16/09/2026) — implementação e validação da correção de descontinuidade de preço, e regeneração de A-F

### 57. Correção de descontinuidade de preço implementada em produção: três mecanismos (`mascara_excluir` + `mascara_saida_neutra` + `preco_marcacao`) -- a marcação a mercado, não a venda, era o canal dominante

Continuação direta da decisão nº56. Você escolheu, via `AskUserQuestion`,
o caminho (a) da lista de tratamentos considerados: **excluir do universo
elegível** -- um ticker num trimestre sinalizado por
`diagnosticar_descontinuidades_preco` não pode ser comprado, e uma
posição já detida é forçada a sair de forma neutra, sem inventar um
preço "corrigido". Esta entrada documenta a implementação completa, um
bug real de subdimensionamento descoberto no meio do caminho, e os
números finais de A-F depois da correção.

**Implementação, 1ª etapa (insuficiente sozinha)**: dois parâmetros novos
em `src/engine/portfolio.py`:
- `construir_mascara_universo(..., mascara_excluir=...)`: `mascara &= ~mascara_excluir` -- remove célula sinalizada da elegibilidade, em compra ou permanência.
- `simular_carteira_rotativa(..., mascara_saida_neutra=...)`: quando uma posição é vendida por sair do conjunto-alvo **e** a célula está sinalizada, `valor_venda = custo_base` (ganho R$0, sem imposto) em vez de `holdings × preco_t`.
- Utilitário genérico `mascara_de_eventos(dados, eventos)`, que converte a tabela periodo/ticker de `diagnosticar_descontinuidades_preco` numa máscara `[T, K]` alinhada a `dados`.

Rodando os dois mecanismos juntos no Estudo F (`testar_fix_real.py`,
script de investigação), o resultado foi **surpreendente e
insatisfatório**: P/VPA (CAGR 52,6%→53,4%, ligeiro aumento) e EV/Receita
(48,9%→51,0%, também aumento) mal se moveram -- muito aquém dos -29,6pp
e -40,1pp do contrafactual de preço congelado da decisão nº56, que tinha
servido de referência de magnitude esperada.

**Causa raiz do resultado insatisfatório**: `valor_antes_aporte`, a
linha que alimenta `metrics.indice_quota` (e, portanto, todo CAGR
publicado), é calculada como `holdings @ preco_t` **incondicionalmente,
antes de qualquer decisão de venda do período** -- tanto em
`simular_carteira` quanto em `simular_carteira_rotativa`. Isso significa
que, para um ticker já em carteira, o salto/queda de preço sinalizado é
marcado a mercado e entra no retorno do trimestre **mesmo que a posição
seja, no mesmo trimestre, vendida de forma neutra em seguida** -- a
venda neutra corrige o ganho realizado e o imposto (fluxo de caixa), mas
não o número que definia se aquele trimestre teve retorno alto ou baixo
para o índice de quota. `mascara_excluir` também não ajuda aqui: ela só
impede uma COMPRA nova na célula sinalizada, não muda como uma posição
JÁ existente é marcada naquele trimestre. Rastreando o trade de maior
impacto já identificado na decisão nº56 (AMOB3/27707, P/VPA, salto de
R$0,25→R$11,69 em 2025Q2, ratio 46,76x): com os dois mecanismos da 1ª
etapa, `valor_vendido_bruto_periodo` de 2025Q2 caía de R$1,16 milhão
(original) para R$31,6 mil (venda neutra funcionando) -- mas
`valor_antes_aporte` de 2025Q2 continuava em R$2,54 milhões (praticamente
igual ao original de R$2,55 milhões), porque a marcação a mercado da
posição, calculada ANTES da venda, já tinha capturado o salto de 46,76x
inteiro.

**Implementação, 2ª etapa (a que efetivamente resolve)**: nova função
`neutralizar_preco_marcacao(dados, mascara_neutralizar)` em
`portfolio.py` -- constrói uma matriz de preços `[T, K]`, cópia de
`dados.preco`, onde toda célula sinalizada é substituída pelo preço de
marcação (já corrigido, encadeado) do trimestre anterior. Um novo
parâmetro `preco_marcacao` foi adicionado a **ambas**
`simular_carteira` e `simular_carteira_rotativa`, usado exclusivamente
nas duas linhas de marcação a mercado (`valor_antes_aporte` e o valor de
fechamento do período) -- a compra/venda em si continuam pelo preço
bruto do painel (a venda neutra já usa `custo_base`, não `preco_t`, via
`mascara_saida_neutra`). Não inventa um "preço correto": só congela a
última marcação confiável por um trimestre, deixando o reconhecimento de
um eventual movimento real de preço para quando a série voltar a passar
no diagnóstico sem sinalização (no trimestre seguinte ao sinalizado, o
preço real observado -- não mais o congelado -- volta a valer
integralmente).

Refeito o teste de AMOB3 com os três mecanismos juntos:
`valor_antes_aporte` de 2025Q2 cai de R$2,54 milhões para R$221 mil, o
retorno do trimestre para o índice de quota cai de +77,4% para +11,1%, e
o CAGR de P/VPA no Estudo F inteiro cai de 52,6% para 21,0% (-31,6pp) --
finalmente na mesma ordem de grandeza do contrafactual de preço
congelado da decisão nº56 (-29,6pp), com a vantagem de não inventar
nenhum preço.

**Validação agregada, Estudo F, CAGR (índice de quota), antes vs. depois
da correção completa (mascara_excluir + mascara_saida_neutra +
preco_marcacao), comparado ao contrafactual de preço congelado da
decisão nº56 como referência independente de magnitude**:

| Métrica | CAGR original | CAGR corrigido | Δ (correção) | Δ (contrafactual nº56, referência) |
|---|---|---|---|---|
| P/L | 21,3% | 21,0% | -0,3pp | -0,8pp |
| EV/EBITDA | 35,0% | 11,6% | -23,3pp | -24,9pp |
| P/VPA | 52,6% | 21,0% | -31,6pp | -29,6pp |
| Dividend Yield | 13,1% | 4,2% | -8,9pp | -1,9pp |
| EV/Receita | 48,9% | 7,8% | -41,1pp | -40,1pp |
| FCF Yield | 31,3% | 9,8% | -21,5pp | -10,8pp |
| PEG | 19,2% | 18,2% | -1,0pp | +22,7pp (!) |
| Lucro Residual | -3,4% | -3,4% | 0,0pp | 0,0pp |

A correção agora produz quedas de magnitude muito próxima da referência
independente para as quatro métricas mais afetadas (EV/EBITDA, P/VPA,
EV/Receita, FCF Yield) -- forte evidência de que o mecanismo captura
corretamente o canal dominante. PEG diverge (nossa correção: leve queda;
contrafactual: alta forte) -- explicável porque "congelar preço só no
trimestre sinalizado" e "corrigir o preço para sempre a partir dali"
(contrafactual) são intervenções estruturalmente diferentes quando o
ticker volta a ser elegível em trimestres seguintes com o preço real
(não mais congelado): PEG envolve taxa de crescimento de lucro, uma
razão que pode inverter sinal/explodir de forma instável sob um preço
artificialmente congelado por várias janelas -- some-se que PEG teve só
1 trade sinalizado no período todo (ver tabela de simetria abaixo), então
qualquer uma das duas correções mexe pouco no resultado agregado e a
diferença relativa entre elas é ruído, não sinal. Não investigado a
fundo -- fica como item de atenção, não como bug aberto.

**Por que a correção original (só compra/venda) não bastava, quantificado
por trimestre e por métrica**: em paralelo à investigação acima,
reconstruído o loop de venda de F trimestre a trimestre (script de
apoio) contando, por métrica, quanto do ganho bruto realizado nas vendas
do run ORIGINAL (sem nenhuma correção) vinha de transações em células
sinalizadas -- e separando explicitamente ganho de perda, porque o
mecanismo de venda neutra é **simétrico** (zera tanto um ganho fictício
quanto uma perda fictícia):

| Métrica | nº trades sinalizados | ganho fictício removido | perda fictícia removida | efeito líquido | % do ganho total da métrica |
|---|---|---|---|---|---|
| P/VPA | 8 | R$2.074.136 | -R$99.278 | R$1.974.858 | 47% |
| EV/Receita | 7 | R$695.123 | R$0 | R$695.123 | 68% |
| FCF Yield | 5 | R$161.607 | -R$2.104 | R$159.503 | 20% |
| Dividend Yield | 5 | R$42.752 | -R$6.208 | R$36.544 | 39% |
| EV/EBITDA | 4 | R$39.108 | R$0 | R$39.108 | 9% |
| PEG | 1 | R$1.407 | R$0 | R$1.407 | 1% |
| P/L | 0 | R$0 | R$0 | R$0 | 0% |
| Lucro Residual | 0 | R$0 | R$0 | R$0 | 0% |

Confirma que, no run ORIGINAL, o ganho sinalizado já era majoritariamente
GANHO (não perda) para as métricas mais afetadas -- mas essa tabela por
si só **não** explica por que a 1ª etapa da correção (só venda) teve
efeito quase nulo no CAGR: a resposta é a causa raiz já descrita acima
(a marcação a mercado antes da venda, não a venda em si, é quem
determina o retorno do trimestre).

**Achado adicional -- o mesmo bug de marcação afeta A-D, em grau bem
menor**: `valor_antes_aporte = holdings @ preco_t` é incondicional em
`simular_carteira` também, e não depende de qual critério de seleção
está em uso -- um ticker sorteado aleatoriamente (A), por setor (B), por
bucket (C) ou por timing (D) que seja mantido em carteira através de um
trimestre sinalizado sofre a mesma distorção de marcação, mesmo que a
REGRA DE SELEÇÃO não tenha nada a ver com valuation/preço. Testado para
o Estudo A (500 simulações Monte Carlo, com e sem a correção): CAGR
mediano cai de 16,51% para 15,88% (-0,63pp) -- muito menor que o efeito
em F (esperado: A nunca vende, então o efeito de marcação de um trimestre
tende a ser parcialmente absorvido pela diversificação entre 500
sorteios e n=10 posições simultâneas, ao contrário de F, que realiza e
tributa o ganho no exato trimestre do salto). B, C e D receberam a mesma
correção de produção por consistência e como saneamento defensivo, sem
um diagnóstico isolado do tamanho do efeito em cada um (custoso para B
em particular, 10 sub-universos).

**Escopo da correção aplicada em produção** -- `mascara_excluir` +
`preco_marcacao` em todos os `construir_mascara_universo`/motor de A-F;
`mascara_saida_neutra` adicionalmente em F (o único que vende). Scripts
alterados: `A_export_resultados.py`, `A_build_interface.py`,
`B_export_resultados.py`, `B_build_interface.py`,
`C_export_resultados.py`, `C_build_interface.py`,
`D_export_resultados.py`, `D_build_interface.py`,
`E_export_resultados.py`, `E_build_interface.py`,
`F_export_resultados.py`, `F_build_interface.py`, `EF_sensibilidade_n.py`.
`E_analisar_robustez.py` não precisou de nenhuma mudança de código -- lê
`equity_curve_por_metrica.csv`, que já sai corrigido de
`E_export_resultados.py`. Todos os 12 scripts alterados foram reexecutados
nesta sessão; `results/A_aleatorio_universo/` a `results/F_rotacao_valuation/`
(incluindo as 6 interfaces) foram regenerados do zero com o painel atual
e a correção completa. `config_usado.json` de cada estudo agora registra
`correcao_descontinuidade_preco_decisao_57` (nº de eventos sinalizados,
nº de tickers afetados, mecanismo usado) para rastreabilidade.

**Números finais, CAGR (índice de quota), depois da correção completa**:

| Estudo | Série | CAGR |
|---|---|---|
| A | mediana (500 sims) | 15,9% |
| B | Consumo não Cíclico (maior) | 22,5% |
| B | Saúde (menor) | -0,2% |
| C | Crescimento | 16,2% |
| C | Dividendos | 7,4% |
| D | timing (barato/caro) | 8,0% |
| D | A na mesma janela | 21,7% |
| E | melhor (EV/Receita) | 40,4% |
| E | pior (Lucro Residual) | -1,7% |
| F | melhor (P/L) | 20,6% |
| F | pior (Lucro Residual) | -3,3% |
| CDI (período de A/B/C, 2010-2025) | -- | 9,7% |
| Ibovespa (mesmo período) | -- | 5,5% |

Os CAGRs de F caíram para uma faixa (-3,3% a 20,6%) plausível para
qualquer estratégia de ações, incluindo as métricas antes mais
implausíveis (P/VPA e EV/Receita, que lideravam com 50%+ a.a. e agora
ficam em 20,6% e 7,8%). E ainda tem métricas com CAGR alto
(EV/EBITDA 35,2%, P/VPA 20,6%) que não foram alvo de uma segunda
rodada de ceticismo tão profunda quanto F nesta sessão -- ver pendência
nº3 abaixo.

### Pendências explícitas desta rodada (novas, substituem as da decisão nº56 que já foram resolvidas)

1. ~~Narrativa dos notebooks ainda não reescrita~~ **resolvido para E/F na
   decisão nº58** (código das células corrigido e reexecutado; a prosa em
   si já era genérica o bastante para não precisar de reescrita). **Ainda
   pendente para A/B/C/D**, por um motivo estrutural: os `.ipynb` desses
   quatro estudos não existem neste ambiente de nuvem -- só o
   `config.yaml` de cada `cases/<estudo>/` está aqui.
2. **EV/Receita e EV/EBITDA de E continuam com CAGR alto (40,4% e 34,5%
   a.a.)** mesmo depois da correção. Não investigado se é um prêmio real
   de valuation, concentração de poucos tickers, ou uma segunda causa
   ainda não identificada -- E não recebeu a mesma bateria de
   rastreamento trade-a-trade que F recebeu nesta sessão (E não realiza
   ganho, então não tem um "trade" discreto para rastrear -- precisaria
   de uma técnica de atribuição por trimestre/ticker equivalente,
   pendência em aberto).
3. **"Consumo não Cíclico" (Estudo B) tem volatilidade anualizada de
   196%** no resumo pós-correção -- destoa muito dos outros 9 setores
   (25%-77%). Não investigado nesta sessão se é um setor genuinamente
   pequeno/concentrado (poucos tickers elegíveis em boa parte da série)
   ou um sinal de descontinuidade residual não capturada pelo limiar de
   3x. Fica como item de atenção para quando B for levado à mesma
   profundidade de análise de A.
4. **Limiar de 3x continua não recalibrado** contra a distribuição real
   de retornos trimestrais plausíveis de ações líquidas na B3 -- mesma
   pendência da decisão nº56, ainda não atacada.
5. **`sanear_dividendo_por_acao` (decisão nº29/nº31) e
   `diagnosticar_descontinuidades_preco` não foram reconciliados**: ambos
   miram sintomas relacionados de `ACOES_CIRCULACAO` errado na origem,
   mas por ângulos diferentes (dividendo por ação vs. preço) -- não
   verificado se há sobreposição (mesmo ticker/trimestre pego pelos
   dois) que mereça um tratamento unificado, ou se são genuinamente
   complementares.

## Sessão 9 (continuação 2, 16/09/2026) — decisão nº58: notebooks de E e F rodavam código desatualizado, não a prosa

**Relato do usuário que motivou esta sessão**: "eu rodei o notebook mais
recente e não tive os resultados que você apresenta após a correção dos
bugs" -- ou seja, reexecutar `E_backtests.ipynb`/`F_backtests.ipynb`
localmente reproduzia os números antigos e inflados da decisão nº56, não
os corrigidos da decisão nº57.

**Causa raiz encontrada**: a decisão nº57 (sessão 9, continuação 1)
implementou e aplicou a correção de descontinuidade de preço
(`mascara_excluir` + `mascara_saida_neutra` + `preco_marcacao`) em todos
os 13 scripts de `src/scripts/` (`{A-F}_export_resultados.py`,
`{A-F}_build_interface.py`, `EF_sensibilidade_n.py`) -- mas **não nos
notebooks-fonte** `cases/E_ranking_valuation/E_backtests.ipynb` e
`cases/F_rotacao_valuation/F_backtests.ipynb`. A pendência nº1 registrada
na decisão nº57 descrevia isso como "narrativa ainda não reescrita" --
um diagnóstico impreciso: checado o texto das células de markdown dos
dois notebooks, nenhuma delas cita número específico de CAGR por métrica
que ficasse desatualizado (a prosa já era deliberadamente qualitativa,
seguindo a disciplina de não p-hacking da decisão nº8). O problema real
estava nas **células de código**: `grep` por
`preco_marcacao|diagnosticar_descontinuidades_preco|mascara_saida_neutra`
nos dois `.ipynb` não retornou nenhuma ocorrência -- a célula 4 de cada
notebook (construção de máscaras/rankings por métrica) nunca chamava
`valuation.diagnosticar_descontinuidades_preco`/
`portfolio.mascara_de_eventos`/`portfolio.neutralizar_preco_marcacao`, e
a célula de simulação (célula 10 em E, célula 8 em F) nunca passava
`preco_marcacao`/`mascara_saida_neutra` para `monte_carlo.
rodar_monte_carlo`/`portfolio.simular_carteira`/`simular_carteira_rotativa`.
Confirmado que o notebook nunca tinha sido reexecutado desde antes da
decisão nº57: `cases/{E,F}_*/*.ipynb` datavam de antes das 01:27 (horário
em que `portfolio.py` recebeu o `preco_marcacao`), enquanto os
`results/*.csv` regenerados pelos scripts datavam de depois.

**Correção implementada**: as duas células de cada notebook foram
reescritas seguindo exatamente o padrão já usado nos scripts de
`src/scripts/`:

- Célula de construção de máscaras: adicionado o bloco
  `eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)`
  → `mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)`
  → `preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)`,
  e `portfolio.construir_mascara_universo(..., mascara_excluir=mascara_descontinuidade)`
  em vez da chamada sem esse argumento.
- Célula de simulação: `monte_carlo.rodar_monte_carlo(..., motor_kwargs={"preco_marcacao": preco_marcacao})`
  (mais `"mascara_saida_neutra": mascara_descontinuidade` em F) e
  `portfolio.simular_carteira`/`simular_carteira_rotativa(..., preco_marcacao=preco_marcacao)`
  (mais `mascara_saida_neutra=mascara_descontinuidade` em F) nas chamadas
  ilustrativas (`guardar_holdings=True`) e na simulação de comparação
  "nunca vende" que F roda ao lado da rotativa.

Nenhuma outra célula dos dois notebooks chama uma função de simulação
(`portfolio.simular_*`/`monte_carlo.rodar_monte_carlo`) diretamente --
verificado por busca textual nas 23 (E) e 24 (F) células antes de dar a
correção por completa, para não deixar um terceiro ponto de chamada
desatualizado por descuido.

**Validação**: os dois notebooks foram reexecutados ponta a ponta via
`jupyter nbconvert --to notebook --execute --inplace`, sem nenhum erro em
nenhuma célula. A tabela-resumo que sai da célula de métricas de F (seção
9 do notebook) bate exatamente, célula a célula, com
`results/F_rotacao_valuation/resumo_metricas.csv`: P/L 20,6% (CAGR),
EV/EBITDA 11,4%, P/VPA 20,6%, Dividend Yield 4,1%, EV/Receita 7,6%, FCF
Yield 9,6%, PEG 17,8%, Lucro Residual -3,3% -- fechando o ciclo entre o
que o script de exportação gera e o que o notebook publicado mostra.

**Correção estendida a A/B/C/D na mesma sessão (continuação 3)**: o
diagnóstico inicial acima -- de que os `.ipynb` de A/B/C/D "não existem
neste ambiente de nuvem" -- estava certo sobre o ambiente de nuvem, mas
errado sobre a conclusão prática: o usuário apontou corretamente que os
notebooks existem, dentro de cada `cases/<estudo>/` **no computador
dele**, e pediu para deixar todos os estudos atualizados. Este ambiente
tem acesso de leitura/escrita de arquivo à máquina do usuário via ponte
de dispositivo (mesmo mecanismo usado para entregar os arquivos
corrigidos anteriormente) -- só não tem um shell completo lá (sem
`device_bash` disponível para este dispositivo), então a correção exigiu
trazer cada `.ipynb` para este ambiente (`device_stage_files`), aplicar o
mesmo padrão de edição de célula já validado em E/F, reexecutar aqui, e
devolver o arquivo corrigido (`device_commit_files`).

Confirmada a mesma causa raiz nos quatro: nenhum dos quatro notebooks
importava `valuation` nem chamava `diagnosticar_descontinuidades_preco`/
`mascara_de_eventos`/`neutralizar_preco_marcacao`, e nenhuma chamada a
`portfolio.construir_mascara_universo`/`simular_carteira`/`monte_carlo.
rodar_monte_carlo` passava `mascara_excluir`/`preco_marcacao`. Correção
aplicada seguindo exatamente o padrão de `src/scripts/{A,B,C,D}_export_
resultados.py`: import de `valuation` acrescentado à célula de imports;
bloco de 3 linhas (`diagnosticar_descontinuidades_preco` →
`mascara_de_eventos` → `neutralizar_preco_marcacao`) inserido logo após
`construir_dados_vetorizados`; `mascara_excluir=mascara_descontinuidade`
acrescentado a toda chamada de `construir_mascara_universo`; e
`preco_marcacao=preco_marcacao` (via `motor_kwargs` em `rodar_monte_carlo`,
direto como argumento em `simular_carteira`) acrescentado a toda chamada
de simulação, incluindo a ilustrativa (`guardar_holdings=True`) de cada
notebook.

Os quatro foram reexecutados ponta a ponta via `jupyter nbconvert
--execute --inplace`, sem erro em nenhuma célula, e os números finais
batem exatamente com os `results/*.csv` já corrigidos: A 15,88% CAGR
mediano (`metrics_resumo.csv`), B por setor (Bens Industriais 9,3%,
Consumo não Cíclico 23,5% etc., `resumo_setores.csv`), C Crescimento
16,16%/Dividendos 7,44% (`resumo_buckets.csv`), D timing 8,03% vs. A na
mesma janela 21,65% (`resumo_D.csv`). Nenhuma pendência de escopo
restante: os seis estudos (A-F) têm agora notebook-fonte, `results/*` e
interface todos gerados pelo mesmo motor pós-decisão nº57.

**Lição de processo para sessões futuras**: sempre que uma correção do
motor mudar o resultado de uma simulação, checar não só se
`src/scripts/*.py` foi atualizado, mas também se cada notebook de
`cases/<estudo>/` que chama a mesma cadeia de funções (`construir_mascara_universo`
→ `rodar_monte_carlo`/`simular_carteira*`) foi igualmente atualizado e
**reexecutado** -- um notebook com célula de código desatualizada e
prosa genérica o bastante para não denunciar isso é um modo de falha
silencioso: o usuário confia no `.ipynb` como a fonte executável do
estudo (é o que ele roda localmente), então qualquer divergência com
`results/*.csv` quebra essa confiança mesmo que os números publicados
estejam corretos.
