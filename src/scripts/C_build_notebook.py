"""Gera cases/C_crescimento_vs_dividendos/C_backtests.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""# Estudo C — Crescimento vs. Dividendos

## 1. Motivação e pergunta de pesquisa

Este notebook repete o procedimento do Estudo A (sorteio uniforme, aporte
trimestral M, N ativos por trimestre, sem custo de transação, dividendos
reinvestidos) restringindo o universo elegível a **dois buckets de estilo
por período**: `Crescimento` e `Dividendos`, um de cada vez -- a mesma
estrutura de B (`cases/B_aleatorio_setorial/`), só que com 2 sub-backtests
em vez de 10.

A classificação usa o `DIVIDEND_YIELD` (TTM) do próprio período como
proxy única de estilo, com corte pela **mediana entre as empresas
pagadoras daquele trimestre** -- não um valor de referência fixo (ex.
"DY > 4%"): um número absoluto não é point-in-time-seguro da mesma forma
(o que é "yield alto" muda com o nível de juros do período) e exigiria um
corte arbitrário sem base nos dados. `Dividendos` = paga dividendo e está
na metade de cima dos pagadores daquele trimestre; `Crescimento` = tem
`DIVIDEND_YIELD` conhecido e está fora desse critério (inclui yield zero
conhecido). Ver `universe.classificar_crescimento_dividendos` e
`DECISOES.md`, decisão nº37.

A pergunta que C responde: **separar por estilo de dividendo muda o
resultado do sorteio aleatório, para melhor ou para pior, em relação ao
baseline A?** Como em B, C ainda é aleatório dentro de cada bucket -- não
há nenhum critério de valuation, só o estilo já filtra o universo. As
mesmas premissas fixadas de A e B valem aqui sem exceção: N é aporte novo
por trimestre, deslistagem é perda total, dividendos são reinvestidos,
sem custo de transação, 500 simulações Monte Carlo por bucket."""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 1.1 Uma diferença importante em relação a A e B: nem toda empresa é classificável

Em A, o universo elegível exige negociabilidade + dado fundamentalista
utilizável (preço). Em B, mais um filtro de setor -- mas todo setor é
conhecido (o mapeamento setorial cobre praticamente 100% do universo
elegível). Em C, o filtro adicional é `DIVIDEND_YIELD` conhecido -- e
essa coluna está **ausente para uma fração grande do universo elegível**
na maior parte da série, medido na seção 3.1. Uma empresa sem
`DIVIDEND_YIELD` naquele trimestre não entra em nenhum dos dois buckets
(nem em `Crescimento` por padrão) -- fica de fora de C inteiro naquele
trimestre, só nele. É a mesma disciplina já usada para dado
fundamentalista ausente em A (`DECISOES.md`, decisão nº10/nº19), agora
aplicada à variável de corte de C."""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "C_crescimento_vs_dividendos") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, viz

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
BUCKETS = cfg["buckets"]
CORES_BUCKET = dict(zip(BUCKETS, viz.PALETA_CATEGORICA_LARGA))
cfg"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 3. Painel + matrizes vetorizadas (calculado 1x, reaproveitado pelos 2 buckets)

`periodo_inicio` é `2011Q4`, não `2010Q1` como em A e B --
`DIVIDEND_YIELD` é 100% ausente no painel antes disso (ver seção 3.1);
rodar C a partir de 2010Q1 deixaria os dois buckets vazios nos primeiros
7 trimestres, sem nenhuma informação real por trás. A matriz `[período x
ativo]` de preços/dividendos é a mesma para os 2 buckets; o que muda é só
a **máscara de universo elegível** (`universe.universo_elegivel_por_bucket`,
que exige negociabilidade + dado fundamentalista utilizável + estilo
conhecido)."""
))

cells.append(nbf.v4.new_code_cell(
"""painel = data_io.load_painel()
periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
dados = portfolio.construir_dados_vetorizados(painel, periodos)
print(f"{len(periodos)} periodos ({periodos[0]} a {periodos[-1]}), {len(dados.tickers)} ativos no painel completo")

mascaras_bucket = {}
for bucket in BUCKETS:
    def obter_universo_bucket(painel, periodo, bucket=bucket):
        return universe.universo_elegivel_por_bucket(painel, periodo, bucket)
    universos = universe.construir_universos(painel, periodos, obter_universo_bucket)
    mascaras_bucket[bucket] = portfolio.construir_mascara_universo(dados, universos)
print(f"{len(BUCKETS)} mascaras de universo por bucket calculadas.")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 3.1 Cobertura de `DIVIDEND_YIELD`: quanto do universo elegível de A é classificável em C

Mesmo espírito da seção 3.1 do notebook de A (lá, cobertura de dado
fundamentalista em geral; aqui, cobertura da variável específica que C
usa para separar estilo). O gráfico mostra, por trimestre, quantas
empresas do universo elegível de A caem em `Crescimento`, em `Dividendos`,
ou ficam **não classificáveis** (`DIVIDEND_YIELD` ausente) -- a área
não classificável não é um resíduo pequeno, é frequentemente a **maior**
das três fatias, especialmente antes de 2020 (ver tabela abaixo). Isso
não invalida o estudo -- os dois buckets ainda são comparáveis entre si e
contra A -- mas qualquer leitura de "Crescimento tem X empresas" precisa
vir acompanhada de "de um universo elegível de A que era bem maior"."""
))

cells.append(nbf.v4.new_code_cell(
"""cobertura = []
for periodo in periodos:
    universo_a = universe.universo_elegivel(painel, periodo)
    classe = universe.classificar_crescimento_dividendos(universo_a)
    cobertura.append({
        "periodo": periodo,
        "elegivel_em_A": len(universo_a),
        "Crescimento": int((classe == "Crescimento").sum()),
        "Dividendos": int((classe == "Dividendos").sum()),
        "Nao_classificavel": int(classe.isna().sum()),
    })
cobertura = pd.DataFrame(cobertura).set_index("periodo")
cobertura["cobertura_dy_pct"] = 1 - cobertura["Nao_classificavel"] / cobertura["elegivel_em_A"]

x = range(len(periodos))
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.stackplot(
    x,
    cobertura["Crescimento"], cobertura["Dividendos"], cobertura["Nao_classificavel"],
    colors=[CORES_BUCKET["Crescimento"], CORES_BUCKET["Dividendos"], "#c9cdd6"],
    labels=["Crescimento", "Dividendos", "Não classificável (DIVIDEND_YIELD ausente)"],
    alpha=0.85,
)
ax.set_xticks(list(x)[::4]); ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel("nº de empresas do universo elegível de A")
ax.set_title("Composição do universo elegível de A: Crescimento vs. Dividendos vs. não classificável")
ax.legend(loc="upper left", fontsize=8)
fig.tight_layout()
plt.show()

cobertura["ano"] = [p[:4] for p in cobertura.index]
cobertura.groupby("ano")["cobertura_dy_pct"].mean().apply(lambda v: f"{v:.0%}").rename("cobertura media de DIVIDEND_YIELD")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""A cobertura sobe de forma persistente ao longo da série (de ~30-40% em
2012-2019 para ~60-70% a partir de 2020), mas nunca chega perto de 100%
em nenhum ano -- consistente com o achado de `DECISOES.md`, decisão
nº37, que corrigiu uma estimativa anterior otimista demais. Os dois
buckets, quando classificáveis, saem sempre com tamanho parecido entre si
(a mediana é recalculada a cada trimestre, então a divisão nunca fica
muito desbalanceada -- ver mínimos/máximos abaixo)."""
))

cells.append(nbf.v4.new_code_cell(
"""pd.DataFrame({
    "min": {b: int(mascaras_bucket[b].sum(axis=1).min()) for b in BUCKETS},
    "max": {b: int(mascaras_bucket[b].sum(axis=1).max()) for b in BUCKETS},
    "distintos_no_periodo_todo": {b: int(mascaras_bucket[b].any(axis=0).sum()) for b in BUCKETS},
})"""
))

cells.append(nbf.v4.new_markdown_cell(
"""**Sobre N maior que o universo disponível** (mecanismo detalhado nos
notebooks de A e B, decisão nº35): o menor bucket em qualquer trimestre
tem 35 empresas -- bem acima do `N=10` do `config.yaml` -- então o
`min(N, disponível)` de `selection.selecionar_aleatorio` praticamente não
é acionado aqui, ao contrário de B (onde setores pequenos tinham só 2-8
ativos). O mecanismo continua ativo e seguro por design (nenhum código
novo precisou ser escrito para C), só não é uma característica central
da leitura deste estudo como foi em B."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 4. Hipótese esperada (antes de rodar o Monte Carlo dos 2 buckets)

Registrando por escrito, antes de ver qualquer resultado agregado, para
não reescrever a narrativa depois de olhar os números (ver `DECISOES.md`,
decisão nº8):

- **Não esperamos que nenhum dos dois buckets bata o CDI/Ibovespa de
  forma sistemática só por ser "Dividendos" ou "Crescimento"** -- dentro
  de cada bucket o sorteio continua aleatório, sem nenhum critério de
  valuation ou qualidade. Se um bucket aparecer sistematicamente acima do
  outro, a primeira leitura deve ser "esse recorte de estilo carregou um
  viés de setor/tamanho não controlado", não "esse estilo é melhor
  estrategicamente".
- **Esperamos que `Dividendos` tenha volatilidade um pouco menor que
  `Crescimento`** -- empresas que pagam dividendo consistente e estão
  acima da mediana de yield tendem, como classe, a ser mais maduras/
  estáveis que a média do universo elegível -- mas essa é uma
  característica típica do proxy, não uma vantagem de retorno esperada.
- **Esperamos que a fração alta de "não classificável" (seção 3.1)
  limite quão longe essa comparação pode ser generalizada** -- com
  30-70% do universo elegível de A fora de C em qualquer trimestre dado,
  os dois buckets não somam de volta ao universo de A, e qualquer
  diferença observada entre eles pode refletir tanto estilo quanto qual
  subconjunto do mercado tem `DIVIDEND_YIELD` reportado (setores/portes
  diferentes reportam esse dado com frequência diferente)."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 5. Monte Carlo dos 2 buckets (500 simulações cada)

Mesmo N, M, seed_base e n_sims do `config.yaml` para os 2 buckets --
condição necessária para a comparação entre eles ser justa (só o universo
elegível muda). Reaproveita exatamente `monte_carlo.rodar_monte_carlo` e
`metrics.indice_quota_monte_carlo`/`agregar_distribuicao_larga`, as
mesmas funções de A e B -- nenhuma lógica nova."""
))

cells.append(nbf.v4.new_code_cell(
"""%%time
distribuicoes_quota = {}
distribuicoes_valor = {}
ilustrativas = {}

for bucket in BUCKETS:
    mc = monte_carlo.rodar_monte_carlo(
        dados, mascaras_bucket[bucket], selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
    )
    quotas_mc = metrics.indice_quota_monte_carlo(mc)
    distribuicoes_quota[bucket] = metrics.agregar_distribuicao_larga(quotas_mc)
    distribuicoes_valor[bucket] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    ilustrativas[bucket] = portfolio.simular_carteira(
        dados, mascaras_bucket[bucket], selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=True,
    )

cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
quota_cdi = (1 + cdi_ret).cumprod()
try:
    ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
    quota_ibov = (1 + ibov_ret).cumprod()
except FileNotFoundError as e:
    print(e)
    ibov_ret, quota_ibov = None, None

print(f"{len(BUCKETS)} x {cfg['n_sims']} simulações concluídas.")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 6. Crescimento vs. Dividendos: rentabilidade acumulada

Com só 2 séries (ao contrário dos 10 setores de B), a faixa p10-p90 de
cada bucket cabe no mesmo gráfico sobreposto sem virar ilegível -- não
precisa do grid de pequenos múltiplos que B usou."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, ax = plt.subplots(figsize=(11, 6.5))
x = range(len(periodos))
for bucket in BUCKETS:
    dist = distribuicoes_quota[bucket]
    ax.fill_between(x, dist["p10"], dist["p90"], alpha=0.15, color=CORES_BUCKET[bucket])
    ax.plot(x, dist["mediana"], color=CORES_BUCKET[bucket], linewidth=2.0, label=f"{bucket} (mediana + faixa p10-p90)")
ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="CDI")
if quota_ibov is not None:
    ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="Ibovespa")
ax.set_yscale("log")
ax.set_xticks(list(x)[::4]); ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel(f"Índice de rentabilidade acumulada (base = 1,0 em {periodos[0]}, escala log)")
ax.set_title(f"Estudo C — Crescimento vs. Dividendos (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre, 500 sims cada)")

x_fim = list(x)[-1]
entradas = [
    {"x": x_fim, "y": distribuicoes_quota[b]["mediana"].iloc[-1], "cor": CORES_BUCKET[b], "texto": f"{distribuicoes_quota[b]['mediana'].iloc[-1] - 1:+.0%}"}
    for b in BUCKETS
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
"""## 7. Blocos de 1 ano: taxa de vitória

Mesma hierarquia de evidência de A e B (blocos de ano-calendário, não
sobrepostos, são a evidência primária -- ver `DECISOES.md`, decisão
nº22). `n_blocos` desta série (57 trimestres, a partir de 2011Q4) dá só
14 blocos completos de 1 ano, um pouco menos que os 16 de A/B (64
trimestres) -- outra consequência direta de `periodo_inicio` começar mais
tarde."""
))

cells.append(nbf.v4.new_code_cell(
"""vitorias = []
for bucket in BUCKETS:
    bloco_bucket = metrics.retornos_por_bloco(distribuicoes_quota[bucket]["mediana"], 4).set_index("fim")["retorno_anualizado"]
    bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4).set_index("fim")["retorno_anualizado"]
    comp_cdi = pd.concat([bloco_bucket, bloco_cdi], axis=1, keys=["bucket", "cdi"]).dropna()
    linha = {"bucket": bucket, "vs_cdi": (comp_cdi["bucket"] > comp_cdi["cdi"]).sum(), "n_blocos": len(comp_cdi)}
    if quota_ibov is not None:
        bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4).set_index("fim")["retorno_anualizado"]
        comp_ibov = pd.concat([bloco_bucket, bloco_ibov], axis=1, keys=["bucket", "ibov"]).dropna()
        linha["vs_ibovespa"] = (comp_ibov["bucket"] > comp_ibov["ibov"]).sum()
    vitorias.append(linha)
tabela_vitorias = pd.DataFrame(vitorias).set_index("bucket")

n_blocos_ref = int(tabela_vitorias["n_blocos"].iloc[0])
ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
    kind="bar", figsize=(8, 4.5), color=[viz.COR_CDI, viz.COR_IBOVESPA][:tabela_vitorias.shape[1] - 1],
    title=f"Blocos de 1 ano (de {n_blocos_ref}) em que a mediana do bucket bateu cada benchmark",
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
"""## 8. Métricas-resumo

Mesmas 6 métricas de A e B (CAGR, volatilidade anualizada, drawdown
máximo, Sharpe, Sortino, Calmar -- ver `DECISOES.md`, sessão 4, decisão
nº15), uma linha por bucket, mais CDI e Ibovespa como referência."""
))

cells.append(nbf.v4.new_code_cell(
"""n_trimestres = len(periodos)
linhas = {}
for bucket in BUCKETS:
    quota_mediana = distribuicoes_quota[bucket]["mediana"]
    ret_periodo = quota_mediana.pct_change()
    dd = metrics.max_drawdown(quota_mediana)
    cagr_bucket = metrics.cagr(quota_mediana.iloc[0], quota_mediana.iloc[-1], n_trimestres)
    linhas[bucket] = {
        "CAGR (índice de quota)": cagr_bucket,
        "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
        "Drawdown máximo": dd,
        "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
        "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
        "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_bucket, dd),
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
resumo_buckets = pd.DataFrame(linhas).T
resumo_buckets"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 9. O que este notebook mostra, e o que ele deliberadamente não decide

Dois backtests aleatórios, cada um restrito a um bucket de estilo
(Crescimento ou Dividendos, por `DIVIDEND_YIELD` mediano do próprio
trimestre), contra os mesmos dois benchmarks de A e B. Como já esperado
na seção 4, nenhum dos dois buckets deve ser lido como "o estilo
vencedor" a partir desta única rodada -- e aqui a ressalva é ainda mais
forte que em B: a fração "não classificável" (seção 3.1) significa que
os dois buckets, somados, cobrem só uma fatia do universo elegível de A
em boa parte da série, não o mercado inteiro. O que fica estabelecido: o
motor generaliza para um filtro de estilo baseado em variável ausente com
frequência (basta excluir a empresa quando o dado falta, mesma disciplina
já usada para preço/setor), e a mesma estrutura de análise de A e B
(rentabilidade acumulada, blocos, métricas de risco) se repete aqui sem
nenhuma lógica de cálculo nova.

## 10. Próximos passos (não implementados neste notebook)

- Este resultado é exportado para `results/C_crescimento_vs_dividendos/v1/`
  -- `resumo_buckets.parquet`/`.csv`, `equity_curve_por_bucket.parquet`/`.csv`,
  `auditoria_trimestral_por_bucket.csv`, os gráficos desta análise em
  `graficos/`, `interface.html` (2 abas, 1 por bucket) e
  `config_usado.json` -- mesmo formato "longo" de B (decisão nº35),
  adaptado para a coluna `bucket` em vez de `setor`.
- C fecha a escada A → C do baseline aleatório com filtros cada vez mais
  específicos (universo inteiro → setor → estilo). Os próximos estudos
  (D em diante, se e quando chegar a vez) introduzem critérios
  fundamentalistas de seleção de verdade (valuation, qualidade), não só
  filtros de universo -- ver README.md, "Escada de estudos"."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/C_crescimento_vs_dividendos", exist_ok=True)
with open("cases/C_crescimento_vs_dividendos/C_backtests.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook C escrito.")
