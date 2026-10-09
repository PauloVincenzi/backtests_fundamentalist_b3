"""
Benchmarks (CDI, Selic, IPCA, Ibovespa) agregados na grade do estudo --
mensal (`"M"`, períodos "AAAA-MM") ou trimestral (`"Q"`, períodos "AAAAQn").
A marcação dos estudos é mensal (decisão nº149); a grade trimestral fica para
quem precisar dela.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import custos, data_io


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


def valor_investivel(retornos: pd.Series, aportes: pd.Series, alternativa: custos.CustoAlternativa,
                     corretagem: custos.Corretagem | None = None) -> pd.DataFrame:
    """
    A régua investível do cenário com custo (nº219): o investidor aporta na alternativa (CDI ou Ibovespa) no mesmo
    calendário e no mesmo valor da estratégia e paga o custo de carregá-la -- a taxa anual de `alternativa` sobre o saldo
    do início do mês (menos o saldo isento), cobrada por mês -- e, onde a compra é uma ordem na bolsa (ETF), a corretagem
    do aporte. Custo é custo do mês, como nos motores (nº187/nº190):

        valor_antes(t) = V(t−1)·(1 + r(t)) − carregamento(t) − corretagem(t);   V(t) = valor_antes(t) + aporte(t)

    Devolve, por período, `valor_carteira`, `valor_antes_aporte`, `aporte_periodo`, `carregamento_periodo` e
    `corretagem_periodo` -- a quota sai de `metrics.indice_quota`, como a das estratégias.
    """
    linhas = []
    valor = 0.0
    for periodo in aportes.index:
        r = retornos.get(periodo, np.nan)
        r = 0.0 if pd.isna(r) else float(r)
        carregamento = alternativa.taxa_anual(periodo) / 12.0 * max(0.0, valor - alternativa.saldo_isento(periodo))
        aporte = float(aportes.get(periodo, 0.0))
        corretagem_ordem = 0.0
        if aporte > 0 and corretagem is not None and alternativa.paga_ordem(periodo):
            investido, corretagem_ordem = corretagem.alocar(aporte, periodo)
            if investido <= 0:
                raise ValueError(f"{alternativa.nome}: aporte de {aporte} não cobre a corretagem em {periodo}")
        antes = valor * (1.0 + r) - carregamento - corretagem_ordem
        valor = antes + aporte
        linhas.append({"periodo": periodo, "valor_carteira": valor, "valor_antes_aporte": antes, "aporte_periodo": aporte,
                       "carregamento_periodo": carregamento, "corretagem_periodo": corretagem_ordem})
    return pd.DataFrame(linhas).set_index("periodo")
