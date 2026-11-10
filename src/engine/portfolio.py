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
    do estudo (`carteira`, a decisão de design nº3 original) -- nº160. JCP
    entra líquido do IR retido na fonte nos três (nº188).
  - Custo: sem custo no cenário `bruto`; no `corretagem`, cada compra e cada
    venda de um ticker na rodada paga a corretagem histórica de
    `custos.Corretagem` (nº189/nº190). Imposto (rotativo) e corretagem são
    custo do mês em que são pagos: saem do valor antes do aporte, base do
    índice de quota (nº187).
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
No rotativo, a regra de venda é um parâmetro (`RegraVenda`, nº220): o padrão
é a do F (vende o que sai do top N); o G mantém a posição enquanto ela está
no top 2N e só a vende depois de 12 meses da 1ª compra. A terceira,
`simular_carteira_tese` (Estudo H, nº224), é o motor de tese: o decisor
(`tese.py`) diz o que vender e o que comprar, a compra pode deixar caixa (o
peso máximo de 1/N e a fração investida), e o imposto e a corretagem são os do
rotativo.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from . import custos, data_io, deslistagem, units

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

# IR retido na fonte sobre JCP, pela data-com do evento (nº188): 15% até 2025-12-31; 17,5% a partir de
# 2026-01-01 (LC 224/2025). Os outros proventos em dinheiro não têm retenção.
ALIQUOTAS_IR_JCP = (("2025-12-31", 0.15), ("9999-12-31", 0.175))


def aliquota_ir_jcp(datas_com) -> np.ndarray:
    """Alíquota do IR na fonte do JCP pela data-com (`DATA_EX_1`, nº100)."""
    d = pd.to_datetime(pd.Series(datas_com)).dt.strftime("%Y-%m-%d").to_numpy()
    aliq = np.full(len(d), ALIQUOTAS_IR_JCP[-1][1])
    for ate, a in reversed(ALIQUOTAS_IR_JCP):
        aliq = np.where(d <= ate, a, aliq)
    return aliq


def retencao_provento(tipos, datas_com) -> np.ndarray:
    """Fração do provento retida na fonte: a alíquota do JCP para JCP, 0 para o resto (nº188)."""
    tipos = np.asarray(tipos)
    return np.where(tipos == "JCP", aliquota_ir_jcp(datas_com), 0.0)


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
    # nº272 (o P): a deslistagem de verdade (c) vende ao último preço, como a (b), em vez de perda total
    vender_deslistado: bool = False
    # nº280 (robustez posterior P_MIG): a troca documentada de cada papel de origem — índice do ativo -> ((destino,
    # unidades do destino por unidade da origem), ...), dinheiro por unidade da origem. None = sem troca (o padrão)
    troca: dict | None = None
    # nº298, achado 3: R$ por unidade da série, por ativo, pagos só à saída por perda total -- o resgate de fator 1
    # (capital) e o provento com data-ex depois do último preço (segue o tratamento do provento). None = zero
    resgate_capital: np.ndarray | None = None
    resgate_provento: np.ndarray | None = None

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
    # motor rotativo, com guardar_holdings (nº220): cada venda {periodo, ticker, valor, compra (mês da 1ª compra), motivo
    # ("regra" | "fim_de_serie" | "perda_total")} e, no fim, o mês da 1ª compra de cada posição ainda aberta
    vendas: list = field(default_factory=list)
    compra_das_abertas: dict = field(default_factory=dict)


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
    # R$/ação na base de ações do fim do mês da data-ex (o provento da data-com levado pelos eventos estruturais do mês
    # posteriores a ela, nº298), somado no mês da data-ex; JCP líquido do IR (nº188)
    provento_ex: np.ndarray
    provento_com: np.ndarray  # bruto (sem descontar IR), na base do fim do mês da data-com e somado nele (sinal: DY de 12 meses)
    primeiro_mes: np.ndarray
    ultimo_mes: np.ndarray
    evento_economico: np.ndarray | None = None  # bool [T, K]: evento estrutural econômico (TIPOS_EVENTO_ECONOMICO) com data-ex no mês
    evento_dinheiro: np.ndarray | None = None  # bool [T, K]: provento em dinheiro com data-ex no mês
    saidas: pd.DataFrame | None = None  # `deslistagem.classificar_saidas` dos tickers do mercado (nº180)
    # produto dos FATOR_AJUSTE do mês (1,0 sem evento; NaN se algum evento do mês não tem fator), para a guarda
    # de ajuste inconsistente (nº172): o do AJUSTE_GENERICO e o dos proventos em dinheiro
    fator_generico: np.ndarray | None = None
    fator_dinheiro: np.ndarray | None = None
    # nº188: o provento por data-ex antes do IR (conferência contra a série AJUSTADO) e, por mês da data-ex, o
    # produto dos c = 1 − alíquota × (1 − fator) dos JCP, a correção da série AJUSTADO (que reinveste o bruto)
    provento_ex_bruto: np.ndarray | None = None
    fator_ir_jcp: np.ndarray | None = None
    auditoria_proventos: dict = field(default_factory=dict)
    # nº298, achado 3 (`resgates_no_fim_da_serie`): R$ por ação na base do último mês com preço, por ticker -- o resgate
    # de fator 1 e o provento depois do último preço, pagos só à saída por perda total. None = zero
    resgate_capital: np.ndarray | None = None
    resgate_provento: np.ndarray | None = None

    def serie(self, coluna: str) -> np.ndarray:
        return {data_io.PRECO_BRUTO: self.bruto, data_io.PRECO_EX_DIVIDENDO: self.ex_dividendo,
                data_io.PRECO_AJUSTADO: self.ajustado}[coluna]


def calendario_pregoes() -> pd.DatetimeIndex:
    """Os pregões da B3: os dias com fechamento do Ibovespa (o calendário da nº239 e de `valor_justo.ultimo_pregao_por_mes`)."""
    return pd.DatetimeIndex(data_io.load_ibovespa_diario().dropna().index).normalize().unique().sort_values()


def data_ex(data_com, pregoes: pd.DatetimeIndex | None = None) -> pd.Series:
    """
    A data-ex de cada `DATA_EX_1` (a data-com, o último dia com direito, nº100): o 1º pregão da B3 depois dela
    (nº298, achado 7: o 31/12 e os feriados não são pregão, e o provento com data-com no último pregão do ano tem
    data-ex em janeiro). Fora do calendário (antes do 1º ou depois do último pregão), o dia útil seguinte (seg–sex).
    `pregoes`: o calendário (`calendario_pregoes`); None = lê o da base.
    """
    d = pd.to_datetime(pd.Series(data_com)).dt.normalize()
    dias = (calendario_pregoes() if pregoes is None else pd.DatetimeIndex(pregoes)).to_numpy(dtype="datetime64[ns]")
    v = d.to_numpy(dtype="datetime64[ns]")
    pos = np.searchsorted(dias, v, side="right")
    dentro = ~np.isnat(v) & (pos < len(dias)) & (v >= dias[0]) if len(dias) else np.zeros(len(v), dtype=bool)
    seguinte = (d + pd.offsets.BDay(1)).to_numpy(dtype="datetime64[ns]")
    return pd.Series(np.where(dentro, dias[np.clip(pos, 0, max(len(dias) - 1, 0))], seguinte), index=d.index)


def mes_da_data_ex(data_com, pregoes: pd.DatetimeIndex | None = None) -> pd.Series:
    """O mês ("AAAA-MM") da data-ex (`data_ex`): o do 1º pregão depois da data-com."""
    return data_ex(data_com, pregoes).dt.strftime("%Y-%m")


def fator_eventos_depois_da_data_com(prov: pd.DataFrame, estruturais: pd.DataFrame, coluna_mes: str,
                                     mes_razao: np.ndarray | None = None) -> np.ndarray:
    """
    Por provento de `prov` (com `TICKER`, `DATA_EX_1` = data-com e `coluna_mes`, o mês em que ele é somado): o fator que
    leva a razão EX/BRUTO que o converte à razão do dia da data-com (nº298, achado 1) — o provento é por ação da
    data-com, e o valor certo na base da série é provento × razão do dia da data-com.
    - Com a razão do próprio mês: o produto dos `FATOR_AJUSTE` dos eventos estruturais do mesmo ticker com data-ex
      (`DATA_EX`) no mesmo mês (`MES_EX`) e depois da data-com; a razão do fim do mês já está na base posterior a eles.
    - Com a razão carregada de um mês anterior m' (`mes_razao`, por provento: o mês sem negócio leva a do último mês com
      negócio): o inverso do produto dos eventos com data-ex depois do fim de m' e até a data-com — a razão de m' já leva
      todo evento posterior a ele, e os de até a data-com já tinham mudado a base de ações do provento (nº298, A2r-02).
    1,0 sem evento.
    """
    fator = np.ones(len(prov))
    if len(prov) == 0 or len(estruturais) == 0:
        return fator
    carregada = (np.zeros(len(prov), dtype=bool) if mes_razao is None
                 else np.asarray(mes_razao, dtype=object) != prov[coluna_mes].to_numpy(dtype=object))
    if carregada.any():
        q = pd.DataFrame({"TICKER": prov["TICKER"].to_numpy()[carregada], "MES_RAZAO": np.asarray(mes_razao, dtype=object)[carregada],
                          "COM": pd.to_datetime(prov["DATA_EX_1"]).dt.normalize().to_numpy()[carregada],
                          "_POS": np.flatnonzero(carregada)})
        jq = q.merge(estruturais[["TICKER", "MES_EX", "DATA_EX", "FATOR_AJUSTE"]], on="TICKER", how="inner")
        jq = jq[(jq["MES_EX"].to_numpy(dtype=object) > jq["MES_RAZAO"].to_numpy(dtype=object))
                & (pd.to_datetime(jq["DATA_EX"]).to_numpy() <= jq["COM"].to_numpy())]
        if len(jq):
            soma = pd.Series(-np.log(jq["FATOR_AJUSTE"].to_numpy(dtype=float))).groupby(jq["_POS"].to_numpy()).sum()
            fator[soma.index.to_numpy()] = np.exp(soma.to_numpy())
        prov = prov[~carregada]
        base = np.flatnonzero(~carregada)
    else:
        base = np.arange(len(prov))
    if len(prov) == 0:
        return fator
    p = pd.DataFrame({"TICKER": prov["TICKER"].to_numpy(), "MES_EX": prov[coluna_mes].to_numpy(),
                      "COM": pd.to_datetime(prov["DATA_EX_1"]).dt.normalize().to_numpy(), "_POS": np.arange(len(prov))})
    e = estruturais[["TICKER", "MES_EX", "DATA_EX", "FATOR_AJUSTE"]]
    j = p.merge(e, on=["TICKER", "MES_EX"], how="inner")
    j = j[pd.to_datetime(j["DATA_EX"]).to_numpy() > j["COM"].to_numpy()]
    if len(j):
        log = np.log(j["FATOR_AJUSTE"].to_numpy(dtype=float))
        soma = pd.Series(log).groupby(j["_POS"].to_numpy()).sum()
        fator[base[soma.index.to_numpy()]] = np.exp(soma.to_numpy())
    return fator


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
    pregoes = calendario_pregoes()
    prov = todos_eventos[todos_eventos["TIPO_EVENTO"].isin(TIPOS_PROVENTO_EM_DINHEIRO)
                         & todos_eventos["VALOR_RS_POR_ACAO"].notna()].copy()
    prov["MES"] = mes_da_data_ex(prov["DATA_EX_1"], pregoes)
    # unit: o texto traz o provento por ação; a unit recebe k vezes (nº176)
    k = units.acoes_por_ticker(prov["TICKER"])
    prov["VALOR_RS_POR_ACAO"] = prov["VALOR_RS_POR_ACAO"].to_numpy(dtype=float) * np.where(np.isfinite(k), k, 1.0)
    estruturais = todos_eventos[todos_eventos["TIPO_EVENTO"].isin(TIPOS_EVENTO_ECONOMICO + ("AJUSTE_GENERICO",))].copy()
    estruturais["DATA_EX"] = data_ex(estruturais["DATA_EX_1"], pregoes)
    estruturais["MES_EX"] = estruturais["DATA_EX"].dt.strftime("%Y-%m")
    chaves_estruturais = set(zip(estruturais["TICKER"], estruturais["MES_EX"]))
    estrutural_no_mes = np.array([(t, m) in chaves_estruturais for t, m in zip(prov["TICKER"], prov["MES"])], dtype=bool)
    bruto_df = pd.DataFrame(bruto_todo, index=meses_todos, columns=tickers)
    # unit sem k (BBTG11): o texto é por ação e a unit é um pacote de tamanho desconhecido -- vale o implícito no fator,
    # o que a série AJUSTADO usa (nº298, A2-02)
    prov["VALOR_CREDITADO"], auditoria_proventos = valor_provento_conferido(prov, bruto_df, estrutural_no_mes,
                                                                            forcar_fator=~np.isfinite(k))
    # nº188: o caixa recebe o JCP líquido do IR na fonte; o sinal (DY) continua com o provento bruto
    prov["RETENCAO"] = retencao_provento(prov["TIPO_EVENTO"], prov["DATA_EX_1"])
    prov["VALOR_LIQUIDO"] = prov["VALOR_CREDITADO"] * (1.0 - prov["RETENCAO"])
    fator_ir_jcp, auditoria_jcp = fator_ir_jcp_ajustado(prov, bruto_df, meses, tickers)
    auditoria_proventos.update(auditoria_jcp)
    # nº298, achado 1: o provento é por ação da data-com; a razão EX/BRUTO do fim do mês em que ele é somado já está na
    # base posterior aos eventos estruturais do mês com data-ex depois da data-com dele -- o valor somado leva o fator
    # desses eventos (provento × razão do fim do mês × fator = provento × razão do dia da data-com)
    estruturais_validos = estruturais[estruturais["FATOR_AJUSTE"] > 0]
    prov["MES_COM"] = pd.to_datetime(prov["DATA_EX_1"]).dt.strftime("%Y-%m")
    # o mês da razão que converte cada provento: o próprio, ou o último com negócio antes dele (a razão carregada)
    ex_todo = _pivot(cot, data_io.PRECO_EX_DIVIDENDO, meses_todos, tickers)
    valido = np.isfinite(bruto_todo) & (bruto_todo > 0) & np.isfinite(ex_todo) & (ex_todo > 0)
    idx_valido = pd.DataFrame(np.where(valido, np.arange(len(meses_todos))[:, None], np.nan)).ffill().to_numpy()
    pos_m, pos_t = {m: i for i, m in enumerate(meses_todos)}, {t: k for k, t in enumerate(tickers)}

    def mes_da_razao(coluna):
        saida = []
        for m, tk in zip(prov[coluna], prov["TICKER"]):
            i, k = pos_m.get(m), pos_t[tk]
            v = idx_valido[i, k] if i is not None else np.nan
            saida.append(meses_todos[int(v)] if np.isfinite(v) else m)
        return np.array(saida, dtype=object)

    f_ex = fator_eventos_depois_da_data_com(prov, estruturais_validos, "MES", mes_da_razao("MES"))
    f_com = fator_eventos_depois_da_data_com(prov, estruturais_validos, "MES_COM", mes_da_razao("MES_COM"))
    auditoria_proventos["convertidos_por_evento_depois_da_data_com"] = int(np.sum(f_ex != 1.0))
    prov["_LIQ_EX"] = prov["VALOR_LIQUIDO"] * f_ex
    prov["_CRED_EX"] = prov["VALOR_CREDITADO"] * f_ex
    prov["_CRED_COM"] = prov["VALOR_CREDITADO"] * f_com
    provento_ex = np.nan_to_num(_pivot(prov, "_LIQ_EX", meses, tickers, aggfunc="sum"), nan=0.0)
    provento_ex_bruto = np.nan_to_num(_pivot(prov, "_CRED_EX", meses, tickers, aggfunc="sum"), nan=0.0)
    provento_com = np.nan_to_num(_pivot(prov.assign(MES=prov["MES_COM"]), "_CRED_COM", meses, tickers, aggfunc="sum"),
                                 nan=0.0)
    resgate_capital, resgate_provento = resgates_no_fim_da_serie(prov, meses_todos, tickers, bruto_todo, ultimo)
    eventos = todos_eventos.copy()
    eventos["MES"] = mes_da_data_ex(eventos["DATA_EX_1"], pregoes)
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
        provento_ex_bruto=provento_ex_bruto,
        fator_ir_jcp=fator_ir_jcp,
        saidas=saidas,
        auditoria_proventos=auditoria_proventos,
        resgate_capital=resgate_capital,
        resgate_provento=resgate_provento,
    )


TIPOS_RESGATE = ("AMORTIZACAO", "RESTITUICAO")
MESES_RESGATE_DEPOIS_DO_ULTIMO_PRECO = 3
LIMITE_RESGATE_SOBRE_PRECO = 1.05


def resgates_no_fim_da_serie(prov: pd.DataFrame, meses: list[str], tickers: list[str], bruto: np.ndarray,
                             ultimo: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    nº298, achado 3: o dinheiro que a base registra no fim da série de um papel e que o crédito normal não paga, em R$ por
    ação (k ações por unit) na base do último mês com preço u (`ultimo`, índice em `meses`), por ticker:

    - capital: a amortização ou restituição de fator 1 (o resgate do fechamento de capital ou da OPA) com data-ex de u a
      u + 3 meses e valor plausível (até `LIMITE_RESGATE_SOBRE_PRECO` × o preço bruto de u) -- dentro da vida o portão da
      nº168 a zera (fator 1, implícito 0) e depois do último preço ela não é creditada;
    - provento: os outros proventos em dinheiro (líquidos do IR do JCP) com data-ex de u + 1 a u + 3 meses, que caem
      depois do último preço.

    O motor credita esses valores só às posições que saem como perda total (`separar_saidas`): na saída ao último preço,
    o preço com direito já paga o resgate e o provento, e somá-los contaria duas vezes. Zero para quem não sai. No
    histórico, `saida_resgate_periodo` é o total recebido; a parte de provento também entra em `dividendos_periodo` (o
    caixa a recebe uma vez só).
    """
    K = len(tickers)
    capital, provento = np.zeros(K), np.zeros(K)
    if len(prov) == 0:
        return capital, provento
    pos_t = {t: k for k, t in enumerate(tickers)}
    pos_m = {m: i for i, m in enumerate(meses)}
    kk = prov["TICKER"].map(pos_t).to_numpy()
    mm = prov["MES"].map(pos_m).to_numpy(dtype=float)
    u = ultimo[kk].astype(float)
    sai = (u >= 0) & (u + 1 < len(meses)) & np.isfinite(mm)
    desde = mm - u
    p_u = bruto[np.clip(u, 0, None).astype(int), kk]
    fator = prov["FATOR_AJUSTE"].to_numpy(dtype=float)
    texto = prov["VALOR_RS_POR_ACAO"].to_numpy(dtype=float)
    creditado = prov["VALOR_CREDITADO"].to_numpy(dtype=float)
    eh_resgate = (prov["TIPO_EVENTO"].isin(TIPOS_RESGATE).to_numpy() & (fator == 1.0) & sai
                  & (desde >= 0) & (desde <= MESES_RESGATE_DEPOIS_DO_ULTIMO_PRECO)
                  & ((desde > 0) | (creditado == 0.0))
                  & np.isfinite(p_u) & (p_u > 0) & (texto > 0) & (texto <= LIMITE_RESGATE_SOBRE_PRECO * p_u))
    tipo_resgate_fator_1 = prov["TIPO_EVENTO"].isin(TIPOS_RESGATE).to_numpy() & (fator == 1.0)
    liquido = prov["VALOR_LIQUIDO"].to_numpy(dtype=float)
    eh_provento = (~tipo_resgate_fator_1 & sai & (desde >= 1) & (desde <= MESES_RESGATE_DEPOIS_DO_ULTIMO_PRECO)
                   & np.isfinite(p_u) & (p_u > 0) & np.isfinite(liquido) & (liquido <= LIMITE_RESGATE_SOBRE_PRECO * p_u))
    np.add.at(capital, kk[eh_resgate], texto[eh_resgate])
    ok = eh_provento
    np.add.at(provento, kk[ok], liquido[ok])
    return capital, provento


def fator_ir_jcp_ajustado(prov: pd.DataFrame, bruto: pd.DataFrame, meses: list[str], tickers: list[str]) -> tuple[np.ndarray, dict]:
    """
    `[T, K]` (1,0 por padrão): a correção da série AJUSTADO, que reinveste o
    JCP bruto ao preço ex (o salto da série é 1/fator em 92% dos JCP isolados,
    nº188). Por JCP com data-ex no mês, c = 1 − alíquota × (1 − fator): o
    acionista recebe só a parte líquida do provento e a reinveste ao mesmo
    preço ex. Sem `FATOR_AJUSTE` válido, 1 − fator ≈ valor creditado ÷ preço
    bruto do mês anterior (a aproximação medida na nº188); sem fator nem preço,
    sem correção. `prov`: os proventos em dinheiro com `MES` (data-ex),
    `VALOR_CREDITADO` e `RETENCAO`.
    """
    j = prov[prov["RETENCAO"] > 0]
    fator = j["FATOR_AJUSTE"].to_numpy(dtype=float)
    valido = np.isfinite(fator) & (fator > 0) & (fator <= 1.0)
    mes_anterior = (pd.PeriodIndex(j["MES"], freq="M") - 1).astype(str)
    p_ant = bruto.stack().reindex(pd.MultiIndex.from_arrays([mes_anterior, j["TICKER"].to_numpy()])).to_numpy(dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        rendimento = np.where(valido, 1.0 - fator, j["VALOR_CREDITADO"].to_numpy(dtype=float) / p_ant)
    aproximado = ~valido & np.isfinite(rendimento) & (rendimento >= 0)
    sem_correcao = ~valido & ~aproximado
    rendimento = np.where(sem_correcao, 0.0, rendimento)
    c = pd.DataFrame({"MES": j["MES"].to_numpy(), "TICKER": j["TICKER"].to_numpy(),
                      "_LOG": np.log(1.0 - j["RETENCAO"].to_numpy() * rendimento)})
    soma = np.nan_to_num(_pivot(c, "_LOG", meses, tickers, aggfunc="sum"), nan=0.0)
    auditoria = {"jcp_eventos": int(len(j)), "jcp_fator_aproximado_pelo_preco": int(aproximado.sum()),
                 "jcp_sem_correcao_na_serie_ajustada": int(sem_correcao.sum())}
    return np.exp(soma), auditoria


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
                             estrutural_no_mes: np.ndarray | None = None,
                             forcar_fator: np.ndarray | None = None) -> tuple[pd.Series, dict]:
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
    texto (nº176). `forcar_fator` (bool por provento): vale o implícito sempre que conferível, sem os limiares -- a
    unit sem k conhecido (BBTG11), cujo texto é por ação de um pacote de tamanho desconhecido (nº298, A2-02).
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
    forcado = np.zeros(len(prov), dtype=bool) if forcar_fator is None else (np.asarray(forcar_fator, dtype=bool) & conferivel)
    usado = np.where(discorda | forcado, y_fator * p, valor)
    auditoria = {
        "eventos_em_dinheiro": int(len(prov)),
        "conferiveis_pelo_fator": int(conferivel.sum()),
        "trocados_pelo_valor_do_fator": int(discorda.sum()),
        "texto_acima_de_2x_o_fator": int((discorda & (razao > LIMIAR_RAZAO_PROVENTO_FATOR)).sum()),
        "texto_abaixo_de_metade_do_fator": int((discorda & (razao < 1.0 / LIMIAR_RAZAO_PROVENTO_FATOR)).sum()),
        "nao_conferidos_por_evento_estrutural": int(0 if estrutural_no_mes is None else np.sum(estrutural_no_mes)),
        "unit_sem_k_pelo_fator": int(np.sum(forcado & ~discorda)),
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
                                regra_deslistagem: str = deslistagem.SUCESSAO,
                                eventos: pd.DataFrame | None = None) -> DadosPainelVetorizado:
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
      muda de razão contra o bruto sem evento (`fator_ajuste_inconsistente`)
      e, no `acao`, nos meses de data-ex de JCP, em que a série reinveste o
      JCP bruto e a posição recebe só o líquido (`fator_ir_jcp`, nº188; fora
      das transições já reescritas pela guarda, cujo alvo usa o líquido);
    - troca (nº280): só com `eventos` (a tabela de `deslistagem.carregar_eventos`), a troca documentada de cada papel
      de origem em unidades da série (`trocas_documentadas`); None sem eles.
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
    if regra_deslistagem in (deslistagem.SUCESSAO, deslistagem.SUCESSAO_ULTIMO_PRECO) and mercado.saidas is not None:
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

    fator = fator_ajuste_inconsistente(mercado, bruto_serie, inclui_proventos=(tratamento_dividendo == "acao"))
    if tratamento_dividendo == "acao" and mercado.fator_ir_jcp is not None:
        fator = np.where(fator == 1.0, mercado.fator_ir_jcp, fator)

    # nº298, achado 3: o resgate e o provento depois do último preço, na unidade da série (razão série/bruto do último
    # mês com preço); no `acao` o provento não tem como ser reinvestido na ação que saiu e entra como capital
    resgate_capital = resgate_provento = None
    if mercado.resgate_capital is not None:
        with np.errstate(invalid="ignore", divide="ignore"):
            razao_serie = _carregar_ultimo(np.where((mercado.bruto > 0) & (bruto_serie > 0), bruto_serie / mercado.bruto, np.nan))
        u = np.clip(np.minimum(mercado.ultimo_mes, T_total - 1), 0, None)
        conv = np.nan_to_num(razao_serie[u, np.arange(K)], nan=0.0)
        resgate_capital = mercado.resgate_capital * conv
        resgate_provento = mercado.resgate_provento * conv
        if tratamento_dividendo == "acao":
            resgate_capital, resgate_provento = resgate_capital + resgate_provento, np.zeros(K)

    return DadosPainelVetorizado(
        periodos=list(mercado.meses[t0:]),
        tickers=list(mercado.tickers),
        presente=presente[t0:],
        preco=preco[t0:],
        dividendo_por_acao=dividendo[t0:],
        fator_continuidade=fator[t0:],
        preco_negociado=negociado[t0:],
        preco_inclui_proventos=(tratamento_dividendo == "acao"),
        serie_preco=serie,
        tipo_saida=tipo_saida,
        sucessor=sucessor,
        vender_deslistado=regra_deslistagem == deslistagem.SUCESSAO_ULTIMO_PRECO,
        troca=None if eventos is None or tipo_saida is None else trocas_documentadas(mercado, serie, eventos),
        resgate_capital=resgate_capital,
        resgate_provento=resgate_provento,
    )


def trocas_documentadas(mercado: Mercado, serie: str, eventos: pd.DataFrame) -> dict:
    """
    nº280: a razão documentada (ações do destino e R$ por ação de origem, na data do evento) em unidades da série de
    preço `serie`. Com f = série ÷ preço bruto no mês (o do último mês com preço até ele), u o último mês com preço da
    origem e t = u + 1 o mês em que ela sai: unidades do destino por unidade da origem = ações × f_origem(u) ÷
    f_destino(t); dinheiro por unidade = R$ por ação × f_origem(u). A troca só existe se a origem sai dentro da grade e
    todo destino está no mercado com f em t; senão a origem sai como sem a tabela.
    """
    pos = {tk: k for k, tk in enumerate(mercado.tickers)}
    S = mercado.serie(serie)
    with np.errstate(invalid="ignore", divide="ignore"):
        f = _carregar_ultimo(np.where((mercado.bruto > 0) & (S > 0), S / mercado.bruto, np.nan))
    troca = {}
    for ev in eventos.itertuples():
        k = pos.get(ev.origem)
        if k is None or mercado.ultimo_mes[k] < 0 or mercado.ultimo_mes[k] + 1 >= len(mercado.meses):
            continue
        u = int(mercado.ultimo_mes[k])
        destinos = []
        for destino, acoes in ((ev.destino_1, ev.acoes_destino_1), (ev.destino_2, ev.acoes_destino_2)):
            if not isinstance(destino, str) or not destino:
                continue
            d = pos.get(destino)
            if d is None or not np.isfinite(f[u + 1, d]) or not np.isfinite(f[u, k]):
                destinos = None
                break
            destinos.append((d, float(acoes) * f[u, k] / f[u + 1, d]))
        if destinos:
            troca[k] = (tuple(destinos), float(ev.dinheiro_por_acao) * f[u, k])
    return troca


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
    # nº280: troca documentada (b ou c da tabela, todo destino com preço no mês) e as unidades de cada posição que sai;
    # None sem a tabela (o padrão)
    trocar: np.ndarray | None = None
    unidades: np.ndarray | None = None
    # nº298, achado 3: o que as posições que saem como perda total recebem em R$ (o resgate de fator 1 e o provento
    # depois do último preço que a base registra), por ativo de `indices`; zero nas outras saídas
    resgate_capital: np.ndarray | None = None
    resgate_provento: np.ndarray | None = None

    def resgate_do(self, i: int) -> float:
        """O resgate (capital + provento) recebido pela posição no ativo `i` que sai no mês; 0 sem resgate."""
        if self.resgate_capital is None:
            return 0.0
        j = np.flatnonzero(self.indices == i)
        return float(self.resgate_capital[j].sum() + self.resgate_provento[j].sum())

    @property
    def total_resgate_capital(self) -> float:
        return 0.0 if self.resgate_capital is None else float(self.resgate_capital.sum())

    @property
    def total_resgate_provento(self) -> float:
        return 0.0 if self.resgate_provento is None else float(self.resgate_provento.sum())


def separar_saidas(dados: DadosPainelVetorizado, holdings: np.ndarray, t: int) -> Saidas:
    """
    Classifica as posições com unidades num ativo fora da vida de preço no mês `t` (o 1º mês depois do último preço). A
    perda total recebe o resgate e o provento depois do último preço que a base registra (nº298, achado 3).
    """
    s = _classificar_saidas(dados, holdings, t)
    if dados.resgate_capital is not None and len(s.indices):
        u = holdings[s.indices]
        s.resgate_capital = np.where(s.perder, u * dados.resgate_capital[s.indices], 0.0)
        s.resgate_provento = np.where(s.perder, u * dados.resgate_provento[s.indices], 0.0)
    return s


def _classificar_saidas(dados: DadosPainelVetorizado, holdings: np.ndarray, t: int) -> Saidas:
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
    if dados.vender_deslistado:  # nº272: a (c) vende ao último preço, como a (b)
        vender = vender | (tipo == deslistagem.DESLISTADO)
    if dados.troca is None:
        return Saidas(idx, valor, com_sucessor, vender, ~(com_sucessor | vender))
    # nº280: a troca documentada passa na frente da venda ao último preço e da perda total
    trocar = np.array([int(k) in dados.troca and tipo[j] in (deslistagem.OUTRA_CLASSE, deslistagem.DESLISTADO)
                       and all(dados.presente[t, d] and dados.preco[t, d] > 0 for d, _ in dados.troca[int(k)][0])
                       for j, k in enumerate(idx)], dtype=bool)
    vender = vender & ~trocar
    return Saidas(idx, valor, com_sucessor, vender, ~(com_sucessor | vender | trocar), trocar, holdings[idx].copy())


def trocas_do_mes(dados: DadosPainelVetorizado, saidas: Saidas) -> list[tuple[int, list[tuple[int, float]], float]]:
    """nº280: (origem, [(destino, unidades recebidas)], dinheiro recebido) de cada troca documentada do mês."""
    if saidas.trocar is None or not saidas.trocar.any():
        return []
    trocas = []
    for j in np.flatnonzero(saidas.trocar):
        k = int(saidas.indices[j])
        destinos, dinheiro = dados.troca[k]
        u = float(saidas.unidades[j])
        trocas.append((k, [(d, u * x) for d, x in destinos], u * dinheiro))
    return trocas


def _valor_trocado(saidas: Saidas) -> float:
    """O valor ao último preço das posições trocadas no mês (nº280; o histórico só tem a coluna com a tabela)."""
    return float(saidas.valor[saidas.trocar].sum()) if saidas.trocar is not None else 0.0


def custo_das_trocas(trocas, custo_base: np.ndarray, preco_t: np.ndarray) -> list[tuple[float, list[float]]]:
    """
    nº280 (a hipótese conservadora do imposto): a parte em dinheiro realiza contra a fração do custo que ela representa
    no valor do mês da troca (dinheiro ÷ (dinheiro + ações a preço do mês)); o resto do custo passa aos destinos, na
    proporção do valor de cada um. Devolve, por troca, (custo da parte em dinheiro, [custo de cada destino]).
    """
    saida = []
    for k, destinos, dinheiro in trocas:
        valores = [u * float(preco_t[d]) for d, u in destinos]
        total = dinheiro + sum(valores)
        custo = float(custo_base[k])
        custo_dinheiro = custo * dinheiro / total if total > 0 else 0.0
        resto = custo - custo_dinheiro
        soma = sum(valores)
        saida.append((custo_dinheiro, [resto * v / soma if soma > 0 else resto / len(valores) for v in valores]))
    return saida


# ---------------------------------------------------------------------------
# Simulação: nunca vende
# ---------------------------------------------------------------------------


def custo_caixa_do_cenario(periodos: list[str], custo: str) -> tuple[np.ndarray, np.ndarray] | None:
    """
    nº298, achado 8 (revisa a nº160): o custo de carregar o caixa da estratégia no cenário com corretagem é o da régua
    "CDI investível" (nº219, `custos.CDI_INVESTIVEL`) -- a taxa anual ÷ 12 sobre o saldo do início do mês acima do
    saldo isento --, (taxa mensal [T], saldo isento [T]); no bruto, None (o caixa rende o CDI cheio, a régua do bruto).
    """
    if custo == "bruto":
        return None
    alt = custos.CDI_INVESTIVEL
    return (np.array([alt.taxa_anual(p) / 12.0 for p in periodos]), np.array([alt.saldo_isento(p) for p in periodos]))


def juros_do_caixa(caixa: float, t: int, cdi: np.ndarray, custo_caixa: tuple[np.ndarray, np.ndarray] | None) -> float:
    """
    O rendimento do caixa parado do fim de t−1 durante o mês t: o CDI do mês menos, com `custo_caixa`, o carregamento do
    CDI investível (`custo_caixa_do_cenario`) -- a mesma conta de `benchmarks.valor_investivel`, de modo que uma
    estratégia sempre em caixa tem a quota da régua.
    """
    juros = caixa * float(cdi[t])
    if custo_caixa is not None:
        taxa, isento = custo_caixa
        juros -= float(taxa[t]) * max(0.0, caixa - float(isento[t]))
    return juros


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
    custo_caixa: tuple[np.ndarray, np.ndarray] | None = None,
    preco_marcacao: np.ndarray | None = None,
    rebalancear: np.ndarray | None = None,
    corretagem: custos.Corretagem | None = None,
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
    corretagem : opcional (cenário `corretagem`, nº190) -- cada compra da
        rodada e cada venda ao último preço por fim de série é 1 ordem e paga
        a corretagem do período. A parte do caixa de cada ticker paga a
        corretagem e o resto compra ações; parte que não cobre a corretagem
        fica em caixa. A corretagem é custo do mês: sai do valor antes do
        aporte (nº187). `None` = sem custo (cenário `bruto`).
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

        # ajuste de continuidade (nº50): guarda de ajuste inconsistente (nº172) e, no `acao`, o JCP líquido (nº188)
        holdings = holdings * dados.fator_continuidade[t]
        if saidas.migrar.any():
            suc = dados.sucessor[saidas.indices[saidas.migrar]]
            np.add.at(holdings, suc, saidas.valor[saidas.migrar] / dados.preco[t, suc])
        # nº280: a troca documentada leva as unidades aos destinos; o dinheiro dela entra no caixa com a venda abaixo
        trocas = trocas_do_mes(dados, saidas)
        for _, destinos, _ in trocas:
            for d, u in destinos:
                holdings[d] += u
        dinheiro_trocas = sum(dinheiro for _, _, dinheiro in trocas)

        # caixa parado do período anterior rende CDI durante este período
        juros_caixa_periodo = 0.0
        if remunerar_caixa_cdi is not None and caixa_ocioso > 0:
            juros_caixa_periodo = juros_do_caixa(caixa_ocioso, t, remunerar_caixa_cdi, custo_caixa)
            caixa_ocioso += juros_caixa_periodo
        # a venda ao último preço é capital da carteira (não provento): entra no caixa do mês e na rodada, já sem a
        # corretagem da ordem de venda (nº190)
        vendido_saidas = saidas.valor[saidas.vender]
        corretagem_vendas = 0.0
        ordens_periodo = len(vendido_saidas)  # 1 ordem por venda, com ou sem corretagem (nº298, A2-03)
        if corretagem is not None and len(vendido_saidas):
            corretagem_vendas = float(np.sum(corretagem.custo_venda(vendido_saidas, periodo)))
        # nº298, achado 3: a perda total recebe o resgate de fator 1 (capital) e o provento depois do último preço
        # (segue o tratamento do provento) que a base registra
        caixa_ocioso += float(vendido_saidas.sum()) - corretagem_vendas + dinheiro_trocas + saidas.total_resgate_capital

        preco_t = dados.preco[t]
        preco_marca_t = preco_marcacao[t] if preco_marcacao is not None else preco_t
        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t]) + saidas.total_resgate_provento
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

        corretagem_compras = 0.0
        ordens_sem_valor = 0
        if len(idx_selecionados) > 0:
            precos_sel = preco_t[idx_selecionados]
            parte = caixa_investivel / len(idx_selecionados)
            valor_por_ativo, corretagem_ordem = (parte, 0.0) if corretagem is None else corretagem.alocar(parte, periodo)
            if valor_por_ativo > 0:
                unidades = np.divide(
                    valor_por_ativo,
                    precos_sel,
                    out=np.zeros_like(precos_sel, dtype=float),
                    where=precos_sel > 0,
                )
                np.add.at(holdings, idx_selecionados, unidades)
                caixa_ocioso = 0.0
                ordens_periodo += len(idx_selecionados)
                if corretagem is not None:
                    corretagem_compras = corretagem_ordem * len(idx_selecionados)
            else:
                # a parte de cada ticker não cobre a corretagem (nº190): nenhuma ordem, o caixa espera a próxima rodada
                caixa_ocioso = caixa_investivel
                ordens_sem_valor = len(idx_selecionados)
        else:
            # sem rodada, ou nenhum ativo elegível: o caixa não desaparece,
            # espera a próxima rodada com ativo elegível.
            caixa_ocioso = caixa_investivel

        # corretagem é custo do mês (nº187/nº190): a da venda já saiu do caixa acima; a da compra sai aqui
        valor_antes_aporte -= corretagem_compras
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
                "saida_resgate_periodo": saidas.total_resgate_capital + saidas.total_resgate_provento,
                "corretagem_periodo": corretagem_vendas + corretagem_compras,
                "ordens_periodo": ordens_periodo,
                "ordens_sem_valor_periodo": ordens_sem_valor,
                **({"saida_trocada_periodo": _valor_trocado(saidas)} if dados.troca is not None else {}),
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


@dataclass(frozen=True)
class RegraVenda:
    """
    A regra de venda do motor rotativo (nº220). Na rodada, uma posição é vendida por regra só quando está fora do top
    `banda`·N do ranking do mês **e** já se passaram `permanencia_meses` meses desde a 1ª compra da posição atual (aporte
    ou recompra com a posição aberta não reinicia o prazo). O alvo da rodada são as posições mantidas no top `banda`·N
    mais as melhores do top N fora da carteira, até N (se as mantidas já forem N ou mais, só elas); posição fora da banda
    ainda travada fica na carteira sem receber caixa. O padrão (`banda` 1, `permanencia_meses` 0) é a regra do F, e o
    motor fica idêntico ao de antes da regra existir.
    """

    banda: int = 1
    permanencia_meses: int = 0

    @property
    def padrao(self) -> bool:
        return self.banda == 1 and self.permanencia_meses == 0

    @classmethod
    def de_dict(cls, d: dict | None) -> "RegraVenda":
        return cls() if not d else cls(banda=int(d.get("banda", 1)), permanencia_meses=int(d.get("permanencia_meses", 0)))


REGRA_VENDA_F = RegraVenda()
# Ações, operação comum (não day-trade), pessoa física. Simplificações (nº48):
# sem isenção de R$ 20.000/mês em vendas, sem distinção day-trade; corretagem só
# no cenário `corretagem` (nº190).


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
    custo_caixa: tuple[np.ndarray, np.ndarray] | None = None,
    mascara_saida_neutra: np.ndarray | None = None,
    preco_marcacao: np.ndarray | None = None,
    rebalancear: np.ndarray | None = None,
    corretagem: custos.Corretagem | None = None,
    regra_venda: RegraVenda | None = None,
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

    O imposto e a corretagem são custo do mês em que são pagos: saem do valor
    antes do aporte, a base do índice de quota (nº187), e não só do valor em R$.

    `corretagem` (cenário `corretagem`, nº190): cada venda e cada compra de um
    ticker na rodada é 1 ordem. A corretagem de compra entra no custo-base; a de
    venda reduz o valor de venda na apuração do ganho. Parte do caixa que não
    cobre a corretagem da compra fica em caixa. `None` = sem custo (`bruto`).

    `regra_venda` (nº220): quando vender quem saiu do critério (`RegraVenda`); `None` = a regra do F. O fim de série
    ignora a trava da permanência.

    `mascara_saida_neutra` (nº56): venda forçada por descontinuidade de preço
    é feita pelo custo-base (ganho 0). `preco_marcacao` (nº57): marcação de
    posições existentes. `remunerar_caixa_cdi` (nº49): CDI do caixa parado.

    Simplificações (nº48): alíquota fixa de 15% sem a isenção de R$ 20.000/mês;
    perda por deslistagem tratada como prejuízo comum; dividendo isento e JCP
    líquido do IR na fonte (nº188). A venda por fim de série (b) fora de mês de
    rodada liquida o imposto no próprio mês e espera a rodada em caixa.

    Colunas adicionais em `historico`: `valor_vendido_bruto_periodo`,
    `ganho_liquido_realizado_periodo`, `imposto_pago_periodo`,
    `prejuizo_acumulado_fim_periodo`, `perda_delistagem_periodo`,
    `vendas_bloqueadas_sem_negocio`, as três de fim de série (`saida_*`) e as
    de custo (`corretagem_periodo`, `ordens_periodo`, `ordens_sem_valor_periodo`).
    """
    rng = np.random.default_rng(seed)
    T, K = dados.preco.shape
    holdings = np.zeros(K)
    custo_base = np.zeros(K)  # custo total acumulado ainda não realizado, por ticker
    mes_compra = np.full(K, -1, dtype=int)  # índice do mês da 1ª compra da posição aberta (-1 = sem posição), nº220
    caixa_ocioso = 0.0
    prejuizo_acumulado = 0.0
    negociado = dados.preco_negociado
    regra = regra_venda or REGRA_VENDA_F
    vendas: list[dict] = []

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
        valor_saidas_vendidas = float(saidas.valor[saidas.vender].sum())
        corretagem_vendas = 0.0
        ordens_periodo = len(vendidos)  # 1 ordem por venda, com ou sem corretagem (nº298, A2-03)
        if corretagem is not None and len(vendidos):
            corretagem_vendas = float(np.sum(corretagem.custo_venda(saidas.valor[saidas.vender], periodo)))
        # a corretagem da venda reduz o valor de venda na apuração do ganho (nº190)
        ganho_saidas = valor_saidas_vendidas - corretagem_vendas - float(custo_base[vendidos].sum())
        # nº280: a troca documentada — o dinheiro entra como venda e realiza contra a fração do custo que representa; as
        # ações levam o resto do custo e o mês da 1ª compra aos destinos (abaixo, depois do fator de continuidade)
        trocas = trocas_do_mes(dados, saidas)
        custos_trocas = custo_das_trocas(trocas, custo_base, preco_t)
        compra_trocada = [int(mes_compra[k]) for k, _, _ in trocas]
        dinheiro_trocas = sum(dinheiro for _, _, dinheiro in trocas)
        valor_saidas_vendidas += dinheiro_trocas
        ganho_saidas += dinheiro_trocas - sum(c for c, _ in custos_trocas)
        # nº298, achado 3: o resgate da perda total entra como venda; o custo-base dela já foi ao prejuízo acima
        valor_saidas_vendidas += saidas.total_resgate_capital
        ganho_saidas += saidas.total_resgate_capital
        migrados = saidas.indices[saidas.migrar]
        custo_migrado = custo_base[migrados].copy()
        compra_migrada = mes_compra[migrados].copy()
        if guardar_holdings:
            for i, valor in zip(vendidos, saidas.valor[saidas.vender]):
                vendas.append({"periodo": periodo, "ticker": dados.tickers[i], "valor": float(valor),
                               "compra": dados.periodos[mes_compra[i]] if mes_compra[i] >= 0 else None, "motivo": "fim_de_serie"})
            for i in perdidos:
                vendas.append({"periodo": periodo, "ticker": dados.tickers[i], "valor": saidas.resgate_do(i),
                               "compra": dados.periodos[mes_compra[i]] if mes_compra[i] >= 0 else None, "motivo": "perda_total"})
            for (k, destinos, dinheiro), (custo_dinheiro, custos_destino) in zip(trocas, custos_trocas):
                vendas.append({"periodo": periodo, "ticker": dados.tickers[k], "compra": dados.periodos[mes_compra[k]] if mes_compra[k] >= 0 else None, "motivo": "troca_documentada",
                               "valor": dinheiro + sum(u * float(preco_t[d]) for d, u in destinos), "dinheiro": dinheiro,
                               "destinos": [dados.tickers[d] for d, _ in destinos]})
        holdings[saidas.indices] = 0.0
        custo_base[saidas.indices] = 0.0
        mes_compra[saidas.indices] = -1

        holdings = holdings * dados.fator_continuidade[t]
        if len(migrados):
            # migração não é venda: as unidades e o custo-base passam para o sucessor
            suc = dados.sucessor[migrados]
            np.add.at(holdings, suc, saidas.valor[saidas.migrar] / preco_t[suc])
            np.add.at(custo_base, suc, custo_migrado)
            for s, c in zip(suc, compra_migrada):  # a migração não é venda: o prazo da permanência segue no sucessor
                if c >= 0 and (mes_compra[s] < 0 or c < mes_compra[s]):
                    mes_compra[s] = c
        for (k, destinos, _), (_, custos_destino), c in zip(trocas, custos_trocas, compra_trocada):
            for (d, u), custo_d in zip(destinos, custos_destino):
                holdings[d] += u
                custo_base[d] += custo_d
                if c >= 0 and (mes_compra[d] < 0 or c < mes_compra[d]):
                    mes_compra[d] = c

        juros_caixa_periodo = 0.0
        if remunerar_caixa_cdi is not None and caixa_ocioso > 0:
            juros_caixa_periodo = juros_do_caixa(caixa_ocioso, t, remunerar_caixa_cdi, custo_caixa)
            caixa_ocioso += juros_caixa_periodo

        # 2. Provento sobre o que sobreviveu à deslistagem.
        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t]) + saidas.total_resgate_provento
        # provento reinvestido conta como rendimento no índice de quota (nº168); a venda por fim de série
        # entra pelo valor ao último preço, como as posições vendidas na rodada entram marcadas a mercado
        valor_antes_aporte = float(holdings @ preco_marca_t) + caixa_ocioso + valor_saidas_vendidas + (
            dividendos_periodo if reinvestir_dividendos else 0.0)

        ganho_bruto_periodo = ganho_saidas
        valor_vendido_bruto = valor_saidas_vendidas
        imposto_periodo = 0.0
        ganho_liquido_tributado = 0.0
        bloqueadas = 0
        corretagem_compras = 0.0
        ordens_sem_valor = 0
        travadas = 0
        valor_vendido_regra = 0.0
        negocios = 0
        aporte_t = m if eh_rodada else 0.0
        aporte_acumulado += aporte_t

        if eh_rodada:
            # 3. Conjunto-alvo e vendas de quem saiu dele (sem preço positivo não há compra -- nº176).
            idx_disponiveis = np.flatnonzero(mascara_universo[t] & (dados.preco[t] > 0))
            if regra.padrao:
                idx_alvo = selecionar(idx_disponiveis, n, rng, periodo)
                alvo_set = set(int(i) for i in idx_alvo)

                atualmente_com_posicao = np.flatnonzero(holdings > 0)
                vender_idx = [int(i) for i in atualmente_com_posicao if int(i) not in alvo_set]
            else:
                # nº220: a banda é o top banda·N do mesmo ranking (o top N são os N primeiros dela); fora da banda só
                # vende quem já cumpriu a permanência; o alvo são as mantidas na banda + as melhores novas do top N
                idx_banda = np.asarray(selecionar(idx_disponiveis, regra.banda * n, rng, periodo), dtype=int)
                banda_set = set(int(i) for i in idx_banda)
                com_posicao = [int(i) for i in np.flatnonzero(holdings > 0)]
                na_carteira = set(com_posicao)
                fora_da_banda = [i for i in com_posicao if i not in banda_set]
                vender_idx = [i for i in fora_da_banda if t - mes_compra[i] >= regra.permanencia_meses]
                travadas = len(fora_da_banda) - len(vender_idx)
                mantidas = [int(i) for i in idx_banda if int(i) in na_carteira]
                novas = [int(i) for i in idx_banda[:n] if int(i) not in na_carteira]
                idx_alvo = np.asarray(mantidas + novas[: max(0, n - len(mantidas))], dtype=int)
            if negociado is not None:
                bloqueadas = sum(1 for i in vender_idx if not negociado[t, i])
                vender_idx = [i for i in vender_idx if negociado[t, i]]

            for i in vender_idx:
                saida_neutra = mascara_saida_neutra is not None and bool(mascara_saida_neutra[t, i])
                if saida_neutra:
                    valor_venda = float(custo_base[i])
                else:
                    valor_venda = float(holdings[i] * preco_t[i])
                corretagem_venda = corretagem.custo_venda(valor_venda, periodo) if corretagem is not None else 0.0
                ganho_bruto_periodo += valor_venda - corretagem_venda - float(custo_base[i])
                valor_vendido_bruto += valor_venda
                valor_vendido_regra += valor_venda
                negocios += 1
                corretagem_vendas += corretagem_venda
                ordens_periodo += 1
                if guardar_holdings:
                    vendas.append({"periodo": periodo, "ticker": dados.tickers[i], "valor": valor_venda,
                                   "compra": dados.periodos[mes_compra[i]] if mes_compra[i] >= 0 else None, "motivo": "regra"})
                holdings[i] = 0.0
                custo_base[i] = 0.0
                mes_compra[i] = -1

            # 4. Imposto sobre o resultado líquido das vendas da rodada.
            imposto_periodo, ganho_liquido_tributado, prejuizo_acumulado = _liquidar_imposto_periodo(
                ganho_bruto_periodo, prejuizo_acumulado, aliquota_ganho_capital
            )
            proceeds_liquidos = valor_vendido_bruto - corretagem_vendas - imposto_periodo

            # 5. Reinveste no conjunto-alvo inteiro (mantidos + novos).
            caixa_investivel = (
                aporte_t
                + (dividendos_periodo if reinvestir_dividendos else 0.0)
                + proceeds_liquidos
                + caixa_ocioso
            )
            caixa_ocioso = 0.0
            if len(idx_alvo) > 0:
                parte = caixa_investivel / len(idx_alvo)
                valor_por_ativo, corretagem_ordem = (parte, 0.0) if corretagem is None else corretagem.alocar(parte, periodo)
                for i in (int(x) for x in idx_alvo):
                    preco_compra = preco_t[i]
                    if preco_compra > 0 and valor_por_ativo > 0:
                        if mes_compra[i] < 0:
                            mes_compra[i] = t  # 1ª compra da posição: o prazo da permanência começa aqui (nº220)
                        holdings[i] += valor_por_ativo / preco_compra
                        negocios += 1
                        # a corretagem da compra entra no custo de aquisição (nº190)
                        custo_base[i] += valor_por_ativo + corretagem_ordem
                        corretagem_compras += corretagem_ordem
                        ordens_periodo += 1
                    else:
                        caixa_ocioso += parte
                        ordens_sem_valor += 1 if preco_compra > 0 else 0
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
                valor_vendido_bruto - corretagem_vendas - imposto_periodo)

        # imposto e corretagem são custo do mês em que são pagos (nº187, nº190), não saque
        valor_antes_aporte -= imposto_periodo + corretagem_vendas + corretagem_compras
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
                "saida_resgate_periodo": saidas.total_resgate_capital + saidas.total_resgate_provento,
                "vendas_bloqueadas_sem_negocio": bloqueadas,
                "valor_vendido_regra_periodo": valor_vendido_regra,
                "negocios_periodo": negocios,
                "posicoes_travadas_periodo": travadas,
                "saida_migrada_periodo": float(saidas.valor[saidas.migrar].sum()),
                "saida_vendida_periodo": valor_saidas_vendidas,
                "saida_perdida_periodo": float(saidas.valor[saidas.perder].sum()),
                "corretagem_periodo": corretagem_vendas + corretagem_compras,
                "ordens_periodo": ordens_periodo,
                "ordens_sem_valor_periodo": ordens_sem_valor,
                **({"saida_trocada_periodo": _valor_trocado(saidas)} if dados.troca is not None else {}),
            }
        )

    historico = pd.DataFrame(registros).set_index("periodo")
    compra_das_abertas = ({dados.tickers[i]: dados.periodos[mes_compra[i]] for i in np.flatnonzero(holdings > 0) if mes_compra[i] >= 0}
                          if guardar_holdings else {})
    return ResultadoSimulacao(
        periodos=dados.periodos,
        historico=historico,
        holdings_por_periodo=holdings_por_periodo,
        selecionados_por_periodo=selecionados_por_periodo,
        vendas=vendas,
        compra_das_abertas=compra_das_abertas,
    )


# ---------------------------------------------------------------------------
# Simulação: motor de tese (Estudo H, nº201, nº224) -- compra condicionada,
# caixa no CDI quando nada passa, venda pela tese.
# ---------------------------------------------------------------------------


@dataclass
class DecisaoRodada:
    """
    O que o decisor manda fazer na rodada: `vender` = [(índice, motivo)], vendidas por inteiro (sem negócio no mês a
    venda espera, nº167); `alvo` = os índices que recebem o caixa; `fracao` = a parte do caixa disponível a investir
    (o resto fica no CDI); `margens` = a margem de cada compra nova (diagnóstico); `diagnosticos` = nome -> {índice:
    valor} de outras medidas na compra nova (no I: métodos aplicáveis, divergência e largura, nº230), somadas no
    histórico como a margem.
    """

    vender: list
    alvo: list
    fracao: float = 1.0
    margens: dict = field(default_factory=dict)
    diagnosticos: dict = field(default_factory=dict)


def alocar_com_teto(caixa: float, espaco: np.ndarray) -> np.ndarray:
    """
    Partes iguais do `caixa` entre os ativos, cada um limitado ao seu `espaco` (o que falta até o peso máximo): quem
    bateria o teto recebe só até ele, e a sobra é redividida entre os outros, até acabar o caixa ou o espaço (nº224).
    """
    espaco = np.maximum(np.asarray(espaco, dtype=float), 0.0)
    dado = np.zeros_like(espaco)
    ativos = np.flatnonzero(espaco > 0)
    restante = float(caixa)
    while len(ativos) and restante > 1e-12:
        parte = restante / len(ativos)
        falta = espaco[ativos] - dado[ativos]
        cheios = falta <= parte
        if not cheios.any():
            dado[ativos] += parte
            restante = 0.0
            break
        dado[ativos[cheios]] += falta[cheios]
        restante -= float(falta[cheios].sum())
        ativos = ativos[~cheios]
    return dado


def alocar_1n(investir: float, patrimonio: float, valores: np.ndarray, alvo: list) -> np.ndarray:
    """
    A alocação 1/n do estudo P (nº272, seção 4.3 do `METODO.md` do P): quanto cada ativo do `alvo` recebe, na ordem do
    `alvo`. `valores` [K] = o valor a mercado de cada posição; n = posições abertas (valor > 0) ∪ o alvo; (i) partes
    iguais às do alvo abaixo de `patrimonio` ÷ n, cada uma até lá (`alocar_com_teto`); (ii) a sobra em partes iguais
    entre todo o alvo, mesmo acima de `patrimonio` ÷ n.
    """
    alvo = [int(i) for i in alvo]
    if not alvo or investir <= 0:
        return np.zeros(len(alvo))
    valores = np.asarray(valores, dtype=float)
    aberta = valores > 0
    aberta[alvo] = True
    espaco = patrimonio / int(aberta.sum()) - valores[alvo]
    dado = alocar_com_teto(investir, espaco)
    sobra = float(investir) - float(dado.sum())
    # resíduo de arredondamento do passo (i) não é sobra: viraria micro-ordem em todo o alvo (T da nº274)
    if sobra > 1e-9 * max(1.0, float(investir)):
        dado = dado + sobra / len(alvo)
    return dado


def simular_carteira_tese(
    dados: DadosPainelVetorizado,
    mascara_universo: np.ndarray,
    selecionar,
    n: int,
    m: float,
    seed: int,
    aliquota_ganho_capital: float = ALIQUOTA_GANHO_CAPITAL_PADRAO,
    reinvestir_dividendos: bool = True,
    guardar_holdings: bool = False,
    remunerar_caixa_cdi: np.ndarray | None = None,
    custo_caixa: tuple[np.ndarray, np.ndarray] | None = None,
    rebalancear: np.ndarray | None = None,
    corretagem: custos.Corretagem | None = None,
    alocacao: str = "teto",
) -> ResultadoSimulacao:
    """
    O motor de tese (nº201, nº224), ao lado dos dois de antes (nº48). `selecionar` é um decisor (`tese.DecisorTese`,
    `tese.DecisorEspelho`): `selecionar.iniciar(dados, mascara_universo, n, rng)` devolve o estado de uma simulação,
    com `rodada(t, holdings, mes_compra, preco_t) -> DecisaoRodada`, `abriu(t, i, margem)`, `fechou(i)` e
    `migrou(origem, destino)`. Assinatura posicional igual à dos outros motores, para o Monte Carlo (nº49).

    Por período: (1) fim de série como no rotativo (nº180): migra, vende ao último preço ou perde; (2) provento; (3) na
    rodada, as vendas do decisor (por inteiro, só com negócio no mês), o imposto de 15% sobre o ganho líquido com
    compensação (nº187) e a compra: `fracao` do caixa (aporte + provento creditado + vendas líquidas + caixa parado) em
    partes iguais entre o `alvo`, com o **peso máximo de 1/N do patrimônio** (posições + caixa, na rodada) por posição
    (`alocar_com_teto`); o resto fica no CDI. A posição no teto não recebe compra; a que passa dele pelo preço não é
    vendida por isso. Corretagem por ordem no cenário `corretagem` (nº190), no custo de aquisição e na venda.
    `alocacao="1n"` (o P, nº272): no lugar do teto de 1/N, a alocação 1/n (`alocar_1n`), e o histórico ganha
    `reforcos_periodo` (posições já abertas que receberam ordem na rodada).

    Colunas próprias em `historico`: `vendas_regra_periodo` (vendas do decisor executadas), `vendas_realizada_periodo`,
    `vendas_quebrada_periodo` (com a (c) do K), `vendas_quebrada_qualidade_periodo` (só a (c), nº249),
    `compras_novas_periodo`, `margem_compra_soma_periodo` e `fracao_investida_periodo` (o investido ÷ o caixa disponível
    da rodada; 0 sem caixa), além das do rotativo; com `diagnosticos` na decisão (o I),
    `<nome>_compra_soma_periodo` de cada um, somado nas compras novas como a margem (0 no mês sem compra).
    """
    if alocacao not in ("teto", "1n"):
        raise ValueError(f"alocacao deve ser 'teto' ou '1n': {alocacao!r}")
    rng = np.random.default_rng(seed)
    T, K = dados.preco.shape
    # o espelho por simulação (a CX do J, nº244) precisa saber de qual simulação copiar a agenda: recebe a semente
    iniciar_semente = getattr(selecionar, "iniciar_semente", None)
    estado = (iniciar_semente(dados, mascara_universo, n, rng, seed) if iniciar_semente is not None
              else selecionar.iniciar(dados, mascara_universo, n, rng))
    holdings = np.zeros(K)
    custo_base = np.zeros(K)
    mes_compra = np.full(K, -1, dtype=int)
    caixa_ocioso = 0.0
    prejuizo_acumulado = 0.0
    negociado = dados.preco_negociado
    vendas: list[dict] = []
    registros = []
    holdings_por_periodo: dict[str, dict[str, float]] = {}
    selecionados_por_periodo: dict[str, list[str]] = {}
    aporte_acumulado = 0.0
    nomes_diagnostico: list[str] = []  # as medidas na compra que o decisor devolve (o I), na ordem em que aparecem

    def compra_de(i):
        return dados.periodos[mes_compra[i]] if mes_compra[i] >= 0 else None

    for t, periodo in enumerate(dados.periodos):
        eh_rodada = True if rebalancear is None else bool(rebalancear[t])
        preco_t = dados.preco[t]

        # 1. Fim da série (nº180), antes de qualquer venda da rodada (o mesmo tratamento do motor rotativo).
        saidas = separar_saidas(dados, holdings, t)
        perdidos = saidas.indices[saidas.perder]
        perda_delistagem = float(custo_base[perdidos].sum())
        prejuizo_acumulado += perda_delistagem
        vendidos = saidas.indices[saidas.vender]
        valor_saidas_vendidas = float(saidas.valor[saidas.vender].sum())
        corretagem_vendas = 0.0
        ordens_periodo = len(vendidos)  # 1 ordem por venda, com ou sem corretagem (nº298, A2-03)
        if corretagem is not None and len(vendidos):
            corretagem_vendas = float(np.sum(corretagem.custo_venda(saidas.valor[saidas.vender], periodo)))
        ganho_saidas = valor_saidas_vendidas - corretagem_vendas - float(custo_base[vendidos].sum())
        # nº280: a troca documentada — o dinheiro entra como venda e realiza contra a fração do custo que representa; as
        # ações levam o resto do custo e o mês da 1ª compra aos destinos (abaixo, depois do fator de continuidade)
        trocas = trocas_do_mes(dados, saidas)
        custos_trocas = custo_das_trocas(trocas, custo_base, preco_t)
        compra_trocada = [int(mes_compra[k]) for k, _, _ in trocas]
        dinheiro_trocas = sum(dinheiro for _, _, dinheiro in trocas)
        valor_saidas_vendidas += dinheiro_trocas
        ganho_saidas += dinheiro_trocas - sum(c for c, _ in custos_trocas)
        # nº298, achado 3: o resgate da perda total entra como venda; o custo-base dela já foi ao prejuízo acima
        valor_saidas_vendidas += saidas.total_resgate_capital
        ganho_saidas += saidas.total_resgate_capital
        migrados = saidas.indices[saidas.migrar]
        custo_migrado = custo_base[migrados].copy()
        compra_migrada = mes_compra[migrados].copy()
        if guardar_holdings:
            # o P (nº272) registra também o custo de aquisição da posição que sai (as leituras da seção 8.5)
            custo_saida = (lambda i: {"custo": float(custo_base[i])}) if alocacao == "1n" else (lambda i: {})
            for i, valor in zip(vendidos, saidas.valor[saidas.vender]):
                vendas.append({"periodo": periodo, "ticker": dados.tickers[i], "valor": float(valor), "compra": compra_de(i),
                               "motivo": "fim_de_serie", **custo_saida(i)})
            for i in perdidos:
                vendas.append({"periodo": periodo, "ticker": dados.tickers[i], "valor": saidas.resgate_do(i), "compra": compra_de(i),
                               "motivo": "perda_total", **custo_saida(i)})
            for (k, destinos, dinheiro), (custo_dinheiro, custos_destino) in zip(trocas, custos_trocas):
                vendas.append({"periodo": periodo, "ticker": dados.tickers[k], "compra": compra_de(k), "motivo": "troca_documentada",
                               "valor": dinheiro + sum(u * float(preco_t[d]) for d, u in destinos), "dinheiro": dinheiro,
                               "destinos": [dados.tickers[d] for d, _ in destinos], **custo_saida(k)})
        for i in np.concatenate([vendidos, perdidos]):
            estado.fechou(int(i))
        holdings[saidas.indices] = 0.0
        custo_base[saidas.indices] = 0.0
        mes_compra[saidas.indices] = -1

        holdings = holdings * dados.fator_continuidade[t]
        if len(migrados):
            suc = dados.sucessor[migrados]
            np.add.at(holdings, suc, saidas.valor[saidas.migrar] / preco_t[suc])
            np.add.at(custo_base, suc, custo_migrado)
            for o, s, c in zip(migrados, suc, compra_migrada):
                if c >= 0 and (mes_compra[s] < 0 or c < mes_compra[s]):
                    mes_compra[s] = c
                estado.migrou(int(o), int(s))
        for (k, destinos, _), (_, custos_destino), c in zip(trocas, custos_trocas, compra_trocada):
            for (d, u), custo_d in zip(destinos, custos_destino):
                holdings[d] += u
                custo_base[d] += custo_d
                if c >= 0 and (mes_compra[d] < 0 or c < mes_compra[d]):
                    mes_compra[d] = c
                estado.migrou(k, d)

        juros_caixa_periodo = 0.0
        if remunerar_caixa_cdi is not None and caixa_ocioso > 0:
            juros_caixa_periodo = juros_do_caixa(caixa_ocioso, t, remunerar_caixa_cdi, custo_caixa)
            caixa_ocioso += juros_caixa_periodo

        # 2. Provento sobre o que sobreviveu.
        dividendos_periodo = float(holdings @ dados.dividendo_por_acao[t]) + saidas.total_resgate_provento
        valor_antes_aporte = float(holdings @ preco_t) + caixa_ocioso + valor_saidas_vendidas + (
            dividendos_periodo if reinvestir_dividendos else 0.0)

        ganho_bruto_periodo = ganho_saidas
        valor_vendido_bruto = valor_saidas_vendidas
        imposto_periodo = ganho_liquido_tributado = 0.0
        bloqueadas = negocios = 0
        corretagem_compras = 0.0
        ordens_sem_valor = 0
        valor_vendido_regra = 0.0
        vendas_regra = vendas_realizada = vendas_quebrada = vendas_quebrada_qualidade = 0
        compras_novas = reforcos = 0
        margem_soma = 0.0
        diagnostico_soma: dict[str, float] = {}
        fracao_investida = 0.0
        alvo = []
        aporte_t = m if eh_rodada else 0.0
        aporte_acumulado += aporte_t

        if eh_rodada:
            decisao = estado.rodada(t, holdings, mes_compra, preco_t)
            for nome in decisao.diagnosticos:
                if nome not in nomes_diagnostico:
                    nomes_diagnostico.append(nome)
            # 3. Vendas do decisor (por inteiro; sem negócio no mês a venda espera, nº167).
            for i, motivo in decisao.vender:
                i = int(i)
                if holdings[i] <= 0:
                    continue
                if negociado is not None and not negociado[t, i]:
                    bloqueadas += 1
                    continue
                valor_venda = float(holdings[i] * preco_t[i])
                corretagem_venda = corretagem.custo_venda(valor_venda, periodo) if corretagem is not None else 0.0
                ganho_bruto_periodo += valor_venda - corretagem_venda - float(custo_base[i])
                valor_vendido_bruto += valor_venda
                valor_vendido_regra += valor_venda
                corretagem_vendas += corretagem_venda
                ordens_periodo += 1
                negocios += 1
                vendas_regra += 1
                vendas_realizada += motivo == "realizada"
                vendas_quebrada += motivo in ("quebrada", "quebrada_qualidade")   # a (c) do K também é tese quebrada
                vendas_quebrada_qualidade += motivo == "quebrada_qualidade"
                if guardar_holdings:
                    vendas.append({"periodo": periodo, "ticker": dados.tickers[i], "valor": valor_venda, "compra": compra_de(i),
                                   "motivo": motivo})
                holdings[i] = 0.0
                custo_base[i] = 0.0
                mes_compra[i] = -1
                estado.fechou(i)

            imposto_periodo, ganho_liquido_tributado, prejuizo_acumulado = _liquidar_imposto_periodo(
                ganho_bruto_periodo, prejuizo_acumulado, aliquota_ganho_capital)
            proceeds_liquidos = valor_vendido_bruto - corretagem_vendas - imposto_periodo
            caixa_investivel = aporte_t + (dividendos_periodo if reinvestir_dividendos else 0.0) + proceeds_liquidos + caixa_ocioso

            # 4. Compra: a fração do caixa em partes iguais entre o alvo, com o peso máximo de 1/N do patrimônio.
            alvo = [int(i) for i in decisao.alvo if preco_t[int(i)] > 0]
            patrimonio = float(holdings @ preco_t) + caixa_investivel
            investir = max(0.0, min(1.0, float(decisao.fracao))) * caixa_investivel
            gasto = 0.0
            if alvo and investir > 0:
                if alocacao == "1n":  # o P (nº272): n = abertas ∪ alvo, sem teto
                    partes = alocar_1n(investir, patrimonio, holdings * preco_t, alvo)
                else:
                    teto = patrimonio / n
                    espaco = np.array([teto - holdings[i] * preco_t[i] for i in alvo])
                    partes = alocar_com_teto(investir, espaco)
                for i, parte in zip(alvo, partes):
                    if parte <= 0:
                        continue
                    valor, corretagem_ordem = (parte, 0.0) if corretagem is None else corretagem.alocar(parte, periodo)
                    if valor <= 0:
                        ordens_sem_valor += 1
                        continue
                    nova = holdings[i] <= 0
                    if mes_compra[i] < 0:
                        mes_compra[i] = t
                    holdings[i] += valor / preco_t[i]
                    custo_base[i] += valor + corretagem_ordem
                    corretagem_compras += corretagem_ordem
                    ordens_periodo += 1
                    negocios += 1
                    gasto += parte
                    reforcos += not nova
                    if nova:
                        compras_novas += 1
                        margem = decisao.margens.get(i, np.nan)
                        margem_soma += float(margem) if np.isfinite(margem) else 0.0
                        for nome, valores in decisao.diagnosticos.items():
                            x = float(valores.get(i, np.nan))
                            diagnostico_soma[nome] = diagnostico_soma.get(nome, 0.0) + (x if np.isfinite(x) else 0.0)
                        estado.abriu(t, i, margem)
            caixa_ocioso = caixa_investivel - gasto
            fracao_investida = gasto / caixa_investivel if caixa_investivel > 0 else 0.0
        else:
            if valor_vendido_bruto > 0:
                imposto_periodo, ganho_liquido_tributado, prejuizo_acumulado = _liquidar_imposto_periodo(
                    ganho_bruto_periodo, prejuizo_acumulado, aliquota_ganho_capital)
            caixa_ocioso = (dividendos_periodo if reinvestir_dividendos else 0.0) + caixa_ocioso + (
                valor_vendido_bruto - corretagem_vendas - imposto_periodo)

        valor_antes_aporte -= imposto_periodo + corretagem_vendas + corretagem_compras
        selecionados_por_periodo[periodo] = [dados.tickers[i] for i in alvo]
        valor_depois_aporte = float(holdings @ preco_t) + caixa_ocioso
        if guardar_holdings:
            holdings_por_periodo[periodo] = {dados.tickers[i]: float(holdings[i]) for i in np.flatnonzero(holdings)}

        registros.append({
            "periodo": periodo, "valor_carteira": valor_depois_aporte, "valor_antes_aporte": valor_antes_aporte,
            "aporte_periodo": aporte_t, "aporte_acumulado": aporte_acumulado, "dividendos_periodo": dividendos_periodo,
            "caixa_ocioso_fim_periodo": caixa_ocioso, "juros_caixa_periodo": juros_caixa_periodo,
            "n_selecionados": len(alvo), "n_ativos_carteira": int(np.count_nonzero(holdings)),
            "valor_vendido_bruto_periodo": valor_vendido_bruto, "ganho_liquido_realizado_periodo": ganho_liquido_tributado,
            "imposto_pago_periodo": imposto_periodo, "prejuizo_acumulado_fim_periodo": prejuizo_acumulado,
            "perda_delistagem_periodo": perda_delistagem, "vendas_bloqueadas_sem_negocio": bloqueadas,
            "valor_vendido_regra_periodo": valor_vendido_regra, "negocios_periodo": negocios,
            "vendas_regra_periodo": vendas_regra, "vendas_realizada_periodo": vendas_realizada,
            "vendas_quebrada_periodo": vendas_quebrada, "vendas_quebrada_qualidade_periodo": vendas_quebrada_qualidade,
            "compras_novas_periodo": compras_novas,
            **({"reforcos_periodo": reforcos} if alocacao == "1n" else {}),
            "margem_compra_soma_periodo": margem_soma, "fracao_investida_periodo": fracao_investida,
            "saida_migrada_periodo": float(saidas.valor[saidas.migrar].sum()), "saida_vendida_periodo": valor_saidas_vendidas,
            "saida_perdida_periodo": float(saidas.valor[saidas.perder].sum()),
            "saida_resgate_periodo": saidas.total_resgate_capital + saidas.total_resgate_provento,
            "corretagem_periodo": corretagem_vendas + corretagem_compras, "ordens_periodo": ordens_periodo,
            "ordens_sem_valor_periodo": ordens_sem_valor,
            **({"saida_trocada_periodo": _valor_trocado(saidas)} if dados.troca is not None else {}),
            **{f"{nome}_compra_soma_periodo": diagnostico_soma.get(nome, 0.0) for nome in nomes_diagnostico},
        })

    historico = pd.DataFrame(registros).set_index("periodo")
    for nome in nomes_diagnostico:  # os meses antes da 1ª decisão com a medida não têm a coluna
        historico[f"{nome}_compra_soma_periodo"] = historico[f"{nome}_compra_soma_periodo"].fillna(0.0)
    compra_das_abertas = ({dados.tickers[i]: dados.periodos[mes_compra[i]] for i in np.flatnonzero(holdings > 0) if mes_compra[i] >= 0}
                          if guardar_holdings else {})
    return ResultadoSimulacao(periodos=dados.periodos, historico=historico, holdings_por_periodo=holdings_por_periodo,
                              selecionados_por_periodo=selecionados_por_periodo, vendas=vendas,
                              compra_das_abertas=compra_das_abertas)
