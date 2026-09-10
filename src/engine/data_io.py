"""
Camada de leitura de dados: painel fundamentalista, mapeamento de setor/ticker,
e séries externas (CDI, Selic, IPCA, Ibovespa).

Todas as funções aqui são "leitura pura" -- não fazem seleção de carteira nem
qualquer lógica de backtest. Isso mantém a camada de dados reutilizável por
qualquer estudo (A, B, C, ... e os que vierem depois).
"""
from __future__ import annotations

import functools
import json
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
SNAPSHOT_DIR = DATA_DIR / "snapshot_painel"
EXTERNAL_DIR = DATA_DIR / "external"

PAINEL_PATH = SNAPSHOT_DIR / "painel_fundamentalista_wide.parquet"
REGISTRO_EMPRESAS_PATH = SNAPSHOT_DIR / "registro_empresas_consolidado.csv"
TICKER_MAPPING_PATH = SNAPSHOT_DIR / "final_ticker_mapping.csv"
INVESTABLE_UNIVERSE_PATH = SNAPSHOT_DIR / "investable_tickers_per_period_validated.json"
SETOR_MAPPING_PATH = DATA_DIR / "setor_mapping.csv"

CDI_PATH = EXTERNAL_DIR / "percen_cdi_diario_1986-2026.csv"
SELIC_PATH = EXTERNAL_DIR / "percen_selic_diaria_1986-2026.csv"
IPCA_PATH = EXTERNAL_DIR / "var_percen_ipca_mensal_1980-2026.csv"
IBOVESPA_PATH = EXTERNAL_DIR / "pontos_ibovespa_diario_1993-2026.csv"  # gerado por src/scripts/baixar_ibovespa.py -- nome alinhado à convenção dos outros 3 arquivos de data/external/ (ver DECISOES.md, decisão nº33)


def load_painel() -> pd.DataFrame:
    """Carrega o painel fundamentalista wide (1 linha por empresa-período)."""
    df = pd.read_parquet(PAINEL_PATH)
    df["codigo_cvm_norm"] = df["codigo_cvm_norm"].astype(str)
    return df


def load_registro_empresas() -> pd.DataFrame:
    """codigo_cvm, tickers_historico (lista como string), setor_atividade (53 categorias)."""
    df = pd.read_csv(REGISTRO_EMPRESAS_PATH, sep=";")
    df["codigo_cvm"] = df["codigo_cvm"].astype(str)
    return df


def load_setor_mapping() -> pd.DataFrame:
    """setor_atividade (53 categorias, classificação CVM) -> setor_macro (10 setores B3 + 'Não Classificado')."""
    return pd.read_csv(SETOR_MAPPING_PATH)


def load_ticker_mapping() -> pd.DataFrame:
    """1 linha por ticker (758); usada para escolher um ticker representativo por codigo_cvm."""
    df = pd.read_csv(TICKER_MAPPING_PATH, sep=";")
    df["codigo_cvm"] = df["codigo_cvm"].astype(str)
    return df


def build_codigo_cvm_to_setor_macro() -> pd.Series:
    """codigo_cvm_norm -> setor_macro (10 setores), pronto para merge com o painel."""
    registro = load_registro_empresas()
    setor_map = load_setor_mapping()
    merged = registro.merge(setor_map, on="setor_atividade", how="left")
    merged["setor_macro"] = merged["setor_macro"].fillna("Não Classificado")
    return merged.set_index("codigo_cvm")["setor_macro"]


@functools.lru_cache(maxsize=1)
def load_universo_investivel_por_ticker() -> dict[str, frozenset[str]]:
    """
    64 chaves (período 'AAAAQn') -> conjunto de tickers efetivamente
    negociados naquele trimestre, com filtro de liquidez mínima já
    aplicado no repositório de origem (`brazilian_financial_database`,
    pipeline `05_.../08_investable_universe_of_stocks`). Ver
    `excluded_tickers.csv` (também em `data/snapshot_painel/`) para o
    motivo de cada ticker excluído dessa lista (sem DFP/ITR, BDR, etc.).

    Isto é o "universo investível de verdade" -- distinto de
    `universo_elegivel`, que ainda intersecta isso com a disponibilidade
    de dado fundamentalista no painel (ver universe.py).
    """
    with open(INVESTABLE_UNIVERSE_PATH, "r", encoding="utf-8") as f:
        dados = json.load(f)
    return {periodo: frozenset(tickers) for periodo, tickers in dados.items()}


@functools.lru_cache(maxsize=1)
def load_universo_investivel_por_codigo_cvm() -> dict[str, frozenset[str]]:
    """
    Mesma informação de `load_universo_investivel_por_ticker`, mas convertida
    de ticker para `codigo_cvm` (via `final_ticker_mapping.csv`) -- é essa
    versão que o motor usa, já que o painel opera por `codigo_cvm_norm`.
    Uma empresa com 2 tickers (ON+PN) aparece com o mesmo `codigo_cvm` se
    qualquer um dos dois estava sendo negociado naquele trimestre.
    """
    ticker_para_cvm = load_ticker_mapping().set_index("TICKER")["codigo_cvm"]
    por_ticker = load_universo_investivel_por_ticker()
    resultado = {}
    for periodo, tickers in por_ticker.items():
        codigos = {ticker_para_cvm[t] for t in tickers if t in ticker_para_cvm.index}
        resultado[periodo] = frozenset(codigos)
    return resultado


def build_codigo_cvm_to_ticker() -> pd.Series:
    """
    codigo_cvm_norm -> 1 ticker representativo.

    Regra: entre os tickers históricos de um codigo_cvm, escolhe o de
    'ultimo_ano_observado' mais recente; em empate, o de menor sufixo
    numérico (ON antes de PN/UNIT -- ex.: sufixo 3 antes de 4 e 11).
    Usado só para exibição (ex.: a futura interface visual), nunca para
    selecionar carteira -- a seleção sempre opera sobre codigo_cvm_norm.
    """
    tk = load_ticker_mapping().copy()
    tk["sufixo"] = tk["TICKER"].str.extract(r"(\d+)$").astype(int)
    tk = tk.sort_values(
        ["codigo_cvm", "ultimo_ano_observado", "sufixo"],
        ascending=[True, False, True],
    )
    escolhido = tk.groupby("codigo_cvm").first()
    return escolhido["TICKER"]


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
    # a hiperinflação (ex.: "1.826.019,46" em 1990). Remove os pontos de
    # milhar antes de trocar a vírgula decimal por ponto.
    valores = (
        df.iloc[:, 1]
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
        .astype(float)
    )
    serie = pd.Series(valores.to_numpy(), index=datas, name=path.stem).sort_index()
    return serie


def load_cdi_diario() -> pd.Series:
    """CDI anualizado base 252, % a.a., 1 valor por dia útil."""
    return _load_bcb_series(CDI_PATH, formato_data="%d/%m/%Y")


def load_selic_diaria() -> pd.Series:
    """Selic anualizada base 252, % a.a., 1 valor por dia útil."""
    return _load_bcb_series(SELIC_PATH, formato_data="%d/%m/%Y")


def load_ipca_mensal() -> pd.Series:
    """IPCA, variação % no mês, 1 valor por mês."""
    return _load_bcb_series(IPCA_PATH, formato_data="%m/%Y")


def load_ibovespa_diario() -> pd.Series:
    """Espera um CSV com colunas 'data' e 'ibovespa_fechamento' (ver src/scripts/baixar_ibovespa.py)."""
    if not IBOVESPA_PATH.exists():
        raise FileNotFoundError(
            f"{IBOVESPA_PATH} não encontrado. Rode src/scripts/baixar_ibovespa.py "
            "localmente (pip install yfinance pandas) -- ele já salva com o "
            f"nome e no caminho corretos ({IBOVESPA_PATH.name})."
        )
    df = pd.read_csv(IBOVESPA_PATH, parse_dates=["data"])
    return df.set_index("data")["ibovespa_fechamento"].sort_index()
