"""
Linearidade em M — a propriedade em que a interface se apoia (decisão nº26):
cada cenário é calculado com aporte 1 e o navegador multiplica pelo aporte real.
O teste fica no núcleo (Monte Carlo + agregação), que é o que a exportação
chama; vale para qualquer camada de interface (decisão nº156).
"""
import numpy as np
import pytest

from engine import metrics, monte_carlo, portfolio, selection
from sintetico import painel_aleatorio


@pytest.mark.parametrize("motor", [portfolio.simular_carteira, portfolio.simular_carteira_rotativa])
def test_valor_escala_com_o_aporte_e_quota_nao_muda(motor):
    d = painel_aleatorio()
    mascara = d.presente.copy()
    kw = dict(n=3, n_sims=6, seed_base=5, motor=motor, remunerar_caixa_cdi=np.full(len(d.periodos), 0.01))
    um = monte_carlo.rodar_monte_carlo(d, mascara, selection.selecionar_aleatorio, m=1.0, **kw)
    sete = monte_carlo.rodar_monte_carlo(d, mascara, selection.selecionar_aleatorio, m=7.5, **kw)
    v1 = monte_carlo.agregar_distribuicao(um, "valor_carteira")
    v7 = monte_carlo.agregar_distribuicao(sete, "valor_carteira")
    assert np.allclose(v7.to_numpy(), 7.5 * v1.to_numpy(), rtol=1e-12, atol=1e-9)
    q1 = metrics.agregar_distribuicao_larga(metrics.indice_quota_monte_carlo(um))
    q7 = metrics.agregar_distribuicao_larga(metrics.indice_quota_monte_carlo(sete))
    assert np.allclose(q1.to_numpy(), q7.to_numpy(), rtol=1e-12, equal_nan=True)


def test_dividendos_e_caixa_tambem_escalam():
    d = painel_aleatorio()
    um = portfolio.simular_carteira(d, d.presente.copy(), selection.selecionar_aleatorio, n=2, m=1.0, seed=3)
    dez = portfolio.simular_carteira(d, d.presente.copy(), selection.selecionar_aleatorio, n=2, m=10.0, seed=3)
    for coluna in ("valor_carteira", "valor_antes_aporte", "dividendos_periodo", "caixa_ocioso_fim_periodo"):
        assert np.allclose(dez.historico[coluna].to_numpy(), 10.0 * um.historico[coluna].to_numpy())
