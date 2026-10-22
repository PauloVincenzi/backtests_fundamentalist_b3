"""
Data de decisão no último pregão da B3 e premissas emitidas até ele (nº239, as pendências 2 e 3 da nº235).

(a) a data de decisão de todo mês é o último pregão (o COTAHIST, lido à parte do motor e do pipeline);
(b) nenhum fundamento entra com `DATA_DISPONIVEL` no pregão da decisão ou depois;
(c) nenhuma premissa de mercado entra com data de emissão depois do pregão da decisão;
(d) perturbação: todo dado posterior à decisão de t trocado por outro não muda nada até t, em 3 datas (um dezembro,
    um feriado da B3 no fim do mês e um mês comum), no pipeline (base final e premissas) e no motor (métricas, timing e
    as decisões de D, E, F e G).

Os testes sem `dados` usam as funções dos notebooks do pipeline sobre dado sintético; os outros precisam de `data/`.
"""
from __future__ import annotations

import contextlib
import dataclasses
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, data_io, estudo, portfolio, valor_justo

RAIZ = Path(__file__).resolve().parents[2]
SCRIPTS = RAIZ / "src" / "scripts"
# 2007-12: último pregão 28/12 (sexta), último dia seg-sex 31/12; 2013-03: Sexta-Feira Santa em 29/03, pregão 28/03
DATAS_CORTE = ("2007-12", "2013-03", "2021-09")
JANELA = ("1996-01", "2025-12")


def _executar_notebook(nome: str, contem: tuple[str, ...]) -> dict:
    """As células de código do notebook que contêm algum dos trechos, executadas em ordem num namespace (sem saída)."""
    nb = json.loads((SCRIPTS / nome).read_text(encoding="utf-8"))
    ns: dict = {"__name__": f"notebook_{nome}"}
    with contextlib.redirect_stdout(io.StringIO()):
        for i, c in enumerate(nb["cells"]):
            fonte = "".join(c["source"])
            if c["cell_type"] == "code" and any(t in fonte for t in contem):
                exec(compile(fonte, f"{nome}#{i}", "exec"), ns)
    return ns


@pytest.fixture(scope="module")
def consolidacao():
    """As funções do `_consolidar_dados` (configuração, calendário, blocos, montagem e o autoteste sintético)."""
    return _executar_notebook("_consolidar_dados.ipynb", ("REPO_ROOT = Path.cwd()", "def carregar_pregoes", "def data_decisao",
                                                          "def bloco_fundamentos", "def montar_base", "def consolidar"))


@pytest.fixture(scope="module")
def macro():
    """As funções do `_extrair_series_macro_economatica` que montam as premissas (sem ler o Excel)."""
    return _executar_notebook("_extrair_series_macro_economatica.ipynb",
                              ("REPO_ROOT = Path.cwd()", "def _ns(", "def calendario_pregoes", "def montar_premissas"))


# ---------------------------------------------------------------------------
# Sem dados: as regras do pipeline sobre dado sintético
# ---------------------------------------------------------------------------


def test_consolidacao_decide_no_ultimo_pregao_e_nao_no_31_de_dezembro(consolidacao):
    # 31/12/2020 (quinta) sem pregão: a decisão de dezembro é 30/12, e o balanço divulgado em 30/12 entra só em janeiro
    ns = consolidacao
    base, _ = ns["consolidar"](*ns["_dados_sinteticos"]())
    v = base.set_index(["TICKER_ECONOMATICA", "MES"])
    assert v.loc[("BBBB4", "2020-12"), "DATA_DECISAO"] == pd.Timestamp("2020-12-30")
    assert v.loc[("BBBB4", "2020-12"), "DEM__DATA_BALANCO"] == pd.Timestamp("2020-06-30")
    assert v.loc[("BBBB4", "2021-01"), "DEM__DATA_BALANCO"] == pd.Timestamp("2020-09-30")
    assert v.loc[("BBBB4", "2021-01"), "DEM__MESES_REPLICADO"] == 0
    with pytest.raises(RuntimeError, match="sem pregao"):
        ns["data_decisao"](pd.Series(["2030-01"]), ns["_dados_sinteticos"]()[-1])


def test_premissas_decidem_no_ultimo_pregao_sintetico(macro):
    # o CDI anda em 31/12/2004 e a B3 não abre: a decisão é 30/12, a NTN-B de dezembro (taxa de 31/12) dá lugar à de
    # novembro e a Selic do juro real acumula só até 30/12
    ns = macro
    dias = pd.bdate_range("2004-10-01", "2005-02-28")
    ibov = pd.Series(1.0, index=dias[dias != pd.Timestamp("2004-12-31")])
    meses = pd.period_range("2004-11", "2005-01", freq="M")
    dec = ns["datas_decisao"](meses, ns["calendario_pregoes"](ibov))
    assert dec.iloc[1] == pd.Timestamp("2004-12-30") and ns["datas_decisao"](meses, dias).iloc[1] == pd.Timestamp("2004-12-31")
    taxas = pd.DataFrame({"X": [8.0, 7.0, 6.0], "Y": [9.0, 8.0, 7.0]}, index=meses)
    venc = {"X": pd.Timestamp("2012-05-15"), "Y": pd.Timestamp("2017-05-15")}
    j = ns["juro_real_ntnb_mensal"](taxas, venc, dec, ns["datas_decisao"](meses, dias))
    assert j["ntnb_mes_taxa"].tolist() == ["2004-11", "2004-11", "2005-01"]
    indice = pd.Series(1.0004 ** np.arange(1, len(dias) + 1), index=dias)
    t = ns["taxa_ate_decisao"](indice, dias, dec)
    assert t["n_du"].iloc[1] == len(pd.bdate_range("2004-12-01", "2004-12-30"))


# ---------------------------------------------------------------------------
# Com dados: (a), (b) e (c)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def pregoes_cotahist():
    """O último pregão de cada mês de 1996 a 2025 pelo COTAHIST (só a data das linhas de negócio), à parte do motor."""
    if not (data_io.DATA_DIR / "B3_COTAHIST").exists():
        pytest.skip("data/ não existe neste ambiente")
    datas = set()
    for ano in range(int(JANELA[0][:4]), int(JANELA[1][:4]) + 1):
        with open(data_io.DATA_DIR / "B3_COTAHIST" / f"COTAHIST_A{ano}.TXT", "rb") as f:
            for linha in f:
                if linha[:2] == b"01":
                    datas.add(linha[2:10].decode())
    dias = pd.DatetimeIndex(pd.to_datetime(sorted(datas), format="%Y%m%d"))
    return pd.Series(dias, index=dias).groupby(dias.strftime("%Y-%m")).max()


@pytest.mark.dados
def test_a_data_de_decisao_e_o_ultimo_pregao_em_todo_mes(pregoes_cotahist):
    p = pregoes_cotahist
    meses = list(pd.period_range(*JANELA, freq="M").astype(str))
    assert list(p.index) == meses
    # o calendário do motor (o Ibovespa) é o do COTAHIST
    assert (valor_justo.ultimo_pregao_por_mes().reindex(meses) == p).all()
    # a base final
    base = data_io.load_base_final([]).drop_duplicates(["MES", "DATA_DECISAO"])
    assert not base["MES"].duplicated().any(), "DATA_DECISAO diferente entre tickers do mesmo mês"
    dec_base = base.set_index("MES")["DATA_DECISAO"]
    errados = [m for m in dec_base.index if dec_base[m] != p[m]]
    assert not errados, f"DATA_DECISAO da base fora do último pregão: {errados[:10]}"
    # as premissas de mercado
    prem = data_io.load_premissas_mercado().loc[JANELA[0]:JANELA[1]]
    errados = [m for m in prem.index if pd.Timestamp(prem.loc[m, "data_decisao"]) != p[m]]
    assert not errados, f"data_decisao das premissas fora do último pregão: {errados[:10]}"
    # e a data que o valor justo usa
    dec_vj = valor_justo.datas_de_decisao(meses, data_io.load_base_final([]), prem, valor_justo.ultimo_pregao_por_mes())
    assert (pd.DatetimeIndex(dec_vj) == pd.DatetimeIndex(p.to_numpy())).all()


@pytest.mark.dados
def test_b_nenhum_fundamento_divulgado_no_pregao_da_decisao_ou_depois(pregoes_cotahist):
    base = data_io.load_base_final(["DEM__DATA_DISPONIVEL", "QTD__DATA_DISPONIVEL", "DEM__DATA_BALANCO"])
    pregao = pd.to_datetime(base["MES"].map(pregoes_cotahist))
    for col in ("DEM__DATA_DISPONIVEL", "QTD__DATA_DISPONIVEL"):
        disp = pd.to_datetime(base[col])
        depois = disp.notna() & (disp >= pregao)
        assert not depois.any(), f"{col}: {int(depois.sum())} linhas com dado divulgado no pregão ou depois"
    # a DATA_DISPONIVEL da linha é a do balanço de origem (os Indicadores Financeiros vêm da mesma chave)
    dem = data_io.load_demonstrativos([]).set_index(["TICKER", "DATA_BALANCO"])["DATA_DISPONIVEL"]
    tem = base["DEM__DATA_BALANCO"].notna()
    origem = dem.reindex(list(zip(base.loc[tem, "TICKER_ECONOMATICA"], base.loc[tem, "DEM__DATA_BALANCO"])))
    assert (pd.to_datetime(origem.to_numpy()) == pd.to_datetime(base.loc[tem, "DEM__DATA_DISPONIVEL"]).to_numpy()).all()


@pytest.mark.dados
def test_c_nenhuma_premissa_emitida_depois_do_pregao_da_decisao(pregoes_cotahist, macro):
    prem = pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH)  # todas as colunas (o motor lê só as que usa)
    prem = prem.assign(mes=prem["mes"].astype(str)).set_index("mes").sort_index().loc[JANELA[0]:JANELA[1]]
    pregao = pd.to_datetime(prem.index.map(pregoes_cotahist))
    # Focus (g e IPCA esperado): publicado até o pregão
    for col in ("g_data_validade", "ipca_esperado_data_validade"):
        d = pd.to_datetime(prem[col])
        assert not (d.notna() & (d > pregao)).any(), col
    # IPCA realizado: o mês de referência foi divulgado (dia 15 do mês seguinte) até o pregão
    ref = pd.PeriodIndex(prem["ipca_mes_ref_divulgado"].astype(str), freq="M")
    divulgacao = pd.to_datetime([f"{(r + 1).year}-{(r + 1).month:02d}-15" for r in ref])
    assert (divulgacao <= pregao).all()
    # NTN-B: a taxa usada é a de um mês cujo último dia útil do CDI (a data da taxa mensal) não passa do pregão
    longo = pd.read_parquet(data_io.SERIES_MACRO_PATH, columns=["serie", "data", "valor"])
    cdi = longo[longo["serie"] == "cdi_indice"].set_index("data")["valor"].sort_index()
    cal = macro["calendario_dias_uteis"](cdi)
    ntnb = prem.dropna(subset=["juro_real_ntnb"])
    meses_taxa = pd.PeriodIndex(ntnb["ntnb_mes_taxa"].astype(str), freq="M")
    data_taxa = macro["datas_decisao"](meses_taxa, cal)
    assert (pd.DatetimeIndex(data_taxa.to_numpy()) <= pd.to_datetime(ntnb.index.map(pregoes_cotahist))).all()
    assert (ntnb.index.str.endswith("-12") == (ntnb["ntnb_mes_taxa"].astype(str) != ntnb.index)).all(), \
        "só em dezembro a taxa do mês é de depois do pregão"
    # Selic do juro real: o índice só até o pregão da decisão, refeito à mão
    selic = longo[longo["serie"] == "selic_indice"].set_index("data")["valor"].sort_index()
    nivel = selic.reindex(pregao, method="ffill").to_numpy()
    n_du = np.array([((cal > a) & (cal <= b)).sum() for a, b in zip(pregao[:-1], pregao[1:])])
    taxa = (nivel[1:] / nivel[:-1]) ** (252 / n_du) - 1
    assert np.allclose(prem["selic_ate_decisao"].to_numpy()[1:], taxa, rtol=1e-12, atol=0)
    sel = prem["origem_juro_real"].str.startswith("Selic").to_numpy()
    esperado = np.where(prem["origem_juro_real"] == "Selic - Focus BCB",
                        (1 + prem["selic_ate_decisao"]) / (1 + prem["ipca_esperado_12m"]) - 1,
                        (1 + prem["selic_ate_decisao"]) / (1 + prem["ipca_12m_divulgado"]) - 1)
    assert np.allclose(prem["juro_real_10a"].to_numpy()[sel], esperado[sel], rtol=1e-12, atol=0)


@pytest.mark.dados
def test_premissas_gravadas_sao_as_do_codigo_atual(macro):
    # a montagem de hoje sobre a base longa gravada reproduz as premissas gravadas (a extração rodou no código corrigido)
    longo = pd.read_parquet(data_io.SERIES_MACRO_PATH)
    prem, mes_corte, venc = _premissas_do_codigo(macro, longo)
    buf = io.BytesIO()
    prem.to_parquet(buf, index=False)  # a mesma ida e volta do parquet da gravação (None -> NaN)
    prem = pd.read_parquet(io.BytesIO(buf.getvalue()))
    gravadas = pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH)
    pd.testing.assert_frame_equal(prem.reset_index(drop=True), gravadas[prem.columns].reset_index(drop=True),
                                  check_dtype=False)


def _premissas_do_codigo(ns, longo):
    cad = pd.read_csv(data_io.DATA_DIR / "series_macro_economatica" / "ntnb_cadastro.csv", parse_dates=["vencimento"])
    venc = {r.codigo: r.vencimento for r in cad.itertuples() if r.usada}
    manifest = json.loads((data_io.DATA_DIR / "series_macro_economatica" / "manifest.json").read_text(encoding="utf-8"))
    mes_corte = pd.Period(manifest["consolidacao"]["mes_descartado_a_partir_de"], freq="M")
    return ns["montar_premissas"](longo, venc, mes_corte), mes_corte, venc


# ---------------------------------------------------------------------------
# (d) Perturbação: o dado posterior à decisão de t não muda nada até t
# ---------------------------------------------------------------------------


def _fator(rng, n):
    return np.exp(rng.normal(0.0, 0.5, size=n))


COLUNAS_DECISAO_PREMISSAS = ["data_decisao", "juro_real_10a", "origem_juro_real", "juro_real_ntnb", "ntnb_mes_taxa",
                             "selic_ate_decisao", "ipca_esperado_12m", "ipca_esperado_data_validade", "g_longo_prazo",
                             "origem_g", "g_data_validade", "ipca_mes_ref_divulgado", "ipca_12m_divulgado"]


@pytest.mark.dados
@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_d_premissas_ate_t_nao_mudam_com_dado_emitido_depois(macro, pregoes_cotahist, corte):
    """
    Perturbado, com a data de emissão depois do pregão de t: CDI, Selic e Ibovespa diários (valores, com a ordem do
    índice mantida), as taxas mensais da NTN-B cujo último dia útil do CDI no mês é depois do pregão (em dezembro, a do
    próprio mês), o IPCA divulgado depois (dia 15 do mês seguinte) e todo Focus publicado depois (1º dia útil da semana
    seguinte à pesquisa). As premissas que decidem, até t, ficam iguais.
    """
    ns, rng = macro, np.random.default_rng(7)
    p = pd.Timestamp(pregoes_cotahist[corte])
    longo = pd.read_parquet(data_io.SERIES_MACRO_PATH)
    cdi = longo[longo["serie"] == "cdi_indice"].set_index("data")["valor"].sort_index()
    cal = ns["calendario_dias_uteis"](cdi)
    pert = longo.copy()
    data = pd.to_datetime(pert["data"])
    for serie in ("cdi_indice", "selic_indice", "ibovespa"):
        m = (pert["serie"] == serie) & (data > p)
        idx = pert.index[m][np.argsort(data[m].to_numpy())]
        pert.loc[idx, "valor"] = pert.loc[idx, "valor"].to_numpy() * np.cumprod(rng.uniform(1.0, 1.002, len(idx)))
    mensal = pert["serie"].isin(["ntnb_taxa", "selic_over_ipea"])
    data_mensal = pd.Series(pd.NaT, index=pert.index)
    data_mensal[mensal] = ns["datas_decisao"](pd.PeriodIndex(data[mensal], freq="M"), cal).to_numpy()
    m = mensal & (data_mensal > p)
    pert.loc[m, "valor"] = pert.loc[m, "valor"].to_numpy() * _fator(rng, int(m.sum()))
    ipca = pert["serie"].isin(["ipca_indice", "ipca_mes"])
    divulga = pd.to_datetime([f"{(d + pd.offsets.MonthBegin(1)).year}-{(d + pd.offsets.MonthBegin(1)).month:02d}-15"
                              for d in data[ipca]])
    m = ipca.copy()
    m[ipca] = divulga > p
    pert.loc[m, "valor"] = pert.loc[m, "valor"].to_numpy() * _fator(rng, int(m.sum()))
    focus = pert["serie"].isin(["ipca_esperado_12m", "pib_esperado_ano"])
    m = focus.copy()
    m[focus] = ns["data_publicacao_focus"](data[focus], cal) > p
    pert.loc[m, "valor"] = pert.loc[m, "valor"].to_numpy() + rng.normal(0.0, 2.0, int(m.sum()))
    assert m.sum() > 0
    a, _, _ = _premissas_do_codigo(ns, longo)
    b, _, _ = _premissas_do_codigo(ns, pert)
    a, b = a.set_index("mes").loc[:corte, COLUNAS_DECISAO_PREMISSAS], b.set_index("mes").loc[:corte, COLUNAS_DECISAO_PREMISSAS]
    pd.testing.assert_frame_equal(a, b)
    depois = (_premissas_do_codigo(ns, longo)[0].set_index("mes").loc[corte:].iloc[1:13, :]["juro_real_10a"]
              != _premissas_do_codigo(ns, pert)[0].set_index("mes").loc[corte:].iloc[1:13, :]["juro_real_10a"])
    assert depois.any(), "a perturbação não chegou ao futuro (teste sem poder)"


@pytest.fixture(scope="module")
def fontes_reduzidas(consolidacao, pregoes_cotahist):
    """
    As 7 fontes da consolidação, o universo e a elegibilidade, para as empresas com balanço divulgado entre o último
    pregão e o último dia seg-sex de uma das datas de corte (o caso que a correção muda) e uma amostra de outras 40.
    """
    ns = consolidacao
    with contextlib.redirect_stdout(io.StringIO()):
        universo, _ = ns["carregar_universo"](ns["DIR_UNIVERSO_INVESTIVEL"])
        eleg, _ = ns["carregar_elegibilidade_nefin"](ns["DIR_UNIVERSO_INVESTIVEL"], universo["VERSAO_UNIVERSO"].iloc[0])
        pregoes, _ = ns["carregar_pregoes"](ns["CAMINHO_SERIES_MACRO"])
    caminho = {k: ns["DIR_DATA"] / v["pasta"] / v["arquivo"] for k, v in ns["FONTES"].items()}
    caminho["proventos"] = caminho["proventos"].parent / ns["ARQUIVO_PROVENTOS_ESTRUTURADOS"]
    dem_d = pd.read_parquet(caminho["demonstrativos"], columns=["TICKER", "DATA_DISPONIVEL"])
    elegiveis = set(eleg.loc[eleg["ELEGIVEL_NEFIN"], "TICKER_ECONOMATICA"].astype(str))
    no_limite = set()
    for corte in DATAS_CORTE:
        p = pd.Timestamp(pregoes_cotahist[corte])
        fim = pd.Period(corte, freq="M").to_timestamp() + pd.offsets.BMonthEnd(0)
        d = pd.to_datetime(dem_d["DATA_DISPONIVEL"])
        no_limite |= set(dem_d.loc[(d >= p) & (d < fim + pd.Timedelta(days=1)), "TICKER"].astype(str))
    outros = sorted(elegiveis - no_limite)
    escolhidos = sorted((no_limite & elegiveis) | set(np.random.default_rng(3).choice(outros, 40, replace=False)))
    filtro = [("TICKER", "in", escolhidos)]
    fontes = {k: pd.read_parquet(c, filters=filtro) for k, c in caminho.items()}
    universo = universo[universo["TICKER_ECONOMATICA"].astype(str).isin(escolhidos)]
    eleg = eleg[eleg["TICKER_ECONOMATICA"].astype(str).isin(escolhidos)]
    return {"universo": universo, "eleg": eleg, "pregoes": pregoes, "no_limite": no_limite & elegiveis, **fontes}


def _consolidar(ns, f, dem=None, ifin=None, qtd=None, prov=None, cot=None, imerc=None):
    base, _ = ns["consolidar"](f["universo"], f["eleg"], f["demonstrativos"] if dem is None else dem,
                               f["indicadores_financeiros"] if ifin is None else ifin,
                               f["quantidade"] if qtd is None else qtd, f["proventos"] if prov is None else prov,
                               f["cotacoes"] if cot is None else cot, f["indicadores_mercado"] if imerc is None else imerc,
                               f["cadastrais"], f["pregoes"])
    return base.set_index(["TICKER_ECONOMATICA", "MES"]).sort_index()


def _numericas(df, fora=()):
    return [c for c in df.columns if pd.api.types.is_float_dtype(df[c]) and c not in fora]


@pytest.fixture(scope="module")
def base_reduzida(consolidacao, fontes_reduzidas):
    return _consolidar(consolidacao, fontes_reduzidas)


@pytest.mark.dados
@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_d_base_final_ate_t_nao_muda_com_dado_divulgado_depois(consolidacao, fontes_reduzidas, base_reduzida,
                                                              pregoes_cotahist, corte):
    """
    Perturbado: todo demonstrativo (e os indicadores financeiros da mesma chave) com `DATA_DISPONIVEL` no pregão de t
    ou depois (valores × fator; a data dos `FiAODa` empurrada até 200 dias); a quantidade divulgada no pregão ou depois;
    os proventos com data-ex depois do pregão; cotações e indicadores de mercado dos meses depois de t. Todas as
    colunas da base, até t, ficam iguais.
    """
    ns, f, rng = consolidacao, fontes_reduzidas, np.random.default_rng(11)
    p = pd.Timestamp(pregoes_cotahist[corte])
    dem = f["demonstrativos"].copy()
    fut = (pd.to_datetime(dem["DATA_DISPONIVEL"]) >= p).to_numpy()
    for c in _numericas(dem):
        dem.loc[fut, c] = dem.loc[fut, c].to_numpy() * _fator(rng, int(fut.sum()))
    fia = fut & (dem["ORIGEM_DATA_DISPONIVEL"].astype(str) == "FiAODa").to_numpy()
    dem.loc[fia, "DATA_DISPONIVEL"] = dem.loc[fia, "DATA_DISPONIVEL"] + pd.to_timedelta(rng.integers(0, 200, int(fia.sum())), "D")
    chaves = set(zip(f["demonstrativos"].loc[fut, "TICKER"], f["demonstrativos"].loc[fut, "DATA_BALANCO"]))
    ifin = f["indicadores_financeiros"].copy()
    fut_i = np.array([k in chaves for k in zip(ifin["TICKER"], ifin["DATA_BALANCO"])], dtype=bool)
    for c in _numericas(ifin):
        ifin.loc[fut_i, c] = ifin.loc[fut_i, c].to_numpy() * _fator(rng, int(fut_i.sum()))
    qtd = f["quantidade"].copy()
    fonte_q = ns["preparar_fonte_quantidade"](qtd, f["demonstrativos"])  # só as linhas com quantidade
    disp_q = dict(zip(zip(fonte_q["TICKER"], fonte_q["DATA_REFERENCIA"]), pd.to_datetime(fonte_q["DATA_DISPONIVEL"])))
    fut_q = np.array([disp_q.get(k, pd.NaT) >= p for k in zip(qtd["TICKER"], qtd["DATA"])], dtype=bool)
    qtd.loc[fut_q, "QTD_ACOES"] = qtd.loc[fut_q, "QTD_ACOES"].to_numpy() * _fator(rng, int(fut_q.sum()))
    prov = f["proventos"].copy()
    fut_p = (pd.to_datetime(prov["DATA_EX_1"]) > p).to_numpy()
    for c in ("VALOR_RS_POR_ACAO", "FATOR_AJUSTE"):
        prov.loc[fut_p, c] = prov.loc[fut_p, c].to_numpy() * rng.uniform(0.5, 1.5, int(fut_p.sum()))
    cot, imerc = f["cotacoes"].copy(), f["indicadores_mercado"].copy()
    for df in (cot, imerc):
        fut_m = (pd.to_datetime(df["DATA"]).dt.strftime("%Y-%m") > corte).to_numpy()
        for c in _numericas(df):
            df.loc[fut_m, c] = df.loc[fut_m, c].to_numpy() * _fator(rng, int(fut_m.sum()))
    b = _consolidar(ns, f, dem, ifin, qtd, prov, cot, imerc)
    a = base_reduzida
    ate = a.index.get_level_values("MES") <= corte
    pd.testing.assert_frame_equal(a[ate], b[ate])
    # poder: a perturbação chegou ao futuro, e o corte tem divulgação entre o pregão e o último dia seg-sex
    assert not a[~ate]["DEM__Total Assets"].equals(b[~ate]["DEM__Total Assets"])
    if corte != DATAS_CORTE[-1]:
        fim = pd.Period(corte, freq="M").to_timestamp() + pd.offsets.BMonthEnd(0)
        d = pd.to_datetime(f["demonstrativos"]["DATA_DISPONIVEL"])
        assert ((d >= p) & (d < fim)).any(), f"{corte}: nenhum balanço divulgado entre o pregão e {fim.date()}"


@pytest.fixture(scope="module")
def ctx_quant():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / "E_ranking_valuation" / "config.yaml")
    c = estudo.preparar_contexto(cfg)
    c.metricas()
    return c


def _contexto_perturbado(ctx, corte, pregao, rng):
    """O contexto do E com a base dos meses depois de t, os demonstrativos divulgados no pregão de t ou depois e o
    mercado (preço e provento) depois de t trocados por outros."""
    base = data_io.load_base_final(None)
    fut = (base["MES"] > corte).to_numpy()
    for c in _numericas(base):
        base.loc[fut, c] = base.loc[fut, c].to_numpy() * _fator(rng, int(fut.sum()))
    dem_original = data_io.load_demonstrativos

    def demonstrativos(colunas):
        d = dem_original(colunas)
        f = (pd.to_datetime(d["DATA_DISPONIVEL"]) >= pregao).to_numpy()
        for c in colunas:
            if pd.api.types.is_float_dtype(d[c]):
                d.loc[f, c] = d.loc[f, c].to_numpy() * _fator(rng, int(f.sum()))
        return d

    m = ctx.mercado
    t = m.meses.index(corte) + 1
    novo = {}
    for nome in ("bruto", "ex_dividendo", "ajustado", "provento_ex", "provento_ex_bruto", "provento_com"):
        a = getattr(m, nome).copy()
        a[t:] = a[t:] * _fator(rng, a[t:].shape)
        novo[nome] = a
    mercado = dataclasses.replace(m, **novo)
    c = estudo.Contexto(cfg=ctx.cfg, universo=ctx.universo, mercado=mercado, periodos=ctx.periodos,
                        inicio_metricas=ctx.inicio_metricas)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(data_io, "load_base_final", lambda colunas=None, inicio=None, fim=None: _recorte(base, colunas, inicio, fim))
        mp.setattr(data_io, "load_demonstrativos", demonstrativos)
        c.metricas()
    return c


def _recorte(base, colunas, inicio, fim):
    chaves = ["TICKER_ECONOMATICA", "MES", "DATA_DECISAO"]
    df = base if colunas is None else base[list(dict.fromkeys(chaves + list(colunas)))]
    if inicio is not None:
        df = df[df["MES"] >= inicio]
    if fim is not None:
        df = df[df["MES"] <= fim]
    return df.reset_index(drop=True).copy()


def _decisoes_ate(r, corte):
    il = r.ilustrativa
    compras = sorted((p, t) for p, l in il.selecionados_por_periodo.items() if p <= corte for t in l)
    vendas = sorted((v["periodo"], v["ticker"], v.get("motivo")) for v in il.vendas if v["periodo"] <= corte)
    posicoes = {p: sorted(h) for p, h in il.holdings_por_periodo.items() if p <= corte}
    return compras, vendas, posicoes


@pytest.mark.dados
@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_d_metricas_timing_e_decisoes_do_quant_ate_t_nao_mudam(ctx_quant, pregoes_cotahist, corte):
    """
    No motor: com a base dos meses depois de t, os demonstrativos divulgados no pregão de t ou depois e o mercado
    depois de t trocados, as 8 métricas, o timing do D e as decisões (compras, vendas e posições) das 8 métricas do E,
    do F e do G e do D, no cenário principal, ficam iguais até t.
    """
    ctx = ctx_quant
    ctx_p = _contexto_perturbado(ctx, corte, pd.Timestamp(pregoes_cotahist[corte]), np.random.default_rng(21))
    m0, m1 = ctx.metricas(), ctx_p.metricas()
    ate0, ate1 = m0.index.get_level_values("MES") <= corte, m1.index.get_level_values("MES") <= corte
    pd.testing.assert_frame_equal(m0[ate0], m1[ate1])
    assert not m0[~ate0].equals(m1[~ate1].reindex(m0[~ate0].index)), "a perturbação não chegou ao futuro"
    cfg_d = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / "D_aleatorio_timing_valuation" / "config.yaml")
    mh = int(cfg_d.extra.get("minimo_historico_spread", 24))
    t0, t1 = ctx.classificacao_timing(mh), ctx_p.classificacao_timing(mh)
    assert t0.loc[:corte].astype(str).equals(t1.loc[:corte].astype(str))
    falhas = []
    for nome in ("E_ranking_valuation", "F_rotacao_valuation", "G_rotacao_venda_lenta", "D_aleatorio_timing_valuation"):
        cfg = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / nome / "config.yaml")
        assert cfg.periodo_fim == ctx.cfg.periodo_fim
        c0 = dataclasses.replace(ctx, cfg=cfg, periodos=list(pd.period_range(cfg.periodo_inicio, cfg.periodo_fim, freq="M").astype(str)))
        c1 = dataclasses.replace(ctx_p, cfg=cfg, periodos=c0.periodos, _dados={}, _spread=None)
        c0 = dataclasses.replace(c0, _dados={}, _spread=None)
        for v in estudo.variantes_do_estudo(cfg):
            r0 = estudo.rodar_variante(c0, v, "Q", "carteira", cfg.n, n_sims=1, custo="corretagem", aporte=12000.0)
            r1 = estudo.rodar_variante(c1, v, "Q", "carteira", cfg.n, n_sims=1, custo="corretagem", aporte=12000.0)
            if _decisoes_ate(r0, corte) != _decisoes_ate(r1, corte):
                falhas.append(f"{nome}/{v.chave}")
    assert not falhas, f"decisões até {corte} mudaram com dado posterior: {falhas}"
