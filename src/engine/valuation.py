"""
Estudo E: oito das dez métricas de valuation pedidas pelo usuário, cada
uma com sua própria cascata de variantes hierárquicas (mais específica ->
mais geral, na ordem em que a fórmula mais precisa é tentada primeiro e
as seguintes só entram quando a anterior dá `NaN`) e a orientação de
ranking já embutida (`orientar_para_ranking`: sinal ajustado para que
"maior valor orientado = melhor" sempre, independente da métrica).

Ver DECISOES.md, decisão nº42, para o racional completo de cada fórmula,
cada escolha de variante e cada exclusão (denominador não interpretável)
-- este módulo só implementa o que já foi decidido lá.

As outras duas métricas do pedido original (DCF e NAV) **não têm função
de cálculo aqui, de propósito** -- ver decisão nº42 para exatamente que
dado externo falta para cada uma. O Estudo E as trata como abas
"pendentes" na interface (`E_build_interface.py`), nunca como um cálculo
aproximado publicado como se fosse a métrica real.

Mecanismo de cascata: cada `calcular_*` devolve um DataFrame (index =
["periodo", "codigo_cvm_norm"]) com uma coluna por variante (`v1`, `v2`,
...) mais a coluna final `valor` = `v1.combine_first(v2).combine_first(...)`
-- nenhuma variante "atropela" outra: uma linha só usa `v2` quando `v1`
é `NaN` *para aquela linha específica* (ticker x período), nunca porque
`v1` falhou para o resto do painel. Uma coluna `metodo` (string) registra
qual variante venceu em cada linha, para auditoria -- mesmo padrão que
`P_L_NUMERADOR` já usa na origem do painel.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data_io, timing

# Métricas computáveis agora com os dados do painel -- ordem = ordem das
# abas na interface do Estudo E.
METRICAS_COMPUTAVEIS = [
    "P_L",
    "EV_EBITDA",
    "P_VPA",
    "DIVIDEND_YIELD",
    "EV_RECEITA",
    "FCF_YIELD",
    "PEG",
    "LUCRO_RESIDUAL",
]

METADADOS_METRICA = {
    "P_L": {"rotulo": "P/L", "direcao": "menor"},
    "EV_EBITDA": {"rotulo": "EV/EBITDA", "direcao": "menor"},
    "P_VPA": {"rotulo": "P/VPA", "direcao": "menor"},
    "DIVIDEND_YIELD": {"rotulo": "Dividend Yield", "direcao": "maior"},
    "EV_RECEITA": {"rotulo": "EV/Receita", "direcao": "menor"},
    "FCF_YIELD": {"rotulo": "FCF Yield", "direcao": "maior"},
    "PEG": {"rotulo": "PEG", "direcao": "menor"},
    "LUCRO_RESIDUAL": {"rotulo": "Lucro Residual", "direcao": "maior"},
}

# Métricas pedidas que ficam de fora nesta versão -- ver decisão nº42.
METRICAS_PENDENTES = {
    "DCF": "Falta taxa de desconto (WACC) específica por empresa (custo de "
    "dívida real e estrutura de capital -- só temos o saldo de "
    "EMPRESTIMOS_FINANCIAMENTOS, não a taxa) e uma estimativa explícita "
    "de crescimento futuro (consenso de analistas ou plano de negócio); "
    "extrapolar o crescimento histórico para uma perpetuidade sem esses "
    "dois insumos é matematicamente instável (r-g perto de zero ou "
    "negativo explode o valor) e produziria um ranking sem sentido.",
    "NAV": "Falta valor justo/de mercado dos ativos (avaliação de imóveis "
    "para construtoras e shoppings, valor justo de participações não "
    "consolidadas, concessões a valor de mercado). A única aproximação "
    "disponível no painel é o patrimônio líquido contábil, que é "
    "essencialmente o mesmo dado já usado no P/VPA -- rodar um backtest "
    "de 'NAV' com essa aproximação testaria de novo o P/VPA com um nome "
    "diferente, não o conceito de NAV de fato.",
}


def _pivot(painel: pd.DataFrame, coluna: str, periodos: list[str]) -> pd.DataFrame:
    return (
        painel.pivot_table(index="periodo", columns="codigo_cvm_norm", values=coluna, aggfunc="last")
        .reindex(index=periodos)
    )


def _empilhar(piv: pd.DataFrame, nome: str) -> pd.Series:
    # pandas >= 2.1: stack() já não descarta NaN por padrão (comportamento
    # antigo exigia dropna=False explícito; a versão instalada removeu o
    # parâmetro porque o novo default é justamente nunca descartar).
    try:
        s = piv.stack(dropna=False)
    except (TypeError, ValueError):
        s = piv.stack()
    s.index.names = ["periodo", "codigo_cvm_norm"]
    s.name = nome
    return s


# Colunas do painel que são função de ACOES_CIRCULACAO (diretamente, via
# VALOR_MERCADO = preço x ações em circulação, ou indiretamente, via EV =
# VALOR_MERCADO + dívida - caixa) -- ver decisão nº44. Todas ficam `NaN`
# num (ticker, período) sinalizado por `identificar_acoes_circulacao_implausivel`.
_COLUNAS_EXPOSTAS_A_ACOES_CIRCULACAO = [
    "VALOR_MERCADO",
    "EV",
    "P_L",
    "P_L_TRIMESTRAL",
    "EV_EBITDA",
    "P_VPA",
    "DIVIDEND_YIELD",
]


def identificar_acoes_circulacao_implausivel(
    painel: pd.DataFrame, janela: int = 9, limiar_alta: float = 4.0, limiar_baixa: float = 0.25
) -> pd.DataFrame:
    """
    Sinaliza (ticker, período) onde `ACOES_CIRCULACAO` é implausível --
    achado real desta sessão (decisão nº44), descoberto ao investigar por
    que o Estudo E produzia uma rentabilidade acumulada (índice de quota)
    muito maior que CDI/Ibovespa para P/L, mas um valor final em R$ menor
    -- rastreado a uma única posição (BRPR3/19925) cujo `P_L` ficou
    artificialmente perto de zero (parecendo "a ação mais barata do
    mercado") por vários trimestres seguidos entre 2012 e 2021, fazendo-a
    ser comprada repetidamente no top-10 de P/L; a posição acumulada
    então sofreu uma marcação implausível em 2023 antes de sumir do
    painel (deslistagem real da BRPR3, adquirida via OPA de fechamento de
    capital em 2023 -- confirmado por fonte externa, não é o dado que
    inventa a deslistagem em si, só a magnitude da marcação anterior a
    ela).

    Dois sinais são combinados (nenhum sozinho seria suficiente -- ver
    decisão nº44 para o detalhamento de por que cada um, isolado, deixa
    passar casos reais):

    1. **`VALOR_MERCADO_SUSPEITO`**, quando presente no painel -- a
       própria origem (`brazilian_financial_database`) já marca alguns
       casos (ex.: o padrão recorrente de pico no 4º trimestre de cada
       ano, 2010-2019, ~1000x o valor típico do próprio ticker). Sinal
       autoritativo, usado como está -- este repositório não tenta
       reproduzir a lógica da origem, só reaproveita o resultado.
    2. **Desvio robusto de `ACOES_CIRCULACAO` em relação à mediana móvel
       centrada do próprio ticker** (janela de `janela` trimestres,
       `min_periods=3`, mediana -- não média, para não ser puxada pelo
       próprio outlier): sinaliza quando o valor do trimestre é mais de
       `limiar_alta`x ou menos de `limiar_baixa`x essa mediana local.
       Mediana + janela centrada (em vez de comparar só com o trimestre
       anterior) foi necessário porque a checagem original (comparar só
       com vizinhos imediatos, exigindo reversão no trimestre seguinte)
       não pegava excursões de 2+ trimestres seguidos nem o último
       trimestre da vida de um ticker (sem "próximo" para confirmar
       reversão) -- exatamente o caso da BRPR3 em 2023: `VALOR_MERCADO_
       SUSPEITO` não cobre esse período (o desvio, ~40x, fica abaixo do
       limiar calibrado pela origem para o padrão antigo de ~1000x), e
       uma janela de 1 trimestre também não pegaria a queda de 2
       trimestres seguidos (2023Q1-Q2) que precede a volta ao normal em
       2023Q3.

    Verificado manualmente (não só por contagem): amostragem aleatória de
    dezenas de casos sinalizados, em tickers e períodos diferentes,
    sempre mostrando o mesmo padrão -- um valor completamente destoante
    da vizinhança temporal do próprio ticker (às vezes até negativo, o
    que não tem leitura econômica nenhuma), nunca uma mudança de nível
    permanente e plausível (que uma janela centrada de mediana tende a
    não sinalizar, salvo nos poucos trimestres mais próximos da própria
    transição). Não tenta corrigir `ACOES_CIRCULACAO` nem adivinhar o
    valor certo -- mesma filosofia defensiva de `portfolio.
    sanear_dividendo_por_acao` (decisão nº29): neutraliza o efeito nas
    métricas que dependem dele, não conserta o dado (responsabilidade do
    repositório de origem).

    Devolve um DataFrame de 3 colunas (`periodo`, `codigo_cvm_norm`,
    `acoes_circulacao_implausivel`) pronto para merge.
    """
    piv = painel.pivot_table(index="periodo", columns="codigo_cvm_norm", values="ACOES_CIRCULACAO", aggfunc="last")
    piv = piv.sort_index()
    tipico = piv.rolling(window=janela, center=True, min_periods=3).median()
    razao = piv / tipico
    desvio_robusto = (razao > limiar_alta) | (razao < limiar_baixa)

    flag = desvio_robusto.copy()
    if "VALOR_MERCADO_SUSPEITO" in painel.columns:
        suspeito = painel.pivot_table(
            index="periodo", columns="codigo_cvm_norm", values="VALOR_MERCADO_SUSPEITO", aggfunc="last"
        ).reindex(index=piv.index, columns=piv.columns)
        flag = flag | (suspeito == True)  # noqa: E712 (comparação explícita: NaN vira False, não True)

    saida = _empilhar(flag, "acoes_circulacao_implausivel").reset_index()
    saida["acoes_circulacao_implausivel"] = saida["acoes_circulacao_implausivel"].fillna(False)
    return saida


def preparar_derivadas(painel: pd.DataFrame, periodos: list[str]) -> pd.DataFrame:
    """
    Calcula, 1x por estudo (como `portfolio.construir_dados_vetorizados`),
    todas as colunas que o painel de origem não fornece prontas e que as
    8 métricas precisam:

      - `RECEITA_LIQUIDA_TTM_CALC` -- soma móvel de 4 trimestres de
        `RECEITA_LIQUIDA`, por ticker, sobre o grid completo de
        `periodos` (nunca soma trimestres não consecutivos por causa de
        um gap na série do ticker -- por isso o pivot é reindexado ao
        grid inteiro *antes* do `.rolling()`, e não um `groupby().apply()`
        posicional que ignoraria buracos).
      - `FCFF_TRIMESTRE` = `CAIXA_ATIV_OPERACIONAIS - CAPEX`, e
        `FCFF_TTM` = soma móvel de 4 trimestres do primeiro.
      - `EV_FINAL` = `EV` (coluna do painel) com fallback para
        `VALOR_MERCADO + EMPRESTIMOS_FINANCIAMENTOS - CAIXA_EQUIVALENTES`
        só quando `EV` está ausente **e** os dois componentes do
        fallback estão presentes (nenhum `fillna(0)` -- dívida ou caixa
        desconhecidos não são tratados como zero, ver decisão nº42).
      - `NAV_CONTROLADORES` = `PATRIMONIO_LIQUIDO -
        PARTICIPACAO_NAO_CONTROLADORES_PL` (mesma regra de não
        fabricar: se a participação de não controladores for `NaN`,
        o resultado é `NaN`, não `PATRIMONIO_LIQUIDO` puro).
      - `*_T_MENOS_4` -- o mesmo valor do próprio ticker, 4 trimestres
        atrás (usado só para calcular crescimento de lucro do PEG;
        ponto-no-tempo seguro porque em qualquer período `t` só usa dado
        de `t` e `t-4`, nunca de `t' > t`).

    **Alinhamento point-in-time (decisão nº51)**: primeira coisa que esta
    função faz é `data_io.alinhar_fundamentos_point_in_time(painel)` --
    todo insumo usado pelas 8 métricas (LUCRO_LIQUIDO_*_TTM,
    PATRIMONIO_LIQUIDO, RECEITA_LIQUIDA, CAIXA_ATIV_OPERACIONAIS, CAPEX,
    VALOR_MERCADO/EV reconstruídos, etc.) passa a refletir o que estava
    realmente publicado na data de decisão, não o trimestre de referência
    contábil em si. `PRECO_FECHAMENTO` (usado por `universe.
    universo_elegivel` para negociabilidade) não é afetado -- ver a
    decisão para o racional completo e por que isto NÃO precisa de
    nenhuma mudança nos scripts/notebooks de C/D/E/F (o realinhamento
    acontece dentro do motor, não na camada de orquestração de cada
    estudo).
    """
    painel = data_io.alinhar_fundamentos_point_in_time(painel)
    receita_ttm = _pivot(painel, "RECEITA_LIQUIDA", periodos).rolling(4, min_periods=4).sum()
    fcff_tri = _pivot(painel, "CAIXA_ATIV_OPERACIONAIS", periodos) - _pivot(painel, "CAPEX", periodos)
    fcff_ttm = fcff_tri.rolling(4, min_periods=4).sum()
    llc_ttm = _pivot(painel, "LUCRO_LIQUIDO_CONTROLADORES_TTM", periodos)
    ll_ttm = _pivot(painel, "LUCRO_LIQUIDO_TTM", periodos)

    extras = pd.concat(
        [
            _empilhar(receita_ttm, "RECEITA_LIQUIDA_TTM_CALC"),
            _empilhar(fcff_tri, "FCFF_TRIMESTRE"),
            _empilhar(fcff_ttm, "FCFF_TTM"),
            _empilhar(llc_ttm.shift(4), "LUCRO_LIQUIDO_CONTROLADORES_TTM_T_MENOS_4"),
            _empilhar(ll_ttm.shift(4), "LUCRO_LIQUIDO_TTM_T_MENOS_4"),
        ],
        axis=1,
    ).reset_index()

    df = painel.merge(extras, on=["periodo", "codigo_cvm_norm"], how="left")

    # Decisão nº44: neutraliza VALOR_MERCADO (e tudo que deriva dele --
    # EV, P_L, EV_EBITDA, P_VPA, DIVIDEND_YIELD, P_L_TRIMESTRAL) nos
    # (ticker, período) onde ACOES_CIRCULACAO é implausível -- ANTES de
    # EV_FINAL ser reconstruído, para que o fallback também herde o NaN
    # em vez de recalcular um EV igualmente contaminado.
    implausivel = identificar_acoes_circulacao_implausivel(painel)
    df = df.merge(implausivel, on=["periodo", "codigo_cvm_norm"], how="left")
    df["acoes_circulacao_implausivel"] = df["acoes_circulacao_implausivel"].fillna(False)
    mascara = df["acoes_circulacao_implausivel"]
    for coluna in _COLUNAS_EXPOSTAS_A_ACOES_CIRCULACAO:
        if coluna in df.columns:
            df.loc[mascara, coluna] = np.nan

    reconstruido = df["VALOR_MERCADO"] + df["EMPRESTIMOS_FINANCIAMENTOS"] - df["CAIXA_EQUIVALENTES"]
    df["EV_FINAL"] = df["EV"].combine_first(reconstruido)
    df["NAV_CONTROLADORES"] = df["PATRIMONIO_LIQUIDO"] - df["PARTICIPACAO_NAO_CONTROLADORES_PL"]
    return df


def _cascata(df: pd.DataFrame, variantes: dict[str, pd.Series]) -> pd.DataFrame:
    """
    `variantes`: dict ordenado {"v1": serie, "v2": serie, ...} -- v1 tem
    prioridade, v2 só entra onde v1 é NaN, etc. Devolve um DataFrame com
    as colunas de cada variante, `valor` (o resultado combinado) e
    `metodo` (nome da variante que venceu em cada linha).

    **Achado real desta sessão (decisão nº44)**: um denominador quase
    zero (ex.: `P_L_TRIMESTRAL` do painel, lucro do trimestre isolado
    perto de zero) produz `inf`/`-inf`, não `NaN` -- e `inf` passa
    ileso por qualquer filtro `.where(serie > piso)` escrito antes desta
    função, porque `inf > qualquer_piso_finito` é `True`. Por isso
    `_cascata` neutraliza `inf`/`-inf` para `NaN` em toda variante,
    incondicionalmente, antes de combinar -- nenhuma métrica das oito
    tem leitura econômica válida em infinito, então esta limpeza é
    genérica (vale para as dez, não só para P/L, onde foi encontrada).
    """
    saida = pd.DataFrame(index=df.index)
    valor = None
    metodo = pd.Series(pd.NA, index=df.index, dtype="object")
    for nome, serie in variantes.items():
        serie = serie.replace([np.inf, -np.inf], np.nan)
        saida[nome] = serie
        if valor is None:
            valor = serie.copy()
            metodo[serie.notna()] = nome
        else:
            usa_esta = valor.isna() & serie.notna()
            metodo[usa_esta] = nome
            valor = valor.combine_first(serie)
    saida["valor"] = valor
    saida["metodo"] = metodo
    return saida


# Pisos absolutos de plausibilidade -- decisão nº44. Calibrados olhando a
# distribuição real de P_L/P_VPA>0 do painel inteiro: em ambos os casos
# existe uma lacuna quase vazia entre um aglomerado perto de zero (~0,1%
# a ~7-9% das linhas positivas) e onde a distribuição "de verdade" começa
# -- não é um corte arbitrário, é o vale entre dois aglomerados visíveis
# nos percentis. Ver decisão nº44 para os números exatos e o motivo de
# cada piso (por que 1,0 para P/L e 0,1 para P/VPA, não outro valor).
_PISO_P_L = 1.0
_PISO_P_VPA = 0.1
# Tetos (não pisos): Dividend Yield e FCF Yield são "maior é melhor" --
# nesses dois, o mesmo VALOR_MERCADO entendido pequeno demais infla o
# yield para cima, não para baixo, então a defesa é um teto, não um piso.
# Calibrados do mesmo jeito (vale/quebra na distribuição real, ver
# decisão nº44): Dividend Yield salta de ~0,35 (96º percentil) para 2,2
# (97º) -- teto em 1,0 (100% ao ano, já folgado para qualquer pagadora
# real). FCF Yield tem cauda mais gorda legitimamente (FCF é mais
# volátil que dividendo), mas ainda salta de ~3,0 (94º) para 7,6 (95º) e
# depois para dezenas/centenas/**631.800** (valores sem leitura
# econômica possível) -- teto em 5,0 (500% ao ano).
_TETO_DIVIDEND_YIELD = 1.0
_TETO_FCF_YIELD = 5.0

# Teto do crescimento de lucro (`g`) usado pelo PEG -- decisão nº46,
# categoricamente diferente dos pisos/tetos acima. Os de cima existem
# porque a distribuição real tem um VALE VAZIO entre um aglomerado de
# dado quebrado e a distribuição de verdade (ex.: P/L salta de ~0,08
# para ~3,4 -- nada de real existe no meio). O `g` do PEG **não tem esse
# vale**: verificado -- a distribuição de `g` positivo é uma cauda longa
# contínua, sem quebra (do 90º ao 99º percentil, sobe suavemente de 3,8
# para 80, sem salto abrupto em nenhum ponto). Isso significa que aqui
# não existem "duas populações" (dado bom vs. dado quebrado) para
# separar objetivamente -- é a própria fórmula de crescimento ano-contra-
# ano (`TTM(t)/TTM(t-4) - 1`) que fica estruturalmente instável quando a
# base de comparação (`t-4`) é pequena, mesmo sendo um número real e
# correto (não um erro de `ACOES_CIRCULACAO` nem de nenhuma outra
# coluna) -- é a leitura econômica de "crescimento" que deixa de fazer
# sentido nesses casos, não o dado em si (ver Damodaran, "PEG Ratios",
# Proposition 3: PEG fica sistematicamente distorcido nos extremos de
# crescimento). Medido nos dados reais: 41% das posições realmente
# compradas pelo Estudo E sob o critério PEG (top-10, todos os 56
# trimestres) tinham `g` acima de 500% -- não é um caso raro de canto,
# é quase metade do que a métrica compra.
#
# **Este teto é uma escolha de design (julgamento sobre o que ainda é
# economicamente crível como "crescimento"), não uma calibração baseada
# em vale vazio como as outras** -- registrado assim, sem disfarçar como
# o mesmo tipo de decisão. Valor escolhido por consistência com o teto
# já adotado para FCF Yield (mesma ordem de grandeza, "500% ao ano" como
# limite externo de qualquer taxa antes de virar sem leitura econômica
# plausível para uma empresa real, mesmo em recuperação forte).
_TETO_G_PEG = 5.0


def calcular_p_l(df: pd.DataFrame) -> pd.DataFrame:
    """
    P/L -- menor é melhor. P/L <= 0 (empresa com prejuízo, lucro TTM
    negativo ou nulo) é excluído em toda variante: o múltiplo não tem
    leitura de "barato/caro" válida quando o denominador é negativo
    (mesma regra já usada em `timing.earnings_yield_mediano`).

    **Piso absoluto de plausibilidade (decisão nº44)**: além de excluir
    P/L <= 0, também exclui 0 < P/L < `_PISO_P_L`. Achado real desta
    sessão: ~5,7% das linhas com P/L > 0 do painel inteiro (64 tickers
    distintos, alguns cronicamente por dezenas de trimestres seguidos)
    têm P/L entre 0,0001 e ~0,08 -- e a distribuição real de P/L positivo
    só recomeça a fazer sentido econômico a partir de ~3,4 (10º
    percentil): o intervalo entre ~0,08 e ~3,4 está praticamente vazio.
    Nenhuma empresa real, líquida, negociada em bolsa, sustenta um P/L
    "quase de graça" (menos de 1x o lucro anual) por trimestres seguidos
    -- isso é sempre `VALOR_MERCADO` errado (ver `identificar_
    acoes_circulacao_implausivel`), não uma pechincha real. O saneamento
    de `ACOES_CIRCULACAO` (acima) já pega os picos isolados; este piso
    pega o caso mais insidioso -- tickers com o valor **cronicamente**
    errado (não um pico que desvia da própria vizinhança, o valor
    "estável" do próprio ticker já nasce errado), que nenhum detector
    relativo ao histórico do próprio ticker consegue enxergar.
    """
    v1 = df["P_L"].where(df["P_L"] > _PISO_P_L)
    v2 = (df["VALOR_MERCADO"] / df["LUCRO_LIQUIDO_CONTROLADORES_TTM"]).where(
        df["LUCRO_LIQUIDO_CONTROLADORES_TTM"] > 0
    )
    v2 = v2.where(v2 > _PISO_P_L)
    v3 = (df["VALOR_MERCADO"] / df["LUCRO_LIQUIDO_TTM"]).where(df["LUCRO_LIQUIDO_TTM"] > 0)
    v3 = v3.where(v3 > _PISO_P_L)
    v4 = df["P_L_TRIMESTRAL"].where(df["P_L_TRIMESTRAL"] > _PISO_P_L)
    return _cascata(df, {"v1_coluna_painel": v1, "v2_llc_ttm": v2, "v3_ll_ttm": v3, "v4_trimestral": v4})


def calcular_ev_ebitda(df: pd.DataFrame) -> pd.DataFrame:
    """
    EV/EBITDA -- menor é melhor. EBITDA/EBIT <= 0 é excluído (múltiplo
    sem leitura válida com denominador negativo, mesma regra do P/L).
    """
    v1 = df["EV_EBITDA"].where(df["EV_EBITDA"].notna() & (df["EBITDA_TTM"] > 0))
    ebitda_reconstruido = df["EBIT_TTM"] + df["DEPRECIACAO_AMORTIZACAO_TTM"]
    v2 = (df["EV_FINAL"] / ebitda_reconstruido).where(ebitda_reconstruido > 0)
    v3 = (df["EV_FINAL"] / df["EBIT_TTM"]).where(df["EBIT_TTM"] > 0)
    return _cascata(df, {"v1_coluna_painel": v1, "v2_ebit_mais_da": v2, "v3_ev_ebit": v3})


def calcular_p_vpa(df: pd.DataFrame) -> pd.DataFrame:
    """
    P/VPA -- menor é melhor. Patrimônio líquido <= 0 (empresa tecnicamente
    insolvente) é excluído -- o múltiplo inverteria de sinal sem
    significar "barato".

    **Piso absoluto de plausibilidade (decisão nº44)**, mesma lógica do
    piso de P/L: ~7,5% das linhas com P/VPA > 0 do painel inteiro (79
    tickers distintos) têm P/VPA entre 0,00003 e ~0,07, com a
    distribuição real só recomeçando a fazer sentido a partir de ~0,16-
    0,26 (8º-10º percentil) -- outro vale quase vazio entre um
    aglomerado de erro de dado e a distribuição de verdade. `_PISO_P_VPA`
    fica em 0,1, dentro do vale, abaixo de qualquer P/VPA real observado
    em empresa genuinamente descontada (que começa por volta de 0,16).
    """
    v1 = (df["VALOR_MERCADO"] / df["NAV_CONTROLADORES"]).where(df["NAV_CONTROLADORES"] > 0)
    v1 = v1.where(v1 > _PISO_P_VPA)
    v2 = df["P_VPA"].where(df["P_VPA"].notna() & (df["PATRIMONIO_LIQUIDO"] > 0))
    v2 = v2.where(v2 > _PISO_P_VPA)
    return _cascata(df, {"v1_sem_minoritarios": v1, "v2_coluna_painel": v2})


def calcular_dividend_yield(df: pd.DataFrame) -> pd.DataFrame:
    """
    Dividend Yield -- maior é melhor. Nunca negativo por definição; DY=0
    (não paga) é um valor válido, não uma exclusão.

    **Teto absoluto de plausibilidade (decisão nº44)**: um `VALOR_MERCADO`
    implausivelmente pequeno (mesmo bug de `ACOES_CIRCULACAO`, ver
    `identificar_acoes_circulacao_implausivel`) infla o yield para cima,
    não para baixo -- por isso aqui a defesa é um teto (`_TETO_
    DIVIDEND_YIELD`), não um piso. A distribuição real salta de ~35% ao
    ano (96º percentil) para 220% (97º) -- nenhuma pagadora real sustenta
    yield acima de 100% ao ano.
    """
    v1 = df["DIVIDEND_YIELD"].where(df["DIVIDEND_YIELD"] < _TETO_DIVIDEND_YIELD)
    v2 = df["DIVIDENDOS_PAGOS_TTM"] / df["VALOR_MERCADO"]
    v2 = v2.where(v2 < _TETO_DIVIDEND_YIELD)
    v3 = (df["_DIVIDENDOS_PAGOS_TRIMESTRE"] * 4) / df["VALOR_MERCADO"]
    v3 = v3.where(v3 < _TETO_DIVIDEND_YIELD)
    return _cascata(df, {"v1_coluna_painel": v1, "v2_ttm_recalculo": v2, "v3_trimestre_anualizado": v3})


def calcular_ev_receita(df: pd.DataFrame) -> pd.DataFrame:
    """EV/Receita -- menor é melhor. Receita <= 0 é excluído (rarissimo, mas evita divisão por zero/negativo)."""
    v1 = (df["EV_FINAL"] / df["RECEITA_LIQUIDA_TTM_CALC"]).where(df["RECEITA_LIQUIDA_TTM_CALC"] > 0)
    v2 = (df["EV_FINAL"] / (df["RECEITA_LIQUIDA"] * 4)).where(df["RECEITA_LIQUIDA"] > 0)
    return _cascata(df, {"v1_receita_ttm": v1, "v2_trimestre_anualizado": v2})


def calcular_fcf_yield(df: pd.DataFrame) -> pd.DataFrame:
    """
    FCF Yield -- maior é melhor. FCF pode ser negativo legitimamente (não
    é excluído -- só rankeia mal, corretamente).

    **Teto absoluto de plausibilidade (decisão nº44)**: mesmo raciocínio
    do teto de Dividend Yield -- `VALOR_MERCADO` implausivelmente pequeno
    infla o yield para cima. Achado real: sem este teto, o maior valor do
    painel inteiro era **631.800** (63 milhões de % ao ano) -- claramente
    um `VALOR_MERCADO` corrompido, não uma empresa geradora de caixa
    extraordinária. A distribuição real salta de ~300% (94º percentil)
    para 760%+ (95º) -- teto em 500%.
    """
    v1 = df["FCFF_TTM"] / df["VALOR_MERCADO"]
    v1 = v1.where(v1 < _TETO_FCF_YIELD)
    v2 = (df["FCFF_TRIMESTRE"] * 4) / df["VALOR_MERCADO"]
    v2 = v2.where(v2 < _TETO_FCF_YIELD)
    return _cascata(df, {"v1_fcff_ttm": v1, "v2_trimestre_anualizado": v2})


def calcular_peg(df: pd.DataFrame) -> pd.DataFrame:
    """
    PEG -- menor é melhor, só definido quando P/L > 0 (reaproveita
    `calcular_p_l`) e o crescimento de lucro (`g`) é positivo -- g <= 0
    (lucro caindo, virando de positivo pra negativo, ou base de
    comparação já negativa) não tem leitura válida de PEG, fica `NaN`
    em vez de virar um número negativo ou explosivo sem sentido
    econômico.

    **Teto em `g` (decisão nº46)**: `g <= 0` já excluía o lado ruim; o
    lado que faltava neutralizar era `g` explosivo (>500% ao ano) --
    quando o lucro de 4 trimestres atrás está perto de zero (mas
    positivo), `g` dispara para centenas/milhões por cento sem
    representar crescimento real e sustentável (ver `_TETO_G_PEG` para
    o racional completo e por que este teto é uma escolha de design, não
    uma calibração de vale vazio como os pisos/tetos das outras 7
    métricas). Sem este teto, o PEG mais baixo (= "mais atrativo") do
    ranking era sistematicamente um artefato aritmético, não uma
    empresa barata e crescendo de verdade -- exatamente o problema que
    o usuário identificou comparando com a literatura sobre PEG.
    """
    p_l = calcular_p_l(df)["valor"]
    g_controladores = df["LUCRO_LIQUIDO_CONTROLADORES_TTM"] / df["LUCRO_LIQUIDO_CONTROLADORES_TTM_T_MENOS_4"] - 1
    g_controladores = g_controladores.where(df["LUCRO_LIQUIDO_CONTROLADORES_TTM_T_MENOS_4"] > 0)
    g_controladores = g_controladores.where(g_controladores <= _TETO_G_PEG)
    v1 = (p_l / (g_controladores * 100)).where(g_controladores > 0)

    p_l_total = (df["VALOR_MERCADO"] / df["LUCRO_LIQUIDO_TTM"]).where(df["LUCRO_LIQUIDO_TTM"] > 0)
    p_l_total = p_l_total.where(p_l_total > _PISO_P_L)
    g_total = df["LUCRO_LIQUIDO_TTM"] / df["LUCRO_LIQUIDO_TTM_T_MENOS_4"] - 1
    g_total = g_total.where(df["LUCRO_LIQUIDO_TTM_T_MENOS_4"] > 0)
    g_total = g_total.where(g_total <= _TETO_G_PEG)
    v2 = (p_l_total / (g_total * 100)).where((df["LUCRO_LIQUIDO_TTM"] > 0) & (g_total > 0))

    return _cascata(df, {"v1_controladores": v1, "v2_lucro_total": v2})


def custo_capital_proprio(painel: pd.DataFrame, periodos: list[str]) -> pd.Series:
    """
    `Ke` usado pelo Lucro Residual -- **sem constante nova**: reaproveita
    o earnings yield mediano do universo elegível de mercado já calculado
    pelo Estudo D (`timing.earnings_yield_mediano`, decisão nº40) como
    proxy do custo de capital próprio agregado (o "retorno de equity
    implícito no preço de mercado", mesma leitura do Fed Model). Quando a
    cobertura de P_L do período é baixa demais para ter uma mediana válida
    (antes de ~2012, ver decisão nº40), cai para o CDI anualizado do
    próprio trimestre -- mais conservador (sem prêmio de risco), nunca um
    valor fixo arbitrário.
    """
    from . import benchmarks, universe

    ey = pd.Series(
        {p: timing.earnings_yield_mediano(universe.universo_elegivel(painel, p)) for p in periodos}
    )
    cdi_anualizado = (1 + benchmarks.retorno_trimestral_cdi()) ** 4 - 1
    return ey.combine_first(cdi_anualizado.reindex(periodos))


def calcular_lucro_residual(df: pd.DataFrame, ke_por_periodo: pd.Series) -> pd.DataFrame:
    """
    Lucro Residual -- maior é melhor. `Ke` vem de `custo_capital_proprio`
    (1 valor por período, não por empresa -- não temos beta específico
    por ativo no painel). Usa o patrimônio líquido do **próprio período**
    como base do custo de capital (não o do período anterior) -- ver
    decisão nº42 para a discussão de por que essa simplificação é
    aceitável aqui (o painel já é trimestral point-in-time; teria sido
    mais correto usar o PL de abertura do trimestre, mas essa granularidade
    não está disponível separadamente do PL de fechamento no painel).
    """
    ke = df["periodo"].map(ke_por_periodo)
    v1 = df["LUCRO_LIQUIDO_CONTROLADORES_TTM"] - ke * df["PATRIMONIO_LIQUIDO"]
    v2 = df["LUCRO_LIQUIDO_TTM"] - ke * df["PATRIMONIO_LIQUIDO"]
    return _cascata(df, {"v1_controladores": v1, "v2_lucro_total": v2})


CALCULADORAS = {
    "P_L": calcular_p_l,
    "EV_EBITDA": calcular_ev_ebitda,
    "P_VPA": calcular_p_vpa,
    "DIVIDEND_YIELD": calcular_dividend_yield,
    "EV_RECEITA": calcular_ev_receita,
    "FCF_YIELD": calcular_fcf_yield,
    "PEG": calcular_peg,
}  # LUCRO_RESIDUAL fica fora deste dict porque precisa do `ke_por_periodo` -- ver calcular_todas_as_metricas


def calcular_todas_as_metricas(painel: pd.DataFrame, periodos: list[str]) -> pd.DataFrame:
    """
    Calcula as 8 métricas computáveis para todo o painel (todos os
    tickers, todos os `periodos`), devolvendo um único DataFrame indexado
    por ["periodo", "codigo_cvm_norm"] com uma coluna `valor_<METRICA>` e
    `metodo_<METRICA>` por métrica -- pronto para juntar ao universo
    elegível de cada aba do Estudo E.
    """
    df = preparar_derivadas(painel, periodos)
    ke_por_periodo = custo_capital_proprio(painel, periodos)

    saida = df[["periodo", "codigo_cvm_norm"]].copy()
    for nome, funcao in CALCULADORAS.items():
        resultado = funcao(df)
        saida[f"valor_{nome}"] = resultado["valor"]
        saida[f"metodo_{nome}"] = resultado["metodo"]

    resultado_lr = calcular_lucro_residual(df, ke_por_periodo)
    saida["valor_LUCRO_RESIDUAL"] = resultado_lr["valor"]
    saida["metodo_LUCRO_RESIDUAL"] = resultado_lr["metodo"]

    return saida.set_index(["periodo", "codigo_cvm_norm"])


def orientar_para_ranking(valores, metrica: str):
    """
    Devolve `valores` (Series ou DataFrame) com o sinal ajustado para que
    "maior = melhor" sempre, independente da métrica -- é o que
    `selection.selecionar_top_n_ranking` consome, sem precisar saber a
    direção de cada métrica.
    """
    direcao = METADADOS_METRICA[metrica]["direcao"]
    return -valores if direcao == "menor" else valores


def universo_elegivel_com_metrica(
    painel: pd.DataFrame, periodo: str, metrica: str, metricas: pd.DataFrame
) -> pd.DataFrame:
    """
    Estudo E: universo elegível do período (o mesmo de A -- mercado
    inteiro, sem restrição de setor/bucket), restrito a quem tem
    `valor_<metrica>` não-`NaN` naquele trimestre (ver
    `calcular_todas_as_metricas`). Um ativo pode estar no universo
    elegível de A e ainda ficar de fora aqui -- ex.: elegível (preço
    utilizável, negociado) mas sem `P_L` conhecido naquele trimestre --
    mesma disciplina de "nunca imputar" já usada por
    `universe.universo_elegivel_por_bucket`.
    """
    from . import universe

    base = universe.universo_elegivel(painel, periodo)
    if periodo not in metricas.index.get_level_values("periodo"):
        return base.iloc[0:0]
    coluna = f"valor_{metrica}"
    validos = metricas.loc[periodo][coluna].dropna().index
    return base.loc[base.index.intersection(validos)]


def construir_ranking_por_periodo(
    tickers: list[str], periodos: list[str], metricas: pd.DataFrame, metrica: str
) -> dict[str, np.ndarray]:
    """
    Converte a coluna `valor_<metrica>` de `metricas` (index
    `["periodo", "codigo_cvm_norm"]`, ver `calcular_todas_as_metricas`)
    num dict `periodo -> array [K]` (mesma ordem de `tickers`, o vetor
    que `portfolio.DadosPainelVetorizado` usa), já orientado para ranking
    (`orientar_para_ranking`) e com `NaN` onde o ticker não aparece em
    `metricas` naquele período -- pronto para
    `functools.partial(selection.selecionar_top_n_ranking,
    ranking_por_periodo=...)`.
    """
    coluna = f"valor_{metrica}"
    piv = metricas[coluna].unstack("codigo_cvm_norm").reindex(index=periodos, columns=tickers)
    orientado = orientar_para_ranking(piv, metrica)
    return {periodo: orientado.loc[periodo].to_numpy() for periodo in periodos}


LIMIAR_RATIO_DESCONTINUIDADE_PRECO = 3.0
# Mesmo limiar (3x/1/3x) já citado, sem estar implementado, na docstring de
# `portfolio.detectar_fator_continuidade_desdobramento` (decisão nº50) --
# ver DECISOES.md, decisão nº56, para a investigação completa que motivou
# implementar esta função de fato.


def diagnosticar_descontinuidades_preco(
    dados,
    limiar_ratio: float = LIMIAR_RATIO_DESCONTINUIDADE_PRECO,
) -> pd.DataFrame:
    """
    `dados` : `portfolio.DadosPainelVetorizado` (não importado aqui para
    evitar import circular -- `portfolio.py` não importa `valuation.py`
    hoje, e não deveria passar a importar por causa desta função; passe a
    instância já construída por `portfolio.construir_dados_vetorizados`).

    Enumera toda transição (ticker, trimestre t-1 -> t) em que
    `dados.preco` muda por um fator de pelo menos `limiar_ratio` (padrão
    3x, em qualquer direção) **sem** que
    `portfolio.detectar_fator_continuidade_desdobramento` tenha explicado
    essa mudança por um desdobramento/grupamento/bonificação real
    (`dados.fator_continuidade[t, ticker] == 1.0`, ou seja, nenhum ajuste
    foi aplicado ali).

    **Por que isso importa (decisão nº56)**: o motor de rotação
    (`portfolio.simular_carteira_rotativa`, Estudo F) **realiza e tributa**
    qualquer ganho/perda no exato preço do trimestre em que um ticker sai
    do top-N -- se esse preço for um destes ~250-370 casos não explicados
    (erro de dado, iliquidez extrema com pregão a preço de tela isolado,
    ou desdobramento real não registrado em `ACOES_CIRCULACAO`), o ganho
    "realizado" fica permanentemente incorporado ao índice de quota, sem
    nunca reverter -- ao contrário de `simular_carteira` (Estudo E, nunca
    vende), em que o mesmo pico se dilui de volta na marcação a mercado do
    trimestre seguinte, caso o preço "corrija". Uma investigação real
    (decisão nº56) mediu isso diretamente nos 8 rankings de valuation do
    Estudo F: entre 9% (EV/EBITDA) e 68% (EV/Receita) do ganho bruto
    total realizado numa métrica vinha de menos de 10 vendas cujo preço de
    saída caía exatamente numa destas descontinuidades -- inclusive um
    caso de IPO recente (AMOB3/27707, 2025Q1->Q2) com `ACOES_CIRCULACAO`
    e `PRECO_FECHAMENTO` mutuamente inconsistentes (o valor de mercado
    implícito salta ~93x no trimestre, quando nem o `ACOES_CIRCULACAO`
    nem nenhum evento societário documentado explicam isso) e um caso de
    lag de ajuste de grupamento (EEEL3/3204, 2016Q1->Q2: preço R$0,70 ->
    R$55,00 sem nenhuma mudança de `ACOES_CIRCULACAO` naquele trimestre
    específico -- o grupamento de fato ocorrera 2 trimestres antes, em
    2015Q3, e o preço só "alcançou" o nível pós-ajuste em 2016Q2).

    Esta função **só diagnostica** -- não corrige nada automaticamente
    (mesma filosofia de `identificar_acoes_circulacao_implausivel`): a
    decisão de como tratar cada caso (excluir do universo elegível daquele
    trimestre, congelar no último preço confiável, ou aceitar como
    movimento real) depende de julgamento caso a caso que este projeto
    ainda não fechou -- ver DECISOES.md, decisão nº56, "Pendências" para
    o estado exato da decisão de remediação.

    Retorna um DataFrame com uma linha por transição sinalizada:
    `periodo_anterior`, `periodo`, `ticker` (codigo_cvm_norm),
    `preco_anterior`, `preco`, `ratio` (preco / preco_anterior).
    """
    preco = dados.preco
    T, K = preco.shape
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio_preco = np.where(
            preco[:-1] > 0,
            preco[1:] / np.where(preco[:-1] > 0, preco[:-1], np.nan),
            np.nan,
        )
    sem_split = dados.fator_continuidade[1:] == 1.0
    descontinuo = (
        np.isfinite(ratio_preco)
        & sem_split
        & ((ratio_preco > limiar_ratio) | (ratio_preco < 1.0 / limiar_ratio))
    )
    idx_t, idx_k = np.where(descontinuo)
    registros = [
        {
            "periodo_anterior": dados.periodos[t],
            "periodo": dados.periodos[t + 1],
            "ticker": dados.tickers[k],
            "preco_anterior": float(preco[t, k]),
            "preco": float(preco[t + 1, k]),
            "ratio": float(ratio_preco[t, k]),
        }
        for t, k in zip(idx_t, idx_k)
    ]
    return pd.DataFrame(
        registros,
        columns=["periodo_anterior", "periodo", "ticker", "preco_anterior", "preco", "ratio"],
    )
