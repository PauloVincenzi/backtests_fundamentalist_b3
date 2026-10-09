"""
Fim da série de preço (decisão nº180, que altera a decisão de design nº2): a
classificação (a) mesmo papel renomeado / (b) mesma empresa, outra classe / (c)
deslistagem de verdade, e o que os dois motores fazem com cada uma. Respostas
calculadas à mão.
"""
import numpy as np
import pandas as pd
import pytest

from engine import deslistagem, portfolio
from sintetico import dados, selecionar_por_periodo

MESES = [f"2020-{m:02d}" for m in range(1, 13)]


def _cadastro(**empresas):
    return pd.DataFrame([{"TICKER": t, "ID_EMPRESA": e, "CNPJ": None} for t, e in empresas.items()])


def test_classificacao_das_saidas():
    nan = np.nan
    #           VALE5 (b)  VALE3      OLDA3 (a)  NOVA3      MORT4 (c)  IRMA3 (c: a irmã morre junto)  IRMA4
    bruto = np.full((12, 7), nan)
    bruto[:5, 0] = 10.0                 # VALE5 até 2020-05
    bruto[:, 1] = 20.0                  # VALE3 a janela toda
    bruto[:4, 2] = 5.0                  # OLDA3 até 2020-04
    bruto[4:, 3] = 5.2                  # NOVA3 desde 2020-05, mesmo preço: renomeação
    bruto[:3, 4] = 1.0                  # MORT4 até 2020-03, sem irmã
    bruto[:6, 5] = 3.0                  # IRMA3 até 2020-06
    bruto[:8, 6] = 2.0                  # IRMA4 só 2 meses a mais (<= 3): a empresa inteira sai
    tickers = ["VALE5", "VALE3", "OLDA3", "NOVA3", "MORT4", "IRMA3", "IRMA4"]
    cad = _cadastro(VALE5="V", VALE3="V", OLDA3="O", NOVA3="O", MORT4="M", IRMA3="I", IRMA4="I")
    c = deslistagem.classificar_saidas(tickers, MESES, bruto, cad, "2020-12").set_index("TICKER")
    assert c.loc["VALE5", "TIPO"] == "b"
    assert c.loc["OLDA3", "TIPO"] == "a" and c.loc["OLDA3", "SUCESSOR"] == "NOVA3"
    assert c.loc["MORT4", "TIPO"] == "c"
    assert c.loc["IRMA3", "TIPO"] == "c" and c.loc["IRMA4", "TIPO"] == "c"
    assert "VALE3" not in c.index and "NOVA3" not in c.index  # ainda vivos no fim


def test_renomeacao_exige_preco_continuo_e_mesma_classe():
    bruto = np.full((12, 3), np.nan)
    bruto[:4, 0] = 5.0
    bruto[4:, 1] = 15.0  # mesma classe, mas o preço salta 3x: não é o mesmo papel
    bruto[4:, 2] = 5.0   # preço contínuo, mas outra classe
    cad = _cadastro(OLDA3="O", NOVA3="O", NOVA4="O")
    c = deslistagem.classificar_saidas(["OLDA3", "NOVA3", "NOVA4"], MESES, bruto, cad, "2020-12").set_index("TICKER")
    assert c.loc["OLDA3", "TIPO"] == "b" and c.loc["OLDA3", "SUCESSOR"] is None


def _painel_saida(tipo: str):
    # T0 (sai depois de P1, preço 10 -> 12), T1 (o sucessor / outro ativo, preço 6 -> ...)
    preco = np.array([[10.0, 6.0], [12.0, 6.0], [0.0, 6.6], [0.0, 7.26]])
    presente = np.array([[True, True], [True, True], [False, True], [False, True]])
    return dados(preco, presente=presente, tipo_saida=np.array([tipo, ""], dtype=object),
                 sucessor=np.array([1 if tipo == "a" else -1, -1]))


RODADAS = np.array([True, False, False, True])
SO_T0_DEPOIS_T1 = selecionar_por_periodo({"P0": [0], "P3": [1]})


@pytest.mark.parametrize("motor", [portfolio.simular_carteira, portfolio.simular_carteira_rotativa])
def test_mesmo_papel_renomeado_migra_o_valor(motor):
    d = _painel_saida("a")
    r = motor(d, np.ones((4, 2), bool), SO_T0_DEPOIS_T1, n=1, m=100.0, seed=0, rebalancear=RODADAS)
    h = r.historico
    # 100 compra 10 de T0; P1 vale 120; P2 migra 120 para T1 a 6,6 (18,18 unidades), sem perda nem venda
    assert h["valor_antes_aporte"].tolist()[:3] == pytest.approx([0.0, 120.0, 120.0])
    assert h["saida_migrada_periodo"].iloc[2] == pytest.approx(120.0) and h["saida_perdida_periodo"].sum() == 0.0
    assert h["valor_antes_aporte"].iloc[3] == pytest.approx(120.0 * 7.26 / 6.6)
    if motor is portfolio.simular_carteira_rotativa:
        # migração não é fato gerador: nada vendido, nenhum imposto; na rodada P3 o alvo é T1, que já é a posição
        assert h["imposto_pago_periodo"].sum() == 0.0 and h["valor_vendido_bruto_periodo"].sum() == 0.0


def test_migracao_leva_o_custo_base_no_rotativo():
    d = _painel_saida("a")
    # na rodada P3 o alvo é T0 (morto, fica vazio) -- T1 (com o custo-base 100 herdado) é vendido a 7,26
    sel = selecionar_por_periodo({"P0": [0], "P3": []})
    r = portfolio.simular_carteira_rotativa(d, np.ones((4, 2), bool), sel, n=1, m=100.0, seed=0, rebalancear=RODADAS)
    h = r.historico
    venda = 120.0 / 6.6 * 7.26
    assert h["valor_vendido_bruto_periodo"].iloc[3] == pytest.approx(venda)
    assert h["imposto_pago_periodo"].iloc[3] == pytest.approx(0.15 * (venda - 100.0))


@pytest.mark.parametrize("motor", [portfolio.simular_carteira, portfolio.simular_carteira_rotativa])
def test_outra_classe_vende_ao_ultimo_preco_e_volta_na_rodada(motor):
    d = _painel_saida("b")
    r = motor(d, np.ones((4, 2), bool), SO_T0_DEPOIS_T1, n=1, m=100.0, seed=0, rebalancear=RODADAS,
              remunerar_caixa_cdi=np.array([0.0, 0.0, 0.0, 0.01]))
    h = r.historico
    assert h["saida_vendida_periodo"].iloc[2] == pytest.approx(120.0)
    rotativo = motor is portfolio.simular_carteira_rotativa
    imposto = 0.15 * 20.0 if rotativo else 0.0  # ganho de 20 sobre o custo-base 100, liquidado no mês da saída
    # retorno 0 no mês da saída, menos o imposto pago nele: custo do mês, não saque (nº187)
    assert h["valor_antes_aporte"].iloc[2] == pytest.approx(120.0 - imposto)
    assert h["caixa_ocioso_fim_periodo"].iloc[2] == pytest.approx(120.0 - imposto)
    if rotativo:
        assert h["imposto_pago_periodo"].iloc[2] == pytest.approx(imposto)
    # P3: o caixa rende o CDI do mês e entra na rodada, com o aporte, no ativo da regra (T1)
    assert h["valor_antes_aporte"].iloc[3] == pytest.approx((120.0 - imposto) * 1.01)
    assert h["valor_carteira"].iloc[3] == pytest.approx((120.0 - imposto) * 1.01 + 100.0)
    assert r.selecionados_por_periodo["P3"] == ["T1"]


@pytest.mark.parametrize("motor", [portfolio.simular_carteira, portfolio.simular_carteira_rotativa])
def test_deslistagem_de_verdade_e_a_regra_antiga_sao_perda_total(motor):
    for d in (_painel_saida("c"), _painel_saida(None)):
        if d.tipo_saida[0] is None:
            d.tipo_saida = d.sucessor = None  # regra "perda_total": toda saída é perda
        r = motor(d, np.ones((4, 2), bool), SO_T0_DEPOIS_T1, n=1, m=100.0, seed=0, rebalancear=RODADAS)
        h = r.historico
        assert h["valor_antes_aporte"].iloc[2] == 0.0 and h["saida_perdida_periodo"].iloc[2] == pytest.approx(120.0)
        if motor is portfolio.simular_carteira_rotativa:
            assert h["perda_delistagem_periodo"].iloc[2] == pytest.approx(100.0)  # custo-base vira prejuízo compensável


def test_regra_desconhecida_recusada():
    from engine import config
    with pytest.raises(ValueError, match="deslistagem"):
        config.ConfigBacktest(estudo="A", n=10, aporte_anual=4000.0, seed_base=1, n_sims=1,
                              periodo_inicio="2020-01", periodo_fim="2020-12", deslistagem="ultimo_preco")
