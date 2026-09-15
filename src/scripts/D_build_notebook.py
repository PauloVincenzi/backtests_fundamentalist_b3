"""Gera cases/D_aleatorio_timing_valuation/D_backtests.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""# Estudo D — Aleatório com timing de mercado (barato vs. caro)

## 1. Motivação e pergunta de pesquisa

Este notebook repete o procedimento do Estudo A (sorteio uniforme, N
ativos por trimestre, aporte M, sem custo de transação, dividendos
reinvestidos) acrescentando **uma condição de timing de mercado**: em
vez de comprar todo trimestre, o motor só compra quando o mercado como
um todo está classificado **"barato"**. Nos trimestres classificados
**"caro"**, o valor que seria investido naquele trimestre fica em caixa,
rendendo CDI, até o próximo trimestre "barato" (podendo compor por vários
trimestres seguidos se o mercado ficar "caro" por um tempo).

A pergunta que D responde: **esperar por um mercado "barato" antes de
comprar melhora o resultado do sorteio aleatório, em relação a comprar
todo trimestre (baseline A)?** D ainda é aleatório na escolha de *quais*
ativos comprar -- a única coisa nova é *quando* comprar. As mesmas
premissas fixadas de A continuam valendo sem exceção: N é aporte novo,
deslistagem é perda total, dividendos são reinvestidos, sem custo de
transação, 500 simulações Monte Carlo."""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 1.1 Como "mercado barato" é definido

A classificação usa uma medida agregada de valuation fundamentalista do
próprio universo elegível -- não o nível do Ibovespa (um índice de
**preço**, sem nenhuma informação de quanto lucro sustenta aquele preço)
nem a taxa Selic isolada (mede só o custo de oportunidade da renda fixa,
não diz nada sobre se as ações estão descontadas frente a esse custo).

O sinal combina as duas ideias numa métrica só, o **spread de prêmio de
risco de ações**:

1. **Earnings yield mediano** (`1/P_L`) do universo elegível do
   trimestre, só entre empresas lucrativas (`P_L` conhecido e positivo --
   `src/engine/timing.earnings_yield_mediano`).
2. **CDI anualizado** do próprio trimestre.
3. **Spread = earnings yield − CDI anualizado** -- alto quando as ações
   pagam bem mais que a renda fixa (barato), baixo ou negativo quando
   pagam pouco mais, ou menos, que a renda fixa (caro).
4. **"Barato"** = o spread do trimestre está acima da **mediana
   expansível e estritamente anterior** desse mesmo spread -- nunca um
   valor de referência fixo digitado à mão, e sempre point-in-time-seguro
   (o limiar de um trimestre nunca usa informação de trimestres
   futuros). Mesma filosofia do corte por mediana do Estudo C (`DECISOES.md`,
   decisão nº37), aplicada agora no tempo em vez de entre empresas.

Ver `src/engine/timing.py` e `DECISOES.md`, decisão nº40, para a
discussão completa (inclusive por que Ibovespa e Selic isolados foram
descartados)."""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "D_aleatorio_timing_valuation") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, timing, viz

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
COR_D = viz.cor_estudo("D")
COR_A = viz.cor_estudo("A")
cfg"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 3. Série de spread e classificação barato/caro

A série de spread é calculada desde `periodo_inicio_serie_spread`
(2010Q1, o começo do painel) -- mais longa que o backtest em si -- para
dar uma base de histórico ao corte expansível antes da primeira decisão
real de compra. O backtest do Estudo D só *começa* em `periodo_inicio`
(2014Q1): os 8 trimestres anteriores (2012Q1-2013Q4) entram só para
formar o limiar inicial, nunca como trimestres investidos."""
))

cells.append(nbf.v4.new_code_cell(
"""painel = data_io.load_painel()
periodos_spread = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio_serie_spread"] <= p <= cfg["periodo_fim"])
serie_spread = timing.construir_serie_spread(painel, periodos_spread, universe.universo_elegivel)
classificacao = timing.classificar_mercado_barato(serie_spread["spread"])

periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
classificacao_estudo = classificacao.loc[periodos]
print(f"{len(periodos)} periodos de backtest ({periodos[0]} a {periodos[-1]})")
print(f"nao classificaveis dentro da janela do estudo: {classificacao_estudo.isna().sum()}")
print(f"'barato': {(classificacao_estudo == True).sum()} | 'caro': {(classificacao_estudo == False).sum()}")"""
))

cells.append(nbf.v4.new_code_cell(
"""fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
x = range(len(periodos_spread))
ax1.plot(x, serie_spread["earnings_yield"].values, color=COR_D, linewidth=1.8, label="Earnings yield mediano (1/P_L)")
ax1.plot(x, serie_spread["cdi_anualizado"].values, color=viz.COR_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK, linestyle=viz.ESTILO_LINHA_CDI, label="CDI anualizado")
ax1.set_ylabel("taxa anualizada")
ax1.set_title("Earnings yield do universo elegível vs. CDI -- a base do sinal de timing de D")
ax1.legend(loc="upper right", fontsize=8)

limiar = serie_spread["spread"].shift(1).expanding().median()
ax2.plot(x, serie_spread["spread"].values, color="#5b6270", linewidth=1.2, label="spread (earnings yield − CDI)")
ax2.plot(x, limiar.values, color="#5b6270", linewidth=1.0, linestyle=":", label="limiar (mediana expansível anterior)")
barato_bool = (classificacao == True).reindex(periodos_spread).fillna(False).values
ax2.fill_between(x, ax2.get_ylim()[0], ax2.get_ylim()[1], where=barato_bool, color=COR_D, alpha=0.12, step="mid", label="classificado \\"barato\\"")
ax2.axhline(0, color="#c9cdd6", linewidth=0.8)
ax2.set_ylabel("spread")
ax2.legend(loc="lower left", fontsize=8)

ax2.set_xticks(list(x)[::4]); ax2.set_xticklabels([periodos_spread[i] for i in x][::4], rotation=45, ha="right")
fig.tight_layout()
plt.show()"""
))

cells.append(nbf.v4.new_markdown_cell(
"""O sinal responde de forma sensata ao ciclo de juros: 2014-2016 (Selic em
alta, pós-crise) fica sempre "caro"; 2018-2021 (Selic em queda, mínimas
históricas durante a pandemia) fica majoritariamente "barato"; 2023
(Selic de volta a dois dígitos) volta a "caro". A faixa sombreada mostra
quando o Estudo D efetivamente compra; fora dela, o aporte do trimestre
vira caixa remunerado a CDI."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""### 3.1 Cobertura de `P_L` no universo elegível

Mesmo espírito da seção 3.1 dos notebooks de A e C: antes de usar uma
coluna do painel como sinal, medir quanta gente ela realmente cobre.
`P_L` está bem mais presente que `DIVIDEND_YIELD` (usado em C) a partir
de 2012, mas também começa em ~0% nos primeiros anos do painel -- por
isso o corte de `periodo_inicio_serie_spread` na prática só passa a valer
alguma coisa a partir de 2012Q1."""
))

cells.append(nbf.v4.new_code_cell(
"""cobertura_pl = []
for periodo in periodos_spread:
    uni = universe.universo_elegivel(painel, periodo)
    pl_validos = uni["P_L"][(uni["P_L"].notna()) & (uni["P_L"] > 0)] if "P_L" in uni.columns else pd.Series(dtype=float)
    cobertura_pl.append({"periodo": periodo, "elegivel_em_A": len(uni), "com_P_L_valido": len(pl_validos)})
cobertura_pl = pd.DataFrame(cobertura_pl).set_index("periodo")
cobertura_pl["cobertura_pct"] = cobertura_pl["com_P_L_valido"] / cobertura_pl["elegivel_em_A"]
cobertura_pl["ano"] = [p[:4] for p in cobertura_pl.index]
cobertura_pl.groupby("ano")["cobertura_pct"].mean().apply(lambda v: f"{v:.0%}").rename("cobertura media de P_L valido (elegivel em A)")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 4. Hipótese esperada (antes de rodar o Monte Carlo de D)

Registrando por escrito, antes de ver qualquer resultado agregado, para
não reescrever a narrativa depois de olhar os números (ver `DECISOES.md`,
decisão nº8):

- **Não esperamos que D bata o CAGR de A de forma confiável.** Market
  timing baseado em valuation é um sinal historicamente fraco e ruidoso
  -- a literatura de finanças é dividida sobre se ele funciona de forma
  consistente, mesmo com dados de mercados mais líquidos e mais longos
  que os 12 anos aqui disponíveis. D fica fora do mercado acionário em
  ~metade dos trimestres (a classificação real, seção 3, saiu bem
  equilibrada); num período em que a bolsa brasileira teve trechos de
  alta forte, abrir mão de metade da exposição tende a custar retorno
  absoluto, mesmo que o timing esteja "certo" em algum sentido
  fundamentalista.
- **Esperamos volatilidade menor em D que em A** -- por construção: metade
  do tempo (aproximadamente) o capital está em CDI, um ativo de
  volatilidade muito mais baixa que ações. Drawdown máximo também deve
  ser menor ou igual ao de A, mas isso não é garantido por construção (o
  sinal de valuation não tem nenhum compromisso de coincidir com os
  piores trimestres de queda de preço -- só com trimestres "caros" pelo
  critério fundamentalista).
- **Sharpe/Sortino/Calmar de D podem ficar competitivos com A mesmo se o
  CAGR for menor** -- numerador (retorno em excesso ao CDI) e
  denominador (volatilidade/drawdown) encolhem juntos; se o timing
  captura algum sinal real, o retorno ajustado ao risco é onde isso
  deveria aparecer primeiro, não necessariamente no CAGR bruto.
- **Ressalva sobre poder estatístico** (`DECISOES.md`, decisão nº5): a
  classificação barato/caro muda em blocos de vários trimestres
  seguidos (regimes de juros), não trimestre a trimestre -- na prática
  os 48 trimestres do estudo correspondem a só um punhado de regimes
  "barato"/"caro" independentes (visível na seção 3), não 48
  observações independentes. Qualquer leitura de "D bateu/perdeu de A"
  deve ser vista como uma ou duas repetições de um experimento, não uma
  amostra grande."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 5. Monte Carlo: D (com timing) vs. A (mesma janela, sempre investido)

A comparação precisa ser na **mesma janela de tempo** (2014Q1-2025Q4) --
os resultados já publicados de A cobrem 2010Q1-2025Q4, uma janela maior,
que não seria uma comparação justa. Por isso A é recalculado aqui
restrito ao mesmo período de D; é o mesmo universo elegível de sempre
(`universe.universo_elegivel`), sem nenhuma lógica nova.

Para D, a máscara de universo do motor fica **vazia** em todo trimestre
classificado "caro" (ou não classificável) -- com o universo vazio,
`selection.selecionar_aleatorio` devolve zero selecionados e o motor cai
no mecanismo já existente de caixa ocioso (usado em B/C como caso raro de
borda; aqui é a regra, não a exceção). O parâmetro novo
`remunerar_caixa_cdi` faz esse caixa render CDI em vez de ficar parado
sem remuneração -- ver `DECISOES.md`, decisão nº40."""
))

cells.append(nbf.v4.new_code_cell(
"""%%time
dados = portfolio.construir_dados_vetorizados(painel, periodos)

universos_A = universe.construir_universos(painel, periodos, universe.universo_elegivel)
mascara_A = portfolio.construir_mascara_universo(dados, universos_A)

universo_vazio_modelo = universe.universo_elegivel(painel, periodos[0]).iloc[0:0]
def obter_universo_D(painel, periodo):
    barato = classificacao_estudo.get(periodo)
    return universe.universo_elegivel(painel, periodo) if barato is True else universo_vazio_modelo
universos_D = universe.construir_universos(painel, periodos, obter_universo_D)
mascara_D = portfolio.construir_mascara_universo(dados, universos_D)

cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
cdi_ret_array = cdi_ret.to_numpy()

mc_A = monte_carlo.rodar_monte_carlo(
    dados, mascara_A, selection.selecionar_aleatorio,
    n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
)
mc_D = monte_carlo.rodar_monte_carlo(
    dados, mascara_D, selection.selecionar_aleatorio,
    n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
    remunerar_caixa_cdi=cdi_ret_array,
)

distribuicoes_quota = {
    "A (mesma janela)": metrics.agregar_distribuicao_larga(metrics.indice_quota_monte_carlo(mc_A)),
    "D (timing)": metrics.agregar_distribuicao_larga(metrics.indice_quota_monte_carlo(mc_D)),
}
distribuicoes_valor = {
    "A (mesma janela)": monte_carlo.agregar_distribuicao(mc_A, coluna="valor_carteira"),
    "D (timing)": monte_carlo.agregar_distribuicao(mc_D, coluna="valor_carteira"),
}
ilustrativa_D = portfolio.simular_carteira(
    dados, mascara_D, selection.selecionar_aleatorio,
    n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=True,
    remunerar_caixa_cdi=cdi_ret_array,
)

quota_cdi = (1 + cdi_ret).cumprod()
try:
    ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
    quota_ibov = (1 + ibov_ret).cumprod()
except FileNotFoundError as e:
    print(e)
    ibov_ret, quota_ibov = None, None

print(f"2 x {cfg['n_sims']} simulações concluídas.")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 6. D vs. A: rentabilidade acumulada"""
))

cells.append(nbf.v4.new_code_cell(
"""CORES_SERIE = {"A (mesma janela)": COR_A, "D (timing)": COR_D}
fig, ax = plt.subplots(figsize=(11, 6.5))
x = range(len(periodos))
for nome in ["A (mesma janela)", "D (timing)"]:
    dist = distribuicoes_quota[nome]
    ax.fill_between(x, dist["p10"], dist["p90"], alpha=0.15, color=CORES_SERIE[nome])
    ax.plot(x, dist["mediana"], color=CORES_SERIE[nome], linewidth=2.0, label=f"{nome} (mediana + faixa p10-p90)")
ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="CDI")
if quota_ibov is not None:
    ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="Ibovespa")
ax.set_yscale("log")
ax.set_xticks(list(x)[::4]); ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel(f"Índice de rentabilidade acumulada (base = 1,0 em {periodos[0]}, escala log)")
ax.set_title(f"Estudo D — timing de valuation vs. A na mesma janela (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre, 500 sims cada)")

x_fim = list(x)[-1]
entradas = [
    {"x": x_fim, "y": distribuicoes_quota[n]["mediana"].iloc[-1], "cor": CORES_SERIE[n], "texto": f"{distribuicoes_quota[n]['mediana'].iloc[-1] - 1:+.0%}"}
    for n in ["A (mesma janela)", "D (timing)"]
]
entradas.append({"x": x_fim, "y": quota_cdi.iloc[-1], "cor": viz.COR_CDI, "texto": f"{quota_cdi.iloc[-1] - 1:+.0%}"})
if quota_ibov is not None:
    entradas.append({"x": x_fim, "y": quota_ibov.iloc[-1], "cor": viz.COR_IBOVESPA, "texto": f"{quota_ibov.iloc[-1] - 1:+.0%}"})
viz.rotular_extremidades(ax, entradas)
ax.legend(loc="upper left", fontsize=8)
fig.tight_layout()
plt.show()"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 7. Blocos de 1 ano: taxa de vitória"""
))

cells.append(nbf.v4.new_code_cell(
"""vitorias = []
for nome in ["A (mesma janela)", "D (timing)"]:
    bloco_serie = metrics.retornos_por_bloco(distribuicoes_quota[nome]["mediana"], 4).set_index("fim")["retorno_anualizado"]
    bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4).set_index("fim")["retorno_anualizado"]
    comp_cdi = pd.concat([bloco_serie, bloco_cdi], axis=1, keys=["serie", "cdi"]).dropna()
    linha = {"serie": nome, "vs_cdi": (comp_cdi["serie"] > comp_cdi["cdi"]).sum(), "n_blocos": len(comp_cdi)}
    if quota_ibov is not None:
        bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4).set_index("fim")["retorno_anualizado"]
        comp_ibov = pd.concat([bloco_serie, bloco_ibov], axis=1, keys=["serie", "ibov"]).dropna()
        linha["vs_ibovespa"] = (comp_ibov["serie"] > comp_ibov["ibov"]).sum()
    vitorias.append(linha)
tabela_vitorias = pd.DataFrame(vitorias).set_index("serie")

n_blocos_ref = int(tabela_vitorias["n_blocos"].iloc[0])
ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
    kind="bar", figsize=(8, 4.5), color=[viz.COR_CDI, viz.COR_IBOVESPA][:tabela_vitorias.shape[1] - 1],
    title=f"Blocos de 1 ano (de {n_blocos_ref}) em que a mediana bateu cada benchmark",
)
ax.set_ylabel("nº de blocos de 1 ano vencidos")
ax.axhline(n_blocos_ref / 2, color="grey", linewidth=0.8, linestyle=":")
ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
for container in ax.containers:
    ax.bar_label(container, fontsize=8, padding=2)
plt.tight_layout()
plt.show()
tabela_vitorias"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 8. Quanto tempo D fica investido vs. em caixa

Específico de D -- não existe equivalente em A/B/C, onde o motor está
sempre tentando comprar todo trimestre. Mostra a fração acumulada de
trimestres "barato" (investido) vs. "caro" (caixa rendendo CDI) ao longo
do próprio backtest, e o total de juro de CDI acumulado pelo caixa
ocioso na simulação ilustrativa."""
))

cells.append(nbf.v4.new_code_cell(
"""fracao_investido = (classificacao_estudo == True).expanding().mean()
fig, ax = plt.subplots(figsize=(11, 4))
ax.plot(x, fracao_investido.values, color=COR_D, linewidth=2.0)
ax.axhline(0.5, color="grey", linewidth=0.8, linestyle=":")
ax.set_ylim(0, 1)
ax.set_xticks(list(x)[::4]); ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel("fração acumulada de trimestres \\"barato\\" (investido)")
ax.set_title("Estudo D — fração do tempo investido em ações (acumulada) vs. em caixa")
fig.tight_layout()
plt.show()

juros_total = ilustrativa_D.historico["juros_caixa_periodo"].sum()
trimestres_caro = int((classificacao_estudo == False).sum())
print(f"trimestres 'barato' (investido): {int((classificacao_estudo == True).sum())} de {len(periodos)}")
print(f"trimestres 'caro' (caixa rendendo CDI): {trimestres_caro} de {len(periodos)}")
print(f"juro de CDI total recebido pelo caixa ocioso, na simulacao ilustrativa (M=1): R$ {juros_total:,.4f}")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 9. Métricas-resumo

Mesmas 6 métricas de A, B e C (CAGR, volatilidade anualizada, drawdown
máximo, Sharpe, Sortino, Calmar -- ver `DECISOES.md`, sessão 4, decisão
nº15), D e A (mesma janela) lado a lado, mais CDI e Ibovespa como
referência."""
))

cells.append(nbf.v4.new_code_cell(
"""n_trimestres = len(periodos)
linhas = {}
for nome in ["A (mesma janela)", "D (timing)"]:
    quota_mediana = distribuicoes_quota[nome]["mediana"]
    ret_periodo = quota_mediana.pct_change()
    dd = metrics.max_drawdown(quota_mediana)
    cagr_serie = metrics.cagr(quota_mediana.iloc[0], quota_mediana.iloc[-1], n_trimestres)
    linhas[nome] = {
        "CAGR (índice de quota)": cagr_serie,
        "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
        "Drawdown máximo": dd,
        "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
        "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
        "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_serie, dd),
    }
linhas["CDI"] = {
    "CAGR (índice de quota)": metrics.cagr(1.0, quota_cdi.iloc[-1], n_trimestres),
    "Volatilidade anualizada": metrics.volatilidade_anualizada(cdi_ret),
    "Drawdown máximo": metrics.max_drawdown(quota_cdi),
    "Sharpe (CDI como livre de risco)": np.nan,
    "Sortino (CDI como livre de risco)": np.nan,
    "Calmar (CAGR / |DD máx.|)": np.nan,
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
    }
resumo_D = pd.DataFrame(linhas).T
resumo_D"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 10. O que este notebook mostra, e o que ele deliberadamente não decide

Um backtest aleatório condicionado a um sinal de timing de mercado
(earnings yield do universo elegível menos CDI, cortado pela própria
mediana expansível), comparado a A na mesma janela de tempo e aos mesmos
dois benchmarks de sempre. Como já esperado na seção 4, este resultado
não deve ser lido como prova de que timing de valuation funciona ou não
funciona no mercado brasileiro -- com só um punhado de regimes
barato/caro independentes em 12 anos de dados, uma única rodada não tem
poder estatístico para isso. O que fica estabelecido: o motor generaliza
para uma condição de timing (não só filtros de composição de universo
como B/C), reaproveitando o mecanismo de caixa ocioso já existente e
somando a ele remuneração de CDI -- sem nenhuma mudança em
`selection.py`, e com uma mudança mínima e opcional em `portfolio.py`
que não altera A/B/C.

## 11. Próximos passos (não implementados neste notebook)

- Este resultado é exportado para `results/D_aleatorio_timing_valuation/v1/`
  -- `resumo_D.parquet`/`.csv`, `equity_curve.parquet`/`.csv`,
  `auditoria_trimestral.csv` (agora com a coluna `juros_caixa_periodo`),
  os gráficos desta análise em `graficos/`, `interface.html` (1 aba,
  com o rótulo "Barato"/"Caro" por trimestre) e `config_usado.json`.
- D fecha, junto com A, B e C, a família de estudos "aleatório com algum
  filtro/condição sobreposta" -- nenhum deles usa um critério de seleção
  fundamentalista de verdade dentro do sorteio. Os próximos estudos (E em
  diante, se e quando chegar a vez) podem introduzir isso -- ex. um
  valuation simples como critério de *seleção* (top-N por P/L), não só de
  *timing* (quando comprar) -- ver README.md, "Escada de estudos"."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/D_aleatorio_timing_valuation", exist_ok=True)
with open("cases/D_aleatorio_timing_valuation/D_backtests.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook D escrito.")
