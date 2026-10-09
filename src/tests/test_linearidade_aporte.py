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


@pytest.mark.dados
def test_no_bruto_o_aporte_nao_muda_a_quota_com_o_dado_real():
    # nº218 (item 1.4 da auditoria): no custo bruto, R$ 4.000 e R$ 60.000 por ano dão a mesma quota e um valor 15× maior,
    # nas réguas aleatórias (A_ref, ROT_ref) e nos dois motores do ranking (E e F) -- é o que deixa os cenários brutos
    # serem calculados num aporte só e reescalados pela interface
    import dataclasses
    from pathlib import Path

    from engine import config, data_io, estudo
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/base_final não existe neste ambiente")
    raiz = Path(__file__).resolve().parents[2]
    cfg = config.ConfigBacktest.carregar_yaml(raiz / "cases" / "F_rotacao_valuation" / "config.yaml", n_sims=4)
    ctx = estudo.preparar_contexto(cfg)
    ctx60 = estudo.Contexto(cfg=dataclasses.replace(cfg, aporte_anual=60000.0), universo=ctx.universo, mercado=ctx.mercado,
                            periodos=ctx.periodos, inicio_metricas=ctx.inicio_metricas, _dados=ctx._dados)
    variantes = [estudo.variante_referencia(), estudo.variante_rotacao_sorteada(), estudo.variante_ranking("P_L", "rotativa"),
                 estudo.variante_ranking("P_L", "nunca_vende")]
    for freq, trat in (("Q", "carteira"), ("M", "acao"), ("Q", "nenhum")):
        for v in variantes:
            r4 = estudo.rodar_variante(ctx, v, freq, trat, 10, guardar_holdings=False)
            r60 = estudo.rodar_variante(ctx60, v, freq, trat, 10, guardar_holdings=False)
            assert np.allclose(r60.quota.to_numpy(float), r4.quota.to_numpy(float), rtol=1e-9, equal_nan=True), (v.chave, freq, trat)
            assert np.allclose(r60.valor.to_numpy(float), 15.0 * r4.valor.to_numpy(float), rtol=1e-9, equal_nan=True), (v.chave, freq, trat)
