"""
O Estudo P (proprietário permanente) a partir da especificação congelada (`cases/P_proprietario/METODO.md`, nº272) e,
nas regras herdadas, do `METODO.md` do K (nº249): casos sintéticos pequenos, com o valor esperado calculado à mão no
comentário ao lado de cada asserção. Cada teste nomeia, no docstring, a regra que protege.

Escritos só a partir do texto do método, antes da implementação: a API nova do P (`deslistagem.SUCESSAO_ULTIMO_PRECO`,
`DadosPainelVetorizado.vender_deslistado`, `portfolio.alocar_1n`, `simular_carteira_tese(..., alocacao="1n")`,
`tese.DecisorProprietario`, `tese.decisor_proprietario`, `tese.AgendaProprietario`, `tese.DecisorEspelhoProprietario`,
as variantes do tipo `proprietario`, `estudo.REFERENCIA_QUALIDADE` e `estudo.tabela_hipoteses_p`) é usada como
caixa-preta. Nos casos do motor, salvo dito o contrário, todo mês é rodada, o aporte é 100, sem CDI, sem corretagem e
sem provento.

Os testes com dado real (marcador `dados`) rodam só o cenário principal com poucas simulações e conferem regras e
estrutura; nenhum lê `results/`, e nenhuma asserção ou mensagem mostra quota, CAGR, excesso, p-valor ou veredito.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, custos, data_io, deslistagem, estudo, portfolio, qualidade, tese, valor_justo
from sintetico import dados

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_P = RAIZ / "cases" / "P_proprietario" / "config.yaml"
CONFIG_K = RAIZ / "cases" / "K_qualidade_valor" / "config.yaml"
CENARIOS_VJ = ("conservador", "base", "otimista")
NUCLEO = ("LR", "GORDON", "DCF")
TODOS_SINAIS = tuple(s for nomes in qualidade.SINAIS.values() for s in nomes)

# V_I = (15, 17, 19), D = 18/16, L = 4/17: no grupo com confiança do I
BOM = dict(LR=(14, 16, 18), GORDON=(16, 18, 20))
FORA_DE_ORDEM = dict(LR=(17, 16, 18), GORDON=(16, 18, 20))  # V_I = (16,5; 17; 19), LR com V_cons > V_base
DIVERGENTE = dict(LR=(4, 5, 6), GORDON=(26, 29, 32))  # V_I = (15, 17, 19), D = 29/5 = 5,8 > 3
UM_METODO = dict(LR=(14, 16, 18))  # k = 1

CHAVES_P = ["P", "CX_P", "QN_P", "P_BASE", "CX_P_BASE", "QN_P_BASE", "K_REF", "A_ref"]
CORRETAGEM_FIXA_10 = custos.Corretagem(regimes=(custos.Regime("9999-12", custos.taxa_fixa(10.0)),), iss=0.0)
CORRETAGEM_FIXA_1 = custos.Corretagem(regimes=(custos.Regime("9999-12", custos.taxa_fixa(1.0)),), iss=0.0)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


class Valores:
    """
    Os V de cada método por cenário, [T, K]: `por(k, meses, LR=(V_cons, V_base, V_otim))` põe o método na matriz
    (aplicável) naqueles meses; `aplicavel=False` deixa o valor finito, mas fora da matriz. O resto fica NaN.
    """

    def __init__(self, T, K):
        self.T, self.K = T, K
        self.v = {m: {c: np.full((T, K), np.nan) for c in CENARIOS_VJ} for m in NUCLEO}
        self.aplic = {m: np.zeros((T, K), dtype=bool) for m in NUCLEO}

    def por(self, k, meses=slice(None), aplicavel=True, **metodos):
        for m, trio in metodos.items():
            for c, x in zip(CENARIOS_VJ, trio):
                self.v[m][c][meses, k] = x
            self.aplic[m][meses, k] = aplicavel
        return self

    def vj(self, preco):
        preco = np.asarray(preco, dtype=float)
        assert preco.shape == (self.T, self.K)
        return valor_justo.ValoresJustos(
            periodos=[f"P{t}" for t in range(self.T)], tickers=[f"T{k}" for k in range(self.K)], preco=preco,
            valores={m: {c: a.copy() for c, a in d.items()} for m, d in self.v.items()},
            aplicavel={m: a.copy() for m, a in self.aplic.items()})


def combinado(valores, preco):
    return valor_justo.combinar(valores.vj(preco))


def proprietario(cand, margem=None):
    """`tese.DecisorProprietario` com as candidatas dadas à mão ([T, K] bool); a margem não muda a compra."""
    cand = np.asarray(cand, dtype=bool)
    return tese.DecisorProprietario(cand, np.zeros(cand.shape) if margem is None else np.asarray(margem, dtype=float))


def motor(d, dec, n=10, m=100.0, universo=None, alocacao="1n", seed=0, **kw):
    """O motor de tese com a alocação 1/n (seção 4.3): todo mês é rodada salvo `rebalancear`, sem CDI, sem corretagem."""
    uni = np.ones(d.preco.shape, dtype=bool) if universo is None else np.asarray(universo, dtype=bool)
    return portfolio.simular_carteira_tese(d, uni, dec, n=n, m=m, seed=seed, guardar_holdings=True,
                                           alocacao=alocacao, **kw)


def rodar(preco, dec, n=10, m=100.0, universo=None, alocacao="1n", **kw):
    preco = np.asarray(preco, dtype=float)
    return motor(dados(preco), dec, n=n, m=m, universo=universo, alocacao=alocacao, **kw)


def avaliacao(T, K, reprovadas=(), financeira=None):
    """
    Um `qualidade.Qualidade` de verdade (`qualidade.avaliar`): todos os 26 sinais em 1, salvo as colunas de
    `reprovadas` (todos em 0: QMJ = 0, avaliável e não aprovada); `financeira` [K] ou [T, K] (banco, seguradora ou sem
    exercício divulgado: nunca avaliável nem aprovada).
    """
    s = {nome: np.ones((T, K)) for nome in TODOS_SINAIS}
    for k in reprovadas:
        for nome in TODOS_SINAIS:
            s[nome][:, k] = 0.0
    fin = np.zeros(K, dtype=bool) if financeira is None else np.asarray(financeira, dtype=bool)
    return qualidade.avaliar(s, fin)


class ContextoFalso:
    """
    O `estudo.Contexto` por duck typing, sem `data/`: `mascara(apenas_escolhidos=True)` é o universo com 1 classe por
    empresa (com `apenas_escolhidos=False`, todas as classes), o valor justo, o combinado e a qualidade.
    """

    def __init__(self, vj, q, escolhidos=None):
        self.vj, self.q = vj, q
        self.periodos, self.tickers = list(vj.periodos), list(vj.tickers)
        forma = vj.preco.shape
        self.escolhidos = np.ones(forma, dtype=bool) if escolhidos is None else np.asarray(escolhidos, dtype=bool)
        self._vc = None
        self.cfg = config.ConfigBacktest(estudo="P", n=10, aporte_anual=4000.0, seed_base=42, n_sims=500,
                                         periodo_inicio="2001-01", periodo_fim="2025-12", extra={"tipo": "proprietario"})

    def mascara(self, apenas_escolhidos=True, filtro=None):
        return self.escolhidos.copy() if apenas_escolhidos else np.ones(self.escolhidos.shape, dtype=bool)

    def valor_justo(self, beta=False):
        return self.vj

    def valor_combinado(self, *args, **kwargs):
        if self._vc is None:
            self._vc = valor_justo.combinar(self.vj)
        return self._vc

    def qualidade(self):
        return self.q


def _painel_do_grupo():
    """
    Um mês, P = 10, 9 empresas (o painel do teste do K):
    T0 no grupo com confiança do I, aprovada, classe escolhida — a única do grupo elegível;
    T1 no grupo do I, reprovada no QMJ; T2 aprovada, D > 3; T3 aprovada, fora de ordem; T4 aprovada, k = 1;
    T5 no grupo do I e aprovada, mas classe não escolhida; T6 banco/seguradora no grupo do I (o I o avalia, o J não);
    T7 sem exercício divulgado no mês, no grupo do I; T8 aprovada e sem valor justo (k = 0).
    """
    v = Valores(1, 9)
    for k in (0, 1, 5, 6, 7):
        v.por(k, **BOM)
    v.por(2, **DIVERGENTE)
    v.por(3, **FORA_DE_ORDEM)
    v.por(4, **UM_METODO)
    preco = np.full((1, 9), 10.0)
    fin = np.zeros((1, 9), dtype=bool)
    fin[0, 6] = fin[0, 7] = True
    q = avaliacao(1, 9, reprovadas=(1,), financeira=fin)
    escolhidos = np.ones((1, 9), dtype=bool)
    escolhidos[0, 5] = False
    return ContextoFalso(v.vj(preco), q, escolhidos), preco


def _painel_aleatorio(seed, T=48, K=12):
    """O painel aleatório do teste do K: preço em passeio aleatório, valores que mudam a cada 6 meses, aprovação em
    blocos, universo com buracos."""
    rng = np.random.default_rng(seed)
    preco = 12.0 * np.exp(np.cumsum(rng.normal(0.0, 0.12, size=(T, K)), axis=0))
    v = Valores(T, K)
    nivel = rng.uniform(10.0, 22.0, size=K)
    for k in range(K):
        for t0 in range(0, T, 6):
            b = nivel[k] * np.exp(rng.normal(0.0, 0.25))
            meses = slice(t0, t0 + 6)
            for m, f in zip(NUCLEO, (0.9, 1.0, 1.15)):
                x = b * f * rng.uniform(0.9, 1.1)
                trio = (x * 0.85, x, x * 1.2) if rng.random() > 0.1 else (x * 1.1, x, x * 1.2)
                v.por(k, meses, aplicavel=bool(rng.random() < 0.75), **{m: trio})
    blocos = rng.random((T // 4 + 1, K)) < 0.6
    aprovada = np.repeat(blocos, 4, axis=0)[:T]
    universo = rng.random((T, K)) < 0.92
    return v, preco, aprovada, universo


def _idx(tk):
    return int(tk[1:])


# ---------------------------------------------------------------------------
# Saída (c) ao último preço: a opção do motor (seções 1 e 5; D2)
# ---------------------------------------------------------------------------


def test_regra_de_deslistagem_ao_ultimo_preco_existe_e_e_desligada_por_padrao():
    """
    A opção `deslistagem: sucessao_ultimo_preco` do motor (seção 5, D2) existe ao lado das duas de antes e é desligada
    por padrão: o default do `ConfigBacktest` e o config do K continuam `sucessao` (em A–K a (c) é perda total).
    """
    assert deslistagem.SUCESSAO_ULTIMO_PRECO == "sucessao_ultimo_preco"
    assert deslistagem.SUCESSAO_ULTIMO_PRECO in deslistagem.REGRAS
    assert {deslistagem.SUCESSAO, deslistagem.PERDA_TOTAL} <= set(deslistagem.REGRAS)
    assert "sucessao_ultimo_preco" in config.DESLISTAGEM
    cfg = config.ConfigBacktest(estudo="X", n=10, aporte_anual=4000.0, seed_base=1, n_sims=1, periodo_inicio="2001-01",
                                periodo_fim="2025-12")
    assert cfg.deslistagem == "sucessao"
    assert config.ConfigBacktest.carregar_yaml(CONFIG_K).deslistagem == "sucessao"
    assert dados(np.ones((1, 1))).vender_deslistado is False  # o campo novo nasce desligado


def test_separar_saidas_vende_a_c_so_com_vender_deslistado():
    """
    `portfolio.separar_saidas` (seção 5): com `vender_deslistado=True`, a (c) vai para `vender` ao último preço, como a
    (b); a (a) continua migrando. Com o padrão (False), a (c) continua perda total.
    T0 (a, sucessor T3), T1 (b), T2 (c), T3 viva; unidades 1, 2, 3; último preço 10 no mês 0.
    """
    preco = np.array([[10.0, 10.0, 10.0, 10.0], [0.0, 0.0, 0.0, 10.0]])
    presente = np.array([[True] * 4, [False, False, False, True]])
    tipo = np.array(["a", "b", "c", ""], dtype=object)
    suc = np.array([3, -1, -1, -1])
    holdings = np.array([1.0, 2.0, 3.0, 0.0])
    s = portfolio.separar_saidas(dados(preco, presente=presente, tipo_saida=tipo, sucessor=suc, vender_deslistado=True),
                                 holdings, 1)
    assert s.indices.tolist() == [0, 1, 2]
    assert s.valor.tolist() == pytest.approx([10.0, 20.0, 30.0])  # unidades × preço do mês anterior
    assert s.migrar.tolist() == [True, False, False]
    assert s.vender.tolist() == [False, True, True]
    assert s.perder.tolist() == [False, False, False]
    s = portfolio.separar_saidas(dados(preco, presente=presente, tipo_saida=tipo, sucessor=suc), holdings, 1)
    assert s.vender.tolist() == [False, True, False]
    assert s.perder.tolist() == [False, False, True]  # regressão: o padrão é a perda total da (c)


def _mercado_com_deslistagem():
    """T0 com preço 10 e 12 em 2020-01 e 2020-02, deslistada de verdade (c) depois; T1 viva."""
    meses = [f"2020-{m:02d}" for m in range(1, 5)]
    nan = np.nan
    bruto = np.array([[10.0, 10.0], [12.0, 10.0], [nan, 10.0], [nan, 10.0]])
    prov = np.zeros((4, 2))
    saidas = pd.DataFrame([{"TICKER": "T0", "ULTIMO_MES": "2020-02", "TIPO": "c", "SUCESSOR": None,
                            "EVIDENCIA": "sem classe da mesma empresa que sobreviva"}],
                          columns=["TICKER", "ULTIMO_MES", "TIPO", "SUCESSOR", "EVIDENCIA"])
    return portfolio.Mercado(meses=meses, tickers=["T0", "T1"], bruto=bruto, ex_dividendo=bruto.copy(),
                             ajustado=bruto.copy(), provento_ex=prov, provento_com=prov.copy(),
                             primeiro_mes=np.array([0, 0]), ultimo_mes=np.array([1, 3]), saidas=saidas)


def test_construir_dados_com_sucessao_ultimo_preco_liga_vender_deslistado():
    """
    `construir_dados_vetorizados(..., regra_deslistagem="sucessao_ultimo_preco")` (seção 5, D2): a mesma
    classificação a/b/c da `sucessao` (o `tipo_saida` mantém o "c") e `vender_deslistado=True`; com `sucessao`, False.
    """
    m = _mercado_com_deslistagem()
    d = portfolio.construir_dados_vetorizados(m, "2020-01", "carteira", deslistagem.SUCESSAO_ULTIMO_PRECO)
    assert d.vender_deslistado is True
    assert list(d.tipo_saida) == ["c", ""]
    assert d.presente[:, 0].tolist() == [True, True, False, False]
    s = portfolio.separar_saidas(d, np.array([10.0, 0.0]), 2)
    assert s.vender.tolist() == [True] and s.valor.tolist() == pytest.approx([120.0])  # 10 × 12
    d0 = portfolio.construir_dados_vetorizados(m, "2020-01", "carteira", deslistagem.SUCESSAO)
    assert d0.vender_deslistado is False
    assert list(d0.tipo_saida) == ["c", ""]
    assert portfolio.separar_saidas(d0, np.array([10.0, 0.0]), 2).perder.tolist() == [True]


def _painel_saida_c(vender_deslistado):
    """
    T0: preço 10 (P0) e 12 (P1), deslistada de verdade (c) depois de P1; T1: preço 10 sempre. Candidatas: T0 em P0,
    T1 em P3. Rodadas em P0 e P3.
    """
    preco = np.array([[10.0, 10.0], [12.0, 10.0], [0.0, 10.0], [0.0, 10.0]])
    presente = np.array([[True, True], [True, True], [False, True], [False, True]])
    d = dados(preco, presente=presente, preco_negociado=preco > 0, tipo_saida=np.array(["c", ""], dtype=object),
              sucessor=np.array([-1, -1]), vender_deslistado=vender_deslistado)
    cand = np.zeros((4, 2), dtype=bool)
    cand[0, 0] = cand[3, 1] = True
    return d, proprietario(cand), np.array([True, False, False, True])


def test_saida_c_vende_ao_ultimo_preco_paga_imposto_no_mes_e_reaplica_na_rodada():
    """
    Saída forçada (c) com `vender_deslistado=True` (seção 5): unidades × o último preço; ganho contra o custo de
    aquisição tributado em 15% no mês da saída (mesmo fora da rodada); o líquido espera no caixa e é reaplicado pela
    alocação 1/n na rodada seguinte.
    """
    d, dec, rod = _painel_saida_c(True)
    r = motor(d, dec, rebalancear=rod, aliquota_ganho_capital=0.15)
    h = r.historico
    # P0: 100 em T0 a 10 = 10 ações (custo 100); P2: vende 10 × 12 = 120, ganho 20, imposto 0,15 × 20 = 3
    assert h["saida_vendida_periodo"].iloc[2] == pytest.approx(120.0)
    assert h["saida_perdida_periodo"].sum() == 0.0 and h["perda_delistagem_periodo"].sum() == 0.0
    assert h["imposto_pago_periodo"].tolist() == pytest.approx([0.0, 0.0, 3.0, 0.0])
    assert h["caixa_ocioso_fim_periodo"].iloc[2] == pytest.approx(117.0)  # 120 − 3
    # P3: C = 117 + 100 = 217, única candidata T1 (n = 1): 21,7 ações
    assert r.holdings_por_periodo["P3"] == pytest.approx({"T1": 21.7})
    assert h["caixa_ocioso_fim_periodo"].iloc[3] == pytest.approx(0.0)
    assert [(x["periodo"], x["ticker"], x["compra"], x["motivo"]) for x in r.vendas] == [("P2", "T0", "P0", "fim_de_serie")]
    assert r.vendas[0]["valor"] == pytest.approx(120.0)
    assert h["vendas_regra_periodo"].sum() == 0


def test_saida_c_sem_vender_deslistado_continua_perda_total():
    """
    Regressão do padrão (seção 5: "em A–K a (c) continua perda total"): o mesmo painel com `vender_deslistado=False`
    perde a posição inteira, o custo vira prejuízo compensável e nada volta ao caixa.
    """
    d, dec, rod = _painel_saida_c(False)
    r = motor(d, dec, rebalancear=rod, aliquota_ganho_capital=0.15)
    h = r.historico
    assert h["saida_perdida_periodo"].iloc[2] == pytest.approx(120.0)
    assert h["perda_delistagem_periodo"].iloc[2] == pytest.approx(100.0)  # o custo de aquisição
    assert h["prejuizo_acumulado_fim_periodo"].iloc[2] == pytest.approx(100.0)
    assert h["imposto_pago_periodo"].sum() == 0.0
    assert h["caixa_ocioso_fim_periodo"].iloc[2] == pytest.approx(0.0)
    assert r.holdings_por_periodo["P3"] == pytest.approx({"T1": 10.0})  # só o aporte de P3
    assert [x["motivo"] for x in r.vendas] == ["perda_total"]


def test_saida_c_com_prejuizo_compensa_o_ganho_de_saida_posterior():
    """
    Imposto do mês com compensação de prejuízo (seção 5, nº187), só nas saídas forçadas vendidas: T0 sai (c) com
    perda de 10 no mês 2 (sem imposto, prejuízo 10); T1 sai (c) com ganho de 30 no mês 4: base 30 − 10 = 20, imposto 3.
    O líquido reaplica na rodada do mês 5, na única candidata (T2). Rodadas só nos meses 0 e 5.
    """
    preco = np.array([[10.0, 10.0, 10.0], [8.0, 12.0, 10.0], [0.0, 14.0, 10.0], [0.0, 16.0, 10.0], [0.0, 0.0, 10.0],
                      [0.0, 0.0, 10.0]])
    presente = preco > 0
    d = dados(preco, presente=presente, preco_negociado=presente, tipo_saida=np.array(["c", "c", ""], dtype=object),
              sucessor=np.array([-1, -1, -1]), vender_deslistado=True)
    cand = np.zeros((6, 3), dtype=bool)
    cand[0, 0] = cand[0, 1] = True
    cand[5, 2] = True
    rod = np.array([True, False, False, False, False, True])
    r = motor(d, proprietario(cand), rebalancear=rod, aliquota_ganho_capital=0.15)
    h = r.historico
    # P0: n = 2, alvo de peso 50: 5 ações de T0 e 5 de T1 (custo 50 cada)
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 5.0, "T1": 5.0})
    # P2: T0 sai a 5 × 8 = 40, perda 10
    assert h["saida_vendida_periodo"].iloc[2] == pytest.approx(40.0)
    assert h["prejuizo_acumulado_fim_periodo"].iloc[2] == pytest.approx(10.0)
    assert h["imposto_pago_periodo"].iloc[2] == pytest.approx(0.0)
    # P4: T1 sai a 5 × 16 = 80, ganho 30, compensa 10: base 20, imposto 3; prejuízo zerado
    assert h["saida_vendida_periodo"].iloc[4] == pytest.approx(80.0)
    assert h["ganho_liquido_realizado_periodo"].iloc[4] == pytest.approx(20.0)
    assert h["imposto_pago_periodo"].iloc[4] == pytest.approx(3.0)
    assert h["prejuizo_acumulado_fim_periodo"].iloc[4] == pytest.approx(0.0)
    assert h["caixa_ocioso_fim_periodo"].iloc[4] == pytest.approx(117.0)  # 40 + 80 − 3
    # P5: C = 117 + 100 = 217 em T2 a 10
    assert r.holdings_por_periodo["P5"] == pytest.approx({"T2": 21.7})
    assert [x["motivo"] for x in r.vendas] == ["fim_de_serie", "fim_de_serie"]


def test_saida_c_paga_a_corretagem_de_venda():
    """
    No cenário `corretagem` (seção 5): a saída (c) paga a corretagem de venda, que entra no ganho realizado; a compra
    paga a da ordem. Corretagem fixa de 1 por ordem, sem ISS.
    """
    d, dec, rod = _painel_saida_c(True)
    r = motor(d, dec, rebalancear=rod, aliquota_ganho_capital=0.15, corretagem=CORRETAGEM_FIXA_1)
    h = r.historico
    # P0: parte 100 = ordem 99 + corretagem 1: 9,9 ações, custo 100
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 9.9})
    # P2: vende 9,9 × 12 = 118,8; corretagem 1; ganho 118,8 − 1 − 100 = 17,8; imposto 2,67; caixa 115,13
    assert h["imposto_pago_periodo"].iloc[2] == pytest.approx(0.15 * 17.8)
    assert h["caixa_ocioso_fim_periodo"].iloc[2] == pytest.approx(118.8 - 1.0 - 0.15 * 17.8)
    # P3: C = 215,13; ordem 214,13 + corretagem 1 em T1 a 10
    assert r.holdings_por_periodo["P3"] == pytest.approx({"T1": (118.8 - 1.0 - 0.15 * 17.8 + 100.0 - 1.0) / 10.0})


# ---------------------------------------------------------------------------
# Alocação 1/n (seção 4.3)
# ---------------------------------------------------------------------------


def test_alocar_1n_uma_empresa():
    """
    Seção 4.3 com uma empresa: n = 1, o alvo de peso é o patrimônio inteiro. Carteira vazia: todo o caixa vai à
    candidata (a concentração da fase de construção, seção 10). Posição já aberta: conta uma vez só em n.
    """
    assert portfolio.alocar_1n(1000.0, 1000.0, np.zeros(3), [1]).tolist() == pytest.approx([1000.0])
    # posição de 500 candidata, caixa 300, W = 800: n = 1, alvo 800, falta 300
    assert portfolio.alocar_1n(300.0, 800.0, np.array([500.0]), [0]).tolist() == pytest.approx([300.0])
    # fração investida < 1 (a régua): investir 50 de C = 100, W = 100; n = 1, alvo 100: recebe os 50
    assert portfolio.alocar_1n(50.0, 100.0, np.zeros(2), [0]).tolist() == pytest.approx([50.0])


def test_alocar_1n_duas_empresas():
    """
    Seção 4.3 com duas empresas: (i) partes iguais até W ÷ n às que estão abaixo dele; quem já passou de W ÷ n não
    recebe em (i); (ii) a sobra em partes iguais a todas as candidatas.
    """
    # A 600, B 0, caixa 300, W 900: n = 2, alvo 450; A acima, B recebe tudo
    assert portfolio.alocar_1n(300.0, 900.0, np.array([600.0, 0.0]), [0, 1]).tolist() == pytest.approx([0.0, 300.0])
    # A 100, B 100, caixa 1000, W 1200: n = 2, alvo 600; (i) 500 + 500, nada sobra
    assert portfolio.alocar_1n(1000.0, 1200.0, np.array([100.0, 100.0]), [0, 1]).tolist() == pytest.approx([500.0, 500.0])
    # só A candidata (B aberta, não candidata): n = 2, alvo 600; (i) A 500; (ii) a sobra 500 também vai para A
    assert portfolio.alocar_1n(1000.0, 1200.0, np.array([100.0, 100.0]), [0]).tolist() == pytest.approx([1000.0])


def test_alocar_1n_posicao_nao_candidata_conta_em_n_e_nao_recebe():
    """
    Seção 4.3: n = posições abertas (candidatas ou não) ∪ candidatas do alvo. A nova (0), C candidata com 300, B
    aberta não candidata com 300; caixa 300, W 900: n = 3, alvo 300; C já está no alvo, A recebe os 300.
    Se B não contasse em n (n = 2, alvo 450), A e C receberiam 150 cada — resultado errado.
    """
    compra = portfolio.alocar_1n(300.0, 900.0, np.array([0.0, 300.0, 300.0]), [0, 2])
    assert compra.tolist() == pytest.approx([300.0, 0.0])


def test_alocar_1n_candidata_acima_do_alvo_so_recebe_no_passo_ii():
    """
    Seção 4.3 (ii), desequilíbrio permitido: A candidata com 500, B nova, C aberta não candidata com 100; caixa 400,
    W 1000: n = 3, alvo 333,33; (i) B recebe 333,33 (até o alvo); (ii) a sobra 66,67 em partes iguais a A e B.
    """
    compra = portfolio.alocar_1n(400.0, 1000.0, np.array([500.0, 0.0, 100.0]), [0, 1])
    assert compra.tolist() == pytest.approx([200.0 / 6.0, 1000.0 / 3.0 + 200.0 / 6.0])  # 33,33 e 366,67


def test_alocar_1n_tres_empresas_redivide_a_sobra_de_quem_enche():
    """
    Seção 4.3 (i), a divisão do `alocar_com_teto`: A 250, B 0, C 50, todas candidatas; caixa 300, W 600: alvo 200; A
    acima (nada em (i)); partes de 150 para B e C; C enche com 150 (falta 150), B recebe 150 (falta 200, sobra 0).
    Carteira vazia com 3 candidatas: partes iguais.
    """
    compra = portfolio.alocar_1n(300.0, 600.0, np.array([250.0, 0.0, 50.0]), [0, 1, 2])
    assert compra.tolist() == pytest.approx([0.0, 150.0, 150.0])
    assert portfolio.alocar_1n(300.0, 300.0, np.zeros(3), [0, 1, 2]).tolist() == pytest.approx([100.0] * 3)


def test_alocar_1n_dez_ou_mais_empresas_sem_limite_de_n():
    """
    Não há N (seção 4.2): 12 candidatas novas recebem cada uma 1/12. Com 2 posições abertas não candidatas de 50 e 10
    candidatas novas, caixa 1100, W 1200: n = 12, alvo 100; (i) 100 a cada candidata; (ii) a sobra 100 em 10 partes.
    """
    compra = portfolio.alocar_1n(1200.0, 1200.0, np.zeros(12), list(range(12)))
    assert compra.tolist() == pytest.approx([100.0] * 12)
    valores = np.zeros(12)
    valores[:2] = 50.0
    compra = portfolio.alocar_1n(1100.0, 1200.0, valores, list(range(2, 12)))
    assert compra.tolist() == pytest.approx([110.0] * 10)


def test_alocar_1n_sem_candidata_ou_sem_caixa_nada_e_comprado():
    """Seção 4.3: sem candidata, nada é comprado (o caixa fica no CDI); sem caixa, nenhuma compra."""
    vazio = portfolio.alocar_1n(100.0, 100.0, np.zeros(2), [])
    assert len(vazio) == 0 and float(np.sum(vazio)) == 0.0
    assert portfolio.alocar_1n(0.0, 500.0, np.array([500.0, 0.0]), [0, 1]).tolist() == pytest.approx([0.0, 0.0])


def test_alocar_1n_conserva_o_caixa_e_respeita_o_passo_i():
    """
    Propriedades da seção 4.3 em casos aleatórios: soma = caixa a investir (com candidata), nenhuma parte negativa, a
    ordem do alvo não muda quanto cada empresa recebe, e, quando o caixa não cobre o espaço até W ÷ n, nenhuma candidata
    termina acima de W ÷ n (o passo (ii) só existe com sobra).
    """
    rng = np.random.default_rng(0)
    for _ in range(300):
        K = int(rng.integers(1, 15))
        valores = rng.choice([0.0, 1.0], size=K) * rng.uniform(0.0, 1000.0, size=K)
        alvo = [int(i) for i in np.flatnonzero(rng.random(K) < 0.5)]
        if not alvo:
            continue
        caixa = float(rng.uniform(1.0, 3000.0))
        investir = caixa * float(rng.choice([1.0, rng.uniform(0.1, 1.0)]))
        W = float(valores.sum()) + caixa
        compra = np.asarray(portfolio.alocar_1n(investir, W, valores, alvo), dtype=float)
        assert compra.shape == (len(alvo),)
        assert compra.sum() == pytest.approx(investir)
        assert (compra >= -1e-9).all()
        invertido = np.asarray(portfolio.alocar_1n(investir, W, valores, alvo[::-1]), dtype=float)
        np.testing.assert_allclose(invertido[::-1], compra, atol=1e-9)
        n = int(np.count_nonzero((valores > 0) | np.isin(np.arange(K), alvo)))
        alvo_peso = W / n
        espaco = sum(max(alvo_peso - valores[i], 0.0) for i in alvo)
        if investir < espaco - 1e-9:
            depois = valores[alvo] + compra
            assert (depois <= np.maximum(alvo_peso, valores[alvo]) + 1e-6).all()


# ---------------------------------------------------------------------------
# Decisor proprietário: nunca vende, sem N (seções 4.1, 4.2 e 5)
# ---------------------------------------------------------------------------


def test_decisor_proprietario_alvo_e_toda_candidata_e_nunca_vende():
    """
    `tese.DecisorProprietario` (seções 4.2 e 5): o alvo é toda candidata no universo com preço no mês — sem N (n = 1
    é ignorado) e sem ordem —; a posição aberta que não é candidata (T3) fica fora do alvo e não é vendida; nunca há
    venda. T2 sem preço e T4 fora do universo não entram. Fração 1.
    """
    preco = np.array([[10.0, 10.0, 0.0, 10.0, 10.0]])
    cand = np.array([[True, True, True, False, True]])
    universo = np.array([[True, True, True, True, False]])
    est = proprietario(cand).iniciar(dados(preco), universo, 1, np.random.default_rng(0))
    holdings = np.array([5.0, 0.0, 0.0, 3.0, 0.0])
    decisao = est.rodada(0, holdings, np.array([0, -1, -1, 0, -1]), preco[0])
    assert list(decisao.vender) == []
    assert sorted(int(i) for i in decisao.alvo) == [0, 1]
    assert decisao.fracao == pytest.approx(1.0)


def test_nunca_vende_quem_perde_aprovacao_ou_margem():
    """
    Nenhuma venda por regra (seção 5) e a posição que deixa de ser candidata fica sem caixa (seção 4.2): T0 perde a
    aprovação no mês 1; T1 passa do V_base,I (P = 18 > 17, a tese realizada do K) no mês 1; T2 é candidata sempre. Em
    14 meses (passados os 12 da tese quebrada do K), T0 e T1 guardam as unidades do mês 0, e todo o caixa vai a T2.
    """
    T = 14
    v = Valores(T, 3)
    for k in range(3):
        v.por(k, **BOM)
    preco = np.full((T, 3), 10.0)
    preco[1:, 1] = 18.0
    aprovada = np.ones((T, 3), dtype=bool)
    aprovada[1:, 0] = False
    r = rodar(preco, tese.decisor_proprietario(combinado(v, preco), aprovada))
    h = r.historico
    # P0: 3 candidatas, n = 3, alvo 33,33: 3,333 ações cada
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 10 / 3, "T1": 10 / 3, "T2": 10 / 3})
    # P1 em diante: só T2 é candidata; (i) até o alvo e (ii) a sobra: os 100 inteiros, 10 ações por mês
    assert all(r.selecionados_por_periodo[p] == ["T2"] for p in r.periodos[1:])
    assert r.holdings_por_periodo["P13"] == pytest.approx({"T0": 10 / 3, "T1": 10 / 3, "T2": 10 / 3 + 130.0})
    assert r.vendas == []
    assert h["vendas_regra_periodo"].sum() == 0
    assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([0.0] * T)
    assert h["n_ativos_carteira"].tolist() == [3] * T


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_trajetoria_do_p_segue_as_regras_num_painel_aleatorio(seed):
    """
    Num painel sintético (o do K: passeio aleatório, valores que mudam a cada 6 meses, aprovação em blocos, universo
    com buracos), com todo mês rodada (seções 4 e 5):
    - nenhuma venda; unidades nunca diminuem (sem saída forçada no painel);
    - o alvo é exatamente o conjunto das candidatas do mês (grupo com confiança ∩ aprovada ∩ universo, P < V_cons,I,
      margem ≤ 90%);
    - a compra é a alocação 1/n com C = caixa parado + aporte e W = Σ unidades × preço + C;
    - com candidata, o caixa zera (fração 1); sem candidata, acumula;
    - as compras novas são as empresas que entram; os reforços, entre as abertas do alvo.
    """
    T, K = 48, 12
    v, preco, aprovada, universo = _painel_aleatorio(seed, T, K)
    vc = combinado(v, preco)
    r = rodar(preco, tese.decisor_proprietario(vc, aprovada), universo=universo)
    h = r.historico
    cand = vc.candidata(True) & aprovada & universo
    assert h["compras_novas_periodo"].sum() > 0
    assert r.vendas == [] and h["vendas_regra_periodo"].sum() == 0
    antes: dict = {}
    caixa = 0.0
    for t, p in enumerate(r.periodos):
        alvo = [i for i in range(K) if cand[t, i]]
        assert sorted(_idx(tk) for tk in r.selecionados_por_periodo[p]) == alvo, (seed, p)
        valores = np.array([antes.get(f"T{i}", 0.0) * preco[t, i] for i in range(K)])
        C = caixa + 100.0
        W = float(valores.sum()) + C
        esperado = dict(antes)
        if alvo:
            compra = portfolio.alocar_1n(C, W, valores, alvo)
            for i, c in zip(alvo, compra):
                if c > 0:
                    esperado[f"T{i}"] = esperado.get(f"T{i}", 0.0) + c / preco[t, i]
        agora = r.holdings_por_periodo[p]
        assert set(agora) == set(esperado), (seed, p)
        assert agora == pytest.approx(esperado, rel=1e-9, abs=1e-9), (seed, p)
        for tk, u in antes.items():
            assert agora[tk] >= u - 1e-12, (seed, p, tk)  # nunca diminui
        assert h["caixa_ocioso_fim_periodo"].iloc[t] == pytest.approx(0.0 if alvo else C, abs=1e-6), (seed, p)
        novas = [tk for tk in agora if tk not in antes]
        assert h["compras_novas_periodo"].iloc[t] == len(novas), (seed, p)
        reforcadas = [tk for tk in antes if agora[tk] > antes[tk] * (1.0 + 1e-9)]
        abertas_no_alvo = [tk for tk in antes if _idx(tk) in alvo]
        assert len(reforcadas) <= h["reforcos_periodo"].iloc[t] <= len(abertas_no_alvo), (seed, p)
        caixa = float(h["caixa_ocioso_fim_periodo"].iloc[t])
        antes = agora


# ---------------------------------------------------------------------------
# O motor com a alocação 1/n (seções 4.2, 4.3 e 6)
# ---------------------------------------------------------------------------


def test_caixa_acumulado_vai_inteiro_a_unica_candidata_quando_ela_aparece():
    """
    Sem candidata, o caixa espera e entra inteiro na rodada seguinte (seção 4.3); quando a 1ª candidata aparece, recebe
    tudo (n = 1, alvo de peso = W). T0 candidata a partir do mês 2, preço 10.
    """
    preco = np.full((4, 2), 10.0)
    cand = np.zeros((4, 2), dtype=bool)
    cand[2:, 0] = True
    r = rodar(preco, proprietario(cand))
    h = r.historico
    # P0, P1: sem candidata, 100 e 200 no caixa; P2: C = 300, 30 ações; P3: C = 100, W = 400, falta 100: +10 ações
    assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([100.0, 200.0, 0.0, 0.0])
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 30.0})
    assert r.holdings_por_periodo["P3"] == pytest.approx({"T0": 40.0})
    assert h["compras_novas_periodo"].tolist() == [0, 0, 1, 0]
    assert h["reforcos_periodo"].tolist() == [0, 0, 0, 1]
    assert h["fracao_investida_periodo"].tolist() == pytest.approx([0.0, 0.0, 1.0, 1.0])


def test_caixa_sem_candidata_rende_cdi_e_entra_na_rodada():
    """Sem candidata, C fica no CDI (seção 4.3, nº160): CDI de 1% ao mês; T0 candidata só no mês 2."""
    preco = np.full((3, 1), 10.0)
    cand = np.array([[False], [False], [True]])
    r = rodar(preco, proprietario(cand), remunerar_caixa_cdi=np.full(3, 0.01))
    h = r.historico
    # P0: 100; P1: 100 × 1,01 + 100 = 201; P2: 201 × 1,01 + 100 = 303,01, tudo em T0
    assert h["juros_caixa_periodo"].tolist() == pytest.approx([0.0, 1.0, 2.01])
    assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([100.0, 201.0, 0.0])
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 30.301})


def test_n_conta_todas_as_posicoes_abertas_inclusive_as_nao_candidatas():
    """
    n = posições abertas (todas) ∪ candidatas do alvo (seção 4.3). Aporte 300. Mês 0: T0 e T1 candidatas a 10 (150
    cada, 15 ações). Mês 1: T0 a 20 deixa de ser candidata (fica e não recebe); T1 e T2 candidatas a 10.
    T0 = 300, T1 = 150, T2 = 0, C = 300, W = 750, n = 3, alvo 250: (i) partes de 150; T1 enche com 100; T2 recebe 200.
    Com n contando só o alvo (n = 2, alvo 375), T1 e T2 receberiam 150 cada — errado.
    """
    preco = np.array([[10.0, 10.0, 10.0], [20.0, 10.0, 10.0]])
    cand = np.array([[True, True, False], [False, True, True]])
    r = rodar(preco, proprietario(cand), m=300.0)
    h = r.historico
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 15.0, "T1": 15.0})
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 15.0, "T1": 25.0, "T2": 20.0})
    assert sorted(r.selecionados_por_periodo["P1"]) == ["T1", "T2"]
    assert h["compras_novas_periodo"].tolist() == [2, 1]
    assert h["reforcos_periodo"].tolist() == [0, 1]
    assert h["n_ativos_carteira"].tolist() == [2, 3]
    assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([0.0, 0.0])
    assert h["vendas_regra_periodo"].sum() == 0


def test_provento_creditado_vai_a_1a_rodada_pela_alocacao_1n():
    """
    Dividendos `carteira` (seção 6): o provento é creditado no mês da data-ex e aplicado na 1ª rodada a partir dele,
    pela seção 4.3. Rodadas nos meses 0 e 2; provento de 1 por ação de T0 no mês 1. T0 candidata no mês 0, T1 no 2.
    P0: 10 ações de T0. P1: provento 10 no caixa. P2: C = 10 + 100 = 110, W = 100 + 110 = 210, n = 2, alvo 105:
    (i) T1 recebe 105; (ii) a sobra 5 também: 11 ações.
    """
    preco = np.full((3, 2), 10.0)
    div = np.zeros((3, 2))
    div[1, 0] = 1.0
    cand = np.array([[True, False], [False, False], [False, True]])
    r = motor(dados(preco, dividendo=div), proprietario(cand), rebalancear=np.array([True, False, True]))
    h = r.historico
    assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([0.0, 10.0, 0.0])
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 10.0, "T1": 11.0})


def test_corretagem_por_ordem_na_alocacao_1n():
    """
    Corretagem por ordem (seção 4.3, como no K): a parte de cada candidata paga a corretagem e o resto compra ações; a
    parte que não cobre a corretagem mínima não vira ordem e fica no caixa. Corretagem fixa de 10, sem ISS.
    """
    preco = np.full((1, 3), 10.0)
    # 2 candidatas, C = 100: parte 50 = ordem 40 + corretagem 10: 4 ações cada
    r = rodar(preco, proprietario([[True, True, False]]), corretagem=CORRETAGEM_FIXA_10)
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 4.0, "T1": 4.0})
    assert r.historico["corretagem_periodo"].iloc[0] == pytest.approx(20.0)
    assert r.historico["caixa_ocioso_fim_periodo"].iloc[0] == pytest.approx(0.0)
    # 3 candidatas, C = 15: partes de 5 não pagam a corretagem: nenhuma ordem, 15 no caixa
    r = rodar(preco, proprietario([[True, True, True]]), m=15.0, corretagem=CORRETAGEM_FIXA_10)
    h = r.historico
    assert r.holdings_por_periodo["P0"] == {}
    assert h["ordens_sem_valor_periodo"].iloc[0] == 3
    assert h["compras_novas_periodo"].iloc[0] == 0 and h["reforcos_periodo"].iloc[0] == 0
    assert h["caixa_ocioso_fim_periodo"].iloc[0] == pytest.approx(15.0)


def test_alocacao_teto_continua_o_padrao_do_motor():
    """
    `alocacao="teto"` é o padrão do motor de tese (o K_REF e A–K não mudam): com uma candidata e N = 10, o teto de 1/N
    compra 10 de 100 (1 ação) e deixa 90 no caixa; com `alocacao="1n"` (o P), a mesma candidata recebe os 100.
    """
    preco = np.full((1, 2), 10.0)
    cand = [[True, False]]
    d = dados(preco)
    uni = np.ones((1, 2), dtype=bool)
    padrao = portfolio.simular_carteira_tese(d, uni, proprietario(cand), n=10, m=100.0, seed=0, guardar_holdings=True)
    assert padrao.holdings_por_periodo["P0"] == pytest.approx({"T0": 1.0})
    assert padrao.historico["caixa_ocioso_fim_periodo"].iloc[0] == pytest.approx(90.0)
    teto = motor(d, proprietario(cand), alocacao="teto")
    pd.testing.assert_frame_equal(teto.historico, padrao.historico)
    um_n = motor(d, proprietario(cand), alocacao="1n")
    assert um_n.holdings_por_periodo["P0"] == pytest.approx({"T0": 10.0})
    assert um_n.historico["caixa_ocioso_fim_periodo"].iloc[0] == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# Candidata: principal e variante P_BASE (seção 4.1; D1)
# ---------------------------------------------------------------------------


def _painel_entrada():
    """
    Um mês, V_I = (15, 17, 19) em T0–T7 (no grupo com confiança), T8 com D > 3; aprovadas todas menos T7.
    Preços: T0 10 (margem 1/3); T1 16 (V_cons < P ≤ V_base); T2 17 (= V_base); T3 17,5 (> V_base); T4 1,5 (margem
    90% exata); T5 1,4 (margem 90,7%); T6 15 (= V_cons, margem 0); T7 10 reprovada; T8 10 fora do grupo.
    """
    v = Valores(1, 9)
    for k in range(8):
        v.por(k, **BOM)
    v.por(8, **DIVERGENTE)
    preco = np.array([[10.0, 16.0, 17.0, 17.5, 1.5, 1.4, 15.0, 10.0, 10.0]])
    aprovada = np.array([[True] * 7 + [False, True]])
    return combinado(v, preco), aprovada, preco


def test_candidata_principal_e_a_do_k():
    """
    Principal (seção 4.1): no grupo elegível (grupo com confiança do I ∩ aprovada), P < V_cons,I e margem ≤ 90% — a
    candidata do K. Só T0 e T4. O padrão de `entrada` é o conservador.
    """
    vc, aprovada, _ = _painel_entrada()
    dec = tese.decisor_proprietario(vc, aprovada)
    assert isinstance(dec, tese.DecisorProprietario)
    esperado = [[True, False, False, False, True, False, False, False, False]]
    assert np.asarray(dec.candidata, dtype=bool).tolist() == esperado
    np.testing.assert_array_equal(np.asarray(dec.candidata, dtype=bool), vc.candidata(True) & aprovada)
    cons = tese.decisor_proprietario(vc, aprovada, entrada="conservador")
    np.testing.assert_array_equal(np.asarray(cons.candidata, dtype=bool), np.asarray(dec.candidata, dtype=bool))
    m = vc.margem()
    c = np.asarray(dec.candidata, dtype=bool)
    np.testing.assert_allclose(np.asarray(dec.margem, dtype=float)[c], m[c])  # margem = 1 − P/V_cons,I: 1/3 e 0,9


def test_candidata_da_variante_p_base_inclui_a_do_principal():
    """
    Variante `P_BASE` (seção 4.1, D1): no grupo elegível, P ≤ V_base,I e a guarda de margem ≤ 90% sobre V_cons,I. T1
    (V_cons < P ≤ V_base), T2 (P = V_base) e T6 (P = V_cons) são candidatas só na variante; T3 (P > V_base), T5 (margem
    acima de 90%), T7 (reprovada) e T8 (fora do grupo) em nenhuma. Toda candidata do principal é da variante.
    """
    vc, aprovada, _ = _painel_entrada()
    base = np.asarray(tese.decisor_proprietario(vc, aprovada, entrada="base").candidata, dtype=bool)
    principal = np.asarray(tese.decisor_proprietario(vc, aprovada).candidata, dtype=bool)
    assert base.tolist() == [[True, True, True, False, True, False, True, False, False]]
    assert not (principal & ~base).any()


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_principal_contido_na_variante_num_painel_aleatorio(seed):
    """Toda candidata do principal é candidata da variante (seção 4.1), mês a mês, num painel aleatório."""
    v, preco, aprovada, _ = _painel_aleatorio(seed)
    vc = combinado(v, preco)
    principal = np.asarray(tese.decisor_proprietario(vc, aprovada).candidata, dtype=bool)
    base = np.asarray(tese.decisor_proprietario(vc, aprovada, entrada="base").candidata, dtype=bool)
    assert principal.any() and (base & ~principal).any()
    assert not (principal & ~base).any()
    m = vc.margem()
    with np.errstate(invalid="ignore"):
        regra = (vc.grupo(True) & aprovada & vc.avaliavel & (vc.preco > 0) & (vc.preco <= vc.valores["base"])
                 & (m <= valor_justo.TETO_MARGEM))
    np.testing.assert_array_equal(base, regra)


# ---------------------------------------------------------------------------
# Réguas com a agenda do P: CX_P e QN_P (seção 8.2; D3)
# ---------------------------------------------------------------------------


def test_agenda_proprietario_le_a_trajetoria():
    """
    A agenda (seção 8.2): por rodada, as compras novas executadas, os reforços executados e a fração investida — as
    colunas `compras_novas_periodo`, `reforcos_periodo` e `fracao_investida_periodo` da trajetória do P.
    """
    preco = np.array([[10.0, 10.0, 10.0], [20.0, 10.0, 10.0]])
    r = rodar(preco, proprietario([[True, True, False], [False, True, True]]), m=300.0)
    a = tese.AgendaProprietario.da_trajetoria(r.historico)
    assert np.asarray(a.novas).tolist() == [2, 1]
    assert np.asarray(a.reforcos).tolist() == [0, 1]
    assert np.asarray(a.fracao, dtype=float).tolist() == pytest.approx([1.0, 1.0])


def _espelho(agenda, preco, mascara, negociado=None, m=100.0, seed=0):
    preco = np.asarray(preco, dtype=float)
    neg = np.ones(preco.shape, dtype=bool) if negociado is None else np.asarray(negociado, dtype=bool)
    d = dados(preco, preco_negociado=neg)
    return motor(d, tese.DecisorEspelhoProprietario(agenda), m=m, universo=mascara, seed=seed)


def test_espelho_copia_a_agenda_e_so_compra_na_mascara():
    """
    `DecisorEspelhoProprietario` (seção 8.2): em cada rodada, os reforços sorteados entre as abertas com negócio, as
    novas sorteadas na máscara (CX: grupo elegível; QN: aprovadas), a mesma fração de C, pela alocação 1/n; nunca vende.
    Máscara T0–T3; T4 e T5 fora. Agenda: novas (2, 1, 0), reforços (0, 2, 1), fração (1; 0,5; 1).
    P0: 2 novas de 50 (5 ações cada). P1: C = 100, investe 50, W = 200, n = 3, alvo 66,67: as 2 abertas recebem 16,67
    cada e a nova 16,67; caixa 50. P2: C = 150 a uma só aberta. Total de ações: 10, 15, 30.
    """
    preco = np.full((3, 6), 10.0)
    mascara = np.zeros((3, 6), dtype=bool)
    mascara[:, :4] = True
    agenda = tese.AgendaProprietario(novas=np.array([2, 1, 0]), reforcos=np.array([0, 2, 1]),
                                     fracao=np.array([1.0, 0.5, 1.0]))
    for seed in range(10):
        r = _espelho(agenda, preco, mascara, seed=seed)
        h = r.historico
        assert h["compras_novas_periodo"].tolist() == [2, 1, 0], seed
        assert h["reforcos_periodo"].tolist() == [0, 2, 1], seed
        assert h["fracao_investida_periodo"].tolist() == pytest.approx([1.0, 0.5, 1.0]), seed
        assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([0.0, 50.0, 0.0]), seed
        assert h["n_ativos_carteira"].tolist() == [2, 3, 3], seed
        assert r.vendas == [] and h["vendas_regra_periodo"].sum() == 0, seed
        totais = [sum(r.holdings_por_periodo[p].values()) for p in r.periodos]
        assert totais == pytest.approx([10.0, 15.0, 30.0]), seed
        assert all(_idx(tk) < 4 for p in r.periodos for tk in r.holdings_por_periodo[p]), seed
        antes: dict = {}
        for p in r.periodos:
            agora = r.holdings_por_periodo[p]
            assert all(agora[tk] >= u - 1e-12 for tk, u in antes.items()), (seed, p)  # nunca diminui
            antes = agora


def test_espelho_compra_menos_novas_quando_a_mascara_nao_tem():
    """A régua compra menos novas se não houver (seção 8.2): a agenda pede 5, a máscara tem 4: compra as 4."""
    preco = np.full((1, 6), 10.0)
    mascara = np.array([[True, True, True, True, False, False]])
    agenda = tese.AgendaProprietario(novas=np.array([5]), reforcos=np.array([0]), fracao=np.array([1.0]))
    r = _espelho(agenda, preco, mascara)
    assert r.historico["compras_novas_periodo"].iloc[0] == 4
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 2.5, "T1": 2.5, "T2": 2.5, "T3": 2.5})


def test_espelho_so_reforca_e_so_compra_com_negocio_no_mes():
    """
    Seção 8.2: os reforços são sorteados entre as posições abertas com negócio no mês, e as novas entre as empresas com
    negócio e preço. P0: T2 sem negócio — as 2 novas são T0 e T1 (5 ações cada). P1: T0 sem negócio; a agenda pede 2
    reforços, só T1 pode: C = 100, W = 200, n = 2, alvo 100; (i) T1 recebe 50; (ii) a sobra 50 também: T1 = 15 ações.
    """
    preco = np.full((2, 3), 10.0)
    negociado = np.array([[True, True, False], [False, True, True]])
    agenda = tese.AgendaProprietario(novas=np.array([2, 0]), reforcos=np.array([0, 2]), fracao=np.array([1.0, 1.0]))
    for seed in range(5):
        r = _espelho(agenda, preco, np.ones((2, 3), dtype=bool), negociado=negociado, seed=seed)
        assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 5.0, "T1": 5.0}), seed
        assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 5.0, "T1": 15.0}), seed
        assert r.historico["reforcos_periodo"].tolist() == [0, 1], seed


@pytest.mark.parametrize("seed", [1, 2])
def test_espelho_no_universo_inteiro_reproduz_as_contagens_do_p(seed):
    """
    A régua com a agenda do P (seção 8.2) num painel aleatório, com a máscara = o universo inteiro (sempre há empresas
    para sortear: o pool da régua tem o mesmo tamanho do do P): as compras novas, o número de posições e a fração
    investida são os do P em toda rodada; os reforços executados, no máximo os do P (o reforço acima de W ÷ n só recebe
    no passo (ii)); nunca vende.
    """
    T, K = 48, 12
    v, preco, aprovada, _ = _painel_aleatorio(seed, T, K)
    d = dados(preco, preco_negociado=np.ones((T, K), dtype=bool))
    rp = motor(d, tese.decisor_proprietario(combinado(v, preco), aprovada))
    agenda = tese.AgendaProprietario.da_trajetoria(rp.historico)
    for s in range(3):
        rx = motor(d, tese.DecisorEspelhoProprietario(agenda), seed=s)
        hp, hx = rp.historico, rx.historico
        assert hx["compras_novas_periodo"].tolist() == hp["compras_novas_periodo"].tolist(), s
        assert hx["n_ativos_carteira"].tolist() == hp["n_ativos_carteira"].tolist(), s
        assert hx["fracao_investida_periodo"].tolist() == pytest.approx(hp["fracao_investida_periodo"].tolist()), s
        assert (hx["reforcos_periodo"].to_numpy() <= hp["reforcos_periodo"].to_numpy()).all(), s
        assert rx.vendas == [] and hx["vendas_regra_periodo"].sum() == 0, s


# ---------------------------------------------------------------------------
# Variantes, réguas e config.yaml (seções 8.1–8.3 e 9)
# ---------------------------------------------------------------------------


def _cfg_p():
    return config.ConfigBacktest.carregar_yaml(CONFIG_P)


def test_config_yaml_do_estudo_p():
    """
    O `config.yaml` (seções 2, 5, 8.1 e 9): estudo P, tipo `proprietario`, janela 2001-01 a 2025-12, N = 10 (só do
    K_REF e do A_ref), aporte 4.000 (o cenário principal tem 12.000), semente 42, 500 simulações, a saída (c) ao último
    preço, o motor de tese, 15% de imposto, 1 classe por empresa, histerese 1,5, caixa no CDI e os parâmetros do I.
    """
    cfg = _cfg_p()
    assert cfg.estudo == "P"
    assert cfg.extra.get("tipo") == "proprietario"
    assert (cfg.periodo_inicio, cfg.periodo_fim) == ("2001-01", "2025-12")
    assert (cfg.n, cfg.aporte_anual, cfg.seed_base, cfg.n_sims) == (10, 4000.0, 42, 500)
    assert cfg.deslistagem == "sucessao_ultimo_preco"
    assert cfg.mecanismo_carteira == "tese"
    assert cfg.aliquota_ganho_capital == pytest.approx(0.15)
    assert cfg.dedupe_empresa == "antes"
    assert cfg.histerese_liquidez == pytest.approx(1.5)
    assert cfg.remunerar_caixa_cdi is True
    assert int(cfg.extra.get("minimo_metodos")) == 2
    assert float(cfg.extra.get("limite_divergencia")) == 3.0
    assert float(cfg.extra.get("limite_largura")) == 1.0
    assert config.CENARIO_PRINCIPAL == "Q_carteira_corretagem_a12000"


def test_variantes_do_estudo_p_familias_e_reguas():
    """
    As variantes do P (seções 8.1–8.3), nesta ordem: P, CX_P, QN_P, P_BASE, CX_P_BASE, QN_P_BASE, K_REF, A_ref (as
    réguas depois da estratégia cuja agenda copiam). P e P_BASE determinísticas, no motor de tese, cada uma na sua
    família (`proprietario`, `proprietario_variante`); CX_ e QN_ com 500 simulações, espelho da sua estratégia, réguas;
    K_REF determinística, régua; tudo só no N padrão (sem grade de N).
    """
    cfg = _cfg_p()
    vs = estudo.variantes_do_estudo(cfg)
    assert [v.chave for v in vs] == CHAVES_P
    por = {v.chave: v for v in vs}
    assert all(v.so_n_padrao for v in vs)
    for chave, familia in (("P", "proprietario"), ("P_BASE", "proprietario_variante")):
        v = por[chave]
        assert (v.mecanismo, v.deterministico, v.familia, v.espelho_de) == ("tese", True, familia, None)
        assert not estudo.eh_referencia(v)
    for estrategia in ("P", "P_BASE"):
        for prefixo in ("CX_", "QN_"):
            v = por[prefixo + estrategia]
            assert v.espelho_de == estrategia
            assert v.mecanismo == "tese"
            assert not v.deterministico  # 500 simulações
            assert estudo.eh_referencia(v)
    k = por["K_REF"]
    assert (k.mecanismo, k.deterministico, k.espelho_de) == ("tese", True, None)
    assert estudo.eh_referencia(k)
    assert estudo.eh_referencia(por["A_ref"])
    assert [v.chave for v in vs if not estudo.eh_referencia(v)] == ["P", "P_BASE"]
    rodada = [v.chave for v in estudo.variantes_da_rodada(cfg)]
    assert rodada.count(estudo.CHAVE_REFERENCIA) == 1
    assert estudo.CHAVE_ROTACAO not in rodada  # sem motor rotativo


def test_mascaras_e_decisores_das_variantes_no_painel_do_grupo():
    """
    Seções 2, 4.1 e 8.2 no painel do grupo: P e P_BASE decidem pelo `DecisorProprietario` com a candidata do K (T0; T5
    é candidata, mas fora do universo do motor) e, no motor, só compram T0; a CX sorteia no grupo elegível (só T0); a QN
    entre as aprovadas no QMJ no universo, sem o grupo do I e sem olhar preço (T0, T2, T3, T4, T8); o K_REF é o
    decisor do K (`DecisorTese`, com venda).
    """
    ctx, preco = _painel_do_grupo()
    por = {v.chave: v for v in estudo.variantes_do_estudo(_cfg_p())}
    vc, apr = ctx.valor_combinado(), ctx.q.aprovada["QMJ"]
    for chave in ("P", "P_BASE"):
        v = por[chave]
        dec = v.selecionar(ctx)
        assert isinstance(dec, tese.DecisorProprietario), chave
        assert np.asarray(dec.candidata, dtype=bool).tolist() == [[True, False, False, False, False, True, False, False,
                                                                    False]], chave
        r = portfolio.simular_carteira_tese(dados(preco), np.asarray(v.mascara(ctx), dtype=bool), dec, n=10, m=100.0,
                                            seed=0, guardar_holdings=True, alocacao="1n")
        assert r.selecionados_por_periodo["P0"] == ["T0"], chave
        assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 10.0}), chave  # os 100 inteiros (n = 1)
    grupo = np.asarray(estudo.grupo_k(ctx), dtype=bool)
    qn = ctx.mascara(apenas_escolhidos=True) & apr
    assert qn.tolist() == [[True, False, True, True, True, False, False, False, True]]
    for estrategia in ("P", "P_BASE"):
        np.testing.assert_array_equal(np.asarray(por["CX_" + estrategia].mascara(ctx), dtype=bool), grupo)
        np.testing.assert_array_equal(np.asarray(por["QN_" + estrategia].mascara(ctx), dtype=bool), qn)
    dk = por["K_REF"].selecionar(ctx)
    assert isinstance(dk, tese.DecisorTese)
    np.testing.assert_array_equal(dk.candidata, tese.decisor_k(vc, apr).candidata)


def test_referencia_qualidade_sem_preco_pareada():
    """
    A `QN_` é uma referência pareada (seção 8.3: contra a `CX_` e a `QN_` da própria variante, com o p de
    aleatorização), com o nome "Qualidade sem preço" e o prefixo `QN_`, ao lado da CX (`CX_`).
    """
    assert estudo.REFERENCIA_QUALIDADE == "Qualidade sem preço"
    assert estudo.REFERENCIAS_PAREADAS.get(estudo.REFERENCIA_QUALIDADE) == "QN_"
    assert estudo.REFERENCIAS_PAREADAS.get(estudo.REFERENCIA_CX) == estudo.PREFIXO_CX == "CX_"


# ---------------------------------------------------------------------------
# Com dado real: só regras e estrutura (seções 2, 4, 5, 8)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx_real():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = dataclasses.replace(_cfg_p(), n_sims=3)
    c = estudo.preparar_contexto(cfg)
    c.valor_combinado()
    c.qualidade()
    return c


@pytest.fixture(scope="module")
def res_real(ctx_real):
    """O estudo inteiro (P, P_BASE, as CX_ e QN_, K_REF e A_ref) só no cenário principal, N padrão, 3 simulações."""
    return estudo.rodar_estudo(ctx_real.cfg, cenarios=[config.CENARIO_PRINCIPAL], ns=[ctx_real.cfg.n],
                               contexto=ctx_real)


def _candidatas_reais(ctx, entrada):
    esc = ctx.mascara(apenas_escolhidos=True)
    vc, q = ctx.valor_combinado(), ctx.qualidade()
    apr = q.aprovada["QMJ"]
    if entrada == "conservador":
        return esc & vc.candidata(True) & apr
    m = vc.margem()
    with np.errstate(invalid="ignore"):
        return (esc & vc.grupo(True) & apr & vc.avaliavel & (vc.preco > 0) & (vc.preco <= vc.valores["base"])
                & (m <= valor_justo.TETO_MARGEM))


def _falhas_carteira(r, d, rod, permitida):
    """
    Regras da carteira na trajetória (seções 4 e 5): nenhuma posição diminui salvo a saída forçada (a série acabou);
    toda compra (além do fator de continuidade) numa rodada, de empresa `permitida` [T, K] com negócio no mês; a
    migração (a) é a exceção da compra.
    """
    per = list(d.periodos)
    pos = {tk: i for i, tk in enumerate(d.tickers)}
    neg = np.ones(d.preco.shape, dtype=bool) if d.preco_negociado is None else np.asarray(d.preco_negociado, dtype=bool)
    hp = r.holdings_por_periodo
    falhas = []
    for t, p in enumerate(per):
        agora = hp.get(p, {})
        antes = hp.get(per[t - 1], {}) if t else {}
        migrou = any(not d.presente[t, pos[tk]] for tk in antes)
        for tk, u in antes.items():
            i = pos[tk]
            if not d.presente[t, i]:
                continue  # saída forçada
            base = u * d.fator_continuidade[t, i]
            if agora.get(tk, 0.0) < base * (1.0 - 1e-9) - 1e-12:
                falhas.append(f"{p} {tk}: posição diminuiu sem saída forçada")
        for tk, u in agora.items():
            i = pos[tk]
            base = antes.get(tk, 0.0) * d.fator_continuidade[t, i]
            if u > base * (1.0 + 1e-9) + 1e-12:
                if tk not in antes and migrou:
                    continue
                if not rod[t]:
                    falhas.append(f"{p} {tk}: compra fora da rodada")
                elif not (permitida[t, i] and neg[t, i]):
                    falhas.append(f"{p} {tk}: compra fora da regra")
    return falhas


@pytest.mark.dados
def test_dado_real_saida_c_ao_ultimo_preco_e_nenhuma_venda_por_regra(ctx_real, res_real):
    """
    Seção 5 no dado real: o painel do P tem `vender_deslistado` ligado; o P, a P_BASE e as réguas com a agenda dele
    nunca vendem por regra — toda venda é saída forçada vendida ao último preço (`fim_de_serie`), nenhuma perda total.
    """
    d = ctx_real.dados("carteira")
    assert d.vender_deslistado is True
    assert d.tipo_saida is not None and "c" in set(d.tipo_saida), "nenhuma (c) no painel"
    P, n = config.CENARIO_PRINCIPAL, ctx_real.cfg.n
    falhas = []
    for chave in ("P", "P_BASE", "CX_P", "QN_P", "CX_P_BASE", "QN_P_BASE"):
        r = res_real.r(chave, P, n).ilustrativa
        motivos = {str(x["motivo"]) for x in r.vendas}
        if motivos - {"fim_de_serie"}:
            falhas.append(f"{chave}: motivos de venda {sorted(motivos - {'fim_de_serie'})}")
        if int(r.historico["vendas_regra_periodo"].sum()) != 0:
            falhas.append(f"{chave}: venda por regra")
    assert not falhas, "; ".join(falhas)


@pytest.mark.dados
def test_dado_real_toda_compra_do_p_e_candidata_do_mes(ctx_real, res_real):
    """
    Seções 4.1 e 4.2 no dado real: na trajetória do P (e da P_BASE), toda abertura ou reforço acontece numa rodada, em
    candidata do mês (a do K; a da variante, P ≤ V_base,I) com negócio; nenhuma posição diminui fora da saída forçada.
    """
    P, n = config.CENARIO_PRINCIPAL, ctx_real.cfg.n
    d = ctx_real.dados("carteira")
    vc = ctx_real.valor_combinado()
    assert list(vc.tickers) == list(d.tickers) and list(vc.periodos) == list(d.periodos), "alinhamento"
    rod = portfolio.calendario_rodadas(list(d.periodos), "Q")
    falhas = []
    for chave, entrada in (("P", "conservador"), ("P_BASE", "base")):
        r = res_real.r(chave, P, n).ilustrativa
        falhas += [f"{chave} {f}" for f in _falhas_carteira(r, d, rod, _candidatas_reais(ctx_real, entrada))]
    assert not falhas, "; ".join(falhas[:20])


@pytest.mark.dados
def test_dado_real_reguas_seguem_a_agenda_do_p(ctx_real, res_real):
    """
    Seção 8.2 no dado real: a CX_ e a QN_ de cada variante, em toda rodada, fazem no máximo as compras novas e os
    reforços da agenda e investem no máximo a fração dela; abrem posição só na máscara (CX: grupo elegível; QN:
    aprovadas no QMJ no universo); nunca diminuem posição fora da saída forçada.
    """
    P, n = config.CENARIO_PRINCIPAL, ctx_real.cfg.n
    d = ctx_real.dados("carteira")
    rod = portfolio.calendario_rodadas(list(d.periodos), "Q")
    grupo = np.asarray(estudo.grupo_k(ctx_real), dtype=bool)
    qn = ctx_real.mascara(apenas_escolhidos=True) & ctx_real.qualidade().aprovada["QMJ"]
    falhas = []
    for estrategia in ("P", "P_BASE"):
        hp = res_real.r(estrategia, P, n).ilustrativa.historico
        for prefixo, mascara in (("CX_", grupo), ("QN_", qn)):
            chave = prefixo + estrategia
            r = res_real.r(chave, P, n).ilustrativa
            hx = r.historico
            if (hx["compras_novas_periodo"].to_numpy() > hp["compras_novas_periodo"].to_numpy()).any():
                falhas.append(f"{chave}: mais compras novas que a agenda")
            if (hx["reforcos_periodo"].to_numpy() > hp["reforcos_periodo"].to_numpy()).any():
                falhas.append(f"{chave}: mais reforços que a agenda")
            if (hx["fracao_investida_periodo"].to_numpy() > hp["fracao_investida_periodo"].to_numpy() + 1e-9).any():
                falhas.append(f"{chave}: fração investida acima da agenda")
            # a régua reforça posições abertas de fora da máscara do mês: o reforço é permitido em toda posição aberta
            permitida = mascara.copy()
            abertas = np.zeros(mascara.shape, dtype=bool)
            pos = {tk: i for i, tk in enumerate(d.tickers)}
            per = list(d.periodos)
            for t in range(1, len(per)):
                for tk in r.holdings_por_periodo.get(per[t - 1], {}):
                    abertas[t, pos[tk]] = True
            falhas += [f"{chave} {f}" for f in _falhas_carteira(r, d, rod, permitida | abertas)]
    assert not falhas, "; ".join(falhas[:20])


@pytest.mark.dados
def test_dado_real_reguas_rodadas_e_hipoteses_hp1_hp2_hp4(res_real):
    """
    As réguas rodam dentro do P no cenário principal (seção 8.2) e a tabela de hipóteses (seção 8.4) tem HP1 (sobre a
    CX_P), HP2 (sobre a QN_P) e HP4 (sobre o CDI), com veredito só confirmada, refutada ou indisponível; a referência
    "Qualidade sem preço" produz a tabela de robustez. Nenhum número ou veredito é mostrado.
    """
    P, n = config.CENARIO_PRINCIPAL, res_real.cfg.n
    faltam = [c for c in CHAVES_P if (c, P, n) not in res_real.resultados]
    assert not faltam, f"variantes sem resultado: {faltam}"
    for chave in ("P", "P_BASE", "K_REF"):
        assert res_real.r(chave, P, n).n_sims == 1, f"{chave} não é determinística"
    rq = estudo.tabela_robustez(res_real, estudo.REFERENCIA_QUALIDADE, aporte=config.APORTE_PRINCIPAL)
    assert isinstance(rq, pd.DataFrame) and len(rq), "robustez contra a qualidade sem preço vazia"
    t = estudo.tabela_hipoteses_p(res_real)
    assert isinstance(t, pd.DataFrame) and len(t), "tabela de hipóteses vazia"
    col_h = next((c for c in t.columns if t[c].astype(str).str.fullmatch(r"HP\d.*").any()), None)
    assert col_h is not None, "sem coluna de hipótese"
    col_v = next((c for c in t.columns if "veredito" in str(c).lower()), None)
    assert col_v is not None, "sem coluna de veredito"
    hip = t[col_h].astype(str).str.extract(r"^(HP\d)")[0]
    assert set(hip.dropna()) == {"HP1", "HP2", "HP4"}, "hipóteses fora de HP1, HP2 e HP4"
    veredito = t[col_v].astype(str).str.strip().str.lower()
    ok = set(veredito[hip.notna()]) <= {"confirmada", "refutada", "indisponível"}
    assert ok, "veredito fora de confirmada/refutada/indisponível"
