"""
Séries de mercado (CDI, Selic, IPCA, Ibovespa) lidas da extração da Economatica no lugar de `data/external/`
(decisão nº216). Os testes sintéticos rodam sempre; os de valor real precisam de `data/series_macro_economatica/`.
"""
import numpy as np
import pandas as pd
import pytest

from engine import benchmarks, data_io


def _longo(serie: str, datas, valores) -> pd.DataFrame:
    return pd.DataFrame({"serie": serie, "data": pd.DatetimeIndex(datas), "valor": np.asarray(valores, dtype=float)})


@pytest.fixture
def series_falsas(monkeypatch):
    def usar(df: pd.DataFrame) -> None:
        monkeypatch.setattr(data_io, "_series_macro", lambda: df)
    return usar


def test_taxa_diaria_do_indice_refaz_o_indice(series_falsas):
    # a taxa da data t leva o índice de t-1 a t: o benchmark mensal tem de ser a razão dos índices de fim de mês
    dias = pd.bdate_range("2019-12-02", "2020-03-31")
    indice = 1000 * np.cumprod(1 + np.linspace(0.0002, 0.0004, len(dias)))
    series_falsas(_longo("cdi_indice", dias, indice))
    taxa = data_io.load_cdi_diario()
    assert taxa.index[0] == dias[1] and len(taxa) == len(dias) - 1
    s = pd.Series(indice, index=dias)
    fim = s.groupby(s.index.to_period("M")).last()
    esperado = (fim / fim.shift(1) - 1).dropna()
    obtido = benchmarks.retorno_cdi("M").loc[["2020-01", "2020-02", "2020-03"]]
    np.testing.assert_allclose(obtido.to_numpy(), esperado.to_numpy(), rtol=0, atol=1e-12)


def test_ipca_corrige_as_trocas_de_moeda(series_falsas):
    # IPCAIBGE não encadeia ago/1993 (÷1.000) nem jul/1994 (÷2.750): sem a correção, a variação do mês sai ~1.000×
    meses = pd.period_range("1993-06", "1994-09", freq="M")
    var = np.full(len(meses), 0.30)
    indice = np.cumprod(1 + var)
    for mes, fator in data_io.QUEBRAS_MOEDA_IPCAIBGE.items():
        indice[meses.get_loc(pd.Period(mes, freq="M")):] *= fator
    series_falsas(_longo("ipca_indice", meses.to_timestamp(how="end").normalize(), indice))
    ipca = data_io.load_ipca_mensal()
    assert ipca.index[0] == pd.Timestamp("1993-07-01")
    np.testing.assert_allclose(ipca.to_numpy(), 30.0, atol=1e-9)


def test_ipca_trava_com_troca_de_moeda_nao_tratada(series_falsas):
    meses = pd.period_range("1989-11", "1990-04", freq="M")
    indice = np.array([1.0, 1.5, 2.0, 2000.0, 2600.0, 3000.0])
    series_falsas(_longo("ipca_indice", meses.to_timestamp(how="end").normalize(), indice))
    with pytest.raises(ValueError, match="troca de moeda"):
        data_io.load_ipca_mensal()


@pytest.mark.dados
def test_valores_reais_das_series_de_mercado():
    if not data_io.SERIES_MACRO_PATH.exists():
        pytest.skip("data/series_macro_economatica não existe neste ambiente")
    data_io._series_macro.cache_clear()
    ipca = data_io.load_ipca_mensal()
    assert abs(ipca[pd.Timestamp("1994-07-01")] - 6.84) < 0.005, "troca de moeda do Real"
    assert abs(ipca[pd.Timestamp("1993-08-01")] - 32.96) < 0.005, "troca de moeda do cruzeiro real"
    ibov = data_io.load_ibovespa_diario()
    assert abs(ibov[pd.Timestamp("2021-01-29")] - 115067.55) < 0.01, "o yfinance tinha 116.007 neste dia"
    cdi_2015 = (1 + benchmarks.retorno_cdi("M").loc["2015-01":"2015-12"]).prod() - 1
    assert abs(cdi_2015 - 0.1323) < 0.0005, cdi_2015
    for ret in (benchmarks.retorno_cdi("M"), benchmarks.retorno_selic("M"), benchmarks.retorno_ipca("M"),
                benchmarks.retorno_ibovespa("M")):
        assert ret.loc["1997-01":"2025-12"].notna().all() and len(ret.loc["1997-01":"2025-12"]) == 348


# ---------------------------------------------------------------------------
# Premissas de mercado e beta do Estudo H (nº215, nº224) — valores reais
# ---------------------------------------------------------------------------


@pytest.mark.dados
def test_premissas_de_mercado_point_in_time():
    p = data_io.load_premissas_mercado()
    janela = p.loc["1997-01":"2025-12"]
    assert janela["juro_real_10a"].notna().all()
    # a origem do juro real muda nas datas da nº215: Selic − IPCA 12m, Selic − Focus (2001-12), NTN-B (2004-01)
    assert p.loc["2001-11", "origem_juro_real"] == "Selic - IPCA 12m divulgado"
    assert p.loc["2001-12", "origem_juro_real"] == "Selic - Focus BCB"
    assert (p.loc["2004-01":"2025-12", "origem_juro_real"] == "NTN-B").all()
    # g de longo prazo: 0 antes do Focus, teto de 3%, e a pesquisa já publicada na decisão
    assert (p.loc[:"1999-06", "g_longo_prazo"] == 0).all()
    assert (janela["g_longo_prazo"] <= 0.03 + 1e-12).all()
    com_focus = janela.dropna(subset=["g_data_validade"])
    assert (pd.to_datetime(com_focus["g_data_validade"]) <= pd.to_datetime(com_focus["data_decisao"])).all()
    # o IPCA de referência é sempre de um mês anterior ao da decisão (divulgado no dia 15 do mês seguinte)
    assert (janela["ipca_mes_ref_divulgado"].astype(str) < janela.index.to_series()).all()


@pytest.mark.dados
def test_beta_mensal_um_valor_por_ticker_e_mes():
    b = data_io.load_beta_mensal()
    assert list(b.columns) == ["TICKER", "MES", "BETA"]
    assert not b.duplicated(["TICKER", "MES"]).any()
    assert b["MES"].str.match(r"^\d{4}-\d{2}$").all()
    assert b["BETA"].between(-5, 5).mean() > 0.99
