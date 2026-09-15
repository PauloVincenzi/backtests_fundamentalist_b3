"""
Repetição do motor de simulação N vezes com sorteios independentes, para
que o baseline aleatório (estudos A, B, C) seja uma distribuição e não um
único sorteio de sorte (ver DECISOES.md: 500 simulações como padrão).
"""
from __future__ import annotations

from typing import Callable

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
    remunerar_caixa_cdi: np.ndarray | None = None,
    motor: Callable[..., portfolio.ResultadoSimulacao] = portfolio.simular_carteira,
    motor_kwargs: dict | None = None,
) -> pd.DataFrame:
    """
    Roda n_sims simulações independentes (seeds seed_base, seed_base+1, ...)
    e retorna um DataFrame longo: index=periodo, coluna 'sim' identifica a
    simulação -- pronto para agregação (mediana, percentil 10/90). Nenhuma
    das simulações guarda a composição completa da carteira (guardar_holdings
    fica False aqui por performance); para isso, rode uma simulação
    ilustrativa separada com `motor(..., guardar_holdings=True)`.

    `remunerar_caixa_cdi` : repassado direto para `motor` -- ver
    `portfolio.simular_carteira` (Estudo D, DECISOES.md decisão nº39).
    `None` (padrão) preserva o comportamento de A/B/C.

    `motor` : qual função de simulação usar -- `portfolio.simular_carteira`
    (nunca vende, o padrão, usada por A-E) ou
    `portfolio.simular_carteira_rotativa` (vende ao sair do critério +
    imposto de ganho de capital, usada pelo Estudo F). **Generalizado na
    sessão em que F foi construído** (DECISOES.md, decisão nº49): antes
    disso a chamada a `portfolio.simular_carteira` estava hardcoded aqui, e
    duplicar todo o loop/agregação de Monte Carlo dentro de um
    `rodar_monte_carlo_rotativo` à parte teria violado a regra de ouro do
    projeto ("um motor, muitos estudos" -- ver CLAUDE.md). As duas funções
    de simulação já compartilham a assinatura posicional
    `(dados, mascara_universo, selecionar, n, m, seed)` e os kwargs
    `reinvestir_dividendos`, `guardar_holdings`, `remunerar_caixa_cdi` (este
    último só depois de decisão nº49 portar o parâmetro para
    `simular_carteira_rotativa` também) -- o que sobra de específico de
    `simular_carteira_rotativa` (`aliquota_ganho_capital`) passa por
    `motor_kwargs`, sem forçar `simular_carteira` a aceitar um parâmetro que
    não usa.

    `motor_kwargs` : dict de kwargs extras específicos de `motor`, repassado
    via `**motor_kwargs` em cada simulação -- ex.:
    `motor_kwargs={"aliquota_ganho_capital": 0.15}` para
    `simular_carteira_rotativa`. `None` (padrão) equivale a `{}`.
    """
    extras = motor_kwargs or {}
    linhas = []
    for i in range(n_sims):
        seed = seed_base + i
        resultado = motor(
            dados,
            mascara_universo,
            selecionar,
            n,
            m,
            seed,
            reinvestir_dividendos=reinvestir_dividendos,
            guardar_holdings=False,
            remunerar_caixa_cdi=remunerar_caixa_cdi,
            **extras,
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
