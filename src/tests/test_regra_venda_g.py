"""
A regra de venda do Estudo G (nº220) no motor rotativo, com respostas conhecidas: banda de k·N e permanência mínima.
Cada teste falharia com a regra do F (vende quem sai do top N, sem prazo).
"""
from pathlib import Path

import numpy as np
import pytest

from engine import config, deslistagem, estudo, monte_carlo, portfolio, selection
from sintetico import dados, painel_aleatorio

RAIZ = Path(__file__).resolve().parents[2]


def ranking(mapa: dict):
    """Seleção por ranking fixo por período: `mapa[periodo]` = índices em ordem; devolve os n primeiros disponíveis."""

    def selecionar(idx, n, rng, periodo):
        disponiveis = set(int(i) for i in idx)
        return np.asarray([i for i in mapa[periodo] if i in disponiveis][:n], dtype=int)

    return selecionar


def rodar(preco, mapa, n, regra, presente=None, **kw):
    d = dados(preco, presente=presente, periodos=list(mapa), **kw)
    T, K = d.preco.shape
    return portfolio.simular_carteira_rotativa(d, np.ones((T, K), dtype=bool) if presente is None else np.asarray(presente),
                                               ranking(mapa), n=n, m=100.0, seed=0, guardar_holdings=True, regra_venda=regra)


def test_regra_padrao_e_o_f_bit_a_bit():
    # sem regra, com a regra padrão explícita e com banda 1 e prazo 0: a mesma simulação, número a número
    d = painel_aleatorio(T=24, K=8, seed=11)
    mascara = d.presente.copy()
    kw = dict(n=3, n_sims=5, seed_base=3, motor=portfolio.simular_carteira_rotativa, remunerar_caixa_cdi=np.full(24, 0.005))
    base = monte_carlo.rodar_monte_carlo(d, mascara, selection.selecionar_aleatorio, m=100.0, **kw)
    explicita = monte_carlo.rodar_monte_carlo(d, mascara, selection.selecionar_aleatorio, m=100.0,
                                              motor_kwargs={"regra_venda": portfolio.RegraVenda(1, 0)}, **kw)
    assert base.equals(explicita)
    assert portfolio.RegraVenda().padrao and not portfolio.RegraVenda(2, 12).padrao


def test_dentro_da_banda_nao_vende():
    # N = 1, banda 2 (top 2), sem prazo: T0 comprado em P0; em P1 cai para 2º (dentro da banda) e fica; o alvo já tem N
    # empresas (a mantida), então T1, o 1º do ranking, não entra e T0 recebe o caixa todo. Com a regra do F, T0 seria
    # vendido e o caixa todo iria para T1.
    mapa = {"P0": [0, 1, 2], "P1": [1, 0, 2]}
    preco = np.full((2, 3), 10.0)
    g = rodar(preco, mapa, 1, portfolio.RegraVenda(2, 0))
    f = rodar(preco, mapa, 1, None)
    assert g.holdings_por_periodo["P1"] == pytest.approx({"T0": 20.0})
    assert f.holdings_por_periodo["P1"] == pytest.approx({"T1": 20.0})
    assert g.historico["valor_vendido_regra_periodo"].sum() == 0.0


def test_fora_da_banda_e_travada_nao_vende_nem_recebe_caixa_e_libera_no_prazo():
    # N = 1, banda 2, prazo 3 meses: T0 comprado em P0 sai da banda em P1. P1 e P2: travado (1 e 2 meses) -- fica, sem
    # caixa novo, e a carteira passa de N só por ele. P3: 3 meses, vendido.
    mapa = {"P0": [0, 1, 2], "P1": [2, 1, 0], "P2": [2, 1, 0], "P3": [2, 1, 0]}
    r = rodar(np.full((4, 3), 10.0), mapa, 1, portfolio.RegraVenda(2, 3))
    h = r.historico
    assert r.holdings_por_periodo["P1"]["T0"] == pytest.approx(10.0) and r.holdings_por_periodo["P2"]["T0"] == pytest.approx(10.0)
    assert h["posicoes_travadas_periodo"].tolist() == [0, 1, 1, 0]
    assert h["n_ativos_carteira"].tolist() == [1, 2, 2, 1]
    assert "T0" not in r.holdings_por_periodo["P3"]
    assert [v["periodo"] for v in r.vendas if v["ticker"] == "T0"] == ["P3"]
    assert r.selecionados_por_periodo["P1"] == ["T2"]  # o caixa vai só para a nova; a travada não está no alvo


def test_recompra_com_a_posicao_aberta_nao_reinicia_o_prazo():
    # T0 comprado em P0 e de novo em P2 (aporte na posição aberta); sai da banda em P3 com 3 meses desde a 1ª compra:
    # vendido. Se a recompra reiniciasse o prazo, estaria travado (1 mês).
    mapa = {"P0": [0, 1, 2], "P1": [0, 1, 2], "P2": [0, 1, 2], "P3": [2, 1, 0]}
    r = rodar(np.full((4, 3), 10.0), mapa, 1, portfolio.RegraVenda(2, 3))
    assert "T0" not in r.holdings_por_periodo["P3"]
    venda = [v for v in r.vendas if v["ticker"] == "T0"][0]
    assert venda["compra"] == "P0" and venda["motivo"] == "regra"


def test_depois_de_vender_uma_nova_compra_reinicia_o_prazo():
    # T0: comprado em P0, vendido em P3; recomprado em P4; fora da banda em P5 (1 mês desde a nova compra): travado
    mapa = {"P0": [0, 1, 2], "P1": [0, 1, 2], "P2": [0, 1, 2], "P3": [2, 1, 0], "P4": [0, 1, 2], "P5": [2, 1, 0]}
    r = rodar(np.full((6, 3), 10.0), mapa, 1, portfolio.RegraVenda(2, 3))
    assert "T0" in r.holdings_por_periodo["P5"]
    assert r.historico["posicoes_travadas_periodo"].iloc[5] == 1


def test_fim_de_serie_ignora_a_trava():
    # T0 comprado em P0 tem a série encerrada em P1 (outra classe da mesma empresa continua): vendido ao último preço em
    # P2 apesar da trava de 12 meses
    mapa = {"P0": [0, 1], "P1": [0, 1], "P2": [1], "P3": [1]}
    presente = np.ones((4, 2), dtype=bool)
    presente[2:, 0] = False
    preco = np.full((4, 2), 10.0)
    preco[2:, 0] = 0.0
    tipo = np.array([deslistagem.OUTRA_CLASSE, ""], dtype=object)
    r = rodar(preco, mapa, 1, portfolio.RegraVenda(2, 12), presente=presente, tipo_saida=tipo, sucessor=np.array([-1, -1]))
    assert "T0" not in r.holdings_por_periodo["P2"]
    assert [v["motivo"] for v in r.vendas if v["ticker"] == "T0"] == ["fim_de_serie"]
    assert r.historico["saida_vendida_periodo"].iloc[2] == pytest.approx(200.0)


def test_mantidas_na_banda_ja_com_n_nao_abrem_novas():
    # N = 2, banda 4, prazo 12: P0 compra T0 e T1; em P1 os dois saem da banda travados e entram T2 e T3 (carteira de 4).
    # Em P2 a banda é {T4, T0, T1, T2}: as mantidas na banda são 3 (> N), o alvo são elas e nenhuma nova entra -- nem T4,
    # o 1º do ranking; T3 sai da banda travado e fica sem caixa.
    mapa = {"P0": [0, 1, 2, 3, 4, 5], "P1": [2, 3, 4, 5, 0, 1], "P2": [4, 0, 1, 2, 3, 5]}
    r = rodar(np.full((3, 6), 10.0), mapa, 2, portfolio.RegraVenda(2, 12))
    assert r.selecionados_por_periodo["P1"] == ["T2", "T3"]
    assert r.selecionados_por_periodo["P2"] == ["T0", "T1", "T2"]
    assert set(r.holdings_por_periodo["P2"]) == {"T0", "T1", "T2", "T3"}
    assert r.historico["posicoes_travadas_periodo"].tolist() == [0, 2, 1]


def test_regra_da_variante_rot_ref_usa_a_do_estudo_e_o_f_a_padrao():
    cfg_g = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / "G_rotacao_venda_lenta" / "config.yaml")
    cfg_f = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / "F_rotacao_valuation" / "config.yaml")
    g = portfolio.RegraVenda(2, 12)
    assert estudo.regra_venda_da_variante(cfg_g, estudo.variante_rotacao_sorteada()) == g
    assert estudo.regra_venda_da_variante(cfg_g, estudo.variante_ranking("P_L", "rotativa")) == g
    assert estudo.regra_venda_da_variante(cfg_g, estudo.variante_f_na_metrica("P_L")).padrao
    assert estudo.regra_venda_da_variante(cfg_f, estudo.variante_rotacao_sorteada()).padrao
    chaves = [v.chave for v in estudo.variantes_do_estudo(cfg_g)]
    assert [c for c in chaves if c.startswith(estudo.PREFIXO_F)] == [estudo.PREFIXO_F + m for m in cfg_g.extra["metricas"]]
    assert not any(c.startswith(estudo.PREFIXO_F) for c in (v.chave for v in estudo.variantes_do_estudo(cfg_f)))


def test_rotacao_sorteada_com_a_regra_do_g_usa_a_banda():
    # o top N de uma ordem sorteada são os N primeiros do sorteio de k·N (nº220): com banda, a régua vende menos
    d = painel_aleatorio(T=30, K=12, seed=4, com_deslistagem=False)
    kw = dict(n=2, m=100.0, seed=7, guardar_holdings=True)
    f = portfolio.simular_carteira_rotativa(d, d.presente.copy(), selection.selecionar_aleatorio, **kw)
    g = portfolio.simular_carteira_rotativa(d, d.presente.copy(), selection.selecionar_aleatorio, regra_venda=portfolio.RegraVenda(2, 0), **kw)
    vendas_f = sum(1 for v in f.vendas if v["motivo"] == "regra")
    vendas_g = sum(1 for v in g.vendas if v["motivo"] == "regra")
    assert vendas_g < vendas_f
