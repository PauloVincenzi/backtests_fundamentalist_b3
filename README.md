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
│       ├── _construir_universo_investivel_cotahist.ipynb  # universo investível real a partir do COTAHIST da B3
│       ├── _extrair_cotacoes_economatica.ipynb            # extrai Cotações (preço/volume) via Excel Add-in da Economatica
│       ├── _extrair_proventos_economatica.ipynb           # extrai Proventos (corporate actions) via Excel Add-in
│       └── {A..F}_build_notebook.py / _export_resultados.py / _build_interface.py
│                                        # geradores determinísticos: regeram cases/<estudo>.ipynb, results/<estudo>/
│                                        # e results/<estudo>/interface.html a partir do motor + config.yaml
│
├── data/                                # não versionado (.gitignore) — grande, binário e/ou reproduzível da origem
│   ├── snapshot_painel/                # ⚠️ origem CVM, em migração — cópia versionada do painel fundamentalista
│   │                                    # (painel_fundamentalista_wide.parquet + manifest.json com hash/proveniência)
│   ├── universo_investivel/            # universo investível real construído a partir do COTAHIST + confirmado na
│   │                                    # Economatica (saída de _construir_universo_investivel_cotahist.ipynb)
│   ├── cotacoes_economatica/           # Cotações extraídas da Economatica (saída de _extrair_cotacoes_economatica.ipynb)
│   │   └── atributos/                  # .xlsx intermediários por atributo/variante/partição (etapa de cálculo manual)
│   ├── external/                       # séries externas: CDI, Selic, IPCA, Ibovespa
│   └── setor_mapping.csv               # consolidação das categorias de atividade em 10 setores macro da B3
│
├── references/                         # material de apoio consultado, não gerado pelo projeto
│   └── BacktestingEfeitoValor.pdf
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

## Status

`src/engine/` implementado e testado com dado real; Estudos A–F rodam
ponta a ponta, cada um publicado como interface interativa própria. A
fonte do dado **fundamentalista** está em migração de CVM para
Economatica (ainda não conectada ao motor); a extração de Cotações via
Economatica já está implementada e validada com dado real. Para o estado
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
