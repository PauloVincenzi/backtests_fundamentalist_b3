# backtests_fundamentalist_b3

Motor de backtest para estratégias de seleção de carteira no mercado acionário
brasileiro (B3), construído sobre dado fundamentalista point-in-time (sem
viés de antecipação), da Economatica.

## Objetivo

A pergunta central é: **estratégias baseadas em fundamentos batem uma
seleção aleatória de ações, no mercado brasileiro, em bases
point-in-time?**

Em vez de ir direto para um modelo multifator, o projeto sobe uma escada de
complexidade, isolando **uma variável por vez**, sempre comparado contra o
mesmo chão: o excesso sobre a seleção aleatória (Estudo A) **na mesma janela
e no mesmo cenário**, ao lado do CDI e do Ibovespa. Estudos que giram a
carteira (o F) têm uma régua a mais: a mesma rotação, com o ranking sorteado.

| Etapa | O que testa | Isola |
|---|---|---|
| A | Aleatório puro, universo elegível inteiro | nada — é o baseline |
| B | Aleatório dentro de 1 setor macro por vez (10 variantes) | efeito setorial |
| C | Aleatório dentro de 1 bucket de estilo por vez (Crescimento/Dividendos, por DY) | efeito de estilo de dividendo |
| D | Aleatório, mas só compra quando o mercado está "barato" (earnings yield − CDI); caixa rende CDI nos meses "caros" | efeito de timing de mercado por valuation |
| E | Ranking por 1 métrica de valuation por vez, sem sorteio (top-N do ranking), 8 variantes comparáveis | primeira regra de seleção não-aleatória, isolada por métrica |
| F | Igual a E (mesmas 8 métricas, mesmo universo), mas vende ao sair do top-N (rotação) e paga imposto de ganho de capital; régua própria: a **rotação sorteada** (mesmo motor, N e imposto, ranking sorteado a cada rodada) | efeito de rotação de carteira vs. buy-and-hold, e o sinal de valuation vs. a rotação sem sinal |
| G | Combinação simples de mais de uma métrica de valuation como critério único de seleção | efeito de combinar sinais de valuation |
| H+ | Árvore de decisão / ML sobre múltiplos sinais | combinação de sinais mais geral |

Cada estudo roda em **6 cenários** — duas dimensões do mesmo config, nunca
estudos separados:

| | `nenhum` | `acao` | `carteira` |
|---|---|---|---|
| série de preço | `EX_DIVIDENDO` | `AJUSTADO` | `EX_DIVIDENDO` |
| provento em dinheiro | retirado | reinvestido na própria ação, na data-ex | creditado no mês da data-ex e reinvestido pelo critério do estudo na rodada seguinte |

× frequência das rodadas (compra e aporte): **Q** (trimestral, R$ 1.000 por
rodada) ou **M** (mensal, R$ 333,33); a marcação é sempre mensal. Os resultados
de um cenário ficam em `results/<estudo>/<frequência>_<tratamento>/` (ex.:
`Q_carteira`). Janela comum: **1997-01 a 2025-12** (o D simula de 1999-01,
por precisar de 24 meses de histórico do sinal).

Cada etapa vive em `cases/<letra>_<nome>/` (1 notebook + `config.yaml`). O
histórico completo de como a tabela acima evoluiu está em `DECISOES.md`.

## Meios

- **Dado point-in-time da Economatica** (`data/base_final/`): 1 linha por
  ticker × mês elegível, cada balanço só a partir de quando ficou público.
- **A unidade é a empresa**: no máximo 1 ticker por empresa por rodada, a
  classe mais líquida em 12 meses (com histerese), no sorteio e no ranking.
- **Monte Carlo como baseline**: toda variante com sorteio roda como
  distribuição (500 simulações), nunca como um único resultado; o ranking,
  determinístico, roda 1.
- **Ranking na forma de rendimento**: toda métrica de valuation é ranqueada
  como rendimento, maior = melhor (E/P, EBITDA/EV, VPA/P, Receita/EV, FCF/VM);
  numerador negativo vai para o fim do ranking, e denominador não positivo
  (EV, valor de mercado ou PL ≤ 0) tira a empresa do ranking — definição da
  estratégia, que deixa de fora empresas com caixa líquido maior que o valor de
  mercado.
- **Um motor, muitos estudos**: cada regra de seleção é só uma função de
  "quais tickers, que peso, em que período" — o resto (avançar no tempo,
  aplicar retorno, comparar com benchmark, os 6 cenários) é compartilhado,
  vive em `src/engine/` e não é duplicado por estudo (ver `CLAUDE.md`).

### As 8 decisões de design que evitam viés implícito no motor

Fechadas em 09/09/2026, revistas na refatoração de 01/10/2026; qualquer
mudança futura é registrada em `DECISOES.md`, não só no código.

1. **N empresas por rodada = aporte novo, não alvo total.** A carteira nunca
   vende — cresce a cada rodada (regra de A a E; F é a exceção deliberada).
   As N são empresas distintas (1 ticker por empresa).
2. **Fim da série de preço: perda total só sem sucessor.** No mês seguinte
   ao último preço, a posição migra para o ticker novo se for o mesmo papel
   renomeado; é vendida ao último preço (e o caixa volta à regra de seleção)
   se outra classe da mesma empresa continua negociando; e é perda total se
   não há sucessor — a premissa conservadora contra viés de sobrevivência,
   que vale também para incorporação por outra empresa (a base não traz o
   tipo do evento). Revista em 03/10/2026 (`DECISOES.md`, nº180).
3. **O dividendo é uma dimensão do cenário**, não uma escolha fixa:
   retirado (`nenhum`), reinvestido na própria ação (`acao`) ou reinvestido
   pelo critério do estudo (`carteira`, o desenho original). Todo caixa
   parado rende CDI.
4. **Baseline aleatório = 500 simulações Monte Carlo**; reportar
   distribuição (mediana + percentil 10/90), nunca um sorteio só.
5. **Janelas móveis sobrepostas não são observações independentes** — a
   robustez usa blocos não sobrepostos de 1 ano e bootstrap de blocos.
6. **Disciplina point-in-time é do código de seleção**, não só do dado —
   em cada mês, usa só o que era conhecido até aquela data.
7. **Sem custo de transação** — simplificação explícita, que pesa mais no
   cenário mensal e na rotação; F paga imposto de ganho de capital, sem
   corretagem.
8. **Garimpo de hipótese**: antes de rodar cada etapa, registrar por
   escrito a expectativa — evita reescrever a narrativa depois do
   resultado.

## Estrutura do repositório

```
backtests_fundamentalist_b3/
├── interface.html                      # interface interativa única (abre com duplo clique, offline): os 6 estudos,
│                                        # os 6 cenários como controles e o comparador; lê results/dados/*.js
├── cases/                              # fonte de cada estudo: 1 notebook + config.yaml (o notebook é a fonte)
│   ├── A_aleatorio_universo/           # Estudo A — seleção aleatória, universo inteiro
│   ├── B_aleatorio_setorial/           # Estudo B — aleatório restrito a 1 setor por vez
│   ├── C_crescimento_vs_dividendos/    # Estudo C — aleatório, bucket Crescimento vs. Dividendos
│   ├── D_aleatorio_timing_valuation/   # Estudo D — aleatório + timing de mercado (earnings yield vs. CDI)
│   ├── E_ranking_valuation/            # Estudo E — ranking por métrica de valuation, top-N sem sorteio
│   └── F_rotacao_valuation/            # Estudo F — igual a E, mas com rotação (vende ao sair do top-N)
│
├── results/                            # saída gerada (read-only, regerável a partir de cases/ + src/)
│   ├── <estudo>/                       # tabelas do estudo, graficos/ e uma pasta por cenário (ver abaixo)
│   └── dados/                          # dado da interface: <L>_<cenário>.js, <L>_estudo.js e indice.js (schema 2)
│
├── src/
│   ├── engine/                         # motor compartilhado, importável — nunca duplicado por estudo
│   │   ├── data_io.py                  # leitura da base final, Cotações, Proventos, cadastro, demonstrativos e séries externas
│   │   ├── universe.py                 # universo elegível por mês; 1 classe por empresa (liquidez, histerese); buckets de C
│   │   ├── setores.py                  # setor da Economatica → 10 setores macro (NAICS só dentro de "Outros")
│   │   ├── selection.py                # regras de seleção (aleatória; ranking top-N por métrica)
│   │   ├── portfolio.py                # simulação: as 3 séries de preço, proventos, rodadas Q/M, fim de série, rotação
│   │   ├── deslistagem.py              # classifica cada fim de série: mesmo papel renomeado, outra classe, deslistagem
│   │   ├── valuation.py                # as 8 métricas de valuation (na forma de rendimento) sobre a base final, pisos/tetos
│   │   ├── timing.py                   # sinal de timing de mercado (earnings yield vs. CDI) do Estudo D
│   │   ├── monte_carlo.py              # repete o motor N vezes com seeds independentes, agrega a distribuição
│   │   ├── benchmarks.py               # CDI, Selic, IPCA, Ibovespa por frequência; deflator IPCA
│   │   ├── metrics.py                  # índice de quota, CAGR, volatilidade, drawdown, Sharpe/Sortino/Calmar, blocos
│   │   ├── robustez.py                 # bootstrap de blocos e correção de Bonferroni
│   │   ├── estudo.py                   # runner: variantes × 6 cenários × N, réguas (A_ref, ROT_ref), tabelas, exportação
│   │   ├── config.py                   # schema do config e gravação do config_usado.json
│   │   ├── viz.py                      # paleta de cores e gráficos padrão (matplotlib) dos estudos
│   │   └── interface/                  # interface v2: payload.py (dado, schema 2), render.py (monta o interface.html),
│   │                                    # tokens.py (css/tokens.css gerado do viz.py), templates/, css/, js/ (módulos
│   │                                    # sob window.B3) e vendor/ (ECharts 6, Apache-2.0, embutido no HTML)
│   │
│   ├── scripts/                        # utilitários que rodam localmente, fora do motor importável
│   │   ├── exportar_estudo.py                             # exportador genérico: --estudo X [--freq] [--dividendo];
│   │   │                                                  # grava results/<estudo>/, results/dados/ e o interface.html
│   │   ├── auditoria_point_in_time.py                     # auditoria sob demanda: nenhum insumo usado antes de ficar público
│   │   ├── auditoria_metricas_cegas.py                    # auditoria sob demanda: as 8 métricas refeitas das extrações brutas × motor
│   │   ├── auditoria_simulacao.py                         # auditoria sob demanda: carteira de 1 ação e carteira em caixa × cálculo à mão
│   │   ├── _baixar_ibovespa.py                            # baixa a série diária do Ibovespa para data/external/
│   │   ├── _construir_universo_investivel_cotahist.ipynb  # 1º a rodar: universo (COTAHIST → identidade na Economatica → auditoria)
│   │   ├── _extrair_cotacoes_economatica.ipynb            # extrai Cotações (preço/volume) via Excel Add-in da Economatica
│   │   ├── _extrair_proventos_economatica.ipynb           # extrai Proventos via Excel Add-in e os estrutura (tipo, R$/ação, fator)
│   │   ├── _extrair_quantidade_acoes_economatica.ipynb    # extrai Quantidade de Ações (série trimestral) via Excel Add-in
│   │   ├── _extrair_dados_cadastrais_economatica.ipynb    # extrai Dados Cadastrais (CNPJ, setor, ISIN, situação...) via Add-in
│   │   ├── _extrair_demonstrativos_financeiros_economatica.ipynb  # extrai os 115 atributos de demonstrativos
│   │   │                                                  # (DRE, balanço, DFC, DOAR, banco, seguradora, controle) via Add-in,
│   │   │                                                  # com a data em que cada balanço ficou público
│   │   ├── _extrair_indicadores_financeiros_economatica.ipynb  # extrai os 67 indicadores financeiros (série trimestral)
│   │   ├── _extrair_indicadores_mercado_economatica.ipynb # extrai os 15 indicadores de mercado (série mensal) e audita
│   │   │                                                  # o point-in-time (data de divulgação × data do balanço)
│   │   ├── _consolidar_dados.ipynb                        # último a rodar: junta as 7 extrações no universo mensal, point-in-time
│   │   │                                                  # → data/base_final/
│   │   ├── _opcionais_economatica.py                      # texto do 12º argumento consolidado/individual das fórmulas
│   │   ├── _zeros_estruturais_economatica.py              # troca por ausência o zero de item inexistente no plano de contas
│   │   └── _calcular_excels_economatica.py                # automatiza o cálculo dos .xlsx no Excel (pywin32/pyautogui)
│   │
│   └── tests/                          # pytest: caracterização do núcleo, motor com dado sintético, interface e,
│                                        # marcados `dados`, conferências contra a base real (pulam sem data/)
│
├── data/                                # não versionado (.gitignore) — grande, binário e/ou reproduzível da origem
│   ├── README.md                       # o único arquivo versionado de data/: o que fica aqui e como reobter
│   ├── B3_COTAHIST/                    # arquivos anuais da B3 (entrada do universo investível)
│   ├── universo_investivel/            # saída de _construir_universo_investivel_cotahist.ipynb: etapas A/B/final,
│   │   └── identidade/                 # funil de auditoria, manifest e histórico; .xlsx das 2 rodadas de identidade
│   ├── cotacoes_economatica/           # Cotações (as 3 séries de fechamento e o volume); atributos/ com os .xlsx
│   ├── proventos_economatica/          # Proventos extraídos + proventos_estruturados.parquet
│   ├── quantidade_acoes_economatica/   # Quantidade de Ações
│   ├── dados_cadastrais_economatica/   # Dados Cadastrais, 1 linha por ticker
│   ├── demonstrativos_financeiros_economatica/  # bases longa/larga, controles, relatórios, manifest; atributos/ (.xlsx)
│   ├── indicadores_financeiros_economatica/     # bases longa/larga, relatórios, manifest; teste_validacao/, atributos/
│   ├── indicadores_mercado_economatica/         # bases longa/larga, auditoria point-in-time, manifest; atributos/
│   ├── base_final/                     # saída de _consolidar_dados.ipynb: base_final (.parquet/.csv), dicionário de
│   │                                    # colunas, relatório de auditoria, manifest.json (versão/hash de cada fonte)
│   ├── external/                       # séries externas: CDI, Selic, IPCA, Ibovespa
│   ├── raw_cvm_fca/                    # valor_mobiliario da CVM, lido pelo notebook do universo
│   └── setor_mapping.csv               # mapa setorial da era CVM (o motor atual usa src/engine/setores.py)
│
├── references/                         # material de apoio e relatórios datados com fontes
│   ├── BacktestingEfeitoValor.pdf
│   ├── catalogo_dados_disponiveis_via_add_in_economatica.md  # catálogo de todas as extrações via Add-in
│   ├── ANALISE_MIGRACAO_ARQUITETURA.md # levantamento de 01/10/2026 antes da refatoração (interface, CDI 1986–1994)
│   └── VALIDACAO_METODOLOGICA.md       # relatório de validação de 02/10/2026: auditorias, literatura e fontes
│
├── pytest.ini                          # `python -m pytest -q` (tudo) ou `-m "not dados"` (sem a base real)
├── DECISOES.md                         # log cronológico de tudo: prompts, decisões, bugs, resultados (append-only)
├── CLAUDE.md                           # regras de conduta para qualquer sessão de IA que trabalhe neste repositório
└── README.md                           # este arquivo
```

### O que cada `results/<estudo>/` contém

- `<frequência>_<tratamento>/` (6 pastas): `config_usado.json` (o config
  exato, com as duas dimensões do cenário e o sha da base final),
  `metrics_resumo` (CAGR, volatilidade, drawdown, Sharpe, Sortino, Calmar,
  excesso sobre CDI e sobre o aleatório A, valor final e aporte nominal e
  corrigido pelo IPCA), `equity_curve` (quota e valor em R$ por mês, mediana
  e p10/p90, com CDI e Ibovespa) e `auditoria_ilustrativa.csv` (a simulação
  ilustrativa mês a mês).
- Tabelas do estudo: `resumo_cenarios.csv`, `vitorias_blocos.csv`,
  `robustez_vs_cdi.csv`, `robustez_vs_aleatorio.csv` (e, no F,
  `robustez_vs_rotacao.csv`), `variantes.json`.
- `graficos/*.png` — rentabilidade e vitórias por cenário, e cada variante
  nos 6 cenários.

O notebook do estudo (`cases/`) grava essa pasta; o
`src/scripts/exportar_estudo.py` chama as mesmas funções do motor e grava
também o dado da interface (`results/dados/`) e o `interface.html`.

## Dados da Economatica — ordem de execução (fixa)

1. `_construir_universo_investivel_cotahist.ipynb` — Etapa A (só COTAHIST:
   tipo do papel pelo ISIN da B3, BDI de empresa em crise aceito e marcado,
   ações ao portador/endossáveis de 1986–1991 somadas à nominativa,
   unificação de ticker antigo, liquidez) → rodada 1 no Excel (ISIN) →
   rodada 2 no Excel (série bruta dos candidatos e dos confirmados, para
   provar identidade de ticker sem ISIN ou renomeado — inclusive pela busca
   reversa) → Etapa C (universo final + auditoria de cada passo).
2. `_extrair_dados_cadastrais_economatica.ipynb`
3. `_extrair_cotacoes_economatica.ipynb`
4. `_extrair_proventos_economatica.ipynb` (usa `cotacoes_mensais.parquet`)
5. `_extrair_quantidade_acoes_economatica.ipynb`
6. `_extrair_demonstrativos_financeiros_economatica.ipynb` — os 115
   atributos da seção 6.3 de
   `references/catalogo_dados_disponiveis_via_add_in_economatica.md` (178
   séries por ticker), em 2 variantes (consolidado preferido, individual
   onde o consolidado é nulo).
7. `_extrair_indicadores_financeiros_economatica.ipynb` — os 67 indicadores
   da seção 7 do catálogo: primeiro o teste de validação do período, depois
   só as combinações que ele aprovar.
8. `_extrair_indicadores_mercado_economatica.ipynb` — os 15 indicadores da
   seção 8, série mensal; a auditoria point-in-time usa a data de divulgação
   extraída em 6.
9. `_consolidar_dados.ipynb` — base final: recusa rodar se alguma das 7
   extrações não foi gerada no universo atual.

O cálculo dos `.xlsx` no Excel pode ser feito por
`_calcular_excels_economatica.py --pasta <pasta de .xlsx>`. O texto que pede o
balanço individual (variante dos passos 6–8) é definido em
`_opcionais_economatica.py`.

Todas as extrações leem `data/universo_investivel/universo_final.parquet`.
Quando o universo muda, cada uma percebe sozinha que seus `.xlsx` foram
gerados para outra lista de tickers e os regera por inteiro; a consolidação
recusa arquivo de outro universo. Detalhes nas decisões nº118 e nº119 de
`DECISOES.md`.

## Status

O motor lê a base Economatica (`data/base_final/`), roda os 6 cenários por
estudo e tem suíte de testes em `src/tests/`. Os Estudos A–F rodam ponta a
ponta na janela 1997-01 a 2025-12, com resultado em `results/` e na
interface única da raiz. DCF e NAV (Estudo E/F) continuam pendentes de dado
externo. Para o estado exato de cada módulo, cada estudo e cada decisão — e
para os resultados — ver `DECISOES.md`, que é o único lugar deste projeto
onde esse histórico é mantido.

## Ressalvas para citar os resultados

O motor foi validado de forma independente (`DECISOES.md`, nº176–nº178): as
contas, o point-in-time e a reprodutibilidade conferem. O que fica de pé, e
acompanha qualquer número citado deste projeto:

1. **Sem custo de transação, spread nem impacto de mercado** (decisão de design
   nº7). Pesa mais no mensal e na rotação (F), que gira boa parte da carteira
   a cada rodada.
2. **Data de divulgação estimada antes de 2010**: sem a data observada, cada
   balanço entra 90 dias (ITR) ou 140 dias (DFP) depois da data do balanço, e
   a base não guarda a versão original dos balanços reapresentados.
3. **O excesso das métricas de valor sobre o CDI nasce quase todo em
   1997–2006**; de 2006 em diante o quadro é bem mais modesto.
4. **Depende do dividendo reinvestido**: sem reinvestir (`nenhum`), quase
   nenhuma métrica do E bate CDI e Ibovespa. No `nenhum`, a quota mede só
   preço, e CDI e Ibovespa são de retorno total.
5. **Setor e empresa pelo cadastro de hoje**, não da época; holding e controlada
   contam como empresas distintas.
6. **Consolidado × individual**: onde não há balanço consolidado, a Economatica
   serve o individual.
7. **Universo amplo e ilíquido**: basta negociar em 3 dias e somar R$ 10 mil
   no mês, com pesos iguais; o filtro de identidade na Economatica de hoje
   tira parte dos candidatos de 1997–2000.
8. **Incorporação por outra empresa é perda total** (sem o tipo do evento na
   base); só a troca de classe da mesma empresa é tratada como venda.
9. **No F, a régua é a rotação sorteada**, que é uma só para as 8 métricas e
   gira mais que o ranking; e o imposto sai do valor em R$, mas não do índice
   de quota (`DECISOES.md`, nº183).
10. **Significância**: o p-valor do bootstrap não é centrado sob a hipótese
    nula, e o Bonferroni corrige só dentro de cada cenário.

Os números de cada ressalva e o relatório completo estão em `DECISOES.md`
(nº176–nº184) e em `references/VALIDACAO_METODOLOGICA.md`.

## Literatura de referência

- UFU (repositório institucional) — *Backtesting do Efeito Valor em
  Portfólios no Mercado Acionário Brasileiro, 2007–2022*.
- Congresso Even3 — Piotroski F-Score, filtros de Graham, Fórmula Mágica
  de Greenblatt em ações brasileiras (2006–2019).
- NEFIN/FEA-USP — fatores de risco brasileiros estilo Fama-French:
  https://nefin.com.br/data/risk-factors/
- arXiv (2025) — *AlphaX*, value investing com IA para o mercado
  brasileiro.
- LuxAlgo — *Top 7 Metrics for Backtesting Results*.
- Quantt — *Sharpe Ratio: Formula, Calculation & How to Use It*.
- Swan Global Investments — *Trailing vs. Rolling Returns*.
