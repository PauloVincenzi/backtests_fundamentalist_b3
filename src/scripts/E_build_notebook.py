"""Gera cases/E_ranking_valuation/E_backtests.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""# Estudo E — Ranking por métrica de valuation

## 1. Motivação e pergunta de pesquisa

Os estudos A a D testaram regras de seleção sem nenhum critério
fundamentalista de "preço justo": sorteio (A/B/C) ou timing de mercado
agregado (D). O Estudo E dá o primeiro passo fundamentalista de fato:
oito backtests individuais, cada um usando **uma única métrica de
valuation** para ranquear todos os ativos do universo elegível de
mercado (o mesmo universo de A -- sem restrição de setor/bucket) a cada
trimestre, e comprar os **top N** do ranking -- sem sorteio nenhum.

A pergunta que E responde, para cada métrica isoladamente: **comprar
sistematicamente os ativos "mais baratos" (ou "melhores") segundo essa
métrica, trimestre a trimestre, bate o baseline aleatório A e os
benchmarks (CDI, Ibovespa) nesta amostra histórica?** E, tão importante
quanto: **as oito métricas se comportam de forma parecida entre si, ou
divergem?** -- algumas são economicamente próximas (P/L, EV/EBITDA e
P/VPA são todas variações de "preço dividido por alguma medida de
tamanho econômico"), então uma divergência forte entre elas seria, em si,
um resultado a explicar.

As dez métricas originalmente pedidas foram reduzidas a oito computáveis
agora -- **DCF e NAV ficam de fora** desta versão por falta de dado
externo (não um dado que só não foi processado; ver `DECISOES.md`,
decisões nº42 e nº43, para exatamente o que falta e por quê). A interface
deste estudo (seção 11) mostra as 8 abas reais e mais 2 abas "pendentes"
com o motivo, para que a lacuna fique visível e não escondida.

Todas as fórmulas, variantes hierárquicas e critérios de exclusão usados
aqui estão implementados em `src/engine/valuation.py` e documentados por
extenso em `DECISOES.md`, decisão nº42 -- este notebook não repete as
fórmulas, só executa e interpreta.

As premissas fixadas de A continuam valendo sem exceção: N é aporte novo
por trimestre (nunca venda), deslistagem é perda total, dividendos são
reinvestidos (seguindo o mesmo ranking do estudo em curso), sem custo de
transação, 500 simulações Monte Carlo por métrica -- mas aqui o Monte
Carlo entra por uma razão diferente da de A: **não há sorteio nenhum em
E** (o ranking é determinístico), então as 500 simulações de cada métrica
são idênticas entre si e servem só para manter o formato de saída
compatível com o resto do motor (`monte_carlo.rodar_monte_carlo` sempre
devolve uma distribuição; aqui a distribuição tem largura zero, o que é
o resultado esperado e correto, não um bug -- ver seção 6)."""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "E_ranking_valuation") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import functools
import yaml
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, valuation, viz

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
METRICAS = valuation.METRICAS_COMPUTAVEIS
CORES_METRICA = dict(zip(METRICAS, viz.PALETA_CATEGORICA_LARGA))
cfg"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 3. Painel + as 8 métricas calculadas (1x, reaproveitado pelos 8 backtests)

`valuation.calcular_todas_as_metricas` roda a cascata completa de
variantes (ver decisão nº42) para todo o painel de uma vez -- cada
backtest abaixo só recorta a coluna `valor_<METRICA>` que precisa,
igual ao padrão de B (a matriz `[período x ativo]` de preço/dividendo é
calculada 1x, e o que muda por sub-estudo é a máscara de universo). Aqui
o "universo elegível" de cada aba é o de A (mercado inteiro) **restrito
a quem tem a métrica daquela aba não-nula naquele trimestre**
(`valuation.universo_elegivel_com_metrica`) -- um ativo pode ser
elegível em A e ainda ficar de fora de uma aba específica de E, se
faltar o dado daquela métrica só para ele naquele trimestre."""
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
print("8 mascaras + rankings calculados.")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 4. Cobertura de cada métrica no universo elegível

Diferente de B (onde o universo variava por setor, mas a cobertura
fundamentalista dentro de cada setor era a mesma de A), aqui as 8
métricas têm cobertura *diferente entre si* dentro do **mesmo** universo
elegível -- cada uma depende de colunas diferentes do painel, com
disponibilidade histórica diferente (ver decisão nº42/nº43 para a
discussão completa). Medir isso antes de interpretar qualquer resultado
é essencial: uma métrica com poucos ativos elegíveis num trimestre tem
um ranking mais raso (menos opções reais de "top 10"), o que por si só
já produz mais dispersão Monte Carlo, independente de qualquer mérito
da métrica."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, eixos = plt.subplots(4, 2, figsize=(11, 11), sharex=True)
x = range(len(periodos))
universo_elegivel_a = np.array([mascaras_metrica[METRICAS[0]].shape[1]] * 0)  # placeholder, não usado
for eixo, m in zip(eixos.flat, METRICAS):
    tamanhos = mascaras_metrica[m].sum(axis=1)
    eixo.plot(x, tamanhos, color=CORES_METRICA[m], linewidth=1.6)
    eixo.set_title(valuation.METADADOS_METRICA[m]["rotulo"], fontsize=9, loc="left")
    eixo.set_ylim(bottom=0)
    eixo.tick_params(labelsize=7)
    eixo.text(0.98, 0.9, f"min={tamanhos.min()} · max={tamanhos.max()}", transform=eixo.transAxes,
               ha="right", va="top", fontsize=7, color="grey")
for eixo in eixos.flat[-2:]:
    eixo.set_xticks(list(x)[::8])
    eixo.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
fig.suptitle("Tamanho do universo elegível por métrica (elegível de A ∩ dado válido daquela métrica)", y=1.01)
fig.tight_layout()
plt.show()

universo_a_por_periodo = pd.Series(
    [len(universe.universo_elegivel(painel, p)) for p in periodos], index=periodos
)
cobertura = pd.DataFrame({
    m: {
        "min": int(mascaras_metrica[m].sum(axis=1).min()),
        "max": int(mascaras_metrica[m].sum(axis=1).max()),
        "cobertura_media_%_do_universo_A": round(
            float((mascaras_metrica[m].sum(axis=1) / universo_a_por_periodo.to_numpy()).mean()) * 100, 1
        ),
        "trimestres_com_0_elegiveis": int((mascaras_metrica[m].sum(axis=1) == 0).sum()),
    }
    for m in METRICAS
}).T
cobertura"""
))

cells.append(nbf.v4.new_markdown_cell(
"""O PEG é a única métrica com trimestres de universo zerado (os 4
primeiros do estudo, 2012Q1-2012Q4) -- ela exige *dois* pontos de lucro
válidos e positivos (o do trimestre e o de 4 trimestres atrás, ver
decisão nº42), e a cobertura de lucro no painel ainda é baixíssima em
2011 (o `t-4` de 2012). Não é um bug: `remunerar_caixa_ocioso_cdi=true`
(config) faz o aporte desses 4 trimestres renderem CDI em vez de ficar
sem remuneração, e a partir de 2013Q1 o universo do PEG já tem membros
suficientes para o ranking funcionar normalmente -- mas sua cobertura
média (~30% do universo de A) continua bem mais estreita que as outras 7
métricas (61-97%) ao longo de toda a série. Comparar o PEG com as outras
7 deve levar essa base mais estreita em conta -- não é a mesma amostra
de mercado."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 5. Hipótese esperada (antes de rodar o Monte Carlo das 8 métricas)

Registrando por escrito, antes de ver qualquer resultado agregado, para
não reescrever a narrativa depois de olhar os números (`DECISOES.md`,
decisão nº8):

- **Não esperamos que nenhuma métrica bata A, CDI e Ibovespa de forma
  garantida nesta amostra.** A literatura de "fatores de valor" (Fama-
  French, Graham/value investing) mostra um prêmio histórico médio em
  várias décadas e mercados, mas isso não garante nada numa única janela
  de 14 anos de um único mercado (mesma ressalva de poder estatístico já
  registrada nas decisões nº5 e nº41, sobre D) -- um resultado negativo
  aqui não seria evidência de que "valor não funciona", só que não
  funcionou *nesta* amostra.
- **Esperamos que P/L, EV/EBITDA e P/VPA produzam seleções e
  performance parecidas entre si** -- são economicamente próximas (as
  três são "preço dividido por uma medida de tamanho econômico": lucro,
  EBITDA, patrimônio) e tendem a favorecer o mesmo tipo de empresa
  (grande, madura, com múltiplo comprimido). Se divergirem fortemente,
  isso merece investigação (pode ser efeito de cobertura diferente entre
  elas, não do conceito em si).
- **Esperamos que Dividend Yield e FCF Yield também se pareçam entre si**
  (ambas favorecem geração de caixa alta relativa ao preço), mas menos
  que o trio acima -- dividendo é uma escolha de alocação de capital da
  empresa, FCF é uma medida operacional; uma empresa pode gerar caixa e
  não distribuir.
- **Esperamos que o PEG seja a métrica com o resultado mais ruidoso**
  das 8, simplesmente por ter a base elegível mais estreita (seção 4) --
  não necessariamente por o conceito "crescimento a preço razoável" ser
  pior que os outros.
- **Esperamos que o Lucro Residual produza um ranking com um viés de
  tamanho/qualidade diferente dos múltiplos de preço** -- ele rankeia
  por lucro *em excesso* do custo de capital em R$ absolutos, não por um
  múltiplo relativo, então tende a favorecer empresas grandes e
  rentáveis mesmo que não estejam "baratas" em nenhum múltiplo -- o
  oposto do espírito de "comprar barato" das outras métricas.
- **Esperamos dispersão Monte Carlo próxima de zero em todas as 8** --
  ao contrário de A/B/C, o ranking aqui é determinístico (sem sorteio);
  as 500 simulações da mesma métrica devem ser (quase) idênticas entre
  si -- a única fonte de variação entre seeds seria um empate exato de
  métrica entre dois ativos, decidido por `np.argsort` de forma estável,
  não aleatória, então nem isso deveria gerar variação real. Ver a
  seção 6.1 para a verificação direta disso."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 6. Monte Carlo das 8 métricas (500 "simulações" cada)

Mesmo N, M, seed_base e n_sims do `config.yaml` para as 8 métricas --
condição necessária para a comparação ser justa (só o critério de
ranking muda). Reaproveita exatamente `monte_carlo.rodar_monte_carlo`
(a mesma função de A/B/C/D), passando `selection.selecionar_top_n_ranking`
em vez de `selecionar_aleatorio` -- nenhuma lógica nova no motor além do
parâmetro `periodo` (decisão nº42)."""
))

cells.append(nbf.v4.new_code_cell(
"""%%time
distribuicoes_quota, distribuicoes_valor, ilustrativas = {}, {}, {}

for m in METRICAS:
    mc = monte_carlo.rodar_monte_carlo(
        dados, mascaras_metrica[m], selecionar_metrica[m],
        n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
        remunerar_caixa_cdi=benchmarks.retorno_trimestral_cdi().reindex(periodos).to_numpy(),
    )
    quotas_mc = metrics.indice_quota_monte_carlo(mc)
    distribuicoes_quota[m] = metrics.agregar_distribuicao_larga(quotas_mc)
    distribuicoes_valor[m] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    ilustrativas[m] = portfolio.simular_carteira(
        dados, mascaras_metrica[m], selecionar_metrica[m],
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=True,
        remunerar_caixa_cdi=benchmarks.retorno_trimestral_cdi().reindex(periodos).to_numpy(),
    )

cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
quota_cdi = (1 + cdi_ret).cumprod()
try:
    ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
    quota_ibov = (1 + ibov_ret).cumprod()
except FileNotFoundError as e:
    print(e)
    ibov_ret, quota_ibov = None, None

print("8 x 500 simulações concluídas.")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 6.1 Confirmando a hipótese "dispersão zero" da seção 5

Ranking sem sorteio deveria dar exatamente a mesma seleção (e o mesmo
resultado) em toda seed -- checando isso diretamente, não só assumindo,
porque um empate mal resolvido no `argsort` seria exatamente o tipo de
bug sutil que passaria despercebido sem esta verificação."""
))

cells.append(nbf.v4.new_code_cell(
"""for m in METRICAS:
    dq = distribuicoes_quota[m]
    largura_max = (dq["p90"] - dq["p10"]).max()
    print(f"{valuation.METADADOS_METRICA[m]['rotulo']:16s} maior largura p90-p10 entre as 500 sims: {largura_max:.2e}")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 7. Comparação entre métricas: rentabilidade acumulada

Mesmo par de visualizações de B (comparação sobreposta + pequenos
múltiplos individuais) -- a receita já validada para "N séries
comparáveis, cada uma com sua própria incerteza", agora com 8 métricas
em vez de 10 setores."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, ax = plt.subplots(figsize=(11, 6.5))
x = range(len(periodos))
for m in METRICAS:
    ax.plot(x, distribuicoes_quota[m]["mediana"], color=CORES_METRICA[m], linewidth=1.6, label=valuation.METADADOS_METRICA[m]["rotulo"])
ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="CDI")
if quota_ibov is not None:
    ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="Ibovespa")
ax.set_yscale("log")
ax.set_xticks(list(x)[::4]); ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel(f"Índice de rentabilidade acumulada (base = 1,0 em {periodos[0]}, escala log)")
ax.set_title(f"Estudo E — rentabilidade acumulada por métrica (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre)")
ax.legend(fontsize=7, ncol=2, loc="upper left")
fig.tight_layout()
plt.show()"""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 7.1 Pequenos múltiplos: cada métrica isolada

Aqui a faixa p10-p90 não some por dispersão Monte Carlo (é ~zero, seção
6.1) -- serve só de referência de espessura de linha; a comparação real
entre métricas está na seção 7, este painel é para ler cada métrica sem
a poluição visual das outras 7."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, eixos = plt.subplots(4, 2, figsize=(11, 12), sharex=True)
for eixo, m in zip(eixos.flat, METRICAS):
    dist = distribuicoes_quota[m]
    eixo.fill_between(x, dist["p10"], dist["p90"], alpha=0.18, color=CORES_METRICA[m])
    eixo.plot(x, dist["mediana"], color=CORES_METRICA[m], linewidth=1.6)
    eixo.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=1.0)
    if quota_ibov is not None:
        eixo.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=1.0)
    eixo.set_yscale("log")
    eixo.set_title(f"{valuation.METADADOS_METRICA[m]['rotulo']}  (+{(dist['mediana'].iloc[-1]-1)*100:.0f}%)", fontsize=8.5, loc="left")
    eixo.tick_params(labelsize=7)
for eixo in eixos.flat[-2:]:
    eixo.set_xticks(list(x)[::8])
    eixo.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
fig.suptitle("Rentabilidade acumulada por métrica (linha tracejada=CDI, pontilhada=Ibovespa)", y=1.005, fontsize=10)
fig.tight_layout()
plt.show()"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 8. Blocos de 1 ano: taxa de vitória por métrica

Mesma hierarquia de evidência de A/B (blocos de ano-calendário, não
sobrepostos, são a evidência primária -- decisão nº22)."""
))

cells.append(nbf.v4.new_code_cell(
"""vitorias = []
for m in METRICAS:
    bloco_m = metrics.retornos_por_bloco(distribuicoes_quota[m]["mediana"], 4).set_index("fim")["retorno_anualizado"]
    bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4).set_index("fim")["retorno_anualizado"]
    comp_cdi = pd.concat([bloco_m, bloco_cdi], axis=1, keys=["metrica", "cdi"]).dropna()
    linha = {"metrica": valuation.METADADOS_METRICA[m]["rotulo"], "vs_cdi": (comp_cdi["metrica"] > comp_cdi["cdi"]).sum(), "n_blocos": len(comp_cdi)}
    if quota_ibov is not None:
        bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4).set_index("fim")["retorno_anualizado"]
        comp_ibov = pd.concat([bloco_m, bloco_ibov], axis=1, keys=["metrica", "ibov"]).dropna()
        linha["vs_ibovespa"] = (comp_ibov["metrica"] > comp_ibov["ibov"]).sum()
    vitorias.append(linha)
tabela_vitorias = pd.DataFrame(vitorias).set_index("metrica")

ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
    kind="bar", figsize=(11, 4.5), color=[viz.COR_CDI, viz.COR_IBOVESPA][:tabela_vitorias.shape[1]],
    title="Blocos de 1 ano em que a mediana da métrica bateu cada benchmark",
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

Mesmas 6 métricas de risco/retorno de A/B/C/D (CAGR, volatilidade,
drawdown, Sharpe, Sortino, Calmar). **Não** ordenada por CAGR, pela mesma
razão de B: ordenar convidaria a ler como um ranking de "métrica
vencedora", que 1 janela histórica não sustenta (seção 5)."""
))

cells.append(nbf.v4.new_code_cell(
"""n_trimestres = len(periodos)
linhas = {}
for m in METRICAS:
    quota_mediana = distribuicoes_quota[m]["mediana"]
    ret_periodo = quota_mediana.pct_change()
    dd = metrics.max_drawdown(quota_mediana)
    cagr_m = metrics.cagr(quota_mediana.iloc[0], quota_mediana.iloc[-1], n_trimestres)
    linhas[valuation.METADADOS_METRICA[m]["rotulo"]] = {
        "CAGR (índice de quota)": cagr_m,
        "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
        "Drawdown máximo": dd,
        "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
        "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
        "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_m, dd),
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
resumo_metricas = pd.DataFrame(linhas).T
resumo_metricas"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 10. DCF e NAV: o que falta, por escrito

As duas métricas do pedido original que não têm backtest nesta versão --
resumo executável do que já está detalhado em `DECISOES.md`, decisões
nº42/nº43:

- **DCF** -- falta (a) uma taxa de desconto (WACC) específica por
  empresa (beta, custo de dívida real, estrutura de capital-alvo -- o
  painel só tem o saldo de dívida, não a taxa paga) e (b) uma estimativa
  explícita de crescimento futuro (consenso de analistas ou plano de
  negócio). Sem os dois, extrapolar o crescimento histórico para uma
  perpetuidade é instável (`r - g` perto de zero ou negativo explode o
  valor) -- um "DCF aproximado" produziria um ranking pior que não ter a
  métrica, não uma versão simplificada aceitável.
- **NAV** -- falta o valor justo/de mercado dos ativos (avaliação de
  imóveis para construtoras e shoppings, valor justo de participações
  não consolidadas, concessões a valor de mercado para Utilidade
  Pública). A única aproximação do painel (patrimônio líquido contábil)
  já é o mesmo dado usado no P/VPA -- rodar "NAV" com essa aproximação
  testaria o P/VPA de novo com outro nome.

Quando esses dados externos forem coletados, os dois backtests entram no
mesmo notebook, reaproveitando a mesma estrutura (seções 3, 6 a 9) --
nenhuma mudança de arquitetura necessária, só adicionar `"DCF"`/`"NAV"`
a `valuation.CALCULADORAS` com a fórmula real."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 11. O que este notebook mostra, e o que ele deliberadamente não decide

Oito backtests de ranking fundamentalista, cada um com um critério de
valuation isolado, contra os mesmos dois benchmarks de A -- e, como já
esperado na seção 5, nenhuma leitura de "a métrica vencedora" deve saída
desta única rodada: 14 anos de um único painel histórico não são
repetições independentes (decisão nº5), e qualquer ranking entre as 8
métricas nesta amostra é uma observação, não uma conclusão generalizável
sobre qual fator "funciona" no mercado brasileiro.

## 12. Próximos passos (não implementados neste notebook)

- Exportado para `results/E_ranking_valuation/v1/` -- mesmo schema
  "longo" de B (`resumo_metricas.parquet/csv`,
  `equity_curve_por_metrica.parquet/csv`,
  `auditoria_trimestral_por_metrica.csv`, `graficos/*.png`,
  `interface.html` com 10 abas -- 8 reais + DCF/NAV pendentes --, e
  `config_usado.json`).
- Coletar os dados externos de DCF/NAV (seção 10) e completar as duas
  abas pendentes.
- Depois de E: avançar para F (combinação de duas ou mais métricas de
  valuation num único ranking composto), a próxima etapa natural da
  escada A→G -- ver README.md."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/E_ranking_valuation", exist_ok=True)
with open("cases/E_ranking_valuation/E_backtests.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook E escrito.")
