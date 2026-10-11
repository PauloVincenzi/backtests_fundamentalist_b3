"""Caracterização de `metrics` (decisão nº156) e da inferência de `robustez` (nº192), com valores calculados à mão."""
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


def test_indices_do_bootstrap_estacionario():
    rng = np.random.default_rng(3)
    idx = robustez.indices_bootstrap_estacionario(50, 2000, 12, rng)
    assert idx.shape == (2000, 50) and idx.min() >= 0 and idx.max() <= 49
    # dentro de um bloco o índice avança 1 (circular); um bloco novo abre com probabilidade 1/12
    continua = (idx[:, 1:] - idx[:, :-1]) % 50 == 1
    assert continua.mean() == pytest.approx(11 / 12, abs=0.01)
    idx2 = robustez.indices_bootstrap_estacionario(50, 2000, 12, np.random.default_rng(3))
    assert (idx == idx2).all()


def test_erro_padrao_hac_confere_com_a_conta_a_mao():
    x = np.array([0.01, -0.02, 0.03, 0.00, 0.02, -0.01])
    T, xc = len(x), x - x.mean()
    g = [np.sum(xc[l:] * xc[:T - l]) / T for l in range(3)]
    esperado = np.sqrt((g[0] + 2 * (1 - 1 / 3) * g[1] + 2 * (1 - 2 / 3) * g[2]) / T)
    assert robustez.erro_padrao_hac(x, defasagens=2) == pytest.approx(esperado)
    assert robustez.erro_padrao_hac(x, defasagens=0) == pytest.approx(np.sqrt(g[0] / T))
    # vetorizado: cada linha de uma matriz de réplicas é uma série
    m = np.vstack([x, 2 * x])
    assert robustez.erro_padrao_hac(m, defasagens=2) == pytest.approx([esperado, 2 * esperado])


def test_excesso_log_e_teste_com_excesso_claro():
    assert robustez.excesso_log([0.10], [0.05]).tolist() == pytest.approx([np.log(1.10) - np.log(1.05)])
    rng = np.random.default_rng(5)
    d = rng.normal(0.01, 0.03, 240)
    idx = robustez.indices_bootstrap_estacionario(240, 999, 12, np.random.default_rng(1))
    alto, baixo = robustez.teste_excesso(d, idx), robustez.teste_excesso(-d, idx)
    assert alto["excesso_anual"] == pytest.approx(12 * d.mean())
    assert alto["p_bootstrap"] < 0.01 and baixo["p_bootstrap"] > 0.99
    assert alto["ic95"][0] < alto["ic90"][0] < alto["excesso_anual"] < alto["ic90"][1] < alto["ic95"][1]
    assert alto["minimo_detectavel"] == pytest.approx((1.6448536 + 0.8416212) * alto["ep_anual"], rel=1e-6)
    # série constante: sem variância, sem teste (não um p inventado)
    assert np.isnan(robustez.teste_excesso(np.zeros(240), idx)["p_bootstrap"])


def _ar1(rng, phi, T, sd=0.03, media=0.0):
    e = rng.normal(0.0, sd, T + 50)
    x = np.empty_like(e)
    x[0] = e[0]
    for t in range(1, len(e)):
        x[t] = phi * x[t - 1] + e[t]
    return x[50:] + media


def test_tamanho_do_teste_sob_h0():
    # nº192: dado sintético sem excesso (AR(1), phi 0,2, comprimento da janela real), rejeição a 5% em 5% ± 2 pp
    rng = np.random.default_rng(11)
    idx = robustez.indices_bootstrap_estacionario(345, 499, 12, np.random.default_rng(1))
    p = np.array([robustez.teste_excesso(_ar1(rng, 0.2, 345), idx)["p_bootstrap"] for _ in range(600)])
    assert abs(np.mean(p <= 0.05) - 0.05) <= 0.02


def test_poder_detecta_excesso_conhecido():
    # excesso de 0,6% ao mês (7,2% ao ano) com desvio de 3% ao mês: o teste rejeita em quase toda amostra
    rng = np.random.default_rng(12)
    idx = robustez.indices_bootstrap_estacionario(345, 499, 12, np.random.default_rng(2))
    p = np.array([robustez.teste_excesso(_ar1(rng, 0.2, 345, media=0.006), idx)["p_bootstrap"] for _ in range(200)])
    assert np.mean(p <= 0.05) >= 0.80


def test_romano_wolf_e_holm_nunca_menos_conservadores_que_o_p_bruto():
    rng = np.random.default_rng(4)
    idx = robustez.indices_bootstrap_estacionario(200, 999, 12, np.random.default_rng(3))
    comum = rng.normal(0, 0.02, 200)
    familia = [robustez.teste_excesso(comum + rng.normal(m, 0.02, 200), idx) for m in (0.0, 0.002, 0.004, 0.006, -0.003)]
    t_obs = np.array([f["t"] for f in familia])
    t_estrela = np.column_stack([f["t_estrela"] for f in familia])
    brutos = np.array([f["p_bootstrap"] for f in familia])
    rw = robustez.romano_wolf(t_obs, t_estrela)
    assert (rw >= brutos - 1e-12).all()
    assert (robustez.holm(brutos) >= brutos - 1e-12).all()
    # família de 1: o ajuste não muda nada
    assert robustez.romano_wolf(t_obs[:1], t_estrela[:, :1])[0] == pytest.approx(brutos[0])
    assert robustez.holm(brutos[:1])[0] == pytest.approx(brutos[0])
    # monótono na ordem de t; NaN fica fora da família
    ordem = np.argsort(-t_obs)
    assert (np.diff(rw[ordem]) >= -1e-12).all()
    com_nan = robustez.romano_wolf(np.append(t_obs, np.nan), np.column_stack([t_estrela, np.zeros(999)]))
    assert np.isnan(com_nan[-1]) and com_nan[:-1] == pytest.approx(rw)


def test_holm_a_mao():
    assert robustez.holm([0.01, 0.04, 0.03]).tolist() == pytest.approx([0.03, 0.06, 0.06])


def test_aleatorizacao():
    dist = np.arange(1, 100) / 100  # 99 simulações: 0,01 ... 0,99
    p, pct = robustez.p_aleatorizacao(0.95, dist)
    assert p == pytest.approx((1 + 5) / 100) and pct == pytest.approx(94 / 99)
    p, pct = robustez.p_aleatorizacao(2.0, dist)
    assert p == pytest.approx(1 / 100) and pct == 1.0
    assert np.isnan(robustez.p_aleatorizacao(np.nan, dist)[0])


def test_cagr_de_retornos_e_metades():
    assert robustez._cagr_de_retornos(np.array([0.1, 0.1, 0.1, 0.1]), periodos_por_ano=4) == pytest.approx(1.1 ** 4 - 1)
    assert robustez._cagr_de_retornos(np.array([-1.0, 0.5])) == -1.0
    assert robustez.dividir_periodos_meio(["a", "b", "c", "d", "e"]) == (["a", "b"], ["c", "d", "e"])


def test_cagr_de_razao_negativa_e_nan_e_nao_complexo():
    # nº226: uma quota negativa (mês com custo maior que a carteira) daria (−x)^(1/anos), um número complexo, que
    # contaminava a coluna inteira da tabela de resumo
    import pandas as pd

    from engine import estudo, metrics

    assert np.isnan(metrics.cagr(1.0, -0.5, 24, periodos_por_ano=12))
    assert not isinstance(metrics.cagr(1.0, 2.0, 24, periodos_por_ano=12), complex)
    assert np.isnan(estudo._cagr_quota(pd.Series([1.0, -0.3, -0.4])))
    linha = estudo._linha_metricas(pd.Series([1.0, -0.8, -0.9, -1.0]), pd.Series([0.0, 0.01, 0.01, 0.01]))
    assert np.isnan(linha["CAGR"]) and not any(isinstance(v, complex) for v in linha.values())
