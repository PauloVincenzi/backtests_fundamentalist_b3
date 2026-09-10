"""
Repetição do motor de simulação N vezes com sorteios independentes, para
que o baseline aleatório (estudos A, B, C) seja uma distribuição e não um
único sorteio de sorte (ver DECISOES.md: 500 simulações como padrão).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import portfolio


def rodar_monte_carlo(
    dados: portfolio.DadosPainelVetorizado,
    mascara_universo: np.ndarray,
    selecionar,
    n: int,
    m: float,
    n_sims: int = 500,
    seed_base: int = 42,
    reinvestir_dividendos: bool = True,
) -> pd.DataFrame:
    """
    Roda n_sims simulações independentes (seeds seed_base, seed_base+1, ...)
    e retorna um DataFrame longo: index=periodo, coluna 'sim' identifica a
    simulação -- pronto para agregação (mediana, percentil 10/90). Nenhuma
    das simulações guarda a composição completa da carteira (guardar_holdings
    fica False aqui por performance); para isso, rode uma simulação
    ilustrativa separada com `portfolio.simular_carteira(..., guardar_holdings=True)`.
    """
    linhas = []
    for i in range(n_sims):
        seed = seed_base + i
        resultado = portfolio.simular_carteira(
            dados,
            mascara_universo,
            selecionar,
            n,
            m,
            seed,
            reinvestir_dividendos=reinvestir_dividendos,
            guardar_holdings=False,
        )
        hist = resultado.historico.copy()
        hist["sim"] = i
        linhas.append(hist)
    return pd.concat(linhas)


def agregar_distribuicao(resultados_mc: pd.DataFrame, coluna: str = "valor_carteira") -> pd.DataFrame:
    """Mediana, p10 e p90 de `coluna` por período, entre todas as simulações."""
    agrupado = resultados_mc.groupby("periodo")[coluna]
    return pd.DataFrame(
        {
            "mediana": agrupado.median(),
            "p10": agrupado.quantile(0.10),
            "p90": agrupado.quantile(0.90),
        }
    )
