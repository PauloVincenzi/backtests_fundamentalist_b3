"""
Motor de simulação de carteira: avança no tempo, aporta, seleciona (via uma
função plugável), nunca vende, reinveste dividendo, e trata deslistagem.

Esta é a parte do motor que NÃO muda entre os estudos A, B e C -- o que
muda é apenas qual máscara de universo é usada em cada período
(universe.py + construir_mascara_universo) e qual regra de seleção é usada
(selection.py). Ver DECISOES.md para o racional de cada escolha abaixo.

Implementação vetorizada (numpy) de propósito: o Monte Carlo do baseline
aleatório precisa de centenas de simulações independentes (decisão do
projeto: 500) para virar uma distribuição em vez de "sorte do sorteio" --
uma versão baseada em dict/DataFrame por holding chegou a levar ~12
minutos para 500 simulações; esta versão pré-calcula preço, presença e
dividendo por ação como matrizes [período x ativo] uma única vez, e cada
simulação Monte Carlo passa a ser só multiplicação de vetores.

Premissas fixadas (DECISOES.md):
  - N por período é aporte novo, não alvo total -- a carteira acumula e
    cresce ao longo do tempo (nunca vende).
  - Deslistagem = perda total no evento (a posição é zerada no período em
    que o código deixa de ter qualquer linha no painel).
  - Falha temporária de preço (empresa presente no painel, mas sem
    PRECO_FECHAMENTO naquele trimestre) carrega o último preço conhecido
    -- não é tratada como deslistagem.
  - Dividendos são reinvestidos seguindo o mesmo critério de seleção do
    estudo em curso.
  - Sem custo de transação nesta v1.
  - Compra fracionária de ações (sem lote padrão) -- simplificação
    documentada; o valor em R$ é o que importa, não a quantidade inteira.
  - Se o universo elegível do período estiver vazio (pode acontecer em B/C
    no início da série, com poucas empresas classificadas), o aporte do
    período não desaparece: fica como caixa ocioso (sem remuneração) até
    o próximo período em que houver ao menos 1 ativo elegível.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

SelecionarIndices = Callable[[np.ndarray, int, np.random.Generator], np.ndarray]


@dataclass
class DadosPainelVetorizado:
    """
    Painel completo pré-processado como matrizes [T períodos x K ativos],
    calculado 1x e reutilizado por todas as simulações Monte Carlo.
    """

    periodos: list[str]
    tickers: list[str]  # codigo_cvm_norm, ordem fixa == colunas das matrizes
    presente: np.ndarray  # bool [T, K] -- existe alguma linha para esse ativo neste período?
    preco: np.ndarray  # float [T, K] -- PRECO_FECHAMENTO, com carry-forward; 0 se nunca esteve presente
    dividendo_por_acao: np.ndarray  # float [T, K] -- dividendo do trimestre / ações em circulação


@dataclass
class ResultadoSimulacao:
    periodos: list[str]
    historico: pd.DataFrame  # index = periodo
    holdings_por_periodo: dict[str, dict[str, float]]  # vazio se guardar_holdings=False
    selecionados_por_periodo: dict[str, list[str]]
    config_usado: dict = field(default_factory=dict)


def construir_dados_vetorizados(painel: pd.DataFrame, periodos: list[str]) -> DadosPainelVetorizado:
    """
    Pré-processa o painel completo (todas as empresas) nas matrizes usadas
    pelo motor. Rodar 1x por estudo (não por simulação).
    """
    sub = painel[painel["periodo"].isin(set(periodos))].copy()
    tickers = sorted(sub["codigo_cvm_norm"].unique())
    sub["_marca"] = 1.0

    presente_df = (
        sub.pivot_table(index="periodo", columns="codigo_cvm_norm", values="_marca", aggfunc="max")
        .reindex(index=periodos, columns=tickers)
    )
    presente = presente_df.fillna(0).to_numpy().astype(bool)

    preco_df = (
        sub.pivot_table(index="periodo", columns="codigo_cvm_norm", values="PRECO_FECHAMENTO", aggfunc="last")
        .reindex(index=periodos, columns=tickers)
    )
    preco_raw = preco_df.to_numpy()

    div_tot_df = (
        sub.pivot_table(
            index="periodo", columns="codigo_cvm_norm", values="_DIVIDENDOS_PAGOS_TRIMESTRE", aggfunc="last"
        )
        .reindex(index=periodos, columns=tickers)
    )
    acoes_df = (
        sub.pivot_table(index="periodo", columns="codigo_cvm_norm", values="ACOES_CIRCULACAO", aggfunc="last")
        .reindex(index=periodos, columns=tickers)
    )
    acoes_arr = acoes_df.to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        dividendo_por_acao = np.where(acoes_arr > 0, div_tot_df.to_numpy() / acoes_arr, 0.0)
    dividendo_por_acao = np.nan_to_num(dividendo_por_acao, nan=0.0)

    # carry-forward do preço dentro de blocos "presente"; zera ao deslistar
    preco = np.nan_to_num(preco_raw, nan=0.0)
    T, K = preco.shape
    for k in range(K):
        ultimo = 0.0
        for t in range(T):
            if presente[t, k]:
                if preco[t, k] > 0:
                    ultimo = preco[t, k]
                else:
                    preco[t, k] = ultimo
            else:
                ultimo = 0.0

    dividendo_por_acao = sanear_dividendo_por_acao(dividendo_por_acao, preco)

    return DadosPainelVetorizado(
        periodos=list(periodos),
        tickers=tickers,
        presente=presente,
        preco=preco,
        dividendo_por_acao=dividendo_por_acao,
    )


LIMIAR_DIVIDENDO_SOBRE_PRECO = 1.0  # ver DECISOES.md, sessão 6, decisão nº29


def sanear_dividendo_por_acao(
    dividendo_por_acao: np.ndarray, preco: np.ndarray, limiar: float = LIMIAR_DIVIDENDO_SOBRE_PRECO
) -> np.ndarray:
    """
    Zera `dividendo_por_acao` onde ele excede `limiar` vezes o preço da
    ação no mesmo trimestre -- ex.: um dividendo trimestral maior que o
    próprio preço da ação (limiar=1.0, o padrão) é, para uma empresa
    operacional normal, sempre um erro de dado, nunca um evento real.

    **Achado da sessão 6** (ver DECISOES.md, decisão nº29): o painel
    original tinha ~3,9% das linhas com dividendo pago (242 de 6.233,
    ~40 tickers) onde `ACOES_CIRCULACAO` estava errado (às vezes ~1000x
    menor que o valor correto para o mesmo ticker em períodos vizinhos --
    ex. milhares de ações em circulação reportadas para um banco
    listado), inflando `dividendo_por_acao =
    _DIVIDENDOS_PAGOS_TRIMESTRE / ACOES_CIRCULACAO` para valores como
    R$ 1.116/ação num trimestre em que a ação valia R$ 15. Sem este
    saneamento, esse punhado de linhas dominava `valor_carteira` de boa
    parte das 500 simulações Monte Carlo (o dinheiro fantasma é
    reinvestido e composto pelos trimestres seguintes) e, indiretamente,
    também distorcia `indice_quota`/CAGR/Sharpe/Sortino/Calmar/drawdown
    (o caixa fantasma infla a base usada no cálculo do retorno do
    trimestre seguinte -- ver decisão nº29, "Correção").

    **Atualizado na mesma sessão (decisão nº31)**: o repositório de
    origem corrigiu upstream os casos isolados dentro da própria série de
    um ticker (ex. UNIP3/11592, 2021Q1-Q2), mas documenta explicitamente
    que tickers com mais de 40% da própria série sinalizada ficam de fora
    da correção automática. Comparando o painel ressincronizado com o
    anterior: 47 das 242 linhas (14 tickers) foram corrigidas na origem;
    195 continuam com a mesma razão dividendo/preço de antes (e mais 17
    linhas novas passaram a exceder o limiar) -- total atual: 212 linhas,
    34 tickers. Esta função continua necessária; não foi removida.

    Não tenta corrigir o dado (ex.: recalcular `ACOES_CIRCULACAO`) -- só
    neutraliza o efeito no motor, na falta de uma fonte confiável do valor
    certo. O painel em si é responsabilidade do repositório
    `brazilian_financial_database` (ver CLAUDE.md) -- inclusive os casos
    residuais que a própria origem já sabe que não corrigiu; esta função
    é a defesa do motor contra esse tipo de erro de dado, não um conserto
    do dado.
    """
    com_preco = preco > 0
    razao = np.zeros_like(dividendo_por_acao)
    np.divide(dividendo_por_acao, preco, out=razao, where=com_preco)
    # sem preço válido não há como checar a razão -- trata como implausível
    # também (nunca pôde ser um dado utilizável, e nunca vira posição real:
    # `simular_carteira` já zera unidades compradas quando preco<=0)
    implausivel = (~com_preco) | (razao > limiar)
    saneado = np.where(implausivel & (dividendo_por_acao != 0), 0.0, dividendo_por_acao)
    return saneado


def construir_mascara_universo(
    dados: DadosPainelVetorizado, universos: dict[str, pd.DataFrame]
) -> np.ndarray:
    """
    Converte `universos` (dict periodo -> DataFrame do universo elegível,
    de universe.construir_universos) na máscara booleana [T, K] usada pelo
    motor vetorizado. Calculado 1x por estudo (A usa universo completo, B
    fixa 1 setor, C fixa 1 bucket -- ver notebooks).
    """
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}
    T, K = len(dados.periodos), len(dados.tickers)
    mascara = np.zeros((T, K), dtype=bool)
    for t, periodo in enumerate(dados.periodos):
        idx = [ticker_pos[c] for c in universos[periodo].index if c in ticker_pos]
        mascara[t, idx] = True
    return mascara


def simular_carteira(
    dados: DadosPainelVetorizado,
    mascara_universo: np.ndarray,
    selecionar: SelecionarIndices,
    n: int,
    m: float,
    seed: int,
    reinvestir_dividendos: bool = True,
    guardar_holdings: bool = False,
) -> ResultadoSimulacao:
    """
    Roda uma simulação completa (1 sorteio) ao longo de todos os períodos.

    Parâmetros
    ----------
    dados : DadosPainelVetorizado (ver construir_dados_vetorizados).
    mascara_universo : [T, K] bool (ver construir_mascara_universo) --
        define, por período, quais ativos podem ser sorteados.
    selecionar : função de seleção sobre índices (ver selection.py).
    n, m : parâmetros do usuário -- nº de ativos por aporte (1<=n<=20) e
        valor do aporte trimestral em R$.
    seed : semente do sorteio desta simulação específica (Monte Carlo roda
        isso várias vezes com seeds diferentes -- ver monte_carlo.py).
    guardar_holdings : se True, guarda a composição completa da carteira em
        cada período (custoso; usar só na simulação "ilustrativa" única que
        alimenta o gráfico/interface, nunca dentro do loop de 500 do Monte
        Carlo).
    """
    rng = np.random.default_rng(seed)
    T, K = dados.preco.shape
    holdings = np.zeros(K)
    caixa_ocioso = 0.0  # aporte/dividendo que não pôde ser investido (universo sem elegíveis no período)

    registros = []
    holdings_por_periodo: dict[str, dict[str, float]] = {}
    selecionados_por_periodo: dict[str, list[str]] = {}
    aporte_acumulado = 0.0

    for t, periodo in enumerate(dados.periodos):
        presente_t = dados.presente[t]
        # deslistagem = perda total: zera onde a empresa não tem mais linha no painel
        holdings = holdings * presente_t

        preco_t = dados.preco[t]
        valor_antes_aporte = float(holdings @ preco_t) + caixa_ocioso

        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t])
        caixa_investivel = m + (dividendos_periodo if reinvestir_dividendos else 0.0) + caixa_ocioso
        aporte_acumulado += m

        idx_disponiveis = np.flatnonzero(mascara_universo[t])
        idx_selecionados = selecionar(idx_disponiveis, n, rng)
        selecionados_por_periodo[periodo] = [dados.tickers[i] for i in idx_selecionados]

        if len(idx_selecionados) > 0:
            precos_sel = preco_t[idx_selecionados]
            valor_por_ativo = caixa_investivel / len(idx_selecionados)
            unidades = np.divide(
                valor_por_ativo,
                precos_sel,
                out=np.zeros_like(precos_sel, dtype=float),
                where=precos_sel > 0,
            )
            np.add.at(holdings, idx_selecionados, unidades)
            caixa_ocioso = 0.0
        else:
            # nenhum ativo elegível neste período (pode ocorrer em B/C com
            # setor/bucket ainda vazio no início da série) -- o caixa não
            # desaparece, fica parado (sem remuneração) até o próximo
            # período em que houver ao menos 1 ativo elegível.
            caixa_ocioso = caixa_investivel

        valor_depois_aporte = float(holdings @ preco_t) + caixa_ocioso

        if guardar_holdings:
            holdings_por_periodo[periodo] = {
                dados.tickers[i]: float(holdings[i]) for i in np.flatnonzero(holdings)
            }

        registros.append(
            {
                "periodo": periodo,
                "valor_carteira": valor_depois_aporte,
                "valor_antes_aporte": valor_antes_aporte,
                "aporte_periodo": m,
                "aporte_acumulado": aporte_acumulado,
                "dividendos_periodo": dividendos_periodo,
                "caixa_ocioso_fim_periodo": caixa_ocioso,
                "n_selecionados": len(idx_selecionados),
                "n_ativos_carteira": int(np.count_nonzero(holdings)),
            }
        )

    historico = pd.DataFrame(registros).set_index("periodo")
    return ResultadoSimulacao(
        periodos=dados.periodos,
        historico=historico,
        holdings_por_periodo=holdings_por_periodo,
        selecionados_por_periodo=selecionados_por_periodo,
    )
