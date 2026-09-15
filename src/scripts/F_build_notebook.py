"""Gera cases/F_rotacao_valuation/F_backtests.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""# Estudo F — Ranking por métrica de valuation, com rotação e imposto de ganho de capital

## 1. Motivação e pergunta de pesquisa

O Estudo E testou oito métricas de valuation sob uma regra que nunca
vende (decisão nº1): uma vez comprado, um ativo só sai da carteira por
deslistagem (perda total). Isso responde "comprar sistematicamente os
mais baratos bate o mercado?", mas deixa uma pergunta em aberto que
qualquer investidor de valor precisa responder na prática: **o que fazer
quando um ativo deixa de estar barato?** Um ranking de valuation muda de
composição a cada trimestre -- novas empresas entram no top-N, outras
saem -- e "nunca vender" significa que a carteira de E acumula posições
que já deixaram de atender ao critério que a colocou lá, ficando cada
trimestre mais parecida com "tudo que já foi barato uma vez" do que com
"o que está barato agora".

O Estudo F testa a alternativa oposta: **vender integralmente qualquer
posição que saia do top-N do trimestre** e reinvestir o produto (líquido
de imposto de ganho de capital) no novo top-N -- ver
`portfolio.simular_carteira_rotativa`, construída e documentada em
detalhe em `DECISOES.md`, decisões nº48 e nº49, para toda a mecânica
(apuração de ganho/perda por venda, compensação de prejuízo acumulado
sem limite de tempo, alíquota de 15%, corretagem R$0) e as simplificações
assumidas (sem a isenção de R$20.000/mês em vendas de pessoa física --
apurada mensalmente, o motor rebalanceia por trimestre; dividendos não
tributados, regra vigente para pessoa física em ações nacionais no
momento em que isto foi escrito).

A pergunta que F responde, mantendo tudo o mais idêntico a E (mesmas oito
métricas, mesmo universo elegível, mesmo N/M/período, mesmo ranking
determinístico top-N): **girar a carteira para seguir o ranking à risca,
mesmo pagando imposto sobre o ganho realizado a cada rotação, compensa
mais do que simplesmente acumular e nunca vender?** Isto isola uma
variável de metodologia de investimento (rotação vs. buy-and-hold dentro
de um critério de valor) que a literatura de fatores normalmente não
separa da própria escolha da métrica -- E e F usam exatamente as mesmas
8 métricas, então qualquer diferença de resultado entre os dois estudos
é atribuível só ao mecanismo de rotação, nunca a uma métrica, período ou
universo diferente."""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "F_rotacao_valuation") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import functools
import yaml
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, valuation, viz, robustez

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
METRICAS = valuation.METRICAS_COMPUTAVEIS
CORES_METRICA = dict(zip(METRICAS, viz.PALETA_CATEGORICA_LARGA))
ALIQUOTA = cfg.get("aliquota_ganho_capital", portfolio.ALIQUOTA_GANHO_CAPITAL_PADRAO)
cfg"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 3. Painel + as 8 métricas calculadas -- idêntico a E

Nenhuma diferença de universo, ranking ou métrica em relação ao Estudo E
-- `valuation.calcular_todas_as_metricas`, `valuation.
universo_elegivel_com_metrica` e `valuation.construir_ranking_por_periodo`
são reaproveitados sem qualquer alteração. O que muda entre E e F começa
só na seção 6, na escolha de qual função de simulação (`portfolio.
simular_carteira` vs. `portfolio.simular_carteira_rotativa`) processa
essas mesmas máscaras/rankings."""
))

cells.append(nbf.v4.new_code_cell(
"""painel = data_io.load_painel()
periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
dados = portfolio.construir_dados_vetorizados(painel, periodos)
metricas_completas = valuation.calcular_todas_as_metricas(painel, periodos)
print(f"{len(periodos)} periodos, {len(dados.tickers)} ativos no painel completo, {metricas_completas.shape[0]} linhas periodo x ticker")

mascaras_metrica, rankings_metrica, selecionar_metrica = {}, {}, {}
for m in METRICAS:
    obter = functools.partial(valuation.universo_elegivel_com_metrica, metrica=m, metricas=metricas_completas)
    universos = universe.construir_universos(painel, periodos, obter)
    mascaras_metrica[m] = portfolio.construir_mascara_universo(dados, universos)
    rankings_metrica[m] = valuation.construir_ranking_por_periodo(dados.tickers, periodos, metricas_completas, m)
    selecionar_metrica[m] = functools.partial(selection.selecionar_top_n_ranking, ranking_por_periodo=rankings_metrica[m])
print("8 mascaras + rankings calculados (idênticos a E).")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 4. Cobertura de cada métrica -- ver Estudo E, seção 4

A cobertura do universo elegível por métrica é exatamente a mesma de E
(a métrica e o universo não mudam entre os dois estudos) -- não repetida
aqui para não duplicar um resultado já publicado; ver
`results/E_ranking_valuation/v1/graficos/01_cobertura_por_metrica.png` e
a discussão completa no notebook de E, seção 4 (o PEG com 4 trimestres de
universo vazio no início da série, 2012Q1-2012Q4, e cobertura média mais
estreita que as outras 7 métricas)."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 5. Hipótese esperada (antes de rodar a simulação com rotação)

Registrando por escrito, antes de ver qualquer resultado, por que a
rotação poderia ajudar ou atrapalhar em relação a E -- e por quê o sinal
não é óbvio a priori (decisão nº8, disciplina contra p-hacking):

- **A favor da rotação (F pode bater E)**: um ativo que sai do top-N de
  valuation deixou de estar "barato" pelo critério que motivou a compra
  -- ou porque o preço subiu (a tese "convergiu", capturando o ganho é
  exatamente o objetivo de um investidor de valor) ou porque o
  fundamento piorou (motivo para reduzir exposição). "Nunca vender"
  (E) deixa a carteira acumular ambos os casos indefinidamente,
  diluindo a carteira com posições que já pararam de satisfazer o
  critério ativo.
- **Contra a rotação (F pode perder para E)**: toda venda com ganho paga
  15% de imposto -- um custo real e certo, contra um benefício incerto
  (o próximo ativo do ranking pode não performar melhor que o que foi
  vendido). Girar a carteira também realiza ganhos que, em E, ficariam
  não-realizados e continuariam compondo -- rotação acelera a tributação
  sem necessariamente acelerar o retorno bruto. Este é o argumento
  clássico a favor de buy-and-hold em qualquer sistema com imposto sobre
  ganho realizado (o valor do tempo do imposto diferido).
- **Não temos uma expectativa direcional forte sobre qual efeito domina**
  -- por isso os dois estudos existem lado a lado, em vez de o projeto
  assumir de antemão qual mecanismo é "melhor". Esperamos, no entanto,
  que **métricas com ranking mais instável (mudam mais de composição a
  cada trimestre)** tenham giro (turnover) mais alto em F e, por
  consequência, mais imposto pago relativo ao patrimônio -- PEG e FCF
  Yield são as candidatas mais prováveis a giro alto (numerador/
  denominador com maior variação trimestre a trimestre que P/L ou P/VPA,
  que dependem de contas de balanço mais estáveis).
- **Dispersão Monte Carlo continua ~zero** -- rotação não introduz
  nenhum sorteio novo; o critério de venda (sair do top-N) é tão
  determinístico quanto o de compra. Verificado na seção 6.1, mesma
  checagem de E."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 6. Simulação das 8 métricas com rotação (e comparação com a versão "nunca vende")

Reaproveita `monte_carlo.rodar_monte_carlo` -- o mesmo motor de A-E --
passando `motor=portfolio.simular_carteira_rotativa` e
`motor_kwargs={"aliquota_ganho_capital": ALIQUOTA}` em vez do padrão
(`portfolio.simular_carteira`) -- generalização feita nesta sessão
especificamente para não duplicar o loop de Monte Carlo entre as duas
mecânicas de carteira (DECISOES.md, decisão nº49).

Ao lado, para cada métrica, uma única simulação (não 500 -- a dispersão
Monte Carlo é ~zero também para a versão "nunca vende", verificado desde
E; rodar 500 simulações idênticas só para gerar a mesma linha 500 vezes
seria desperdício de tempo de máquina) com `portfolio.simular_carteira`
usando a mesma máscara/ranking -- a mesma carteira de E, recalculada
aqui só para a comparação lado a lado ficar no mesmo notebook/gráfico,
sem depender de abrir o resultado salvo de outro estudo."""
))

cells.append(nbf.v4.new_code_cell(
"""%%time
cdi_ret_array = benchmarks.retorno_trimestral_cdi().reindex(periodos).to_numpy()

distribuicoes_quota, distribuicoes_valor, ilustrativas = {}, {}, {}
quota_nunca_vende = {}

for m in METRICAS:
    mc = monte_carlo.rodar_monte_carlo(
        dados, mascaras_metrica[m], selecionar_metrica[m],
        n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
        remunerar_caixa_cdi=cdi_ret_array,
        motor=portfolio.simular_carteira_rotativa, motor_kwargs={"aliquota_ganho_capital": ALIQUOTA},
    )
    quotas_mc = metrics.indice_quota_monte_carlo(mc)
    distribuicoes_quota[m] = metrics.agregar_distribuicao_larga(quotas_mc)
    distribuicoes_valor[m] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    ilustrativas[m] = portfolio.simular_carteira_rotativa(
        dados, mascaras_metrica[m], selecionar_metrica[m],
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=True,
        remunerar_caixa_cdi=cdi_ret_array, aliquota_ganho_capital=ALIQUOTA,
    )

    # comparação lado a lado: mesma métrica/máscara/ranking, sem rotação
    comparacao = portfolio.simular_carteira(
        dados, mascaras_metrica[m], selecionar_metrica[m],
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=False,
        remunerar_caixa_cdi=cdi_ret_array,
    )
    quota_nunca_vende[m] = metrics.indice_quota(comparacao.historico)

cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
quota_cdi = (1 + cdi_ret).cumprod()
try:
    ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
    quota_ibov = (1 + ibov_ret).cumprod()
except FileNotFoundError as e:
    print(e)
    ibov_ret, quota_ibov = None, None

print("8 x 500 simulações com rotação + 8 comparações 'nunca vende' concluídas.")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 6.1 Confirmando a hipótese "dispersão zero" da seção 5

Mesma checagem de E: o critério de venda (sair do top-N) é tão
determinístico quanto o de compra, então a rotação não deveria introduzir
nenhuma variação entre seeds."""
))

cells.append(nbf.v4.new_code_cell(
"""for m in METRICAS:
    dq = distribuicoes_quota[m]
    largura_max = (dq["p90"] - dq["p10"]).max()
    print(f"{valuation.METADADOS_METRICA[m]['rotulo']:16s} maior largura p90-p10 entre as 500 sims: {largura_max:.2e}")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 6.2 Giro de carteira e imposto pago (diagnóstico específico de F)

Quantas posições são vendidas por trimestre, em média, e quanto imposto
isso gera ao longo de toda a série (na simulação ilustrativa, N/M do
`config.yaml`) -- a hipótese da seção 5 sobre PEG/FCF Yield terem giro
mais alto é checada diretamente aqui, antes de olhar qualquer resultado
de performance."""
))

cells.append(nbf.v4.new_code_cell(
"""giro = pd.DataFrame({
    valuation.METADADOS_METRICA[m]["rotulo"]: {
        "vendas_medias_por_trimestre": (ilustrativas[m].historico["valor_vendido_bruto_periodo"] > 0).sum() / len(periodos) * cfg["n"],
        "trimestres_com_venda": int((ilustrativas[m].historico["valor_vendido_bruto_periodo"] > 0).sum()),
        "imposto_total_pago_R$": ilustrativas[m].historico["imposto_pago_periodo"].sum(),
        "prejuizo_acumulado_final_R$": ilustrativas[m].historico["prejuizo_acumulado_fim_periodo"].iloc[-1],
    }
    for m in METRICAS
}).T
giro"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 7. Rotação (F) vs. nunca vender (E): rentabilidade acumulada, métrica a métrica

O gráfico que responde diretamente a pergunta da seção 1: para cada
métrica, a linha cheia é a versão com rotação (F) e a linha tracejada
fina é a mesma métrica sem rotação (E, recalculada na seção 6 para a
comparação) -- a diferença entre as duas é inteiramente o efeito de
vender ao sair do top-N e pagar imposto sobre o ganho, com tudo o mais
(métrica, universo, N, M, período) idêntico."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, eixos = plt.subplots(4, 2, figsize=(11, 13), sharex=True)
x = range(len(periodos))
for eixo, m in zip(eixos.flat, METRICAS):
    dq = distribuicoes_quota[m]
    eixo.plot(x, dq["mediana"], color=CORES_METRICA[m], linewidth=1.8, label="F (rotação)")
    eixo.plot(x, quota_nunca_vende[m].values, color=CORES_METRICA[m], linewidth=1.1, linestyle="--", alpha=0.7, label="E (nunca vende)")
    eixo.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=0.9)
    if quota_ibov is not None:
        eixo.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=0.9)
    eixo.set_yscale("log")
    diferenca_final = dq["mediana"].iloc[-1] - quota_nunca_vende[m].iloc[-1]
    eixo.set_title(f"{valuation.METADADOS_METRICA[m]['rotulo']}  (F−E final: {diferenca_final:+.2f}x)", fontsize=8.5, loc="left")
    eixo.tick_params(labelsize=7)
    if m == METRICAS[0]:
        eixo.legend(fontsize=7, loc="upper left")
for eixo in eixos.flat[-2:]:
    eixo.set_xticks(list(x)[::8])
    eixo.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
fig.suptitle("Rotação (F, linha cheia) vs. nunca vender (E, tracejada) -- mesma métrica, mesmo universo", y=1.005, fontsize=10)
fig.tight_layout()
plt.show()"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 8. Blocos de 1 ano: taxa de vitória por métrica

Mesma hierarquia de evidência de A/B/E (blocos de ano-calendário, não
sobrepostos -- decisão nº22), agora também com uma terceira comparação
(vs. a própria versão sem rotação, E) além das duas de sempre (CDI,
Ibovespa)."""
))

cells.append(nbf.v4.new_code_cell(
"""vitorias = []
for m in METRICAS:
    bloco_m = metrics.retornos_por_bloco(distribuicoes_quota[m]["mediana"], 4).set_index("fim")["retorno_anualizado"]
    bloco_e = metrics.retornos_por_bloco(quota_nunca_vende[m], 4).set_index("fim")["retorno_anualizado"]
    bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4).set_index("fim")["retorno_anualizado"]
    comp_cdi = pd.concat([bloco_m, bloco_cdi], axis=1, keys=["metrica", "cdi"]).dropna()
    comp_e = pd.concat([bloco_m, bloco_e], axis=1, keys=["metrica", "e"]).dropna()
    linha = {
        "metrica": valuation.METADADOS_METRICA[m]["rotulo"],
        "vs_cdi": (comp_cdi["metrica"] > comp_cdi["cdi"]).sum(),
        "vs_E_nunca_vende": (comp_e["metrica"] > comp_e["e"]).sum(),
        "n_blocos": len(comp_cdi),
    }
    if quota_ibov is not None:
        bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4).set_index("fim")["retorno_anualizado"]
        comp_ibov = pd.concat([bloco_m, bloco_ibov], axis=1, keys=["metrica", "ibov"]).dropna()
        linha["vs_ibovespa"] = (comp_ibov["metrica"] > comp_ibov["ibov"]).sum()
    vitorias.append(linha)
tabela_vitorias = pd.DataFrame(vitorias).set_index("metrica")

colunas_plot = [c for c in ["vs_cdi", "vs_ibovespa", "vs_E_nunca_vende"] if c in tabela_vitorias.columns]
ax = tabela_vitorias[colunas_plot].plot(
    kind="bar", figsize=(11, 4.5),
    title="Blocos de 1 ano em que a mediana de F (rotação) bateu cada referência",
)
ax.set_ylabel("nº de blocos de 1 ano vencidos")
ax.axhline(tabela_vitorias["n_blocos"].iloc[0] / 2, color="grey", linewidth=0.8, linestyle=":")
ax.set_xticklabels(ax.get_xticklabels(), rotation=35, ha="right", fontsize=8)
for container in ax.containers:
    ax.bar_label(container, fontsize=7, padding=2)
plt.tight_layout()
plt.show()
tabela_vitorias"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 9. Métricas-resumo por métrica de ranking

Mesmas 6 métricas de risco/retorno de A-E, mais duas colunas específicas
de F: imposto total pago (na simulação ilustrativa) e a diferença de CAGR
em relação à mesma métrica sem rotação (E) -- a resposta numérica direta
à pergunta da seção 1. **Não** ordenada por CAGR (mesma razão de sempre,
seção 5/decisão nº8: uma única janela histórica não sustenta uma leitura
de "vencedora")."""
))

cells.append(nbf.v4.new_code_cell(
"""n_trimestres = len(periodos)
linhas = {}
for m in METRICAS:
    quota_mediana = distribuicoes_quota[m]["mediana"]
    ret_periodo = quota_mediana.pct_change()
    dd = metrics.max_drawdown(quota_mediana)
    cagr_m = metrics.cagr(quota_mediana.iloc[0], quota_mediana.iloc[-1], n_trimestres)
    cagr_e = metrics.cagr(quota_nunca_vende[m].iloc[0], quota_nunca_vende[m].iloc[-1], n_trimestres)
    linhas[valuation.METADADOS_METRICA[m]["rotulo"]] = {
        "CAGR (índice de quota)": cagr_m,
        "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
        "Drawdown máximo": dd,
        "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
        "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
        "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_m, dd),
        "Imposto total pago (R$, simulação ilustrativa)": ilustrativas[m].historico["imposto_pago_periodo"].sum(),
        "CAGR F − CAGR E (mesma métrica, sem rotação)": cagr_m - cagr_e,
    }
linhas["CDI"] = {
    "CAGR (índice de quota)": metrics.cagr(1.0, quota_cdi.iloc[-1], n_trimestres),
    "Volatilidade anualizada": metrics.volatilidade_anualizada(cdi_ret),
    "Drawdown máximo": metrics.max_drawdown(quota_cdi),
    "Sharpe (CDI como livre de risco)": np.nan,
    "Sortino (CDI como livre de risco)": np.nan,
    "Calmar (CAGR / |DD máx.|)": np.nan,
    "Imposto total pago (R$, simulação ilustrativa)": np.nan,
    "CAGR F − CAGR E (mesma métrica, sem rotação)": np.nan,
}
if quota_ibov is not None:
    cagr_ibov = metrics.cagr(1.0, quota_ibov.iloc[-1], n_trimestres)
    dd_ibov = metrics.max_drawdown(quota_ibov)
    linhas["Ibovespa"] = {
        "CAGR (índice de quota)": cagr_ibov,
        "Volatilidade anualizada": metrics.volatilidade_anualizada(ibov_ret),
        "Drawdown máximo": dd_ibov,
        "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ibov_ret, cdi_ret),
        "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ibov_ret, cdi_ret),
        "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_ibov, dd_ibov),
        "Imposto total pago (R$, simulação ilustrativa)": np.nan,
        "CAGR F − CAGR E (mesma métrica, sem rotação)": np.nan,
    }
resumo_metricas = pd.DataFrame(linhas).T
resumo_metricas"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 10. Robustez estatística: intervalo de confiança, significância e estabilidade fora da amostra

Como em E, o ranking de F é determinístico -- a dispersão Monte Carlo
(seção 6.1) não é uma fonte de incerteza real, então a robustez de
qualquer CAGR observado aqui não pode vir de "rodar de novo com outra
seed". `src/engine/robustez.py` implementa a alternativa correta para
este caso -- bootstrap de blocos sobre a própria série temporal de
retornos, tratando a amostra histórica observada como uma entre várias
trajetórias possíveis do mesmo processo gerador (ver o docstring do
módulo para o racional completo). Três resultados por métrica:

1. **Intervalo de confiança do CAGR** (bootstrap de blocos, 90%) -- em
   vez de um único número.
2. **Significância pareada vs. CDI e vs. Ibovespa** (bootstrap pareado,
   preservando a correlação temporal entre a estratégia e o benchmark),
   com **correção de Bonferroni** pelas 8 métricas simultâneas -- ver
   `robustez.correcao_bonferroni`.
3. **Estabilidade fora da amostra**: divide os 56 trimestres em duas
   metades (28 + 28, `robustez.dividir_periodos_meio`) e verifica se
   "a métrica bate o benchmark" é a mesma resposta na primeira metade
   (2012Q1-2018Q4) e na segunda (2019Q1-2025Q4) -- não um re-treino de
   parâmetro nenhum (o ranking de F não tem parâmetro ajustável a
   overfitar), mas um teste de estabilidade temporal do resultado
   qualitativo observado."""
))

cells.append(nbf.v4.new_code_cell(
"""primeira_metade, segunda_metade = robustez.dividir_periodos_meio(periodos)
print(f"Primeira metade: {primeira_metade[0]}-{primeira_metade[-1]} ({len(primeira_metade)} trimestres)")
print(f"Segunda metade: {segunda_metade[0]}-{segunda_metade[-1]} ({len(segunda_metade)} trimestres)")

linhas_robustez = []
p_valores_cdi, p_valores_ibov = {}, {}
for m in METRICAS:
    rotulo = valuation.METADADOS_METRICA[m]["rotulo"]
    quota_mediana = distribuicoes_quota[m]["mediana"]
    ret_estrategia = quota_mediana.pct_change().dropna()

    ic_cagr = robustez.intervalo_confianca_cagr(ret_estrategia)
    teste_cdi = robustez.teste_bootstrap_vs_benchmark(ret_estrategia, cdi_ret.reindex(ret_estrategia.index))
    p_valores_cdi[rotulo] = teste_cdi["p_valor_unilateral"]

    linha = {
        "metrica": rotulo,
        "cagr_pontual": ic_cagr["cagr_pontual"],
        "cagr_ic90_inferior": ic_cagr["ic_inferior"],
        "cagr_ic90_superior": ic_cagr["ic_superior"],
        "diferenca_cagr_vs_cdi": teste_cdi["diferenca_cagr_pontual"],
        "p_valor_unilateral_vs_cdi_bruto": teste_cdi["p_valor_unilateral"],
    }
    if quota_ibov is not None:
        teste_ibov = robustez.teste_bootstrap_vs_benchmark(ret_estrategia, ibov_ret.reindex(ret_estrategia.index))
        p_valores_ibov[rotulo] = teste_ibov["p_valor_unilateral"]
        linha["diferenca_cagr_vs_ibovespa"] = teste_ibov["diferenca_cagr_pontual"]
        linha["p_valor_unilateral_vs_ibovespa_bruto"] = teste_ibov["p_valor_unilateral"]

    # fora da amostra: qualitativo (bate/não bate) em cada metade
    for rotulo_metade, periodos_metade in [("primeira_metade", primeira_metade), ("segunda_metade", segunda_metade)]:
        cagr_metrica_metade = metrics.cagr(
            quota_mediana.loc[periodos_metade[0]], quota_mediana.loc[periodos_metade[-1]], len(periodos_metade)
        )
        quota_cdi_metade = quota_cdi.loc[periodos_metade] / quota_cdi.loc[periodos_metade[0]]
        cagr_cdi_metade = metrics.cagr(quota_cdi_metade.iloc[0], quota_cdi_metade.iloc[-1], len(periodos_metade))
        linha[f"cagr_{rotulo_metade}"] = cagr_metrica_metade
        linha[f"bate_cdi_{rotulo_metade}"] = bool(cagr_metrica_metade > cagr_cdi_metade)
    linha["estavel_vs_cdi_entre_metades"] = linha["bate_cdi_primeira_metade"] == linha["bate_cdi_segunda_metade"]

    linhas_robustez.append(linha)

correcao_cdi = robustez.correcao_bonferroni(p_valores_cdi)
for linha in linhas_robustez:
    linha["p_valor_ajustado_vs_cdi_bonferroni"] = correcao_cdi[linha["metrica"]]["p_valor_ajustado"]
if p_valores_ibov:
    correcao_ibov = robustez.correcao_bonferroni(p_valores_ibov)
    for linha in linhas_robustez:
        linha["p_valor_ajustado_vs_ibovespa_bonferroni"] = correcao_ibov[linha["metrica"]]["p_valor_ajustado"]

tabela_robustez = pd.DataFrame(linhas_robustez).set_index("metrica")
tabela_robustez"""
))

cells.append(nbf.v4.new_markdown_cell(
"""**Como ler esta tabela**: `p_valor_ajustado_vs_cdi_bonferroni` abaixo de
0,05 é a barra para chamar a vantagem sobre o CDI de "robusta" já
considerando que 8 métricas foram testadas simultaneamente (decisão
nº49) -- comparar com o p-valor bruto mostra o quanto a correção muda a
conclusão. `estavel_vs_cdi_entre_metades = True` significa que a mesma
resposta qualitativa ("bate o CDI" ou "não bate") se manteve nas duas
metades da série -- `False` é um sinal de que o resultado do período
completo pode estar sendo carregado por uma única metade da história, não
por um efeito consistente ao longo de toda a amostra."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 11. DCF e NAV: mesma lacuna de E

As mesmas duas métricas ficam pendentes aqui pelo mesmo motivo de E (ver
seção 10 do notebook de E e `DECISOES.md`, decisões nº42/nº43) -- nenhuma
diferença introduzida pela rotação nessa lacuna, que é de dado de origem,
não de mecânica de carteira."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 12. O que este notebook mostra, e o que ele deliberadamente não decide

Oito backtests de ranking fundamentalista com rotação e imposto de ganho
de capital, comparados diretamente com a versão "nunca vende" (E) e com
os dois benchmarks de sempre -- com intervalo de confiança e correção de
comparação múltipla, porque nem mesmo o bootstrap de blocos transforma
uma única amostra histórica de 14 anos em algo tão conclusivo quanto 500
sorteios independentes seriam (decisão nº5, janelas sobrepostas/período
único não são N observações independentes). Assim como em E, não deve
sair desta rodada uma afirmação de "rotação vence" ou "buy-and-hold
vence" de forma geral -- apenas o que se observou, com sua incerteza
explicitada, nesta amostra específica do mercado brasileiro.

## 13. Próximos passos (não implementados neste notebook)

- Exportado para `results/F_rotacao_valuation/v1/` -- mesmo schema
  "longo" de E, com as tabelas adicionais desta rodada (giro/imposto,
  robustez estatística) e `interface.html` com 10 abas (8 reais + DCF/NAV
  pendentes), reaproveitando o mesmo template compartilhado.
- A mesma bateria de robustez (bootstrap de blocos + correção de
  Bonferroni + estabilidade fora da amostra) também foi aplicada
  retroativamente ao Estudo E -- ver `results/E_ranking_valuation/v1/
  robustez_metricas.csv` e DECISOES.md, decisão nº49, para os números.
- DT_RECEB (alinhamento da data de recebimento de dividendo, em vez da
  data de pagamento, no cálculo de reinvestimento) fica para quando o
  painel de origem (`brazilian_financial_database`) publicar a coluna --
  pedido já em andamento na sessão em que E e F foram desenhados, fora do
  escopo deste notebook."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/F_rotacao_valuation", exist_ok=True)
with open("cases/F_rotacao_valuation/F_backtests.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook F escrito.")
