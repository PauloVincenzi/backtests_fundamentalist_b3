"""
Caracterização de `portfolio.simular_carteira` e `portfolio.simular_carteira_rotativa`
(decisão nº156). Cada caso tem a resposta calculada à mão no comentário; o
contrato é o comportamento do motor antes da troca da fonte de dado.
"""
import numpy as np
import pytest

from engine import portfolio
from sintetico import dados, painel_aleatorio, selecionar_por_periodo, selecionar_primeiros

TODOS = lambda T, K: np.ones((T, K), dtype=bool)  # noqa: E731


# ---------------------------------------------------------------------------
# simular_carteira (nunca vende)
# ---------------------------------------------------------------------------


def test_aporte_dividido_igualmente_e_acumulado():
    # preço constante 10, 2 ativos, N=2, M=100: cada rodada compra 5 unidades de cada.
    d = dados(np.full((3, 2), 10.0))
    r = portfolio.simular_carteira(d, TODOS(3, 2), selecionar_primeiros, n=2, m=100.0, seed=0, guardar_holdings=True)
    h = r.historico
    assert h["valor_antes_aporte"].tolist() == [0.0, 100.0, 200.0]
    assert h["valor_carteira"].tolist() == [100.0, 200.0, 300.0]
    assert h["aporte_acumulado"].tolist() == [100.0, 200.0, 300.0]
    assert h["n_selecionados"].tolist() == [2, 2, 2]
    assert r.holdings_por_periodo["P2"] == {"T0": 15.0, "T1": 15.0}
    assert r.selecionados_por_periodo["P0"] == ["T0", "T1"]


def test_dividendo_reinvestido_entra_no_caixa_da_rodada():
    # t0 compra 10 un. a 10. t1: provento 1/ação -> 10; caixa 100 + 10 = 110 -> +11 un. -> 21 un. x 10 = 210.
    d = dados(np.full((2, 1), 10.0), dividendo=[[0.0], [1.0]])
    r = portfolio.simular_carteira(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0)
    assert r.historico["dividendos_periodo"].tolist() == [0.0, 10.0]
    assert r.historico["valor_carteira"].tolist() == [100.0, 210.0]


def test_provento_reinvestido_conta_como_rendimento_no_indice_de_quota():
    # decisão nº168: preço parado em 10 e provento de 10% no t1. Reinvestido, o
    # índice de quota sobe 10% (o provento é rendimento, não aporte); retirado, 0%.
    from engine import metrics

    d = dados(np.full((2, 1), 10.0), dividendo=[[0.0], [1.0]])
    com = portfolio.simular_carteira(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0)
    sem = portfolio.simular_carteira(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0, reinvestir_dividendos=False)
    assert com.historico["valor_antes_aporte"].tolist() == [0.0, 110.0]
    assert metrics.indice_quota(com.historico).tolist() == pytest.approx([1.0, 1.10])
    assert metrics.indice_quota(sem.historico).tolist() == pytest.approx([1.0, 1.0])
    rot = portfolio.simular_carteira_rotativa(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0)
    assert metrics.indice_quota(rot.historico).tolist() == pytest.approx([1.0, 1.10])


def test_dividendo_nao_reinvestido_e_registrado_e_descartado():
    # mesmo caso, reinvestir_dividendos=False: o provento é registrado, mas não entra no caixa -> 20 un. -> 200.
    d = dados(np.full((2, 1), 10.0), dividendo=[[0.0], [1.0]])
    r = portfolio.simular_carteira(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0, reinvestir_dividendos=False)
    assert r.historico["dividendos_periodo"].tolist() == [0.0, 10.0]
    assert r.historico["valor_carteira"].tolist() == [100.0, 200.0]


def test_deslistagem_zera_a_posicao():
    # t0 compra T1 (10 un.), t1 compra T0, t2 T1 deixa de estar presente -> perde as 10 un.
    d = dados(np.full((3, 2), 10.0), presente=[[1, 1], [1, 1], [1, 0]])
    mascara = np.array([[0, 1], [1, 0], [1, 0]], dtype=bool)
    r = portfolio.simular_carteira(d, mascara, selecionar_primeiros, n=1, m=100.0, seed=0)
    h = r.historico
    assert h["valor_antes_aporte"].tolist() == [0.0, 100.0, 100.0]
    assert h["valor_carteira"].tolist() == [100.0, 200.0, 200.0]
    assert h["n_ativos_carteira"].tolist() == [1, 2, 1]


def test_caixa_ocioso_sem_remuneracao():
    # t0 sem elegível: o aporte fica parado; t1 aplica 100 + 100.
    d = dados(np.full((3, 1), 10.0))
    mascara = np.array([[0], [1], [1]], dtype=bool)
    r = portfolio.simular_carteira(d, mascara, selecionar_primeiros, n=1, m=100.0, seed=0)
    h = r.historico
    assert h["caixa_ocioso_fim_periodo"].tolist() == [100.0, 0.0, 0.0]
    assert h["valor_carteira"].tolist() == [100.0, 200.0, 300.0]
    assert h["juros_caixa_periodo"].tolist() == [0.0, 0.0, 0.0]


def test_caixa_ocioso_remunerado_pelo_cdi():
    # t1: caixa 100 rende 5% -> 105; aplica 100 + 105 = 205.
    d = dados(np.full((3, 1), 10.0))
    mascara = np.array([[0], [1], [1]], dtype=bool)
    cdi = np.array([0.0, 0.05, 0.05])
    r = portfolio.simular_carteira(d, mascara, selecionar_primeiros, n=1, m=100.0, seed=0, remunerar_caixa_cdi=cdi)
    h = r.historico
    assert h["juros_caixa_periodo"].tolist() == pytest.approx([0.0, 5.0, 0.0])
    assert h["valor_antes_aporte"].tolist() == pytest.approx([0.0, 105.0, 205.0])
    assert h["valor_carteira"].tolist() == pytest.approx([100.0, 205.0, 305.0])


def test_preco_marcacao_so_afeta_a_marcacao():
    # preço real 10 -> 20; marcação congelada em 10. t1 compra a 20 (5 un.), marca 15 un. a 10 = 150.
    d = dados([[10.0], [20.0]])
    marcacao = np.array([[10.0], [10.0]])
    com = portfolio.simular_carteira(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0, preco_marcacao=marcacao)
    sem = portfolio.simular_carteira(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0)
    assert com.historico["valor_antes_aporte"].tolist() == [0.0, 100.0]
    assert com.historico["valor_carteira"].tolist() == [100.0, 150.0]
    assert sem.historico["valor_carteira"].tolist() == [100.0, 300.0]


def test_fator_de_continuidade_preserva_o_valor():
    # desdobramento 2:1 no t1: preço 10 -> 5, unidades 10 -> 20; valor antes do aporte continua 100.
    d = dados([[10.0], [5.0]], fator=[[1.0], [2.0]])
    r = portfolio.simular_carteira(d, TODOS(2, 1), selecionar_primeiros, n=1, m=100.0, seed=0)
    assert r.historico["valor_antes_aporte"].tolist() == [0.0, 100.0]


def test_selecao_aleatoria_reprodutivel_pela_seed():
    from engine import selection

    d = painel_aleatorio()
    mascara = d.presente.copy()
    a = portfolio.simular_carteira(d, mascara, selection.selecionar_aleatorio, n=3, m=100.0, seed=11)
    b = portfolio.simular_carteira(d, mascara, selection.selecionar_aleatorio, n=3, m=100.0, seed=11)
    c = portfolio.simular_carteira(d, mascara, selection.selecionar_aleatorio, n=3, m=100.0, seed=12)
    assert a.historico.equals(b.historico)
    assert not a.historico["valor_carteira"].equals(c.historico["valor_carteira"])


# ---------------------------------------------------------------------------
# simular_carteira_rotativa (vende ao sair do critério, paga imposto)
# ---------------------------------------------------------------------------


def test_imposto_liquidado_com_compensacao_de_prejuizo():
    assert portfolio._liquidar_imposto_periodo(100.0, 30.0, 0.15) == pytest.approx((10.5, 70.0, 0.0))
    assert portfolio._liquidar_imposto_periodo(20.0, 50.0, 0.15) == pytest.approx((0.0, 0.0, 30.0))
    assert portfolio._liquidar_imposto_periodo(-40.0, 10.0, 0.15) == pytest.approx((0.0, 0.0, 50.0))


def test_rotativa_vende_quem_sai_e_paga_imposto_sobre_o_ganho():
    # t0 compra T0 (10 un., custo 100). t1: T0 vale 20 -> venda 200, ganho 100, imposto 15;
    # caixa 100 + 185 = 285 -> T1 a 10 = 28,5 un.
    d = dados([[10.0, 10.0], [20.0, 10.0]])
    sel = selecionar_por_periodo({"P0": [0], "P1": [1]})
    r = portfolio.simular_carteira_rotativa(d, TODOS(2, 2), sel, n=1, m=100.0, seed=0, guardar_holdings=True)
    h = r.historico
    assert h["valor_vendido_bruto_periodo"].tolist() == [0.0, 200.0]
    assert h["ganho_liquido_realizado_periodo"].tolist() == [0.0, 100.0]
    assert h["imposto_pago_periodo"].tolist() == pytest.approx([0.0, 15.0])
    assert h["valor_carteira"].tolist() == pytest.approx([100.0, 285.0])
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T1": 28.5})


def test_rotativa_compensa_prejuizo_acumulado():
    # t1 vende T0 com perda de 50 (prejuízo 50); t2 vende T1 com ganho de 150: base 100, imposto 15.
    d = dados([[10.0, 10.0], [5.0, 10.0], [5.0, 20.0]])
    sel = selecionar_por_periodo({"P0": [0], "P1": [1], "P2": [0]})
    r = portfolio.simular_carteira_rotativa(d, TODOS(3, 2), sel, n=1, m=100.0, seed=0)
    h = r.historico
    assert h["prejuizo_acumulado_fim_periodo"].tolist() == pytest.approx([0.0, 50.0, 0.0])
    assert h["imposto_pago_periodo"].tolist() == pytest.approx([0.0, 0.0, 15.0])
    assert h["ganho_liquido_realizado_periodo"].tolist() == pytest.approx([0.0, 0.0, 100.0])
    assert h["valor_carteira"].tolist() == pytest.approx([100.0, 150.0, 385.0])


def test_rotativa_deslistagem_vira_prejuizo_sem_imposto():
    d = dados([[10.0, 10.0], [0.0, 10.0]], presente=[[1, 1], [0, 1]])
    sel = selecionar_por_periodo({"P0": [0], "P1": [1]})
    r = portfolio.simular_carteira_rotativa(d, TODOS(2, 2), sel, n=1, m=100.0, seed=0)
    h = r.historico
    assert h["perda_delistagem_periodo"].tolist() == [0.0, 100.0]
    assert h["prejuizo_acumulado_fim_periodo"].tolist() == [0.0, 100.0]
    assert h["imposto_pago_periodo"].tolist() == [0.0, 0.0]


def test_rotativa_saida_neutra_vende_pelo_custo():
    # mesmo caso do imposto, mas a saída de T0 em t1 é neutra: venda = custo (100), ganho 0, imposto 0.
    d = dados([[10.0, 10.0], [20.0, 10.0]])
    sel = selecionar_por_periodo({"P0": [0], "P1": [1]})
    neutra = np.array([[0, 0], [1, 0]], dtype=bool)
    r = portfolio.simular_carteira_rotativa(d, TODOS(2, 2), sel, n=1, m=100.0, seed=0, mascara_saida_neutra=neutra)
    h = r.historico
    assert h["valor_vendido_bruto_periodo"].tolist() == [0.0, 100.0]
    assert h["imposto_pago_periodo"].tolist() == [0.0, 0.0]
    assert h["valor_carteira"].tolist() == pytest.approx([100.0, 200.0])


def test_rotativa_mantem_quem_continua_no_alvo_e_divide_o_caixa():
    # t1 alvo {T0, T1}: T0 continua (não vende), caixa 100 dividido em 50/50.
    d = dados(np.full((2, 2), 10.0))
    sel = selecionar_por_periodo({"P0": [0], "P1": [0, 1]})
    r = portfolio.simular_carteira_rotativa(d, TODOS(2, 2), sel, n=2, m=100.0, seed=0, guardar_holdings=True)
    assert r.historico["valor_vendido_bruto_periodo"].tolist() == [0.0, 0.0]
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 15.0, "T1": 5.0})
