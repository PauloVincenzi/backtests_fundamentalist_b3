"""
Definição do universo elegível em cada período, e as classificações usadas
pelos estudos B (setor) e C (crescimento vs. dividendos).

Regra central (decisão nº 6 do DECISOES.md): o universo elegível em cada
período é calculado usando *apenas* os dados daquele período -- nunca uma
lista de setores/tickers "atual" aplicada retroativamente. Por isso toda
função aqui recebe `periodo` explicitamente e filtra o painel completo por
ele, em vez de operar sobre uma lista de tickers fixa.
"""
from __future__ import annotations

import pandas as pd

from . import data_io

# Os 10 setores macro usados no estudo B. "Não Classificado" (holdings sem
# setor principal definido) fica fora de propósito -- ver DECISOES.md.
SETORES_B = [
    "Bens Industriais",
    "Comunicações",
    "Consumo Cíclico",
    "Consumo não Cíclico",
    "Financeiro",
    "Materiais Básicos",
    "Petróleo, Gás e Biocombustíveis",
    "Saúde",
    "Tecnologia da Informação",
    "Utilidade Pública",
]

BUCKETS_C = ["Crescimento", "Dividendos"]


def universo_elegivel(painel: pd.DataFrame, periodo: str) -> pd.DataFrame:
    """
    Filtra o painel para o período dado e para as empresas elegíveis, com
    DUAS condições que precisam ser satisfeitas ao mesmo tempo:

      1. **Negociabilidade** -- o `codigo_cvm` precisa corresponder a um
         ticker que estava de fato sendo negociado (com liquidez mínima já
         filtrada) naquele trimestre, segundo
         `data_io.load_universo_investivel_por_codigo_cvm` (o "universo
         investível" construído no repositório de dados, pipeline
         `08_investable_universe_of_stocks`). Isso é diferente de "ter
         preço" no painel -- uma ação pode ter um preço registrado mas não
         satisfazer o filtro de liquidez mínima daquele pipeline.
      2. **Dado utilizável** -- além de negociável, a linha do painel
         precisa ter `PRECO_FECHAMENTO` não nulo (para o motor conseguir
         precificar a compra) e não estar marcada como suspeita
         (`VALOR_MERCADO_SUSPEITO`, `MULTIPLO_BAIXA_CONFIANCA`).

    Retorna um DataFrame indexado por codigo_cvm_norm, com as colunas
    originais do painel preservadas (para uso por selection/portfolio).
    """
    df = painel[painel["periodo"] == periodo].copy()
    df = df[df["PRECO_FECHAMENTO"].notna()]
    for flag in ("VALOR_MERCADO_SUSPEITO", "MULTIPLO_BAIXA_CONFIANCA"):
        if flag in df.columns:
            df = df[~df[flag].fillna(False)]

    investivel = data_io.load_universo_investivel_por_codigo_cvm().get(periodo, frozenset())
    df = df[df["codigo_cvm_norm"].isin(investivel)]

    return df.set_index("codigo_cvm_norm")


def anexar_setor_macro(universo: pd.DataFrame) -> pd.DataFrame:
    """Adiciona a coluna 'setor_macro' via merge com o mapeamento (10 setores)."""
    mapa = data_io.build_codigo_cvm_to_setor_macro()
    universo = universo.copy()
    universo["setor_macro"] = universo.index.map(mapa)
    universo["setor_macro"] = universo["setor_macro"].fillna("Não Classificado")
    return universo


def universo_elegivel_por_setor(painel: pd.DataFrame, periodo: str, setor_macro: str) -> pd.DataFrame:
    """Estudo B: universo elegível do período, restrito a um único setor macro."""
    universo = anexar_setor_macro(universo_elegivel(painel, periodo))
    return universo[universo["setor_macro"] == setor_macro]


def universo_investivel_por_setor(periodo: str, setor_macro: str) -> frozenset:
    """
    Universo investível "bruto" de um setor: negociado com liquidez mínima
    naquele trimestre (`data_io.load_universo_investivel_por_codigo_cvm`),
    restrito ao setor -- **sem** exigir dado fundamentalista utilizável (ao
    contrário de `universo_elegivel_por_setor`, que exige as duas coisas).

    Existe só para a interface interativa (`interface_export.
    exportar_dados_interface`, parâmetro `mascara_disponivel`): o painel de
    tickers de uma aba setorial precisa saber "o que é negociado neste
    setor mas sem dado utilizável" (estado 1) sem também trazer os
    tickers negociados em TODOS os outros setores -- que é o que
    aconteceria usando o universo investível de mercado inteiro (o
    comportamento correto só para um estudo de 1 aba, como A). Ver
    DECISOES.md, decisão nº36.
    """
    investivel = data_io.load_universo_investivel_por_codigo_cvm().get(periodo, frozenset())
    mapa_setor = data_io.build_codigo_cvm_to_setor_macro()
    return frozenset(c for c in investivel if mapa_setor.get(c) == setor_macro)


def classificar_crescimento_dividendos(universo: pd.DataFrame) -> pd.Series:
    """
    Estudo C: classifica cada empresa do universo elegível em 'Dividendos'
    ou 'Crescimento', usando o DIVIDEND_YIELD (TTM) do próprio período.

    Regra (ver DECISOES.md):
      - mediana do DIVIDEND_YIELD entre as empresas do universo elegível
        do período que pagaram dividendo (DIVIDEND_YIELD > 0);
      - 'Dividendos': DIVIDEND_YIELD > 0 e >= mediana;
      - 'Crescimento': todo o resto (inclui yield zero, nulo ou < mediana).

    É uma proxy simples e ponto-no-tempo-segura (usa só dado do próprio
    período), não uma classificação fundamentalista rigorosa de estilo.
    """
    dy = universo["DIVIDEND_YIELD"].fillna(0)
    pagadores = dy[dy > 0]
    mediana = pagadores.median() if len(pagadores) > 0 else 0.0
    bucket = pd.Series("Crescimento", index=universo.index)
    bucket[(dy > 0) & (dy >= mediana)] = "Dividendos"
    return bucket


def universo_elegivel_por_bucket(painel: pd.DataFrame, periodo: str, bucket: str) -> pd.DataFrame:
    """Estudo C: universo elegível do período, restrito a 'Crescimento' ou 'Dividendos'."""
    if bucket not in BUCKETS_C:
        raise ValueError(f"bucket deve ser um de {BUCKETS_C}, recebido: {bucket!r}")
    universo = universo_elegivel(painel, periodo)
    classificacao = classificar_crescimento_dividendos(universo)
    return universo[classificacao == bucket]


def construir_universos(painel: pd.DataFrame, periodos: list[str], obter_universo) -> dict[str, pd.DataFrame]:
    """
    Pré-calcula o universo elegível de cada período uma única vez.

    `obter_universo` é uma função (painel, periodo) -> DataFrame, tipicamente
    `universo_elegivel`, ou uma `functools.partial` de
    `universo_elegivel_por_setor` / `universo_elegivel_por_bucket` fixando o
    setor/bucket (ver notebooks de B e C). Calcular isso 1x fora do Monte
    Carlo é o que torna centenas de simulações rápidas -- ver portfolio.py.
    """
    return {periodo: obter_universo(painel, periodo) for periodo in periodos}
