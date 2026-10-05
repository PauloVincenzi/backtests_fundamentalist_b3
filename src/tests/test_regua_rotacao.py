"""
A régua do F (decisão nº181): todo estudo com o motor rotativo ganha a variante
`ROT_ref` — o mesmo motor, N e imposto, com a ordem do ranking sorteada a cada
rodada, em Monte Carlo — e as tabelas a usam como referência.
"""
import pytest

from engine import data_io, estudo


def test_variante_rotacao_sorteada_usa_o_motor_rotativo_e_sorteio():
    v = estudo.variante_rotacao_sorteada()
    assert v.chave == estudo.CHAVE_ROTACAO and v.mecanismo == "rotativa" and not v.deterministico
    assert v.familia == "referencia" and v.chave in estudo.CHAVES_REFERENCIA


@pytest.mark.dados
def test_estudo_rotativo_ganha_a_regua_e_as_tabelas_a_usam(tmp_path):
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/base_final não existe neste ambiente")
    from engine import config

    cfg = config.ConfigBacktest(estudo="F", n=5, aporte_anual=4000.0, seed_base=1, n_sims=4,
                                periodo_inicio="2019-01", periodo_fim="2020-12", mecanismo_carteira="rotativa",
                                aliquota_ganho_capital=0.15, extra={"tipo": "ranking_rotativo", "metricas": ["P_L"]})
    res = estudo.rodar_estudo(cfg, cenarios=[("Q", "carteira")])
    chaves = [v.chave for v in res.simuladas()]
    assert chaves == ["P_L", estudo.CHAVE_REFERENCIA, estudo.CHAVE_ROTACAO]
    rot = res.r(estudo.CHAVE_ROTACAO, "Q_carteira")
    assert rot.n_sims == 4
    # a régua gira de verdade: vende o que não foi sorteado de novo e paga imposto pelo mesmo motor do F
    h = rot.ilustrativa.historico
    assert h["valor_vendido_bruto_periodo"].sum() > 0 and "imposto_pago_periodo" in h
    resumo = estudo.tabela_resumo(res)
    cagr = resumo["CAGR"]
    exc = resumo.loc[("Q_carteira", "P/L"), "Excesso de CAGR sobre a rotação sorteada"]
    assert exc == pytest.approx(cagr[("Q_carteira", "P/L")] - cagr[("Q_carteira", "Rotação sorteada (motor do F)")])
    rob = estudo.tabela_robustez(res, "Rotação sorteada")
    assert ("Q_carteira", "P/L") in rob.index and ("Q_carteira", "Rotação sorteada (motor do F)") not in rob.index
    estudo.exportar_resultados(res, tmp_path)
    assert (tmp_path / "robustez_vs_rotacao.csv").exists()

    # estudo que nunca vende não ganha a régua
    cfg_e = config.ConfigBacktest(estudo="E", n=5, aporte_anual=4000.0, seed_base=1, n_sims=2,
                                  periodo_inicio="2019-01", periodo_fim="2019-12", extra={"tipo": "ranking", "metricas": ["P_L"]})
    res_e = estudo.rodar_estudo(cfg_e, cenarios=[("Q", "carteira")], contexto=None)
    assert estudo.CHAVE_ROTACAO not in [v.chave for v in res_e.variantes]
