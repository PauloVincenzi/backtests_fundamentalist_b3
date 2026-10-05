"""
Métricas de valuation dos estudos E/F (oito das dez pedidas; DCF e NAV
pendentes) sobre a base final da Economatica (decisões nº42, nº159 e nº167).

Insumos (decisão nº159, provados contra os Indicadores de Mercado da
Economatica):
- valor de mercado = preço **bruto** do mês × `QTD__QTD_ACOES_VIGENTE` (a
  quantidade total da empresa, da época) -- a convenção da Economatica para
  empresa multi-classe é preço da classe × quantidade total;
- lucro e patrimônio dos **controladores** (`Net Income__12m`,
  `Stock Eq Par`), como o P/E e o P/BV da Economatica;
- dívida líquida e EBITDA dos Indicadores Financeiros (`TtNetDebt`,
  `EBITDA__12m`) e o FCF que a Economatica usa no `FCF/Mkt Cap`
  (`IFIN__FCF__12m`, 100% de coincidência medida);
- dividend yield de 12 meses a partir de Proventos (valor em dinheiro por
  ação convertido para a base da série EX_DIVIDENDO ÷ preço EX_DIVIDENDO do
  mês -- a razão não depende de eventos futuros);
- fundamentos já alinhados point-in-time pela consolidação (nº147): o
  balanço de cada linha é o de maior data entre os já divulgados.

Cada `calcular_*` devolve um DataFrame com uma coluna por variante (`v1`,
`v2`, ...), `valor` (= v1, completada por v2 só onde v1 é `NaN`, etc.) e
`metodo` (a variante que venceu em cada linha).

`valor` é sempre a **forma de ranking** da métrica, um rendimento em que maior
é melhor (decisão nº179): E/P para o P/L, EBITDA/EV, VPA/P, Receita/EV, FCF/VM,
100·g·E/P para o PEG. Um rendimento é monótono através do zero, então
numerador negativo (prejuízo, EBITDA ou FCF negativo) entra no ranking e fica
no fim dele; o múltiplo invertido (−P/L) só preservaria a ordem com todos os
valores positivos. Denominador não positivo (VM, EV, PL) tira a linha do
ranking (`NaN`) — definição da estratégia, que deixa de fora empresas com
caixa líquido maior que o valor de mercado ou PL negativo.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import units

METRICAS_COMPUTAVEIS = [
    "P_L",
    "EV_EBITDA",
    "P_VPA",
    "DIVIDEND_YIELD",
    "EV_RECEITA",
    "FCF_YIELD",
    "PEG",
    "LUCRO_RESIDUAL",
]

# `forma_ranking`: o que `valor_<MÉTRICA>` guarda (maior = melhor em todas, nº179).
METADADOS_METRICA = {
    "P_L": {"rotulo": "P/L", "forma_ranking": "E/P"},
    "EV_EBITDA": {"rotulo": "EV/EBITDA", "forma_ranking": "EBITDA/EV"},
    "P_VPA": {"rotulo": "P/VPA", "forma_ranking": "VPA/P"},
    "DIVIDEND_YIELD": {"rotulo": "Dividend Yield", "forma_ranking": "D/P"},
    "EV_RECEITA": {"rotulo": "EV/Receita", "forma_ranking": "Receita/EV"},
    "FCF_YIELD": {"rotulo": "FCF Yield", "forma_ranking": "FCF/VM"},
    "PEG": {"rotulo": "PEG", "forma_ranking": "100·g·E/P"},
    "LUCRO_RESIDUAL": {"rotulo": "Lucro Residual", "forma_ranking": "LR (R$)"},
}

# Métricas pedidas que ficam de fora -- ver decisão nº42 (a Economatica não
# muda o motivo: não traz custo de capital por empresa nem consenso de
# crescimento, nem valor justo dos ativos).
METRICAS_PENDENTES = {
    "DCF": "Falta taxa de desconto (WACC) específica por empresa e uma estimativa explícita de crescimento "
    "futuro (consenso de analistas ou plano de negócio); extrapolar o crescimento histórico para uma "
    "perpetuidade sem esses dois insumos é instável (r-g perto de zero explode o valor).",
    "NAV": "Falta valor justo dos ativos (imóveis, participações não consolidadas, concessões). A única "
    "aproximação disponível é o patrimônio líquido contábil, o mesmo dado do P/VPA -- seria testar o P/VPA "
    "com outro nome.",
}

# Colunas da base final usadas aqui.
COL_PRECO_BRUTO = "COT__PRECO_FECHAMENTO_BRUTO"
COL_QTD = "QTD__QTD_ACOES_VIGENTE"
COL_LUCRO = "DEM__Net Income__12m"
COL_LUCRO_TOTAL = "DEM__Consol Net Inc__12m"
COL_PL = "DEM__Stock Eq Par"
COL_PL_TOTAL = "DEM__Stock Eq Total"
COL_RECEITA = "DEM__Revenues__12m"
COL_EBIT = "DEM__EBIT__12m"
COL_DA = "DEM__DepAmortDepl__12m"
COL_EBITDA = "IFIN__EBITDA__12m"
COL_DIVIDA_LIQUIDA = "IFIN__TtNetDebt"
COL_FCF = "IFIN__FCF__12m"
COL_DATA_BALANCO = "DEM__DATA_BALANCO"
COLUNAS_BASE = [
    COL_PRECO_BRUTO, COL_QTD, COL_LUCRO, COL_LUCRO_TOTAL, COL_PL, COL_PL_TOTAL, COL_RECEITA, COL_EBIT, COL_DA,
    COL_EBITDA, COL_DIVIDA_LIQUIDA, COL_FCF, COL_DATA_BALANCO,
]

# Pisos e tetos (decisão nº44, revistos na nº167). A justificativa original
# -- um "vale vazio" causado por `ACOES_CIRCULACAO` errado no painel CVM -- não
# existe na base nova (a densidade de P/L e P/VPA sobe sem lacuna). Ficam como
# escolha de design: P/L <= 1 (1,5% dos P/L positivos desde 1997) e P/VPA <=
# 0,1 (0,8%) são, quase sempre, empresas em recuperação judicial com ganho
# contábil não recorrente (OGX, PDG, Oi, Americanas, Saraiva, Inepar) --
# contabilidade real, mas não "barato". DY >= 100% a.a. e FCF yield >= 500%
# a.a. não têm leitura de rendimento sustentável.
# Na forma de ranking (nº179): P/L <= 1 é E/P >= 1, P/VPA <= 0,1 é VPA/P >= 10.
_PISO_P_L = 1.0
_PISO_P_VPA = 0.1
_TETO_DIVIDEND_YIELD = 1.0
_TETO_FCF_YIELD = 5.0
# Teto do crescimento de lucro do PEG -- escolha de design (decisão nº46).
_TETO_G_PEG = 5.0


def _cascata(df: pd.DataFrame, variantes: dict[str, pd.Series]) -> pd.DataFrame:
    """
    `variantes`: dict ordenado {"v1": serie, "v2": serie, ...} -- v1 tem
    prioridade, v2 só entra onde v1 é NaN, etc. Devolve as colunas de cada
    variante, `valor` (o resultado combinado) e `metodo`. `inf`/`-inf` viram
    `NaN` antes de combinar (denominador quase zero, decisão nº44).
    """
    saida = pd.DataFrame(index=df.index)
    valor = None
    metodo = pd.Series(pd.NA, index=df.index, dtype="object")
    for nome, serie in variantes.items():
        serie = serie.replace([np.inf, -np.inf], np.nan)
        saida[nome] = serie
        if valor is None:
            valor = serie.copy()
            metodo[serie.notna()] = nome
        else:
            usa_esta = valor.isna() & serie.notna()
            metodo[usa_esta] = nome
            valor = valor.combine_first(serie)
    saida["valor"] = valor
    saida["metodo"] = metodo
    return saida


# ---------------------------------------------------------------------------
# Insumos derivados
# ---------------------------------------------------------------------------


def lucro_um_ano_antes(demonstrativos: pd.DataFrame) -> pd.DataFrame:
    """
    (TICKER, DATA_BALANCO) -> lucro 12m dos controladores do balanço de **um
    ano antes** (mesmo trimestre do ano anterior). Busca pelo balanço, nunca
    por deslocamento de 12 linhas na grade mensal (a idade do balanço varia
    de mês para mês).
    """
    colunas = ["TICKER", "DATA_BALANCO", "Net Income__12m"] + (["DATA_DISPONIVEL"] if "DATA_DISPONIVEL" in demonstrativos else [])
    d = demonstrativos[colunas].dropna(subset=["DATA_BALANCO"]).copy()
    d["DATA_BALANCO"] = pd.to_datetime(d["DATA_BALANCO"])
    anterior = d.rename(columns={"DATA_BALANCO": "DATA_ANTERIOR", "Net Income__12m": "LUCRO_12M_ANO_ANTERIOR",
                                 "DATA_DISPONIVEL": "DISPONIVEL_ANO_ANTERIOR"})
    d = d.drop(columns=["DATA_DISPONIVEL"], errors="ignore")
    d["DATA_ANTERIOR"] = d["DATA_BALANCO"] - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)
    anterior["DATA_ANTERIOR"] = anterior["DATA_ANTERIOR"] + pd.offsets.MonthEnd(0)
    saida = d.merge(anterior, on=["TICKER", "DATA_ANTERIOR"], how="left")
    # a data em que o balanço anterior ficou público vai junto: o PEG só o usa se ele já era público (nº176)
    extra = ["DISPONIVEL_ANO_ANTERIOR"] if "DISPONIVEL_ANO_ANTERIOR" in saida else []
    return saida[["TICKER", "DATA_BALANCO", "LUCRO_12M_ANO_ANTERIOR"] + extra]


def dividend_yield_12m(mercado) -> pd.DataFrame:
    """
    DY de 12 meses por (MES, TICKER): soma dos proventos em dinheiro com
    data-com nos 12 meses até o mês (inclusive), convertidos para a base da
    série EX_DIVIDENDO no mês do evento, ÷ preço EX_DIVIDENDO do mês. Os níveis
    reescritos por eventos futuros se cancelam na razão (decisão nº167).
    `mercado`: `portfolio.Mercado`.
    """
    from .portfolio import razao_base_ajustada

    razao = np.nan_to_num(razao_base_ajustada(mercado), nan=0.0)
    proventos_base_ex = mercado.provento_com * razao
    soma12 = pd.DataFrame(proventos_base_ex).rolling(12, min_periods=1).sum().to_numpy()
    preco_ex = mercado.ex_dividendo
    with np.errstate(invalid="ignore", divide="ignore"):
        dy = np.where(np.isfinite(preco_ex) & (preco_ex > 0), soma12 / preco_ex, np.nan)
    longo = pd.DataFrame(dy, index=mercado.meses, columns=mercado.tickers).stack().rename("DY_12M").reset_index()
    longo.columns = ["MES", "TICKER", "DY_12M"]
    return longo


def preparar_insumos(base: pd.DataFrame, dy: pd.DataFrame, lucro_anterior: pd.DataFrame) -> pd.DataFrame:
    """
    `base`: linhas da base final com `TICKER_ECONOMATICA`, `MES` e
    `COLUNAS_BASE`. Devolve um DataFrame indexado por (MES, TICKER) com os
    insumos já nomeados: `VALOR_MERCADO`, `EV`, `LUCRO_12M`, ...
    """
    df = base.rename(columns={"TICKER_ECONOMATICA": "TICKER"}).copy()
    # unit = pacote de k ações: o preço é por pacote, a quantidade é por ação (nº176)
    df["VALOR_MERCADO"] = df[COL_PRECO_BRUTO] * df[COL_QTD] / units.acoes_por_ticker(df["TICKER"])
    df.loc[~(df["VALOR_MERCADO"] > 0), "VALOR_MERCADO"] = np.nan
    df["EV"] = df["VALOR_MERCADO"] + df[COL_DIVIDA_LIQUIDA]
    df.loc[~(df["EV"] > 0), "EV"] = np.nan  # gate de denominador (nº179): EV <= 0 fica fora das métricas de EV
    df = df.merge(dy, on=["MES", "TICKER"], how="left")
    la = lucro_anterior.rename(columns={"DATA_BALANCO": COL_DATA_BALANCO})
    df[COL_DATA_BALANCO] = pd.to_datetime(df[COL_DATA_BALANCO])
    df = df.merge(la, on=["TICKER", COL_DATA_BALANCO], how="left")
    if "DISPONIVEL_ANO_ANTERIOR" in df.columns and "DATA_DECISAO" in df.columns:
        # o balanço de um ano antes também tem de ser público na decisão (nº176): reapresentações saem depois
        ainda_nao = pd.to_datetime(df["DISPONIVEL_ANO_ANTERIOR"]) >= pd.to_datetime(df["DATA_DECISAO"])
        df.loc[ainda_nao, "LUCRO_12M_ANO_ANTERIOR"] = np.nan
        df = df.drop(columns="DISPONIVEL_ANO_ANTERIOR")
    return df.set_index(["MES", "TICKER"]).sort_index()


# ---------------------------------------------------------------------------
# As oito métricas
# ---------------------------------------------------------------------------


def calcular_p_l(df: pd.DataFrame) -> pd.DataFrame:
    """
    P/L na forma de ranking: E/P = lucro 12m ÷ valor de mercado (nº179). Lucro
    negativo fica (no fim do ranking); E/P >= 1 (P/L <= `_PISO_P_L`) fica fora.
    """
    v1 = df[COL_LUCRO] / df["VALOR_MERCADO"]
    # consolidado só onde o lucro dos controladores FALTA (nº167, nº176)
    v2 = (df[COL_LUCRO_TOTAL] / df["VALOR_MERCADO"]).where(df[COL_LUCRO].isna())
    return _cascata(df, {"v1_lucro_controladores": v1.where(v1 < 1.0 / _PISO_P_L),
                         "v2_lucro_consolidado": v2.where(v2 < 1.0 / _PISO_P_L)})


def calcular_ev_ebitda(df: pd.DataFrame) -> pd.DataFrame:
    """
    EV/EBITDA na forma de ranking: EBITDA/EV, com EV > 0 (nº179). EBITDA negativo
    fica; a cascata (EBITDA da Economatica, EBIT + D&A, EBIT) só desce onde o
    numerador anterior falta.
    """
    v1 = df[COL_EBITDA] / df["EV"]
    ebitda_reconstruido = df[COL_EBIT] + df[COL_DA]
    v2 = (ebitda_reconstruido / df["EV"]).where(df[COL_EBITDA].isna())
    v3 = (df[COL_EBIT] / df["EV"]).where(df[COL_EBITDA].isna() & ebitda_reconstruido.isna())
    return _cascata(df, {"v1_ebitda_economatica": v1, "v2_ebit_mais_da": v2, "v3_ev_ebit": v3})


def calcular_p_vpa(df: pd.DataFrame) -> pd.DataFrame:
    """P/VPA na forma de ranking: VPA/P = PL ÷ valor de mercado. PL <= 0 fica fora (nº42, nº179); VPA/P >= 10 também."""
    v1 = (df[COL_PL] / df["VALOR_MERCADO"]).where(df[COL_PL] > 0)
    # PL total só onde o PL dos controladores FALTA (nº42, nº176) -- PL dos controladores <= 0 fica fora
    v2 = (df[COL_PL_TOTAL] / df["VALOR_MERCADO"]).where((df[COL_PL_TOTAL] > 0) & df[COL_PL].isna())
    return _cascata(df, {"v1_pl_controladores": v1.where(v1 < 1.0 / _PISO_P_VPA),
                         "v2_pl_total": v2.where(v2 < 1.0 / _PISO_P_VPA)})


def calcular_dividend_yield(df: pd.DataFrame) -> pd.DataFrame:
    """Dividend Yield de 12 meses -- já é rendimento; DY = 0 é válido. Teto `_TETO_DIVIDEND_YIELD`."""
    v1 = df["DY_12M"].where(df["DY_12M"] < _TETO_DIVIDEND_YIELD)
    return _cascata(df, {"v1_proventos_12m": v1})


def calcular_ev_receita(df: pd.DataFrame) -> pd.DataFrame:
    """EV/Receita na forma de ranking: Receita/EV, com EV > 0 (nº179). Receita <= 0 fica, no fim do ranking."""
    v1 = df[COL_RECEITA] / df["EV"]
    return _cascata(df, {"v1_receita_12m": v1})


def calcular_fcf_yield(df: pd.DataFrame) -> pd.DataFrame:
    """FCF Yield -- já é rendimento (FCF ÷ valor de mercado > 0); FCF negativo fica, no fim. Teto `_TETO_FCF_YIELD`."""
    v1 = df[COL_FCF] / df["VALOR_MERCADO"]
    return _cascata(df, {"v1_fcf_economatica": v1.where(v1 < _TETO_FCF_YIELD)})


def calcular_peg(df: pd.DataFrame) -> pd.DataFrame:
    """
    PEG na forma de ranking: 100·g ÷ (P/L) = 100·g·E/P, o inverso do PEG
    (decisões nº46, nº179), com g = lucro 12m ÷ lucro 12m do balanço de um ano
    antes − 1 (`lucro_um_ano_antes`). Só definido com E/P válido e positivo,
    base de comparação > 0 e 0 < g <= `_TETO_G_PEG`: g <= 0 não tem leitura
    monótona e fica fora.
    """
    e_p = calcular_p_l(df)["valor"]
    anterior = df["LUCRO_12M_ANO_ANTERIOR"]
    g = (df[COL_LUCRO] / anterior - 1).where(anterior > 0)
    g = g.where((g > 0) & (g <= _TETO_G_PEG))
    return _cascata(df, {"v1_controladores": (g * 100 * e_p).where(e_p > 0)})


def calcular_lucro_residual(df: pd.DataFrame, ke_por_mes: pd.Series) -> pd.DataFrame:
    """Lucro Residual -- maior é melhor: lucro 12m − Ke × PL dos controladores (Ke do mês, `custo_capital_proprio`)."""
    ke = pd.Series(df.index.get_level_values("MES"), index=df.index).map(ke_por_mes)
    v1 = df[COL_LUCRO] - ke * df[COL_PL]
    return _cascata(df, {"v1_controladores": v1})


CALCULADORAS = {
    "P_L": calcular_p_l,
    "EV_EBITDA": calcular_ev_ebitda,
    "P_VPA": calcular_p_vpa,
    "DIVIDEND_YIELD": calcular_dividend_yield,
    "EV_RECEITA": calcular_ev_receita,
    "FCF_YIELD": calcular_fcf_yield,
    "PEG": calcular_peg,
}  # LUCRO_RESIDUAL fica fora porque precisa do `ke_por_mes`


def earnings_yield_mediano(e_p: pd.Series) -> float:
    """
    Mediana do E/P entre as empresas com lucro positivo (E/P > 0); `NaN` se
    nenhuma. É o mesmo conjunto e o mesmo valor da antiga mediana de 1/P/L
    entre P/L válidos (nº179): prejuízo não entra no earnings yield do mercado.
    """
    validos = e_p[e_p.notna() & (e_p > 0)]
    return float(validos.median()) if len(validos) else np.nan


def custo_capital_proprio(e_p: pd.Series, cdi_anualizado: pd.Series) -> pd.Series:
    """
    Ke por mês (Lucro Residual): earnings yield mediano do universo do mês
    (o retorno de equity implícito no preço, ideia do Fed Model); onde não há
    E/P positivo, o CDI anualizado do mês (sem prêmio de risco). `e_p`:
    Series indexada por (MES, TICKER), já restrita ao universo de comparação.
    """
    ey = e_p.groupby(level="MES").apply(earnings_yield_mediano)
    return ey.combine_first(cdi_anualizado.reindex(ey.index))


def calcular_todas_as_metricas(insumos: pd.DataFrame, cdi_anualizado: pd.Series, mascara_ke: pd.Series | None = None) -> pd.DataFrame:
    """
    As 8 métricas para todas as linhas de `insumos` (index (MES, TICKER)):
    colunas `valor_<METRICA>` e `metodo_<METRICA>`. `mascara_ke` (bool,
    mesmo índice): linhas que entram na mediana do Ke (o universo com 1 ticker
    por empresa); `None` = todas.
    """
    saida = pd.DataFrame(index=insumos.index)
    for nome, funcao in CALCULADORAS.items():
        r = funcao(insumos)
        saida[f"valor_{nome}"] = r["valor"]
        saida[f"metodo_{nome}"] = r["metodo"]
    e_p = saida["valor_P_L"] if mascara_ke is None else saida["valor_P_L"][mascara_ke.reindex(saida.index).fillna(False).to_numpy()]
    ke = custo_capital_proprio(e_p, cdi_anualizado)
    r = calcular_lucro_residual(insumos, ke)
    saida["valor_LUCRO_RESIDUAL"] = r["valor"]
    saida["metodo_LUCRO_RESIDUAL"] = r["metodo"]
    return saida


def construir_ranking_por_periodo(tickers: list[str], periodos: list[str], metricas: pd.DataFrame, metrica: str) -> dict[str, np.ndarray]:
    """
    `periodo -> array [K]` (ordem de `tickers`) com a forma de ranking da
    métrica (maior = melhor, nº179) e `NaN` onde o ticker não tem a métrica
    naquele mês.
    """
    coluna = f"valor_{metrica}"
    piv = metricas[coluna].unstack("TICKER").reindex(index=periodos, columns=tickers)
    return {periodo: piv.loc[periodo].to_numpy(dtype=float) for periodo in periodos}


# ---------------------------------------------------------------------------
# Auditorias
# ---------------------------------------------------------------------------

LIMIAR_RATIO_DESCONTINUIDADE_PRECO = 3.0  # decisão nº56


def diagnosticar_descontinuidades_preco(dados, limiar_ratio: float = LIMIAR_RATIO_DESCONTINUIDADE_PRECO) -> pd.DataFrame:
    """
    Toda transição (ticker, mês t-1 -> t) em que `dados.preco` muda por um fator
    de pelo menos `limiar_ratio` (3×, em qualquer direção) sem fator de
    continuidade. Só diagnostica (decisão nº56). Com as séries da Economatica
    os eventos estruturais já estão no preço; o que sobra aqui é movimento
    extremo de mercado ou erro de dado a investigar.
    """
    preco = dados.preco
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio_preco = np.where(preco[:-1] > 0, preco[1:] / np.where(preco[:-1] > 0, preco[:-1], np.nan), np.nan)
    sem_split = dados.fator_continuidade[1:] == 1.0
    descontinuo = np.isfinite(ratio_preco) & sem_split & ((ratio_preco > limiar_ratio) | (ratio_preco < 1.0 / limiar_ratio))
    idx_t, idx_k = np.where(descontinuo)
    registros = [
        {
            "periodo_anterior": dados.periodos[t],
            "periodo": dados.periodos[t + 1],
            "ticker": dados.tickers[k],
            "preco_anterior": float(preco[t, k]),
            "preco": float(preco[t + 1, k]),
            "ratio": float(ratio_preco[t, k]),
        }
        for t, k in zip(idx_t, idx_k)
    ]
    return pd.DataFrame(registros, columns=["periodo_anterior", "periodo", "ticker", "preco_anterior", "preco", "ratio"])


def conferir_pl_contra_economatica(inicio: str = "1996-01") -> dict:
    """
    Oráculo da decisão nº159: o P/L do motor (preço bruto × quantidade vigente ÷
    lucro 12m dos controladores), recalculado com o balanço alinhado **pela data
    do balanço** (como a Economatica monta o indicador -- nº136/nº142), tem de
    reproduzir `CONF__IMERC__P/E`. Devolve a fração a <1% e a <2% e a mediana
    da razão, por série de preço (a bruta é a que deve bater).
    """
    from . import data_io

    base = data_io.load_base_final([COL_QTD, "CONF__IMERC__P/E"], inicio=inicio)
    base["DATA"] = pd.PeriodIndex(base["MES"], freq="M").to_timestamp("M").astype("datetime64[ns]")
    cot = data_io.load_cotacoes([data_io.PRECO_BRUTO, data_io.PRECO_EX_DIVIDENDO, data_io.PRECO_AJUSTADO])
    cot["DATA"] = pd.PeriodIndex(cot["MES"], freq="M").to_timestamp("M").astype("datetime64[ns]")
    x = base.rename(columns={"TICKER_ECONOMATICA": "TICKER"}).merge(cot.drop(columns="MES"), on=["TICKER", "DATA"])
    dem = data_io.load_demonstrativos(["Net Income__12m"]).dropna(subset=["DATA_BALANCO"])
    dem["DATA_BALANCO"] = pd.to_datetime(dem["DATA_BALANCO"]).astype("datetime64[ns]")
    dem = dem.sort_values("DATA_BALANCO")
    x = pd.merge_asof(x.sort_values("DATA"), dem[["TICKER", "DATA_BALANCO", "Net Income__12m"]],
                      left_on="DATA", right_on="DATA_BALANCO", by="TICKER", direction="backward")
    ok = x["CONF__IMERC__P/E"].notna() & x["Net Income__12m"].notna() & (x["Net Income__12m"] != 0) & x[COL_QTD].notna()
    x = x[ok]
    saida = {"n": int(len(x)), "inicio": inicio}
    k = units.acoes_por_ticker(x["TICKER"])
    for nome, coluna in (("bruto", data_io.PRECO_BRUTO), ("ex_dividendo", data_io.PRECO_EX_DIVIDENDO), ("ajustado", data_io.PRECO_AJUSTADO)):
        r = (x[coluna] * x[COL_QTD] / k / x["Net Income__12m"] / x["CONF__IMERC__P/E"]).to_numpy()
        r = r[np.isfinite(r)]
        saida[nome] = {"frac_1pct": float(np.mean(np.abs(r - 1) < 0.01)), "frac_2pct": float(np.mean(np.abs(r - 1) < 0.02)),
                       "mediana": float(np.median(r))}
    return saida
