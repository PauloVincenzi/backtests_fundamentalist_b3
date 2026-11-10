"""
Auditoria de vieses do Estudo I (agente V3, Fase 3 da Sessão 27; `cases/I_valor_justo_combinado/METODO.md`, nº230,
nº232 e nº234), feita por quem não viu o código ser escrito. Um teste (no mínimo) por viés:

1. dado do futuro: tudo o que vem depois de t é perturbado, e nada até t muda (valor combinado, grupo, candidata e as
   decisões do motor);
2. disponibilidade: exercício só depois da `DATA_DISPONIVEL`, IPCA só depois de divulgado, juro real e g do próprio
   mês, Focus já publicado, e o combinado de um mês dependendo só das matrizes daquele mês;
3. sobrevivência: o universo e o grupo do I têm empresas que deixam de existir, e o fim de série (nº180) as trata;
4. a régua `CX`: o grupo da variante, a regra de caixa e a agenda tirada da trajetória dela;
5. custos, imposto e quota: o mesmo motor e os mesmos argumentos do H, e a identidade da quota com o custo medido
   contra o capital do instante (nº227);
6. o H reproduzido bit a bit pelo código de antes do I (o `src/engine` do HEAD, importado como outro pacote);
7. nenhuma compra (abertura ou reforço) com os cenários fora de ordem, no I e no H_ord;
8. outros: o preço com que a margem é comparada, o alinhamento mês × ticker, a agenda da `CX` sem futuro, a decisão
   de cada rodada refeita à mão (ordem das operações, prazo, prioridade, empate e preço da venda) e compra em mês sem
   negócio.

R3: nenhum teste lê `results/` nem imprime quota, CAGR, patrimônio ou retorno. As simulações rodam, mas as asserções
comparam decisões, posições, contagens, igualdades de trajetória e identidades; toda comparação de dinheiro vira um
booleano antes do `assert`, e as mensagens de falha nomeiam colunas, meses e tickers, nunca valores. Precisa de
`data/` (marcador `dados`).
"""
from __future__ import annotations

import dataclasses
import importlib
import inspect
import io
import subprocess
import sys
import tarfile
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engine import config, custos, data_io, deslistagem, estudo, portfolio, tese, valor_justo
from sintetico import dados as dados_sinteticos

pytestmark = pytest.mark.dados

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_I = RAIZ / "cases" / "I_valor_justo_combinado" / "config.yaml"
CONFIG_H = RAIZ / "cases" / "H_valor_justo" / "config.yaml"
CEN_Q = ("Q", "carteira", "corretagem", 12000.0)  # o cenário principal (nº219, nº230)
CEN_M = ("M", "nenhum", "bruto", 4000.0)
CENARIOS = (CEN_Q, CEN_M)
DATAS_CORTE = ("2005-06", "2013-03", "2021-09")
CHAVES_I = ("COM_CONFIANCA", "COM_CONFIANCA_OTIM", "SEM_CONFIANCA", "SEM_CONFIANCA_OTIM")
CHAVES_HORD = tuple(f"HORD_{m}{s}" for m in valor_justo.NUCLEO for s in ("", "_OTIM"))
NUMERICAS_DEM = [c for c in valor_justo.COLUNAS_DEM if c != "Format"]


# ---------------------------------------------------------------------------
# Auxiliares (nenhum imprime valor)
# ---------------------------------------------------------------------------


def _iguais(a, b) -> bool:
    """Igualdade bit a bit, NaN = NaN, para arrays de número, booleano ou texto."""
    if a is None or b is None:
        return a is None and b is None
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.dtype.kind in "fc" and b.dtype.kind in "fc":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


# o K (nº249/nº256) acrescentou ao motor de tese a contagem das vendas pela perda da aprovação: no H, no I e no J ela
# é sempre zero; contra o HEAD de antes dela, a coluna e a chave só são aceitas se forem zero (nada mais muda)
COLUNA_K = "vendas_quebrada_qualidade_periodo"
CHAVE_K_OPERACIONAL = "vendas_quebrada_qualidade"


def _sem_coluna_k(h: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    if COLUNA_K in h.columns and COLUNA_K not in ref.columns:
        assert (h[COLUNA_K] == 0).all(), "a contagem do K não é zero fora do K"
        return h.drop(columns=COLUNA_K)
    return h


def _sem_chave_k(d: dict, ref: dict) -> dict:
    if CHAVE_K_OPERACIONAL in d and CHAVE_K_OPERACIONAL not in ref:
        assert d[CHAVE_K_OPERACIONAL] == 0, "a contagem do K não é zero fora do K"
        return {k: v for k, v in d.items() if k != CHAVE_K_OPERACIONAL}
    return d


def _difs(a: pd.DataFrame, b: pd.DataFrame) -> list[str]:
    """As colunas em que dois quadros diferem, com o 1º índice da diferença — nunca o valor (R3)."""
    if list(a.columns) != list(b.columns):
        return [f"colunas: {sorted(set(map(str, a.columns)) ^ set(map(str, b.columns)))}"]
    if not a.index.equals(b.index):
        return ["índice"]
    saida = []
    for c in a.columns:
        x, y = a[c].to_numpy(), b[c].to_numpy()
        try:
            x, y = x.astype(float), y.astype(float)
            igual = (x == y) | (np.isnan(x) & np.isnan(y))
        except (TypeError, ValueError):
            igual = np.array([u == v for u, v in zip(x, y)], dtype=bool)
        if not igual.all():
            saida.append(f"{c} @ {a.index[int(np.argmin(igual))]}")
    return saida


def _dict_igual(a: dict, b: dict) -> bool:
    if set(a) != set(b):
        return False
    return all(_iguais(a[k], b[k]) if isinstance(a[k], (float, np.floating, np.ndarray)) else a[k] == b[k] for k in a)


def _rodar(ctx, v, cen, **kw):
    f, tr, cu, ap = cen
    return estudo.rodar_variante(ctx, v, f, tr, ctx.cfg.n, custo=cu, aporte=ap, **kw)


def _argumentos(ctx, cen):
    """Os dados, o aporte por rodada e os kwargs com que `estudo.rodar_variante` chama o motor de tese."""
    f, tr, cu, ap = cen
    kw = dict(rebalancear=portfolio.calendario_rodadas(ctx.periodos, f), corretagem=custos.corretagem_do_custo(cu),
              aliquota_ganho_capital=ctx.cfg.aliquota_ganho_capital, reinvestir_dividendos=tr == "carteira",
              remunerar_caixa_cdi=ctx.cdi().to_numpy(), guardar_holdings=True,
              custo_caixa=portfolio.custo_caixa_do_cenario(ctx.periodos, cu))
    return ctx.dados(tr), ap / (12 if f == "M" else 4), kw


class Gravador:
    """Envolve um decisor e guarda, em cada rodada, as posições abertas, as vendas, o alvo e a fração (só índices)."""

    def __init__(self, decisor):
        self.decisor, self.rodadas = decisor, []

    def iniciar(self, dados, mascara, n, rng):
        estado, registro = self.decisor.iniciar(dados, mascara, n, rng), self.rodadas

        class _Estado:
            def rodada(self, t, holdings, mes_compra, preco_t):
                abertas = [int(i) for i in np.flatnonzero(holdings > 0)]
                d = estado.rodada(t, holdings, mes_compra, preco_t)
                registro.append({"t": t, "abertas": abertas, "vender": [(int(i), m) for i, m in d.vender],
                                 "alvo": [int(i) for i in d.alvo], "fracao": float(d.fracao)})
                return d

            def abriu(self, *a):
                estado.abriu(*a)

            def fechou(self, *a):
                estado.fechou(*a)

            def migrou(self, *a):
                estado.migrou(*a)

        return _Estado()


def _fatiar(ins: valor_justo.Insumos, linhas) -> valor_justo.Insumos:
    """Os insumos só nos meses `linhas` (na ordem dada)."""
    linhas = np.asarray(linhas)

    def f(x):
        return None if x is None else np.asarray(x)[linhas]

    return valor_justo.Insumos(
        periodos=[ins.periodos[i] for i in linhas], tickers=list(ins.tickers), preco=f(ins.preco), q=f(ins.q),
        juro_real=f(ins.juro_real), g_focus=f(ins.g_focus), janela={k: f(v) for k, v in ins.janela.items()},
        vigente={k: f(v) for k, v in ins.vigente.items()}, formato=f(ins.formato), holding=ins.holding,
        dividendo_liquido=f(ins.dividendo_liquido), dividendo_bruto=f(ins.dividendo_bruto), beta=f(ins.beta),
        extra={k: f(v) for k, v in ins.extra.items()})


def _campos_insumos(ins) -> dict:
    campos = {"preco": ins.preco, "q": ins.q, "juro_real": ins.juro_real, "g_focus": ins.g_focus, "formato": ins.formato,
              "dividendo_liquido": ins.dividendo_liquido, "dividendo_bruto": ins.dividendo_bruto, "beta": ins.beta,
              "origem_juro_real": ins.extra.get("origem_juro_real")}
    campos.update({f"janela.{k}": v for k, v in ins.janela.items()})
    campos.update({f"vigente.{k}": v for k, v in ins.vigente.items()})
    return campos


def _campos_combinado(vc) -> dict:
    campos = {"k": vc.k, "avaliavel": vc.avaliavel, "em_ordem": vc.em_ordem, "divergencia": vc.divergencia,
              "largura": vc.largura, "margem": vc.margem(), "preco": vc.preco}
    campos.update({f"valores.{c}": v for c, v in vc.valores.items()})
    for conf in (True, False):
        campos[f"grupo({conf})"] = vc.grupo(conf)
        campos[f"candidata({conf})"] = vc.candidata(conf)
    return campos


def _decisoes(brutos, periodos) -> pd.DatetimeIndex:
    """A data de decisão de cada mês, a que `valor_justo.preparar_insumos` usa (`valor_justo.datas_de_decisao`)."""
    return pd.DatetimeIndex(valor_justo.datas_de_decisao(list(periodos), brutos["base"], brutos["premissas"],
                                                         valor_justo.ultimo_pregao_por_mes())).as_unit("ns")


# ---------------------------------------------------------------------------
# Fixtures (escopo de módulo: o contexto e o valor justo levam minutos)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    c = estudo.preparar_contexto(config.ConfigBacktest.carregar_yaml(CONFIG_I))
    c.valor_combinado()
    return c


@pytest.fixture(scope="module")
def variantes(ctx):
    return {v.chave: v for v in estudo.variantes_do_estudo(ctx.cfg)}


@pytest.fixture(scope="module")
def rodadas(ctx, variantes):
    """As 4 variantes do I e as 6 do H_ord nos dois cenários, pelo caminho de produção (`rodar_variante`)."""
    return {(chave, cen): _rodar(ctx, variantes[chave], cen) for cen in CENARIOS for chave in CHAVES_I + CHAVES_HORD}


@pytest.fixture(scope="module")
def brutos(ctx):
    """O dado bruto que o valor justo lê, carregado uma vez (as perturbações partem de cópias)."""
    return {"dem": data_io.load_demonstrativos(valor_justo.COLUNAS_DEM), "ifin": valor_justo._ler_ifin(),
            "premissas": data_io.load_premissas_mercado(), "beta": data_io.load_beta_mensal(),
            "base": data_io.load_base_final(["QTD__QTD_ACOES_VIGENTE", "QTD__DATA_DISPONIVEL"], fim=ctx.cfg.periodo_fim)}


# ---------------------------------------------------------------------------
# 1. Dado do futuro (perturbação)
# ---------------------------------------------------------------------------


def _fator(rng, forma):
    return np.exp(rng.normal(0.0, 0.5, size=forma))


def _mercado_perturbado(mercado, corte: str, rng):
    """
    Preços (bruto, ex-dividendo e ajustado) e proventos (líquido, bruto, por data-com; mais proventos inventados em 3%
    dos ticker-mês com preço) dos meses depois de `corte`, e a correção do JCP da série ajustada. O padrão de NaN do
    preço não muda (a vida de preço, `primeiro_mes`/`ultimo_mes`, e a classificação do fim de série são as mesmas).
    """
    fut = slice(mercado.meses.index(corte) + 1, None)
    novo = {}
    for nome in ("bruto", "ex_dividendo", "ajustado"):
        a = getattr(mercado, nome).copy()
        a[fut] = a[fut] * _fator(rng, a[fut].shape)
        novo[nome] = a
    com_preco = np.isfinite(mercado.bruto[fut]) & (mercado.bruto[fut] > 0)
    inventado = (rng.random(com_preco.shape) < 0.03) & com_preco
    for nome in ("provento_ex", "provento_ex_bruto", "provento_com"):
        a = getattr(mercado, nome).copy()
        bloco = a[fut] * _fator(rng, a[fut].shape)
        a[fut] = np.where(inventado, bloco + 0.02 * np.nan_to_num(mercado.bruto[fut]), bloco)
        novo[nome] = a
    if mercado.fator_ir_jcp is not None:
        a = mercado.fator_ir_jcp.copy()
        a[fut] = a[fut] * rng.uniform(0.8, 1.0, size=a[fut].shape)
        novo["fator_ir_jcp"] = a
    return dataclasses.replace(mercado, **novo)


def _dem_perturbado(dem, ifin, decisao_corte, rng):
    """
    Todo exercício com `DATA_DISPONIVEL` na decisão de t ou depois: valores × fator aleatório (10% com o sinal
    trocado), 20% com o formato trocado para banco, `DATA_DISPONIVEL` empurrada até 400 dias; o mesmo no PL/dívida
    dos Indicadores Financeiros desses balanços; e 40 exercícios inventados (dezembro de 2027) divulgados depois da
    decisão de t (a grade de exercícios cresce).
    """
    d = dem.copy()
    fut = (pd.to_datetime(d["DATA_DISPONIVEL"]) >= decisao_corte).to_numpy()
    n = int(fut.sum())
    for c in NUMERICAS_DEM:
        d.loc[fut, c] = d.loc[fut, c].to_numpy() * _fator(rng, n) * np.where(rng.random(n) < 0.1, -1.0, 1.0)
    d.loc[fut, "Format"] = np.where(rng.random(n) < 0.2, valor_justo.FORMATO_BANCO, d.loc[fut, "Format"].astype(object))
    d.loc[fut, "DATA_DISPONIVEL"] = d.loc[fut, "DATA_DISPONIVEL"].to_numpy() + rng.integers(0, 400, n).astype("timedelta64[D]")
    chaves = set(zip(dem.loc[fut, "TICKER"], dem.loc[fut, "DATA_BALANCO"]))
    f = ifin.copy()
    fut_i = np.array([(a, b) in chaves for a, b in zip(f["TICKER"], f["DATA_BALANCO"])], dtype=bool)
    for c in ("TtDebtGr", "TtNetDebt"):
        f.loc[fut_i, c] = f.loc[fut_i, c].to_numpy() * _fator(rng, int(fut_i.sum()))
    tickers = rng.choice(d["TICKER"].unique(), size=40, replace=False)
    bal = pd.Timestamp("2027-12-31")
    falsos = pd.DataFrame({"TICKER": tickers, "DATA_BALANCO": bal, "DATA_DISPONIVEL": decisao_corte + pd.Timedelta(days=1),
                           "Format": d["Format"].mode().iloc[0]})
    for c in NUMERICAS_DEM:
        falsos[c] = rng.normal(1e9, 5e8, size=len(tickers))
    falsos_i = pd.DataFrame({"TICKER": tickers, "DATA_BALANCO": bal, "TtDebtGr": 1e9, "TtNetDebt": 5e8})
    d = pd.concat([d, falsos.astype({"DATA_BALANCO": d["DATA_BALANCO"].dtype, "DATA_DISPONIVEL": d["DATA_DISPONIVEL"].dtype})],
                  ignore_index=True)
    f = pd.concat([f, falsos_i.astype({"DATA_BALANCO": f["DATA_BALANCO"].dtype})], ignore_index=True)
    d["TICKER"] = d["TICKER"].astype(str)
    f["TICKER"] = f["TICKER"].astype(str)
    return d, f


def _premissas_perturbadas(p, corte: str, rng):
    """Premissas dos meses depois de `corte`: juro real, g, IPCA, o mês de IPCA de referência (o próprio mês) e a data."""
    p = p.copy()
    fut = p.index > corte
    n = int(fut.sum())
    p.loc[fut, "juro_real_10a"] = p.loc[fut, "juro_real_10a"].to_numpy() + rng.normal(0.0, 0.03, n)
    p.loc[fut, "g_longo_prazo"] = rng.uniform(-0.02, 0.05, n)
    p.loc[fut, "ipca_indice"] = p.loc[fut, "ipca_indice"].to_numpy() * _fator(rng, n)
    p["ipca_mes_ref_divulgado"] = p["ipca_mes_ref_divulgado"].astype(str)
    p.loc[fut, "ipca_mes_ref_divulgado"] = p.index[fut].to_numpy()  # o próprio mês, ainda não divulgado: o pior caso
    p.loc[fut, "data_decisao"] = pd.to_datetime(p.loc[fut, "data_decisao"]) - pd.Timedelta(days=3)
    return p


def _insumos_perturbados(ctx, brutos, corte: str, rng):
    dec = _decisoes(brutos, ctx.periodos)[ctx.periodos.index(corte)]
    mercado = _mercado_perturbado(ctx.mercado, corte, rng)
    dem, ifin = _dem_perturbado(brutos["dem"], brutos["ifin"], dec, rng)
    prem = _premissas_perturbadas(brutos["premissas"], corte, rng)
    beta = brutos["beta"].copy()
    fut_b = (beta["MES"] > corte).to_numpy()
    beta.loc[fut_b, "BETA"] = beta.loc[fut_b, "BETA"].to_numpy() * _fator(rng, int(fut_b.sum()))
    base = brutos["base"].copy()
    fut_q = (base["MES"] > corte).to_numpy()
    base.loc[fut_q, "QTD__QTD_ACOES_VIGENTE"] = base.loc[fut_q, "QTD__QTD_ACOES_VIGENTE"].to_numpy() * _fator(rng, int(fut_q.sum()))
    base.loc[fut_q, "DATA_DECISAO"] = base.loc[fut_q, "DATA_DECISAO"] - pd.Timedelta(days=3)

    def demonstrativos(colunas):
        assert list(colunas) == list(valor_justo.COLUNAS_DEM)
        return dem[["TICKER", "DATA_BALANCO", "DATA_DISPONIVEL"] + list(colunas)].copy()

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(data_io, "load_premissas_mercado", lambda: prem.copy())
        mp.setattr(data_io, "load_demonstrativos", demonstrativos)
        mp.setattr(data_io, "load_beta_mensal", lambda: beta.copy())
        mp.setattr(valor_justo, "_ler_ifin", lambda: ifin.copy())
        ins = valor_justo.preparar_insumos(mercado, ctx.tickers, ctx.periodos, base)
    return ins, mercado


@pytest.fixture(scope="module")
def perturbados(ctx, brutos):
    """Por data de corte: os insumos do valor justo e o mercado montados sobre o dado perturbado depois dela."""
    return {corte: _insumos_perturbados(ctx, brutos, corte, np.random.default_rng(100 + i))
            for i, corte in enumerate(DATAS_CORTE)}


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_dado_do_futuro_nao_muda_o_valor_combinado_ate_t(ctx, perturbados, corte):
    """
    Viés de dado do futuro na avaliação. Perturbado depois de t: preços (as 3 séries) e proventos dos meses > t; todo
    exercício (demonstrativo e indicadores financeiros) com `DATA_DISPONIVEL` ≥ a decisão de t, mais exercícios
    inventados; premissas de mercado (juro real, g, IPCA, mês de referência do IPCA, data de decisão), beta e
    quantidade de ações dos meses > t. Não perturbado: o cadastro (estático por desenho, nº150) e os eventos
    estruturais (a guarda da nº172 olha o mês vizinho do evento). Até t, todos os insumos do valor justo, os 3
    métodos do núcleo e o combinado (k, ordem, D, L, valores, grupo e candidata das duas seleções) ficam bit a bit.
    """
    ins_p, _ = perturbados[corte]
    ins = ctx._valor_justo["insumos"]
    t = ctx.periodos.index(corte)
    a, b = _campos_insumos(ins), _campos_insumos(ins_p)
    mudou = [k for k in a if not _iguais(None if a[k] is None else np.asarray(a[k])[: t + 1],
                                        None if b[k] is None else np.asarray(b[k])[: t + 1])]
    assert not mudou, f"insumos até {corte} mudaram com dado posterior: {mudou}"
    assert _iguais(ins.holding, ins_p.holding)
    # a perturbação chegou ao futuro (o teste tem poder)
    for k in ("preco", "q", "juro_real", "janela.LL", "vigente.PL", "dividendo_liquido"):
        assert not _iguais(np.asarray(a[k])[t + 1:], np.asarray(b[k])[t + 1:]), f"{k} não foi perturbado depois de {corte}"

    # os métodos e o combinado numa janela de 24 meses em volta de t (12 até t, 12 perturbados depois)
    linhas = np.arange(max(0, t - 11), min(len(ctx.periodos), t + 13))
    vj_p = valor_justo.calcular(_fatiar(ins_p, linhas), metodos=valor_justo.NUCLEO)
    vc_p = valor_justo.combinar(vj_p)
    vj, vc = ctx.valor_justo(), ctx.valor_combinado()
    ate = linhas <= t
    mudou = [f"{m}.{c}" for m in valor_justo.NUCLEO for c in valor_justo.CENARIOS_VJ
             if not _iguais(vj_p.valores[m][c][ate], vj.valores[m][c][linhas[ate]])]
    mudou += [f"{m}.aplicavel" for m in valor_justo.NUCLEO if not _iguais(vj_p.aplicavel[m][ate], vj.aplicavel[m][linhas[ate]])]
    cp, co = _campos_combinado(vc_p), _campos_combinado(vc)
    mudou += [f"combinado.{k}" for k in co if not _iguais(cp[k][ate], co[k][linhas[ate]])]
    assert not mudou, f"valor justo ou combinado até {corte} mudou com dado posterior: {mudou}"
    assert not _iguais(cp["valores.base"][~ate], co["valores.base"][linhas[~ate]]), "o futuro não mudou o combinado"


def _combinado_embaralhado(vc, t: int, preco_futuro: np.ndarray, rng):
    """O `ValorCombinado` com todos os meses depois de t trocados por lixo aleatório (k, ordem, D, L, valores, preço)."""
    fut = slice(t + 1, None)
    forma = vc.k[fut].shape
    k = vc.k.copy()
    k[fut] = rng.integers(0, 4, forma)
    aval = k >= 2
    ordem = vc.em_ordem.copy()
    ordem[fut] = aval[fut] & (rng.random(forma) < 0.7)
    preco = vc.preco.copy()
    preco[fut] = preco_futuro[fut]
    valores = {}
    for c, v in vc.valores.items():
        a = v.copy()
        a[fut] = np.where(aval[fut], np.nan_to_num(preco[fut], nan=10.0) * rng.uniform(0.3, 3.0, forma), np.nan)
        valores[c] = a
    div, lar = vc.divergencia.copy(), vc.largura.copy()
    div[fut] = np.where(aval[fut], rng.uniform(1.0, 5.0, forma), np.nan)
    lar[fut] = np.where(aval[fut], rng.uniform(0.0, 2.0, forma), np.nan)
    return dataclasses.replace(vc, k=k, avaliavel=aval, em_ordem=ordem, valores=valores, divergencia=div, largura=lar,
                               preco=preco)


def _comparar_ate(r0, r1, periodos, t) -> list[str]:
    """O que difere entre duas trajetórias até o mês t (inclusive): colunas do histórico, posições, alvo, vendas."""
    per = periodos[: t + 1]
    falhas = [f"historico {d}" for d in _difs(r0.historico.loc[per], r1.historico.loc[per])]
    falhas += [f"holdings {p}" for p in per if r0.holdings_por_periodo.get(p) != r1.holdings_por_periodo.get(p)]
    falhas += [f"alvo {p}" for p in per if r0.selecionados_por_periodo.get(p) != r1.selecionados_por_periodo.get(p)]
    if [v for v in r0.vendas if v["periodo"] <= per[-1]] != [v for v in r1.vendas if v["periodo"] <= per[-1]]:
        falhas.append("vendas")
    return falhas


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_dado_do_futuro_nao_muda_as_decisoes_do_motor_ate_t(ctx, perturbados, corte):
    """
    Viés de dado do futuro no motor. Depois de t: o painel do motor montado do mercado perturbado (preço e provento),
    o valor combinado trocado por lixo (k, ordem, D, L, valores e preço do sinal), o universo sorteado e o CDI
    sorteado. Até t, a trajetória do I (alvo, vendas, posições e todas as colunas do histórico) fica bit a bit, na
    variante principal no cenário principal e na sem confiança com venda no V_otim no mensal.
    """
    t = ctx.periodos.index(corte)
    _, mercado_p = perturbados[corte]
    rng = np.random.default_rng(200 + t)
    vc = ctx.valor_combinado()
    linhas = [mercado_p.meses.index(p) for p in ctx.periodos]
    vc_p = _combinado_embaralhado(vc, t, mercado_p.bruto[linhas], rng)
    esc = ctx.mascara(apenas_escolhidos=True)
    esc_p = esc.copy()
    esc_p[t + 1:] = rng.random(esc_p[t + 1:].shape) < 0.3
    falhas = []
    for (venda, conf), cen in ((("base", True), CEN_Q), (("otimista", False), CEN_M)):
        dados, m, kw = _argumentos(ctx, cen)
        dados_p = portfolio.construir_dados_vetorizados(mercado_p, ctx.periodos[0], cen[1], ctx.cfg.deslistagem)
        assert dados_p.periodos == dados.periodos and dados_p.tickers == dados.tickers
        cdi_p = kw["remunerar_caixa_cdi"].copy()
        cdi_p[t + 1:] = rng.uniform(0.0, 0.03, len(cdi_p) - t - 1)
        r0 = portfolio.simular_carteira_tese(dados, esc, tese.decisor_combinado(vc, venda, conf), ctx.cfg.n, m,
                                             ctx.cfg.seed_base, **kw)
        r1 = portfolio.simular_carteira_tese(dados_p, esc_p, tese.decisor_combinado(vc_p, venda, conf), ctx.cfg.n, m,
                                             ctx.cfg.seed_base, **{**kw, "remunerar_caixa_cdi": cdi_p})
        falhas += [f"{cen[0]}/{venda}: {x}" for x in _comparar_ate(r0, r1, ctx.periodos, t)]
        assert _difs(r0.historico, r1.historico), "a perturbação não mudou nada depois de t (teste sem poder)"
    assert not falhas, f"decisões até {corte} mudaram com dado posterior: {falhas[:10]}"


# ---------------------------------------------------------------------------
# 2. DATA_DISPONIVEL, IPCA divulgado e premissas do mês
# ---------------------------------------------------------------------------


def test_2_exercicios_da_janela_divulgados_antes_da_decisao(ctx, brutos):
    """
    Viés de usar o balanço antes de ele ser público. Em todos os (mês, ticker, exercício) da janela de normalização
    — os 5 exercícios e o anterior de cada um (PL, dívida e capital de abertura) — a `DATA_DISPONIVEL` é estritamente
    anterior à decisão do mês (a data que `preparar_insumos` usa); o exercício final é o mais novo já divulgado; e a
    decisão de cada mês cai no próprio mês. (Se essa data é o último pregão, é o teste seguinte.)
    """
    ins = ctx._valor_justo["insumos"]
    dec = _decisoes(brutos, ctx.periodos)
    assert [d.strftime("%Y-%m") for d in dec] == list(ctx.periodos)

    dem = brutos["dem"]
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    dez = dem[(pd.to_datetime(dem["DATA_BALANCO"]).dt.month == 12) & dem["TICKER"].isin(pos)]
    anos = pd.to_datetime(dez["DATA_BALANCO"]).dt.year.to_numpy()
    a0, a1 = int(anos.min()), int(anos.max())
    nunca = np.iinfo(np.int64).max
    disp = np.full((len(ctx.tickers), a1 - a0 + 1), nunca, dtype=np.int64)
    disp[dez["TICKER"].map(pos).to_numpy(), anos - a0] = (
        pd.to_datetime(dez["DATA_DISPONIVEL"]).to_numpy().astype("datetime64[ns]").astype(np.int64))
    dec_ns = dec.to_numpy().astype("datetime64[ns]").astype(np.int64)
    J = ins.janela
    ano_final = J["ANO_FINAL"]
    j_final = valor_justo.JANELA_ANOS - 1

    usado = np.isfinite(J["F"])
    assert usado.any()
    for c in valor_justo.CAMPOS_ANUAIS:
        assert not (np.isfinite(J[c]) & ~usado).any(), f"{c} com valor fora de exercício divulgado"
    tt, kk, jj = np.nonzero(usado)
    ano = ano_final[tt, kk] - j_final + jj
    assert ((ano >= a0) & (ano <= a1)).all()
    tarde = disp[kk, ano - a0] >= dec_ns[tt]
    assert not tarde.any(), f"{int(tarde.sum())} exercícios usados antes da DATA_DISPONIVEL"

    usado_ant = np.isfinite(J["F_ANT"])
    for c in ("PL_ANT", "DB_ANT", "DL_ANT", "MI_ANT"):
        assert not (np.isfinite(J[c]) & ~usado_ant).any(), c
    tt, kk, jj = np.nonzero(usado_ant)
    ano = ano_final[tt, kk] - j_final + jj - 1
    tarde = disp[kk, ano - a0] >= dec_ns[tt]
    assert not tarde.any(), f"{int(tarde.sum())} exercícios anteriores usados antes da DATA_DISPONIVEL"

    # o exercício final é o mais novo já divulgado na decisão (nem do futuro, nem atrasado)
    Y = disp.shape[1]
    for k in range(len(ctx.tickers)):
        pub = disp[k][None, :] < dec_ns[:, None]
        maior = np.where(pub.any(axis=1), a0 + (Y - 1 - np.argmax(pub[:, ::-1], axis=1)), -1)
        assert np.array_equal(maior, ano_final[:, k]), ctx.tickers[k]


def _ultimo_pregao(periodos) -> pd.DatetimeIndex:
    """
    O último pregão da B3 de cada mês, lido à parte do motor: o último dia do mês com negócio no COTAHIST (conferido
    igual ao último dia com o Ibovespa nos 300 meses); o fechamento da decisão. Lê só a data das linhas de cada ano.
    """
    datas = set()
    for ano in sorted({int(p[:4]) for p in periodos}):
        with open(data_io.DATA_DIR / "B3_COTAHIST" / f"COTAHIST_A{ano}.TXT", encoding="latin1") as f:
            for linha in f:
                if linha.startswith("01"):
                    datas.add(linha[2:10])
    dias = pd.DatetimeIndex(pd.to_datetime(sorted(datas), format="%Y%m%d"))
    ultimo = pd.Series(dias, index=dias).groupby(dias.strftime("%Y-%m")).max()
    return pd.DatetimeIndex(ultimo.reindex(list(periodos)).to_numpy()).as_unit("ns")


def test_2_decisao_do_valor_justo_e_o_ultimo_pregao_do_mes(ctx, brutos):
    """
    Viés de dado do futuro de poucos dias. A decisão é no fechamento do último dia útil do mês (nº147, nº150), e o
    preço do sinal é o desse fechamento; um balanço só entra se divulgado estritamente antes da data de decisão. A
    data que `valor_justo.preparar_insumos` usa (a `DATA_DECISAO` da base final, com as premissas só na falta) tem de
    ser esse último pregão, que é a `data_decisao` das premissas (o último dia do CDI no mês). ACHADO: em 8 dos 300
    meses a `DATA_DECISAO` da base final é um feriado da B3 (Sexta-Feira Santa, Carnaval, Corpus Christi), 1 a 4 dias
    depois do último pregão; os balanços divulgados no último pregão e no feriado entram na decisão daquele
    fechamento.
    """
    dec = _decisoes(brutos, ctx.periodos)
    pregao = _ultimo_pregao(ctx.periodos)
    errados = [f"{m}: {d.date()} (último pregão {p.date()})" for m, d, p in zip(ctx.periodos, dec, pregao) if d != p]
    assert not errados, f"decisão do valor justo fora do último pregão em {len(errados)} meses: {errados}"


def test_2_valor_combinado_igual_com_a_decisao_no_ultimo_pregao(ctx, brutos):
    """
    O efeito do achado anterior no I: com a data de decisão trocada pelo último pregão (a base final com a
    `DATA_DECISAO` das premissas), o valor combinado (k, ordem, D, L, valores, grupo e candidata) e as decisões das 4
    variantes nos dois cenários (alvo e vendas de cada rodada) teriam de ser os mesmos. Os meses sem a diferença de
    data são conferidos inteiros nos insumos; nos meses com a diferença, os métodos são refeitos só naquelas linhas
    (o cálculo é mês a mês, `test_2_valor_combinado_de_um_mes_so_depende_do_mes`). Sem retorno: só k, grupo,
    candidata, alvo e vendas.
    """
    prem = brutos["premissas"]
    base = brutos["base"].copy()
    base["DATA_DECISAO"] = pd.to_datetime(base["MES"].map(prem["data_decisao"])).astype(base["DATA_DECISAO"].dtype)
    ins2 = valor_justo.preparar_insumos(ctx.mercado, ctx.tickers, ctx.periodos, base)
    ins, vj, vc = ctx._valor_justo["insumos"], ctx.valor_justo(), ctx.valor_combinado()
    dec, pregao = _decisoes(brutos, ctx.periodos), _ultimo_pregao(ctx.periodos)
    linhas = np.array([t for t in range(len(ctx.periodos)) if dec[t] != pregao[t]], dtype=int)
    outras = np.setdiff1d(np.arange(len(ctx.periodos)), linhas)
    a, b = _campos_insumos(ins), _campos_insumos(ins2)
    assert [k for k in a if not _iguais(np.asarray(a[k])[outras], np.asarray(b[k])[outras])] == []
    if not len(linhas):
        return
    vj_l = valor_justo.calcular(_fatiar(ins2, linhas), metodos=valor_justo.NUCLEO)
    vj2 = valor_justo.ValoresJustos(
        periodos=list(vj.periodos), tickers=list(vj.tickers), preco=vj.preco,
        valores={m: {c: vj.valores[m][c].copy() for c in valor_justo.CENARIOS_VJ} for m in valor_justo.NUCLEO},
        aplicavel={m: vj.aplicavel[m].copy() for m in valor_justo.NUCLEO})
    for m in valor_justo.NUCLEO:
        for c in valor_justo.CENARIOS_VJ:
            vj2.valores[m][c][linhas] = vj_l.valores[m][c]
        vj2.aplicavel[m][linhas] = vj_l.aplicavel[m]
    vc2 = valor_justo.combinar(vj2)
    esc = ctx.mascara(apenas_escolhidos=True)
    c1, c2 = _campos_combinado(vc), _campos_combinado(vc2)
    falhas = []
    for k in c1:
        x, y = np.asarray(c1[k]), np.asarray(c2[k])
        igual = (x == y) | (np.isnan(x) & np.isnan(y)) if x.dtype.kind == "f" else (x == y)
        n = int((~igual & esc).sum())
        if n:
            falhas.append(f"combinado.{k}: {n} empresa-mês do universo")
    for cen in CENARIOS:
        dados, m, kw = _argumentos(ctx, cen)
        for venda in tese.VENDAS:
            for conf in (True, False):
                r1 = portfolio.simular_carteira_tese(dados, esc, tese.decisor_combinado(vc, venda, conf), ctx.cfg.n, m,
                                                     ctx.cfg.seed_base, **kw)
                r2 = portfolio.simular_carteira_tese(dados, esc, tese.decisor_combinado(vc2, venda, conf), ctx.cfg.n, m,
                                                     ctx.cfg.seed_base, **kw)
                difere = [p for p in ctx.periodos if r1.selecionados_por_periodo[p] != r2.selecionados_por_periodo[p]]
                v1 = {(x["periodo"], x["ticker"], x["motivo"]) for x in r1.vendas}
                v2 = {(x["periodo"], x["ticker"], x["motivo"]) for x in r2.vendas}
                if difere or v1 != v2:
                    falhas.append(f"{cen[0]}_{cen[1]} venda {venda} {'com' if conf else 'sem'} confiança: alvo em "
                                  f"{difere[:3]} ({len(difere)} rodadas), {len(v1 ^ v2)} vendas")
    assert not falhas, f"meses com decisão em feriado {[ctx.periodos[t] for t in linhas]}: {falhas}"


def test_2_balanco_vigente_so_com_o_ja_divulgado(ctx, brutos):
    """
    Viés de usar o balanço vigente antes de público. Refeito à mão em 3.000 (mês, ticker) sorteados: PL, minoritários,
    dívida bruta e líquida vigentes são os do balanço de maior data entre os divulgados estritamente antes da decisão
    (nº147); sem nenhum divulgado, NaN.
    """
    ins = ctx._valor_justo["insumos"]
    dec = _decisoes(brutos, ctx.periodos)
    d = brutos["dem"].merge(brutos["ifin"], on=["TICKER", "DATA_BALANCO"], how="left")
    d["PL"] = d["Stock Eq Par"].fillna(d["Stock Eq Total"])
    d["DATA_DISPONIVEL"] = pd.to_datetime(d["DATA_DISPONIVEL"])
    grupos = {tk: g for tk, g in d.groupby("TICKER")}
    rng = np.random.default_rng(1)
    T, K = ins.preco.shape
    falhas = []
    for t, k in zip(rng.integers(0, T, 3000), rng.integers(0, K, 3000)):
        g = grupos.get(ctx.tickers[k])
        ja = None if g is None else g[g["DATA_DISPONIVEL"] < dec[t]]
        for campo, col in (("PL", "PL"), ("MI", "MinInt"), ("DB", "TtDebtGr"), ("DL", "TtNetDebt")):
            esperado = np.nan if ja is None or ja.empty else float(ja.loc[ja["DATA_BALANCO"].idxmax(), col])
            if not _iguais(ins.vigente[campo][t, k], esperado):
                falhas.append((ctx.periodos[t], ctx.tickers[k], campo))
    assert not falhas, falhas[:10]


def test_2_ipca_de_referencia_ja_divulgado_e_usado_na_correcao(ctx, brutos):
    """
    Viés de usar o IPCA antes de divulgado. O mês de IPCA de referência de cada decisão é anterior ao mês e a data de
    divulgação dele é ≤ a decisão; a correção de cada exercício para R$ do mês usa o IPCA desse mês de referência; e
    os 5 blocos de proventos de 12 meses, refeitos à mão em 600 (mês, ticker), só usam proventos com data-ex até o mês
    e IPCA até o mês anterior a cada data-ex.
    """
    prem = brutos["premissas"]
    ins = ctx._valor_justo["insumos"]
    dec = _decisoes(brutos, ctx.periodos)
    ref = prem.loc[ctx.periodos, "ipca_mes_ref_divulgado"].astype(str).to_numpy()
    assert (ref < np.array(ctx.periodos)).all()
    divulgacao = pd.to_datetime(prem.loc[ref, "ipca_data_divulgacao"]).to_numpy().astype("datetime64[ns]")
    assert (divulgacao <= dec.to_numpy().astype("datetime64[ns]")).all()

    ipca = prem["ipca_indice"]
    J = ins.janela
    i_ref = ipca.loc[ref].to_numpy(dtype=float)
    tt, kk, jj = np.nonzero(np.isfinite(J["F"]))
    ano = J["ANO_FINAL"][tt, kk] - (valor_justo.JANELA_ANOS - 1) + jj
    dez = ipca.reindex([f"{a}-12" for a in ano]).to_numpy(dtype=float)
    assert bool(np.allclose(J["F"][tt, kk, jj], i_ref[tt] / dez, rtol=1e-12, atol=0.0)), "o fator do IPCA não é o do mês de referência"

    mer = ctx.mercado
    razao = portfolio.razao_base_ajustada(mer)
    i_ant = np.array([ipca.get(str(pd.Period(m, freq="M") - 1), np.nan) for m in mer.meses], dtype=float)
    rng = np.random.default_rng(3)
    T, K = ins.preco.shape
    falhas = []
    for t, k in zip(rng.integers(0, T, 600), rng.integers(0, K, 600)):
        tm = mer.meses.index(ctx.periodos[t])
        for nome, prov in (("liquido", mer.provento_ex), ("bruto", mer.provento_ex_bruto)):
            with np.errstate(invalid="ignore", divide="ignore"):
                x = np.nan_to_num(prov[: tm + 1, k] * np.nan_to_num(razao[: tm + 1, k]) / i_ant[: tm + 1])
                escala = float(np.abs(x).sum()) * i_ref[t] / razao[tm, k]  # o motor soma por diferença de acumulados
            for j in range(valor_justo.BLOCOS_PROVENTO):
                fim = tm - 12 * (valor_justo.BLOCOS_PROVENTO - 1 - j)
                soma = float(x[fim - 11: fim + 1].sum())  # só data-ex até o mês da decisão
                with np.errstate(invalid="ignore", divide="ignore"):
                    esperado = soma * i_ref[t] / razao[tm, k]
                obtido = (ins.dividendo_liquido if nome == "liquido" else ins.dividendo_bruto)[t, k, j]
                if np.isnan(esperado) or np.isnan(obtido):
                    ok = bool(np.isnan(esperado) and np.isnan(obtido))
                else:
                    ok = abs(obtido - esperado) <= 1e-9 * abs(esperado) + 1e-12 * max(escala, 1e-300)
                if not ok:
                    falhas.append((ctx.periodos[t], ctx.tickers[k], j, nome))
    assert not falhas, falhas[:10]


def test_2_premissas_de_mercado_do_proprio_mes_e_focus_ja_publicado(ctx):
    """
    Viés de usar a premissa de mercado de outro mês ou um Focus ainda não publicado. O juro real e o g de longo prazo
    de cada mês do valor justo são os da linha daquele mês das premissas (point-in-time da extração, nº215); no I
    (2001+) o g vem sempre do Focus, com a pesquisa publicada até a decisão; nos meses de juro real "Selic − Focus" a
    expectativa de IPCA também foi publicada até a decisão.
    """
    ins = ctx._valor_justo["insumos"]
    p = pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH)
    p["mes"] = p["mes"].astype(str)
    p = p.set_index("mes").loc[ctx.periodos]
    assert _iguais(ins.juro_real, p["juro_real_10a"].to_numpy(dtype=float))
    assert _iguais(ins.g_focus, p["g_longo_prazo"].to_numpy(dtype=float))
    dec = pd.to_datetime(p["data_decisao"])
    g_val = pd.to_datetime(p["g_data_validade"])
    assert g_val.notna().all() and (p["origem_g"] == "Focus BCB").all()
    assert (g_val <= dec).all()
    assert (pd.to_datetime(p["g_data_pesquisa"]) < g_val).all()
    assert (p["g_ano_usado"].astype(int) <= dec.dt.year + 4).all()
    focus = (p["origem_juro_real"] == "Selic - Focus BCB").to_numpy()
    assert focus.any()
    v = pd.to_datetime(p["ipca_esperado_data_validade"])[focus]
    assert v.notna().all() and (v <= dec[focus]).all()
    ntnb = (p["origem_juro_real"] == "NTN-B").to_numpy()
    assert _iguais(p["juro_real_10a"].to_numpy(dtype=float)[ntnb], p["juro_real_ntnb"].to_numpy(dtype=float)[ntnb])


def test_2_valor_combinado_de_um_mes_so_depende_do_mes(ctx):
    """
    Viés de misturar meses (um mês do valor justo ou do combinado lendo a linha de outro). Os métodos do núcleo
    calculados só sobre 30 meses sorteados, fora de ordem, e o combinado de todos os meses embaralhados dão,
    bit a bit, as linhas correspondentes do cálculo inteiro.
    """
    ins, vj, vc = ctx._valor_justo["insumos"], ctx.valor_justo(), ctx.valor_combinado()
    rng = np.random.default_rng(2)
    T = len(ctx.periodos)
    linhas = rng.permutation(T)[:30]
    vj_s = valor_justo.calcular(_fatiar(ins, linhas), metodos=valor_justo.NUCLEO)
    mudou = [f"{m}.{c}" for m in valor_justo.NUCLEO for c in valor_justo.CENARIOS_VJ
             if not _iguais(vj_s.valores[m][c], vj.valores[m][c][linhas])]
    mudou += [f"{m}.aplicavel" for m in valor_justo.NUCLEO if not _iguais(vj_s.aplicavel[m], vj.aplicavel[m][linhas])]
    cs, co = _campos_combinado(valor_justo.combinar(vj_s)), _campos_combinado(vc)
    mudou += [f"combinado.{k}" for k in co if not _iguais(cs[k], co[k][linhas])]
    perm = rng.permutation(T)
    vj_p = valor_justo.ValoresJustos(
        periodos=[ctx.periodos[i] for i in perm], tickers=list(vj.tickers), preco=vj.preco[perm],
        valores={m: {c: vj.valores[m][c][perm] for c in valor_justo.CENARIOS_VJ} for m in valor_justo.NUCLEO},
        aplicavel={m: vj.aplicavel[m][perm] for m in valor_justo.NUCLEO})
    cp = _campos_combinado(valor_justo.combinar(vj_p))
    mudou += [f"embaralhado.{k}" for k in co if not _iguais(cp[k], co[k][perm])]
    assert not mudou, mudou


# ---------------------------------------------------------------------------
# 3. Universo point-in-time e fim de série
# ---------------------------------------------------------------------------


def test_3_universo_grupo_e_candidatas_do_i_tem_empresas_que_deixam_de_existir(ctx):
    """
    Viés de sobrevivência. O universo do I (NEFIN, 1 classe por empresa) e, dentro dele, o grupo elegível e as
    candidatas das duas seleções têm empresas cuja série de preço acaba antes de 2025-12 — inclusive deslistagens de
    verdade (tipo c da nº180, perda total) — e o universo nunca tem ticker fora da vida de preço.
    """
    vc, esc, mer = ctx.valor_combinado(), ctx.mascara(apenas_escolhidos=True), ctx.mercado
    saiu = mer.ultimo_mes < mer.meses.index(ctx.cfg.periodo_fim)
    tipo = dict(zip(mer.saidas["TICKER"], mer.saidas["TIPO"]))

    def deslistadas(m):
        return [ctx.tickers[k] for k in np.flatnonzero(m.any(axis=0)) if saiu[k]]

    for nome, m in (("universo", esc), ("grupo com confiança", esc & vc.grupo(True)),
                    ("grupo sem confiança", esc & vc.grupo(False)), ("candidatas com confiança", esc & vc.candidata(True)),
                    ("candidatas sem confiança", esc & vc.candidata(False))):
        lista = deslistadas(m)
        assert lista, f"{nome}: só sobreviventes"
        assert any(tipo.get(tk) == deslistagem.DESLISTADO for tk in lista), f"{nome}: nenhuma deslistagem de verdade"
    for tr in ("nenhum", "acao", "carteira"):
        assert not (esc & ~ctx.dados(tr).presente).any()


def test_3_fim_de_serie_nas_trajetorias_do_i(ctx, rodadas):
    """
    Viés de sobrevivência no motor. Nas 4 variantes do I, nos dois cenários: toda posição cuja série acaba sai no mês
    seguinte ao último preço, ignorando o prazo da tese, pelo tipo da nº180 — outra classe da mesma empresa: venda ao
    último preço (valor = unidades × último preço); deslistagem de verdade: perda total —; nenhuma posição fica depois
    do fim da série; e há pelo menos uma saída de cada tipo (o teste não é vazio).
    """
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per = ctx.periodos
    total = defaultdict(int)
    falhas = []
    for (chave, cen), r in rodadas.items():
        if chave not in CHAVES_I:
            continue
        dados = ctx.dados(cen[1])
        hp, h = r.ilustrativa.holdings_por_periodo, r.ilustrativa.historico
        reg = {(v["periodo"], v["ticker"]): v for v in r.ilustrativa.vendas if v["motivo"] in ("fim_de_serie", "perda_total")}
        esperadas = {}
        for t in range(1, len(per)):
            for tk, u in hp[per[t - 1]].items():
                if not dados.presente[t, pos[tk]]:
                    esperadas[(per[t], tk)] = (t, pos[tk], u)
            falhas += [f"{chave} {per[t]} {tk}: posição depois do fim da série" for tk in hp[per[t]] if not dados.presente[t, pos[tk]]]
        assert (h["saida_migrada_periodo"] == 0).all()  # nenhuma renomeação no dado (nº180: 0 eventos)
        if set(reg) != set(esperadas):
            falhas.append(f"{chave} {cen[0]}: saídas registradas ≠ esperadas")
            continue
        for chave_s, (t, k, u) in esperadas.items():
            v = reg[chave_s]
            if dados.tipo_saida[k] in (deslistagem.OUTRA_CLASSE, deslistagem.RENOMEADO):
                ok = v["motivo"] == "fim_de_serie" and bool(np.isclose(v["valor"], u * dados.preco[t - 1, k], rtol=1e-12, atol=0.0))
            else:
                ok = v["motivo"] == "perda_total" and v["valor"] == 0.0
            if not ok:
                falhas.append(f"{chave} {chave_s}: tratamento do fim de série")
            total[v["motivo"]] += 1
    assert not falhas, falhas[:10]
    assert total["fim_de_serie"] > 0 and total["perda_total"] > 0


# ---------------------------------------------------------------------------
# 4. A CX: o grupo e a regra de caixa da variante
# ---------------------------------------------------------------------------


def test_4_mascara_da_cx_e_o_universo_com_o_grupo_da_variante(ctx, variantes):
    """
    Viés da régua: a `CX` de cada uma das 4 variantes sorteia exatamente onde a variante pode comprar — universo
    (1 classe por empresa) & grupo elegível da variante (k ≥ 2, ordem e, com confiança, D ≤ 3 e L ≤ 1) — e a variante
    tem o mesmo universo e esse mesmo grupo como filtro de compra.
    """
    vc, esc = ctx.valor_combinado(), ctx.mascara(apenas_escolhidos=True)
    for chave in CHAVES_I:
        v, cx = variantes[chave], variantes["CX_" + chave]
        conf = v.selecao == "com_confianca"
        assert cx.espelho_de == chave and cx.selecao == v.selecao and cx.mecanismo == "tese"
        assert np.array_equal(cx.mascara(ctx), esc & vc.grupo(conf)), chave
        assert np.array_equal(v.mascara(ctx), esc), chave
        assert np.array_equal(v.selecionar(ctx).filtro_compra, vc.grupo(conf)), chave
    assert not np.array_equal(vc.grupo(True), vc.grupo(False))


@pytest.mark.parametrize("cen", CENARIOS)
def test_4_cx_segue_a_agenda_da_variante_e_sorteia_so_no_grupo(ctx, variantes, rodadas, cen):
    """
    Viés da régua: a `CX` copia da trajetória da variante (mesmo cenário, N e aporte) as vendas por regra, as posições
    depois da rodada e a fração do caixa investida, e só abre posição no grupo da variante. Em 3 sementes: em cada
    rodada a fração é a da agenda, o número de vendas é o da agenda (limitado às posições com negócio), as novas
    estão no grupo, fora da carteira, e completam as posições da agenda até onde o grupo deixa; nas rodadas em que
    tudo é comprável, o número de posições é o da agenda; e toda posição aberta num mês estava no grupo nesse mês.
    Também pelo caminho de produção (`rodar_variante`, 3 simulações).
    """
    f, tr, cu, ap = cen
    dados, m, kw = _argumentos(ctx, cen)
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per = ctx.periodos
    falhas = []
    for chave in CHAVES_I:
        h = rodadas[(chave, cen)].ilustrativa.historico
        agenda = ctx._agendas[(chave, f, tr, ctx.cfg.n, cu, ap)]
        assert np.array_equal(agenda.vendas, h["vendas_regra_periodo"].to_numpy())
        assert np.array_equal(agenda.posicoes, h["n_ativos_carteira"].to_numpy())
        assert _iguais(agenda.fracao, h["fracao_investida_periodo"].to_numpy(dtype=float))
        mascara = variantes["CX_" + chave].mascara(ctx)
        viaveis = 0
        for s in range(3):
            g = Gravador(tese.DecisorEspelho(agenda))
            rc = portfolio.simular_carteira_tese(dados, mascara, g, ctx.cfg.n, m, ctx.cfg.seed_base + s, **kw)
            hc = rc.historico
            for reg in g.rodadas:
                t = reg["t"]
                vend = [i for i, _ in reg["vender"]]
                com_negocio = [i for i in reg["abertas"] if dados.preco_negociado[t, i]]
                ficam = [i for i in reg["abertas"] if i not in vend]
                novas = reg["alvo"][len(ficam):]
                pool = mascara[t] & (dados.preco[t] > 0)
                pool[reg["abertas"]] = False
                falta = int(agenda.posicoes[t]) - len(ficam)
                if not (len(vend) == min(int(agenda.vendas[t]), len(com_negocio)) and set(vend) <= set(com_negocio)
                        and reg["fracao"] == agenda.fracao[t] and reg["alvo"][: len(ficam)] == ficam
                        and all(pool[i] for i in novas) and len(set(novas)) == len(novas)
                        and len(novas) == (min(falta, int(pool.sum())) if falta > 0 else 0)
                        and int(hc["vendas_regra_periodo"].iloc[t]) == len(vend)):
                    falhas.append(f"{chave} s{s} {per[t]}: rodada fora da agenda")
                if (falta >= 0 and int(pool.sum()) >= falta and int(hc["ordens_sem_valor_periodo"].iloc[t]) == 0
                        and (falta == 0 or hc["fracao_investida_periodo"].iloc[t] > 0)):
                    viaveis += 1
                    if int(hc["n_ativos_carteira"].iloc[t]) != int(agenda.posicoes[t]):
                        falhas.append(f"{chave} s{s} {per[t]}: posições ≠ agenda")
            for t in range(1, len(per)):
                novas = set(rc.holdings_por_periodo[per[t]]) - set(rc.holdings_por_periodo[per[t - 1]])
                falhas += [f"{chave} s{s} {per[t]} {tk}: aberta fora do grupo" for tk in novas if not mascara[t, pos[tk]]]
        assert viaveis > 0, chave
        rp = _rodar(ctx, variantes["CX_" + chave], cen, n_sims=3)
        assert rp.n_sims == 3
        hp = rp.ilustrativa.holdings_por_periodo
        for t in range(1, len(per)):
            novas = set(hp[per[t]]) - set(hp[per[t - 1]])
            falhas += [f"{chave} produção {per[t]} {tk}: aberta fora do grupo" for tk in novas if not mascara[t, pos[tk]]]
    assert not falhas, falhas[:10]


# ---------------------------------------------------------------------------
# 5. Custos, imposto e quota: os do H
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cen", (CEN_Q, ("M", "acao", "corretagem", 4000.0)))
def test_5_i_e_h_no_mesmo_motor_com_os_mesmos_custos_imposto_e_cdi(ctx, variantes, cen):
    """
    Viés de custo diferente entre o I e o H. `rodar_variante` chama o mesmo `portfolio.simular_carteira_tese` para as
    variantes do I, do H e do H_ord, com o mesmo painel (o mesmo objeto), o mesmo universo, N, aporte, semente,
    alíquota, tratamento do provento, CDI do caixa, calendário de rodadas e corretagem; só o decisor muda.
    """
    original = portfolio.simular_carteira_tese
    assinatura = inspect.signature(original)
    chamadas: list = []

    def espiao(*args, **kwargs):
        chamadas.append(assinatura.bind(*args, **kwargs).arguments)
        return original(*args, **kwargs)

    por_variante = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(portfolio, "simular_carteira_tese", espiao)
        for chave in ("H_LR", "COM_CONFIANCA", "SEM_CONFIANCA_OTIM", "H_DCF_OTIM", "HORD_LR"):
            chamadas.clear()
            _rodar(ctx, variantes[chave], cen)
            por_variante[chave] = list(chamadas)
    ref = por_variante["H_LR"]
    assert len(ref) == 2  # o Monte Carlo de 1 simulação e a trajetória ilustrativa
    falhas = []
    for chave, cs in por_variante.items():
        if len(cs) != len(ref):
            falhas.append(f"{chave}: chamadas")
            continue
        for a, b in zip(cs, ref):
            if set(a) != set(b):
                falhas.append(f"{chave}: argumentos")
                continue
            for nome in a:
                if nome == "selecionar":
                    continue
                if nome == "dados":
                    igual = a[nome] is b[nome]
                elif isinstance(a[nome], np.ndarray):
                    igual = _iguais(a[nome], b[nome])
                elif isinstance(a[nome], tuple):  # o custo do caixa (nº298): (taxa mensal, saldo isento)
                    igual = isinstance(b[nome], tuple) and all(_iguais(x, y) for x, y in zip(a[nome], b[nome]))
                else:
                    igual = a[nome] == b[nome]
                if not igual:
                    falhas.append(f"{chave}: {nome}")
    assert not falhas, falhas


@pytest.mark.parametrize("cen", CENARIOS)
def test_5_identidade_da_quota_com_o_custo_medido_no_instante(ctx, rodadas, cen):
    """
    Viés de medida da quota (custo contado duas vezes ou contra a base errada). Na trajetória do I: (i) V(t) =
    V_antes(t) + aporte(t); (ii) a quota que `rodar_variante` devolve é a da nº227, refeita aqui num laço próprio:
    r(t) = [(V_antes(t) + c(t)) / V(t−1)] · [V(t) / (V(t) + c(t))] − 1, c = corretagem + imposto do mês; (iii) V_antes(t)
    + c(t) é o valor de mercado do que havia em t−1, refeito à mão: unidades × fator × preço de t, a saída por fim de
    série ao último preço (perda total = 0), o caixa com o CDI do mês e, no `carteira`, o provento. Só identidades;
    nenhum valor é impresso.
    """
    dados = ctx.dados(cen[1])
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per = ctx.periodos
    cdi = ctx.cdi().to_numpy()
    custo_cx = portfolio.custo_caixa_do_cenario(per, cen[2])
    reinvestir = cen[1] == "carteira"
    for chave in ("COM_CONFIANCA", "SEM_CONFIANCA_OTIM"):
        r = rodadas[(chave, cen)]
        h = r.ilustrativa.historico
        V, Va, ap = (h[c].to_numpy(dtype=float) for c in ("valor_carteira", "valor_antes_aporte", "aporte_periodo"))
        c = (h["corretagem_periodo"].fillna(0.0) + h["imposto_pago_periodo"].fillna(0.0)).to_numpy(dtype=float)
        escala = max(1.0, float(np.abs(V).max()))
        ok_i = bool(np.abs(V - Va - ap).max() <= 1e-9 * escala)
        assert ok_i, f"{chave}: V − V_antes ≠ aporte"
        q = np.ones(len(per))
        for t in range(1, len(per)):
            if V[t - 1] == 0:
                ret = 0.0
            else:
                fator = V[t] / (V[t] + c[t]) if (c[t] != 0 and V[t] + c[t] > 0) else 1.0
                ret = (Va[t] + c[t]) / V[t - 1] * fator - 1.0
            q[t] = q[t - 1] * (1.0 + ret)
        ok_ii = bool(np.allclose(r.quota["mediana"].to_numpy(dtype=float), q, rtol=1e-12, atol=0.0))
        assert ok_ii, f"{chave}: a quota não é a da nº227"
        caixa, div = h["caixa_ocioso_fim_periodo"].to_numpy(dtype=float), h["dividendos_periodo"].to_numpy(dtype=float)
        meses_errados = []
        for t in range(1, len(per)):
            mercado_t = div_t = 0.0
            for tk, u in r.ilustrativa.holdings_por_periodo[per[t - 1]].items():
                k = pos[tk]
                if dados.presente[t, k]:
                    uu = u * dados.fator_continuidade[t, k]
                    mercado_t += uu * dados.preco[t, k]
                    div_t += uu * dados.dividendo_por_acao[t, k]
                elif dados.tipo_saida[k] in (deslistagem.OUTRA_CLASSE, deslistagem.RENOMEADO):
                    mercado_t += u * dados.preco[t - 1, k]
                elif dados.resgate_capital is not None:  # a perda total recebe o resgate que a base registra (nº298)
                    mercado_t += u * dados.resgate_capital[k]
                    div_t += u * dados.resgate_provento[k]
            # o caixa rende o CDI e, com corretagem, paga o carregamento do CDI investível (nº298)
            taxa_cx, isento = (custo_cx[0][t], custo_cx[1][t]) if custo_cx is not None else (0.0, 0.0)
            caixa_t = (caixa[t - 1] * (1.0 + cdi[t]) - taxa_cx * max(0.0, caixa[t - 1] - isento)
                       if caixa[t - 1] > 0 else caixa[t - 1])
            esperado = mercado_t + caixa_t + (div_t if reinvestir else 0.0)
            tol = 1e-9 * max(1.0, abs(esperado))
            if abs(Va[t] + c[t] - esperado) > tol or abs(div[t] - div_t) > tol:
                meses_errados.append(per[t])
        assert not meses_errados, f"{chave}: V_antes + custo ≠ valor de mercado em {meses_errados[:5]}"
        if cen[2] == "corretagem":
            assert (c > 0).any()


# ---------------------------------------------------------------------------
# 6. O H reproduz bit a bit (o código de antes do I)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def head(tmp_path_factory):
    """O `src/engine` do HEAD (o código que exportou o H, antes do I) importado como o pacote `engine_head`."""
    try:
        tar_bytes = subprocess.run(["git", "-C", str(RAIZ), "archive", "--format=tar", "HEAD", "src/engine"],
                                   capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as erro:
        pytest.skip(f"git archive indisponível: {erro}")
    destino = tmp_path_factory.mktemp("engine_head") / "src"
    pacote = destino / "engine_head"
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as tar:
        for membro in tar.getmembers():
            if membro.isfile():
                alvo = pacote / Path(membro.name).relative_to("src/engine")
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_bytes(tar.extractfile(membro).read())
    sys.path.insert(0, str(destino))
    try:
        mods = {nome: importlib.import_module(f"engine_head.{nome}")
                for nome in ("data_io", "config", "custos", "portfolio", "tese", "valor_justo", "estudo")}
        dio = mods["data_io"]
        antiga = dio.REPO_ROOT
        for nome, valor in list(vars(dio).items()):  # o dado é o mesmo: os caminhos apontam para o data/ do repositório
            if isinstance(valor, Path) and valor.is_relative_to(antiga):
                setattr(dio, nome, RAIZ / valor.relative_to(antiga))
        assert dio.BASE_FINAL_PATH == data_io.BASE_FINAL_PATH
        yield SimpleNamespace(**mods)
    finally:
        sys.path.remove(str(destino))
        for nome in [n for n in sys.modules if n == "engine_head" or n.startswith("engine_head.")]:
            del sys.modules[nome]


@pytest.fixture(scope="module")
def contextos_h(ctx, head):
    """
    (atual, HEAD) com o `config.yaml` do H. O atual reaproveita o universo, o mercado e o valor justo do contexto do I
    (mesmo código, mesmos parâmetros, conferidos abaixo); o do HEAD é montado do zero pelo código do HEAD (o núcleo).
    """
    cfg_atual = config.ConfigBacktest.carregar_yaml(CONFIG_H)
    for campo in ("periodo_inicio", "periodo_fim", "histerese_liquidez", "deslistagem", "n", "aporte_anual", "seed_base",
                  "aliquota_ganho_capital", "remunerar_caixa_cdi", "dedupe_empresa", "mecanismo_carteira"):
        assert getattr(cfg_atual, campo) == getattr(ctx.cfg, campo), campo
    assert cfg_atual.extra.get("inicio_metricas") == ctx.cfg.extra.get("inicio_metricas")
    atual = dataclasses.replace(ctx, cfg=cfg_atual, _agendas={}, _valor_combinado={})
    cfg_head = head.config.ConfigBacktest.carregar_yaml(CONFIG_H)
    antigo = head.estudo.preparar_contexto(cfg_head)
    base = head.data_io.load_base_final(["QTD__QTD_ACOES_VIGENTE"], fim=cfg_head.periodo_fim)
    # o código do HEAD lê a data de decisão da base final, que em 8 feriados e em todo dezembro cai depois do último
    # pregão da B3 (o achado 1 desta auditoria e a revisão V1, corrigidos na nº235): para isolar o efeito do I sobre o
    # H, o HEAD recebe exatamente a data de decisão do código atual; o efeito da correção em si está medido na nº235
    atual.valor_justo()
    decisoes = pd.Series(atual._valor_justo["insumos"].extra["decisoes"], index=atual.periodos)
    no_periodo = base["MES"].isin(decisoes.index)
    base.loc[no_periodo, "DATA_DECISAO"] = pd.to_datetime(base.loc[no_periodo, "MES"].map(decisoes)).astype(
        base["DATA_DECISAO"].dtype)
    # e a quantidade de ações só depois de divulgada na decisão (a revisão V1, corrigida na nº235): o HEAD recebe a base
    # com a quantidade apagada onde o código atual a tira (sem tirar a linha, que leva a data de decisão do mês: em
    # 2001-12, 2005-12 e 2007-12 toda quantidade tem a data estimada de 29/12, não antes do último pregão), e o resto
    # do cálculo da quantidade é o dele
    base_qtd = data_io.load_base_final(["QTD__QTD_ACOES_VIGENTE", "QTD__DATA_DISPONIVEL"], fim=cfg_head.periodo_fim)
    base_qtd = valor_justo.quantidade_ja_divulgada(base_qtd, data_io.load_premissas_mercado(), valor_justo.ultimo_pregao_por_mes())
    chave = ["TICKER_ECONOMATICA", "MES"]
    fica = base.set_index(chave).index.isin(base_qtd.set_index(chave).index)
    base.loc[~fica, "QTD__QTD_ACOES_VIGENTE"] = np.nan
    ins = head.valor_justo.preparar_insumos(antigo.mercado, antigo.tickers, antigo.periodos, base)
    antigo._valor_justo["insumos"] = ins
    antigo._valor_justo[False] = head.valor_justo.calcular(ins, metodos=head.valor_justo.NUCLEO)
    return atual, antigo


def test_6_valor_justo_e_painel_do_h_iguais_aos_do_codigo_de_antes_do_i(contextos_h):
    """
    Viés de o I ter mudado o H por baixo: o universo, o painel do motor (3 tratamentos), os insumos do valor justo e
    os 3 métodos do núcleo (valores e aplicabilidade) do código atual são, bit a bit, os do HEAD.
    """
    atual, antigo = contextos_h
    assert atual.periodos == antigo.periodos and atual.tickers == antigo.tickers
    assert np.array_equal(atual.mascara(apenas_escolhidos=True), antigo.mascara(apenas_escolhidos=True))
    a, b = _campos_insumos(atual._valor_justo["insumos"]), _campos_insumos(antigo._valor_justo["insumos"])
    assert [k for k in a if not _iguais(a[k], b[k])] == []
    va, vb = atual.valor_justo(), antigo.valor_justo()
    difs = [f"{m}.{c}" for m in valor_justo.NUCLEO for c in valor_justo.CENARIOS_VJ
            if not _iguais(va.valores[m][c], vb.valores[m][c])]
    difs += [f"{m}.aplicavel" for m in valor_justo.NUCLEO if not _iguais(va.aplicavel[m], vb.aplicavel[m])]
    assert not difs, difs
    for tr in ("nenhum", "acao", "carteira"):
        da, db = atual.dados(tr), antigo.dados(tr)
        campos = ("presente", "preco", "dividendo_por_acao", "fator_continuidade", "preco_negociado", "tipo_saida", "sucessor")
        assert [c for c in campos if not _iguais(getattr(da, c), getattr(db, c))] == [], tr


CENARIOS_H = (("Q", "carteira", "bruto", 4000.0), ("Q", "carteira", "corretagem", 12000.0),
              ("M", "nenhum", "bruto", 4000.0), ("M", "acao", "corretagem", 4000.0))


@pytest.mark.parametrize("cen", CENARIOS_H)
def test_6_h_reproduz_bit_a_bit_o_codigo_de_antes_do_i(contextos_h, head, cen):
    """
    Viés de o I ter mudado o H por baixo (o H é régua e referência do I): LR, Gordon e DCF, venda no V_base e no
    V_otim, rodados por `rodar_variante` no código atual e no do HEAD dão a mesma trajetória bit a bit — histórico,
    posições, alvo, vendas, posições abertas no fim, quota, valor, métricas operacionais e CAGR das simulações.
    """
    atual, antigo = contextos_h
    f, tr, cu, ap = cen
    falhas = []
    for metodo in valor_justo.NUCLEO:
        for venda in tese.VENDAS:
            ra = estudo.rodar_variante(atual, estudo.variante_tese(metodo, venda), f, tr, atual.cfg.n, custo=cu, aporte=ap)
            rb = head.estudo.rodar_variante(antigo, head.estudo.variante_tese(metodo, venda), f, tr, antigo.cfg.n,
                                            custo=cu, aporte=ap)
            nome = f"{metodo}/{venda}"
            ia, ib = ra.ilustrativa, rb.ilustrativa
            falhas += [f"{nome}: historico {d}" for d in _difs(_sem_coluna_k(ia.historico, ib.historico), ib.historico)]
            falhas += [f"{nome}: quota {d}" for d in _difs(ra.quota, rb.quota)]
            falhas += [f"{nome}: valor {d}" for d in _difs(ra.valor, rb.valor)]
            for campo in ("holdings_por_periodo", "selecionados_por_periodo", "vendas", "compra_das_abertas"):
                if getattr(ia, campo) != getattr(ib, campo):
                    falhas.append(f"{nome}: {campo}")
            if not _dict_igual(_sem_chave_k(ra.operacional, rb.operacional), rb.operacional):
                falhas.append(f"{nome}: operacional")
            if not _iguais(ra.cagr_sims, rb.cagr_sims):
                falhas.append(f"{nome}: cagr_sims")
    assert not falhas, falhas


@pytest.mark.parametrize("cen", CENARIOS)
def test_6_filtro_de_compra_todo_verdadeiro_ou_none_e_o_h_do_head(contextos_h, head, cen):
    """
    Viés de o filtro de compra do I/H_ord vazar para o H: o `DecisorTese` atual com `filtro_compra=None` e com o
    filtro todo verdadeiro dá, bit a bit, a trajetória do `DecisorTese` do HEAD (que não tem filtro), no motor de cada
    código, para LR com venda no V_base e DCF com venda no V_otim.
    """
    atual, antigo = contextos_h
    f, tr, cu, ap = cen
    dados_a, m, kw = _argumentos(atual, cen)
    kw_b = {**kw, "corretagem": head.custos.corretagem_do_custo(cu), "remunerar_caixa_cdi": antigo.cdi().to_numpy(),
            "rebalancear": head.portfolio.calendario_rodadas(antigo.periodos, f)}
    falhas = []
    for metodo, venda in (("LR", "base"), ("DCF", "otimista")):
        va, vb = atual.valor_justo(), antigo.valor_justo()

        def args(v, teto):
            vals = v.valores[metodo]
            return dict(v_cons=vals["conservador"], v_base=vals["base"], v_venda=vals["otimista" if venda == "otimista" else "base"],
                        aplicavel=v.aplicavel[metodo], preco_sinal=v.preco, teto_margem=teto)

        trajetorias = {}
        for nome, filtro in (("None", None), ("verdadeiro", np.ones(va.preco.shape, dtype=bool))):
            trajetorias[nome] = portfolio.simular_carteira_tese(
                dados_a, atual.mascara(apenas_escolhidos=True),
                tese.DecisorTese(**args(va, valor_justo.TETO_MARGEM), filtro_compra=filtro), atual.cfg.n, m, atual.cfg.seed_base, **kw)
        trajetorias["HEAD"] = head.portfolio.simular_carteira_tese(
            antigo.dados(tr), antigo.mascara(apenas_escolhidos=True), head.tese.DecisorTese(**args(vb, head.valor_justo.TETO_MARGEM)),
            antigo.cfg.n, m, antigo.cfg.seed_base, **kw_b)
        ref = trajetorias["HEAD"]
        for nome in ("None", "verdadeiro"):
            r = trajetorias[nome]
            falhas += [f"{metodo}/{venda} {nome}: {d}" for d in _difs(_sem_coluna_k(r.historico, ref.historico), ref.historico)]
            for campo in ("holdings_por_periodo", "selecionados_por_periodo", "vendas"):
                if getattr(r, campo) != getattr(ref, campo):
                    falhas.append(f"{metodo}/{venda} {nome}: {campo}")
    assert not falhas, falhas


# ---------------------------------------------------------------------------
# 7. Nenhuma compra com os cenários fora de ordem
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cen", CENARIOS)
def test_7_nenhuma_compra_com_os_cenarios_fora_de_ordem(ctx, variantes, rodadas, cen):
    """
    Viés de comprar com os cenários invertidos (a nº231). Nas 4 variantes do I e nas 6 do H_ord: todo alvo de rodada
    (as posições que recebem caixa) está, no mês, no universo, no grupo da variante (I) ou com os 3 cenários do método
    em ordem (H_ord), e é candidata (P < V_cons, margem ≤ 90%); no I com confiança, também D ≤ 3 e L ≤ 1; e toda
    abertura e todo reforço (unidades que crescem além do fator de continuidade) está no alvo daquele mês. Toda
    variante compra alguma coisa (o teste não é vazio).
    """
    vc, vj, esc = ctx.valor_combinado(), ctx.valor_justo(), ctx.mascara(apenas_escolhidos=True)
    dados = ctx.dados(cen[1])
    per = ctx.periodos
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    rod = portfolio.calendario_rodadas(per, cen[0])
    falhas = []
    for chave in CHAVES_I + CHAVES_HORD:
        v, r = variantes[chave], rodadas[(chave, cen)]
        conf = v.selecao == "com_confianca"
        if v.selecao:
            filtro, cand = vc.grupo(conf), vc.candidata(conf)
        else:
            filtro, cand = vj.em_ordem(v.metodo), vj.candidata(v.metodo)
        hp, sel, h = r.ilustrativa.holdings_por_periodo, r.ilustrativa.selecionados_por_periodo, r.ilustrativa.historico
        compras = 0
        for t, p in enumerate(per):
            alvo = [pos[tk] for tk in sel[p]]
            if alvo and not rod[t]:
                falhas.append(f"{chave} {p}: alvo fora de rodada")
            for k in alvo:
                if not (filtro[t, k] and cand[t, k] and esc[t, k]):
                    falhas.append(f"{chave} {p} {ctx.tickers[k]}: alvo fora do grupo/ordem")
                if conf and not (vc.divergencia[t, k] <= vc.limite_divergencia and vc.largura[t, k] <= vc.limite_largura):
                    falhas.append(f"{chave} {p} {ctx.tickers[k]}: alvo com D > 3 ou L > 1")
            antes = hp[per[t - 1]] if t else {}
            for tk, u in hp[p].items():
                k = pos[tk]
                if u > antes.get(tk, 0.0) * dados.fator_continuidade[t, k] * (1.0 + 1e-12):
                    compras += 1
                    if tk not in sel[p] and h["saida_migrada_periodo"].iloc[t] == 0:
                        falhas.append(f"{chave} {p} {tk}: compra fora do alvo")
        if compras == 0:
            falhas.append(f"{chave}: nenhuma compra")
    assert not falhas, falhas[:10]


def test_7_o_teste_de_ordem_pega_o_h_sem_ordem(ctx, variantes):
    """O poder do teste anterior: o LR do H (sem a ordem na compra) põe no alvo empresa com os cenários invertidos (nº231)."""
    r = _rodar(ctx, variantes["H_LR"], CEN_Q)
    em_ordem = ctx.valor_justo().em_ordem("LR")
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    fora = sum(1 for t, p in enumerate(ctx.periodos) for tk in r.ilustrativa.selecionados_por_periodo[p]
               if not em_ordem[t, pos[tk]])
    assert fora > 0


# ---------------------------------------------------------------------------
# 8. Outros vieses achados na leitura do código
# ---------------------------------------------------------------------------


def test_8_margem_com_o_preco_bruto_do_proprio_mes(ctx, variantes):
    """
    Viés do preço da margem: as séries ex-dividendo e ajustada da Economatica são reescritas para trás pelos eventos
    posteriores; comparar o V (point-in-time, por ação na quantidade vigente) com elas seria usar o futuro. O preço do
    sinal do I, do H e do H_ord é o bruto do próprio mês (nº159), nas linhas contíguas do mercado, e a margem do
    decisor do I é 1 − P_bruto/V_cons,I onde avaliável e com negócio.
    """
    vc, mer = ctx.valor_combinado(), ctx.mercado
    linhas = [mer.meses.index(p) for p in ctx.periodos]
    assert linhas == list(range(linhas[0], linhas[0] + len(linhas)))
    bruto = mer.bruto[linhas]
    assert _iguais(vc.preco, bruto) and _iguais(ctx._valor_justo["insumos"].preco, bruto)
    assert not _iguais(bruto, mer.ajustado[linhas]) and not _iguais(bruto, mer.ex_dividendo[linhas])
    dec = variantes["COM_CONFIANCA"].selecionar(ctx)
    with np.errstate(invalid="ignore", divide="ignore"):
        esperado = np.where(vc.avaliavel & (bruto > 0), 1.0 - bruto / vc.valores["conservador"], np.nan)
    assert _iguais(dec.preco_sinal, bruto) and _iguais(dec.margem, esperado)
    for chave in ("H_LR", "HORD_DCF", "H_GORDON_OTIM"):
        assert _iguais(variantes[chave].selecionar(ctx).preco_sinal, bruto), chave


def test_8_matrizes_alinhadas_ao_motor_e_universo_so_com_negocio(ctx):
    """
    Viés de desalinhamento (um mês deslocado entre o sinal e o painel do motor seria olhar um mês à frente) e de
    compra a preço carregado: o valor combinado, os insumos e o painel dos 3 tratamentos têm os mesmos meses e tickers;
    o universo só tem ticker com negócio no mês e dentro da vida de preço; e os tickers estão em ordem alfabética (o
    empate pela ordem do ticker, seção 4 do METODO, é alfabético).
    """
    vc, ins, esc = ctx.valor_combinado(), ctx._valor_justo["insumos"], ctx.mascara(apenas_escolhidos=True)
    for tr in ("nenhum", "acao", "carteira"):
        d = ctx.dados(tr)
        assert d.periodos == vc.periodos == ins.periodos == list(ctx.periodos)
        assert d.tickers == vc.tickers == ins.tickers == list(ctx.tickers)
        assert not (esc & ~d.preco_negociado).any() and not (esc & ~d.presente).any()
    assert esc.shape == vc.k.shape
    assert list(ctx.tickers) == sorted(ctx.tickers)


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_8_cx_nao_le_a_agenda_depois_de_t(ctx, variantes, rodadas, corte):
    """
    Viés de a régua ler a trajetória da variante adiante: com a agenda da variante principal trocada por lixo depois
    de t (vendas, posições e fração), a `CX` com a mesma semente faz, até t, as mesmas rodadas e a mesma trajetória
    bit a bit; depois de t, muda (o teste tem poder).
    """
    f, tr, cu, ap = CEN_Q
    agenda = ctx._agendas[("COM_CONFIANCA", f, tr, ctx.cfg.n, cu, ap)]
    t = ctx.periodos.index(corte)
    rng = np.random.default_rng(300 + t)
    lixo = tese.Agenda(vendas=agenda.vendas.copy(), posicoes=agenda.posicoes.copy(), fracao=agenda.fracao.copy())
    resto = len(lixo.vendas) - t - 1
    lixo.vendas[t + 1:] = rng.integers(0, 5, resto)
    lixo.posicoes[t + 1:] = rng.integers(0, ctx.cfg.n + 1, resto)
    lixo.fracao[t + 1:] = rng.random(resto)
    dados, m, kw = _argumentos(ctx, CEN_Q)
    mascara = variantes["CX_COM_CONFIANCA"].mascara(ctx)
    falhas = []
    for s in range(2):
        g0, g1 = Gravador(tese.DecisorEspelho(agenda)), Gravador(tese.DecisorEspelho(lixo))
        r0 = portfolio.simular_carteira_tese(dados, mascara, g0, ctx.cfg.n, m, ctx.cfg.seed_base + s, **kw)
        r1 = portfolio.simular_carteira_tese(dados, mascara, g1, ctx.cfg.n, m, ctx.cfg.seed_base + s, **kw)
        falhas += [f"s{s}: {x}" for x in _comparar_ate(r0, r1, ctx.periodos, t)]
        if [x for x in g0.rodadas if x["t"] <= t] != [x for x in g1.rodadas if x["t"] <= t]:
            falhas.append(f"s{s}: rodadas")
        assert _difs(r0.historico, r1.historico), "o lixo na agenda não mudou nada (teste sem poder)"
    assert not falhas, falhas[:10]


@pytest.mark.parametrize("cen", CENARIOS)
def test_8_decisao_de_cada_rodada_refeita_a_mao(ctx, variantes, rodadas, cen):
    """
    Viés na ordem das operações, no prazo, na prioridade, no empate e no preço da venda. Nas 4 variantes do I, cada
    rodada é refeita aqui só com as matrizes do mês e as posições do mês anterior: o fim de série sai antes; a tese
    realizada (k ≥ 2 e P ≥ V_venda,I do mês) vende sempre; a quebrada (k < 2 ou V_base,I < V_cons,I do mês da 1ª
    compra) só com 12 meses ou mais desde a 1ª compra; a venda é ao preço do mês, por inteiro; o alvo é as abertas
    que seguem candidatas mais as novas candidatas (fora da carteira e fora das vendidas na rodada) pela maior margem
    e, no empate, pela ordem do ticker, até N. Vendas e alvo do motor têm de ser exatamente esses.
    """
    vc, esc = ctx.valor_combinado(), ctx.mascara(apenas_escolhidos=True)
    dados = ctx.dados(cen[1])
    per = ctx.periodos
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    rod = portfolio.calendario_rodadas(per, cen[0])
    N = ctx.cfg.n
    margem, bruto = vc.margem(), vc.preco
    v_cons, v_base = vc.valores["conservador"], vc.valores["base"]
    falhas = []
    for chave in CHAVES_I:
        v, r = variantes[chave], rodadas[(chave, cen)]
        conf = v.selecao == "com_confianca"
        v_venda = vc.valores["otimista" if v.venda == "otimista" else "base"]
        cand = vc.candidata(conf) & esc
        hp, sel = r.ilustrativa.holdings_por_periodo, r.ilustrativa.selecionados_por_periodo
        vendas = defaultdict(dict)
        for x in r.ilustrativa.vendas:
            if x["motivo"] in ("realizada", "quebrada"):
                vendas[x["periodo"]][x["ticker"]] = x
        abertura: dict[str, int] = {}
        n_quebradas = 0
        for t, p in enumerate(per):
            antes = hp[per[t - 1]] if t else {}
            for tk in list(abertura):
                if tk not in antes or not dados.presente[t, pos[tk]]:
                    abertura.pop(tk)
            abertas = sorted(pos[tk] for tk in antes if dados.presente[t, pos[tk]])
            if rod[t]:
                vender = []
                for i in abertas:
                    tk = ctx.tickers[i]
                    if vc.avaliavel[t, i] and bruto[t, i] > 0 and np.isfinite(v_venda[t, i]) and bruto[t, i] >= v_venda[t, i]:
                        vender.append((i, "realizada"))
                    elif t - abertura[tk] >= tese.PERMANENCIA_QUEBRADA_MESES and (
                            not vc.avaliavel[t, i] or v_base[t, i] < v_cons[abertura[tk], i]):
                        vender.append((i, "quebrada"))
                saem = {i for i, _ in vender if dados.preco_negociado[t, i]}
                esperadas = {ctx.tickers[i]: mot for i, mot in vender if i in saem}
                if {tk: x["motivo"] for tk, x in vendas[p].items()} != esperadas:
                    falhas.append(f"{chave} {p}: vendas")
                for tk, x in vendas[p].items():
                    k = pos[tk]
                    ok = bool(np.isclose(x["valor"], antes[tk] * dados.fator_continuidade[t, k] * dados.preco[t, k],
                                         rtol=1e-12, atol=0.0))
                    if not ok:
                        falhas.append(f"{chave} {p} {tk}: venda fora do preço do mês")
                    n_quebradas += x["motivo"] == "quebrada"
                vendidas = {i for i, _ in vender}
                ficam = [i for i in abertas if i not in saem]
                c = cand[t] & (dados.preco[t] > 0)
                mantidas = [i for i in ficam if c[i]]
                novas = [int(i) for i in np.flatnonzero(c) if int(i) not in ficam and int(i) not in vendidas]
                novas = sorted(novas, key=lambda i: (-margem[t, i], i))[: max(0, N - len(ficam))]
                if [ctx.tickers[i] for i in mantidas + novas] != sel[p]:
                    falhas.append(f"{chave} {p}: alvo")
            elif sel[p] or vendas[p]:
                falhas.append(f"{chave} {p}: decisão fora de rodada")
            for tk in hp[p]:
                abertura.setdefault(tk, t)
        if n_quebradas == 0:
            falhas.append(f"{chave}: nenhuma tese quebrada (o prazo não foi exercitado)")
    assert not falhas, falhas[:10]


@pytest.mark.parametrize("cen", CENARIOS)
def test_8_nenhuma_compra_em_mes_sem_negocio(ctx, variantes, rodadas, cen):
    """
    Viés de comprar a preço carregado (o painel do motor repete o último preço no mês sem negócio): nas 4 variantes
    do I e nas `CX` delas (3 sementes), nenhuma abertura nem reforço acontece em mês sem negócio do ticker.
    """
    dados = ctx.dados(cen[1])
    per = ctx.periodos
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    falhas = []
    for chave in CHAVES_I:
        trajetorias = [("variante", rodadas[(chave, cen)].ilustrativa)]
        f, tr, cu, ap = cen
        agenda = ctx._agendas[(chave, f, tr, ctx.cfg.n, cu, ap)]
        _, m, kw = _argumentos(ctx, cen)
        mascara = variantes["CX_" + chave].mascara(ctx)
        for s in range(3):
            trajetorias.append((f"CX s{s}", portfolio.simular_carteira_tese(
                dados, mascara, tese.DecisorEspelho(agenda), ctx.cfg.n, m, ctx.cfg.seed_base + s, **kw)))
        for nome, r in trajetorias:
            hp = r.holdings_por_periodo
            for t in range(1, len(per)):
                antes = hp[per[t - 1]]
                for tk, u in hp[per[t]].items():
                    k = pos[tk]
                    if u > antes.get(tk, 0.0) * dados.fator_continuidade[t, k] * (1.0 + 1e-12) and not dados.preco_negociado[t, k]:
                        falhas.append(f"{chave} {nome} {per[t]} {tk}")
    assert not falhas, falhas[:10]


def test_8_cx_nao_reforca_posicao_sem_negocio_no_mes_sintetico():
    """
    O achado 2 desta auditoria (risco da régua CX herdado do H, nº224; corrigido na nº235): a CX tem uma posição; no
    mês seguinte o papel fica sem negócio (preço carregado), a agenda manda manter 1 posição e investir todo o caixa; a
    régua não compra mais unidades a esse preço (falhava antes da correção: o `DecisorEspelho` punha no alvo toda
    posição que ficava, com ou sem negócio no mês).
    """
    preco = np.array([[10.0, 20.0], [10.0, 20.0], [11.0, 21.0]])
    negociado = np.array([[True, True], [False, True], [True, True]])
    d = dados_sinteticos(preco, preco_negociado=negociado)
    agenda = tese.Agenda(vendas=np.zeros(3, dtype=int), posicoes=np.array([1, 1, 1]), fracao=np.ones(3))
    universo = np.array([[True, False], [False, False], [False, False]])
    r = portfolio.simular_carteira_tese(d, universo, tese.DecisorEspelho(agenda), n=1, m=100.0, seed=0, guardar_holdings=True)
    assert r.holdings_por_periodo["P1"]["T0"] == r.holdings_por_periodo["P0"]["T0"]
