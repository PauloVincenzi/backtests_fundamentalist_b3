"""Caracterização de `selection` e `monte_carlo` (decisão nº156)."""
import numpy as np
import pandas as pd
import pytest

from engine import monte_carlo, portfolio, selection
from sintetico import painel_aleatorio, selecionar_primeiros


def test_aleatorio_sorteia_min_n_universo_sem_repeticao():
    idx = np.array([3, 5, 8, 9])
    rng = np.random.default_rng(0)
    escolhidos = selection.selecionar_aleatorio(idx, 10, rng)
    assert sorted(escolhidos.tolist()) == [3, 5, 8, 9]
    escolhidos = selection.selecionar_aleatorio(idx, 2, np.random.default_rng(0))
    assert len(set(escolhidos.tolist())) == 2 and set(escolhidos.tolist()) <= {3, 5, 8, 9}
    assert selection.selecionar_aleatorio(np.array([], dtype=int), 3, rng).size == 0


def test_aleatorio_reprodutivel_pela_seed():
    idx = np.arange(50)
    a = selection.selecionar_aleatorio(idx, 7, np.random.default_rng(42))
    b = selection.selecionar_aleatorio(idx, 7, np.random.default_rng(42))
    assert a.tolist() == b.tolist()


def test_ranking_maior_primeiro_ignora_nan_e_desempata_pelo_indice():
    ranking = {"P0": np.array([3.0, np.nan, 5.0, 1.0, 5.0])}
    idx = np.arange(5)
    rng = np.random.default_rng(0)
    assert selection.selecionar_top_n_ranking(idx, 2, rng, "P0", ranking_por_periodo=ranking).tolist() == [2, 4]
    assert selection.selecionar_top_n_ranking(idx, 3, rng, "P0", ranking_por_periodo=ranking).tolist() == [2, 4, 0]
    # N maior que os válidos: só os 4 com valor
    assert selection.selecionar_top_n_ranking(idx, 10, rng, "P0", ranking_por_periodo=ranking).tolist() == [2, 4, 0, 3]
    # só entre os disponíveis
    assert selection.selecionar_top_n_ranking(np.array([0, 1, 3]), 5, rng, "P0", ranking_por_periodo=ranking).tolist() == [0, 3]
    assert selection.selecionar_top_n_ranking(np.array([1]), 5, rng, "P0", ranking_por_periodo=ranking).size == 0


def test_monte_carlo_empilha_simulacoes_com_seeds_consecutivas():
    d = painel_aleatorio()
    mascara = d.presente.copy()
    mc = monte_carlo.rodar_monte_carlo(d, mascara, selection.selecionar_aleatorio, n=3, m=100.0, n_sims=4, seed_base=10)
    T = len(d.periodos)
    assert len(mc) == 4 * T
    assert sorted(mc["sim"].unique().tolist()) == [0, 1, 2, 3]
    for i in range(4):
        esperado = portfolio.simular_carteira(d, mascara, selection.selecionar_aleatorio, n=3, m=100.0, seed=10 + i)
        obtido = mc[mc["sim"] == i].drop(columns="sim")
        pd.testing.assert_frame_equal(obtido, esperado.historico)


def test_monte_carlo_deterministico_da_simulacoes_identicas():
    d = painel_aleatorio()
    mc = monte_carlo.rodar_monte_carlo(d, d.presente.copy(), selecionar_primeiros, n=2, m=100.0, n_sims=3)
    largo = mc.pivot_table(index="periodo", columns="sim", values="valor_carteira")
    assert np.allclose(largo.to_numpy(), largo.iloc[:, [0]].to_numpy())


def test_monte_carlo_repassa_motor_e_kwargs():
    d = painel_aleatorio(com_deslistagem=False)
    mc = monte_carlo.rodar_monte_carlo(
        d, d.presente.copy(), selection.selecionar_aleatorio, n=2, m=100.0, n_sims=2,
        motor=portfolio.simular_carteira_rotativa, motor_kwargs={"aliquota_ganho_capital": 0.0},
    )
    assert "imposto_pago_periodo" in mc.columns
    assert (mc["imposto_pago_periodo"] == 0.0).all()


def test_agregar_distribuicao_mediana_p10_p90():
    mc = pd.DataFrame({
        "periodo": ["P0"] * 5 + ["P1"] * 5,
        "valor_carteira": [1, 2, 3, 4, 5, 10, 20, 30, 40, 50],
        "sim": list(range(5)) * 2,
    }).set_index("periodo")
    agg = monte_carlo.agregar_distribuicao(mc)
    assert agg.loc["P0", "mediana"] == 3
    assert agg.loc["P1", "p10"] == pytest.approx(np.quantile([10, 20, 30, 40, 50], 0.10))
    assert agg.loc["P1", "p90"] == pytest.approx(np.quantile([10, 20, 30, 40, 50], 0.90))
