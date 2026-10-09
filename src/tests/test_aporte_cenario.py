"""
O aporte anual como dimensão de cenário e as réguas investíveis (nº219), com respostas calculadas à mão.
"""
import numpy as np
import pandas as pd
import pytest

from engine import benchmarks, config, custos, metrics


def test_nome_do_cenario_com_aporte_ida_e_volta():
    assert config.nome_cenario("Q", "carteira", "corretagem", 12000.0) == "Q_carteira_corretagem_a12000"
    # o aporte dos config.yaml mantém o nome de sempre (compatibilidade com results/ e a interface)
    assert config.nome_cenario("Q", "carteira", "corretagem", 4000.0) == "Q_carteira_corretagem"
    assert config.nome_cenario("M", "nenhum") == "M_nenhum"
    for nome in ("Q_carteira", "M_acao_corretagem", "Q_nenhum_corretagem_a60000", "M_carteira_corretagem_a36000"):
        assert config.ler_cenario(nome).nome == nome
    assert config.ler_cenario("Q_carteira_corretagem_a12000") == config.Cenario("Q", "carteira", "corretagem", 12000.0)
    with pytest.raises(ValueError):
        config.ler_cenario("Q_carteira_qualquer_a12000")


def test_grade_de_aporte_so_multiplica_o_cenario_com_corretagem():
    grade = config.cenarios_da_grade()
    assert len(grade) == 12 + 3 * 6
    assert all(c.custo == "corretagem" for c in grade[12:]) and {c.aporte for c in grade[12:]} == {12000.0, 36000.0, 60000.0}
    assert config.CENARIO_PRINCIPAL == "Q_carteira_corretagem_a12000" and config.CENARIO_PRINCIPAL in {c.nome for c in grade}
    cfg = config.ConfigBacktest(estudo="F", n=10, aporte_anual=4000.0, seed_base=1, n_sims=1, periodo_inicio="1997-01",
                                periodo_fim="2025-12")
    c = cfg.com_cenario(*config.ler_cenario("Q_carteira_corretagem_a12000"))
    assert c.aporte_anual == 12000.0 and c.aporte_por_rodada == 3000.0 and c.cenario == "Q_carteira_corretagem_a12000"


def test_custo_das_alternativas_por_periodo():
    cdi, ibov = custos.CDI_INVESTIVEL, custos.IBOVESPA_INVESTIVEL
    taxas = {p: cdi.taxa_anual(p) for p in ("1997-01", "2001-12", "2002-01", "2008-11", "2008-12", "2009-01", "2018-12",
                                            "2019-01", "2021-12", "2022-01", "2025-12")}
    assert taxas == {"1997-01": 0.03, "2001-12": 0.03, "2002-01": 0.005, "2008-11": 0.005, "2008-12": 0.004, "2009-01": 0.003,
                     "2018-12": 0.003, "2019-01": 0.0025, "2021-12": 0.0025, "2022-01": 0.002, "2025-12": 0.002}
    assert cdi.saldo_isento("2020-07") == 0.0 and cdi.saldo_isento("2020-08") == 10000.0 and not cdi.paga_ordem("2025-12")
    assert ibov.taxa_anual("2008-11") == 0.015 and not ibov.paga_ordem("2008-11")
    assert ibov.taxa_anual("2008-12") == 0.0054 and ibov.paga_ordem("2008-12")
    assert ibov.taxa_anual("2019-06") == 0.0054 and ibov.taxa_anual("2019-07") == 0.003
    assert ibov.taxa_anual("2021-08") == 0.003 and ibov.taxa_anual("2021-09") == 0.001


def test_regua_investivel_calculada_a_mao():
    # 4 meses, retorno 1% ao mês, aporte de 1.000 no 1º e no 3º mês, carregamento de 1,2% a.a. (0,1% ao mês)
    alt = custos.CustoAlternativa("teste", carregamento=(("9999-12", 0.012),))
    per = ["2005-01", "2005-02", "2005-03", "2005-04"]
    r = pd.Series(0.01, index=per)
    aportes = pd.Series([1000.0, 0.0, 1000.0, 0.0], index=per)
    h = benchmarks.valor_investivel(r, aportes, alt)
    v1 = 1000.0
    v2 = v1 * 1.01 - 0.001 * v1
    v3 = v2 * 1.01 - 0.001 * v2 + 1000.0
    v4 = v3 * 1.01 - 0.001 * v3
    assert h["valor_carteira"].tolist() == pytest.approx([v1, v2, v3, v4])
    # a quota cai o carregamento: (1 + r) − taxa/12 por mês, a partir do mês seguinte ao 1º aporte
    assert metrics.indice_quota(h).tolist() == pytest.approx([1.0] + list(np.cumprod([1.009] * 3)))


def test_regua_investivel_com_isencao_e_corretagem_do_etf():
    alt = custos.CustoAlternativa("teste", carregamento=(("9999-12", 0.012),), isencao=(("2005-02", 600.0),), ordem_desde="2005-01")
    corretagem = custos.Corretagem(regimes=(custos.Regime("9999-12", custos.taxa_fixa(10.0)),), iss=0.0)
    per = ["2005-01", "2005-02"]
    h = benchmarks.valor_investivel(pd.Series(0.0, index=per), pd.Series([1000.0, 1000.0], index=per), alt, corretagem)
    # 1º mês: a ordem do ETF paga 10 (custo do mês: sai do valor antes do aporte); 2º mês: carregamento sobre 990 − 600 (o saldo já pagou a ordem)
    assert h["corretagem_periodo"].tolist() == pytest.approx([10.0, 10.0])
    assert h["carregamento_periodo"].tolist() == pytest.approx([0.0, 0.001 * 390.0])
    assert h["valor_carteira"].tolist() == pytest.approx([990.0, 990.0 - 0.39 - 10.0 + 1000.0])


def test_cdi_investivel_rende_menos_que_o_cdi_pelo_custo():
    # o mesmo retorno de 1% ao mês, 1997 (fundo DI, 3% a.a.) e 2005 (Tesouro Selic, 0,5% a.a.)
    for inicio, taxa in (("1997-01", 0.03), ("2005-01", 0.005)):
        per = list(pd.period_range(inicio, periods=13, freq="M").astype(str))
        aportes = pd.Series([1000.0] + [0.0] * 12, index=per)
        h = benchmarks.valor_investivel(pd.Series(0.01, index=per), aportes, custos.CDI_INVESTIVEL)
        q = metrics.indice_quota(h)
        assert q.iloc[-1] == pytest.approx((1.01 - taxa / 12) ** 12)
