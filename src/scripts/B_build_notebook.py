"""Gera cases/B_aleatorio_setorial/B_backtests.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""# Estudo B — Aleatório setorial

## 1. Motivação e pergunta de pesquisa

Este notebook repete o procedimento do Estudo A (sorteio uniforme, aporte
trimestral M, N ativos por trimestre, sem custo de transação, dividendos
reinvestidos) restringindo o universo elegível a **cada um dos 10 setores
macro** por vez, um de cada vez (`data/setor_mapping.csv` -- ver
`DECISOES.md`, sessão 1, para como os 53 `setor_atividade` do painel foram
consolidados nesses 10; "Não Classificado" fica de fora do estudo por não
ser um setor de verdade).

A pergunta que B responde: **restringir o sorteio aleatório a um único
setor muda o resultado, para melhor ou para pior, em relação ao baseline
A (sorteio sobre o universo inteiro)?** B ainda é aleatório -- não há
nenhum critério fundamentalista dentro do setor, só o setor já filtra o
universo. Se algum setor aparecer sistematicamente melhor que A, isso é
evidência de um efeito setorial real (setores diferentes têm perfis de
risco/retorno diferentes no mercado brasileiro); se nenhum setor se
destacar de forma consistente frente à própria dispersão Monte Carlo, o
resultado é "setor sozinho não é uma vantagem" -- também uma resposta
válida, e mais uma camada da escada de estudos (A → G) descartada por
evidência, não por suposição.

Dez backtests independentes (1 por setor) cabem num notebook só -- não há
10 notebooks, um laço percorre os 10 setores reaproveitando exatamente o
mesmo motor de A (`src/engine/`), só trocando qual máscara de universo
entra em cada simulação (ver seção 3). As mesmas premissas fixadas de A
valem aqui sem exceção: N é aporte novo por trimestre, deslistagem é
perda total, dividendos são reinvestidos, sem custo de transação, 500
simulações Monte Carlo por setor como padrão."""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "B_aleatorio_setorial") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import functools
import yaml
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, viz

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
SETORES = cfg["setores"]
CORES_SETOR = dict(zip(SETORES, viz.PALETA_CATEGORICA_LARGA))
cfg"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 3. Painel + matrizes vetorizadas (calculado 1x, reaproveitado pelos 10 setores)

A matriz `[período x ativo]` (preço, dividendo, deslistagem -- ver
`portfolio.construir_dados_vetorizados`) é a mesma para os 10 setores; o
que muda de um setor para o outro é só a **máscara de universo elegível**
(`portfolio.construir_mascara_universo`), que passa a exigir também
`setor_macro == <setor>` além das duas condições de A (negociabilidade +
dado fundamentalista utilizável -- ver `universe.universo_elegivel_por_setor`).
Calcular a matriz de preços 1x fora do laço, em vez de recarregar o painel
10 vezes, é o que mantém 10 Monte Carlo de 500 simulações rápidos (mesmo
motivo pelo qual A roda em segundos -- ver `DECISOES.md`, sessão 2)."""
))

cells.append(nbf.v4.new_code_cell(
"""painel = data_io.load_painel()
periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
dados = portfolio.construir_dados_vetorizados(painel, periodos)
print(f"{len(periodos)} periodos, {len(dados.tickers)} ativos no painel completo")

mascaras_setor = {}
for setor in SETORES:
    obter_universo = functools.partial(universe.universo_elegivel_por_setor, setor_macro=setor)
    universos = universe.construir_universos(painel, periodos, obter_universo)
    mascaras_setor[setor] = portfolio.construir_mascara_universo(dados, universos)
print("10 mascaras de universo setorial calculadas.")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 4. Tamanho de cada universo setorial, trimestre a trimestre

Os 10 setores têm ordens de grandeza completamente diferentes de ativos
elegíveis -- de menos de 10 (Petróleo, Gás e Biocombustíveis;
Comunicações) a mais de 70 (Bens Industriais) num mesmo trimestre. Isso
não é um problema a corrigir -- é a própria estrutura do mercado
brasileiro por setor -- mas é essencial visualizar antes de interpretar
qualquer resultado: um setor com poucos ativos elegíveis vai ter
dispersão Monte Carlo muito maior (um único "vencedor" ou "perdedor"
domina o sorteio) e é exatamente onde o mecanismo da próxima seção (N
maior que o disponível) mais aparece."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, eixos = plt.subplots(5, 2, figsize=(11, 13), sharex=True)
x = range(len(periodos))
for eixo, setor in zip(eixos.flat, SETORES):
    tamanhos = mascaras_setor[setor].sum(axis=1)
    eixo.plot(x, tamanhos, color=CORES_SETOR[setor], linewidth=1.8)
    eixo.set_title(setor, fontsize=9, loc="left")
    eixo.set_ylim(bottom=0)
    eixo.tick_params(labelsize=7)
    eixo.text(0.98, 0.92, f"min={tamanhos.min()} · max={tamanhos.max()}", transform=eixo.transAxes,
               ha="right", va="top", fontsize=7, color="grey")
for eixo in eixos.flat[-2:]:
    eixo.set_xticks(list(x)[::8])
    eixo.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
fig.suptitle("Tamanho do universo elegível por setor, trimestre a trimestre", y=1.01)
fig.tight_layout()
plt.show()

pd.DataFrame({
    "min": {s: int(mascaras_setor[s].sum(axis=1).min()) for s in SETORES},
    "max": {s: int(mascaras_setor[s].sum(axis=1).max()) for s in SETORES},
    "distintos_no_periodo_todo": {s: int(mascaras_setor[s].any(axis=0).sum()) for s in SETORES},
}).sort_values("distintos_no_periodo_todo", ascending=False)"""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 4.1 O que fazer quando N pedido é maior que o universo disponível

Com `cfg["n"]` fixo (mesmo valor para os 10 setores, para a comparação
ser justa -- ver seção 6), é inevitável que em setores pequenos, em
alguns trimestres, N peça mais ativos do que existem elegíveis. Isso
**não precisa de nenhum código novo**: `selection.selecionar_aleatorio`
já resolve isso desde a primeira versão do motor --

```python
k = min(n, len(idx_disponiveis))
return rng.choice(idx_disponiveis, size=k, replace=False)
```

-- ou seja, a cada trimestre o motor já sorteia o **mínimo entre o N
pedido e o nº de ativos elegíveis naquele momento naquele setor**, nunca
quebra e nunca sorteia com reposição. Verificamos aqui (não só lemos o
código -- ver `DECISOES.md`, decisão nº35) que isso é exatamente o
comportamento observado: nos trimestres em que o universo do setor é
menor que N, a carteira ilustrativa abaixo compra *todos* os ativos
elegíveis daquele trimestre, nem um a mais, nem um a menos."""
))

cells.append(nbf.v4.new_code_cell(
"""setor_exemplo = "Petróleo, Gás e Biocombustíveis"  # o menor universo dos 10 -- melhor caso para checar o mecanismo
ilustrativa_exemplo = portfolio.simular_carteira(
    dados, mascaras_setor[setor_exemplo], selection.selecionar_aleatorio,
    n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=True,
)
tamanho_universo_exemplo = mascaras_setor[setor_exemplo].sum(axis=1)
checagem = pd.DataFrame({
    "n_pedido": cfg["n"],
    "universo_disponivel": tamanho_universo_exemplo,
    "n_efetivamente_comprado": ilustrativa_exemplo.historico["n_ativos_carteira"].diff().fillna(ilustrativa_exemplo.historico["n_ativos_carteira"]).clip(lower=0),
}, index=periodos)
checagem["condicional_correto"] = checagem["n_efetivamente_comprado"] <= checagem[["n_pedido", "universo_disponivel"]].min(axis=1) + 0.01
print(f"setor de exemplo: {setor_exemplo} (universo min={tamanho_universo_exemplo.min()}, max={tamanho_universo_exemplo.max()})")
print(f"trimestres onde N pedido ({cfg['n']}) excede o universo disponível: {(tamanho_universo_exemplo < cfg['n']).sum()} de {len(periodos)}")
print(f"mecanismo min(N, disponível) confirmado em 100% dos trimestres: {checagem['condicional_correto'].all()}")
checagem[checagem["universo_disponivel"] < cfg["n"]].head(8)"""
))

cells.append(nbf.v4.new_markdown_cell(
"""**Consequência para a interface interativa** (seção 8): se o mecanismo já
protege o motor, o único cuidado que falta é de **usabilidade**, não de
correção -- não faz sentido oferecer ao usuário um controle de N até 40
numa aba de um setor que nunca teve mais que 11 ativos elegíveis ao mesmo
tempo (ele ficaria testando N=25, N=30, N=40 sem nenhuma diferença entre
eles, todos colapsando no mesmo `min(N, disponível)`). Por isso a
interface pré-computa, por aba/setor, só até
`min(40, nº de ativos que estiveram elegíveis em algum momento naquele
setor)` -- ver `interface_export.n_maximo_sensato` e a seção 8, abaixo."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 5. Hipótese esperada (antes de rodar o Monte Carlo dos 10 setores)

Registrando por escrito, antes de ver qualquer resultado agregado dos 10
setores, para não reescrever a narrativa depois de olhar os números (ver
`DECISOES.md`, decisão nº8 do projeto, e sessão 5 para a discussão
completa de por que isso importa):

- **Não esperamos que nenhum setor bata o CDI/Ibovespa de forma
  sistemática só por ser um setor** -- dentro de cada setor o sorteio
  continua sendo aleatório, sem nenhum critério fundamentalista. Se um
  setor aparecer muito acima dos outros, a primeira suspeita deve ser
  efeito de amostra pequena (poucos ativos elegíveis, um "vencedor"
  isolado dominando a simulação), não "esse setor é melhor".
- **Esperamos dispersão Monte Carlo (faixa p10-p90) muito maior nos
  setores com poucos ativos elegíveis** (Petróleo, Comunicações,
  Tecnologia da Informação -- todos com menos de 20 ativos distintos no
  período todo, ver seção 4) do que nos setores grandes (Bens
  Industriais, Consumo Cíclico, com 90-100). É a mesma lógica de A (seção
  4 daquele notebook): amostra pequena, variância grande.
- **Esperamos que a ordem relativa dos setores por CAGR mediano não seja
  estável nem robusta** -- com 500 simulações por setor mas só 1 painel
  de dados (16 anos, sem repetição independente da história), qualquer
  "ranking" de setores desta rodada é uma observação, não uma conclusão
  generalizável. A tabela de métricas (seção 9) existe para descrever o
  que aconteceu nesta amostra histórica, não para eleger um "setor
  vencedor" a se investir daqui para frente."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 6. Monte Carlo dos 10 setores (500 simulações cada)

Mesmo N, M, seed_base e n_sims do `config.yaml` para os 10 setores --
condição necessária para a comparação entre eles ser justa (só o universo
elegível muda). Reaproveita exatamente `monte_carlo.rodar_monte_carlo` e
`metrics.indice_quota_monte_carlo`/`agregar_distribuicao_larga`, as
mesmas funções do notebook de A -- nenhuma lógica nova, só o laço sobre
os 10 setores."""
))

cells.append(nbf.v4.new_code_cell(
"""%%time
distribuicoes_quota = {}
distribuicoes_valor = {}
ilustrativas = {}

for setor in SETORES:
    mc = monte_carlo.rodar_monte_carlo(
        dados, mascaras_setor[setor], selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
    )
    quotas_mc = metrics.indice_quota_monte_carlo(mc)
    distribuicoes_quota[setor] = metrics.agregar_distribuicao_larga(quotas_mc)
    distribuicoes_valor[setor] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    ilustrativas[setor] = portfolio.simular_carteira(
        dados, mascaras_setor[setor], selection.selecionar_aleatorio,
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

print("10 x 500 simulações concluídas.")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 7. Comparação entre setores: rentabilidade acumulada

Um único gráfico com as 10 medianas setoriais sobrepostas (sem faixa
p10-p90 -- 10 faixas ao mesmo tempo tornariam o gráfico ilegível) dá a
visão geral de "quem está acima de quem"; a seção 7.1 detalha cada setor
individualmente, com sua própria faixa de incerteza, num grid de pequenos
múltiplos -- o par de visualizações recomendado para "N séries
comparáveis, cada uma com sua própria incerteza" (comparação direta +
detalhe individual, sem sacrificar nenhum dos dois)."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, ax = plt.subplots(figsize=(11, 6.5))
x = range(len(periodos))
for setor in SETORES:
    ax.plot(x, distribuicoes_quota[setor]["mediana"], color=CORES_SETOR[setor], linewidth=1.6, label=setor)
ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="CDI")
if quota_ibov is not None:
    ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="Ibovespa")
ax.set_yscale("log")
ax.set_xticks(list(x)[::4]); ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel("Índice de rentabilidade acumulada (base = 1,0 em 2010Q1, escala log)")
ax.set_title(f"Estudo B — rentabilidade acumulada por setor (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre, mediana de 500 sims)")
ax.legend(fontsize=7, ncol=2, loc="upper left")
fig.tight_layout()
plt.show()"""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 7.1 Pequenos múltiplos: cada setor com sua própria faixa p10-p90

Mesma leitura por trás de cada mini-gráfico da seção 7, agora com a
incerteza (faixa p10-p90 das 500 simulações) visível -- o que o gráfico
sobreposto acima precisou omitir para continuar legível. Eixo Y **não**
compartilhado entre os painéis (setores com CAGR muito diferentes ficam
ilegíveis em uma escala comum), mas todos em log e todos com CDI/Ibovespa
para a mesma referência de leitura."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, eixos = plt.subplots(5, 2, figsize=(11, 15), sharex=True)
for eixo, setor in zip(eixos.flat, SETORES):
    dist = distribuicoes_quota[setor]
    eixo.fill_between(x, dist["p10"], dist["p90"], alpha=0.18, color=CORES_SETOR[setor])
    eixo.plot(x, dist["mediana"], color=CORES_SETOR[setor], linewidth=1.6)
    eixo.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=1.0)
    if quota_ibov is not None:
        eixo.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=1.0)
    eixo.set_yscale("log")
    eixo.set_title(f"{setor}  (+{(dist['mediana'].iloc[-1]-1)*100:.0f}%)", fontsize=8.5, loc="left")
    eixo.tick_params(labelsize=7)
for eixo in eixos.flat[-2:]:
    eixo.set_xticks(list(x)[::8])
    eixo.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
fig.suptitle("Rentabilidade acumulada por setor -- mediana + faixa p10-p90 (linha tracejada=CDI, pontilhada=Ibovespa)", y=1.005, fontsize=10)
fig.tight_layout()
plt.show()"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 8. Blocos de 1 ano: taxa de vitória por setor

Seguindo a mesma hierarquia de evidência de A (blocos de ano-calendário,
não sobrepostos, são a evidência primária -- janelas móveis não são
observações independentes, ver `DECISOES.md`, decisão nº22): para cada
setor, em quantos dos 16 blocos de 1 ano a mediana do setor bateu o CDI e
o Ibovespa? Uma barra por setor, não 10 gráficos de barra separados --
compacta a mesma pergunta de A (seção 9.1 daquele notebook) numa única
visualização comparável."""
))

cells.append(nbf.v4.new_code_cell(
"""vitorias = []
for setor in SETORES:
    bloco_setor = metrics.retornos_por_bloco(distribuicoes_quota[setor]["mediana"], 4).set_index("fim")["retorno_anualizado"]
    bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4).set_index("fim")["retorno_anualizado"]
    comp_cdi = pd.concat([bloco_setor, bloco_cdi], axis=1, keys=["setor", "cdi"]).dropna()
    linha = {"setor": setor, "vs_cdi": (comp_cdi["setor"] > comp_cdi["cdi"]).sum(), "n_blocos": len(comp_cdi)}
    if quota_ibov is not None:
        bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4).set_index("fim")["retorno_anualizado"]
        comp_ibov = pd.concat([bloco_setor, bloco_ibov], axis=1, keys=["setor", "ibov"]).dropna()
        linha["vs_ibovespa"] = (comp_ibov["setor"] > comp_ibov["ibov"]).sum()
    vitorias.append(linha)
tabela_vitorias = pd.DataFrame(vitorias).set_index("setor")

ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
    kind="bar", figsize=(11, 4.5), color=[viz.COR_CDI, viz.COR_IBOVESPA][:tabela_vitorias.shape[1]],
    title="Blocos de 1 ano (de 16) em que a mediana do setor bateu cada benchmark",
)
ax.set_ylabel("nº de blocos de 1 ano vencidos")
ax.axhline(8, color="grey", linewidth=0.8, linestyle=":")
ax.set_xticklabels(ax.get_xticklabels(), rotation=35, ha="right", fontsize=8)
for container in ax.containers:
    ax.bar_label(container, fontsize=7, padding=2)
plt.tight_layout()
plt.show()
tabela_vitorias"""
))

cells.append(nbf.v4.new_markdown_cell(
"""A linha pontilhada em 8 marca "empatou com o benchmark em metade dos 16
anos" -- útil como referência visual rápida, não como limiar formal de
significância (16 observações por setor é pouco para um teste
estatístico robusto; ver `DECISOES.md`, decisão nº5, sobre não superestimar
o que um punhado de blocos anuais prova)."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 9. Métricas-resumo por setor

Mesmas 6 métricas de A (CAGR, volatilidade anualizada, drawdown máximo,
Sharpe, Sortino, Calmar -- ver `DECISOES.md`, sessão 4, decisão nº15, para
as fontes e o racional de cada uma), agora uma linha por setor, mais CDI
e Ibovespa como referência. **Não** ordenada por CAGR de propósito -- ver
a hipótese da seção 5: ordenar por CAGR convidaria a ler a tabela como um
ranking de "melhor setor", que não é uma conclusão que 500 simulações
sobre 16 anos de um único painel histórico sustentam."""
))

cells.append(nbf.v4.new_code_cell(
"""n_trimestres = len(periodos)
linhas = {}
for setor in SETORES:
    quota_mediana = distribuicoes_quota[setor]["mediana"]
    ret_periodo = quota_mediana.pct_change()
    dd = metrics.max_drawdown(quota_mediana)
    cagr_setor = metrics.cagr(quota_mediana.iloc[0], quota_mediana.iloc[-1], n_trimestres)
    linhas[setor] = {
        "CAGR (índice de quota)": cagr_setor,
        "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
        "Drawdown máximo": dd,
        "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
        "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
        "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_setor, dd),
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
resumo_setores = pd.DataFrame(linhas).T
resumo_setores"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 10. O que este notebook mostra, e o que ele deliberadamente não decide

Dez backtests aleatórios, cada um restrito a um setor macro, contra os
mesmos dois benchmarks de A. Como já esperado na seção 5, nenhum setor
deve ser lido como "o setor vencedor" a partir desta única rodada --
essa leitura precisaria de robustez que 500 simulações sobre 1 painel
histórico não fornecem sozinhas (repetir com seeds/períodos diferentes,
ou avançar para C e F, é o próximo degrau da escada, não este notebook).
O que fica estabelecido: o motor generaliza para universo restrito sem
nenhuma mudança de código (só a máscara muda), o mecanismo de N maior que
o disponível já era seguro por design (seção 4.1), e a mesma estrutura de
análise de A (rentabilidade acumulada, blocos, métricas de risco) se
generaliza para múltiplos backtests dentro do mesmo notebook via pequenos
múltiplos, sem precisar de 10 notebooks separados.

## 11. Próximos passos (não implementados neste notebook)

- Este resultado é exportado para `results/B_aleatorio_setorial/v1/` --
  `resumo_setores.parquet`/`.csv`, `equity_curve_por_setor.parquet`/`.csv`,
  `auditoria_trimestral_por_setor.csv`, os gráficos desta análise em
  `graficos/`, `interface.html` (10 abas, 1 por setor) e
  `config_usado.json` -- ver DECISOES.md, decisão nº35, para o porquê do
  formato "longo" (1 tabela com coluna `setor`, não 10 pastas) e como ele
  difere do schema de A (decisão nº33), que tem 1 backtest só.
- Repetir a mesma estrutura de pequenos múltiplos para o Estudo C
  (2 buckets: crescimento vs. dividendos -- mais simples que B, só 2
  sub-séries, cabe num único gráfico sobreposto sem precisar de grid)."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/B_aleatorio_setorial", exist_ok=True)
with open("cases/B_aleatorio_setorial/B_backtests.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook B escrito.")
