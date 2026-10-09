"""
Testes das peças novas do motor na base Economatica (decisões nº149–nº161,
nº167), com dado sintético de resposta conhecida.
"""
import numpy as np
import pandas as pd
import pytest

from engine import config, portfolio, timing, universe, valuation
from sintetico import dados, selecionar_por_periodo, selecionar_primeiros


# ---------------------------------------------------------------------------
# Calendário das rodadas (nº149)
# ---------------------------------------------------------------------------


def test_calendario_trimestral_e_mensal():
    meses = ["2020-01", "2020-02", "2020-03", "2020-04", "2020-06", "2020-12"]
    assert portfolio.calendario_rodadas(meses, "Q").tolist() == [False, False, True, False, True, True]
    assert portfolio.calendario_rodadas(meses, "M").all()
    with pytest.raises(ValueError):
        portfolio.calendario_rodadas(meses, "A")


def test_fora_da_rodada_nao_aporta_e_provento_espera_rendendo_cdi():
    # 3 meses, rodada só no 1º e no 3º. Preço 10. Provento 1/ação no mês 2.
    d = dados(np.full((3, 1), 10.0), dividendo=[[0.0], [1.0], [0.0]])
    rod = np.array([True, False, True])
    cdi = np.array([0.0, 0.0, 0.10])
    r = portfolio.simular_carteira(d, np.ones((3, 1), bool), selecionar_primeiros, n=1, m=100.0, seed=0,
                                   remunerar_caixa_cdi=cdi, rebalancear=rod)
    h = r.historico
    # mês 1: compra 10 un. Mês 2: provento 10 vai para o caixa (sem rodada). Mês 3: caixa 10 rende 10% -> 11; aplica 100 + 11.
    assert h["aporte_periodo"].tolist() == [100.0, 0.0, 100.0]
    assert h["aporte_acumulado"].tolist() == [100.0, 100.0, 200.0]
    assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([0.0, 10.0, 0.0])
    assert h["juros_caixa_periodo"].tolist() == pytest.approx([0.0, 0.0, 1.0])
    assert h["valor_carteira"].tolist() == pytest.approx([100.0, 110.0, 211.0])
    assert r.selecionados_por_periodo["P1"] == []


def test_tratamento_nenhum_retira_o_provento():
    d = dados(np.full((2, 1), 10.0), dividendo=[[0.0], [1.0]])
    r = portfolio.simular_carteira(d, np.ones((2, 1), bool), selecionar_primeiros, n=1, m=100.0, seed=0,
                                   reinvestir_dividendos=False, rebalancear=np.array([True, False]))
    assert r.historico["dividendos_periodo"].tolist() == [0.0, 10.0]
    assert r.historico["valor_carteira"].tolist() == [100.0, 100.0]


def test_rotativa_fora_da_rodada_nao_vende():
    d = dados([[10.0, 10.0], [20.0, 10.0], [20.0, 10.0]])
    sel = selecionar_por_periodo({"P0": [0], "P1": [1], "P2": [1]})
    r = portfolio.simular_carteira_rotativa(d, np.ones((3, 2), bool), sel, n=1, m=100.0, seed=0,
                                            rebalancear=np.array([True, False, True]))
    assert r.historico["valor_vendido_bruto_periodo"].tolist() == [0.0, 0.0, 200.0]
    assert r.historico["imposto_pago_periodo"].tolist() == pytest.approx([0.0, 0.0, 15.0])


def test_rotativa_nao_vende_sem_negocio_no_mes():
    # T0 sai do alvo em t1, mas não houve negócio em t1: fica; vende em t2.
    negociado = np.array([[1, 1], [0, 1], [1, 1]], dtype=bool)
    d = dados([[10.0, 10.0], [10.0, 10.0], [20.0, 10.0]], preco_negociado=negociado)
    sel = selecionar_por_periodo({"P0": [0], "P1": [1], "P2": [1]})
    r = portfolio.simular_carteira_rotativa(d, np.ones((3, 2), bool), sel, n=1, m=100.0, seed=0, guardar_holdings=True)
    h = r.historico
    assert h["vendas_bloqueadas_sem_negocio"].tolist() == [0, 1, 0]
    assert h["valor_vendido_bruto_periodo"].tolist() == [0.0, 0.0, 200.0]
    assert "T0" in r.holdings_por_periodo["P1"] and "T0" not in r.holdings_por_periodo["P2"]


# ---------------------------------------------------------------------------
# Dividendo contado duas vezes (nº159) e construção das matrizes (nº160)
# ---------------------------------------------------------------------------


def test_serie_com_provento_recusa_credito_em_caixa():
    with pytest.raises(ValueError, match="duas vezes"):
        dados(np.full((2, 1), 10.0), dividendo=[[0.0], [1.0]], preco_inclui_proventos=True, serie_preco="AJUSTADO")
    dados(np.full((2, 1), 10.0), preco_inclui_proventos=True)  # sem provento: aceita


def _mercado_sintetico():
    # 2 tickers, 6 meses. T0: desdobramento 1:2 no mês 3 (bruto cai à metade, ex/ajustado contínuos),
    # provento de R$ 1,00/ação (base da época) no mês 1; buraco de negócio no mês 4.
    # T1: deslista depois do mês 2 (último preço).
    meses = [f"2020-{m:02d}" for m in range(1, 7)]
    nan = np.nan
    bruto = np.array([[20, 10], [20, 10], [20, 10], [10, nan], [nan, nan], [11, nan]], dtype=float)
    ex = np.array([[10, 10], [10, 10], [10, 10], [10, nan], [nan, nan], [11, nan]], dtype=float)
    aj = np.array([[9.5, 10], [10, 10], [10, 10], [10, nan], [nan, nan], [11, nan]], dtype=float)
    prov = np.zeros((6, 2))
    prov[1, 0] = 1.0
    return portfolio.Mercado(meses=meses, tickers=["T0", "T1"], bruto=bruto, ex_dividendo=ex, ajustado=aj,
                             provento_ex=prov, provento_com=prov.copy(),
                             primeiro_mes=np.array([0, 0]), ultimo_mes=np.array([5, 2]))


def test_matrizes_por_tratamento():
    m = _mercado_sintetico()
    carteira = portfolio.construir_dados_vetorizados(m, "2020-01", "carteira")
    # provento de 1,00 na base da época vira 0,50 na base EX (EX/BRUTO = 10/20 no mês do evento)
    assert carteira.dividendo_por_acao[1, 0] == pytest.approx(0.5)
    # buraco de negócio: carrega o último preço, continua presente, mas sem negócio
    assert carteira.preco[4, 0] == 10.0 and carteira.presente[4, 0] and not carteira.preco_negociado[4, 0]
    # T1 deslistado depois do último preço (mês 3 = índice 2)
    assert carteira.presente[:, 1].tolist() == [True, True, True, False, False, False]
    assert carteira.preco[3:, 1].tolist() == [0.0, 0.0, 0.0]
    acao = portfolio.construir_dados_vetorizados(m, "2020-01", "acao")
    assert (acao.dividendo_por_acao == 0).all() and acao.preco_inclui_proventos
    assert acao.preco[0, 0] == 9.5
    nenhum = portfolio.construir_dados_vetorizados(m, "2020-02", "nenhum")
    assert nenhum.periodos[0] == "2020-02" and nenhum.dividendo_por_acao[0, 0] == pytest.approx(0.5)
    with pytest.raises(ValueError):
        portfolio.construir_dados_vetorizados(m, "2020-01", "metade")


def test_ajuste_inconsistente_segue_o_preco_bruto():
    # bruto 0,70 -> 1,50 (+114%); a série ajustada sai de 2,3 milhões para 5 sem evento registrado.
    meses = ["2016-09", "2016-10", "2016-11"]
    bruto = np.array([[0.7], [0.7], [1.5]])
    ex = np.array([[2.333e6], [2.333e6], [5.0]])
    sem_evento = portfolio.Mercado(meses=meses, tickers=["V"], bruto=bruto, ex_dividendo=ex, ajustado=ex.copy(),
                                   provento_ex=np.zeros((3, 1)), provento_com=np.zeros((3, 1)),
                                   primeiro_mes=np.array([0]), ultimo_mes=np.array([2]),
                                   evento_economico=np.zeros((3, 1), dtype=bool),
                                   evento_dinheiro=np.zeros((3, 1), dtype=bool))
    d = portfolio.construir_dados_vetorizados(sem_evento, "2016-09", "carteira")
    r = portfolio.simular_carteira(d, np.ones((3, 1), bool), selecionar_primeiros, n=1, m=100.0, seed=0,
                                   rebalancear=np.array([True, False, False]))
    # valor acompanha o bruto: 100 -> 100 -> 214,29
    assert r.historico["valor_antes_aporte"].iloc[2] == pytest.approx(100.0 * 1.5 / 0.7)
    com_evento = portfolio.Mercado(**{**sem_evento.__dict__, "evento_economico": np.array([[False], [False], [True]])})
    assert (portfolio.construir_dados_vetorizados(com_evento, "2016-09", "carteira").fator_continuidade == 1.0).all()
    # provento em dinheiro explica salto na série que o reinveste, mas não na que o deixa de fora
    com_dinheiro = portfolio.Mercado(**{**sem_evento.__dict__, "evento_dinheiro": np.array([[False], [False], [True]])})
    assert (portfolio.construir_dados_vetorizados(com_dinheiro, "2016-09", "acao").fator_continuidade == 1.0).all()
    assert (portfolio.construir_dados_vetorizados(com_dinheiro, "2016-09", "carteira").fator_continuidade != 1.0).any()


def _mercado_um_ticker(bruto, serie, **extras):
    n = len(bruto)
    base = dict(meses=[f"2019-{i + 1:02d}" for i in range(n)], tickers=["X"], bruto=np.array(bruto, float)[:, None],
                ex_dividendo=np.array(serie, float)[:, None], ajustado=np.array(serie, float)[:, None],
                provento_ex=np.zeros((n, 1)), provento_com=np.zeros((n, 1)), primeiro_mes=np.array([0]),
                ultimo_mes=np.array([n - 1]), evento_economico=np.zeros((n, 1), dtype=bool),
                evento_dinheiro=np.zeros((n, 1), dtype=bool), fator_generico=np.ones((n, 1)), fator_dinheiro=np.ones((n, 1)))
    base.update(extras)
    return portfolio.Mercado(**base)


def test_ajuste_generico_so_explica_quando_acompanha_o_bruto():
    # nº172. LAND3 2021-08: bruto 48 -> 15,99 com AJUSTE_GENERICO 0,277 e série +20% -- evento real, a série vale
    m = _mercado_um_ticker([48.0, 48.0, 15.99], [13.28, 13.28, 15.99], fator_generico=np.array([[1.0], [1.0], [0.27664]]))
    assert (portfolio.fator_ajuste_inconsistente(m, m.ex_dividendo) == 1.0).all()
    # GSHP3 2019-03: bruto 6,05 -> 1,09 e série ×74 com AJUSTE_GENERICO 0,0024 -- sem lastro no bruto, segue o bruto
    g = _mercado_um_ticker([6.05, 6.05, 1.09], [0.5325, 0.5325, 39.24], fator_generico=np.array([[1.0], [1.0], [0.0024448]]))
    f = portfolio.fator_ajuste_inconsistente(g, g.ex_dividendo)
    assert f[2, 0] == pytest.approx((1.09 / 6.05) / (39.24 / 0.5325))
    # sem fator conhecido, o ajuste explica (não corrige às cegas)
    s = _mercado_um_ticker([6.05, 6.05, 1.09], [0.5325, 0.5325, 39.24], fator_generico=np.array([[1.0], [1.0], [np.nan]]))
    assert (portfolio.fator_ajuste_inconsistente(s, s.ex_dividendo) == 1.0).all()


def test_provento_so_explica_salto_do_proprio_tamanho():
    # nº172. Na AJUSTADO, dividendo de fator 0,571 explica a razão ×1,75, não ×129 (GSHP3 2019-03)
    grande = _mercado_um_ticker([6.05, 6.05, 1.09], [0.3042, 0.3042, 39.24], provento_ex=np.array([[0.0], [0.0], [2.59]]),
                                evento_dinheiro=np.array([[False], [False], [True]]), fator_dinheiro=np.array([[1.0], [1.0], [0.571]]))
    f = portfolio.fator_ajuste_inconsistente(grande, grande.ajustado, inclui_proventos=True)
    assert f[2, 0] == pytest.approx(((1.09 + 2.59) / 6.05) / (39.24 / 0.3042))
    # dividendo de 40% do preço: a razão AJUSTADO/bruto muda ~1/0,6 e o provento explica
    ok = _mercado_um_ticker([10.0, 10.0, 6.0], [10.0, 10.0, 10.0], evento_dinheiro=np.array([[False], [False], [True]]),
                            fator_dinheiro=np.array([[1.0], [1.0], [0.6]]))
    assert (portfolio.fator_ajuste_inconsistente(ok, ok.ajustado, inclui_proventos=True) == 1.0).all()


def test_mes_da_data_ex_e_o_dia_util_seguinte_a_data_com():
    datas = pd.Series(pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-28"]))
    # 31/01/2020 (sexta) -> data-ex 03/02; 28/02/2020 (sexta) -> 02/03
    assert portfolio.mes_da_data_ex(datas).tolist() == ["2020-01", "2020-02", "2020-03"]


# ---------------------------------------------------------------------------
# 1 ticker por empresa (nº150)
# ---------------------------------------------------------------------------


def test_escolha_da_classe_com_histerese():
    linhas = []
    vols = {  # mês: (ON, PN)
        "2020-01": (100, 90), "2020-02": (100, 120), "2020-03": (100, 160), "2020-04": (100, 140),
    }
    for mes, (on, pn) in vols.items():
        linhas += [(mes, "XPTO3", "E1", on), (mes, "XPTO4", "E1", pn)]
    linhas.append(("2020-01", "SOLO3", "E2", 5))
    df = pd.DataFrame(linhas, columns=["MES", "TICKER", "ID_EMPRESA", "VOLUME_12M"])
    esc = df[universe.escolher_classe_por_empresa(df, histerese=1.5).to_numpy()]
    escolhido = dict(zip(esc[esc.ID_EMPRESA == "E1"]["MES"], esc[esc.ID_EMPRESA == "E1"]["TICKER"]))
    # jan: ON (100 > 90). fev: PN 120 <= 1,5×100 -> fica ON. mar: PN 160 > 150 -> troca. abr: ON 100 <= 1,5×140 -> fica PN.
    assert escolhido == {"2020-01": "XPTO3", "2020-02": "XPTO3", "2020-03": "XPTO4", "2020-04": "XPTO4"}
    assert esc.groupby(["MES", "ID_EMPRESA"]).size().max() == 1
    assert "SOLO3" in esc["TICKER"].tolist()
    sem = df[universe.escolher_classe_por_empresa(df, histerese=1.0).to_numpy()]
    assert dict(zip(sem[sem.ID_EMPRESA == "E1"]["MES"], sem[sem.ID_EMPRESA == "E1"]["TICKER"]))["2020-02"] == "XPTO4"


def test_empate_de_volume_vai_para_ordem_alfabetica():
    df = pd.DataFrame([("2020-01", "B4", "E", 10.0), ("2020-01", "B3", "E", 10.0)], columns=["MES", "TICKER", "ID_EMPRESA", "VOLUME_12M"])
    assert df[universe.escolher_classe_por_empresa(df).to_numpy()]["TICKER"].tolist() == ["B3"]


def test_ranking_com_dedupe_depois_e_desempate_por_liquidez():
    from engine import selection

    # índices 0/1 = empresa X (ON/PN), 2 = Y, 3 = Z. Métrica orientada: maior = melhor.
    ranking = {"P0": np.array([5.0, 7.0, 6.0, 1.0])}
    empresa = np.array(["X", "X", "Y", "Z"])
    rng = np.random.default_rng(0)
    idx = np.arange(4)
    assert selection.selecionar_top_n_ranking(idx, 2, rng, "P0", ranking_por_periodo=ranking, empresa_por_indice=empresa).tolist() == [1, 2]
    # empate da métrica entre as classes de X: vence a de maior volume
    empate = {"P0": np.array([5.0, 5.0, 4.0, 1.0])}
    vol = {"P0": np.array([10.0, 50.0, 1.0, 1.0])}
    assert selection.selecionar_top_n_ranking(idx, 1, rng, "P0", ranking_por_periodo=empate, empresa_por_indice=empresa,
                                              desempate_por_periodo=vol).tolist() == [1]
    assert selection.selecionar_top_n_ranking(idx, 1, rng, "P0", ranking_por_periodo=empate).tolist() == [0]


def test_classificacao_crescimento_dividendos():
    dy = pd.Series({"A": 0.0, "B": 0.02, "C": 0.05, "D": np.nan, "E": 0.08})
    b = universe.classificar_crescimento_dividendos(dy)
    # pagadoras B, C, E -> mediana 0,05
    assert b["A"] == "Crescimento" and b["B"] == "Crescimento"
    assert b["C"] == "Dividendos" and b["E"] == "Dividendos"
    assert pd.isna(b["D"])


# ---------------------------------------------------------------------------
# Métricas de valuation (nº167)
# ---------------------------------------------------------------------------


def _insumos():
    idx = pd.MultiIndex.from_tuples([("2020-01", "A"), ("2020-01", "B"), ("2020-01", "C"), ("2020-01", "D")], names=["MES", "TICKER"])
    return pd.DataFrame({
        "VALOR_MERCADO": [100.0, 100.0, 100.0, 100.0],
        "EV": [150.0, 150.0, np.nan, 150.0],
        valuation.COL_LUCRO: [10.0, 200.0, -5.0, 20.0],
        valuation.COL_LUCRO_TOTAL: [11.0, 210.0, np.nan, 22.0],
        valuation.COL_PL: [50.0, 2000.0, 40.0, 100.0],
        valuation.COL_PL_TOTAL: [55.0, 2100.0, 45.0, 110.0],
        valuation.COL_RECEITA: [300.0, 0.0, 100.0, 50.0],
        valuation.COL_EBITDA: [30.0, np.nan, 10.0, -1.0],
        valuation.COL_EBIT: [20.0, 10.0, 5.0, 5.0],
        valuation.COL_DA: [5.0, 5.0, np.nan, 1.0],
        valuation.COL_FCF: [10.0, 600.0, -10.0, 5.0],
        "DY_12M": [0.05, 0.0, 2.0, np.nan],
        "LUCRO_12M_ANO_ANTERIOR": [8.0, 100.0, 1.0, 1.0],
    }, index=idx)


def test_metricas_de_valuation():
    # toda métrica sai na forma de ranking, um rendimento em que maior é melhor (nº179)
    df = _insumos()
    e_p = valuation.calcular_p_l(df)["valor"]
    # A: 10/100. B: 200/100 = 2 >= 1 (P/L <= piso 1) -> fora, sem descer ao consolidado. C: prejuízo fica, negativo. D: 0,2.
    assert e_p.iloc[0] == pytest.approx(0.1) and np.isnan(e_p.iloc[1]) and e_p.iloc[2] == pytest.approx(-0.05)
    assert e_p.iloc[3] == pytest.approx(0.2)
    ev_ebitda = valuation.calcular_ev_ebitda(df)
    # A: 30/150. B: EBITDA falta -> v2 (10+5)/150. C: EV ausente. D: EBITDA -1 fica (-1/150), sem descer ao EBIT + D&A.
    assert ev_ebitda["valor"].iloc[0] == pytest.approx(0.2)
    assert ev_ebitda["metodo"].iloc[1] == "v2_ebit_mais_da" and ev_ebitda["valor"].iloc[1] == pytest.approx(0.1)
    assert np.isnan(ev_ebitda["valor"].iloc[2])
    assert ev_ebitda["metodo"].iloc[3] == "v1_ebitda_economatica" and ev_ebitda["valor"].iloc[3] == pytest.approx(-1 / 150)
    pvpa = valuation.calcular_p_vpa(df)["valor"]
    assert pvpa.iloc[0] == pytest.approx(0.5)
    assert np.isnan(pvpa.iloc[1])  # VPA/P = 20 >= 10 (P/VPA <= piso 0,1), e o total também
    ev_rec = valuation.calcular_ev_receita(df)["valor"]
    assert ev_rec.iloc[0] == pytest.approx(2.0) and ev_rec.iloc[1] == 0.0 and np.isnan(ev_rec.iloc[2])  # receita 0 fica
    dy = valuation.calcular_dividend_yield(df)["valor"]
    assert dy.iloc[0] == 0.05 and dy.iloc[1] == 0.0 and np.isnan(dy.iloc[2])  # 200% > teto
    fcf = valuation.calcular_fcf_yield(df)["valor"]
    assert fcf.iloc[0] == pytest.approx(0.1) and np.isnan(fcf.iloc[1]) and fcf.iloc[2] == pytest.approx(-0.1)
    peg = valuation.calcular_peg(df)["valor"]
    # A: E/P 0,1, g = 10/8 - 1 = 0,25 -> 100 x 0,25 x 0,1 = 2,5 (o inverso do PEG 0,4). D: g = 19 > teto 5 -> fora.
    assert peg.iloc[0] == pytest.approx(2.5) and np.isnan(peg.iloc[3])
    assert np.isnan(peg.iloc[2])  # prejuízo: g < 0 -> fora
    ke = pd.Series({"2020-01": 0.10})
    lr = valuation.calcular_lucro_residual(df, ke)["valor"]
    assert lr.iloc[0] == pytest.approx(10.0 - 0.1 * 50.0)


def test_lucro_um_ano_antes_busca_pelo_balanco():
    dem = pd.DataFrame({
        "TICKER": ["A", "A", "A", "A"],
        "DATA_BALANCO": pd.to_datetime(["2019-03-31", "2019-06-30", "2020-03-31", "2020-06-30"]),
        "Net Income__12m": [8.0, 9.0, 10.0, 12.0],
    })
    la = valuation.lucro_um_ano_antes(dem).set_index("DATA_BALANCO")["LUCRO_12M_ANO_ANTERIOR"]
    assert la[pd.Timestamp("2020-03-31")] == 8.0 and la[pd.Timestamp("2020-06-30")] == 9.0
    assert np.isnan(la[pd.Timestamp("2019-03-31")])


def test_ranking_orientado_por_mes():
    metr = pd.DataFrame({"valor_P_L": [10.0, 5.0, np.nan]},
                        index=pd.MultiIndex.from_tuples([("2020-01", "A"), ("2020-01", "B"), ("2020-01", "C")], names=["MES", "TICKER"]))
    r = valuation.construir_ranking_por_periodo(["A", "B", "C", "Z"], ["2020-01"], metr, "P_L")
    # a forma de ranking já é "maior = melhor" (nº179): o ranking não inverte nada
    assert r["2020-01"][0] == 10.0 and r["2020-01"][1] == 5.0 and np.isnan(r["2020-01"][2]) and np.isnan(r["2020-01"][3])


def test_spread_e_classificacao_de_timing():
    idx = pd.MultiIndex.from_tuples([(m, t) for m in ["2020-01", "2020-02", "2020-03"] for t in "AB"], names=["MES", "TICKER"])
    e_p = pd.Series([0.1, 0.05, 0.2, 0.2, 0.25, np.nan], index=idx)
    cdi = pd.Series({"2020-01": 0.05, "2020-02": 0.05, "2020-03": 0.05})
    s = timing.construir_serie_spread(e_p, cdi)
    assert s["earnings_yield"].tolist() == pytest.approx([0.075, 0.2, 0.25])
    c = timing.classificar_mercado_barato(s["spread"], minimo_historico=1)
    assert pd.isna(c.iloc[0]) and bool(c.iloc[1]) and bool(c.iloc[2])
    c2 = timing.classificar_mercado_barato(s["spread"], minimo_historico=2)
    assert pd.isna(c2.iloc[1]) and bool(c2.iloc[2])


# ---------------------------------------------------------------------------
# Config dos 12 cenários (nº149/nº160/nº190)
# ---------------------------------------------------------------------------


def test_config_cenarios_e_aporte_por_rodada():
    c = config.ConfigBacktest(estudo="A", n=10, aporte_anual=4000.0, seed_base=42, n_sims=500,
                              periodo_inicio="1997-01", periodo_fim="2025-12")
    assert c.cenario == "Q_carteira" and c.aporte_por_rodada == 1000.0
    m = c.com_cenario("M", "acao")
    assert m.cenario == "M_acao" and m.aporte_por_rodada == pytest.approx(4000.0 / 12)
    # nº190: 12 cenários (frequência × dividendo × custo); o bruto mantém o nome de sempre
    assert len(config.CENARIOS) == 12 and config.CENARIOS[:6] == config.CENARIOS_BRUTOS
    k = c.com_cenario("Q", "carteira", "corretagem")
    assert k.cenario == "Q_carteira_corretagem" and config.ler_cenario(k.cenario) == config.Cenario("Q", "carteira", "corretagem")
    assert config.ler_cenario("M_nenhum") == config.Cenario("M", "nenhum") and config.Cenario("M", "nenhum").nome == "M_nenhum"
    with pytest.raises(ValueError):
        c.com_cenario("A", "acao")
    with pytest.raises(ValueError):
        c.com_cenario("Q", "acao", "spread")


def test_neutralizar_saltos_atravessa_o_salto_sem_ganho():
    # sensibilidade da nº172: preço 1 -> 10 (×10) sem evento; com a neutralização o valor fica parado no mês do salto
    preco = np.array([[1.0], [10.0], [11.0]])
    d = dados(preco)
    d2, salto = portfolio.neutralizar_saltos(d)
    assert salto[:, 0].tolist() == [True, False]
    r = portfolio.simular_carteira(d2, np.ones((3, 1), bool), selecionar_primeiros, n=1, m=100.0, seed=0,
                                   rebalancear=np.array([True, False, False]))
    assert r.historico["valor_antes_aporte"].tolist() == pytest.approx([0.0, 100.0, 110.0])
    # deslistagem (preço 0) não é salto
    _, s0 = portfolio.neutralizar_saltos(dados(np.array([[1.0], [0.0]])))
    assert not s0.any()
