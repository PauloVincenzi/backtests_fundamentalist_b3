"""
Camada de leitura de dados (decisões nº147 e nº167):

- a base final unificada da Economatica (`data/base_final/`): 1 linha por
  (ticker, mês) elegível, fundamentos já alinhados point-in-time pela
  `DATA_DISPONIVEL` (o alinhamento é da consolidação, não do motor);
- as extrações de Cotações e Proventos inteiras, para a mecânica de uma
  posição mantida num mês em que o ticker não está na base (nº147, limite 1);
- o cadastro (setor, empresa) e os Demonstrativos (lucro de um ano antes, para
  o PEG — nº167);
- as séries externas (CDI, Selic, IPCA, Ibovespa).

Só leitura: nenhuma regra de seleção nem de simulação aqui.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
EXTERNAL_DIR = DATA_DIR / "external"

BASE_FINAL_DIR = DATA_DIR / "base_final"
BASE_FINAL_PATH = BASE_FINAL_DIR / "base_final.parquet"
BASE_FINAL_MANIFEST_PATH = BASE_FINAL_DIR / "manifest.json"
COTACOES_PATH = DATA_DIR / "cotacoes_economatica" / "cotacoes_mensais.parquet"
PROVENTOS_PATH = DATA_DIR / "proventos_economatica" / "proventos_estruturados.parquet"
CADASTRAIS_PATH = DATA_DIR / "dados_cadastrais_economatica" / "dados_cadastrais.parquet"
DEMONSTRATIVOS_PATH = DATA_DIR / "demonstrativos_financeiros_economatica" / "demonstrativos_largo.parquet"
INDICADORES_FINANCEIROS_PATH = DATA_DIR / "indicadores_financeiros_economatica" / "indicadores_financeiros_largo.parquet"
INDICADORES_MERCADO_PATH = DATA_DIR / "indicadores_mercado_economatica" / "indicadores_mercado_largo.parquet"
QUANTIDADE_PATH = DATA_DIR / "quantidade_acoes_economatica" / "quantidade_acoes.parquet"

CDI_PATH = EXTERNAL_DIR / "percen_cdi_diario_1986-2026.csv"
SELIC_PATH = EXTERNAL_DIR / "percen_selic_diaria_1986-2026.csv"
IPCA_PATH = EXTERNAL_DIR / "var_percen_ipca_mensal_1980-2026.csv"
IBOVESPA_PATH = EXTERNAL_DIR / "pontos_ibovespa_diario_1993-2026.csv"  # gerado por src/scripts/_baixar_ibovespa.py (decisão nº33)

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
    return pd.to_datetime(datas).dt.strftime("%Y-%m")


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


def load_indicadores_mercado(colunas: list[str]) -> pd.DataFrame:
    """Indicadores de Mercado da Economatica — só conferência, nunca sinal (decisão nº142)."""
    df = pd.read_parquet(_exigir(INDICADORES_MERCADO_PATH), columns=list(dict.fromkeys(["TICKER", "DATA"] + list(colunas))))
    df["TICKER"] = df["TICKER"].astype(str)
    df["MES"] = _mes_texto(df["DATA"])
    return df


def load_quantidade() -> pd.DataFrame:
    df = pd.read_parquet(_exigir(QUANTIDADE_PATH))
    df["TICKER"] = df["TICKER"].astype(str)
    return df


# ---------------------------------------------------------------------------
# Séries externas (SGS/BCB e Ibovespa) -- independentes da fonte fundamentalista
# ---------------------------------------------------------------------------


def _load_bcb_series(path: Path, formato_data: str) -> pd.Series:
    """
    Lê um CSV exportado do SGS/BCB: separador ';', decimal ',', encoding
    latin-1, e uma linha de rodapé 'Fonte;...' que precisa ser descartada.

    Retorna uma Series com index de datas e valores em % a.a. (CDI/Selic) ou
    % no mês (IPCA) -- ainda não convertidos para fator de capitalização
    (ver benchmarks.py).
    """
    df = pd.read_csv(path, sep=";", encoding="latin-1", dtype=str)
    df = df[~df.iloc[:, 0].astype(str).str.contains("Fonte", na=False)]
    datas = pd.to_datetime(df.iloc[:, 0], format=formato_data)
    # formato numérico brasileiro: '.' separador de milhar, ',' decimal --
    # necessário porque a Selic/CDI anualizada passou de 1.000% a.a. durante
    # a hiperinflação (ex.: "1.826.019,46" em 1994). Remove os pontos de
    # milhar antes de trocar a vírgula decimal por ponto.
    valores = (
        df.iloc[:, 1]
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
        .astype(float)
    )
    return pd.Series(valores.to_numpy(), index=datas, name=path.stem).sort_index()


def load_cdi_diario() -> pd.Series:
    """CDI anualizado base 252, % a.a., 1 valor por dia útil (desde 1986-03-06)."""
    return _load_bcb_series(_exigir(CDI_PATH), formato_data="%d/%m/%Y")


def load_selic_diaria() -> pd.Series:
    """Selic anualizada base 252, % a.a., 1 valor por dia útil."""
    return _load_bcb_series(_exigir(SELIC_PATH), formato_data="%d/%m/%Y")


def load_ipca_mensal() -> pd.Series:
    """IPCA, variação % no mês, 1 valor por mês."""
    return _load_bcb_series(_exigir(IPCA_PATH), formato_data="%m/%Y")


def load_ibovespa_diario() -> pd.Series:
    """Fechamento diário do Ibovespa (desde 1993-04-27; ver src/scripts/_baixar_ibovespa.py)."""
    if not IBOVESPA_PATH.exists():
        raise FileNotFoundError(
            f"{IBOVESPA_PATH} não encontrado. Rode src/scripts/_baixar_ibovespa.py "
            "localmente (pip install yfinance pandas) -- ele já salva com o "
            f"nome e no caminho corretos ({IBOVESPA_PATH.name})."
        )
    df = pd.read_csv(IBOVESPA_PATH, parse_dates=["data"])
    return df.set_index("data")["ibovespa_fechamento"].sort_index()
