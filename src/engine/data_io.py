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

import numpy as np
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


def load_painel(point_in_time: bool = False) -> pd.DataFrame:
    """
    Carrega o painel fundamentalista wide (1 linha por empresa-período).

    `point_in_time=False` (padrão) devolve o painel bruto, como a origem
    publica -- é o que todo estudo deve carregar, porque `portfolio.
    construir_dados_vetorizados` precisa do preço/dividendo/ações em
    circulação em tempo real de mercado (não a versão defasada por
    disclosure) para a mecânica de simulação (compra/venda, dividendo por
    ação, detecção de desdobramento). Os consumidores que dependem de
    fundamento para SELECIONAR/RANKEAR (`universe.universo_elegivel`,
    `valuation.preparar_derivadas`) já aplicam `alinhar_fundamentos_
    point_in_time` neles mesmos, uma vez por chamada -- ver decisão nº51.
    Passar `point_in_time=True` aqui aplicaria o realinhamento 2x para
    esses consumidores (bug de duplo deslocamento) -- **nunca** faça isso
    para alimentar um estudo real; o parâmetro existe só para inspeção
    manual/diagnóstico (comparar painel bruto vs. realinhado lado a lado).
    """
    df = pd.read_parquet(PAINEL_PATH)
    df["codigo_cvm_norm"] = df["codigo_cvm_norm"].astype(str)
    if point_in_time:
        df = alinhar_fundamentos_point_in_time(df)
    return df


# Colunas de mercado/identificação/proveniência -- nunca deslocadas pelo
# alinhamento point-in-time (ver `alinhar_fundamentos_point_in_time`).
# `PRECO_FECHAMENTO` é a cotação de fechamento do próprio trimestre-
# calendário: fato de mercado, público no próprio dia, não sujeito ao
# atraso de divulgação contábil que `DT_RECEB_estimada`/
# `PERIODO_DISPONIBILIDADE` medem.
COLUNAS_MERCADO_NAO_DESLOCAR = frozenset(
    {"codigo_cvm_norm", "periodo", "PRECO_FECHAMENTO", "DT_RECEB_estimada", "PERIODO_DISPONIBILIDADE"}
)

# Colunas pré-computadas na origem que misturam preço com fundamento
# defasado (ex.: P_L = VALOR_MERCADO / lucro TTM) -- ver
# `alinhar_fundamentos_point_in_time` para por que estas são invalidadas
# (viram NaN) em vez de deslocadas junto com o resto dos fundamentos.
_COLUNAS_HIBRIDAS_PRECO_FUNDAMENTO = [
    "VALOR_MERCADO",
    "EV",
    "P_L",
    "P_VPA",
    "EV_EBITDA",
    "DIVIDEND_YIELD",
    "P_L_TRIMESTRAL",
    "VALOR_MERCADO_DESVIO_LOG10",
]


def _periodo_para_ordinal(periodo: pd.Series) -> pd.Series:
    """'2020Q4' -> 2020*4+3 (inteiro monotônico, comparável entre períodos)."""
    ano = periodo.str.slice(0, 4).astype(int)
    trimestre = periodo.str.slice(5, 6).astype(int)
    return ano * 4 + (trimestre - 1)


_cache_alinhamento_point_in_time: tuple[pd.DataFrame, pd.DataFrame] | None = None


def alinhar_fundamentos_point_in_time(painel: pd.DataFrame) -> pd.DataFrame:  # noqa: C901
    global _cache_alinhamento_point_in_time
    if _cache_alinhamento_point_in_time is not None:
        painel_cacheado, resultado_cacheado = _cache_alinhamento_point_in_time
        if painel_cacheado is painel:
            return resultado_cacheado
    resultado = _alinhar_fundamentos_point_in_time_impl(painel)
    # Cache de 1 slot por identidade de objeto (`is`, não `id()` sozinho --
    # mantém uma referência forte ao `painel` original, então não há risco
    # de reaproveitamento de `id()` por outro objeto). `universe.
    # universo_elegivel` chama esta função uma vez por período (até ~64x
    # por estudo) e `valuation.preparar_derivadas` uma vez por chamada de
    # `calcular_todas_as_metricas` -- sempre com o mesmo objeto `painel`
    # (carregado 1x por script/notebook) -- sem este cache, o realinhamento
    # completo (~0.1-0.15s) se repete a cada uma dessas chamadas, e chegou
    # a ~50s extras numa validação real do Estudo E (ver DECISOES.md,
    # decisão nº51).
    _cache_alinhamento_point_in_time = (painel, resultado)
    return resultado


def _alinhar_fundamentos_point_in_time_impl(painel: pd.DataFrame) -> pd.DataFrame:
    """
    Corrige um viés de antecipação (look-ahead bias) sistemático e
    universal, só detectável desde que a origem (`brazilian_financial_
    database`) passou a expor `DT_RECEB_estimada`/`PERIODO_DISPONIBILIDADE`
    no wide (ver DECISOES.md, decisão nº51, para o achado completo e o
    texto de origem que motivou a mudança).

    O problema: toda linha do painel é indexada por `periodo` (a data de
    referência contábil -- ex. 2020Q4), mas o dado fundamentalista daquela
    linha só ficou publicamente disponível em `PERIODO_DISPONIBILIDADE` --
    mediana ~56 dias depois do fim do trimestre de referência (p10=37,
    p90=92), o suficiente para cair quase sempre no trimestre seguinte (às
    vezes 2+ trimestres depois -- não é um deslocamento fixo de 1
    trimestre). **100% das linhas do painel têm `PERIODO_DISPONIBILIDADE
    != periodo`.** Sem esta correção, qualquer estudo que filtra ou
    rankeia por fundamento (C, D, E, F) estaria implicitamente assumindo
    que o resultado de um trimestre já era conhecido no fechamento daquele
    mesmo trimestre -- viés de antecipação clássico, e o de maior
    magnitude entre os já catalogados (afeta diretamente qual empresa é
    comprada, não só o tamanho/formato da carteira).

    O que esta função faz, por empresa: re-associa cada valor
    fundamentalista (toda coluna fora de `COLUNAS_MERCADO_NAO_DESLOCAR`)
    ao trimestre-calendário em que ele **realmente ficou disponível**, via
    um "as-of join" (`pd.merge_asof`, `direction="backward"`): no
    trimestre `t`, o valor "conhecido" é o da linha original mais recente
    cuja `PERIODO_DISPONIBILIDADE <= t` -- nunca um valor cuja
    disponibilidade é posterior a `t`. Um trimestre sem nenhum dado ainda
    disponível (início da série de uma empresa) fica corretamente `NaN`,
    não herda nada do futuro.

    `PRECO_FECHAMENTO` fica de fora do deslocamento (fato de mercado, ver
    `COLUNAS_MERCADO_NAO_DESLOCAR`). As colunas híbridas pré-computadas na
    origem (`_COLUNAS_HIBRIDAS_PRECO_FUNDAMENTO` -- `VALOR_MERCADO`, `EV`,
    `P_L`, `P_VPA`, `EV_EBITDA`, `DIVIDEND_YIELD`, `P_L_TRIMESTRAL`) são
    **invalidadas** (`NaN`) em vez de deslocadas: um "P/L" pré-computado
    como preço(t)/lucro(t) não pode ser simplesmente reatribuído a t+1,
    porque nessa nova associação o preço já estaria errado (seria o de t,
    não o de t+1, que é o preço realmente vigente na data de decisão).
    `VALOR_MERCADO` é a exceção que é **recalculada** aqui mesmo (não só
    invalidada), porque é o insumo mais reaproveitado por `valuation.py`/
    `universe.py`: `PRECO_FECHAMENTO` verdadeiro do trimestre × `ACOES_
    CIRCULACAO` já realinhada. As demais colunas híbridas ficam `NaN` de
    propósito -- `valuation.py` já reconstrói cada uma a partir dos
    componentes em cascata (ver `preparar_derivadas`/`calcular_*`), então
    a reconstrução automaticamente herda os insumos já ponto-no-tempo
    corretos sem duplicar fórmula aqui. `EV` seguirá o mesmo caminho via
    o fallback já existente em `preparar_derivadas` (`EV_FINAL`).

    `universe.classificar_crescimento_dividendos` (Estudo C) é o único
    consumidor que lia `DIVIDEND_YIELD` puro do painel sem reconstrução --
    foi ajustado nesta mesma decisão para reconstruir a partir de
    `DIVIDENDOS_PAGOS_TTM / VALOR_MERCADO`, mesma fórmula de fallback já
    usada por `valuation.calcular_dividend_yield`.

    Estudos A e B não usam nenhuma coluna fundamentalista para seleção
    (só `PRECO_FECHAMENTO`/negociabilidade e setor macro, este último uma
    classificação fixa de cadastro, não sujeita a atraso de disclosure
    trimestral) -- não são afetados por este realinhamento.
    """
    df = painel.copy()

    colunas_fundamentais = [c for c in df.columns if c not in COLUNAS_MERCADO_NAO_DESLOCAR]

    fonte = df[["codigo_cvm_norm"] + colunas_fundamentais].copy()
    fonte["_disp_ord"] = _periodo_para_ordinal(df["PERIODO_DISPONIBILIDADE"])
    fonte = fonte.sort_values("_disp_ord", kind="mergesort")

    alvo = df[["codigo_cvm_norm", "periodo"]].copy()
    alvo["_periodo_ord"] = _periodo_para_ordinal(df["periodo"])
    alvo = alvo.sort_values("_periodo_ord", kind="mergesort")

    realinhado = pd.merge_asof(
        alvo,
        fonte,
        left_on="_periodo_ord",
        right_on="_disp_ord",
        by="codigo_cvm_norm",
        direction="backward",
    ).drop(columns=["_periodo_ord", "_disp_ord"])

    base = df[list(COLUNAS_MERCADO_NAO_DESLOCAR)].copy()
    resultado = base.merge(realinhado, on=["codigo_cvm_norm", "periodo"], how="left")
    # merge_asof não garante a ordem original das linhas -- reordena para
    # bater exatamente com `painel` (índice e ordem preservados para quem
    # depende de alinhamento posicional a jusante).
    resultado = resultado.set_index(df.index)

    for coluna in _COLUNAS_HIBRIDAS_PRECO_FUNDAMENTO:
        if coluna in resultado.columns:
            resultado[coluna] = np.nan
    resultado["VALOR_MERCADO"] = resultado["PRECO_FECHAMENTO"] * resultado["ACOES_CIRCULACAO"]

    return resultado[df.columns]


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
