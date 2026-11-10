"""
O Estudo K (qualidade × valor) a partir da especificação congelada (`cases/K_qualidade_valor/METODO.md`, nº249) e, nas
regras herdadas, dos `METODO.md` do I (nº230, nº232) e do J (nº244, nº247): casos sintéticos pequenos, com o valor
esperado calculado à mão no comentário ao lado de cada asserção. Cada teste nomeia, no docstring, a regra que protege.

Escritos só a partir do texto do método: a API nova do K (`tese.decisor_k`, `estudo.variante_k`,
`estudo.variante_espelho_k`, `estudo.variante_j_referencia`, `estudo.grupo_k`, `estudo.cobertura_k`,
`estudo.tabela_aprovacao_k`, `estudo.tabela_hipoteses_k`) é usada como caixa-preta. O motor
(`portfolio.simular_carteira_tese`), o valor combinado (`valor_justo.combinar`), a avaliação de qualidade
(`qualidade.avaliar`) e a régua (`tese.DecisorEspelho`) são os de antes do K. Nos casos do motor, todo mês é rodada, o
aporte é 100, sem CDI, sem corretagem e sem provento.

Os testes com dado real (marcador `dados`) rodam só o cenário principal com poucas simulações e conferem regras e
estrutura; nenhum lê `results/`, e nenhuma asserção ou mensagem mostra quota, CAGR, excesso, p-valor ou veredito.
"""
from __future__ import annotations

import dataclasses
import itertools
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, custos, data_io, estudo, portfolio, qualidade, tese, valor_justo
from sintetico import dados

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_K = RAIZ / "cases" / "K_qualidade_valor" / "config.yaml"
CENARIOS_VJ = ("conservador", "base", "otimista")
NUCLEO = ("LR", "GORDON", "DCF")
TODOS_SINAIS = tuple(s for nomes in qualidade.SINAIS.values() for s in nomes)

# V_I = (15, 17, 19), D = 18/16, L = 4/17: no grupo com confiança do I
BOM = dict(LR=(14, 16, 18), GORDON=(16, 18, 20))
FORA_DE_ORDEM = dict(LR=(17, 16, 18), GORDON=(16, 18, 20))  # V_I = (16,5; 17; 19), LR com V_cons > V_base
DIVERGENTE = dict(LR=(4, 5, 6), GORDON=(26, 29, 32))  # V_I = (15, 17, 19), D = 29/5 = 5,8 > 3
LARGO = dict(LR=(14, 16, 34), GORDON=(16, 18, 36))  # V_I = (15, 17, 35), L = 20/17 > 1
UM_METODO = dict(LR=(14, 16, 18))  # k = 1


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


def decisor_k(valores, preco, aprovada):
    return tese.decisor_k(combinado(valores, preco), np.asarray(aprovada, dtype=bool))


def rodar(preco, dec, n, m=100.0, universo=None, seed=0):
    """O motor de tese: todo mês é rodada (aporte `m`), sem CDI, sem corretagem."""
    preco = np.asarray(preco, dtype=float)
    uni = np.ones(preco.shape, dtype=bool) if universo is None else np.asarray(universo, dtype=bool)
    return portfolio.simular_carteira_tese(dados(preco), uni, dec, n=n, m=m, seed=seed, guardar_holdings=True)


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
        self.cfg = config.ConfigBacktest(estudo="K", n=10, aporte_anual=12000.0, seed_base=42, n_sims=500,
                                         periodo_inicio="2001-01", periodo_fim="2025-12", extra={})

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
    Um mês, P = 10, 9 empresas:
    T0 no grupo com confiança do I, aprovada, classe escolhida — a única do grupo do K;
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


# ---------------------------------------------------------------------------
# Constantes herdadas (seções 3, 5 e 9)
# ---------------------------------------------------------------------------


def test_constantes_herdadas_do_i_e_do_j():
    """
    Nenhum parâmetro próprio (seção 9): os do I (k ≥ 2, D ≤ 3, L ≤ 1, margem ≤ 90%), o do J (média > ½) e o prazo da
    tese quebrada de 12 meses (seção 5).
    """
    assert valor_justo.MINIMO_METODOS == 2
    assert valor_justo.LIMITE_DIVERGENCIA == 3.0
    assert valor_justo.LIMITE_LARGURA == 1.0
    assert valor_justo.TETO_MARGEM == 0.90
    assert qualidade.CORTE_MEDIA == 0.5
    assert tese.PERMANENCIA_QUEBRADA_MESES == 12


# ---------------------------------------------------------------------------
# Grupo elegível (seção 2)
# ---------------------------------------------------------------------------


def test_grupo_k_e_universo_inter_grupo_com_confianca_inter_aprovadas():
    """
    Grupo elegível do K (seção 2) = universo (1 classe por empresa) ∩ grupo com confiança do I ∩ aprovadas no QMJ:
    só T0. Fora: reprovada no QMJ (T1), D > 3 (T2), fora de ordem (T3), k = 1 (T4), classe não escolhida (T5),
    banco/seguradora (T6, que o I avalia) e empresa sem exercício divulgado (T7), sem valor justo (T8).
    """
    ctx, _ = _painel_do_grupo()
    vc = ctx.valor_combinado()
    assert vc.grupo(True).tolist() == [[True, True, False, False, False, True, True, True, False]]  # o I avalia T6 e T7
    assert ctx.q.aprovada["QMJ"].tolist() == [[True, False, True, True, True, True, False, False, True]]
    g = np.asarray(estudo.grupo_k(ctx), dtype=bool)
    assert g.tolist() == [[True] + [False] * 8]


def test_cx_k_sorteia_no_grupo_do_k():
    """
    A `CX_K` (seção 8.2) sorteia as compras no grupo elegível do K — o mesmo do K: aprovadas no QMJ e no grupo com
    confiança do I, na classe escolhida —, com a agenda do K (é o espelho do K), na família da CX.
    """
    ctx, _ = _painel_do_grupo()
    k, cx = estudo.variante_k(), estudo.variante_espelho_k()
    assert cx.chave == estudo.PREFIXO_CX + k.chave == "CX_K"
    assert cx.espelho_de == k.chave
    assert (cx.mecanismo, cx.familia) == ("tese", estudo.FAMILIA_REFERENCIA_CX)
    assert not cx.deterministico  # 500 simulações
    assert estudo.eh_referencia(cx)
    np.testing.assert_array_equal(np.asarray(cx.mascara(ctx), dtype=bool), np.asarray(estudo.grupo_k(ctx), dtype=bool))


def test_espelho_na_mascara_do_k_nunca_abre_fora_do_grupo():
    """
    O `DecisorEspelho` com a máscara da `CX_K`, em várias sementes, só abre posição no grupo do K do mês (seção 8.2):
    T0 e T2 no grupo nos 4 meses; T1 reprovada nos meses 0–1 e aprovada nos 2–3; T3 com D > 3; T4 banco.
    """
    T, K = 4, 5
    v = Valores(T, K)
    for k in (0, 1, 2, 4):
        v.por(k, **BOM)
    v.por(3, **DIVERGENTE)
    preco = np.full((T, K), 10.0)
    sinais_reprovada = avaliacao(T, K, reprovadas=(1,), financeira=[False, False, False, False, True])
    aprovada = sinais_reprovada.aprovada["QMJ"].copy()
    aprovada[2:, 1] = True
    q = qualidade.Qualidade(avaliavel=sinais_reprovada.avaliavel, score=sinais_reprovada.score,
                            aprovada={**sinais_reprovada.aprovada, "QMJ": aprovada})
    ctx = ContextoFalso(v.vj(preco), q)
    mascara = np.asarray(estudo.variante_espelho_k().mascara(ctx), dtype=bool)
    esperado = np.zeros((T, K), dtype=bool)
    esperado[:, 0] = esperado[:, 2] = True
    esperado[2:, 1] = True
    np.testing.assert_array_equal(mascara, esperado)
    agenda = tese.Agenda(vendas=np.array([0, 1, 1, 0]), posicoes=np.array([2, 2, 2, 3]), fracao=np.ones(4))
    d = dados(preco)
    for seed in range(10):
        r = portfolio.simular_carteira_tese(d, mascara, tese.DecisorEspelho(agenda), n=3, m=100.0, seed=seed,
                                            guardar_holdings=True)
        antes = set()
        for t, p in enumerate(r.periodos):
            agora = set(r.holdings_por_periodo[p])
            assert all(mascara[t, int(tk[1:])] for tk in agora - antes), (seed, p)
            antes = agora


# ---------------------------------------------------------------------------
# Regra de compra (seção 4)
# ---------------------------------------------------------------------------


def test_decisor_k_e_o_decisor_do_i_com_a_aprovacao_na_entrada():
    """
    `tese.decisor_k` é o `DecisorTese` do I (seções 3.2 e 4): V_cons,I para comprar, V_base,I para vender e quebrar,
    k ≥ 2, teto de margem de 90%, o preço do valor combinado; candidata = candidata do I com confiança ∩ aprovada.
    """
    ctx, preco = _painel_do_grupo()
    vc = ctx.valor_combinado()
    aprovada = ctx.q.aprovada["QMJ"]
    dec = tese.decisor_k(vc, aprovada)
    assert isinstance(dec, tese.DecisorTese)
    np.testing.assert_array_equal(dec.v_cons, vc.valores["conservador"])
    np.testing.assert_array_equal(dec.v_base, vc.valores["base"])
    np.testing.assert_array_equal(dec.v_venda, vc.valores["base"])  # venda no V_base (sem variante)
    np.testing.assert_array_equal(np.asarray(dec.aplicavel, dtype=bool), vc.k >= 2)
    np.testing.assert_array_equal(dec.preco_sinal, vc.preco)
    assert dec.teto_margem == pytest.approx(0.90)
    assert dec.permanencia_quebrada == 12
    np.testing.assert_array_equal(dec.candidata, vc.candidata(True) & aprovada)
    # T0 (margem 1 − 10/15) e T5 (fora do universo do motor, mas o decisor não o conhece): candidatas do K
    assert dec.candidata.tolist() == [[True, False, False, False, False, True, False, False, False]]


def test_so_compra_no_grupo_elegivel_do_k():
    """
    No motor, com N = 10 e o universo de 1 classe por empresa (seções 2 e 4): só T0 é comprada — nenhuma das outras
    8, embora T1, T5, T6 e T7 tenham margem de 1/3 sobre o V_cons,I.
    """
    ctx, preco = _painel_do_grupo()
    dec = tese.decisor_k(ctx.valor_combinado(), ctx.q.aprovada["QMJ"])
    r = rodar(preco, dec, n=10, universo=ctx.escolhidos)
    assert r.selecionados_por_periodo["P0"] == ["T0"]
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 1.0})  # teto 100/10 = 10: 1 ação; 90 no caixa


def test_candidata_preco_abaixo_do_v_cons_e_margem_ate_90_por_cento():
    """
    Candidata (seção 4): P < V_cons,I e margem ≤ 90% (P ≥ 0,1·V_cons,I). V_cons,I = 15: P = 15 (margem 0) não; P =
    14,99 sim; P = 1,5 (margem 90% exata) sim; P = 1,4 (90,7%) não; P = 10 aprovada sim; P = 10 reprovada não.
    """
    v = Valores(1, 6)
    for k in range(6):
        v.por(k, **BOM)
    preco = np.array([[15.0, 14.99, 1.5, 1.4, 10.0, 10.0]])
    aprovada = np.array([[True, True, True, True, True, False]])
    dec = decisor_k(v, preco, aprovada)
    assert dec.candidata.tolist() == [[False, True, True, False, True, False]]
    r = rodar(preco, dec, n=10)
    # margens: T2 0,9; T4 1/3; T1 0,0007
    assert r.selecionados_por_periodo["P0"] == ["T2", "T4", "T1"]


def test_ordem_de_compra_pela_maior_margem_empate_pelo_ticker_ate_n():
    """
    Alvo de compra (seção 4): as novas candidatas em ordem de maior margem sobre V_cons,I, empate pela ordem do ticker,
    até N. V_cons,I = 15; margens T0 0,2 (P 12), T1 1/3 (P 10), T2 2/3 (P 5), T3 1/3 (P 10); T4 reprovada com 0,9.
    N = 3: T2, T1, T3 (T1 antes de T3 no empate). N = 10: as 4 candidatas, sem completar N com quem não é candidata.
    """
    v = Valores(1, 5)
    for k in range(5):
        v.por(k, **BOM)
    preco = np.array([[12.0, 10.0, 5.0, 10.0, 1.5]])
    aprovada = np.array([[True, True, True, True, False]])
    r3 = rodar(preco, decisor_k(v, preco, aprovada), n=3)
    assert r3.selecionados_por_periodo["P0"] == ["T2", "T1", "T3"]
    r10 = rodar(preco, decisor_k(v, preco, aprovada), n=10)
    assert r10.selecionados_por_periodo["P0"] == ["T2", "T1", "T3", "T0"]
    # teto 100/10 = 10 por posição: 4 posições de 10, 60 no caixa
    assert r10.historico["caixa_ocioso_fim_periodo"].iloc[0] == pytest.approx(60.0)


def test_sem_candidata_nada_e_comprado_e_o_aporte_fica_em_caixa():
    """Sem candidata no grupo do K (todas reprovadas), nada é comprado e o aporte fica no caixa (seções 1 e 4)."""
    v = Valores(3, 3)
    for k in range(3):
        v.por(k, **BOM)
    preco = np.full((3, 3), 10.0)
    r = rodar(preco, decisor_k(v, preco, np.zeros((3, 3), dtype=bool)), n=3)
    assert all(r.selecionados_por_periodo[p] == [] for p in r.periodos)
    assert r.historico["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([100.0, 200.0, 300.0])
    assert r.historico["n_ativos_carteira"].tolist() == [0, 0, 0]


def test_posicao_que_deixa_de_ser_candidata_fica_sem_caixa():
    """
    Posição aberta que deixou de ser candidata — por preço (T0: P = 16, entre V_cons,I = 15 e V_base,I = 17), por sair
    do grupo do I (T1: D > 3) ou por perder a aprovação no QMJ antes de 12 meses (T2) — é mantida e não recebe caixa
    (seção 4); o aporte vai para T3, candidata do mês 1 em diante. N = 4.
    """
    T = 3
    v = Valores(T, 4)
    for k in range(3):
        v.por(k, 0, **BOM)
    depois = slice(1, None)
    v.por(0, depois, **BOM)
    v.por(1, depois, **DIVERGENTE)
    v.por(2, depois, **BOM)
    v.por(3, 0, LR=(8, 10, 12), GORDON=(8, 10, 12))  # mês 0: V_cons,I = 8 < P
    v.por(3, depois, **BOM)
    preco = np.full((T, 4), 10.0)
    preco[1:, 0] = 16.0
    aprovada = np.ones((T, 4), dtype=bool)
    aprovada[1:, 2] = False
    r = rodar(preco, decisor_k(v, preco, aprovada), n=4)
    # mês 0: teto 25 para T0, T1 e T2 (2,5 ações cada a 10); caixa 25
    # mês 1: caixa 125; patrimônio 2,5·16 + 25 + 25 + 125 = 215, teto 53,75: só T3 (5,375 ações); caixa 71,25
    # mês 2: caixa 171,25; patrimônio 40 + 25 + 25 + 53,75 + 171,25 = 315, teto 78,75: T3 recebe 25 (7,875 ações)
    assert r.selecionados_por_periodo["P0"] == ["T0", "T1", "T2"]
    assert r.selecionados_por_periodo["P1"] == ["T3"] and r.selecionados_por_periodo["P2"] == ["T3"]
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 2.5, "T1": 2.5, "T2": 2.5, "T3": 5.375})
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 2.5, "T1": 2.5, "T2": 2.5, "T3": 7.875})
    assert r.historico["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([25.0, 71.25, 146.25])
    assert r.historico["vendas_regra_periodo"].sum() == 0


def test_com_todas_aprovadas_o_k_e_o_i_principal():
    """
    O K é o I principal (com confiança, venda no V_base) com a aprovação no QMJ na entrada e na tese quebrada (seções
    3.3–5): com todas as empresas aprovadas em todos os meses, a trajetória é a do `decisor_combinado` do I, num painel
    com compras, tese realizada, tese quebrada (a) e (b) e saídas do grupo.
    """
    T, K = 30, 6
    t = np.arange(T)[:, None]
    k = np.arange(K)[None, :]
    preco = 13.0 + 5.0 * np.sin(t / 2.5 + k)  # entre 8 e 18
    v = Valores(T, K)
    for j in range(K):
        v.por(j, **BOM)
    v.por(1, slice(14, None), aplicavel=False, GORDON=(16, 18, 20))  # k = 1: tese quebrada (a)
    v.por(2, slice(10, None), LR=(6, 8, 10), GORDON=(8, 10, 12))  # V_base,I = 9 < 15: tese quebrada (b)
    v.por(3, slice(5, 9), **DIVERGENTE)
    v.por(4, slice(7, 12), **FORA_DE_ORDEM)
    vc = combinado(v, preco)
    i = rodar(preco, tese.decisor_combinado(vc, venda="base", confianca=True), n=3)
    assert i.historico["vendas_realizada_periodo"].sum() > 0 and i.historico["vendas_quebrada_periodo"].sum() > 0
    kk = rodar(preco, tese.decisor_k(vc, np.ones((T, K), dtype=bool)), n=3)
    pd.testing.assert_frame_equal(kk.historico, i.historico)
    assert kk.holdings_por_periodo == i.holdings_por_periodo
    assert kk.vendas == i.vendas


# ---------------------------------------------------------------------------
# Regra de venda (seção 5)
# ---------------------------------------------------------------------------


def test_tese_realizada_no_v_base_combinado_antes_de_12_meses():
    """
    Tese realizada (seção 5): k ≥ 2 e P ≥ V_base,I do mês, mesmo antes de 12 meses, mesmo fora do grupo do I (D > 3)
    e sem a aprovação no QMJ no mês: T0 (sempre aprovada) e T1 (no mês 2, reprovada e com D = 30/4) com P = 16 < 17
    no mês 1 não vendem; com P = 17 = V_base,I no mês 2 vendem.
    """
    v = Valores(3, 2)
    v.por(0, **BOM)
    v.por(1, slice(0, 2), **BOM)
    v.por(1, 2, LR=(2, 4, 6), GORDON=(28, 30, 32))  # V_I = (15, 17, 19), D = 7,5
    preco = np.array([[10.0, 10.0], [16.0, 16.0], [17.0, 17.0]])
    aprovada = np.ones((3, 2), dtype=bool)
    aprovada[2, 1] = False
    r = rodar(preco, decisor_k(v, preco, aprovada), n=2)
    assert r.selecionados_por_periodo["P0"] == ["T0", "T1"]
    assert r.historico["vendas_realizada_periodo"].tolist() == [0, 0, 2]
    assert [x["motivo"] for x in r.vendas] == ["realizada", "realizada"]


def test_tese_quebrada_a_menos_de_dois_metodos_so_depois_de_12_meses():
    """
    Tese quebrada (a), seção 5: k < 2 no mês vende só depois de 12 meses da 1ª compra; antes, a posição fica e não
    recebe caixa, e com k < 2 não há tese realizada (P = 15 no mês 3 passa o V_base do LR sozinho, 14). Sempre aprovada.
    """
    T = 14
    v = Valores(T, 1)
    v.por(0, LR=(11, 14, 17))
    v.por(0, slice(0, 2), GORDON=(13, 16, 19))  # V_I = (12, 15, 18) nos meses 0 e 1
    v.por(0, slice(2, None), aplicavel=False, GORDON=(13, 16, 19))  # k = 1 do mês 2 em diante
    preco = np.full((T, 1), 10.0)
    preco[3] = 15.0
    r = rodar(preco, decisor_k(v, preco, np.ones((T, 1), dtype=bool)), n=1)
    h = r.historico
    assert h["vendas_quebrada_periodo"].tolist() == [0] * 12 + [1, 0]
    assert h["vendas_realizada_periodo"].sum() == 0
    # mês 0: 10 ações; mês 1 (ainda candidata): +10; meses 2–11 sem caixa
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 20.0})
    assert r.holdings_por_periodo["P11"] == pytest.approx({"T0": 20.0})
    assert [x["motivo"] for x in r.vendas] == ["quebrada"]


def test_tese_quebrada_b_v_base_abaixo_do_v_cons_da_1a_compra():
    """
    Tese quebrada (b), seção 5: V_base,I do mês < V_cons,I da 1ª compra (12 — não o 10,5 do reforço), só depois de 12
    meses; no limite (V_base,I = 12) não vende. Sempre aprovada.
    """
    T = 14
    preco = np.full((T, 1), 10.0)
    aprovada = np.ones((T, 1), dtype=bool)

    def valores(lr_depois, gordon_depois):
        v = Valores(T, 1)
        v.por(0, 0, LR=(11, 14, 17), GORDON=(13, 16, 19))  # V_I = (12, 15, 18): a 1ª compra, V_cons,I = 12
        v.por(0, slice(1, 5), LR=(10, 14, 17), GORDON=(11, 16, 19))  # V_I = (10,5; 15; 18): reforço
        v.por(0, slice(5, None), LR=lr_depois, GORDON=gordon_depois)
        return v

    v = valores((7, 10, 12), (9, 12, 14))  # V_I = (8, 11, 13): 11 < 12; P ≥ 8, sem caixa; P < 11, sem realizada
    r = rodar(preco, decisor_k(v, preco, aprovada), n=1)
    vendas = r.historico["vendas_quebrada_periodo"].tolist()
    assert vendas.index(1) == 12 and sum(vendas) == 1
    assert r.holdings_por_periodo["P11"] == pytest.approx({"T0": 50.0})  # 10 ações por mês nos meses 0 a 4
    v = valores((7, 10, 14), (9, 14, 16))  # V_I = (8, 12, 15): V_base,I = 12, não < 12
    r = rodar(preco, decisor_k(v, preco, aprovada), n=1)
    assert r.historico["vendas_regra_periodo"].sum() == 0


def test_tese_quebrada_c_perda_da_aprovacao_so_depois_de_12_meses():
    """
    Tese quebrada (c), seção 5: a empresa não aprovada no QMJ no mês vende só depois de 12 meses da 1ª compra; antes,
    fica e não recebe caixa. Aprovada nos meses 0 e 1, reprovada depois, sempre com margem de 1/3 e P < V_base,I:
    compra 10 ações no mês 0, reforça 10 no 1, fica sem caixa do 2 ao 11, vende no 12 (uma venda pela tese, motivo
    de tese quebrada) e não volta no 13 (sem a aprovação não é candidata).
    """
    T = 14
    v = Valores(T, 1).por(0, **BOM)
    preco = np.full((T, 1), 10.0)
    aprovada = np.zeros((T, 1), dtype=bool)
    aprovada[:2] = True
    r = rodar(preco, decisor_k(v, preco, aprovada), n=1)
    h = r.historico
    assert h["vendas_regra_periodo"].tolist() == [0] * 12 + [1, 0]
    assert h["vendas_realizada_periodo"].sum() == 0
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 20.0})
    assert r.holdings_por_periodo["P11"] == pytest.approx({"T0": 20.0})
    assert r.holdings_por_periodo["P12"] == {} and r.holdings_por_periodo["P13"] == {}
    assert len(r.vendas) == 1 and str(r.vendas[0]["motivo"]).startswith("quebrada")
    assert (r.vendas[0]["periodo"], r.vendas[0]["compra"]) == ("P12", "P0")


def test_tese_quebrada_c_contada_a_parte_nas_metricas():
    """
    Métricas próprias (seção 8.5): as vendas pela tese quebrada têm a (c) à parte, `vendas_quebrada_qualidade`. Duas
    empresas, N = 2: T0 quebrada pela (c) no mês 12, T1 pela (a) no mês 12: a (c) conta 1.
    """
    T = 14
    v = Valores(T, 2).por(0, **BOM)
    v.por(1, LR=(14, 16, 18))
    v.por(1, slice(0, 2), GORDON=(16, 18, 20))
    v.por(1, slice(2, None), aplicavel=False, GORDON=(16, 18, 20))
    preco = np.full((T, 2), 10.0)
    aprovada = np.ones((T, 2), dtype=bool)
    aprovada[2:, 0] = False
    r = rodar(preco, decisor_k(v, preco, aprovada), n=2)
    assert r.historico["vendas_regra_periodo"].tolist() == [0] * 12 + [2, 0]
    op = estudo.operacional_da_trajetoria(r.historico, r.periodos[0])
    assert "vendas_quebrada_qualidade" in op
    assert op["vendas_quebrada_qualidade"] == 1


def test_recompra_nao_reinicia_o_prazo_e_venda_por_inteiro_reinicia():
    """
    O prazo de 12 meses conta da 1ª compra (seção 5, nº234): (1) reforços até o mês 5 não reiniciam o prazo — reprovada
    do mês 6 em diante, vende no mês 12; (2) vendida por inteiro pela tese realizada no mês 3 (P = 17) e recomprada no
    mês 4, reprovada do mês 5 em diante: vende no mês 16 (4 + 12), não no 12.
    """
    T = 18
    v = Valores(T, 1).por(0, **BOM)
    preco = np.full((T, 1), 10.0)
    aprovada = np.ones((T, 1), dtype=bool)
    aprovada[6:] = False
    r = rodar(preco, decisor_k(v, preco, aprovada), n=1)
    assert r.holdings_por_periodo["P5"] == pytest.approx({"T0": 60.0})  # 10 ações por mês nos meses 0 a 5
    assert [(x["periodo"], x["compra"]) for x in r.vendas] == [("P12", "P0")]
    preco2 = preco.copy()
    preco2[3] = 17.0
    aprovada2 = np.ones((T, 1), dtype=bool)
    aprovada2[5:] = False
    r = rodar(preco2, decisor_k(v, preco2, aprovada2), n=1)
    assert [x["motivo"] for x in r.vendas][0] == "realizada"
    assert [(x["periodo"], x["compra"]) for x in r.vendas] == [("P3", "P0"), ("P16", "P4")]
    assert str(r.vendas[1]["motivo"]).startswith("quebrada")


def test_ordem_divergencia_e_largura_nao_vendem():
    """
    A ordem dos cenários, a divergência e a largura não vendem (seção 5): T0 fora de ordem, T1 com D > 3 e T2 com
    L > 1 do mês 1 ao 13, todas aprovadas, k ≥ 2, V_base,I ≥ o V_cons,I da 1ª compra (15) e P < V_base,I: nenhuma
    venda em 14 meses (passados os 12), e nenhuma recebe caixa depois do mês 0.
    """
    T = 14
    v = Valores(T, 3)
    for k in range(3):
        v.por(k, 0, **BOM)
    depois = slice(1, None)
    v.por(0, depois, **FORA_DE_ORDEM)
    v.por(1, depois, **DIVERGENTE)
    v.por(2, depois, **LARGO)
    preco = np.full((T, 3), 10.0)
    r = rodar(preco, decisor_k(v, preco, np.ones((T, 3), dtype=bool)), n=3)
    assert r.historico["vendas_regra_periodo"].sum() == 0
    assert r.holdings_por_periodo["P13"] == pytest.approx(r.holdings_por_periodo["P0"])
    assert all(r.selecionados_por_periodo[p] == [] for p in r.periodos[1:])


def test_vendida_na_rodada_nao_volta_ao_alvo_na_mesma_rodada():
    """
    Uma posição vendida na rodada não é recomprada na mesma rodada (seção 4): vendida pela tese quebrada (b) no mês 12
    ainda candidata (P = 10 < V_cons,I = 12, aprovada), só volta no mês 13.
    """
    T = 14
    v = Valores(T, 1)
    v.por(0, slice(0, 5), LR=(18, 22, 26), GORDON=(22, 26, 30))  # V_I = (20, 24, 28): 1ª compra com V_cons,I = 20
    v.por(0, slice(5, 12), LR=(7, 10, 12), GORDON=(9, 12, 14))  # V_I = (8, 11, 13): sem caixa
    v.por(0, slice(12, None), LR=(11, 14, 17), GORDON=(13, 16, 19))  # V_I = (12, 15, 18): 15 < 20, candidata
    preco = np.full((T, 1), 10.0)
    r = rodar(preco, decisor_k(v, preco, np.ones((T, 1), dtype=bool)), n=1)
    assert r.historico["vendas_quebrada_periodo"].tolist() == [0] * 12 + [1, 0]
    assert r.selecionados_por_periodo["P12"] == []
    assert r.holdings_por_periodo["P12"] == {}
    assert r.historico["caixa_ocioso_fim_periodo"].iloc[12] == pytest.approx(1300.0)  # 700 + 100 + 500 vendidos
    assert r.selecionados_por_periodo["P13"] == ["T0"]
    assert r.holdings_por_periodo["P13"] == pytest.approx({"T0": 140.0})


# ---------------------------------------------------------------------------
# Propriedades num painel sintético aleatório (seções 4 e 5)
# ---------------------------------------------------------------------------


def _painel_aleatorio(seed, T=48, K=12):
    rng = np.random.default_rng(seed)
    preco = 12.0 * np.exp(np.cumsum(rng.normal(0.0, 0.12, size=(T, K)), axis=0))
    v = Valores(T, K)
    nivel = rng.uniform(10.0, 22.0, size=K)
    for k in range(K):
        for t0 in range(0, T, 6):  # o valor muda a cada 6 meses
            b = nivel[k] * np.exp(rng.normal(0.0, 0.25))
            meses = slice(t0, t0 + 6)
            for m, f in zip(NUCLEO, (0.9, 1.0, 1.15)):
                x = b * f * rng.uniform(0.9, 1.1)
                trio = (x * 0.85, x, x * 1.2) if rng.random() > 0.1 else (x * 1.1, x, x * 1.2)  # 10% fora de ordem
                v.por(k, meses, aplicavel=bool(rng.random() < 0.75), **{m: trio})
    blocos = rng.random((T // 4 + 1, K)) < 0.6
    aprovada = np.repeat(blocos, 4, axis=0)[:T]
    universo = rng.random((T, K)) < 0.92
    return v, preco, aprovada, universo


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_trajetoria_do_k_segue_as_regras_num_painel_aleatorio(seed):
    """
    Num painel sintético (preço em passeio aleatório, valores que mudam a cada 6 meses com métodos entrando e saindo da
    matriz e fora de ordem, aprovação em blocos, universo com buracos), N = 4, em toda rodada:
    - alvo ⊂ candidatas do K (universo ∩ grupo com confiança ∩ aprovada, P < V_cons,I, margem ≤ 90%) — sem caixa para
      quem deixou de ser candidata;
    - abertas + novas ≤ N; novas em ordem de margem; candidata de fora com vaga sobrando, nunca;
    - tese realizada só com k ≥ 2 e P ≥ V_base,I; tese quebrada só com 12 meses da 1ª compra e (a), (b) ou (c);
    - toda posição em que a regra manda vender é vendida (sem negócio faltando, todas negociam).
    """
    T, K, N = 48, 12, 4
    v, preco, aprovada, universo = _painel_aleatorio(seed, T, K)
    vc = combinado(v, preco)
    r = rodar(preco, tese.decisor_k(vc, aprovada), n=N, universo=universo)
    cand = vc.candidata(True) & aprovada & universo
    margem = vc.margem()
    vcons, vbase, aval = vc.valores["conservador"], vc.valores["base"], vc.avaliavel
    assert r.historico["compras_novas_periodo"].sum() > 0
    assert r.historico["vendas_realizada_periodo"].sum() > 0 and r.historico["vendas_quebrada_periodo"].sum() > 0
    vendas_por_mes = {}
    for x in r.vendas:
        vendas_por_mes.setdefault(r.periodos.index(x["periodo"]), []).append(x)
    primeira = {}  # ticker -> mês da 1ª compra
    antes = {}
    for t, p in enumerate(r.periodos):
        vendidas = {int(x["ticker"][1:]): x for x in vendas_por_mes.get(t, [])}
        # vendas: cada uma pela regra; e toda posição que devia sair saiu
        for i in [int(tk[1:]) for tk in antes]:
            tc = primeira[i]
            realizada = bool(aval[t, i] and preco[t, i] >= vbase[t, i])
            quebra = (not aval[t, i]) or bool(vbase[t, i] < vcons[tc, i]) or (not aprovada[t, i])
            deve = realizada or (t - tc >= 12 and quebra)
            assert deve == (i in vendidas), (seed, p, i)
            if i in vendidas:
                motivo = str(vendidas[i]["motivo"])
                if motivo == "realizada":
                    assert realizada, (seed, p, i)
                else:
                    assert motivo.startswith("quebrada") and t - tc >= 12 and quebra and not realizada, (seed, p, i)
                assert vendidas[i]["compra"] == f"P{tc}", (seed, p, i)
        ficam = [int(tk[1:]) for tk in antes if int(tk[1:]) not in vendidas]
        alvo = [int(tk[1:]) for tk in r.selecionados_por_periodo[p]]
        assert all(cand[t, i] for i in alvo), (seed, p)
        novas = [i for i in alvo if i not in ficam]
        assert len(ficam) + len(novas) <= N, (seed, p)
        ms = [margem[t, i] for i in novas]
        assert ms == sorted(ms, reverse=True), (seed, p)
        fora = [i for i in range(K) if cand[t, i] and i not in ficam and i not in vendidas and i not in novas]
        if fora:
            assert len(ficam) + len(novas) == N, (seed, p)
            if ms:
                assert min(ms) >= max(margem[t, i] for i in fora), (seed, p)
        agora = r.holdings_por_periodo[p]
        assert len(agora) <= N
        for tk, q in agora.items():
            i = int(tk[1:])
            if tk not in antes:
                primeira[i] = t
            if tk not in antes or q > antes[tk] + 1e-9:
                assert i in alvo, (seed, p, tk)
        antes = agora


def test_k_sem_nenhuma_aprovada_nunca_compra():
    """O grupo do K exige a aprovação (seção 2): sem aprovada, o painel aleatório nunca compra."""
    v, preco, _, universo = _painel_aleatorio(1)
    r = rodar(preco, tese.decisor_k(combinado(v, preco), np.zeros(preco.shape, dtype=bool)), n=4, universo=universo)
    assert r.historico["compras_novas_periodo"].sum() == 0
    assert all(h == {} for h in r.holdings_por_periodo.values())


# ---------------------------------------------------------------------------
# Variantes e réguas (seções 8.1–8.3) e config.yaml (seção 9)
# ---------------------------------------------------------------------------


def test_variante_k_estrategia_unica_deterministica_na_familia_qualidade_valor():
    """
    O K (seções 1 e 8.1): uma só estratégia, determinística (1 trajetória por cenário), no motor de tese, venda no
    V_base, família `qualidade_valor`, não é régua; roda a grade de N. No motor, com a máscara e o decisor da variante,
    só compra no grupo do K.
    """
    k = estudo.variante_k()
    assert (k.mecanismo, k.deterministico, k.familia, k.espelho_de) == ("tese", True, "qualidade_valor", None)
    assert k.venda == "base"
    assert not estudo.eh_referencia(k)
    assert not k.so_n_padrao
    ctx, preco = _painel_do_grupo()
    dec = k.selecionar(ctx)
    assert isinstance(dec, tese.DecisorTese)
    np.testing.assert_array_equal(dec.candidata, ctx.valor_combinado().candidata(True) & ctx.q.aprovada["QMJ"])
    r = portfolio.simular_carteira_tese(dados(preco), np.asarray(k.mascara(ctx), dtype=bool), dec, n=10, m=100.0,
                                        seed=0, guardar_holdings=True)
    assert r.selecionados_por_periodo["P0"] == ["T0"]


def test_regua_i_principal_sem_filtro_de_qualidade_so_no_n_padrao():
    """
    O I principal dentro do K (seção 8.2): com confiança, venda no V_base, determinístico, só no N padrão, régua — o
    mesmo valor justo sem o filtro de qualidade (compra T1 reprovada, T6 banco e T7 sem exercício, no grupo do I).
    """
    ctx, preco = _painel_do_grupo()
    i = estudo.variante_i_referencia("com_confianca", "base")
    assert (i.selecao, i.venda, i.mecanismo, i.deterministico, i.so_n_padrao) == ("com_confianca", "base", "tese",
                                                                                     True, True)
    assert estudo.eh_referencia(i)
    dec = i.selecionar(ctx)
    np.testing.assert_array_equal(dec.candidata, ctx.valor_combinado().candidata(True))
    r = portfolio.simular_carteira_tese(dados(preco), np.asarray(i.mascara(ctx), dtype=bool), dec, n=10, m=100.0,
                                        seed=0, guardar_holdings=True)
    assert sorted(r.selecionados_por_periodo["P0"]) == ["T0", "T1", "T6", "T7"]


def test_regua_j_principal_qmj_sorteio_entre_aprovadas_so_no_n_padrao():
    """
    O J principal dentro do K (seção 8.2): o QMJ completo na regra principal do J (`tese.DecisorAprovacao` sobre as
    aprovadas no QMJ: sorteio, venda ao perder a aprovação depois de 12 meses), 500 simulações, só no N padrão, régua.
    """
    ctx, preco = _painel_do_grupo()
    j = estudo.variante_j_referencia("QMJ")
    assert (j.mecanismo, j.deterministico, j.so_n_padrao) == ("tese", False, True)
    assert estudo.eh_referencia(j)
    dec = j.selecionar(ctx)
    assert isinstance(dec, tese.DecisorAprovacao)
    np.testing.assert_array_equal(np.asarray(dec.aprovada, dtype=bool), ctx.q.aprovada["QMJ"])
    assert dec.permanencia == 12
    np.testing.assert_array_equal(np.asarray(j.mascara(ctx), dtype=bool), ctx.escolhidos)


def _cfg_k():
    return config.ConfigBacktest.carregar_yaml(CONFIG_K)


def test_config_yaml_do_estudo_k():
    """
    O `config.yaml` (seções 2, 8.1, 9): janela 2001-01 a 2025-12, N = 10, 500 simulações, o cenário principal com
    aporte de 12.000, os
    parâmetros do I (2, 3, 1) e as réguas `referencia_i: com_confianca` e `referencia_j: QMJ`.
    """
    cfg = _cfg_k()
    assert (cfg.periodo_inicio, cfg.periodo_fim) == ("2001-01", "2025-12")
    assert (cfg.n, cfg.n_sims) == (10, 500)
    assert config.APORTE_PRINCIPAL == 12000.0  # o aporte do cenário principal (o do config é a base da grade, nº219)
    assert cfg.extra.get("referencia_i") == "com_confianca"
    assert cfg.extra.get("referencia_j") == "QMJ"
    assert int(cfg.extra.get("minimo_metodos")) == 2
    assert float(cfg.extra.get("limite_divergencia")) == 3.0
    assert float(cfg.extra.get("limite_largura")) == 1.0
    assert config.CENARIO_PRINCIPAL == "Q_carteira_corretagem_a12000"


def test_variantes_do_estudo_k_e_as_reguas():
    """
    As variantes do K (seções 8.1–8.2): o K (a 1ª, roda a grade de N), a `CX_K` depois dele (lê a trajetória do K), o
    I principal e o J principal, sem variante de filtro, de valor ou de venda; `variantes_da_rodada` acrescenta o
    `A_ref`. Só o K fica fora das réguas.
    """
    cfg = _cfg_k()
    vs = estudo.variantes_do_estudo(cfg)
    chaves = [v.chave for v in vs]
    k, cx = estudo.variante_k(), estudo.variante_espelho_k()
    i, j = estudo.variante_i_referencia("com_confianca", "base"), estudo.variante_j_referencia("QMJ")
    assert chaves[0] == k.chave
    assert sorted(chaves) == sorted([k.chave, cx.chave, i.chave, j.chave])
    assert chaves.index(cx.chave) > chaves.index(k.chave)
    assert [v.chave for v in vs if not estudo.eh_referencia(v)] == [k.chave]
    por = {v.chave: v for v in vs}
    assert por[i.chave].so_n_padrao and por[j.chave].so_n_padrao
    assert not por[k.chave].so_n_padrao and not por[cx.chave].so_n_padrao
    assert por[k.chave].familia == "qualidade_valor"
    rodada = [v.chave for v in estudo.variantes_da_rodada(cfg)]
    assert estudo.CHAVE_REFERENCIA in rodada
    assert estudo.CHAVE_ROTACAO not in rodada  # sem motor rotativo


# ---------------------------------------------------------------------------
# Com dado real: só regras e estrutura (seções 2, 4, 5, 8)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx_real():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = dataclasses.replace(_cfg_k(), n_sims=3)
    c = estudo.preparar_contexto(cfg)
    c.valor_combinado()
    c.qualidade()
    return c


@pytest.fixture(scope="module")
def res_real(ctx_real):
    """O estudo inteiro (K, CX_K, I, J e A_ref) só no cenário principal, N padrão, 3 simulações."""
    return estudo.rodar_estudo(ctx_real.cfg, cenarios=[config.CENARIO_PRINCIPAL], ns=[ctx_real.cfg.n],
                               contexto=ctx_real)


@pytest.mark.dados
def test_dado_real_grupo_k_sem_bancos_e_sem_exercicio(ctx_real):
    """
    Grupo do K no dado real (seção 2) = universo ∩ grupo com confiança do I ∩ aprovadas no QMJ; nenhuma empresa
    excluída pelo J (banco, seguradora ou sem exercício divulgado no mês) entra nele; janela 2001-01 a 2025-12.
    """
    assert ctx_real.periodos[0] == "2001-01" and ctx_real.periodos[-1] == "2025-12"
    esc = ctx_real.mascara(apenas_escolhidos=True)
    vc, q = ctx_real.valor_combinado(), ctx_real.qualidade()
    g = np.asarray(estudo.grupo_k(ctx_real), dtype=bool)
    assert np.array_equal(g, esc & vc.grupo(True) & q.aprovada["QMJ"]), "grupo do K diferente da interseção"
    excluida = np.asarray(ctx_real._qualidade["insumos"].excluida, dtype=bool)
    excluida = np.broadcast_to(excluida, g.shape)
    assert not (g & excluida).any(), "empresa excluída pelo J no grupo do K"
    assert g.any(), "grupo do K vazio"


@pytest.mark.dados
def test_dado_real_cobertura_k(ctx_real):
    """
    A cobertura (seção 8.5), sem retorno: por mês da janela, empresas do universo, no grupo com confiança do I,
    aprovadas no QMJ, no grupo do K, candidatas do I, candidatas do K e candidatas do I sem QMJ avaliável — cada uma
    numa coluna (o nome não importa), contadas no universo de 1 classe por empresa (as do I e do QMJ também aceitas
    sem o universo).
    """
    df = estudo.cobertura_k(ctx_real)
    assert isinstance(df, pd.DataFrame) and len(df) == len(ctx_real.periodos), "uma linha por mês da janela"
    esc = ctx_real.mascara(apenas_escolhidos=True)
    vc, q = ctx_real.valor_combinado(), ctx_real.qualidade()
    gi, apr, ci, aval = vc.grupo(True), q.aprovada["QMJ"], vc.candidata(True), q.avaliavel["QMJ"]

    def conta(m):
        return np.asarray(m, dtype=bool).sum(axis=1).astype(float)

    esperado = {
        "universo": [conta(esc)],
        "grupo I": [conta(esc & gi), conta(gi)],
        "aprovadas QMJ": [conta(esc & apr), conta(apr)],
        "grupo K": [conta(esc & gi & apr)],
        "candidatas I": [conta(esc & ci), conta(ci)],
        "candidatas K": [conta(esc & ci & apr)],
        "candidatas I sem QMJ avaliável": [conta(esc & ci & ~aval), conta(ci & ~aval)],
    }
    colunas = {c: df[c].to_numpy(dtype=float) for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}
    casa = {nome: {c for c, x in colunas.items() for e in alts if np.array_equal(x, e)} for nome, alts in esperado.items()}
    faltam = [nome for nome, cs in casa.items() if not cs]
    assert not faltam, f"sem coluna para: {faltam}"
    nomes = list(casa)
    ok = any(len(set(esc_)) == len(esc_) for esc_ in itertools.product(*[sorted(casa[n]) for n in nomes]))
    assert ok, "as 7 contagens não cabem em 7 colunas distintas"


def _kw_motor(ctx, frequencia="Q", custo="corretagem"):
    cfg = ctx.cfg
    return dict(rebalancear=portfolio.calendario_rodadas(ctx.periodos, frequencia),
                corretagem=custos.corretagem_do_custo(custo),
                aliquota_ganho_capital=cfg.aliquota_ganho_capital or portfolio.ALIQUOTA_GANHO_CAPITAL_PADRAO,
                reinvestir_dividendos=True,
                remunerar_caixa_cdi=ctx.cdi().to_numpy() if cfg.remunerar_caixa_cdi else None,
                guardar_holdings=True,
                custo_caixa=portfolio.custo_caixa_do_cenario(ctx.periodos, custo) if cfg.remunerar_caixa_cdi else None)


@pytest.mark.dados
def test_dado_real_trajetoria_do_k_segue_as_regras(ctx_real, res_real):
    """
    A trajetória do K no cenário principal (seções 4 e 5): carteira ≤ N; toda abertura ou reforço (além do fator de
    continuidade) numa rodada, de candidata do K com negócio no mês; nenhum fora da rodada (salvo migração); toda venda
    pela tese realizada com k ≥ 2 e P ≥ V_base,I; toda tese quebrada com 12 meses da 1ª compra e (a), (b) ou (c).
    Nenhum valor é mostrado.
    """
    P, n = config.CENARIO_PRINCIPAL, ctx_real.cfg.n
    k = estudo.variante_k()
    r = res_real.r(k.chave, P, n).ilustrativa
    d = ctx_real.dados("carteira")
    per = list(d.periodos)
    pos = {tk: i for i, tk in enumerate(d.tickers)}
    vc, q = ctx_real.valor_combinado(), ctx_real.qualidade()
    assert list(vc.tickers) == list(d.tickers) and list(vc.periodos) == per, "alinhamento"
    esc = ctx_real.mascara(apenas_escolhidos=True)
    cand = esc & vc.candidata(True) & q.aprovada["QMJ"]
    neg = np.ones(d.preco.shape, dtype=bool) if d.preco_negociado is None else np.asarray(d.preco_negociado, dtype=bool)
    rod = portfolio.calendario_rodadas(per, "Q")
    falhas = []
    hp = r.holdings_por_periodo
    for t, p in enumerate(per):
        agora = hp.get(p, {})
        if len(agora) > n:
            falhas.append(f"{p}: carteira acima de N")
        antes = hp.get(per[t - 1], {}) if t else {}
        migrou = any(not d.presente[t, pos[tk]] for tk in antes)
        for tk, u in agora.items():
            i = pos[tk]
            base = antes.get(tk, 0.0) * d.fator_continuidade[t, i]
            if u > base * (1.0 + 1e-9) + 1e-12:
                if tk not in antes and migrou:
                    continue
                if not rod[t]:
                    falhas.append(f"{p} {tk}: compra fora da rodada")
                elif not (cand[t, i] and neg[t, i]):
                    falhas.append(f"{p} {tk}: compra de quem não é candidata do K")
    vcons, vbase, aval = vc.valores["conservador"], vc.valores["base"], vc.avaliavel
    apr = q.aprovada["QMJ"]
    for x in r.vendas:
        motivo = str(x["motivo"])
        if motivo in ("fim_de_serie", "perda_total"):
            continue
        t, i = per.index(x["periodo"]), pos[x["ticker"]]
        if motivo == "realizada":
            if not (aval[t, i] and vc.preco[t, i] >= vbase[t, i]):
                falhas.append(f"{x['periodo']} {x['ticker']}: realizada sem a regra")
        elif motivo.startswith("quebrada"):
            if x.get("compra") not in per:
                continue  # migração: o prazo veio do papel de origem
            tc = per.index(x["compra"])
            quebra = (not aval[t, i]) or bool(vbase[t, i] < vcons[tc, i]) or (not apr[t, i])
            if t - tc < 12:
                falhas.append(f"{x['periodo']} {x['ticker']}: quebrada antes de 12 meses")
            elif not quebra:
                falhas.append(f"{x['periodo']} {x['ticker']}: quebrada sem (a), (b) ou (c)")
        else:
            falhas.append(f"{x['periodo']} {x['ticker']}: motivo inesperado")
    assert not falhas, "; ".join(falhas[:20])
    assert "vendas_quebrada_qualidade" in res_real.r(k.chave, P, n).operacional


@pytest.mark.dados
def test_dado_real_cx_k_copia_a_agenda_do_k_no_grupo_do_k(ctx_real, res_real):
    """
    A `CX_K` (seção 8.2), como a CX do I: a trajetória ilustrativa é o `DecisorEspelho` com a agenda da trajetória do
    K (vendas, posições, fração investida), sorteando no grupo do K, com o mesmo motor, cenário, N e semente; e nunca
    abre posição fora do grupo do K do mês.
    """
    P, n = config.CENARIO_PRINCIPAL, ctx_real.cfg.n
    k, cx = estudo.variante_k(), estudo.variante_espelho_k()
    rk = res_real.r(k.chave, P, n).ilustrativa
    rx = res_real.r(cx.chave, P, n).ilustrativa
    mascara = np.asarray(cx.mascara(ctx_real), dtype=bool)
    assert np.array_equal(mascara, np.asarray(estudo.grupo_k(ctx_real), dtype=bool)), "máscara da CX_K ≠ grupo do K"
    d = ctx_real.dados("carteira")
    ref = portfolio.simular_carteira_tese(d, mascara, tese.DecisorEspelho(tese.Agenda.da_trajetoria(rk.historico)),
                                          n, 12000.0 / 4, ctx_real.cfg.seed_base, **_kw_motor(ctx_real))
    mesmas_posicoes = rx.holdings_por_periodo == ref.holdings_por_periodo
    assert mesmas_posicoes, "CX_K não é o espelho da agenda do K"
    mesmas_vendas = rx.vendas == ref.vendas
    assert mesmas_vendas, "vendas da CX_K diferentes do espelho"
    pos = {tk: i for i, tk in enumerate(d.tickers)}
    antes = set()
    fora = []
    for t, p in enumerate(d.periodos):
        agora = set(rx.holdings_por_periodo.get(p, {}))
        migrou = any(not d.presente[t, pos[tk]] for tk in antes)
        fora += [f"{p} {tk}" for tk in agora - antes if not mascara[t, pos[tk]] and not migrou]
        antes = agora
    assert not fora, "; ".join(fora[:20])


@pytest.mark.dados
def test_dado_real_reguas_rodadas_e_hipoteses_nas_duas_janelas(res_real):
    """
    As réguas rodam dentro do K no cenário principal (seção 8.2: `CX_K`, I principal, J principal, `A_ref`), e a
    tabela de hipóteses (seção 8.4) tem Hk1–Hk4 na janela do critério (2001–2025) e na descritiva (2008–2025): no
    critério, só confirmada, refutada ou indisponível (sem "parcial"); na descritiva, sem veredito de critério.
    Nenhum número ou veredito é mostrado.
    """
    P, n = config.CENARIO_PRINCIPAL, res_real.cfg.n
    chaves = [estudo.variante_k().chave, estudo.variante_espelho_k().chave,
              estudo.variante_i_referencia("com_confianca", "base").chave, estudo.variante_j_referencia("QMJ").chave,
              estudo.CHAVE_REFERENCIA]
    faltam = [c for c in chaves if (c, P, n) not in res_real.resultados]
    assert not faltam, f"réguas sem resultado: {faltam}"
    uma = res_real.r(estudo.variante_k().chave, P, n).n_sims == 1
    assert uma, "o K não é determinístico"
    t = estudo.tabela_hipoteses_k(res_real)
    assert isinstance(t, pd.DataFrame) and len(t), "tabela de hipóteses vazia"
    col_h = next((c for c in t.columns if t[c].astype(str).str.fullmatch(r"Hk\d.*").any()), None)
    assert col_h is not None, "sem coluna de hipótese"
    col_j = next((c for c in t.columns if t[c].astype(str).str.contains("2008").any()), None)
    assert col_j is not None, "sem a janela descritiva 2008–2025"
    col_v = next((c for c in t.columns if "veredito" in str(c).lower()), None)
    assert col_v is not None, "sem coluna de veredito"
    hip = t[col_h].astype(str).str.extract(r"^(Hk\d)")[0]
    janela = t[col_j].astype(str)
    descritiva = janela.str.contains("2008")
    criterio = janela.str.contains("2001")
    for h in ("Hk1", "Hk2", "Hk3", "Hk4"):
        assert ((hip == h) & criterio).any(), f"{h} sem linha na janela do critério"
        assert ((hip == h) & descritiva).any(), f"{h} sem linha na janela descritiva"
    assert set(hip.dropna()) == {"Hk1", "Hk2", "Hk3", "Hk4"}, "hipótese fora de Hk1–Hk4"
    veredito = t[col_v].astype(str).str.strip().str.lower()
    hk = hip.notna()
    no_criterio = set(veredito[hk & criterio & ~descritiva])
    vereditos_criterio = no_criterio & {"confirmada", "refutada", "indisponível", "parcial"}
    ok_criterio = bool(vereditos_criterio) and vereditos_criterio <= {"confirmada", "refutada", "indisponível"}
    assert ok_criterio, "veredito do critério fora de confirmada/refutada/indisponível"
    ok_descritiva = not (set(veredito[hk & descritiva]) & {"confirmada", "refutada", "parcial"})
    assert ok_descritiva, "a leitura descritiva tem veredito de critério"
    ap = estudo.tabela_aprovacao_k(res_real)
    assert isinstance(ap, pd.DataFrame) and len(ap), "aprovacao_k vazia"
