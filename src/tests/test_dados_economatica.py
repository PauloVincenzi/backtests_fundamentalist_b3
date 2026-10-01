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
