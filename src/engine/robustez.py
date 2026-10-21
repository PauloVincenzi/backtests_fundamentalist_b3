"""
Inferência estatística dos estudos (decisão nº192; substitui as técnicas da
nº49 no relatório).

## O que se testa

A pergunta de cada comparação é se a estratégia rende mais que uma referência
(CDI, Ibovespa, o aleatório A ou a rotação sorteada) na mesma janela. A
estatística é o **excesso de log-retorno mensal**,
d_t = log(1 + r_estratégia,t) − log(1 + r_referência,t), resumido pela média
anualizada 12·d̄ (a diferença de CAGR fica como estimativa pontual). Retornos
mensais de um backtest são dependentes no tempo; o desenho abaixo respeita
isso em todos os passos.

## As peças

1. **Bootstrap estacionário** (Politis & Romano, 1994): blocos de comprimento
   geométrico com média de 12 meses, circulares (`indices_bootstrap_estacionario`).
   Os mesmos índices servem a todas as séries de um estudo: a distribuição
   bootstrap é conjunta, o que o Romano-Wolf exige.
2. **Teste studentizado com H0 imposta** (`teste_excesso`): t = d̄ / ep_HAC,
   com o erro de Newey-West (12 defasagens, núcleo de Bartlett); em cada
   réplica, t* = (d̄* − d̄) / ep*_HAC — a centragem em d̄ impõe a hipótese nula
   (excesso zero) na distribuição de referência. p unilateral (H1: estratégia
   > referência) = (1 + #{t* ≥ t}) / (1 + B).
3. **Conferência**: o t de Newey-West com p pela normal.
4. **Intervalos de confiança** de 90% e 95% do excesso anualizado pelo
   percentil-t: [d̄ − q*(1−α/2)·ep, d̄ − q*(α/2)·ep] × 12.
5. **Comparações múltiplas**: Romano-Wolf stepdown (2005), max-t, sobre a
   matriz conjunta de t* (`romano_wolf`); Holm sobre os p brutos como
   conferência simples (`holm`). Nenhum dos dois é menos conservador que o p
   bruto.
6. **Aleatorização** (`p_aleatorizacao`): uma estratégia determinística contra
   a distribuição de CAGR das simulações de uma referência aleatória: p =
   (1 + #{simulações ≥ estratégia}) / (1 + n_sims), e o percentil.
7. **Poder** (`minimo_detectavel`): o menor excesso anualizado que o teste
   detecta com 80% de poder a 5% unilateral, pela aproximação normal com o
   erro HAC.

Quem monta as famílias e as janelas é `estudo.tabela_robustez`.
"""
from __future__ import annotations

from statistics import NormalDist

import numpy as np

N_BOOTSTRAP = 10_000
BLOCO_MEDIO = 12  # meses (média do comprimento geométrico dos blocos)
DEFASAGENS_NW = 12
MESES_POR_ANO = 12
_NORMAL = NormalDist()


def excesso_log(retornos_estrategia, retornos_referencia) -> np.ndarray:
    """d_t = log(1 + r_estratégia,t) − log(1 + r_referência,t)."""
    return np.log1p(np.asarray(retornos_estrategia, dtype=float)) - np.log1p(np.asarray(retornos_referencia, dtype=float))


def indices_bootstrap_estacionario(n_periodos: int, n_bootstrap: int, bloco_medio: float = BLOCO_MEDIO,
                                   rng: np.random.Generator | None = None) -> np.ndarray:
    """
    `[n_bootstrap, n_periodos]` índices do bootstrap estacionário (Politis &
    Romano, 1994): cada réplica começa num ponto ao acaso; a cada passo, com
    probabilidade 1/`bloco_medio` abre um bloco novo num ponto ao acaso, senão
    segue para o período seguinte, dando a volta no fim da série (circular).
    """
    rng = rng if rng is not None else np.random.default_rng(42)
    T, B = int(n_periodos), int(n_bootstrap)
    idx = np.empty((B, T), dtype=np.int64)
    if T == 0:
        return idx
    inicios = rng.integers(0, T, size=(B, T))
    novo = rng.random((B, T)) < 1.0 / bloco_medio
    idx[:, 0] = inicios[:, 0]
    for t in range(1, T):
        idx[:, t] = np.where(novo[:, t], inicios[:, t], (idx[:, t - 1] + 1) % T)
    return idx


def erro_padrao_hac(x: np.ndarray, defasagens: int = DEFASAGENS_NW) -> np.ndarray:
    """
    Erro-padrão da média por Newey-West (núcleo de Bartlett), ao longo do
    último eixo: sqrt(variância de longo prazo / T). Aceita uma série `[T]` ou
    uma matriz de réplicas `[B, T]`.
    """
    x = np.asarray(x, dtype=float)
    T = x.shape[-1]
    xc = x - x.mean(axis=-1, keepdims=True)
    lrv = np.einsum("...t,...t->...", xc, xc) / T
    for l in range(1, min(defasagens, T - 1) + 1):
        gama = np.einsum("...t,...t->...", xc[..., l:], xc[..., :-l]) / T
        lrv = lrv + 2.0 * (1.0 - l / (defasagens + 1.0)) * gama
    return np.sqrt(np.maximum(lrv, 0.0) / T)


def minimo_detectavel(ep_anual: float, alfa: float = 0.05, poder: float = 0.80) -> float:
    """Menor excesso anualizado detectável com `poder` a `alfa` unilateral: (z(1−α) + z(poder)) · ep."""
    return float((_NORMAL.inv_cdf(1 - alfa) + _NORMAL.inv_cdf(poder)) * ep_anual)


def teste_excesso(d: np.ndarray, indices: np.ndarray, defasagens: int = DEFASAGENS_NW) -> dict:
    """
    Teste do excesso médio `d` (`[T]`, sem NaN) contra zero, com H1: excesso > 0.
    `indices`: `[B, T]` do bootstrap estacionário (os mesmos para todas as
    séries que entram juntas no Romano-Wolf). Devolve a estimativa e o erro
    anualizados, o t de Newey-West e os dois p (bootstrap e normal), os IC de
    90% e 95% (percentil-t), o mínimo detectável e `t_estrela` (a distribuição
    nula, `[B]`, para o Romano-Wolf).
    """
    d = np.asarray(d, dtype=float)
    T = len(d)
    B = indices.shape[0]
    vazio = {"excesso_anual": np.nan, "ep_anual": np.nan, "t": np.nan, "p_bootstrap": np.nan, "p_nw": np.nan,
             "ic90": (np.nan, np.nan), "ic95": (np.nan, np.nan), "minimo_detectavel": np.nan,
             "t_estrela": np.full(B, np.nan), "n_periodos": T}
    if T < 3 or indices.shape[1] != T:
        return vazio
    media = float(d.mean())
    ep = float(erro_padrao_hac(d, defasagens))
    if not np.isfinite(ep) or ep <= 0:
        return {**vazio, "excesso_anual": MESES_POR_ANO * media}
    t = media / ep
    amostras = d[indices]
    ep_b = erro_padrao_hac(amostras, defasagens)
    with np.errstate(invalid="ignore", divide="ignore"):
        t_estrela = (amostras.mean(axis=1) - media) / ep_b
    t_estrela = np.where(np.isfinite(t_estrela), t_estrela, 0.0)
    q = np.quantile(t_estrela, [0.025, 0.05, 0.95, 0.975])
    ic = lambda inf, sup: (MESES_POR_ANO * (media - sup * ep), MESES_POR_ANO * (media - inf * ep))  # noqa: E731
    return {
        "excesso_anual": MESES_POR_ANO * media,
        "ep_anual": MESES_POR_ANO * ep,
        "t": t,
        "p_bootstrap": float((1 + np.sum(t_estrela >= t)) / (1 + B)),
        "p_nw": float(1.0 - _NORMAL.cdf(t)),
        "ic90": ic(q[1], q[2]),
        "ic95": ic(q[0], q[3]),
        "minimo_detectavel": minimo_detectavel(MESES_POR_ANO * ep),
        "t_estrela": t_estrela,
        "n_periodos": T,
    }


def romano_wolf(t_obs, t_estrela) -> np.ndarray:
    """
    p ajustado de Romano-Wolf (stepdown, max-t; Romano & Wolf, 2005) de uma
    família: `t_obs` `[S]` e a distribuição nula conjunta `t_estrela` `[B, S]`
    (os mesmos índices de bootstrap em todas as colunas). Hipóteses em ordem
    decrescente de t; o p da k-ésima usa o máximo de t* sobre as que ainda não
    foram rejeitadas, e a sequência é feita monótona. Hipótese com t NaN fica
    fora da família (p NaN).
    """
    t_obs = np.asarray(t_obs, dtype=float)
    t_estrela = np.asarray(t_estrela, dtype=float).reshape(-1, len(t_obs))
    B = t_estrela.shape[0]
    p = np.full(len(t_obs), np.nan)
    validas = np.flatnonzero(np.isfinite(t_obs))
    ordem = validas[np.argsort(-t_obs[validas], kind="stable")]
    anterior = 0.0
    for k, s in enumerate(ordem):
        maximo = t_estrela[:, ordem[k:]].max(axis=1)
        anterior = max(anterior, float((1 + np.sum(maximo >= t_obs[s])) / (1 + B)))
        p[s] = anterior
    return p


def holm(p_brutos) -> np.ndarray:
    """p ajustado de Holm-Bonferroni (NaN fica fora da família)."""
    p_brutos = np.asarray(p_brutos, dtype=float)
    p = np.full(len(p_brutos), np.nan)
    validas = np.flatnonzero(np.isfinite(p_brutos))
    m = len(validas)
    ordem = validas[np.argsort(p_brutos[validas], kind="stable")]
    anterior = 0.0
    for k, s in enumerate(ordem):
        anterior = max(anterior, min(1.0, (m - k) * p_brutos[s]))
        p[s] = anterior
    return p


def p_aleatorizacao(valor: float, distribuicao) -> tuple[float, float]:
    """
    Estratégia determinística contra a distribuição de uma referência aleatória
    (CAGR de cada simulação): p = (1 + #{simulações ≥ valor}) / (1 + n) e o
    percentil do valor (fração das simulações abaixo dele).
    """
    dist = np.asarray(distribuicao, dtype=float)
    dist = dist[np.isfinite(dist)]
    if not np.isfinite(valor) or len(dist) == 0:
        return np.nan, np.nan
    return float((1 + np.sum(dist >= valor)) / (1 + len(dist))), float(np.mean(dist < valor))


def _cagr_de_retornos(retornos: np.ndarray, periodos_por_ano: int = MESES_POR_ANO) -> float:
    """CAGR de uma série de retornos (não de níveis): `prod(1+r) ** (períodos por ano / T) - 1`."""
    T = len(retornos)
    if T == 0:
        return np.nan
    fator_total = np.prod(1.0 + np.asarray(retornos, dtype=float))
    if fator_total <= 0:
        return -1.0  # perda total ao longo da janela -- CAGR de -100%
    return fator_total ** (periodos_por_ano / T) - 1


def dividir_periodos_meio(periodos: list[str]) -> tuple[list[str], list[str]]:
    """
    Corta a lista de períodos ao meio (primeira metade = "treino"/in-sample,
    segunda metade = "teste"/out-of-sample), para a validação fora da amostra
    da nº49: o motor roda normalmente em cada metade e compara-se a ordem das
    métricas.
    """
    meio = len(periodos) // 2
    return list(periodos[:meio]), list(periodos[meio:])


# ---------------------------------------------------------------------------
# Intervalo da diferença de risco contra a mediana de um grupo (Estudo I, Hi2 e Hi2-ord, nº230 e nº232: reportado,
# sem virar critério)
# ---------------------------------------------------------------------------


def volatilidade_anual(retornos: np.ndarray) -> np.ndarray:
    """Desvio-padrão (ddof = 1) dos retornos mensais × √12, no último eixo (como `metrics.volatilidade_anualizada`)."""
    return np.std(np.asarray(retornos, dtype=float), axis=-1, ddof=1) * np.sqrt(MESES_POR_ANO)


def drawdown_maximo(retornos: np.ndarray) -> np.ndarray:
    """
    O drawdown máximo do índice que começa em 1,0 e acumula os retornos, no último eixo (≤ 0; como
    `metrics.max_drawdown` sobre a quota rebaseada).
    """
    r = np.asarray(retornos, dtype=float)
    nivel = np.cumprod(1.0 + r, axis=-1)
    pico = np.maximum(np.maximum.accumulate(nivel, axis=-1), 1.0)
    return np.minimum((nivel / pico - 1.0).min(axis=-1), 0.0)


def ic_diferenca_mediana(retornos: np.ndarray, retornos_grupo: list, indices: np.ndarray, estatistica,
                         alfa: float = 0.05) -> dict:
    """
    A diferença `estatistica(retornos) − mediana_m estatistica(retornos_grupo[m])` e o seu intervalo de 1 − `alfa` pelo
    percentil do bootstrap estacionário: em cada réplica, a estatística de cada série do grupo nos mesmos índices e a
    mediana delas (a mesma conta da hipótese, réplica a réplica). Todas as séries com o mesmo comprimento, sem NaN.
    """
    r = np.asarray(retornos, dtype=float)
    grupo = [np.asarray(g, dtype=float) for g in retornos_grupo]
    observado = float(estatistica(r) - np.median([estatistica(g) for g in grupo]))
    replicas = estatistica(r[indices]) - np.median(np.stack([estatistica(g[indices]) for g in grupo]), axis=0)
    inf, sup = np.quantile(replicas, [alfa / 2.0, 1.0 - alfa / 2.0])
    return {"observado": observado, "ic_inferior": float(inf), "ic_superior": float(sup)}
