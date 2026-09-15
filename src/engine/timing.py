"""
Estudo D: classifica cada trimestre como "mercado barato" ou "mercado
caro", usando uma medida agregada de valuation fundamentalista do próprio
universo elegível (earnings yield mediano, 1/P_L) comparada com o custo de
oportunidade da renda fixa (CDI anualizado do próprio trimestre).

Por que não Ibovespa nem Selic isolados (ver DECISOES.md, decisão nº39,
para a discussão completa): o Ibovespa é um índice de **preço**, não de
valuation -- sobe e desce por fluxo, câmbio e composição setorial, sem
nenhuma informação de quanto lucro está por trás daquele preço (dois
mercados podem estar no "mesmo" nível de Ibovespa com valuations bem
diferentes). A Selic isolada mede só o custo de oportunidade da renda
fixa, não diz nada sobre se as ações estão descontadas ou não frente a
esse custo. A combinação -- earnings yield do próprio painel (dado
fundamentalista point-in-time já usado no resto do projeto) menos CDI --
é o "spread de prêmio de risco de ações" clássico (ideia do Fed Model):
alto quando as ações pagam muito mais que a renda fixa (barato), baixo ou
negativo quando pagam pouco mais, ou menos, que a renda fixa (caro).

Cobertura de P_L no universo elegível é baixa antes de 2012 (~0-14%, ver
DECISOES.md) -- por isso, como em C (decisão nº37), o Estudo D só começa
a operar quando há histórico suficiente (ver `classificar_mercado_barato`
e o `periodo_inicio` do `config.yaml` de D).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import benchmarks


def earnings_yield_mediano(universo_elegivel_periodo: pd.DataFrame) -> float:
    """
    Earnings yield (1/P_L) mediano do universo elegível de um período,
    só entre empresas lucrativas (P_L conhecido e > 0) -- P_L negativo
    (empresa com prejuízo) não tem leitura de "yield" válida para este
    fim, e P_L ausente é simplesmente ignorado (nunca imputado, mesma
    filosofia de DECISOES.md, decisões nº10/nº19/nº37).

    **Reconstrução do P/L (decisão nº51)**: desde o alinhamento point-in-
    time (`data_io.alinhar_fundamentos_point_in_time`), a coluna `P_L` do
    painel vem sempre `NaN` (coluna híbrida preço+fundamento, invalidada
    de propósito). Reconstrói aqui com a mesma fórmula de fallback usada
    por `valuation.calcular_p_l` (variantes v2/v3: `VALOR_MERCADO /
    LUCRO_LIQUIDO_CONTROLADORES_TTM`, com fallback para `LUCRO_LIQUIDO_
    TTM`) -- ambos os insumos já vêm ponto-no-tempo corretos do
    realinhamento. Import de `valuation` não é usado aqui (evitar ciclo --
    `valuation` já importa `timing`); a fórmula é simples o bastante para
    duplicar as duas linhas.

    Retorna `NaN` se não houver nenhuma empresa com P_L válido no
    período (ocorre nos trimestres mais antigos, antes de 2012).
    """
    df = universo_elegivel_periodo
    if "VALOR_MERCADO" not in df.columns:
        return np.nan
    pl = df["P_L"] if "P_L" in df.columns else pd.Series(np.nan, index=df.index)
    if "LUCRO_LIQUIDO_CONTROLADORES_TTM" in df.columns:
        pl_llc = (df["VALOR_MERCADO"] / df["LUCRO_LIQUIDO_CONTROLADORES_TTM"]).where(
            df["LUCRO_LIQUIDO_CONTROLADORES_TTM"] > 0
        )
        pl = pl.combine_first(pl_llc)
    if "LUCRO_LIQUIDO_TTM" in df.columns:
        pl_ll = (df["VALOR_MERCADO"] / df["LUCRO_LIQUIDO_TTM"]).where(df["LUCRO_LIQUIDO_TTM"] > 0)
        pl = pl.combine_first(pl_ll)
    validos = pl[pl.notna() & (pl > 0)]
    if len(validos) == 0:
        return np.nan
    return float((1.0 / validos).median())


def construir_serie_spread(painel: pd.DataFrame, periodos: list[str], obter_universo) -> pd.DataFrame:
    """
    Para cada período de `periodos`: earnings yield mediano do universo
    elegível, CDI anualizado do próprio trimestre, e o spread entre os
    dois (`earnings_yield - cdi_anualizado`) -- o sinal bruto de "quão
    descontada a bolsa está frente à renda fixa" usado por
    `classificar_mercado_barato`.

    `obter_universo(painel, periodo)` é a mesma função plugável usada por
    `universe.construir_universos` -- normalmente `universe.universo_elegivel`
    (o universo elegível de A, sem filtro de setor/bucket: D usa o
    universo inteiro, a condição é de timing de mercado, não de seleção
    de empresa).

    Retorna um DataFrame indexado por período, com colunas
    `earnings_yield`, `cdi_anualizado`, `spread`. Calculado sobre
    `periodos` como passado -- para dar histórico suficiente ao corte
    expansível de `classificar_mercado_barato`, passe uma lista de
    períodos que comece *antes* do `periodo_inicio` real do estudo (ver
    `D_build_notebook.py`: a série de spread cobre o painel inteiro desde
    2010Q1, mas o backtest em si só começa em 2014Q1).
    """
    cdi_trimestral = benchmarks.retorno_trimestral_cdi()
    cdi_anualizado = (1 + cdi_trimestral) ** 4 - 1

    linhas = []
    for periodo in periodos:
        universo = obter_universo(painel, periodo)
        ey = earnings_yield_mediano(universo)
        cdi_p = float(cdi_anualizado.get(periodo, np.nan))
        spread = ey - cdi_p if pd.notna(ey) and pd.notna(cdi_p) else np.nan
        linhas.append({"periodo": periodo, "earnings_yield": ey, "cdi_anualizado": cdi_p, "spread": spread})

    return pd.DataFrame(linhas).set_index("periodo")


def classificar_mercado_barato(spread: pd.Series) -> pd.Series:
    """
    "Barato" (`True`) quando o spread do período está acima da **mediana
    expansível, estritamente anterior** (só períodos já conhecidos antes
    dele) -- nunca um valor de referência fixo, mesma filosofia de
    `universe.classificar_crescimento_dividendos` (decisão nº37): o
    limiar se recalcula a cada trimestre, sobre tudo que já se sabia até
    ali, nunca sobre o futuro.

    Point-in-time seguro por construção: a classificação do trimestre `t`
    usa `spread[t]` (conhecido em `t`) comparado a um limiar calculado só
    com `spread[t' ] para t' < t` -- nunca `spread[t]` entra no próprio
    limiar, e nenhum `t' > t` entra em lugar nenhum da conta.

    Retorna uma Series de `True`/`False`/`pd.NA` (não classificável --
    spread do próprio período ausente, ou ainda não há nenhum período
    anterior com spread válido para formar o limiar; ver DECISOES.md,
    decisão nº39, para a checagem de que isso não ocorre dentro da janela
    real do Estudo D).
    """
    spread = spread.sort_index()
    limiar_expansivel = spread.shift(1).expanding().median()
    resultado = pd.Series(pd.NA, index=spread.index, dtype="object")
    valido = spread.notna() & limiar_expansivel.notna()
    resultado[valido] = (spread[valido] >= limiar_expansivel[valido]).astype(bool)
    return resultado
