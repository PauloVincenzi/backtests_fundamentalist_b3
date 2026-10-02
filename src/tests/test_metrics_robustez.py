"""Caracterização de `metrics` e `robustez` (decisão nº156), com valores calculados à mão."""
import numpy as np
import pandas as pd
import pytest

from engine import metrics, robustez


def _historico(valor_antes, valor_carteira, aporte=None):
    T = len(valor_antes)
    h = pd.DataFrame({
        "valor_antes_aporte": valor_antes,
        "valor_carteira": valor_carteira,
        "aporte_acumulado": aporte if aporte is not None else [100.0 * (t + 1) for t in range(T)],
    }, index=pd.Index([f"P{t}" for t in range(T)], name="periodo"))
    return h


def test_retorno_por_periodo_isola_o_aporte():
    h = _historico([0.0, 110.0, 231.0], [100.0, 210.0, 331.0])
    r = metrics.serie_retorno_periodo(h)
    assert r.tolist() == pytest.approx([0.0, 0.10, 0.10])
    assert metrics.indice_quota(h).tolist() == pytest.approx([1.0, 1.10, 1.21])
    assert metrics.indice_quota(h, base=100.0).iloc[-1] == pytest.approx(121.0)


def test_indice_quota_monte_carlo_e_agregacao_larga():
    h0 = _historico([0.0, 110.0], [100.0, 210.0]).assign(sim=0)
    h1 = _historico([0.0, 90.0], [100.0, 190.0]).assign(sim=1)
    quotas = metrics.indice_quota_monte_carlo(pd.concat([h0, h1]))
    assert quotas.loc["P1"].tolist() == pytest.approx([1.10, 0.90])
    agg = metrics.agregar_distribuicao_larga(quotas)
    assert agg.loc["P1", "mediana"] == pytest.approx(1.0)


def test_cagr():
    assert metrics.cagr(1.0, 2.0, 8) == pytest.approx(2 ** 0.5 - 1)
    assert np.isnan(metrics.cagr(0.0, 2.0, 8))
    assert np.isnan(metrics.cagr(1.0, 2.0, 0))


def test_taxa_retorno_com_aportes_resolve_o_valor_futuro():
    m, n, r = 100.0, 12, 0.02
    vf = m * ((1 + r) ** n - 1) / r
    assert metrics.taxa_retorno_anualizada_aportes(m, n, vf) == pytest.approx((1 + r) ** 4 - 1, rel=1e-9)
    # perto de r = 0 a bissecção para em ~1e-8 (precisão do método, não erro)
    assert metrics.taxa_retorno_anualizada_aportes(m, 4, 400.0) == pytest.approx(0.0, abs=1e-7)
    assert np.isnan(metrics.taxa_retorno_anualizada_aportes(m, 4, 0.0))


def test_valor_com_aportes_e_rentabilidade_acumulada():
    ret = pd.Series({"P0": 0.10, "P1": np.nan, "P2": -0.5})
    v = metrics.valor_com_aportes(ret, 100.0, ["P0", "P1", "P2"])
    # nº176: o aporte entra no fim do período e só rende a partir do seguinte, como na carteira
    assert v.tolist() == pytest.approx([100.0, 200.0, 200.0])
    h = _historico([0, 0, 0], [110.0, 210.0, 155.0], aporte=[100.0, 200.0, 300.0])
    assert metrics.rentabilidade_acumulada(h).tolist() == pytest.approx([0.10, 0.05, 155 / 300 - 1])


def test_volatilidade_e_drawdown():
    r = pd.Series([0.01, -0.01, 0.02])
    assert metrics.volatilidade_anualizada(r) == pytest.approx(r.std(ddof=1) * 2)
    indice = pd.Series([1.0, 1.2, 0.9, 1.3])
    assert metrics.drawdown(indice).tolist() == pytest.approx([0.0, 0.0, -0.25, 0.0])
    assert metrics.max_drawdown(indice) == pytest.approx(-0.25)


def test_sharpe_sortino_calmar():
    r = pd.Series([0.0, 0.03, 0.01, 0.05], index=["P0", "P1", "P2", "P3"])
    rf = pd.Series([0.01, 0.01, 0.01, 0.01], index=r.index)
    # excesso (sem o 1º período) = [0.02, 0.00, 0.04]: média 0.02, desvio 0.02 -> 1 x sqrt(4) = 2
    assert metrics.sharpe_ratio(r, rf) == pytest.approx(2.0)
    r2 = pd.Series([0.0, 0.03, 0.0, 0.05], index=r.index)
    # excesso = [0.02, -0.01, 0.04]; downside = sqrt(0.0001 / 3)
    esperado = (np.mean([0.02, -0.01, 0.04]) / np.sqrt(0.0001 / 3)) * 2
    assert metrics.sortino_ratio(r2, rf) == pytest.approx(esperado)
    assert metrics.calmar_ratio(0.10, -0.20) == pytest.approx(0.5)
    assert np.isnan(metrics.calmar_ratio(0.10, 0.0))


def test_janelas_moveis_e_blocos():
    indice = pd.Series([1.0, 1.1, 1.21, 1.331], index=["P0", "P1", "P2", "P3"])
    jm = metrics.janelas_moveis(indice, 2)
    # 1ª janela começa na base 1.0: trecho [1.0, 1.0, 1.1]
    assert jm["fim"].tolist() == ["P1", "P2", "P3"]
    assert jm["retorno_periodo"].tolist() == pytest.approx([0.10, 0.21, 0.21])
    assert jm["retorno_anualizado"].tolist() == pytest.approx([1.1 ** 2 - 1, 1.21 ** 2 - 1, 1.21 ** 2 - 1])
    blocos = metrics.retornos_por_bloco(indice, 2)
    assert blocos["fim"].tolist() == ["P1", "P3"]
    assert blocos["retorno_periodo"].tolist() == pytest.approx([0.10, 1.331 / 1.1 - 1])
    resumo = metrics.resumo_distribuicao_janela_movel(jm)
    assert resumo["mediana"] == pytest.approx(1.21 ** 2 - 1)
    assert set(metrics.tabela_janelas_todas(pd.Series(np.linspace(1, 2, 20)))) == {1, 2, 4}


def test_bootstrap_de_blocos_indices():
    rng = np.random.default_rng(3)
    idx = robustez.bootstrap_bloco_indices(10, 4, 5, rng)
    assert idx.shape == (5, 10)
    assert idx.min() >= 0 and idx.max() <= 9
    # dentro de cada bloco os índices são consecutivos (circular)
    assert ((idx[:, 1] - idx[:, 0]) % 10 == 1).all()
    idx2 = robustez.bootstrap_bloco_indices(10, 4, 5, np.random.default_rng(3))
    assert (idx == idx2).all()


def test_cagr_de_retornos_e_intervalo():
    assert robustez._cagr_de_retornos(np.array([0.1, 0.1, 0.1, 0.1])) == pytest.approx(1.1 ** 4 - 1)
    assert robustez._cagr_de_retornos(np.array([-1.0, 0.5])) == -1.0
    constantes = pd.Series([0.02] * 16)
    ic = robustez.intervalo_confianca_cagr(constantes, n_bootstrap=200)
    assert ic["cagr_pontual"] == pytest.approx(1.02 ** 4 - 1)
    assert ic["ic_inferior"] == pytest.approx(ic["ic_superior"])
    assert ic["n_periodos"] == 16
    a = robustez.intervalo_confianca_cagr(pd.Series(np.random.default_rng(1).normal(0.01, 0.05, 40)), seed=5)
    b = robustez.intervalo_confianca_cagr(pd.Series(np.random.default_rng(1).normal(0.01, 0.05, 40)), seed=5)
    assert a == b


def test_bootstrap_contra_benchmark():
    bench = pd.Series(np.random.default_rng(2).normal(0.01, 0.05, 32))
    melhor = robustez.teste_bootstrap_vs_benchmark(bench + 0.01, bench, n_bootstrap=300)
    pior = robustez.teste_bootstrap_vs_benchmark(bench - 0.01, bench, n_bootstrap=300)
    assert melhor["p_valor_unilateral"] == 0.0 and melhor["diferenca_cagr_pontual"] > 0
    assert pior["p_valor_unilateral"] == 1.0 and pior["diferenca_cagr_pontual"] < 0


def test_bonferroni_e_metades():
    c = robustez.correcao_bonferroni({"a": 0.01, "b": 0.2, "c": 0.5})
    assert c["a"]["p_valor_ajustado"] == pytest.approx(0.03)
    assert c["c"]["p_valor_ajustado"] == 1.0
    assert c["b"]["n_testes"] == 3
    assert robustez.dividir_periodos_meio(["a", "b", "c", "d", "e"]) == (["a", "b"], ["c", "d", "e"])
