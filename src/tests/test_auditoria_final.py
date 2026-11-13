"""
Regressões das correções da auditoria final (nº297, nº298), com respostas calculadas à mão: cada teste falharia sem
a correção. O mercado sintético passa pelo caminho de produção (`portfolio.carregar_mercado`), com os carregadores de
`data_io` trocados.
"""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from engine import benchmarks, custos, data_io, deslistagem, metrics, portfolio, valor_justo
from sintetico import dados, selecionar_primeiros

MESES = [str(p) for p in pd.period_range("2020-06", "2021-06", freq="M")]
# pregões: os dias úteis seg-sex, menos 31/12/2020 (a B3 não abre no último dia do ano)
PREGOES = pd.bdate_range("2019-01-01", "2021-12-31").drop(pd.Timestamp("2020-12-31"))


def _cotacoes(precos: dict) -> pd.DataFrame:
    """`precos`: ticker -> {mês: (bruto, ex_dividendo, ajustado)}."""
    linhas = []
    for tk, serie in precos.items():
        for m, (b, e, a) in serie.items():
            linhas.append({"TICKER": tk, "DATA": pd.Period(m).to_timestamp(how="end").normalize(), "MES": m,
                           data_io.PRECO_BRUTO: b, data_io.PRECO_EX_DIVIDENDO: e, data_io.PRECO_AJUSTADO: a})
    return pd.DataFrame(linhas)


def _proventos(linhas: list[tuple]) -> pd.DataFrame:
    """(ticker, data-com, tipo, valor por ação, fator, unidade)."""
    return pd.DataFrame([{"TICKER": t, "DATA_EX_1": pd.Timestamp(d), "TIPO_EVENTO": tipo, "VALOR_RS_POR_ACAO": v,
                          "FATOR_AJUSTE": f, "UNIDADE_VALOR": u} for t, d, tipo, v, f, u in linhas])


@pytest.fixture
def mercado_sintetico(monkeypatch):
    def montar(precos: dict, proventos: list[tuple], fim: str = "2021-03"):
        cot = _cotacoes(precos)
        prov = _proventos(proventos)
        cad = pd.DataFrame({"TICKER": list(precos), "ID_EMPRESA": [f"E{i}" for i in range(len(precos))],
                            "CNPJ": [f"C{i}" for i in range(len(precos))]})
        monkeypatch.setattr(data_io, "load_cotacoes", lambda colunas=None: cot.copy())
        monkeypatch.setattr(data_io, "load_proventos", lambda: prov.copy())
        monkeypatch.setattr(data_io, "load_cadastrais", lambda: cad.copy())
        monkeypatch.setattr(data_io, "load_ibovespa_diario", lambda: pd.Series(1.0, index=PREGOES))
        return portfolio.carregar_mercado(list(precos), fim=fim)
    return montar


def _constante(valor, meses=MESES):
    return {m: valor for m in meses}


# ---------------------------------------------------------------------------
# Achado 1 (A1-05, A3-01): provento antes de um desdobramento do mesmo mês
# ---------------------------------------------------------------------------


def test_provento_antes_do_desdobramento_no_mesmo_mes_nao_e_multiplicado(mercado_sintetico):
    # AAAA3 a R$ 30 até outubro; desdobramento 1:3 com data-com em 20/11 (bruto R$ 10 depois; EX constante em R$ 10,
    # a base de hoje); dividendo de R$ 3 por ação antiga com data-com em 10/11, antes do desdobramento
    serie = {m: ((30.0 if m < "2020-11" else 10.0), 10.0, 10.0) for m in MESES}
    m = mercado_sintetico({"AAAA3": serie, "ZZZZ3": _constante((5.0, 5.0, 5.0))},
                          [("AAAA3", "2020-11-10", "DIVIDENDO", 3.0, 0.9, "acao"),
                           ("AAAA3", "2020-11-20", "DESDOBRAMENTO", np.nan, 1.0 / 3.0, None)])
    k, t = m.tickers.index("AAAA3"), m.meses.index("2020-11")
    # na base de ações do fim de novembro (pós-desdobramento): R$ 1 por ação nova (sem a correção, R$ 3)
    assert m.provento_ex[t, k] == pytest.approx(1.0)
    assert m.provento_com[t, k] == pytest.approx(1.0)
    d = portfolio.construir_dados_vetorizados(m, "2020-06", "carteira")
    # 1 ação antiga = 3 unidades da série: quem tinha 1 ação recebe R$ 3 (sem a correção, R$ 9)
    assert 3.0 * d.dividendo_por_acao[d.periodos.index("2020-11"), k] == pytest.approx(3.0)
    # o DY de 12 meses: R$ 1 ÷ R$ 10 = 10% (sem a correção, 30%)
    from engine import valuation
    dy = valuation.dividend_yield_12m(m).set_index(["MES", "TICKER"])["DY_12M"]
    assert dy[("2020-11", "AAAA3")] == pytest.approx(0.10)


def test_provento_depois_do_desdobramento_no_mesmo_mes_fica_como_esta(mercado_sintetico):
    # o mesmo mês, com o dividendo depois do desdobramento: já é por ação nova, nada muda
    serie = {m: ((30.0 if m < "2020-11" else 10.0), 10.0, 10.0) for m in MESES}
    m = mercado_sintetico({"AAAA3": serie, "ZZZZ3": _constante((5.0, 5.0, 5.0))},
                          [("AAAA3", "2020-11-24", "DIVIDENDO", 1.0, 0.9, "acao"),
                           ("AAAA3", "2020-11-20", "DESDOBRAMENTO", np.nan, 1.0 / 3.0, None)])
    assert m.provento_ex[m.meses.index("2020-11"), m.tickers.index("AAAA3")] == pytest.approx(1.0)


def test_provento_em_mes_sem_negocio_com_desdobramento_no_mes(mercado_sintetico):
    # AAAA3 negocia a R$ 30 até outubro (EX = 10: a base de hoje, depois do desdobramento 1:3 de novembro); novembro sem
    # negócio; dividendo de R$ 3 por ação antiga em 10/11 (antes do desdobramento de 20/11) e de R$ 1 por ação nova em
    # 24/11 (depois). A razão de novembro é a carregada de outubro (1/3), que já leva o desdobramento: o primeiro vale
    # R$ 1 por unidade da série e o segundo também (nº298, A2r-02; sem a correção, R$ 1/3 e R$ 1/3)
    serie = {m: ((30.0, 10.0, 10.0) if m < "2020-11" else (np.nan, np.nan, np.nan) if m == "2020-11" else (10.0, 10.0, 10.0))
             for m in MESES}
    m = mercado_sintetico({"AAAA3": serie, "ZZZZ3": _constante((5.0, 5.0, 5.0))},
                          [("AAAA3", "2020-11-10", "DIVIDENDO", 3.0, 0.9, "acao"),
                           ("AAAA3", "2020-11-24", "DIVIDENDO", 1.0, 0.9, "acao"),
                           ("AAAA3", "2020-11-20", "DESDOBRAMENTO", np.nan, 1.0 / 3.0, None)])
    k, t = m.tickers.index("AAAA3"), m.meses.index("2020-11")
    razao_carregada = 1.0 / 3.0
    assert m.provento_ex[t, k] * razao_carregada == pytest.approx(2.0)  # 1 + 1 por unidade da série
    assert m.provento_com[t, k] * razao_carregada == pytest.approx(2.0)


def test_fator_dos_eventos_depois_da_data_com_inclui_o_mesmo_dia():
    # evento com a mesma data-com do provento: o provento é por ação de antes do evento (as duas datas-ex coincidem)
    prov = pd.DataFrame({"TICKER": ["X", "X"], "DATA_EX_1": pd.to_datetime(["2020-04-10", "2020-04-10"]),
                         "MES": ["2020-04", "2020-04"]})
    est = pd.DataFrame({"TICKER": ["X"], "MES_EX": ["2020-04"], "DATA_EX": pd.to_datetime(["2020-04-13"]),
                        "FATOR_AJUSTE": [0.5]})
    assert portfolio.fator_eventos_depois_da_data_com(prov, est, "MES").tolist() == [0.5, 0.5]


# ---------------------------------------------------------------------------
# Achado 7 (A1-02, A2-04, A3-04): data-ex pelo calendário da B3
# ---------------------------------------------------------------------------


def test_mes_da_data_ex_usa_o_calendario_de_pregoes():
    # 31/12/2020 sem pregão: a data-com de 30/12 tem data-ex em 04/01/2021 (sem o calendário, "2020-12")
    assert portfolio.mes_da_data_ex(["2020-12-30", "2020-12-29", "2020-11-30"], PREGOES).tolist() == \
        ["2021-01", "2020-12", "2020-12"]
    # fora do calendário, o dia útil seguinte
    assert portfolio.mes_da_data_ex(["2022-06-30"], PREGOES).tolist() == ["2022-07"]


@pytest.mark.dados
def test_mes_da_data_ex_no_calendario_real_da_b3():
    # 30/12/2016 e 31/12/2020 sem pregão; Sexta-Feira Santa em 29/03/2024
    assert portfolio.mes_da_data_ex(["2016-12-29", "2020-12-30", "2024-03-28", "2020-01-31"]).tolist() == \
        ["2017-01", "2021-01", "2024-04", "2020-02"]


def test_provento_de_fim_de_ano_e_creditado_em_janeiro(mercado_sintetico):
    m = mercado_sintetico({"AAAA3": _constante((10.0, 10.0, 10.0)), "ZZZZ3": _constante((5.0, 5.0, 5.0))},
                          [("AAAA3", "2020-12-30", "DIVIDENDO", 0.5, 0.95, "acao")])
    k = m.tickers.index("AAAA3")
    assert m.provento_ex[m.meses.index("2020-12"), k] == 0.0
    assert m.provento_ex[m.meses.index("2021-01"), k] == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# Achado 3 (A2-05): o resgate em dinheiro no fim da série
# ---------------------------------------------------------------------------


def _mercado_resgate(mercado_sintetico):
    # RRRR3 negocia até agosto a R$ 46,75; amortização de fator 1 de R$ 46,47 com data-com em 14/08 (o resgate da OPA)
    # e um dividendo de R$ 1 com data-com em 05/10, depois do último preço; nenhuma classe irmã: saída (c)
    serie = {m: (46.75, 46.75, 46.75) for m in MESES if m <= "2020-08"}
    return mercado_sintetico({"RRRR3": serie, "ZZZZ3": _constante((5.0, 5.0, 5.0))},
                             [("RRRR3", "2020-08-14", "AMORTIZACAO", 46.47, 1.0, "titulo"),
                              ("RRRR3", "2020-10-05", "DIVIDENDO", 1.0, 0.98, "acao")])


def _so_junho(d):
    return np.array([p == "2020-06" for p in d.periodos])


def test_resgate_no_fim_da_serie_e_creditado_na_perda_total(mercado_sintetico):
    m = _mercado_resgate(mercado_sintetico)
    k = m.tickers.index("RRRR3")
    assert m.resgate_capital[k] == pytest.approx(46.47) and m.resgate_provento[k] == pytest.approx(1.0)
    assert m.provento_ex[m.meses.index("2020-08"), k] == 0.0  # o portão da nº168 segue zerando dentro da vida
    d = portfolio.construir_dados_vetorizados(m, "2020-06", "carteira")
    sel = lambda idx, n, rng, p: np.array([k]) if p == "2020-06" else np.array([], dtype=int)  # noqa: E731
    h = portfolio.simular_carteira(d, d.presente.copy(), sel, n=1, m=46.75, seed=0, rebalancear=_so_junho(d)).historico
    # 1 ação comprada em junho; em setembro a série acabou: perda total, mas o caixa recebe R$ 46,47 + R$ 1
    # (sem a correção, caixa 0)
    assert h.loc["2020-09", "saida_perdida_periodo"] == pytest.approx(46.75)
    assert h.loc["2020-09", "saida_resgate_periodo"] == pytest.approx(47.47)
    assert h.loc["2020-09", "valor_carteira"] == pytest.approx(47.47)
    # no `nenhum`, o provento depois do último preço sai da carteira como todo provento; o resgate fica
    dn = portfolio.construir_dados_vetorizados(m, "2020-06", "nenhum")
    hn = portfolio.simular_carteira(dn, dn.presente.copy(), sel, n=1, m=46.75, seed=0, reinvestir_dividendos=False,
                                    rebalancear=_so_junho(dn)).historico
    assert hn.loc["2020-09", "valor_carteira"] == pytest.approx(46.47)


def test_resgate_nao_duplica_a_saida_ao_ultimo_preco(mercado_sintetico):
    m = _mercado_resgate(mercado_sintetico)
    k = m.tickers.index("RRRR3")
    d = portfolio.construir_dados_vetorizados(m, "2020-06", "carteira", regra_deslistagem=deslistagem.SUCESSAO_ULTIMO_PRECO)
    sel = lambda idx, n, rng, p: np.array([k]) if p == "2020-06" else np.array([], dtype=int)  # noqa: E731
    h = portfolio.simular_carteira(d, d.presente.copy(), sel, n=1, m=46.75, seed=0, rebalancear=_so_junho(d)).historico
    # a (c) vende ao último preço, que já paga o resgate: nada a mais
    assert h.loc["2020-09", "saida_resgate_periodo"] == 0.0
    assert h.loc["2020-09", "valor_carteira"] == pytest.approx(46.75)


def test_resgate_no_motor_de_tese_entra_como_venda_no_imposto(mercado_sintetico):
    from engine import tese
    m = _mercado_resgate(mercado_sintetico)
    k = m.tickers.index("RRRR3")
    d = portfolio.construir_dados_vetorizados(m, "2020-06", "carteira")
    aprovada = np.zeros((len(d.periodos), len(d.tickers)), dtype=bool)
    aprovada[0, k] = True
    r = portfolio.simular_carteira_tese(d, d.presente.copy(), tese.DecisorAprovacao(aprovada), n=1, m=46.75, seed=0,
                                        rebalancear=_so_junho(d))
    h = r.historico
    # custo 46,75; resgate 46,47: prejuízo de 0,28 (sem a correção, prejuízo de 46,75 e caixa 0)
    assert h.loc["2020-09", "saida_resgate_periodo"] == pytest.approx(47.47)
    assert h.loc["2020-09", "prejuizo_acumulado_fim_periodo"] == pytest.approx(0.28)
    assert h.loc["2020-09", "valor_carteira"] == pytest.approx(47.47)


# ---------------------------------------------------------------------------
# A2-02: unit sem k (BBTG11) pelo implícito no fator
# ---------------------------------------------------------------------------


def test_unit_sem_k_recebe_o_implicito_no_fator(mercado_sintetico):
    m = mercado_sintetico({"BBTG11": _constante((30.0, 30.0, 30.0)), "ZZZZ3": _constante((5.0, 5.0, 5.0))},
                          [("BBTG11", "2020-09-15", "DIVIDENDO", 0.035, 0.99414, "acao")])
    # texto 0,035 "por ação"; implícito (1 − 0,99414) × 30 = 0,1758 por unit (sem a correção, 0,035)
    assert m.provento_ex[m.meses.index("2020-09"), m.tickers.index("BBTG11")] == pytest.approx(0.1758)


# ---------------------------------------------------------------------------
# Achado 8 (A8-02): o caixa rende o CDI investível no cenário com corretagem
# ---------------------------------------------------------------------------


def test_estrategia_sempre_em_caixa_tem_a_quota_do_cdi_investivel():
    periodos = [str(p) for p in pd.period_range("2019-01", "2022-12", freq="M")]
    T = len(periodos)
    d = dados(np.full((T, 1), 10.0), periodos=periodos)
    cdi = np.full(T, 0.008)
    nada = lambda idx, n, rng, p: np.array([], dtype=int)  # noqa: E731
    h = portfolio.simular_carteira(d, np.ones((T, 1), bool), nada, n=1, m=3000.0, seed=0, remunerar_caixa_cdi=cdi,
                                   custo_caixa=portfolio.custo_caixa_do_cenario(periodos, "corretagem")).historico
    regua = benchmarks.valor_investivel(pd.Series(cdi, index=periodos), pd.Series(3000.0, index=periodos),
                                        custos.CDI_INVESTIVEL)
    # excesso zero sobre a régua (sem a correção, o caixa rendia o CDI cheio e "batia" a régua)
    np.testing.assert_allclose(h["valor_carteira"].to_numpy(), regua["valor_carteira"].to_numpy(), rtol=1e-12)
    np.testing.assert_allclose(metrics.indice_quota(h).to_numpy(), metrics.indice_quota(regua).to_numpy(), rtol=1e-12)
    # no bruto, o CDI cheio (a régua do bruto)
    assert portfolio.custo_caixa_do_cenario(periodos, "bruto") is None


# ---------------------------------------------------------------------------
# A2-03: as ordens contadas também no bruto
# ---------------------------------------------------------------------------


def test_ordens_contadas_no_bruto():
    d = dados([[10.0], [10.0]])
    h = portfolio.simular_carteira(d, np.ones((2, 1), bool), selecionar_primeiros, n=1, m=100.0, seed=0).historico
    assert h["ordens_periodo"].tolist() == [1, 1]


# ---------------------------------------------------------------------------
# A1-06: os blocos do Gordon/Bazin não dependem do nível retroativo da série
# ---------------------------------------------------------------------------


def test_blocos_de_provento_invariantes_ao_nivel_da_serie():
    meses = [str(p) for p in pd.period_range("1986-01", "2021-12", freq="M")]
    T = len(meses)
    bruto = np.full((T, 1), 10.0)
    prov = np.zeros((T, 1))
    prov[meses.index("1990-06"), 0] = 5e6  # provento enorme na inflação alta
    for m in ("2018-03", "2019-03", "2020-03", "2021-03"):
        prov[meses.index(m), 0] = 0.37
    ipca = pd.Series(np.geomspace(1e-9, 1.0, T), index=meses)

    def blocos(fator_nivel):
        mk = SimpleNamespace(meses=meses, bruto=bruto, ex_dividendo=bruto * 0.731 * fator_nivel, provento_ex=prov,
                             provento_ex_bruto=prov)
        return valor_justo._blocos_proventos(mk, ["2021-06"], ipca, ["2021-06"])[0]

    a, b = blocos(1.0), blocos(7.3)
    np.testing.assert_allclose(a, b, rtol=1e-12)


# ---------------------------------------------------------------------------
# A4-03: excesso com NaN ou infinito não entra no teste como mês observado
# ---------------------------------------------------------------------------


def test_excesso_com_nan_ou_infinito_para_com_erro():
    from engine import estudo
    assert estudo.excesso_testavel(np.array([0.01, -0.02]), "x").tolist() == [0.01, -0.02]
    for ruim in (np.nan, -np.inf):
        with pytest.raises(ValueError, match="NaN ou infinito"):
            estudo.excesso_testavel(np.array([0.01, ruim, 0.0]), "x", ["2020-01", "2020-02", "2020-03"])


# ---------------------------------------------------------------------------
# A7-03, A7-04, A7-05, A7-06: o cache do resultado
# ---------------------------------------------------------------------------


def _cfg_minimo(**kw):
    from engine import config
    return config.ConfigBacktest(estudo="Z", n=10, aporte_anual=4000.0, seed_base=42, n_sims=5,
                                 periodo_inicio="2001-01", periodo_fim="2025-12", **kw)


def test_csv_da_raiz_de_data_entra_na_impressao(tmp_path, monkeypatch):
    from engine import estudo
    monkeypatch.setattr(data_io, "DATA_DIR", tmp_path)
    (tmp_path / "eventos_societarios.csv").write_text("origem,destino_1\nAAAA3,BBBB3\n", encoding="utf-8")
    a = estudo.impressao_dados()
    (tmp_path / "eventos_societarios.csv").write_text("origem,destino_1\nAAAA3,CCCC3\n", encoding="utf-8")
    b = estudo.impressao_dados()
    # a tabela escrita à mão que o motor lê com `migrar` troca a chave (sem a correção, o .csv ficava fora)
    assert a and a != b


def test_definicao_da_variante_e_versoes_entram_na_chave(monkeypatch):
    from engine import estudo
    monkeypatch.setattr(data_io, "versao_base_final", lambda: {"sha256_12_base_final": "x"})
    monkeypatch.setattr(estudo, "impressao_dados", lambda: [])
    monkeypatch.setattr(estudo, "hash_motor", lambda: "m")
    cfg = _cfg_minimo()
    v1 = estudo.Variante(chave="V", rotulo="v", mecanismo="nunca_vende")
    v2 = estudo.Variante(chave="V", rotulo="v", mecanismo="rotativa")
    k1 = estudo.chave_cache(cfg, [v1], ["Q_carteira"])
    # mesma chave de variante, outra regra: outra chave (sem a correção, só o nome entrava)
    assert k1 != estudo.chave_cache(cfg, [v2], ["Q_carteira"])
    monkeypatch.setattr(estudo, "versoes_bibliotecas", lambda: {"numpy": "0"})
    assert k1 != estudo.chave_cache(cfg, [v1], ["Q_carteira"])


def test_cache_de_formato_inesperado_re_simula(tmp_path, monkeypatch):
    import pickle
    from engine import estudo
    monkeypatch.setattr(estudo, "CACHE_RESULTADOS_DIR", tmp_path)
    cfg = _cfg_minimo()
    for conteudo in ([1], {"chave": "k"}, {"chave": "k", "ns": [10], "ns_corretagem": [10], "res": "x"}):
        (tmp_path / "Z.pkl").write_bytes(pickle.dumps(conteudo))
        # sem a correção: AttributeError ('list'.get) ou KeyError ('ns')
        assert estudo.ler_cache_estudo(cfg, "k") is None


def test_exportacao_parcial_nao_grava_o_cache_do_notebook():
    import sys
    from pathlib import Path
    from engine import config
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))
    import exportar_estudo
    cfg = _cfg_minimo()
    grade = config.cenarios_da_grade(base=cfg.aporte_anual)
    assert exportar_estudo.grava_cache_do_notebook(cfg, grade, {}, None, None)
    assert not exportar_estudo.grava_cache_do_notebook(cfg, grade[:1], {}, None, None)  # --cenarios
    assert not exportar_estudo.grava_cache_do_notebook(cfg, grade, {"deslistagem": "x"}, None, None)
    assert not exportar_estudo.grava_cache_do_notebook(cfg, grade, {}, ["P_L"], None)
    assert not exportar_estudo.grava_cache_do_notebook(cfg, grade, {}, None, Path("x"))


def test_exportador_aceita_sem_imposto_so_com_subpasta():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))
    import exportar_estudo
    with pytest.raises(SystemExit):
        exportar_estudo.main(["--estudo", "H", "--sem-imposto"])
    from engine import estudo
    # alíquota 0 vale (sem a correção, `0 or 0,15` voltava a 15%)
    assert estudo.aliquota_do_config(_cfg_minimo(aliquota_ganho_capital=0.0)) == 0.0
    assert estudo.aliquota_do_config(_cfg_minimo()) == pytest.approx(0.15)


# ---------------------------------------------------------------------------
# A7-02: a remontagem fora da raiz não escreve em src/
# ---------------------------------------------------------------------------


def test_render_fora_da_raiz_nao_grava_tokens_em_src(tmp_path, monkeypatch):
    from pathlib import Path
    from engine.interface import render
    gravados = []
    original = Path.write_text

    def espiao(self, *a, **k):
        gravados.append(Path(self).resolve())
        return original(self, *a, **k)

    monkeypatch.setattr(Path, "write_text", espiao)
    destino = render.renderizar_interface(tmp_path / "x.html")
    assert destino.exists()
    assert all(str(g).startswith(str(tmp_path.resolve())) for g in gravados), gravados


# ---------------------------------------------------------------------------
# A7-01: executar um notebook não regrava results/
# ---------------------------------------------------------------------------


def test_notebook_so_grava_results_com_o_interruptor():
    import json
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[2]
    vistos = 0
    for f in sorted(raiz.glob("cases/*/*_backtests.ipynb")):
        for c in json.loads(f.read_text(encoding="utf-8"))["cells"]:
            s = "".join(c["source"])
            if c["cell_type"] == "code" and ("exportar_resultados(" in s or "salvar_graficos_estudo(" in s):
                vistos += 1
                assert 'os.environ.get("B3_EXPORTAR_NOTEBOOK") == "1"' in s and "if EXPORTAR:" in s, f.name
    assert vistos == 12


# ---------------------------------------------------------------------------
# A6-13: a tabela de réguas do F e do G vive em src/ (não no notebook)
# ---------------------------------------------------------------------------


def test_tabela_de_reguas_da_rotacao():
    from engine import estudo
    vs = [estudo.Variante(chave="P_L", rotulo="P/L"), estudo.Variante(chave="F_P_L", rotulo="F · P/L", familia="referencia_F"),
          estudo.Variante(chave="A_ref", rotulo="Aleatório (A, mesma janela)"),
          estudo.Variante(chave="ROT_ref", rotulo="Rotação sorteada (mesma regra de venda)")]
    res = SimpleNamespace(variantes=vs, simuladas=lambda: vs)
    cagr = {"P/L": 0.15, "F · P/L": 0.13, "Aleatório (A, mesma janela)": 0.10,
            "Rotação sorteada (mesma regra de venda)": 0.11, "CDI": 0.12, "Ibovespa": 0.09}
    resumo = pd.DataFrame({"CAGR": list(cagr.values())},
                          index=pd.MultiIndex.from_product([["Q_carteira"], list(cagr)], names=["cenario", "serie"]))
    t = estudo.tabela_reguas_rotacao(res, resumo, "Q_carteira")
    assert list(t.index) == ["P/L", "Rotação sorteada (mesma regra de venda)"]
    linha = t.loc["P/L"]
    assert linha["G − F"] == pytest.approx(0.02) and linha["− rotação sorteada"] == pytest.approx(0.04)
    assert linha["fração mecânica"] == pytest.approx(0.01 / 0.05)


# ---------------------------------------------------------------------------
# Achados 5 e 15: o p calibrado do IC do S pelo placebo "fixo"
# ---------------------------------------------------------------------------


def test_p_calibrado_pelo_maximo_do_placebo():
    from engine import sinal
    rng = np.random.default_rng(3)
    T, K = 60, 40
    q = {"A": np.where(rng.random((T, K)) < 0.8, 1, 0), "B": np.where(rng.random((T, K)) < 0.8, 1, 0)}
    R = {12: rng.normal(size=(T, K))}
    t = sinal.p_calibrado_placebo(q, R, {("A", 12): 50.0, ("B", 12): -50.0}, sementes=19, grupos=5)
    p = dict(zip(t["sinal"], t["p_calibrado"]))
    # t enorme: nenhuma semente passa, p = 1/(1 + 19); t muito negativo: todas passam, p = 1
    assert p["A"] == pytest.approx(1 / 20) and p["B"] == pytest.approx(1.0)
    assert (t["sementes"] == 19).all()


# ---------------------------------------------------------------------------
# Achado 2 (A1-01): a quantidade vigente da base final aplica o evento pela data-ex
# ---------------------------------------------------------------------------


@pytest.mark.dados
def test_quantidade_vigente_aplica_evento_na_data_ex():
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[2]
    arq = raiz / "data" / "base_final" / "base_final.parquet"
    if not arq.exists():
        pytest.skip("sem a base final")
    b = pd.read_parquet(arq, columns=["TICKER_ECONOMATICA", "MES", "DATA_DECISAO", "QTD__DATA_REFERENCIA",
                                      "QTD__QTD_ACOES", "QTD__QTD_ACOES_VIGENTE"])
    b = b[b["QTD__QTD_ACOES"].notna()].copy()
    # a decisão é um pregão (o evento vale na data-ex, o pregão seguinte à data-com); a quantidade da referência já
    # leva o evento com data-com antes do dia civil dela (a Economatica muda a quantidade no dia seguinte à data-com)
    lim_ref = pd.to_datetime(b["QTD__DATA_REFERENCIA"])
    p = pd.read_parquet(raiz / "data" / "proventos_economatica" / "proventos_estruturados.parquet",
                        columns=["TICKER", "DATA_EX_1", "TIPO_EVENTO", "FATOR_AJUSTE"])
    p = p[p["TIPO_EVENTO"].isin(["DESDOBRAMENTO", "GRUPAMENTO", "BONIFICACAO", "AJUSTE_CAPITAL"]) & (p["FATOR_AJUSTE"] > 0)]
    eventos = {t: (pd.to_datetime(g["DATA_EX_1"]).to_numpy(), -np.log(g["FATOR_AJUSTE"].to_numpy(dtype=float)))
               for t, g in p.groupby("TICKER")}
    fator = np.ones(len(b))
    decisoes = pd.to_datetime(b["DATA_DECISAO"]).to_numpy(dtype="datetime64[ns]")
    limites = lim_ref.to_numpy(dtype="datetime64[ns]")
    for i, t in enumerate(b["TICKER_ECONOMATICA"].to_numpy()):
        if t in eventos:
            d, lg = eventos[t]
            fator[i] = np.exp(lg[(d < decisoes[i]) & ~(d < limites[i])].sum())
    esperado = b["QTD__QTD_ACOES"].to_numpy() * fator
    # sem a correção, 147 linhas da base antiga falhavam (e 28 com a regra do pregão no lugar do dia civil, A1r-01)
    np.testing.assert_allclose(b["QTD__QTD_ACOES_VIGENTE"].to_numpy(), esperado, rtol=1e-9)


# ---------------------------------------------------------------------------
# A7r-01, A7r-02, A7r-03 (o A7 refeito na base nova)
# ---------------------------------------------------------------------------


def test_exportacao_parcial_sem_saida_nem_subpasta_para():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))
    import exportar_estudo
    # regravaria results/<estudo>/ só com o recorte: o exportador para antes de rodar
    for argv in (["--estudo", "A", "--cenarios", "Q_carteira"], ["--estudo", "E", "--freq", "Q"], ["--estudo", "F", "--aporte", "12000"]):
        with pytest.raises(SystemExit):
            exportar_estudo.main(argv)


def test_conferir_noites_exige_o_hash_do_motor(tmp_path, monkeypatch):
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))
    import conferir_noites
    from engine import estudo
    monkeypatch.setattr(data_io, "versao_base_final", lambda: {"sha256_12_base_final": "x"})
    d = tmp_path / "results" / conferir_noites.pasta("A") / "Q_carteira"
    d.mkdir(parents=True)
    (d / "config_usado.json").write_text(json.dumps({"versao_base_final": {"sha256_12_base_final": "x"}, "extra": {}}))
    erros = conferir_noites.conferir(1, tmp_path, ["Q_carteira"])
    # sem o hash do motor no config_usado.json é erro (antes, a ausência passava como igual)
    assert any("hash do motor" in e and "A_aleatorio" in e for e in erros)
    (d / "config_usado.json").write_text(json.dumps({"versao_base_final": {"sha256_12_base_final": "x"},
                                                     "extra": {"hash_motor": estudo.hash_motor()}}))
    assert not any("A_aleatorio" in e for e in conferir_noites.conferir(1, tmp_path, ["Q_carteira"]))


def test_config_usado_do_s_traz_o_hash_do_motor():
    import inspect
    from engine import sinal
    fonte = inspect.getsource(sinal.exportar)
    assert '"hash_motor": estudo.hash_motor()' in fonte and '"chave_resultado": chave(res.cfg)' in fonte
    # e o notebook (com o interruptor), que chama exportar_resultados sem a chave, grava a do exportador (A7r-01)
    from engine import estudo
    assert "chave = chave_cache(res.cfg, None, res.nomes_cenarios())" in inspect.getsource(estudo.exportar_resultados)


def test_pre_registro_do_s_so_exige_identidade_na_mesma_base(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))
    import conferir_exportacao as ce
    (tmp_path / "pre_registro").mkdir()
    pd.DataFrame({"sinal": ["P_L"], "spread": [0.050]}).to_csv(tmp_path / "pre_registro" / "minimo_detectavel.csv", index=False)
    pd.DataFrame({"sinal": ["P_L"], "spread": [0.051]}).to_csv(tmp_path / "minimo_detectavel.csv", index=False)
    # na base do pré-registro, a diferença é erro; numa base posterior (nº298), é informada (sem a correção, era erro)
    assert ce.conferir_pre_registro(tmp_path, "aaa", base_pre_registro="aaa")
    assert ce.conferir_pre_registro(tmp_path, "bbb", base_pre_registro="aaa") == []
