"""
Diagnóstico do projeto inteiro (nº262; posterior aos resultados, descritivo, sem teste novo e sem veredito): de onde vem
o retorno das 60 estratégias de E a K (Etapa 1) e a robustez e o sobreajuste do conjunto (Etapa 2). As definições
estão na nº262, registradas antes de calcular; nada aqui muda especificação, veredito ou o motor (o código fica fora
de `src/engine/` para não mudar o hash do motor nem invalidar o cache dos estudos). Início único (nº298, A8-10): o E, o
F e o G entram pelas cópias que nascem em 2001 dentro do H (`QE_`, `QF_`, `QG_`), como H–K, e não pela carteira montada
desde 1997 e recortada em 2001; a régua delas é o `A_ref` do H (a rotação sorteada de 2001 não é exportada). Séries
idênticas (o Gordon nas suas 4 versões) entram uma vez só no PBO e no Sharpe deflacionado (nº298, A4-04).

O QUE FAZ, por subcomando:
  - `tabelas`: 1.1 (exposição, da trajetória ilustrativa), 1.2 (escolha × exposição), 2.1 (consistência contra o
    CDI), 2.2 (PBO por CSCV e Sharpe deflacionado), 2.3 (excesso mínimo detectável, lido da exportação) e 2.4 (a
    carteira de todos os principais), das tabelas exportadas em `results/`; grava em `results/diagnostico_projeto/`;
  - `posicoes`: 1.3 (regra de venda: o retorno depois da venda) e 1.4 (concentração), do cache por posição
    (`data/cache/resultados/<estudo>.pkl`, a mesma chave da exportação), no principal e no mensal correspondente;
  - `decomposicao_k`: 1.5, o K − I decomposto, re-simulado; grava em `data/diagnostico_projeto/` (fora de `results/`);
  - `invertidas_h`: 1.6, a fração das compras invertidas do H (o registrador da nº231), re-simulada, só dado de
    operação; grava em `data/diagnostico_projeto/`.

Fórmulas conferidas na fonte (nº262): o CSCV no Algoritmo 2.3 de Bailey, Borwein, López de Prado & Zhu (J. Comput.
Finance, 2017); o Sharpe deflacionado nas eq. 1–2 e o N efetivo na eq. 9 (apêndice A.3) de Bailey & López de Prado
(J. Portfolio Management 40(5), 2014). Os testes sintéticos estão em `src/tests/test_diagnostico_projeto.py`.

Uso:
    python src/scripts/diagnostico_projeto.py tabelas
    python src/scripts/diagnostico_projeto.py posicoes
    python src/scripts/diagnostico_projeto.py decomposicao_k [--cenarios todos]
    python src/scripts/diagnostico_projeto.py invertidas_h
"""
from __future__ import annotations

import argparse
import itertools
import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

RESULTS = REPO_ROOT / "results"
SAIDA = RESULTS / "diagnostico_projeto"
SAIDA_RESIMULADA = REPO_ROOT / "data" / "diagnostico_projeto"
PRINCIPAL = "Q_carteira_corretagem_a12000"
MENSAL = "M_carteira_corretagem_a12000"
BASE_JANELA = "2001-03"  # a 1ª rodada trimestral do H: a base da janela comum (retornos de 2001-04 a 2025-12)
INICIO_CSCV = "2002-01"  # 288 meses: 16 blocos de 18
BLOCOS_CSCV = 16
JANELAS_CDI = (36, 60)
EULER_MASCHERONI = 0.5772156649015329
_Z = NormalDist()

PASTAS = {"E": "E_ranking_valuation", "F": "F_rotacao_valuation", "G": "G_rotacao_venda_lenta", "H": "H_valor_justo",
          "I": "I_valor_justo_combinado", "J": "J_qualidade", "K": "K_qualidade_valor"}
METRICAS_QUANT = ("P_L", "EV_EBITDA", "P_VPA", "DIVIDEND_YIELD", "EV_RECEITA", "FCF_YIELD", "PEG", "LUCRO_RESIDUAL")
METODOS_H = ("LR", "GORDON", "DCF", "EPV")
ESTRATEGIAS_J = ("QMJ", "FSCORE", "RENTABILIDADE", "CRESCIMENTO", "SEGURANCA", "PAYOUT")


# ---------------------------------------------------------------------------
# O conjunto das 60 estratégias (nº262)
# ---------------------------------------------------------------------------


def estrategias() -> pd.DataFrame:
    """
    Uma linha por estratégia: `id` (estudo:chave), `estudo` (o grupo: E, F, G, H, H_ord, I, J, K), `pasta` (onde está a
    curva), `chave` (o nome da série nas curvas), `regua` (a aleatória com a mesma mecânica, na mesma pasta) e
    `regua_sem_cx` (True quando a estratégia usa o `A_ref` no lugar da régua própria: o H com beta, o H_ord e as cópias
    de 2001 do F e do G, sem a rotação sorteada).
    """
    linhas = []
    # o E, o F e o G pelas cópias de 2001 do H, com o A_ref do H (nº298, A8-10); a do F e a do G sem a régua própria
    for e, prefixo, sem_propria in (("E", "QE_", False), ("F", "QF_", True), ("G", "QG_", True)):
        linhas += [(e, "H", prefixo + m, "A_ref", sem_propria) for m in METRICAS_QUANT]
    for m in METODOS_H:
        linhas += [("H", "H", m, "CX_" + m, False), ("H", "H", m + "_OTIM", "CX_" + m + "_OTIM", False)]
    linhas += [("H", "H", m, "CX_" + m, False) for m in ("BAZIN", "GRAHAM")]
    linhas += [("H", "H", m + "_BETA", "A_ref", True) for m in ("LR", "GORDON", "DCF")]
    for m in ("LR", "GORDON", "DCF"):
        linhas += [("H_ord", "I", "HORD_" + m, "A_ref", True), ("H_ord", "I", "HORD_" + m + "_OTIM", "A_ref", True)]
    linhas += [("I", "I", c, "CX_" + c, False)
               for c in ("COM_CONFIANCA", "COM_CONFIANCA_OTIM", "SEM_CONFIANCA", "SEM_CONFIANCA_OTIM")]
    for s in ESTRATEGIAS_J:
        linhas += [("J", "J", s, "CX_" + s, False), ("J", "J", s + "_NUNCA", "A_ref", False)]
    linhas.append(("K", "K", "K", "CX_K", False))
    df = pd.DataFrame(linhas, columns=["estudo", "pasta", "chave", "regua", "regua_sem_cx"])
    df.insert(0, "id", df["estudo"] + ":" + df["chave"])
    return df


def principais() -> dict[str, list[tuple[str, str]]]:
    """Os blocos da 2.4 (nº262): (pasta, chave) de cada estudo, peso igual dentro do bloco."""
    return {"E": [("H", "QE_" + m) for m in METRICAS_QUANT], "F": [("H", "QF_" + m) for m in METRICAS_QUANT],
            "G": [("H", "QG_" + m) for m in METRICAS_QUANT], "H": [("H", m) for m in ("LR", "GORDON", "DCF")],
            "I": [("I", "COM_CONFIANCA")], "J": [("J", "QMJ")], "K": [("K", "K")]}


# ---------------------------------------------------------------------------
# Funções puras
# ---------------------------------------------------------------------------


def cagr(q: pd.Series) -> float:
    """CAGR de uma quota da base (1º elemento) ao fim, em meses."""
    q = q.dropna()
    return float((q.iloc[-1] / q.iloc[0]) ** (12.0 / (len(q) - 1)) - 1.0)


def drawdown_maximo(q: pd.Series) -> float:
    q = q.dropna()
    return float((q / q.cummax() - 1.0).min())


def exposicao(hist: pd.DataFrame) -> dict:
    """
    1.1 (nº262, com a correção da nº263) numa trajetória (`historico` do motor, índice = mês, já recortado da base ao
    fim; a 1ª linha é a base): fração do tempo e do capital investido, retorno anualizado da parte investida e do caixa,
    e as contribuições ao retorno anual (somam 12 × a média do retorno mensal). O retorno do mês é o do motor
    (`metrics.serie_retorno_periodo`: o custo da rodada contra o capital do instante do fluxo, nº227), o mesmo da quota
    exportada; o do caixa, os juros sobre o patrimônio do mês anterior; o da parte investida, o resto (preço,
    provento, corretagem e imposto).
    """
    from engine import metrics
    r = metrics.serie_retorno_periodo(hist).to_numpy(dtype=float)[1:]
    v = hist["valor_carteira"].to_numpy(dtype=float)
    c = hist["caixa_ocioso_fim_periodo"].to_numpy(dtype=float)
    juros = hist["juros_caixa_periodo"].to_numpy(dtype=float)[1:]
    v0, c0 = v[:-1], c[:-1]
    s0 = v0 - c0
    g_cx = juros / v0
    g_inv = r - g_cx  # contribuição da parte investida no mês, sobre o patrimônio do mês anterior
    inv = s0 > 1e-9
    cx = c0 > 1e-9

    def anual(contrib, peso, mask):
        if not mask.any():
            return np.nan
        fator = np.prod(1.0 + contrib[mask] / peso[mask])
        return float(fator ** (12.0 / mask.sum()) - 1.0) if fator > 0 else np.nan

    return {
        "fracao_tempo_investido": float(inv.mean()),
        "fracao_capital_investido": float(np.mean(s0 / v0)),
        "retorno_anual_investido": anual(g_inv, s0 / v0, inv),
        "retorno_anual_caixa": anual(g_cx, c0 / v0, cx),
        "retorno_medio_investido": float(12.0 * np.mean(g_inv) / np.mean(s0 / v0)) if inv.any() else np.nan,
        "contribuicao_investido": float(12.0 * np.mean(g_inv)),
        "contribuicao_caixa": float(12.0 * np.mean(g_cx)),
        "retorno_medio_anual": float(12.0 * np.mean(r)),
        "cagr_trajetoria": float(np.prod(1.0 + r) ** (12.0 / len(r)) - 1.0),
    }


def fracao_janelas_acima(q: pd.Series, q_ref: pd.Series, meses: int) -> float:
    """2.1: a fração das janelas móveis de `meses` (passo de 1 mês) em que a quota rende mais que a referência."""
    a = (q / q.shift(meses)).iloc[meses:]
    b = (q_ref / q_ref.shift(meses)).iloc[meses:]
    return float((a > b).mean()) if len(a) else np.nan


def maior_periodo_abaixo(q: pd.Series, q_ref: pd.Series) -> tuple[int, bool]:
    """
    2.1: a maior duração, em meses, em que a razão quota ÷ quota da referência fica abaixo do máximo anterior (do pico
    até recuperá-lo); e se esse período foi recuperado dentro da janela.
    """
    rel = (q / q_ref).to_numpy(dtype=float)
    pico, ini, melhor, recuperado = rel[0], None, 0, True
    for t in range(1, len(rel)):
        if rel[t] >= pico:
            if ini is not None and t - ini > melhor:
                melhor, recuperado = t - ini, True
            pico, ini = rel[t], None
        elif ini is None:
            ini = t - 1  # o mês anterior era o pico
    if ini is not None and len(rel) - 1 - ini > melhor:
        melhor, recuperado = len(rel) - 1 - ini, False
    return int(melhor), bool(recuperado)


def pbo_cscv(m: np.ndarray, s: int = BLOCOS_CSCV) -> dict:
    """
    PBO por CSCV (Bailey, Borwein, López de Prado & Zhu, Algoritmo 2.3): `m` T × N (desempenho por período e
    estratégia, T múltiplo de `s`), `s` blocos contíguos, todas as combinações de s/2 blocos como treino e o
    complemento como teste; a melhor no treino pelo Sharpe (média ÷ desvio), o posto dela no teste (1 = pior, N =
    melhor; empate pela média dos postos), ω = posto ÷ (N + 1), λ = ln(ω ÷ (1 − ω)); PBO = fração dos λ ≤ 0.
    """
    m = np.asarray(m, dtype=float)
    t, n = m.shape
    if t % s or s % 2:
        raise ValueError(f"T = {t} precisa ser múltiplo de S = {s}, e S par")
    duplicadas = [(i, j) for i in range(n) for j in range(i + 1, n) if np.array_equal(m[:, i], m[:, j])]
    if duplicadas:  # empate exato no treino e no teste: o logit 0 contaria como sobreajuste (nº298, A4-05)
        raise ValueError(f"colunas idênticas no CSCV (tire as cópias antes, `sem_copias`): {duplicadas[:5]}")
    blocos = m.reshape(s, t // s, n)
    soma, soma2 = blocos.sum(axis=1), (blocos ** 2).sum(axis=1)
    k = t // 2

    def sharpe(idx):
        sm, sq = soma[list(idx)].sum(axis=0), soma2[list(idx)].sum(axis=0)
        media = sm / k
        dp = np.sqrt(np.maximum(sq - k * media ** 2, 0.0) / (k - 1))
        return np.where(dp > 0, media / np.where(dp > 0, dp, 1.0), 0.0)

    logits, melhores = [], []
    todos = set(range(s))
    for treino in itertools.combinations(range(s), s // 2):
        teste = tuple(sorted(todos - set(treino)))
        sr_treino, sr_teste = sharpe(treino), sharpe(teste)
        escolhida = int(np.argmax(sr_treino))
        x = sr_teste[escolhida]
        posto = 1.0 + np.sum(sr_teste < x) + 0.5 * (np.sum(sr_teste == x) - 1)
        w = posto / (n + 1.0)
        logits.append(math.log(w / (1.0 - w)))
        melhores.append(escolhida)
    logits = np.array(logits)
    return {"pbo": float(np.mean(logits <= 0)), "logits": logits, "n_combinacoes": len(logits),
            "escolhidas": np.bincount(melhores, minlength=n)}


def sem_copias(m: pd.DataFrame) -> tuple[pd.DataFrame, list[tuple[str, str]]]:
    """As colunas da matriz de excessos sem as cópias exatas (fica a 1ª de cada grupo, na ordem do conjunto) e a lista
    (cópia, igual a) do que saiu (nº298, A4-04: no principal, as 4 versões do Gordon são a mesma série)."""
    ficam, saem = [], []
    for c in m.columns:
        igual = next((f for f in ficam if np.array_equal(m[c].to_numpy(), m[f].to_numpy(), equal_nan=True)), None)
        if igual is None:
            ficam.append(c)
        else:
            saem.append((c, igual))
    return m[ficam], saem


def pbo_nulo(t: int, n: int, rho: float, s: int = BLOCOS_CSCV, sementes: int = 40) -> np.ndarray:
    """
    A distribuição do PBO sob a nula de nenhuma habilidade, na forma da matriz real (nº298, A4-05): `n` estratégias
    permutáveis, `t` meses, correlação média `rho` (um fator comum normal com peso √ρ e o resto independente), o mesmo
    CSCV com `s` blocos; uma amostra por semente. Lido contra ela, um PBO dentro do intervalo do nulo é ordem instável e
    um acima do quantil de 95%, reversão da ordem.
    """
    rho = float(min(max(rho, 0.0), 0.999))
    saida = []
    for semente in range(sementes):
        rng = np.random.default_rng(1000 + semente)
        comum = rng.standard_normal((t, 1))
        x = np.sqrt(rho) * comum + np.sqrt(1.0 - rho) * rng.standard_normal((t, n))
        saida.append(pbo_cscv(x, s)["pbo"])
    return np.array(saida)


def correlacao_media(m: np.ndarray) -> float:
    """A correlação média fora da diagonal, pesos iguais (eq. 8 de Bailey & López de Prado, 2014)."""
    c = np.corrcoef(np.asarray(m, dtype=float), rowvar=False)
    k = c.shape[0]
    return float((c.sum() - np.trace(c)) / (k * (k - 1)))


def n_efetivo(rho: float, m: int) -> float:
    """O número de tentativas independentes implícito (eq. 9): N̂ = ρ̄ + (1 − ρ̄)·M."""
    return float(rho + (1.0 - rho) * m)


def sr0_esperado(var_sr: float, n: float) -> float:
    """O máximo esperado dos Sharpe de N tentativas sem habilidade (eq. 1; SR₀ da eq. 2), na frequência dos Sharpe."""
    if n <= 1:
        return 0.0
    g = EULER_MASCHERONI
    return float(math.sqrt(var_sr) * ((1 - g) * _Z.inv_cdf(1 - 1 / n) + g * _Z.inv_cdf(1 - 1 / (n * math.e))))


def sharpe_deflacionado(sr: float, t: int, assimetria: float, curtose: float, var_sr: float, n: float) -> float:
    """DSR (eq. 2): Z[(SR̂ − SR₀)·√(T − 1) ÷ √(1 − γ₃·SR̂ + (γ₄ − 1)/4·SR̂²)], com γ₄ a curtose (Normal = 3)."""
    sr0 = sr0_esperado(var_sr, n)
    return float(_Z.cdf((sr - sr0) * math.sqrt(t - 1) / math.sqrt(1 - assimetria * sr + (curtose - 1) / 4 * sr ** 2)))


def momentos(x: np.ndarray) -> tuple[float, float, float, float]:
    """Média, desvio (amostral), assimetria e curtose (não o excesso) de uma série."""
    x = np.asarray(x, dtype=float)
    mu, dp = x.mean(), x.std(ddof=1)
    z = (x - mu) / x.std(ddof=0)
    return float(mu), float(dp), float(np.mean(z ** 3)), float(np.mean(z ** 4))


# ---------------------------------------------------------------------------
# Leitura das exportações
# ---------------------------------------------------------------------------


def cenarios() -> list[str]:
    """Os 30 cenários da grade (nº219), pelos nomes das pastas do K."""
    return sorted(p.name for p in (RESULTS / PASTAS["K"]).iterdir() if p.is_dir() and p.name[:2] in ("Q_", "M_"))


def curvas(pasta: str, cenario: str) -> pd.DataFrame:
    return pd.read_parquet(RESULTS / PASTAS[pasta] / cenario / "equity_curve.parquet")


def quota(cv: pd.DataFrame, chave: str) -> pd.Series:
    """A quota exportada (mediana nas aleatórias) recortada na janela comum e rebaseada em 1."""
    col = "quota_cdi" if chave == "CDI" else ("quota_ibovespa" if chave == "IBOV" else f"quota_{chave}_mediana")
    s = cv[col].loc[BASE_JANELA:]
    return s / s.iloc[0]


def auditoria(pasta: str, cenario: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / PASTAS[pasta] / cenario / "auditoria_ilustrativa.csv", dtype={"periodo": str})


# ---------------------------------------------------------------------------
# Subcomando `tabelas`
# ---------------------------------------------------------------------------


def _todas_as_curvas(cenario: str) -> dict[str, pd.DataFrame]:
    return {p: curvas(p, cenario) for p in PASTAS}


def tabela_exposicao(cens: list[str]) -> pd.DataFrame:
    """1.1 nos cenários pedidos (ilustrativa; nº262)."""
    est = estrategias()
    linhas = []
    for cen in cens:
        auds = {p: auditoria(p, cen) for p in PASTAS}
        cvs = _todas_as_curvas(cen)
        for _, e in est.iterrows():
            a = auds[e.pasta]
            h = a[a["variante"] == e.chave].set_index("periodo").loc[BASE_JANELA:]
            if h.empty:  # as de beta só no principal
                continue
            d = exposicao(h)
            q_cdi = quota(cvs[e.pasta], "CDI")
            linhas.append({"cenario": cen, "id": e.id, "estudo": e.estudo, "chave": e.chave, **d,
                           "cagr_exportado": cagr(quota(cvs[e.pasta], e.chave)), "cagr_cdi": cagr(q_cdi),
                           "ilustrativa_e_uma_simulacao": e.estudo == "J"})
    return pd.DataFrame(linhas)


def tabela_escolha_exposicao(cens: list[str]) -> pd.DataFrame:
    """1.2 (nº262): estratégia − CDI = (estratégia − régua) + (régua − CDI), CAGR das curvas exportadas na janela comum."""
    est = estrategias()
    linhas = []
    for cen in cens:
        cvs = _todas_as_curvas(cen)
        for _, e in est.iterrows():
            cv = cvs[e.pasta]
            if f"quota_{e.chave}_mediana" not in cv:
                continue
            c_e, c_r, c_cdi = cagr(quota(cv, e.chave)), cagr(quota(cv, e.regua)), cagr(quota(cv, "CDI"))
            linhas.append({"cenario": cen, "id": e.id, "estudo": e.estudo, "chave": e.chave, "regua": e.regua,
                           "regua_sem_cx": e.regua_sem_cx, "cagr": c_e, "cagr_regua": c_r, "cagr_cdi": c_cdi,
                           "estrategia_menos_cdi": c_e - c_cdi, "escolha": c_e - c_r, "exposicao": c_r - c_cdi})
    return pd.DataFrame(linhas)


def tabela_consistencia(cens: list[str]) -> pd.DataFrame:
    """2.1 (nº262), com o `A_ref` e o Ibovespa (do E) como contexto."""
    est = estrategias()
    linhas = []
    for cen in cens:
        cvs = _todas_as_curvas(cen)
        alvos = [(e.id, e.estudo, e.pasta, e.chave) for e in est.itertuples()]
        alvos += [("ref:A_ref", "ref", "H", "A_ref"), ("ref:IBOV", "ref", "H", "IBOV")]
        for id_, estudo, pasta, chave in alvos:
            cv = cvs[pasta]
            if chave not in ("IBOV",) and f"quota_{chave}_mediana" not in cv:
                continue
            q, q_cdi = quota(cv, chave), quota(cv, "CDI")
            meses, rec = maior_periodo_abaixo(q, q_cdi)
            linhas.append({"cenario": cen, "id": id_, "estudo": estudo,
                           **{f"fracao_janelas_{j}m_acima_cdi": fracao_janelas_acima(q, q_cdi, j) for j in JANELAS_CDI},
                           "maior_periodo_abaixo_cdi_meses": meses, "recuperado": rec})
    return pd.DataFrame(linhas)


def matriz_excessos(cenario: str, ids: list[str] | None = None) -> pd.DataFrame:
    """Os excessos mensais sobre o CDI investível das estratégias (colunas = id), de 2002-01 a 2025-12."""
    est = estrategias()
    cvs = _todas_as_curvas(cenario)
    cols = {}
    for e in est.itertuples():
        cv = cvs[e.pasta]
        if f"quota_{e.chave}_mediana" not in cv or (ids is not None and e.id not in ids):
            continue
        r = quota(cv, e.chave).pct_change()
        r_cdi = quota(cv, "CDI").pct_change()
        cols[e.id] = (r - r_cdi).loc[INICIO_CSCV:]
    return pd.DataFrame(cols)


def tabela_sobreajuste(cens: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """2.2 (nº262): o PBO (todas, fundamentalistas, quant) por cenário e o DSR das 5 de maior Sharpe no principal."""
    est = estrategias().set_index("id")
    linhas = []
    copias = []
    for cen in cens:
        m = matriz_excessos(cen)
        if cen != PRINCIPAL:
            m = m[[c for c in m.columns if not c.endswith("_BETA")]]
        m, saem = sem_copias(m)
        copias += [{"cenario": cen, "copia": c, "igual_a": f} for c, f in saem]
        for conjunto, cols in (("todas", list(m.columns)),
                               ("fundamentalistas", [c for c in m.columns if est.loc[c, "estudo"] not in ("E", "F", "G")]),
                               ("quant", [c for c in m.columns if est.loc[c, "estudo"] in ("E", "F", "G")])):
            r = pbo_cscv(m[cols].to_numpy())
            escolhida = cols[int(np.argmax(r["escolhidas"]))]
            linha = {"cenario": cen, "conjunto": conjunto, "n_estrategias": len(cols), "meses": len(m),
                     "pbo": r["pbo"], "logit_mediano": float(np.median(r["logits"])),
                     "mais_escolhida_no_treino": escolhida,
                     "fracao_mais_escolhida": float(r["escolhidas"].max() / r["n_combinacoes"])}
            if cen == PRINCIPAL:  # a distribuição nula do PBO na mesma forma (nº298, A4-05)
                nulo = pbo_nulo(len(m), len(cols), correlacao_media(m[cols].to_numpy()))
                linha.update({"pbo_nulo_p05": float(np.quantile(nulo, 0.05)), "pbo_nulo_mediana": float(np.median(nulo)),
                              "pbo_nulo_p95": float(np.quantile(nulo, 0.95)), "pbo_nulo_amostras": len(nulo)})
            linhas.append(linha)
    pbo = pd.DataFrame(linhas)
    pbo.attrs["copias"] = pd.DataFrame(copias, columns=["cenario", "copia", "igual_a"])

    m, _ = sem_copias(matriz_excessos(PRINCIPAL))
    t, n_m = m.shape
    srs = m.mean() / m.std(ddof=1)
    rho = correlacao_media(m.to_numpy())
    n_hat = n_efetivo(rho, n_m)
    var_sr = float(srs.var(ddof=1))
    dsr = []
    for id_ in srs.sort_values(ascending=False).index[:5]:
        mu, dp, g3, g4 = momentos(m[id_].to_numpy())
        dsr.append({"id": id_, "sharpe_mensal": mu / dp, "sharpe_anualizado": mu / dp * math.sqrt(12),
                    "assimetria": g3, "curtose": g4, "meses": t, "n_tentativas": n_m, "correlacao_media": rho,
                    "n_efetivo": n_hat, "var_sharpe_mensal": var_sr, "sr0_mensal": sr0_esperado(var_sr, n_hat),
                    "sr0_anualizado": sr0_esperado(var_sr, n_hat) * math.sqrt(12),
                    "dsr": sharpe_deflacionado(mu / dp, t, g3, g4, var_sr, n_hat),
                    "dsr_com_n_igual_a_m": sharpe_deflacionado(mu / dp, t, g3, g4, var_sr, n_m)})
    return pbo, pd.DataFrame(dsr)


ROBUSTEZ_REGUA = {"E": "aleatorio", "F": "rotacao", "G": "rotacao", "H": "cx", "I": "cx", "J": "cx", "K": "cx"}
# as linhas das tabelas de robustez que são réguas ou cópias de outro estudo (o H_ord, no I, é estratégia do conjunto)
PREFIXOS_REFERENCIA = ("Caixa espelhado", "Aleatório", "Rotação", "H · ", "I · ", "J · ", "E · ", "F · ", "G · ")


def tabela_minimo_detectavel() -> pd.DataFrame:
    """2.3 (nº262): o excesso mínimo detectável (80%) da exportação, no principal, contra a régua e contra o CDI."""
    linhas = []
    # o E, o F e o G pelas cópias de 2001 do H, só contra o CDI: a robustez contra a régua não é exportada para elas
    # (nº298, A8-10)
    arq = RESULTS / PASTAS["H"] / "robustez_vs_cdi_a12000.csv"
    r = pd.read_csv(arq)
    r = r[r["cenario"] == PRINCIPAL]
    for estudo in ("E", "F", "G"):
        for _, x in r[r["serie"].astype(str).str.startswith(estudo + " · ")].iterrows():
            linhas.append({"estudo": estudo, "contra": "cdi", "arquivo": arq.name, "serie": x["serie"], "referencia": False,
                           "familia": x.get("familia", ""), "excesso_anualizado": x["excesso anualizado (log)"],
                           "minimo_detectavel": x["excesso mínimo detectável (80%)"], "meses": x["meses testados"]})
    for estudo, pasta in PASTAS.items():
        if estudo in ("E", "F", "G"):
            continue
        for alvo, nome in (("regua", ROBUSTEZ_REGUA[estudo]), ("cdi", "cdi")):
            arq = RESULTS / pasta / f"robustez_vs_{nome}_a12000.csv"
            r = pd.read_csv(arq)
            r = r[r["cenario"] == PRINCIPAL]
            for _, x in r.iterrows():
                linhas.append({"estudo": estudo, "contra": alvo, "arquivo": arq.name, "serie": x["serie"],
                               "referencia": str(x["serie"]).startswith(PREFIXOS_REFERENCIA),
                               "familia": x.get("familia", ""), "excesso_anualizado": x["excesso anualizado (log)"],
                               "minimo_detectavel": x["excesso mínimo detectável (80%)"], "meses": x["meses testados"]})
    return pd.DataFrame(linhas)


def tabela_todos_os_principais(cens: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """2.4 (nº262): peso igual entre os 7 blocos, rebalanceado todo mês; ao lado do CDI, do Ibovespa e do `A_ref`."""
    linhas, curva_principal = [], None
    for cen in cens:
        cvs = _todas_as_curvas(cen)
        blocos = {}
        for nome, membros in principais().items():
            rs = pd.concat([quota(cvs[p], c).pct_change() for p, c in membros], axis=1)
            blocos[nome] = rs.mean(axis=1)
        r = pd.DataFrame(blocos).mean(axis=1).fillna(0.0)
        q = (1 + r).cumprod()
        q_cdi, q_ibov, q_a = quota(cvs["H"], "CDI"), quota(cvs["H"], "IBOV"), quota(cvs["H"], "A_ref")
        for nome, s in (("todos_os_principais", q), ("CDI", q_cdi), ("Ibovespa", q_ibov), ("A_ref (de 2001)", q_a)):
            rr = s.pct_change().dropna()
            ex = rr - q_cdi.pct_change().dropna()
            meses, rec = maior_periodo_abaixo(s, q_cdi)
            linhas.append({"cenario": cen, "serie": nome, "cagr": cagr(s), "volatilidade": float(rr.std() * math.sqrt(12)),
                           "drawdown_maximo": drawdown_maximo(s),
                           "sharpe_sobre_cdi": float(ex.mean() / ex.std() * math.sqrt(12)) if nome != "CDI" else np.nan,
                           **{f"fracao_janelas_{j}m_acima_cdi": fracao_janelas_acima(s, q_cdi, j) for j in JANELAS_CDI},
                           "maior_periodo_abaixo_cdi_meses": meses, "recuperado": rec})
        if cen == PRINCIPAL:
            curva_principal = pd.DataFrame({"todos_os_principais": q, **{f"bloco_{k}": (1 + v.fillna(0)).cumprod()
                                                                         for k, v in blocos.items()},
                                            "CDI": q_cdi, "Ibovespa": q_ibov})
    return pd.DataFrame(linhas), curva_principal


def cmd_tabelas(_args) -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    cens = cenarios()
    tabelas = {
        "1_1_exposicao.csv": tabela_exposicao(cens),
        "1_2_escolha_exposicao.csv": tabela_escolha_exposicao(cens),
        "2_1_consistencia_cdi.csv": tabela_consistencia(cens),
        "2_3_minimo_detectavel.csv": tabela_minimo_detectavel(),
    }
    pbo, dsr = tabela_sobreajuste(cens)
    tabelas["2_2_pbo_cscv.csv"], tabelas["2_2_sharpe_deflacionado.csv"] = pbo, dsr
    tabelas["2_2_copias_removidas.csv"] = pbo.attrs["copias"]
    todos, curva = tabela_todos_os_principais(cens)
    tabelas["2_4_todos_os_principais.csv"] = todos
    tabelas["2_4_curva_principal.csv"] = curva
    for nome, df in tabelas.items():
        df.to_csv(SAIDA / nome, index=nome == "2_4_curva_principal.csv")
        print(f"{nome}: {len(df)} linhas")


# ---------------------------------------------------------------------------
# Subcomando `posicoes` (1.3 e 1.4, do cache por posição)
# ---------------------------------------------------------------------------


def _contexto_mercado():
    """O contexto do E (1997–2025: cobre a janela de todos), só para o mercado, o universo e as empresas."""
    from engine import config as config_mod, estudo as estudo_mod
    cfg = config_mod.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / PASTAS["E"] / "config.yaml")
    return estudo_mod.preparar_contexto(cfg)


def retorno_total(dados) -> np.ndarray:
    """O retorno total mensal [T, K] da série do cenário (preço + provento ÷ preço anterior); 0 fora da vida da ação."""
    p, d = dados.preco, dados.dividendo_por_acao
    with np.errstate(invalid="ignore", divide="ignore"):
        r = (p[1:] + d[1:]) / p[:-1] - 1.0
    r = np.where(dados.presente[1:] & dados.presente[:-1] & (p[:-1] > 0), r, 0.0)
    return np.vstack([np.zeros((1, p.shape[1])), np.nan_to_num(r)])


def retorno_posterior(r: np.ndarray, t: int, i: int, h: int) -> float:
    return float(np.prod(1.0 + r[t + 1:t + 1 + h, i]) - 1.0)


def media_universo_posterior(r: np.ndarray, mascara_t: np.ndarray, t: int, h: int) -> float:
    idx = np.flatnonzero(mascara_t)
    return float(np.mean(np.prod(1.0 + r[t + 1:t + 1 + h][:, idx], axis=0) - 1.0)) if len(idx) else np.nan


def contribuicoes(il, dados, r: np.ndarray, empresa: np.ndarray, periodos_ctx: list[str]) -> pd.Series:
    """1.4: a contribuição de cada empresa = Σ peso no fim do mês anterior × retorno total do mês, na janela comum."""
    pos = {p: k for k, p in enumerate(periodos_ctx)}
    col = {tk: k for k, tk in enumerate(dados.tickers)}
    hist = il.historico
    meses = [p for p in il.periodos if p > BASE_JANELA]
    contrib: dict[str, float] = {}
    for p in meses:
        anterior = il.periodos[il.periodos.index(p) - 1]
        v = float(hist.loc[anterior, "valor_carteira"])
        if v <= 0:
            continue
        ta, tt = pos[anterior], pos[p]
        for tk, qtd in il.holdings_por_periodo.get(anterior, {}).items():
            i = col[tk]
            peso = qtd * dados.preco[ta, i] / v
            contrib[empresa[i]] = contrib.get(empresa[i], 0.0) + peso * r[tt, i]
    return pd.Series(contrib, dtype=float).sort_values(ascending=False)


def resumo_concentracao(c: pd.Series) -> dict:
    total = float(c.sum())
    acum = c.cumsum()
    n50 = int(np.searchsorted(acum.to_numpy(), 0.5 * total) + 1) if total > 0 else np.nan
    return {"empresas_na_carteira": int(len(c)), "contribuicao_total": total,
            "peso_5_maiores": float(c.iloc[:5].sum() / total) if total > 0 else np.nan,
            "empresas_para_50pct": n50}


def cmd_posicoes(_args) -> None:
    import gc
    import pickle
    from engine import estudo as estudo_mod
    SAIDA.mkdir(parents=True, exist_ok=True)
    ctx = _contexto_mercado()
    empresa = ctx.empresa_por_indice()
    dados = ctx.dados("carteira")
    r = retorno_total(dados)
    pos = {p: k for k, p in enumerate(ctx.periodos)}
    universo = ctx.mascara(apenas_escolhidos=True)
    est = estrategias()
    vendas_linhas, conc_linhas = [], []
    for pasta in sorted(set(est["pasta"])):
        print(f"lendo o cache do {pasta}…", flush=True)
        with open(REPO_ROOT / "data" / "cache" / "resultados" / f"{pasta}.pkl", "rb") as f:
            res = pickle.load(f)["res"]
        for cen in (PRINCIPAL, MENSAL):
            for e in est[est["pasta"] == pasta].itertuples():
                rv = res.resultados.get((e.chave, cen, 10))
                if rv is None:
                    continue
                il = rv.ilustrativa
                c = contribuicoes(il, dados, r, empresa, ctx.periodos)
                ops = rv.operacional or {}
                conc_linhas.append({"cenario": cen, "id": e.id, "estudo": e.estudo,
                                    "posicoes_medias": float(il.historico.loc[BASE_JANELA:, "n_ativos_carteira"].mean()),
                                    "giro_anual": ops.get("giro_anual", 0.0),
                                    "prazo_medio_meses": estudo_mod.prazo_medio_permanencia(rv, il.periodos),
                                    "ilustrativa_e_uma_simulacao": e.estudo == "J", **resumo_concentracao(c),
                                    "5_maiores": "; ".join(f"{k} {v:+.3f}" for k, v in c.iloc[:5].items())})
                for v in il.vendas:
                    if v.get("motivo") in ("fim_de_serie", "perda_total") or v["periodo"] <= BASE_JANELA:
                        continue
                    t, i = pos[v["periodo"]], dados.tickers.index(v["ticker"])
                    linha = {"cenario": cen, "id": e.id, "estudo": e.estudo, "periodo": v["periodo"],
                             "ticker": v["ticker"], "motivo": v["motivo"]}
                    for h in (12, 36):
                        if t + h < len(ctx.periodos):
                            ri = retorno_posterior(r, t, i, h)
                            ru = media_universo_posterior(r, universo[t], t, h)
                            linha[f"excesso_{h}m"] = ri - ru
                    vendas_linhas.append(linha)
        del res
        gc.collect()
    conc = pd.DataFrame(conc_linhas)
    vendas = pd.DataFrame(vendas_linhas)
    agg = []
    for (cen, id_, estudo, motivo), g in vendas.groupby(["cenario", "id", "estudo", "motivo"]):
        linha = {"cenario": cen, "id": id_, "estudo": estudo, "motivo": motivo, "vendas": len(g)}
        for h in (12, 36):
            x = g[f"excesso_{h}m"].dropna() if f"excesso_{h}m" in g else pd.Series(dtype=float)
            linha.update({f"n_{h}m": len(x), f"mediana_excesso_{h}m": x.median() if len(x) else np.nan,
                          f"media_excesso_{h}m": x.mean() if len(x) else np.nan,
                          f"fracao_positiva_{h}m": float((x > 0).mean()) if len(x) else np.nan})
        agg.append(linha)
    conc.to_csv(SAIDA / "1_4_concentracao.csv", index=False)
    vendas.to_csv(SAIDA / "1_3_vendas_retorno_posterior.csv", index=False)
    pd.DataFrame(agg).to_csv(SAIDA / "1_3_resumo_retorno_posterior.csv", index=False)
    print(f"1.3: {len(vendas)} vendas; 1.4: {len(conc)} trajetórias")


# ---------------------------------------------------------------------------
# Re-simulações (1.5 e 1.6), fora de results/
# ---------------------------------------------------------------------------


def _contexto_estudo(pasta: str):
    from engine import config as config_mod, estudo as estudo_mod
    cfg = config_mod.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / PASTAS[pasta] / "config.yaml")
    return estudo_mod.preparar_contexto(cfg)


def _cenario(nome: str):
    from engine import config as config_mod
    return config_mod.como_cenario(nome)


def _rodar(ctx, variante, cen_nome: str):
    from engine import estudo as estudo_mod
    c = _cenario(cen_nome)
    aporte = estudo_mod.config_mod.aporte_do_cenario(c, ctx.cfg.aporte_anual)
    return estudo_mod.rodar_variante(ctx, variante, c.frequencia, c.tratamento, 10, custo=c.custo, aporte=aporte)


def variantes_decomposicao_k(ctx) -> dict:
    """1.5 (nº262): o I principal, uma mudança por vez, e o K; o mesmo motor e o mesmo decisor de `tese`."""
    from engine import estudo as estudo_mod, tese
    vc = ctx.valor_combinado()
    q = ctx.qualidade()
    aprovada = np.asarray(q.aprovada["QMJ"], dtype=bool)
    excluida = np.asarray(ctx._qualidade["insumos"].excluida, dtype=bool)

    def decisor(filtro_extra=None, quebra=False):
        d = tese.decisor_combinado(vc, venda="base", confianca=True)
        if filtro_extra is not None:
            d = tese.DecisorTese(v_cons=d.v_cons, v_base=d.v_base, v_venda=d.v_venda, aplicavel=d.aplicavel,
                                 preco_sinal=d.preco_sinal, teto_margem=d.teto_margem,
                                 filtro_compra=vc.grupo(True) & filtro_extra, diagnostico_compra=d.diagnostico_compra,
                                 quebra_aprovacao=~aprovada if quebra else None)
        elif quebra:
            d = tese.DecisorTese(v_cons=d.v_cons, v_base=d.v_base, v_venda=d.v_venda, aplicavel=d.aplicavel,
                                 preco_sinal=d.preco_sinal, teto_margem=d.teto_margem, filtro_compra=vc.grupo(True),
                                 diagnostico_compra=d.diagnostico_compra, quebra_aprovacao=~aprovada)
        return d

    base = estudo_mod.variante_combinada("com_confianca", "base")
    import dataclasses
    def v(chave, sel):
        return dataclasses.replace(base, chave=chave, selecionar=lambda _ctx, s=sel: s, familia="diagnostico")
    return {"I": base, "I_sem_bancos": v("I_sem_bancos", decisor(~excluida)),
            "I_filtro_qmj": v("I_filtro_qmj", decisor(aprovada)), "I_so_c": v("I_so_c", decisor(quebra=True)),
            "K_resimulado": v("K_resimulado", tese.decisor_k(vc, aprovada))}


def cmd_decomposicao_k(args) -> None:
    from engine import estudo as estudo_mod
    SAIDA_RESIMULADA.mkdir(parents=True, exist_ok=True)
    ctx = _contexto_estudo("K")
    vs = variantes_decomposicao_k(ctx)
    cens = cenarios() if args.cenarios == "todos" else [PRINCIPAL, MENSAL]
    linhas, curvas_p = [], {}
    for cen in cens:
        for nome, var in vs.items():
            rv = _rodar(ctx, var, cen)
            q = rv.quota["mediana"].loc[BASE_JANELA:]
            q = q / q.iloc[0]
            ops = estudo_mod.operacional_da_trajetoria(rv.ilustrativa.historico, BASE_JANELA)
            linhas.append({"cenario": cen, "variante": nome, "cagr": cagr(q), "drawdown_maximo": drawdown_maximo(q),
                           **{k: ops.get(k) for k in ("fracao_caixa", "posicoes_medias", "compras_novas",
                                                       "vendas_realizada", "vendas_quebrada",
                                                       "vendas_quebrada_qualidade", "giro_anual")}})
            if cen == PRINCIPAL:
                curvas_p[nome] = q
            print(cen, nome, f"{cagr(q):.4%}", flush=True)
    df = pd.DataFrame(linhas)
    df.to_csv(SAIDA_RESIMULADA / "1_5_decomposicao_k_i.csv", index=False)
    pd.DataFrame(curvas_p).to_csv(SAIDA_RESIMULADA / "1_5_curvas_principal.csv")


class _Registrador:
    """O registrador da nº231 em volta do decisor: cada abertura com os V do mês, sem mudar a decisão."""

    def __init__(self, decisor, registro: list):
        self.d, self.registro = decisor, registro

    def iniciar(self, dados, mascara, n, rng):
        estado = self.d.iniciar(dados, mascara, n, rng)
        d, registro = self.d, self.registro
        abriu = estado.abriu

        def abriu_registrando(t, i, margem):
            registro.append({"t": t, "i": i, "v_cons": float(d.v_cons[t, i]), "v_base": float(d.v_base[t, i]),
                             "v_venda": float(d.v_venda[t, i])})
            return abriu(t, i, margem)

        estado.abriu = abriu_registrando
        return estado


def cmd_invertidas_h(_args) -> None:
    import dataclasses
    from engine import estudo as estudo_mod
    SAIDA_RESIMULADA.mkdir(parents=True, exist_ok=True)
    ctx = _contexto_estudo("H")
    rod = {}
    linhas = []
    for cen in (PRINCIPAL, MENSAL):
        freq = _cenario(cen).frequencia
        rod[cen] = np.flatnonzero(__import__("engine").portfolio.calendario_rodadas(ctx.periodos, freq))
        for metodo in METODOS_H:
            for venda in ("base", "otimista"):
                base = estudo_mod.variante_tese(metodo, venda)
                registro: list = []
                dec = base.selecionar(ctx)
                var = dataclasses.replace(base, selecionar=lambda _c, d=dec, reg=registro: _Registrador(d, reg))
                rv = _rodar(ctx, var, cen)
                ab = pd.DataFrame(registro)
                # o registrador roda também no Monte Carlo (1 simulação) e na ilustrativa: fica a última trajetória
                n_ab = int(rv.ilustrativa.historico["compras_novas_periodo"].sum())
                ab = ab.iloc[-n_ab:] if n_ab else ab.iloc[0:0]
                inv = (ab["v_cons"] > ab["v_venda"]) if len(ab) else pd.Series(dtype=bool)
                rodadas = rod[cen]
                vendas_rap = 0
                for x, invertida in zip(ab.itertuples(), inv):
                    if not invertida:
                        continue
                    prox = rodadas[rodadas > x.t][:1]
                    tk = ctx.tickers[x.i]
                    vendas_rap += any(vv["ticker"] == tk and vv["motivo"] == "realizada"
                                      and ctx.periodos.index(vv["periodo"]) in set(prox.tolist())
                                      and ctx.periodos.index(vv["compra"]) <= x.t
                                      for vv in rv.ilustrativa.vendas)
                linhas.append({"cenario": cen, "metodo": metodo, "venda": venda, "aberturas": len(ab),
                               "compras_novas_motor": n_ab, "invertidas": int(inv.sum()),
                               "fracao_invertidas": float(inv.mean()) if len(ab) else np.nan,
                               "invertidas_vendidas_realizada_em_1_rodada": int(vendas_rap)})
                print(linhas[-1], flush=True)
    pd.DataFrame(linhas).to_csv(SAIDA_RESIMULADA / "1_6_invertidas_h.csv", index=False)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tabelas").set_defaults(f=cmd_tabelas)
    sub.add_parser("posicoes").set_defaults(f=cmd_posicoes)
    p = sub.add_parser("decomposicao_k")
    p.add_argument("--cenarios", choices=["principal", "todos"], default="principal")
    p.set_defaults(f=cmd_decomposicao_k)
    sub.add_parser("invertidas_h").set_defaults(f=cmd_invertidas_h)
    args = ap.parse_args(argv)
    args.f(args)


if __name__ == "__main__":
    main()
