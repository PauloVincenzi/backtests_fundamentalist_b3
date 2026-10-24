"""
`data_io._mes_texto`: o "AAAA-MM" pelo numpy é, texto a texto, o de `.dt.strftime("%Y-%m")` (a aceleração da Etapa 4
do K não muda nenhum mês) — em datas sintéticas com NaT e texto, e nas colunas de data das cotações e do β.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from engine import data_io


def _referencia(datas: pd.Series) -> pd.Series:
    return pd.to_datetime(datas).dt.strftime("%Y-%m")


@pytest.mark.parametrize("datas", [
    pd.Series([pd.Timestamp("2001-01-31"), pd.NaT, pd.Timestamp("1999-12-01"), pd.Timestamp("2025-12-31 23:59")]),
    pd.Series(["2001-01-31", "2002-02-28"], index=[5, 9], name="DATA"),
    pd.Series(pd.to_datetime(["1986-03-31", "2000-02-29"]).astype("datetime64[us]")),
    pd.Series(pd.to_datetime([], format="%Y-%m-%d")),
])
def test_mes_texto_igual_ao_strftime(datas):
    a, b = data_io._mes_texto(datas), _referencia(datas)
    assert a.equals(b) and a.index.equals(b.index) and a.name == b.name and a.dtype == b.dtype
    assert a.isna().tolist() == pd.to_datetime(datas).isna().tolist()


@pytest.mark.dados
@pytest.mark.parametrize("caminho, coluna", [("COTACOES_PATH", "DATA"), ("BETA_MENSAL_PATH", "data")])
def test_mes_texto_igual_ao_strftime_no_dado(caminho, coluna):
    p = getattr(data_io, caminho)
    if not p.exists():
        pytest.skip("data/ não existe neste ambiente")
    s = pd.read_parquet(p, columns=[coluna])[coluna]
    a, b = data_io._mes_texto(s), _referencia(s)
    assert a.equals(b) and np.array_equal(a.to_numpy(), b.to_numpy())
