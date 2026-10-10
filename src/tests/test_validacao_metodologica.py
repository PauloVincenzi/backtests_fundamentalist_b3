"""
Regressões da validação metodológica (decisão nº176): cada bug confirmado e
corrigido tem um teste que falharia sem a correção.
"""
import dataclasses

import numpy as np
import pandas as pd
import pytest

from engine import config, estudo, metrics, portfolio, units, valuation
from sintetico import dados, selecionar_primeiros


def _df(**colunas):
    n = len(next(iter(colunas.values())))
    base = {c: [np.nan] * n for c in (valuation.COL_LUCRO, valuation.COL_LUCRO_TOTAL, valuation.COL_PL, valuation.COL_PL_TOTAL)}
    base.update(colunas)
    return pd.DataFrame(base)


def test_p_l_usa_o_consolidado_so_quando_o_lucro_dos_controladores_falta():
    df = _df(VALOR_MERCADO=[100.0, 100.0, 100.0],
             **{valuation.COL_LUCRO: [-5.0, np.nan, 200.0], valuation.COL_LUCRO_TOTAL: [10.0, 10.0, 300.0]})
    v = valuation.calcular_p_l(df)["valor"]
    assert v[0] == pytest.approx(-0.05)  # prejuízo para o controlador: E/P negativo (nº179), nunca o consolidado positivo
    assert v[1] == pytest.approx(0.1)  # controladores faltam: consolidado
    assert np.isnan(v[2])  # E/P 2 (P/L 0,5 < piso): fora, sem porta lateral pelo consolidado (3)


def test_p_vpa_usa_o_pl_total_so_quando_o_pl_dos_controladores_falta():
    df = _df(VALOR_MERCADO=[100.0, 100.0], **{valuation.COL_PL: [-50.0, np.nan], valuation.COL_PL_TOTAL: [400.0, 400.0]})
    v = valuation.calcular_p_vpa(df)["valor"]
    assert np.isnan(v[0]) and v[1] == pytest.approx(4.0)  # VPA/P (nº179)


def test_peg_exige_que_o_balanco_do_ano_anterior_ja_fosse_publico():
    dem = pd.DataFrame({"TICKER": ["V", "V"], "DATA_BALANCO": ["2013-06-30", "2014-06-30"],
                        "Net Income__12m": [100.0, 120.0], "DATA_DISPONIVEL": ["2014-12-23", "2014-08-01"]})
    la = valuation.lucro_um_ano_antes(dem)
    linha = la[la["DATA_BALANCO"] == pd.Timestamp("2014-06-30")].iloc[0]
    assert linha["LUCRO_12M_ANO_ANTERIOR"] == 100.0 and str(linha["DISPONIVEL_ANO_ANTERIOR"]) == "2014-12-23"
    base = pd.DataFrame({"TICKER_ECONOMATICA": ["V", "V"], "MES": ["2014-09", "2015-01"],
                         "DATA_DECISAO": ["2014-09-30", "2015-01-30"],
                         valuation.COL_PRECO_BRUTO: [10.0, 10.0], valuation.COL_QTD: [100.0, 100.0],
                         valuation.COL_DIVIDA_LIQUIDA: [0.0, 0.0], valuation.COL_DATA_BALANCO: ["2014-06-30", "2014-06-30"]})
    dy = pd.DataFrame({"MES": ["2014-09", "2015-01"], "TICKER": ["V", "V"], "DY_12M": [0.0, 0.0]})
    ins = valuation.preparar_insumos(base, dy, la)
    # setembro/2014: o balanço de 2013-06 só ficou público em dezembro -- não pode ser usado; janeiro/2015 já pode
    assert np.isnan(ins.loc[("2014-09", "V"), "LUCRO_12M_ANO_ANTERIOR"])
    assert ins.loc[("2015-01", "V"), "LUCRO_12M_ANO_ANTERIOR"] == 100.0


def test_valor_de_mercado_da_unit_divide_pelo_numero_de_acoes():
    assert units.acoes_por_ticker(["TAEE11", "TAEE3", "BBTG11"]).tolist()[:2] == [3.0, 1.0]
    assert np.isnan(units.acoes_por_ticker(["BBTG11"])[0])
    base = pd.DataFrame({"TICKER_ECONOMATICA": ["TAEE11", "TAEE3"], "MES": ["2020-01", "2020-01"],
                         valuation.COL_PRECO_BRUTO: [30.0, 10.0], valuation.COL_QTD: [1000.0, 1000.0],
                         valuation.COL_DIVIDA_LIQUIDA: [0.0, 0.0], valuation.COL_DATA_BALANCO: ["2019-12-31", "2019-12-31"]})
    dy = pd.DataFrame({"MES": ["2020-01"] * 2, "TICKER": ["TAEE11", "TAEE3"], "DY_12M": [0.0, 0.0]})
    la = pd.DataFrame({"TICKER": ["TAEE11"], "DATA_BALANCO": pd.to_datetime(["2018-12-31"]), "LUCRO_12M_ANO_ANTERIOR": [1.0]})
    ins = valuation.preparar_insumos(base, dy, la)
    # unit a 30 = 3 ações a 10: o valor da empresa é o mesmo pelas duas classes
    assert ins.loc[("2020-01", "TAEE11"), "VALOR_MERCADO"] == pytest.approx(ins.loc[("2020-01", "TAEE3"), "VALOR_MERCADO"])


def test_provento_com_evento_estrutural_no_mes_fica_com_o_texto():
    # RSID3 2008-03: desdobramento 1:2 e dividendo de 0,20 no mesmo mês; o preço de fevereiro (38,85) é pré-desdobramento
    prov = pd.DataFrame({"MES": ["2008-03"], "TICKER": ["R"], "VALOR_RS_POR_ACAO": [0.20], "FATOR_AJUSTE": [0.989071]})
    bruto = pd.DataFrame({"R": [38.85, 19.0]}, index=["2008-02", "2008-03"])
    sem, aud_sem = portfolio.valor_provento_conferido(prov, bruto)
    com, aud_com = portfolio.valor_provento_conferido(prov, bruto, np.array([True]))
    assert sem.iloc[0] == pytest.approx((1 - 0.989071) * 38.85)  # o portão trocaria pelo implícito na base errada
    assert com.iloc[0] == pytest.approx(0.20) and aud_com["nao_conferidos_por_evento_estrutural"] == 1


def test_ticker_sem_preco_positivo_nao_e_comprado():
    preco = np.array([[0.0, 10.0], [0.0, 11.0]])
    d = dados(preco)
    r = portfolio.simular_carteira(d, np.ones((2, 2), bool), selecionar_primeiros, n=1, m=100.0, seed=0)
    # o 1º ticker (preço 0) não é sorteável; o aporte vai inteiro para o 2º e não some
    assert r.historico["valor_carteira"].iloc[0] == pytest.approx(100.0)
    assert r.selecionados_por_periodo[d.periodos[0]] == [d.tickers[1]]


def test_blocos_de_12_meses_tem_12_retornos():
    quota = pd.Series(np.cumprod([1.0] + [1.01] * 24), index=[f"P{i}" for i in range(25)])
    b = estudo.blocos_12m(quota)
    assert len(b) == 2 and b["retorno_periodo"].tolist() == pytest.approx([1.01 ** 12 - 1, 1.01 ** 12 - 1])


def test_rodar_estudo_recusa_cfg_diferente_do_contexto():
    cfg = config.ConfigBacktest(estudo="A", n=10, aporte_anual=4000.0, seed_base=1, n_sims=5,
                                periodo_inicio="2020-01", periodo_fim="2020-12", extra={"tipo": "aleatorio"})
    ctx = estudo.Contexto(cfg=cfg, universo=None, mercado=None, periodos=[], inicio_metricas="2020-01")
    with pytest.raises(ValueError, match="cfg diferente"):
        estudo.rodar_estudo(dataclasses.replace(cfg, aporte_anual=8000.0), contexto=ctx)


def test_valor_do_benchmark_com_aporte_bate_com_carteira_em_caixa():
    # o aporte de t entra no fechamento e rende a partir de t+1, como o caixa da carteira (nº176)
    cdi = pd.Series({"P0": 0.01, "P1": 0.01, "P2": 0.01})
    v = metrics.valor_com_aportes(cdi, 0.0, ["P0", "P1", "P2"], aportes=pd.Series({"P0": 100.0, "P1": 0.0, "P2": 100.0}))
    assert v.tolist() == pytest.approx([100.0, 101.0, 102.01 + 100.0])


@pytest.mark.parametrize("pasta", ["E_ranking_valuation", "F_rotacao_valuation", "G_rotacao_venda_lenta"])
def test_e_f_g_sem_dcf_nem_nav(pasta):
    # nº222: DCF e NAV saem da lista do E, do F e do G (o DCF está no H; o NAV não tem dado); as 8 métricas não mudam
    from pathlib import Path

    cfg = config.ConfigBacktest.carregar_yaml(Path(__file__).resolve().parents[2] / "cases" / pasta / "config.yaml")
    variantes = estudo.variantes_do_estudo(cfg)
    chaves = {v.chave for v in variantes}
    assert not chaves & {"DCF", "NAV"}
    assert not any(v.pendente for v in variantes)
    assert set(valuation.METRICAS_COMPUTAVEIS) <= chaves
