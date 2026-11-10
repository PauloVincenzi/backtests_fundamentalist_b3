"""
A correcao do buraco de demonstrativos (nº249, D2): a variante individual entra SO no trimestre sem nenhum valor
consolidado, e nada fora do buraco muda.

- (a) trimestre com linha consolidada nunca usa o individual; (b) trimestre sem consolidado usa o individual inteiro;
  os zeros estruturais do consolidado nao mudam com o individual; bloco individual vazio nao trava (rapidos);
- (c) com `data/`, depois da consolidacao: as bases novas sao identicas as do backup fora do buraco, coluna a coluna
  (demonstrativos e indicadores financeiros: toda linha antiga igual, linha nova so com valor do individual; base
  final: preco, provento, quantidade e cadastro iguais em toda parte, e o resto igual em todo mes cujo balanco nao e
  uma linha nova). Sem backup (antes da correcao), pula.
- (d) os testes point-in-time das nº235–nº247 rodam na suite inteira, sobre a base corrigida.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "src" / "scripts"))

from _variantes_economatica import (anular_zeros_por_variante, blocos_vazios_que_travam,  # noqa: E402
                                    preferir_consolidado_por_linha)
from _zeros_estruturais_economatica import anular_zeros_estruturais  # noqa: E402


def _longo(linhas):
    df = pd.DataFrame(linhas, columns=["TICKER", "DATA_BALANCO", "ATRIBUTO", "PERIODO", "VALOR", "VARIANTE"])
    df["DATA_BALANCO"] = pd.to_datetime(df["DATA_BALANCO"])
    return df


def test_trimestre_com_linha_consolidada_nunca_usa_o_individual():
    # (a) o consolidado so tem o lucro; a receita so existe no individual: mesmo assim o individual nao entra
    df = _longo([("A3", "2005-12-31", "LL", "12m", 10.0, "consolidado"),
                 ("A3", "2005-12-31", "LL", "12m", 11.0, "individual"),
                 ("A3", "2005-12-31", "REC", "12m", 99.0, "individual")])
    usado = preferir_consolidado_por_linha(df)
    assert usado.tolist() == [True, False, False]


def test_trimestre_sem_consolidado_usa_o_individual_inteiro():
    # (b) o buraco: nenhum valor consolidado no trimestre -> todos os valores do individual, inclusive a data
    df = _longo([("A3", "2004-12-31", "LL", "12m", 11.0, "individual"),
                 ("A3", "2004-12-31", "REC", "12m", 99.0, "individual"),
                 ("A3", "2004-12-31", "FiAODa", "pontual", np.nan, "individual"),
                 ("A3", "2005-12-31", "LL", "12m", 10.0, "consolidado"),
                 ("B4", "2004-12-31", "LL", "12m", 5.0, "consolidado"),
                 ("B4", "2004-12-31", "LL", "12m", 6.0, "individual")])
    usado = preferir_consolidado_por_linha(df)
    assert usado.tolist() == [True, True, True, True, True, False]
    # outro ticker com consolidado no mesmo trimestre nao conta: a linha e ticker x trimestre
    assert not usado.iloc[5]


def test_sem_variante_individual_tudo_e_usado():
    df = _longo([("A3", "2005-12-31", "LL", "12m", 10.0, "consolidado"), ("A3", "2006-12-31", "LL", "12m", 1.0, "consolidado")])
    assert preferir_consolidado_por_linha(df).all()


def test_zeros_estruturais_do_consolidado_nao_mudam_com_o_individual():
    # o individual tem valor nao-zero em 1990; anulado junto, mudaria a borda T0 do consolidado e manteria o zero de 1991
    df = _longo([("A3", "1991-12-31", "IntNet", "pontual", 0.0, "consolidado"),
                 ("A3", "2015-12-31", "IntNet", "pontual", 5.0, "consolidado"),
                 ("B4", "1990-12-31", "IntNet", "pontual", 7.0, "individual"),
                 ("B4", "1991-12-31", "IntNet", "pontual", 0.0, "individual")])
    saida, rel = anular_zeros_por_variante(df)
    so_cons, _ = anular_zeros_estruturais(df[df["VARIANTE"] == "consolidado"])
    assert saida[saida["VARIANTE"] == "consolidado"].equals(so_cons)
    assert (saida.index == sorted(saida.index)).all() and set(rel["VARIANTE"]) == {"consolidado", "individual"}
    juntos, _ = anular_zeros_estruturais(df)
    assert len(juntos[juntos["VARIANTE"] == "consolidado"]) != len(so_cons), "o teste perderia o poder"


def test_bloco_individual_vazio_nao_trava_a_consolidacao():
    blocos = pd.DataFrame({"ESTADO": ["vazio", "vazio", "ok", "vazio"],
                           "VARIANTE": ["individual", "consolidado", "consolidado", "unica"]})
    assert blocos_vazios_que_travam(blocos).index.tolist() == [1, 3]


# ---------------------------------------------------------------------------------------------------------------
# (c) identica fora do buraco, coluna a coluna, contra o backup da noite da correcao
# ---------------------------------------------------------------------------------------------------------------

def _backup() -> Path:
    ponteiro = RAIZ / "data" / "_backup_d2_ultimo.txt"
    if not ponteiro.exists():
        pytest.skip("sem backup da correcao (nº249) neste ambiente")
    destino = Path(ponteiro.read_text(encoding="utf-8").strip())
    if not destino.exists():
        pytest.skip(f"backup {destino} nao existe")
    return destino


def _diferentes(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """[linhas x colunas] True onde a e b diferem (NaN igual a NaN)."""
    out = {}
    for c in a.columns:
        x, y = a[c], b[c]
        nx, ny = x.isna().to_numpy(), y.isna().to_numpy()
        if all(pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s) for s in (x, y)):
            iguais = x.to_numpy(dtype=float, na_value=np.nan) == y.to_numpy(dtype=float, na_value=np.nan)
        elif all(pd.api.types.is_datetime64_any_dtype(s) for s in (x, y)):
            iguais = x.to_numpy() == y.to_numpy()
        else:
            iguais = x.astype(object).where(~nx, "\0").astype(str).to_numpy() == y.astype(object).where(~ny, "\0").astype(str).to_numpy()
        out[c] = ~((iguais & ~nx & ~ny) | (nx & ny))
    return pd.DataFrame(out, index=a.index)


@pytest.mark.dados
@pytest.mark.parametrize("pasta, arquivo", [("demonstrativos_financeiros_economatica", "demonstrativos_largo.parquet"),
                                            ("indicadores_financeiros_economatica", "indicadores_financeiros_largo.parquet")])
def test_base_larga_identica_fora_do_buraco(pasta, arquivo):
    antigo = pd.read_parquet(_backup() / pasta / arquivo)
    novo = pd.read_parquet(RAIZ / "data" / pasta / arquivo)
    assert list(antigo.columns) == list(novo.columns)
    chave = ["TICKER", "DATA_BALANCO"]
    a, n = antigo.set_index(chave).sort_index(), novo.set_index(chave).sort_index()
    assert a.index.is_unique and n.index.is_unique
    faltam = a.index.difference(n.index)
    assert faltam.empty, f"linhas antigas sumiram: {list(faltam[:5])}"
    dif = _diferentes(a, n.loc[a.index])
    assert not dif.any().any(), f"linha antiga mudou: {dif.any()[dif.any()].index.tolist()[:10]}"
    novas = n.loc[n.index.difference(a.index)]
    assert (novas["N_VALORES_INDIVIDUAL"] > 0).all(), "linha nova sem valor do individual"


@pytest.mark.dados
def test_base_final_identica_fora_do_buraco():
    bk = _backup()
    antigo = pd.read_parquet(bk / "base_final" / "base_final.parquet")
    novo = pd.read_parquet(RAIZ / "data" / "base_final" / "base_final.parquet")
    assert list(antigo.columns) == list(novo.columns)
    chave = ["TICKER_ECONOMATICA", "MES"]
    a, n = antigo.set_index(chave).sort_index(), novo.set_index(chave).sort_index()
    assert a.index.equals(n.index), "as linhas (ticker x mes) da base final mudaram"
    dif = _diferentes(a, n)
    # a quantidade vigente pela data-ex (nº298, achado 2) mudou depois do backup, em meses fora do buraco: as duas colunas
    # dela saem desta comparacao (a regra nova tem o proprio teste, test_auditoria_final)
    dif = dif.drop(columns=["QTD__QTD_ACOES_VIGENTE", "QTD__FATOR_EVENTOS_DESDE_REFERENCIA"])
    # a quantidade de acoes fica publica na data do balanco do ano (nº143) e as conferencias dependem do balanco: mudam
    # so nos meses do buraco (abaixo); preco, provento, cadastro e universo nunca mudam
    depende = ("DEM__", "IFIN__", "QTD__", "CONF__DEM__", "CONF__IFIN__")
    fora = [c for c in a.columns if not c.startswith(depende)]
    assert not dif[fora].any().any(), f"coluna fora dos demonstrativos mudou: {dif[fora].any()[dif[fora].any()].index.tolist()}"
    # meses do buraco: o balanco do mes e uma linha nova (dos demonstrativos ou dos indicadores financeiros)
    novas = set()
    for pasta, arquivo in [("demonstrativos_financeiros_economatica", "demonstrativos_largo.parquet"),
                           ("indicadores_financeiros_economatica", "indicadores_financeiros_largo.parquet")]:
        v = pd.read_parquet(bk / pasta / arquivo, columns=["TICKER", "DATA_BALANCO"])
        w = pd.read_parquet(RAIZ / "data" / pasta / arquivo, columns=["TICKER", "DATA_BALANCO"])
        novas |= set(map(tuple, w.merge(v, how="left", indicator=True).query("_merge == 'left_only'")[["TICKER", "DATA_BALANCO"]]
                         .itertuples(index=False)))
    tickers = n.index.get_level_values(0)
    data_nova = n["DEM__DATA_BALANCO"]
    no_buraco = np.array([(t, d) in novas for t, d in zip(tickers, data_nova)])
    mudou_balanco = dif["DEM__DATA_BALANCO"].to_numpy()
    assert no_buraco[mudou_balanco].all(), "o balanco de um mes mudou para uma linha que nao e do buraco"
    # a quantidade de um ano depende do balanco daquele ano: o mes cujo ano de referencia da quantidade ganhou linha nova
    anos_novos = {}
    for tk_, d in novas:
        anos_novos.setdefault(tk_, set()).add(pd.Timestamp(d).year)
    qtd_cols = [c for c in dif.columns if c.startswith("QTD__")]
    ref = pd.to_datetime(n["QTD__DATA_REFERENCIA"])
    ano_novo = np.array([pd.notna(d) and d.year in anos_novos.get(t_, ()) for t_, d in zip(tickers, ref)])
    so_qtd = dif[qtd_cols].any(axis=1).to_numpy() & ~dif.drop(columns=qtd_cols).any(axis=1).to_numpy()
    no_buraco = no_buraco | (so_qtd & ano_novo)
    linhas = dif.any(axis=1).to_numpy()
    assert (no_buraco | ~linhas).all(), (
        f"{int((linhas & ~no_buraco).sum())} mes(es) mudaram com o balanco antigo (fora do buraco): "
        f"{list(n.index[linhas & ~no_buraco][:5])}")


def test_opcional_do_individual_e_constante_de_matriz():
    # nº252: o suporte da Economatica informou {"jtb.opcconscontr=3"} (sem aspas por fora); texto simples vai entre aspas
    from _opcionais_economatica import OPCIONAL_INDIVIDUAL, argumento_opcional
    assert OPCIONAL_INDIVIDUAL == '{"jtb.opcconscontr=3"}'
    assert argumento_opcional(OPCIONAL_INDIVIDUAL) == '{"jtb.opcconscontr=3"}'
    assert argumento_opcional("AdjustByCorporateActions=No") == '"AdjustByCorporateActions=No"'
