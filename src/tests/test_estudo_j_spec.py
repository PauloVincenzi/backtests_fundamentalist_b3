"""
O Estudo J (qualidade absoluta) a partir da especificação congelada (`cases/J_qualidade/METODO.md`, nº244), escrita
antes da implementação: casos sintéticos pequenos, com o valor esperado calculado à mão no comentário ao lado de cada
asserção. Cada teste nomeia, no docstring, a regra que protege, e falharia sem ela.

A API nova (o módulo `engine.qualidade`, `tese.DecisorAprovacao`, `tese.DecisorEspelhoPorSimulacao`, o tipo
`qualidade` de `estudo.variantes_do_estudo` e o `cases/J_qualidade/config.yaml`) é acessada de forma preguiçosa, para
cada teste falhar por conta própria enquanto ela não existe. O motor (`portfolio.simular_carteira_tese`) e a régua
(`tese.DecisorEspelho`) são os do H. Nos casos do motor, todo mês é rodada, sem CDI, sem corretagem e sem provento.

Os exercícios entram como arrays [T, K, 7]: a posição 6 é o exercício t (o mais novo já divulgado), a 5 é t−1, ..., a 0
é t−6. Nos casos à mão, as mudanças são escritas por defasagem (`{0: x}` = o exercício t, `{5: x}` = t−5).
"""
import importlib
import re
from pathlib import Path

import numpy as np
import pytest

from engine import config, estudo, portfolio, tese
from sintetico import dados, painel_aleatorio

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_J = RAIZ / "cases" / "J_qualidade" / "config.yaml"


class _Preguicoso:
    """`engine.qualidade` importado só quando um teste o usa (o módulo ainda não existe)."""

    def __getattr__(self, nome):
        return getattr(importlib.import_module("engine.qualidade"), nome)


qualidade = _Preguicoso()

CAMPOS = ("LL", "AT", "PL", "REC", "LB", "AC", "PC", "PT", "DCP", "DLP", "DB", "DL", "FCO", "DA", "CAPEX", "EBIT", "CS")
SINAIS_F = ("ROA", "CFO", "DROA", "ACCRUAL", "DLEVER", "DLIQUID", "EQ_OFFER", "DMARGIN", "DTURN")
SINAIS_QMJ = {
    "RENTABILIDADE": ("GPOA", "ROE", "ROA_QMJ", "CFOA", "GMAR", "ACC"),
    "CRESCIMENTO": ("DGPOA", "DROE", "DROA_QMJ", "DCFOA", "DGMAR"),
    "SEGURANCA": ("BAB", "EM_SCORE", "ESTABILIDADE"),
    "PAYOUT": ("EISS", "DISS", "NPOP"),
}
TODOS_SINAIS = SINAIS_F + sum(SINAIS_QMJ.values(), ())
NAN = np.nan


# ---------------------------------------------------------------------------
# A empresa-base: passa em todos os 26 sinais (conferido no 1º teste)
# ---------------------------------------------------------------------------


def _base():
    """
    Exercícios t−6 … t (i = 0 … 6), com ke = 10%, rf = 10% em todo ano e β = 0,8:

    AT = 1.000; LL = 50 + 5i (80 em t); PL = 400 + 10i (460); REC = 1.000 + 20i (1.120); LB = 300 + 10i (360);
    AC = 400 + 10i (460); PC = 200; PT = AT − PL (540); DCP = 50; DLP = 300 − 20i (180); DB = 500 − 10i (440);
    DL = DB − 100 (caixa = 100); FCO = LL + 20 (100); DA = 30; CAPEX = 40; EBIT = 120; CS = 200; Q = 1.000.

    Derivados: ΔWC = [(AC − 100) − (200 − 50)]_t − [...]_{t−1} = 10 em todo ano; FC = LL + 30 − 10 − 40 = LL − 20
    (60 em t, 35 em t−5).
    """
    i = np.arange(7.0)
    pl = 400.0 + 10 * i
    db = 500.0 - 10 * i
    return {
        "LL": 50.0 + 5 * i, "AT": np.full(7, 1000.0), "PL": pl, "REC": 1000.0 + 20 * i, "LB": 300.0 + 10 * i,
        "AC": 400.0 + 10 * i, "PC": np.full(7, 200.0), "PT": 1000.0 - pl, "DCP": np.full(7, 50.0),
        "DLP": 300.0 - 20 * i, "DB": db, "DL": db - 100.0, "FCO": 70.0 + 5 * i, "DA": np.full(7, 30.0),
        "CAPEX": np.full(7, 40.0), "EBIT": np.full(7, 120.0), "CS": np.full(7, 200.0),
        "Q": np.full(7, 1000.0), "RF": np.full(7, 0.10),
    }


def empresa(beta=0.8, ausente=(), **mudancas):
    """
    A empresa-base com mudanças: `LL={0: -10}` muda o LL do exercício t; uma lista de 7 valores troca a série inteira
    (posição 0 = t−6). `ausente=(2,)` apaga o exercício t−2 inteiro (todos os campos e a quantidade).
    """
    e = _base()
    for campo, valor in mudancas.items():
        if isinstance(valor, dict):
            for defasagem, x in valor.items():
                e[campo][6 - defasagem] = x
        else:
            e[campo] = np.asarray(valor, dtype=float)
    for defasagem in ausente:
        for campo in CAMPOS + ("Q",):
            e[campo][6 - defasagem] = NAN
    e["BETA"] = beta
    return e


def calcular(*empresas, ke=0.10, T=1):
    """`qualidade.calcular_sinais` com as empresas nas colunas, repetidas em T meses; `ke` escalar ou [T]."""
    K = len(empresas)
    ex = {c: np.empty((T, K, 7)) for c in CAMPOS}
    rf, q, beta = np.empty((T, K, 7)), np.empty((T, K, 7)), np.empty((T, K))
    for k, e in enumerate(empresas):
        for c in CAMPOS:
            ex[c][:, k, :] = e[c]
        rf[:, k, :], q[:, k, :], beta[:, k] = e["RF"], e["Q"], e["BETA"]
    ke = np.broadcast_to(np.asarray(ke, dtype=float), (T,)).copy()
    return qualidade.calcular_sinais(ex, beta, ke, rf, q)


def linha(sinais, nome, t=0):
    return np.asarray(sinais[nome], dtype=float)[t]


def sinais_manuais(K, **por_sinal):
    """O dict de sinais de `avaliar` à mão, T = 1: todos 1 nas K colunas, salvo `NOME=[valores por coluna]`."""
    s = {nome: np.ones((1, K)) for nome in TODOS_SINAIS}
    for nome, valores in por_sinal.items():
        s[nome] = np.asarray(valores, dtype=float).reshape(1, K)
    return s


def componente(nome, *colunas):
    """Os sinais de um componente, coluna a coluna: `componente("PAYOUT", [1, 0, 0], [1, 1, 1])` (1 lista por coluna)."""
    m = np.asarray(colunas, dtype=float)  # [K, nº de sinais]
    return {s: m[:, j] for j, s in enumerate(SINAIS_QMJ[nome])}


# ---------------------------------------------------------------------------
# Constantes e nomes (seções 3.3 e 9)
# ---------------------------------------------------------------------------


def test_constantes_do_estudo_j():
    """Os cortes congelados (seção 9, nº244): F ≥ 8, média > ½, β < 1, EM ≥ 5,65, emissão 10⁻⁴, 1 prejuízo em 5, 70%."""
    assert qualidade.CORTE_FSCORE == 8
    assert qualidade.CORTE_MEDIA == 0.5
    assert qualidade.CORTE_BETA == 1.0
    assert qualidade.CORTE_EM_SCORE == 5.65
    assert qualidade.TOLERANCIA_EMISSAO == 1e-4
    assert qualidade.MAX_PREJUIZOS == 1
    assert qualidade.ANOS_ESTABILIDADE == 5
    assert qualidade.LIMIAR_COBERTURA == 0.70
    assert qualidade.JANELA_EXERCICIOS == 7
    assert qualidade.PREMIO_KE == 0.05
    assert tese.PERMANENCIA_QUEBRADA_MESES == 12


def test_estrategias_e_sinais():
    """As 6 estratégias e os sinais de cada uma (seção 3.3): 9 do F-score e 6 + 5 + 3 + 3 do QMJ (sem LEV e O-score)."""
    assert tuple(qualidade.ESTRATEGIAS) == ("RENTABILIDADE", "CRESCIMENTO", "SEGURANCA", "PAYOUT", "QMJ", "FSCORE")
    assert tuple(qualidade.SINAIS["FSCORE"]) == SINAIS_F
    for nome, sinais in SINAIS_QMJ.items():
        assert tuple(qualidade.SINAIS[nome]) == sinais


def test_empresa_base_passa_em_todos_os_sinais():
    """
    A empresa-base (`_base`) passa nos 26 sinais — o ponto de partida dos casos abaixo, que quebram um sinal de cada
    vez. Sinais em float, [T, K], com 1.0 em todos.
    """
    s = calcular(empresa(), empresa(), T=2)
    assert set(TODOS_SINAIS) <= set(s)
    for nome in TODOS_SINAIS:
        a = np.asarray(s[nome])
        assert a.shape == (2, 2), nome
        assert np.issubdtype(a.dtype, np.floating), nome
        np.testing.assert_array_equal(a, np.ones((2, 2)), err_msg=nome)


# ---------------------------------------------------------------------------
# F-score: os 9 sinais (seção 3.3)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("sinal, mudancas, conta", [
    ("ROA", {"LL": {0: -10.0}}, "−10/1.000 ≤ 0"),
    ("CFO", {"FCO": {0: -5.0}}, "−5/1.000 ≤ 0"),
    ("DROA", {"LL": {0: 75.0}}, "75/1.000 = 75/1.000: não é maior"),
    ("ACCRUAL", {"FCO": {0: 80.0}}, "FCO = LL = 80: não é maior"),
    ("DLEVER", {"DLP": {0: 200.0}}, "200/1.000 = 200/1.000: não caiu"),
    ("DLEVER", {"DLP": {0: 0.0, 1: 0.0}}, "sem dívida nos dois anos: 0 = 0, não caiu"),
    ("DLIQUID", {"AC": {0: 450.0}}, "450/200 = 450/200: não é maior"),
    ("EQ_OFFER", {"Q": {0: 1000.0 * np.exp(2e-4)}}, "log(Q_t/Q_t−1) = 2·10⁻⁴ > 10⁻⁴: emitiu"),
    ("DMARGIN", {"LB": {0: 350.0}}, "350/1.120 = 0,3125 < 350/1.100 = 0,318"),
    ("DTURN", {"REC": {0: 1100.0}}, "1.100/1.000 = 1.100/1.000: não é maior"),
])
def test_cada_sinal_do_fscore_nao_passa(sinal, mudancas, conta):
    """Cada sinal do F-score vale 0 quando a condição dele falha (seção 3.3; as comparações são estritas, salvo EQ_OFFER)."""
    s = calcular(empresa(), empresa(**mudancas))
    np.testing.assert_array_equal(linha(s, sinal), [1.0, 0.0], err_msg=conta)


def test_roa_dturn_e_droa_usam_o_ativo_do_inicio_do_ano():
    """
    ROA, ΔROA e ΔTURN dividem pelo ativo do início do ano (AT_{t−1}; no ano anterior, AT_{t−2}), seção 3.3. Com
    AT_t = 2.000: ΔROA = 80/1.000 = 0,08 > 75/1.000 = 0,075 (com AT_t seria 0,04, não passaria); ΔTURN = 1.120/1.000 >
    1.100/1.000 (com AT_t, 0,56 < 1,1). ROA com LL_t > 0 passa de todo jeito.
    """
    s = calcular(empresa(AT={0: 2000.0}))
    for nome in ("ROA", "DROA", "DTURN"):
        assert linha(s, nome)[0] == 1.0, nome


def test_dlever_usa_a_media_do_ativo():
    """
    ΔLEVER = DLP ÷ média(AT_t, AT_{t−1}) contra DLP_{t−1} ÷ média(AT_{t−1}, AT_{t−2}), seção 3.3: com AT_{t−2} = 3.000,
    180/1.000 = 0,18 não é menor que 200/2.000 = 0,10 (só com AT_t no denominador seria 0,18 < 0,20 e passaria).
    """
    s = calcular(empresa(), empresa(AT={2: 3000.0}))
    np.testing.assert_array_equal(linha(s, "DLEVER"), [1.0, 0.0])


def test_eq_offer_na_tolerancia_de_emissao():
    """
    EQ_OFFER e EISS: não emitiu se log(Q_t/Q_{t−1}) ≤ 10⁻⁴ (seção 3.3): 0,5·10⁻⁴ passa (arredondamento da quantidade);
    a recompra (Q cai) passa; 2·10⁻⁴ não passa.
    """
    s = calcular(empresa(Q={0: 1000.0 * np.exp(0.5e-4)}), empresa(Q={0: 900.0}),
                 empresa(Q={0: 1000.0 * np.exp(2e-4)}))
    for nome in ("EQ_OFFER", "EISS"):
        np.testing.assert_array_equal(linha(s, nome), [1.0, 1.0, 0.0], err_msg=nome)


@pytest.mark.parametrize("sinal, campo, defasagem", [
    ("ROA", "LL", 0), ("ROA", "AT", 1),
    ("CFO", "FCO", 0), ("CFO", "AT", 1),
    ("DROA", "LL", 1), ("DROA", "AT", 2),
    ("ACCRUAL", "FCO", 0), ("ACCRUAL", "LL", 0),
    ("DLEVER", "DLP", 1), ("DLEVER", "AT", 2),
    ("DLIQUID", "AC", 1), ("DLIQUID", "PC", 0),
    ("EQ_OFFER", "Q", 1),
    ("DMARGIN", "LB", 1), ("DMARGIN", "REC", 0),
    ("DTURN", "REC", 1), ("DTURN", "AT", 2),
])
def test_sinal_do_fscore_sem_campo_e_nan(sinal, campo, defasagem):
    """Sinal calculável só com todos os campos nos exercícios pedidos (seção 3.4): o campo ausente dá NaN, nunca 0 ou 1."""
    s = calcular(empresa(), empresa(**{campo: {defasagem: NAN}}))
    np.testing.assert_array_equal(linha(s, sinal), [1.0, NAN])


def test_sem_o_exercicio_t_menos_2_o_fscore_nao_e_avaliavel():
    """
    O F-score exige t, t−1 e t−2 (seção 3.3): sem o exercício t−2 (ainda não divulgado ou ausente), ΔROA, ΔLEVER e
    ΔTURN são NaN e a empresa não é avaliável pelo F-score.
    """
    s = calcular(empresa(), empresa(ausente=(2,)))
    for nome in ("DROA", "DLEVER", "DTURN"):
        np.testing.assert_array_equal(linha(s, nome), [1.0, NAN], err_msg=nome)
    q = qualidade.avaliar(s, np.zeros(2, dtype=bool))
    assert q.avaliavel["FSCORE"].tolist() == [[True, False]]
    assert q.aprovada["FSCORE"].tolist() == [[True, False]]


# ---------------------------------------------------------------------------
# F-score: soma e aprovação (seções 3.3 e 3.4)
# ---------------------------------------------------------------------------


def test_fscore_8_aprovado_7_nao_e_nan_nao_avaliavel():
    """
    F = soma dos 9 sinais; aprovada com F ≥ 8 (seção 3.3); um sinal NaN deixa a empresa não avaliável, com o score NaN
    e nunca aprovada, mesmo com os outros 8 em 1 (seção 3.4).
    """
    s = sinais_manuais(4, ACCRUAL=[1, 0, 0, NAN], EQ_OFFER=[1, 1, 0, 1])
    q = qualidade.avaliar(s, np.zeros(4, dtype=bool))
    np.testing.assert_array_equal(q.score["FSCORE"], [[9.0, 8.0, 7.0, NAN]])
    assert q.avaliavel["FSCORE"].tolist() == [[True, True, True, False]]
    assert q.aprovada["FSCORE"].tolist() == [[True, True, False, False]]


def test_fscore_de_ponta_a_ponta():
    """
    `calcular_sinais` + `avaliar` (seções 3.3 e 3.4): a base tem F = 9; com FCO_t = 70 < LL_t = 80 (ACCRUAL 0), F = 8,
    aprovada; com também Q_t = 1.100 (emitiu), F = 7, não aprovada.
    """
    s = calcular(empresa(), empresa(FCO={0: 70.0}), empresa(FCO={0: 70.0}, Q={0: 1100.0}))
    q = qualidade.avaliar(s, np.zeros(3, dtype=bool))
    np.testing.assert_array_equal(q.score["FSCORE"], [[9.0, 8.0, 7.0]])
    assert q.aprovada["FSCORE"].tolist() == [[True, True, False]]


# ---------------------------------------------------------------------------
# QMJ: rentabilidade (seção 3.3)
# ---------------------------------------------------------------------------


def test_gpoa_e_roa_qmj_estritamente_positivos():
    """GPOA = LB_t/AT_t > 0 e ROA = LL_t/AT_t > 0 (seção 3.3): zero não passa, negativo não passa."""
    s = calcular(empresa(), empresa(LB={0: 0.0}, LL={0: 0.0}), empresa(LB={0: -5.0}, LL={0: -5.0}))
    np.testing.assert_array_equal(linha(s, "GPOA"), [1.0, 0.0, 0.0])
    np.testing.assert_array_equal(linha(s, "ROA_QMJ"), [1.0, 0.0, 0.0])


def test_roe_contra_o_ke_nominal_e_com_pl_nao_positivo():
    """
    ROE passa com PL_t > 0 e LL_t/PL_t > ke nominal (seção 3.3): 40/400 = 0,10 igual ao ke de 10% não passa; com
    ke = 9,99% passa; com PL ≤ 0 vale 0 (não NaN), mesmo com LL/PL positivo (−50/−400 = 0,125 > 10%) ou PL = 0.
    """
    igual = empresa(LL={0: 40.0}, PL={0: 400.0})
    s = calcular(empresa(), igual, empresa(LL={0: -50.0}, PL={0: -400.0}), empresa(PL={0: 0.0}), ke=0.10)
    np.testing.assert_array_equal(linha(s, "ROE"), [1.0, 0.0, 0.0, 0.0])  # base: 80/460 = 0,174 > 0,10
    s = calcular(igual, ke=0.0999)
    assert linha(s, "ROE")[0] == 1.0


def test_roe_usa_o_ke_do_mes():
    """O ke nominal é o do mês da decisão ([T]), seção 3.1: com ROE = 80/460 = 0,174, passa com ke = 10% e não com 20%."""
    s = calcular(empresa(), ke=[0.10, 0.20], T=2)
    np.testing.assert_array_equal(np.asarray(s["ROE"])[:, 0], [1.0, 0.0])


def test_cfoa_com_o_fluxo_de_caixa_de_afp():
    """
    CFOA = FC_t/AT_t > 0, FC = LL + DA − ΔWC − CAPEX (seção 3.2): CAPEX_t = 100 dá FC = 80 + 30 − 10 − 100 = 0, não
    passa; CAPEX_t = 99 dá FC = 1, passa.
    """
    s = calcular(empresa(CAPEX={0: 100.0}), empresa(CAPEX={0: 99.0}))
    np.testing.assert_array_equal(linha(s, "CFOA"), [0.0, 1.0])


def test_variacao_do_capital_de_giro_tira_o_caixa_e_a_divida_de_curto_prazo():
    """
    ΔWC_t = [(AC − caixa) − (PC − DCP)]_t − [...]_{t−1}, caixa = DB − DL (seção 3.2):
    - AC_t = 560 (+100): ΔWC = 110, FC = 80 + 30 − 110 − 40 = −40: CFOA 0; ACC = −(110 − 30)/1.000 < 0: 0;
    - AC_t = 560 e caixa_t = 200 (DL_t = DB_t − 200): o aumento é de caixa, ΔWC = (360 − 150) − (350 − 150) = 10, FC = 60:
      passa (sem tirar o caixa, não passaria);
    - AC_t = 560 com PC_t = 300 e DCP_t = 150: o passivo a mais é dívida, PC − DCP = 150 como antes, ΔWC = 110: não
      passa (sem tirar a DCP, ΔWC seria 10 e passaria).
    """
    s = calcular(empresa(AC={0: 560.0}), empresa(AC={0: 560.0}, DL={0: 440.0 - 200.0}),
                 empresa(AC={0: 560.0}, PC={0: 300.0}, DCP={0: 150.0}))
    np.testing.assert_array_equal(linha(s, "CFOA"), [0.0, 1.0, 0.0])
    np.testing.assert_array_equal(linha(s, "ACC"), [0.0, 1.0, 0.0])


def test_gmar_com_receita_nao_positiva():
    """GMAR passa com REC_t > 0 e LB_t/REC_t > 0 (seção 3.3): REC ≤ 0 vale 0 (não NaN), mesmo com LB/REC = −5/−10 > 0."""
    s = calcular(empresa(), empresa(REC={0: 0.0}), empresa(REC={0: -10.0}, LB={0: -5.0}), empresa(LB={0: 0.0}))
    np.testing.assert_array_equal(linha(s, "GMAR"), [1.0, 0.0, 0.0, 0.0])


def test_acc_na_fronteira():
    """
    ACC passa com −(ΔWC_t − DA_t)/AT_t ≥ 0 (seção 3.3): DA_t = 10 = ΔWC dá 0, passa; DA_t = 9 dá −1/1.000, não passa;
    a base (DA = 30) dá 0,02.
    """
    s = calcular(empresa(DA={0: 10.0}), empresa(DA={0: 9.0}), empresa())
    np.testing.assert_array_equal(linha(s, "ACC"), [1.0, 0.0, 1.0])


@pytest.mark.parametrize("sinal, campo, defasagem", [
    ("GPOA", "LB", 0), ("GPOA", "AT", 0),
    ("ROE", "LL", 0), ("ROE", "PL", 0),
    ("ROA_QMJ", "LL", 0),
    ("CFOA", "DA", 0), ("CFOA", "CAPEX", 0), ("CFOA", "AC", 1), ("CFOA", "DB", 1), ("CFOA", "DCP", 1),
    ("GMAR", "REC", 0), ("GMAR", "LB", 0),
    ("ACC", "DA", 0), ("ACC", "DL", 0), ("ACC", "PC", 1),
])
def test_sinal_de_rentabilidade_sem_campo_e_nan(sinal, campo, defasagem):
    """Rentabilidade: o campo ausente no exercício pedido (inclusive t−1 no ΔWC) dá NaN (seção 3.4)."""
    s = calcular(empresa(), empresa(**{campo: {defasagem: NAN}}))
    np.testing.assert_array_equal(linha(s, sinal), [1.0, NAN])


# ---------------------------------------------------------------------------
# QMJ: crescimento (seção 3.3)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("sinal, mudancas, conta", [
    ("DGPOA", {"LB": {0: 300.0}}, "(300 − 100)/1.000 = 0,20 < (310 − 100)/1.000 = 0,21"),
    ("DROE", {"LL": {0: 50.0}}, "(50 − 45)/1.000 < (55 − 40)/1.000"),
    ("DROA_QMJ", {"LL": {0: 40.0}}, "(40 − 100)/1.000 < (55 − 100)/1.000"),
    ("DCFOA", {"CAPEX": {0: 100.0}}, "FC_t = 0: (0 − 100) < (35 − 100)"),
    ("DGMAR", {"LB": {0: 300.0}}, "300/1.000 < 310/1.000"),
])
def test_cada_sinal_de_crescimento_nao_passa(sinal, mudancas, conta):
    """Os 5 sinais de crescimento em 5 anos (lucro residual por ação, seção 3.3) valem 0 quando o de t não supera o de t−5."""
    s = calcular(empresa(), empresa(**mudancas))
    np.testing.assert_array_equal(linha(s, sinal), [1.0, 0.0], err_msg=conta)


def test_crescimento_e_por_acao():
    """
    O crescimento é por ação (÷ Q de cada exercício), seção 3.3: com Q_t = 2.000 (emissão), o LB total cresce (310 →
    360), mas ΔGMAR = 360/2.000 = 0,18 < 310/1.000 = 0,31 e ΔGPOA = (360 − 100)/2.000 = 0,13 < 0,21 não passam.
    """
    s = calcular(empresa(), empresa(Q={0: 2000.0}))
    np.testing.assert_array_equal(linha(s, "DGMAR"), [1.0, 0.0])
    np.testing.assert_array_equal(linha(s, "DGPOA"), [1.0, 0.0])


def test_rf_do_exercicio_muda_o_sinal_do_crescimento():
    """
    Lucro residual com o rf de cada exercício × o denominador defasado (seção 3.3):
    - rf_t = 20%: ΔROA = (80 − 0,2·1.000)/1.000 = −0,12 < (55 − 100)/1.000 = −0,045 — o lucro cresce (55 → 80), não passa;
    - LL_t = 50 com rf_t = 0: (50 − 0)/1.000 = 0,05 > −0,045 — o lucro cai (55 → 50), passa.
    """
    s = calcular(empresa(), empresa(RF={0: 0.20}), empresa(LL={0: 50.0}, RF={0: 0.0}))
    np.testing.assert_array_equal(linha(s, "DROA_QMJ"), [1.0, 0.0, 1.0])


def test_crescimento_usa_o_denominador_de_t_menos_6():
    """
    O lado de t−5 usa o denominador de t−6 (AT_{t−6}, seção 3.3): com AT_{t−6} = 100, (55 − 0,1·100)/1.000 = 0,045 >
    (80 − 100)/1.000 = −0,02 — ΔROA não passa; ΔGPOA (310 − 10 = 300 > 260) e ΔCFOA (35 − 10 = 25 > −40) também não.
    """
    s = calcular(empresa(), empresa(AT={6: 100.0}))
    for nome in ("DROA_QMJ", "DGPOA", "DCFOA"):
        np.testing.assert_array_equal(linha(s, nome), [1.0, 0.0], err_msg=nome)


def test_crescimento_exige_os_exercicios_pedidos():
    """
    Sem o exercício t−6, os sinais com denominador defasado (ΔGPOA, ΔROE, ΔROA) e o ΔCFOA (o ΔWC de t−5 pede t−6) são
    NaN; o ΔGMAR (LB e Q de t e t−5) continua calculável. Sem a quantidade de t−5, os 5 são NaN (seção 3.4).
    """
    s = calcular(empresa(ausente=(6,)), empresa(Q={5: NAN}), empresa(DA={5: NAN}))
    for nome in ("DGPOA", "DROE", "DROA_QMJ", "DCFOA"):
        assert np.isnan(linha(s, nome)[0]), nome
    assert linha(s, "DGMAR")[0] == 1.0
    for nome in SINAIS_QMJ["CRESCIMENTO"]:
        assert np.isnan(linha(s, nome)[1]), nome
    np.testing.assert_array_equal([linha(s, n)[2] for n in SINAIS_QMJ["CRESCIMENTO"]], [1.0, 1.0, 1.0, NAN, 1.0])


# ---------------------------------------------------------------------------
# QMJ: segurança (seção 3.3)
# ---------------------------------------------------------------------------


def test_bab_beta_abaixo_de_1():
    """BAB passa com β < 1 (seção 3.3): β = 1 não passa; 0,99 passa; β ausente é NaN."""
    s = calcular(empresa(beta=1.0), empresa(beta=0.99), empresa(beta=NAN), empresa(beta=1.3))
    np.testing.assert_array_equal(linha(s, "BAB"), [0.0, 1.0, NAN, 0.0])


def test_em_score_na_fronteira():
    """
    EM Score = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4 ≥ 5,65 (seção 3.3): com X1 = X2 = X3 = 0 (AC = PC, PL = CS,
    EBIT = 0) e X4 = PL/PT = 16/7, EM = 3,25 + 2,4 = 5,65 exato, passa; com PT = 7,0003, EM ≈ 5,6499, não passa.
    """
    fronteira = dict(AC={0: 200.0}, PC={0: 200.0}, PL={0: 16.0}, CS={0: 16.0}, EBIT={0: 0.0}, PT={0: 7.0})
    abaixo = dict(fronteira, PT={0: 7.0003})
    s = calcular(empresa(**fronteira), empresa(**abaixo))
    np.testing.assert_array_equal(linha(s, "EM_SCORE"), [1.0, 0.0])


def test_em_score_com_os_quatro_termos():
    """
    Os 4 termos e o PL contábil sobre o passivo total (seção 3.3): AT = 100, AC − PC = 10, PL − CS = 10, EBIT = 10, PL =
    PT = 50 dão EM = 3,25 + 0,656 + 0,326 + 0,672 + 1,05 = 5,954, passa. Com X4 = PL/AT (0,5) seria 5,429; com CS = PL
    (X2 = 0), 5,628; com EBIT = 5, 5,618 — os três não passam.
    """
    caso = dict(AT={0: 100.0}, AC={0: 60.0}, PC={0: 50.0}, PL={0: 50.0}, CS={0: 40.0}, EBIT={0: 10.0}, PT={0: 50.0})
    s = calcular(empresa(**caso), empresa(**dict(caso, PT={0: 100.0})), empresa(**dict(caso, CS={0: 50.0})),
                 empresa(**dict(caso, EBIT={0: 5.0})))
    np.testing.assert_array_equal(linha(s, "EM_SCORE"), [1.0, 0.0, 0.0, 0.0])


def test_estabilidade_no_maximo_um_prejuizo_em_cinco():
    """
    Estabilidade: LL < 0 em no máximo 1 dos exercícios t−4…t, os 5 exigidos (seção 3.3): 1 prejuízo passa; 2 não; os
    prejuízos em t−5 e t−6 não contam; LL = 0 não é prejuízo; sem o LL de t−4, NaN.
    """
    s = calcular(empresa(), empresa(LL={2: -1.0}), empresa(LL={2: -1.0, 4: -3.0}),
                 empresa(LL={1: -1.0, 5: -2.0, 6: -2.0}), empresa(LL={0: 0.0, 3: 0.0}), empresa(LL={4: NAN}))
    np.testing.assert_array_equal(linha(s, "ESTABILIDADE"), [1.0, 1.0, 0.0, 1.0, 1.0, NAN])


@pytest.mark.parametrize("sinal, campo, defasagem", [
    ("EM_SCORE", "AC", 0), ("EM_SCORE", "PC", 0), ("EM_SCORE", "AT", 0), ("EM_SCORE", "PL", 0),
    ("EM_SCORE", "CS", 0), ("EM_SCORE", "EBIT", 0), ("EM_SCORE", "PT", 0),
    ("ESTABILIDADE", "LL", 0),
])
def test_sinal_de_seguranca_sem_campo_e_nan(sinal, campo, defasagem):
    """Segurança: o campo ausente dá NaN (seção 3.4)."""
    s = calcular(empresa(), empresa(**{campo: {defasagem: NAN}}))
    np.testing.assert_array_equal(linha(s, sinal), [1.0, NAN])


# ---------------------------------------------------------------------------
# QMJ: payout (seção 3.3)
# ---------------------------------------------------------------------------


def test_diss_nao_emitiu_divida():
    """DISS passa com DB_t ≤ DB_{t−1} (seção 3.3): igual passa; maior não; sem DB_{t−1}, NaN."""
    s = calcular(empresa(DB={0: 450.0}), empresa(DB={0: 451.0}), empresa(DB={1: NAN}), empresa())
    np.testing.assert_array_equal(linha(s, "DISS"), [1.0, 0.0, NAN, 1.0])


def test_npop_payout_liquido():
    """
    NPOP passa com Σ_{t−4…t} LB > 0 e Σ_{t−4…t} LL − (PL_t − PL_{t−5}) > 0 (seção 3.3). Base: ΣLL = 350, PL_t − PL_{t−5}
    = 460 − 410 = 50, passa. ΣLB = 0 (LB = 5, −5, 0, 0, 0 em t…t−4) não passa; PL_t = 760 (350 − 350 = 0) não passa;
    PL_{t−5} = 100 (350 − 360 = −10) não passa; PL_{t−4} = 100 não muda nada (passa).
    """
    s = calcular(empresa(), empresa(LB={0: 5.0, 1: -5.0, 2: 0.0, 3: 0.0, 4: 0.0}), empresa(PL={0: 760.0}),
                 empresa(PL={5: 100.0}), empresa(PL={4: 100.0}))
    np.testing.assert_array_equal(linha(s, "NPOP"), [1.0, 0.0, 0.0, 0.0, 1.0])


@pytest.mark.parametrize("sinal, campo, defasagem", [
    ("EISS", "Q", 1), ("EISS", "Q", 0),
    ("NPOP", "LB", 4), ("NPOP", "LL", 4), ("NPOP", "PL", 5), ("NPOP", "PL", 0),
])
def test_sinal_de_payout_sem_campo_e_nan(sinal, campo, defasagem):
    """Payout: o campo ausente no exercício pedido dá NaN (seção 3.4)."""
    s = calcular(empresa(), empresa(**{campo: {defasagem: NAN}}))
    np.testing.assert_array_equal(linha(s, sinal), [1.0, NAN])


# ---------------------------------------------------------------------------
# Componentes, QMJ completo, avaliável e financeiras (seções 3.3 e 3.4)
# ---------------------------------------------------------------------------


def test_media_do_componente_estritamente_acima_de_meio():
    """
    Componente aprovado com a média dos seus sinais > ½ (seção 3.3): rentabilidade 3 de 6 (média 0,5) não; 4 de 6 sim;
    segurança 2 de 3 sim; payout 1 de 3 não; crescimento 3 de 5 sim e 2 de 5 não.
    """
    s = sinais_manuais(2, **componente("RENTABILIDADE", [1, 1, 1, 0, 0, 0], [1, 1, 1, 1, 0, 0]),
                       **componente("SEGURANCA", [1, 1, 0], [0, 1, 1]),
                       **componente("PAYOUT", [1, 0, 0], [0, 0, 1]),
                       **componente("CRESCIMENTO", [1, 1, 1, 0, 0], [0, 1, 0, 1, 0]))
    q = qualidade.avaliar(s, np.zeros(2, dtype=bool))
    np.testing.assert_allclose(q.score["RENTABILIDADE"], [[0.5, 4 / 6]])
    np.testing.assert_allclose(q.score["SEGURANCA"], [[2 / 3, 2 / 3]])
    np.testing.assert_allclose(q.score["PAYOUT"], [[1 / 3, 1 / 3]])
    np.testing.assert_allclose(q.score["CRESCIMENTO"], [[0.6, 0.4]])
    assert q.aprovada["RENTABILIDADE"].tolist() == [[False, True]]
    assert q.aprovada["SEGURANCA"].tolist() == [[True, True]]
    assert q.aprovada["PAYOUT"].tolist() == [[False, False]]
    assert q.aprovada["CRESCIMENTO"].tolist() == [[True, False]]
    for e in ("RENTABILIDADE", "SEGURANCA", "PAYOUT", "CRESCIMENTO"):
        assert q.avaliavel[e].tolist() == [[True, True]]


def test_qmj_e_a_media_das_quatro_medias():
    """
    QMJ completo = média simples das 4 médias de componente, aprovado com > ½ (seção 3.3):
    - (1, 1, 1, ⅓): média 0,833, aprovado, com o payout reprovado;
    - (1, 0, 0, 1): média exatamente 0,5, não aprovado — a média dos 17 sinais seria 9/17 = 0,53 e aprovaria.
    """
    s = sinais_manuais(2, **componente("PAYOUT", [1, 0, 0], [1, 1, 1]),
                       **componente("CRESCIMENTO", [1, 1, 1, 1, 1], [0, 0, 0, 0, 0]),
                       **componente("SEGURANCA", [1, 1, 1], [0, 0, 0]))
    q = qualidade.avaliar(s, np.zeros(2, dtype=bool))
    np.testing.assert_allclose(q.score["QMJ"], [[(3 + 1 / 3) / 4, 0.5]])
    assert q.avaliavel["QMJ"].tolist() == [[True, True]]
    assert q.aprovada["QMJ"].tolist() == [[True, False]]
    assert q.aprovada["PAYOUT"].tolist() == [[False, True]]


def test_qmj_com_um_componente_nao_avaliavel_nao_e_avaliavel():
    """
    O QMJ completo exige os 4 componentes avaliáveis (seção 3.4): um sinal NaN no payout tira o payout e o QMJ (score
    NaN, não aprovado), mas não a rentabilidade, o crescimento, a segurança nem o F-score.
    """
    s = sinais_manuais(2, NPOP=[1, NAN])
    q = qualidade.avaliar(s, np.zeros(2, dtype=bool))
    assert q.avaliavel["PAYOUT"].tolist() == [[True, False]]
    assert q.avaliavel["QMJ"].tolist() == [[True, False]]
    assert q.aprovada["QMJ"].tolist() == [[True, False]]
    assert np.isnan(q.score["QMJ"][0, 1]) and np.isnan(q.score["PAYOUT"][0, 1])
    for e in ("RENTABILIDADE", "CRESCIMENTO", "SEGURANCA", "FSCORE"):
        assert q.avaliavel[e].tolist() == [[True, True]], e
        assert q.aprovada[e].tolist() == [[True, True]], e


def test_avaliavel_e_por_estrategia():
    """
    Cada estratégia exige só os seus sinais (seção 3.4): um NaN num sinal do F-score (DTURN) não tira o QMJ; um NaN no
    crescimento (DROE) não tira o F-score nem a rentabilidade.
    """
    s = sinais_manuais(2, DTURN=[NAN, 1], DROE=[1, NAN])
    q = qualidade.avaliar(s, np.zeros(2, dtype=bool))
    assert q.avaliavel["FSCORE"].tolist() == [[False, True]]
    assert q.avaliavel["QMJ"].tolist() == [[True, False]]
    assert q.avaliavel["CRESCIMENTO"].tolist() == [[True, False]]
    assert q.avaliavel["RENTABILIDADE"].tolist() == [[True, True]]


def test_financeira_nunca_avaliavel_nem_aprovada():
    """Bancos e seguradoras (`financeira`) nunca são avaliáveis nem aprovados, com todos os sinais em 1 (seção 2)."""
    s = sinais_manuais(3)
    q = qualidade.avaliar(s, np.array([False, True, False]))
    for e in qualidade.ESTRATEGIAS:
        assert q.avaliavel[e].tolist() == [[True, False, True]], e
        assert q.aprovada[e].tolist() == [[True, False, True]], e
        assert np.isnan(q.score[e][0, 1]), e


def test_formas_e_tipos_de_avaliar():
    """`avaliar` devolve, por estratégia, [T, K]: avaliável e aprovada bool, score float; aprovada implica avaliável."""
    rng = np.random.default_rng(244)
    T, K = 5, 7
    s = {nome: np.where(rng.random((T, K)) < 0.1, NAN, (rng.random((T, K)) < 0.7).astype(float)) for nome in TODOS_SINAIS}
    q = qualidade.avaliar(s, rng.random(K) < 0.2)
    assert set(q.avaliavel) == set(q.score) == set(q.aprovada) == set(qualidade.ESTRATEGIAS)
    for e in qualidade.ESTRATEGIAS:
        assert q.avaliavel[e].shape == q.aprovada[e].shape == q.score[e].shape == (T, K)
        assert q.avaliavel[e].dtype == bool and q.aprovada[e].dtype == bool
        assert not (q.aprovada[e] & ~q.avaliavel[e]).any()
        assert np.isnan(q.score[e][~q.avaliavel[e]]).all()
        assert np.isfinite(q.score[e][q.avaliavel[e]]).all()


# ---------------------------------------------------------------------------
# Início de cada estratégia pela cobertura (seção 8.1)
# ---------------------------------------------------------------------------


def _cobertura(por_ano, K=100):
    """
    4 anos (2010–2013), K empresas não financeiras no universo em todo mês, com `por_ano[a]` delas avaliáveis em todo
    mês do ano; mais 1 coluna avaliável fora do universo (não conta).
    """
    periodos = [f"{a}-{m:02d}" for a in range(2010, 2014) for m in range(1, 13)]
    universo = np.zeros((48, K + 1), dtype=bool)
    universo[:, :K] = True
    avaliavel = np.zeros((48, K + 1), dtype=bool)
    avaliavel[:, K] = True
    for a, n in enumerate(por_ano):
        avaliavel[12 * a:12 * (a + 1), :n] = True
    return avaliavel, universo, periodos


def test_inicio_no_primeiro_ano_com_70_por_cento():
    """
    Início = janeiro do 1º ano com ≥ 70% das empresa-mês não financeiras do universo avaliáveis (seção 8.1): 50%, 69%
    (com a coluna fora do universo contada seriam 70/100), 70% e 90% dão 2012-01.
    """
    assert qualidade.inicio_por_cobertura(*_cobertura([50, 69, 70, 90])) == "2012-01"


def test_inicio_e_o_primeiro_ano_que_passa_mesmo_com_queda_depois():
    """O 1º ano que passa (seção 8.1): 75% em 2010 e 50% depois dão 2010-01."""
    assert qualidade.inicio_por_cobertura(*_cobertura([75, 50, 50, 50])) == "2010-01"


def test_inicio_none_sem_ano_com_cobertura():
    """Sem ano com ≥ 70%, None."""
    assert qualidade.inicio_por_cobertura(*_cobertura([10, 50, 69, 69])) is None


# ---------------------------------------------------------------------------
# DecisorAprovacao: a regra principal (seções 4.1 e 5)
# ---------------------------------------------------------------------------


def _estado(aprovada, preco=None, negociado=None, universo=None, n=10, seed=0, **kw):
    aprovada = np.asarray(aprovada, dtype=bool)
    T, K = aprovada.shape
    preco = np.full((T, K), 10.0) if preco is None else np.asarray(preco, dtype=float)
    d = dados(preco, preco_negociado=None if negociado is None else np.asarray(negociado, dtype=bool))
    uni = np.ones((T, K), dtype=bool) if universo is None else np.asarray(universo, dtype=bool)
    estado = tese.DecisorAprovacao(aprovada, **kw).iniciar(d, uni, n, np.random.default_rng(seed))
    return estado, d


def _carteira(K, abertas):
    """holdings e mes_compra com as posições abertas {índice: mês da 1ª compra}."""
    holdings = np.zeros(K)
    mes_compra = np.full(K, -1, dtype=int)
    for i, m in abertas.items():
        holdings[i], mes_compra[i] = 5.0, m
    return holdings, mes_compra


def test_reprovada_so_vende_depois_de_12_meses():
    """
    A posição que perde a aprovação vende por inteiro (motivo "quebrada") só com t − 1ª compra ≥ 12 (seção 5, a
    permanência padrão); antes fica, sem reforço. Comprada no mês 0: fica no 11, vende no 12; comprada no 5: fica no
    16, vende no 17.
    """
    T, K = 20, 2
    aprovada = np.zeros((T, K), dtype=bool)
    aprovada[0] = True
    estado, d = _estado(aprovada)
    holdings, mes_compra = _carteira(K, {0: 0, 1: 5})
    for t, esperado in ((11, []), (12, [(0, "quebrada")]), (16, [(0, "quebrada")]),
                        (17, [(0, "quebrada"), (1, "quebrada")])):
        dec = estado.rodada(t, holdings, mes_compra, d.preco[t])
        assert sorted((int(i), m) for i, m in dec.vender) == esperado, t
        assert dec.alvo == [] or not set(int(i) for i in dec.alvo) & {0, 1}, t


def test_permanencia_configuravel():
    """`permanencia` muda o prazo da venda (o padrão é `tese.PERMANENCIA_QUEBRADA_MESES`): com 3, vende no mês 3."""
    aprovada = np.zeros((6, 1), dtype=bool)
    estado, d = _estado(aprovada, permanencia=3)
    holdings, mes_compra = _carteira(1, {0: 0})
    assert estado.rodada(2, holdings, mes_compra, d.preco[2]).vender == []
    assert [(int(i), m) for i, m in estado.rodada(3, holdings, mes_compra, d.preco[3]).vender] == [(0, "quebrada")]


def test_aprovada_nao_vende_e_recebe_reforco():
    """Sem tese realizada (seção 5): a posição aprovada nunca é vendida, nem anos depois, e fica no alvo."""
    aprovada = np.ones((60, 2), dtype=bool)
    estado, d = _estado(aprovada)
    holdings, mes_compra = _carteira(2, {0: 0, 1: 10})
    for t in (12, 30, 59):
        dec = estado.rodada(t, holdings, mes_compra, d.preco[t])
        assert dec.vender == []
        assert sorted(int(i) for i in dec.alvo) == [0, 1]
        assert dec.fracao == 1.0
        assert dec.margens == {}


def test_so_compra_aprovada_no_universo_com_preco():
    """
    Candidata = aprovada no mês, no universo, com preço (seção 4.1): T0 é a única nova; T1 não aprovada, T2 fora do
    universo e T3 sem preço nunca entram, em nenhuma semente; T4, aberta e aprovada, fica.
    """
    aprovada = np.array([[True, False, True, True, True]])
    universo = np.array([[True, True, False, True, True]])
    preco = np.array([[10.0, 10.0, 10.0, 0.0, 10.0]])
    for seed in range(20):
        estado, d = _estado(aprovada, preco=preco, universo=universo, seed=seed)
        holdings, mes_compra = _carteira(5, {4: 0})
        dec = estado.rodada(0, holdings, mes_compra, d.preco[0])
        assert sorted(int(i) for i in dec.alvo) == [0, 4], seed


def test_nunca_passa_de_n_posicoes():
    """
    Novas até completar N posições, contando as abertas que ficam (seção 4.1): N = 5, 20 aprovadas, uma aberta aprovada
    e uma reprovada com menos de 12 meses (fica, sem reforço): entram 3 novas. Com 5 abertas que ficam, nenhuma nova.
    """
    T, K = 13, 20
    aprovada = np.ones((T, K), dtype=bool)
    aprovada[:, 1] = False
    for seed in range(10):
        estado, d = _estado(aprovada, n=5, seed=seed)
        holdings, mes_compra = _carteira(K, {0: 0, 1: 6})
        dec = estado.rodada(12, holdings, mes_compra, d.preco[12])
        alvo = [int(i) for i in dec.alvo]
        assert dec.vender == []
        assert len(alvo) == len(set(alvo)) == 4 and 0 in alvo and 1 not in alvo
        holdings, mes_compra = _carteira(K, {0: 0, 1: 6, 2: 0, 3: 0, 4: 0})
        dec = estado.rodada(12, holdings, mes_compra, d.preco[12])
        assert sorted(int(i) for i in dec.alvo) == [0, 2, 3, 4]


def test_posicao_sem_negocio_nao_recebe_reforco_e_conta_em_n():
    """
    A posição aberta sem negócio no mês não recebe caixa (seção 4.1), mas continua na carteira: com N = 2 e as duas
    abertas aprovadas (T0 sem negócio), o alvo é só T1 e nenhuma nova entra.
    """
    aprovada = np.ones((1, 6), dtype=bool)
    negociado = np.ones((1, 6), dtype=bool)
    negociado[0, 0] = False
    estado, d = _estado(aprovada, negociado=negociado, n=2)
    holdings, mes_compra = _carteira(6, {0: 0, 1: 0})
    assert [int(i) for i in estado.rodada(0, holdings, mes_compra, d.preco[0]).alvo] == [1]


def test_vendida_na_rodada_nao_volta_ao_alvo():
    """A posição vendida na rodada não entra no alvo da mesma rodada (seção 4.1), e a vaga dela vai para uma nova."""
    T, K = 13, 3
    aprovada = np.ones((T, K), dtype=bool)
    aprovada[12, 0] = False
    estado, d = _estado(aprovada, n=2)
    holdings, mes_compra = _carteira(K, {0: 0, 1: 0})
    dec = estado.rodada(12, holdings, mes_compra, d.preco[12])
    assert [(int(i), m) for i, m in dec.vender] == [(0, "quebrada")]
    assert sorted(int(i) for i in dec.alvo) == [1, 2]


def test_sorteio_reprodutivel_pela_semente():
    """
    As novas são sorteadas sem reposição (seção 4.1): a mesma semente dá o mesmo alvo; sementes diferentes dão sorteios
    diferentes e cobrem mais empresas que as N primeiras.
    """
    aprovada = np.ones((1, 40), dtype=bool)

    def alvo(seed):
        estado, d = _estado(aprovada, n=10, seed=seed)
        holdings, mes_compra = _carteira(40, {})
        a = [int(i) for i in estado.rodada(0, holdings, mes_compra, d.preco[0]).alvo]
        assert len(a) == len(set(a)) == 10
        return frozenset(a)

    assert alvo(7) == alvo(7)
    sorteios = {alvo(s) for s in range(20)}
    assert len(sorteios) > 1
    assert len(frozenset().union(*sorteios)) > 10


def test_motor_de_tese_com_aprovacao_vende_no_mes_12():
    """
    No motor (`simular_carteira_tese`, N = 1, aporte 100, P = 10): aprovada nos meses 0 e 1, reprovada depois — compra
    10 ações no mês 0, reforça 10 no 1, fica sem reforço do 2 ao 11 e vende no 12 (seção 5).
    """
    T = 14
    aprovada = np.zeros((T, 1), dtype=bool)
    aprovada[:2] = True
    preco = np.full((T, 1), 10.0)
    r = portfolio.simular_carteira_tese(dados(preco), np.ones((T, 1), dtype=bool), tese.DecisorAprovacao(aprovada),
                                        n=1, m=100.0, seed=0, guardar_holdings=True)
    assert r.historico["vendas_quebrada_periodo"].tolist() == [0] * 12 + [1, 0]
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 20.0})
    assert r.holdings_por_periodo["P11"] == pytest.approx({"T0": 20.0})
    assert [x["motivo"] for x in r.vendas] == ["quebrada"]


def test_motor_de_tese_com_aprovacao_em_painel_aleatorio():
    """
    Simulação curta com dados sintéticos (preço em passeio aleatório, provento, uma deslistagem, negócio faltando em
    alguns meses), várias sementes: toda posição aberta é de empresa aprovada e no universo no mês; todo reforço é de
    aprovada com negócio; a carteira nunca passa de N; toda venda "quebrada" é de reprovada com ≥ 12 meses.
    """
    T, K, N = 36, 12, 4
    base = painel_aleatorio(T=T, K=K, seed=11)
    rng = np.random.default_rng(244)
    aprovada = rng.random((T, K)) < 0.5
    universo = rng.random((T, K)) < 0.9
    negociado = rng.random((T, K)) < 0.9
    d = dados(base.preco, dividendo=base.dividendo_por_acao, presente=base.presente, preco_negociado=negociado)
    for seed in range(5):
        r = portfolio.simular_carteira_tese(d, universo, tese.DecisorAprovacao(aprovada), n=N, m=100.0, seed=seed,
                                            guardar_holdings=True)
        antes: dict = {}
        for t, p in enumerate(r.periodos):
            agora = r.holdings_por_periodo[p]
            assert len(agora) <= N, (seed, p)
            for tk, q in agora.items():
                i = int(tk[1:])
                if tk not in antes:
                    assert aprovada[t, i] and universo[t, i], (seed, p, tk)
                elif q > antes[tk] + 1e-9:
                    assert aprovada[t, i] and negociado[t, i], (seed, p, tk)
            antes = agora
        assert r.historico["compras_novas_periodo"].sum() > 0
        for v in r.vendas:
            if v["motivo"] == "quebrada":
                t, i = r.periodos.index(v["periodo"]), int(v["ticker"][1:])
                assert not aprovada[t, i] and t - r.periodos.index(v["compra"]) >= 12, v
            assert v["motivo"] in ("quebrada", "fim_de_serie", "perda_total"), v


# ---------------------------------------------------------------------------
# DecisorEspelhoPorSimulacao: a CX do J, por simulação (seção 8.2)
# ---------------------------------------------------------------------------


AGENDA_A = tese.Agenda(vendas=np.array([0, 0, 1, 0]), posicoes=np.array([1, 2, 2, 3]), fracao=np.ones(4))
AGENDA_B = tese.Agenda(vendas=np.array([0, 0, 2, 0]), posicoes=np.array([3, 3, 1, 1]), fracao=np.ones(4))


def _rodar_espelho(dec, seed, T=4, K=6, n=3):
    preco = np.full((T, K), 10.0)
    return portfolio.simular_carteira_tese(dados(preco), np.ones((T, K), dtype=bool), dec, n=n, m=100.0, seed=seed,
                                           guardar_holdings=True)


def test_espelho_por_simulacao_segue_a_agenda_da_semente():
    """
    A CX do J copia a agenda daquela simulação (seção 8.2): a semente 0 segue a agenda A (1, 2, 2, 3 posições; 1 venda
    no mês 2) e a 1 a agenda B (3, 3, 1, 1; 2 vendas no mês 2).
    """
    dec = tese.DecisorEspelhoPorSimulacao({0: AGENDA_A, 1: AGENDA_B})
    a, b = _rodar_espelho(dec, 0), _rodar_espelho(dec, 1)
    assert a.historico["n_ativos_carteira"].tolist() == [1, 2, 2, 3]
    assert b.historico["n_ativos_carteira"].tolist() == [3, 3, 1, 1]
    assert a.historico["vendas_regra_periodo"].tolist() == [0, 0, 1, 0]
    assert b.historico["vendas_regra_periodo"].tolist() == [0, 0, 2, 0]


def test_espelho_por_simulacao_e_o_espelho_da_agenda():
    """
    `iniciar_semente(..., seed)` é o `DecisorEspelho(agendas[seed])` (seção 8.2) com o fluxo de sorteio próprio da CX,
    `default_rng([seed, 1])` (V3 da nº245: não o da estratégia): com a mesma semente, a trajetória inteira (histórico,
    posições, vendas) é a mesma.
    """

    class _EspelhoFluxoProprio:
        def __init__(self, agenda, seed):
            self.agenda, self.seed = agenda, seed

        def iniciar(self, d, m, n, rng):
            return tese.DecisorEspelho(self.agenda).iniciar(d, m, n, np.random.default_rng([self.seed, 1]))

    agendas = {0: AGENDA_A, 1: AGENDA_B, 5: AGENDA_A}
    for seed in (0, 1, 5):
        r = _rodar_espelho(tese.DecisorEspelhoPorSimulacao(agendas), seed)
        ref = _rodar_espelho(_EspelhoFluxoProprio(agendas[seed], seed), seed)
        assert r.historico.equals(ref.historico), seed
        assert r.holdings_por_periodo == ref.holdings_por_periodo
        assert r.vendas == ref.vendas
    d = dados(np.full((4, 6), 10.0))
    m = np.ones((4, 6), dtype=bool)
    e1 = tese.DecisorEspelhoPorSimulacao(agendas).iniciar_semente(d, m, 3, np.random.default_rng(9), 1)
    e2 = tese.DecisorEspelho(AGENDA_B).iniciar(d, m, 3, np.random.default_rng([1, 1]))
    h, mc = np.zeros(6), np.full(6, -1, dtype=int)
    x, y = e1.rodada(0, h, mc, d.preco[0]), e2.rodada(0, h, mc, d.preco[0])
    assert (x.vender, sorted(x.alvo), x.fracao) == (y.vender, sorted(y.alvo), y.fracao)


def test_espelho_sem_agenda_da_semente_e_erro():
    """Sem a agenda da semente, `KeyError` (nunca uma agenda de outra simulação)."""
    dec = tese.DecisorEspelhoPorSimulacao({0: AGENDA_A})
    d = dados(np.full((4, 6), 10.0))
    with pytest.raises(KeyError):
        dec.iniciar_semente(d, np.ones((4, 6), dtype=bool), 3, np.random.default_rng(0), 1)
    with pytest.raises(KeyError):
        _rodar_espelho(dec, 2)


# ---------------------------------------------------------------------------
# Variantes (seções 8.1–8.3) e config.yaml (seção 9)
# ---------------------------------------------------------------------------


def _cfg_j(estrategias):
    return config.ConfigBacktest(
        estudo="J", n=10, aporte_anual=12000.0, seed_base=42, n_sims=500, periodo_inicio="2015-01",
        periodo_fim="2025-12",
        extra={"tipo": "qualidade", "estrategias": list(estrategias), "regras": ["principal", "nunca_vende"],
               "referencias_h": ["LR", "GORDON", "DCF"], "referencia_i": "com_confianca"})


def test_variantes_do_tipo_qualidade():
    """
    Por estratégia: a principal (motor de tese, Monte Carlo, família `qualidade`), a CX dela (espelho, família da CX) e
    a "nunca vende" (motor do A, família `nunca_vende`); no fim, o núcleo do H (venda no V_base) e o I principal, só no
    N padrão e fora das famílias (seção 8). A 1ª é a principal do QMJ.
    """
    ordem = ["QMJ", "FSCORE", "RENTABILIDADE", "CRESCIMENTO", "SEGURANCA", "PAYOUT"]
    vs = estudo.variantes_do_estudo(_cfg_j(ordem))
    esperado = [c for e in ordem for c in (e, "CX_" + e, e + "_NUNCA")] + ["H_LR", "H_GORDON", "H_DCF", "I_COM_CONFIANCA"]
    assert [v.chave for v in vs] == esperado
    assert vs[0].chave == "QMJ"
    por = {v.chave: v for v in vs}
    for e in ordem:
        p, cx, nunca = por[e], por["CX_" + e], por[e + "_NUNCA"]
        assert (p.mecanismo, p.deterministico, p.familia, p.espelho_de) == ("tese", False, "qualidade", None)
        assert (cx.mecanismo, cx.familia, cx.espelho_de) == ("tese", estudo.FAMILIA_REFERENCIA_CX, e)
        assert (nunca.mecanismo, nunca.deterministico, nunca.familia) == ("nunca_vende", False, "nunca_vende")
        assert not estudo.eh_referencia(p) and not estudo.eh_referencia(nunca) and estudo.eh_referencia(cx)
        assert not p.so_n_padrao and not nunca.so_n_padrao
    for c in ("H_LR", "H_GORDON", "H_DCF"):
        assert (por[c].familia, por[c].so_n_padrao, por[c].venda, por[c].mecanismo) == (
            estudo.FAMILIA_REFERENCIA_H, True, "base", "tese")
    i = por["I_COM_CONFIANCA"]
    assert (i.familia, i.so_n_padrao, i.venda, i.mecanismo) == ("referencia_i", True, "base", "tese")
    assert estudo.eh_referencia(i)


def test_config_yaml_do_estudo_j():
    """
    O `config.yaml` (seção 9): tipo `qualidade`, N = 10, semente 42, 500 simulações, fim em 2025-12, as 6 estratégias,
    as 2 regras, o início de cada estratégia em janeiro e a janela principal no maior dos 6 inícios (seção 8.1); a 1ª
    variante é a principal do QMJ.
    """
    import yaml

    with open(CONFIG_J, encoding="utf-8") as f:
        y = yaml.safe_load(f)
    assert y["tipo"] == "qualidade"
    assert (y["n"], y["seed_base"], y["n_sims"], str(y["periodo_fim"])) == (10, 42, 500, "2025-12")
    assert sorted(y["estrategias"]) == sorted(qualidade.ESTRATEGIAS)
    assert list(y["regras"]) == ["principal", "nunca_vende"]
    inicios = {k: str(v) for k, v in y["inicio_estrategia"].items()}
    assert set(inicios) == set(qualidade.ESTRATEGIAS)
    assert all(re.fullmatch(r"\d{4}-01", v) for v in inicios.values()), inicios
    assert str(y["periodo_inicio"]) == max(inicios.values())
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_J)
    assert estudo.variantes_do_estudo(cfg)[0].chave == "QMJ"
