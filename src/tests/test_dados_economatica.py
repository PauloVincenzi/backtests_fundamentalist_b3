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

INICIO = "1996-01"  # 1º ano da elegibilidade do NEFIN (medida em 1995, o 1º ano inteiro do Real; nº191)
CAMINHO_NEFIN = data_io.DATA_DIR / "universo_investivel" / "elegibilidade_nefin.parquet"


@pytest.fixture(scope="module")
def uni():
    if universe.COLUNA_NEFIN not in data_io.colunas_base_final():
        pytest.skip("base final anterior à nº191 (sem o universo NEFIN): rode a Etapa D do universo e a consolidação")
    return universe.construir_universo(INICIO)


def test_universo_confere_com_a_elegibilidade_nefin_e_precos(uni):
    # caminho independente: a lista anual do NEFIN (Etapa D do notebook do universo) × os 12 meses do ano × as três
    # séries com preço em Cotações (nº191)
    e = pd.read_parquet(CAMINHO_NEFIN)
    e = e[e["ELEGIVEL_NEFIN"]].rename(columns={"TICKER_ECONOMATICA": "TICKER"})
    meses = pd.DataFrame({"MES": pd.period_range(INICIO, data_io.MES_FIM_JANELA, freq="M").astype(str)})
    meses["ANO"] = meses["MES"].str[:4].astype(int)
    esperado = e[["TICKER", "ANO"]].merge(meses, on="ANO")[["TICKER", "MES"]]
    cot = data_io.load_cotacoes([data_io.PRECO_BRUTO, data_io.PRECO_EX_DIVIDENDO, data_io.PRECO_AJUSTADO])
    tres = cot[(cot[data_io.PRECO_BRUTO] > 0) & (cot[data_io.PRECO_EX_DIVIDENDO] > 0) & (cot[data_io.PRECO_AJUSTADO] > 0)]
    esperado = esperado.merge(tres[["TICKER", "MES"]], on=["TICKER", "MES"]).groupby("MES").size()
    obtido = uni.painel.groupby("MES").size()
    pd.testing.assert_series_equal(obtido.reindex(esperado.index).fillna(0).astype(int), esperado.astype(int), check_names=False)


def test_elegibilidade_nefin_e_point_in_time():
    # a lista do ano t sai da medição de t−1, e todo ticker NEFIN está no universo de extração (nº191)
    e = pd.read_parquet(CAMINHO_NEFIN)
    assert (e["ANO_MEDICAO"] == e["ANO"] - 1).all()
    ok = e[e["ELEGIVEL_NEFIN"]]
    assert ((ok["PREGOES_ACIMA_LIMIAR"] > 0.8 * ok["PREGOES_JANELA"]) & (ok["LISTAGEM"] < pd.to_datetime((ok["ANO"] - 1).astype(str) + "-12-01"))).all()
    uf = pd.read_parquet(data_io.DATA_DIR / "universo_investivel" / "universo_final.parquet")
    assert set(ok["TICKER_ECONOMATICA"]) <= set(uf["TICKER_ECONOMATICA"])


def test_uma_classe_por_empresa_por_mes(uni):
    escolhidos = uni.painel[uni.painel["ESCOLHIDO"]]
    assert escolhidos.groupby(["MES", "ID_EMPRESA"]).size().max() == 1
    assert len(escolhidos) == uni.painel.groupby(["MES", "ID_EMPRESA"]).ngroups


def test_oraculo_do_p_l():
    o = valuation.conferir_pl_contra_economatica("1996-01")
    assert o["n"] > 30_000  # universo NEFIN (nº191): ~40 mil empresa-mês com P/L nos dois lados
    assert o["bruto"]["frac_1pct"] >= 0.75
    assert abs(o["bruto"]["mediana"] - 1.0) < 1e-3
    # a série bruta é a única internamente consistente com a quantidade da época
    assert o["bruto"]["frac_1pct"] > o["ex_dividendo"]["frac_1pct"] > o["ajustado"]["frac_1pct"]


def test_provento_convertido_bate_com_a_serie_ajustada(uni):
    m = portfolio.carregar_mercado(uni.tickers(apenas_escolhidos=False))
    razao = np.nan_to_num(portfolio.razao_base_ajustada(m), nan=0.0)
    # a série AJUSTADO reinveste o provento bruto (o caixa recebe o JCP líquido, nº188)
    div = m.provento_ex_bruto * razao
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
    assert len(res.cenarios) == 12
    chaves = {v.chave for v in res.simuladas()}
    assert chaves == {"P_L", "DIVIDEND_YIELD", estudo.CHAVE_REFERENCIA}
    assert not any(v.pendente for v in res.variantes)  # DCF e NAV fora do E/F/G (nº222)
    r = res.r("P_L", "M_carteira")
    assert r.n_sims == 1 and res.r(estudo.CHAVE_REFERENCIA, "M_carteira").n_sims == 5
    assert res.inicio_efetivo["Q_acao"] == "2019-03" and res.inicio_efetivo["M_acao"] == "2019-01"
    resumo = estudo.tabela_resumo(res)
    assert set(resumo.index.get_level_values(0)) == {c.nome for c in config.CENARIOS}
    assert np.isfinite(resumo.loc[("Q_carteira", "P/L"), "CAGR"])
    # nº189/nº190: 2019–2020 é a era da corretagem zero (Clear, 2018-09): o cenário com corretagem é igual ao bruto
    assert resumo.loc[("M_carteira_corretagem", "P/L"), "CAGR"] == pytest.approx(resumo.loc[("M_carteira", "P/L"), "CAGR"])
    assert res.r("P_L", "M_carteira_corretagem").ilustrativa.historico["corretagem_periodo"].sum() == 0
    estudo.exportar_resultados(res, tmp_path)
    cu = json.loads((tmp_path / "M_acao" / "config_usado.json").read_text(encoding="utf-8"))
    assert cu["frequencia"] == "M" and cu["tratamento_dividendo"] == "acao" and cu["cenario"] == "M_acao" and cu["custo"] == "bruto"
    cu = json.loads((tmp_path / "M_acao_corretagem" / "config_usado.json").read_text(encoding="utf-8"))
    assert cu["custo"] == "corretagem" and cu["cenario"] == "M_acao_corretagem"
    assert cu["versao_base_final"]["sha256_12_base_final"]
    assert (tmp_path / "resumo_cenarios.csv").exists() and (tmp_path / "Q_nenhum" / "equity_curve.parquet").exists()
    # nº192: as colunas novas da robustez, com o ajuste nas duas famílias
    rob = pd.read_csv(tmp_path / "robustez_vs_aleatorio.csv", index_col=[0, 1])
    for coluna in ("p bootstrap (bruto)", "p Romano-Wolf (cenário)", "p Romano-Wolf (global)", "p aleatorização", "IC95 inferior"):
        assert coluna in rob.columns
    assert (rob["p Romano-Wolf (global)"] >= rob["p bootstrap (bruto)"] - 1e-12).all()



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
    assert len(med) >= 15  # as units que entram no universo NEFIN (nº191)
    for t, v in med.items():
        assert round(v) == units.ACOES_POR_UNIT[t], (t, v)
