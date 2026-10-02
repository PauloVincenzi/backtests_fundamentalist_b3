"""
Units da B3 (decisão nº176). Uma unit é um pacote de k ações da mesma empresa
(ex.: TAEE11 = 1 ON + 2 PN, k = 3): o preço dela é por pacote, mas a
quantidade de ações da Economatica (`QTD_ACOES_VIGENTE`) e o valor do provento
no texto de Proventos (`VALOR_RS_POR_ACAO`) são por ação. Sem dividir o preço
por k, o valor de mercado da empresa sai k vezes maior em todas as métricas.

O k de cada unit vem do P/E da própria Economatica: com o balanço alinhado pela
data (como no oráculo da nº159), o P/L do motor sem a correção ÷ o P/E da
Economatica é o inteiro k (mediana a menos de 0,13 do inteiro nas 26 units com
P/E). PPLA11, sem P/E, vem do valor de mercado ÷ `MarketCapitaliz` (3,00).
BBTG11 não tem nenhum dos dois: fica sem k e sem valor de mercado (fora das
métricas de valuation; continua no universo dos sorteios). O teste
`test_acoes_por_unit_confere_com_o_pe_da_economatica` refaz a derivação.
"""
from __future__ import annotations

import numpy as np

ACOES_POR_UNIT: dict[str, int] = {
    "ABRE11": 3, "AEDU11": 7, "ALLL11": 5, "ALUP11": 3, "BIDI11": 3, "BMGB11": 4, "BPAC11": 3, "BRBI11": 3,
    "CPLE11": 5, "CTAX11": 5, "EQTL11": 3, "ESTC11": 3, "GETT11": 2, "IGTI11": 7, "KLBN11": 5, "KROT11": 7,
    "MODL11": 3, "PPLA11": 3, "RNEW11": 3, "SANB11": 2, "SAPR11": 5, "SEBB11": 7, "STBP11": 5, "STBR11": 5,
    "SULA11": 3, "TAEE11": 3, "VVAR11": 3,
}
UNITS_SEM_FATOR: frozenset[str] = frozenset({"BBTG11"})


def acoes_por_ticker(tickers) -> np.ndarray:
    """k por ticker: o número de ações de uma unit, 1,0 para ação comum, NaN para unit sem k conhecido."""
    return np.array([np.nan if t in UNITS_SEM_FATOR else float(ACOES_POR_UNIT.get(t, 1)) for t in tickers], dtype=float)
