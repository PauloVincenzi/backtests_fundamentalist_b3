"""
Consolidado x individual na consolidacao das series contabeis trimestrais (decisoes no125 e no249, D2). Definido SO
AQUI e importado pelos notebooks que geram a variante individual:

    _extrair_demonstrativos_financeiros_economatica.ipynb
    _extrair_indicadores_financeiros_economatica.ipynb

O pedido padrao da Economatica (`consolid:sim*`) devolve vazio o trimestre em que a empresa so publicou o balanco
individual, quando ela tem consolidado em algum outro trimestre (no249: SBSP3 so desde 2023, CLSC4 desde 2006, UNIP6
desde 2016...). A variante individual (`consolidate=N`, o 12o argumento) preenche esses trimestres.

Regra (no249, D2) -- preferencia POR LINHA, nao por celula: por ticker x trimestre (DATA_BALANCO), se ha QUALQUER
valor consolidado na linha, a linha inteira fica com o consolidado e o individual nao entra (nem nos atributos que o
consolidado deixou nulos); so o trimestre sem nenhum valor consolidado usa o individual, inteiro (valores e datas de
divulgacao do mesmo balanco). Assim nada fora do buraco muda: toda linha que ja existia continua a mesma.

Os zeros estruturais (no140) sao anulados por variante: as bordas [T0, T1] de cada serie consolidada nao mudam com os
valores do individual. Um bloco individual sem nenhum valor num arquivo calculado e ausencia legitima (a empresa nao
tem aquele individual), nao um arquivo salvo pela metade: so os blocos consolidados vazios travam a consolidacao.
"""
from __future__ import annotations

import pandas as pd

from _zeros_estruturais_economatica import anular_zeros_estruturais

VARIANTE_CONSOLIDADO = "consolidado"
VARIANTE_INDIVIDUAL = "individual"
CHAVE_LINHA = ["TICKER", "DATA_BALANCO"]
PREFERENCIA = "consolidado por linha; individual so no trimestre sem nenhum valor consolidado (no249)"


def preferir_consolidado_por_linha(df_longo: pd.DataFrame) -> pd.Series:
    """True no valor que vai para a base larga. A base longa so guarda valores nao nulos: a linha (ticker x trimestre)
    com algum registro consolidado usa so os consolidados; a sem nenhum, so os individuais."""
    individual = (df_longo["VARIANTE"] == VARIANTE_INDIVIDUAL).to_numpy()
    if not individual.any():
        return pd.Series(True, index=df_longo.index)
    consolidado = pd.Series(~individual, index=df_longo.index)
    tem_consolidado = consolidado.groupby([df_longo[c] for c in CHAVE_LINHA], sort=False).transform("any")
    return (consolidado | ~tem_consolidado).astype(bool)


def anular_zeros_por_variante(df_longo: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`anular_zeros_estruturais` (no140) em cada variante separada: o consolidado sai exatamente como sem o
    individual. Devolve (base longa sem os zeros, na ordem original; relatorio com a coluna VARIANTE)."""
    if df_longo.empty or df_longo["VARIANTE"].nunique() <= 1:
        saida, rel = anular_zeros_estruturais(df_longo)
        variante = df_longo["VARIANTE"].iloc[0] if len(df_longo) else VARIANTE_CONSOLIDADO
        return saida, rel.assign(VARIANTE=variante)
    partes, rels = [], []
    for variante, grupo in df_longo.groupby("VARIANTE", sort=False):
        s, r = anular_zeros_estruturais(grupo)
        partes.append(s)
        rels.append(r.assign(VARIANTE=variante))
    return pd.concat(partes).sort_index(), pd.concat(rels, ignore_index=True)


def blocos_vazios_que_travam(df_blocos: pd.DataFrame) -> pd.DataFrame:
    """Os blocos ticker x serie sem nenhum valor que travam a consolidacao (no118): so os da variante consolidada (e
    dos controles de variante unica). Bloco individual vazio = a empresa nao tem aquele individual."""
    if df_blocos.empty:
        return df_blocos
    return df_blocos[(df_blocos["ESTADO"] == "vazio") & (df_blocos["VARIANTE"] != VARIANTE_INDIVIDUAL)]
