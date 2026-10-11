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


def test_balanco_vigente_e_o_da_base_final(contexto):
    ins = contexto.valor_justo() and contexto._valor_justo["insumos"]
    base = data_io.load_base_final(["DEM__Stock Eq Par", "IFIN__TtNetDebt"], inicio="2001-01")
    for coluna, campo in (("DEM__Stock Eq Par", "PL"), ("IFIN__TtNetDebt", "DL")):
        b = base.pivot_table(index="MES", columns="TICKER_ECONOMATICA", values=coluna, aggfunc="last")
        b = b.reindex(index=contexto.periodos, columns=contexto.tickers).to_numpy()
        v = ins.vigente[campo]
        ok = np.isfinite(b) & np.isfinite(v)
        assert ok.sum() > 30_000
        assert np.mean(np.isclose(v[ok], b[ok], rtol=1e-9)) == 1.0, campo


def test_nenhum_exercicio_antes_de_divulgado(contexto):
    ins = contexto.valor_justo() and contexto._valor_justo["insumos"]
    anuais = valor_justo._anuais(data_io.load_demonstrativos(valor_justo.COLUNAS_DEM), valor_justo._ler_ifin())
    disp = anuais.set_index(["TICKER", "ANO"])["DISP"]
    decisao = data_io.load_base_final([], inicio="2001-01").drop_duplicates("MES").set_index("MES")["DATA_DECISAO"]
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
