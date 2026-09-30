"""
Zero estrutural da Economatica -> ausencia (decisao no140; catalogo, secao 6.4). Definido SO AQUI e
importado pelos notebooks que consolidam series contabeis trimestrais:

    _extrair_demonstrativos_financeiros_economatica.ipynb
    _extrair_indicadores_financeiros_economatica.ipynb

Onde um item nao existe no plano de contas daquele periodo (ex. `IntNet`, conta IFRS, num balanco de
1994; `ChSTIn`, conta do plano antigo, num balanco de 2015), a Economatica as vezes devolve 0 em vez de
celula vazia. O plano vigente em cada trimestre nao e observavel por linha (`AccMet` so existe como
controle estatico, o valor de hoje -- no124), e as contas dos 2 planos vazam uma para a outra (a
Economatica reconstroi `EBIT`, `NCurLiab`, `pmAsst`... nos 2 planos), entao nao ha "conta-assinatura"
confiavel por linha.

Criterio adotado -- borda global por serie: para cada serie (ATRIBUTO x PERIODO), T0 e T1 sao a 1a e a
ultima DATA_BALANCO em que QUALQUER ticker da base tem valor nao-zero. Um zero antes de T0 ou depois de
T1 esta numa janela em que nenhuma empresa jamais reportou valor para aquele item -- nao e dado, e
ausencia -- e sai da base longa (que so guarda valores nao nulos), virando NaN na larga. Por
construcao, a regra nunca toca valor nao-zero e nunca toca zero dentro de [T0, T1] (zero ali pode ser
real: empresa sem minoritarios, sem debentures, sem JCP naquele trimestre).
"""
from __future__ import annotations

import pandas as pd

CHAVE_SERIE = ["ATRIBUTO", "PERIODO"]


def bordas_nao_zero(df_longo: pd.DataFrame) -> pd.DataFrame:
    """Por serie (ATRIBUTO x PERIODO): T0/T1 = 1a/ultima DATA_BALANCO com VALOR nao-zero (numerico)."""
    nz = df_longo[df_longo["VALOR"].notna() & (df_longo["VALOR"] != 0)]
    return nz.groupby(CHAVE_SERIE)["DATA_BALANCO"].agg(T0="min", T1="max").reset_index()


def anular_zeros_estruturais(df_longo: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tira da base longa os zeros fora de [T0, T1] da sua serie. Devolve (base longa sem eles, relatorio
    por serie: T0, T1, zeros anulados antes/depois e tickers afetados). Nao altera o DataFrame de entrada.
    Serie sem nenhum valor nao-zero (T0 inexistente) fica como esta -- sem evidencia de janela."""
    bordas = bordas_nao_zero(df_longo)
    base = df_longo.merge(bordas, on=CHAVE_SERIE, how="left")
    zero = base["VALOR"].notna() & (base["VALOR"] == 0) & base["T0"].notna()
    antes = zero & (base["DATA_BALANCO"] < base["T0"])
    depois = zero & (base["DATA_BALANCO"] > base["T1"])
    anular = (antes | depois).to_numpy()
    rel = (base[anular].assign(ANTES=antes[anular], DEPOIS=depois[anular])
           .groupby(CHAVE_SERIE)
           .agg(N_ANULADOS_ANTES=("ANTES", "sum"), N_ANULADOS_DEPOIS=("DEPOIS", "sum"),
                N_TICKERS=("TICKER", "nunique"))
           .reset_index().merge(bordas, on=CHAVE_SERIE, how="left"))
    rel = rel[CHAVE_SERIE + ["T0", "T1", "N_ANULADOS_ANTES", "N_ANULADOS_DEPOIS", "N_TICKERS"]]
    rel = rel.sort_values(["N_ANULADOS_ANTES", "N_ANULADOS_DEPOIS"], ascending=False).reset_index(drop=True)
    saida = df_longo.loc[~anular].copy()
    return saida, rel


def imprimir_resumo(rel: pd.DataFrame, n_antes: int) -> None:
    total = int(rel["N_ANULADOS_ANTES"].sum() + rel["N_ANULADOS_DEPOIS"].sum()) if len(rel) else 0
    print(f"Zeros estruturais (fora da janela [T0, T1] de valores nao-zero da serie, decisao no140): "
          f"{total:,} de {n_antes:,} valor(es) da base longa -> ausencia, em {len(rel)} serie(s).")
    if len(rel):
        print(rel.head(15).to_string(index=False))


def rodar_autoteste_zeros_estruturais() -> None:
    """Prova nos 2 sentidos: zero fora da janela sai; valor nao-zero, zero dentro da janela, texto (data)
    e serie so de zeros ficam intactos; o DataFrame de entrada nao muda."""
    d = pd.to_datetime
    linhas = [
        # serie IFRS-like: nao-zero so de 2011 em diante; zeros em 1995/2005 sao estruturais
        ("A3", "1995-12-31", "IntNet", "pontual", 0.0), ("B4", "2005-12-31", "IntNet", "pontual", 0.0),
        ("A3", "2011-12-31", "IntNet", "pontual", 50.0), ("B4", "2015-12-31", "IntNet", "pontual", 0.0),
        ("A3", "2020-12-31", "IntNet", "pontual", 70.0),
        # serie de plano antigo: nao-zero ate 2009; zeros em 2015 sao estruturais, o de 2008 e real
        ("A3", "1990-12-31", "ChSTIn", "pontual", 10.0), ("B4", "2008-12-31", "ChSTIn", "pontual", 0.0),
        ("A3", "2009-12-31", "ChSTIn", "pontual", 12.0), ("B4", "2015-12-31", "ChSTIn", "pontual", 0.0),
        # mesma conta em outro periodo e outra serie: janela propria
        ("A3", "2005-12-31", "IntNet", "3m", 5.0),
        # serie so de zeros: sem evidencia de janela, fica
        ("A3", "2001-12-31", "Zerada", "pontual", 0.0),
    ]
    df = pd.DataFrame(linhas, columns=["TICKER", "DATA_BALANCO", "ATRIBUTO", "PERIODO", "VALOR"])
    df["DATA_BALANCO"] = d(df["DATA_BALANCO"])
    df["VALOR_TEXTO"] = None
    texto = pd.DataFrame([{"TICKER": "A3", "DATA_BALANCO": d("1995-12-31"), "ATRIBUTO": "FiAODa",
                           "PERIODO": "pontual", "VALOR": float("nan"), "VALOR_TEXTO": "1996-03-30"}])
    df = pd.concat([df, texto], ignore_index=True)
    copia = df.copy()
    saida, rel = anular_zeros_estruturais(df)
    assert df.equals(copia), "a funcao nao pode alterar o DataFrame de entrada"
    chaves = {(r.TICKER, str(r.DATA_BALANCO.date()), r.ATRIBUTO, r.PERIODO) for r in saida.itertuples()}
    removidos = {(r.TICKER, str(r.DATA_BALANCO.date()), r.ATRIBUTO, r.PERIODO) for r in df.itertuples()} - chaves
    assert removidos == {("A3", "1995-12-31", "IntNet", "pontual"), ("B4", "2005-12-31", "IntNet", "pontual"),
                         ("B4", "2015-12-31", "ChSTIn", "pontual")}, removidos
    nz_antes = df[df["VALOR"].fillna(0) != 0]
    assert len(saida.merge(nz_antes, on=list(df.columns))) == len(nz_antes), "valor nao-zero perdido"
    assert ("B4", "2015-12-31", "IntNet", "pontual") in chaves, "zero dentro da janela nao pode sair"
    assert ("B4", "2008-12-31", "ChSTIn", "pontual") in chaves, "zero dentro da janela nao pode sair"
    assert ("A3", "2001-12-31", "Zerada", "pontual") in chaves, "serie so de zeros nao tem janela"
    assert ("A3", "1995-12-31", "FiAODa", "pontual") in chaves, "texto (data) nunca e tocado"
    assert int(rel["N_ANULADOS_ANTES"].sum()) == 2 and int(rel["N_ANULADOS_DEPOIS"].sum()) == 1, rel
    print("Autoteste de zeros estruturais OK (fora da janela sai; nao-zero, zero dentro da janela, texto e "
          "serie so de zeros ficam).")
