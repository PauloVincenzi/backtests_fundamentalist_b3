"""
O Estudo I (valor justo combinado) a partir da especificação congelada (`cases/I_valor_justo_combinado/METODO.md`,
nº230 e nº232), escrita antes da implementação: casos sintéticos pequenos, com o valor esperado calculado à mão no
comentário ao lado de cada asserção. Cada teste nomeia, no docstring, a regra que protege, e falharia sem ela.

A API nova (`valor_justo.combinar`, `ValoresJustos.em_ordem`, as constantes do I, `tese.decisor_combinado`, o argumento
`filtro_compra` do `DecisorTese`, `estudo.variante_combinada`, a `variante_espelho` do I e `variante_tese(ordem=True)`)
é acessada como atributo dos módulos que já existem, para cada teste falhar por conta própria enquanto ela não existe.
O motor (`portfolio.simular_carteira_tese`) e a régua (`tese.DecisorEspelho`) são os do H. Nos casos do motor, todo mês
é rodada, o aporte é 100, sem CDI, sem corretagem e sem provento.
"""
import numpy as np
import pandas as pd
import pytest

from engine import estudo, portfolio, tese, valor_justo
from sintetico import dados

NUCLEO = ("LR", "GORDON", "DCF")
CENARIOS = ("conservador", "base", "otimista")


class Valores:
    """
    Os V de cada método por cenário, [T, K], montados trecho a trecho: `por(k, meses, LR=(V_cons, V_base, V_otim))`
    põe o método na matriz (aplicável) naqueles meses; `aplicavel=False` deixa o valor finito, mas fora da matriz. O
    que não foi dito fica NaN e não aplicável.
    """

    def __init__(self, T, K):
        self.T, self.K = T, K
        self.v, self.aplic = {}, {}
        for m in NUCLEO:
            self._novo(m)

    def _novo(self, m):
        self.v[m] = {c: np.full((self.T, self.K), np.nan) for c in CENARIOS}
        self.aplic[m] = np.zeros((self.T, self.K), dtype=bool)

    def por(self, k, meses=slice(None), aplicavel=True, **metodos):
        for m, trio in metodos.items():
            if m not in self.v:
                self._novo(m)
            for c, x in zip(CENARIOS, trio):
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


class ContextoFalso:
    """
    O `estudo.Contexto` por duck typing, sem `data/`: `mascara(apenas_escolhidos=True)` é o universo com 1 classe por
    empresa (com `apenas_escolhidos=False`, todas as classes: a máscara errada fica visível), o valor justo e o
    combinado.
    """

    def __init__(self, vj, escolhidos=None):
        self.vj = vj
        self.periodos, self.tickers = list(vj.periodos), list(vj.tickers)
        forma = vj.preco.shape
        self.escolhidos = np.ones(forma, dtype=bool) if escolhidos is None else np.asarray(escolhidos, dtype=bool)
        self._vc = None

    def mascara(self, apenas_escolhidos=True, filtro=None):
        return self.escolhidos.copy() if apenas_escolhidos else np.ones(self.escolhidos.shape, dtype=bool)

    def valor_justo(self, beta=False):
        return self.vj

    def valor_combinado(self):
        if self._vc is None:
            self._vc = valor_justo.combinar(self.vj)
        return self._vc


def rodar(preco, dec, n, m=100.0, universo=None, seed=0):
    """O motor de tese do H: todo mês é rodada (aporte `m`), sem CDI, sem corretagem."""
    preco = np.asarray(preco, dtype=float)
    uni = np.ones(preco.shape, dtype=bool) if universo is None else np.asarray(universo, dtype=bool)
    return portfolio.simular_carteira_tese(dados(preco), uni, dec, n=n, m=m, seed=seed, guardar_holdings=True)


def decisor_i(valores, preco, venda="base", confianca=True):
    """O decisor do I sobre os valores sintéticos."""
    return tese.decisor_combinado(valor_justo.combinar(valores.vj(preco)), venda=venda, confianca=confianca)


# ---------------------------------------------------------------------------
# Combinação, ordem e confiança (seções 3.1–3.5)
# ---------------------------------------------------------------------------


def test_constantes_do_estudo_i():
    """Os parâmetros congelados (seções 3.2 e 3.5): mínimo de 2 métodos, D ≤ 3 e L ≤ 1."""
    assert valor_justo.MINIMO_METODOS == 2
    assert valor_justo.LIMITE_DIVERGENCIA == 3.0
    assert valor_justo.LIMITE_LARGURA == 1.0


def test_mediana_por_cenario_com_tres_metodos_e_media_com_dois():
    """
    V_s,I = mediana dos V_s dos métodos aplicáveis, cenário a cenário (seção 3.3): com 3 métodos, o do meio de cada
    cenário (aqui cada cenário vem de um método diferente, e nenhum método tem o trio combinado); com 2, a média.
    """
    v = Valores(1, 3)
    v.por(0, LR=(10, 14, 40), GORDON=(6, 20, 25), DCF=(8, 12, 22))
    v.por(1, LR=(12, 16, 20), GORDON=(6, 12, 30))  # banco/holding pagadora: LR + Gordon
    v.por(2, LR=(4, 5, 6), DCF=(8, 9, 10))  # não pagadora: LR + DCF
    vc = valor_justo.combinar(v.vj(np.full((1, 3), 5.0)))
    assert vc.k.tolist() == [[3, 2, 2]]
    assert np.issubdtype(np.asarray(vc.k).dtype, np.integer)
    assert vc.avaliavel.tolist() == [[True, True, True]]
    # T0: cons med(10, 6, 8) = 8 (do DCF); base med(14, 20, 12) = 14 (do LR); otim med(40, 25, 22) = 25 (do Gordon)
    # T1: (12 + 6)/2 = 9; (16 + 12)/2 = 14; (20 + 30)/2 = 25
    # T2: (4 + 8)/2 = 6; (5 + 9)/2 = 7; (6 + 10)/2 = 8
    np.testing.assert_allclose(vc.valores["conservador"], [[8.0, 9.0, 6.0]])
    np.testing.assert_allclose(vc.valores["base"], [[14.0, 14.0, 7.0]])
    np.testing.assert_allclose(vc.valores["otimista"], [[25.0, 25.0, 8.0]])


def test_epv_bazin_e_graham_ficam_fora_da_combinacao():
    """Só o núcleo (LR, Gordon, DCF) entra no I (seção 3.1): EPV, Bazin e Graham aplicáveis não contam em k nem na mediana."""
    v = Valores(1, 1)
    v.por(0, LR=(10, 12, 14), GORDON=(20, 22, 24), EPV=(100, 100, 100), BAZIN=(100, 100, 100),
          GRAHAM=(100, 100, 100))
    vc = valor_justo.combinar(v.vj([[5.0]]))
    assert vc.k.tolist() == [[2]]  # com os três de fora, seriam 5
    # média de LR e Gordon: (10 + 20)/2 = 15, (12 + 22)/2 = 17, (14 + 24)/2 = 19; com os 5, a mediana seria 100
    np.testing.assert_allclose([vc.valores[c][0, 0] for c in CENARIOS], [15.0, 17.0, 19.0])


def test_menos_de_dois_metodos_nao_e_avaliavel_nem_candidata():
    """
    Avaliável pelo I só com k ≥ 2 (seção 3.2): com 1 método (seria o H) ou 0, os valores combinados, D, L e a margem
    são NaN, a empresa fica fora dos dois grupos e nunca é candidata — nem comprada pelo decisor, mesmo com margem de
    50% sobre o V_cons do método que sobra.
    """
    v = Valores(1, 3)
    v.por(0, LR=(10, 12, 14))  # k = 1 (o LR sozinho, em ordem)
    # T1: nenhum método, k = 0
    v.por(2, LR=(10, 12, 14), GORDON=(20, 22, 24))  # k = 2: V_I = (15, 17, 19)
    preco = np.array([[5.0, 5.0, 10.0]])
    vc = valor_justo.combinar(v.vj(preco))
    assert vc.k.tolist() == [[1, 0, 2]]
    assert vc.avaliavel.tolist() == [[False, False, True]]
    assert vc.em_ordem.tolist() == [[False, False, True]]  # o LR de T0 está em ordem, mas k < 2
    for c in CENARIOS:
        assert np.isnan(vc.valores[c][0, :2]).all()
    assert np.isnan(vc.divergencia[0, :2]).all() and np.isnan(vc.largura[0, :2]).all()
    assert np.isnan(vc.margem()[0, :2]).all()
    assert vc.margem()[0, 2] == pytest.approx(1.0 / 3.0)  # 1 − 10/15
    for confianca in (True, False):
        assert vc.grupo(confianca).tolist() == [[False, False, True]]
        assert vc.candidata(confianca).tolist() == [[False, False, True]]
        r = rodar(preco, tese.decisor_combinado(vc, venda="base", confianca=confianca), n=3)
        assert r.selecionados_por_periodo["P0"] == ["T2"]  # no H, o LR de T0 compraria (margem 1 − 5/10 = 50%)


def test_metodo_com_valor_mas_fora_da_matriz_nao_conta():
    """
    Um método entra no I só onde a matriz o aplica, nunca só porque o valor é finito (seção 3.1): o DCF finito e fora
    da matriz não entra em k, na mediana nem em D; o Gordon finito e fora da matriz não faz k = 2.
    """
    v = Valores(1, 2)
    v.por(0, LR=(10, 12, 14), GORDON=(20, 22, 24))
    v.por(0, aplicavel=False, DCF=(100, 200, 300))
    v.por(1, LR=(10, 12, 14))
    v.por(1, aplicavel=False, GORDON=(20, 22, 24))
    vc = valor_justo.combinar(v.vj(np.full((1, 2), 5.0)))
    assert vc.k.tolist() == [[2, 1]]  # contando o valor finito, seriam 3 e 2
    # T0: média de LR e Gordon (15, 17, 19); com o DCF, a mediana seria (20, 22, 24)
    np.testing.assert_allclose([vc.valores[c][0, 0] for c in CENARIOS], [15.0, 17.0, 19.0])
    assert vc.divergencia[0, 0] == pytest.approx(22.0 / 12.0)  # com o DCF seria 200/12
    assert vc.avaliavel.tolist() == [[True, False]]
    assert all(np.isnan(vc.valores[c][0, 1]) for c in CENARIOS)
    assert vc.candidata(False).tolist() == [[True, False]]  # T0: margem 1 − 5/15 = 2/3


def test_metodo_fora_de_ordem_tira_a_empresa_dos_dois_grupos():
    """
    Cada método aplicável precisa de V_cons ≤ V_base ≤ V_otim no mês (seção 3.4), nas duas variantes: a empresa com
    um método fora de ordem não é candidata mesmo com a mediana em ordem; método fora da matriz não conta; empate é
    ordem (≤).
    """
    v = Valores(1, 5)
    v.por(0, LR=(15, 12, 20), GORDON=(10, 14, 18), DCF=(8, 13, 16))  # LR: V_cons > V_base
    v.por(1, LR=(10, 12, 20), GORDON=(6, 14, 15), DCF=(12, 13, 30))  # os 3 em ordem
    v.por(2, LR=(10, 12, 14), GORDON=(8, 12, 16), DCF=(10, 14, 12))  # DCF: V_base > V_otim
    v.por(3, LR=(10, 12, 14), GORDON=(8, 12, 16))
    v.por(3, aplicavel=False, DCF=(20, 5, 1))  # fora de ordem, mas fora da matriz
    v.por(4, LR=(10, 10, 10), GORDON=(10, 12, 12))  # empates
    vj = v.vj(np.full((1, 5), 7.0))
    assert vj.em_ordem("LR").tolist() == [[False, True, True, True, True]]
    assert vj.em_ordem("GORDON").tolist() == [[True, True, True, True, True]]
    assert vj.em_ordem("DCF").tolist() == [[True, True, False, False, False]]  # T3: fora da matriz; T4: sem DCF
    vc = valor_justo.combinar(vj)
    # T0: med(15, 10, 8) = 10 ≤ med(12, 14, 13) = 13 ≤ med(20, 18, 16) = 18 — a mediana está em ordem
    np.testing.assert_allclose([vc.valores[c][0, 0] for c in CENARIOS], [10.0, 13.0, 18.0])
    # T2: med(10, 8, 10) = 10 ≤ med(12, 12, 14) = 12 ≤ med(14, 16, 12) = 14
    np.testing.assert_allclose([vc.valores[c][0, 2] for c in CENARIOS], [10.0, 12.0, 14.0])
    # T3: média de LR e Gordon, (9, 12, 15); T4: (10, 11, 11)
    assert vc.em_ordem.tolist() == [[False, True, False, True, True]]
    for confianca in (True, False):
        # D e L passam em todas (T0: 14/12 e 8/13; T1: 14/12 e 10/13; T2: 14/12 e 4/12; T3: 1 e 6/12; T4: 12/10 e
        # 1/11) e as margens também (1 − 7/10 = 0,3; T3: 1 − 7/9): só a ordem tira T0 e T2
        assert vc.grupo(confianca).tolist() == [[False, True, False, True, True]]
        assert vc.candidata(confianca).tolist() == [[False, True, False, True, True]]


def test_com_todos_os_metodos_em_ordem_a_mediana_fica_em_ordem():
    """A mediana é monótona (seção 3.4): com todo método aplicável em ordem, V_cons,I ≤ V_base,I ≤ V_otim,I."""
    rng = np.random.default_rng(230)
    T, K = 6, 6
    v = Valores(T, K)
    for m in NUCLEO:
        trios = np.sort(rng.uniform(1.0, 50.0, size=(3, T, K)), axis=0)  # cada método em ordem
        for c, x in zip(CENARIOS, trios):
            v.v[m][c][:] = x
        v.aplic[m][:] = rng.random((T, K)) < 0.8
    vc = valor_justo.combinar(v.vj(np.full((T, K), 5.0)))
    assert (vc.k == sum(v.aplic[m].astype(int) for m in NUCLEO)).all()
    a = vc.avaliavel
    assert a.any()
    assert (vc.valores["conservador"][a] <= vc.valores["base"][a]).all()
    assert (vc.valores["base"][a] <= vc.valores["otimista"][a]).all()
    assert (vc.em_ordem == a).all()


def test_limites_de_divergencia_e_largura_so_na_variante_com_confianca():
    """
    D = máx ÷ mín dos V_base (D ≤ 3) e L = (V_otim,I − V_cons,I) ÷ V_base,I (L ≤ 1), seção 3.5: no limite exato a
    empresa fica; acima dele, sai só do grupo com confiança — no grupo sem confiança continua candidata.
    """
    v = Valores(1, 4)
    v.por(0, LR=(8, 10, 12), GORDON=(28, 30, 32))  # D = 30/10 = 3 exato
    v.por(1, LR=(8, 10, 12), GORDON=(29, 31, 33))  # D = 31/10 = 3,1
    v.por(2, LR=(4, 8, 12), GORDON=(6, 12, 18))  # L = 1 exato
    v.por(3, LR=(4, 8, 13), GORDON=(6, 12, 19))  # L = 1,1
    preco = np.array([[9.0, 9.0, 4.0, 4.0]])
    vc = valor_justo.combinar(v.vj(preco))
    # V_I: T0 (18, 20, 22); T1 (18,5; 20,5; 22,5); T2 (5, 10, 15); T3 (5, 10, 16)
    np.testing.assert_allclose(vc.divergencia, [[3.0, 3.1, 1.5, 1.5]])  # T2 e T3: 12/8
    np.testing.assert_allclose(vc.largura, [[0.2, 4.0 / 20.5, 1.0, 1.1]])  # 4/20; 4/20,5; 10/10; 11/10
    assert vc.grupo(False).tolist() == [[True, True, True, True]]
    assert vc.grupo(True).tolist() == [[True, False, True, False]]
    # margens: 1 − 9/18 = 0,5; 1 − 9/18,5 = 0,514; 1 − 4/5 = 0,2; 0,2
    assert vc.candidata(False).tolist() == [[True, True, True, True]]
    assert vc.candidata(True).tolist() == [[True, False, True, False]]


def test_divergencia_e_largura_com_tres_metodos_calculadas_a_mao():
    """
    D usa o máximo e o mínimo dos V_base dos métodos aplicáveis (não a mediana) e L usa os valores combinados (não a
    largura de cada método), seção 3.5.
    """
    v = Valores(1, 1)
    v.por(0, LR=(8, 10, 12), GORDON=(12, 20, 22), DCF=(10, 25, 30))
    vc = valor_justo.combinar(v.vj([[7.0]]))
    # V_I = (med(8, 12, 10), med(10, 20, 25), med(12, 22, 30)) = (10, 20, 22)
    np.testing.assert_allclose([vc.valores[c][0, 0] for c in CENARIOS], [10.0, 20.0, 22.0])
    assert vc.divergencia[0, 0] == pytest.approx(2.5)  # 25/10
    # (22 − 10)/20 = 0,6; a mediana das larguras por método (0,4; 0,5; 0,8) seria 0,5
    assert vc.largura[0, 0] == pytest.approx(0.6)
    assert vc.grupo(True).tolist() == [[True]]


def test_divergencia_infinita_com_algum_v_base_nao_positivo():
    """
    Com algum V_base aplicável ≤ 0, D = +∞ (seção 3.5), nunca a razão com o sinal trocado. T0 e T1 têm o caso que a
    matriz do H produz (V_cons > 0 ≥ V_base, então também fora de ordem); T2 é sintético (o LR com os três V ≤ 0 em
    ordem), para isolar o efeito de D no grupo com confiança.
    """
    v = Valores(1, 3)
    v.por(0, LR=(5, -3, 8), GORDON=(10, 12, 14))  # a razão ingênua seria 12/(−3) = −4
    v.por(1, LR=(5, 0, 8), GORDON=(10, 12, 14))
    v.por(2, LR=(-2, -1, 0), GORDON=(10, 11, 12))  # a razão ingênua seria 11/(−1) = −11 ≤ 3
    vc = valor_justo.combinar(v.vj(np.full((1, 3), 2.0)))
    assert vc.divergencia.tolist() == [[np.inf, np.inf, np.inf]]
    # T2: V_I = ((−2 + 10)/2, (−1 + 11)/2, (0 + 12)/2) = (4, 5, 6); L = (6 − 4)/5 = 0,4; margem = 1 − 2/4 = 0,5
    assert vc.largura[0, 2] == pytest.approx(0.4)
    assert vc.grupo(False).tolist() == [[False, False, True]]
    assert vc.grupo(True).tolist() == [[False, False, False]]
    assert vc.candidata(False)[0, 2] and not vc.candidata(True)[0, 2]


# ---------------------------------------------------------------------------
# Regra de compra (seção 4)
# ---------------------------------------------------------------------------


def test_margem_sobre_o_conservador_combinado_ate_90_por_cento():
    """
    Candidata: P < V_cons,I e margem 1 − P/V_cons,I ≤ 90% (P ≥ 0,1·V_cons,I), seção 4 — sobre o V_cons combinado, não
    sobre o V_base,I: P ≥ V_cons,I e margem de 95% não são candidatas; o decisor compra exatamente as candidatas.
    """
    K = 6
    v = Valores(1, K)
    for k in range(K):
        v.por(k, LR=(8, 10, 12), GORDON=(12, 14, 16))  # V_I = (10, 12, 14); D = 14/10, L = 4/12
    preco = np.array([[10.0, 11.0, 1.0, 0.5, 5.0, 9.0]])
    vc = valor_justo.combinar(v.vj(preco))
    # 1 − P/10: 0 (P = V_cons,I); −0,1; 0,9 (o limite); 0,95; 0,5; 0,1 (sobre o V_base,I de 12, seria 0,25)
    np.testing.assert_allclose(vc.margem(), [[0.0, -0.1, 0.9, 0.95, 0.5, 0.1]], atol=1e-12)
    esperado = [[False, False, True, False, True, True]]  # T1: P < V_base,I = 12, mas P ≥ V_cons,I
    assert vc.candidata(True).tolist() == esperado
    assert vc.candidata(False).tolist() == esperado
    r = rodar(preco, tese.decisor_combinado(vc, venda="base", confianca=True), n=K)
    assert r.selecionados_por_periodo["P0"] == ["T2", "T4", "T5"]  # margens 0,9; 0,5; 0,1


def test_prioridade_pela_maior_margem_sobre_o_conservador_combinado_e_empate_pelo_ticker():
    """
    Alvo: as novas candidatas pela maior margem sobre V_cons,I, até N, empate pela ordem do ticker (seção 4). Pela
    margem sobre o V_base,I a ordem seria outra (T0 e T2 passariam T1).
    """
    v = Valores(1, 4)
    v.por(0, LR=(18, 38, 48), GORDON=(22, 42, 52))  # V_I = (20, 40, 50): margem 0,5 (sobre o V_base,I: 0,75)
    v.por(1, LR=(20, 22, 24), GORDON=(30, 30, 30))  # V_I = (25, 26, 27): margem 0,6 (0,615)
    v.por(2, LR=(16, 36, 46), GORDON=(24, 44, 54))  # V_I = (20, 40, 50): margem 0,5, empate com T0
    v.por(3, LR=(50, 52, 54), GORDON=(30, 32, 34))  # V_I = (40, 42, 44): margem 0,75 (0,762)
    preco = np.full((1, 4), 10.0)
    vc = valor_justo.combinar(v.vj(preco))
    np.testing.assert_allclose(vc.margem(), [[0.5, 0.6, 0.5, 0.75]])
    # D: 42/38, 30/22, 44/36, 52/32; L: 30/40, 2/26, 30/40, 4/42 — todas no grupo com confiança
    assert vc.candidata(True).tolist() == [[True, True, True, True]]
    dec = tese.decisor_combinado(vc, venda="base", confianca=True)
    assert rodar(preco, dec, n=2).selecionados_por_periodo["P0"] == ["T3", "T1"]
    assert rodar(preco, dec, n=3).selecionados_por_periodo["P0"] == ["T3", "T1", "T0"]  # T0 antes de T2 no empate


def test_sem_candidata_nada_e_comprado_e_o_aporte_fica_em_caixa():
    """Sem candidata, nada é comprado (seção 4): P ≥ V_cons,I, margem de 95% e k = 1 deixam todo o aporte no caixa."""
    T = 3
    v = Valores(T, 4)
    v.por(0, LR=(8, 12, 14), GORDON=(8, 12, 14))  # V_cons,I = 8 < P
    v.por(1, LR=(9, 12, 14), GORDON=(11, 12, 14))  # V_cons,I = 10 = P: margem 0
    v.por(2, LR=(190, 210, 230), GORDON=(210, 230, 250))  # V_cons,I = 200: margem 95% (D = 230/210, L = 40/220)
    v.por(3, LR=(20, 25, 30))  # k = 1 (50% de margem no LR)
    preco = np.full((T, 4), 10.0)
    r = rodar(preco, decisor_i(v, preco), n=4)
    assert r.historico["n_ativos_carteira"].tolist() == [0, 0, 0]
    assert all(r.selecionados_por_periodo[p] == [] for p in r.periodos)
    assert r.historico["caixa_ocioso_fim_periodo"].iloc[-1] == pytest.approx(300.0)  # 3 aportes de 100, sem CDI


def test_peso_maximo_de_1_sobre_n_do_patrimonio_na_rodada():
    """
    Nenhuma posição passa de 1/N do patrimônio (posições + caixa, na rodada) com a compra, e N não precisa ser
    completado (seção 4): o que não cabe fica no caixa.
    """
    T, K, N = 2, 3, 4
    v = Valores(T, K)
    v.por(0, LR=(18, 20, 22), GORDON=(22, 24, 26))  # V_I = (20, 22, 24): candidata nos 2 meses (margem 0,5)
    v.por(1, 0, LR=(8, 12, 14), GORDON=(8, 12, 14))  # mês 0: V_cons,I = 8 < P
    v.por(1, 1, LR=(18, 20, 22), GORDON=(22, 24, 26))  # mês 1: candidata
    v.por(2, LR=(40, 50, 60))  # k = 1: nunca
    preco = np.full((T, K), 10.0)
    r = rodar(preco, decisor_i(v, preco), n=N)
    h = r.historico
    # mês 0: teto = 100/4 = 25: T0 recebe 25 (2,5 ações) e 75 ficam no caixa
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T0": 2.5})
    # mês 1: caixa 75 + 100 = 175, patrimônio 25 + 175 = 200, teto 50: T0 recebe 25 e T1 50; sobram 100
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 5.0, "T1": 5.0})
    assert h["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([75.0, 100.0])
    assert h["fracao_investida_periodo"].tolist() == pytest.approx([0.25, 75.0 / 175.0])
    for t, p in enumerate(r.periodos):
        teto = h["valor_carteira"].iloc[t] / N  # o preço é constante: o patrimônio da rodada é o do fim do mês
        assert all(q * preco[t, int(tk[1:])] <= teto + 1e-9 for tk, q in r.holdings_por_periodo[p].items())


# ---------------------------------------------------------------------------
# Regra de venda (seção 5)
# ---------------------------------------------------------------------------


def test_tese_realizada_no_v_base_ou_no_v_otim_combinados():
    """
    Tese realizada (seção 5): k ≥ 2 e P ≥ V_base,I (venda no V_base) ou P ≥ V_otim,I (venda no V_otim), com o V do
    mês, mesmo antes de 12 meses — o combinado, não o V de um método (P = 15 já passa o V_base do LR, 14; P = 19, o
    V_otim do LR, 18).
    """
    v = Valores(5, 1).por(0, LR=(10, 14, 18), GORDON=(14, 18, 22))  # V_I = (12, 16, 20); comprada no mês 0
    preco = np.array([[10.0], [15.0], [16.0], [19.0], [21.0]])
    base = rodar(preco, decisor_i(v, preco, venda="base"), n=1)
    otim = rodar(preco, decisor_i(v, preco, venda="otimista"), n=1)
    assert base.historico["vendas_realizada_periodo"].tolist() == [0, 0, 1, 0, 0]  # P = 16 ≥ V_base,I = 16
    assert otim.historico["vendas_realizada_periodo"].tolist() == [0, 0, 0, 0, 1]  # P = 21 ≥ V_otim,I = 20
    assert [x["motivo"] for x in base.vendas] == ["realizada"]
    assert [x["motivo"] for x in otim.vendas] == ["realizada"]


def test_tese_realizada_vende_fora_da_ordem_e_fora_do_grupo_de_confianca():
    """
    Os filtros de ordem, divergência e largura valem só na entrada (seções 3.5 e 5): a posição fora de ordem no mês
    (T0, LR com V_cons > V_base) ou com D > 3 (T1) é vendida pela tese realizada, nas duas variantes.
    """
    v = Valores(2, 2)
    v.por(0, 0, LR=(10, 14, 18), GORDON=(14, 18, 22))  # V_I = (12, 16, 20)
    v.por(0, 1, LR=(17, 14, 18), GORDON=(14, 18, 22))  # V_I = (15,5; 16; 20), LR fora de ordem
    v.por(1, 0, LR=(10, 14, 18), GORDON=(14, 18, 22))  # V_I = (12, 16, 20)
    v.por(1, 1, LR=(2, 4, 6), GORDON=(28, 30, 32))  # V_I = (15, 17, 19), D = 30/4 = 7,5
    preco = np.array([[10.0, 10.0], [16.0, 17.0]])
    vc = valor_justo.combinar(v.vj(preco))
    assert vc.grupo(False)[1].tolist() == [False, True] and vc.grupo(True)[1].tolist() == [False, False]
    for confianca in (True, False):
        r = rodar(preco, tese.decisor_combinado(vc, venda="base", confianca=confianca), n=2)
        assert r.selecionados_por_periodo["P0"] == ["T0", "T1"]  # margem 1 − 10/12 nas duas
        # mês 1: T0 com P = 16 ≥ V_base,I = 16; T1 com P = 17 ≥ V_base,I = 17
        assert r.historico["vendas_realizada_periodo"].tolist() == [0, 2]
        assert [x["motivo"] for x in r.vendas] == ["realizada", "realizada"]


def test_tese_quebrada_por_menos_de_dois_metodos_so_depois_de_12_meses():
    """
    Tese quebrada (a), seção 5: k < 2 no mês vende só depois de 12 meses da 1ª compra; antes, a posição fica e não
    recebe caixa, e com k < 2 não há tese realizada (P = 15 no mês 3 passa o V_base do LR sozinho, 14).
    """
    T = 14
    v = Valores(T, 1)
    v.por(0, LR=(11, 14, 17))
    v.por(0, slice(0, 2), GORDON=(13, 16, 19))  # V_I = (12, 15, 18) nos meses 0 e 1
    v.por(0, slice(2, None), aplicavel=False, GORDON=(13, 16, 19))  # o Gordon sai da matriz no mês 2: k = 1
    preco = np.full((T, 1), 10.0)
    preco[3] = 15.0
    r = rodar(preco, decisor_i(v, preco), n=1)
    h = r.historico
    assert h["vendas_quebrada_periodo"].tolist() == [0] * 12 + [1, 0]  # comprada no mês 0: vende no 12
    assert h["vendas_realizada_periodo"].sum() == 0
    # mês 0: 100/10 = 10 ações; mês 1 (ainda candidata, teto = patrimônio com N = 1): + 100/10 = 20; meses 2 a 11:
    # sem caixa
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 20.0})
    assert r.holdings_por_periodo["P11"] == pytest.approx({"T0": 20.0})
    assert [x["motivo"] for x in r.vendas] == ["quebrada"]


def test_tese_quebrada_pelo_v_base_combinado_abaixo_do_v_cons_combinado_da_1a_compra():
    """
    Tese quebrada (b), seção 5: V_base,I do mês < V_cons,I da 1ª compra (12 — não o 10,5 do reforço nem o 8 do mês),
    só depois de 12 meses; no limite (V_base,I = 12) não vende, mesmo com o V_base do LR abaixo de 12.
    """
    T = 14
    preco = np.full((T, 1), 10.0)

    def valores(lr_depois, gordon_depois):
        v = Valores(T, 1)
        v.por(0, 0, LR=(11, 14, 17), GORDON=(13, 16, 19))  # V_I = (12, 15, 18): a 1ª compra, V_cons,I = 12
        v.por(0, slice(1, 5), LR=(10, 14, 17), GORDON=(11, 16, 19))  # V_I = (10,5; 15; 18): reforço (margem 4,8%)
        v.por(0, slice(5, None), LR=lr_depois, GORDON=gordon_depois)
        return v

    v = valores((7, 10, 12), (9, 12, 14))  # V_I = (8, 11, 13): 11 < 12; P = 10 ≥ 8, sem caixa; P < 11, sem realizada
    r = rodar(preco, decisor_i(v, preco), n=1)
    vendas = r.historico["vendas_quebrada_periodo"].tolist()
    assert vendas.index(1) == 12 and sum(vendas) == 1
    assert r.holdings_por_periodo["P11"] == pytest.approx({"T0": 50.0})  # 10 ações por mês nos meses 0 a 4
    v = valores((7, 10, 14), (9, 14, 16))  # V_I = (8, 12, 15): V_base,I = 12, não < 12 (o LR tem V_base 10)
    r = rodar(preco, decisor_i(v, preco), n=1)
    assert r.historico["vendas_regra_periodo"].sum() == 0


def test_troca_do_conjunto_de_metodos_nao_quebra_a_tese():
    """
    A troca de 3 para 2 métodos (ou de 2 para 3) muda o valor combinado e não é, por si, tese quebrada (seção 5): com
    k ≥ 2 e V_base,I ≥ o V_cons,I da 1ª compra (12), nenhuma venda em 14 meses.
    """
    T = 14
    v = Valores(T, 2)
    v.por(0, LR=(11, 14, 17), GORDON=(12, 15, 18))
    v.por(0, slice(0, 6), DCF=(13, 16, 19))  # meses 0–5: k = 3, V_I = (12, 15, 18)
    v.por(0, slice(6, None), aplicavel=False, DCF=(13, 16, 19))  # meses 6–13: k = 2, V_I = (11,5; 14,5; 17,5)
    v.por(1, LR=(11, 14, 17), GORDON=(13, 16, 19))  # meses 0–5: k = 2, V_I = (12, 15, 18)
    v.por(1, slice(6, None), DCF=(20, 30, 40))  # meses 6–13: k = 3, V_I = (13, 16, 19); D = 30/14, L = 6/16
    preco = np.full((T, 2), 10.0)
    vc = valor_justo.combinar(v.vj(preco))
    assert vc.k[0].tolist() == [3, 2] and vc.k[6].tolist() == [2, 3]
    np.testing.assert_allclose(vc.valores["base"][6], [14.5, 16.0])
    r = rodar(preco, tese.decisor_combinado(vc, venda="base", confianca=True), n=2)
    assert r.historico["vendas_regra_periodo"].sum() == 0
    assert set(r.holdings_por_periodo["P13"]) == {"T0", "T1"}


def _fora_do_grupo(T=3):
    """
    T0, T1 e T2 entram no mês 0 com V_I = (15, 17, 19) e P = 10 (margem 1/3); do mês 1 em diante T0 tem o LR fora de
    ordem, T1 tem D = 29/5 = 5,8 e T2 tem L = 20/17 = 1,18, sempre com P abaixo do V_cons,I e do V_base,I (nenhuma tese
    realizada). T3 só é candidata do mês 1 em diante.
    """
    v = Valores(T, 4)
    for k in range(3):
        v.por(k, 0, LR=(14, 16, 18), GORDON=(16, 18, 20))  # V_I = (15, 17, 19); D = 18/16, L = 4/17
    depois = slice(1, None)
    v.por(0, depois, LR=(17, 16, 18), GORDON=(16, 18, 20))  # V_I = (16,5; 17; 19), LR fora de ordem
    v.por(1, depois, LR=(4, 5, 6), GORDON=(26, 29, 32))  # V_I = (15, 17, 19), D = 5,8
    v.por(2, depois, LR=(14, 16, 34), GORDON=(16, 18, 36))  # V_I = (15, 17, 35), L = 20/17
    v.por(3, 0, LR=(8, 10, 12), GORDON=(8, 10, 12))  # mês 0: V_cons,I = 8 < P
    v.por(3, depois, LR=(14, 16, 18), GORDON=(16, 18, 20))  # depois: candidata, margem 1/3
    return v, np.full((T, 4), 10.0)


def test_posicao_que_sai_do_grupo_e_mantida_sem_caixa_e_sem_venda():
    """
    A posição aberta que sai do grupo elegível (por ordem, D ou L) é mantida, não é vendida por isso e não recebe
    caixa (seções 3.5 e 4); o aporte vai para outra candidata (T3) ou, sem ela, fica no caixa.
    """
    v, preco = _fora_do_grupo()
    dec = decisor_i(v, preco, confianca=True)
    r = rodar(preco, dec, n=4)
    # mês 0: teto 100/4 = 25 para T0, T1 e T2 (2,5 ações cada); 25 no caixa
    # mês 1: caixa 125, patrimônio 75 + 125 = 200, teto 50: só T3 recebe (50); caixa 75
    # mês 2: caixa 175, patrimônio 75 + 50 + 175 = 300, teto 75: T3 recebe 25; caixa 150
    assert r.selecionados_por_periodo["P1"] == ["T3"] and r.selecionados_por_periodo["P2"] == ["T3"]
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 2.5, "T1": 2.5, "T2": 2.5, "T3": 5.0})
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 2.5, "T1": 2.5, "T2": 2.5, "T3": 7.5})
    assert r.historico["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([25.0, 75.0, 150.0])
    assert r.historico["vendas_regra_periodo"].sum() == 0
    # sem outra candidata (T3 fora do universo), o aporte fica no caixa: 25, 25 + 100, 125 + 100
    universo = np.ones(preco.shape, dtype=bool)
    universo[:, 3] = False
    r = rodar(preco, dec, n=4, universo=universo)
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 2.5, "T1": 2.5, "T2": 2.5})
    assert r.historico["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([25.0, 125.0, 225.0])
    assert r.historico["vendas_regra_periodo"].sum() == 0


def test_sem_confianca_d_e_l_nao_barram_o_caixa_e_a_ordem_barra():
    """
    No grupo sem confiança, D e L não contam (seção 3.5): T1 (D > 3) e T2 (L > 1) continuam candidatas e recebem
    caixa; T0, fora de ordem, é mantida sem caixa também nesta variante.
    """
    v, preco = _fora_do_grupo()
    r = rodar(preco, decisor_i(v, preco, confianca=False), n=4)
    # mês 1: caixa 125, patrimônio 200, teto 50: T1 e T2 recebem 25 (até o teto) e T3 50; caixa 25
    assert r.selecionados_por_periodo["P1"] == ["T1", "T2", "T3"]
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 2.5, "T1": 5.0, "T2": 5.0, "T3": 5.0})
    # mês 2: caixa 125, patrimônio 25 + 150 + 125 = 300, teto 75: T1, T2 e T3 recebem 25 cada; caixa 50
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 2.5, "T1": 7.5, "T2": 7.5, "T3": 7.5})
    assert r.historico["caixa_ocioso_fim_periodo"].tolist() == pytest.approx([25.0, 25.0, 50.0])


def test_vendida_na_rodada_nao_volta_ao_alvo_na_mesma_rodada():
    """
    Uma posição vendida na rodada não é recomprada na mesma rodada (seção 4), mesmo sendo candidata: vendida pela tese
    quebrada (b) no mês 12 com P < V_cons,I, ela só volta no mês 13. (No I, tese realizada e candidatura no mesmo mês
    exigiriam V_base,I ≤ P < V_cons,I, fora de ordem; por isso o caso do I é o da tese quebrada.)
    """
    T = 14
    v = Valores(T, 1)
    v.por(0, slice(0, 5), LR=(18, 22, 26), GORDON=(22, 26, 30))  # V_I = (20, 24, 28): 1ª compra com V_cons,I = 20
    v.por(0, slice(5, 12), LR=(7, 10, 12), GORDON=(9, 12, 14))  # V_I = (8, 11, 13): 11 < 20; P ≥ 8, sem caixa
    v.por(0, slice(12, None), LR=(11, 14, 17), GORDON=(13, 16, 19))  # V_I = (12, 15, 18): 15 < 20; P < 12, candidata
    preco = np.full((T, 1), 10.0)
    r = rodar(preco, decisor_i(v, preco), n=1)
    assert r.historico["vendas_quebrada_periodo"].tolist() == [0] * 12 + [1, 0]
    # meses 0–4: 10 ações por mês (50); meses 5–11: sem caixa (o caixa chega a 700 no mês 11)
    assert r.holdings_por_periodo["P11"] == pytest.approx({"T0": 50.0})
    # mês 12: vende 50 × 10 = 500 (sem ganho, sem imposto) e não recompra: caixa 700 + 100 + 500 = 1.300
    assert r.selecionados_por_periodo["P12"] == []
    assert r.holdings_por_periodo["P12"] == {}
    assert r.historico["caixa_ocioso_fim_periodo"].iloc[12] == pytest.approx(1300.0)
    # mês 13: candidata e fora da carteira: compra 1.400/10 = 140 ações
    assert r.selecionados_por_periodo["P13"] == ["T0"]
    assert r.holdings_por_periodo["P13"] == pytest.approx({"T0": 140.0})


def test_vendida_pela_tese_realizada_nao_e_recomprada_com_filtro_de_compra():
    """
    O `DecisorTese` com `filtro_compra` mantém a regra da seção 4: vendida pela tese realizada (P = 16 ≥ V_base = 15)
    e ainda candidata (P < V_cons = 20, dentro do filtro), a posição não é recomprada na mesma rodada.
    """
    preco = np.array([[10.0], [16.0]])
    dec = tese.DecisorTese(v_cons=np.array([[12.0], [20.0]]), v_base=np.array([[15.0], [15.0]]),
                           v_venda=np.array([[15.0], [15.0]]), aplicavel=np.ones((2, 1), dtype=bool),
                           preco_sinal=preco, filtro_compra=np.ones((2, 1), dtype=bool))
    r = rodar(preco, dec, n=1)
    assert r.historico["vendas_realizada_periodo"].tolist() == [0, 1]  # comprada no mês 0 (margem 1 − 10/12)
    assert r.selecionados_por_periodo["P1"] == []  # margem 1 − 16/20 = 0,2, mas vendida na rodada
    assert r.holdings_por_periodo["P1"] == {}


def test_filtro_de_compra_barra_so_a_entrada():
    """
    `filtro_compra` (a máscara do grupo elegível): fora dela a empresa não é comprada nem recebe caixa, mas a venda
    não muda — T0, fora do filtro no mês 2, é vendida pela tese realizada (P = 16 ≥ V_base = 15).
    """
    preco = np.array([[10.0, 10.0], [10.0, 10.0], [16.0, 10.0]])
    filtro = np.array([[True, False], [False, True], [False, True]])
    dec = tese.DecisorTese(v_cons=np.full((3, 2), 12.0), v_base=np.full((3, 2), 15.0), v_venda=np.full((3, 2), 15.0),
                           aplicavel=np.ones((3, 2), dtype=bool), preco_sinal=preco, filtro_compra=filtro)
    r = rodar(preco, dec, n=2)
    # mês 0: só T0 (teto 100/2 = 50): 5 ações; mês 1: T0 fora do filtro fica sem caixa; caixa 50 + 100 = 150,
    # patrimônio 200, teto 100: T1 recebe 100 (10 ações)
    assert r.selecionados_por_periodo["P0"] == ["T0"]
    assert r.selecionados_por_periodo["P1"] == ["T1"]
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 5.0, "T1": 10.0})
    assert r.historico["vendas_realizada_periodo"].tolist() == [0, 0, 1]
    assert "T0" not in r.holdings_por_periodo["P2"]


# ---------------------------------------------------------------------------
# Réguas: a CX de cada variante e o H_ord (seção 8.2)
# ---------------------------------------------------------------------------


def _painel_dos_grupos(T=4):
    """
    T0 nos dois grupos; T1 (a X) só no grupo sem confiança nos meses 0–1 (D = 29/5) e fora de ordem nos meses 2–3; T2
    só no sem confiança (L = 20/17); T3 fora de ordem; T4 com k = 1; T5 nos dois grupos, mas classe não escolhida
    (fora do universo de 1 classe por empresa). P = 10.
    """
    v = Valores(T, 6)
    v.por(0, LR=(14, 16, 18), GORDON=(16, 18, 20))  # V_I = (15, 17, 19); D = 18/16, L = 4/17
    v.por(1, slice(0, 2), LR=(4, 5, 6), GORDON=(26, 29, 32))
    v.por(1, slice(2, None), LR=(17, 16, 18), GORDON=(16, 18, 20))
    v.por(2, LR=(14, 16, 34), GORDON=(16, 18, 36))
    v.por(3, LR=(17, 16, 18), GORDON=(16, 18, 20))
    v.por(4, LR=(14, 16, 18))
    v.por(5, LR=(14, 16, 18), GORDON=(16, 18, 20))
    escolhidos = np.ones((T, 6), dtype=bool)
    escolhidos[:, 5] = False
    preco = np.full((T, 6), 10.0)
    return ContextoFalso(v.vj(preco), escolhidos), preco


def test_cx_de_cada_variante_sorteia_so_no_grupo_dela():
    """
    A `CX_<variante>` sorteia as compras no grupo elegível da mesma variante (seção 8.2): a máscara da CX com confiança
    não tem a X, a da CX sem confiança tem (nos meses em que ela está no grupo), as duas só com a classe escolhida; e
    o `DecisorEspelho` com essas máscaras, em várias sementes, nunca abre posição fora do grupo do mês.
    """
    ctx, preco = _painel_dos_grupos()
    com = estudo.variante_combinada("com_confianca", "base")
    sem = estudo.variante_combinada("sem_confianca", "base")
    cx_com, cx_sem = estudo.variante_espelho(com), estudo.variante_espelho(sem)
    assert cx_com.chave == "CX_" + com.chave and cx_com.espelho_de == com.chave
    assert cx_sem.chave == "CX_" + sem.chave and cx_sem.espelho_de == sem.chave
    assert cx_com.chave != cx_sem.chave
    m_com, m_sem = cx_com.mascara(ctx), cx_sem.mascara(ctx)
    esperado_com = np.zeros((4, 6), dtype=bool)
    esperado_com[:, 0] = True  # só T0 (T5 está no grupo, mas não é a classe escolhida)
    esperado_sem = esperado_com.copy()
    esperado_sem[:2, 1] = True  # a X, só nos meses 0–1
    esperado_sem[:, 2] = True
    np.testing.assert_array_equal(m_com, esperado_com)
    np.testing.assert_array_equal(m_sem, esperado_sem)
    agenda = tese.Agenda(vendas=np.array([0, 1, 1, 1]), posicoes=np.array([2, 2, 2, 2]), fracao=np.ones(4))
    d = dados(preco)
    for mascara in (m_com, m_sem):
        for seed in range(10):
            r = portfolio.simular_carteira_tese(d, mascara, tese.DecisorEspelho(agenda), n=2, m=100.0, seed=seed,
                                                guardar_holdings=True)
            antes = set()
            for t, p in enumerate(r.periodos):
                agora = set(r.holdings_por_periodo[p])
                novas = agora - antes  # posições abertas no mês (o sorteio)
                assert all(mascara[t, int(tk[1:])] for tk in novas), (seed, p, novas)
                antes = agora


def test_cx_do_h_continua_entre_as_avaliaveis_pelo_metodo():
    """A `CX_` de uma variante do H continua a sortear entre as avaliáveis pelo método (nº224), com a classe escolhida."""
    v = Valores(1, 3)
    v.por(0, LR=(14, 16, 18))
    v.por(1, GORDON=(14, 16, 18))
    v.por(2, LR=(14, 16, 18), GORDON=(14, 16, 18))
    ctx = ContextoFalso(v.vj(np.full((1, 3), 10.0)), escolhidos=[[True, True, False]])
    assert estudo.variante_espelho(estudo.variante_tese("LR", "base")).mascara(ctx).tolist() == [[True, False, False]]
    assert estudo.variante_espelho(estudo.variante_tese("GORDON", "base")).mascara(ctx).tolist() == [[False, True, False]]


def test_h_ord_so_compra_com_os_cenarios_do_metodo_em_ordem():
    """
    H_ord (seção 8.2, nº232): o método só compra (abre ou reforça) a empresa no mês em que os 3 cenários dele estão em
    ordem; a posição que sai de ordem é mantida, sem caixa e sem venda. O H sem a ordem compra a mesma empresa fora de
    ordem.
    """
    T = 3
    v = Valores(T, 2)
    v.por(0, 0, LR=(15, 14, 20))  # mês 0: V_cons > V_base (margem 1 − 10/15 = 1/3)
    v.por(0, slice(1, None), LR=(15, 16, 20))  # em ordem
    v.por(1, slice(0, 2), LR=(12, 14, 16))  # em ordem (margem 1 − 10/12 = 1/6)
    v.por(1, 2, LR=(17, 16, 20))  # mês 2: fora de ordem
    preco = np.full((T, 2), 10.0)
    ctx = ContextoFalso(v.vj(preco))
    d = dados(preco)

    def rodar_variante(variante):
        return portfolio.simular_carteira_tese(d, variante.mascara(ctx), variante.selecionar(ctx), n=2, m=100.0,
                                               seed=0, guardar_holdings=True)

    h = rodar_variante(estudo.variante_tese("LR", "base", ordem=False))
    assert h.selecionados_por_periodo["P0"] == ["T0", "T1"]  # o H compra T0 fora de ordem (a maior margem)
    h_ord = estudo.variante_tese("LR", "base", ordem=True)
    np.testing.assert_array_equal(h_ord.selecionar(ctx).filtro_compra, [[False, True], [True, True], [True, False]])
    r = rodar_variante(h_ord)
    # mês 0: só T1 (teto 100/2 = 50): 5 ações; caixa 50
    # mês 1: caixa 150, patrimônio 200, teto 100: T1 recebe 50 (até o teto) e T0 100; caixa 0
    # mês 2: T1 fora de ordem fica com 10 ações sem caixa; caixa 100, patrimônio 300, teto 150: T0 recebe 50
    assert r.selecionados_por_periodo["P0"] == ["T1"]
    assert r.selecionados_por_periodo["P1"] == ["T1", "T0"]
    assert r.selecionados_por_periodo["P2"] == ["T0"]
    assert r.holdings_por_periodo["P0"] == pytest.approx({"T1": 5.0})
    assert r.holdings_por_periodo["P1"] == pytest.approx({"T0": 10.0, "T1": 10.0})
    assert r.holdings_por_periodo["P2"] == pytest.approx({"T0": 15.0, "T1": 10.0})
    assert r.historico["vendas_regra_periodo"].sum() == 0


def test_decisor_sem_filtro_de_compra_e_o_do_h():
    """`filtro_compra=None` (ou um filtro que não barra ninguém) dá a trajetória do `DecisorTese` do H de hoje."""
    T, K = 16, 6
    t = np.arange(T)[:, None]
    k = np.arange(K)[None, :]
    preco = 10.0 + 4.0 * np.sin(t / 2.0 + k)  # entre 6 e 14: compras (P < 12) e vendas (P ≥ 13,5)
    aplic = np.ones((T, K), dtype=bool)
    aplic[13:, 1] = False  # tese quebrada pela matriz
    args = dict(v_cons=np.full((T, K), 12.0), v_base=np.full((T, K), 13.5), v_venda=np.full((T, K), 13.5),
                aplicavel=aplic, preco_sinal=preco)
    hoje = rodar(preco, tese.DecisorTese(**args), n=3)
    assert hoje.historico["compras_novas_periodo"].sum() > 0  # T0 no mês 0: P = 10 < 12
    for filtro in (None, np.ones((T, K), dtype=bool)):
        r = rodar(preco, tese.DecisorTese(**args, filtro_compra=filtro), n=3)
        pd.testing.assert_frame_equal(r.historico, hoje.historico)
        assert r.holdings_por_periodo == hoje.holdings_por_periodo
        assert r.vendas == hoje.vendas


# ---------------------------------------------------------------------------
# Variantes (seções 8.1 e 8.3)
# ---------------------------------------------------------------------------


def test_quatro_variantes_com_as_familias_certas():
    """
    {com, sem confiança} × {venda no V_base, no V_otim} (seção 8.1), deterministas, no motor de tese, nas famílias
    `combinado_base` e `combinado_otimista` (seção 8.3); a máscara é o universo com 1 classe por empresa (o grupo vai
    no decisor).
    """
    ctx, _ = _painel_dos_grupos()
    familias = {"base": "combinado_base", "otimista": "combinado_otimista"}
    chaves = set()
    for selecao in ("com_confianca", "sem_confianca"):
        for venda in ("base", "otimista"):
            v = estudo.variante_combinada(selecao, venda)
            assert (v.selecao, v.venda, v.mecanismo, v.deterministico) == (selecao, venda, "tese", True)
            assert v.familia == familias[venda]
            np.testing.assert_array_equal(v.mascara(ctx), ctx.mascara(apenas_escolhidos=True))
            chaves.add(v.chave)
    assert len(chaves) == 4
    assert callable(estudo.Contexto.valor_combinado)


def test_selecionar_monta_o_decisor_do_valor_combinado():
    """
    O decisor de cada variante (seções 4 e 5): compra pelo V_cons,I (teto de margem de 90%), quebra pelo V_base,I,
    vende no V_base,I ou no V_otim,I, avalia com k ≥ 2, filtra a entrada pelo grupo da variante e compara com o preço.
    """
    ctx, _ = _painel_dos_grupos()
    vc = ctx.valor_combinado()
    for selecao in ("com_confianca", "sem_confianca"):
        confianca = selecao == "com_confianca"
        for venda in ("base", "otimista"):
            for dec in (estudo.variante_combinada(selecao, venda).selecionar(ctx),
                        tese.decisor_combinado(vc, venda=venda, confianca=confianca)):
                assert isinstance(dec, tese.DecisorTese)
                np.testing.assert_array_equal(dec.v_cons, vc.valores["conservador"])
                np.testing.assert_array_equal(dec.v_base, vc.valores["base"])
                np.testing.assert_array_equal(dec.v_venda, vc.valores[venda])
                np.testing.assert_array_equal(dec.aplicavel, vc.k >= 2)
                np.testing.assert_array_equal(dec.filtro_compra, vc.grupo(confianca))
                np.testing.assert_array_equal(dec.preco_sinal, vc.preco)
                assert dec.teto_margem == pytest.approx(0.90)
