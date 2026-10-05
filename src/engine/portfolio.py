"""
Motor de simulação de carteira: avança no tempo mês a mês, aporta e
seleciona nas rodadas (via uma função plugável), reinveste ou retira o
provento conforme o tratamento do estudo, e trata deslistagem.

Esta é a parte do motor que não muda entre os estudos -- o que muda é qual
máscara de universo é usada em cada mês (universe.py), qual regra de
seleção (selection.py), o calendário das rodadas (frequência M ou Q) e o
tratamento do dividendo (decisões nº149 e nº160).

Implementação vetorizada (numpy) de propósito: o Monte Carlo do baseline
aleatório precisa de centenas de simulações independentes (decisão do
projeto: 500) para virar uma distribuição em vez de "sorte do sorteio";
preço, presença e provento por ação são matrizes [mês x ativo] calculadas
uma única vez, e cada simulação passa a ser só multiplicação de vetores.

Premissas fixadas (DECISOES.md):
  - N por rodada é aporte novo, não alvo total -- a carteira acumula e
    cresce ao longo do tempo (nunca vende) em `simular_carteira`.
  - Fim da série de preço, no mês seguinte ao último preço da Economatica
    (decisão nº139): pela classificação de `deslistagem` (nº180), a posição
    migra para o ticker novo (mesmo papel renomeado), vira caixa ao último
    preço (mesma empresa, outra classe) ou é perda total (deslistagem de
    verdade, a premissa conservadora da decisão de design nº2). Um buraco de
    preço dentro da vida do ticker não é saída: a posição fica marcada pelo
    último preço.
  - Provento em dinheiro: retirado (`nenhum`), já embutido no preço
    (`acao`) ou creditado no caixa e aplicado na próxima rodada pela regra
    do estudo (`carteira`, a decisão de design nº3 original) -- nº160.
  - Sem custo de transação (decisão nº7; ver nº165 para o peso no mensal).
  - Compra fracionária de ações (sem lote padrão) -- simplificação
    documentada; o valor em R$ é o que importa, não a quantidade inteira.
  - Caixa parado (aporte sem elegível, provento esperando a próxima rodada)
    rende CDI quando `remunerar_caixa_cdi` é passado -- o runner passa
    sempre (nº160).

Existem duas funções de simulação, deliberadamente separadas (decisão nº48):
`simular_carteira` (nunca vende) e `simular_carteira_rotativa` (vende
integralmente o que sai do conjunto selecionado e paga imposto sobre o
ganho de capital). "Nunca vender" vs. "vender ao sair do critério" é uma
escolha de metodologia que cada estudo faz ao chamar uma função ou a outra.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from . import data_io, deslistagem, units

SelecionarIndices = Callable[[np.ndarray, int, np.random.Generator, str], np.ndarray]
# 4º parâmetro (periodo) desde o Estudo E (decisão nº42) -- selecionar_aleatorio
# ignora, selecionar_top_n_ranking usa para indexar o ranking do mês.

TRATAMENTOS_DIVIDENDO = ("nenhum", "acao", "carteira")

# Série de preço de cada tratamento (decisão nº159/nº160). `acao` usa a série
# que já embute o provento reinvestido na própria ação; `nenhum` e `carteira`
# usam a série só com eventos estruturais e tratam o provento como caixa.
SERIE_PRECO_POR_TRATAMENTO = {
    "nenhum": data_io.PRECO_EX_DIVIDENDO,
    "acao": data_io.PRECO_AJUSTADO,
    "carteira": data_io.PRECO_EX_DIVIDENDO,
}

# Proventos em dinheiro: os eventos que a série EX_DIVIDENDO deixa fora do
# preço e a série AJUSTADO absorve (medido na decisão nº167: dividendo, JCP,
# amortização e restituição ficam fora do ajuste da EX_DIVIDENDO em ~100% dos
# eventos isolados; os estruturais entram).
TIPOS_PROVENTO_EM_DINHEIRO = ("DIVIDENDO", "JCP", "AMORTIZACAO", "RESTITUICAO", "RENDIMENTO")


@dataclass
class DadosPainelVetorizado:
    """
    Matrizes [T meses x K ativos] calculadas uma vez e reutilizadas por todas
    as simulações Monte Carlo.

    `preco_inclui_proventos` marca que `preco` já reinveste o provento na
    própria ação (série AJUSTADO). Nesse caso `dividendo_por_acao` tem de ser
    zero -- o construtor recusa a combinação, porque creditar o provento em
    caixa por cima de uma série que já o embute conta o dividendo duas vezes
    (decisão nº159, combinação proibida 1).
    """

    periodos: list[str]
    tickers: list[str]
    presente: np.ndarray  # bool [T, K] -- dentro da vida de preço do ativo (deslistado = False)
    preco: np.ndarray  # float [T, K] -- preço de marcação, com o último preço carregado nos buracos; 0 fora da vida
    dividendo_por_acao: np.ndarray  # float [T, K] -- provento em dinheiro por unidade da série de preço, no mês da data-ex
    fator_continuidade: np.ndarray  # float [T, K] -- 1.0 (os eventos estruturais já estão na série de preço)
    preco_negociado: np.ndarray | None = None  # bool [T, K] -- houve negócio no mês; sem negócio não se vende
    preco_inclui_proventos: bool = False
    serie_preco: str = ""
    # fim da série (nº180): tipo por ativo ("" = não sai; a/b/c de `deslistagem`) e o índice do sucessor em a
    # (-1 sem sucessor). None nos dois = toda saída é perda total (a regra antiga, `deslistagem.PERDA_TOTAL`)
    tipo_saida: np.ndarray | None = None
    sucessor: np.ndarray | None = None

    def __post_init__(self):
        if self.preco_inclui_proventos and np.any(np.asarray(self.dividendo_por_acao) != 0):
            raise ValueError(
                f"dividendo contado duas vezes: a série de preço '{self.serie_preco}' já reinveste o provento "
                "na própria ação e dividendo_por_acao não é zero (decisão nº159)"
            )


@dataclass
class ResultadoSimulacao:
    periodos: list[str]
    historico: pd.DataFrame  # index = periodo
    holdings_por_periodo: dict[str, dict[str, float]]  # vazio se guardar_holdings=False
    selecionados_por_periodo: dict[str, list[str]]
    config_usado: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Mercado (Cotações + Proventos da Economatica) e as matrizes da simulação
# ---------------------------------------------------------------------------


@dataclass
class Mercado:
    """
    Cotações e proventos na grade mensal completa da extração (do 1º mês até
    `fim`), para os tickers pedidos. Preço `NaN` = mês sem negócio.
    `primeiro_mes`/`ultimo_mes`: índices na grade do 1º e do último preço da
    série inteira da Economatica (o último pode passar de `fim`: a série vai até
    a data da extração).
    """

    meses: list[str]
    tickers: list[str]
    bruto: np.ndarray
    ex_dividendo: np.ndarray
    ajustado: np.ndarray
    provento_ex: np.ndarray  # R$/ação na base de ações da época, somado no mês da data-ex
    provento_com: np.ndarray  # o mesmo, somado no mês da data-com (para sinal: DY de 12 meses)
    primeiro_mes: np.ndarray
    ultimo_mes: np.ndarray
    evento_economico: np.ndarray | None = None  # bool [T, K]: evento estrutural econômico (TIPOS_EVENTO_ECONOMICO) com data-ex no mês
    evento_dinheiro: np.ndarray | None = None  # bool [T, K]: provento em dinheiro com data-ex no mês
    saidas: pd.DataFrame | None = None  # `deslistagem.classificar_saidas` dos tickers do mercado (nº180)
    # produto dos FATOR_AJUSTE do mês (1,0 sem evento; NaN se algum evento do mês não tem fator), para a guarda
    # de ajuste inconsistente (nº172): o do AJUSTE_GENERICO e o dos proventos em dinheiro
    fator_generico: np.ndarray | None = None
    fator_dinheiro: np.ndarray | None = None
    auditoria_proventos: dict = field(default_factory=dict)

    def serie(self, coluna: str) -> np.ndarray:
        return {data_io.PRECO_BRUTO: self.bruto, data_io.PRECO_EX_DIVIDENDO: self.ex_dividendo,
                data_io.PRECO_AJUSTADO: self.ajustado}[coluna]


def mes_da_data_ex(data_com: pd.Series) -> pd.Series:
    """`DATA_EX_1` é a data-com (último dia com direito, nº100); a data-ex é o dia útil seguinte."""
    return (pd.to_datetime(data_com) + pd.offsets.BDay(1)).dt.strftime("%Y-%m")


def _pivot(df: pd.DataFrame, coluna: str, meses: list[str], tickers: list[str], aggfunc="last") -> np.ndarray:
    piv = df.pivot_table(index="MES", columns="TICKER", values=coluna, aggfunc=aggfunc)
    return piv.reindex(index=meses, columns=tickers).to_numpy(dtype=float)


def carregar_mercado(tickers: list[str], fim: str = data_io.MES_FIM_JANELA) -> Mercado:
    """Lê Cotações e Proventos inteiros dos `tickers` e monta as matrizes na grade mensal completa."""
    tickers = sorted(set(tickers))
    cot = data_io.load_cotacoes([data_io.PRECO_BRUTO, data_io.PRECO_EX_DIVIDENDO, data_io.PRECO_AJUSTADO])
    # a classificação das saídas olha todos os tickers extraídos: a classe irmã que prova que a empresa
    # continua pode nunca ter entrado no universo (nº180)
    meses_extracao = list(pd.period_range(cot["MES"].min(), cot["MES"].max(), freq="M").astype(str))
    tickers_extracao = sorted(cot["TICKER"].unique())
    saidas = deslistagem.classificar_saidas(tickers_extracao, meses_extracao,
                                            _pivot(cot, data_io.PRECO_BRUTO, meses_extracao, tickers_extracao),
                                            data_io.load_cadastrais(), fim)
    saidas = saidas[saidas["TICKER"].isin(tickers)].reset_index(drop=True)
    cot = cot[cot["TICKER"].isin(tickers)]
    meses_todos = list(pd.period_range(cot["MES"].min(), cot["MES"].max(), freq="M").astype(str))
    bruto_todo = _pivot(cot, data_io.PRECO_BRUTO, meses_todos, tickers)
    com_preco = np.isfinite(bruto_todo) & (bruto_todo > 0)
    nenhum = ~com_preco.any(axis=0)
    primeiro = np.where(nenhum, -1, np.argmax(com_preco, axis=0))
    ultimo = np.where(nenhum, -1, len(meses_todos) - 1 - np.argmax(com_preco[::-1], axis=0))

    T = meses_todos.index(fim) + 1 if fim in meses_todos else len(meses_todos)
    meses = meses_todos[:T]

    todos_eventos = data_io.load_proventos()
    todos_eventos = todos_eventos[todos_eventos["TICKER"].isin(tickers)]
    prov = todos_eventos[todos_eventos["TIPO_EVENTO"].isin(TIPOS_PROVENTO_EM_DINHEIRO)
                         & todos_eventos["VALOR_RS_POR_ACAO"].notna()].copy()
    prov["MES"] = mes_da_data_ex(prov["DATA_EX_1"])
    # unit: o texto traz o provento por ação; a unit recebe k vezes (nº176)
    k = units.acoes_por_ticker(prov["TICKER"])
    prov["VALOR_RS_POR_ACAO"] = prov["VALOR_RS_POR_ACAO"].to_numpy(dtype=float) * np.where(np.isfinite(k), k, 1.0)
    estruturais = todos_eventos[todos_eventos["TIPO_EVENTO"].isin(TIPOS_EVENTO_ECONOMICO + ("AJUSTE_GENERICO",))]
    chaves_estruturais = set(zip(estruturais["TICKER"], mes_da_data_ex(estruturais["DATA_EX_1"])))
    estrutural_no_mes = np.array([(t, m) in chaves_estruturais for t, m in zip(prov["TICKER"], prov["MES"])], dtype=bool)
    bruto_df = pd.DataFrame(bruto_todo, index=meses_todos, columns=tickers)
    prov["VALOR_CREDITADO"], auditoria_proventos = valor_provento_conferido(prov, bruto_df, estrutural_no_mes)
    provento_ex = np.nan_to_num(_pivot(prov, "VALOR_CREDITADO", meses, tickers, aggfunc="sum"), nan=0.0)
    prov["MES"] = pd.to_datetime(prov["DATA_EX_1"]).dt.strftime("%Y-%m")
    provento_com = np.nan_to_num(_pivot(prov, "VALOR_CREDITADO", meses, tickers, aggfunc="sum"), nan=0.0)
    eventos = todos_eventos.copy()
    eventos["MES"] = mes_da_data_ex(eventos["DATA_EX_1"])
    eventos["_UM"] = 1.0
    evento_economico = _pivot(eventos[eventos["TIPO_EVENTO"].isin(TIPOS_EVENTO_ECONOMICO)], "_UM", meses, tickers, aggfunc="sum") > 0
    evento_dinheiro = _pivot(eventos[eventos["TIPO_EVENTO"].isin(TIPOS_PROVENTO_EM_DINHEIRO)], "_UM", meses, tickers, aggfunc="sum") > 0
    fator_generico = _produto_de_fatores(eventos[eventos["TIPO_EVENTO"] == "AJUSTE_GENERICO"], meses, tickers)
    fator_dinheiro = _produto_de_fatores(eventos[eventos["TIPO_EVENTO"].isin(TIPOS_PROVENTO_EM_DINHEIRO)], meses, tickers)

    return Mercado(
        meses=meses,
        tickers=tickers,
        bruto=bruto_todo[:T],
        ex_dividendo=_pivot(cot, data_io.PRECO_EX_DIVIDENDO, meses, tickers),
        ajustado=_pivot(cot, data_io.PRECO_AJUSTADO, meses, tickers),
        provento_ex=provento_ex,
        provento_com=provento_com,
        primeiro_mes=primeiro,
        ultimo_mes=ultimo,
        evento_economico=evento_economico,
        evento_dinheiro=evento_dinheiro,
        fator_generico=fator_generico,
        fator_dinheiro=fator_dinheiro,
        saidas=saidas,
        auditoria_proventos=auditoria_proventos,
    )


def _produto_de_fatores(eventos: pd.DataFrame, meses: list[str], tickers: list[str]) -> np.ndarray:
    """[T, K]: produto dos `FATOR_AJUSTE` dos eventos com data-ex no mês; 1,0 sem evento; NaN se algum não tem fator."""
    e = eventos.copy()
    log = np.log(e["FATOR_AJUSTE"].where(e["FATOR_AJUSTE"] > 0))
    e["_SEM"] = log.isna().astype(float)
    e["_LOG"] = log.fillna(0.0)
    soma = np.nan_to_num(_pivot(e, "_LOG", meses, tickers, aggfunc="sum"), nan=0.0)
    sem = np.nan_to_num(_pivot(e, "_SEM", meses, tickers, aggfunc="sum"), nan=0.0) > 0
    return np.where(sem, np.nan, np.exp(soma))


LIMIAR_RAZAO_PROVENTO_FATOR = 2.0
LIMIAR_DIFERENCA_PROVENTO_FATOR = 0.005


def valor_provento_conferido(prov: pd.DataFrame, bruto: pd.DataFrame,
                             estrutural_no_mes: np.ndarray | None = None) -> tuple[pd.Series, dict]:
    """
    Valor por ação a creditar de cada provento em dinheiro (decisão nº168).
    Fonte = o valor do texto da Economatica (`VALOR_RS_POR_ACAO`, nº109); o
    fator de ajuste da própria Economatica (`FATOR_AJUSTE`, o que a série
    AJUSTADO usa) é o portão: rendimento implícito = 1 − fator, sobre o preço
    bruto do mês anterior à data-ex. Quando o texto discorda do fator por mais
    de 2× **e** por mais de 0,5 ponto do preço, vale o implícito no fator. Os
    casos medidos são de unidade (dividendo 23× o preço da ação em AELP3 2008;
    unit TAEE11 com o provento de 1 ação em vez de 3) e amortização "por
    título" sem ajuste no preço (fator 1). Sem fator ou sem preço no mês
    anterior, fica o texto. Com evento estrutural (desdobramento, grupamento,
    ajuste...) do mesmo ticker no mês da data-ex (`estrutural_no_mes`), o preço
    do mês anterior está noutra base de ações e o implícito sai errado (RSID3
    2008-03: desdobramento 1:2 e dividendo no mesmo mês, implícito 2×): fica o
    texto (nº176).
    """
    mes_anterior = (pd.PeriodIndex(prov["MES"], freq="M") - 1).astype(str)
    preco_ant = bruto.stack().rename("P").reset_index()
    preco_ant.columns = ["MES_ANT", "TICKER", "P"]
    chave = pd.DataFrame({"MES_ANT": mes_anterior, "TICKER": prov["TICKER"].to_numpy()})
    p = chave.merge(preco_ant, on=["MES_ANT", "TICKER"], how="left")["P"].to_numpy()
    valor = prov["VALOR_RS_POR_ACAO"].to_numpy(dtype=float)
    fator = prov["FATOR_AJUSTE"].to_numpy(dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        y_texto = valor / p
        y_fator = np.clip(1.0 - fator, 0.0, None)
        razao = y_texto / y_fator
    conferivel = np.isfinite(p) & (p > 0) & np.isfinite(fator)
    if estrutural_no_mes is not None:
        conferivel &= ~np.asarray(estrutural_no_mes, dtype=bool)
    discorda = conferivel & (np.abs(y_texto - y_fator) > LIMIAR_DIFERENCA_PROVENTO_FATOR) & (
        ~np.isfinite(razao) | (razao > LIMIAR_RAZAO_PROVENTO_FATOR) | (razao < 1.0 / LIMIAR_RAZAO_PROVENTO_FATOR))
    usado = np.where(discorda, y_fator * p, valor)
    auditoria = {
        "eventos_em_dinheiro": int(len(prov)),
        "conferiveis_pelo_fator": int(conferivel.sum()),
        "trocados_pelo_valor_do_fator": int(discorda.sum()),
        "texto_acima_de_2x_o_fator": int((discorda & (razao > LIMIAR_RAZAO_PROVENTO_FATOR)).sum()),
        "texto_abaixo_de_metade_do_fator": int((discorda & (razao < 1.0 / LIMIAR_RAZAO_PROVENTO_FATOR)).sum()),
        "nao_conferidos_por_evento_estrutural": int(0 if estrutural_no_mes is None else np.sum(estrutural_no_mes)),
    }
    return pd.Series(usado, index=prov.index), auditoria


LIMIAR_AJUSTE_INCONSISTENTE = 1.5
# Uma série ajustada só pode mudar de razão contra o preço bruto por causa de
# um evento econômico: estrutural (TIPOS_EVENTO_ECONOMICO) nas duas séries, e
# também provento em dinheiro na AJUSTADO (que o reinveste), do tamanho do
# salto. Um "Ajuste de cotações anteriores" (AJUSTE_GENERICO) só explica quando
# o fator acompanha o preço bruto: LAND3 2021-08 (bruto 48 -> 15,99, fator
# 0,277, série +20%) é evento societário real; GSHP3 2019-03 (bruto 6,05 ->
# 1,09 com dividendo de R$ 3,07, −31% para quem tinha a ação; fator 0,0024;
# EX_DIVIDENDO/AJUSTADO ×74/×129) é correção sem lastro (nº168, nº172).
# Contraexemplo que NÃO é defeito: VSPT3 2016-11 (bruto
# 0,70 -> 1,50, EX_DIVIDENDO 2,3 milhões -> 5) tem cotação em lote de 1 milhão
# de ações depois de subscrição a R$ 18 por milhão -- diluição real com evento.
TIPOS_EVENTO_ECONOMICO = ("DESDOBRAMENTO", "GRUPAMENTO", "BONIFICACAO", "AJUSTE_CAPITAL", "CISAO", "SUBSCRICAO",
                          "COTACAO_LOTE", "RESGATE")


def fator_ajuste_inconsistente(mercado: Mercado, serie: np.ndarray, inclui_proventos: bool = False) -> np.ndarray:
    """
    `[T, K]` (1.0 por padrão): na transição t-1 -> t em que a razão série/bruto
    salta mais que `LIMIAR_AJUSTE_INCONSISTENTE`, houve negócio nos dois meses e
    não há evento que explique o salto em t-1, t ou t+1, o fator faz a
    posição seguir o retorno do preço **bruto** naquele mês -- mais o provento
    em dinheiro do mês, quando a série é a que o reinveste (`inclui_proventos`).
    Explicam (nº172): evento estrutural econômico (`TIPOS_EVENTO_ECONOMICO`);
    `AJUSTE_GENERICO` cujo fator acompanha a variação do preço bruto (a 1,5×);
    e, na série que inclui proventos, provento em dinheiro cujo fator tem o
    tamanho do salto (a 1,5×). Evento sem fator conhecido explica sempre.
    É o mecanismo de continuidade da decisão nº50, aplicado a um defeito da
    série ajustada. Como o fator é aplicado às unidades antes do crédito do
    provento, o provento convertido (nº159) também fica na base certa.
    """
    T, K = serie.shape
    fator = np.ones((T, K))
    if mercado.evento_economico is None:
        return fator
    with np.errstate(invalid="ignore", divide="ignore"):
        razao = np.where((mercado.bruto > 0) & (serie > 0), serie / mercado.bruto, np.nan)
        muda = razao[1:] / razao[:-1]
    salto = np.isfinite(muda) & ((muda > LIMIAR_AJUSTE_INCONSISTENTE) | (muda < 1.0 / LIMIAR_AJUSTE_INCONSISTENTE))
    explicado = _perto(mercado.evento_economico)[1:]
    tol = np.log(LIMIAR_AJUSTE_INCONSISTENTE)
    with np.errstate(invalid="ignore", divide="ignore"):
        if mercado.fator_generico is not None:
            # AJUSTE_GENERICO explica quando o fator acompanha a variação do preço BRUTO (evento societário que
            # derrubou o preço sem tirar valor do acionista: LAND3 2021-08, SRNA3 2021-12...); quando não
            # acompanha, é correção retroativa sem lastro (GSHP3 2019-03) -- nº172
            log_bruto = np.log(mercado.bruto[1:] / mercado.bruto[:-1])
            for f in _vizinhos(mercado.fator_generico):
                explicado |= np.isnan(f) | ((f != 1.0) & (np.abs(np.log(f) - log_bruto) < tol))
        if inclui_proventos and mercado.evento_dinheiro is not None:
            if mercado.fator_dinheiro is not None:
                # provento em dinheiro só explica um salto do próprio tamanho: a razão muda por 1/fator (nº172)
                log_muda = np.log(np.where(salto, muda, 1.0))
                for f in _vizinhos(mercado.fator_dinheiro):
                    explicado |= np.isnan(f) | ((f != 1.0) & (np.abs(log_muda + np.log(f)) < tol))
            else:
                explicado |= _perto(mercado.evento_dinheiro)[1:]
    salto &= ~explicado
    with np.errstate(invalid="ignore", divide="ignore"):
        caixa = mercado.provento_ex[1:] if inclui_proventos else 0.0
        alvo = (mercado.bruto[1:] + caixa) / mercado.bruto[:-1]
        da_serie = serie[1:] / serie[:-1]
        f = alvo / da_serie
    fator[1:][salto] = f[salto]
    return fator


def _perto(ev: np.ndarray) -> np.ndarray:
    """bool [T, K]: há evento no mês, no anterior ou no seguinte."""
    perto = ev.copy()
    perto[1:] |= ev[:-1]
    perto[:-1] |= ev[1:]
    return perto


def _vizinhos(fator: np.ndarray) -> list[np.ndarray]:
    """Para a transição t-1 -> t ([T-1, K]): o fator do mês t, do t-1 e do t+1 (data-ex pode cair um mês fora)."""
    depois = np.vstack([fator[2:], np.ones((1, fator.shape[1]))])
    return [fator[1:], fator[:-1], depois]


def _carregar_ultimo(matriz: np.ndarray) -> np.ndarray:
    """Carrega para a frente, coluna a coluna, o último valor finito (> 0)."""
    df = pd.DataFrame(np.where(np.isfinite(matriz) & (matriz > 0), matriz, np.nan))
    return df.ffill().to_numpy()


def razao_base_ajustada(mercado: Mercado) -> np.ndarray:
    """
    EX_DIVIDENDO ÷ BRUTO no mês (carregada nos meses sem negócio): converte um
    valor por ação na base da época para a base de unidades da série
    EX_DIVIDENDO. Sem essa conversão, o provento de uma ação que depois se
    desdobrou 1:10 seria creditado 10× (decisão nº159).
    """
    with np.errstate(invalid="ignore", divide="ignore"):
        razao = np.where((mercado.bruto > 0) & (mercado.ex_dividendo > 0), mercado.ex_dividendo / mercado.bruto, np.nan)
    return _carregar_ultimo(razao)


def construir_dados_vetorizados(mercado: Mercado, inicio: str, tratamento_dividendo: str,
                                regra_deslistagem: str = deslistagem.SUCESSAO) -> DadosPainelVetorizado:
    """
    Matrizes da simulação de `inicio` ao fim do mercado, para um tratamento de
    dividendo (decisões nº139, nº159, nº160):

    - preço: a série do tratamento (`SERIE_PRECO_POR_TRATAMENTO`), com o último
      preço carregado nos meses sem negócio dentro da vida do ticker;
    - presente: do 1º ao último preço da série inteira da Economatica; depois
      do último preço, a saída classificada em `mercado.saidas` (nº180) — ou
      perda total sempre, com `regra_deslistagem="perda_total"` (a regra antiga
      da decisão de design nº2, mantida como sensibilidade);
    - provento: em `nenhum`/`carteira`, o valor em dinheiro por ação no mês da
      data-ex, convertido para a base da série EX_DIVIDENDO; em `acao`, zero
      (o preço já o reinveste);
    - preco_negociado: houve negócio no mês (sem negócio, o motor rotativo
      não vende);
    - fator_continuidade: 1.0, exceto nas transições em que a série ajustada
      muda de razão contra o bruto sem evento (`fator_ajuste_inconsistente`).
    """
    if tratamento_dividendo not in TRATAMENTOS_DIVIDENDO:
        raise ValueError(f"tratamento_dividendo deve ser um de {TRATAMENTOS_DIVIDENDO}: {tratamento_dividendo!r}")
    if regra_deslistagem not in deslistagem.REGRAS:
        raise ValueError(f"regra_deslistagem deve ser uma de {deslistagem.REGRAS}: {regra_deslistagem!r}")
    serie = SERIE_PRECO_POR_TRATAMENTO[tratamento_dividendo]
    bruto_serie = mercado.serie(serie)
    t0 = mercado.meses.index(inicio)
    T_total, K = bruto_serie.shape
    t_idx = np.arange(T_total)[:, None]
    presente = (mercado.primeiro_mes[None, :] >= 0) & (t_idx >= mercado.primeiro_mes[None, :]) & (t_idx <= mercado.ultimo_mes[None, :])
    negociado = np.isfinite(bruto_serie) & (bruto_serie > 0)
    preco = np.where(presente, np.nan_to_num(_carregar_ultimo(bruto_serie), nan=0.0), 0.0)

    if tratamento_dividendo == "acao":
        dividendo = np.zeros((T_total, K))
    else:
        dividendo = np.where(presente, mercado.provento_ex * np.nan_to_num(razao_base_ajustada(mercado), nan=0.0), 0.0)

    tipo_saida = sucessor = None
    if regra_deslistagem == deslistagem.SUCESSAO and mercado.saidas is not None:
        pos = {t: k for k, t in enumerate(mercado.tickers)}
        tipo_saida = np.full(K, "", dtype=object)
        sucessor = np.full(K, -1, dtype=int)
        for linha in mercado.saidas.itertuples():
            k = pos[linha.TICKER]
            tipo_saida[k] = linha.TIPO
            if linha.TIPO == deslistagem.RENOMEADO:
                # sucessor fora do mercado (nunca elegível) não tem preço na simulação: vira venda ao último preço
                if linha.SUCESSOR in pos:
                    sucessor[k] = pos[linha.SUCESSOR]
                else:
                    tipo_saida[k] = deslistagem.OUTRA_CLASSE

    return DadosPainelVetorizado(
        periodos=list(mercado.meses[t0:]),
        tickers=list(mercado.tickers),
        presente=presente[t0:],
        preco=preco[t0:],
        dividendo_por_acao=dividendo[t0:],
        fator_continuidade=fator_ajuste_inconsistente(mercado, bruto_serie, inclui_proventos=(tratamento_dividendo == "acao"))[t0:],
        preco_negociado=negociado[t0:],
        preco_inclui_proventos=(tratamento_dividendo == "acao"),
        serie_preco=serie,
        tipo_saida=tipo_saida,
        sucessor=sucessor,
    )


def calendario_rodadas(periodos: list[str], frequencia: str) -> np.ndarray:
    """[T] bool: `M` = toda virada de mês; `Q` = meses 3, 6, 9 e 12 (decisão nº149)."""
    if frequencia == "M":
        return np.ones(len(periodos), dtype=bool)
    if frequencia == "Q":
        return np.array([int(p[5:7]) % 3 == 0 for p in periodos], dtype=bool)
    raise ValueError(f"frequencia deve ser 'M' ou 'Q': {frequencia!r}")


# ---------------------------------------------------------------------------
# Máscaras e marcação
# ---------------------------------------------------------------------------


def construir_mascara_universo(
    dados: DadosPainelVetorizado,
    universos: dict[str, pd.DataFrame],
    mascara_excluir: np.ndarray | None = None,
) -> np.ndarray:
    """
    Converte `universos` (dict periodo -> DataFrame do universo elegível,
    indexado pelo ticker) na máscara booleana [T, K] usada pelo motor
    vetorizado. `mascara_excluir` ([T, K], opcional): onde `True`, força a
    exclusão daquele (ticker, período), mesmo que `universos` o incluísse.
    """
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}
    T, K = len(dados.periodos), len(dados.tickers)
    mascara = np.zeros((T, K), dtype=bool)
    for t, periodo in enumerate(dados.periodos):
        if periodo not in universos:
            continue
        idx = [ticker_pos[c] for c in universos[periodo].index if c in ticker_pos]
        mascara[t, idx] = True
    if mascara_excluir is not None:
        mascara &= ~mascara_excluir
    return mascara


LIMIAR_SALTO_SENSIBILIDADE = 3.0


def neutralizar_saltos(dados: DadosPainelVetorizado, limiar: float = LIMIAR_SALTO_SENSIBILIDADE) -> tuple[DadosPainelVetorizado, np.ndarray]:
    """
    Sensibilidade, não padrão (nº172): todo salto de preço de `limiar`× ou mais
    entre dois meses com preço (sem deslistagem e sem fator de continuidade já
    aplicado) passa a ser tratado como mudança de unidade -- fator de
    continuidade P(t-1)/P(t), o valor da posição atravessa o salto sem ganho nem
    perda. Apaga junto movimentos extremos reais e erros de dado: serve para
    medir quanto de um resultado depende desses meses. Devolve os dados novos e
    a máscara `[T-1, K]` das transições neutralizadas.
    """
    preco = dados.preco
    with np.errstate(invalid="ignore", divide="ignore"):
        r = preco[1:] / preco[:-1]
    salto = (np.isfinite(r) & (preco[1:] > 0) & (preco[:-1] > 0) & dados.presente[1:] & dados.presente[:-1]
             & ((r >= limiar) | (r <= 1.0 / limiar)) & (dados.fator_continuidade[1:] == 1.0))
    fc = dados.fator_continuidade.copy()
    fc[1:][salto] = 1.0 / r[salto]
    return dataclasses.replace(dados, fator_continuidade=fc), salto


# ---------------------------------------------------------------------------
# Fim da série de preço (nº180)
# ---------------------------------------------------------------------------


@dataclass
class Saidas:
    """As posições que saem no mês, já valorizadas ao último preço e separadas pelo destino."""

    indices: np.ndarray  # ativos cuja série acabou no mês anterior
    valor: np.ndarray  # unidades × último preço (o do mês anterior), por ativo de `indices`
    migrar: np.ndarray  # bool, por ativo de `indices`: mesmo papel renomeado (a) com sucessor com preço no mês
    vender: np.ndarray  # bool: mesma empresa, outra classe (b) -- ou (a) sem preço do sucessor no mês
    perder: np.ndarray  # bool: deslistagem de verdade (c), ou toda saída na regra antiga


def separar_saidas(dados: DadosPainelVetorizado, holdings: np.ndarray, t: int) -> Saidas:
    """Classifica as posições com unidades num ativo fora da vida de preço no mês `t` (o 1º mês depois do último preço)."""
    idx = np.flatnonzero((holdings > 0) & ~dados.presente[t])
    if len(idx) == 0 or t == 0:
        vazio = np.zeros(len(idx), dtype=bool)
        return Saidas(idx, np.zeros(len(idx)), vazio, vazio.copy(), np.ones(len(idx), dtype=bool))
    valor = holdings[idx] * dados.preco[t - 1, idx]
    if dados.tipo_saida is None:
        falso = np.zeros(len(idx), dtype=bool)
        return Saidas(idx, valor, falso, falso.copy(), np.ones(len(idx), dtype=bool))
    tipo = dados.tipo_saida[idx]
    suc = dados.sucessor[idx]
    com_sucessor = (tipo == deslistagem.RENOMEADO) & (suc >= 0)
    com_sucessor[com_sucessor] &= dados.presente[t, suc[com_sucessor]] & (dados.preco[t, suc[com_sucessor]] > 0)
    vender = ((tipo == deslistagem.RENOMEADO) & ~com_sucessor) | (tipo == deslistagem.OUTRA_CLASSE)
    return Saidas(idx, valor, com_sucessor, vender, ~(com_sucessor | vender))


# ---------------------------------------------------------------------------
# Simulação: nunca vende
# ---------------------------------------------------------------------------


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
    rebalancear: np.ndarray | None = None,
) -> ResultadoSimulacao:
    """
    Roda uma simulação completa (1 sorteio) ao longo de todos os períodos.

    Parâmetros
    ----------
    dados : DadosPainelVetorizado (ver construir_dados_vetorizados).
    mascara_universo : [T, K] bool -- quais ativos podem ser escolhidos em cada período.
    selecionar : função de seleção sobre índices (ver selection.py).
    n, m : nº de ativos por rodada e aporte por rodada (R$).
    seed : semente do sorteio desta simulação (ver monte_carlo.py).
    reinvestir_dividendos : `True` = o provento do período entra no caixa da
        rodada (tratamento `carteira`); `False` = o provento é registrado em
        `dividendos_periodo` e retirado da carteira (tratamento `nenhum`).
    guardar_holdings : guarda a composição completa em cada período (custoso;
        só na simulação ilustrativa, nunca dentro do Monte Carlo).
    remunerar_caixa_cdi : opcional, `[T]` -- taxa de CDI do período; o caixa
        parado carregado do período anterior rende essa taxa (nº39/nº160).
    preco_marcacao : opcional, `[T, K]` -- substitui `dados.preco` só na
        marcação a mercado (decisão nº57).
    rebalancear : opcional, `[T]` bool -- calendário das rodadas (nº149). Fora
        da rodada não há aporte nem seleção: o provento (se reinvestido) e o
        caixa esperam a próxima rodada. `None` = todo período é rodada.
    """
    rng = np.random.default_rng(seed)
    T, K = dados.preco.shape
    holdings = np.zeros(K)
    caixa_ocioso = 0.0  # aporte/provento que não pôde ser aplicado (sem elegível, ou fora da rodada)

    registros = []
    holdings_por_periodo: dict[str, dict[str, float]] = {}
    selecionados_por_periodo: dict[str, list[str]] = {}
    aporte_acumulado = 0.0

    for t, periodo in enumerate(dados.periodos):
        eh_rodada = True if rebalancear is None else bool(rebalancear[t])
        presente_t = dados.presente[t]
        # fim da série (nº180): migra (a), vira caixa ao último preço (b) ou é perda total (c)
        saidas = separar_saidas(dados, holdings, t)
        holdings = holdings * presente_t

        # ajuste de continuidade (1.0 com as séries da Economatica; mantido
        # para dados que precisem dele -- decisão nº50)
        holdings = holdings * dados.fator_continuidade[t]
        if saidas.migrar.any():
            suc = dados.sucessor[saidas.indices[saidas.migrar]]
            np.add.at(holdings, suc, saidas.valor[saidas.migrar] / dados.preco[t, suc])

        # caixa parado do período anterior rende CDI durante este período
        juros_caixa_periodo = 0.0
        if remunerar_caixa_cdi is not None and caixa_ocioso > 0:
            juros_caixa_periodo = caixa_ocioso * float(remunerar_caixa_cdi[t])
            caixa_ocioso += juros_caixa_periodo
        # a venda ao último preço é capital da carteira (não provento): entra no caixa do mês e na rodada
        caixa_ocioso += float(saidas.valor[saidas.vender].sum())

        preco_t = dados.preco[t]
        preco_marca_t = preco_marcacao[t] if preco_marcacao is not None else preco_t
        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t])
        # o provento reinvestido é rendimento da carteira, não aporte: entra no
        # valor antes do aporte (base do índice de quota). Retirado (`nenhum`),
        # fica fora -- o índice mede só o preço (decisão nº168).
        valor_antes_aporte = float(holdings @ preco_marca_t) + caixa_ocioso + (
            dividendos_periodo if reinvestir_dividendos else 0.0)
        aporte_t = m if eh_rodada else 0.0
        caixa_investivel = aporte_t + (dividendos_periodo if reinvestir_dividendos else 0.0) + caixa_ocioso
        aporte_acumulado += aporte_t

        if eh_rodada:
            # sem preço positivo não há compra: o caixa do sorteado sumiria (nº176)
            idx_disponiveis = np.flatnonzero(mascara_universo[t] & (preco_t > 0))
            idx_selecionados = selecionar(idx_disponiveis, n, rng, periodo)
        else:
            idx_selecionados = np.array([], dtype=int)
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
            # sem rodada, ou nenhum ativo elegível: o caixa não desaparece,
            # espera a próxima rodada com ativo elegível.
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
                "aporte_periodo": aporte_t,
                "aporte_acumulado": aporte_acumulado,
                "dividendos_periodo": dividendos_periodo,
                "caixa_ocioso_fim_periodo": caixa_ocioso,
                "juros_caixa_periodo": juros_caixa_periodo,
                "n_selecionados": len(idx_selecionados),
                "n_ativos_carteira": int(np.count_nonzero(holdings)),
                "saida_migrada_periodo": float(saidas.valor[saidas.migrar].sum()),
                "saida_vendida_periodo": float(saidas.valor[saidas.vender].sum()),
                "saida_perdida_periodo": float(saidas.valor[saidas.perder].sum()),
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
# Simulação: rotação (venda ao sair do critério) + imposto de ganho de
# capital -- decisão nº48.
# ---------------------------------------------------------------------------

ALIQUOTA_GANHO_CAPITAL_PADRAO = 0.15
# Ações, operação comum (não day-trade), pessoa física. Simplificações (nº48):
# sem isenção de R$ 20.000/mês em vendas, sem distinção day-trade, corretagem 0.


def _liquidar_imposto_periodo(
    ganho_bruto_periodo: float, prejuizo_acumulado: float, aliquota: float
) -> tuple[float, float, float]:
    """
    Aplica a compensação de prejuízo acumulado (sem limite de tempo, mesma
    regra da Receita Federal para pessoa física em renda variável) e
    calcula o imposto devido sobre o resultado líquido de vendas do
    período. Devolve (imposto_devido, base_tributavel_apos_compensacao,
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
    rebalancear: np.ndarray | None = None,
) -> ResultadoSimulacao:
    """
    Variante de `simular_carteira` que **vende integralmente** qualquer
    posição que deixe de estar no conjunto selecionado da rodada (ex.: saiu
    do top-N de um ranking de valuation) e paga imposto sobre o ganho de
    capital. Só faz sentido com seleção determinística e substituível por
    critério (ranking), nunca com sorteio (decisão nº48).

    Mecânica, por período:
      1. Fim da série de preço primeiro (nº180): mesmo papel renomeado migra
         com o custo-base (não é venda, não é fato gerador); mesma empresa com
         outra classe é vendida ao último preço (realiza ganho/perda, entra no
         imposto do mês); deslistagem de verdade é perda total -- o custo-base
         perdido soma ao prejuízo acumulado (compensável).
      2. Provento do período sobre o que sobreviveu.
      3. Na rodada: o critério define o conjunto-alvo; toda posição fora dele
         é vendida por inteiro -- **exceto se não houve negócio no mês**
         (`dados.preco_negociado`): sem negócio não há preço para vender, e a
         posição fica até a próxima rodada (decisão nº167).
      4. Imposto sobre o resultado líquido das vendas da rodada, depois de
         abater o prejuízo acumulado (`_liquidar_imposto_periodo`).
      5. O caixa (aporte + provento reinvestido + vendas líquidas de imposto
         + caixa parado) é dividido igualmente entre os ativos do alvo.
      Fora da rodada (`rebalancear`): nada é vendido nem comprado; o provento
      (se reinvestido) e o caixa esperam.

    `mascara_saida_neutra` (nº56): venda forçada por descontinuidade de preço
    é feita pelo custo-base (ganho 0). `preco_marcacao` (nº57): marcação de
    posições existentes. `remunerar_caixa_cdi` (nº49): CDI do caixa parado.

    Simplificações (nº48): corretagem 0; alíquota fixa de 15% sem a isenção
    de R$ 20.000/mês; perda por deslistagem tratada como prejuízo comum;
    dividendo não tributado (JCP bruto, nº160). A venda por fim de série (b)
    fora de mês de rodada liquida o imposto no próprio mês e espera a rodada
    em caixa.

    Colunas adicionais em `historico`: `valor_vendido_bruto_periodo`,
    `ganho_liquido_realizado_periodo`, `imposto_pago_periodo`,
    `prejuizo_acumulado_fim_periodo`, `perda_delistagem_periodo`,
    `vendas_bloqueadas_sem_negocio` e as três de fim de série (`saida_*`).
    """
    rng = np.random.default_rng(seed)
    T, K = dados.preco.shape
    holdings = np.zeros(K)
    custo_base = np.zeros(K)  # custo total acumulado ainda não realizado, por ticker
    caixa_ocioso = 0.0
    prejuizo_acumulado = 0.0
    negociado = dados.preco_negociado

    registros = []
    holdings_por_periodo: dict[str, dict[str, float]] = {}
    selecionados_por_periodo: dict[str, list[str]] = {}
    aporte_acumulado = 0.0

    for t, periodo in enumerate(dados.periodos):
        eh_rodada = True if rebalancear is None else bool(rebalancear[t])
        presente_t = dados.presente[t]
        preco_t = dados.preco[t]
        preco_marca_t = preco_marcacao[t] if preco_marcacao is not None else preco_t

        # 1. Fim da série (nº180), antes de qualquer venda da rodada.
        saidas = separar_saidas(dados, holdings, t)
        perdidos = saidas.indices[saidas.perder]
        perda_delistagem = float(custo_base[perdidos].sum())
        if perda_delistagem > 0:
            prejuizo_acumulado += perda_delistagem
        vendidos = saidas.indices[saidas.vender]
        ganho_saidas = float(saidas.valor[saidas.vender].sum() - custo_base[vendidos].sum())
        valor_saidas_vendidas = float(saidas.valor[saidas.vender].sum())
        migrados = saidas.indices[saidas.migrar]
        custo_migrado = custo_base[migrados].copy()
        holdings[saidas.indices] = 0.0
        custo_base[saidas.indices] = 0.0

        holdings = holdings * dados.fator_continuidade[t]
        if len(migrados):
            # migração não é venda: as unidades e o custo-base passam para o sucessor
            suc = dados.sucessor[migrados]
            np.add.at(holdings, suc, saidas.valor[saidas.migrar] / preco_t[suc])
            np.add.at(custo_base, suc, custo_migrado)

        juros_caixa_periodo = 0.0
        if remunerar_caixa_cdi is not None and caixa_ocioso > 0:
            juros_caixa_periodo = caixa_ocioso * float(remunerar_caixa_cdi[t])
            caixa_ocioso += juros_caixa_periodo

        # 2. Provento sobre o que sobreviveu à deslistagem.
        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t])
        # provento reinvestido conta como rendimento no índice de quota (nº168); a venda por fim de série
        # entra pelo valor ao último preço, como as posições vendidas na rodada entram marcadas a mercado
        valor_antes_aporte = float(holdings @ preco_marca_t) + caixa_ocioso + valor_saidas_vendidas + (
            dividendos_periodo if reinvestir_dividendos else 0.0)

        ganho_bruto_periodo = ganho_saidas
        valor_vendido_bruto = valor_saidas_vendidas
        imposto_periodo = 0.0
        ganho_liquido_tributado = 0.0
        bloqueadas = 0
        aporte_t = m if eh_rodada else 0.0
        aporte_acumulado += aporte_t

        if eh_rodada:
            # 3. Conjunto-alvo e vendas de quem saiu dele (sem preço positivo não há compra -- nº176).
            idx_disponiveis = np.flatnonzero(mascara_universo[t] & (dados.preco[t] > 0))
            idx_alvo = selecionar(idx_disponiveis, n, rng, periodo)
            alvo_set = set(int(i) for i in idx_alvo)

            atualmente_com_posicao = np.flatnonzero(holdings > 0)
            vender_idx = [int(i) for i in atualmente_com_posicao if int(i) not in alvo_set]
            if negociado is not None:
                bloqueadas = sum(1 for i in vender_idx if not negociado[t, i])
                vender_idx = [i for i in vender_idx if negociado[t, i]]

            for i in vender_idx:
                saida_neutra = mascara_saida_neutra is not None and bool(mascara_saida_neutra[t, i])
                if saida_neutra:
                    valor_venda = float(custo_base[i])
                else:
                    valor_venda = float(holdings[i] * preco_t[i])
                ganho_bruto_periodo += valor_venda - float(custo_base[i])
                valor_vendido_bruto += valor_venda
                holdings[i] = 0.0
                custo_base[i] = 0.0

            # 4. Imposto sobre o resultado líquido das vendas da rodada.
            imposto_periodo, ganho_liquido_tributado, prejuizo_acumulado = _liquidar_imposto_periodo(
                ganho_bruto_periodo, prejuizo_acumulado, aliquota_ganho_capital
            )
            proceeds_liquidos = valor_vendido_bruto - imposto_periodo

            # 5. Reinveste no conjunto-alvo inteiro (mantidos + novos).
            caixa_investivel = (
                aporte_t
                + (dividendos_periodo if reinvestir_dividendos else 0.0)
                + proceeds_liquidos
                + caixa_ocioso
            )
            caixa_ocioso = 0.0
            if len(idx_alvo) > 0:
                valor_por_ativo = caixa_investivel / len(idx_alvo)
                for i in (int(x) for x in idx_alvo):
                    preco_compra = preco_t[i]
                    if preco_compra > 0:
                        holdings[i] += valor_por_ativo / preco_compra
                        custo_base[i] += valor_por_ativo
                    else:
                        caixa_ocioso += valor_por_ativo
            else:
                caixa_ocioso = caixa_investivel
        else:
            idx_alvo = np.array([], dtype=int)
            if valor_vendido_bruto > 0:
                # venda por fim de série fora da rodada: imposto no mês, o líquido espera a rodada em caixa
                imposto_periodo, ganho_liquido_tributado, prejuizo_acumulado = _liquidar_imposto_periodo(
                    ganho_bruto_periodo, prejuizo_acumulado, aliquota_ganho_capital
                )
            caixa_ocioso = (dividendos_periodo if reinvestir_dividendos else 0.0) + caixa_ocioso + (
                valor_vendido_bruto - imposto_periodo)

        selecionados_por_periodo[periodo] = [dados.tickers[i] for i in idx_alvo]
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
                "aporte_periodo": aporte_t,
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
                "vendas_bloqueadas_sem_negocio": bloqueadas,
                "saida_migrada_periodo": float(saidas.valor[saidas.migrar].sum()),
                "saida_vendida_periodo": valor_saidas_vendidas,
                "saida_perdida_periodo": float(saidas.valor[saidas.perder].sum()),
            }
        )

    historico = pd.DataFrame(registros).set_index("periodo")
    return ResultadoSimulacao(
        periodos=dados.periodos,
        historico=historico,
        holdings_por_periodo=holdings_por_periodo,
        selecionados_por_periodo=selecionados_por_periodo,
    )
