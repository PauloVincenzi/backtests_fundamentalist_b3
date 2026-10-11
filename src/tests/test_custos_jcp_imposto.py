"""
Regressões das decisões nº187 (imposto do rotativo na quota), nº188 (JCP
líquido do IR na fonte) e nº189/nº190 (corretagem histórica), com respostas
calculadas à mão.
"""
import numpy as np
import pandas as pd
import pytest

from engine import custos, metrics, monte_carlo, portfolio, selection
from sintetico import dados, painel_aleatorio, selecionar_por_periodo, selecionar_primeiros

TODOS = lambda T, K: np.ones((T, K), dtype=bool)  # noqa: E731
FIXA_10 = custos.Corretagem(regimes=(custos.Regime("9999-12", custos.taxa_fixa(10.0)),), iss=0.0)


# ---------------------------------------------------------------------------
# nº187: imposto do motor rotativo é custo do mês na quota
# ---------------------------------------------------------------------------


def test_imposto_do_rotativo_entra_na_quota():
    # compra T0 a 10 (10 un.); T0 dobra e é vendido: ganho 100, imposto 15. A quota não é 2,0: o mercado dobra o
    # capital (200 ÷ 100) e o imposto, pago na rodada, sai do capital daquele instante (carteira 200 + aporte 100):
    # 2 × (285 ÷ 300) = 1,9 (nº227)
    d = dados([[10.0, 10.0], [20.0, 10.0]])
    r = portfolio.simular_carteira_rotativa(d, TODOS(2, 2), selecionar_por_periodo({"P0": [0], "P1": [1]}), n=1, m=100.0, seed=0)
    h = r.historico
    assert h["imposto_pago_periodo"].iloc[1] == pytest.approx(15.0)
    assert h["valor_carteira"].iloc[1] == pytest.approx(285.0)
    q = metrics.indice_quota(h)
    assert q.iloc[-1] == pytest.approx(2.0 * 285.0 / 300.0)


# ---------------------------------------------------------------------------
# nº188: JCP líquido do IR na fonte
# ---------------------------------------------------------------------------


def test_aliquota_do_jcp_pela_data_com():
    a = portfolio.aliquota_ir_jcp(pd.to_datetime(["1998-03-02", "2025-12-31", "2026-01-01"]))
    assert a.tolist() == pytest.approx([0.15, 0.15, 0.175])
    r = portfolio.retencao_provento(["JCP", "DIVIDENDO", "JCP"], pd.to_datetime(["2020-01-02", "2020-01-02", "2026-02-01"]))
    assert r.tolist() == pytest.approx([0.15, 0.0, 0.175])


def _prov_jcp(fator=0.9, valor=1.0):
    prov = pd.DataFrame({"TICKER": ["X"], "DATA_EX_1": pd.to_datetime(["2019-01-31"]), "TIPO_EVENTO": ["JCP"],
                         "FATOR_AJUSTE": [fator], "VALOR_CREDITADO": [valor], "MES": ["2019-02"]})
    prov["RETENCAO"] = portfolio.retencao_provento(prov["TIPO_EVENTO"], prov["DATA_EX_1"])
    return prov


def test_correcao_da_serie_ajustada_pelo_fator_do_jcp():
    meses = ["2019-01", "2019-02", "2019-03"]
    bruto = pd.DataFrame({"X": [10.0, 10.0, 10.0]}, index=meses)
    f, aud = portfolio.fator_ir_jcp_ajustado(_prov_jcp(), bruto, meses, ["X"])
    # c = 1 − 0,15 × (1 − 0,9): o acionista recebe 85% do provento e reinveste ao mesmo preço ex
    assert f[:, 0].tolist() == pytest.approx([1.0, 1.0 - 0.15 * 0.1, 1.0])
    assert aud == {"jcp_eventos": 1, "jcp_fator_aproximado_pelo_preco": 0, "jcp_sem_correcao_na_serie_ajustada": 0}
    # sem fator: 1 − fator ≈ valor ÷ preço bruto do mês anterior (1,0 ÷ 10)
    f2, aud2 = portfolio.fator_ir_jcp_ajustado(_prov_jcp(fator=np.nan), bruto, meses, ["X"])
    assert f2[1, 0] == pytest.approx(1.0 - 0.15 * 0.1) and aud2["jcp_fator_aproximado_pelo_preco"] == 1


def _mercado_jcp():
    # preço 10 parado; JCP de R$ 1,00 com fator 0,9 (data-ex em 2019-02): a AJUSTADO reinveste o bruto (9 -> 10)
    n = 3
    return portfolio.Mercado(
        meses=["2019-01", "2019-02", "2019-03"], tickers=["X"], bruto=np.full((n, 1), 10.0), ex_dividendo=np.full((n, 1), 10.0),
        ajustado=np.array([[9.0], [10.0], [10.0]]), provento_ex=np.array([[0.0], [0.85], [0.0]]),
        provento_com=np.array([[0.0], [1.0], [0.0]]), primeiro_mes=np.array([0]), ultimo_mes=np.array([n - 1]),
        evento_economico=np.zeros((n, 1), bool), evento_dinheiro=np.array([[False], [True], [False]]),
        fator_generico=np.ones((n, 1)), fator_dinheiro=np.array([[1.0], [0.9], [1.0]]),
        provento_ex_bruto=np.array([[0.0], [1.0], [0.0]]), fator_ir_jcp=np.array([[1.0], [0.985], [1.0]]))


def test_carteira_de_1_acao_com_jcp_conhecido():
    m = _mercado_jcp()
    rod = np.array([True, False, False])
    carteira = portfolio.construir_dados_vetorizados(m, "2019-01", "carteira")
    assert carteira.dividendo_por_acao[1, 0] == pytest.approx(0.85) and (carteira.fator_continuidade == 1.0).all()
    r = portfolio.simular_carteira(carteira, TODOS(3, 1), selecionar_primeiros, n=1, m=100.0, seed=0, rebalancear=rod)
    assert r.historico["dividendos_periodo"].iloc[1] == pytest.approx(10 * 0.85)  # 10 ações × R$ 0,85 líquido
    assert metrics.indice_quota(r.historico).iloc[1] == pytest.approx(1.085)
    acao = portfolio.construir_dados_vetorizados(m, "2019-01", "acao")
    assert acao.fator_continuidade[1, 0] == pytest.approx(0.985)
    r = portfolio.simular_carteira(acao, TODOS(3, 1), selecionar_primeiros, n=1, m=100.0, seed=0, rebalancear=rod)
    assert metrics.indice_quota(r.historico).iloc[1] == pytest.approx((1 / 0.9) * (1 - 0.15 * 0.1))


# ---------------------------------------------------------------------------
# nº189: a regra de corretagem por período
# ---------------------------------------------------------------------------


def test_corretagem_historica_por_periodo():
    c = custos.CORRETAGEM_HISTORICA
    # tabela Bovespa (+ ISS 5%) até 1999-12
    assert c.custo(100.0, "1999-12") == pytest.approx(2.70 * 1.05)
    assert c.custo(300.0, "1998-06") == pytest.approx(0.02 * 300 * 1.05)
    assert c.custo(1000.0, "1997-01") == pytest.approx((0.015 * 1000 + 2.49) * 1.05)
    assert c.custo(2000.0, "1997-01") == pytest.approx((0.01 * 2000 + 10.06) * 1.05)
    assert c.custo(5000.0, "1999-01") == pytest.approx((0.005 * 5000 + 25.21) * 1.05)
    # a tabela é contínua nas bordas das faixas
    for borda in (135.07, 498.62, 1514.69, 3029.38):
        assert c.custo(borda, "1998-01") == pytest.approx(c.custo(borda + 1e-6, "1998-01"), abs=0.02)
    # taxa fixa do home broker e zero depois da Clear
    assert c.custo(50.0, "2000-01") == pytest.approx(21.0) and c.custo(1e6, "2009-12") == pytest.approx(21.0)
    assert c.custo(50.0, "2010-01") == pytest.approx(10.5) and c.custo(50.0, "2018-08") == pytest.approx(10.5)
    assert c.custo(50.0, "2018-09") == 0.0 and c.custo(50.0, "2025-12") == 0.0
    assert c.custo(np.array([100.0, 0.0]), "2005-01").tolist() == pytest.approx([21.0, 0.0])
    assert c.custo_venda(5.0, "2005-01") == pytest.approx(5.0)  # nunca mais que o valor vendido


@pytest.mark.parametrize("periodo", ["1997-06", "2003-01", "2015-07", "2020-01"])
@pytest.mark.parametrize("parte", [3.0, 50.0, 140.0, 700.0, 2000.0, 9000.0])
def test_alocar_inverte_a_corretagem_exatamente(periodo, parte):
    c = custos.CORRETAGEM_HISTORICA
    valor, corretagem = c.alocar(parte, periodo)
    if valor > 0:
        assert valor + corretagem == pytest.approx(parte)
        assert corretagem == pytest.approx(c.custo(valor, periodo))
    else:
        assert parte <= c.custo(1e-9, periodo) and corretagem == 0.0


def test_parte_que_nao_cobre_a_corretagem_nao_vira_ordem():
    c = custos.CORRETAGEM_HISTORICA
    assert c.alocar(2.0, "1999-01") == (0.0, 0.0)
    assert c.alocar(20.0, "2005-01") == (0.0, 0.0)
    assert c.alocar(21.5, "2005-01") == pytest.approx((0.5, 21.0))
    assert custos.corretagem_do_custo("bruto") is None and custos.corretagem_do_custo("corretagem") is c


# ---------------------------------------------------------------------------
# nº190: corretagem nos motores
# ---------------------------------------------------------------------------


def test_corretagem_no_motor_que_nunca_vende_e_custo_do_mes():
    # N=2, aporte 100, preço 10, corretagem fixa de 10: cada parte de 50 compra 40 (4 un.) e paga 10
    d = dados(np.full((2, 2), 10.0))
    r = portfolio.simular_carteira(d, TODOS(2, 2), selecionar_primeiros, n=2, m=100.0, seed=0, corretagem=FIXA_10)
    h = r.historico
    assert h["valor_carteira"].tolist() == pytest.approx([80.0, 160.0])
    assert h["corretagem_periodo"].tolist() == pytest.approx([20.0, 20.0]) and h["ordens_periodo"].tolist() == [2, 2]
    # a corretagem das compras do mês sai do valor antes do aporte; na quota, ela é medida contra o capital do
    # instante da compra, a carteira 80 + o aporte 100 (nº227): 1 − 20 ÷ 180, e não 1 − 20 ÷ 80
    assert h["valor_antes_aporte"].iloc[1] == pytest.approx(60.0)
    assert metrics.indice_quota(h).iloc[1] == pytest.approx(160.0 / 180.0)
    # sem corretagem nada muda
    bruto = portfolio.simular_carteira(d, TODOS(2, 2), selecionar_primeiros, n=2, m=100.0, seed=0)
    assert bruto.historico["corretagem_periodo"].sum() == 0 and bruto.historico["valor_carteira"].iloc[-1] == 200.0


def test_parte_sem_ordem_espera_em_caixa():
    # aporte 15 em 2 tickers: parte 7,5 < 10, nenhuma ordem; na rodada seguinte 30 -> parte 15, compra 5 de cada
    d = dados(np.full((2, 2), 10.0))
    r = portfolio.simular_carteira(d, TODOS(2, 2), selecionar_primeiros, n=2, m=15.0, seed=0, corretagem=FIXA_10)
    h = r.historico
    assert h["ordens_sem_valor_periodo"].tolist() == [2, 0] and h["caixa_ocioso_fim_periodo"].iloc[0] == pytest.approx(15.0)
    assert h["valor_carteira"].iloc[1] == pytest.approx(10.0) and h["corretagem_periodo"].iloc[1] == pytest.approx(20.0)


def test_corretagem_no_rotativo_entra_no_custo_base_e_no_ganho():
    # t0: parte 100 -> compra 90 de T0 (9 un.), custo-base 100 (inclui a corretagem). t1: T0 vale 180; venda paga 10:
    # ganho 180 − 10 − 100 = 70, imposto 10,5; caixa 100 + 159,5 = 259,5 -> compra 249,5 de T1.
    d = dados([[10.0, 10.0], [20.0, 10.0]])
    r = portfolio.simular_carteira_rotativa(d, TODOS(2, 2), selecionar_por_periodo({"P0": [0], "P1": [1]}), n=1, m=100.0,
                                            seed=0, corretagem=FIXA_10, guardar_holdings=True)
    h = r.historico
    assert h["ganho_liquido_realizado_periodo"].iloc[1] == pytest.approx(70.0)
    assert h["imposto_pago_periodo"].iloc[1] == pytest.approx(10.5)
    assert h["corretagem_periodo"].tolist() == pytest.approx([10.0, 20.0])
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T1": 24.95})
    # imposto e corretagem são custo do mês, medidos contra o capital da rodada (nº227): o mercado leva 90 a 180, e os
    # 30,5 de custo saem de 180 + 100: 2 × 249,5 ÷ 280
    assert metrics.indice_quota(h).iloc[1] == pytest.approx(2.0 * 249.5 / 280.0)


@pytest.mark.parametrize("motor", [portfolio.simular_carteira, portfolio.simular_carteira_rotativa])
def test_com_corretagem_o_valor_deixa_de_escalar_com_o_aporte(motor):
    # nº190: a parte fixa tira a proporcionalidade que a interface usa no cenário bruto (nº26)
    d = painel_aleatorio()
    kw = dict(n=3, n_sims=4, seed_base=5, motor=motor, motor_kwargs={"corretagem": FIXA_10})
    um = monte_carlo.agregar_distribuicao(monte_carlo.rodar_monte_carlo(d, d.presente.copy(), selection.selecionar_aleatorio, m=100.0, **kw))
    dez = monte_carlo.agregar_distribuicao(monte_carlo.rodar_monte_carlo(d, d.presente.copy(), selection.selecionar_aleatorio, m=1000.0, **kw))
    assert not np.allclose(dez.to_numpy(), 10.0 * um.to_numpy())


def test_ordem_e_cada_ticker_com_valor_na_rodada_inclusive_o_aporte_em_posicao_existente():
    # nº190, auditoria da nº220: P0 compra T0 e T1 (parte 50: 40 + 10 de corretagem cada, 2 ordens). P1: o alvo vira
    # {T1, T2}: venda de T0 (40, paga 10: 1 ordem; ganho 40 − 10 − 50 = −20, sem imposto), caixa 100 + 30 = 130,
    # parte 65 para T1 (já na carteira: o aporte nela também é 1 ordem) e para T2: 3 ordens no mês.
    d = dados(np.full((2, 3), 10.0))
    r = portfolio.simular_carteira_rotativa(d, TODOS(2, 3), selecionar_por_periodo({"P0": [0, 1], "P1": [1, 2]}), n=2,
                                            m=100.0, seed=0, corretagem=FIXA_10, guardar_holdings=True)
    h = r.historico
    assert h["ordens_periodo"].tolist() == [2, 3]
    assert h["corretagem_periodo"].tolist() == pytest.approx([20.0, 30.0])
    assert h["imposto_pago_periodo"].sum() == 0.0
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T1": 9.5, "T2": 5.5})


@pytest.mark.parametrize("motor", [portfolio.simular_carteira, portfolio.simular_carteira_rotativa])
def test_corretagem_cobrada_uma_vez_no_valor_e_na_quota(motor):
    # preço constante, sem CDI: o patrimônio final é a soma dos aportes menos a corretagem (e o imposto) pagos, e a
    # quota de cada mês cai exatamente o custo do mês sobre o capital do instante dele, V(t) + custo (nº227) --
    # nenhum custo entra duas vezes
    T, K = 6, 4
    d = dados(np.full((T, K), 10.0))
    alvos = {f"P{t}": [t % K, (t + 1) % K] for t in range(T)}
    r = motor(d, TODOS(T, K), selecionar_por_periodo(alvos), n=2, m=100.0, seed=0, corretagem=FIXA_10)
    h = r.historico
    custo = h["corretagem_periodo"] + (h["imposto_pago_periodo"] if "imposto_pago_periodo" in h else 0.0)
    assert h["valor_carteira"].iloc[-1] == pytest.approx(h["aporte_periodo"].sum() - custo.sum())
    anterior = h["valor_carteira"].shift(1).iloc[1:]
    assert (h["valor_antes_aporte"].iloc[1:] - anterior).to_numpy() == pytest.approx(-custo.iloc[1:].to_numpy())
    v = h["valor_carteira"].iloc[1:].to_numpy()
    assert metrics.indice_quota(h).iloc[1:].to_numpy() == pytest.approx(np.cumprod(v / (v + custo.iloc[1:].to_numpy())))


def test_quota_nunca_passa_de_menos_100_por_cento_com_custo_maior_que_a_carteira():
    # nº226/nº227: carteira de 13 e uma rodada com 20 de corretagem (aporte 100). Pela regra antiga, (13 − 20) ÷ 13 − 1
    # = −154%: a quota ficava negativa. Medido contra o capital do instante (13 + 100), o mês perde 20 ÷ 113.
    h = pd.DataFrame({"valor_carteira": [13.0, 93.0], "valor_antes_aporte": [0.0, -7.0], "aporte_periodo": [13.0, 100.0],
                      "corretagem_periodo": [0.0, 20.0]})
    q = metrics.indice_quota(h)
    assert q.iloc[1] == pytest.approx(93.0 / 113.0)
    assert (q > 0).all()

