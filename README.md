# backtests_fundamentalist_b3

Motor de backtest para estratégias de seleção de carteira no mercado acionário
brasileiro (B3), construído sobre dado fundamentalista point-in-time (sem
viés de antecipação).

## Objetivo

A pergunta central é: **estratégias baseadas em fundamentos batem uma
seleção aleatória de ações, no mercado brasileiro, em bases
point-in-time?**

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
| F | Igual a E (mesmas 8 métricas, mesmo universo), mas vende ao sair do top-N (rotação) e paga imposto de ganho de capital, em vez de nunca vender | efeito de rotação de carteira vs. buy-and-hold |
| G | Combinação simples de mais de uma métrica de valuation como critério único de seleção | efeito de combinar sinais de valuation |
| H+ | Árvore de decisão / ML sobre múltiplos sinais | combinação de sinais mais geral |

Cada etapa vive em `cases/<letra>_<nome>/` (1 notebook + `config.yaml`), com
resultado exportado em `results/<estudo>/`. O histórico completo de como a
tabela acima evoluiu (realocação de letras, mudança de escopo de cada
etapa) está em `DECISOES.md`.

## Meios

- **Dado fundamentalista point-in-time**: o motor nunca usa, num período,
  informação que só ficou pública depois dele (disciplina aplicada tanto ao
  universo elegível quanto ao valor de cada indicador — ver as 8 decisões
  de design abaixo, itens 1–8, e `DECISOES.md` para o mecanismo exato).
- **Monte Carlo como baseline**: toda etapa que envolve sorteio (A–E) roda
  como distribuição (500 simulações), nunca como um único resultado.
- **Um motor, muitos estudos**: cada regra de seleção (aleatória, setorial,
  por valuation, por rotação...) é só uma função de "quais tickers, que
  peso, em que período" — o resto (avançar no tempo, aplicar retorno,
  comparar com benchmark) é compartilhado, vive em `src/engine/`, e não é
  duplicado por estudo (ver `CLAUDE.md`).
- **Fonte de dado em migração**: o dado fundamentalista está migrando de
  CVM (via `brazilian_financial_database`) para Economatica — ver
  "Status" abaixo e `DECISOES.md` a partir da Sessão 10.

### As 8 decisões de design que evitam viés implícito no motor

Fechadas em 09/09/2026; qualquer mudança futura é registrada em
`DECISOES.md`, não só no código.

1. **N ações por período = aporte novo, não alvo total.** A carteira nunca
   vende — cresce a cada rebalanceamento (regra de A a E; F introduz a
   primeira exceção deliberada, ver tabela acima).
2. **Deslistagem = perda total** no evento (zera a posição) — premissa
   conservadora, evita viés de sobrevivência.
3. **Dividendos são reinvestidos**, pelo mesmo critério de seleção do
   estudo em curso (nunca ficam em caixa parado).
4. **Baseline aleatório = 500 simulações Monte Carlo** por período;
   reportar distribuição (mediana + percentil 10/90), nunca um sorteio só.
5. **Janelas móveis sobrepostas não são observações independentes** —
   relatórios não tratam "N janelas testadas" como N amostras.
6. **Disciplina point-in-time é do código de seleção**, não só do dado —
   em cada período, usa só o que era conhecido até aquela data.
7. **Sem custo de transação na v1** — simplificação explícita; F é a
   primeira exceção (paga imposto de ganho de capital, sem corretagem).
8. **Garimpo de hipótese**: antes de rodar cada etapa, registrar por
   escrito a expectativa — evita reescrever a narrativa depois do
   resultado.

## Estrutura do repositório

```
backtests_fundamentalist_b3/
├── cases/                              # fonte de cada estudo: 1 notebook + config.yaml
│   ├── A_aleatorio_universo/           # Estudo A — seleção aleatória, universo inteiro
│   ├── B_aleatorio_setorial/           # Estudo B — aleatório restrito a 1 setor por vez
│   ├── C_crescimento_vs_dividendos/    # Estudo C — aleatório, bucket Crescimento vs. Dividendos
│   ├── D_aleatorio_timing_valuation/   # Estudo D — aleatório + timing de mercado (earnings yield vs. CDI)
│   ├── E_ranking_valuation/            # Estudo E — ranking por métrica de valuation, top-N sem sorteio
│   └── F_rotacao_valuation/            # Estudo F — igual a E, mas com rotação (vende ao sair do top-N)
│
├── results/                            # saída gerada de cada estudo (read-only, regerável a partir de cases/ + src/)
│   └── <estudo>/                       # config_usado.json, métricas, equity curve, gráficos, interface.html
│                                        # (ver "O que cada results/<estudo>/ contém", abaixo)
│
├── src/
│   ├── engine/                         # motor compartilhado, importável — nunca duplicado por estudo
│   │   ├── data_io.py                  # leitura do painel fundamentalista e séries externas (CDI/Selic/IPCA/Ibovespa)
│   │   ├── universe.py                 # universo elegível por período; classificação setorial e crescimento/dividendos
│   │   ├── selection.py                # regras de seleção (aleatória; ranking top-N por métrica)
│   │   ├── portfolio.py                # simulação vetorizada: avança no tempo, compra, reinveste, trata deslistagem
│   │   ├── valuation.py                # métricas de valuation (P/L, EV/EBITDA, P/VPA, DY, ...) e cascata de fallback
│   │   ├── timing.py                   # sinal de timing de mercado (earnings yield vs. CDI) usado pelo Estudo D
│   │   ├── monte_carlo.py              # repete o motor N vezes com seeds independentes, agrega distribuição
│   │   ├── benchmarks.py               # CDI, Selic, IPCA, Ibovespa agregados por período
│   │   ├── metrics.py                  # índice de quota, CAGR, volatilidade, drawdown, Sharpe/Sortino/Calmar
│   │   ├── robustez.py                 # bootstrap de blocos e correção de Bonferroni (estudos determinísticos E/F)
│   │   ├── config.py                   # schema e gravação de config_usado.json
│   │   ├── viz.py                      # paleta de cores padronizada e rótulo de valor final nos gráficos
│   │   ├── interface_export.py         # serializa o resultado de um estudo no JSON que a interface consome
│   │   ├── interface_template.html     # HTML/estrutura da interface interativa (compartilhado por todo estudo)
│   │   ├── interface_style.css         # CSS da interface interativa
│   │   └── interface_script.js         # JS da interface interativa (troca de aba, navegação, gráficos, composição)
│   │
│   └── scripts/                        # utilitários que rodam localmente, fora do motor importável
│       ├── _baixar_ibovespa.py                            # baixa a série diária do Ibovespa para data/external/
│       ├── _construir_universo_investivel_cotahist.ipynb  # 1º a rodar: universo (COTAHIST → identidade na Economatica → auditoria)
│       ├── _extrair_cotacoes_economatica.ipynb            # extrai Cotações (preço/volume) via Excel Add-in da Economatica
│       ├── _extrair_proventos_economatica.ipynb           # extrai Proventos via Excel Add-in e os estrutura (tipo, R$/ação, fator)
│       ├── _extrair_quantidade_acoes_economatica.ipynb    # extrai Quantidade de Ações (série trimestral) via Excel Add-in
│       ├── _extrair_dados_cadastrais_economatica.ipynb    # extrai Dados Cadastrais (CNPJ, setor, ISIN, situação...) via Add-in
│       ├── _extrair_demonstrativos_financeiros_economatica.ipynb  # extrai os 115 atributos de demonstrativos
│       │                                                  # (DRE, balanço, DFC, DOAR, banco, seguradora, controle) via Add-in,
│       │                                                  # consolidado (a Economatica serve o individual onde não há
│       │                                                  # consolidado), com a data em que cada balanço ficou público
│       ├── _extrair_indicadores_financeiros_economatica.ipynb  # extrai os 67 indicadores financeiros (série trimestral,
│       │                                                  # 12m/3m/sem período), depois de um teste de validação do período
│       ├── _extrair_indicadores_mercado_economatica.ipynb # extrai os 15 indicadores de mercado (série mensal) e audita
│       │                                                  # o point-in-time (data de divulgação × data do balanço)
│       ├── _consolidar_dados.ipynb                        # último a rodar: junta as 7 extrações no universo mensal, point-in-time
│       │                                                  # (cada balanço só a partir de quando ficou público) → data/base_final/
│       ├── _opcionais_economatica.py                      # texto do 12º argumento consolidado/individual, lido pelos
│       │                                                  # 3 notebooks que geram essa variante (definido só aqui)
│       ├── _zeros_estruturais_economatica.py              # regra que troca por ausência o zero de item inexistente no plano
│       │                                                  # de contas do período, lida pelos 2 notebooks de séries contábeis
│       ├── _calcular_excels_economatica.py                # automatiza o passo manual: abre cada .xlsx no Excel (pywin32),
│       │                                                  # faz login na Economatica (pyautogui), espera, salva e fecha
│       └── {A..F}_build_notebook.py / _export_resultados.py / _build_interface.py
│                                        # geradores determinísticos: regeram cases/<estudo>.ipynb, results/<estudo>/
│                                        # e results/<estudo>/interface.html a partir do motor + config.yaml
│
├── data/                                # não versionado (.gitignore) — grande, binário e/ou reproduzível da origem
│   ├── snapshot_painel/                # ⚠️ origem CVM, em migração — cópia versionada do painel fundamentalista
│   │                                    # (painel_fundamentalista_wide.parquet + manifest.json com hash/proveniência)
│   ├── universo_investivel/            # saída de _construir_universo_investivel_cotahist.ipynb (decisões nº118/nº119):
│   │   │                                # universo_etapa_A_cotahist / universo_etapa_B_identidade / universo_final
│   │   │                                # (.parquet — o final é o que as extrações leem), funil_auditoria.parquet,
│   │   │                                # funil_resumo_por_ano.csv, universo_manifest.json (versão), historico.jsonl
│   │   └── identidade/                 # .xlsx das 2 rodadas de Excel (ISIN; série bruta), revisao_manual.csv,
│   │                                    # mapa_manual.csv (renomeações pós-2025 pesquisadas, com fonte — nº119)
│   ├── cotacoes_economatica/           # Cotações extraídas da Economatica (saída de _extrair_cotacoes_economatica.ipynb)
│   │   └── atributos/                  # .xlsx intermediários por atributo/variante/partição (etapa de cálculo manual)
│   ├── proventos_economatica/          # Proventos extraídos + proventos_estruturados.parquet
│   ├── quantidade_acoes_economatica/   # Quantidade de Ações (saída de _extrair_quantidade_acoes_economatica.ipynb)
│   ├── dados_cadastrais_economatica/   # Dados Cadastrais, 1 linha por ticker (saída de _extrair_dados_cadastrais_economatica.ipynb)
│   ├── demonstrativos_financeiros_economatica/  # saída de _extrair_demonstrativos_financeiros_economatica.ipynb:
│   │   │                                # bases longa/larga e controles estáticos (.parquet), relatórios de cobertura/nulos,
│   │   │                                # manifest.json (universo, atributos, hash, mapa termo↔arquivo), historico.jsonl,
│   │   │                                # automacao_excel.jsonl (log de _calcular_excels_economatica.py)
│   │   └── atributos/                  # .xlsx de fórmulas em 8 subpastas (00_controle, 01_dre, 02_balanco_ativo,
│   │                                    # 03_balanco_passivo_pl, 04_fluxo_caixa_dfc, 05_doar, 06_bancos, 07_seguradoras);
│   │                                    # em cada uma, 1 pasta por atributo com 1 .xlsx por período × partição de tickers
│   ├── indicadores_financeiros_economatica/  # saída de _extrair_indicadores_financeiros_economatica.ipynb:
│   │   │                                # bases longa/larga (.parquet, com o formato da empresa), relatórios, manifest.json
│   │   │                                # (termo exato <-> arquivo), historico.jsonl, teste_validacao_resultado.csv
│   │   ├── teste_validacao/            # 6 .xlsx do teste de validação do período (1 por ticker de teste)
│   │   └── atributos/                  # .xlsx em 7 subpastas (00_dados_por_acao ... 06_so_banco), 1 pasta por atributo
│   ├── indicadores_mercado_economatica/  # saída de _extrair_indicadores_mercado_economatica.ipynb: bases longa/larga
│   │   │                                # (ticker × fim de mês), relatórios, auditoria point-in-time, manifest, historico
│   │   └── atributos/                  # 1 pasta por atributo com 1 .xlsx por variante × partição de tickers
│   ├── base_final/                     # saída de _consolidar_dados.ipynb: base_final (.parquet/.csv, 1 linha por ticker × mês
│   │                                    # elegível, 1 coluna por atributo), dicionario_colunas.csv, relatório de auditoria,
│   │                                    # manifest.json (versão/hash de cada fonte), historico.jsonl
│   ├── external/                       # séries externas: CDI, Selic, IPCA, Ibovespa
│   └── setor_mapping.csv               # consolidação das categorias de atividade em 10 setores macro da B3
│
├── references/                         # material de apoio consultado, não gerado pelo projeto
│   ├── BacktestingEfeitoValor.pdf
│   └── catalogo_dados_disponiveis_via_add_in_economatica.md  # catálogo de todas as extrações via Add-in: sintaxe
│                                                # da fórmula e, por categoria, o que a Economatica fornece, o que é
│                                                # extraído e por quê, a fórmula exata, notebook e pasta de saída
│
├── DECISOES.md                         # log cronológico de tudo: prompts, decisões, bugs, resultados (append-only)
├── CLAUDE.md                           # regras de conduta para qualquer sessão de IA que trabalhe neste repositório
└── README.md                           # este arquivo
```

### O que cada `results/<estudo>/` contém

- `config_usado.json` — o `ConfigBacktest` exato que gerou o resultado
  (seed, N, M, período), mais o hash do snapshot do painel usado.
- `metrics_resumo.parquet`/`.csv` — CAGR, volatilidade, drawdown, Sharpe,
  Sortino e Calmar (carteira vs. CDI vs. Ibovespa).
- `equity_curve.parquet`/`.csv` — índice de quota e valor em R$ por
  período (mediana + p10/p90 do Monte Carlo), lado a lado com os
  benchmarks.
- `auditoria_trimestral.csv` — a simulação ilustrativa, período a período.
- `graficos/*.png` — as figuras do notebook, exportadas em arquivo.
- `interface.html` — página interativa autocontida (gerada a partir de
  `src/engine/interface_*`).

O notebook (`.ipynb`) em si só existe em `cases/` — `results/` é sempre
regerável a partir de `cases/` + `src/engine/`, por isso os geradores em
`src/scripts/`.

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
   séries por ticker), 1 pasta por atributo, arquivos particionados por
   ticker como nas outras extrações, em 2 variantes (consolidado preferido,
   individual onde o consolidado é nulo).
7. `_extrair_indicadores_financeiros_economatica.ipynb` — os 67 indicadores
   da seção 7 do catálogo: primeiro o teste de validação do período (6
   arquivos), depois só as combinações que ele aprovar. Usa o formato da
   empresa extraído em 6.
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
gerados para outra lista de tickers e os regera por inteiro (nunca partição
incremental); a consolidação recusa arquivo de outro universo. Detalhes nas
decisões nº118 e nº119 de `DECISOES.md`.

## Status

`src/engine/` implementado e testado com dado real; Estudos A–F rodam
ponta a ponta, cada um publicado como interface interativa própria. A
fonte do dado **fundamentalista** está em migração de CVM para
Economatica (ainda não conectada ao motor). O universo investível foi
refeito nas decisões nº118/nº119 (identidade confirmada pelo ISIN ou pela
série de preços; empresas em recuperação judicial, tickers pré-1998 e ações
ao portador de 1986–1991 incluídos; na simulação com dado real, ~99% do
volume de ações de 1991 em diante e 83–95% em 1986–1990). As 7 extrações da
Economatica (Cadastrais, Cotações, Proventos, Quantidade de Ações,
Demonstrativos, Indicadores Financeiros e Indicadores de Mercado) estão
implementadas; o que cada uma extrai está em
`references/catalogo_dados_disponiveis_via_add_in_economatica.md`. Para o estado
exato de cada módulo, cada estudo e cada decisão que levou até aqui — ver
`DECISOES.md`, que é o único lugar deste projeto onde esse histórico é
mantido.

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
