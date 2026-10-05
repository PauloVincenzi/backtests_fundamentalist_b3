"""
Regressão da decisão nº179: o ranking é feito na forma de rendimento (E/P,
EBITDA/EV, VPA/P, Receita/EV, FCF/VM, 100·g·E/P) e o denominador não positivo
tira a empresa do ranking. Duas propriedades, conferidas em dado sintético e em
toda rodada real do E e do F:

1. nenhuma posição com numerador negativo fica acima de uma com numerador
   positivo — se uma de numerador negativo foi escolhida, todas as elegíveis de
   numerador positivo daquela rodada também foram;
2. nenhuma posição com denominador não positivo (valor de mercado, EV, PL) é
   escolhida.

Antes da nº179, `−múltiplo` punha EV <= 0 no topo do EV/EBITDA e do EV/Receita.
"""
import numpy as np
import pandas as pd
import pytest

from engine import data_io, selection, valuation

METRICAS_COM_DENOMINADOR = ["P_L", "EV_EBITDA", "P_VPA", "EV_RECEITA", "FCF_YIELD", "PEG"]


def numerador_e_denominadores(insumos: pd.DataFrame, metrica: str) -> tuple[pd.Series, list[pd.Series]]:
    """Numerador da forma de ranking e os denominadores que têm de ser > 0, a partir dos insumos crus."""
    vm = insumos["VALOR_MERCADO"]
    ev_cru = vm + insumos[valuation.COL_DIVIDA_LIQUIDA]
    lucro = insumos[valuation.COL_LUCRO].combine_first(insumos[valuation.COL_LUCRO_TOTAL])
    if metrica in ("P_L", "PEG"):
        return lucro, [vm]
    if metrica == "EV_EBITDA":
        ebitda = insumos[valuation.COL_EBITDA].combine_first(insumos[valuation.COL_EBIT] + insumos[valuation.COL_DA])
        return ebitda.combine_first(insumos[valuation.COL_EBIT]), [vm, ev_cru]
    if metrica == "EV_RECEITA":
        return insumos[valuation.COL_RECEITA], [vm, ev_cru]
    if metrica == "P_VPA":
        pl = insumos[valuation.COL_PL].combine_first(insumos[valuation.COL_PL_TOTAL])
        return pl, [vm, pl]
    if metrica == "FCF_YIELD":
        return insumos[valuation.COL_FCF], [vm]
    raise KeyError(metrica)


def violacoes(selecionados: np.ndarray, disponiveis: np.ndarray, numerador: np.ndarray, denominadores: list[np.ndarray]) -> list[str]:
    """As duas propriedades da nº179 numa rodada; arrays [K] alinhados aos índices."""
    erros = []
    sel = set(int(i) for i in selecionados)
    for d in denominadores:
        ruins = [i for i in sel if not (d[i] > 0)]
        if ruins:
            erros.append(f"denominador não positivo selecionado: {ruins}")
    if any(numerador[i] < 0 for i in sel):
        positivos_fora = [int(i) for i in disponiveis
                          if numerador[i] > 0 and all(d[i] > 0 for d in denominadores) and int(i) not in sel]
        if positivos_fora:
            erros.append(f"numerador negativo acima de positivo: {positivos_fora}")
    return erros


def _insumos_sinteticos() -> pd.DataFrame:
    # 6 empresas num mês: caixa líquido maior que o valor de mercado (EV < 0) com EBITDA alto, EV = 0, EBITDA
    # negativo pequeno e grande, e duas normais
    idx = pd.MultiIndex.from_tuples([("2020-01", t) for t in "ABCDEF"], names=["MES", "TICKER"])
    vm = np.array([100.0, 100.0, 100.0, 100.0, 100.0, 100.0])
    divida = np.array([-300.0, -100.0, 50.0, 50.0, 50.0, 0.0])
    return pd.DataFrame({
        "VALOR_MERCADO": vm,
        "EV": np.where(vm + divida > 0, vm + divida, np.nan),
        valuation.COL_DIVIDA_LIQUIDA: divida,
        valuation.COL_EBITDA: [50.0, 30.0, -1.0, -40.0, 15.0, 8.0],
        valuation.COL_EBIT: [np.nan] * 6, valuation.COL_DA: [np.nan] * 6,
        valuation.COL_RECEITA: [500.0, 300.0, -5.0, 0.0, 150.0, 100.0],
        valuation.COL_LUCRO: [20.0, -10.0, 5.0, -30.0, 8.0, 4.0],
        valuation.COL_LUCRO_TOTAL: [np.nan] * 6,
        valuation.COL_PL: [80.0, -20.0, 60.0, 40.0, 50.0, 0.0],
        valuation.COL_PL_TOTAL: [np.nan] * 6,
        valuation.COL_FCF: [10.0, -5.0, 3.0, -50.0, 6.0, 2.0],
        "DY_12M": [0.0] * 6, "LUCRO_12M_ANO_ANTERIOR": [10.0, 10.0, 4.0, 10.0, 4.0, 2.0],
    }, index=idx)


@pytest.mark.parametrize("metrica", METRICAS_COM_DENOMINADOR)
def test_ranking_sintetico_respeita_sinal_e_gate(metrica):
    ins = _insumos_sinteticos()
    valor = valuation.CALCULADORAS[metrica](ins)["valor"]
    tickers = list(ins.index.get_level_values("TICKER"))
    ranking = valuation.construir_ranking_por_periodo(tickers, ["2020-01"], valor.rename(f"valor_{metrica}").to_frame(), metrica)
    numerador, denominadores = numerador_e_denominadores(ins, metrica)
    todos = np.arange(len(tickers))
    for n in range(1, len(tickers) + 1):
        escolhidos = selection.selecionar_top_n_ranking(todos, n, None, "2020-01", ranking_por_periodo=ranking)
        assert not violacoes(escolhidos, todos, numerador.to_numpy(), [d.to_numpy() for d in denominadores]), (metrica, n)


def test_ev_negativo_com_ebitda_alto_nao_e_o_mais_barato():
    ins = _insumos_sinteticos()
    ev_ebitda = valuation.calcular_ev_ebitda(ins)["valor"]
    # A (EV = -200) e B (EV = 0) ficam fora; C e D (EBITDA negativo) entram, abaixo de E e F
    assert ev_ebitda.isna().tolist() == [True, True, False, False, False, False]
    ordem = ev_ebitda.dropna().sort_values(ascending=False).index.get_level_values("TICKER").tolist()
    assert ordem == ["E", "F", "C", "D"]
    # entre negativos, mais EBITDA negativo é pior (a ordem não se inverte)
    assert ev_ebitda.loc[("2020-01", "C")] > ev_ebitda.loc[("2020-01", "D")]


# ---------------------------------------------------------------------------
# Toda rodada real do E e do F (precisa de data/)
# ---------------------------------------------------------------------------


@pytest.mark.dados
def test_selecoes_reais_do_e_e_do_f_respeitam_sinal_e_gate():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/base_final não existe neste ambiente")
    from engine import config, estudo

    cfg = config.ConfigBacktest(estudo="E", n=10, aporte_anual=4000.0, seed_base=42, n_sims=1,
                                periodo_inicio="1997-01", periodo_fim="2025-12", extra={"tipo": "ranking"})
    ctx = estudo.preparar_contexto(cfg)
    ins = ctx.insumos()
    for metrica in METRICAS_COM_DENOMINADOR:
        variante = estudo.variante_ranking(metrica)
        mascara = variante.mascara(ctx)
        selecionar = variante.selecionar(ctx)
        num, dens = numerador_e_denominadores(ins, metrica)
        piv = lambda s: s.unstack("TICKER").reindex(index=ctx.periodos, columns=ctx.tickers).to_numpy(dtype=float)
        num_m, dens_m = piv(num), [piv(d) for d in dens]
        for t, periodo in enumerate(ctx.periodos):
            # as rodadas do E e do F usam esta mesma seleção sobre a mesma máscara (motor com preço > 0)
            disponiveis = np.flatnonzero(mascara[t] & (ctx.dados("carteira").preco[t] > 0))
            escolhidos = selecionar(disponiveis, cfg.n, None, periodo)
            erros = violacoes(escolhidos, disponiveis, num_m[t], [d[t] for d in dens_m])
            assert not erros, (metrica, periodo, erros)
