"""
O Estudo S (poder do sinal) a partir do método congelado (`cases/S_poder_do_sinal/METODO.md`, nº287–nº288), escrito
sem ler a implementação: casos sintéticos pequenos, com o valor esperado calculado à mão no comentário ao lado de cada
asserção. Cada teste nomeia, no docstring, a regra que protege, e falharia sem ela.

O módulo novo (`engine.sinal`) é acessado de forma preguiçosa, para cada teste falhar por conta própria enquanto ele não
existe. O fim de série segue o motor (`portfolio.separar_saidas`, `portfolio.simular_carteira`): u = último mês com
preço, u + 1 = mês da saída; os tipos vêm de `engine.deslistagem` (RENOMEADO, OUTRA_CLASSE, DESLISTADO). A inferência é
a da nº192 (`engine.robustez`), com meses faltantes pela série modulada.

Os testes com dado real (`@pytest.mark.dados`) só conferem estrutura (formas, chaves, faixas), nunca valor de resultado.
"""
import importlib
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pytest
from scipy import stats

from engine import config, data_io, deslistagem, estudo, robustez, valuation
from sintetico import dados

RAIZ = Path(__file__).resolve().parents[2]
PASTA_S = RAIZ / "cases" / "S_poder_do_sinal"
NAN = np.nan
Z_PODER = NormalDist().inv_cdf(0.95) + NormalDist().inv_cdf(0.80)  # (z0,95 + z0,80)
A, B, C = deslistagem.RENOMEADO, deslistagem.OUTRA_CLASSE, deslistagem.DESLISTADO


class _Preguicoso:
    """`engine.sinal` importado só quando um teste o usa (o módulo pode ainda não existir)."""

    def __getattr__(self, nome):
        return getattr(importlib.import_module("engine.sinal"), nome)


sinal = _Preguicoso()


def _confere_colunas(G, esperado, pular=()):
    """Compara [T, K] coluna a coluna (NaN = NaN), sem olhar as células de `pular` ((t, k): o mês de entrada na vida)."""
    G = np.asarray(G, dtype=float)
    esperado = np.asarray(esperado, dtype=float)
    assert G.shape == esperado.shape
    for k in range(esperado.shape[1]):
        olhar = np.array([(t, k) not in pular for t in range(esperado.shape[0])])
        np.testing.assert_allclose(G[olhar, k], esperado[olhar, k], rtol=0, atol=1e-12, equal_nan=True,
                                   err_msg=f"coluna k={k}")


# ---------------------------------------------------------------------------
# Constantes e parâmetros (seções 3 e 9)
# ---------------------------------------------------------------------------


def test_constantes_do_metodo():
    """Seção 9: 5 grupos, mínimo de 25 empresas, horizontes 1/12/36, 10 financeiras, 200 sementes; seção 3: 15 sinais."""
    assert sinal.GRUPOS == 5
    assert sinal.MINIMO_EMPRESAS == 25
    assert tuple(sinal.HORIZONTES) == (1, 12, 36)
    assert sinal.MINIMO_FINANCEIRAS == 10
    assert sinal.SEMENTES_PLACEBO == 200
    assert tuple(sinal.SINAIS_QUANT) == tuple(valuation.METRICAS_COMPUTAVEIS)
    assert len(sinal.SINAIS_QUANT) == 8
    assert tuple(sinal.SINAIS_FUNDAMENTALISTAS) == ("H_LR", "H_GORDON", "H_DCF", "I_CONS", "I_BASE", "QMJ", "FSCORE")
    assert set(sinal.FAMILIAS) == {"fundamentalista", "quant"}
    assert tuple(sinal.FAMILIAS["fundamentalista"]) == tuple(sinal.SINAIS_FUNDAMENTALISTAS)
    assert tuple(sinal.FAMILIAS["quant"]) == tuple(sinal.SINAIS_QUANT)
    assert not set(sinal.SINAIS_QUANT) & set(sinal.SINAIS_FUNDAMENTALISTAS)


@pytest.mark.parametrize("h, esperado", [(1, 12), (12, 12), (36, 36), (24, 24)])
def test_defasagem_e_bloco_medio_maximo_de_12_e_h(h, esperado):
    """Seção 8: defasagem de Newey-West e bloco médio = máx(12, h)."""
    assert sinal.defasagem(h) == esperado


# ---------------------------------------------------------------------------
# Forma da margem: V/P (seção 3)
# ---------------------------------------------------------------------------


def test_razao_valor_preco_v_nao_positivo_no_fim_e_preco_invalido_nan():
    """
    Seção 3 (margem como V/P): V/P onde P > 0 e V finito; V ≤ 0 dá V/P ≤ 0; P ≤ 0, P NaN, V NaN ou V infinito → NaN.
    """
    valor = np.array([20.0, -5.0, 0.0, NAN, 10.0, 10.0, 10.0, np.inf])
    preco = np.array([10.0, 5.0, 5.0, 5.0, 0.0, -2.0, NAN, 5.0])
    # 20/10 = 2; −5/5 = −1; 0/5 = 0; o resto NaN
    np.testing.assert_allclose(sinal.razao_valor_preco(valor, preco), [2.0, -1.0, 0.0, NAN, NAN, NAN, NAN, NAN],
                               equal_nan=True)
    # [T, K]: elemento a elemento
    r = sinal.razao_valor_preco(np.array([[20.0, -5.0], [0.0, 8.0]]), np.array([[10.0, 5.0], [4.0, 0.0]]))
    np.testing.assert_allclose(r, [[2.0, -1.0], [0.0, NAN]], equal_nan=True)


def test_v_nao_positivo_vai_para_o_q1_e_nao_para_o_q5_como_iria_a_margem():
    """
    Seção 3: com V ≤ 0 a margem 1 − P/V passa de 1 e iria para o topo; V/P vai para o fim (como o numerador ≤ 0 da
    nº179). Onde V > 0, V/P e a margem têm a mesma ordem (mesmos quintis).
    """
    preco = np.full(5, 10.0)
    valor = np.array([-10.0, 5.0, 10.0, 15.0, 20.0])
    # V/P = [−1, 0,5, 1, 1,5, 2] → postos 1..5 → quintis 1..5; a margem seria [2, −1, 0, ⅓, ½] (o V < 0 no Q5)
    q = sinal.atribuir_quintis(sinal.razao_valor_preco(valor, preco))
    np.testing.assert_array_equal(q, [1, 2, 3, 4, 5])
    # V > 0: mesma ordem que a margem
    valor_pos = np.array([12.0, 5.0, 30.0, 11.0, 8.0, 50.0, 9.0, 14.0, 20.0, 7.0])
    preco_pos = np.array([10.0, 4.0, 10.0, 12.0, 8.0, 10.0, 3.0, 10.0, 25.0, 7.0])
    margem = 1.0 - preco_pos / valor_pos
    np.testing.assert_array_equal(sinal.atribuir_quintis(sinal.razao_valor_preco(valor_pos, preco_pos)),
                                  sinal.atribuir_quintis(margem))


# ---------------------------------------------------------------------------
# Quintis (seção 4)
# ---------------------------------------------------------------------------


def test_quintis_n_divisivel_por_5():
    """Seção 4: q = ⌈5 · posto ÷ n⌉, posto 1 = menor sinal; n = 10 → 2 por quintil; Q5 = os maiores."""
    s = np.array([0.3, 0.1, 0.4, 0.15, 0.5, 0.9, 0.2, 0.6, 0.55, 0.35])
    # postos por k: k0=4, k1=1, k2=6, k3=2, k4=7, k5=10, k6=3, k7=9, k8=8, k9=5 → q = ⌈posto/2⌉
    q = sinal.atribuir_quintis(s)
    assert np.issubdtype(np.asarray(q).dtype, np.integer)
    np.testing.assert_array_equal(q, [2, 1, 3, 1, 4, 5, 2, 5, 4, 3])
    # n = 25, sinal decrescente em k: o k = 0 (maior sinal) no Q5; 5 por quintil
    q25 = sinal.atribuir_quintis(np.arange(25, dtype=float)[::-1])
    np.testing.assert_array_equal(q25, np.repeat([5, 4, 3, 2, 1], 5))


def test_quintis_n_nao_divisivel_por_5():
    """Seção 4: n = 7 e n = 12 pelo ⌈5 · posto ÷ n⌉."""
    # n = 7: postos k0=7, k1=1, k2=6, k3=2, k4=5, k5=3, k6=4; ⌈5r/7⌉: r1→1, r2→2, r3→3, r4→3, r5→4, r6→5, r7→5
    np.testing.assert_array_equal(sinal.atribuir_quintis(np.array([7.0, 1, 6, 2, 5, 3, 4])), [5, 1, 5, 2, 4, 3, 3])
    # n = 12, postos 1..12: ⌈5r/12⌉ = 1,1,2,2,3,3,3,4,4,5,5,5 (contagens 2, 2, 3, 2, 3)
    np.testing.assert_array_equal(sinal.atribuir_quintis(np.arange(12, dtype=float)),
                                  [1, 1, 2, 2, 3, 3, 3, 4, 4, 5, 5, 5])


def test_quintis_conferidos_contra_a_conta_inteira_para_todo_n():
    """Seção 4: para n de 5 a 80 sem empates, o quintil é a conta exata ⌈5r/n⌉ (sem erro de arredondamento)."""
    for n in range(5, 81):
        r = np.arange(1, n + 1)
        esperado = -(-5 * r // n)  # teto inteiro
        np.testing.assert_array_equal(sinal.atribuir_quintis(r.astype(float) * 0.37 - 3.0), esperado,
                                      err_msg=f"n={n}")


def test_quintis_empates_ficam_no_mesmo_quintil_pelo_posto_medio():
    """
    Seção 4 (posto médio nos empates): os postos 2 e 3 empatados valem 2,5 → ⌈5·2,5/10⌉ = 2 para os dois (com o posto
    ordinal, o primeiro iria para o Q1). Todos iguais: posto 5,5 → ⌈2,75⌉ = 3 para todos.
    """
    s = np.array([1.0, 2.0, 2.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    # postos [1, 2,5, 2,5, 4, 5, ..., 10] → [1, 2, 2, 2, 3, 3, 4, 4, 5, 5]
    np.testing.assert_array_equal(sinal.atribuir_quintis(s), [1, 2, 2, 2, 3, 3, 4, 4, 5, 5])
    np.testing.assert_array_equal(sinal.atribuir_quintis(np.full(10, 0.7)), np.full(10, 3))
    # empate no topo, postos 9 e 10 → 9,5 → ⌈4,75⌉ = 5 para os dois
    s2 = np.array([1.0, 2, 3, 4, 5, 6, 7, 8, 9, 9])
    np.testing.assert_array_equal(sinal.atribuir_quintis(s2), [1, 1, 2, 2, 3, 3, 4, 4, 5, 5])


def test_quintis_empate_grande_deixa_quintil_vazio_e_o_retorno_dele_e_nan():
    """
    Seção 4 (sinal discreto, como a fração do F-score): 6 empresas com 0 (posto médio 3,5 → ⌈1,75⌉ = 2) e 4 com 1
    (posto médio 8,5 → ⌈4,25⌉ = 5); Q1, Q3 e Q4 ficam vazios, e o retorno de quintil vazio é NaN, não 0.
    """
    s = np.array([0.0] * 6 + [1.0] * 4)
    np.testing.assert_array_equal(sinal.atribuir_quintis(s), [2] * 6 + [5] * 4)
    q = np.vstack([sinal.atribuir_quintis(s), np.zeros(10, dtype=int)])
    G = np.zeros((2, 10))
    G[1] = [0.01] * 6 + [0.05] * 4
    rq = sinal.retornos_quintis(q, G)
    # Q2 = 0,01; Q5 = 0,05; universo = (6·0,01 + 4·0,05)/10 = 0,026
    np.testing.assert_allclose(rq[0], [NAN, 0.01, NAN, NAN, 0.05, 0.026], atol=1e-12, equal_nan=True)


def test_quintis_nan_fica_fora_e_n_conta_so_os_finitos():
    """Seção 4: NaN → 0 e n = número de sinais finitos; tudo NaN → tudo 0; o parâmetro `grupos`."""
    s = np.array([NAN, 0.5, NAN, 0.1, 0.3, 0.2, 0.4])
    # n = 5: postos 0,1→1, 0,2→2, 0,3→3, 0,4→4, 0,5→5 → q = posto
    np.testing.assert_array_equal(sinal.atribuir_quintis(s), [0, 5, 0, 1, 3, 2, 4])
    np.testing.assert_array_equal(sinal.atribuir_quintis(np.full(6, NAN)), np.zeros(6, dtype=int))
    # 3 grupos, n = 6: ⌈3r/6⌉ = ⌈r/2⌉
    np.testing.assert_array_equal(sinal.atribuir_quintis(np.arange(6.0), grupos=3), [1, 1, 2, 2, 3, 3])


def test_quintis_painel_minimo_de_25_e_elegibilidade():
    """
    Seção 2: o mês entra com pelo menos 25 empresas com o sinal (24 → fora, tudo 0); a empresa fora do universo não
    entra e não muda o posto das outras.
    """
    T, K = 4, 30
    s = np.tile(np.arange(K, dtype=float), (T, 1))  # sinal = k
    eleg = np.ones((T, K), dtype=bool)
    eleg[0, 25:] = False  # t=0: 25 elegíveis (as 5 de fora têm os maiores sinais)
    eleg[1, 24:] = False  # t=1: 24 elegíveis → fora
    s[2, :6] = NAN  # t=2: 24 com sinal → fora
    s[3, :5] = NAN  # t=3: 25 com sinal → dentro
    q = sinal.quintis_painel(s, eleg)
    assert np.asarray(q).shape == (T, K)
    # t=0: k 0..24 com postos 1..25 → ⌈r/5⌉; k 25..29 (fora do universo) → 0
    np.testing.assert_array_equal(q[0], np.r_[np.repeat([1, 2, 3, 4, 5], 5), np.zeros(5, dtype=int)])
    np.testing.assert_array_equal(q[1], np.zeros(K, dtype=int))
    np.testing.assert_array_equal(q[2], np.zeros(K, dtype=int))
    # t=3: k 5..29 com postos 1..25
    np.testing.assert_array_equal(q[3], np.r_[np.zeros(5, dtype=int), np.repeat([1, 2, 3, 4, 5], 5)])
    # o `minimo` é parâmetro: com 24, o t=1 entra (k 0..23, ⌈5r/24⌉: contagens 4, 5, 5, 5, 5)
    q24 = sinal.quintis_painel(s, eleg, minimo=24)
    np.testing.assert_array_equal(q24[1], np.r_[[1] * 4, [2] * 5, [3] * 5, [4] * 5, [5] * 5, [0] * 6])
    np.testing.assert_array_equal(q24[1], np.where(eleg[1], sinal.atribuir_quintis(np.where(eleg[1], s[1], NAN)), 0))


# ---------------------------------------------------------------------------
# Retorno da posição e fim de série (seção 5)
# ---------------------------------------------------------------------------


CDI = np.array([0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07])  # um CDI diferente por mês, para ver qual mês entra


def _painel_saidas(com_tipo=True):
    """
    T = 7, K = 9 (t = 0..6):
    k0 vivo: 10, 11, 12,1, 12,1, 6,05, 6,05, 12,1;
    k1 vivo com fator de continuidade: 10, 10, 5, 6, 6, 6, 6, fator 2 em t=2 e 0,9 em t=3;
    k2 (c): 10, 12, 9 (t 0..2), sai em t=3;
    k3 (b): 10, 10, 11, 11 (t 0..3), sai em t=4;
    k4 (a) → k5: 20, 22, 24,2 (t 0..2), sai em t=3; k5 cotado em t=3 e t=4 (50, 55) e sai como (c) em t=5;
    k6 (a) → k7: 10, 10, 10 (t 0..2), sai em t=3; k7 só cotado em t=5 e t=6 (30, 33) → vira (b);
    k8 (a) sem sucessor (−1): 10 de t=0 a t=4, sai em t=5 → vira (b).
    """
    T, K = 7, 9
    preco = np.zeros((T, K))
    presente = np.zeros((T, K), dtype=bool)
    fator = np.ones((T, K))

    def vida(k, inicio, precos):
        preco[inicio:inicio + len(precos), k] = precos
        presente[inicio:inicio + len(precos), k] = True

    vida(0, 0, [10, 11, 12.1, 12.1, 6.05, 6.05, 12.1])
    vida(1, 0, [10, 10, 5, 6, 6, 6, 6])
    fator[2, 1], fator[3, 1] = 2.0, 0.9
    vida(2, 0, [10, 12, 9])
    vida(3, 0, [10, 10, 11, 11])
    vida(4, 0, [20, 22, 24.2])
    vida(5, 3, [50, 55])
    vida(6, 0, [10, 10, 10])
    vida(7, 5, [30, 33])
    vida(8, 0, [10, 10, 10, 10, 10])
    if not com_tipo:
        return dados(preco, presente=presente, fator=fator)
    tipo = np.array(["", "", C, B, A, C, A, "", A], dtype=object)
    sucessor = np.array([-1, -1, -1, -1, 5, -1, 7, -1, -1])
    return dados(preco, presente=presente, fator=fator, tipo_saida=tipo, sucessor=sucessor)


# o mês de entrada na vida (sem posição possível no fim do mês anterior) não é conferido
ENTRADAS = {(3, 5), (5, 7)}
#                 k0     k1    k2     k3    k4    k5    k6    k7    k8
G_ULTIMO_PRECO = [[NAN,  NAN,  NAN,   NAN,  NAN,  NAN,  NAN,  NAN,  NAN],   # t=0
                  [0.1,  0.0,  0.2,   0.0,  0.1,  NAN,  0.0,  NAN,  0.0],   # t=1
                  [0.1,  0.0, -0.25,  0.1,  0.1,  NAN,  0.0,  NAN,  0.0],   # t=2: k1 2·5/10 − 1 = 0
                  [0.0,  0.08, 0.0,   0.0,  0.0,  NAN,  0.0,  NAN,  0.0],   # t=3: saída de k2 (c), k4 (a), k6 (a→b)
                  [-0.5, 0.0,  0.05,  0.0,  0.1,  0.1,  0.05, NAN,  0.0],   # t=4: saída de k3 (b); k4 segue k5
                  [0.0,  0.0,  0.06,  0.06, 0.0,  0.0,  0.06, NAN,  0.0],   # t=5: saída de k5 (c) e k8 (a→b)
                  [1.0,  0.0,  0.07,  0.07, 0.07, 0.07, 0.07, 0.1,  0.07]]  # t=6


def test_retorno_posicao_vivo_com_fator_de_continuidade_e_saidas_ao_ultimo_preco():
    """
    Seção 5: vivo = fator[t]·P[t]/P[t−1] − 1; (b) e (c) saem ao último preço (0 no mês da saída, CDI do mês nos
    seguintes); (a) com o sucessor cotado no mês da saída: 0 e depois o retorno do sucessor (que também sai como (c):
    0 e CDI); (a) sem o sucessor cotado ou sem sucessor vira (b). G[0] = NaN; antes da vida, NaN.
    """
    G = sinal.retorno_posicao(_painel_saidas(), CDI)
    # k1: t=3 → 0,9·6/5 − 1 = 0,08; k2: 1,2 − 1, 9/12 − 1 = −0,25, saída 0, CDI 0,05/0,06/0,07
    _confere_colunas(G, G_ULTIMO_PRECO, pular=ENTRADAS)


def test_retorno_posicao_perda_total_so_na_c():
    """
    Seção 5 (sensibilidade): com perda total, a (c) dá −100% no mês da saída e 0 depois — inclusive o sucessor (c) que
    a (a) encadeia; a (b) e a (a) que vira (b) continuam ao último preço.
    """
    G = sinal.retorno_posicao(_painel_saidas(), CDI, perda_total=True)
    esperado = np.array(G_ULTIMO_PRECO, dtype=float)
    esperado[3:, 2] = [-1.0, 0.0, 0.0, 0.0]  # k2 (c)
    esperado[5:, 5] = [-1.0, 0.0]  # k5 (c)
    esperado[5:, 4] = [-1.0, 0.0]  # k4 segue k5
    _confere_colunas(G, esperado, pular=ENTRADAS)


def test_retorno_posicao_sem_tipo_de_saida_toda_saida_e_c():
    """Seção 5 / motor: `tipo_saida` None = toda saída é (c): ao último preço no principal, −100% com perda total."""
    d = _painel_saidas(com_tipo=False)
    G = sinal.retorno_posicao(d, CDI)
    esperado = np.array(G_ULTIMO_PRECO, dtype=float)
    esperado[3:, 4] = [0.0, 0.05, 0.06, 0.07]  # k4 não migra: sai ao último preço em t=3
    _confere_colunas(G, esperado, pular=ENTRADAS)

    Gp = sinal.retorno_posicao(d, CDI, perda_total=True)
    ep = np.array(G_ULTIMO_PRECO, dtype=float)
    ep[3:, 2] = [-1.0, 0.0, 0.0, 0.0]  # k2
    ep[4:, 3] = [-1.0, 0.0, 0.0]  # k3 sai em t=4
    ep[3:, 4] = [-1.0, 0.0, 0.0, 0.0]  # k4 sai em t=3
    ep[5:, 5] = [-1.0, 0.0]  # k5 sai em t=5
    ep[3:, 6] = [-1.0, 0.0, 0.0, 0.0]  # k6 sai em t=3
    ep[5:, 8] = [-1.0, 0.0]  # k8 sai em t=5
    _confere_colunas(Gp, ep, pular=ENTRADAS)


def test_retorno_posicao_cadeia_de_sucessao_em_dois_niveis():
    """
    Seção 5 (a): k0 → k1 → k2, cada um cotado no mês da saída do anterior: 0 no mês da troca e o retorno do sucessor
    depois, encadeado.
    """
    T, K = 6, 3
    preco = np.zeros((T, K))
    presente = np.zeros((T, K), dtype=bool)
    preco[0:2, 0], presente[0:2, 0] = [10, 11], True  # sai em t=2
    preco[2:4, 1], presente[2:4, 1] = [20, 24], True  # sai em t=4
    preco[4:6, 2], presente[4:6, 2] = [5, 6], True
    d = dados(preco, presente=presente, tipo_saida=np.array([A, A, ""], dtype=object), sucessor=np.array([1, 2, -1]))
    G = sinal.retorno_posicao(d, np.full(T, 0.01))
    esperado = [[NAN, NAN, NAN],
                [0.1, NAN, NAN],  # 11/10 − 1
                [0.0, NAN, NAN],  # k0 migra para k1 (entrada de k1 não conferida)
                [0.2, 0.2, NAN],  # 24/20 − 1
                [0.0, 0.0, NAN],  # k1 migra para k2 (entrada de k2 não conferida)
                [0.2, 0.2, 0.2]]  # 6/5 − 1
    _confere_colunas(G, esperado, pular={(2, 1), (4, 2)})


# ---------------------------------------------------------------------------
# Horizonte composto (seção 4: IC de 1, 12 e 36 meses)
# ---------------------------------------------------------------------------


def test_retorno_horizonte_composto_nan_no_fim_e_no_buraco():
    """R[t] = Π_{s=t+1}^{t+h}(1 + G[s]) − 1; NaN se t + h > T − 1 ou se algum G do trecho é NaN."""
    G = np.array([[NAN, NAN, NAN],
                  [0.1, 0.2, 0.1],
                  [0.1, -0.25, NAN],
                  [0.0, -1.0, 0.1],
                  [-0.5, 0.0, 0.1],
                  [1.0, 0.0, 0.1]])
    R1 = sinal.retorno_horizonte(G, 1)
    esperado1 = np.vstack([G[1:], np.full((1, 3), NAN)])  # R[t] = G[t+1]; R[5] = NaN
    np.testing.assert_allclose(R1, esperado1, atol=1e-12, equal_nan=True)
    R3 = sinal.retorno_horizonte(G, 3)
    esperado3 = [[0.21, -1.0, NAN],  # 1,1·1,1·1 − 1; 1,2·0,75·0 − 1; buraco em t=2
                 [-0.45, -1.0, NAN],  # 1,1·1·0,5 − 1; 0,75·0·1 − 1
                 [0.0, -1.0, 0.331],  # 1·0,5·2 − 1; 0·1·1 − 1; 1,1³ − 1
                 [NAN, NAN, NAN], [NAN, NAN, NAN], [NAN, NAN, NAN]]
    np.testing.assert_allclose(R3, esperado3, atol=1e-12, equal_nan=True)


def test_retorno_horizonte_com_perda_total_da_menos_100():
    """Seções 4 e 5: o horizonte que atravessa a (c) com perda total dá −100%; ao último preço, o CDI entra depois."""
    d = _painel_saidas()
    Rp = sinal.retorno_horizonte(sinal.retorno_posicao(d, CDI, perda_total=True), 3)
    np.testing.assert_allclose(Rp[:3, 2], [-1.0, -1.0, -1.0], atol=1e-12)  # k2 sai em t=3
    R = sinal.retorno_horizonte(sinal.retorno_posicao(d, CDI), 3)
    # k2: 1,2·0,75·1 − 1 = −0,1; 0,75·1·1,05 − 1 = −0,2125; 1·1,05·1,06 − 1 = 0,113; 1,05·1,06·1,07 − 1 = 0,19091
    np.testing.assert_allclose(R[:4, 2], [-0.1, -0.2125, 0.113, 0.19091], atol=1e-12)
    assert np.isnan(R[4:, 2]).all()


# ---------------------------------------------------------------------------
# Retorno dos quintis, alinhamento, universo do sinal, pesos (seção 4)
# ---------------------------------------------------------------------------


def _caso_quintis():
    """K = 11: k0..k9 em pares nos quintis 1..5 em t=0; k10 sem quintil (com retorno enorme); t=1 sem quintil."""
    q = np.zeros((3, 11), dtype=int)
    q[0, :10] = [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    q[2, :10] = [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    G = np.full((3, 11), 0.9)  # G[0] e G[2] nunca entram na linha 0
    G[1] = [0.01, 0.03, 0.02, 0.04, -0.01, 0.05, 0.10, 0.00, 0.20, 0.30, 5.0]
    return q, G


def test_retornos_quintis_peso_igual_e_universo_do_sinal():
    """
    Seção 4: a linha t é o retorno em t + 1 de cada quintil formado em t (peso igual); a última coluna é o universo do
    sinal (as empresas com quintil > 0 em t); NaN no mês sem quintil e na última linha.
    """
    q, G = _caso_quintis()
    rq = sinal.retornos_quintis(q, G)
    assert np.asarray(rq).shape == (3, 6)
    # Q1 = (0,01 + 0,03)/2; Q2 = (0,02 + 0,04)/2; Q3 = (−0,01 + 0,05)/2; Q4 = (0,10 + 0)/2; Q5 = (0,2 + 0,3)/2;
    # universo = 0,74/10 (o k10, sem quintil, fica fora)
    np.testing.assert_allclose(rq[0], [0.02, 0.03, 0.02, 0.05, 0.25, 0.074], atol=1e-12)
    assert np.isnan(rq[1]).all()  # sem quintil em t=1
    assert np.isnan(rq[2]).all()  # última linha


def test_retornos_quintis_pesos_por_valor():
    """
    Seção 4 (robustez): pesos proporcionais a pesos[t]; empresa sem peso finito > 0 fica fora; o universo com os
    mesmos pesos.
    """
    q, G = _caso_quintis()
    pesos = np.ones((3, 11))
    pesos[0] = [1, 3, NAN, 2, 1, 1, 0, 4, 1, 1, 100]
    rq = sinal.retornos_quintis(q, G, pesos=pesos)
    # Q1 = (1·0,01 + 3·0,03)/4 = 0,025; Q2 = só k3 = 0,04 (k2 sem peso); Q3 = 0,02; Q4 = só k7 = 0 (k6 com peso 0);
    # Q5 = 0,25; universo = (0,01 + 0,09 + 0,08 − 0,01 + 0,05 + 0 + 0,2 + 0,3)/14 = 0,72/14
    np.testing.assert_allclose(rq[0], [0.025, 0.04, 0.02, 0.0, 0.25, 0.72 / 14], atol=1e-12)
    assert np.isnan(rq[1]).all() and np.isnan(rq[2]).all()


def test_alinhamento_sinal_igual_ao_retorno_do_proprio_mes_nao_gera_spread():
    """
    Seção 4: o sinal de t pega o retorno de t + 1, nunca o de t. Sinal = o retorno do próprio mês t (0,01·k nos meses
    ímpares); em t + 1 todas as empresas rendem 0,03: o Q5 − Q1 é 0 (com o retorno de t seria 0,085 − 0,005 = 0,08).
    """
    T, K = 8, 10
    G = np.full((T, K), 0.03)
    G[1::2] = 0.01 * np.arange(K)
    s = np.full((T, K), NAN)
    s[1::2] = G[1::2]
    q = sinal.quintis_painel(s, np.ones((T, K), dtype=bool), minimo=5)
    rq = sinal.retornos_quintis(q, G)
    for t in (1, 3, 5):
        np.testing.assert_allclose(rq[t], np.full(6, 0.03), atol=1e-12, err_msg=f"t={t}")
        assert rq[t, 4] - rq[t, 0] == pytest.approx(0.0, abs=1e-12)
    assert np.isnan(rq[0::2]).all()  # meses sem quintil
    assert np.isnan(rq[7]).all()  # última linha


def test_alinhamento_reversao_spread_negativo_e_ic_menos_1():
    """
    Seção 4: o retorno se inverte a cada mês (0,01·k nos ímpares, 0,01·(9 − k) nos pares) e o sinal é o retorno do
    próprio mês: em t + 1 o Q5 rende 0,005 e o Q1 0,085 (Q5 − Q1 = −0,08) e o IC de 1 mês é −1. Com o retorno de t,
    os dois sairiam positivos.
    """
    T, K = 6, 10
    k = np.arange(K)
    G = np.array([0.01 * k if t % 2 else 0.01 * (9 - k) for t in range(T)], dtype=float)
    q = sinal.quintis_painel(G, np.ones((T, K), dtype=bool), minimo=10)
    rq = sinal.retornos_quintis(q, G)
    for t in range(T - 1):
        np.testing.assert_allclose(rq[t], [0.085, 0.065, 0.045, 0.025, 0.005, 0.045], atol=1e-12, err_msg=f"t={t}")
    ic = sinal.ic_mensal(G, sinal.retorno_horizonte(G, 1), q)
    np.testing.assert_allclose(ic, [-1.0] * (T - 1) + [NAN], atol=1e-12, equal_nan=True)


# ---------------------------------------------------------------------------
# Giro (seção 4)
# ---------------------------------------------------------------------------


def test_giro_carteira_parada_zero_troca_total_um_e_drift():
    """
    Seção 4: giro = ½ Σ |w_t − w̃|, com w̃ os pesos da formação anterior depois do retorno de t (renormalizados).
    Carteira parada com o mesmo retorno no quintil = 0; troca total = 1; NaN na 1ª formação e sem quintil.
    """
    T, K = 4, 10
    q = np.zeros((T, K), dtype=int)
    q[0] = [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    q[1] = q[0]
    q[2] = [1, 1, 2, 2, 3, 3, 5, 5, 4, 4]  # Q4 e Q5 trocam de empresas inteiras
    G = np.zeros((T, K))
    G[1] = [0.1, 0.1, 0.2, 0.2, 0.0, 0.0, -0.1, -0.1, 0.3, 0.3]  # mesmo retorno dentro de cada quintil
    G[2] = [0.5, -0.5, 0.1, 0.1, 0.2, 0.2, 0.0, 0.0, 0.0, 0.0]
    g = sinal.giro_quintis(q, G)
    assert np.asarray(g).shape == (T, 5)
    assert np.isnan(g[0]).all()  # 1ª formação
    np.testing.assert_allclose(g[1], np.zeros(5), atol=1e-12)  # parada
    # Q1: w̃ = (0,5·1,5, 0,5·0,5)/1 = (0,75, 0,25) → ½(0,25 + 0,25) = 0,25; Q4 e Q5: troca total → 1
    np.testing.assert_allclose(g[2], [0.25, 0.0, 0.0, 1.0, 1.0], atol=1e-12)
    assert np.isnan(g[3]).all()  # t=3 sem quintil


def test_giro_por_valor_carteira_parada_com_drift_zero():
    """
    Seção 4 (robustez): com pesos = valor de mercado, a carteira parada cujo peso acompanha o retorno não gira (0); com
    peso igual, o rebalanceamento gira: Q1 com retornos 100% e 0% → w̃ = (⅔, ⅓) → ½(⅙ + ⅙) = ⅙.
    """
    T, K = 2, 10
    q = np.tile([1, 1, 2, 2, 3, 3, 4, 4, 5, 5], (T, 1))
    G = np.zeros((T, K))
    G[1, :4] = [1.0, 0.0, 0.5, 0.5]
    pesos = np.ones((T, K))
    pesos[0, 1] = 3.0
    pesos[1] = pesos[0] * (1.0 + G[1])  # o valor de mercado acompanha o retorno
    np.testing.assert_allclose(sinal.giro_quintis(q, G, pesos=pesos)[1], np.zeros(5), atol=1e-12)
    np.testing.assert_allclose(sinal.giro_quintis(q, G)[1], [1 / 6, 0, 0, 0, 0], atol=1e-12)


# ---------------------------------------------------------------------------
# Spearman e IC (seção 4)
# ---------------------------------------------------------------------------


def test_spearman_com_empates_igual_ao_scipy_e_casos_nan():
    """Seção 4: Spearman = Pearson dos postos médios; pares não finitos fora; NaN com < 3 pares ou variância zero."""
    x = np.array([1.0, 2, 2, 3, 5, 5, 5, 8])
    y = np.array([3.0, 1, 4, 1, 5, 9, 2, 6])
    assert sinal.spearman(x, y) == pytest.approx(stats.spearmanr(x, y)[0], abs=1e-12)
    x2, y2 = np.r_[x, NAN, 4.0], np.r_[y, 7.0, NAN]
    assert sinal.spearman(x2, y2) == pytest.approx(stats.spearmanr(x, y)[0], abs=1e-12)
    assert sinal.spearman([1.0, 2.0, 3.0, 4.0], [10.0, 20.0, 25.0, 100.0]) == pytest.approx(1.0)
    assert sinal.spearman([1.0, 2.0, 3.0, 4.0], [4.0, 3.0, 2.0, -9.0]) == pytest.approx(-1.0)
    assert np.isnan(sinal.spearman([1.0, 2.0, NAN], [1.0, 2.0, 3.0]))  # 2 pares
    assert np.isnan(sinal.spearman([1.0, 2.0, 3.0, 4.0], [5.0, 5.0, 5.0, 5.0]))  # variância zero


def test_ic_mensal_postos_1_e_menos_1_so_com_quintil_e_r_finito():
    """
    Seção 4: em cada t, Spearman entre o sinal e R nas empresas com quintil > 0 e R finito; NaN sem quintil. A empresa
    fora do universo (k12, com R fora de ordem) não entra.
    """
    T, K = 5, 13
    s = np.tile(np.arange(K, dtype=float), (T, 1))
    eleg = np.ones((T, K), dtype=bool)
    eleg[:, 12] = False
    eleg[3] = False  # t=3 sem quintil
    rng = np.random.default_rng(11)
    s[4] = rng.normal(size=K)
    q = sinal.quintis_painel(s, eleg, minimo=5)
    k = np.arange(K, dtype=float)
    R = np.zeros((T, K))
    R[0] = 0.01 * k
    R[0, 12] = -100.0  # fora do universo: com ele, o IC de t=0 não seria 1
    R[1] = -(k ** 2)
    R[2] = 0.01 * k
    R[2, ::2] = NAN  # sobram os ímpares, em ordem
    R[3] = 0.01 * k
    R[4] = rng.normal(size=K)
    ic = sinal.ic_mensal(s, R, q)
    assert np.asarray(ic).shape == (T,)
    np.testing.assert_allclose(ic[:4], [1.0, -1.0, 1.0, NAN], atol=1e-12, equal_nan=True)
    dentro = q[4] > 0
    assert ic[4] == pytest.approx(stats.spearmanr(s[4, dentro], R[4, dentro])[0], abs=1e-12)


# ---------------------------------------------------------------------------
# Inferência com meses faltantes (seção 8)
# ---------------------------------------------------------------------------


def test_hac_faltante_sem_faltante_igual_a_robustez():
    """Seção 8: sem mês faltante, o erro HAC da série modulada é o `robustez.erro_padrao_hac` (série e matriz)."""
    rng = np.random.default_rng(1)
    x = rng.normal(0.01, 0.05, size=60)
    for L in (0, 1, 12):
        assert float(sinal.erro_padrao_hac_faltante(x, L)) == pytest.approx(float(robustez.erro_padrao_hac(x, L)),
                                                                            rel=1e-12)
    X = rng.normal(size=(7, 60))
    np.testing.assert_allclose(sinal.erro_padrao_hac_faltante(X, 12), robustez.erro_padrao_hac(X, 12), rtol=1e-12)


def test_hac_faltante_serie_modulada_a_mao():
    """
    Seção 8: x = [1, NaN, 2, 4, 5], 1 defasagem. Média dos presentes 3; desvios [−2, 0, −1, 1, 2] (0 no faltante);
    n = 4; γ0 = 10/4 = 2,5; γ1 = (0 + 0 − 1 + 2)/4 = 0,25; Bartlett 1 − 1/2 = 0,5 → lrv = 2,5 + 2·0,5·0,25 = 2,75;
    ep = √(2,75/4). A série compactada daria √(3,25/4) (o par 1–2 não é vizinho). Sem defasagem, igual à compactada.
    """
    x = np.array([1.0, NAN, 2.0, 4.0, 5.0])
    assert float(sinal.erro_padrao_hac_faltante(x, 1)) == pytest.approx(np.sqrt(2.75 / 4), rel=1e-12)
    assert float(sinal.erro_padrao_hac_faltante(x, 0)) == pytest.approx(
        float(robustez.erro_padrao_hac(np.array([1.0, 2.0, 4.0, 5.0]), 0)), rel=1e-12)
    # matriz: cada linha como a série sozinha
    X = np.array([[1.0, NAN, 2.0, 4.0, 5.0], [3.0, 1.0, NAN, NAN, 2.0]])
    ep = sinal.erro_padrao_hac_faltante(X, 1)
    assert np.asarray(ep).shape == (2,)
    assert ep[0] == pytest.approx(np.sqrt(2.75 / 4), rel=1e-12)
    # linha 2: média 2; desvios [1, −1, 0, 0, 0]; n = 3; γ0 = 2/3; γ1 = (−1)/3 → lrv = 2/3 − 1/3 = 1/3; ep = √(1/9)
    assert ep[1] == pytest.approx(np.sqrt((1 / 3) / 3), rel=1e-12)


CHAVES_TESTE = {"estimativa", "ep", "t", "p_bootstrap", "p_nw", "ic95", "minimo_detectavel", "t_estrela", "n_meses"}


def test_teste_media_sem_nan_igual_a_robustez_teste_excesso():
    """Seção 8: sem NaN, com escala 12, a estimativa, o erro, o t e o p bootstrap são os do `robustez.teste_excesso`."""
    rng = np.random.default_rng(5)
    x = rng.normal(0.003, 0.02, size=120)
    idx = robustez.indices_bootstrap_estacionario(120, 999, 12, rng=np.random.default_rng(9))
    ref = robustez.teste_excesso(x, idx, 12)
    res = sinal.teste_media(x, idx, 12, escala=12)
    assert CHAVES_TESTE <= set(res)
    assert res["estimativa"] == pytest.approx(ref["excesso_anual"], rel=1e-12)
    assert res["ep"] == pytest.approx(ref["ep_anual"], rel=1e-12)
    assert res["t"] == pytest.approx(ref["t"], rel=1e-12)
    assert res["p_bootstrap"] == pytest.approx(ref["p_bootstrap"], abs=1e-12)
    assert res["p_nw"] == pytest.approx(ref["p_nw"], rel=1e-9)
    np.testing.assert_allclose(res["ic95"], ref["ic95"], rtol=1e-9)
    np.testing.assert_allclose(res["t_estrela"], ref["t_estrela"], rtol=1e-9, atol=1e-12)
    assert res["minimo_detectavel"] == pytest.approx(Z_PODER * ref["ep_anual"], rel=1e-9)
    assert res["n_meses"] == 120
    # escala 1: a média e o erro mensais, o mesmo t
    r1 = sinal.teste_media(x, idx, 12)
    assert r1["estimativa"] == pytest.approx(x.mean(), rel=1e-12)
    assert r1["ep"] == pytest.approx(float(robustez.erro_padrao_hac(x, 12)), rel=1e-12)
    assert r1["t"] == pytest.approx(ref["t"], rel=1e-12)
    assert r1["minimo_detectavel"] == pytest.approx(Z_PODER * r1["ep"], rel=1e-9)


def test_teste_media_com_nan_usa_so_os_meses_presentes():
    """
    Seção 8: com metade dos meses NaN e 0 defasagens, o t é o da série compactada; em cada réplica, a média e o erro
    usam só os meses presentes dentro dos índices sorteados: t* = (média* − média)/ep*, com ep* = √(Σ desvio²/n*)/√n*.
    """
    rng = np.random.default_rng(21)
    T, nb = 120, 499
    x = rng.normal(0.004, 0.03, size=T)
    x[::2] = NAN
    xc = x[1::2]
    idx = robustez.indices_bootstrap_estacionario(T, nb, 12, rng=np.random.default_rng(3))
    res = sinal.teste_media(x, idx, 0)
    ref = robustez.teste_excesso(xc, robustez.indices_bootstrap_estacionario(len(xc), 50, 12), 0)
    assert res["n_meses"] == 60
    assert res["estimativa"] == pytest.approx(xc.mean(), rel=1e-12)
    assert res["ep"] == pytest.approx(float(robustez.erro_padrao_hac(xc, 0)), rel=1e-12)
    assert res["t"] == pytest.approx(ref["t"], rel=1e-12)
    # as réplicas, pela regra
    amostras = x[idx]
    presente = np.isfinite(amostras)
    n_b = presente.sum(axis=1)
    media_b = np.nansum(amostras, axis=1) / n_b
    desvio = np.where(presente, amostras - media_b[:, None], 0.0)
    ep_b = np.sqrt((desvio ** 2).sum(axis=1) / n_b / n_b)
    t_estrela = (media_b - xc.mean()) / ep_b
    np.testing.assert_allclose(res["t_estrela"], t_estrela, rtol=1e-9, atol=1e-12)
    assert res["p_bootstrap"] == pytest.approx((1 + np.sum(t_estrela >= res["t"])) / (1 + nb), abs=1.5 / (1 + nb))
    # com defasagens: o erro de cada réplica é o da série modulada da réplica
    res3 = sinal.teste_media(x, idx, 3)
    assert res3["ep"] == pytest.approx(float(sinal.erro_padrao_hac_faltante(x, 3)), rel=1e-12)
    t3 = (media_b - xc.mean()) / np.asarray(sinal.erro_padrao_hac_faltante(amostras, 3), dtype=float)
    np.testing.assert_allclose(res3["t_estrela"], t3, rtol=1e-9, atol=1e-12)
    assert np.isfinite(res3["t_estrela"]).all()


def test_familia_romano_wolf_e_holm_nunca_menores_que_o_p_bruto():
    """
    Seção 8: a família devolve uma linha por série; p_rw é o `robustez.romano_wolf` sobre os t* conjuntos (os mesmos
    índices); p_rw ≥ p_bootstrap e p_holm ≥ p_bootstrap.
    """
    rng = np.random.default_rng(8)
    T = 120
    series = {
        "s1": rng.normal(0.006, 0.02, size=T),
        "s2": rng.normal(0.002, 0.02, size=T),
        "s3": rng.normal(0.004, 0.03, size=T),
    }
    series["s2"][:30] = NAN  # cobertura parcial
    idx = robustez.indices_bootstrap_estacionario(T, 999, 12, rng=np.random.default_rng(4))
    df = sinal.familia(series, idx, 12, escala=12)
    assert list(df.index) == ["s1", "s2", "s3"]
    assert {"estimativa", "ep", "t", "p_bootstrap", "p_nw", "p_rw", "p_holm", "ic95_inf", "ic95_sup",
            "minimo_detectavel", "n_meses"} <= set(df.columns)
    testes = {nome: sinal.teste_media(x, idx, 12, escala=12) for nome, x in series.items()}
    for nome, r in testes.items():
        assert df.loc[nome, "estimativa"] == pytest.approx(r["estimativa"], rel=1e-12)
        assert df.loc[nome, "t"] == pytest.approx(r["t"], rel=1e-12)
        assert df.loc[nome, "p_bootstrap"] == pytest.approx(r["p_bootstrap"], abs=1e-12)
        assert df.loc[nome, "n_meses"] == r["n_meses"]
        assert df.loc[nome, "ic95_inf"] == pytest.approx(r["ic95"][0], rel=1e-9)
        assert df.loc[nome, "ic95_sup"] == pytest.approx(r["ic95"][1], rel=1e-9)
    assert df.loc["s2", "n_meses"] == 90
    t_obs = np.array([testes[n]["t"] for n in series])
    t_conj = np.column_stack([testes[n]["t_estrela"] for n in series])
    np.testing.assert_allclose(df["p_rw"].to_numpy(dtype=float), robustez.romano_wolf(t_obs, t_conj), atol=1e-12)
    assert (df["p_rw"] >= df["p_bootstrap"] - 1e-12).all()
    assert (df["p_holm"] >= df["p_bootstrap"] - 1e-12).all()


# ---------------------------------------------------------------------------
# Hipóteses: veredito e monotonicidade (seção 8)
# ---------------------------------------------------------------------------


def test_veredito_nas_quatro_combinacoes():
    """Seção 8 (S1–S4): confirmada se IC12 e Q5 − Q1 (estimativa > 0 e p < 5%); parcial se um; refutada se nenhum."""
    assert sinal.veredito(0.05, 0.01, 0.02, 0.03) == "confirmada"
    assert sinal.veredito(0.05, 0.01, 0.02, 0.20) == "parcial"
    assert sinal.veredito(0.05, 0.20, 0.02, 0.01) == "parcial"
    assert sinal.veredito(0.05, 0.20, 0.02, 0.30) == "refutada"
    # estimativa ≤ 0 não conta, mesmo com p pequeno
    assert sinal.veredito(-0.05, 0.01, 0.02, 0.01) == "parcial"
    assert sinal.veredito(0.0, 0.01, -0.02, 0.01) == "refutada"
    # p = α não passa (p < α estrito); NaN não passa
    assert sinal.veredito(0.05, 0.05, 0.02, 0.01) == "parcial"
    assert sinal.veredito(NAN, NAN, 0.02, 0.01) == "parcial"
    assert sinal.veredito(0.05, 0.08, 0.02, 0.08, alfa=0.10) == "confirmada"


def test_monotonicidade_dos_quintis():
    """Seção 8 (S5): estritamente crescente de Q1 a Q5 e o Spearman entre o número do quintil e a média."""
    m, rho = sinal.monotonicidade(np.array([0.01, 0.02, 0.03, 0.04, 0.05]))
    assert bool(m) is True and rho == pytest.approx(1.0)
    m, rho = sinal.monotonicidade(np.array([0.05, 0.04, 0.03, 0.02, 0.01]))
    assert bool(m) is False and rho == pytest.approx(-1.0)
    # postos [1, 3, 2, 4, 5]: Σd² = 2 → 1 − 6·2/(5·24) = 0,9
    m, rho = sinal.monotonicidade(np.array([0.01, 0.03, 0.02, 0.04, 0.05]))
    assert bool(m) is False and rho == pytest.approx(0.9)
    # empate: não é estritamente crescente; o Spearman com posto médio
    medias = np.array([0.01, 0.02, 0.02, 0.03, 0.04])
    m, rho = sinal.monotonicidade(medias)
    assert bool(m) is False and rho == pytest.approx(stats.spearmanr(np.arange(1, 6), medias)[0])


# ---------------------------------------------------------------------------
# Mínimo detectável pelo placebo (seção 8)
# ---------------------------------------------------------------------------


def _painel_placebo(seed=3, T=40, K=30):
    rng = np.random.default_rng(seed)
    G = rng.normal(0.01, 0.08, size=(T, K))
    G[0] = NAN
    s = rng.normal(size=(T, K))
    eleg = np.ones((T, K), dtype=bool)
    eleg[:3] = False  # 3 meses sem quintil
    eleg[10:, 27:] = False  # cobertura muda no tempo (27 empresas de t=10 em diante)
    q = sinal.quintis_painel(s, eleg)
    R = {h: sinal.retorno_horizonte(G, h) for h in (1, 12)}
    return q, G, R, eleg


def test_placebo_chaves_valores_positivos_e_maior():
    """Seção 8: o placebo devolve o mínimo detectável do spread e do IC de cada h, nos dois modos e o maior deles."""
    q, G, R, _ = _painel_placebo()
    res = sinal.placebo_minimo_detectavel(q, G, R, sementes=4)
    assert set(res) == {"spread", "ic"}
    assert set(res["spread"]) == {"mensal", "fixo", "maior"}
    assert set(res["ic"]) == {1, 12}
    for bloco in [res["spread"], res["ic"][1], res["ic"][12]]:
        assert set(bloco) == {"mensal", "fixo", "maior"}
        for modo in ("mensal", "fixo", "maior"):
            assert np.isfinite(bloco[modo]) and bloco[modo] > 0, modo
        assert bloco["maior"] == pytest.approx(max(bloco["mensal"], bloco["fixo"]))


def test_placebo_deterministico_e_so_depende_da_cobertura():
    """
    Seção 8: com as sementes fixas, o placebo é determinístico; ele troca o sinal por um sorteio entre as mesmas
    empresas cobertas, então só a cobertura (quintil > 0) importa, não o quintil do sinal verdadeiro; e o IC é de postos
    (R × 3 dá o mesmo mínimo do IC).
    """
    q, G, R, eleg = _painel_placebo()
    r1 = sinal.placebo_minimo_detectavel(q, G, R, sementes=4)
    r2 = sinal.placebo_minimo_detectavel(q, G, R, sementes=4)
    assert r1 == r2
    outro = sinal.quintis_painel(np.random.default_rng(99).normal(size=q.shape), eleg)
    np.testing.assert_array_equal(outro > 0, q > 0)  # a mesma cobertura, outros quintis
    assert sinal.placebo_minimo_detectavel(outro, G, R, sementes=4) == r1
    r3 = sinal.placebo_minimo_detectavel(q, G, {h: 3.0 * r for h, r in R.items()}, sementes=4)
    for h in (1, 12):
        for modo in ("mensal", "fixo", "maior"):
            assert r3["ic"][h][modo] == pytest.approx(r1["ic"][h][modo], rel=1e-12)


# ---------------------------------------------------------------------------
# Com dado real: só estrutura (seções 2, 3 e 5)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx_s():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    caminho = PASTA_S / "config.yaml"
    if not caminho.exists():
        pytest.skip("cases/S_poder_do_sinal/config.yaml ainda não existe")
    return estudo.preparar_contexto(config.ConfigBacktest.carregar_yaml(caminho))


@pytest.fixture(scope="module")
def sinais_reais(ctx_s):
    return sinal.matrizes_sinais(ctx_s)


@pytest.mark.dados
def test_dados_matrizes_sinais_15_chaves_na_forma_do_contexto(ctx_s, sinais_reais):
    """Seção 3: os 15 sinais, cada um [T, K] de `ctx.periodos` × `ctx.tickers`."""
    T, K = len(ctx_s.periodos), len(ctx_s.tickers)
    assert set(sinais_reais) == set(sinal.SINAIS_QUANT) | set(sinal.SINAIS_FUNDAMENTALISTAS)
    assert len(sinais_reais) == 15
    for nome, m in sinais_reais.items():
        assert np.asarray(m).shape == (T, K), nome


@pytest.mark.dados
def test_dados_quintis_reais_entre_1_e_5_com_pelo_menos_25(ctx_s, sinais_reais):
    """
    Seções 2 e 4: em todo mês com quintil, quintis entre 1 e 5, ≥ 25 empresas, nenhuma fora do universo. Um quintil do
    meio pode ficar vazio num sinal discreto (a fração do F-score: os empates ficam no mesmo quintil).
    """
    d = ctx_s.dados("acao")
    eleg = ctx_s.mascara(apenas_escolhidos=True) & (d.preco > 0)
    for nome, m in sinais_reais.items():
        q = np.asarray(sinal.quintis_painel(np.asarray(m, dtype=float), eleg))
        assert ((q >= 0) & (q <= 5)).all(), nome
        assert not (q[~eleg] > 0).any(), nome
        for t in np.flatnonzero((q > 0).any(axis=1)):
            assert (q[t] > 0).sum() >= sinal.MINIMO_EMPRESAS, (nome, t)
            assert set(np.unique(q[t][q[t] > 0])) <= {1, 2, 3, 4, 5}, (nome, t)
        if nome == "P_L":
            assert (q > 0).any(), nome


@pytest.mark.dados
def test_dados_retorno_posicao_finito_em_toda_posicao_do_fim_do_mes_anterior(ctx_s):
    """
    Seção 5: toda posição possível no fim de t − 1 (na vida e com preço > 0 — o universo exige preço no mês da
    formação) tem retorno finito em t (vivo, saída ou sucessor); G[0] = NaN.
    """
    d = ctx_s.dados("acao")
    G = np.asarray(sinal.retorno_posicao(d, ctx_s.cdi().to_numpy(dtype=float)), dtype=float)
    assert G.shape == (len(ctx_s.periodos), len(ctx_s.tickers))
    assert np.isnan(G[0]).all()
    assert np.isfinite(G[1:][d.presente[:-1] & (d.preco[:-1] > 0)]).all()
