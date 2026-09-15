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

    **Alinhamento point-in-time (decisão nº51)**: antes de filtrar, aplica
    `data_io.alinhar_fundamentos_point_in_time` ao painel recebido -- todo
    consumidor de fundamento a partir daqui (classificação C, spread de
    timing D, métricas de valuation E/F via `valuation.
    universo_elegivel_com_metrica`) já recebe dado ponto-no-tempo correto,
    sem precisar lembrar de fazer isso em cada notebook/script. `portfolio.
    construir_dados_vetorizados`, que precisa do painel bruto (preço/
    dividendo/ações em circulação em tempo real de mercado, não a versão
    defasada por disclosure), continua recebendo o `painel` original --
    esta função nunca é chamada por ele, então não há conflito. Custo:
    recalcula o realinhamento a cada chamada (~0.1-0.15s no painel
    inteiro) -- aceitável porque só roda na construção do universo de cada
    período (uma vez por estudo), nunca dentro do laço de Monte Carlo.
    """
    painel = data_io.alinhar_fundamentos_point_in_time(painel)
    df = painel[painel["periodo"] == periodo].copy()
    df = df[df["PRECO_FECHAMENTO"].notna()]
    for flag in ("VALOR_MERCADO_SUSPEITO", "MULTIPLO_BAIXA_CONFIANCA"):
        if flag in df.columns:
            # `.astype(bool)` explícito (decisão nº51): depois do
            # realinhamento point-in-time (`merge_asof`), uma coluna
            # booleana com linhas sem match vira dtype `object` (bool
            # misturado com NaN) -- `~` num Series `object` de True/False
            # aplica o `~` bit a bit do Python em cada escalar (`~True`
            # == -2, `~False` == -1) em vez de negação lógica, e
            # `df[array_de_-1_e_-2]` é lido como seleção de COLUNAS, não
            # de linhas -- `KeyError` opaco sem este cast.
            df = df[~df[flag].fillna(False).astype(bool)]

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
    Estudo C: classifica cada empresa do universo elegível em 'Dividendos',
    'Crescimento', ou não-classificável (`NaN`), usando o DIVIDEND_YIELD
    (TTM) do próprio período.

    **Reconstrução do DY (decisão nº51)**: desde o alinhamento point-in-time
    (`data_io.alinhar_fundamentos_point_in_time`), a coluna `DIVIDEND_YIELD`
    do painel vem sempre `NaN` (é uma coluna híbrida preço+fundamento,
    invalidada de propósito -- ver a decisão para o racional completo).
    Por isso esta função reconstrói o DY a partir dos componentes já
    ponto-no-tempo corretos, na mesma cascata (mais preciso -> mais geral)
    já usada por `valuation.calcular_dividend_yield`: primeiro
    `DIVIDENDOS_PAGOS_TTM / VALOR_MERCADO`, com fallback para
    `_DIVIDENDOS_PAGOS_TRIMESTRE * 4 / VALOR_MERCADO` só onde o TTM não
    está disponível. Não reimporta `valuation.py` aqui (evitar
    dependência circular -- `universe` é consumido por `valuation`) --
    a fórmula é simples o bastante para duplicar as duas linhas, mas
    qualquer piso/teto de plausibilidade (decisão nº44) fica de fora de
    propósito, porque aqui o uso é só a mediana do próprio período, não a
    seleção individual de um ranking.

    Regra (ver DECISOES.md, decisão nº37 -- substitui a regra original da
    sessão 2, que tratava `DIVIDEND_YIELD` nulo como 'Crescimento' por
    `fillna(0)`):
      - mediana do DIVIDEND_YIELD entre as empresas do universo elegível
        do período que pagaram dividendo (DIVIDEND_YIELD > 0);
      - 'Dividendos': DIVIDEND_YIELD conhecido, > 0 e >= mediana;
      - 'Crescimento': DIVIDEND_YIELD conhecido e (== 0 ou < mediana);
      - **não classificável** (`NaN`): DIVIDEND_YIELD ausente -- excluída
        de AMBOS os buckets naquele trimestre, pela mesma disciplina já
        usada em `universo_elegivel` para dado fundamentalista ausente
        (decisão nº10/nº19: excluir só no(s) trimestre(s) sem dado, nunca
        imputar nem fabricar uma classificação). `DIVIDEND_YIELD` fica
        ausente para uma fração grande do universo elegível na maior
        parte da série (~33-45% classificável entre 2011Q4-2019, ~60-70%
        a partir de 2020, 0% antes de 2011Q4) -- ver decisão nº37 para os
        números completos; tratar essa fração como 'Crescimento' por
        `fillna(0)`, como a versão original desta função fazia, inflaria
        artificialmente esse bucket com empresas de estilo desconhecido,
        não realmente "crescimento".

    É uma proxy simples e ponto-no-tempo-segura (usa só dado do próprio
    período), não uma classificação fundamentalista rigorosa de estilo.
    Retorna uma Series com valores 'Dividendos', 'Crescimento', ou `NaN`.
    """
    dy = universo["DIVIDEND_YIELD"]
    if "DIVIDENDOS_PAGOS_TTM" in universo.columns and "VALOR_MERCADO" in universo.columns:
        dy_ttm = universo["DIVIDENDOS_PAGOS_TTM"] / universo["VALOR_MERCADO"]
        dy = dy.combine_first(dy_ttm)
    if "_DIVIDENDOS_PAGOS_TRIMESTRE" in universo.columns and "VALOR_MERCADO" in universo.columns:
        dy_trimestral = (universo["_DIVIDENDOS_PAGOS_TRIMESTRE"] * 4) / universo["VALOR_MERCADO"]
        dy = dy.combine_first(dy_trimestral)
    conhecido = dy.notna()
    pagadores = dy[conhecido & (dy > 0)]
    mediana = pagadores.median() if len(pagadores) > 0 else 0.0
    bucket = pd.Series(pd.NA, index=universo.index, dtype="object")
    bucket[conhecido] = "Crescimento"
    bucket[conhecido & (dy > 0) & (dy >= mediana)] = "Dividendos"
    return bucket


def universo_elegivel_por_bucket(painel: pd.DataFrame, periodo: str, bucket: str) -> pd.DataFrame:
    """Estudo C: universo elegível do período, restrito a 'Crescimento' ou 'Dividendos'.

    Empresas com `DIVIDEND_YIELD` ausente naquele trimestre (não
    classificáveis -- ver `classificar_crescimento_dividendos`) ficam de
    fora de ambos os buckets, não só de um -- a comparação `== bucket`
    já exclui `NaN` naturalmente, sem precisar de filtro explícito.
    """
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
