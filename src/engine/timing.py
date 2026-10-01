"""
Estudo D: classifica cada mês como "mercado barato" ou "mercado caro",
comparando o earnings yield mediano do universo elegível (1/P_L) com o CDI
anualizado do mesmo mês -- o "spread de prêmio de risco de ações" (ideia do
Fed Model; decisões nº39/nº40).

O P/L é o do motor (`valuation.calcular_p_l`, via a tabela de métricas):
a fórmula não é duplicada aqui (decisão nº167).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .valuation import earnings_yield_mediano


def construir_serie_spread(p_l: pd.Series, cdi_anualizado: pd.Series) -> pd.DataFrame:
    """
    `p_l`: P/L do motor indexado por (MES, TICKER), já restrito ao universo de
    comparação (o de A: 1 ticker por empresa). `cdi_anualizado`: CDI do mês
    anualizado, indexado por MES. Devolve, por mês, `earnings_yield`,
    `cdi_anualizado` e `spread` = earnings yield − CDI.
    """
    ey = p_l.groupby(level="MES").apply(earnings_yield_mediano).rename("earnings_yield")
    df = ey.to_frame()
    df["cdi_anualizado"] = cdi_anualizado.reindex(df.index)
    df["spread"] = df["earnings_yield"] - df["cdi_anualizado"]
    df.index.name = "periodo"
    return df


def classificar_mercado_barato(spread: pd.Series, minimo_historico: int = 1) -> pd.Series:
    """
    "Barato" (`True`) quando o spread do período está acima (>=) da mediana
    expansível estritamente anterior -- o limiar se recalcula a cada período
    com tudo o que já se sabia, nunca com o futuro. `minimo_historico`: nº
    mínimo de períodos anteriores com spread para haver limiar. Retorna
    `True`/`False`/`pd.NA` (não classificável).
    """
    spread = spread.sort_index()
    limiar_expansivel = spread.shift(1).expanding(min_periods=minimo_historico).median()
    resultado = pd.Series(pd.NA, index=spread.index, dtype="object")
    valido = spread.notna() & limiar_expansivel.notna()
    resultado[valido] = (spread[valido] >= limiar_expansivel[valido]).astype(bool)
    return resultado
