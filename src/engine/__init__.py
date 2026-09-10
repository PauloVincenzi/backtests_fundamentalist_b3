"""
Motor de backtest compartilhado por todos os estudos (A, B, C, ...).

Ver DECISOES.md (raiz do repositório) para o racional de cada decisão de
design, e README.md / CLAUDE.md para o contexto geral do projeto.

Módulos:
    data_io      -- leitura pura de dados (painel, mapeamentos, séries externas)
    universe     -- universo elegível por período + classificações (setor, estilo)
    selection    -- regras de seleção de carteira (a parte que varia entre estudos)
    portfolio    -- motor de simulação (avança no tempo, compra, reinveste, deslista)
    monte_carlo  -- repetição do motor com sorteios independentes + agregação
    benchmarks   -- CDI, Selic, IPCA, Ibovespa agregados por trimestre
    metrics      -- CAGR, volatilidade, drawdown, janelas móveis
    config       -- schema e gravação do config_usado.json de cada resultado
"""
