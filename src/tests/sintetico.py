"""
Dados sintéticos de resposta conhecida para os testes de caracterização do
núcleo (decisão nº156). Constroem `DadosPainelVetorizado` direto, sem passar
pela camada de dados — é isso que deixa estes testes valerem antes e depois da
troca da fonte de dado.
"""
from __future__ import annotations

import numpy as np

from engine import portfolio


def dados(preco, dividendo=None, presente=None, fator=None, periodos=None, tickers=None, **extras):
    preco = np.asarray(preco, dtype=float)
    T, K = preco.shape
    return portfolio.DadosPainelVetorizado(
        periodos=list(periodos) if periodos is not None else [f"P{t}" for t in range(T)],
        tickers=list(tickers) if tickers is not None else [f"T{k}" for k in range(K)],
        presente=np.ones((T, K), dtype=bool) if presente is None else np.asarray(presente, dtype=bool),
        preco=preco,
        dividendo_por_acao=np.zeros((T, K)) if dividendo is None else np.asarray(dividendo, dtype=float),
        fator_continuidade=np.ones((T, K)) if fator is None else np.asarray(fator, dtype=float),
        **extras,
    )


def selecionar_primeiros(idx, n, rng, periodo):
    """Seleção determinística: os n primeiros índices disponíveis."""
    return np.asarray(idx[:n], dtype=int)


def selecionar_por_periodo(mapa: dict):
    """Seleção determinística por período: `mapa[periodo]` = índices escolhidos (filtrados pelos disponíveis)."""

    def selecionar(idx, n, rng, periodo):
        disponiveis = set(int(i) for i in idx)
        return np.asarray([i for i in mapa.get(periodo, []) if i in disponiveis], dtype=int)

    return selecionar


def painel_aleatorio(T=12, K=8, seed=7, com_dividendo=True, com_deslistagem=True):
    """Matrizes plausíveis (preço com passeio aleatório, dividendo esparso, 1 deslistagem) para testes de propriedade."""
    rng = np.random.default_rng(seed)
    retornos = rng.normal(0.01, 0.08, size=(T, K))
    preco = 10.0 * np.cumprod(1.0 + retornos, axis=0)
    dividendo = np.where(rng.random((T, K)) < 0.15, preco * 0.02, 0.0) if com_dividendo else np.zeros((T, K))
    presente = np.ones((T, K), dtype=bool)
    if com_deslistagem:
        presente[T // 2:, K - 1] = False
        preco[T // 2:, K - 1] = 0.0
        dividendo[T // 2:, K - 1] = 0.0
    return dados(preco, dividendo=dividendo, presente=presente)
