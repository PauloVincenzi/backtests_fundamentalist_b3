"""
Conferências da camada de dados contra a base real (portão da camada 2,
decisão nº167). Precisam de `data/` (não versionado): pulam se faltar.
"""
import numpy as np
import pandas as pd
import pytest

from engine import data_io, portfolio, universe, valuation

pytestmark = pytest.mark.dados

if not data_io.BASE_FINAL_PATH.exists():
    pytest.skip("data/base_final não existe neste ambiente", allow_module_level=True)

INICIO = "1995-01"


@pytest.fixture(scope="module")
def uni():
    return universe.construir_universo(INICIO)


def test_universo_confere_com_universo_final_e_precos(uni):
    # caminho independente: universo mensal da B3 (universo_final) x as três séries com preço em Cotações
    uf = pd.read_parquet(data_io.DATA_DIR / "universo_investivel" / "universo_final.parquet")
    uf = uf[uf["GRANULARIDADE"] == "mes"].rename(columns={"TICKER_ECONOMATICA": "TICKER", "PERIODO": "MES"})
    uf["MES"] = uf["MES"].astype(str)
    uf = uf[(uf["MES"] >= INICIO) & (uf["MES"] <= data_io.MES_FIM_JANELA)][["TICKER", "MES"]].drop_duplicates()
    cot = data_io.load_cotacoes([data_io.PRECO_BRUTO, data_io.PRECO_EX_DIVIDENDO, data_io.PRECO_AJUSTADO])
    tres = cot[(cot[data_io.PRECO_BRUTO] > 0) & (cot[data_io.PRECO_EX_DIVIDENDO] > 0) & (cot[data_io.PRECO_AJUSTADO] > 0)]
    esperado = uf.merge(tres[["TICKER", "MES"]], on=["TICKER", "MES"]).groupby("MES").size()
    obtido = uni.painel.groupby("MES").size()
    pd.testing.assert_series_equal(obtido.reindex(esperado.index).fillna(0).astype(int), esperado.astype(int), check_names=False)


def test_uma_classe_por_empresa_por_mes(uni):
    escolhidos = uni.painel[uni.painel["ESCOLHIDO"]]
    assert escolhidos.groupby(["MES", "ID_EMPRESA"]).size().max() == 1
    assert len(escolhidos) == uni.painel.groupby(["MES", "ID_EMPRESA"]).ngroups


def test_oraculo_do_p_l():
    o = valuation.conferir_pl_contra_economatica("1996-01")
    assert o["n"] > 100_000
    assert o["bruto"]["frac_1pct"] >= 0.75
    assert abs(o["bruto"]["mediana"] - 1.0) < 1e-3
    # a série bruta é a única internamente consistente com a quantidade da época
    assert o["bruto"]["frac_1pct"] > o["ex_dividendo"]["frac_1pct"] > o["ajustado"]["frac_1pct"]


def test_provento_convertido_bate_com_a_serie_ajustada(uni):
    m = portfolio.carregar_mercado(uni.tickers(apenas_escolhidos=False))
    razao = np.nan_to_num(portfolio.razao_base_ajustada(m), nan=0.0)
    div = m.provento_ex * razao
    t0 = m.meses.index("1997-01")
    with np.errstate(all="ignore"):
        r_ex = m.ex_dividendo[t0 + 1:] / m.ex_dividendo[t0:-1]
        r_aj = m.ajustado[t0 + 1:] / m.ajustado[t0:-1]
        d = div[t0 + 1:] / m.ex_dividendo[t0:-1]
    ok = np.isfinite(r_ex) & np.isfinite(r_aj) & (div[t0 + 1:] > 0) & np.isfinite(d)
    erro = r_aj[ok] / (r_ex[ok] + d[ok]) - 1
    assert ok.sum() > 10_000
    assert np.mean(np.abs(erro) < 0.01) >= 0.85
    assert abs(np.median(erro)) < 1e-3


def test_runner_matriz_de_cenarios_e_exportacao(tmp_path):
    import json

    from engine import config, estudo

    cfg = config.ConfigBacktest(estudo="E", n=5, aporte_anual=4000.0, seed_base=1, n_sims=5,
                                periodo_inicio="2019-01", periodo_fim="2020-12",
                                extra={"tipo": "ranking", "metricas": ["P_L", "DIVIDEND_YIELD"]})
    res = estudo.rodar_estudo(cfg)
    assert len(res.cenarios) == 6
    chaves = {v.chave for v in res.simuladas()}
    assert chaves == {"P_L", "DIVIDEND_YIELD", estudo.CHAVE_REFERENCIA}
    assert {v.chave for v in res.variantes if v.pendente} == {"DCF", "NAV"}
    r = res.r("P_L", "M_carteira")
    assert r.n_sims == 1 and res.r(estudo.CHAVE_REFERENCIA, "M_carteira").n_sims == 5
    assert res.inicio_efetivo["Q_acao"] == "2019-03" and res.inicio_efetivo["M_acao"] == "2019-01"
    resumo = estudo.tabela_resumo(res)
    assert set(resumo.index.get_level_values(0)) == {f"{f}_{t}" for f, t in config.CENARIOS}
    assert np.isfinite(resumo.loc[("Q_carteira", "P/L"), "CAGR"])
    estudo.exportar_resultados(res, tmp_path)
    cu = json.loads((tmp_path / "M_acao" / "config_usado.json").read_text(encoding="utf-8"))
    assert cu["frequencia"] == "M" and cu["tratamento_dividendo"] == "acao" and cu["cenario"] == "M_acao"
    assert cu["versao_base_final"]["sha256_12_base_final"]
    assert (tmp_path / "resumo_cenarios.csv").exists() and (tmp_path / "Q_nenhum" / "equity_curve.parquet").exists()



def test_acoes_por_unit_confere_com_o_pe_da_economatica():
    # nº176: o k de cada unit é a razão (P/L do motor sem dividir por k) ÷ P/E da Economatica, balanço alinhado pela data
    from engine import units

    base = data_io.load_base_final([valuation.COL_QTD, "CONF__IMERC__P/E"], inicio="1997-01")
    base["DATA"] = pd.PeriodIndex(base["MES"], freq="M").to_timestamp("M").astype("datetime64[ns]")
    cot = data_io.load_cotacoes([data_io.PRECO_BRUTO])
    cot["DATA"] = pd.PeriodIndex(cot["MES"], freq="M").to_timestamp("M").astype("datetime64[ns]")
    x = base.rename(columns={"TICKER_ECONOMATICA": "TICKER"}).merge(cot.drop(columns="MES"), on=["TICKER", "DATA"])
    x = x[x["TICKER"].isin(list(units.ACOES_POR_UNIT))]
    dem = data_io.load_demonstrativos(["Net Income__12m"]).dropna(subset=["DATA_BALANCO"])
    dem["DATA_BALANCO"] = pd.to_datetime(dem["DATA_BALANCO"]).astype("datetime64[ns]")
    x = pd.merge_asof(x.sort_values("DATA"), dem.sort_values("DATA_BALANCO")[["TICKER", "DATA_BALANCO", "Net Income__12m"]],
                      left_on="DATA", right_on="DATA_BALANCO", by="TICKER", direction="backward")
    r = x[data_io.PRECO_BRUTO] * x[valuation.COL_QTD] / x["Net Income__12m"] / x["CONF__IMERC__P/E"]
    med = r[np.isfinite(r) & (r > 0)].groupby(x["TICKER"]).median()
    assert len(med) >= 25
    for t, v in med.items():
        assert round(v) == units.ACOES_POR_UNIT[t], (t, v)
