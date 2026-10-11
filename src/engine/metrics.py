"""
Métricas de performance: índice de performance (quota), rentabilidade
acumulada, volatilidade, drawdown, e as duas formas de janela de análise
(móvel/sobreposta e em blocos/não sobrepostos).

## Por que existe um "índice de quota" e por que ele é a base de tudo aqui

A carteira simulada recebe um aporte novo M a cada trimestre (decisão
fundacional do projeto). Isso cria um problema real para qualquer
comparação de *performance* (não de patrimônio final em R$): se você
simplesmente pegar `valor_carteira` e calcular `valor[t] / valor[t-1] - 1`,
esse "retorno" mistura duas coisas diferentes -- o desempenho do mercado
sobre o que já estava investido, e o efeito de você ter colocado mais
dinheiro dentro. Uma carteira parada (zero desempenho) ainda mostraria
"crescimento" trimestre a trimestre só porque M continua entrando.

A correção padrão (usada por fundos de investimento: o valor da "cota") é
separar as duas coisas. `portfolio.simular_carteira` já grava, por
período, `valor_antes_aporte` (marcação a mercado *antes* do aporte
daquele trimestre entrar) -- isso é exatamente o que precisamos:

    retorno_periodo[t] = valor_antes_aporte[t] / valor_carteira[t-1] - 1

Esse retorno é puro desempenho de mercado, isento do tamanho do aporte.
Acumulando esses retornos (`indice_quota`), obtemos uma série comparável
diretamente com `(1 + retorno_benchmark).cumprod()` do CDI/Selic/Ibovespa
(que nunca teve o problema, porque não têm aporte nenhum embutido).

**Regra de uso**: todo gráfico ou métrica de *performance/rentabilidade*
(volatilidade, drawdown, janelas, comparação com benchmark) deve operar
sobre um índice de quota (`indice_quota`, ou o cumprod de um retorno de
benchmark) -- nunca sobre `valor_carteira` ou `valor_com_aportes`
diretamente. Esses dois últimos ainda têm seu uso: respondem "quanto
dinheiro de verdade eu teria" (money-weighted), uma pergunta diferente e
também legítima -- ver `valor_com_aportes` e `taxa_retorno_anualizada_aportes`.

## As duas formas de janela (ver DECISOES.md para a discussão completa)

- `janelas_moveis`: janelas que se sobrepõem (passo de 1 trimestre) --
  mostra o retorno "dos últimos K trimestres" a cada instante possível.
  Muitas observações, mas altamente correlacionadas entre si.
- `retornos_por_bloco`: janelas que NÃO se sobrepõem (ano-calendário,
  biênio, quadriênio) -- poucas observações, mas genuinamente
  independentes entre si. É o formato "retorno por ano" comum em
  relatórios de fundos.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

JANELAS_ANOS = [1, 2, 4, 8, 16]
TRIMESTRES_POR_ANO = 4


# ---------------------------------------------------------------------------
# Índice de performance (quota) -- a base de qualquer análise de rentabilidade
# ---------------------------------------------------------------------------


def custos_da_rodada(historico: pd.DataFrame) -> pd.Series:
    """
    Os custos pagos no instante do fluxo (nº227): corretagem das ordens do mês e imposto de ganho de capital. O custo
    de carregar a régua investível sobre o saldo (`carregamento_periodo`) não entra: é custo ao longo do mês, já no
    retorno de mercado. Sem as colunas (cenário bruto, dado sintético), zero.
    """
    zero = pd.Series(0.0, index=historico.index)
    return historico.get("corretagem_periodo", zero).fillna(0.0) + historico.get("imposto_pago_periodo", zero).fillna(0.0)


def serie_retorno_periodo(historico: pd.DataFrame) -> pd.Series:
    """
    Retorno de performance pura por período (time-weighted), isolado do efeito do aporte. Sem custo de transação,
    `valor_antes_aporte[t] / valor_carteira[t-1] - 1`. Com custo (nº187, nº190, nº227), o mês tem dois
    sub-períodos: o mercado sobre o capital anterior e, na rodada, o custo pago no instante do fluxo, medido contra o
    capital daquele instante (a carteira a mercado + o aporte):

        r(t) = [V_mercado(t) / V(t−1)] × [V(t) / (V(t) + custos(t))] − 1,   V_mercado = valor_antes_aporte + custos

    em que V(t) = `valor_carteira[t]`. Nunca passa de −100% (o custo não excede o capital do instante); sem custo,
    é a fórmula de cima. O primeiro período é 0 por convenção (a carteira está vazia antes do 1º aporte).
    """
    custos = custos_da_rodada(historico)
    valor_fim = historico["valor_carteira"]
    valor_mercado = historico["valor_antes_aporte"] + custos
    valor_fim_anterior = valor_fim.shift(1)
    com_custo = (custos != 0) & ((valor_fim + custos) > 0)
    fator_custo = (valor_fim / (valor_fim + custos)).where(com_custo, 1.0)
    retorno = valor_mercado / valor_fim_anterior * fator_custo - 1
    # sem capital no período anterior (ex.: os meses antes da 1ª rodada
    # trimestral) não há desempenho a medir: retorno 0, não 0/0 (decisão nº168)
    retorno[valor_fim_anterior == 0] = 0.0
    retorno.iloc[0] = 0.0
    return retorno


def indice_quota(historico: pd.DataFrame, base: float = 1.0) -> pd.Series:
    """
    Índice de performance (estilo "cota" de fundo), começando em `base`.
    Comparável diretamente com `(1 + retorno_benchmark).cumprod() * base`.
    """
    retornos = serie_retorno_periodo(historico)
    return base * (1 + retornos).cumprod()


def indice_quota_monte_carlo(resultados_mc: pd.DataFrame, base: float = 1.0) -> pd.DataFrame:
    """
    Aplica `indice_quota` a cada simulação do resultado longo de
    `monte_carlo.rodar_monte_carlo` (que tem uma coluna 'sim').  Retorna um
    DataFrame largo período x simulação, pronto para agregação (mediana,
    p10, p90) livre do efeito do fluxo de aportes.
    """
    colunas = {}
    for sim_id, grupo in resultados_mc.groupby("sim"):
        grupo = grupo.sort_index()
        colunas[sim_id] = indice_quota(grupo, base=base)
    return pd.DataFrame(colunas)


def agregar_distribuicao_larga(df_largo: pd.DataFrame) -> pd.DataFrame:
    """Mediana, p10 e p90 ao longo das colunas (simulações) de um DataFrame largo período x sim."""
    return pd.DataFrame(
        {
            "mediana": df_largo.median(axis=1),
            "p10": df_largo.quantile(0.10, axis=1),
            "p90": df_largo.quantile(0.90, axis=1),
        }
    )


# ---------------------------------------------------------------------------
# Métricas "quanto dinheiro de verdade" (money-weighted, com aportes)
# ---------------------------------------------------------------------------


def valor_com_aportes(
    retornos_trimestrais: pd.Series, m: float, periodos: list[str], aportes: pd.Series | None = None
) -> pd.Series:
    """
    Simula um "benchmark investido": aporta no fim de cada período e o
    aporte só capitaliza a partir do período seguinte -- mesma disciplina de
    fluxo de caixa da carteira simulada, que compra no fechamento da rodada
    (nº176; antes o aporte rendia o próprio período), para responder
    "quanto dinheiro eu teria de verdade se tivesse posto no CDI/Ibovespa
    em vez de na carteira" (uma pergunta diferente de "qual rendeu mais em
    %" -- ver o texto no topo do módulo). `aportes` (opcional, por período):
    o aporte de cada período, para seguir o calendário de rodadas do estudo
    (decisão nº149); `None` = `m` em todo período.
    """
    valor = 0.0
    valores = {}
    for periodo in periodos:
        r = retornos_trimestrais.get(periodo, np.nan)
        if pd.isna(r):
            r = 0.0
        valor *= 1 + r
        valor += m if aportes is None else float(aportes.get(periodo, 0.0))
        valores[periodo] = valor
    return pd.Series(valores)


def rentabilidade_acumulada(historico: pd.DataFrame) -> pd.Series:
    """
    valor_carteira / aporte_acumulado - 1, por período -- rentabilidade
    money-weighted simples (mistura desempenho com o efeito do fluxo de
    aportes; para comparar performance "pura" com benchmarks, use
    `indice_quota`).
    """
    return historico["valor_carteira"] / historico["aporte_acumulado"] - 1


def cagr(valor_inicial: float, valor_final: float, n_trimestres: int, periodos_por_ano: int = TRIMESTRES_POR_ANO) -> float:
    """
    CAGR clássico entre dois valores -- válido para qualquer série SEM
    fluxo de caixa intermediário, como um índice de quota
    (`quota[0]`, `quota[-1]`) ou um benchmark puro. NÃO usar com valores
    de `valor_com_aportes`/`valor_carteira` como "valor_inicial" -- nesses
    casos use `taxa_retorno_anualizada_aportes`. `n_trimestres` é o nº de
    períodos da grade (`periodos_por_ano`: 4 trimestral, 12 mensal).
    """
    if valor_inicial <= 0 or n_trimestres == 0 or valor_final < 0:
        # razão negativa (quota que passou de −100% num mês, nº226): a taxa composta não existe; um float negativo
        # elevado a expoente fracionário daria um número complexo, que contaminaria a tabela inteira
        return np.nan
    anos = n_trimestres / periodos_por_ano
    return (valor_final / valor_inicial) ** (1 / anos) - 1


def taxa_retorno_anualizada_aportes(
    m: float, n_periodos: int, valor_final: float, trimestres_por_ano: int = TRIMESTRES_POR_ANO
) -> float:
    """
    Taxa de retorno anualizada (estilo TIR) para uma série de N aportes
    iguais de `m` por período, que termina em `valor_final` -- a taxa de
    retorno money-weighted real de quem foi aportando ao longo do tempo
    (distinta da performance pura medida por `indice_quota` + `cagr`).
    Resolve, por busca binária, a taxa trimestral r tal que:

        m * ((1+r)^n_periodos - 1) / r = valor_final

    e anualiza: (1+r)^trimestres_por_ano - 1.
    """
    aporte_total = m * n_periodos
    if valor_final <= 0 or n_periodos <= 0:
        return np.nan

    def valor_futuro(r: float) -> float:
        if abs(r) < 1e-12:
            return aporte_total
        return m * (((1 + r) ** n_periodos - 1) / r)

    lo, hi = -0.999999, 1.0
    tentativas = 0
    while valor_futuro(hi) < valor_final and tentativas < 60:
        hi *= 2
        tentativas += 1

    for _ in range(200):
        meio = (lo + hi) / 2
        if valor_futuro(meio) < valor_final:
            lo = meio
        else:
            hi = meio

    r_trimestral = (lo + hi) / 2
    return (1 + r_trimestral) ** trimestres_por_ano - 1


# ---------------------------------------------------------------------------
# Volatilidade e drawdown -- aplicar sempre a um índice de performance
# (indice_quota ou (1+retorno_benchmark).cumprod()), nunca a valor_carteira
# ---------------------------------------------------------------------------


def volatilidade_anualizada(retornos_trimestrais: pd.Series, periodos_por_ano: int = TRIMESTRES_POR_ANO) -> float:
    return retornos_trimestrais.std(ddof=1) * np.sqrt(periodos_por_ano)


def drawdown(indice: pd.Series) -> pd.Series:
    pico = indice.cummax()
    return indice / pico - 1


def max_drawdown(indice: pd.Series) -> float:
    return drawdown(indice).min()


# ---------------------------------------------------------------------------
# Retorno ajustado ao risco -- Sharpe, Sortino, Calmar (ver DECISOES.md,
# sessão 4, para a revisão de literatura que motivou a escolha destas três
# métricas e do CDI como ativo livre de risco local).
# ---------------------------------------------------------------------------


def sharpe_ratio(
    retornos_periodo: pd.Series,
    retorno_livre_risco: pd.Series,
    periodos_por_ano: int = TRIMESTRES_POR_ANO,
    excluir_primeiro_periodo: bool = True,
) -> float:
    """
    Índice de Sharpe anualizado: média do retorno em excesso ao ativo livre
    de risco, dividida pelo desvio-padrão desse excesso, anualizada por
    sqrt(periodos_por_ano) -- a convenção padrão (média escala linearmente
    no tempo, desvio-padrão escala com a raiz do tempo, assumindo retornos
    i.i.d.).

    `retornos_periodo` deve vir de `serie_retorno_periodo` (retorno de
    performance pura por período, isento do efeito do aporte -- nunca um
    retorno calculado sobre `valor_carteira`). `retorno_livre_risco` é a
    série de retorno do CDI no mesmo grão trimestral
    (`benchmarks.retorno_trimestral_cdi`), usado aqui como o ativo livre de
    risco local -- ver DECISOES.md para a justificativa dessa escolha no
    contexto brasileiro.

    Por convenção, `serie_retorno_periodo` registra 0.0 no primeiro período
    (carteira ainda vazia, antes do 1º aporte) -- não é uma observação real
    de desempenho de mercado, e é excluída por padrão
    (`excluir_primeiro_periodo=True`) para não distorcer o índice.
    """
    r = retornos_periodo.copy()
    if excluir_primeiro_periodo and len(r) > 0:
        r = r.iloc[1:]
    rf = retorno_livre_risco.reindex(r.index)
    excesso = (r - rf).dropna()
    if len(excesso) < 2 or excesso.std(ddof=1) == 0:
        return np.nan
    return (excesso.mean() / excesso.std(ddof=1)) * np.sqrt(periodos_por_ano)


def sortino_ratio(
    retornos_periodo: pd.Series,
    retorno_livre_risco: pd.Series,
    periodos_por_ano: int = TRIMESTRES_POR_ANO,
    excluir_primeiro_periodo: bool = True,
) -> float:
    """
    Variante do Sharpe que penaliza só a volatilidade "ruim": o denominador
    é o desvio-padrão apenas dos excessos negativos (downside deviation),
    não de toda a série. Mesma convenção de entrada e mesma exclusão do
    primeiro período que `sharpe_ratio`.
    """
    r = retornos_periodo.copy()
    if excluir_primeiro_periodo and len(r) > 0:
        r = r.iloc[1:]
    rf = retorno_livre_risco.reindex(r.index)
    excesso = (r - rf).dropna()
    if len(excesso) < 2:
        return np.nan
    downside = excesso.clip(upper=0)
    downside_dev = np.sqrt((downside**2).mean())
    if downside_dev == 0:
        return np.nan
    return (excesso.mean() / downside_dev) * np.sqrt(periodos_por_ano)


def calmar_ratio(retorno_anualizado: float, max_dd: float) -> float:
    """
    CAGR (ou retorno anualizado de uma janela) dividido pelo drawdown
    máximo em módulo -- "quanto retorno anualizado por unidade da pior
    queda observada". `max_dd` deve vir de `max_drawdown` (valor negativo
    ou zero).
    """
    if max_dd == 0 or pd.isna(max_dd):
        return np.nan
    return retorno_anualizado / abs(max_dd)


# ---------------------------------------------------------------------------
# Janelas de análise: móveis (sobrepostas) e em blocos (não sobrepostas)
# ---------------------------------------------------------------------------


def janelas_moveis(indice: pd.Series, janela_trimestres: int, base: float = 1.0, periodos_por_ano: int = TRIMESTRES_POR_ANO) -> pd.DataFrame:
    """
    Retorno (total e anualizado), volatilidade e drawdown de cada janela
    móvel de `janela_trimestres` trimestres, com passo de 1 trimestre --
    "retorno dos últimos K trimestres, medido a cada trimestre possível".
    As janelas se sobrepõem fortemente e não são observações
    independentes (ver DECISOES.md).

    Espera um índice de performance (`indice_quota` ou benchmark
    `(1+retorno).cumprod()`) -- nunca `valor_carteira`/`valor_com_aportes`.
    """
    valores = indice.to_numpy()
    periodos = indice.index.to_numpy()
    T = len(valores)
    registros = []
    for fim_idx in range(janela_trimestres - 1, T):
        inicio_idx = fim_idx - janela_trimestres + 1
        baseline = valores[inicio_idx - 1] if inicio_idx > 0 else base
        trecho = np.concatenate([[baseline], valores[inicio_idx : fim_idx + 1]])
        retorno_total = trecho[-1] / trecho[0] - 1
        retorno_anualizado = (1 + retorno_total) ** (periodos_por_ano / janela_trimestres) - 1
        retornos_trim = pd.Series(trecho).pct_change().dropna()
        vol = (
            retornos_trim.std(ddof=1) * np.sqrt(periodos_por_ano)
            if len(retornos_trim) > 1
            else np.nan
        )
        dd = (pd.Series(trecho) / pd.Series(trecho).cummax() - 1).min()
        registros.append(
            {
                "inicio": periodos[inicio_idx],
                "fim": periodos[fim_idx],
                "retorno_periodo": retorno_total,
                "retorno_anualizado": retorno_anualizado,
                "volatilidade": vol,
                "max_drawdown": dd,
            }
        )
    return pd.DataFrame(registros)


def retornos_por_bloco(indice: pd.Series, janela_trimestres: int, base: float = 1.0, periodos_por_ano: int = TRIMESTRES_POR_ANO) -> pd.DataFrame:
    """
    Retorno (total e anualizado) em blocos NÃO sobrepostos de
    `janela_trimestres` trimestres, alinhados ao início da série -- como
    os períodos já são "AAAAQn" começando em Q1, `janela_trimestres=4` dá
    blocos de ano-calendário, 8 dá biênios, 16 dá quadriênios. Estes
    blocos são observações genuinamente independentes entre si (mas
    poucas: com 64 trimestres, blocos de 8 anos dão só 2). Ver DECISOES.md
    para quando preferir isto a `janelas_moveis`.

    Espera um índice de performance, mesma regra de `janelas_moveis`.
    """
    valores = indice.to_numpy()
    periodos = indice.index.to_numpy()
    T = len(valores)
    registros = []
    for inicio_idx in range(0, T, janela_trimestres):
        fim_idx = inicio_idx + janela_trimestres - 1
        if fim_idx >= T:
            break
        baseline = valores[inicio_idx - 1] if inicio_idx > 0 else base
        retorno_total = valores[fim_idx] / baseline - 1
        retorno_anualizado = (1 + retorno_total) ** (periodos_por_ano / janela_trimestres) - 1
        registros.append(
            {
                "inicio": periodos[inicio_idx],
                "fim": periodos[fim_idx],
                "retorno_periodo": retorno_total,
                "retorno_anualizado": retorno_anualizado,
            }
        )
    return pd.DataFrame(registros)


def tabela_janelas_todas(indice: pd.Series, periodos_por_ano: int = TRIMESTRES_POR_ANO) -> dict[int, pd.DataFrame]:
    """Roda janelas_moveis para cada janela em JANELAS_ANOS (convertidas em períodos da grade)."""
    return {
        anos: janelas_moveis(indice, anos * periodos_por_ano, periodos_por_ano=periodos_por_ano)
        for anos in JANELAS_ANOS
        if anos * periodos_por_ano <= len(indice)
    }


def resumo_distribuicao_janela_movel(tabela_janela: pd.DataFrame) -> dict[str, float]:
    """
    Resume a tabela de `janelas_moveis` (uma linha por janela sobreposta)
    na distribuição do retorno anualizado: mínimo, p25, mediana, p75 e
    máximo -- a base do gráfico de "faixa de retornos" (min/mediana/máx.
    por duração de janela) que troca o gráfico de linha (uma janela móvel
    por trimestre, muito ruidoso e pouco intuitivo -- ver DECISOES.md,
    sessão 4) por um resumo direto de "o quão consistente é o retorno de
    K anos, olhando para todo início possível dentro do período".
    """
    serie = tabela_janela["retorno_anualizado"]
    if len(serie) == 0:
        return {"min": np.nan, "p25": np.nan, "mediana": np.nan, "p75": np.nan, "max": np.nan}
    return {
        "min": serie.min(),
        "p25": serie.quantile(0.25),
        "mediana": serie.median(),
        "p75": serie.quantile(0.75),
        "max": serie.max(),
    }
