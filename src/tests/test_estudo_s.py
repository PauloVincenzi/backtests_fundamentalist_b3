"""
Estudo S (nº287, nº288): testes de implementação — o placebo determinístico e sem informação do sinal, a cobertura e o
placebo iguais pelos dois caminhos, o dado da interface (com o schema que o carregador exige: bug achado na fumaça), o
índice que preserva os estudos de carteira, o exportador que recusa as opções sem sentido no S e a aba na interface.
Os testes com dado (`dados`) rodam um S pequeno (2 sinais, 2 sementes, 20 réplicas) uma vez por módulo.
"""
import dataclasses
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, sinal
from engine.interface import payload, render

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src" / "scripts"))
TEM_DADO = (RAIZ / "data" / "base_final").exists()


def _painel(T=30, K=40, seed=3):
    rng = np.random.default_rng(seed)
    G = np.vstack([np.full((1, K), np.nan), rng.normal(0.01, 0.08, size=(T - 1, K))])
    R = {h: sinal.retorno_horizonte(G, h) for h in (1, 12)}
    q = sinal.quintis_painel(rng.normal(size=(T, K)), np.ones((T, K), bool), minimo=25)
    return q, G, R


def test_placebo_deterministico_e_cego_ao_valor_do_sinal():
    q, G, R = _painel()
    a = sinal.placebo_minimo_detectavel(q, G, R, sementes=5)
    b = sinal.placebo_minimo_detectavel(q, G, R, sementes=5)
    assert a == b
    # o placebo só usa quais empresas têm o sinal: trocar o valor do sinal (os quintis) sem mudar a cobertura não muda nada
    q2 = np.where(q > 0, 6 - q, 0)
    assert sinal.placebo_minimo_detectavel(q2, G, R, sementes=5) == a
    assert a["spread"]["maior"] == max(a["spread"]["mensal"], a["spread"]["fixo"]) > 0


def test_placebo_muda_com_a_cobertura():
    q, G, R = _painel()
    menor = q.copy()
    menor[:, :10] = 0  # 30 empresas cobertas em vez de 40
    assert sinal.placebo_minimo_detectavel(menor, G, R, sementes=5) != sinal.placebo_minimo_detectavel(q, G, R, sementes=5)


def test_interface_tem_a_aba_do_s():
    assert "sinal.js" in render.ORDEM_JS and render.ORDEM_JS.index("sinal.js") < render.ORDEM_JS.index("app.js")
    html = (RAIZ / "src" / "engine" / "interface" / "templates" / "interface.html").read_text(encoding="utf-8")
    for id_ in ('data-vista="sinal"', 'id="vista-sinal"', 'id="g-sinal-quintis"', 'id="g-sinal-ic"', 'id="tabela-sinal"'):
        assert id_ in html
    css = (RAIZ / "src" / "engine" / "interface" / "css" / "base.css").read_text(encoding="utf-8")
    assert css.count("--quintil-5") == 3  # claro, escuro pelo sistema e escuro escolhido


def test_exportador_recusa_opcoes_de_cenario_no_s():
    import exportar_estudo

    for extra in (["--cenarios", "Q_carteira"], ["--freq", "Q"], ["--custo", "bruto"]):
        with pytest.raises(SystemExit):
            exportar_estudo.main(["--estudo", "S", *extra])


def test_config_do_s_exige_a_classificacao_das_saidas():
    cfg = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / "S_poder_do_sinal" / "config.yaml")
    sinal._conferir_config(cfg)
    for troca in ({"deslistagem": "perda_total"}, {"eventos_societarios": "migrar"}):
        with pytest.raises(ValueError):
            sinal._conferir_config(dataclasses.replace(cfg, **troca))


def test_tamanhos_dos_quintis_contam_vazios_e_peso_ausente():
    # 10 empresas, 6 empatadas no mínimo: posto médio 3,5 → q = ⌈5·3,5/10⌉ = 2; Q1 vazio
    q = sinal.quintis_painel(np.array([[0, 0, 0, 0, 0, 0, 1, 2, 3, 4.0]]), np.ones((1, 10), bool), minimo=1)
    pesos = np.array([[1, 1, 1, 1, 1, 1, 1, 1, np.nan, 0.0]])
    t = sinal.tamanhos_quintis(q, pesos)
    assert t["meses_com_q1_vazio"] == 1 and t["meses_com_q5_vazio"] == 0 and t["tamanho_medio"][1] == 6.0
    assert t["membros_sem_valor_de_mercado"] == 2


def test_fumaca_do_s_sem_saida_e_recusada():
    import exportar_estudo

    with pytest.raises(SystemExit):
        exportar_estudo.main(["--estudo", "S", "--n-sims", "2"])


@pytest.fixture(scope="module")
def pequeno(tmp_path_factory):
    if not TEM_DADO:
        pytest.skip("sem data/")
    cfg = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / "S_poder_do_sinal" / "config.yaml")
    cfg.extra.update({"sinais": ["I_CONS", "P_L"], "sementes_placebo": 2, "n_bootstrap": 20})
    from engine import estudo

    ctx = estudo.preparar_contexto(cfg)
    res = sinal.rodar(cfg, ctx=ctx)
    return cfg, ctx, res, tmp_path_factory.mktemp("s")


@pytest.mark.dados
def test_cobertura_e_placebo_iguais_pelos_dois_caminhos(pequeno):
    cfg, ctx, res, _ = pequeno
    cob, mde = sinal.cobertura_e_minimo_detectavel(cfg, ctx=ctx)
    pd.testing.assert_frame_equal(cob, res.cobertura)
    pd.testing.assert_frame_equal(mde, res.minimo_detectavel)


@pytest.mark.dados
def test_dado_da_interface_com_schema_e_indice_preservado(pequeno):
    cfg, _, res, tmp = pequeno
    (tmp / "indice.js").write_text(payload._envolver("indice", {"schema": payload.SCHEMA, "estudos": [{"letra": "A"}]}),
                                   encoding="utf-8")
    payload.escrever_dados_sinal(res, dir_dados=tmp, pasta="S_poder_do_sinal")
    d = payload._ler_envolvido(tmp / "S_sinal.js")
    assert d["schema"] == payload.SCHEMA  # sem ele, B3.carregar recusa o arquivo (achado na fumaça)
    assert set(d["quintis"]) == {"I_CONS", "P_L"} and len(d["tabela"]) == 2
    assert all(len(v) == len(d["meses_retorno"]) for q in d["quintis"].values() for v in q.values())
    json.dumps(d, allow_nan=False)
    indice = payload._ler_envolvido(tmp / "indice.js")
    assert indice["estudos"] == [{"letra": "A"}] and indice["sinal"]["letra"] == "S"


@pytest.mark.dados
def test_exportacao_e_conferencia_do_s(pequeno):
    import conferir_exportacao

    cfg, _, res, tmp = pequeno
    pasta = RAIZ / "cases" / "S_poder_do_sinal"
    sinal.exportar(res, tmp / "results" / pasta.name)
    payload.escrever_dados_sinal(res, dir_dados=tmp / "results" / "dados", pasta=pasta.name)
    assert conferir_exportacao.conferir_sinal(pasta, cfg, notebook=False, raiz=tmp) == []
    (tmp / "results" / pasta.name / "hipoteses.csv").unlink()
    assert conferir_exportacao.conferir_sinal(pasta, cfg, notebook=False, raiz=tmp)


@pytest.mark.dados
def test_cache_le_o_resultado_gravado_com_a_mesma_chave(pequeno, monkeypatch):
    from engine import estudo

    cfg, _, res, tmp = pequeno
    monkeypatch.setattr(estudo, "CACHE_RESULTADOS_DIR", tmp / "cache")
    assert sinal.gravar_cache(res, sinal.chave(cfg)) is not None
    lido = sinal.rodar_ou_ler(cfg)  # sem recalcular: a chave bate
    pd.testing.assert_frame_equal(lido.spreads, res.spreads)
    outro = dataclasses.replace(cfg, extra={**cfg.extra, "n_bootstrap": 21})
    assert sinal.chave(outro) != sinal.chave(cfg)  # o config entra na chave


@pytest.mark.dados
def test_contexto_de_1997_nao_muda_os_quant_de_2001(pequeno):
    # a leitura desde 1997 usa outro contexto: as métricas do E no mesmo mês têm de ser as mesmas
    cfg, ctx, _, _ = pequeno
    from engine import estudo

    ctx97 = estudo.preparar_contexto(dataclasses.replace(cfg, periodo_inicio="1997-01"))
    a = sinal.matrizes_sinais(ctx, ["P_L"])["P_L"]
    b = sinal.matrizes_sinais(ctx97, ["P_L"])["P_L"]
    comuns = [t for t in ctx.tickers if t in set(ctx97.tickers)]
    ia = [ctx.tickers.index(t) for t in comuns]
    ib = [ctx97.tickers.index(t) for t in comuns]
    t0 = ctx97.periodos.index(ctx.periodos[0])
    np.testing.assert_array_equal(a[:, ia], b[t0:, ib])
