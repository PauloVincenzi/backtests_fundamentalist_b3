# backtests_fundamentalist_b3

Motor de backtest para estratégias de seleção de carteira no mercado acionário
brasileiro (B3), construído sobre o painel fundamentalista point-in-time
gerado pelo repositório `brazilian_financial_database`
(`painel_fundamentalista_wide.parquet`).

Este repositório **não reimplementa** a extração/normalização dos dados
fundamentalistas — ele consome um snapshot versionado desse painel e foca
exclusivamente na camada de simulação: seleção de carteira, avanço no tempo,
cálculo de retorno, e comparação contra benchmarks (CDI, Ibovespa).

## Motivação e abordagem

A pergunta central é: **estratégias baseadas em fundamentos batem uma
seleção aleatória de ações, no mercado brasileiro, em bases point-in-time?**

Em vez de ir direto para um modelo multifator, o projeto sobe uma escada de
complexidade, isolando **uma variável por vez**, sempre comparado contra o
mesmo chão: seleção aleatória via simulação Monte Carlo.

| Etapa | O que testa | Isola |
|---|---|---|
| A | Aleatório puro, universo elegível inteiro | nada — é o baseline |
| B | Aleatório dentro de 1 setor macro por vez (10 sub-backtests) | efeito setorial |
| C | Aleatório dentro de 1 bucket de estilo por vez (Crescimento/Dividendos, por DY) | efeito de estilo de dividendo |
| D | Aleatório, mas só compra em trimestre "barato" (earnings yield vs. CDI); caixa rende CDI nos "caro" | efeito de timing de mercado por valuation |
| E | Ranking por 1 métrica de valuation por vez, sem sorteio (top-N do ranking), 8 sub-backtests comparáveis | primeira regra de seleção não-aleatória, isolada por métrica |
| F | Igual a E (mesmas 8 métricas, mesmo universo), mas vende ao sair do top-N (rotação) e paga imposto de ganho de capital, em vez de nunca vender | efeito de rotação de carteira vs. buy-and-hold, dentro do mesmo critério de valor |
| G | Combinação simples de mais de uma métrica de valuation como critério único de seleção | efeito de combinar sinais de valuation |
| H+ | Árvore de decisão / ML sobre múltiplos sinais | combinação de sinais mais geral |

(O plano original da tabela previa D/E como cestas separadas de
crescimento/dividendos; na prática essa comparação foi implementada como
um único Estudo C de 2 buckets, D passou a ser o estudo de timing de
mercado, e a letra E ficou provisoriamente sem uso — ver DECISOES.md,
decisões nº37/nº40. A letra E foi ocupada por sessão anterior pelo estudo
de ranking por métrica de valuation, a pedido explícito do usuário — ver
DECISOES.md, decisão nº43, nota de reconciliação, para o porquê disso não
contradizer silenciosamente o registro anterior. Nesta sessão, a letra F
foi ocupada pelo estudo de rotação/imposto sobre as mesmas 8 métricas de
E — o plano original de F ("combinação de métricas") foi reagendado para
G, e o antigo G/G+ de ML avançou para H+ — ver DECISOES.md, decisão
nº49, mesmo padrão de realocação de letra já usado para E.)

Cada etapa vive em `cases/<letra>_<nome>/` com um notebook curto, um
`config.yaml` e resultado salvo em `results/<estudo>/` (ver
"Estrutura do repositório", abaixo, para o que cada pasta de `results/`
contém exatamente — DECISOES.md, decisão nº55).

## Decisões de design (fechadas em 09/09/2026)

Estas decisões evitam que viés fique implícito no motor. Qualquer mudança
futura deve ser registrada aqui, não apenas no código.

1. **N ações por período = aporte novo, não alvo total.** A cada período de
   rebalanceamento, o motor sorteia/seleciona N ações *novas* e adiciona à
   carteira existente — nunca vende. A carteira cresce ao longo do tempo
   (ex.: 60 trimestres × N ações). Isso é intencional (simula "comprar e
   nunca vender"), mas precisa estar visível em todo relatório de resultado,
   já que o tamanho final da carteira não é fixo.

2. **Deslistagem = perda total no evento.** Quando uma ação sai da base
   (falência, OPA, etc. — ex. Americanas, Oi, Cia. Iguaçu), a posição é
   zerada na data do evento. É a premissa mais conservadora e evita
   reintroduzir viés de sobrevivência.

3. **Dividendos são reinvestidos**, seguindo o mesmo critério de seleção do
   estudo em curso (não fica em caixa parado). Isso é especialmente
   importante para a comparação D (crescimento) vs. E (dividendos): caixa
   parado penalizaria E artificialmente.

4. **Baseline aleatório = 500 simulações Monte Carlo por período**, como
   padrão. Reportar a distribuição (mediana, percentil 10/90), nunca um
   único sorteio. Vale para todas as etapas que envolvem sorteio (A, B, C,
   D, E).

5. **Janelas móveis não são observações independentes.** Uma janela de 10
   anos rolando trimestre a trimestre se sobrepõe quase inteiramente com a
   vizinha — é essencialmente 1-2 "eventos" reais de 10 anos dentro do
   período total de dados, não dezenas de amostras independentes. Relatórios
   devem deixar isso explícito ao apresentar "X% das janelas bateram o
   Ibovespa".

6. **Disciplina point-in-time é responsabilidade do motor de seleção, não
   só do dado.** O painel traz `DT_RECEB` real, mas isso só protege contra
   viés de antecipação se o código de seleção também filtrar, em cada
   período, apenas o universo que era conhecido até aquela data (ex.: nunca
   usar a lista de setores de 2025 para selecionar em 2012).

7. **Sem custo de transação na v1.** Corretagem/emolumentos ficam de fora do
   motor por agora — decisão explícita de simplificação, não omissão. Fica
   registrado aqui e em cada `config.yaml` de estudo. Pode ser adicionado
   depois como parâmetro em `engine/portfolio.py`.

8. **Garimpo de hipótese.** Antes de rodar cada etapa (principalmente F em
   diante, com múltiplos valuations e combinações), registrar por escrito
   a expectativa do que deve ser confirmado — evita reescrever a narrativa
   depois de ver o resultado.

## Estrutura do repositório

```
backtests_fundamentalist_b3/
├── data/
│   ├── external/               # CDI, Selic, IPCA, Ibovespa — séries externas
│   ├── snapshot_painel/        # cópias versionadas do outro repo (painel,
│   │                           # registro de empresas, mapeamento de ticker,
│   │                           # universo investível), com hash em manifest.json
│   └── setor_mapping.csv       # consolidação das 53 categorias -> 10 setores macro
├── docs/
│   └── referencias/            # material de apoio que não é gerado pelo projeto
│       └── BacktestingEfeitoValor.pdf
├── src/
│   ├── engine/                 # motor compartilhado, importável (ver tabela abaixo)
│   │   ├── data_io.py
│   │   ├── universe.py
│   │   ├── selection.py
│   │   ├── portfolio.py
│   │   ├── monte_carlo.py
│   │   ├── benchmarks.py
│   │   ├── metrics.py
│   │   ├── config.py
│   │   ├── viz.py
│   │   ├── timing.py            # earnings yield vs. CDI, mediana expansível (Estudo D)
│   │   ├── valuation.py         # dez métricas de valuation, cascata de variantes (Estudo E)
│   │   ├── interface_export.py
│   │   └── interface_template.html
│   └── scripts/                # utilitários que rodam localmente, fora do motor
│       ├── baixar_ibovespa.py
│       ├── A_build_notebook.py / A_export_resultados.py / A_build_interface.py
│       ├── B_build_notebook.py / B_export_resultados.py / B_build_interface.py
│       ├── C_build_notebook.py / C_export_resultados.py / C_build_interface.py
│       ├── D_build_notebook.py / D_export_resultados.py / D_build_interface.py
│       └── E_build_notebook.py / E_export_resultados.py / E_build_interface.py
├── cases/
│   ├── A_aleatorio_universo/    # config.yaml + A_backtests.ipynb (fonte/definição do estudo)
│   ├── B_aleatorio_setorial/
│   ├── C_crescimento_vs_dividendos/
│   ├── D_aleatorio_timing_valuation/
│   ├── E_ranking_valuation/
│   └── .../                    # 1 notebook + config.yaml por estudo (ver seção abaixo)
├── results/
│   └── <estudo>/                # saída gerada, read-only -- ver detalhe abaixo
├── DECISOES.md
├── CLAUDE.md
└── README.md
```

`cases/<estudo>/` é a **fonte**: o notebook (metodologia, narrativa,
código de exploração) e o `config.yaml` que o estudo usa. `results/<estudo>/`
é a **saída**: o que o notebook produziu, exportado para arquivo, sem
precisar reabrir o Jupyter para consultar (ver DECISOES.md, decisão nº33,
para o racional completo dessa separação entre fonte e saída, e decisão
nº55 para o abandono do subdiretório de versão que essa saída tinha até
aqui). Para o Estudo A, hoje:

- `config_usado.json` — o `ConfigBacktest` exato que gerou o resultado
  (seed, N, M, `n_sims`, período), mais o hash do snapshot do painel usado
  e a contagem de vitórias por bloco — sem isso, comparar duas versões de
  um resultado vira arqueologia.
- `metrics_resumo.parquet` / `.csv` — a tabela de CAGR, volatilidade,
  drawdown, Sharpe, Sortino e Calmar (carteira mediana vs. CDI vs.
  Ibovespa).
- `equity_curve.parquet` / `.csv` — 1 linha por trimestre: índice de
  quota e valor em R$ (mediana + p10 + p90 das 500 simulações), lado a
  lado com CDI e Ibovespa.
- `auditoria_trimestral.csv` — a simulação ilustrativa única, trimestre a
  trimestre (valor no início, aporte, dividendo reinvestido, valor no
  fim, aporte acumulado, quota).
- `graficos/*.png` — as figuras do notebook, exportadas em arquivo (não
  só como saída de célula do Jupyter).
- `interface.html` — a página interativa autocontida (ver "Interface
  visual", abaixo); gerada **diretamente aqui**, não em `cases/`, porque é
  um resultado derivado do `config.yaml` do estudo, não parte da
  definição/código do estudo em si.

O notebook (`.ipynb`) em si só existe em `cases/` — não é duplicado para
`results/`; `results/` é sempre gerável de novo a partir de `cases/` +
`src/engine/` (por isso os geradores de `src/scripts/`).

## Estudos A, B, C, D e E — detalhamento

Ver `DECISOES.md` para o racional completo (por que essas escolhas, o que
foi testado, um bug real encontrado e corrigido). Resumo operacional:

- **A — aleatório puro.** Sorteia N códigos CVM do universo elegível
  completo, a cada trimestre, sem filtro. 1 backtest, rodado como
  distribuição (500 simulações Monte Carlo).
- **B — aleatório setorial.** Repete A restringindo o universo a cada um
  dos **10 setores macro** (`data/setor_mapping.csv`, consolidação de 53
  categorias `setor_atividade` do painel na taxonomia de 10 "Setores
  Econômicos" da B3 + um 11º bucket `Não Classificado`, excluído do
  estudo). Gera 10 sub-backtests, no mesmo notebook via laço; resultados
  em formato longo (1 tabela + coluna `setor`, não 1 pasta por setor —
  ver DECISOES.md, decisão nº35) em `results/B_aleatorio_setorial/`.
- **C — crescimento vs. dividendos.** Repete A restringindo o universo a
  dois buckets por período — Crescimento e Dividendos —, classificados
  pelo `DIVIDEND_YIELD` (TTM) do próprio período via **corte pela
  mediana entre as empresas pagadoras daquele trimestre**
  (`universe.classificar_crescimento_dividendos`), nunca um valor de
  referência fixo. Empresa com `DIVIDEND_YIELD` ausente no trimestre
  fica de fora dos dois buckets (não classificável), nunca tratada como
  Crescimento por omissão — ver DECISOES.md, decisão nº37, inclusive a
  cobertura real do dado (bem abaixo do que se estimava antes: nunca
  passa de ~71%, mesmo nos anos mais recentes). Gera 2 sub-backtests, no
  mesmo formato longo de B, em
  `results/C_crescimento_vs_dividendos/`.
- **D — timing de valuation.** Repete A, mas só compra no trimestre se o
  mercado estiver classificado "barato"; nos trimestres "caro", o valor
  do aporte fica em caixa rendendo CDI. "Barato" é definido pelo
  **earnings yield mediano do universo elegível** (`1/P_L`, empresas
  lucrativas) menos o **CDI anualizado** do trimestre — não pelo
  Ibovespa (índice de preço, sem informação de lucro) nem pela Selic
  isolada (só custo de oportunidade) — comparado à própria **mediana
  expansível e estritamente anterior** desse spread (`src/engine/timing.py`),
  nunca um valor de referência fixo. `periodo_inicio` é `2014Q1` (dá 8
  trimestres prévios de aquecimento ao corte expansível). Resultado
  real, comparado a A recalculado na mesma janela: D não bateu A nem em
  CAGR nem em risco-ajustado nesta janela específica — ver DECISOES.md,
  decisões nº40-41, para o resultado completo e a ressalva sobre poder
  estatístico. Único backtest (não tem sub-séries como B/C), em
  `results/D_aleatorio_timing_valuation/`.
- **E — ranking por métrica de valuation.** Primeira regra de seleção
  **não-aleatória** da escada: a cada trimestre, rankeia todo o universo
  elegível de mercado (o mesmo de A) por uma métrica de valuation e
  compra o top-10 do ranking, sem sorteio. Das dez métricas pedidas pelo
  usuário (P/L, EV/EBITDA, P/VPA, Dividend Yield, EV/Receita, FCF Yield,
  PEG, DCF, NAV, Lucro Residual — fórmulas e variantes hierárquicas
  completas em DECISOES.md, decisão nº42), 8 rodam de fato como
  sub-backtests comparáveis entre si (mesmo desenho de comparabilidade
  do Estudo B); DCF e NAV ficam como abas "pendentes" na interface, sem
  simulação nem aproximação de baixa confiança, porque dependem de dado
  externo que o painel não tem (WACC/crescimento futuro para DCF; valor
  justo dos ativos para NAV — detalhe exato do que falta na decisão
  nº42). `periodo_inicio` é `2012Q1` (não `2010Q1` como A/B/C), porque a
  cobertura das 8 métricas no universo elegível é próxima de 0% antes
  disso — ver DECISOES.md, decisão nº43, para os números de cobertura
  medidos. Um bug real de dado (`ACOES_CIRCULACAO` implausível
  corrompendo `VALOR_MERCADO` e as métricas que dependem dele) foi
  encontrado pelo usuário, diagnosticado e corrigido nesta mesma sessão
  — decisão nº44, com os números abaixo já corrigidos: P/VPA (28% CAGR,
  melhor Sharpe) e FCF Yield (28% CAGR) lideram — os dois eram,
  incorretamente, os piores resultados do estudo antes da correção, o
  oposto do que a literatura de value investing sugere; Lucro Residual
  continua o único CAGR negativo do grupo, achado registrado sem
  suavização, seguindo a decisão nº8. Decisão nº44 também compara os
  resultados com a literatura acadêmica/de mercado brasileira e
  internacional. Gera 8 sub-backtests reais + 2 pendentes, no mesmo
  formato longo de B, em `results/E_ranking_valuation/`.

Cada estudo vive em **uma pasta só** em `cases/` com **um notebook só** —
B, C e E não geram 10/2/8 notebooks separados; um laço dentro do notebook
percorre os setores/buckets/métricas reaproveitando as mesmas funções do
motor (`src/engine/`). Ver DECISOES.md, seção "Estrutura de cases", para o
porquê dessa escolha.

### Motor (`src/engine/`)

| Módulo | Responsabilidade |
|---|---|
| `data_io.py` | Leitura pura: painel, universo investível, mapeamento setor/ticker, CDI/Selic/IPCA/Ibovespa |
| `universe.py` | Universo elegível por período (negociabilidade real + dado utilizável); classificação setorial e crescimento/dividendos |
| `selection.py` | Regras de seleção (hoje: só aleatória — ponto de extensão para F em diante) |
| `portfolio.py` | Motor de simulação vetorizado (numpy) — avança no tempo, compra, reinveste, trata deslistagem, saneia dividendo por ação implausível (DECISOES.md, decisão nº29, reverificada na nº31); caixa ocioso pode render CDI (`remunerar_caixa_cdi`, opcional, usado por D — decisão nº40) |
| `monte_carlo.py` | Repete o motor N vezes com seeds independentes + agrega distribuição |
| `timing.py` | Estudo D: earnings yield mediano do universo elegível menos CDI anualizado (spread de prêmio de risco), classificação "barato"/"caro" por mediana expansível estritamente anterior (decisão nº40) |
| `benchmarks.py` | CDI, Selic, IPCA, Ibovespa agregados por trimestre |
| `metrics.py` | Índice de quota (performance isenta do efeito do aporte), CAGR, volatilidade, drawdown, janelas móveis e em blocos, Sharpe/Sortino/Calmar |
| `config.py` | Schema e gravação do `config_usado.json` de cada resultado |
| `viz.py` | Paleta de cores padronizada (cor fixa por estudo; CDI/Ibovespa sempre com a mesma cor de comparação) e rótulo de valor final ao lado de cada linha de gráfico |

Scripts auxiliares (não fazem parte do motor importável) vivem em
`src/scripts/` — ex.: `baixar_ibovespa.py`, que roda localmente para gerar
`data/external/pontos_ibovespa_diario_1993-2026.csv` (nome alinhado à
convenção dos outros 3 arquivos de `data/external/`; ver DECISOES.md,
decisão nº33) — e os geradores de `cases/` e `results/` a partir do motor
(um notebook, uma exportação de resultados e uma interface por estudo),
nomeados `{Letra}_build_notebook.py` / `{Letra}_export_resultados.py` /
`{Letra}_build_interface.py` (ver DECISOES.md, decisão nº35, para o
racional de manter esses geradores e dessa convenção de nome — eles não
são código de uso diário, são a fonte determinística que regenera
`cases/*.ipynb` e `results/*` sempre que o motor ou o dado mudam).

O motor é **vetorizado** (matrizes numpy `[período x ativo]` pré-calculadas
uma vez por estudo) — 500 simulações Monte Carlo do estudo A rodam em ~3,5s
com os dados reais. Uma primeira versão baseada em dicts Python levava
~12 minutos para o mesmo Monte Carlo; foi descartada antes de qualquer
entrega (ver DECISOES.md, sessão 2).

O universo elegível (`universe.universo_elegivel`) exige negociabilidade
real, não apenas "ter preço no painel": intersecta o universo investível
validado do repositório de dados (liquidez mínima já filtrada, ver
`data/snapshot_painel/investable_tickers_per_period_validated.json` e
`excluded_tickers.csv`) com a disponibilidade de dado fundamentalista
utilizável (ver DECISOES.md, sessão 3, decisão nº10).

### Dado ausente: medido, não removido nem imputado

O painel tem cobertura desigual ao longo do tempo — quantificado no
notebook A, seção 3.1: cobertura de dado fundamentalista utilizável de
apenas ~33% do universo investível em 2010Q1-2010Q3, subindo para ~80% já
em 2010Q4, e para >90% a partir de 2020; `DIVIDEND_YIELD` fica 100%
ausente até 2011Q3. A política do projeto é excluir uma empresa só
no(s) trimestre(s) em que falta dado (já implementado em
`universe.universo_elegivel`), nunca remover a empresa do painel inteiro
nem imputar o valor ausente — as duas alternativas foram avaliadas e
descartadas por motivo explícito (ver DECISOES.md, sessão 5, decisão
nº19).

### Rentabilidade: índice de quota, não valor em reais

Como a carteira recebe aporte novo a cada trimestre, `valor_carteira`
sozinho **não mede performance** — mistura desempenho de mercado com o
efeito de você ter colocado mais dinheiro dentro (ver DECISOES.md, sessão
3, decisão nº11, para o racional completo e o bug que isso causava nas
métricas da sessão 2). Toda análise de rentabilidade agora passa por
`metrics.indice_quota` (estilo "cota" de fundo, isento do efeito do
aporte) — comparável diretamente com `(1 + retorno_benchmark).cumprod()`
de qualquer benchmark carregado pelo motor (CDI, Selic, IPCA, Ibovespa).
Os gráficos e tabelas dos notebooks usam CDI e Ibovespa como comparativos
— Selic fica de fora por ficar praticamente colada ao CDI no período (ver
DECISOES.md, sessão 5, decisão nº20). `valor_carteira`/`valor_com_aportes`
continuam existindo, para a pergunta complementar "quanto dinheiro eu
teria de verdade" (money-weighted).

### Janelas de análise: móveis (sobrepostas) e em blocos (não sobrepostas)

Com 16 anos de dados (2010-2025, 64 trimestres), o motor oferece **duas**
formas de recortar o tempo, cada uma respondendo uma pergunta diferente
(ver DECISOES.md, sessão 3, decisão nº12, para a defesa completa dos dois
lados):

- `metrics.retornos_por_bloco` — blocos de ano-calendário **não
  sobrepostos** (1, 2 e 4 anos → 16, 8 e 4 barras comparáveis a um
  relatório de fundo; 8 anos dá só 2 blocos, mantido como número de
  referência, não como gráfico). Observações independentes entre si, mas
  poucas.
- `metrics.janelas_moveis` — janelas **móveis** de 1/2/4/8 anos
  (12/24/48/96 meses), passo de 1 trimestre, com retorno já anualizado
  para comparação entre janelas de tamanhos diferentes. Muitos pontos,
  mas fortemente correlacionados entre si — não são observações
  independentes (decisão nº5 da sessão 1).

No notebook A, cada duração de janela móvel é visualizada como um
**box-plot** (mínimo/1º quartil/mediana/3º quartil/máximo do retorno
anualizado de todas as janelas daquela duração), não como uma linha do
tempo — o formato de linha ficou ruidoso e pouco intuitivo em uso real;
ver DECISOES.md, sessão 4, decisão nº17.

### Avaliação de risco: Sharpe, Sortino e Calmar

Retorno isolado (CAGR) não diz se ele veio "de graça" ou custou muita
oscilação pelo caminho. Seguindo a prática padrão de avaliação de
backtests/estratégias (ver DECISOES.md, sessão 4, decisão nº15, para as
fontes consultadas), o motor também calcula:

- `metrics.sharpe_ratio` — retorno em excesso ao CDI (ativo livre de
  risco local), dividido pela volatilidade desse excesso, anualizado.
- `metrics.sortino_ratio` — mesma ideia, mas penaliza só a volatilidade
  "para baixo" (quedas), não toda a oscilação.
- `metrics.calmar_ratio` — CAGR dividido pelo drawdown máximo em módulo:
  retorno anualizado por unidade da pior queda observada.

Nenhuma das três substitui as outras — cada uma responde uma pergunta
diferente sobre o que significa "risco" (dispersão total, dispersão só de
perdas, ou a pior perda já vivida). O notebook A reporta as três lado a
lado com CAGR/volatilidade/drawdown na tabela-resumo.

### Interface visual (implementada na sessão 6, ampliada na sessão 6)

A interface mostra os 64 trimestres como um painel de tickers agrupado
por setor (opacidade = negociado ou não naquele trimestre; hachurado =
negociado mas sem dado fundamentalista utilizável; verde = selecionado
naquele trimestre), sempre visível por inteiro na página — sem scroll
interno; quando não cabe na tela, é a própria página que rola, não uma
janela dentro dela (DECISOES.md, decisão nº32). Dois gráficos são
construídos progressivamente até o trimestre escolhido (rentabilidade
acumulada em índice de quota, e valor em R$); um terceiro gráfico, fixo
no trimestre selecionado, coloca N no eixo X (1 a 40) e a mesma
rentabilidade acumulada no eixo Y — mostra como a distribuição de
retorno (mediana + faixa p10-p90) muda com o tamanho da carteira, no
trimestre atual (decisão nº32). N (1-40) e M (aporte trimestral) são os
inputs do usuário. Arquitetura (ver DECISOES.md, decisões nº8, 25-28,
32): o motor exporta um JSON compacto por backtest — 40 cenários de N
pré-computados (500 simulações Monte Carlo cada) mais uma simulação
ilustrativa para a seleção exibida em verde — e uma página HTML/JS
autocontida (sem servidor) renderiza a interação. Isso é possível porque
a seleção de tickers depende só de N (nunca de M) e o sistema é
exatamente linear em M — verificado por teste numérico, não só lido no
código (decisão nº26) — então M fica livre e contínuo no navegador, sem
reimplementar o motor em JavaScript. Reaproveitável por qualquer estudo:
`src/engine/interface_export.py` (exportação, sem duplicar lógica do
motor) e `src/engine/interface_template.html` (HTML/CSS/JS único) não
mudam de um estudo para outro — só o script de fiação por estudo
(`src/scripts/A_build_interface.py`, `B_build_interface.py`, e
futuramente `C_build_interface.py`) muda. A saída vai direto para
`results/<estudo>/interface.html` (decisão nº33) — a interface
nunca fica em `cases/`.

Desde a sessão 6, continuação (decisão nº35), a interface suporta
**múltiplas abas** — uma por sub-backtest de um estudo: A continua com 1
aba só (a barra de abas fica escondida), B tem 10, uma por setor, cada
uma com seu próprio teto de N (`interface_export.n_maximo_sensato`,
`min(40, nº de tickers distintos que já estiveram elegíveis naquele
setor)`) e seu próprio painel de tickers, que renderiza visivelmente
menor para um setor pequeno que para um grande — sem nenhuma regra de
CSS especial, só porque o painel é reconstruído do zero a partir dos
dados de cada aba e não tem altura fixa. O mecanismo de N maior que o
universo disponível é **do motor**, não da interface: `selection.
selecionar_aleatorio` já escolhe `min(N pedido, ativos disponíveis
naquele trimestre)` desde a primeira versão do motor — o slider da
interface só evita pedir ao servidor cenários de N que nunca seriam
diferentes do teto do sub-universo.

O painel visual de cada aba também precisa saber, por setor, quais
tickers estão "disponíveis mas não elegíveis" (negociados mas sem dado
fundamentalista utilizável) — `universe.universo_investivel_por_setor`
existe só para isso, depois de um bug real ter sido encontrado ao testar
a interface de B com dados reais: sem essa função, toda aba mostrava o
universo investível do **mercado inteiro**, não do setor, e o painel
nunca encolhia entre setores (ver DECISOES.md, decisão nº36).

Desde o Estudo E (decisão nº43), o template também suporta uma aba
**"pendente"** — genérico, não específico de E: em vez de um payload de
simulação, a aba carrega só um motivo em texto, e a interface esconde os
três blocos de conteúdo normal (controles, período, gráficos/painel) e
mostra uma mensagem explicando o que falta, com um botão de aba com borda
tracejada em vez da contagem de tickers. Usado pelas duas abas de E sem
simulação (DCF, NAV) até que os dados externos que faltam (decisão nº42)
sejam coletados; reaproveitável por qualquer estudo futuro com um
sub-caso ainda não implementável.

## Literatura de referência

- UFU (repositório institucional) — *Backtesting do Efeito Valor em
  Portfólios no Mercado Acionário Brasileiro, 2007–2022*: carteiras por
  quintil de P/VPA, P/L, Preço/EBITDA, Preço/FCL vs. Ibovespa/CDI.
- Congresso Even3 — Piotroski F-Score, filtros de Graham, Fórmula Mágica de
  Greenblatt aplicados a 598 ações brasileiras não-financeiras (2006–2019).
- NEFIN/FEA-USP — fatores de risco brasileiros estilo Fama-French
  (mercado, SMB, HML, WML, IML), público e gratuito:
  https://nefin.com.br/data/risk-factors/
- arXiv (2025) — *AlphaX*, estratégia de value investing com IA para o
  mercado brasileiro.
- LuxAlgo — *Top 7 Metrics for Backtesting Results* (CAGR, Sharpe, drawdown
  máximo, profit factor, win rate, Calmar, Sortino).
- Quantt — *Sharpe Ratio: Formula, Calculation & How to Use It* (fórmula,
  anualização a partir de dados periódicos, faixas de referência).
- Swan Global Investments — *Trailing vs. Rolling Returns* (por que
  retornos móveis são melhores para avaliar consistência, e como
  visualizá-los como faixa de resultados em vez de linha do tempo).

## Status

`src/engine/` implementado e testado com os dados reais (A, B, C, D e E
rodam ponta a ponta, com o universo investível real e o índice de quota
como base de toda métrica de rentabilidade). O painel de dados foi
ressincronizado com o repositório de origem na sessão 6 (DECISOES.md,
decisão nº31) — a correção de `ACOES_CIRCULACAO` feita lá é parcial por
desenho da própria origem, então o saneamento defensivo do motor
(`sanear_dividendo_por_acao`, decisão nº29) continua ativo e necessário.
`cases/A_aleatorio_universo/` é o mais completo: universo elegível
explicado e visualizado com cobertura de dado fundamentalista
quantificada, Monte Carlo, índice de quota vs. CDI/Ibovespa (Selic fora
dos gráficos por decisão de projeto) com o retorno final rotulado ao
lado de cada linha, valor em R$ como contexto complementar (mesmo
tratamento de rótulo), retorno por blocos de ano-calendário (valor
escrito em cada barra, contagem de quantos blocos bateram cada
benchmark, tratado como evidência primária) e retorno móvel por duração
de janela (box-plot de distribuição, outliers extremos omitidos do
desenho sem alterar o cálculo, tratado como contexto secundário), e uma
tabela-resumo com CAGR, volatilidade, drawdown, Sharpe, Sortino e Calmar
acompanhada de um glossário com faixas de referência de bom/ruim para
cada métrica — tudo com narrativa em tom afirmativo explicando cada
etapa, seguindo a paleta de cores padronizada (`viz.py`).
`cases/B_aleatorio_setorial/` foi levado à mesma profundidade de análise
de A na sessão 6, continuação: 10 sub-backtests setoriais no mesmo
notebook via laço, hipótese pré-registrada antes do Monte Carlo,
comparação sobreposta entre setores, pequenos múltiplos por setor, taxa
de vitória por bloco de 1 ano, tabela de métricas-resumo por setor
(deliberadamente não ordenada por CAGR), e exportação completa em
`results/B_aleatorio_setorial/` em formato longo (ver DECISOES.md,
decisão nº35). `cases/C_crescimento_vs_dividendos/` foi levado à mesma
profundidade, ainda na sessão 6: 2 sub-backtests (Crescimento e
Dividendos) no mesmo notebook via laço, cobertura de `DIVIDEND_YIELD`
medida e documentada (nunca passa de ~71%, mesmo nos anos mais
recentes), hipótese pré-registrada antes do Monte Carlo, comparação
sobreposta entre os 2 buckets (com faixa p10-p90 visível, diferente de
B), taxa de vitória por bloco de 1 ano, tabela de métricas-resumo, e
exportação completa em `results/C_crescimento_vs_dividendos/` em
formato longo (ver DECISOES.md, decisões nº37 e nº38). `cases/D_aleatorio_timing_valuation/`
foi construído na mesma sessão: 1 backtest condicionado a um sinal de
timing de mercado (earnings yield do universo elegível menos CDI,
cortado pela própria mediana expansível estritamente anterior --
`src/engine/timing.py`), comparado a A recalculado na mesma janela de
tempo (2014Q1-2025Q4), hipótese pré-registrada antes do Monte Carlo,
gráfico de spread/classificação, comparação D vs. A, taxa de vitória por
bloco de 1 ano, fração do tempo investido vs. em caixa, tabela de
métricas-resumo, e exportação completa em
`results/D_aleatorio_timing_valuation/` (ver DECISOES.md, decisões
nº40 e nº41 -- inclusive o resultado real: D não bateu A nesta janela,
nem em CAGR nem em risco-ajustado). `cases/E_ranking_valuation/` foi
construído nesta sessão: 8 backtests individuais (um por métrica de
valuation computável) rankeando o universo elegível de mercado a cada
trimestre e comprando o top-10, sem sorteio -- primeira regra de seleção
não-aleatória da escada -- mais 2 métricas (DCF, NAV) deliberadamente
deixadas sem simulação por falta de dado externo, com o motivo exato
documentado tanto no notebook quanto na interface. Cobertura de dado
medida por métrica e por ano antes de fixar `periodo_inicio = 2012Q1`,
hipótese pré-registrada antes do Monte Carlo, comparação sobreposta
entre as 8 métricas, pequenos múltiplos, taxa de vitória por bloco de 1
ano, tabela de métricas-resumo, e exportação completa em
`results/E_ranking_valuation/` em formato longo (ver DECISOES.md,
decisões nº42-44 -- inclusive um bug real de dado encontrado pelo
usuário e corrigido nesta sessão, decisão nº44: `ACOES_CIRCULACAO`
implausível corrompia `VALOR_MERCADO` e as métricas que dependem dele;
depois da correção, P/VPA e FCF Yield lideram — os dois eram,
incorretamente, os piores resultados do estudo antes da correção —,
Lucro Residual continua o único CAGR negativo do grupo). A interface
interativa das janelas trimestrais (ver seção acima)
está implementada e publicada para os 5 estudos: A (1 aba, 64 janelas),
B (10 abas, uma por setor, cada uma com seu próprio teto de N, 64
janelas), C (2 abas, uma por bucket de estilo, ambas com teto de N = 40,
57 janelas), D (1 aba, 48 janelas, com um badge por trimestre mostrando
"Barato — comprando" ou "Caro — só caixa (CDI)") e E (10 abas -- 8 com
simulação real, teto de N = 40 cada, 56 janelas; 2 "pendentes", sem
simulação, mostrando o motivo do dado faltante). Desde a consolidação da
sessão 6, `results/A_aleatorio_universo/`, `results/B_aleatorio_setorial/`,
`results/C_crescimento_vs_dividendos/`, `results/D_aleatorio_timing_valuation/`
e `results/E_ranking_valuation/` contêm a exportação completa
(gráficos, tabelas, `config_usado.json` e `interface.html` — ver
"Estrutura do repositório", acima, e DECISOES.md, decisões nº33, nº35,
nº37, nº38, nº40, nº41, nº42 e nº43). Com A, B, C, D e E completos --
incluindo a primeira família de estudos com critério de **seleção**
fundamentalista de verdade, não mais só filtro de universo ou timing por
cima do sorteio aleatório --, o próximo passo natural é a etapa F da
escada (combinação simples de mais de uma métrica de valuation como
critério único de seleção, ver tabela acima), e, em paralelo, coletar o
dado externo que falta para DCF e NAV (decisão nº42) para completar as
duas abas pendentes de E.
