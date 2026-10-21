"""
Insumos do valor justo do Estudo H (nº224) contra a base real: o balanço vigente é o mesmo da base final (point-in-time,
nº147) e nenhum exercício anual entra antes de ser divulgado. Precisa de `data/`.
"""
import numpy as np
import pandas as pd
import pytest

from engine import config, data_io, estudo, valor_justo

pytestmark = pytest.mark.dados


@pytest.fixture(scope="module")
def contexto():
    cfg = config.ConfigBacktest(estudo="H", n=10, aporte_anual=4000.0, seed_base=42, n_sims=1, periodo_inicio="2001-01",
                                periodo_fim="2025-12", extra={"tipo": "valor_justo"})
    return estudo.preparar_contexto(cfg)


def _meses_com_decisao_no_feriado(contexto):
    """
    Os meses em que a `DATA_DECISAO` da base final (alinhamento dos fundamentos dela) é depois do último pregão da B3
    (nº235): os 8 feriados e todo dezembro.
    """
    ins = contexto.valor_justo() and contexto._valor_justo["insumos"]
    base = data_io.load_base_final([], inicio="2001-01").drop_duplicates("MES").set_index("MES")["DATA_DECISAO"]
    dec_base = np.array([pd.Timestamp(base.get(m)) for m in contexto.periodos], dtype="datetime64[ns]")
    return dec_base != ins.extra["decisoes"]


def test_balanco_vigente_e_o_da_base_final(contexto):
    # nos meses em que as duas datas de decisão coincidem, o balanço vigente é o da base final; nos 33 meses em que a
    # da base final cai depois do último pregão (8 feriados e os 25 dezembros, nº235), o valor justo decide no último
    # pregão e pode estar um balanço atrás
    ins = contexto.valor_justo() and contexto._valor_justo["insumos"]
    feriado = _meses_com_decisao_no_feriado(contexto)
    assert feriado.sum() == 33 and all(m.endswith("-12") for m, f in zip(contexto.periodos, feriado) if f and m not in (
        "2002-03", "2006-02", "2013-03", "2017-02", "2018-03", "2018-05", "2022-02", "2024-03"))
    base = data_io.load_base_final(["DEM__Stock Eq Par", "IFIN__TtNetDebt"], inicio="2001-01")
    for coluna, campo in (("DEM__Stock Eq Par", "PL"), ("IFIN__TtNetDebt", "DL")):
        b = base.pivot_table(index="MES", columns="TICKER_ECONOMATICA", values=coluna, aggfunc="last")
        b = b.reindex(index=contexto.periodos, columns=contexto.tickers).to_numpy()
        v = ins.vigente[campo]
        ok = np.isfinite(b) & np.isfinite(v) & ~feriado[:, None]
        assert ok.sum() > 30_000
        assert np.mean(np.isclose(v[ok], b[ok], rtol=1e-9)) == 1.0, campo


def test_nenhum_exercicio_antes_de_divulgado(contexto):
    ins = contexto.valor_justo() and contexto._valor_justo["insumos"]
    anuais = valor_justo._anuais(data_io.load_demonstrativos(valor_justo.COLUNAS_DEM), valor_justo._ler_ifin())
    disp = anuais.set_index(["TICKER", "ANO"])["DISP"]
    decisao = pd.Series(ins.extra["decisoes"], index=ins.periodos)  # a data que o valor justo usa (nº235)
    # o último exercício da janela de cada (mês, ticker) já tinha sido divulgado na decisão, e nenhum mais novo foi
    # deixado de fora: amostra de 2.000 pontos
    rng = np.random.default_rng(0)
    t_idx, k_idx = np.nonzero(ins.janela["N_ANOS"] > 0)
    escolha = rng.choice(len(t_idx), size=min(2000, len(t_idx)), replace=False)
    for t, k in zip(t_idx[escolha], k_idx[escolha]):
        mes, tk, ano = ins.periodos[t], ins.tickers[k], int(ins.janela["ANO_FINAL"][t, k])
        dec = pd.Timestamp(decisao.get(mes, pd.Period(mes, freq="M").end_time))
        assert pd.Timestamp(disp[(tk, ano)]) < dec, (mes, tk, ano)
        mais_novos = [a for a in range(ano + 1, int(mes[:4]) + 1) if (tk, a) in disp.index and pd.Timestamp(disp[(tk, a)]) < dec]
        assert not mais_novos, (mes, tk, ano, mais_novos)
    # e nenhuma avaliação usa o PL de um exercício futuro: com PL vigente ≤ 0, nenhum método se aplica
    vals = contexto.valor_justo()
    for m in valor_justo.METODOS:
        assert not (vals.aplicavel[m] & ~(ins.vigente["PL"] > 0)).any(), m


# ---------------------------------------------------------------------------
# Estudo I (nº230, nº232): o valor combinado na base real, sem retorno
# ---------------------------------------------------------------------------

SHA_DA_NO_230 = "d42b6fb45bf6"  # a base da medição da nº230 (a da exportação da nº228)


def test_valor_combinado_reproduz_o_diagnostico_da_nº230(contexto):
    # a medição da Etapa A (Sessão 26), feita por outro código antes da implementação: as contagens têm de bater
    if data_io.versao_base_final()["sha256_12_base_final"] != SHA_DA_NO_230:
        pytest.skip("a base final mudou depois da nº230: refazer a conferência e registrar")
    # a nº230 mediu com a data de decisão da base final (antes da correção da nº235): refeito com ela, o combinado do
    # código bate com a medição independente; a correção move 1 empresa-mês avaliável (a nº235 registra os números)
    from engine import valor_justo as vj_mod

    original = vj_mod.datas_de_decisao

    def data_da_base_final(meses, base, premissas, pregoes=None):
        dec = base.drop_duplicates("MES").set_index("MES")["DATA_DECISAO"]
        return np.array([pd.Timestamp(dec.get(m, premissas.loc[m, "data_decisao"])) for m in meses], dtype="datetime64[ns]")

    vj_mod.datas_de_decisao = data_da_base_final
    try:
        base = data_io.load_base_final(["QTD__QTD_ACOES_VIGENTE"], fim=contexto.cfg.periodo_fim)
        vals = valor_justo.calcular(valor_justo.preparar_insumos(contexto.mercado, contexto.tickers, contexto.periodos, base),
                                    metodos=valor_justo.NUCLEO)
    finally:
        vj_mod.datas_de_decisao = original
    vc = valor_justo.combinar(vals)
    esc = contexto.mascara(apenas_escolhidos=True)
    assert int(esc.sum()) == 36_988
    assert int((esc & vc.avaliavel).sum()) == 23_721
    assert int((esc & vc.avaliavel & ~vc.em_ordem).sum()) == 9_254
    fora = {m: int((esc & vc.avaliavel & vals.aplicavel[m] & ~vals.em_ordem(m)).sum()) for m in valor_justo.NUCLEO}
    assert fora == {"LR": 8_466, "GORDON": 0, "DCF": 3_555}
    combinado_em_ordem = (vc.valores["conservador"] <= vc.valores["base"]) & (vc.valores["base"] <= vc.valores["otimista"])
    assert int((esc & vc.em_ordem & ~combinado_em_ordem).sum()) == 0  # a monotonia da mediana
    assert int((esc & vc.avaliavel & combinado_em_ordem & ~vc.em_ordem).sum()) == 4_507
    cand_sem, cand_com = (esc & vc.candidata(False)).sum(axis=1), (esc & vc.candidata(True)).sum(axis=1)
    assert round(cand_sem.mean(), 2) == 5.19 and round(cand_com.mean(), 2) == 2.73
    assert int((cand_sem == 0).sum()) == 86 and int((cand_com == 0).sum()) == 119


def test_cobertura_do_i_encaixada(contexto):
    # com confiança ⊆ sem confiança ⊆ avaliáveis ⊆ universo; candidatas ⊆ grupo; 0 + 1 + 2 + 3 métodos = universo
    cob = estudo.cobertura_valor_combinado(contexto)
    assert (cob[[f"com {k} métodos" for k in range(4)]].sum(axis=1) == cob["universo"]).all()
    assert (cob["grupo com confiança"] <= cob["em ordem (grupo sem confiança)"]).all()
    assert (cob["em ordem (grupo sem confiança)"] <= cob["avaliáveis (k ≥ 2)"]).all()
    assert (cob["avaliáveis (k ≥ 2)"] <= cob["universo"]).all()
    assert (cob["candidatas com confiança"] <= cob["grupo com confiança"]).all()
    assert (cob["candidatas sem confiança"] <= cob["em ordem (grupo sem confiança)"]).all()


def test_gordon_do_h_ord_e_o_gordon_do_h(contexto):
    # nº232: o Gordon nunca inverte os cenários, então o H_ord dele é o H (a mesma trajetória, sem tolerância)
    vals = contexto.valor_justo()
    assert not (vals.aplicavel["GORDON"] & ~vals.em_ordem("GORDON")).any()
    from engine import portfolio
    dados = contexto.dados("carteira")
    rod = portfolio.calendario_rodadas(contexto.periodos, "Q")
    trajetorias = []
    for ordem in (False, True):
        v = estudo.variante_tese("GORDON", "base", ordem=ordem)
        r = portfolio.simular_carteira_tese(dados, v.mascara(contexto), v.selecionar(contexto), n=10, m=3000.0, seed=42,
                                            rebalancear=rod, remunerar_caixa_cdi=contexto.cdi().to_numpy(),
                                            guardar_holdings=True)
        trajetorias.append(r)
    pd.testing.assert_frame_equal(trajetorias[0].historico, trajetorias[1].historico, check_exact=True)
    assert trajetorias[0].holdings_por_periodo == trajetorias[1].holdings_por_periodo
