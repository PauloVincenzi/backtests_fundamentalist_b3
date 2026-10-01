"""
Benchmarks (CDI, Selic, IPCA, Ibovespa) agregados na grade do estudo --
mensal (`"M"`, períodos "AAAA-MM") ou trimestral (`"Q"`, períodos "AAAAQn").
A marcação dos estudos é mensal (decisão nº149); a grade trimestral fica para
quem precisar dela.
"""
from __future__ import annotations

import pandas as pd

from . import data_io


def _rotulos(index: pd.PeriodIndex) -> pd.Index:
    return index.astype(str)


def _retorno_taxa_anualizada(serie_taxas_aa: pd.Series, freq: str) -> pd.Series:
    """
    `serie_taxas_aa`: 1 valor por dia útil, em % a.a. base 252 (CDI/Selic).
    Converte cada dia em fator diário e acumula por período.
    """
    fator_diario = (1 + serie_taxas_aa / 100) ** (1 / 252)
    fator = fator_diario.groupby(fator_diario.index.to_period(freq)).prod()
    retorno = fator - 1
    retorno.index = _rotulos(retorno.index)
    return retorno


def retorno_cdi(freq: str = "M") -> pd.Series:
    return _retorno_taxa_anualizada(data_io.load_cdi_diario(), freq)


def retorno_selic(freq: str = "M") -> pd.Series:
    return _retorno_taxa_anualizada(data_io.load_selic_diaria(), freq)


def retorno_ipca(freq: str = "M") -> pd.Series:
    """IPCA já vem em % no mês -- acumula os meses do período."""
    serie = data_io.load_ipca_mensal()
    fator_mensal = 1 + serie / 100
    fator = fator_mensal.groupby(fator_mensal.index.to_period(freq)).prod()
    retorno = fator - 1
    retorno.index = _rotulos(retorno.index)
    return retorno


def retorno_ibovespa(freq: str = "M") -> pd.Series:
    """Fechamento diário -> retorno do último pregão de cada período contra o anterior."""
    precos = data_io.load_ibovespa_diario()
    fechamento = precos.groupby(precos.index.to_period(freq)).last()
    retorno = fechamento.pct_change()
    retorno.index = _rotulos(retorno.index)
    return retorno


def cdi_anualizado(freq: str = "M") -> pd.Series:
    """Retorno do CDI no período, anualizado (12 meses ou 4 trimestres)."""
    periodos_por_ano = 12 if freq == "M" else 4
    return (1 + retorno_cdi(freq)) ** periodos_por_ano - 1


def fator_deflator_ipca(periodos: list[str], base: str) -> pd.Series:
    """
    Fator que leva um valor nominal de cada mês de `periodos` para R$ do mês
    `base` (ex.: "2025-12"): índice IPCA(base) ÷ índice IPCA(mês). Decisão nº155.
    """
    r = retorno_ipca("M")
    indice = (1 + r).cumprod()
    return (indice.loc[base] / indice.reindex(periodos)).rename("fator_deflator")


# Compatibilidade com a grade trimestral (estudos da era CVM).
def retorno_trimestral_cdi() -> pd.Series:
    return retorno_cdi("Q")


def retorno_trimestral_selic() -> pd.Series:
    return retorno_selic("Q")


def retorno_trimestral_ipca() -> pd.Series:
    return retorno_ipca("Q")


def retorno_trimestral_ibovespa() -> pd.Series:
    return retorno_ibovespa("Q")
