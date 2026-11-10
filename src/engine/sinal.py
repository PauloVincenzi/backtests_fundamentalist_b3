"""
Estudo S (nº287, nº288): o poder dos sinais congelados no universo inteiro.

Não é estratégia investível: em cada mês, as empresas do universo com o sinal calculável são divididas em 5 quintis
pelo sinal (peso igual; robustez: peso pelo valor de mercado), e mede-se o retorno de cada quintil no mês seguinte
(Q5 − Q1 e Q5 − universo do sinal) e a correlação de postos entre o sinal e o retorno dos 1, 12 e 36 meses seguintes
(IC). Os sinais saem do `Contexto` (as métricas do E, o valor justo do H, o combinado do I e a qualidade do J), sem
cópia de fórmula; a inferência é a da nº192 (`robustez.py`), com a defasagem e o bloco médio = máx(12, h) e Romano-Wolf
em duas famílias (fundamentalista e quant). O método está em `cases/S_poder_do_sinal/METODO.md`.

Convenção de alinhamento: a linha t de toda matriz [T, ...] é o mês de formação t; o retorno de um portfólio formado em
t é o do mês t + 1 (`G[t + 1]`), e o retorno de h meses é o de t + 1 a t + h.
"""
from __future__ import annotations

import dataclasses
import json
import pickle
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from . import config as config_mod
from . import data_io, deslistagem, estudo, robustez, valuation

GRUPOS = 5  # quintis (nº287, ponto 8)
MINIMO_EMPRESAS = 25  # empresas com o sinal no mês para o mês entrar (5 por quintil; ponto 7)
HORIZONTES = (1, 12, 36)  # meses do IC (ponto 11)
MINIMO_FINANCEIRAS = 10  # bancos e seguradoras no mês para o IC das financeiras (leitura descritiva, ponto 14)
SEMENTES_PLACEBO = 200  # sorteios do placebo do mínimo detectável (ponto 13)
N_BOOTSTRAP = robustez.N_BOOTSTRAP
SUBPERIODOS = (("2001-01", "2007-12"), ("2008-01", "2015-12"), ("2016-01", "2025-12"))
INICIO_QUANT = "1997-01"  # a leitura descritiva dos 8 quant desde o início do E

SINAIS_QUANT = tuple(valuation.METRICAS_COMPUTAVEIS)
SINAIS_FUNDAMENTALISTAS = ("H_LR", "H_GORDON", "H_DCF", "I_CONS", "I_BASE", "QMJ", "FSCORE")
FAMILIAS = {"fundamentalista": SINAIS_FUNDAMENTALISTAS, "quant": SINAIS_QUANT}
METODOS_H = {"H_LR": "LR", "H_GORDON": "GORDON", "H_DCF": "DCF"}
ROTULOS = {
    **{m: f"{valuation.METADADOS_METRICA[m]['rotulo']} ({valuation.METADADOS_METRICA[m]['forma_ranking']})"
       for m in SINAIS_QUANT},
    "H_LR": "Margem do LR (H, V_cons/P)", "H_GORDON": "Margem do Gordon (H, V_cons/P)",
    "H_DCF": "Margem do DCF (H, V_cons/P)", "I_CONS": "Margem do I (V_cons,I/P)", "I_BASE": "Margem do I (V_base,I/P)",
    "QMJ": "Nota do QMJ (J)", "FSCORE": "Fração do F-score (J)",
}
HIPOTESES = {"S1": "I_CONS", "S2": "QMJ", "S3": "FSCORE"}  # S4: cada métrica do E; S5: descritiva
SAIDAS = ("ultimo_preco", "perda_total")
PESOS = ("igual", "valor")


def familia_do_sinal(sinal: str) -> str:
    return "quant" if sinal in SINAIS_QUANT else "fundamentalista"


# ---------------------------------------------------------------------------
# Forma de ordenação, quintis e retorno da posição
# ---------------------------------------------------------------------------


def razao_valor_preco(valor, preco) -> np.ndarray:
    """V/P onde o preço é > 0 e V é finito; NaN no resto. A ordem é a da margem 1 − P/V onde V > 0, e V ≤ 0 vai para o
    fim do ranking (V/P ≤ 0), como o numerador ≤ 0 da nº179 (nº287, ponto 2)."""
    valor = np.asarray(valor, dtype=float)
    preco = np.asarray(preco, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = valor / preco
    return np.where(np.isfinite(valor) & np.isfinite(preco) & (preco > 0), r, np.nan)


def defasagem(h: int) -> int:
    """A defasagem de Newey-West e o bloco médio do bootstrap do horizonte h: máx(12, h), que cobre as h − 1
    sobreposições (nº287, ponto 12)."""
    return max(robustez.DEFASAGENS_NW, int(h))


def _postos(x: np.ndarray) -> np.ndarray:
    """Postos médios ao longo do último eixo (1 = menor), NaN fora."""
    x = np.asarray(x, dtype=float)
    x = np.where(np.isfinite(x), x, np.nan)
    return rankdata(x, method="average", axis=-1, nan_policy="omit")


def _quintil_do_posto(posto: np.ndarray, n: np.ndarray, grupos: int) -> np.ndarray:
    """q = ⌈grupos · posto ÷ n⌉ em inteiros (o posto médio é múltiplo de ½)."""
    p2 = np.rint(2.0 * np.asarray(posto, dtype=float)).astype(np.int64)
    n2 = 2 * np.asarray(n, dtype=np.int64)
    return (grupos * p2 + n2 - 1) // n2


def atribuir_quintis(sinal_mes, grupos: int = GRUPOS) -> np.ndarray:
    """[K] → 0 onde o sinal não é finito; senão 1..grupos (Q5 = maiores), empates no mesmo quintil."""
    s = np.asarray(sinal_mes, dtype=float)
    q = np.zeros(s.shape, dtype=int)
    ok = np.isfinite(s)
    n = int(ok.sum())
    if n:
        q[ok] = _quintil_do_posto(rankdata(s[ok], method="average"), n, grupos)
    return q


def quintis_painel(sinal, elegivel, grupos: int = GRUPOS, minimo: int = MINIMO_EMPRESAS) -> np.ndarray:
    """[T, K] → os quintis do mês entre as elegíveis com sinal finito; mês com menos de `minimo` delas: tudo 0."""
    s = np.where(np.asarray(elegivel, dtype=bool), np.asarray(sinal, dtype=float), np.nan)
    ok = np.isfinite(s)
    n = ok.sum(axis=1)
    q = np.zeros(s.shape, dtype=int)
    entra = ok & (n[:, None] >= max(int(minimo), 1))
    if entra.any():
        postos = _postos(s)
        nn = np.broadcast_to(n[:, None], s.shape)
        q[entra] = _quintil_do_posto(postos[entra], nn[entra], grupos)
    return q


def retorno_posicao(dados, cdi, perda_total: bool = False) -> np.ndarray:
    """
    G[t, k]: o retorno no mês t de uma posição que estava em k no fim de t − 1, com o fim de série do motor
    (`portfolio.simular_carteira`, `separar_saidas`; METODO, seção 5). Com u = t − 1 o último mês com preço:
    - viva em t: fator_continuidade[t] × preço[t] ÷ preço[t − 1] − 1;
    - (a) com o sucessor cotado em t: 0 em t (o valor passa ao preço do sucessor) e, depois, o G do sucessor;
    - (a) sem o sucessor cotado, (b), e (c) sem `perda_total`: 0 em t (venda ao último preço) e, depois, o CDI;
    - (c) com `perda_total`: −1 em t e 0 depois. Sem a classificação (`tipo_saida` None ou vazia), a saída é a (c).
    NaN em t = 0 e antes da vida do papel.
    """
    P = np.asarray(dados.preco, dtype=float)
    pres = np.asarray(dados.presente, dtype=bool)
    fator = np.asarray(dados.fator_continuidade, dtype=float)
    cdi = np.asarray(cdi, dtype=float)
    T, K = P.shape
    G = np.full((T, K), np.nan)
    if T < 2:
        return G
    viva = pres[1:] & pres[:-1] & (P[:-1] > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        g = fator[1:] * P[1:] / P[:-1] - 1.0
    G[1:] = np.where(viva, g, np.nan)
    linhas, ks = np.nonzero(pres[:-1] & ~pres[1:])
    meses = linhas + 1
    tipos, sucessores = dados.tipo_saida, dados.sucessor
    # o sucessor sai depois do papel que migra para ele: processar do último mês de saída para o primeiro deixa o G do
    # sucessor pronto quando ele é copiado
    for j in np.argsort(-meses, kind="stable"):
        k, t = int(ks[j]), int(meses[j])
        tipo = (tipos[k] or deslistagem.DESLISTADO) if tipos is not None else deslistagem.DESLISTADO
        s = int(sucessores[k]) if sucessores is not None else -1
        if tipo == deslistagem.RENOMEADO and s >= 0 and pres[t, s] and P[t, s] > 0:
            G[t, k] = 0.0
            G[t + 1:, k] = G[t + 1:, s]
        elif tipo == deslistagem.DESLISTADO and perda_total:
            G[t, k] = -1.0
            G[t + 1:, k] = 0.0
        else:
            G[t, k] = 0.0
            G[t + 1:, k] = cdi[t + 1:]
    return G


def retorno_horizonte(G, h: int) -> np.ndarray:
    """R[t, k] = Π_{s = t+1}^{t+h} (1 + G[s, k]) − 1; NaN se t + h > T − 1 (ou com algum G NaN no trecho)."""
    G = np.asarray(G, dtype=float)
    T = G.shape[0]
    R = np.full(G.shape, np.nan)
    if 0 < h < T:
        acc = np.ones((T - h,) + G.shape[1:])
        for j in range(1, h + 1):
            acc = acc * (1.0 + G[j:T - h + j])
        R[:T - h] = acc - 1.0
    return R


def _pesos(quintis: np.ndarray, pesos) -> np.ndarray:
    membro = np.asarray(quintis) > 0
    if pesos is None:
        return membro.astype(float)
    p = np.asarray(pesos, dtype=float)
    return np.where(membro & np.isfinite(p) & (p > 0), p, 0.0)


def retornos_quintis(quintis, G, pesos=None, grupos: int = GRUPOS) -> np.ndarray:
    """
    [T, grupos + 1]: a linha t é o retorno no mês t + 1 de cada quintil formado em t (coluna 0 = Q1, ..., grupos − 1 =
    Q5), com pesos iguais ou proporcionais a `pesos[t]`; a última coluna é o universo do sinal (todas as empresas com
    quintil). NaN na última linha e nos meses sem quintil. Um G NaN numa empresa com peso propaga NaN (não some).
    """
    Q = np.asarray(quintis)
    G = np.asarray(G, dtype=float)
    T = Q.shape[0]
    w = _pesos(Q, pesos)
    saida = np.full((T, grupos + 1), np.nan)
    if T < 2:
        return saida
    g = G[1:]
    for j, alvo in enumerate(list(range(1, grupos + 1)) + [0]):
        m = (Q[:-1] == alvo) if alvo else (Q[:-1] > 0)
        ww = np.where(m, w[:-1], 0.0)
        soma = ww.sum(axis=1)
        with np.errstate(invalid="ignore"):
            num = np.where(ww > 0, ww * g, 0.0).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            saida[:-1, j] = np.where(soma > 0, num / soma, np.nan)
    return saida


def giro_quintis(quintis, G, pesos=None, grupos: int = GRUPOS) -> np.ndarray:
    """
    [T, grupos]: na formação t, ½ Σ |w_t − w̃| de cada quintil, com w̃ os pesos da formação t − 1 depois do retorno do
    mês t (renormalizados). NaN na 1ª formação e quando t − 1 ou t não tem o quintil.
    """
    Q = np.asarray(quintis)
    G = np.asarray(G, dtype=float)
    T = Q.shape[0]
    w = _pesos(Q, pesos)
    saida = np.full((T, grupos), np.nan)
    if T < 2:
        return saida
    for q in range(1, grupos + 1):
        ww = np.where(Q == q, w, 0.0)
        soma = ww.sum(axis=1, keepdims=True)
        with np.errstate(divide="ignore", invalid="ignore"):
            wn = np.where(soma > 0, ww / soma, 0.0)
            deriva = wn[:-1] * (1.0 + np.where(wn[:-1] > 0, G[1:], 0.0))
            deriva = deriva / deriva.sum(axis=1, keepdims=True)
            giro = 0.5 * np.abs(wn[1:] - deriva).sum(axis=1)
        ok = (soma[:-1, 0] > 0) & (soma[1:, 0] > 0)
        saida[1:, q - 1] = np.where(ok, giro, np.nan)
    return saida


def spearman(x, y) -> float:
    """Pearson dos postos médios; NaN com menos de 3 pares finitos ou variância zero."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3:
        return np.nan
    rx, ry = rankdata(x[ok]), rankdata(y[ok])
    if rx.std() == 0 or ry.std() == 0:
        return np.nan
    return float(np.corrcoef(rx, ry)[0, 1])


def ic_mensal(sinal, R, quintis) -> np.ndarray:
    """[T]: em cada t, o Spearman entre o sinal e R[t] nas empresas com quintil > 0 em t e R[t] finito."""
    S = np.asarray(sinal, dtype=float)
    Rr = np.asarray(R, dtype=float)
    ok = (np.asarray(quintis) > 0) & np.isfinite(S) & np.isfinite(Rr)
    rx = np.where(ok, _postos(np.where(ok, S, np.nan)), 0.0)
    ry = np.where(ok, _postos(np.where(ok, Rr, np.nan)), 0.0)
    n = ok.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        dx = np.where(ok, rx - rx.sum(axis=1, keepdims=True) / n[:, None], 0.0)
        dy = np.where(ok, ry - ry.sum(axis=1, keepdims=True) / n[:, None], 0.0)
        vx = (dx * dx).sum(axis=1)
        vy = (dy * dy).sum(axis=1)
        ic = (dx * dy).sum(axis=1) / np.sqrt(vx * vy)
    return np.where((n >= 3) & (vx > 0) & (vy > 0), ic, np.nan)


# ---------------------------------------------------------------------------
# Inferência com meses faltando (nº288)
# ---------------------------------------------------------------------------


def erro_padrao_hac_faltante(x, defasagens: int) -> np.ndarray:
    """
    Erro-padrão da média por Newey-West (Bartlett) ao longo do último eixo, com NaN = mês faltante: a série modulada
    (desvio zero no mês faltante, divisão pelo número de meses presentes). Sem faltante, é `robustez.erro_padrao_hac`.
    """
    x = np.asarray(x, dtype=float)
    m = np.isfinite(x)
    n = m.sum(axis=-1)
    T = x.shape[-1]
    with np.errstate(invalid="ignore", divide="ignore"):
        media = np.where(m, x, 0.0).sum(axis=-1) / n
        xc = np.where(m, x - media[..., None], 0.0)
        lrv = np.einsum("...t,...t->...", xc, xc) / n
        for lag in range(1, min(int(defasagens), T - 1) + 1):
            gama = np.einsum("...t,...t->...", xc[..., lag:], xc[..., :-lag]) / n
            lrv = lrv + 2.0 * (1.0 - lag / (defasagens + 1.0)) * gama
        return np.sqrt(np.maximum(lrv, 0.0) / n)


def _vazio(B: int, n: int) -> dict:
    return {"estimativa": np.nan, "ep": np.nan, "t": np.nan, "p_bootstrap": np.nan, "p_nw": np.nan,
            "ic95": (np.nan, np.nan), "minimo_detectavel": np.nan, "t_estrela": np.full(B, np.nan), "n_meses": n}


def teste_media(x, indices: np.ndarray, defasagens: int, escala: float = 1.0) -> dict:
    """
    O teste da nº192 (`robustez.teste_excesso`) para a média de `x` contra zero, H1: > 0, com NaN permitido: cada
    réplica usa os meses presentes dentro dos índices sorteados. `escala` = 12 anualiza um spread mensal; o IC fica
    sem escala. Sem NaN e com escala 12, igual a `robustez.teste_excesso`.
    """
    x = np.asarray(x, dtype=float)
    B = indices.shape[0]
    n = int(np.isfinite(x).sum())
    if n < 3 or indices.shape[1] != len(x):
        return _vazio(B, n)
    media = float(np.nanmean(x))
    ep = float(erro_padrao_hac_faltante(x, defasagens))
    if not np.isfinite(ep) or ep <= 0:
        return {**_vazio(B, n), "estimativa": escala * media}
    t = media / ep
    amostras = x[indices]
    presentes = np.isfinite(amostras).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        medias_b = np.where(np.isfinite(amostras), amostras, 0.0).sum(axis=1) / presentes
        t_estrela = (medias_b - media) / erro_padrao_hac_faltante(amostras, defasagens)
    t_estrela = np.where(np.isfinite(t_estrela), t_estrela, 0.0)
    q = np.quantile(t_estrela, [0.025, 0.975])
    return {
        "estimativa": escala * media,
        "ep": escala * ep,
        "t": t,
        "p_bootstrap": float((1 + np.sum(t_estrela >= t)) / (1 + B)),
        "p_nw": float(1.0 - robustez._NORMAL.cdf(t)),
        "ic95": (escala * (media - q[1] * ep), escala * (media - q[0] * ep)),
        "minimo_detectavel": robustez.minimo_detectavel(escala * ep),
        "t_estrela": t_estrela,
        "n_meses": n,
    }


def familia(series: dict, indices: np.ndarray, defasagens: int, escala: float = 1.0) -> pd.DataFrame:
    """Uma família de Romano-Wolf: o teste de cada série com os mesmos índices e o p ajustado (e o de Holm)."""
    nomes = list(series)
    testes = [teste_media(series[s], indices, defasagens, escala) for s in nomes]
    t_obs = np.array([r["t"] for r in testes], dtype=float)
    t_estrela = np.column_stack([r["t_estrela"] for r in testes]) if testes else np.empty((indices.shape[0], 0))
    p_rw = robustez.romano_wolf(t_obs, t_estrela)
    p_holm = robustez.holm([r["p_bootstrap"] for r in testes])
    linhas = []
    for i, (s, r) in enumerate(zip(nomes, testes)):
        linhas.append({"sinal": s, "estimativa": r["estimativa"], "ep": r["ep"], "t": r["t"],
                       "p_bootstrap": r["p_bootstrap"], "p_nw": r["p_nw"], "p_rw": p_rw[i], "p_holm": p_holm[i],
                       "ic95_inf": r["ic95"][0], "ic95_sup": r["ic95"][1],
                       "minimo_detectavel": r["minimo_detectavel"], "n_meses": r["n_meses"]})
    return pd.DataFrame(linhas).set_index("sinal") if linhas else pd.DataFrame()


def veredito(est_ic12: float, p_ic12: float, est_spread: float, p_spread: float, alfa: float = 0.05) -> str:
    """S1–S4: confirmada se o IC de 12 meses e o Q5 − Q1 são > 0 com p < alfa; parcial se um; refutada se nenhum."""
    ok = [bool(np.isfinite(e) and np.isfinite(p) and e > 0 and p < alfa)
          for e, p in ((est_ic12, p_ic12), (est_spread, p_spread))]
    return "confirmada" if all(ok) else "parcial" if any(ok) else "refutada"


def monotonicidade(medias_quintis) -> tuple[bool, float]:
    """S5 (descritiva): o retorno médio cresce estritamente de Q1 a Q5? E o Spearman entre o número do quintil e ele."""
    m = np.asarray(medias_quintis, dtype=float)
    if not np.all(np.isfinite(m)):
        return False, np.nan
    return bool(np.all(np.diff(m) > 0)), spearman(np.arange(1, len(m) + 1), m)


# ---------------------------------------------------------------------------
# Placebo do mínimo detectável (nº287, ponto 13)
# ---------------------------------------------------------------------------


def placebo_minimo_detectavel(quintis, G, R: dict, sementes: int = SEMENTES_PLACEBO, grupos: int = GRUPOS,
                              semente_base: int = 42) -> dict:
    """
    O sinal trocado por um sorteio uniforme entre as mesmas empresas com quintil (a mesma cobertura do sinal), em dois
    modos: "mensal" (um sorteio novo por mês) e "fixo" (um número por empresa para a janela inteira, persistência
    máxima). Por modo, a mediana entre as sementes de (z₀,₉₅ + z₀,₈₀) × o erro HAC: do Q5 − Q1 em log (× 12, defasagem
    12) e da média do IC de cada h de `R` (defasagem(h), sem escala). "maior" = o maior dos dois modos. Nenhuma
    informação do sinal entra além de quais empresas o têm.
    """
    cobre = np.asarray(quintis) > 0
    T, K = cobre.shape
    spread = {"mensal": [], "fixo": []}
    ic = {h: {"mensal": [], "fixo": []} for h in R}
    for i, modo in enumerate(("mensal", "fixo")):
        for s in range(int(sementes)):
            rng = np.random.default_rng([int(semente_base), s, i])
            u = rng.random((T, K)) if modo == "mensal" else np.broadcast_to(rng.random(K), (T, K))
            qp = quintis_painel(u, cobre, grupos, minimo=1)
            r = retornos_quintis(qp, G, None, grupos)
            with np.errstate(invalid="ignore"):
                d = np.log1p(r[:, grupos - 1]) - np.log1p(r[:, 0])
            ep = float(erro_padrao_hac_faltante(d, robustez.DEFASAGENS_NW))
            spread[modo].append(robustez.minimo_detectavel(robustez.MESES_POR_ANO * ep))
            for h, Rh in R.items():
                ep_ic = float(erro_padrao_hac_faltante(ic_mensal(u, Rh, qp), defasagem(h)))
                ic[h][modo].append(robustez.minimo_detectavel(ep_ic))

    def resumo(d):
        med = {m: float(np.nanmedian(v)) if len(v) else np.nan for m, v in d.items()}
        return {**med, "maior": float(np.nanmax([med["mensal"], med["fixo"]]))}

    return {"spread": resumo(spread), "ic": {h: resumo(v) for h, v in ic.items()}}


def p_calibrado_placebo(quintis_por_sinal: dict, R: dict, t_obs: dict, sementes: int = SEMENTES_PLACEBO,
                        grupos: int = GRUPOS, semente_base: int = 42) -> pd.DataFrame:
    """
    Robustez posterior do S (nº298, achados 5 e 15): o p do IC de h meses calibrado pela distribuição nula do próprio
    procedimento. Em cada semente do placebo "fixo" (um número por empresa para a janela inteira, o de
    `placebo_minimo_detectavel`, o mesmo para todos os sinais da semente), cada sinal da família ganha a sua cobertura,
    o IC de h meses e o t de Newey-West (defasagem(h)), e guarda-se o maior t da família. p calibrado do sinal =
    (1 + sementes com o maior t ≥ o t observado dele) ÷ (1 + sementes): um p ajustado na família que já leva o tamanho
    real do teste com o IC sobreposto. `quintis_por_sinal` = {sinal: quintis [T, K]} de uma família; `R` = {h: [T, K]};
    `t_obs` = {(sinal, h): t}. Devolve uma linha por (sinal, h).
    """
    sinais = list(quintis_por_sinal)
    if not sinais:
        return pd.DataFrame()
    T, K = np.asarray(quintis_por_sinal[sinais[0]]).shape
    maximo = {h: [] for h in R}
    for s in range(int(sementes)):
        rng = np.random.default_rng([int(semente_base), s, 1])  # o modo "fixo" de `placebo_minimo_detectavel`
        u = np.broadcast_to(rng.random(K), (T, K))
        ts = {h: [] for h in R}
        for sinal in sinais:
            cobre = np.asarray(quintis_por_sinal[sinal]) > 0
            qp = quintis_painel(u, cobre, grupos, minimo=1)
            for h, Rh in R.items():
                ts[h].append(_tnw(ic_mensal(u, Rh, qp), defasagem(h))["t"])
        for h in R:
            maximo[h].append(np.nanmax(ts[h]) if np.isfinite(ts[h]).any() else np.nan)
    linhas = []
    for sinal in sinais:
        for h in R:
            m = np.asarray(maximo[h], dtype=float)
            m = m[np.isfinite(m)]
            t = t_obs.get((sinal, h), np.nan)
            p = float((1 + np.sum(m >= t)) / (1 + len(m))) if np.isfinite(t) and len(m) else np.nan
            linhas.append({"sinal": sinal, "h": h, "t": t, "p_calibrado": p, "sementes": len(m)})
    return pd.DataFrame(linhas)


# ---------------------------------------------------------------------------
# Os sinais e o universo, do Contexto
# ---------------------------------------------------------------------------


def matrizes_sinais(ctx, sinais=None) -> dict:
    """Os sinais [T, K] (`ctx.periodos` × `ctx.tickers`), na forma "maior = melhor" (METODO, seção 3)."""
    sinais = list(sinais) if sinais is not None else list(SINAIS_QUANT + SINAIS_FUNDAMENTALISTAS)
    desconhecidos = [s for s in sinais if s not in SINAIS_QUANT + SINAIS_FUNDAMENTALISTAS]
    if desconhecidos:
        raise ValueError(f"sinais fora do estudo S: {desconhecidos}")
    saida = {}
    if any(s in SINAIS_QUANT for s in sinais):
        m = ctx.metricas()
        for s in (s for s in sinais if s in SINAIS_QUANT):
            saida[s] = m[f"valor_{s}"].unstack("TICKER").reindex(index=ctx.periodos, columns=ctx.tickers).to_numpy(float)
    if any(s in METODOS_H for s in sinais):
        vj = ctx.valor_justo(beta=False)
        for s in (s for s in sinais if s in METODOS_H):
            metodo = METODOS_H[s]
            saida[s] = np.where(vj.aplicavel[metodo], razao_valor_preco(vj.valores[metodo]["conservador"], vj.preco), np.nan)
    if "I_CONS" in sinais or "I_BASE" in sinais:
        vc = ctx.valor_combinado()
        for s, cenario in (("I_CONS", "conservador"), ("I_BASE", "base")):
            if s in sinais:
                saida[s] = np.where(vc.avaliavel, razao_valor_preco(vc.valores[cenario], vc.preco), np.nan)
    if "QMJ" in sinais or "FSCORE" in sinais:
        q = ctx.qualidade()
        for s in ("QMJ", "FSCORE"):
            if s in sinais:
                saida[s] = np.asarray(q.score[s], dtype=float)
    T, K = len(ctx.periodos), len(ctx.tickers)
    for s, v in saida.items():
        if v.shape != (T, K):
            raise ValueError(f"sinal {s} com forma {v.shape}, esperava {(T, K)}")
    return {s: saida[s] for s in sinais}


def elegiveis(ctx, dados) -> np.ndarray:
    """[T, K] o universo do mês (NEFIN, 1 classe por empresa) com preço no mês da formação."""
    return ctx.mascara(apenas_escolhidos=True) & np.asarray(dados.presente, bool) & (np.asarray(dados.preco) > 0)


def valor_de_mercado(ctx) -> np.ndarray:
    """[T, K] preço bruto × quantidade vigente (nº159), a base do peso por valor."""
    vm = ctx.insumos()["VALOR_MERCADO"]
    return vm.unstack("TICKER").reindex(index=ctx.periodos, columns=ctx.tickers).to_numpy(float)


def financeiras(ctx) -> tuple[np.ndarray, np.ndarray]:
    """([T, K] banco ou seguradora, [T, K] não financeira), pelo `Format` do último exercício já divulgado (nº247)."""
    ctx.qualidade()
    ins = ctx._qualidade["insumos"]
    com_exercicio = np.asarray(ins.ano_final) >= 0
    excluida = np.asarray(ins.excluida, dtype=bool)
    return excluida & com_exercicio, ~excluida


# ---------------------------------------------------------------------------
# O estudo
# ---------------------------------------------------------------------------


@dataclass
class ResultadoSinal:
    cfg: config_mod.ConfigBacktest
    periodos: list
    sinais: list
    cobertura: pd.DataFrame
    minimo_detectavel: pd.DataFrame
    quintis_mensal: pd.DataFrame
    ic_mensal: pd.DataFrame
    spreads: pd.DataFrame
    ic: pd.DataFrame
    hipoteses: pd.DataFrame
    monotonicidade: pd.DataFrame
    giro: pd.DataFrame
    subperiodos: pd.DataFrame
    nao_financeiras: pd.DataFrame
    financeiras: pd.DataFrame
    correlacao: pd.DataFrame
    quant_1997: pd.DataFrame
    diagnostico: dict = field(default_factory=dict)


def parametros(cfg) -> dict:
    e = cfg.extra
    return {"grupos": int(e.get("grupos", GRUPOS)), "minimo": int(e.get("minimo_empresas", MINIMO_EMPRESAS)),
            "horizontes": tuple(int(h) for h in e.get("horizontes", HORIZONTES)),
            "minimo_financeiras": int(e.get("minimo_financeiras", MINIMO_FINANCEIRAS)),
            "sementes": int(e.get("sementes_placebo", SEMENTES_PLACEBO)),
            "n_bootstrap": int(e.get("n_bootstrap", N_BOOTSTRAP)),
            "subperiodos": tuple(tuple(p) for p in e.get("subperiodos", SUBPERIODOS)),
            "inicio_quant": str(e.get("inicio_quant", INICIO_QUANT)),
            "sinais": list(e.get("sinais", list(SINAIS_FUNDAMENTALISTAS + SINAIS_QUANT)))}


def _spread_log(r: np.ndarray, j: int = -1, grupos: int = GRUPOS) -> np.ndarray:
    """log(1 + Q5) − log(1 + coluna j) (j = 0: Q1; j = −1: o universo do sinal)."""
    with np.errstate(invalid="ignore"):
        return np.log1p(r[:, grupos - 1]) - np.log1p(r[:, j])


def _tnw(x, defasagens: int, escala: float = 1.0) -> dict:
    x = np.asarray(x, dtype=float)
    n = int(np.isfinite(x).sum())
    if n < 3:
        return {"estimativa": np.nan, "t": np.nan, "n_meses": n}
    ep = float(erro_padrao_hac_faltante(x, defasagens))
    media = float(np.nanmean(x))
    return {"estimativa": escala * media, "t": media / ep if ep > 0 else np.nan, "n_meses": n}


def _janela(periodos: list, inicio: str, fim: str) -> np.ndarray:
    p = np.asarray(periodos)
    return (p >= inicio) & (p <= fim)


def _calcular_sinal(sinal_m, eleg, G, Gp, R, Rp, vm, prm) -> dict:
    """Quintis, retornos dos quintis (pesos iguais e por valor; saídas ao último preço e com perda total), giro e IC."""
    q = quintis_painel(sinal_m, eleg, prm["grupos"], prm["minimo"])
    return {
        "q": q,
        "r": {("igual", "ultimo_preco"): retornos_quintis(q, G, None, prm["grupos"]),
              ("valor", "ultimo_preco"): retornos_quintis(q, G, vm, prm["grupos"]),
              ("igual", "perda_total"): retornos_quintis(q, Gp, None, prm["grupos"])},
        "giro": {"igual": giro_quintis(q, G, None, prm["grupos"]), "valor": giro_quintis(q, G, vm, prm["grupos"])},
        "ic": {(h, "ultimo_preco"): ic_mensal(sinal_m, R[h], q) for h in prm["horizontes"]}
              | {(h, "perda_total"): ic_mensal(sinal_m, Rp[h], q) for h in prm["horizontes"]},
    }


def rodar(cfg: config_mod.ConfigBacktest, ctx=None, ctx_quant=None, progresso: bool = False) -> ResultadoSinal:
    """O estudo S inteiro (METODO, seções 2–8), a partir do config do S."""
    import time

    t0 = time.time()

    def log(msg):
        if progresso:
            print(f"  [{time.time() - t0:5.0f}s] {msg}", flush=True)

    prm = parametros(cfg)
    grupos, horizontes = prm["grupos"], prm["horizontes"]
    _conferir_config(cfg)
    ctx = ctx or estudo.preparar_contexto(cfg)
    periodos = list(ctx.periodos)
    T = len(periodos)
    dados = ctx.dados("acao")
    if dados.tipo_saida is None:
        raise ValueError("o S precisa da classificação das saídas (nº180) para a (b) e a (c)")
    cdi = ctx.cdi().to_numpy(dtype=float)
    G = retorno_posicao(dados, cdi)
    Gp = retorno_posicao(dados, cdi, perda_total=True)
    R = {h: retorno_horizonte(G, h) for h in horizontes}
    Rp = {h: retorno_horizonte(Gp, h) for h in horizontes}
    eleg = elegiveis(ctx, dados)
    vm = valor_de_mercado(ctx)
    log("retornos e universo prontos")
    sinais = prm["sinais"]
    mats = matrizes_sinais(ctx, sinais)
    log("sinais prontos")
    fin, nao_fin = financeiras(ctx)

    calc = {}
    for s in sinais:
        calc[s] = _calcular_sinal(mats[s], eleg, G, Gp, R, Rp, vm, prm)
    sem_retorno = _conferir_retorno({s: c["q"] for s, c in calc.items()}, G)
    log("quintis e IC prontos")

    cobertura = tabela_cobertura(sinais, mats, eleg, periodos, prm["minimo"])
    minimo_detectavel = tabela_placebo({s: calc[s]["q"] for s in sinais}, G, R, prm, cfg.seed_base)
    log("placebo pronto")

    # --- séries mensais (long) ---
    meses_ret = periodos[1:] + [None]
    qm = []
    for s in sinais:
        for (peso, saida), r in calc[s]["r"].items():
            df = pd.DataFrame(r, columns=[f"Q{i}" for i in range(1, grupos + 1)] + ["U"])
            df.insert(0, "mes_formacao", periodos)
            df.insert(1, "mes_retorno", meses_ret)
            df.insert(2, "sinal", s)
            df.insert(3, "peso", peso)
            df.insert(4, "saida", saida)
            qm.append(df.iloc[:-1])
    quintis_mensal = pd.concat(qm, ignore_index=True)
    icm = []
    for s in sinais:
        for (h, saida), v in calc[s]["ic"].items():
            icm.append(pd.DataFrame({"mes_formacao": periodos, "sinal": s, "h": h, "saida": saida, "ic": v}))
    ic_mensal_df = pd.concat(icm, ignore_index=True)

    # --- inferência: as duas famílias, por estatística e por horizonte ---
    def indices(bloco):
        return robustez.indices_bootstrap_estacionario(T, prm["n_bootstrap"], bloco_medio=bloco,
                                                       rng=np.random.default_rng([int(cfg.seed_base), int(bloco)]))

    idx12 = indices(defasagem(1))
    linhas_spread = []
    for nome_fam, membros in FAMILIAS.items():
        membros = [s for s in membros if s in sinais]
        if not membros:
            continue
        for (peso, saida) in (("igual", "ultimo_preco"), ("valor", "ultimo_preco"), ("igual", "perda_total")):
            for estat, j in (("Q5-Q1", 0), ("Q5-U", -1)):
                series = {s: _spread_log(calc[s]["r"][(peso, saida)], j, grupos) for s in membros}
                tab = familia(series, idx12, robustez.DEFASAGENS_NW, escala=robustez.MESES_POR_ANO)
                for s in membros:
                    r = calc[s]["r"][(peso, saida)]
                    arit = r[:, grupos - 1] - r[:, 0 if j == 0 else -1]
                    linhas_spread.append({"sinal": s, "rotulo": ROTULOS[s], "familia": nome_fam, "estatistica": estat,
                                          "peso": peso, "saida": saida,
                                          "dif_aritmetica_anual": robustez.MESES_POR_ANO * float(np.nanmean(arit)),
                                          **tab.loc[s].to_dict()})
    spreads = pd.DataFrame(linhas_spread)

    linhas_ic = []
    for h in horizontes:
        idx_h = idx12 if defasagem(h) == defasagem(1) else indices(defasagem(h))
        for nome_fam, membros in FAMILIAS.items():
            membros = [s for s in membros if s in sinais]
            if not membros:
                continue
            for saida in SAIDAS:
                tab = familia({s: calc[s]["ic"][(h, saida)] for s in membros}, idx_h, defasagem(h), escala=1.0)
                for s in membros:
                    linhas_ic.append({"sinal": s, "rotulo": ROTULOS[s], "familia": nome_fam, "h": h, "saida": saida,
                                      **tab.loc[s].to_dict()})
    ic_tab = pd.DataFrame(linhas_ic)
    log("inferência pronta")

    hipoteses = tabela_hipoteses(spreads, ic_tab, sinais)

    # --- S5 e giro ---
    mono, giro = [], []
    for s in sinais:
        for (peso, saida), r in calc[s]["r"].items():
            medias = robustez.MESES_POR_ANO * np.nanmean(r[:, :grupos], axis=0)
            crescente, rho = monotonicidade(medias)
            mono.append({"sinal": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s), "peso": peso, "saida": saida,
                         **{f"Q{i + 1}": medias[i] for i in range(grupos)}, "crescente": crescente, "spearman": rho})
        for peso, g in calc[s]["giro"].items():
            giro.append({"sinal": s, "rotulo": ROTULOS[s], "peso": peso,
                         **{f"Q{i + 1}": robustez.MESES_POR_ANO * float(np.nanmean(g[:, i])) for i in range(grupos)}})
    monotonicidade_df = pd.DataFrame(mono)
    giro_df = pd.DataFrame(giro)

    # --- leituras descritivas ---
    sub = []
    for ini, fim in prm["subperiodos"]:
        jan = _janela(periodos, ini, fim)
        for s in sinais:
            r = calc[s]["r"][("igual", "ultimo_preco")]
            d = np.where(jan, _spread_log(r, 0, grupos), np.nan)
            linha = {"subperiodo": f"{ini}–{fim}", "sinal": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s)}
            tw = _tnw(d, robustez.DEFASAGENS_NW, robustez.MESES_POR_ANO)
            linha |= {"q5_q1": tw["estimativa"], "t_q5_q1": tw["t"], "meses_q5_q1": tw["n_meses"]}
            for h in horizontes:
                ti = _tnw(np.where(jan, calc[s]["ic"][(h, "ultimo_preco")], np.nan), defasagem(h))
                linha |= {f"ic{h}": ti["estimativa"], f"t_ic{h}": ti["t"], f"meses_ic{h}": ti["n_meses"]}
            sub.append(linha)
    subperiodos = pd.DataFrame(sub)

    nf, fn = [], []
    for s in sinais:
        q_nf = quintis_painel(mats[s], eleg & nao_fin, grupos, prm["minimo"])
        r = retornos_quintis(q_nf, G, None, grupos)
        tw = _tnw(_spread_log(r, 0, grupos), robustez.DEFASAGENS_NW, robustez.MESES_POR_ANO)
        linha = {"sinal": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s), "q5_q1": tw["estimativa"],
                 "t_q5_q1": tw["t"], "meses_q5_q1": tw["n_meses"]}
        q_f = quintis_painel(mats[s], eleg & fin, grupos, prm["minimo_financeiras"])
        linha_f = {"sinal": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s)}
        for h in horizontes:
            ti = _tnw(ic_mensal(mats[s], R[h], q_nf), defasagem(h))
            linha |= {f"ic{h}": ti["estimativa"], f"t_ic{h}": ti["t"], f"meses_ic{h}": ti["n_meses"]}
            tf = _tnw(ic_mensal(mats[s], R[h], q_f), defasagem(h))
            linha_f |= {f"ic{h}": tf["estimativa"], f"t_ic{h}": tf["t"], f"meses_ic{h}": tf["n_meses"]}
        nf.append(linha)
        fn.append(linha_f)
    nao_financeiras = pd.DataFrame(nf)
    financeiras_df = pd.DataFrame(fn)

    corr = []
    spread_principal = pd.DataFrame({s: _spread_log(calc[s]["r"][("igual", "ultimo_preco")], 0, grupos) for s in sinais})
    for i, a in enumerate(sinais):
        for b in sinais[i + 1:]:
            par = eleg & np.isfinite(mats[a]) & np.isfinite(mats[b])
            mascara = np.where(par & (par.sum(axis=1, keepdims=True) >= prm["minimo"]), 1, 0)
            transversal = ic_mensal(mats[a], mats[b], mascara)
            corr.append({"sinal_a": a, "sinal_b": b, "spearman_transversal_medio": float(np.nanmean(transversal))
                         if np.isfinite(transversal).any() else np.nan,
                         "meses_transversal": int(np.isfinite(transversal).sum()),
                         "correlacao_spreads": float(spread_principal[a].corr(spread_principal[b]))})
    correlacao = pd.DataFrame(corr)
    log("leituras descritivas prontas")

    quant_1997 = _quant_desde(cfg, prm, ctx_quant, [s for s in sinais if s in SINAIS_QUANT], log)

    diag = {"sem_retorno_no_quintil": sem_retorno,
            "saidas": {"tipos": pd.Series([str(t) for t in dados.tipo_saida]).value_counts().to_dict()},
            "quintis": {s: tamanhos_quintis(calc[s]["q"], vm, grupos) for s in sinais}}
    log("pronto")
    return ResultadoSinal(cfg=cfg, periodos=periodos, sinais=sinais, cobertura=cobertura,
                          minimo_detectavel=minimo_detectavel, quintis_mensal=quintis_mensal, ic_mensal=ic_mensal_df,
                          spreads=spreads, ic=ic_tab, hipoteses=hipoteses, monotonicidade=monotonicidade_df,
                          giro=giro_df, subperiodos=subperiodos, nao_financeiras=nao_financeiras,
                          financeiras=financeiras_df, correlacao=correlacao, quant_1997=quant_1997, diagnostico=diag)


def _conferir_config(cfg) -> None:
    """O S lê o fim de série do motor com a (c) ao último preço no principal e a perda total como sensibilidade (nº288):
    a regra do config tem de trazer a classificação das saídas, e a troca documentada (nº280) não se aplica."""
    if cfg.deslistagem not in (deslistagem.SUCESSAO, deslistagem.SUCESSAO_ULTIMO_PRECO):
        raise ValueError(f"o S usa a classificação das saídas (nº180, nº288); deslistagem {cfg.deslistagem!r} não serve")
    if cfg.eventos_societarios != "nenhum":
        raise ValueError("o S não usa a troca documentada (nº280): eventos_societarios tem de ser 'nenhum'")


def _conferir_retorno(quintis_por_sinal: dict, G: np.ndarray) -> dict:
    """Toda empresa num quintil tem retorno no mês seguinte (viva, migrada, vendida ou perdida): NaN seria um buraco,
    e o estudo para."""
    sem_retorno = {s: int(np.sum((q[:-1] > 0) & ~np.isfinite(G[1:]))) for s, q in quintis_por_sinal.items()}
    if any(sem_retorno.values()):
        raise RuntimeError(f"empresas em quintil sem retorno no mês seguinte: {sem_retorno}")
    return sem_retorno


def tamanhos_quintis(quintis, pesos=None, grupos: int = GRUPOS) -> dict:
    """Sem retorno: nos meses com quintil, o tamanho médio de cada quintil, os meses com algum quintil vazio (os
    empates de um sinal discreto, ou concentrado num valor, como o DY zero das não pagadoras) e, com `pesos`, as
    empresas de quintil sem valor de mercado (peso zero na robustez por valor)."""
    Q = np.asarray(quintis)
    com = (Q > 0).any(axis=1)
    contagem = np.stack([(Q == q).sum(axis=1) for q in range(1, grupos + 1)], axis=1)[com]
    saida = {"meses_com_quintil": int(com.sum()),
             "tamanho_medio": [round(float(x), 2) for x in contagem.mean(axis=0)] if len(contagem) else [],
             "meses_com_quintil_vazio": int((contagem == 0).any(axis=1).sum()),
             "meses_com_q1_vazio": int((contagem[:, 0] == 0).sum()) if len(contagem) else 0,
             "meses_com_q5_vazio": int((contagem[:, -1] == 0).sum()) if len(contagem) else 0}
    if pesos is not None:
        p = np.asarray(pesos, dtype=float)
        saida["membros_sem_valor_de_mercado"] = int(((Q > 0) & ~(np.isfinite(p) & (p > 0))).sum())
    return saida


def tabela_cobertura(sinais, mats: dict, eleg: np.ndarray, periodos: list, minimo: int) -> pd.DataFrame:
    """Por sinal e mês: as empresas do universo com o sinal e se o mês entra (≥ `minimo`). Sem retorno."""
    cob = []
    n_universo = eleg.sum(axis=1)
    for s in sinais:
        n = (np.isfinite(mats[s]) & eleg).sum(axis=1)
        for t, p in enumerate(periodos):
            cob.append({"mes": p, "sinal": s, "familia": familia_do_sinal(s), "n_com_sinal": int(n[t]),
                        "no_teste": bool(n[t] >= minimo), "n_universo": int(n_universo[t])})
    return pd.DataFrame(cob)


def tabela_placebo(quintis_por_sinal: dict, G, R: dict, prm: dict, semente_base: int) -> pd.DataFrame:
    """O mínimo detectável de cada sinal pelo placebo (nº287, ponto 13): só a cobertura do sinal entra."""
    mde = []
    for s, q in quintis_por_sinal.items():
        pl = placebo_minimo_detectavel(q, G, R, prm["sementes"], prm["grupos"], semente_base)
        linha = {"sinal": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s),
                 "spread_mensal": pl["spread"]["mensal"], "spread_fixo": pl["spread"]["fixo"],
                 "spread": pl["spread"]["maior"]}
        for h in R:
            linha |= {f"ic{h}_mensal": pl["ic"][h]["mensal"], f"ic{h}_fixo": pl["ic"][h]["fixo"],
                      f"ic{h}": pl["ic"][h]["maior"]}
        mde.append(linha)
    return pd.DataFrame(mde)


def cobertura_e_minimo_detectavel(cfg, ctx=None, progresso: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Só a cobertura e o placebo, sem nenhum retorno de quintil do sinal (nº288): o que se registra antes de abrir o
    resultado. Os mesmos números que `rodar` grava em `cobertura.csv` e `minimo_detectavel.csv` (mesmas sementes).
    """
    prm = parametros(cfg)
    _conferir_config(cfg)
    ctx = ctx or estudo.preparar_contexto(cfg)
    dados = ctx.dados("acao")
    G = retorno_posicao(dados, ctx.cdi().to_numpy(dtype=float))
    R = {h: retorno_horizonte(G, h) for h in prm["horizontes"]}
    eleg = elegiveis(ctx, dados)
    mats = matrizes_sinais(ctx, prm["sinais"])
    q = {s: quintis_painel(mats[s], eleg, prm["grupos"], prm["minimo"]) for s in prm["sinais"]}
    if progresso:
        print("  sinais e cobertura prontos; placebo...", flush=True)
    return (tabela_cobertura(prm["sinais"], mats, eleg, list(ctx.periodos), prm["minimo"]),
            tabela_placebo(q, G, R, prm, cfg.seed_base))


def _quant_desde(cfg, prm, ctx_quant, quant, log) -> pd.DataFrame:
    """Os 8 quant de `inicio_quant` (1997-01) a 2025-12: leitura descritiva (estimativa e t de Newey-West)."""
    if not quant:
        return pd.DataFrame()
    cfg_q = dataclasses.replace(cfg, periodo_inicio=prm["inicio_quant"])
    ctx_q = ctx_quant or estudo.preparar_contexto(cfg_q)
    dados = ctx_q.dados("acao")
    G = retorno_posicao(dados, ctx_q.cdi().to_numpy(dtype=float))
    eleg = elegiveis(ctx_q, dados)
    mats = matrizes_sinais(ctx_q, quant)
    linhas = []
    quintis = {s: quintis_painel(mats[s], eleg, prm["grupos"], prm["minimo"]) for s in quant}
    _conferir_retorno(quintis, G)
    for s in quant:
        q = quintis[s]
        r = retornos_quintis(q, G, None, prm["grupos"])
        tw = _tnw(_spread_log(r, 0, prm["grupos"]), robustez.DEFASAGENS_NW, robustez.MESES_POR_ANO)
        linha = {"sinal": s, "rotulo": ROTULOS[s], "janela": f"{prm['inicio_quant']}–{cfg.periodo_fim}",
                 "q5_q1": tw["estimativa"], "t_q5_q1": tw["t"], "meses_q5_q1": tw["n_meses"]}
        for h in prm["horizontes"]:
            ti = _tnw(ic_mensal(mats[s], retorno_horizonte(G, h), q), defasagem(h))
            linha |= {f"ic{h}": ti["estimativa"], f"t_ic{h}": ti["t"], f"meses_ic{h}": ti["n_meses"]}
        linhas.append(linha)
    log("quant desde 1997 pronto")
    return pd.DataFrame(linhas)


def tabela_hipoteses(spreads: pd.DataFrame, ic: pd.DataFrame, sinais: list) -> pd.DataFrame:
    """S1–S4 pelo critério da nº287 (p de Romano-Wolf na família, unicaudal, 5%): o IC de 12 meses e o Q5 − Q1 de
    pesos iguais com as saídas ao último preço."""
    sp = spreads[(spreads["estatistica"] == "Q5-Q1") & (spreads["peso"] == "igual")
                 & (spreads["saida"] == "ultimo_preco")].set_index("sinal")
    i12 = ic[(ic["h"] == 12) & (ic["saida"] == "ultimo_preco")].set_index("sinal")
    alvos = [(h, s) for h, s in HIPOTESES.items()] + [("S4", m) for m in SINAIS_QUANT]
    linhas = []
    for h, s in alvos:
        if s not in sinais or s not in sp.index or s not in i12.index:
            continue
        e_ic, p_ic = i12.loc[s, "estimativa"], i12.loc[s, "p_rw"]
        e_sp, p_sp = sp.loc[s, "estimativa"], sp.loc[s, "p_rw"]
        linhas.append({"hipotese": h, "sinal": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s),
                       "criterio": "IC de 12 meses > 0 e Q5 − Q1 > 0, p de Romano-Wolf < 5% unicaudal na família; "
                                   "confirmada se as duas, parcial se uma, refutada se nenhuma",
                       "ic12": e_ic, "p_rw_ic12": p_ic, "q5_q1": e_sp, "p_rw_q5_q1": p_sp,
                       "veredito": veredito(e_ic, p_ic, e_sp, p_sp)})
    return pd.DataFrame(linhas)


# ---------------------------------------------------------------------------
# Cache, exportação e dado da interface
# ---------------------------------------------------------------------------


def chave(cfg) -> str:
    """A chave do resultado: o config, o sha da base, o hash de `src/engine/` e o dado (`estudo.chave_cache`)."""
    return estudo.chave_cache(cfg, [], [])


def rodar_ou_ler(cfg, progresso: bool = False) -> ResultadoSinal:
    """O que o notebook chama: o resultado gravado pela exportação com a mesma chave, ou `rodar` e grava."""
    arquivo = estudo.CACHE_RESULTADOS_DIR / f"{cfg.estudo}.pkl"
    k = chave(cfg)
    if arquivo.exists():
        try:
            with open(arquivo, "rb") as f:
                dados = pickle.load(f)
            if isinstance(dados, dict) and dados.get("chave") == k and isinstance(dados.get("res"), ResultadoSinal):
                print(f"Resultado lido do cache ({arquivo.name}, chave {k}): sem recalcular.")  # depois de ler (nº298, A7-05)
                return dados["res"]
        except Exception as e:  # noqa: BLE001
            print(f"cache ilegível ({type(e).__name__}); recalculando")
    print(f"Sem resultado gravado com a chave {k}: rodando o estudo S.")
    res = rodar(cfg, progresso=progresso)
    gravar_cache(res, k)
    return res


def gravar_cache(res: ResultadoSinal, k: str) -> Path | None:
    arquivo = estudo.CACHE_RESULTADOS_DIR / f"{res.cfg.estudo}.pkl"
    try:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        tmp = arquivo.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump({"chave": k, "res": res}, f, protocol=pickle.HIGHEST_PROTOCOL)
        tmp.replace(arquivo)
        return arquivo
    except Exception as e:  # noqa: BLE001
        print(f"cache do estudo S não gravado ({type(e).__name__}: {e})")
        return None


TABELAS = ("cobertura", "minimo_detectavel", "quintis_mensal", "ic_mensal", "spreads", "ic", "hipoteses",
           "monotonicidade", "giro", "subperiodos", "nao_financeiras", "financeiras", "correlacao", "quant_1997")


def exportar(res: ResultadoSinal, destino: Path) -> list[Path]:
    """Grava as tabelas do S em `destino` (`results/S_poder_do_sinal/`) e o `config_usado.json`."""
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    gravados = []
    for nome in TABELAS:
        tab = getattr(res, nome)
        caminho = destino / f"{nome}.csv"
        tab.to_csv(caminho, index=False, encoding="utf-8")
        gravados.append(caminho)
    cfg = dataclasses.replace(res.cfg, versao_base_final=data_io.versao_base_final())
    cfg.extra = {**cfg.extra, "hash_motor": estudo.hash_motor(), "versoes": estudo.versoes_bibliotecas(),
                 "chave_resultado": chave(res.cfg)}  # como os estudos de carteira (nº298, A7r-02)
    cfg.salvar(destino / "config_usado.json")
    gravados.append(destino / "config_usado.json")
    diag = destino / "diagnostico.json"
    diag.write_text(json.dumps({**res.diagnostico, "parametros": parametros(res.cfg), "chave": chave(res.cfg),
                                "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                               ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    gravados.append(diag)
    return gravados


def _indice_acumulado(r: np.ndarray) -> list:
    """Índice acumulado (1 antes do 1º mês com retorno; plano nos meses sem quintil), None antes de começar."""
    r = np.asarray(r, dtype=float)
    ok = np.isfinite(r)
    if not ok.any():
        return [None] * len(r)
    nivel = np.cumprod(1.0 + np.where(ok, r, 0.0))
    primeiro = int(np.argmax(ok))
    return [None if i < primeiro else float(f"{v:.5g}") for i, v in enumerate(nivel)]


def _num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return v
    return float(f"{v:.5g}") if np.isfinite(v) else None


def dados_interface(res: ResultadoSinal) -> dict:
    """O dado da aba do S: os quintis acumulados (pesos iguais, saídas ao último preço), o IC no tempo, a tabela das
    famílias, as hipóteses e o mínimo detectável."""
    grupos = parametros(res.cfg)["grupos"]
    qm = res.quintis_mensal
    qm = qm[(qm["peso"] == "igual") & (qm["saida"] == "ultimo_preco")]
    meses = list(res.periodos[1:])
    quintis = {}
    for s in res.sinais:
        d = qm[qm["sinal"] == s].set_index("mes_retorno").reindex(meses)
        quintis[s] = {c: _indice_acumulado(d[c].to_numpy()) for c in [f"Q{i}" for i in range(1, grupos + 1)] + ["U"]}
    icm = res.ic_mensal[res.ic_mensal["saida"] == "ultimo_preco"]
    ic = {s: {str(h): [_num(v) for v in icm[(icm["sinal"] == s) & (icm["h"] == h)]["ic"].to_numpy()]
              for h in sorted(icm["h"].unique())} for s in res.sinais}
    sp = res.spreads[(res.spreads["estatistica"] == "Q5-Q1") & (res.spreads["peso"] == "igual")
                     & (res.spreads["saida"] == "ultimo_preco")].set_index("sinal")
    i12 = res.ic[(res.ic["h"] == 12) & (res.ic["saida"] == "ultimo_preco")].set_index("sinal")
    mde = res.minimo_detectavel.set_index("sinal")
    hip = res.hipoteses.set_index("sinal") if len(res.hipoteses) else pd.DataFrame()
    tabela = []
    for s in res.sinais:
        tabela.append({"sinal": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s),
                       "q5_q1": _num(sp.loc[s, "estimativa"]), "p_rw_q5_q1": _num(sp.loc[s, "p_rw"]),
                       "mde_q5_q1": _num(mde.loc[s, "spread"]),
                       "ic12": _num(i12.loc[s, "estimativa"]), "p_rw_ic12": _num(i12.loc[s, "p_rw"]),
                       "mde_ic12": _num(mde.loc[s, "ic12"]) if "ic12" in mde.columns else None,
                       "hipotese": hip.loc[s, "hipotese"] if s in hip.index else None,
                       "veredito": hip.loc[s, "veredito"] if s in hip.index else None})
    mono = res.monotonicidade[(res.monotonicidade["peso"] == "igual") & (res.monotonicidade["saida"] == "ultimo_preco")]
    mono = mono.set_index("sinal")
    medias = {s: [_num(mono.loc[s, f"Q{i}"]) for i in range(1, grupos + 1)] for s in res.sinais if s in mono.index}
    return {"sinais": [{"chave": s, "rotulo": ROTULOS[s], "familia": familia_do_sinal(s)} for s in res.sinais],
            "meses_retorno": meses, "meses_formacao": list(res.periodos), "quintis": quintis, "ic": ic, "medias": medias,
            "tabela": tabela, "grupos": grupos, "minimo_empresas": parametros(res.cfg)["minimo"],
            "periodo_inicio": res.cfg.periodo_inicio, "periodo_fim": res.cfg.periodo_fim}
