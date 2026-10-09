"""
Universo elegível mês a mês, a regra de 1 ticker por empresa e as
classificações usadas pelos estudos B (setor) e C (crescimento × dividendos).

Elegível no mês M (decisões nº139, nº160, nº167 e nº191): o ticker tem linha
na base final em M — a base final só tem os meses dos anos em que o ticker é
elegível pelo critério do NEFIN (pregões com volume acima de R$ 500 mil em
mais de 80% dos pregões do ano anterior, listado antes de dezembro dele;
calculado no notebook do universo, Etapa D) — e preço negociado em M nas três
séries de fechamento (bruto, ex-dividendo e ajustado): o mesmo universo nos três
tratamentos de dividendo. Base final sem as colunas do NEFIN é recusada.

1 ticker por empresa (decisão nº150): entre as classes elegíveis de uma
empresa (`CAD__ID_EMPRESA`), a de maior volume financeiro nos 12 meses que
terminam em M; desempate pelo ticker em ordem alfabética; a escolha do mês
anterior só muda quando outra classe supera a atual por mais que a histerese
(1,5×). A escolha é calculada uma vez sobre toda a base — não depende do
início de um estudo nem da frequência.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import data_io, setores

SETORES_B = setores.SETORES_MACRO
BUCKETS_C = ["Crescimento", "Dividendos"]

HISTERESE_LIQUIDEZ_PADRAO = 1.5
JANELA_LIQUIDEZ_MESES = 12
COLUNA_NEFIN = "UNIV__NEFIN_ANO_MEDICAO"  # ano t−1 da medição que pôs o ticker no universo do ano t (nº191)

_COLUNAS_BASE = [
    "CAD__ID_EMPRESA",
    "COT__SITUACAO_PRECO",
    "COT__" + data_io.PRECO_BRUTO,
    "COT__" + data_io.PRECO_EX_DIVIDENDO,
    "COT__" + data_io.PRECO_AJUSTADO,
]


@dataclass
class Universo:
    """
    `painel`: 1 linha por (MES, TICKER) elegível, com `ID_EMPRESA`,
    `VOLUME_12M`, `ESCOLHIDO` (a classe da empresa no mês — regra de 1 ticker
    por empresa), `SETOR_MACRO`, `ORIGEM_SETOR`, `SETOR_ECONOMATICA` e
    `SETOR_NAICS` (este só informativo).
    """

    meses: list[str]
    painel: pd.DataFrame
    histerese: float = HISTERESE_LIQUIDEZ_PADRAO
    auditoria: dict = field(default_factory=dict)

    def tickers(self, apenas_escolhidos: bool = True) -> list[str]:
        p = self.painel[self.painel["ESCOLHIDO"]] if apenas_escolhidos else self.painel
        return sorted(p["TICKER"].unique())

    def por_mes(self, apenas_escolhidos: bool = True) -> dict[str, pd.DataFrame]:
        p = self.painel[self.painel["ESCOLHIDO"]] if apenas_escolhidos else self.painel
        return {mes: g.set_index("TICKER") for mes, g in p.groupby("MES", sort=True)}


def volume_12m(cotacoes: pd.DataFrame, janela: int = JANELA_LIQUIDEZ_MESES) -> pd.DataFrame:
    """
    Soma do volume financeiro dos `janela` meses que terminam em cada mês
    (inclusive), por ticker, sobre a grade mensal completa (mês sem negócio
    conta 0). Só usa meses até o próprio mês — nunca volume futuro.
    """
    c = cotacoes[["TICKER", "MES", data_io.VOLUME_FINANCEIRO]].copy()
    meses = pd.period_range(c["MES"].min(), c["MES"].max(), freq="M").astype(str)
    piv = c.pivot_table(index="MES", columns="TICKER", values=data_io.VOLUME_FINANCEIRO, aggfunc="sum")
    piv = piv.reindex(meses).fillna(0.0)
    soma = piv.rolling(janela, min_periods=1).sum()
    longo = soma.stack().rename("VOLUME_12M").reset_index()
    longo.columns = ["MES", "TICKER", "VOLUME_12M"]
    return longo


def escolher_classe_por_empresa(elegiveis: pd.DataFrame, histerese: float = HISTERESE_LIQUIDEZ_PADRAO) -> pd.Series:
    """
    `elegiveis`: `MES`, `TICKER`, `ID_EMPRESA`, `VOLUME_12M`. Devolve uma
    Series booleana alinhada (`True` = a classe escolhida da empresa no mês).
    Empresa com 1 só ticker elegível no mês: escolhido direto.
    """
    df = elegiveis[["MES", "TICKER", "ID_EMPRESA", "VOLUME_12M"]].copy()
    df["_POS"] = np.arange(len(df))
    tamanho = df.groupby(["ID_EMPRESA", "MES"])["TICKER"].transform("size")
    escolhido = np.zeros(len(df), dtype=bool)
    escolhido[df.loc[tamanho == 1, "_POS"].to_numpy()] = True

    multi = df[tamanho > 1].sort_values(["ID_EMPRESA", "MES", "TICKER"])
    for _, grupo_empresa in multi.groupby("ID_EMPRESA", sort=False):
        atual = None
        for _, g in grupo_empresa.groupby("MES", sort=True):
            vols = dict(zip(g["TICKER"], g["VOLUME_12M"].fillna(0.0)))
            # maior volume; empate -> ticker em ordem alfabética
            melhor = min(vols, key=lambda t: (-vols[t], t))
            if atual in vols and vols[melhor] <= histerese * vols[atual]:
                escolha = atual
            else:
                escolha = melhor
            pos = g.loc[g["TICKER"] == escolha, "_POS"].to_numpy()
            escolhido[pos] = True
            atual = escolha
    return pd.Series(escolhido, index=elegiveis.index, name="ESCOLHIDO")


def construir_universo(
    inicio: str,
    fim: str = data_io.MES_FIM_JANELA,
    histerese: float = HISTERESE_LIQUIDEZ_PADRAO,
) -> Universo:
    """Universo elegível de `inicio` a `fim` ("AAAA-MM"), com a escolha de classe e o setor macro."""
    if COLUNA_NEFIN not in data_io.colunas_base_final():
        raise RuntimeError(
            "a base final não tem a elegibilidade do NEFIN (decisão nº191): é anterior ao universo investível novo. "
            "Rode a Etapa D de _construir_universo_investivel_cotahist.ipynb e depois _consolidar_dados.ipynb.")
    base = data_io.load_base_final(_COLUNAS_BASE, fim=fim)
    com_preco = base["COT__SITUACAO_PRECO"].eq("com_preco")
    tres_series = (
        base["COT__" + data_io.PRECO_BRUTO].gt(0)
        & base["COT__" + data_io.PRECO_EX_DIVIDENDO].gt(0)
        & base["COT__" + data_io.PRECO_AJUSTADO].gt(0)
    )
    eleg = base[com_preco & tres_series].rename(columns={"TICKER_ECONOMATICA": "TICKER", "CAD__ID_EMPRESA": "ID_EMPRESA"})
    eleg = eleg[["MES", "TICKER", "ID_EMPRESA"]].copy()
    if eleg["ID_EMPRESA"].isna().any():
        raise RuntimeError("linha elegível sem CAD__ID_EMPRESA -- a regra de 1 ticker por empresa não tem como ser aplicada")

    vol = volume_12m(data_io.load_cotacoes([data_io.VOLUME_FINANCEIRO]))
    eleg = eleg.merge(vol, on=["MES", "TICKER"], how="left")
    eleg["VOLUME_12M"] = eleg["VOLUME_12M"].fillna(0.0)
    eleg["ESCOLHIDO"] = escolher_classe_por_empresa(eleg, histerese).to_numpy()

    tab_setor = setores.tabela_setores(data_io.load_cadastrais())
    eleg = eleg.merge(tab_setor, on="TICKER", how="left")
    eleg["SETOR_MACRO"] = eleg["SETOR_MACRO"].fillna(setores.NAO_CLASSIFICADO)
    eleg["ORIGEM_SETOR"] = eleg["ORIGEM_SETOR"].fillna("nao_classificado")

    eleg = eleg[(eleg["MES"] >= inicio) & (eleg["MES"] <= fim)].sort_values(["MES", "TICKER"]).reset_index(drop=True)
    meses = list(pd.period_range(inicio, fim, freq="M").astype(str))
    auditoria = {
        "linhas_base_no_periodo": int(((base["MES"] >= inicio) & (base["MES"] <= fim)).sum()),
        "linhas_elegiveis": int(len(eleg)),
        "linhas_escolhidas": int(eleg["ESCOLHIDO"].sum()),
        "empresas_mes": int(eleg.groupby(["MES", "ID_EMPRESA"]).ngroups),
    }
    return Universo(meses=meses, painel=eleg, histerese=histerese, auditoria=auditoria)


def mascara_universo(universo: Universo, tickers: list[str], meses: list[str], apenas_escolhidos: bool = True, filtro=None) -> np.ndarray:
    """
    Máscara [T, K] alinhada a (`meses`, `tickers`). `filtro`: função opcional
    painel -> Series booleana (ex.: setor de B, bucket de C), aplicada às
    linhas do universo antes de montar a máscara.
    """
    p = universo.painel
    if apenas_escolhidos:
        p = p[p["ESCOLHIDO"]]
    if filtro is not None:
        p = p[filtro(p).to_numpy()]
    pos_mes = {m: i for i, m in enumerate(meses)}
    pos_tk = {t: i for i, t in enumerate(tickers)}
    mascara = np.zeros((len(meses), len(tickers)), dtype=bool)
    i = p["MES"].map(pos_mes)
    j = p["TICKER"].map(pos_tk)
    ok = i.notna() & j.notna()
    mascara[i[ok].astype(int).to_numpy(), j[ok].astype(int).to_numpy()] = True
    return mascara


def classificar_crescimento_dividendos(dividend_yield: pd.Series) -> pd.Series:
    """
    Estudo C (regra da decisão nº37, insumo novo): `dividend_yield` de 12
    meses das empresas elegíveis de **um mês**. Mediana entre as pagadoras
    (DY > 0); 'Dividendos' = DY conhecido, > 0 e >= mediana; 'Crescimento' =
    DY conhecido e (= 0 ou < mediana); DY ausente = não classificável (`NaN`).
    """
    dy = dividend_yield
    conhecido = dy.notna()
    pagadores = dy[conhecido & (dy > 0)]
    mediana = pagadores.median() if len(pagadores) > 0 else 0.0
    bucket = pd.Series(pd.NA, index=dy.index, dtype="object")
    bucket[conhecido] = "Crescimento"
    bucket[conhecido & (dy > 0) & (dy >= mediana)] = "Dividendos"
    return bucket
