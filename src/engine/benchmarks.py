"""
Carrega e agrega os benchmarks (CDI, Selic, IPCA, Ibovespa) na mesma
granularidade trimestral do painel fundamentalista, para comparação direta
com a carteira simulada (ver metrics.valor_com_aportes para uma comparação
que respeita o mesmo fluxo de aportes trimestrais da carteira).
"""
from __future__ import annotations

import pandas as pd

from . import data_io


def periodo_para_datas(periodo: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """'2010Q1' -> (2010-01-01, 2010-03-31), etc."""
    p = pd.Period(periodo, freq="Q")
    return p.start_time, p.end_time


def _retorno_trimestral_taxa_anualizada(serie_taxas_aa: pd.Series) -> pd.Series:
    """
    `serie_taxas_aa` tem 1 valor por dia útil, em % a.a. base 252 (CDI/Selic).
    Converte cada dia em fator diário e acumula multiplicativamente por
    trimestre.
    """
    fator_diario = (1 + serie_taxas_aa / 100) ** (1 / 252)
    fator_trimestral = fator_diario.groupby(fator_diario.index.to_period("Q")).prod()
    retorno = fator_trimestral - 1
    retorno.index = retorno.index.astype(str)
    return retorno


def retorno_trimestral_cdi() -> pd.Series:
    return _retorno_trimestral_taxa_anualizada(data_io.load_cdi_diario())


def retorno_trimestral_selic() -> pd.Series:
    return _retorno_trimestral_taxa_anualizada(data_io.load_selic_diaria())


def retorno_trimestral_ipca() -> pd.Series:
    """IPCA já vem em % no mês -- acumula 3 meses por trimestre."""
    serie = data_io.load_ipca_mensal()
    fator_mensal = 1 + serie / 100
    fator_trimestral = fator_mensal.groupby(fator_mensal.index.to_period("Q")).prod()
    retorno = fator_trimestral - 1
    retorno.index = retorno.index.astype(str)
    return retorno


def retorno_trimestral_ibovespa() -> pd.Series:
    """Fechamento diário -> retorno do último pregão de cada trimestre vs. o anterior."""
    precos = data_io.load_ibovespa_diario()
    fechamento_trimestre = precos.groupby(precos.index.to_period("Q")).last()
    retorno = fechamento_trimestre.pct_change()
    retorno.index = retorno.index.astype(str)
    return retorno
