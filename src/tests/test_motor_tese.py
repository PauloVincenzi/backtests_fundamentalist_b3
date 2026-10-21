"""
O motor de tese do Estudo H (nº224) com respostas conhecidas: um teste por regra (compra condicionada à margem, teto
de margem, prioridade, caixa sem candidata, N sem obrigação, peso máximo, tese realizada nas duas variantes, tese
quebrada pela matriz e pelo valor só depois de 12 meses, venda que espera o negócio, imposto, fim de série) e a régua
com a mesma regra de caixa. Cada teste falharia sem a regra que ele nomeia.
"""
import numpy as np
import pytest

from engine import portfolio, tese
from sintetico import dados


def decisor(v_cons, v_base=None, v_venda=None, aplicavel=None, preco=None):
    v_cons = np.asarray(v_cons, dtype=float)
    v_base = v_cons * 1.5 if v_base is None else np.asarray(v_base, dtype=float)
    v_venda = v_base if v_venda is None else np.asarray(v_venda, dtype=float)
    aplicavel = np.ones(v_cons.shape, dtype=bool) if aplicavel is None else np.asarray(aplicavel, dtype=bool)
    return tese.DecisorTese(v_cons=v_cons, v_base=v_base, v_venda=v_venda, aplicavel=aplicavel,
                            preco_sinal=np.asarray(preco, dtype=float))


def rodar(preco, dec, n=10, m=100.0, universo=None, negociado=None, rebalancear=None, **kw):
    preco = np.asarray(preco, dtype=float)
    d = dados(preco, preco_negociado=None if negociado is None else np.asarray(negociado, dtype=bool), **kw)
    uni = np.ones(preco.shape, dtype=bool) if universo is None else np.asarray(universo, dtype=bool)
    return portfolio.simular_carteira_tese(d, uni, dec, n=n, m=m, seed=0, guardar_holdings=True, rebalancear=rebalancear)


def test_compra_so_abaixo_do_valor_conservador_e_sem_candidata_fica_em_caixa():
    preco = np.full((3, 2), 10.0)
    r = rodar(preco, decisor([[9.0, 12.0]] * 3, preco=preco), n=2)
    assert r.selecionados_por_periodo["P0"] == ["T1"]  # T0 tem P ≥ V_cons
    r = rodar(preco, decisor([[9.0, 9.5]] * 3, preco=preco), n=2)
    assert r.historico["n_ativos_carteira"].tolist() == [0, 0, 0]
    assert r.historico["caixa_ocioso_fim_periodo"].iloc[-1] == pytest.approx(300.0)


def test_teto_de_margem_de_90_por_cento():
    preco = np.full((1, 2), 1.0)
    r = rodar(preco, decisor([[20.0, 5.0]], preco=preco), n=2)  # margens 95% e 80%
    assert r.selecionados_por_periodo["P0"] == ["T1"]


def test_prioridade_pela_maior_margem_ate_n():
    preco = np.full((1, 3), 10.0)
    r = rodar(preco, decisor([[12.0, 20.0, 15.0]], preco=preco), n=2)  # margens 17%, 50%, 33%
    assert r.selecionados_por_periodo["P0"] == ["T1", "T2"]


def test_peso_maximo_de_1_sobre_n_e_sem_obrigacao_de_completar_n():
    preco = np.full((1, 3), 10.0)
    r = rodar(preco, decisor([[20.0, 9.0, 9.0]], preco=preco), n=4)  # 1 candidata, N = 4
    h = r.historico.iloc[0]
    assert h["n_ativos_carteira"] == 1
    assert r.holdings_por_periodo["P0"]["T0"] * 10.0 == pytest.approx(25.0)  # 1/4 do patrimônio de 100
    assert h["caixa_ocioso_fim_periodo"] == pytest.approx(75.0)
    assert h["fracao_investida_periodo"] == pytest.approx(0.25)


def test_posicao_no_teto_pelo_preco_nao_recebe_compra_nem_e_vendida():
    preco = np.array([[10.0, 10.0], [30.0, 10.0]])
    v = np.array([[20.0, 20.0], [60.0, 20.0]])  # as duas seguem candidatas; V_base = 1,5·V_cons
    r = rodar(preco, decisor(v, preco=preco), n=2)
    # P0: 50 em cada; P1: T0 vale 150 de 250 (> 1/2), não recebe; o aporte vai todo para T1 (até o teto de 125)
    assert r.holdings_por_periodo["P1"]["T0"] == pytest.approx(5.0)
    assert r.holdings_por_periodo["P1"]["T1"] * 10.0 == pytest.approx(150.0)
    assert r.historico["vendas_regra_periodo"].sum() == 0


def test_alocacao_redistribui_a_sobra_de_quem_bate_o_teto():
    np.testing.assert_allclose(portfolio.alocar_com_teto(90.0, [10.0, 100.0, 100.0]), [10.0, 40.0, 40.0])
    np.testing.assert_allclose(portfolio.alocar_com_teto(90.0, [10.0, 10.0]), [10.0, 10.0])


def test_tese_realizada_vende_no_v_base_mesmo_antes_de_12_meses():
    preco = np.array([[10.0], [16.0], [16.0]])
    r = rodar(preco, decisor([[12.0]] * 3, v_base=[[15.0]] * 3, preco=preco), n=1)
    assert r.historico["vendas_realizada_periodo"].tolist() == [0, 1, 0]
    assert [v["motivo"] for v in r.vendas] == ["realizada"]


def test_variante_otimista_espera_o_v_otimista():
    preco = np.array([[10.0], [16.0], [21.0]])
    v_cons, v_base, v_otim = [[12.0]] * 3, [[15.0]] * 3, [[20.0]] * 3
    base = rodar(preco, decisor(v_cons, v_base=v_base, preco=preco), n=1)
    otim = rodar(preco, decisor(v_cons, v_base=v_base, v_venda=v_otim, preco=preco), n=1)
    assert base.historico["vendas_realizada_periodo"].tolist() == [0, 1, 0]
    assert otim.historico["vendas_realizada_periodo"].tolist() == [0, 0, 1]


def test_tese_quebrada_pela_matriz_so_depois_de_12_meses():
    T = 14
    preco = np.full((T, 1), 10.0)
    aplic = np.ones((T, 1), dtype=bool)
    aplic[2:] = False  # o método deixa de se aplicar no mês 2
    r = rodar(preco, decisor([[12.0]] * T, aplicavel=aplic, preco=preco), n=1)
    vendas = r.historico["vendas_quebrada_periodo"].to_numpy()
    assert vendas[:12].sum() == 0 and vendas[12] == 1  # comprada no mês 0: vende no 12


def test_tese_quebrada_pelo_valor_abaixo_do_conservador_da_compra():
    T = 14
    preco = np.full((T, 1), 10.0)
    v_cons = np.full((T, 1), 12.0)
    v_base = np.full((T, 1), 18.0)
    v_base[5:] = 11.0  # V_base caiu abaixo do V_cons de 12 da compra
    v_cons[5:] = 8.0
    r = rodar(preco, decisor(v_cons, v_base=v_base, preco=preco), n=1)
    assert r.historico["vendas_quebrada_periodo"].tolist().index(1) == 12
    v_base_ok = np.full((T, 1), 18.0)  # sem a queda, nunca vende
    r = rodar(preco, decisor(v_cons, v_base=v_base_ok, preco=preco), n=1)
    assert r.historico["vendas_regra_periodo"].sum() == 0


def test_venda_espera_o_negocio():
    preco = np.array([[10.0], [16.0], [16.0]])
    neg = np.array([[True], [False], [True]])
    r = rodar(preco, decisor([[12.0]] * 3, v_base=[[15.0]] * 3, preco=preco), n=1, negociado=neg)
    assert r.historico["vendas_bloqueadas_sem_negocio"].tolist() == [0, 1, 0]
    assert r.historico["vendas_realizada_periodo"].tolist() == [0, 0, 1]


def test_imposto_de_15_por_cento_sobre_o_ganho():
    preco = np.array([[10.0], [20.0]])
    r = rodar(preco, decisor([[12.0], [12.0]], v_base=[[15.0], [15.0]], preco=preco), n=1, m=100.0)
    # comprou 100 a 10 (10 ações); vende a 20: ganho 100, imposto 15
    assert r.historico["imposto_pago_periodo"].tolist() == pytest.approx([0.0, 15.0])


def test_fim_de_serie_ignora_a_permanencia():
    preco = np.array([[10.0], [0.0], [0.0]])
    presente = np.array([[True], [False], [False]])
    r = rodar(preco, decisor([[12.0]] * 3, preco=np.where(preco > 0, preco, np.nan)), n=1, presente=presente)
    assert [v["motivo"] for v in r.vendas] == ["perda_total"]
    assert r.historico["perda_delistagem_periodo"].iloc[1] == pytest.approx(100.0)


def test_sem_rodada_nada_e_comprado_nem_vendido():
    preco = np.array([[10.0], [16.0], [16.0]])
    rod = np.array([True, False, True])
    r = rodar(preco, decisor([[12.0]] * 3, v_base=[[15.0]] * 3, preco=preco), n=1, rebalancear=rod)
    assert r.historico["vendas_realizada_periodo"].tolist() == [0, 0, 1]


def test_regua_com_a_mesma_regra_de_caixa_copia_posicoes_vendas_e_fracao():
    T, K = 4, 6
    preco = np.full((T, K), 10.0)
    # uma agenda que o H pode produzir: sem caixa investido no mês 2, nenhuma posição nova
    agenda = tese.Agenda(vendas=np.array([0, 1, 0, 1]), posicoes=np.array([2, 3, 3, 2]),
                         fracao=np.array([0.5, 1.0, 0.0, 1.0]))
    d = dados(preco)
    uni = np.ones((T, K), dtype=bool)
    uni[:, 5] = False  # não avaliável pelo método: nunca é sorteada
    r = portfolio.simular_carteira_tese(d, uni, tese.DecisorEspelho(agenda), n=3, m=100.0, seed=3, guardar_holdings=True)
    h = r.historico
    assert h["n_ativos_carteira"].tolist() == [2, 3, 3, 2]
    assert h["vendas_regra_periodo"].tolist() == [0, 1, 0, 1]
    assert h["fracao_investida_periodo"].iloc[0] == pytest.approx(0.5)  # 50 de 100, abaixo do teto de 1/3
    assert h["fracao_investida_periodo"].iloc[2] == 0.0
    assert (h["fracao_investida_periodo"] <= agenda.fracao + 1e-12).all()  # o teto de 1/N pode investir menos
    assert all("T5" not in hold for hold in r.holdings_por_periodo.values())
    # outra semente sorteia outras empresas, com a mesma agenda
    r2 = portfolio.simular_carteira_tese(d, uni, tese.DecisorEspelho(agenda), n=3, m=100.0, seed=4, guardar_holdings=True)
    assert r2.historico["n_ativos_carteira"].tolist() == [2, 3, 3, 2]
    assert r2.holdings_por_periodo != r.holdings_por_periodo


def test_dentro_do_prazo_a_posicao_com_a_tese_quebrada_que_segue_candidata_recebe_caixa():
    # nº234: dentro dos 12 meses a tese quebrada não é avaliada; a posição que segue candidata recebe caixa (o código do
    # H, que o I e o H_ord seguem). Mês 0: V_cons 12, compra 10 ações a 10. Meses 1+: V_base 11,5 < 12 (a (b)
    # verdadeira) e V_cons 11 > P (ainda candidata): recebe o aporte todo mês e só é vendida no mês 12.
    T = 14
    preco = np.full((T, 1), 10.0)
    v_cons = np.full((T, 1), 11.0)
    v_cons[0] = 12.0
    v_base = np.full((T, 1), 11.5)
    v_base[0] = 18.0
    r = rodar(preco, decisor(v_cons, v_base=v_base, preco=preco), n=1)
    assert r.holdings_por_periodo["P11"]["T0"] == pytest.approx(120.0)  # 10 ações por mês nos meses 0 a 11
    assert r.historico["vendas_quebrada_periodo"].tolist().index(1) == 12


def test_candidata_fora_do_universo_nunca_e_comprada():
    # a `candidata` do decisor cobre o painel inteiro; o motor cruza com o universo (1 classe por empresa) antes de
    # comprar (revisão V2 do I, Fase 3)
    preco = np.full((3, 2), 10.0)
    uni = np.array([[False, True]] * 3)
    r = rodar(preco, decisor([[20.0, 12.0]] * 3, preco=preco), n=2, universo=uni)  # T0 tem a maior margem
    assert all("T0" not in hold for hold in r.holdings_por_periodo.values())
    assert r.selecionados_por_periodo["P0"] == ["T1"]


def test_regua_nao_reforca_posicao_sem_negocio_no_mes():
    # nº235 (auditoria V3 do I): a posição da CX sem negócio no mês fica, mas não recebe caixa (seria compra ao preço
    # carregado); antes, o `DecisorEspelho` punha toda posição que ficava no alvo
    preco = np.array([[10.0, 20.0], [10.0, 20.0], [11.0, 21.0]])
    negociado = np.array([[True, True], [False, True], [True, True]])
    d = dados(preco, preco_negociado=negociado)
    agenda = tese.Agenda(vendas=np.zeros(3, dtype=int), posicoes=np.array([1, 1, 1]), fracao=np.ones(3))
    universo = np.array([[True, False], [False, False], [False, False]])
    r = portfolio.simular_carteira_tese(d, universo, tese.DecisorEspelho(agenda), n=1, m=100.0, seed=0, guardar_holdings=True)
    assert r.holdings_por_periodo["P1"]["T0"] == r.holdings_por_periodo["P0"]["T0"]  # sem negócio: sem compra
    assert r.historico["caixa_ocioso_fim_periodo"].iloc[1] == pytest.approx(100.0)  # o aporte fica no caixa
    assert r.holdings_por_periodo["P2"]["T0"] > r.holdings_por_periodo["P1"]["T0"]  # com negócio de novo, recebe
