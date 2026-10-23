"""
Estudo J (nº244, nº245): testes da implementação, ao lado dos de especificação (`test_estudo_j_spec.py`, do agente T) e
da auditoria de vieses (`test_vieses_j.py`, do agente V3):

- o ΔMARGIN com receita ≤ 0 vale 0, como o GMAR (achado da reimplementação independente, V2);
- o Monte Carlo em processos (`B3_PROCESSOS`) dá o mesmo resultado, bit a bit, que o laço sequencial, nos três
  motores e na CX do J por simulação;
- o `_janela` do H com os parâmetros padrão é o de antes (o J lê os mesmos exercícios com mais campos);
- o dado parcial da nº247: o componente com os indicadores calculáveis, o QMJ com 1 a 4 componentes, o F-score pela
  fração dos sinais calculáveis (7 e 9), a empresa sem dado nunca aprovada e, sem aprovada, todo o caixa no CDI;
- com `data/`: a janela 2001–2025, o ke nominal antes do Focus pela cadeia do H (nº204) e as agendas por simulação da
  CX lidas por semente e liberadas depois do uso.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, data_io, estudo, monte_carlo, portfolio, qualidade, selection, tese
from sintetico import painel_aleatorio

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_J = RAIZ / "cases" / "J_qualidade" / "config.yaml"


def _ex_base(T=1, K=1):
    """Exercícios com todos os campos = 1 nas 7 posições (a forma de `qualidade.calcular_sinais`)."""
    return {c: np.ones((T, K, qualidade.JANELA_EXERCICIOS)) for c in qualidade.CAMPOS}


def _sinais(ex):
    T, K = ex["LL"].shape[:2]
    um = np.ones((T, K, qualidade.JANELA_EXERCICIOS))
    return qualidade.calcular_sinais(ex, np.full((T, K), 0.8), np.full(T, 0.1), 0.05 * um, um)


@pytest.mark.parametrize("rec_t, rec_t1", [(0.0, 10.0), (10.0, -5.0), (-1.0, -1.0)])
def test_dmargin_com_receita_nao_positiva_vale_zero(rec_t, rec_t1):
    # V2 (nº245): sem receita positiva a margem não existe; o sinal vale 0 (não passa), como o GMAR, e o F-score continua
    # avaliável (antes, NaN tirava a empresa das avaliáveis e do grupo da CX)
    ex = _ex_base()
    ex["REC"][0, 0, qualidade.T_], ex["REC"][0, 0, qualidade.T1] = rec_t, rec_t1
    ex["LB"][0, 0, qualidade.T_], ex["LB"][0, 0, qualidade.T1] = 5.0, 1.0
    s = _sinais(ex)
    assert s["DMARGIN"][0, 0] == 0.0
    q = qualidade.avaliar(s, np.array([False]))
    assert q.avaliavel["FSCORE"][0, 0]


def test_dmargin_com_receita_positiva_compara_as_margens():
    ex = _ex_base()
    ex["REC"][0, 0, qualidade.T_], ex["REC"][0, 0, qualidade.T1] = 10.0, 10.0
    ex["LB"][0, 0, qualidade.T_], ex["LB"][0, 0, qualidade.T1] = 5.0, 4.0
    assert _sinais(ex)["DMARGIN"][0, 0] == 1.0
    ex["LB"][0, 0, qualidade.T_] = 3.0
    assert _sinais(ex)["DMARGIN"][0, 0] == 0.0
    ex["LB"][0, 0, qualidade.T_] = np.nan
    assert np.isnan(_sinais(ex)["DMARGIN"][0, 0])


# ---------------------------------------------------------------------------
# Monte Carlo em processos = laço sequencial, bit a bit (nº245)
# ---------------------------------------------------------------------------


def _painel():
    d = painel_aleatorio(T=36, K=12, seed=3)
    negociado = np.ones_like(d.presente, dtype=bool)
    negociado[5:8, 2] = False
    return dataclasses.replace(d, preco_negociado=negociado)


def _comparar(motor, sel, mascara, **extras):
    d = _painel()
    kw = dict(n=4, m=100.0, n_sims=monte_carlo.MINIMO_PARALELO + 5, seed_base=11, remunerar_caixa_cdi=np.full(36, 0.005),
              motor=motor, motor_kwargs=extras)
    um = monte_carlo.rodar_monte_carlo(d, mascara, sel, processos=1, **kw)
    varios = monte_carlo.rodar_monte_carlo(d, mascara, sel, processos=3, **kw)
    pd.testing.assert_frame_equal(um, varios)
    return um


def test_monte_carlo_em_processos_igual_ao_sequencial_nunca_vende():
    _comparar(portfolio.simular_carteira, selection.selecionar_aleatorio, _painel().presente.copy())


def test_monte_carlo_em_processos_igual_ao_sequencial_tese_e_cx_por_simulacao():
    d = _painel()
    rng = np.random.default_rng(5)
    aprovada = rng.random(d.preco.shape) < 0.4
    mascara = d.presente.copy()
    mc = _comparar(portfolio.simular_carteira_tese, tese.DecisorAprovacao(aprovada, permanencia=6), mascara,
                   aliquota_ganho_capital=0.15)
    agendas = {11 + int(i): tese.Agenda.da_trajetoria(g) for i, g in mc.groupby("sim", sort=True)}
    _comparar(portfolio.simular_carteira_tese, tese.DecisorEspelhoPorSimulacao(agendas), mascara, aliquota_ganho_capital=0.15)


def test_monte_carlo_em_processos_igual_ao_sequencial_rotativo():
    _comparar(portfolio.simular_carteira_rotativa, selection.selecionar_aleatorio, _painel().presente.copy(),
              aliquota_ganho_capital=0.15)


def test_monte_carlo_seletor_nao_serializavel_roda_no_laco():
    # uma função local não vai a outro processo: o Monte Carlo volta ao laço, com o mesmo resultado
    def local(idx, n, rng, periodo):
        return selection.selecionar_aleatorio(idx, n, rng, periodo)

    _comparar(portfolio.simular_carteira, local, _painel().presente.copy())


def test_janela_do_h_com_os_parametros_padrao_e_a_de_antes():
    # o J lê os exercícios pelo mesmo `_janela` com campos e tamanho próprios; o padrão continua o do H (nº224)
    import inspect

    from engine import valor_justo

    assinatura = inspect.signature(valor_justo._janela)
    assert assinatura.parameters["campos"].default == valor_justo.CAMPOS_ANUAIS
    assert assinatura.parameters["janela_anos"].default == valor_justo.JANELA_ANOS == 5


# ---------------------------------------------------------------------------
# Com dados
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Dado parcial (nº247)
# ---------------------------------------------------------------------------


def _sinais_nan(T=1, K=1):
    return {n: np.full((T, K), np.nan) for comp in qualidade.SINAIS.values() for n in comp}


def _por(s, **valores):
    for n, v in valores.items():
        s[n][0, 0] = v
    return s


def test_componente_com_indicadores_faltando_e_a_media_dos_calculaveis():
    # segurança só com a estabilidade (o β de 60 meses e o Z faltam): a média do que existe (AFP), com pelo menos 1
    s = _por(_sinais_nan(), ESTABILIDADE=1.0)
    q = qualidade.avaliar(s, np.array([False]))
    assert q.avaliavel["SEGURANCA"][0, 0] and q.n_calculaveis["SEGURANCA"][0, 0] == 1
    assert q.score["SEGURANCA"][0, 0] == 1.0 and q.aprovada["SEGURANCA"][0, 0]
    s = _por(_sinais_nan(), ESTABILIDADE=1.0, BAB=0.0)  # 1 de 2 = ½: não aprovada
    q = qualidade.avaliar(s, np.array([False]))
    assert q.score["SEGURANCA"][0, 0] == 0.5 and not q.aprovada["SEGURANCA"][0, 0]
    assert not qualidade.avaliar(_sinais_nan(), np.array([False])).avaliavel["SEGURANCA"][0, 0]


@pytest.mark.parametrize("componentes, aprovada", [
    ({"RENTABILIDADE": dict(GPOA=1.0, ROE=1.0, ROA_QMJ=1.0)}, True),  # 1 componente: a rentabilidade (2001–04)
    ({"RENTABILIDADE": dict(GPOA=1.0), "SEGURANCA": dict(BAB=0.0)}, False),  # (1 + 0) ÷ 2 = ½
    ({"RENTABILIDADE": dict(GPOA=1.0), "SEGURANCA": dict(BAB=0.0), "PAYOUT": dict(DISS=1.0)}, True),  # 2 ÷ 3
    ({"RENTABILIDADE": dict(GPOA=1.0, ROE=0.0), "CRESCIMENTO": dict(DGMAR=1.0), "SEGURANCA": dict(BAB=1.0),
      "PAYOUT": dict(EISS=0.0, DISS=0.0)}, True),  # (½ + 1 + 1 + 0) ÷ 4 = 0,625
])
def test_qmj_com_os_componentes_calculaveis(componentes, aprovada):
    s = _sinais_nan()
    for sinais in componentes.values():
        _por(s, **sinais)
    q = qualidade.avaliar(s, np.array([False]))
    assert q.avaliavel["QMJ"][0, 0] and q.n_calculaveis["QMJ"][0, 0] == len(componentes)
    medias = [np.mean(list(v.values())) for v in componentes.values()]
    assert q.score["QMJ"][0, 0] == pytest.approx(np.mean(medias))
    assert bool(q.aprovada["QMJ"][0, 0]) == aprovada
    bits = sum(1 << qualidade.COMPONENTES_QMJ.index(c) for c in componentes)
    assert q.componentes_qmj[0, 0] == bits


@pytest.mark.parametrize("calculaveis, aprovados, avaliavel, aprovada", [
    (9, 8, True, True), (9, 7, True, False), (8, 8, True, True), (8, 7, True, False),
    (7, 7, True, True), (7, 6, True, False), (6, 6, False, False),
])
def test_fscore_pela_fracao_dos_sinais_calculaveis(calculaveis, aprovados, avaliavel, aprovada):
    nomes = qualidade.SINAIS["FSCORE"]
    s = _sinais_nan()
    for j, n in enumerate(nomes[:calculaveis]):
        s[n][0, 0] = 1.0 if j < aprovados else 0.0
    q = qualidade.avaliar(s, np.array([False]))
    assert bool(q.avaliavel["FSCORE"][0, 0]) == avaliavel and bool(q.aprovada["FSCORE"][0, 0]) == aprovada
    if avaliavel:
        assert q.score["FSCORE"][0, 0] == pytest.approx(aprovados / calculaveis)


def test_empresa_sem_dado_ou_financeira_nunca_aprovada():
    sem = qualidade.avaliar(_sinais_nan(), np.array([False]))
    assert not any(sem.avaliavel[e][0, 0] or sem.aprovada[e][0, 0] for e in qualidade.ESTRATEGIAS)
    s = {n: np.ones((1, 1)) for comp in qualidade.SINAIS.values() for n in comp}
    banco = qualidade.avaliar(s, np.array([True]))
    assert not any(banco.avaliavel[e][0, 0] or banco.aprovada[e][0, 0] for e in qualidade.ESTRATEGIAS)


def test_sem_aprovada_todo_o_caixa_fica_no_cdi():
    d = _painel()
    cdi = np.full(36, 0.01)
    aprovada = np.zeros(d.preco.shape, dtype=bool)
    r = portfolio.simular_carteira_tese(d, d.presente.copy(), tese.DecisorAprovacao(aprovada), 4, 100.0, 1,
                                        remunerar_caixa_cdi=cdi, guardar_holdings=True)
    h = r.historico
    assert (h["n_ativos_carteira"] == 0).all() and not r.vendas
    # o caixa é só aporte + CDI: o valor do mês = (valor anterior) × (1 + CDI) + aporte
    esperado, v = [], 0.0
    for t in range(36):
        v = v * (1 + cdi[t]) + 100.0
        esperado.append(v)
    np.testing.assert_allclose(h["valor_carteira"].to_numpy(), esperado, rtol=1e-12)


@pytest.mark.dados
def test_janela_do_j_e_a_do_h_e_do_i():
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_J)
    assert (cfg.periodo_inicio, cfg.periodo_fim) == ("2001-01", "2025-12")
    assert "inicio_estrategia" not in cfg.extra


@pytest.mark.dados
def test_ke_nominal_antes_do_focus_pela_cadeia_do_h():
    # nº204/nº247: o IPCA esperado do Focus e, antes dele, o IPCA de 12 meses já divulgado
    if not data_io.PREMISSAS_MERCADO_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    p = pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH, columns=["mes", "ipca_esperado_12m", "ipca_12m_divulgado"])
    p = p.assign(mes=p["mes"].astype(str)).set_index("mes")
    meses = ["2001-06", "2001-11", "2001-12", "2010-06"]
    inf = qualidade.inflacao_do_ke(meses)
    assert np.isnan(p.loc["2001-06", "ipca_esperado_12m"]) and inf[0] == p.loc["2001-06", "ipca_12m_divulgado"]
    assert inf[1] == p.loc["2001-11", "ipca_12m_divulgado"]
    assert inf[2] == p.loc["2001-12", "ipca_esperado_12m"] and inf[3] == p.loc["2010-06", "ipca_esperado_12m"]
    assert np.isfinite(qualidade.inflacao_do_ke([f"{a}-{m:02d}" for a in range(2001, 2026) for m in range(1, 13)])).all()


@pytest.mark.dados
def test_cx_do_j_usa_a_agenda_de_cada_simulacao_e_a_libera():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_J)
    ctx = estudo.preparar_contexto(cfg)
    vs = {v.chave: v for v in estudo.variantes_do_estudo(cfg)}
    args = ("Q", "carteira", cfg.n)
    kw = dict(n_sims=3, custo="corretagem", aporte=12000.0)
    estudo.rodar_variante(ctx, vs["FSCORE"], *args, **kw)
    chave = ("FSCORE", "Q", "carteira", cfg.n, "corretagem", 12000.0)
    agendas = ctx._agendas[chave]
    assert sorted(agendas) == [cfg.seed_base + i for i in range(3)]
    r = estudo.rodar_variante(ctx, vs["CX_FSCORE"], *args, **kw)
    assert chave not in ctx._agendas  # liberadas depois de a CX ler
    # a ilustrativa da CX (semente base) segue as posições da agenda da semente base; difere só quando a posição sorteada
    # pela CX fica sem negócio ou tem fim de série num mês diferente do da estratégia (o espelho do H, nº224/nº235)
    pos_cx = r.ilustrativa.historico["n_ativos_carteira"].to_numpy()
    aderencia = float((pos_cx == agendas[cfg.seed_base].posicoes).mean())
    assert aderencia > 0.8, aderencia


@pytest.mark.dados
def test_composicao_do_j_soma_as_avaliaveis_e_media_por_subperiodo():
    # nº247 (D10): as contagens "… com k …" e as combinações do QMJ somam as avaliáveis de cada mês; a sem exercício
    # divulgado é não financeira e não avaliável; a tabela por subperíodo é a média mensal do subperíodo
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    ctx = estudo.preparar_contexto(config.ConfigBacktest.carregar_yaml(CONFIG_J))
    cob, comp = estudo.cobertura_qualidade(ctx), estudo.composicao_qmj(ctx)
    for e in qualidade.ESTRATEGIAS:
        cols = [c for c in cob.columns if c.startswith(f"{e} com ")]
        assert cols and (cob[cols].sum(axis=1) == cob[f"avaliáveis {e}"]).all(), e
        assert (cob[f"aprovadas {e}"] <= cob[f"avaliáveis {e}"]).all() and (cob[f"avaliáveis {e}"] <= cob["não financeiras"]).all()
    assert (comp.sum(axis=1).reindex(cob.index, fill_value=0) == cob["avaliáveis QMJ"]).all()
    assert all(set(c.split("+")) <= set(qualidade.COMPONENTES_QMJ) for c in comp.columns)
    sem = cob["sem exercício divulgado"]
    assert (sem > 0).any() and (sem <= cob["não financeiras"] - cob["avaliáveis QMJ"]).all()
    sub = estudo.composicao_subperiodos_j(ctx)
    assert list(sub.index) == ["2001–2004", "2005–2008", "2009–2015", "2016–2025"]
    for (ini, fim), nome in zip(estudo.SUBPERIODOS_J, sub.index):
        c = cob.loc[ini:fim]
        assert len(c) == (int(fim[:4]) - int(ini[:4]) + 1) * 12
        assert sub.loc[nome, "avaliáveis médias FSCORE"] == pytest.approx(c["avaliáveis FSCORE"].mean())
        assert sub.loc[nome, "média QMJ com 4 componentes"] == pytest.approx(c["QMJ com 4 componentes"].mean())
        assert sub.loc[nome, "média FSCORE com 7 sinais"] == pytest.approx(c["FSCORE com 7 sinais"].mean())
        k = comp.loc[ini:fim]
        assert sub.loc[nome, f"média QMJ só com {k.columns[0]}"] == pytest.approx(k[k.columns[0]].mean())


def test_subperiodos_do_j_usam_a_base_do_mes_anterior(monkeypatch):
    # nº247 (D10): o CAGR de cada subperíodo parte da quota do mês anterior a ele (ou do 1º mês de rodada) até o fim
    from types import SimpleNamespace
    periodos = [str(p) for p in pd.period_range("2000-12", "2025-12", freq="M")]
    rodada = "2001-03"
    q = pd.Series(1.01 ** np.arange(len(periodos)), index=periodos)
    P = config.CENARIO_PRINCIPAL
    res = SimpleNamespace(
        cfg=SimpleNamespace(n=10), periodos=periodos, inicio_efetivo={P: rodada}, contexto=None,
        benchmarks={P: {"quota_cdi": q, "quota_ibovespa": q}},
        simuladas=lambda: [SimpleNamespace(chave="QMJ")],
        resultados={("QMJ", P, 10): SimpleNamespace(quota={"mediana": q})})
    composicao = pd.DataFrame({"avaliáveis médias QMJ": [1.0, 2.0, 3.0, 4.0]},
                              index=pd.Index(["2001–2004", "2005–2008", "2009–2015", "2016–2025"], name="subperiodo"))
    monkeypatch.setattr(estudo, "composicao_subperiodos_j", lambda ctx: composicao)
    t = estudo.tabela_subperiodos_j(res)
    assert list(t["base"]) == [rodada, "2004-12", "2008-12", "2015-12"]
    assert list(t["avaliáveis médias QMJ"]) == [1.0, 2.0, 3.0, 4.0] and (t["leitura"] == "descritiva").all()
    for _, linha in t.iterrows():
        meses = periodos.index(linha["fim"]) - periodos.index(linha["base"])
        assert linha["CAGR QMJ"] == pytest.approx(1.01 ** 12 - 1) and meses > 0
        assert linha["drawdown QMJ"] == pytest.approx(0.0) and linha["CAGR CDI"] == linha["CAGR QMJ"]


# ---------------------------------------------------------------------------
# DecisorAprovacao: as decisões de implementação da nº245
# ---------------------------------------------------------------------------


class _Dados:
    preco_negociado = None


def test_posicao_sem_mes_de_compra_vende_sem_prazo():
    # como no DecisorTese do H: sem o mês da 1ª compra não há proteção de prazo
    aprovada = np.zeros((3, 2), dtype=bool)
    estado = tese.DecisorAprovacao(aprovada, permanencia=12).iniciar(_Dados(), np.ones((3, 2), dtype=bool), 10,
                                                                   np.random.default_rng(0))
    d = estado.rodada(1, np.array([5.0, 0.0]), np.array([-1, -1]), np.array([10.0, 10.0]))
    assert d.vender == [(0, "quebrada")]
    d = estado.rodada(1, np.array([5.0, 0.0]), np.array([0, -1]), np.array([10.0, 10.0]))
    assert d.vender == []  # com o mês da compra, o prazo de 12 meses vale


def test_reforco_so_no_universo():
    # a aberta aprovada fora do universo do mês fica, mas não recebe caixa (a candidata do H exige o universo)
    aprovada = np.ones((2, 2), dtype=bool)
    universo = np.array([[True, True], [False, True]])
    estado = tese.DecisorAprovacao(aprovada).iniciar(_Dados(), universo, 10, np.random.default_rng(0))
    d = estado.rodada(1, np.array([5.0, 5.0]), np.array([0, 0]), np.array([10.0, 10.0]))
    assert d.vender == [] and d.alvo == [1]


@pytest.mark.dados
def test_conferir_exportacao_acusa_janela_antiga_e_tabela_obsoleta(tmp_path):
    # nº247: um resultado da janela de 2016 (nº244) ou a `janela_propria.csv` da nº245 deixados em results/ são acusados
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    import importlib.util
    import json
    spec = importlib.util.spec_from_file_location("conferir_exportacao", RAIZ / "src" / "scripts" / "conferir_exportacao.py")
    conferir = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conferir)
    cen = "Q_carteira_corretagem_a12000"
    d = tmp_path / "results" / "J_qualidade" / cen
    d.mkdir(parents=True)
    (d / "config_usado.json").write_text(json.dumps({"estudo": "J", "periodo_inicio": "2016-01", "periodo_fim": "2025-12",
                                                     "versao_base_final": data_io.versao_base_final()}), encoding="utf-8")
    (d.parent / "janela_propria.csv").write_text("x\n", encoding="utf-8")
    erros = conferir.conferir("J", False, raiz=tmp_path, so_cenarios=[cen])
    assert any("janela ('2016-01', '2025-12')" in e for e in erros)
    assert any("tabela obsoleta" in e and "janela_propria.csv" in e for e in erros)
    (d / "config_usado.json").write_text(json.dumps({"estudo": "J", "periodo_inicio": "2001-01", "periodo_fim": "2025-12",
                                                     "versao_base_final": data_io.versao_base_final()}), encoding="utf-8")
    (d.parent / "janela_propria.csv").unlink()
    erros = conferir.conferir("J", False, raiz=tmp_path, so_cenarios=[cen])
    assert not any("janela (" in e or "tabela obsoleta" in e for e in erros)
