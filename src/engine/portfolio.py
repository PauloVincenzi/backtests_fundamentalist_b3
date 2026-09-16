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
    no início da série, com poucas empresas classificadas, ou no Estudo D
    sempre que o mercado é classificado "caro"), o aporte do período não
    desaparece: fica como caixa ocioso até o próximo período em que houver
    ao menos 1 ativo elegível. Por padrão esse caixa não rende nada -- é o
    caso raro/de borda de A/B/C. **Desde o Estudo D** (ver DECISOES.md,
    decisão nº39), `simular_carteira` aceita `remunerar_caixa_cdi`
    (opcional, `[T]`, taxa trimestral de CDI por período): quando passado,
    o caixa ocioso rende essa taxa a cada trimestre em que fica parado --
    é o desenho pedido para D, onde "não comprar" é a regra, não a
    exceção (mercado "caro" em ~metade dos trimestres do estudo). Sem esse
    parâmetro (`None`, o padrão), o comportamento de A/B/C não muda em
    nada.

**Desde a decisão nº48**: as premissas acima ("nunca vende", "sem custo de
transação") descrevem `simular_carteira`, não o motor inteiro. Existe uma
segunda função, `simular_carteira_rotativa`, que vende integralmente uma
posição quando ela sai do conjunto selecionado do período e paga imposto
sobre ganho de capital na venda (ver seu docstring para a mecânica e as
simplificações assumidas). As duas funções são deliberadamente separadas
-- "nunca vender" vs. "vender ao sair do critério" é uma escolha de
metodologia de investimento que cada estudo faz explicitamente ao chamar
uma função ou a outra, nunca um parâmetro escondido que muda o
comportamento por baixo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

SelecionarIndices = Callable[[np.ndarray, int, np.random.Generator, str], np.ndarray]
# 4º parâmetro (periodo) desde o Estudo E (decisão nº42) -- selecionar_aleatorio
# (A/B/C/D) ignora, selecionar_top_n_ranking (E) usa para indexar o ranking
# da métrica de valuation daquele trimestre.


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
    fator_continuidade: np.ndarray  # float [T, K] -- ver detectar_fator_continuidade_desdobramento; 1.0 onde não se aplica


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

    # carry-forward do preço dentro de blocos "presente"; zera ao deslistar.
    # **Desde a decisão nº50**: um "bloco presente" (trecho contínuo em que
    # o ticker tem linha no painel) cujo preço para de ser reportado e
    # **nunca mais volta** a ser reportado antes do bloco acabar, por mais
    # de `LIMIAR_TRIMESTRES_PRECO_OBSOLETO` trimestres seguidos, deixa de
    # ser tratado como "falha temporária" (carry-forward indefinido) e
    # passa a ser tratado como deslistagem (perda total, decisão nº2) a
    # partir daquele ponto -- ver docstring de
    # `LIMIAR_TRIMESTRES_PRECO_OBSOLETO`, abaixo, para o achado real que
    # motivou isso (EEEL3/3204, sem PRECO_FECHAMENTO reportado por 13
    # trimestres seguidos até o fim da série, carregado a R$410
    # indefinidamente antes desta correção). Importante: só o **gap final**
    # de cada bloco conta -- um ticker com um buraco de preço no meio do
    # seu histórico que depois volta a ter preço normalmente (comum em
    # small caps ilíquidas, não é o problema que motivou este limiar)
    # continua exatamente como antes (carry-forward tolerado, sem cortar
    # nada); só quando o preço para e não retorna mais dentro do mesmo
    # bloco é que o corte se aplica.
    reportado_cru = np.isfinite(preco_raw) & (preco_raw > 0)
    preco = np.nan_to_num(preco_raw, nan=0.0)
    T, K = preco.shape
    for k in range(K):
        t = 0
        while t < T:
            if not presente[t, k]:
                t += 1
                continue
            inicio = t
            while t < T and presente[t, k]:
                t += 1
            fim = t  # bloco contínuo presente = [inicio, fim)

            indices_reportados = [i for i in range(inicio, fim) if reportado_cru[i, k]]

            # carry-forward normal dentro do bloco (preenche qualquer
            # buraco, inclusive um buraco no meio que depois se resolve).
            ultimo = 0.0
            for i in range(inicio, fim):
                if reportado_cru[i, k]:
                    ultimo = preco_raw[i, k]
                else:
                    preco[i, k] = ultimo

            if indices_reportados:
                ultimo_real = indices_reportados[-1]
                gap_final = (fim - 1) - ultimo_real
            else:
                ultimo_real = inicio - 1
                gap_final = fim - inicio  # nunca teve preço real neste bloco inteiro

            if gap_final > LIMIAR_TRIMESTRES_PRECO_OBSOLETO:
                corte = ultimo_real + 1 + LIMIAR_TRIMESTRES_PRECO_OBSOLETO
                presente[corte:fim, k] = False
                preco[corte:fim, k] = 0.0

    dividendo_por_acao = sanear_dividendo_por_acao(dividendo_por_acao, preco)
    fator_continuidade = detectar_fator_continuidade_desdobramento(preco, acoes_arr)

    return DadosPainelVetorizado(
        periodos=list(periodos),
        tickers=tickers,
        presente=presente,
        preco=preco,
        dividendo_por_acao=dividendo_por_acao,
        fator_continuidade=fator_continuidade,
    )


LIMIAR_DIVIDENDO_SOBRE_PRECO = 1.0  # ver DECISOES.md, sessão 6, decisão nº29

LIMIAR_TRIMESTRES_PRECO_OBSOLETO = 4
# Nº máximo de trimestres consecutivos em que o motor tolera carregar
# adiante o último preço conhecido (`PRECO_FECHAMENTO` ausente na linha
# original do painel) antes de tratar o ativo como delistado (perda
# total, decisão nº2) a partir daquele ponto -- ver DECISOES.md, decisão
# nº50.
#
# **Achado real que motivou este limiar**: EEEL3 (Eletrobras/CEEE-D,
# codigo_cvm 3204) não tem `PRECO_FECHAMENTO` reportado desde 2022Q3 --
# 13 trimestres seguidos até o fim da série (2025Q4), enquanto
# `ACOES_CIRCULACAO` continuou mudando normalmente no mesmo período
# (indício de que a empresa seguiu existindo/com eventos societários,
# só sem preço de fechamento líquido publicado -- provavelmente
# negociação suspensa ou iliquidez extrema). O comportamento original do
# motor ("falha temporária de preço... carrega o último preço
# conhecido") foi desenhado para lacunas curtas, não para um ativo que
# nunca mais volta a ter preço -- sem este limiar, uma posição comprada
# antes do início da lacuna (quando a métrica de valuation ainda era
# calculável com o último preço real) ficava carregada indefinidamente a
# um preço de anos atrás, nunca ganhando nem perdendo, inflando
# artificialmente o peso e a "estabilidade" dessa posição em qualquer
# estudo que nunca vende (E) -- descoberto ao investigar uma alta
# implausível de CAGR em P/VPA e FCF Yield, métricas em que EEEL3 chegou
# a pesar 18-24% da carteira simulada só por causa deste efeito. Ao
# contrário do ajuste de continuidade por desdobramento (que preserva
# valor), este caso trata a posição como perda total -- não há valor de
# mercado confiável para preservar quando o preço simplesmente para de
# existir por mais de um ano; é o mesmo tratamento que qualquer outra
# deslistagem já recebe (decisão nº2), só que disparado por ausência
# prolongada de preço em vez de ausência de linha no painel.
LIMIAR_RATIO_ACOES_DESDOBRAMENTO = 1.5  # ver DECISOES.md, decisão nº50
LIMIAR_RATIO_VALOR_MIN = 0.4
LIMIAR_RATIO_VALOR_MAX = 2.5


def detectar_fator_continuidade_desdobramento(
    preco: np.ndarray,
    acoes_por_periodo: np.ndarray,
    limiar_ratio_acoes: float = LIMIAR_RATIO_ACOES_DESDOBRAMENTO,
    limiar_ratio_valor_min: float = LIMIAR_RATIO_VALOR_MIN,
    limiar_ratio_valor_max: float = LIMIAR_RATIO_VALOR_MAX,
) -> np.ndarray:
    """
    Devolve um fator multiplicativo `[T, K]` (1.0 por padrão) a aplicar sobre
    `holdings` (unidades detidas) no início de cada período -- neutraliza o
    efeito de desdobramento/grupamento/bonificação de ações **corretamente
    registrado em `ACOES_CIRCULACAO`** sobre o retorno simulado.

    **Achado da sessão em que isto foi escrito** (ver DECISOES.md, decisão
    nº50, motivada por uma pergunta direta do usuário sobre CAGR
    implausivelmente alto em P/VPA, EV/Receita e FCF Yield no Estudo E):
    o motor guarda `holdings` como nº de ações (unidades), fixo entre
    períodos exceto por compra/venda -- ele não tem nenhuma noção de que
    uma ação pode virar N ações (desdobramento) ou N ações virarem 1
    (grupamento) sem nenhuma compra/venda real acontecer. Sem este ajuste,
    qualquer desdobramento/grupamento ocorrido enquanto o motor detém uma
    posição produz um "retorno" fictício de até dezenas de vezes no
    trimestre do evento (ex.: MNPR3/13765 em 2025Q4: ACOES_CIRCULACAO
    salta 10x, de 7,1M para 71,0M -- um desdobramento real -- e o preço
    correspondentemente cai de R$39,71 para R$4,60; sem ajuste, o motor
    lê isso como uma perda de ~88% num único trimestre para quem já detinha
    a posição, quando na verdade o valor de mercado da empresa (preço x
    ações) foi de R$281,9 milhões a R$326,6 milhões -- uma alta normal de
    ~16%, não uma perda).

    Critério de detecção, por (ticker, trimestre t vs t-1): (1) a razão de
    `ACOES_CIRCULACAO` entre os dois trimestres foge de 1 por um fator de
    pelo menos `limiar_ratio_acoes` (padrão 1,5x, em qualquer direção --
    desdobramentos/grupamentos reais no Brasil são sempre proporções
    "redondas" como 2:1, 3:1, 4:1, 5:1, 10:1, bem acima desse limiar); e
    (2) a razão de valor de mercado implícito (`ACOES_CIRCULACAO` x
    `PRECO_FECHAMENTO`, antes e depois) fica dentro de uma faixa plausível
    de retorno orgânico do trimestre (`0,4x` a `2,5x`, padrão) -- ou seja,
    o negócio em si não parece ter mudado de valor de forma extrema, só a
    contagem de ações. Quando os dois critérios batem, `holdings` é
    multiplicado pela razão de `ACOES_CIRCULACAO` no início do trimestre
    do evento -- o valor da posição fica exatamente preservado através da
    transição (nem ganho nem perda fictícios), e o retorno real do negócio
    (capturado pela razão de valor de mercado) continua fluindo
    normalmente pelos preços dos trimestres seguintes.

    **O que este ajuste NÃO cobre** (limitação documentada, não omitida --
    ver DECISOES.md, decisão nº50, "O que este ajuste não resolve"): o
    painel tem um número muito maior de descontinuidades de preço
    (dezenas a mais de 100 casos, ver `valuation.
    diagnosticar_descontinuidades_preco`) em que o preço muda de forma
    extrema **sem** nenhuma mudança correspondente em `ACOES_CIRCULACAO`
    -- nesses casos não há como saber, só com os dados deste painel, se é
    um desdobramento real que a origem não registrou em
    `ACOES_CIRCULACAO` (provável, para vários casos de blue chips
    conhecidas como LREN3/MGLU3/TOTS3/KLBN3) ou uma queda/alta real de
    negócio (ex.: OGXP3 e PDGR3, colapsos reais e bem documentados que
    permaneceram listados por vários trimestres antes de sumir do painel
    -- tratar esses como "desdobramento não registrado" mascararia uma
    perda real). Corrigir automaticamente esse segundo grupo exigiria uma
    fonte externa de eventos societários que este projeto não tem --
    deliberadamente não tentado aqui (mesma filosofia de
    `sanear_dividendo_por_acao`: neutraliza o que dá para neutralizar com
    segurança, documenta o resto como limitação em vez de arriscar uma
    correção errada).
    """
    T, K = preco.shape
    fator = np.ones((T, K))

    acoes_ffill = acoes_por_periodo.astype(float).copy()
    for k in range(K):
        ultimo = np.nan
        for t in range(T):
            valor = acoes_ffill[t, k]
            if np.isfinite(valor) and valor > 0:
                ultimo = valor
            else:
                acoes_ffill[t, k] = ultimo

    with np.errstate(invalid="ignore", divide="ignore"):
        ratio_acoes = acoes_ffill[1:] / acoes_ffill[:-1]
        ratio_preco = np.where(preco[:-1] > 0, preco[1:] / np.where(preco[:-1] > 0, preco[:-1], np.nan), np.nan)
    ratio_valor = ratio_preco * ratio_acoes

    candidato = (
        np.isfinite(ratio_acoes)
        & np.isfinite(ratio_valor)
        & ((ratio_acoes > limiar_ratio_acoes) | (ratio_acoes < 1.0 / limiar_ratio_acoes))
        & (ratio_valor > limiar_ratio_valor_min)
        & (ratio_valor < limiar_ratio_valor_max)
    )
    fator_pos = fator[1:]
    fator_pos[candidato] = ratio_acoes[candidato]
    fator[1:] = fator_pos
    return fator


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
    dados: DadosPainelVetorizado,
    universos: dict[str, pd.DataFrame],
    mascara_excluir: np.ndarray | None = None,
) -> np.ndarray:
    """
    Converte `universos` (dict periodo -> DataFrame do universo elegível,
    de universe.construir_universos) na máscara booleana [T, K] usada pelo
    motor vetorizado. Calculado 1x por estudo (A usa universo completo, B
    fixa 1 setor, C fixa 1 bucket -- ver notebooks).

    `mascara_excluir` : `[T, K]` booleano opcional (ver `mascara_de_eventos`)
    -- onde `True`, força a exclusão daquele (ticker, período) do universo
    final, **mesmo que** `universos` o incluísse. Uso real (decisão nº56):
    excluir do universo elegível qualquer (ticker, período) sinalizado por
    `valuation.diagnosticar_descontinuidades_preco` -- não fica disponível
    para ser comprado/mantido como alvo, o que por sua vez força
    `simular_carteira_rotativa` a vender qualquer posição já detida ali
    (ver `mascara_saida_neutra` dessa função para não realizar o
    ganho/perda distorcido nessa venda forçada). `None` (o padrão)
    preserva o comportamento original desta função.
    """
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}
    T, K = len(dados.periodos), len(dados.tickers)
    mascara = np.zeros((T, K), dtype=bool)
    for t, periodo in enumerate(dados.periodos):
        idx = [ticker_pos[c] for c in universos[periodo].index if c in ticker_pos]
        mascara[t, idx] = True
    if mascara_excluir is not None:
        mascara &= ~mascara_excluir
    return mascara


def mascara_de_eventos(dados: DadosPainelVetorizado, eventos: pd.DataFrame) -> np.ndarray:
    """
    Converte uma tabela de eventos por (ticker, período) -- como a que
    `valuation.diagnosticar_descontinuidades_preco` devolve, com colunas
    `periodo` e `ticker` -- numa máscara booleana `[T, K]` alinhada a
    `dados.periodos`/`dados.tickers`, pronta para `construir_mascara_universo`
    (`mascara_excluir=`) e `simular_carteira_rotativa`
    (`mascara_saida_neutra=`). Utilitário genérico -- não depende de
    `valuation.py` (evita import circular: `portfolio.py` não importa
    `valuation.py`), só do formato de tabela periodo/ticker.
    """
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}
    periodo_pos = {p: i for i, p in enumerate(dados.periodos)}
    T, K = len(dados.periodos), len(dados.tickers)
    mascara = np.zeros((T, K), dtype=bool)
    if eventos.empty:
        return mascara
    for periodo, ticker in zip(eventos["periodo"], eventos["ticker"]):
        t = periodo_pos.get(periodo)
        k = ticker_pos.get(ticker)
        if t is not None and k is not None:
            mascara[t, k] = True
    return mascara


def neutralizar_preco_marcacao(
    dados: DadosPainelVetorizado, mascara_neutralizar: np.ndarray
) -> np.ndarray:
    """
    Constrói uma matriz de preços `[T, K]` para uso **exclusivo** na
    marcação a mercado de posições já existentes (`valor_antes_aporte` e o
    valor de fechamento do período, ambos calculados como
    `holdings @ preco`) -- nunca para decisão de compra/venda em si, que
    continua usando `dados.preco` bruto.

    Ver DECISOES.md, decisão nº56/57. Contexto: `mascara_excluir` (em
    `construir_mascara_universo`) e `mascara_saida_neutra` (em
    `simular_carteira_rotativa`) neutralizam, respectivamente, a compra e
    a venda de um ticker num período sinalizado por
    `valuation.diagnosticar_descontinuidades_preco` -- mas nenhuma das
    duas impede que uma posição **já existente em carteira antes do
    sinalizado** seja marcada a mercado pelo preço não confiável daquele
    trimestre: `valor_antes_aporte = holdings @ preco_t` é incondicional,
    roda ANTES de qualquer decisão de venda, e é essa linha (não o
    eventual imposto/ganho realizado da venda) que domina o índice de
    quota -- a evidência de que só corrigir compra/venda deixa a maior
    parte do efeito intacto (Estudo F, CAGR de P/VPA e EV/Receita mal se
    moveu com `mascara_excluir`+`mascara_saida_neutra` sozinhas, contra
    -29,6pp/-40,1pp no contrafactual de preço congelado) está documentada
    na decisão nº57.

    Em toda célula `(t, k)` onde `mascara_neutralizar[t, k]` é `True`, o
    preço de marcação daquele trimestre é substituído pelo preço de
    marcação (já corrigido, encadeado no caso de trimestres sinalizados
    consecutivos para o mesmo ticker) do trimestre anterior -- ou seja,
    aquele trimestre específico contribui retorno **zero** para o índice
    de quota a partir dessa posição, em vez do salto/queda implausível
    sinalizado, simetricamente ao "ganho R$0" já aplicado à venda por
    `mascara_saida_neutra`. Não tenta adivinhar um preço "correto": só
    congela a última marcação confiável por um trimestre, deixando o
    reconhecimento de um eventual movimento real de preço para quando a
    série voltar a passar no diagnóstico sem sinalização.

    Uso esperado: sempre com a MESMA máscara passada a `mascara_excluir`
    (via `construir_mascara_universo`) -- isso garante que nenhuma unidade
    nova seja comprada no trimestre exato em que a marcação está sendo
    neutralizada (o que criaria uma inconsistência entre caixa investido
    e valor computado da posição). `None` no parâmetro correspondente das
    funções de simulação preserva o comportamento original (marcação
    sempre ao preço bruto do painel).
    """
    preco_marcacao = dados.preco.copy()
    T = preco_marcacao.shape[0]
    for t in range(1, T):
        linha = mascara_neutralizar[t]
        if linha.any():
            preco_marcacao[t, linha] = preco_marcacao[t - 1, linha]
    return preco_marcacao


def simular_carteira(
    dados: DadosPainelVetorizado,
    mascara_universo: np.ndarray,
    selecionar: SelecionarIndices,
    n: int,
    m: float,
    seed: int,
    reinvestir_dividendos: bool = True,
    guardar_holdings: bool = False,
    remunerar_caixa_cdi: np.ndarray | None = None,
    preco_marcacao: np.ndarray | None = None,
) -> ResultadoSimulacao:
    """
    Roda uma simulação completa (1 sorteio) ao longo de todos os períodos.

    Parâmetros
    ----------
    dados : DadosPainelVetorizado (ver construir_dados_vetorizados).
    mascara_universo : [T, K] bool (ver construir_mascara_universo) --
        define, por período, quais ativos podem ser sorteados.
    selecionar : função de seleção sobre índices (ver selection.py).
    n, m : parâmetros do usuário -- nº de ativos por aporte (1<=n<=40) e
        valor do aporte trimestral em R$.
    seed : semente do sorteio desta simulação específica (Monte Carlo roda
        isso várias vezes com seeds diferentes -- ver monte_carlo.py).
    guardar_holdings : se True, guarda a composição completa da carteira em
        cada período (custoso; usar só na simulação "ilustrativa" única que
        alimenta o gráfico/interface, nunca dentro do loop de 500 do Monte
        Carlo).
    remunerar_caixa_cdi : opcional, `[T]` -- taxa trimestral de CDI por
        período (mesmo índice de `dados.periodos`). Quando passado, o
        caixa ocioso (ver acima) rende essa taxa a cada trimestre em que
        fica parado, em vez de ficar sem remuneração (comportamento
        padrão de A/B/C). Usado pelo Estudo D -- ver DECISOES.md, decisão
        nº39.
    preco_marcacao : opcional, `[T, K]` (ver `neutralizar_preco_marcacao`),
        novo na decisão nº57. Quando passado, substitui `dados.preco`
        **apenas** na marcação a mercado de posições existentes
        (`valor_antes_aporte` e o valor de fechamento do período) -- a
        compra em si continua ao preço bruto do painel. `None` (padrão)
        preserva o comportamento original.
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

        # ajuste de continuidade por desdobramento/grupamento/bonificação
        # (decisão nº50) -- ver detectar_fator_continuidade_desdobramento.
        # 1.0 em quase todo período/ticker; só != 1.0 no trimestre exato em
        # que um evento societário foi detectado, preservando o valor da
        # posição através da transição em vez de registrar um ganho/perda
        # fictício.
        holdings = holdings * dados.fator_continuidade[t]

        # caixa ocioso carregado do período anterior rende CDI durante este
        # trimestre, se `remunerar_caixa_cdi` foi passado (Estudo D) -- ver
        # docstring do parâmetro, acima.
        juros_caixa_periodo = 0.0
        if remunerar_caixa_cdi is not None and caixa_ocioso > 0:
            juros_caixa_periodo = caixa_ocioso * float(remunerar_caixa_cdi[t])
            caixa_ocioso += juros_caixa_periodo

        preco_t = dados.preco[t]
        preco_marca_t = preco_marcacao[t] if preco_marcacao is not None else preco_t
        valor_antes_aporte = float(holdings @ preco_marca_t) + caixa_ocioso

        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t])
        caixa_investivel = m + (dividendos_periodo if reinvestir_dividendos else 0.0) + caixa_ocioso
        aporte_acumulado += m

        idx_disponiveis = np.flatnonzero(mascara_universo[t])
        idx_selecionados = selecionar(idx_disponiveis, n, rng, periodo)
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

        valor_depois_aporte = float(holdings @ preco_marca_t) + caixa_ocioso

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
                "juros_caixa_periodo": juros_caixa_periodo,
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


# ---------------------------------------------------------------------------
# Variante com rotação (venda ao sair do critério) + imposto de ganho de
# capital -- ver DECISOES.md, decisão nº48, para o racional completo e por
# que ela é uma função separada de `simular_carteira`, não um parâmetro a
# mais nela.
# ---------------------------------------------------------------------------

ALIQUOTA_GANHO_CAPITAL_PADRAO = 0.15
# Ações, operação comum (não day-trade), pessoa física -- alíquota vigente
# no regime "normal" de tributação de renda variável no Brasil. Ver
# DECISOES.md, decisão nº48, para as simplificações assumidas (sem isenção
# de R$20.000/mês em vendas, sem distinção day-trade, corretagem = R$0).


def _liquidar_imposto_periodo(
    ganho_bruto_periodo: float, prejuizo_acumulado: float, aliquota: float
) -> tuple[float, float, float]:
    """
    Aplica a compensação de prejuízo acumulado (sem limite de tempo, mesma
    regra da Receita Federal para pessoa física em renda variável) e
    calcula o imposto devido sobre o resultado líquido de vendas do
    período. `ganho_bruto_periodo` é a soma de todos os ganhos/perdas
    realizados no período (pode ser negativo, se as vendas do período, no
    agregado, deram prejuízo).

    Devolve (imposto_devido, base_tributavel_apos_compensacao,
    novo_prejuizo_acumulado).
    """
    if ganho_bruto_periodo >= 0:
        prejuizo_usado = min(prejuizo_acumulado, ganho_bruto_periodo)
        base_tributavel = ganho_bruto_periodo - prejuizo_usado
        novo_prejuizo_acumulado = prejuizo_acumulado - prejuizo_usado
        imposto = aliquota * base_tributavel
        return imposto, base_tributavel, novo_prejuizo_acumulado
    # período com prejuízo líquido nas vendas: nenhum imposto, o prejuízo
    # inteiro vira compensação disponível para períodos futuros.
    novo_prejuizo_acumulado = prejuizo_acumulado + (-ganho_bruto_periodo)
    return 0.0, 0.0, novo_prejuizo_acumulado


def simular_carteira_rotativa(
    dados: DadosPainelVetorizado,
    mascara_universo: np.ndarray,
    selecionar: SelecionarIndices,
    n: int,
    m: float,
    seed: int,
    aliquota_ganho_capital: float = ALIQUOTA_GANHO_CAPITAL_PADRAO,
    reinvestir_dividendos: bool = True,
    guardar_holdings: bool = False,
    remunerar_caixa_cdi: np.ndarray | None = None,
    mascara_saida_neutra: np.ndarray | None = None,
    preco_marcacao: np.ndarray | None = None,
) -> ResultadoSimulacao:
    """
    Variante de `simular_carteira` que **vende integralmente** qualquer
    posição que deixe de estar no conjunto selecionado do período (ex.:
    saiu do top-N de um ranking de valuation) -- ao contrário de
    `simular_carteira`, que só zera posição por deslistagem (decisão nº2)
    e, por decisão de projeto (decisão nº1), nunca vende por iniciativa da
    estratégia. As duas funções coexistem de propósito: a escolha entre
    "nunca vender" e "vender ao sair do critério" é uma pergunta de
    metodologia de investimento, não um bug a ser unificado -- ver
    DECISOES.md, decisão nº48.

    Só faz sentido com uma regra de seleção **determinística e substituível
    por critério** (ex. `selection.selecionar_top_n_ranking`, Estudo E) --
    nunca com `selection.selecionar_aleatorio`: não existe uma regra de
    "saída" definida para uma escolha aleatória (o sorteio não diz por que
    um ativo deixaria de ser elegível para continuar na carteira), então
    forçar rotação sobre uma seleção aleatória testaria só o efeito de
    girar a carteira por girar, não teria uma causa informacional real.

    Mecânica, por período:
      1. Deslistagem (perda total, decisão nº2) é aplicada primeiro, antes
         de qualquer decisão de venda -- perda de capital, sem imposto
         devido (não há venda, só desaparecimento do ativo), mas o valor
         perdido soma ao prejuízo acumulado (compensável no futuro, mesma
         lógica de uma baixa contábil por falência/OPA).
      2. Dividendos do período são calculados sobre as posições que
         sobreviveram à deslistagem, antes do rebalanceamento (mesma
         convenção de `simular_carteira` -- o motor não modela a data
         exata dentro do trimestre em que a venda ocorreria vs. a data de
         corte do dividendo).
      3. O critério do período (`selecionar`) define o conjunto-alvo. Toda
         posição atual que não está no conjunto-alvo é vendida por
         inteiro: ganho/perda = valor de venda − custo-base acumulado
         daquele ticker (custo médio ponderado, já que o motor só faz
         venda total por ticker, nunca parcial -- custo-base total e custo
         médio coincidem numericamente aqui).
      4. Ganhos e perdas de todas as vendas do período são somados (mesma
         apuração mensal consolidada da Receita Federal) e o imposto é
         calculado sobre o resultado líquido, depois de abater o prejuízo
         acumulado de períodos anteriores (`_liquidar_imposto_periodo`).
      5. O caixa disponível (aporte do período + dividendos reinvestidos +
         produto líquido das vendas, já descontado o imposto, + caixa
         ocioso do período anterior) é dividido em partes iguais entre
         **todos** os ativos do conjunto-alvo (os que já estavam na
         carteira recebem mais dinheiro, os novos são iniciados) -- mesma
         convenção de divisão igualitária de `simular_carteira`.

    `remunerar_caixa_cdi` : mesma mecânica e mesmo parâmetro de
    `simular_carteira` (opcional, `[T]`, taxa trimestral de CDI por
    período) -- portado para esta função na sessão em que o Estudo F foi
    construído (ver DECISOES.md, decisão nº49), porque o painel de
    valuation usado por E/F tem trimestres de universo elegível vazio no
    início da série para pelo menos uma métrica (PEG, 2012Q1-2012Q4:
    lucro ainda não existe para calcular crescimento de lucro), e sem
    este parâmetro esse caixa ficaria parado sem render nada -- o mesmo
    argumento que motivou o parâmetro em `simular_carteira` para o
    Estudo D. Aqui o caixa ocioso a remunerar é o mesmo `caixa_ocioso`
    que armazena tanto "sobrou dinheiro do aporte porque o universo-alvo
    estava vazio" quanto "sobrou troco de arredondamento de uma compra
    com preço indisponível" (item 5, ramo `else` do loop de compra) --
    em ambos os casos é dinheiro genuinamente parado, faz sentido render
    CDI nos dois. `None` (o padrão) preserva o comportamento original da
    função (caixa ocioso sem remuneração).

    `mascara_saida_neutra` : `[T, K]` booleano opcional (ver
    `mascara_de_eventos`), novo na decisão nº56. Quando uma posição é
    vendida por sair do conjunto-alvo (item 3 abaixo) **e**
    `mascara_saida_neutra[t, ticker]` é `True` naquele período, a venda é
    tratada como **saída neutra**: `valor_venda` passa a ser o próprio
    `custo_base` do ticker (ganho = R$0, sem imposto devido), em vez de
    `holdings x preco_t`. Existe para o caso em que a saída forçada não
    é uma decisão real de rotação (o ticker perdeu o topo do ranking por
    uma mudança genuína de valuation), mas sim uma exclusão defensiva do
    universo elegível motivada por uma descontinuidade de preço não
    explicada (`valuation.diagnosticar_descontinuidades_preco`) -- nesse
    caso, o `preco_t` daquele trimestre é exatamente o número não
    confiável que motivou a exclusão, e registrar um ganho/perda de
    verdade sobre ele incorporaria permanentemente ao índice de quota uma
    distorção que o motor sabe não confiar. `None` (o padrão) preserva o
    comportamento original: toda venda usa o preço de mercado do período,
    sem exceção. Ver DECISOES.md, decisão nº56, para a investigação
    completa que motivou este parâmetro (9%-68% do ganho bruto realizado
    por métrica no Estudo F vinha de vendas exatamente nessa situação).

    `preco_marcacao` : `[T, K]` opcional (ver `neutralizar_preco_marcacao`),
    novo na decisão nº57 -- **necessário para que `mascara_saida_neutra`
    tenha o efeito pretendido**. `mascara_saida_neutra` sozinha só corrige
    o ganho/imposto contabilizado NA VENDA; ela não impede que
    `valor_antes_aporte` (calculado incondicionalmente como
    `holdings @ preco_t`, antes de qualquer decisão de venda do período)
    marque a posição ainda existente pelo preço não confiável do
    trimestre sinalizado -- e é essa marcação, não a venda, que domina o
    índice de quota (ver docstring de `neutralizar_preco_marcacao` para a
    evidência completa). Quando passado, substitui `dados.preco` **apenas**
    nas duas linhas de marcação a mercado (`valor_antes_aporte` e o valor
    de fechamento do período); a compra/venda em si continuam pelo preço
    bruto do painel (a venda neutra já usa `custo_base`, não `preco_t`,
    por `mascara_saida_neutra`). `None` (o padrão) preserva o
    comportamento original.

    Simplificações assumidas (documentadas, não omitidas -- ver DECISOES.md,
    decisão nº48):
      - Corretagem = R$0 (decisão do usuário: corretoras de taxa zero).
      - Alíquota fixa de 15% sobre o ganho líquido do período (operação
        comum de ações, não day-trade), sem a isenção de R$20.000/mês em
        vendas do "investidor pessoa física" -- essa isenção é apurada
        mensalmente por CPF sobre o total vendido, e o motor rebalanceia
        por trimestre, não por mês; incorporar a isenção exigiria granularidade
        mensal que o painel não tem. Ignorá-la é conservador (superestima
        o imposto pago, não subestima).
      - Perda por deslistagem (falência/OPA) é tratada como prejuízo de
        renda variável comum, compensável contra ganhos futuros -- mesma
        classe de ativo, sem distinção entre "vendi com prejuízo" e "a
        empresa sumiu com prejuízo" (simplificação; a Receita Federal trata
        a baixa de ativo sem valor de forma um pouco mais específica, não
        modelada aqui).
      - Dividendos não são tributados na simulação (isenção de imposto de
        renda sobre dividendos de empresas nacionais para pessoa física,
        regra vigente no momento em que isto foi escrito -- uma reforma
        tributária que mude isso exigiria atualizar esta função, não é
        antecipada aqui).

    Retorna o mesmo `ResultadoSimulacao` de `simular_carteira`, com colunas
    adicionais em `historico`: `valor_vendido_bruto_periodo`,
    `ganho_liquido_realizado_periodo`, `imposto_pago_periodo`,
    `prejuizo_acumulado_fim_periodo`, `perda_delistagem_periodo`.
    """
    rng = np.random.default_rng(seed)
    T, K = dados.preco.shape
    holdings = np.zeros(K)
    custo_base = np.zeros(K)  # custo total acumulado ainda não realizado, por ticker
    caixa_ocioso = 0.0
    prejuizo_acumulado = 0.0

    registros = []
    holdings_por_periodo: dict[str, dict[str, float]] = {}
    selecionados_por_periodo: dict[str, list[str]] = {}
    aporte_acumulado = 0.0

    for t, periodo in enumerate(dados.periodos):
        presente_t = dados.presente[t]
        preco_t = dados.preco[t]
        preco_marca_t = preco_marcacao[t] if preco_marcacao is not None else preco_t

        # 1. Deslistagem = perda total (decisão nº2), antes de qualquer
        # decisão de venda por critério -- some ao prejuízo acumulado.
        delistados = (holdings > 0) & (~presente_t)
        perda_delistagem = float(custo_base[delistados].sum())
        if perda_delistagem > 0:
            prejuizo_acumulado += perda_delistagem
        holdings[delistados] = 0.0
        custo_base[delistados] = 0.0

        # ajuste de continuidade por desdobramento/grupamento/bonificação
        # (decisão nº50) -- ver detectar_fator_continuidade_desdobramento e
        # o comentário equivalente em simular_carteira. `custo_base` (R$
        # investido) não muda -- só a contagem de unidades e,
        # implicitamente, o preço médio por unidade.
        holdings = holdings * dados.fator_continuidade[t]

        # caixa ocioso carregado do período anterior rende CDI durante este
        # trimestre, se `remunerar_caixa_cdi` foi passado -- ver docstring
        # do parâmetro, acima (decisão nº49, portado de `simular_carteira`).
        juros_caixa_periodo = 0.0
        if remunerar_caixa_cdi is not None and caixa_ocioso > 0:
            juros_caixa_periodo = caixa_ocioso * float(remunerar_caixa_cdi[t])
            caixa_ocioso += juros_caixa_periodo

        # 2. Dividendos sobre o que sobreviveu à deslistagem, antes do
        # rebalanceamento deste período (mesma convenção de simular_carteira).
        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t])

        # marcação a mercado -- usa preco_marca_t (ver docstring de
        # preco_marcacao/decisão nº57): igual a preco_t exceto nas células
        # sinalizadas por descontinuidade, onde a posição já existente
        # (comprada em período anterior, ainda não vendida) é marcada pelo
        # último preço confiável em vez do salto/queda implausível.
        valor_antes_aporte = float(holdings @ preco_marca_t) + caixa_ocioso

        # 3. Conjunto-alvo do período e vendas de quem saiu dele.
        idx_disponiveis = np.flatnonzero(mascara_universo[t])
        idx_alvo = selecionar(idx_disponiveis, n, rng, periodo)
        alvo_set = set(int(i) for i in idx_alvo)

        atualmente_com_posicao = np.flatnonzero(holdings > 0)
        vender_idx = [int(i) for i in atualmente_com_posicao if int(i) not in alvo_set]

        ganho_bruto_periodo = 0.0
        valor_vendido_bruto = 0.0
        for i in vender_idx:
            saida_neutra = (
                mascara_saida_neutra is not None and bool(mascara_saida_neutra[t, i])
            )
            if saida_neutra:
                # decisão nº56: saída forçada por descontinuidade de preço
                # não explicada -- devolve exatamente o custo-base (ganho
                # R$0), nunca o preco_t não confiável que motivou a
                # exclusão do universo elegível.
                valor_venda = float(custo_base[i])
            else:
                valor_venda = float(holdings[i] * preco_t[i])
            ganho_bruto_periodo += valor_venda - float(custo_base[i])
            valor_vendido_bruto += valor_venda
            holdings[i] = 0.0
            custo_base[i] = 0.0

        # 4. Imposto sobre o resultado líquido de vendas do período.
        imposto_periodo, ganho_liquido_tributado, prejuizo_acumulado = _liquidar_imposto_periodo(
            ganho_bruto_periodo, prejuizo_acumulado, aliquota_ganho_capital
        )
        proceeds_liquidos = valor_vendido_bruto - imposto_periodo

        # 5. Reinveste no conjunto-alvo inteiro (mantidos + novos).
        caixa_investivel = (
            m
            + (dividendos_periodo if reinvestir_dividendos else 0.0)
            + proceeds_liquidos
            + caixa_ocioso
        )
        aporte_acumulado += m

        selecionados_por_periodo[periodo] = [dados.tickers[i] for i in idx_alvo]
        caixa_ocioso = 0.0
        if len(idx_alvo) > 0:
            valor_por_ativo = caixa_investivel / len(idx_alvo)
            for i in (int(x) for x in idx_alvo):
                preco_compra = preco_t[i]
                if preco_compra > 0:
                    holdings[i] += valor_por_ativo / preco_compra
                    custo_base[i] += valor_por_ativo
                else:
                    # preço indisponível neste período -- dinheiro fica
                    # ocioso e tenta de novo no próximo período (mesmo
                    # tratamento de universo vazio de simular_carteira).
                    caixa_ocioso += valor_por_ativo
        else:
            caixa_ocioso = caixa_investivel

        valor_depois_aporte = float(holdings @ preco_marca_t) + caixa_ocioso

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
                "juros_caixa_periodo": juros_caixa_periodo,
                "n_selecionados": len(idx_alvo),
                "n_ativos_carteira": int(np.count_nonzero(holdings)),
                "valor_vendido_bruto_periodo": valor_vendido_bruto,
                "ganho_liquido_realizado_periodo": ganho_liquido_tributado,
                "imposto_pago_periodo": imposto_periodo,
                "prejuizo_acumulado_fim_periodo": prejuizo_acumulado,
                "perda_delistagem_periodo": perda_delistagem,
            }
        )

    historico = pd.DataFrame(registros).set_index("periodo")
    return ResultadoSimulacao(
        periodos=dados.periodos,
        historico=historico,
        holdings_por_periodo=holdings_por_periodo,
        selecionados_por_periodo=selecionados_por_periodo,
    )