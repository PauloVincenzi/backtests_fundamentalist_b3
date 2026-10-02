# data/

Este diretório existe no repositório, mas **seu conteúdo não é versionado
no git** (ver `.gitignore` na raiz: `data/*` com exceção deste arquivo).
Este `README.md` é o único arquivo de `data/` que fica no GitHub — serve
só para o diretório não sumir/parecer vazio para quem clona o repositório.

## O que fica aqui e por que não versionar

- `B3_COTAHIST/` — arquivos anuais da B3, entrada do universo investível.
- `universo_investivel/` — saída de
  `src/scripts/_construir_universo_investivel_cotahist.ipynb`.
- `*_economatica/` — as 7 extrações da Economatica (Cotações, Proventos,
  Quantidade de Ações, Dados Cadastrais, Demonstrativos, Indicadores
  Financeiros, Indicadores de Mercado), com os `.xlsx` de `atributos/`.
- `base_final/` — a base que o motor lê (saída de
  `src/scripts/_consolidar_dados.ipynb`), com o `manifest.json` que registra a
  versão e o hash de cada fonte.
- `external/` — CDI, Selic, IPCA e Ibovespa (`src/scripts/_baixar_ibovespa.py`).
- `raw_cvm_fca/` — os `fca_cia_aberta_valor_mobiliario_*` da CVM, lidos pelo
  notebook do universo.
- `setor_mapping.csv` — mapa setorial da era CVM (o motor atual usa
  `src/engine/setores.py`).

São arquivos grandes, binários, de fonte licenciada (Economatica) ou
reprodutíveis da origem — não cabem no histórico do git.

## Como reobter

Rodar o pipeline na ordem fixa descrita no `README.md` da raiz ("Dados da
Economatica — ordem de execução"). Cada resultado em `results/` traz no
`config_usado.json` o sha da `base_final` que o gerou; o `manifest.json` de
`base_final/` diz de qual versão de cada extração ela veio. O que foi apagado
daqui e por quê (com tamanho e sha256) está em `DECISOES.md`, decisão nº174.
