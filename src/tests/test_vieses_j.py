"""
Auditoria de vieses do Estudo J (agente V3; `cases/J_qualidade/METODO.md`, nº244), feita por quem não escreveu o
código. Um grupo de testes por viés:

1. dado do futuro: tudo o que vem depois de t é perturbado (exercícios divulgados no último pregão de t ou depois,
   quantidade, β, premissas, CDI, preços e proventos), e nada até t muda — insumos, sinais, avaliável, score e
   aprovada das 6 estratégias, e as decisões da regra principal, da "nunca vende" e da CX;
2. point-in-time das datas: decisão no último pregão, exercício t = o maior já divulgado, nenhum exercício da janela
   de 7 depois da decisão, quantidade de dezembro do exercício, rf do ano do exercício, ke e β do mês;
3. sobrevivência: o universo, as avaliáveis e as aprovadas têm empresas que deixam de existir, e o fim de série
   (nº180) é tratado nas trajetórias de todas as réguas;
4. a régua CX: a agenda da mesma simulação, o grupo avaliável, a mesma semente, sem ler a agenda adiante; o A_ref e a
   "nunca vende" nunca vendem;
5. custos: o mesmo motor e os mesmos argumentos (corretagem, alíquota, CDI, dividendo), a corretagem de cada ordem e o
   imposto de 15% com compensação refeitos à mão, e a identidade da quota com o custo medido no instante (nº227);
6. regras: só compra aprovada, com negócio, no universo; venda só depois de 12 meses e sempre que a regra manda;
   carteira ≤ N; peso ≤ 1/N na compra; bancos e seguradoras nunca comprados;
7. outros: sorteio uniforme (a ordem dos tickers não pesa), o sinal de um mês só depende do mês, alinhamento, a janela
   principal do config.

R3: nenhum teste lê `results/` nem imprime quota, CAGR, patrimônio ou retorno; as asserções comparam decisões,
posições, contagens, datas e identidades, e as mensagens nomeiam colunas, meses e tickers, nunca valores. Precisa de
`data/` (marcador `dados`).
"""
from __future__ import annotations

import inspect
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from engine import (config, custos, data_io, deslistagem, estudo, metrics, portfolio, qualidade, selection, tese, units,
                    valor_justo)

pytestmark = pytest.mark.dados

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_J = RAIZ / "cases" / "J_qualidade" / "config.yaml"
CEN_Q = ("Q", "carteira", "corretagem", 12000.0)  # o cenário principal (nº219, nº244)
CEN_M = ("M", "acao", "corretagem", 4000.0)
CENARIOS = (CEN_Q, CEN_M)
# um dezembro (pregão 28/12/2018), um feriado no fim do mês (Sexta-Feira Santa 29/03/2024) e um mês comum
DATAS_CORTE = ("2018-12", "2024-03", "2002-12")  # um dezembro, a Sexta-Feira Santa e um dezembro antes de 2004 (nº247)
ESTRATEGIAS = qualidade.ESTRATEGIAS
SEMENTES = (0, 1)  # somadas à seed_base
NUMERICAS_DEM = [c for c in qualidade.COLUNAS_DEM if c != "Format"]


# ---------------------------------------------------------------------------
# Auxiliares (nenhum imprime valor)
# ---------------------------------------------------------------------------


def _iguais(a, b) -> bool:
    """Igualdade bit a bit, NaN = NaN, para arrays de número, booleano, data ou texto."""
    if a is None or b is None:
        return a is None and b is None
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return False
    if a.dtype.kind in "fc" and b.dtype.kind in "fc":
        return bool(np.array_equal(a, b, equal_nan=True))
    return bool(np.array_equal(a, b))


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


def _kw(ctx, cen, tese_motor: bool = True, cdi=None):
    """Os kwargs com que `estudo.rodar_variante` chama o motor (de tese ou o do A), com as posições guardadas."""
    f, tr, cu, ap = cen
    kw = dict(rebalancear=portfolio.calendario_rodadas(ctx.periodos, f), corretagem=custos.corretagem_do_custo(cu),
              reinvestir_dividendos=tr == "carteira", remunerar_caixa_cdi=ctx.cdi().to_numpy() if cdi is None else cdi,
              guardar_holdings=True, custo_caixa=portfolio.custo_caixa_do_cenario(ctx.periodos, cu))
    if tese_motor:
        kw["aliquota_ganho_capital"] = ctx.cfg.aliquota_ganho_capital
    return kw


def _m(cen) -> float:
    return cen[3] / (12 if cen[0] == "M" else 4)


def _comparar_ate(r0, r1, periodos, t) -> list[str]:
    """O que difere entre duas trajetórias até o mês t (inclusive): colunas do histórico, posições, alvo, vendas."""
    per = periodos[: t + 1]
    falhas = [f"historico {d}" for d in _difs(r0.historico.loc[per], r1.historico.loc[per])]
    falhas += [f"holdings {p}" for p in per if r0.holdings_por_periodo.get(p) != r1.holdings_por_periodo.get(p)]
    falhas += [f"alvo {p}" for p in per if r0.selecionados_por_periodo.get(p) != r1.selecionados_por_periodo.get(p)]
    if [v for v in r0.vendas if v["periodo"] <= per[-1]] != [v for v in r1.vendas if v["periodo"] <= per[-1]]:
        falhas.append("vendas")
    return falhas


class Gravador:
    """Envolve um decisor do motor de tese e guarda, em cada rodada, as posições abertas, as vendas, o alvo e a fração."""

    def __init__(self, decisor):
        self.decisor, self.rodadas = decisor, []

    def _envolver(self, estado):
        registro = self.rodadas

        class _Estado:
            def rodada(self, t, holdings, mes_compra, preco_t):
                abertas = [int(i) for i in np.flatnonzero(holdings > 0)]
                d = estado.rodada(t, holdings, mes_compra, preco_t)
                registro.append({"t": t, "abertas": abertas, "mes_compra": {i: int(mes_compra[i]) for i in abertas},
                                 "vender": [(int(i), m) for i, m in d.vender], "alvo": [int(i) for i in d.alvo],
                                 "fracao": float(d.fracao)})
                return d

            def abriu(self, *a):
                estado.abriu(*a)

            def fechou(self, *a):
                estado.fechou(*a)

            def migrou(self, *a):
                estado.migrou(*a)

        return _Estado()

    def iniciar(self, dados, mascara, n, rng):
        return self._envolver(self.decisor.iniciar(dados, mascara, n, rng))


class GravadorSemente(Gravador):
    """O `Gravador` para o espelho por simulação (a CX do J), que o motor inicia com a semente."""

    def iniciar_semente(self, dados, mascara, n, rng, seed):
        return self._envolver(self.decisor.iniciar_semente(dados, mascara, n, rng, seed))


def _compras(r, dados, per, pos):
    """(t, k, valor da ordem) de cada abertura ou reforço: unidades além do fator de continuidade × preço do mês."""
    saida = []
    hp = r.holdings_por_periodo
    for t, p in enumerate(per):
        antes = hp[per[t - 1]] if t else {}
        for tk, u in hp[p].items():
            k = pos[tk]
            base = antes.get(tk, 0.0) * dados.fator_continuidade[t, k]
            if u > base * (1.0 + 1e-12) + 1e-15:
                saida.append((t, k, (u - base) * dados.preco[t, k]))
    return saida


def _saidas_fim_de_serie(r, dados, per, pos):
    """(t, k, valor, tipo) de cada posição cuja série acabou: no mês seguinte ao último preço, unidades × último preço."""
    saida = []
    hp = r.holdings_por_periodo
    for t in range(1, len(per)):
        for tk, u in hp[per[t - 1]].items():
            k = pos[tk]
            if not dados.presente[t, k]:
                saida.append((t, k, u * dados.preco[t - 1, k], dados.tipo_saida[k]))
    return saida


# ---------------------------------------------------------------------------
# Fixtures (escopo de módulo: o contexto leva ~1 min)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    c = estudo.preparar_contexto(config.ConfigBacktest.carregar_yaml(CONFIG_J))
    c.qualidade()
    return c


@pytest.fixture(scope="module")
def variantes(ctx):
    return {v.chave: v for v in estudo.variantes_do_estudo(ctx.cfg)}


@pytest.fixture(scope="module")
def esc(ctx):
    return ctx.mascara(apenas_escolhidos=True)


@pytest.fixture(scope="module")
def brutos(ctx):
    """O dado bruto que `qualidade.preparar_insumos` lê, carregado uma vez (as perturbações partem de cópias)."""
    dem = data_io.load_demonstrativos(qualidade.COLUNAS_DEM)
    return {"dem": dem, "ifin": qualidade._ler_ifin(), "premissas": pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH),
            "beta": data_io.load_beta_mensal(), "qtd": data_io.load_quantidade(), "cdi": data_io.load_cdi_diario(),
            "base": data_io.load_base_final([], fim=ctx.cfg.periodo_fim), "pregoes": valor_justo.ultimo_pregao_por_mes()}


@pytest.fixture(scope="module")
def trajetorias(ctx, esc):
    """
    As trajetórias de cada estratégia nas duas sementes (cenário principal) e em uma (mensal): a regra principal e a CX
    (com o `Gravador`), a "nunca vende" e o A_ref, pelo motor e com os argumentos de `rodar_variante`.
    """
    q = ctx.qualidade()
    saida = {}
    for cen in CENARIOS:
        dados = ctx.dados(cen[1])
        kw_t, kw_a = _kw(ctx, cen), _kw(ctx, cen, tese_motor=False)
        sementes = SEMENTES if cen == CEN_Q else SEMENTES[:1]
        for s in sementes:
            seed = ctx.cfg.seed_base + s
            saida[("A_ref", "", cen, s)] = (portfolio.simular_carteira(
                dados, esc, selection.selecionar_aleatorio, ctx.cfg.n, _m(cen), seed, **kw_a), None)
            for e in ESTRATEGIAS:
                g = Gravador(tese.DecisorAprovacao(q.aprovada[e]))
                rj = portfolio.simular_carteira_tese(dados, esc, g, ctx.cfg.n, _m(cen), seed, **kw_t)
                saida[("J", e, cen, s)] = (rj, g)
                agendas = {seed: tese.Agenda.da_trajetoria(rj.historico)}
                gx = GravadorSemente(tese.DecisorEspelhoPorSimulacao(agendas))
                rx = portfolio.simular_carteira_tese(dados, esc & q.avaliavel[e], gx, ctx.cfg.n, _m(cen), seed, **kw_t)
                saida[("CX", e, cen, s)] = (rx, gx)
                saida[("NUNCA", e, cen, s)] = (portfolio.simular_carteira(
                    dados, esc & q.aprovada[e], selection.selecionar_aleatorio, ctx.cfg.n, _m(cen), seed, **kw_a), None)
    return saida


# ---------------------------------------------------------------------------
# 1. Dado do futuro (perturbação)
# ---------------------------------------------------------------------------


def _fator(rng, forma):
    return np.exp(rng.normal(0.0, 0.5, size=forma))


def _mercado_perturbado(mercado, corte: str, rng):
    """
    Preços (bruto, ex-dividendo e ajustado) e proventos (líquido, bruto, por data-com; mais proventos inventados em 3%
    dos ticker-mês com preço) dos meses depois de `corte`, e a correção do JCP da série ajustada. O padrão de NaN do
    preço não muda (a vida de preço e a classificação do fim de série são as mesmas).
    """
    import dataclasses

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
    Todo balanço com `DATA_DISPONIVEL` no último pregão de t ou depois: valores × fator aleatório (10% com o sinal
    trocado), 20% com o formato trocado para banco, `DATA_DISPONIVEL` empurrada até 400 dias; o mesmo nos Indicadores
    Financeiros desses balanços; e 40 exercícios inventados (dezembro de 2027) divulgados depois da decisão de t.
    """
    d = dem.copy()
    fut = (pd.to_datetime(d["DATA_DISPONIVEL"]) >= decisao_corte).to_numpy()
    n = int(fut.sum())
    for c in NUMERICAS_DEM:
        d.loc[fut, c] = d.loc[fut, c].to_numpy(dtype=float) * _fator(rng, n) * np.where(rng.random(n) < 0.1, -1.0, 1.0)
    d["Format"] = d["Format"].astype(object)
    d.loc[fut, "Format"] = np.where(rng.random(n) < 0.2, valor_justo.FORMATO_BANCO, d.loc[fut, "Format"].to_numpy())
    d.loc[fut, "DATA_DISPONIVEL"] = (d.loc[fut, "DATA_DISPONIVEL"].to_numpy()
                                     + rng.integers(0, 400, n).astype("timedelta64[D]"))
    chaves = set(zip(dem.loc[fut, "TICKER"], dem.loc[fut, "DATA_BALANCO"]))
    f = ifin.copy()
    fut_i = np.array([(a, b) in chaves for a, b in zip(f["TICKER"], f["DATA_BALANCO"])], dtype=bool)
    for c in qualidade.COLUNAS_IFIN:
        f.loc[fut_i, c] = f.loc[fut_i, c].to_numpy(dtype=float) * _fator(rng, int(fut_i.sum()))
    tickers = rng.choice(d["TICKER"].unique(), size=40, replace=False)
    bal = pd.Timestamp("2027-12-31")
    falsos = pd.DataFrame({"TICKER": tickers, "DATA_BALANCO": bal, "DATA_DISPONIVEL": decisao_corte + pd.Timedelta(days=1),
                           "Format": d["Format"].mode().iloc[0]})
    for c in NUMERICAS_DEM:
        falsos[c] = rng.normal(1e9, 5e8, size=len(tickers))
    falsos_i = pd.DataFrame({"TICKER": tickers, "DATA_BALANCO": bal})
    for c in qualidade.COLUNAS_IFIN:
        falsos_i[c] = rng.normal(1e9, 5e8, size=len(tickers))
    d = pd.concat([d, falsos.astype({"DATA_BALANCO": d["DATA_BALANCO"].dtype, "DATA_DISPONIVEL": d["DATA_DISPONIVEL"].dtype})],
                  ignore_index=True)
    f = pd.concat([f, falsos_i.astype({"DATA_BALANCO": f["DATA_BALANCO"].dtype})], ignore_index=True)
    d["TICKER"] = d["TICKER"].astype(str)
    f["TICKER"] = f["TICKER"].astype(str)
    return d, f


def _disponibilidade_quantidade(qtd, dem) -> np.ndarray:
    """
    A data em que cada linha da extração de quantidade fica pública, pela regra da base final (`preparar_fonte_quantidade`
    do `_consolidar_dados`): a `DATA_DISPONIVEL` do balanço da mesma data; sem balanço, a data + 140 dias (dezembro) ou
    + 90 dias (trimestre).
    """
    chave = pd.DataFrame({"TICKER": qtd["TICKER"].astype(str).to_numpy(),
                          "DATA": pd.to_datetime(qtd["DATA"]).astype("datetime64[ns]").to_numpy()})
    disp = dem[["TICKER", "DATA_BALANCO", "DATA_DISPONIVEL"]].copy()
    disp["TICKER"] = disp["TICKER"].astype(str)
    disp["DATA"] = pd.to_datetime(disp["DATA_BALANCO"]).astype("datetime64[ns]")
    disp["DISP"] = pd.to_datetime(disp["DATA_DISPONIVEL"]).astype("datetime64[ns]")
    m = chave.merge(disp[["TICKER", "DATA", "DISP"]].drop_duplicates(["TICKER", "DATA"]), on=["TICKER", "DATA"], how="left")
    dias = np.where(chave["DATA"].dt.month == 12, 140, 90)
    fallback = chave["DATA"] + pd.to_timedelta(dias, unit="D")
    return m["DISP"].fillna(fallback).to_numpy(dtype="datetime64[ns]")


def _premissas_perturbadas(p, corte: str, rng):
    """Premissas dos meses depois de `corte`: juro real, IPCA esperado e índice, o mês de IPCA de referência e a data."""
    p = p.copy()
    p["mes"] = p["mes"].astype(str)
    fut = (p["mes"] > corte).to_numpy()
    n = int(fut.sum())
    p.loc[fut, "juro_real_10a"] = p.loc[fut, "juro_real_10a"].to_numpy() + rng.normal(0.0, 0.03, n)
    p.loc[fut, "ipca_esperado_12m"] = p.loc[fut, "ipca_esperado_12m"].to_numpy() + rng.normal(0.0, 0.02, n)
    p.loc[fut, "ipca_indice"] = p.loc[fut, "ipca_indice"].to_numpy() * _fator(rng, n)
    p["ipca_mes_ref_divulgado"] = p["ipca_mes_ref_divulgado"].astype(str)
    p.loc[fut, "ipca_mes_ref_divulgado"] = p.loc[fut, "mes"].to_numpy()  # o próprio mês, ainda não divulgado
    p.loc[fut, "data_decisao"] = pd.to_datetime(p.loc[fut, "data_decisao"]) - pd.Timedelta(days=3)
    return p


def _decisao_do_mes(brutos, mes: str) -> pd.Timestamp:
    return pd.Timestamp(brutos["pregoes"][mes])


def _qualidade_perturbada(ctx, brutos, corte: str, rng, tmp: Path):
    """Os insumos, os sinais e a avaliação do J montados sobre o dado perturbado depois de `corte`, e o mercado perturbado."""
    dec = _decisao_do_mes(brutos, corte)
    mercado = _mercado_perturbado(ctx.mercado, corte, rng)
    dem, ifin = _dem_perturbado(brutos["dem"], brutos["ifin"], dec, rng)
    qtd = brutos["qtd"].copy()
    fut_q = _disponibilidade_quantidade(qtd, brutos["dem"]) >= np.datetime64(dec)
    qtd.loc[fut_q, "QTD_ACOES"] = qtd.loc[fut_q, "QTD_ACOES"].to_numpy() * _fator(rng, int(fut_q.sum()))
    caminho = tmp / f"premissas_{corte}.parquet"
    _premissas_perturbadas(brutos["premissas"], corte, rng).to_parquet(caminho)
    beta = brutos["beta"].copy()
    fut_b = (beta["MES"] > corte).to_numpy()
    beta.loc[fut_b, "BETA"] = beta.loc[fut_b, "BETA"].to_numpy() * _fator(rng, int(fut_b.sum()))
    cdi = brutos["cdi"].copy()
    fut_c = cdi.index > dec
    cdi[fut_c] = cdi[fut_c].to_numpy() * _fator(rng, int(fut_c.sum()))
    base = brutos["base"].copy()
    fut_d = (base["MES"] > corte).to_numpy()
    base.loc[fut_d, "DATA_DECISAO"] = base.loc[fut_d, "DATA_DECISAO"] - pd.Timedelta(days=3)

    def demonstrativos(colunas):
        assert set(colunas) <= set(qualidade.COLUNAS_DEM)
        return dem[["TICKER", "DATA_BALANCO", "DATA_DISPONIVEL"] + list(colunas)].copy()

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(data_io, "PREMISSAS_MERCADO_PATH", caminho)
        mp.setattr(data_io, "load_demonstrativos", demonstrativos)
        mp.setattr(data_io, "load_beta_mensal", lambda: beta.copy())
        mp.setattr(data_io, "load_quantidade", lambda: qtd.copy())
        mp.setattr(data_io, "load_cdi_diario", lambda: cdi.copy())
        mp.setattr(qualidade, "_ler_ifin", lambda: ifin.copy())
        ins = qualidade.preparar_insumos(mercado, ctx.tickers, ctx.periodos, base)
    sinais = qualidade.calcular_sinais(ins.ex, ins.beta, ins.ke_nominal, ins.rf, ins.quantidade)
    return ins, sinais, qualidade.avaliar(sinais, ins.excluida), mercado


def _campos_insumos(ins) -> dict:
    campos = {f"ex.{c}": v for c, v in ins.ex.items()}
    campos.update({"beta": ins.beta, "ke_nominal": ins.ke_nominal, "rf": ins.rf, "quantidade": ins.quantidade,
                   "ano_final": ins.ano_final, "decisoes": ins.decisoes})
    return campos


@pytest.fixture(scope="module")
def perturbados(ctx, brutos, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("premissas_perturbadas")
    return {corte: _qualidade_perturbada(ctx, brutos, corte, np.random.default_rng(100 + i), tmp)
            for i, corte in enumerate(DATAS_CORTE)}


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_dado_do_futuro_nao_muda_insumos_sinais_e_aprovacao_ate_t(ctx, perturbados, quantidade_refeita, corte):
    """
    Viés de dado do futuro na aprovação. Perturbado depois de t: todo balanço (demonstrativo e indicadores financeiros)
    com `DATA_DISPONIVEL` no último pregão de t ou depois (valores × fator, datas empurradas, formato trocado, mais
    exercícios inventados), a quantidade divulgada no pregão de t ou depois, o β, as premissas (juro real, IPCA esperado
    e índice, mês de referência, data de decisão) e a data de decisão da base dos meses > t, o CDI diário depois do
    pregão de t e os preços e proventos dos meses > t. Até t ficam bit a bit: os insumos, os 26 sinais, e o avaliável,
    o score e a aprovada das 6 estratégias; a classificação de banco/seguradora é a mesma. E o futuro muda (poder).
    """
    ins_p, sinais_p, aval_p, _ = perturbados[corte]
    ins, sinais, aval = ctx._qualidade["insumos"], ctx._qualidade["sinais"], ctx.qualidade()
    t = ctx.periodos.index(corte)
    a, b = _campos_insumos(ins), _campos_insumos(ins_p)
    # as posições com a quantidade usada antes de pública (o achado de `test_2_quantidade_so_depois_de_publica`) mudam
    # com a perturbação por construção; ficam de fora aqui (e o EQ_OFFER/EISS dos meses-ticker que as usam), para o
    # teste continuar pegando qualquer outro vazamento
    tarde = quantidade_refeita[1]
    a["quantidade"], b["quantidade"] = np.where(tarde, np.nan, a["quantidade"]), np.where(tarde, np.nan, b["quantidade"])
    usa_tarde = tarde[:, :, qualidade.T_] | tarde[:, :, qualidade.T1]
    mudou = [k for k in a if not _iguais(np.asarray(a[k])[: t + 1], np.asarray(b[k])[: t + 1])]
    # banco/seguradora (o `Format`, constante por ticker: `test_1_formato_constante_por_ticker`) só conta para quem já
    # tem exercício divulgado até t; quem só divulga depois de t não é avaliável até t de qualquer jeito
    com_exercicio = (ins.ano_final[: t + 1] >= 0).any(axis=0)
    trocou = (ins.financeira != ins_p.financeira) & com_exercicio
    if trocou.any():
        mudou.append("financeira: " + ", ".join(ctx.tickers[k] for k in np.flatnonzero(trocou)))
    if not _iguais(ins.excluida[: t + 1], ins_p.excluida[: t + 1]):  # a exclusão do mês (nº247), pelo já divulgado
        mudou.append("excluida")
    for nome in sinais:
        x, y = sinais[nome][: t + 1], sinais_p[nome][: t + 1]
        if nome in ("EQ_OFFER", "EISS"):
            x, y = np.where(usa_tarde[: t + 1], np.nan, x), np.where(usa_tarde[: t + 1], np.nan, y)
        if not _iguais(x, y):
            mudou.append(f"sinal {nome}")
    for e in ESTRATEGIAS:
        for nome in ("avaliavel", "score", "aprovada"):
            if not _iguais(getattr(aval, nome)[e][: t + 1], getattr(aval_p, nome)[e][: t + 1]):
                mudou.append(f"{nome} {e}")
    assert not mudou, f"até {corte}, mudou com dado posterior: {mudou}"
    for k in ("ex.LL", "ex.AT", "quantidade", "beta", "ke_nominal", "rf", "ano_final"):
        assert not _iguais(np.asarray(a[k])[t + 1:], np.asarray(b[k])[t + 1:]), f"{k} não foi perturbado depois de {corte}"
    assert not _iguais(aval.aprovada["QMJ"][t + 1:], aval_p.aprovada["QMJ"][t + 1:]), "o futuro não mudou a aprovação"


def test_1_formato_constante_por_ticker(ctx, brutos):
    """
    `qualidade.preparar_insumos` classifica banco/seguradora pelo `Format` da 1ª linha do demonstrativo de cada ticker,
    que pode ser um balanço divulgado depois da decisão (a perturbação do formato no futuro troca a classificação de
    tickers que só abrem capital depois de t). Isso só não é dado do futuro porque o `Format` é cadastral: o mesmo em
    todas as linhas de cada ticker do universo do J (conferido aqui).
    """
    dem = brutos["dem"][brutos["dem"]["TICKER"].isin(set(ctx.tickers))]
    varia = dem.groupby("TICKER")["Format"].nunique()
    assert not (varia > 1).any(), list(varia[varia > 1].index)


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_dado_do_futuro_nao_muda_as_decisoes_ate_t(ctx, esc, perturbados, corte):
    """
    Viés de dado do futuro no motor. Depois de t: o painel do motor montado do mercado perturbado, a aprovação e o
    avaliável refeitos do dado perturbado, o universo sorteado e o CDI sorteado. Até t, com a mesma semente, ficam bit a
    bit (alvo, vendas, posições e todas as colunas do histórico): a regra principal, a CX dela (com a agenda tirada da
    trajetória perturbada) e a "nunca vende", no QMJ e no F-score no cenário principal (2 sementes) e no crescimento no
    mensal. Depois de t, cada uma muda (o teste tem poder).
    """
    t = ctx.periodos.index(corte)
    _, _, aval_p, mercado_p = perturbados[corte]
    aval = ctx.qualidade()
    rng = np.random.default_rng(200 + t)
    esc_p = esc.copy()
    esc_p[t + 1:] = rng.random(esc_p[t + 1:].shape) < 0.3
    falhas, sem_poder = [], []
    casos = [(e, CEN_Q, s) for e in ("QMJ", "FSCORE") for s in SEMENTES] + [("CRESCIMENTO", CEN_M, 0)]
    for e, cen, s in casos:
        seed = ctx.cfg.seed_base + s
        dados = ctx.dados(cen[1])
        dados_p = portfolio.construir_dados_vetorizados(mercado_p, ctx.periodos[0], cen[1], ctx.cfg.deslistagem)
        assert dados_p.periodos == dados.periodos and dados_p.tickers == dados.tickers
        cdi = ctx.cdi().to_numpy()
        cdi_p = cdi.copy()
        cdi_p[t + 1:] = rng.uniform(0.0, 0.03, len(cdi_p) - t - 1)
        kw, kw_p = _kw(ctx, cen), _kw(ctx, cen, cdi=cdi_p)
        ka, ka_p = _kw(ctx, cen, False), _kw(ctx, cen, False, cdi=cdi_p)
        n, m = ctx.cfg.n, _m(cen)
        j0 = portfolio.simular_carteira_tese(dados, esc, tese.DecisorAprovacao(aval.aprovada[e]), n, m, seed, **kw)
        j1 = portfolio.simular_carteira_tese(dados_p, esc_p, tese.DecisorAprovacao(aval_p.aprovada[e]), n, m, seed, **kw_p)
        x0 = portfolio.simular_carteira_tese(
            dados, esc & aval.avaliavel[e], tese.DecisorEspelhoPorSimulacao({seed: tese.Agenda.da_trajetoria(j0.historico)}),
            n, m, seed, **kw)
        x1 = portfolio.simular_carteira_tese(
            dados_p, esc_p & aval_p.avaliavel[e],
            tese.DecisorEspelhoPorSimulacao({seed: tese.Agenda.da_trajetoria(j1.historico)}), n, m, seed, **kw_p)
        u0 = portfolio.simular_carteira(dados, esc & aval.aprovada[e], selection.selecionar_aleatorio, n, m, seed, **ka)
        u1 = portfolio.simular_carteira(dados_p, esc_p & aval_p.aprovada[e], selection.selecionar_aleatorio, n, m, seed, **ka_p)
        for nome, r0, r1 in (("principal", j0, j1), ("CX", x0, x1), ("nunca vende", u0, u1)):
            falhas += [f"{e} {cen[0]} s{s} {nome}: {x}" for x in _comparar_ate(r0, r1, ctx.periodos, t)]
            if not _difs(r0.historico, r1.historico):
                sem_poder.append(f"{e} {cen[0]} s{s} {nome}")
    assert not falhas, f"decisões até {corte} mudaram com dado posterior: {falhas[:10]}"
    assert not sem_poder, f"a perturbação não mudou nada depois de t (sem poder): {sem_poder}"


# ---------------------------------------------------------------------------
# 2. Point-in-time das datas
# ---------------------------------------------------------------------------


def _tabela_exercicios(ctx, brutos):
    """[K, Y] a DATA_DISPONIVEL (ns; máximo = sem exercício) dos exercícios de dezembro de cada ticker, e o ano 0."""
    dem = brutos["dem"]
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    dez = dem[(pd.to_datetime(dem["DATA_BALANCO"]).dt.month == 12) & dem["TICKER"].isin(pos)
              & dem["DATA_DISPONIVEL"].notna()]
    anos = pd.to_datetime(dez["DATA_BALANCO"]).dt.year.to_numpy()
    a0 = int(anos.min()) - 7
    Y = int(anos.max()) - a0 + 1
    nunca = np.iinfo(np.int64).max
    disp = np.full((len(ctx.tickers), Y), nunca, dtype=np.int64)
    disp[dez["TICKER"].map(pos).to_numpy(), anos - a0] = (
        pd.to_datetime(dez["DATA_DISPONIVEL"]).to_numpy().astype("datetime64[ns]").astype(np.int64))
    return disp, a0, dez, pos


def test_2_decisao_no_ultimo_pregao_do_mes(ctx, brutos):
    """
    A decisão do J é o fechamento do último pregão da B3 no mês (nº235, nº239): a data dos insumos é o último dia com o
    Ibovespa no mês (`valor_justo.ultimo_pregao_por_mes`, conferido igual ao COTAHIST no `test_point_in_time_decisao`),
    cai no próprio mês, e coincide com a `DATA_DECISAO` da base final e com a `data_decisao` das premissas em todos os
    meses da janela (inclusive os dezembros e a Sexta-Feira Santa de 2024-03).
    """
    ins = ctx._qualidade["insumos"]
    dec = pd.DatetimeIndex(ins.decisoes)
    pregao = pd.DatetimeIndex([brutos["pregoes"][m] for m in ctx.periodos]).as_unit("ns")
    assert [d.strftime("%Y-%m") for d in dec] == list(ctx.periodos)
    assert (dec == pregao).all(), [m for m, a, b in zip(ctx.periodos, dec, pregao) if a != b]
    base = brutos["base"].drop_duplicates("MES").set_index("MES")["DATA_DECISAO"]
    prem = brutos["premissas"].assign(mes=brutos["premissas"]["mes"].astype(str)).set_index("mes")["data_decisao"]
    for nome, s in (("base final", base), ("premissas", prem)):
        outra = pd.DatetimeIndex(pd.to_datetime(s.reindex(ctx.periodos))).as_unit("ns")
        assert (outra == pregao).all(), f"{nome}: {[m for m, a, b in zip(ctx.periodos, outra, pregao) if a != b]}"
    assert pregao[ctx.periodos.index("2024-03")] == pd.Timestamp("2024-03-28")
    assert pregao[ctx.periodos.index("2018-12")] == pd.Timestamp("2018-12-28")


def test_2_exercicio_t_e_janela_de_7_so_com_o_ja_divulgado(ctx, brutos):
    """
    Viés de usar o balanço antes de ele ser público. O exercício t de cada empresa-mês é o de maior ano entre os de
    dezembro divulgados estritamente antes do último pregão (refeito do demonstrativo bruto); em todo (mês, ticker,
    posição) da janela de 7 com valor em qualquer campo, o exercício daquela posição (o ano t − 6 + j) tem
    `DATA_DISPONIVEL` antes da decisão; e o ativo total de cada posição é o do balanço de dezembro daquele ano — e
    existe sempre que o balanço é público (nenhum exercício divulgado é perdido).
    """
    ins = ctx._qualidade["insumos"]
    disp, a0, dez, pos = _tabela_exercicios(ctx, brutos)
    dec = ins.decisoes.astype("datetime64[ns]").astype(np.int64)
    Y = disp.shape[1]
    pub = disp[None, :, :] < dec[:, None, None]  # [T, K, Y]
    maior = np.where(pub.any(axis=2), a0 + (Y - 1 - np.argmax(pub[:, :, ::-1], axis=2)), -1)
    assert np.array_equal(maior, ins.ano_final), "o exercício t não é o maior já divulgado"
    J = qualidade.JANELA_EXERCICIOS
    for c, v in ins.ex.items():
        tt, kk, jj = np.nonzero(np.isfinite(v))
        ano = ins.ano_final[tt, kk] - (J - 1) + jj
        assert ((ano - a0 >= 0) & (ano - a0 < Y)).all(), c
        tarde = disp[kk, ano - a0] >= dec[tt]
        assert not tarde.any(), f"{c}: {int(tarde.sum())} posições com exercício ainda não divulgado"
    at = np.full(disp.shape, np.nan)
    at[dez["TICKER"].map(pos).to_numpy(), pd.to_datetime(dez["DATA_BALANCO"]).dt.year.to_numpy() - a0] = (
        dez["Total Assets"].to_numpy(dtype=float))
    T, K = ins.ano_final.shape
    anos = ins.ano_final[:, :, None] - (J - 1) + np.arange(J)[None, None, :]
    valido = ins.ano_final[:, :, None] >= 0
    kk = np.broadcast_to(np.arange(K)[None, :, None], anos.shape)
    idx = np.clip(anos - a0, 0, Y - 1)
    publico = valido & (disp[kk, idx] < dec[:, None, None])
    esperado = np.where(publico, at[kk, idx], np.nan)
    assert _iguais(ins.ex["AT"], esperado), "o ativo total da janela não é o do balanço público daquele ano"


@pytest.fixture(scope="module")
def quantidade_refeita(ctx, brutos):
    """
    A quantidade de cada posição da janela refeita à parte do motor — a de dezembro do ano do exercício, da extração de
    quantidade, ÷ ações por unit e ÷ a razão EX/BRUTO de dezembro daquele ano — e a máscara das posições usadas com a
    quantidade ainda não pública na decisão, pela regra da base final (a `DATA_DISPONIVEL` do balanço da mesma data, ou
    + 140 dias sem balanço).
    """
    ins = ctx._qualidade["insumos"]
    mer = ctx.mercado
    razao = portfolio.razao_base_ajustada(mer)
    pos_mes = {m: i for i, m in enumerate(mer.meses)}
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    qtd = brutos["qtd"]
    q = qtd[qtd["TICKER"].isin(pos) & (pd.to_datetime(qtd["DATA"]).dt.month == 12) & (qtd["QTD_ACOES"] > 0)]
    disp_q = _disponibilidade_quantidade(q, brutos["dem"])
    a0, a1 = 1980, 2030
    tab = np.full((len(ctx.tickers), a1 - a0 + 1), np.nan)
    tab_d = np.full(tab.shape, np.datetime64("NaT"), dtype="datetime64[ns]")
    acoes = units.acoes_por_ticker(pd.Series(ctx.tickers)).astype(float)
    for tk, data, valor, d in zip(q["TICKER"], pd.to_datetime(q["DATA"]), q["QTD_ACOES"].astype(float), disp_q):
        k, m = pos[tk], f"{data.year}-12"
        tab_d[k, data.year - a0] = d
        if m in pos_mes and np.isfinite(razao[pos_mes[m], k]) and razao[pos_mes[m], k] > 0:
            tab[k, data.year - a0] = valor / acoes[k] / razao[pos_mes[m], k]
    J = qualidade.JANELA_EXERCICIOS
    T, K = ins.ano_final.shape
    anos = ins.ano_final[:, :, None] - (J - 1) + np.arange(J)[None, None, :]
    valido = (ins.ano_final[:, :, None] >= 0) & (anos >= a0) & (anos <= a1)
    kk = np.broadcast_to(np.arange(K)[None, :, None], anos.shape)
    idx = np.clip(anos - a0, 0, a1 - a0)
    publica = tab_d[kk, idx] < ins.decisoes.astype("datetime64[ns]")[:, None, None]
    esperado = np.where(valido & publica, tab[kk, idx], np.nan)  # a ainda não pública na decisão fica de fora
    tarde = np.isfinite(ins.quantidade) & ~publica  # usada pelo motor antes de pública (tem de ser vazio)
    return esperado, tarde


def test_2_quantidade_de_dezembro_do_exercicio(ctx, quantidade_refeita):
    """
    A quantidade de cada posição da janela é a de dezembro do ano daquele exercício (não a do mês da decisão), na base
    invariante a evento estrutural (÷ a razão EX/BRUTO de dezembro daquele ano), refeita à parte do motor; a ainda não
    pública na decisão (o teste seguinte) fica de fora (NaN).
    """
    esperado, _ = quantidade_refeita
    assert _iguais(ctx._qualidade["insumos"].quantidade, esperado), "a quantidade não é a de dezembro do ano do exercício"


def test_2_quantidade_so_depois_de_publica(ctx, quantidade_refeita):
    """
    A quantidade de dezembro de um exercício só é pública com o balanço daquele exercício (a regra da
    `QTD__DATA_DISPONIVEL` da base final). ACHADO desta auditoria, corrigido na nº245: `qualidade.quantidade_por_exercicio`
    preenchia toda posição da janela com a quantidade de dezembro do ano, sem olhar se o exercício daquela posição já
    tinha sido divulgado; com o exercício t−k reapresentado depois do t (ITUB3/4 2011–2012 em 2020, KLBN 2021 em 2024,
    PRIO3 2017 em 2020, ...), a quantidade entrava antes de pública. Nenhuma posição usada com a quantidade ainda não
    pública.
    """
    _, tarde = quantidade_refeita
    if tarde.any():
        J = qualidade.JANELA_EXERCICIOS
        ins = ctx._qualidade["insumos"]
        tt, kk, jj = np.nonzero(tarde)
        casos = sorted({(ctx.tickers[b], int(ins.ano_final[a, b] - (J - 1) + c)) for a, b, c in zip(tt, kk, jj)})
        esc = ctx.mascara(apenas_escolhidos=True)
        pytest.fail(f"{int(tarde.sum())} posições (mês, ticker, ano) com a quantidade de dezembro usada antes de pública "
                    f"({int(esc[tt, kk].sum())} no universo); (ticker, ano): {casos}")


def test_2_quantidade_ainda_nao_publica_nao_muda_nenhuma_aprovacao(ctx, quantidade_refeita):
    """
    O efeito do achado anterior: com as quantidades ainda não públicas apagadas (a correção proposta), os sinais que
    as usam mudam só onde a estratégia já não é avaliável — o avaliável, o score e a aprovada das 6 estratégias ficam
    bit a bit em todos os meses e tickers; as decisões do J não dependem do achado (hoje).
    """
    _, tarde = quantidade_refeita
    ins, aval = ctx._qualidade["insumos"], ctx.qualidade()
    q = np.where(tarde, np.nan, ins.quantidade)
    a = qualidade.avaliar(qualidade.calcular_sinais(ins.ex, ins.beta, ins.ke_nominal, ins.rf, q), ins.excluida)
    mudou = [f"{n} {e}" for e in ESTRATEGIAS for n in ("avaliavel", "score", "aprovada")
             if not _iguais(getattr(a, n)[e], getattr(aval, n)[e])]
    assert not mudou, mudou


def test_2_rf_do_ano_do_exercicio_ke_e_beta_do_mes(ctx, brutos):
    """
    O rf de cada posição é o CDI acumulado no ano-calendário do exercício (refeito do CDI diário), e todo exercício da
    janela é de um ano anterior ao da decisão (o CDI do ano inteiro já era conhecido); o ke nominal de cada mês é
    (1 + juro real + 5%)·(1 + IPCA esperado) − 1 com as premissas daquele mês, e o IPCA esperado tem validade até o
    pregão; o β de cada empresa-mês é o de 60 meses daquele mês (nem o do mês seguinte, nem o carregado).
    """
    ins = ctx._qualidade["insumos"]
    cdi = brutos["cdi"]
    por_ano = {}
    for ano, g in cdi.groupby(cdi.index.year):
        por_ano[int(ano)] = float(np.prod((1 + g.to_numpy() / 100.0) ** (1 / 252)) - 1.0)
    J = qualidade.JANELA_EXERCICIOS
    anos = ins.ano_final[:, :, None] - (J - 1) + np.arange(J)[None, None, :]
    valido = ins.ano_final[:, :, None] >= 0
    esperado = np.where(valido, np.vectorize(lambda a: por_ano.get(int(a), np.nan))(anos), np.nan)
    assert bool(np.allclose(ins.rf, esperado, rtol=1e-12, atol=0.0, equal_nan=True)), "rf ≠ CDI do ano do exercício"
    ano_dec = pd.DatetimeIndex(ins.decisoes).year.to_numpy()
    assert not ((ins.ano_final >= ano_dec[:, None]) & (ins.ano_final >= 0)).any(), "exercício do ano da decisão"
    ultimo_dia = {int(a): g.index.max() for a, g in cdi.groupby(cdi.index.year)}
    tt, kk = np.nonzero(ins.ano_final >= 0)
    assert all(ultimo_dia[int(ins.ano_final[a, b])] < pd.Timestamp(ins.decisoes[a]) for a, b in zip(tt, kk))

    p = brutos["premissas"].assign(mes=brutos["premissas"]["mes"].astype(str)).set_index("mes").loc[ctx.periodos]
    # nº247: a inflação do ke é o IPCA esperado do Focus e, antes dele, o IPCA de 12 meses já divulgado (a cadeia do H)
    inflacao = p["ipca_esperado_12m"].fillna(p["ipca_12m_divulgado"]).to_numpy()
    ke = (1 + p["juro_real_10a"].to_numpy() + 0.05) * (1 + inflacao) - 1
    assert _iguais(ins.ke_nominal, ke) and np.isfinite(ins.ke_nominal).all()
    com_focus = p["ipca_esperado_12m"].notna()
    v = pd.to_datetime(p.loc[com_focus, "ipca_esperado_data_validade"])
    assert v.notna().all() and (v <= pd.to_datetime(p.loc[com_focus, "data_decisao"])).all()
    ref = pd.PeriodIndex(p.loc[~com_focus, "ipca_mes_ref_divulgado"].astype(str), freq="M")
    assert (ref < pd.PeriodIndex(p.index[~com_focus], freq="M")).all()  # o IPCA de 12 meses de antes do Focus já divulgado

    b = brutos["beta"].pivot_table(index="MES", columns="TICKER", values="BETA", aggfunc="last")
    assert _iguais(ins.beta, b.reindex(index=ctx.periodos, columns=ctx.tickers).to_numpy(dtype=float))
    seguinte = b.reindex(index=[str(pd.Period(m, freq="M") + 1) for m in ctx.periodos], columns=ctx.tickers).to_numpy(float)
    ambos = np.isfinite(ins.beta) & np.isfinite(seguinte)
    assert (ins.beta[ambos] != seguinte[ambos]).mean() > 0.9, "o β não muda de um mês para o outro (carregado?)"


# ---------------------------------------------------------------------------
# 3. Sobrevivência
# ---------------------------------------------------------------------------


def test_3_universo_avaliaveis_e_aprovadas_tem_empresas_que_deixam_de_existir(ctx, esc):
    """
    Viés de sobrevivência. O universo e, dentro dele, as avaliáveis e as aprovadas de cada estratégia têm empresas cuja
    série de preço acaba antes de 2025-12; o universo e as avaliáveis do QMJ e do F-score têm deslistagens de verdade
    (tipo c da nº180); e uma empresa que vai deixar de existir continua avaliável e aprovada nos meses antes da saída
    (há empresa-mês aprovada nos 12 meses antes do último preço, em alguma estratégia, de uma deslistagem de verdade).
    """
    aval, mer = ctx.qualidade(), ctx.mercado
    fim = mer.meses.index(ctx.cfg.periodo_fim)
    saiu = mer.ultimo_mes < fim
    tipo = dict(zip(mer.saidas["TICKER"], mer.saidas["TIPO"]))

    def que_saem(m):
        return [ctx.tickers[k] for k in np.flatnonzero(m.any(axis=0)) if saiu[k]]

    falhas = []
    grupos = {"universo": esc}
    for e in ESTRATEGIAS:
        grupos[f"avaliáveis {e}"] = esc & aval.avaliavel[e]
        grupos[f"aprovadas {e}"] = esc & aval.aprovada[e]
    for nome, m in grupos.items():
        lista = que_saem(m)
        if not lista:
            falhas.append(f"{nome}: só sobreviventes")
        if nome in ("universo", "avaliáveis QMJ", "avaliáveis FSCORE") and not any(
                tipo.get(tk) == deslistagem.DESLISTADO for tk in lista):
            falhas.append(f"{nome}: nenhuma deslistagem de verdade")
    assert not falhas, falhas
    linhas = [mer.meses.index(p) for p in ctx.periodos]
    antes_da_saida = 0
    for k in np.flatnonzero(saiu):
        if tipo.get(ctx.tickers[k]) != deslistagem.DESLISTADO:
            continue
        ult = int(mer.ultimo_mes[k])
        janela = [t for t, lm in enumerate(linhas) if ult - 12 < lm <= ult]
        if janela and any((esc & aval.aprovada[e])[janela, k].any() for e in ESTRATEGIAS):
            antes_da_saida += 1
    assert antes_da_saida > 0, "nenhuma deslistagem aprovada nos 12 meses antes da saída"


def test_3_fim_de_serie_nas_trajetorias(ctx, trajetorias):
    """
    Viés de sobrevivência no motor. Na regra principal, na CX, na "nunca vende" e no A_ref: toda posição cuja série
    acaba sai no mês seguinte ao último preço, ignorando o prazo de 12 meses, pelo tipo da nº180 — outra classe da
    mesma empresa: venda ao último preço; deslistagem de verdade: perda total —; nenhuma posição fica depois do fim da
    série; e há pelo menos uma saída de cada tipo nas trajetórias (o teste não é vazio).
    """
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per = ctx.periodos
    total = defaultdict(int)
    falhas = []
    for (nome, e, cen, s), (r, _) in trajetorias.items():
        dados = ctx.dados(cen[1])
        h = r.historico
        assert (h["saida_migrada_periodo"] == 0).all()
        saidas = _saidas_fim_de_serie(r, dados, per, pos)
        for t in range(len(per)):
            falhas += [f"{nome} {e} {per[t]} {tk}: posição depois do fim da série" for tk in r.holdings_por_periodo[per[t]]
                       if not dados.presente[t, pos[tk]]]
        vendida = defaultdict(float)
        perdida = defaultdict(float)
        for t, k, valor, tp in saidas:
            if tp in (deslistagem.OUTRA_CLASSE, deslistagem.RENOMEADO):
                vendida[t] += valor
                total["venda ao último preço"] += 1
            else:
                perdida[t] += valor
                total["perda total"] += 1
                if nome in ("J", "CX") and dados.resgate_capital is not None:  # nº298: o resgate entra como venda
                    vendida[t] += valor / dados.preco[t - 1, k] * dados.resgate_capital[k]
        for t in range(1, len(per)):
            ok = bool(np.isclose(h["saida_vendida_periodo"].iloc[t], vendida[t], rtol=1e-12, atol=1e-9))
            if not ok:
                falhas.append(f"{nome} {e} {cen[0]} s{s} {per[t]}: venda ao último preço")
        if nome in ("J", "CX"):  # o motor de tese registra cada saída com o motivo
            reg = {(v["periodo"], v["ticker"]): v for v in r.vendas if v["motivo"] in ("fim_de_serie", "perda_total")}
            esperadas = {(per[t], ctx.tickers[k]): (valor, tp) for t, k, valor, tp in saidas}
            if set(reg) != set(esperadas):
                falhas.append(f"{nome} {e} {cen[0]} s{s}: saídas registradas ≠ esperadas")
                continue
            for chave, (valor, tp) in esperadas.items():
                v = reg[chave]
                if tp in (deslistagem.OUTRA_CLASSE, deslistagem.RENOMEADO):
                    ok = v["motivo"] == "fim_de_serie" and bool(np.isclose(v["valor"], valor, rtol=1e-12, atol=0.0))
                else:  # o valor registrado da perda total é o resgate que a base registra (nº298; 0 sem ele)
                    t_, k_ = per.index(chave[0]), ctx.tickers.index(chave[1])
                    unidades = valor / dados.preco[t_ - 1, k_] if valor else 0.0
                    resgate = (unidades * (dados.resgate_capital[k_] + dados.resgate_provento[k_])
                               if dados.resgate_capital is not None else 0.0)
                    ok = v["motivo"] == "perda_total" and bool(np.isclose(v["valor"], resgate, rtol=1e-12, atol=1e-12))
                if not ok:
                    falhas.append(f"{nome} {e} {chave}: tratamento do fim de série")
    assert not falhas, falhas[:10]
    assert total["venda ao último preço"] > 0 and total["perda total"] > 0, dict(total)


# ---------------------------------------------------------------------------
# 4. A régua CX e o A_ref
# ---------------------------------------------------------------------------


def test_4_mascaras_e_estrutura_das_variantes(ctx, esc, variantes):
    """
    Viés da régua: a CX de cada estratégia sorteia no universo ∩ avaliáveis da estratégia (a mesma exigência de dado,
    sem a aprovação), copia a estratégia (`espelho_de`) e roda depois dela; a regra principal decide no universo com a
    aprovada da estratégia; a "nunca vende" sorteia no universo ∩ aprovadas; o A_ref sorteia no universo inteiro pelo
    motor do A (nunca vende); todas são aleatórias (500 simulações, não determinísticas).
    """
    aval = ctx.qualidade()
    ordem = list(variantes)
    for e in ESTRATEGIAS:
        v, cx, nv = variantes[e], variantes["CX_" + e], variantes[e + estudo.SUFIXO_NUNCA]
        assert v.mecanismo == "tese" and not v.deterministico and v.familia == estudo.FAMILIA_QUALIDADE
        assert np.array_equal(v.mascara(ctx), esc)
        dec = v.selecionar(ctx)
        assert isinstance(dec, tese.DecisorAprovacao) and dec.aprovada is aval.aprovada[e]
        assert dec.permanencia == tese.PERMANENCIA_QUEBRADA_MESES == 12
        assert cx.espelho_de == e and cx.mecanismo == "tese" and not cx.deterministico
        assert np.array_equal(cx.mascara(ctx), esc & aval.avaliavel[e])
        assert ordem.index("CX_" + e) > ordem.index(e)
        assert nv.mecanismo == "nunca_vende" and nv.familia == estudo.FAMILIA_NUNCA_VENDE
        assert np.array_equal(nv.mascara(ctx), esc & aval.aprovada[e])
        assert nv.selecionar(ctx) is selection.selecionar_aleatorio
    a = estudo.variante_referencia()
    assert a.mecanismo == "nunca_vende" and np.array_equal(a.mascara(ctx), esc)
    assert a.selecionar(ctx) is selection.selecionar_aleatorio


def test_4_cx_de_producao_usa_a_agenda_da_mesma_simulacao(ctx, esc, variantes):
    """
    Viés de pareamento: pelo caminho de produção (`rodar_variante`, 4 simulações), a regra principal guarda uma agenda
    por semente (seed_base + i), igual à da trajetória daquela semente refeita aqui; a CX com a semente s copia a
    agenda s — o CAGR de cada simulação da CX de produção é, bit a bit, o da CX refeita com a agenda da mesma semente, e
    não o da agenda de outra semente (poder) —; a trajetória ilustrativa da CX é a da semente base; e as agendas são
    liberadas depois da CX.
    """
    aval = ctx.qualidade()
    f, tr, cu, ap = CEN_Q
    dados, n, m = ctx.dados(tr), ctx.cfg.n, _m(CEN_Q)
    kw = _kw(ctx, CEN_Q)
    kw_sem = {k: v for k, v in kw.items() if k != "guardar_holdings"}
    rod = kw["rebalancear"]
    inicio = ctx.periodos[int(np.argmax(rod))]
    for e in ("QMJ", "FSCORE"):
        estudo.rodar_variante(ctx, variantes[e], f, tr, n, n_sims=4, custo=cu, aporte=ap)
        chave = (e, f, tr, n, cu, ap)
        agendas = dict(ctx._agendas[chave])
        sementes = [ctx.cfg.seed_base + i for i in range(4)]
        assert sorted(agendas) == sementes
        for s in sementes:
            h = portfolio.simular_carteira_tese(dados, esc, tese.DecisorAprovacao(aval.aprovada[e]), n, m, s, **kw_sem).historico
            ag = tese.Agenda.da_trajetoria(h)
            assert _iguais(ag.vendas, agendas[s].vendas) and _iguais(ag.posicoes, agendas[s].posicoes)
            assert _iguais(ag.fracao, agendas[s].fracao), f"{e} s{s}: agenda ≠ trajetória da semente"
        rx = estudo.rodar_variante(ctx, variantes["CX_" + e], f, tr, n, n_sims=4, custo=cu, aporte=ap)
        assert chave not in ctx._agendas

        def cagr(mapa):
            quotas = {}
            for i, s in enumerate(sementes):
                h = portfolio.simular_carteira_tese(dados, esc & aval.avaliavel[e], tese.DecisorEspelhoPorSimulacao(mapa),
                                                    n, m, s, **kw_sem).historico
                quotas[i] = metrics.indice_quota(h)
            return estudo._cagr_por_simulacao(pd.DataFrame(quotas).reindex(ctx.periodos), inicio)

        assert _iguais(rx.cagr_sims, cagr(agendas)), f"{e}: a CX de produção não copia a agenda da mesma simulação"
        trocada = {s: agendas[sementes[(i + 1) % 4]] for i, s in enumerate(sementes)}
        assert not _iguais(rx.cagr_sims, cagr(trocada)), f"{e}: a agenda trocada não muda a CX (teste sem poder)"
        ilus = portfolio.simular_carteira_tese(dados, esc & aval.avaliavel[e], tese.DecisorEspelhoPorSimulacao(agendas),
                                               n, m, ctx.cfg.seed_base, **kw)
        assert not _difs(rx.ilustrativa.historico, ilus.historico)


def test_4_cx_segue_a_agenda_e_sorteia_so_no_grupo_avaliavel(ctx, esc, trajetorias):
    """
    Viés da régua: em cada rodada da CX (todas as estratégias, as sementes e os dois cenários) a fração investida é a
    da agenda; o número de vendas é o da agenda (limitado às posições com negócio) e só entre as com negócio; as abertas
    que ficam vêm antes no alvo; as novas são do universo ∩ avaliáveis da estratégia, com preço, fora da carteira e
    fora das vendidas, sem repetição, e completam as posições da agenda até onde o grupo deixa; e o número de vendas
    executadas é o do histórico.
    """
    aval = ctx.qualidade()
    falhas = []
    for (nome, e, cen, s), (r, g) in trajetorias.items():
        if nome != "CX":
            continue
        dados = ctx.dados(cen[1])
        agenda = tese.Agenda.da_trajetoria(trajetorias[("J", e, cen, s)][0].historico)
        mascara = esc & aval.avaliavel[e]
        h = r.historico
        for reg in g.rodadas:
            t = reg["t"]
            vend = [i for i, _ in reg["vender"]]
            com_negocio = [i for i in reg["abertas"] if dados.preco_negociado[t, i]]
            ficam = [i for i in reg["abertas"] if i not in vend]
            reforco = [i for i in ficam if dados.preco_negociado[t, i]]
            novas = reg["alvo"][len(reforco):]
            pool = mascara[t] & (dados.preco[t] > 0)
            pool[reg["abertas"]] = False
            falta = int(agenda.posicoes[t]) - len(ficam)
            if not (len(vend) == min(int(agenda.vendas[t]), len(com_negocio)) and set(vend) <= set(com_negocio)
                    and reg["fracao"] == agenda.fracao[t] and reg["alvo"][: len(reforco)] == reforco
                    and all(pool[i] for i in novas) and len(set(novas)) == len(novas)
                    and len(novas) == (min(falta, int(pool.sum())) if falta > 0 else 0)
                    and int(h["vendas_regra_periodo"].iloc[t]) == len(vend)):
                falhas.append(f"CX {e} {cen[0]} s{s} {ctx.periodos[t]}: rodada fora da agenda")
    assert not falhas, falhas[:10]


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_4_cx_nao_le_a_agenda_depois_de_t(ctx, esc, corte):
    """
    Viés de a régua ler a trajetória da estratégia adiante: com a agenda da semente trocada por lixo depois de t
    (vendas, posições e fração), a CX com a mesma semente faz, até t, as mesmas rodadas e a mesma trajetória bit a
    bit; depois de t, muda (poder). No QMJ e no F-score, 2 sementes, cenário principal.
    """
    aval = ctx.qualidade()
    t = ctx.periodos.index(corte)
    rng = np.random.default_rng(300 + t)
    dados, n, m, kw = ctx.dados(CEN_Q[1]), ctx.cfg.n, _m(CEN_Q), _kw(ctx, CEN_Q)
    falhas = []
    for e in ("QMJ", "FSCORE"):
        for s in SEMENTES:
            seed = ctx.cfg.seed_base + s
            h = portfolio.simular_carteira_tese(dados, esc, tese.DecisorAprovacao(aval.aprovada[e]), n, m, seed, **kw).historico
            agenda = tese.Agenda.da_trajetoria(h)
            lixo = tese.Agenda(vendas=agenda.vendas.copy(), posicoes=agenda.posicoes.copy(), fracao=agenda.fracao.copy())
            resto = len(lixo.vendas) - t - 1
            lixo.vendas[t + 1:] = rng.integers(0, 5, resto)
            lixo.posicoes[t + 1:] = rng.integers(0, n + 1, resto)
            lixo.fracao[t + 1:] = rng.random(resto)
            g0 = GravadorSemente(tese.DecisorEspelhoPorSimulacao({seed: agenda}))
            g1 = GravadorSemente(tese.DecisorEspelhoPorSimulacao({seed: lixo}))
            r0 = portfolio.simular_carteira_tese(dados, esc & aval.avaliavel[e], g0, n, m, seed, **kw)
            r1 = portfolio.simular_carteira_tese(dados, esc & aval.avaliavel[e], g1, n, m, seed, **kw)
            falhas += [f"{e} s{s}: {x}" for x in _comparar_ate(r0, r1, ctx.periodos, t)]
            if [x for x in g0.rodadas if x["t"] <= t] != [x for x in g1.rodadas if x["t"] <= t]:
                falhas.append(f"{e} s{s}: rodadas")
            assert _difs(r0.historico, r1.historico), "o lixo na agenda não mudou nada (teste sem poder)"
    assert not falhas, falhas[:10]


def test_4_a_ref_e_nunca_vende_nunca_vendem(ctx, trajetorias):
    """
    O A_ref é a régua da "nunca vende" com a mesma mecânica: nas duas, as unidades de toda posição nunca caem (salvo o
    fator de continuidade) enquanto a série existe — nenhuma venda; só o fim de série tira a posição.
    """
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per = ctx.periodos
    falhas = []
    for (nome, e, cen, s), (r, _) in trajetorias.items():
        if nome not in ("A_ref", "NUNCA"):
            continue
        dados = ctx.dados(cen[1])
        hp = r.holdings_por_periodo
        for t in range(1, len(per)):
            for tk, u in hp[per[t - 1]].items():
                k = pos[tk]
                if dados.presente[t, k] and hp[per[t]].get(tk, 0.0) < u * dados.fator_continuidade[t, k] * (1 - 1e-12):
                    falhas.append(f"{nome} {e} {cen[0]} s{s} {per[t]} {tk}: unidades caíram")
    assert not falhas, falhas[:10]


# ---------------------------------------------------------------------------
# 5. Custos, imposto e quota
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def producao(ctx, variantes):
    """
    As variantes do QMJ (regra principal, CX, "nunca vende") e o A_ref pelo caminho de produção (`rodar_variante`, 1
    simulação: a quota mediana é a da trajetória ilustrativa), com um espião em cada motor guardando os argumentos.
    """
    chamadas = defaultdict(list)
    saida = {}
    originais = {"tese": portfolio.simular_carteira_tese, "a": portfolio.simular_carteira}

    def espiao(nome):
        original = originais[nome]
        assinatura = inspect.signature(original)

        def f(*args, **kwargs):
            chamadas[espiao.atual].append((nome, assinatura.bind(*args, **kwargs).arguments))
            return original(*args, **kwargs)

        return f

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(portfolio, "simular_carteira_tese", espiao("tese"))
        mp.setattr(portfolio, "simular_carteira", espiao("a"))
        for cen in CENARIOS:
            f, tr, cu, ap = cen
            for chave in ("QMJ", "CX_QMJ", "QMJ" + estudo.SUFIXO_NUNCA, estudo.CHAVE_REFERENCIA):
                v = variantes[chave] if chave in variantes else estudo.variante_referencia()
                espiao.atual = (chave, cen)
                saida[(chave, cen)] = estudo.rodar_variante(ctx, v, f, tr, ctx.cfg.n, n_sims=1, custo=cu, aporte=ap)
    return saida, chamadas


@pytest.mark.parametrize("cen", CENARIOS)
def test_5_mesmo_motor_e_mesmos_argumentos_de_custo(ctx, producao, cen):
    """
    Viés de custo diferente entre a estratégia e a régua: `rodar_variante` chama, para a regra principal e a CX, o mesmo
    motor de tese, e para a "nunca vende" e o A_ref o mesmo motor do A, com o mesmo painel (o mesmo objeto), N, aporte,
    sementes, alíquota, tratamento do provento, CDI do caixa, calendário de rodadas e corretagem — só o decisor e a
    máscara mudam; e os dois pares têm, entre si, o mesmo painel, aporte, CDI, calendário, provento e corretagem.
    """
    _, chamadas = producao
    nunca, aref = "QMJ" + estudo.SUFIXO_NUNCA, estudo.CHAVE_REFERENCIA
    falhas = []
    for a, b, motor in (("QMJ", "CX_QMJ", "tese"), (nunca, aref, "a")):
        ca, cb = chamadas[(a, cen)], chamadas[(b, cen)]
        if not (len(ca) == len(cb) == 2 and all(x[0] == motor for x in ca + cb)):
            falhas.append(f"{a}/{b}: chamadas")
            continue
        for (_, x), (_, y) in zip(ca, cb):
            if set(x) != set(y):
                falhas.append(f"{a}/{b}: argumentos")
                continue
            for nome in x:
                if nome in ("selecionar", "mascara_universo"):
                    continue
                igual = (x[nome] is y[nome]) if nome == "dados" else _arg_igual(x[nome], y[nome])
                if not igual:
                    falhas.append(f"{a}/{b}: {nome}")
    _, t0 = chamadas[("QMJ", cen)][0]
    _, a0 = chamadas[(nunca, cen)][0]
    for nome in ("dados", "m", "n", "seed", "reinvestir_dividendos", "remunerar_caixa_cdi", "rebalancear", "corretagem",
                 "custo_caixa"):
        igual = (t0[nome] is a0[nome]) if nome == "dados" else _arg_igual(t0[nome], a0[nome])
        if not igual:
            falhas.append(f"principal/nunca vende: {nome}")
    assert t0["aliquota_ganho_capital"] == 0.15
    assert t0["corretagem"] is not None and t0["remunerar_caixa_cdi"] is not None
    assert not falhas, falhas


def _arg_igual(x, y) -> bool:
    """Igualdade de um argumento do motor: array a array; a tupla do custo do caixa (nº298) elemento a elemento."""
    if isinstance(x, np.ndarray):
        return _iguais(x, y)
    if isinstance(x, tuple):
        return isinstance(y, tuple) and len(x) == len(y) and all(_arg_igual(a, b) for a, b in zip(x, y))
    return x == y


def test_5_corretagem_por_ordem_e_imposto_refeitos_a_mao(ctx, trajetorias):
    """
    Viés de custo: em todas as trajetórias (regra principal, CX, "nunca vende" e A_ref; os dois cenários com
    corretagem), a corretagem de cada mês é a soma da tabela de corretagem (nº189–nº190) de cada ordem — cada abertura
    ou reforço (unidades novas × preço do mês) e cada venda (pela regra ou por fim de série) —, refeita aqui; no motor
    de tese, o imposto de cada mês é 15% do ganho líquido das vendas (venda − corretagem − custo de aquisição com a
    corretagem da compra), com o prejuízo (inclusive a perda total por deslistagem) compensado sem prazo — o imposto e
    o prejuízo acumulado refeitos num laço próprio são os do motor.
    """
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per = ctx.periodos
    tabela = custos.corretagem_do_custo("corretagem")
    falhas = []
    n_ordens = n_imposto = 0
    for (nome, e, cen, s), (r, _) in trajetorias.items():
        dados = ctx.dados(cen[1])
        rod = portfolio.calendario_rodadas(per, cen[0])
        h = r.historico
        compras = defaultdict(list)
        for t, k, valor in _compras(r, dados, per, pos):
            compras[t].append((k, valor))
        vendas = defaultdict(list)  # (k, valor, motivo)
        if nome in ("J", "CX"):
            for v in r.vendas:
                vendas[per.index(v["periodo"])].append((pos[v["ticker"]], v["valor"], v["motivo"]))
        else:
            for t, k, valor, tp in _saidas_fim_de_serie(r, dados, per, pos):
                vendas[t].append((k, valor if tp in (deslistagem.OUTRA_CLASSE, deslistagem.RENOMEADO) else 0.0,
                                  "fim_de_serie" if tp in (deslistagem.OUTRA_CLASSE, deslistagem.RENOMEADO) else "perda_total"))
        custo_base = defaultdict(float)
        prejuizo = 0.0
        for t, p in enumerate(per):
            esperado = sum(tabela.custo_venda(v, p) for _, v, mot in vendas[t] if mot != "perda_total" and v > 0)
            esperado += sum(tabela.custo(v, p) for _, v in compras[t])
            n_ordens += len(compras[t]) + len(vendas[t])
            if not np.isclose(h["corretagem_periodo"].iloc[t], esperado, rtol=1e-9, atol=1e-7):
                falhas.append(f"{nome} {e} {cen[0]} s{s} {p}: corretagem")
            if nome not in ("J", "CX"):
                continue
            ganho, vendido = 0.0, 0.0
            for k, v, mot in vendas[t]:
                if mot == "perda_total":
                    prejuizo += custo_base.pop(k, 0.0)
                    # o resgate da perda total (nº298) é venda sem custo próprio; a parte de provento não entra no ganho
                    if v > 0 and dados.resgate_capital is not None:
                        cap, prov = dados.resgate_capital[k], dados.resgate_provento[k]
                        capital = v * cap / (cap + prov) if cap + prov > 0 else 0.0
                        ganho += capital
                        vendido += capital
                    continue
                ganho += v - tabela.custo_venda(v, p) - custo_base.pop(k, 0.0)
                vendido += v
            imposto = 0.0
            if rod[t] or vendido > 0:
                if ganho >= 0:  # a compensação sem prazo (regra da Receita para pessoa física), refeita aqui
                    usado = min(prejuizo, ganho)
                    imposto, prejuizo = 0.15 * (ganho - usado), prejuizo - usado
                else:
                    prejuizo += -ganho
            for k, v in compras[t]:
                custo_base[k] += v + tabela.custo(v, p)
            n_imposto += imposto > 0
            if not (np.isclose(h["imposto_pago_periodo"].iloc[t], imposto, rtol=1e-9, atol=1e-7)
                    and np.isclose(h["prejuizo_acumulado_fim_periodo"].iloc[t], prejuizo, rtol=1e-9, atol=1e-6)):
                falhas.append(f"{nome} {e} {cen[0]} s{s} {p}: imposto/prejuízo")
    assert not falhas, falhas[:10]
    assert n_ordens > 0 and n_imposto > 0


@pytest.mark.parametrize("cen", CENARIOS)
def test_5_identidade_da_quota_com_o_custo_medido_no_instante(ctx, producao, cen):
    """
    Viés de medida da quota: na regra principal, na CX, na "nunca vende" e no A_ref de produção (1 simulação): (i)
    V(t) = V_antes(t) + aporte(t); (ii) a quota devolvida é a da nº227, refeita num laço próprio:
    r(t) = [(V_antes + c)/V(t−1)]·[V/(V + c)] − 1, c = corretagem + imposto do mês; (iii) V_antes(t) + c(t) é o valor de
    mercado do que havia em t−1, refeito à mão (unidades × fator × preço de t, a saída por fim de série ao último preço,
    o caixa com o CDI do mês e, no `carteira`, o provento). O mesmo CDI e o mesmo provento para todas. Só identidades.
    """
    resultados, _ = producao
    dados = ctx.dados(cen[1])
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per = ctx.periodos
    cdi = ctx.cdi().to_numpy()
    custo_cx = portfolio.custo_caixa_do_cenario(per, cen[2])
    reinvestir = cen[1] == "carteira"
    for chave in ("QMJ", "CX_QMJ", "QMJ" + estudo.SUFIXO_NUNCA, estudo.CHAVE_REFERENCIA):
        r = resultados[(chave, cen)]
        h = r.ilustrativa.historico
        V, Va, ap = (h[c].to_numpy(dtype=float) for c in ("valor_carteira", "valor_antes_aporte", "aporte_periodo"))
        imposto = h["imposto_pago_periodo"] if "imposto_pago_periodo" in h else pd.Series(0.0, index=h.index)
        c = (h["corretagem_periodo"].fillna(0.0) + imposto.fillna(0.0)).to_numpy(dtype=float)
        escala = max(1.0, float(np.abs(V).max()))
        assert bool(np.abs(V - Va - ap).max() <= 1e-9 * escala), f"{chave}: V − V_antes ≠ aporte"
        q = np.ones(len(per))
        for t in range(1, len(per)):
            if V[t - 1] == 0:
                ret = 0.0
            else:
                fator = V[t] / (V[t] + c[t]) if (c[t] != 0 and V[t] + c[t] > 0) else 1.0
                ret = (Va[t] + c[t]) / V[t - 1] * fator - 1.0
            q[t] = q[t - 1] * (1.0 + ret)
        assert bool(np.allclose(r.quota["mediana"].to_numpy(dtype=float), q, rtol=1e-12, atol=0.0)), f"{chave}: quota"
        caixa, div = h["caixa_ocioso_fim_periodo"].to_numpy(dtype=float), h["dividendos_periodo"].to_numpy(dtype=float)
        errados = []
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
                errados.append(per[t])
        assert not errados, f"{chave}: V_antes + custo ≠ valor de mercado em {errados[:5]}"
        assert (c > 0).any()


# ---------------------------------------------------------------------------
# 6. As regras do J nas trajetórias
# ---------------------------------------------------------------------------


def test_6_regras_de_compra_venda_tamanho_e_peso(ctx, esc, trajetorias):
    """
    Nas trajetórias da regra principal (6 estratégias, as sementes, os dois cenários):
    - toda abertura é de empresa aprovada no mês, no universo, com negócio e preço no mês, numa rodada; todo reforço, de
      posição aprovada no mês com negócio;
    - toda venda pela regra é de posição não aprovada no mês, com 12 meses ou mais desde a 1ª compra e com negócio; e
      toda posição não aprovada com 12 meses ou mais e negócio numa rodada é vendida (a regra é cumprida);
    - a carteira nunca passa de N posições, e nenhuma posição comprada passa de 1/N do patrimônio da rodada;
    na CX, carteira ≤ N e peso ≤ 1/N; na "nunca vende", no máximo N sorteadas por rodada, todas aprovadas, no universo e
    com negócio. Em todas: nenhuma compra em mês sem negócio, e nenhum banco ou seguradora comprado.
    """
    aval, fin = ctx.qualidade(), ctx._qualidade["insumos"].financeira
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per, N = ctx.periodos, ctx.cfg.n
    falhas = []
    contagem = defaultdict(int)
    for (nome, e, cen, s), (r, g) in trajetorias.items():
        dados = ctx.dados(cen[1])
        rod = portfolio.calendario_rodadas(per, cen[0])
        h = r.historico
        rot = f"{nome} {e} {cen[0]} s{s}"
        hp = r.holdings_por_periodo
        for t, k, _ in _compras(r, dados, per, pos):
            tk = ctx.tickers[k]
            antes = hp[per[t - 1]] if t else {}
            nova = tk not in antes
            if not dados.preco_negociado[t, k] or not rod[t]:
                falhas.append(f"{rot} {per[t]} {tk}: compra sem negócio ou fora de rodada")
            if nome != "A_ref" and fin[k]:
                falhas.append(f"{rot} {per[t]} {tk}: banco/seguradora comprado")
            if nome in ("J", "NUNCA") and not aval.aprovada[e][t, k]:
                falhas.append(f"{rot} {per[t]} {tk}: compra de não aprovada")
            if nome == "CX" and nova and not (esc[t, k] and aval.avaliavel[e][t, k]):
                falhas.append(f"{rot} {per[t]} {tk}: abertura fora do grupo avaliável")
            if nome in ("J", "NUNCA") and nova and not esc[t, k]:
                falhas.append(f"{rot} {per[t]} {tk}: abertura fora do universo")
            if nome in ("J", "CX"):
                teto = (h["valor_carteira"].iloc[t] + h["corretagem_periodo"].iloc[t]) / N
                if hp[per[t]][tk] * dados.preco[t, k] > teto * (1 + 1e-9):
                    falhas.append(f"{rot} {per[t]} {tk}: posição acima de 1/N na compra")
            if nome == "J":
                contagem["aberturas" if nova else "reforços"] += 1
                if not nova and not esc[t, k]:
                    contagem["reforço fora do universo"] += 1
        if nome in ("J", "CX") and (h["n_ativos_carteira"] > N).any():
            falhas.append(f"{rot}: carteira com mais de N")
        if nome in ("NUNCA", "A_ref") and (h["n_selecionados"] > N).any():
            falhas.append(f"{rot}: mais de N sorteadas")
        if nome != "J":
            continue
        vendas = defaultdict(set)
        for v in r.vendas:
            if v["motivo"] == "quebrada":
                vendas[v["periodo"]].add(v["ticker"])
        for reg in g.rodadas:
            t = reg["t"]
            for i in reg["abertas"]:
                tk, mc = ctx.tickers[i], reg["mes_compra"][i]
                deve = (not aval.aprovada[e][t, i]) and (mc < 0 or t - mc >= tese.PERMANENCIA_QUEBRADA_MESES)
                vendeu = tk in vendas[per[t]]
                if vendeu and not deve:
                    falhas.append(f"{rot} {per[t]} {tk}: venda fora da regra")
                if deve and dados.preco_negociado[t, i] and not vendeu:
                    falhas.append(f"{rot} {per[t]} {tk}: a regra mandava vender")
                if vendeu and mc >= 0 and t - mc < 12:
                    falhas.append(f"{rot} {per[t]} {tk}: venda antes de 12 meses")
                contagem["vendas"] += vendeu
    assert not falhas, falhas[:10]
    assert contagem["aberturas"] > 0 and contagem["vendas"] > 0, dict(contagem)


# ---------------------------------------------------------------------------
# 7. Outros vieses
# ---------------------------------------------------------------------------


def _mes_com_maior_pool(m: np.ndarray, rod: np.ndarray) -> int:
    contagem = np.where(rod, m.sum(axis=1), -1)
    return int(np.argmax(contagem))


@pytest.mark.parametrize("estrategia", ("QMJ", "FSCORE", "CRESCIMENTO"))
def test_7_sorteio_uniforme_entre_as_aprovadas_e_as_avaliaveis(ctx, esc, estrategia):
    """
    Viés da ordem dos tickers no sorteio: numa rodada com a carteira vazia (o mês com mais aprovadas), em 3.000
    sementes, cada aprovada com negócio é sorteada pela regra principal com a mesma frequência (qui-quadrado, p > 10⁻³),
    nenhuma fora do grupo; o mesmo para as novas da CX entre as avaliáveis. A ordem alfabética não pesa.
    """
    aval = ctx.qualidade()
    dados = ctx.dados(CEN_Q[1])
    rod = portfolio.calendario_rodadas(ctx.periodos, "Q")
    N = ctx.cfg.n
    K = len(ctx.tickers)
    zeros, sem_compra = np.zeros(K), np.full(K, -1, dtype=int)
    grupo_j = esc & aval.aprovada[estrategia] & dados.preco_negociado & (dados.preco > 0)
    t = _mes_com_maior_pool(grupo_j, rod)
    pool = np.flatnonzero(grupo_j[t])
    assert len(pool) > N, f"{estrategia}: poucas aprovadas para o teste"
    cont = defaultdict(int)
    dec = tese.DecisorAprovacao(aval.aprovada[estrategia])
    for s in range(3000):
        estado = dec.iniciar(dados, esc, N, np.random.default_rng(s))
        d = estado.rodada(t, zeros, sem_compra, dados.preco[t])
        assert len(d.alvo) == N and set(d.alvo) <= set(pool.tolist())
        for i in d.alvo:
            cont[i] += 1
    obs = np.array([cont[i] for i in pool], dtype=float)
    assert stats.chisquare(obs).pvalue > 1e-3, f"{estrategia}: sorteio da regra principal não uniforme"

    grupo_x = esc & aval.avaliavel[estrategia] & (dados.preco > 0)
    pool_x = np.flatnonzero(grupo_x[t])
    agenda = tese.Agenda(vendas=np.zeros(len(ctx.periodos), dtype=int), posicoes=np.full(len(ctx.periodos), N),
                         fracao=np.ones(len(ctx.periodos)))
    cont = defaultdict(int)
    for s in range(3000):
        estado = tese.DecisorEspelho(agenda).iniciar(dados, grupo_x, N, np.random.default_rng(s))
        d = estado.rodada(t, zeros, sem_compra, dados.preco[t])
        assert len(d.alvo) == N and set(d.alvo) <= set(pool_x.tolist())
        for i in d.alvo:
            cont[i] += 1
    obs = np.array([cont[i] for i in pool_x], dtype=float)
    assert stats.chisquare(obs).pvalue > 1e-3, f"{estrategia}: sorteio da CX não uniforme"


def test_7_sinal_de_um_mes_so_depende_do_mes(ctx):
    """
    Viés de misturar meses: os sinais e a avaliação calculados só sobre 30 meses sorteados, fora de ordem, dão, bit a
    bit, as linhas correspondentes do cálculo inteiro.
    """
    ins, sinais, aval = ctx._qualidade["insumos"], ctx._qualidade["sinais"], ctx.qualidade()
    linhas = np.random.default_rng(7).permutation(len(ctx.periodos))[:30]
    s = qualidade.calcular_sinais({c: v[linhas] for c, v in ins.ex.items()}, ins.beta[linhas], ins.ke_nominal[linhas],
                                  ins.rf[linhas], ins.quantidade[linhas])
    a = qualidade.avaliar(s, ins.excluida[linhas])
    mudou = [n for n in sinais if not _iguais(s[n], sinais[n][linhas])]
    mudou += [f"{n} {e}" for e in ESTRATEGIAS for n in ("avaliavel", "score", "aprovada")
              if not _iguais(getattr(a, n)[e], getattr(aval, n)[e][linhas])]
    assert not mudou, mudou


def test_7_alinhamento_universo_e_janela_do_config(ctx, esc):
    """
    Viés de desalinhamento e de janela escolhida depois: os insumos do J têm os meses e tickers do painel do motor
    (um mês deslocado seria olhar adiante), os tickers em ordem alfabética, o universo só com negócio e dentro da vida
    de preço; aprovada ⊂ avaliável; bancos e seguradoras nunca avaliáveis; o QMJ avaliável = algum componente avaliável
    (nº247); e a janela do config é a do H e do I, 2001-01 a 2025-12 (nº247), com as 6 estratégias.
    """
    ins, aval = ctx._qualidade["insumos"], ctx.qualidade()
    for tr in ("nenhum", "acao", "carteira"):
        d = ctx.dados(tr)
        assert d.periodos == ins.periodos == list(ctx.periodos) and d.tickers == ins.tickers == list(ctx.tickers)
        assert not (esc & ~d.preco_negociado).any() and not (esc & ~d.presente).any()
    assert list(ctx.tickers) == sorted(ctx.tickers)
    for e in ESTRATEGIAS:
        assert not (aval.aprovada[e] & ~aval.avaliavel[e]).any(), e
        assert not aval.avaliavel[e][:, ins.financeira].any(), e
    assert np.array_equal(aval.avaliavel["QMJ"], np.any([aval.avaliavel[c] for c in qualidade.COMPONENTES_QMJ], axis=0))
    assert set(ctx.cfg.extra["estrategias"]) == set(ESTRATEGIAS) and "inicio_estrategia" not in ctx.cfg.extra
    assert (ctx.cfg.periodo_inicio, ctx.cfg.periodo_fim) == ("2001-01", "2025-12")
    assert {"BBDC4", "ITUB4", "BBAS3"} <= {ctx.tickers[k] for k in np.flatnonzero(ins.financeira)}


def test_7_exclusao_de_financeira_e_sem_exercicio_e_point_in_time(ctx, brutos):
    """
    Viés de dado do futuro na classificação (achado A2 desta auditoria, que a regra da nº247 tornou relevante: a
    segurança pode ser avaliada só pelo β). A empresa é excluída no mês se o último exercício já divulgado é de banco
    ou de seguradora, ou se ainda não há exercício divulgado — refeito aqui pelo `Format` do exercício t da janela;
    nenhuma empresa sem exercício divulgado é avaliável em nenhuma estratégia.
    """
    ins, aval = ctx._qualidade["insumos"], ctx.qualidade()
    dem = brutos["dem"]
    d = dem[pd.to_datetime(dem["DATA_BALANCO"]).dt.month == 12]
    fmt = {(str(t), int(pd.Timestamp(b).year)): str(f) for t, b, f in zip(d["TICKER"], d["DATA_BALANCO"], d["Format"])}
    esperado = np.zeros(ins.ano_final.shape, dtype=bool)
    for k, tk in enumerate(ctx.tickers):
        for t in range(len(ctx.periodos)):
            a = int(ins.ano_final[t, k])
            esperado[t, k] = a < 0 or fmt.get((tk, a), "") in ("Banco Bra", "Insur Bra")
    assert np.array_equal(ins.excluida, esperado)
    sem_exercicio = ins.ano_final < 0
    assert sem_exercicio.any()
    for e in ESTRATEGIAS:
        assert not (aval.avaliavel[e] & sem_exercicio).any(), e

