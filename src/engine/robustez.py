"""
Robustez estatística da simulação e da análise -- ver DECISOES.md, decisão
nº49, para o racional completo de por que cada técnica aqui foi escolhida
e o que ela resolve especificamente neste projeto.

## Por que este módulo existe (o problema que ele resolve)

Estudos A-D usam seleção **aleatória**: rodar 500 simulações Monte Carlo
com seeds diferentes já produz uma distribuição de resultados (decisão
nº4), e a incerteza dessa distribuição é a própria incerteza do sorteio.

Estudos E (ranking determinístico) e F (ranking determinístico + rotação)
não têm essa fonte de incerteza -- para um período e uma métrica de
valuation fixos, o conjunto selecionado é sempre o mesmo, então rodar 500
simulações com seeds diferentes dá 500 vezes o mesmo resultado (dispersão
≈0, verificado e documentado em E, decisão nº42/§6.1 do notebook). Isso
levanta um problema real e diferente: **como saber se um CAGR de 15% de
uma métrica de valuation contra 11% do Ibovespa é "estatisticamente
diferente" ou apenas o resultado de uma única trajetória histórica de 64
trimestres**, quando não há um sorteio para repetir?

A resposta metodologicamente correta não é fingir que existe incerteza de
amostragem sobre "qual empresa foi selecionada" (não existe -- o critério
é determinístico), mas reconhecer a incerteza que existe de fato: a
**série histórica observada é uma amostra de um processo gerador maior**
(o mercado acionário brasileiro ao longo do tempo), e outras janelas de
64 trimestres, ou a mesma janela com uma ordem diferente de choques,
poderiam ter dado um CAGR um pouco diferente. Bootstrap de blocos (Politis
& Romano) é a ferramenta padrão para esse tipo de incerteza quando os
dados são uma série temporal com autocorrelação (retorno de um trimestre
não é independente do vizinho) -- reamostrar trimestre a trimestre
(bootstrap i.i.d. ingênuo) quebraria essa estrutura de dependência e
subestimaria a incerteza real; reamostrar blocos contíguos preserva a
autocorrelação de curto prazo dentro de cada bloco.

## As três técnicas implementadas aqui

1. **Bootstrap de blocos para intervalo de confiança do CAGR**
   (`intervalo_confianca_cagr`) -- em vez de reportar um único CAGR
   pontual como se fosse exato, reporta também "com que faixa de
   variação, se a história tivesse corrido um pouco diferente".

2. **Teste de significância pareado vs. benchmark**
   (`teste_bootstrap_vs_benchmark`) -- em vez de comparar CAGR pontual da
   estratégia contra CAGR pontual do CDI/Ibovespa (uma comparação de dois
   números, sem noção de incerteza), reamostra os MESMOS blocos de tempo
   simultaneamente nas duas séries (par estratégia/benchmark no mesmo
   trimestre, preservando a correlação entre elas -- ex.: um trimestre
   ruim para o Ibovespa tende a ser ruim para a estratégia também, os dois
   têm exposição ao mesmo mercado) e observa em quantas réplicas a
   diferença de CAGR (estratégia − benchmark) continua positiva. Isso é
   um teste unilateral (H1: a estratégia bate o benchmark) via intervalo
   de confiança bootstrap, não um teste de hipótese nula clássico com
   distribuição nula centrada em zero -- ver docstring da função para a
   limitação exata e por que essa escolha foi feita (mais simples de
   implementar e de explicar do que um teste de permutação, e ainda
   assim informativo sobre a robustez da vantagem/desvantagem observada).

3. **Correção de comparação múltipla (Bonferroni)** (`correcao_bonferroni`)
   -- o Estudo E/F testa 8 métricas de valuation simultaneamente contra
   cada benchmark. Mesmo que nenhuma métrica tivesse qualquer vantagem
   real sobre o mercado, testar 8 delas ao nível de 5% de significância
   dá uma chance bem maior que 5% de pelo menos uma parecer
   "significativa" só por acaso (problema de comparação múltipla /
   garimpo de hipótese -- ver decisão nº8, mesma preocupação de
   p-hacking já registrada desde a concepção do projeto, agora com a
   ferramenta estatística correta para lidar com ela quando são 8
   testes simultâneos). Correção de Bonferroni: multiplica cada p-valor
   bruto pelo número de testes (aqui, 8) antes de comparar com o nível
   de significância desejado -- a correção mais simples e mais
   conservadora que existe (por isso escolhida sobre alternativas como
   Holm-Bonferroni ou o teste SPA de White, que dariam mais poder
   estatístico à custa de mais complexidade de implementação/explicação;
   ver decisão nº49 para a discussão completa desse trade-off).

## Validação fora da amostra (out-of-sample), separada deste módulo

A quarta técnica de robustez desta rodada -- divisão temporal
treino/teste -- não precisa de código novo aqui: `dividir_periodos_meio`
só corta a lista de períodos ao meio; o teste em si é rodar o motor
normalmente (`monte_carlo.rodar_monte_carlo`/`portfolio.simular_carteira*`)
duas vezes, uma por metade, e comparar se o ranking de "quais métricas
batem o benchmark" se mantém estável entre as duas metades -- ver
DECISOES.md, decisão nº49, seção "Validação fora da amostra", para os
resultados numéricos aplicados a E e F.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRIMESTRES_POR_ANO = 4


def bootstrap_bloco_indices(
    n_periodos: int, tamanho_bloco: int, n_bootstrap: int, rng: np.random.Generator
) -> np.ndarray:
    """
    Bootstrap de blocos móveis circular (Politis & Romano): sorteia
    `n_blocos = ceil(n_periodos / tamanho_bloco)` pontos de início (com
    reposição, em qualquer posição de 0 a n_periodos-1) e concatena blocos
    contíguos de `tamanho_bloco` observações a partir de cada início,
    "dando a volta" (módulo `n_periodos`) quando o bloco ultrapassa o fim
    da série -- isso evita descartar informação perto da borda da amostra
    (alternativa ao bootstrap de blocos não-circular, que teria menos
    pontos de início possíveis para os últimos blocos). Devolve uma matriz
    `[n_bootstrap, n_periodos]` de índices (0-based) na série original;
    truncada em `n_periodos` colunas (o último bloco de cada réplica pode
    ultrapassar o tamanho exato, descarta-se o excedente).

    `tamanho_bloco` = 4 (um ano, o padrão em toda chamada deste módulo)
    escolhido para capturar autocorrelação de até ~1 ano nos retornos
    trimestrais, alinhado à mesma unidade de "bloco de ano-calendário" já
    usada em `metrics.retornos_por_bloco` (decisão nº12) -- reaproveita um
    conceito de janela já estabelecido no projeto em vez de introduzir uma
    terceira noção de "quanto tempo é uma janela independente".
    """
    n_blocos = int(np.ceil(n_periodos / tamanho_bloco))
    indices = np.empty((n_bootstrap, n_blocos * tamanho_bloco), dtype=int)
    for b in range(n_bootstrap):
        inicios = rng.integers(0, n_periodos, size=n_blocos)
        blocos = [
            (np.arange(ini, ini + tamanho_bloco) % n_periodos) for ini in inicios
        ]
        indices[b] = np.concatenate(blocos)
    return indices[:, :n_periodos]


def _cagr_de_retornos(retornos: np.ndarray, trimestres_por_ano: int = TRIMESTRES_POR_ANO) -> float:
    """CAGR de uma série de retornos trimestrais (não de níveis) -- `prod(1+r) ** (4/T) - 1`."""
    T = len(retornos)
    if T == 0:
        return np.nan
    fator_total = np.prod(1.0 + retornos)
    if fator_total <= 0:
        return -1.0  # perda total ao longo da janela -- CAGR de -100%
    return fator_total ** (trimestres_por_ano / T) - 1


def intervalo_confianca_cagr(
    retornos_periodo: pd.Series,
    tamanho_bloco: int = 4,
    n_bootstrap: int = 2000,
    seed: int = 42,
    nivel_confianca: float = 0.90,
    trimestres_por_ano: int = TRIMESTRES_POR_ANO,
) -> dict:
    """
    Intervalo de confiança do CAGR por bootstrap de blocos -- ver docstring
    do módulo, técnica 1. `retornos_periodo` deve ser uma série de retorno
    trimestral de *performance* (`metrics.serie_retorno_periodo`, sobre
    índice de quota -- nunca sobre `valor_carteira`; mesma regra de uso de
    todo o resto de `metrics.py`), sem o primeiro período fictício (0.0)
    de `serie_retorno_periodo` -- passar `.iloc[1:]`.

    Devolve um dict com `cagr_pontual` (o CAGR observado de fato, sem
    reamostragem), `cagr_mediana_bootstrap`, `ic_inferior`/`ic_superior`
    (no nível `nivel_confianca`, padrão 90% -- mesmo nível já usado em
    todo o resto do projeto para o p10/p90 do Monte Carlo, decisão nº4) e
    metadados da reamostragem (`n_bootstrap`, `tamanho_bloco`).
    """
    valores = retornos_periodo.dropna().to_numpy()
    T = len(valores)
    if T == 0:
        return {
            "cagr_pontual": np.nan, "cagr_mediana_bootstrap": np.nan,
            "ic_inferior": np.nan, "ic_superior": np.nan,
            "n_bootstrap": n_bootstrap, "tamanho_bloco": tamanho_bloco, "n_periodos": 0,
        }
    rng = np.random.default_rng(seed)
    indices = bootstrap_bloco_indices(T, tamanho_bloco, n_bootstrap, rng)
    replicas = valores[indices]  # [n_bootstrap, T]
    fator_total = np.prod(1.0 + replicas, axis=1)
    cagr_boot = np.where(fator_total > 0, fator_total ** (trimestres_por_ano / T) - 1, -1.0)
    alpha = 1 - nivel_confianca
    return {
        "cagr_pontual": _cagr_de_retornos(valores, trimestres_por_ano),
        "cagr_mediana_bootstrap": float(np.median(cagr_boot)),
        "ic_inferior": float(np.quantile(cagr_boot, alpha / 2)),
        "ic_superior": float(np.quantile(cagr_boot, 1 - alpha / 2)),
        "n_bootstrap": n_bootstrap,
        "tamanho_bloco": tamanho_bloco,
        "n_periodos": T,
    }


def teste_bootstrap_vs_benchmark(
    retornos_estrategia: pd.Series,
    retornos_benchmark: pd.Series,
    tamanho_bloco: int = 4,
    n_bootstrap: int = 2000,
    seed: int = 42,
    trimestres_por_ano: int = TRIMESTRES_POR_ANO,
) -> dict:
    """
    Teste de significância pareado (estratégia vs. um benchmark) por
    bootstrap de blocos -- ver docstring do módulo, técnica 2, para o
    racional e a limitação metodológica (não é um teste de hipótese nula
    clássico; é uma decisão por intervalo de confiança bootstrap sobre a
    diferença de CAGR).

    Os MESMOS índices de bloco sorteados (`bootstrap_bloco_indices`, uma
    vez por réplica) são aplicados às duas séries simultaneamente -- isso
    é essencial: preserva a correlação trimestre-a-trimestre entre
    estratégia e benchmark (os dois vivem do mesmo mercado no mesmo
    trimestre), então o teste avalia a robustez da *diferença*
    observada, não trata as duas séries como se fossem independentes uma
    da outra.

    `p_valor_unilateral` = fração das réplicas em que
    `CAGR_estrategia_réplica - CAGR_benchmark_réplica <= 0` -- ou seja, a
    fração de "histórias alternativas" (reamostradas) em que a estratégia
    NÃO bateria o benchmark. Um p-valor baixo (ex. < 0.05) indica que a
    vantagem observada é robusta a essa forma de reamostragem, não um
    acidente de uma única trajetória histórica -- mas note que isto é a
    fração de réplicas abaixo de zero na distribuição bootstrap da
    diferença centrada no valor observado, não um teste contra uma
    distribuição nula verdadeira (que exigiria simular sob H0: sem
    vantagem alguma, ex. por permutação) -- é portanto uma medida de
    robustez/precisão da estimativa pontual, mais próxima de "o quão
    seguro estou de que a diferença é positiva dado os dados observados"
    do que de um p-valor frequentista formal. Documentado explicitamente
    para não ser mal-interpretado como algo que não é.

    Períodos das duas séries são alinhados pela interseção do índice antes
    de reamostrar (ex.: CDI/Ibovespa cobrem os mesmos períodos do estudo,
    mas isso é verificado, não assumido).
    """
    idx_comum = retornos_estrategia.index.intersection(retornos_benchmark.index)
    re = retornos_estrategia.reindex(idx_comum).dropna()
    rb = retornos_benchmark.reindex(idx_comum).dropna()
    idx_comum = re.index.intersection(rb.index)
    re = re.reindex(idx_comum).to_numpy()
    rb = rb.reindex(idx_comum).to_numpy()
    T = len(idx_comum)
    if T == 0:
        return {
            "diferenca_cagr_pontual": np.nan, "p_valor_unilateral": np.nan,
            "ic90_diferenca_inferior": np.nan, "ic90_diferenca_superior": np.nan,
            "n_bootstrap": n_bootstrap, "tamanho_bloco": tamanho_bloco, "n_periodos": 0,
        }

    rng = np.random.default_rng(seed)
    indices = bootstrap_bloco_indices(T, tamanho_bloco, n_bootstrap, rng)  # mesmos índices p/ as duas séries
    re_boot = re[indices]
    rb_boot = rb[indices]
    cagr_e_boot = np.prod(1.0 + re_boot, axis=1) ** (trimestres_por_ano / T) - 1
    cagr_b_boot = np.prod(1.0 + rb_boot, axis=1) ** (trimestres_por_ano / T) - 1
    diff_boot = cagr_e_boot - cagr_b_boot

    cagr_e_pontual = _cagr_de_retornos(re, trimestres_por_ano)
    cagr_b_pontual = _cagr_de_retornos(rb, trimestres_por_ano)

    return {
        "diferenca_cagr_pontual": float(cagr_e_pontual - cagr_b_pontual),
        "p_valor_unilateral": float(np.mean(diff_boot <= 0)),
        "ic90_diferenca_inferior": float(np.quantile(diff_boot, 0.05)),
        "ic90_diferenca_superior": float(np.quantile(diff_boot, 0.95)),
        "n_bootstrap": n_bootstrap,
        "tamanho_bloco": tamanho_bloco,
        "n_periodos": T,
    }


def correcao_bonferroni(p_valores: dict[str, float]) -> dict[str, dict]:
    """
    Correção de Bonferroni sobre um dict {identificador: p_valor_bruto}
    (ex.: {"P/L": 0.03, "P/VPA": 0.20, ...} para as 8 métricas de E/F
    contra um único benchmark). `n_testes` = número de chaves do dict --
    quem chama decide o que conta como "uma família de testes" (ex.: 8
    métricas contra o Ibovespa é uma família; contra o CDI é outra família
    separada, com sua própria correção -- não misturar as duas em um único
    dict de 16 entradas, ou a correção fica desnecessariamente
    conservadora; ver decisão nº49 para a escolha de tratar CDI e
    Ibovespa como famílias separadas).

    Devolve, para cada chave, `p_valor_bruto`, `p_valor_ajustado`
    (`min(p_valor_bruto * n_testes, 1.0)`) e `n_testes` -- comparar
    `p_valor_ajustado` com o nível de significância desejado (ex. 0.05),
    não `p_valor_bruto`.
    """
    n_testes = len(p_valores)
    return {
        chave: {
            "p_valor_bruto": v,
            "p_valor_ajustado": float(min(v * n_testes, 1.0)),
            "n_testes": n_testes,
        }
        for chave, v in p_valores.items()
    }


def dividir_periodos_meio(periodos: list[str]) -> tuple[list[str], list[str]]:
    """
    Corta a lista de períodos ao meio (primeira metade = "treino"/in-sample,
    segunda metade = "teste"/out-of-sample) -- ver docstring do módulo,
    seção "Validação fora da amostra". Corte simples pela metade (não por
    uma data de calendário específica) para que cada metade tenha o mesmo
    número de trimestres em qualquer estudo/período, tornando os CAGRs das
    duas metades diretamente comparáveis em magnitude de janela.
    """
    meio = len(periodos) // 2
    return list(periodos[:meio]), list(periodos[meio:])
