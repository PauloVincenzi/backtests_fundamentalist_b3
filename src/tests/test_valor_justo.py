"""
Valor justo do Estudo H (nº224): cada fórmula contra um caso de livro-texto calculado à mão, a estatística de cada
cenário e a matriz de aplicabilidade sobre insumos sintéticos (sem `data/`).
"""
import numpy as np
import pytest

from engine import valor_justo as vj


def test_lucro_residual_ohlson():
    # PL 100, lucro anormal 10, ke 10%, ω 0,62: V = 100 + 0,62/(1,10 − 0,62)·10 = 100 + 12,9167
    assert vj.valor_lucro_residual(100.0, 10.0, 0.10, 0.62) == pytest.approx(112.916667, rel=1e-6)
    # ω = 0: o valor é o patrimônio; lucro anormal negativo dá V < PL
    assert vj.valor_lucro_residual(100.0, 10.0, 0.10, 0.0) == pytest.approx(100.0)
    assert vj.valor_lucro_residual(100.0, -10.0, 0.10, 0.62) < 100.0


def test_gordon():
    # D 5, ke 10%, g 2%: 5·1,02/0,08 = 63,75
    assert vj.valor_gordon(np.array(5.0), np.array(0.10), np.array(0.02)) == pytest.approx(63.75)
    assert np.isnan(vj.valor_gordon(np.array(5.0), np.array(0.03), np.array(0.03)))


def test_bazin_e_graham():
    assert vj.valor_bazin(3.0) == pytest.approx(50.0)
    # √(22,5 × 4 × 25) = √2.250 = 47,4342
    assert vj.valor_graham(np.array(4.0), np.array(25.0)) == pytest.approx(47.434165, rel=1e-6)
    assert np.isnan(vj.valor_graham(np.array(-1.0), np.array(25.0)))


def test_wacc_com_pesos_contabeis():
    # 0,12·0,6 + 0,08·0,66·0,4 = 0,072 + 0,02112
    assert vj.wacc(0.12, 0.08, 0.34, 60.0, 40.0) == pytest.approx(0.09312)


def test_epv():
    # EBIT 100, t 34%: NOPAT 66; WACC 10%: 660
    assert vj.valor_firma_epv(np.array(66.0), np.array(0.10)) == pytest.approx(660.0)


def test_dcf_crescer_com_retorno_igual_ao_custo_nao_cria_valor():
    # Koller et al.: com RONIC = WACC o tempo todo, o valor é NOPAT₁/WACC, qualquer que seja o crescimento
    v = vj.valor_firma_dcf(np.array(66.0), np.array(0.08), np.array(0.02), np.array(0.10), np.array(0.10), 10)
    assert v == pytest.approx(660.0, rel=1e-12)


def test_dcf_sem_crescimento_e_o_epv():
    v = vj.valor_firma_dcf(np.array(66.0), np.array(0.0), np.array(0.0), np.array(0.25), np.array(0.10), 10)
    assert v == pytest.approx(660.0, rel=1e-12)


def test_dcf_dois_anos_a_mao():
    # horizonte 2, convergência 2, NOPAT₁ 100, g₁ 10%, g_LP 0%, RONIC₀ 20%, WACC 10%
    # t=1: g = 10% + (0 − 10%)·1/2 = 5%; RONIC = 20% + (10% − 20%)·1/2 = 15%; FCF = 100·(1 − 5/15) = 66,667
    # t=2: NOPAT = 105; g = 0; RONIC = 10%; FCF = 105
    # terminal = NOPAT₃/WACC = 105/0,10 = 1.050
    esperado = 66.666667 / 1.10 + 105.0 / 1.10 ** 2 + 1050.0 / 1.10 ** 2
    v = vj.valor_firma_dcf(np.array(100.0), np.array(0.10), np.array(0.0), np.array(0.20), np.array(0.10), 2, horizonte=2)
    assert v == pytest.approx(esperado, rel=1e-7)


def test_crescer_com_retorno_abaixo_do_custo_destroi_valor():
    com = vj.valor_firma_dcf(np.array(100.0), np.array(0.08), np.array(0.02), np.array(0.06), np.array(0.10), 10)
    sem = vj.valor_firma_epv(np.array(100.0), np.array(0.10))
    assert com < sem


def test_estatisticas_dos_cenarios():
    x = np.array([[1.0, 2.0, 3.0, 4.0, 5.0], [np.nan, 5.0, 1.0, 3.0, np.nan]])
    np.testing.assert_allclose(vj.estatistica(x, "media"), [3.0, 3.0])
    np.testing.assert_allclose(vj.estatistica(x, "p25"), [2.0, 2.0])
    np.testing.assert_allclose(vj.estatistica(x, "segundo_maior"), [4.0, 3.0])
    np.testing.assert_allclose(vj.estatistica(x, "minimo"), [1.0, 1.0])


def test_g_de_longo_prazo_por_cenario():
    g = np.array([0.02, 0.028])
    np.testing.assert_allclose(vj.g_do_cenario(g, vj.CENARIOS["conservador"]), [0.0, 0.0])
    np.testing.assert_allclose(vj.g_do_cenario(g, vj.CENARIOS["base"]), g)
    np.testing.assert_allclose(vj.g_do_cenario(g, vj.CENARIOS["otimista"]), [0.025, 0.03])  # teto de 3%


def test_cenarios_congelados_na_224():
    c, b, o = (vj.CENARIOS[k] for k in vj.CENARIOS_VJ)
    assert (c.premio, b.premio, o.premio) == (0.06, 0.05, 0.04)
    assert (c.omega, b.omega, o.omega) == (0.42, 0.62, 0.82)
    assert (c.convergencia, b.convergencia, o.convergencia) == (5, 10, 15)
    assert (c.estatistica, b.estatistica, o.estatistica) == ("p25", "media", "segundo_maior")
    assert (c.dividendo, b.dividendo, o.dividendo) == ("minimo", "media", "media")
    assert vj.TETO_MARGEM == 0.90 and vj.MINIMO_ANOS == 3 and vj.JANELA_ANOS == 5


def test_cagr_e_ultimo_valido_na_janela():
    v = np.array([[100.0, np.nan, 121.0, np.nan, np.nan], [np.nan, np.nan, np.nan, 5.0, 6.0]])
    np.testing.assert_allclose(vj._ultimo_valido(v), [121.0, 6.0])
    g = vj._cagr_janela(np.array([[100.0, 110.0, 121.0, np.nan, np.nan]]))
    np.testing.assert_allclose(g, [0.10])
    assert np.isnan(vj._cagr_janela(np.array([[np.nan, np.nan, np.nan, 5.0, 6.0]]))[0])  # menos de 3 exercícios


# ---------------------------------------------------------------------------
# calcular(): a matriz de aplicabilidade sobre insumos sintéticos (1 mês)
# ---------------------------------------------------------------------------

def _insumos(K, **mudar):
    """5 exercícios iguais, sem inflação (F = 1, π = 0); empresa industrial pagadora, lucro e PL positivos."""
    T, A = 1, 5
    um = np.ones((T, K, A))
    janela = {
        "LL": 10.0 * um, "PL": 100.0 * um, "EBIT": 20.0 * um, "REC": 200.0 * um, "IR": 3.4 * um, "LAIR": 10.0 * um,
        "DFIN": 4.0 * um, "MI": 0.0 * um, "DB": 50.0 * um, "DL": 30.0 * um,
        "PL_ANT": 100.0 * um, "DB_ANT": 50.0 * um, "DL_ANT": 30.0 * um, "MI_ANT": 0.0 * um,
        "F": um.copy(), "F_ANT": um.copy(), "PI": 0.0 * um, "N_ANOS": np.full((T, K), A),
    }
    for c in ("LL", "PL", "EBIT", "REC", "MI", "DB", "DL"):
        janela[c + "_R"] = janela[c].copy()
    janela.update(mudar.pop("janela", {}))
    base = dict(
        periodos=["2020-12"], tickers=[f"T{k}" for k in range(K)], preco=np.full((T, K), 5.0), q=np.full((T, K), 10.0),
        juro_real=np.array([0.05]), g_focus=np.array([0.02]), janela=janela,
        vigente={"PL": np.full((T, K), 100.0), "MI": np.zeros((T, K)), "DB": np.full((T, K), 50.0), "DL": np.full((T, K), 30.0)},
        formato=np.full((T, K), "Ind&ComBr", dtype=object), holding=np.zeros(K, dtype=bool),
        dividendo_liquido=np.full((T, K, 5), 0.5), dividendo_bruto=np.full((T, K, 5), 0.55), beta=np.full((T, K), 1.3),
    )
    base.update(mudar)
    return vj.Insumos(**base)


def test_lucro_residual_no_calcular_bate_com_a_formula():
    ins = _insumos(1)
    v = vj.calcular(ins, metodos=("LR",))
    # base: ke = 5% + 5% = 10%; xᵃ = 10 − 0,10·100 = 0 → V = PL/Q = 10
    assert v.valores["LR"]["base"][0, 0] == pytest.approx(10.0)
    # conservador: ke 11%, xᵃ = −1, ω 0,42: V = (100 + 0,42/(1,11 − 0,42)·(−1))/10
    assert v.valores["LR"]["conservador"][0, 0] == pytest.approx((100 - 0.42 / 0.69) / 10)


def test_lucro_residual_usa_o_custo_nominal_do_ano():
    # com inflação de 10% no ano, o custo nominal do PL de abertura é (1 + 10%)(1 + 10%) − 1 = 21%
    ins = _insumos(1, janela={"PI": np.full((1, 1, 5), 0.10)})
    v = vj.calcular(ins, metodos=("LR",))
    xa = 10 - 0.21 * 100
    assert v.valores["LR"]["base"][0, 0] == pytest.approx((100 + 0.62 / (1.10 - 0.62) * xa) / 10)


def test_gordon_e_bazin_no_calcular():
    v = vj.calcular(_insumos(1), metodos=("GORDON", "BAZIN"))
    assert v.valores["GORDON"]["base"][0, 0] == pytest.approx(0.5 * 1.02 / (0.10 - 0.02))
    assert v.valores["GORDON"]["conservador"][0, 0] == pytest.approx(0.5 / 0.11)  # g = 0, prêmio 6%
    assert v.valores["BAZIN"]["base"][0, 0] == pytest.approx(0.55 / 0.06)
    assert v.valores["BAZIN"]["conservador"][0, 0] == v.valores["BAZIN"]["otimista"][0, 0]


def test_matriz_banco_holding_e_seguradora_sem_dcf_nem_epv():
    form = np.array([["Banco Bra", "Insur Bra", "Ind&ComBr", "Ind&ComBr"]], dtype=object)
    ins = _insumos(4, formato=form, holding=np.array([False, False, True, False]))
    v = vj.calcular(ins)
    for metodo in ("DCF", "EPV"):
        assert v.aplicavel[metodo][0].tolist() == [False, False, False, True]
    for metodo in ("LR", "GORDON", "BAZIN", "GRAHAM"):
        assert v.aplicavel[metodo][0].all()


def test_matriz_nao_pagadora_e_prejuizo():
    div = np.full((1, 2, 5), 0.5)
    div[0, 0, :3] = 0.0  # pagou em só 2 dos 5 blocos
    ll = np.full((1, 2, 5), 10.0)
    ll[0, 1] = -5.0  # prejuízo normalizado
    ins = _insumos(2, dividendo_liquido=div, dividendo_bruto=div, janela={"LL": ll, "LL_R": ll.copy()})
    v = vj.calcular(ins)
    assert v.aplicavel["GORDON"][0].tolist() == [False, False]
    assert v.aplicavel["BAZIN"][0].tolist() == [False, False]
    assert v.aplicavel["GRAHAM"][0].tolist() == [True, False]
    assert v.aplicavel["LR"][0].tolist() == [True, True]  # o lucro residual vale com prejuízo (V < VPA)
    assert v.valores["LR"]["base"][0, 1] < 100.0 / 10.0


def test_matriz_pl_negativo_e_menos_de_3_exercicios():
    vig = {"PL": np.array([[-10.0, 100.0]]), "MI": np.zeros((1, 2)), "DB": np.full((1, 2), 50.0), "DL": np.full((1, 2), 30.0)}
    ins = _insumos(2, vigente=vig)
    ins.janela["N_ANOS"] = np.array([[5, 2]])
    v = vj.calcular(ins)
    for metodo in vj.METODOS:
        assert not v.aplicavel[metodo].any(), metodo


def test_regra_de_compra_margem_e_teto():
    ins = _insumos(3, preco=np.array([[5.0, 9.99, 0.5]]))
    v = vj.calcular(ins, metodos=("BAZIN",))  # V = 9,1667 nos três
    assert v.candidata("BAZIN")[0].tolist() == [True, False, False]  # P ≥ V não; margem > 90% não


def test_sensibilidade_de_beta_muda_so_o_ke():
    ins = _insumos(1)
    sem = vj.calcular(ins, metodos=("GORDON",))
    com = vj.calcular(ins, metodos=("GORDON",), beta=True)
    blume = 2 / 3 * 1.3 + 1 / 3
    assert com.valores["GORDON"]["base"][0, 0] == pytest.approx(0.5 * 1.02 / (0.05 + blume * 0.05 - 0.02))
    assert com.valores["GORDON"]["base"][0, 0] < sem.valores["GORDON"]["base"][0, 0]


def test_epv_no_calcular_a_mao():
    # margem 20/200 = 10% × receita 200 = EBIT 20; t = 3,4/10 = 34%: NOPAT 13,2
    # kd = 4/50 = 8% (dentro de [5%; 13%]); WACC base = 10%·100/150 + 8%·0,66·50/150 = 0,0842667
    # V = (13,2/0,0842667 − dívida líquida 30 − minoritários 0)/10
    v = vj.calcular(_insumos(1), metodos=("EPV",))
    custo = 0.10 * 100 / 150 + 0.08 * 0.66 * 50 / 150
    assert v.valores["EPV"]["base"][0, 0] == pytest.approx((13.2 / custo - 30.0) / 10.0)


def test_janela_termina_no_ultimo_exercicio_divulgado_mesmo_com_um_reapresentado_depois():
    import pandas as pd
    # FY 2014–2018; o de 2017 só fica público em 2020 (reapresentado), depois do de 2018 (2019-03)
    disp = {2014: "2015-03-20", 2015: "2016-03-20", 2016: "2017-03-20", 2017: "2020-01-10", 2018: "2019-03-20"}
    anuais = pd.DataFrame({"TICKER": "T0", "ANO": list(disp), "DISP": pd.to_datetime(list(disp.values())),
                           "FORMATO": "Ind&ComBr", **{c: 1.0 for c in vj.CAMPOS_ANUAIS}})
    anuais["LL"] = [float(a) for a in disp]  # o lucro é o ano, para ver quem entrou
    decisoes = np.array(["2019-09-30", "2020-02-28"], dtype="datetime64[ns]")
    ipca = pd.Series({f"{a}-12": 100.0 for a in range(2012, 2020)} | {"2019-08": 100.0, "2020-01": 100.0})
    janela, _ = vj._janela(anuais, ["T0"], decisoes, ipca, ["2019-08", "2020-01"])
    assert janela["ANO_FINAL"][:, 0].tolist() == [2018, 2018]
    np.testing.assert_array_equal(janela["LL"][0, 0], [2014.0, 2015.0, 2016.0, np.nan, 2018.0])  # 2017 ainda não público
    np.testing.assert_array_equal(janela["LL"][1, 0], [2014.0, 2015.0, 2016.0, 2017.0, 2018.0])


def test_decisao_no_ultimo_pregao_e_nao_no_feriado_nem_no_31_de_dezembro():
    # nº235 (auditorias V3 e V1 do I): a decisão é o último pregão da B3 no mês; a `DATA_DECISAO` da base final (que em
    # 8 meses cai num feriado da B3) e a das premissas (o último dia do CDI, que em dezembro é depois do último pregão)
    # só valem na falta dele, nessa ordem
    import pandas as pd

    meses = ["2013-03", "2013-12", "2014-01", "2014-02"]
    base = pd.DataFrame({"MES": meses, "DATA_DECISAO": pd.to_datetime(["2013-03-29", "2013-12-31", "2014-01-31", "2014-02-28"])})
    premissas = pd.DataFrame({"data_decisao": pd.to_datetime(["2013-03-28", "2013-12-31", "2014-01-31", None])}, index=meses)
    pregoes = pd.Series(pd.to_datetime(["2013-03-28", "2013-12-30"]), index=["2013-03", "2013-12"])
    dec = vj.datas_de_decisao(meses, base, premissas, pregoes)
    # o feriado e o 31/12 saem; sem o pregão, vale a das premissas; sem as duas, a da base final
    assert [str(d)[:10] for d in dec] == ["2013-03-28", "2013-12-30", "2014-01-31", "2014-02-28"]


def test_quantidade_so_depois_de_divulgada_na_decisao():
    # nº235 (revisão V1 do I): a quantidade vigente da base final só vale se divulgada estritamente antes do último
    # pregão do mês; a divulgada no pregão ou depois (a base alinha pela DATA_DECISAO dela, que cai depois do pregão em
    # dezembro e nos feriados) sai, e o motor leva a anterior pelos eventos estruturais
    import pandas as pd

    base = pd.DataFrame({
        "TICKER_ECONOMATICA": ["T0", "T0", "T1"], "MES": ["2012-11", "2012-12", "2012-12"],
        "DATA_DECISAO": pd.to_datetime(["2012-11-30", "2012-12-31", "2012-12-31"]),
        "QTD__QTD_ACOES_VIGENTE": [100.0, 150.0, 80.0],
        "QTD__DATA_DISPONIVEL": pd.to_datetime(["2012-11-10", "2012-12-28", "2012-12-27"]),
    })
    premissas = pd.DataFrame({"data_decisao": pd.to_datetime(["2012-11-30", "2012-12-31"])}, index=["2012-11", "2012-12"])
    pregoes = pd.Series(pd.to_datetime(["2012-11-30", "2012-12-28"]), index=["2012-11", "2012-12"])
    fica = vj.quantidade_ja_divulgada(base, premissas, pregoes)
    # T0 em dez/2012: divulgada no próprio último pregão (28/12), não antes dele: sai; T1 (27/12) fica
    assert list(zip(fica["TICKER_ECONOMATICA"], fica["MES"])) == [("T0", "2012-11"), ("T1", "2012-12")]
    assert vj.quantidade_ja_divulgada(base.drop(columns=["QTD__DATA_DISPONIVEL"]), premissas, pregoes).equals(
        base.drop(columns=["QTD__DATA_DISPONIVEL"]))  # sem a coluna, a base inteira
