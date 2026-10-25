"""
Estudo K (nº249): as decisões de implementação, com dado sintético e, com `data/`, a estrutura do estudo.

- `tese.decisor_k`: a entrada só no grupo com confiança do I ∩ aprovadas no QMJ; a perda da aprovação é tese quebrada
  (c) só depois de 12 meses (antes disso a posição fica e não recebe caixa), com o motivo `quebrada_qualidade`; (a) e
  (b) têm precedência no motivo; sem `quebra_aprovacao` o `DecisorTese` é o do I, sem mudança;
- o motor conta a (c) dentro das vendas pela tese quebrada e à parte (`vendas_quebrada_qualidade_periodo`);
- as variantes do K: o K antes da CX_K, que espelha a trajetória dele; o I e o J principais só no N padrão, e o J sem
  guardar agendas (nenhuma CX as lê);
- com `data/`: a rodada do cenário principal grava as chaves esperadas, a cobertura, a perda da aprovação e as
  hipóteses Hk1–Hk4 nas duas janelas (sem olhar número).
"""
from __future__ import annotations

import dataclasses
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from engine import config, data_io, estudo, portfolio, tese
from sintetico import painel_aleatorio

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_K = RAIZ / "cases" / "K_qualidade_valor" / "config.yaml"


def _vc(T=20, K=3, grupo=None):
    preco = np.full((T, K), 10.0)
    return SimpleNamespace(valores={"conservador": np.full((T, K), 15.0), "base": np.full((T, K), 30.0),
                                    "otimista": np.full((T, K), 40.0)},
                           avaliavel=np.ones((T, K), dtype=bool), preco=preco, k=np.full((T, K), 3),
                           divergencia=np.ones((T, K)), largura=np.full((T, K), 0.5),
                           grupo=lambda confianca: np.ones((T, K), dtype=bool) if grupo is None else grupo)


def _estado(dec, T=20, K=3, n=3):
    return dec.iniciar(SimpleNamespace(preco_negociado=None), np.ones((T, K), dtype=bool), n, None)


def test_entrada_so_no_grupo_do_i_e_aprovada_no_qmj():
    T, K = 20, 3
    aprovada = np.ones((T, K), dtype=bool)
    aprovada[:, 1] = False                 # nunca aprovada: nunca candidata
    grupo = np.ones((T, K), dtype=bool)
    grupo[:, 2] = False                    # fora do grupo com confiança do I: nunca candidata
    dec = tese.decisor_k(_vc(T, K, grupo), aprovada)
    assert dec.candidata[:, 0].all() and not dec.candidata[:, 1].any() and not dec.candidata[:, 2].any()
    d = _estado(dec, T, K).rodada(0, np.zeros(K), np.full(K, -1), np.full(K, 10.0))
    assert d.alvo == [0]


def test_perda_da_aprovacao_vende_so_depois_de_12_meses():
    T, K = 20, 3
    aprovada = np.ones((T, K), dtype=bool)
    aprovada[5:, 0] = False                # a empresa 0 perde a aprovação no mês 5; comprada no mês 0
    est = _estado(tese.decisor_k(_vc(T, K), aprovada), T, K)
    est.abriu(0, 0, 0.3)
    holdings, mes_compra, preco = np.array([1.0, 0, 0]), np.array([0, -1, -1]), np.full(K, 10.0)
    for t in range(5, 12):                 # dentro dos 12 meses: fica e não recebe caixa (não é candidata)
        d = est.rodada(t, holdings, mes_compra, preco)
        assert not d.vender and 0 not in d.alvo, t
    d = est.rodada(12, holdings, mes_compra, preco)
    assert d.vender == [(0, "quebrada_qualidade")]


def test_quebra_a_e_b_tem_precedencia_no_motivo():
    T, K = 20, 3
    aprovada = np.ones((T, K), dtype=bool)
    aprovada[5:, 0] = False
    vc = _vc(T, K)
    vc.avaliavel[12:, 0] = False           # (a) no mesmo mês: o motivo é a tese quebrada do I
    est = _estado(tese.decisor_k(vc, aprovada), T, K)
    est.abriu(0, 0, 0.3)
    d = est.rodada(12, np.array([1.0, 0, 0]), np.array([0, -1, -1]), np.full(K, 10.0))
    assert d.vender == [(0, "quebrada")]


def test_sem_quebra_aprovacao_o_decisor_e_o_do_i():
    vc = _vc()
    i = tese.decisor_combinado(vc, venda="base", confianca=True)
    assert i.quebra_aprovacao is None
    est = _estado(i)
    est.abriu(0, 0, 0.3)
    assert not est.rodada(12, np.array([1.0, 0, 0]), np.array([0, -1, -1]), np.full(3, 10.0)).vender


def test_motor_conta_a_perda_da_aprovacao_dentro_da_tese_quebrada():
    d = painel_aleatorio(T=36, K=8, seed=4, com_deslistagem=False)
    T, K = d.preco.shape
    vc = SimpleNamespace(valores={"conservador": d.preco * 2.0, "base": d.preco * 50.0, "otimista": d.preco * 60.0},
                         avaliavel=np.ones((T, K), dtype=bool), preco=d.preco, k=np.full((T, K), 3),
                         divergencia=np.ones((T, K)), largura=np.full((T, K), 0.5), grupo=lambda c: np.ones((T, K), dtype=bool))
    aprovada = np.ones((T, K), dtype=bool)
    aprovada[14:, :4] = False
    r = portfolio.simular_carteira_tese(d, d.presente.copy(), tese.decisor_k(vc, aprovada), 4, 100.0, 1,
                                        aliquota_ganho_capital=0.15, guardar_holdings=True)
    h = r.historico
    assert h["vendas_quebrada_qualidade_periodo"].sum() > 0
    assert (h["vendas_quebrada_periodo"] >= h["vendas_quebrada_qualidade_periodo"]).all()
    assert {v["motivo"] for v in r.vendas} >= {"quebrada_qualidade"}


def test_variantes_do_k():
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_K)
    vs = estudo.variantes_do_estudo(cfg)
    chaves = [v.chave for v in vs]
    assert chaves == [estudo.CHAVE_K, "CX_K", "I_COM_CONFIANCA", "J_QMJ"]
    k, cx, i, j = vs
    assert k.deterministico and k.familia == estudo.FAMILIA_QUALIDADE_VALOR and not k.so_n_padrao
    assert cx.espelho_de == estudo.CHAVE_K and not cx.deterministico and cx.familia == estudo.FAMILIA_REFERENCIA_CX
    assert i.so_n_padrao and i.familia == estudo.FAMILIA_REFERENCIA_I
    assert j.so_n_padrao and not j.guarda_agenda and j.familia == estudo.FAMILIA_REFERENCIA_J
    assert all(estudo.eh_referencia(v) for v in (cx, i, j)) and not estudo.eh_referencia(k)
    assert (cfg.periodo_inicio, cfg.periodo_fim, cfg.n, cfg.n_sims) == ("2001-01", "2025-12", 10, 500)


@pytest.mark.dados
def test_estrutura_do_k_no_cenario_principal(tmp_path):
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = dataclasses.replace(config.ConfigBacktest.carregar_yaml(CONFIG_K), n_sims=20)
    ctx = estudo.preparar_contexto(cfg)
    P = config.CENARIO_PRINCIPAL
    res = estudo.rodar_estudo(cfg, cenarios=[P], ns=[5, cfg.n], n_sims_grade=10, contexto=ctx)
    assert set(res.resultados) == {(c, P, n) for c in ("K", "CX_K", "A_ref") for n in (5, cfg.n)} | \
        {("I_COM_CONFIANCA", P, cfg.n), ("J_QMJ", P, cfg.n)}
    assert "J_QMJ" not in {k[0] for k in ctx._agendas}     # a referência do J não guarda as 500 agendas
    cob = estudo.cobertura_k(ctx)
    assert (cob["grupo do K"] <= cob["grupo com confiança do I"]).all() and (cob["grupo do K"] <= cob["aprovadas no QMJ"]).all()
    assert (cob["candidatas do K"] <= cob["candidatas do I"]).all()
    assert (estudo.grupo_k(ctx) & ~ctx.mascara(apenas_escolhidos=True)).sum() == 0
    h = estudo.tabela_hipoteses_k(res)
    criterio = h[h["janela"] == "2001–2025 (critério)"]
    assert set(criterio["hipotese"]) >= {"Hk1", "Hk2", "Hk3", "Hk4"}
    assert set(h.loc[h["janela"] == "2008–2025 (descritiva)", "veredito"]) == {"descritiva"}
    for ref in (estudo.REFERENCIA_CX, estudo.REFERENCIA_I_PRINCIPAL, estudo.REFERENCIA_J_PRINCIPAL):
        t = estudo.tabela_robustez(res, ref, aporte=config.APORTE_PRINCIPAL)
        assert set(t.index.get_level_values("serie")) == {estudo.variante_k().rotulo}, ref
    aprov = estudo.tabela_aprovacao_k(res)
    assert list(aprov["cenario"]) == [P]
    gravados = estudo.exportar_resultados(res, tmp_path / "K_qualidade_valor")
    assert {"cobertura.csv", "aprovacao_k.csv", "hipoteses.csv"} <= {Path(g).name for g in gravados}


def test_quebra_aprovacao_toda_falsa_e_o_motor_sem_ela():
    # a mudança do motor (o motivo novo e a coluna nova) é neutra: sem nenhuma perda de aprovação, a trajetória é a do I
    d = painel_aleatorio(T=36, K=8, seed=9, com_deslistagem=False)
    T, K = d.preco.shape
    vc = SimpleNamespace(valores={"conservador": d.preco * 1.6, "base": d.preco * 2.2, "otimista": d.preco * 3.0},
                         avaliavel=np.ones((T, K), dtype=bool), preco=d.preco, k=np.full((T, K), 3),
                         divergencia=np.ones((T, K)), largura=np.full((T, K), 0.5), grupo=lambda c: np.ones((T, K), dtype=bool))
    kw = dict(aliquota_ganho_capital=0.15, guardar_holdings=True)
    i = portfolio.simular_carteira_tese(d, d.presente.copy(), tese.decisor_combinado(vc), 4, 100.0, 1, **kw)
    k = portfolio.simular_carteira_tese(d, d.presente.copy(), tese.decisor_k(vc, np.ones((T, K), dtype=bool)), 4, 100.0, 1, **kw)
    assert i.historico.equals(k.historico) and i.vendas == k.vendas
    assert (i.historico["vendas_quebrada_qualidade_periodo"] == 0).all()


def test_robustez_das_hipoteses_conta_cada_cenario_uma_vez(monkeypatch):
    # a fração dos 30 cenários: os brutos estão em todas as famílias de aporte, mas contam uma vez (nº249, 8.4)
    import pandas as pd
    grade = config.cenarios_da_grade(base=4000.0)
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_K)
    res = estudo.ResultadoEstudo(cfg=cfg, periodos=["2001-01"], variantes=[estudo.variante_k()], cenarios=grade,
                                 resultados={(estudo.CHAVE_K, config.CENARIO_PRINCIPAL, cfg.n): None}, benchmarks={})
    rot = estudo.variante_k().rotulo

    def falsa(res_, referencia, n=None, aporte=None, inicio=None, **k):
        nomes = res_.cenarios_do_aporte(aporte)
        idx = pd.MultiIndex.from_tuples([(c, rot) for c in nomes], names=["cenario", "serie"])
        return pd.DataFrame({"excesso anualizado (log)": 0.01, "p Romano-Wolf (cenário)": 0.5, "p Romano-Wolf (global)": 0.5,
                             "p bootstrap (bruto)": 0.5, "IC95 inferior": -0.1, "IC95 superior": 0.1}, index=idx)

    monkeypatch.setattr(estudo, "tabela_robustez", falsa)
    h = estudo.tabela_hipoteses_k(res)
    obs = h.loc[(h["janela"] == "2001–2025 (critério)") & (h["hipotese"] == "Hk1"), "observação"].iloc[0]
    assert f"em {len(grade)} de {len(grade)} cenários" in obs and len(grade) == 30
