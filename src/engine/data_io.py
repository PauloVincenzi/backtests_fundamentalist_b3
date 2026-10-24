"""
Camada de leitura de dados (decisões nº147 e nº167):

- a base final unificada da Economatica (`data/base_final/`): 1 linha por
  (ticker, mês) do universo investível (critério do NEFIN, nº191),
  fundamentos já alinhados point-in-time pela `DATA_DISPONIVEL` (o
  alinhamento é da consolidação, não do motor);
- as extrações de Cotações e Proventos inteiras, para a mecânica de uma
  posição mantida num mês em que o ticker não está na base (nº147, limite 1);
- o cadastro (setor, empresa) e os Demonstrativos (lucro de um ano antes, para
  o PEG — nº167);
- as séries de mercado (CDI, Selic, IPCA, Ibovespa), da extração da
  Economatica em `data/series_macro_economatica/` (nº216; antes, CSV de
  `data/external/`), e, da mesma pasta, as premissas de mercado mensais e o
  beta de 60 meses do Estudo H (nº215, nº224).

Só leitura: nenhuma regra de seleção nem de simulação aqui.
"""
from __future__ import annotations

import functools
import json
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"

BASE_FINAL_DIR = DATA_DIR / "base_final"
BASE_FINAL_PATH = BASE_FINAL_DIR / "base_final.parquet"
BASE_FINAL_MANIFEST_PATH = BASE_FINAL_DIR / "manifest.json"
COTACOES_PATH = DATA_DIR / "cotacoes_economatica" / "cotacoes_mensais.parquet"
PROVENTOS_PATH = DATA_DIR / "proventos_economatica" / "proventos_estruturados.parquet"
CADASTRAIS_PATH = DATA_DIR / "dados_cadastrais_economatica" / "dados_cadastrais.parquet"
DEMONSTRATIVOS_PATH = DATA_DIR / "demonstrativos_financeiros_economatica" / "demonstrativos_largo.parquet"
INDICADORES_FINANCEIROS_PATH = DATA_DIR / "indicadores_financeiros_economatica" / "indicadores_financeiros_largo.parquet"
QUANTIDADE_PATH = DATA_DIR / "quantidade_acoes_economatica" / "quantidade_acoes.parquet"

# CDI, Selic, IPCA e Ibovespa: saída de src/scripts/_extrair_series_macro_economatica.ipynb (nº215, nº216).
SERIES_MACRO_PATH = DATA_DIR / "series_macro_economatica" / "series_macro_longo.parquet"
# Premissas de mercado mensais (juro real, g de longo prazo, IPCA) e o beta de 60 meses, do mesmo notebook (nº215).
PREMISSAS_MERCADO_PATH = DATA_DIR / "series_macro_economatica" / "premissas_mercado_mensal.parquet"
BETA_MENSAL_PATH = DATA_DIR / "series_macro_economatica" / "beta_mensal.parquet"

# Trocas de moeda que o número-índice IPCAIBGE da Economatica não encadeia (nº216): no mês da troca, a razão
# índice(m) / índice(m-1) sai multiplicada pelo fator da conversão. Fora desses meses, nenhuma razão passa de 2.
QUEBRAS_MOEDA_IPCAIBGE = {"1993-08": 1000.0, "1994-07": 2750.0}

MES_FIM_JANELA = "2025-12"  # fim da janela do universo e da base final (decisão nº144)

# Colunas de preço de Cotações e o que cada uma absorve (decisão nº159).
PRECO_BRUTO = "PRECO_FECHAMENTO_BRUTO"            # preço negociado; nível usado em sinal (valor de mercado, múltiplos)
PRECO_EX_DIVIDENDO = "PRECO_FECHAMENTO_EX_DIVIDENDO"  # eventos estruturais; retorno sem provento em dinheiro
PRECO_AJUSTADO = "PRECO_FECHAMENTO_AJUSTADO"      # eventos estruturais + provento em dinheiro reinvestido na ação
VOLUME_FINANCEIRO = "VOLUME_FINANCEIRO_AJUSTADO"  # não é reescrito por evento (nº147): serve de liquidez


def _exigir(caminho: Path) -> Path:
    if not caminho.exists():
        raise FileNotFoundError(
            f"{caminho} não encontrado. `data/` não é versionado: rode o pipeline de dado em src/scripts/ "
            "(universo, as 7 extrações e _consolidar_dados.ipynb) antes."
        )
    return caminho


def _mes_texto(datas: pd.Series) -> pd.Series:
    """"AAAA-MM" de cada data (NaN onde não há data): o mesmo texto de `.dt.strftime("%Y-%m")`, pelo numpy (~10× mais rápido)."""
    d = pd.to_datetime(datas)
    meses = d.to_numpy(dtype="datetime64[ns]").astype("datetime64[M]").astype(str).astype(object)
    meses[d.isna().to_numpy()] = np.nan
    return pd.Series(meses, index=d.index, name=getattr(datas, "name", None), dtype=str)


def load_base_final(colunas: list[str] | None = None, inicio: str | None = None, fim: str | None = None) -> pd.DataFrame:
    """
    A base final (decisão nº147): `TICKER_ECONOMATICA`, `MES` ("AAAA-MM"),
    `DATA_DECISAO` e as colunas pedidas (todas, se `colunas` for None).
    `inicio`/`fim` ("AAAA-MM", inclusivos) recortam os meses.
    """
    chaves = ["TICKER_ECONOMATICA", "MES", "DATA_DECISAO"]
    pedidas = None if colunas is None else list(dict.fromkeys(chaves + list(colunas)))
    df = pd.read_parquet(_exigir(BASE_FINAL_PATH), columns=pedidas)
    df["TICKER_ECONOMATICA"] = df["TICKER_ECONOMATICA"].astype(str)
    df["MES"] = df["MES"].astype(str)
    if inicio is not None:
        df = df[df["MES"] >= inicio]
    if fim is not None:
        df = df[df["MES"] <= fim]
    return df.reset_index(drop=True)


def colunas_base_final() -> list[str]:
    """Nomes das colunas da base final, sem ler o arquivo inteiro."""
    import pyarrow.parquet as pq

    return list(pq.ParquetFile(_exigir(BASE_FINAL_PATH)).schema_arrow.names)


def versao_base_final() -> dict:
    """Proveniência gravada em todo `config_usado.json`: sha do parquet, versão do universo, data de geração."""
    manifest = json.loads(_exigir(BASE_FINAL_MANIFEST_PATH).read_text(encoding="utf-8"))
    saida = manifest.get("saida", {})
    return {
        "sha256_12_base_final": saida.get("sha256_12_parquet"),
        "versao_universo": manifest.get("versao_universo"),
        "gerado_em": manifest.get("gerado_em"),
        "n_linhas": saida.get("n_linhas"),
    }


def load_cotacoes(colunas: list[str] | None = None) -> pd.DataFrame:
    """Cotações mensais inteiras (todas as datas da extração), com `MES` ("AAAA-MM")."""
    pedidas = None if colunas is None else list(dict.fromkeys(["TICKER", "DATA"] + list(colunas)))
    df = pd.read_parquet(_exigir(COTACOES_PATH), columns=pedidas)
    df["TICKER"] = df["TICKER"].astype(str)
    df["MES"] = _mes_texto(df["DATA"])
    return df


def load_proventos() -> pd.DataFrame:
    """Proventos estruturados (nº108/nº116): 1 linha por evento, sem deduplicar (nº138)."""
    df = pd.read_parquet(_exigir(PROVENTOS_PATH))
    df["TICKER"] = df["TICKER"].astype(str)
    return df


def load_cadastrais() -> pd.DataFrame:
    """Dados cadastrais (1 linha por ticker; estáticos, o cadastro de hoje)."""
    df = pd.read_parquet(_exigir(CADASTRAIS_PATH))
    df["TICKER"] = df["TICKER"].astype(str)
    return df


def load_demonstrativos(colunas: list[str]) -> pd.DataFrame:
    """Demonstrativos (base larga, 1 linha por ticker × balanço) com `DATA_BALANCO` e `DATA_DISPONIVEL`."""
    pedidas = list(dict.fromkeys(["TICKER", "DATA_BALANCO", "DATA_DISPONIVEL"] + list(colunas)))
    df = pd.read_parquet(_exigir(DEMONSTRATIVOS_PATH), columns=pedidas)
    df["TICKER"] = df["TICKER"].astype(str)
    return df


def load_quantidade() -> pd.DataFrame:
    df = pd.read_parquet(_exigir(QUANTIDADE_PATH))
    df["TICKER"] = df["TICKER"].astype(str)
    return df


# ---------------------------------------------------------------------------
# Séries de mercado (Economatica, nº216) -- independentes da fonte fundamentalista
# ---------------------------------------------------------------------------


@functools.lru_cache(maxsize=1)
def _series_macro() -> pd.DataFrame:
    return pd.read_parquet(_exigir(SERIES_MACRO_PATH), columns=["serie", "data", "valor"])


def _serie_macro(serie: str) -> pd.Series:
    df = _series_macro()
    df = df[df["serie"] == serie]
    if df.empty:
        raise ValueError(f"série {serie!r} ausente de {SERIES_MACRO_PATH.name} -- rode a etapa 2c do "
                         "_extrair_series_macro_economatica.ipynb")
    s = pd.Series(df["valor"].to_numpy(dtype=float), index=pd.DatetimeIndex(df["data"]), name=serie)
    return s[~s.index.duplicated(keep="last")].sort_index()


def _taxa_diaria_do_indice(indice: pd.Series) -> pd.Series:
    """
    Número-índice acumulado (CDI Acumulado, LFT Acumulado) -> taxa do dia em % a.a. base 252, no formato em que
    o BCB publica: a taxa da data t é a que levou o índice de t-1 a t (é o alinhamento que reproduziu os CSV do
    BCB, nº216). O 1º dia da série não tem taxa.
    """
    fator = indice / indice.shift(1)
    return ((fator ** 252 - 1) * 100).iloc[1:]


def load_cdi_diario() -> pd.Series:
    """CDI anualizado base 252, % a.a., 1 valor por dia útil (desde 1986), de `CDI Acumulado<BraNa>`."""
    return _taxa_diaria_do_indice(_serie_macro("cdi_indice")).rename("cdi")


def load_selic_diaria() -> pd.Series:
    """Selic anualizada base 252, % a.a., 1 valor por dia útil (desde 1986), de `LFT Acumulado<BraNa>`."""
    return _taxa_diaria_do_indice(_serie_macro("selic_indice")).rename("selic")


def load_ipca_mensal() -> pd.Series:
    """
    IPCA, variação % no mês, 1 valor por mês (índice = 1º dia do mês, desde 1980-01), do número-índice
    `IPCAIBGE<IBGE>` com as 2 trocas de moeda de QUEBRAS_MOEDA_IPCAIBGE corrigidas.
    """
    indice = _serie_macro("ipca_indice")
    indice.index = indice.index.to_period("M")
    razao = indice / indice.shift(1)
    for mes, fator in QUEBRAS_MOEDA_IPCAIBGE.items():
        if pd.Period(mes, freq="M") in razao.index:
            razao[pd.Period(mes, freq="M")] /= fator
    razao = razao.iloc[1:]
    if (razao > 2).any() or (razao <= 0).any():
        raise ValueError(f"IPCAIBGE com razão mensal fora de (0, 2] -- troca de moeda não tratada? "
                         f"{razao[(razao > 2) | (razao <= 0)].to_dict()}")
    variacao = (razao - 1) * 100
    variacao.index = variacao.index.to_timestamp(how="start")
    return variacao.rename("ipca")


def load_ibovespa_diario() -> pd.Series:
    """Fechamento diário do Ibovespa em pontos (desde 1986-01-02), de `IBOV` (Economatica)."""
    return _serie_macro("ibovespa").rename("ibovespa_fechamento")


# ---------------------------------------------------------------------------
# Premissas de mercado e beta (Estudo H, nº215, nº224)
# ---------------------------------------------------------------------------

COLUNAS_PREMISSAS = ["data_decisao", "juro_real_10a", "origem_juro_real", "g_longo_prazo", "origem_g", "g_data_validade",
                     "ipca_indice", "ipca_mes_ref_divulgado", "ipca_data_divulgacao"]


def load_premissas_mercado() -> pd.DataFrame:
    """
    As premissas de mercado do mês (nº204, nº215), indexadas por `mes` ("AAAA-MM"), já point-in-time na extração: o
    valor de cada mês só usa o que era público no último pregão da B3 dele (`data_decisao`, nº239). Colunas, em decimal:
    `juro_real_10a` (NTN-B ~10 anos desde 2004-01; antes, Selic − Focus; antes, Selic − IPCA de 12 meses divulgado;
    `origem_juro_real` diz qual), `g_longo_prazo` (Focus PIB do ano mais distante até t+4, teto de 3%; 0 antes do
    Focus), `ipca_indice` (número-índice do mês) e `ipca_mes_ref_divulgado` (o último mês de IPCA já divulgado na
    decisão: o IPCA de m vale a partir do dia 15 de m+1).
    """
    df = pd.read_parquet(_exigir(PREMISSAS_MERCADO_PATH), columns=["mes"] + COLUNAS_PREMISSAS)
    df["mes"] = df["mes"].astype(str)
    return df.set_index("mes").sort_index()


def load_beta_mensal() -> pd.DataFrame:
    """Beta de 60 meses contra o Ibovespa por ticker e mês (`TICKER`, `MES`, `BETA`), o escolhido na extração (nº215)."""
    df = pd.read_parquet(_exigir(BETA_MENSAL_PATH), columns=["ticker", "data", "beta"])
    return pd.DataFrame({"TICKER": df["ticker"].astype(str), "MES": _mes_texto(df["data"]),
                         "BETA": df["beta"].to_numpy(dtype=float)})
