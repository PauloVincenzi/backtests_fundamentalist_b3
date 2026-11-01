"""
A troca documentada (nº280, robustez posterior `P_MIG`): a tabela `data/eventos_societarios.csv`, a conversão de ações
em unidades da série, a classificação no fim de série e o que os três motores fazem com ela — unidades aos destinos,
dinheiro ao caixa, custo e mês da 1ª compra levados, imposto só na parte em dinheiro. Respostas calculadas à mão.
Sem a tabela (`troca=None`, o padrão), nada muda: os mesmos números, bit a bit.
"""
import numpy as np
import pandas as pd
import pytest

from engine import config, deslistagem, portfolio
from engine.portfolio import DecisaoRodada
from sintetico import dados, selecionar_por_periodo

COLUNAS = list(deslistagem.COLUNAS_EVENTOS)


def _tabela(linhas):
    base = {c: "" for c in COLUNAS}
    return pd.DataFrame([{**base, "classe": "i", "evento": "e", "data": "2020-01-01", "documento": "d",
                          "tipo_fonte": "primária", "link": "l", "dinheiro_por_acao": 0, **x} for x in linhas])


def test_carregar_eventos_valida_a_tabela(tmp_path):
    ok = tmp_path / "ok.csv"
    _tabela([{"origem": "ORIG4", "destino_1": "DEST3", "acoes_destino_1": 2.0, "destino_2": None,
              "acoes_destino_2": None}]).to_csv(ok, index=False)
    ev = deslistagem.carregar_eventos(ok)
    assert ev.loc[0, "acoes_destino_1"] == 2.0 and ev.loc[0, "dinheiro_por_acao"] == 0.0
    assert deslistagem.destinos_dos_eventos(ev) == ["DEST3"]
    for ruim in ({"origem": "X", "destino_1": "Y", "acoes_destino_1": 0.0},            # razão não positiva
                 {"origem": "X", "destino_1": "Y", "acoes_destino_1": 1.0, "classe": "iii"},  # OPA não migra
                 {"origem": "X", "destino_1": "Y", "acoes_destino_1": 1.0, "destino_2": "Z"}):  # destino sem razão
        p = tmp_path / "ruim.csv"
        _tabela([ruim]).to_csv(p, index=False)
        with pytest.raises(ValueError):
            deslistagem.carregar_eventos(p)
    p = tmp_path / "dup.csv"
    _tabela([{"origem": "X", "destino_1": "Y", "acoes_destino_1": 1.0}] * 2).to_csv(p, index=False)
    with pytest.raises(ValueError):
        deslistagem.carregar_eventos(p)


def test_a_tabela_do_projeto_carrega():
    ev = deslistagem.carregar_eventos()
    assert len(ev) > 0 and ev["link"].str.startswith("http").all()


def test_config_valida_a_opcao():
    cfg = config.ConfigBacktest(estudo="X", n=10, aporte_anual=1.0, seed_base=1, n_sims=1, periodo_inicio="2001-01",
                                periodo_fim="2001-12")
    assert cfg.eventos_societarios == "nenhum"
    with pytest.raises(ValueError):
        config.ConfigBacktest(estudo="X", n=10, aporte_anual=1.0, seed_base=1, n_sims=1, periodo_inicio="2001-01",
                              periodo_fim="2001-12", eventos_societarios="talvez")


def _mercado(bruto, serie):
    """Mercado mínimo: `bruto` e a série `serie` (EX_DIVIDENDO) [T, K]; o último mês com preço vem do bruto."""
    bruto = np.asarray(bruto, dtype=float)
    T, K = bruto.shape
    com = np.isfinite(bruto) & (bruto > 0)
    ultimo = np.array([np.flatnonzero(com[:, k]).max() for k in range(K)])
    primeiro = np.array([np.flatnonzero(com[:, k]).min() for k in range(K)])
    return portfolio.Mercado(meses=[f"2020-{m:02d}" for m in range(1, T + 1)], tickers=["ORIG4", "DEST3", "DEST4"],
                             bruto=bruto, ex_dividendo=np.asarray(serie, dtype=float), ajustado=np.asarray(serie, dtype=float),
                             provento_ex=np.zeros((T, K)), provento_com=np.zeros((T, K)), primeiro_mes=primeiro,
                             ultimo_mes=ultimo)


def test_trocas_documentadas_convertem_acoes_em_unidades_da_serie():
    nan = np.nan
    #             ORIG4         DEST3        DEST4
    bruto = [[10.0, 4.0, 2.0], [10.0, 4.0, 2.0], [nan, 4.0, 2.0], [nan, 4.0, 2.0]]
    # a série do ORIG4 = 0,5 × bruto (um evento posterior reescreveu o passado); DEST3 = 2 × bruto; DEST4 = bruto
    serie = [[5.0, 8.0, 2.0], [5.0, 8.0, 2.0], [nan, 8.0, 2.0], [nan, 8.0, 2.0]]
    ev = _tabela([{"origem": "ORIG4", "destino_1": "DEST3", "acoes_destino_1": 0.5, "destino_2": "DEST4",
                   "acoes_destino_2": 3.0, "dinheiro_por_acao": 1.5}])
    for c in ("acoes_destino_1", "acoes_destino_2", "dinheiro_por_acao"):
        ev[c] = pd.to_numeric(ev[c])
    troca = portfolio.trocas_documentadas(_mercado(bruto, serie), portfolio.data_io.PRECO_EX_DIVIDENDO, ev)
    # 1 unidade de ORIG4 = 0,5 ação (f = 0,5): 0,25 ação de DEST3 = 0,125 unidade (f = 2); 1,5 ação de DEST4 = 1,5
    # unidade (f = 1); dinheiro 1,5 × 0,5 = 0,75 por unidade
    destinos, dinheiro = troca[0]
    assert destinos == ((1, pytest.approx(0.125)), (2, pytest.approx(1.5)))
    assert dinheiro == pytest.approx(0.75)
    # o valor no mês da troca: 0,125 × 8 + 1,5 × 2 + 0,75 = 4,75 = 0,5 ação × (0,5 × 4 + 3 × 2 + 1,5)
    assert 0.125 * 8 + 1.5 * 2 + 0.75 == pytest.approx(0.5 * (0.5 * 4 + 3 * 2 + 1.5))


def test_troca_sem_destino_no_mercado_nao_existe():
    nan = np.nan
    bruto = [[10.0, 4.0, 2.0], [nan, 4.0, 2.0]]
    ev = _tabela([{"origem": "ORIG4", "destino_1": "FORA3", "acoes_destino_1": 1.0}])
    ev["acoes_destino_1"] = pd.to_numeric(ev["acoes_destino_1"])
    assert portfolio.trocas_documentadas(_mercado(bruto, bruto), portfolio.data_io.PRECO_EX_DIVIDENDO, ev) == {}


# Painel do fim de série: T0 sai depois de P1 (último preço 12); T1 é o destino (2 ações por ação, 3 por unidade de
# série aqui) com preço 6 em P2; T2 é um outro papel.
PRECO = np.array([[10.0, 6.0, 5.0], [12.0, 6.0, 5.0], [0.0, 6.0, 5.0], [0.0, 6.6, 5.0]])
PRESENTE = np.array([[True] * 3, [True] * 3, [False, True, True], [False, True, True]])


def _painel(tipo="c", troca=None, presente=PRESENTE, ultimo_preco=False):
    return dados(PRECO.copy(), presente=presente, tipo_saida=np.array([tipo, "", ""], dtype=object),
                 sucessor=np.array([-1, -1, -1]), troca=troca, vender_deslistado=ultimo_preco)


TROCA = {0: (((1, 2.0),), 3.0)}  # 2 unidades de T1 e R$ 3 por unidade de T0


def test_separar_saidas_poe_a_troca_na_frente():
    h = np.array([10.0, 0.0, 0.0])
    s = portfolio.separar_saidas(_painel("c", TROCA), h, 2)
    assert s.trocar.tolist() == [True] and not s.vender.any() and not s.perder.any()
    assert s.unidades.tolist() == [10.0]
    assert portfolio.trocas_do_mes(_painel("c", TROCA), s) == [(0, [(1, 20.0)], 30.0)]
    # sem a tabela: a (c) é perda total; com a (c) ao último preço, venda
    s = portfolio.separar_saidas(_painel("c"), h, 2)
    assert s.trocar is None and s.perder.tolist() == [True]
    s = portfolio.separar_saidas(_painel("c", ultimo_preco=True), h, 2)
    assert s.vender.tolist() == [True]
    # destino fora da vida de preço no mês: a troca não acontece, a (b) vende ao último preço
    sem_destino = PRESENTE.copy()
    sem_destino[2, 1] = False
    s = portfolio.separar_saidas(_painel("b", TROCA, presente=sem_destino), h, 2)
    assert s.trocar.tolist() == [False] and s.vender.tolist() == [True]


def test_motor_do_a_leva_unidades_e_dinheiro():
    sel = selecionar_por_periodo({"P0": [0]})
    rod = np.array([True, False, False, False])
    r = portfolio.simular_carteira(_painel("c", TROCA), np.ones((4, 3), bool), sel, n=1, m=100.0, seed=0,
                                   guardar_holdings=True, rebalancear=rod)
    # 10 unidades de T0 viram 20 de T1 (valor 120 em P2) e R$ 30 no caixa
    assert r.holdings_por_periodo["P2"] == {"T1": 20.0}
    h = r.historico
    assert h.loc["P2", "caixa_ocioso_fim_periodo"] == pytest.approx(30.0)
    assert h.loc["P2", "valor_carteira"] == pytest.approx(150.0)
    assert h.loc["P3", "valor_carteira"] == pytest.approx(20 * 6.6 + 30.0)
    assert h.loc["P2", "saida_trocada_periodo"] == pytest.approx(120.0)
    # sem a tabela, o mesmo painel é perda total e o histórico não ganha a coluna
    r0 = portfolio.simular_carteira(_painel("c"), np.ones((4, 3), bool), sel, n=1, m=100.0, seed=0, rebalancear=rod)
    assert "saida_trocada_periodo" not in r0.historico and r0.historico.loc["P2", "valor_carteira"] == 0.0


class _CompraUma:
    """Decisor mínimo: compra o índice 0 na 1ª rodada e nunca vende."""

    def iniciar(self, dados, mascara, n, rng):
        return self

    def rodada(self, t, holdings, mes_compra, preco_t):
        return DecisaoRodada(vender=[], alvo=[0] if t == 0 else [], fracao=1.0)

    def abriu(self, t, i, margem):
        pass

    def fechou(self, i):
        pass

    def migrou(self, origem, destino):
        self.migrados = getattr(self, "migrados", []) + [(origem, destino)]


@pytest.mark.parametrize("alocacao", ["teto", "1n"])
def test_motor_de_tese_realiza_so_a_parte_em_dinheiro(alocacao):
    dec = _CompraUma()
    rod = np.array([True, False, True, False])
    r = portfolio.simular_carteira_tese(_painel("c", TROCA), np.ones((4, 3), bool), dec, n=1, m=100.0, seed=0,
                                        aliquota_ganho_capital=0.15, guardar_holdings=True, rebalancear=rod,
                                        alocacao=alocacao)
    h = r.historico
    # P0: 10 unidades de T0 a 10 (custo 100). P2: troca -> 20 de T1 a 6 (120) + R$ 30. O dinheiro é 30/150 = 20% do
    # valor: realiza 30 − 20 = 10 de ganho (imposto 1,50); os 80 restantes do custo passam a T1.
    assert h.loc["P2", "imposto_pago_periodo"] == pytest.approx(1.5)
    assert h.loc["P2", "ganho_liquido_realizado_periodo"] == pytest.approx(10.0)
    assert h.loc["P2", "corretagem_periodo"] == 0.0
    venda = [v for v in r.vendas if v["motivo"] == "troca_documentada"]
    assert len(venda) == 1 and venda[0]["destinos"] == ["T1"] and venda[0]["dinheiro"] == pytest.approx(30.0)
    assert venda[0]["valor"] == pytest.approx(150.0) and venda[0]["compra"] == "P0"
    assert dec.migrados == [(0, 1)]
    assert r.compra_das_abertas == {"T1": "P0"}  # o mês da 1ª compra segue no destino
    # P2 é rodada: o aporte (100) e o dinheiro líquido do imposto (28,50) ficam no caixa (o decisor só compra em t = 0)
    assert h.loc["P2", "caixa_ocioso_fim_periodo"] == pytest.approx(128.5)
    assert h.loc["P2", "valor_carteira"] == pytest.approx(120.0 + 128.5)


def test_motor_rotativo_leva_custo_e_unidades():
    sel = selecionar_por_periodo({"P0": [0], "P2": [1], "P3": [1]})
    rod = np.array([True, False, True, True])
    r = portfolio.simular_carteira_rotativa(_painel("c", TROCA), np.ones((4, 3), bool), sel, n=1, m=100.0, seed=0,
                                            guardar_holdings=True, rebalancear=rod)
    # a troca não é venda por regra: T1 (destino) fica com 20 unidades + a compra da rodada; o dinheiro (30) realiza 10
    h = r.historico
    assert h.loc["P2", "ganho_liquido_realizado_periodo"] == pytest.approx(10.0)
    assert h.loc["P2", "imposto_pago_periodo"] == pytest.approx(1.5)
    assert r.holdings_por_periodo["P2"]["T1"] == pytest.approx(20.0 + (100.0 + 30.0 - 1.5) / 6.0)


def test_sem_tabela_os_motores_nao_mudam_bit_a_bit():
    """A opção desligada (troca=None) e um painel sem nenhuma origem da tabela dão os mesmos números."""
    from sintetico import painel_aleatorio
    base = painel_aleatorio(T=16, K=6, seed=3)
    tipo = np.array([""] * 5 + ["c"], dtype=object)
    sem = portfolio.dataclasses.replace(base, tipo_saida=tipo, sucessor=np.full(6, -1))
    com = portfolio.dataclasses.replace(sem, troca={})  # tabela vazia para estes papéis
    sel = lambda idx, n, rng, p: np.asarray(idx[:n], dtype=int)
    for motor in (portfolio.simular_carteira, portfolio.simular_carteira_rotativa):
        a = motor(sem, np.ones((16, 6), bool), sel, n=3, m=100.0, seed=1).historico
        b = motor(com, np.ones((16, 6), bool), sel, n=3, m=100.0, seed=1).historico.drop(columns="saida_trocada_periodo")
        pd.testing.assert_frame_equal(a, b, check_exact=True)


def test_exportador_exige_subpasta_na_robustez_posterior():
    """A robustez posterior nunca regrava o resultado congelado: sem `--subpasta`, o exportador para antes de rodar."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))
    import exportar_estudo
    for argv in (["--estudo", "P", "--eventos-societarios", "migrar"],
                 ["--estudo", "A", "--deslistagem", "sucessao_ultimo_preco"],
                 ["--estudo", "A", "--subpasta", "x"]):
        with pytest.raises(SystemExit):
            exportar_estudo.main(argv)
