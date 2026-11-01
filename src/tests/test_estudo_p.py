"""
Testes da implementação do P (nº274), além dos de especificação (`test_estudo_p_spec.py`): os achados da verificação
(o resíduo de arredondamento do passo (ii) da alocação 1/n, do T; o papel renomeado nas leituras descritivas, do V1).
"""
import numpy as np
import pytest

from engine import deslistagem, estudo, portfolio


def test_residuo_do_passo_i_nao_vira_micro_ordem_no_passo_ii():
    """O passo (i) que enche o alvo deixa um resíduo de ponto flutuante; ele não pode ir à candidata acima do alvo."""
    for caixa in (0.1 + 0.2, 1e6 / 3, 123456.789, 3000.0 * 7 / 11):
        # A (aberta, candidata) vale 2·caixa e B (nova) 0: n = 2, alvo = 1,5·caixa; B cabe inteira no passo (i)
        partes = portfolio.alocar_1n(caixa, 3 * caixa, np.array([2 * caixa, 0.0]), [0, 1])
        assert partes[0] == 0.0          # nenhuma micro-ordem na candidata acima do alvo
        assert partes[1] == pytest.approx(caixa, rel=1e-12)
    # caso achado numa busca: o passo (i) deixa 1,1e-12 de resíduo (acima da tolerância antiga de 1e-12), que viraria
    # micro-ordem em cada uma das 5 candidatas; o resultado tem de ser só o do passo (i)
    valores, caixa = np.array([0.0, 997.28, 973.9, 943.68, 878.87]), 1298.28
    patrimonio = float(valores.sum()) + caixa
    partes = portfolio.alocar_1n(caixa, patrimonio, valores, [0, 1, 2, 3, 4])
    assert np.array_equal(partes, portfolio.alocar_com_teto(caixa, patrimonio / 5 - valores))


def _dados_renomeado(inicio_novo: int = 5):
    """T = 10, K = 2: o papel 0 vive em 0..4 e é renomeado (a) para o papel 1, que vive de `inicio_novo` a 9."""
    T, K = 10, 2
    presente = np.zeros((T, K), dtype=bool)
    presente[:5, 0] = True
    presente[inicio_novo:, 1] = True
    preco = np.where(presente, 10.0, 0.0)
    zeros = np.zeros((T, K))
    return portfolio.DadosPainelVetorizado(
        periodos=[f"2001-{m:02d}" for m in range(1, T + 1)], tickers=["AAAA3", "BBBB3"], presente=presente, preco=preco,
        dividendo_por_acao=zeros, fator_continuidade=np.ones((T, K)), preco_negociado=presente.copy(),
        tipo_saida=np.array([deslistagem.RENOMEADO, ""], dtype=object), sucessor=np.array([1, -1]))


def _migrou(t):
    """A carteira tinha o papel 0 até o mês 4 e o 1 a partir do 5 (a migração do motor no mês seguinte ao último preço)."""
    return {0} if t <= 4 else {1}


def test_segmentos_sem_renomeacao_e_um_trecho():
    d = _dados_renomeado()
    assert estudo._segmentos_da_posicao(d, 0, 1, 3, _migrou) == [(0, 1, 3)]
    assert estudo._segmentos_da_posicao(d, 1, 6, 9, _migrou) == [(1, 6, 9)]


@pytest.mark.parametrize("inicio_novo", [5, 4, 3])
def test_segmentos_do_papel_renomeado_cortam_no_ultimo_preco_do_antigo(inicio_novo):
    """
    Comprado no mês 2 como AAAA3 e mantido como BBBB3 até o 9: o antigo até o último preço dele (4) e o novo a partir do
    5, o mês da migração no motor — mesmo quando o novo começa a ser listado antes (4 ou 3; V1 da nº274, rodada 2).
    """
    d = _dados_renomeado(inicio_novo)
    assert estudo._segmentos_da_posicao(d, 1, 2, 9, _migrou) == [(0, 2, 4), (1, 5, 9)]


def test_compra_direta_do_novo_nao_encadeia_o_antigo():
    """O novo comprado direto no mês 3, com o antigo ainda listado e fora da carteira: um trecho só."""
    d = _dados_renomeado(3)
    assert estudo._segmentos_da_posicao(d, 1, 3, 9, lambda t: {1} if t >= 3 else set()) == [(1, 3, 9)]
