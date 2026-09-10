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
