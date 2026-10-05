"""
Regras de seleção de carteira -- a única parte do motor que muda entre os
estudos A, B, C, ... (e os que vierem depois, como F em diante: valuation).

Operam sobre índices inteiros (posição do ativo no vetor `dados.tickers`
de portfolio.py), não sobre DataFrames -- é o que permite que o motor
vetorizado rode 500 simulações Monte Carlo em segundos em vez de minutos.
Tudo o resto (avançar no tempo, comprar, reinvestir dividendo, tratar
deslistagem, medir performance) é compartilhado e vive em portfolio.py.
"""
from __future__ import annotations

import numpy as np


def selecionar_aleatorio(
    idx_disponiveis: np.ndarray, n: int, rng: np.random.Generator, periodo: str | None = None
) -> np.ndarray:
    """
    Sorteia até n índices do universo elegível do período, sem reposição
    dentro do mesmo período (mas o mesmo ativo pode ser sorteado de novo em
    períodos futuros -- isso só aumenta a posição já existente naquele
    ativo, ver portfolio.py).

    Usada por A (universo = tudo), B (universo = 1 setor), C (universo =
    bucket crescimento/dividendos) e D (universo = tudo, com trimestres
    "caro" zerados) -- a diferença entre os quatro estudos está só em
    qual máscara de universo chega até aqui (ver
    universe.construir_universos + portfolio.construir_mascara_universo).

    `periodo` : não usado por esta função -- existe só para manter a
    mesma assinatura de `selecionar_top_n_ranking` (Estudo E), que
    `portfolio.simular_carteira` chama de forma genérica (decisão nº42).
    """
    if len(idx_disponiveis) == 0:
        return np.array([], dtype=int)
    k = min(n, len(idx_disponiveis))
    return rng.choice(idx_disponiveis, size=k, replace=False)


def selecionar_top_n_ranking(
    idx_disponiveis: np.ndarray,
    n: int,
    rng: np.random.Generator,
    periodo: str,
    *,
    ranking_por_periodo: dict[str, np.ndarray],
    empresa_por_indice: np.ndarray | None = None,
    desempate_por_periodo: dict[str, np.ndarray] | None = None,
) -> np.ndarray:
    """
    Estudo E: seleciona os n índices mais bem colocados no ranking de uma
    métrica de valuation, dentre os disponíveis naquele período -- sem
    nenhum sorteio (`rng` não é usado, mantido só pela assinatura comum
    com `selecionar_aleatorio`, que é quem `portfolio.simular_carteira`
    espera).

    `ranking_por_periodo[periodo]` é um array `[K]` (mesma ordem de
    `dados.tickers`) com a **forma de ranking** da métrica, um rendimento em
    que maior é melhor (E/P no lugar do P/L, EBITDA/EV no lugar do
    EV/EBITDA... -- `valuation`, decisão nº179), então esta função nunca
    precisa saber a direção de nenhuma métrica e um numerador negativo cai
    naturalmente no fim do ranking. `NaN` nunca é
    selecionável -- um ativo elegível no período (`idx_disponiveis`) mas
    sem o dado específico desta métrica naquele trimestre (ex.: P_L
    ausente) é excluído desta seleção, não substituído por 0 ou por outro
    ativo aleatório (mesma disciplina de "nunca imputar" das decisões
    nº10/19/37).

    Dedupe por empresa **depois** do ranking (opção da decisão nº161):
    `empresa_por_indice` (`[K]`) faz pular um índice cuja empresa já entrou;
    `desempate_por_periodo` (`periodo -> [K]`, ex. volume de 12 meses) desempata
    valores iguais da métrica (maior primeiro) antes da ordem do índice.
    `None` nos dois = o comportamento original.

    Uso real: uma `functools.partial(selecionar_top_n_ranking,
    ranking_por_periodo=...)` fixando o dict antes de passar para
    `monte_carlo.rodar_monte_carlo`/`portfolio.simular_carteira`.
    """
    if len(idx_disponiveis) == 0:
        return np.array([], dtype=int)
    valores = ranking_por_periodo[periodo][idx_disponiveis]
    validos = idx_disponiveis[~np.isnan(valores)]
    if len(validos) == 0:
        return np.array([], dtype=int)
    valores_validos = ranking_por_periodo[periodo][validos]
    if desempate_por_periodo is not None:
        desempate = np.nan_to_num(desempate_por_periodo[periodo][validos], nan=-np.inf)
        ordem = np.lexsort((validos, -desempate, -valores_validos))
    else:
        ordem = np.argsort(-valores_validos, kind="stable")  # maior valor orientado primeiro; estável = desempate determinístico
    ordenados = validos[ordem]
    if empresa_por_indice is None:
        return ordenados[: min(n, len(ordenados))]
    escolhidos, vistas = [], set()
    for i in ordenados:
        empresa = empresa_por_indice[i]
        if empresa in vistas:
            continue
        vistas.add(empresa)
        escolhidos.append(int(i))
        if len(escolhidos) == n:
            break
    return np.asarray(escolhidos, dtype=int)
