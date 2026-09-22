# data/

Este diretório existe no repositório, mas **seu conteúdo não é versionado
no git** (ver `.gitignore` na raiz: `data/*` com exceção deste arquivo).
Este `README.md` é o único arquivo de `data/` que fica no GitHub — serve
só para o diretório não sumir/parecer vazio para quem clona o repositório.

## Por que não versionar

- `data/snapshot_painel/` contém o snapshot do painel fundamentalista
  (`painel_fundamentalista_wide.parquet` e arquivos relacionados) copiado
  do repositório `brazilian_financial_database`. É binário, pesado e tem
  origem em outro repositório — não faz sentido duplicar no histórico do
  git aqui. **⚠️ OBSOLETO-PENDENTE** (DECISOES.md, Sessão 10, decisão nº59):
  a proveniência desta pasta é CVM via `brazilian_financial_database` e vai
  mudar para Economatica numa etapa futura — continua em uso normal até lá.
- `data/universo_investivel/` — 🆕 **novo** (DECISOES.md, decisão nº60):
  saída de `src/scripts/construir_universo_investivel_cotahist.ipynb`
  (universo de ações investíveis a partir do COTAHIST da B3 — união,
  trimestral e mensal). Também não versionado, pela mesma razão dos outros
  diretórios de `data/` (reprodutível a partir do COTAHIST + cadastro CVM).
  Não substitui `snapshot_painel/investable_tickers_per_period_validated.json`/
  `excluded_tickers.csv` ainda — decisão em aberto.
- `data/external/` contém séries baixadas (CDI, Selic, IPCA, Ibovespa) via
  `src/scripts/baixar_ibovespa.py` e afins — são reprodutíveis a partir da
  fonte, não precisam de histórico de versão no git.
- `data/setor_mapping.csv` é pequeno, mas foi mantido fora do git por
  consistência com o resto do diretório.

## Como reobter os dados

- `data/snapshot_painel/manifest.json` (quando presente localmente) traz o
  hash e a data de origem do snapshot copiado do repositório de dados —
  é a referência para saber exatamente qual versão do painel foi usada.
- Ver `CLAUDE.md` (seção sobre o repositório `brazilian_financial_database`)
  e `DECISOES.md` para o histórico de ressincronizações do snapshot.

Se você clonou este repositório e a pasta `data/` está vazia (só com este
README), é esperado: peça o snapshot com quem gerou o painel, ou rode os
scripts de `src/scripts/` para baixar as séries externas.
