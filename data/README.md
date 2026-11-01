# data/

Este diretório existe no repositório, mas **seu conteúdo não é versionado
no git** (ver `.gitignore` na raiz: `data/*` com exceção deste arquivo e
de `eventos_societarios.csv`). Este `README.md` serve para o diretório não
sumir/parecer vazio para quem clona o repositório; a tabela de eventos é a
única exceção de dado (pequena, escrita à mão de documentos públicos).

## O que fica aqui e por que não versionar

- `B3_COTAHIST/` — arquivos anuais da B3, entrada do universo investível.
- `universo_investivel/` — saída de
  `src/scripts/_construir_universo_investivel_cotahist.ipynb`: o universo de
  extração (`universo_final.parquet`, o que as extrações cobrem) e a
  elegibilidade anual pelo critério do NEFIN (`elegibilidade_nefin.parquet`,
  o universo investível que a base final usa).
- `*_economatica/` — as 7 extrações da Economatica (Cotações, Proventos,
  Quantidade de Ações, Dados Cadastrais, Demonstrativos, Indicadores
  Financeiros, Indicadores de Mercado), com os `.xlsx` de `atributos/`.
- `series_macro_economatica/` — saída de
  `src/scripts/_extrair_series_macro_economatica.ipynb`: a sonda (`sonda/`),
  os `.xlsx` de fórmulas (`atributos/`), o Focus do BCB (`bcb_focus/`, abaixo),
  `series_macro_longo.parquet`, `premissas_mercado_mensal.parquet` (juro real
  de ~10 anos com a origem por mês, IPCA esperado, g de longo prazo, Selic,
  CDI, IPCA, Ibovespa), `beta_mensal.parquet`, `ntnb_cadastro.csv`,
  `relatorio_sonda.csv`, `conferencia_focus_bcb.csv`,
  `conferencia_external.csv` (a conferência com os CSV antigos de
  `external/`, nº216), `manifest.json` e `historico.jsonl`. O motor lê CDI,
  Selic, IPCA e Ibovespa de `series_macro_longo.parquet`
  (`src/engine/data_io.py`).
- `series_macro_economatica/bcb_focus/` — o Focus do BCB (Sistema
  Expectativas de Mercado, dados abertos, licença ODbL), baixado à mão
  (nº215): `focus_ipca12m_suavizado.csv` (IPCA esperado 12 meses, suavizada)
  e `focus_pib_total_anual.csv` (PIB Total esperado por ano), com um
  `LEIA-ME.md` (links, data do download, sha256 e como baixar de novo).
- `base_final/` — a base que o motor lê (saída de
  `src/scripts/_consolidar_dados.ipynb`), com o `manifest.json` que registra a
  versão e o hash de cada fonte.
- `raw_cvm_fca/` — os `fca_cia_aberta_valor_mobiliario_*` da CVM, lidos pelo
  notebook do universo.
- `setor_mapping.csv` — mapa setorial da era CVM (o motor atual usa
  `src/engine/setores.py`).
- `eventos_societarios.csv` — **versionado** (nº280): a tabela escrita à
  mão das trocas documentadas (troca de classe e incorporação por troca de
  ações) que a opção `eventos_societarios: migrar` usa (a robustez posterior
  `P_MIG`): origem, até dois destinos com as ações por ação de origem, o
  dinheiro por ação, e a fonte de cada linha (documento, tipo, link). Evento
  sem documento não entra (sai ao último preço).

São arquivos grandes, binários, de fonte licenciada (Economatica) ou
reprodutíveis da origem — não cabem no histórico do git.

## Séries externas: trocadas pela Economatica (nº216)

Até 09/10/2026, CDI, Selic, IPCA e Ibovespa vinham de 4 CSV em `external/`
(SGS do BCB e yfinance, `_baixar_ibovespa.py`). A conferência da Economatica
contra eles (`series_macro_economatica/conferencia_external.csv`) deu:
- Selic: igual em toda a janela.
- CDI e IPCA: iguais desde 1997; antes, só na hiperinflação.
- IPCA: o `IPCAIBGE` não encadeia ago/1993 e jul/1994, e o `data_io` corrige
  esses 2 meses.
- Ibovespa: os erros eram do yfinance (29/01/2021: 116.007 no yfinance,
  115.067,55 na Economatica e na B3).

Por isso a pasta `external/` e o `_baixar_ibovespa.py` foram apagados. Sha256
dos CSV apagados (como na nº174):

| Arquivo | Bytes | sha256 |
|---|---|---|
| `percen_cdi_diario_1986-2026.csv` | 174.796 | `fe502a841daaa94caa9b85d53457f6d75898ea1122d2e069f5b13579c63af406` |
| `percen_selic_diaria_1986-2026.csv` | 173.982 | `90107ab44166f70f62246cf62206eaaa91ef04ec293eb3e92415239113b9faa5` |
| `pontos_ibovespa_diario_1993-2026.csv` | 173.473 | `9457caa2055a2d0b95fe83386944cf5a69e78c117c5a05083e58e97bae264cdb` |
| `var_percen_ipca_mensal_1980-2026.csv` | 7.479 | `8d1b10e5fabde2bf7bb079baf2ad264a69bee34f0bba6dfa47655b09af6aaeb8` |

## Focus do BCB: como baixar de novo (nº215)

O IPCA esperado e o PIB esperado do Focus vêm do BCB, não da Economatica (que
só tem o Focus desde 2020). Não há código de API: os 2 CSV são baixados à mão.
Abra cada link no navegador e salve (Ctrl+S) em
`data/series_macro_economatica/bcb_focus/` com o nome exato.

`focus_ipca12m_suavizado.csv`:

```
https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoInflacao12Meses?$top=100000&$filter=Indicador%20eq%20%27IPCA%27%20and%20Suavizada%20eq%20%27S%27%20and%20baseCalculo%20eq%200&$orderby=Data%20asc&$format=text/csv
```

`focus_pib_total_anual.csv`:

```
https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais?$top=100000&$filter=Indicador%20eq%20%27PIB%20Total%27%20and%20baseCalculo%20eq%200&$orderby=Data%20asc&$format=text/csv
```

Depois rode as etapas 2b e 2c do notebook. A 2b valida os arquivos, grava no
`manifest.json` o sha256, as linhas e a primeira e a última data, e confere
com o Focus da Economatica a partir de 2020. Sem os arquivos, ela para e
mostra os 2 links. O servidor do BCB recusa `$select`, então o CSV traz todas
as colunas do recurso. Download de 09/10/2026: 6.227 linhas (2001-12-12 a
2026-10-02) e 32.715 linhas (1999-07-01 a 2026-10-02).

## Como reobter

Rodar o pipeline na ordem fixa descrita no `README.md` da raiz ("Dados da
Economatica — ordem de execução"). Cada resultado em `results/` traz no
`config_usado.json` o sha da `base_final` que o gerou; o `manifest.json` de
`base_final/` diz de qual versão de cada extração ela veio. O que foi apagado
daqui e por quê (com tamanho e sha256) está em `DECISOES.md`, decisão nº174.
