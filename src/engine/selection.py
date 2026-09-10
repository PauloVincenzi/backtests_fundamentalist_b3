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


def selecionar_aleatorio(idx_disponiveis: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    """
    Sorteia até n índices do universo elegível do período, sem reposição
    dentro do mesmo período (mas o mesmo ativo pode ser sorteado de novo em
    períodos futuros -- isso só aumenta a posição já existente naquele
    ativo, ver portfolio.py).

    Usada por A (universo = tudo), B (universo = 1 setor) e C (universo =
    bucket crescimento/dividendos) -- a diferença entre os três estudos
    está só em qual máscara de universo chega até aqui (ver
    universe.construir_universos + portfolio.construir_mascara_universo).
    """
    if len(idx_disponiveis) == 0:
        return np.array([], dtype=int)
    k = min(n, len(idx_disponiveis))
    return rng.choice(idx_disponiveis, size=k, replace=False)
