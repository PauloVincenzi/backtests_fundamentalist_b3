"""Gera cases/A_aleatorio_universo/01_backtest_A.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""# Estudo A — Baseline aleatório

## 1. Motivação e pergunta de pesquisa

Este notebook implementa o primeiro e mais simples dos backtests do
projeto: a cada trimestre, entre 2010 e 2025, um investidor hipotético
sorteia **N** ações do universo elegível daquele momento — sem nenhum
critério fundamentalista, setorial ou de estilo — e aporta **R$ M**,
divididos igualmente entre as ações sorteadas. A carteira nunca vende: o
que é comprado permanece, trimestre após trimestre, até o fim da série ou
até a empresa deixar de existir (deslistagem).

A pergunta que este estudo responde não é "esse método rende dinheiro" —
qualquer carteira de ações brasileiras, ao longo de 16 anos, tende a
acumular algum valor nominal. A pergunta é mais estreita e mais útil:
**um sorteio uniforme, sem nenhuma informação fundamentalista, bate o CDI
e o Ibovespa, no mercado brasileiro, em bases point-in-time?** (a Selic
fica de fora da comparação por ser, na prática, quase indistinguível do
CDI no período — ver a nota sobre benchmarks na seção 6). Todos os
estudos seguintes (B — setorial, C — crescimento vs. dividendos,
e os que vierem depois, com valuation e múltiplos fatores) serão avaliados
*contra este mesmo chão de comparação* — se um método fundamentalista não
bater o A, o A não é um adversário fácil de vencer.

Premissas fixadas (não repetidas aqui — ver `README.md`, seção "Decisões
de design", e `DECISOES.md` para o histórico completo de cada escolha e
dos erros já encontrados e corrigidos ao longo da construção do motor):
N é aporte novo por trimestre (a carteira acumula e cresce, nunca vende),
deslistagem é tratada como perda total, dividendos são reinvestidos
seguindo o mesmo critério de seleção do estudo, e não há custo de
transação nesta versão."""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "A_aleatorio_universo") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, viz

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")"""
))

cells.append(nbf.v4.new_code_cell(
"""with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
cfg"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 3. O universo elegível: negociável de verdade, não apenas "tem preço"

Uma ação estar "disponível" para ser sorteada num trimestre exige mais do
que o painel fundamentalista ter um preço de fechamento registrado — uma
ação pode ter preço e ainda assim não ter tido liquidez mínima para ser
efetivamente comprável.

O repositório de dados de origem (`brazilian_financial_database`) já
resolve esse problema num pipeline dedicado
(`08_investable_universe_of_stocks`): para cada um dos 64 trimestres, há
uma lista validada dos tickers que estavam sendo negociados com liquidez
mínima, com a documentação de por que cada ticker excluído foi excluído
(sem demonstrativo financeiro disponível, negociação de apenas 1 ano antes
de fusão/incorporação, BDR de empresa estrangeira, etc.).

O universo elegível deste estudo exige as duas condições ao mesmo tempo:
negociabilidade real (segundo essa lista validada) **e** disponibilidade
de dado fundamentalista utilizável no painel (preço de fechamento válido,
sem sinalização de baixa confiança). Vale visualizar como o tamanho desse
universo evolui — é esperado que ele seja mais estreito no início da
série, quando a cobertura de dados fundamentalistas ainda estava
crescendo, e se aproxime do universo de mercado completo nos anos mais
recentes."""
))

cells.append(nbf.v4.new_code_cell(
"""painel = data_io.load_painel()

periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
print(f"{len(periodos)} periodos: {periodos[0]} .. {periodos[-1]}")

dados = portfolio.construir_dados_vetorizados(painel, periodos)
print("matriz preco:", dados.preco.shape, "(periodos x ativos no painel completo)")"""
))

cells.append(nbf.v4.new_code_cell(
"""def obter_universo_A(painel, periodo):
    return universe.universo_elegivel(painel, periodo)

universos_A = universe.construir_universos(painel, periodos, obter_universo_A)
mascara_A = portfolio.construir_mascara_universo(dados, universos_A)

investivel_bruto = data_io.load_universo_investivel_por_codigo_cvm()

tamanho_elegivel = pd.Series(mascara_A.sum(axis=1), index=periodos, name="elegivel_no_motor")
tamanho_investivel = pd.Series([len(investivel_bruto.get(p, [])) for p in periodos], index=periodos, name="investivel_de_mercado")

pd.DataFrame([tamanho_investivel, tamanho_elegivel]).T.plot(
    figsize=(10, 4),
    title="Tamanho do universo por trimestre: negociável no mercado vs. efetivamente elegível no motor",
)
plt.ylabel("nº de ativos")
plt.show()"""
))

cells.append(nbf.v4.new_markdown_cell(
"""A distância entre as duas curvas no início da série mede exatamente esse
efeito de cobertura crescente de dado fundamentalista — não é um defeito
do motor, é uma característica conhecida de bases point-in-time
construídas a partir de demonstrativos contábeis (DFP/ITR), que levam
alguns anos para atingir cobertura estável do universo negociável."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""### 3.1 Dado ausente: o quanto isso prejudica o backtest, e o que fazer a respeito

Esta é uma pergunta que merece números, não só uma frase tranquilizadora.
A tabela e o gráfico abaixo medem exatamente a "distância entre as duas
curvas" citada acima, período a período: de cada ticker que estava
realmente sendo negociado com liquidez mínima naquele trimestre (a lista
validada de `08_investable_universe_of_stocks`), quantos **não** entram
no universo elegível do motor por falta de dado fundamentalista
utilizável no painel (`PRECO_FECHAMENTO` nulo, ou sinalizado como
suspeito)?

**O achado**: a lacuna não é uniforme ao longo do tempo — ela é
extrema nos três primeiros trimestres da série (2010Q1–2010Q3, cerca de
dois terços do universo investível daquele momento ficam de fora por
falta de dado utilizável) e cai abruptamente a partir de 2010Q4, para
depois diminuir de forma gradual e constante até ficar pequena (menos de
10% do universo investível) a partir de 2020. Isso é consistente com o
período de "amaciamento" inicial de uma base construída a partir de
demonstrativos contábeis publicados (DFP/ITR): o pipeline de origem
precisa de alguns trimestres de histórico acumulado antes de conseguir
derivar de forma confiável campos que dependem de dados trimestrais
anteriores (é o mesmo motivo, adiante, pelo qual `DIVIDEND_YIELD` fica
**inteiramente ausente** até 2011Q3 — o cálculo é feito sobre uma janela
móvel de 12 meses (TTM), que não existe ainda nos primeiros trimestres da
série)."""
))

cells.append(nbf.v4.new_code_cell(
"""cobertura = pd.DataFrame({
    "investivel_de_mercado": tamanho_investivel,
    "elegivel_no_motor": tamanho_elegivel,
})
cobertura["cobertura_pct"] = cobertura["elegivel_no_motor"] / cobertura["investivel_de_mercado"]

fig, ax = plt.subplots(figsize=(11, 4))
ax.plot(range(len(cobertura)), cobertura["cobertura_pct"].values, color=viz.cor_estudo("A"), linewidth=2)
ax.axhline(1.0, color="grey", linewidth=0.8, linestyle=":")
ax.set_xticks(list(range(len(periodos)))[::4])
ax.set_xticklabels([periodos[i] for i in range(len(periodos))][::4], rotation=45, ha="right")
ax.set_ylabel("cobertura (elegível ÷ investível de mercado)")
ax.set_title("Cobertura de dado fundamentalista utilizável, por trimestre")
ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
fig.tight_layout()
plt.show()

print("cobertura média 2010Q1-2010Q3:", f"{cobertura.loc['2010Q1':'2010Q3', 'cobertura_pct'].mean():.0%}")
print("cobertura média 2010Q4-2019Q4:", f"{cobertura.loc['2010Q4':'2019Q4', 'cobertura_pct'].mean():.0%}")
print("cobertura média 2020Q1-2025Q4:", f"{cobertura.loc['2020Q1':'2025Q4', 'cobertura_pct'].mean():.0%}")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""**O que fazemos a respeito — e por que não removemos linhas nem
preenchemos valores ausentes.** Duas alternativas óbvias e as duas erradas
para este projeto:

- **Remover do painel qualquer empresa com algum dado ausente em algum
  trimestre** encolheria o universo de forma permanente e uniforme,
  penalizando inclusive trimestres recentes com boa cobertura só porque a
  empresa teve uma lacuna pontual em 2011. Descartaria informação real que
  temos.
- **Preencher (imputar) os valores ausentes** — com o último valor
  conhecido, uma média do setor, etc. — fabricaria um dado point-in-time
  que não existia no momento da decisão de investir. Violaria a decisão
  fundacional nº6 (disciplina point-in-time): o motor de seleção só pode
  usar o que era conhecido naquele momento, e "eu não sei o P/L desta
  empresa agora" é, ele mesmo, uma informação point-in-time legítima.

O que o motor já faz (`universe.universo_elegivel`, ver seção 3) é a
terceira opção, correta para este tipo de estudo: **excluir a empresa
apenas no(s) trimestre(s) em que falta dado utilizável**, sem tocar nos
outros trimestres nem nas outras empresas. A empresa volta a ficar
elegível no primeiro trimestre em que passa a ter dado válido. Isso é
exatamente o que o estudo A já faz sem nenhuma mudança adicional — o
sorteio, em cada trimestre, já é feito só dentro do universo elegível
daquele trimestre.

**A consequência prática que fica valendo como ressalva de leitura**: os
resultados de 2010Q1–2010Q3 vêm de um universo elegível muito mais
estreito (~93–96 empresas) que o resto da série (~200–300 depois de
2013) — uma amostra de partida menor e possivelmente menos representativa
do mercado como um todo. Não é motivo para descartar esses trimestres,
mas é motivo para não tratá-los com o mesmo peso interpretativo dos
trimestres mais recentes ao ler qualquer gráfico que comece em 2010Q1.
Para o estudo C especificamente, a ausência total de `DIVIDEND_YIELD`
até 2011Q3 significa que a classificação crescimento/dividendos só é
utilizável a partir de 2011Q4 — algo a tratar explicitamente quando esse
notebook for aprofundado, não a ignorar (ver DECISOES.md, sessão 5,
decisão nº18, para o racional completo e os números)."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 4. Por que uma simulação não basta: o baseline precisa ser uma distribuição

Um único sorteio de N ações é uma amostra de tamanho 1. Rodar a simulação
uma vez e reportar "a carteira rendeu X%" mede a sorte daquele sorteio
específico, não o efeito da estratégia de seleção aleatória em si —
principalmente numa base com centenas de ações de pequena capitalização,
onde um único "vencedor" ilíquido que multiplicou de valor pode dominar o
resultado de uma amostra isolada.

A correção padrão é uma simulação de Monte Carlo: repetir o sorteio
centenas de vezes, com sementes (`seed`) independentes, e reportar a
**distribuição** de resultados — tipicamente a mediana e uma faixa de
percentis (aqui, p10–p90), nunca um número isolado. É o que este notebook
faz a seguir, com 500 simulações."""
))

cells.append(nbf.v4.new_code_cell(
"""resultado_ilustrativo = portfolio.simular_carteira(
    dados, mascara_A, selection.selecionar_aleatorio,
    n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"],
    guardar_holdings=True,
)
resultado_ilustrativo.historico.tail(8)"""
))

cells.append(nbf.v4.new_markdown_cell(
"""A tabela acima é **uma única simulação** — útil para inspecionar a
mecânica do motor (quantos ativos a carteira acumulou, se o caixa ficou
ocioso em algum trimestre) e para alimentar a interface visual (que
mostra exatamente esta composição, trimestre a trimestre). Não deve ser
lida como "o resultado do estudo A".

### 4.1 Evolução completa da carteira ilustrativa, trimestre a trimestre

A tabela a seguir estende a anterior para os 64 trimestres inteiros e é a
ferramenta de auditoria da carteira: valor no início do trimestre (antes
do aporte), quanto entrou de aporte novo, quanto entrou de dividendo
reinvestido, valor no fim do trimestre, aporte acumulado, e o índice de
quota (seção 5) -- lado a lado, período a período. É o jeito mais direto
de investigar qualquer trimestre com salto de valor fora do esperado: um
salto explicado por `aporte_trimestre` ou por `dividendos_reinvestidos`
grande é rastreável linha a linha; um salto que não bate com nenhum dos
dois aponta para apreciação de preço genuína (ou, se implausível, para um
problema de dado). O motor já neutraliza dividendo por ação implausível
(maior que o preço da própria ação no trimestre -- ver DECISOES.md,
decisão nº29) antes de qualquer número chegar a esta tabela."""
))

cells.append(nbf.v4.new_code_cell(
"""tabela_evolucao = resultado_ilustrativo.historico.copy()
tabela_evolucao["indice_quota"] = metrics.indice_quota(tabela_evolucao)
tabela_evolucao = tabela_evolucao.rename(columns={
    "valor_antes_aporte": "valor_inicio_trimestre",
    "aporte_periodo": "aporte_trimestre",
    "dividendos_periodo": "dividendos_reinvestidos",
    "valor_carteira": "valor_fim_trimestre",
})
colunas = [
    "valor_inicio_trimestre", "aporte_trimestre", "dividendos_reinvestidos",
    "valor_fim_trimestre", "aporte_acumulado", "indice_quota", "n_ativos_carteira",
]
with pd.option_context("display.max_rows", len(tabela_evolucao)):
    display(tabela_evolucao[colunas])"""
))

cells.append(nbf.v4.new_code_cell(
"""%%time
mc = monte_carlo.rodar_monte_carlo(
    dados, mascara_A, selection.selecionar_aleatorio,
    n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
)
print(f"{cfg['n_sims']} simulações concluídas.")"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 5. O problema do aporte contínuo, e por que medimos rentabilidade por um "índice de quota"

A carteira recebe um aporte novo a cada trimestre, o que é um ponto sutil
e fácil de errar na hora de medir performance: **o valor em reais da
carteira, de um trimestre para o outro, mistura duas coisas diferentes**
— o desempenho do que já estava investido, e o efeito de você ter
colocado mais dinheiro dentro. Uma carteira com desempenho de mercado
nulo ainda "cresceria" a cada trimestre, simplesmente porque o aporte
continua entrando. Calcular `valor[t] / valor[t-1] - 1` e chamar isso de
"retorno do trimestre" estaria, portanto, errado.

A correção — a mesma que qualquer fundo de investimento usa para calcular
sua cota — é isolar o desempenho puro do efeito da captação. O motor já
registra, por trimestre, o valor da carteira **antes** do aporte daquele
trimestre entrar (`valor_antes_aporte`); comparando esse valor contra o
valor **final** do trimestre anterior, isolamos exatamente o retorno de
mercado sobre o que já estava investido:

$$\\text{retorno}_t = \\frac{\\text{valor\\_antes\\_aporte}_t}{\\text{valor\\_carteira}_{t-1}} - 1$$

Acumulando esse retorno (`metrics.indice_quota`) obtemos um índice de
performance começando em 1,0 — comparável diretamente com o crescimento
acumulado de R$ 1,00 aplicado no CDI ou no Ibovespa, que não têm esse
problema (não têm aporte algum embutido). **A partir daqui, todo
gráfico e toda métrica de rentabilidade neste notebook usa esse índice —
nunca o valor em reais da carteira diretamente.** O valor em reais ainda
aparece, mas como resposta a uma pergunta diferente e complementar: não
"qual rendeu mais em %", e sim "quanto dinheiro eu teria de verdade" —
ver a seção 8."""
))

cells.append(nbf.v4.new_code_cell(
"""quotas_mc = metrics.indice_quota_monte_carlo(mc)      # periodo x simulacao
distribuicao_quota = metrics.agregar_distribuicao_larga(quotas_mc)
distribuicao_quota.tail()"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 6. Benchmarks: CDI e Ibovespa como índices de performance

Dois comparativos, não três: CDI (custo de oportunidade livre de risco) e
Ibovespa (mercado acionário amplo). A Selic fica fora dos gráficos e da
tabela-resumo deste estudo — no período coberto pela série, Selic e CDI
andam praticamente colados (o CDI é, por construção, um espelho da Selic
com um pequeno spread), então uma terceira linha quase idêntica ao CDI
só adiciona ruído visual sem adicionar informação nova. A série de Selic
continua disponível no motor (`benchmarks.retorno_trimestral_selic`) —
ela será usada para outro propósito mais à frente no projeto, só não
neste comparativo de rentabilidade."""
))

cells.append(nbf.v4.new_code_cell(
"""cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
quota_cdi = (1 + cdi_ret).cumprod()

try:
    ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
    quota_ibov = (1 + ibov_ret).cumprod()
except FileNotFoundError as e:
    print(e)
    quota_ibov = None"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 7. Gráfico principal: rentabilidade acumulada, carteira vs. benchmarks

Este é o gráfico central do estudo — não o valor em reais, mas a
**rentabilidade acumulada** (o índice de quota da seção 5) da carteira
sorteada, contra a mesma métrica para CDI e Ibovespa, ao longo dos 64
trimestres. A faixa sombreada mostra o intervalo entre o percentil 10 e
90 das 500 simulações — a mediana sozinha, sem essa faixa, esconderia o
quanto o resultado de A depende de sorte. O percentual de rentabilidade
acumulada no fim da série é escrito ao lado de cada linha (não em cima
dela), para não ser preciso estimar visualmente a distância até o eixo."""
))

cells.append(nbf.v4.new_code_cell(
"""fig, ax = plt.subplots(figsize=(11, 6))
x = range(len(periodos))
cor_A = viz.cor_estudo("A")

ax.fill_between(x, distribuicao_quota["p10"], distribuicao_quota["p90"], alpha=0.15, color=cor_A, label="Estudo A — faixa p10-p90 (500 sims)")
ax.plot(x, distribuicao_quota["mediana"], label="Estudo A — mediana", color=cor_A, linestyle=viz.ESTILO_LINHA_ESTUDO, linewidth=viz.LARGURA_LINHA_ESTUDO)
ax.plot(x, quota_cdi.values, label="CDI", color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK)
if quota_ibov is not None:
    ax.plot(x, quota_ibov.values, label="Ibovespa", color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK)

ax.set_yscale("log")
ax.set_xticks(list(x)[::4])
ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel("Índice de rentabilidade acumulada (base = 1,0 em 2010Q1, escala log)")
ax.set_title(f"Estudo A — rentabilidade acumulada (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre)")

x_fim = list(x)[-1]
rotulos_quota = [
    {"x": x_fim, "y": distribuicao_quota["mediana"].iloc[-1], "cor": cor_A, "texto": f"{distribuicao_quota['mediana'].iloc[-1] - 1:+.0%}"},
    {"x": x_fim, "y": quota_cdi.iloc[-1], "cor": viz.COR_CDI, "texto": f"{quota_cdi.iloc[-1] - 1:+.0%}"},
]
if quota_ibov is not None:
    rotulos_quota.append({"x": x_fim, "y": quota_ibov.iloc[-1], "cor": viz.COR_IBOVESPA, "texto": f"{quota_ibov.iloc[-1] - 1:+.0%}"})
viz.rotular_extremidades(ax, rotulos_quota)

ax.legend(loc="upper left")
fig.tight_layout()
plt.show()"""
))

cells.append(nbf.v4.new_markdown_cell(
"""Escala logarítmica no eixo Y porque a dispersão entre as 500 simulações
ainda é grande mesmo depois de isolar o efeito do aporte — um sorteio de
ações de pequena capitalização vai, ocasionalmente, incluir uma ação que
multiplicou de valor várias vezes ao longo de 16 anos, e isso domina a
simulação individual (ver `DECISOES.md`, seção 6, para a discussão
completa desse efeito)."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 8. Contexto complementar: quanto dinheiro de verdade

A rentabilidade acumulada (seção 7) responde "qual estratégia teve o
melhor desempenho, isolando o efeito de você ter ficado aportando". Mas
existe uma segunda pergunta, igualmente legítima e mais próxima do que um
investidor realmente sente no bolso: **quanto dinheiro eu teria acumulado
de verdade**, dado que fui aportando R$ M por trimestre? Essa pergunta
*inclui* o efeito do aporte (é parte da resposta), e por isso usa o valor
em reais diretamente — não o índice de quota. Como no gráfico anterior, o
valor final de cada linha é escrito ao lado dela."""
))

cells.append(nbf.v4.new_code_cell(
"""valor_cdi = metrics.valor_com_aportes(cdi_ret, cfg["m"], periodos)
valor_ibov = metrics.valor_com_aportes(ibov_ret, cfg["m"], periodos) if quota_ibov is not None else None

distribuicao_valor = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")

fig, ax = plt.subplots(figsize=(11, 5))
ax.fill_between(x, distribuicao_valor["p10"], distribuicao_valor["p90"], alpha=0.15, color=cor_A, label="Estudo A — faixa p10-p90")
ax.plot(x, distribuicao_valor["mediana"], label="Estudo A — mediana", color=cor_A, linestyle=viz.ESTILO_LINHA_ESTUDO, linewidth=viz.LARGURA_LINHA_ESTUDO)
ax.plot(x, valor_cdi.values, label="CDI (mesmos aportes)", color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK)
if valor_ibov is not None:
    ax.plot(x, valor_ibov.values, label="Ibovespa (mesmos aportes)", color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK)
ax.set_yscale("log")
ax.set_xticks(list(x)[::4]); ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
ax.set_ylabel("Valor da carteira (R$, escala log)")
ax.set_title("Quanto dinheiro de verdade -- mesmo fluxo de aportes em cada alternativa")

def _fmt_reais(v):
    if v >= 1_000_000:
        return f"R$ {v/1_000_000:,.1f}mi"
    if v >= 1_000:
        return f"R$ {v/1_000:,.0f}mil"
    return f"R$ {v:,.0f}"

rotulos_valor = [
    {"x": x_fim, "y": distribuicao_valor["mediana"].iloc[-1], "cor": cor_A, "texto": _fmt_reais(distribuicao_valor["mediana"].iloc[-1])},
    {"x": x_fim, "y": valor_cdi.iloc[-1], "cor": viz.COR_CDI, "texto": _fmt_reais(valor_cdi.iloc[-1])},
]
if valor_ibov is not None:
    rotulos_valor.append({"x": x_fim, "y": valor_ibov.iloc[-1], "cor": viz.COR_IBOVESPA, "texto": _fmt_reais(valor_ibov.iloc[-1])})
viz.rotular_extremidades(ax, rotulos_valor)

ax.legend(loc="upper left"); fig.tight_layout(); plt.show()"""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 9. Janelas de análise: retorno por ano-calendário vs. retorno móvel

Rentabilidade acumulada desde o início (seção 7) esconde um detalhe
importante: **um período de 16 anos raramente tem desempenho uniforme**.
Uma estratégia pode ter ganhado toda a sua vantagem num único ano de forte
alta e ficado empatada ou perdendo no resto do tempo — e isso é invisível
num gráfico que só mostra o acumulado. Por isso, olhamos a rentabilidade
também "recortada" no tempo, de duas formas diferentes e complementares.

**Blocos de ano-calendário (não sobrepostos)** — divide os 16 anos em
fatias que não se tocam: 16 anos individuais, 8 biênios, 4 quadriênios.
Cada fatia é uma observação genuinamente independente das vizinhas — dizer
"a carteira bateu o Ibovespa em 11 dos 16 anos" é uma frequência
estatística legítima. É também o formato mais familiar: uma barra por ano,
carteira ao lado do benchmark, é como relatórios de fundos normalmente
apresentam performance histórica. A limitação é ter poucos pontos — com
apenas 2 blocos de 8 anos, o gráfico de barras deixa de fazer sentido
(é essencialmente "primeira metade vs. segunda metade da série").

**Janelas móveis (sobrepostas)** — em vez de recortar o tempo em fatias
fixas, calcula o retorno dos "últimos 12/24/48/96 meses" *a cada
trimestre possível*, não só nos pontos de corte do calendário. Isso é
literalmente a pergunta "que retorno eu teria tido se tivesse investido
exatamente nesta janela de tempo, terminando agora" — repetida para cada
um dos 64 pontos no tempo em que ela pode ser calculada (a janela de 96
meses = 8 anos só existe a partir do 32º trimestre, já que precisa desse
tanto de histórico anterior). A vantagem é não desperdiçar informação: 33
janelas de 8 anos revelam a sensibilidade ao momento de entrada de um jeito
que 2 blocos não sobrepostos não conseguem. A desvantagem, e é importante
não esquecer isso ao interpretar o gráfico: janelas vizinhas compartilham
quase todos os seus trimestres entre si, então as 33 janelas de 8 anos
**não são 33 observações independentes** — são, na prática, uma visão
"suavizada" de umas poucas trajetórias de 8 anos que existem de fato
dentro dos dados, olhadas a partir de pontos de partida levemente
diferentes.

**Qual é mais relevante para este estudo?** As duas respondem perguntas
diferentes, e por isso o notebook mostra as duas — mas elas não têm o
mesmo peso na conclusão. Para a pergunta central do projeto ("um sorteio
aleatório bate o CDI/Ibovespa de forma estatisticamente defensável?"),
**os blocos não sobrepostos são a evidência primária**: cada bloco é uma
observação genuinamente independente, então "a carteira bateu o CDI em N
dos 16 anos" é uma frequência que pode, de fato, ser lida como evidência.
As janelas móveis, por serem correlacionadas entre si, não sustentam esse
tipo de leitura — 33 janelas de 8 anos não são 33 chances independentes
de a estratégia "provar" que funciona, por mais que pareçam 33 pontos de
dados. Por isso este notebook trata o retorno móvel como contexto
**secundário e qualitativo** (visualizar a sensibilidade ao timing de
entrada), nunca como base de uma contagem tipo "bateu em N das M
janelas" — essa contagem, feita corretamente, só aparece na seção 9.1,
sobre blocos.

Isso não anula o valor das janelas móveis: em durações mais longas (4 e 8
anos), blocos não sobrepostos dão poucos pontos — só 4 blocos de 4 anos e
2 de 8 anos em 16 anos de dados —, pouco para enxergar variação. Aí a
distribuição das janelas móveis (seção 9.2) continua sendo o único jeito
de visualizar "o quão sensível é o resultado ao momento de entrada" nessas
durações mais longas, desde que a leitura fique restrita a isso, sem
virar contagem de vitórias."""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 9.1 — Retorno por blocos de ano-calendário (não sobrepostos)

Esta é a leitura mais "familiar" de performance histórica: uma barra por
ano (ou por biênio, por quadriênio), carteira ao lado do benchmark, com o
número exato escrito junto de cada barra — sem precisar estimar visualmente
a altura. É também a leitura que sustenta uma frase do tipo "a carteira
bateu o CDI em N dos 16 anos", porque cada barra é uma observação
independente das vizinhas (ver a discussão de blocos vs. janelas móveis,
acima). O bloco final de cada gráfico traz também essa contagem — quantos
blocos, dos possíveis, tiveram retorno da carteira acima de cada
benchmark —, um resumo de frequência que complementa (mas não substitui)
o valor médio ou mediano."""
))

cells.append(nbf.v4.new_code_cell(
"""CORES_COMPARATIVO = {"Estudo A (mediana)": cor_A, "CDI": viz.COR_CDI, "Ibovespa": viz.COR_IBOVESPA}

def blocos_comparativo(janela_trimestres, label):
    bloco_A = metrics.retornos_por_bloco(distribuicao_quota["mediana"], janela_trimestres)
    bloco_cdi = metrics.retornos_por_bloco(quota_cdi, janela_trimestres)
    bloco_ibov = metrics.retornos_por_bloco(quota_ibov, janela_trimestres) if quota_ibov is not None else None

    tabela = pd.DataFrame({
        "Estudo A (mediana)": bloco_A.set_index("fim")["retorno_anualizado"],
        "CDI": bloco_cdi.set_index("fim")["retorno_anualizado"],
    })
    if bloco_ibov is not None:
        tabela["Ibovespa"] = bloco_ibov.set_index("fim")["retorno_anualizado"]

    cores = [CORES_COMPARATIVO[c] for c in tabela.columns]
    ax = tabela.plot(kind="bar", figsize=(11, 4.5), color=cores, title=f"Retorno anualizado por bloco -- {label} (não sobrepostos)")
    for container in ax.containers:
        rotulos = [f"{v:.0%}" if pd.notna(v) else "" for v in container.datavalues]
        ax.bar_label(container, labels=rotulos, fontsize=7, padding=2, rotation=90)
    ax.set_ylabel("retorno anualizado")
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.margins(y=0.15)
    plt.tight_layout()
    plt.show()

    if "Ibovespa" in tabela.columns or "CDI" in tabela.columns:
        for coluna in [c for c in tabela.columns if c != "Estudo A (mediana)"]:
            comparaveis = tabela[["Estudo A (mediana)", coluna]].dropna()
            venceu = (comparaveis["Estudo A (mediana)"] > comparaveis[coluna]).sum()
            print(f"Estudo A bateu {coluna} em {venceu} de {len(comparaveis)} blocos de {label}.")
    return tabela

tabela_1a = blocos_comparativo(4, "1 ano")"""
))

cells.append(nbf.v4.new_code_cell(
"""tabela_2a = blocos_comparativo(8, "2 anos")
tabela_4a = blocos_comparativo(16, "4 anos")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""(Blocos de 8 anos dariam só 2 barras — calculáveis via
`metrics.retornos_por_bloco(distribuicao_quota["mediana"], 32)`, mas não
valem um gráfico de barras; ficam melhor reportados como 2 números soltos
na seção de métricas-resumo, se for o caso.)"""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 9.2 — Retorno móvel (sobreposto): a distribuição de resultados por
duração de janela, em vez da linha "trimestre a trimestre"

A pergunta que uma janela móvel responde não precisa de uma linha inteira
do tempo para ser respondida — precisa de uma **distribuição**: "se
alguém tivesse investido por K anos, começando em *qualquer* um dos
pontos possíveis dentro do período, que resultados teria obtido?"
`metrics.janelas_moveis` calcula exatamente isso a cada trimestre possível
— dezenas de observações por duração de janela — e este notebook resume
essa distribuição (não uma linha do tempo com um ponto por trimestre-fim)
num **box-plot** (mínimo, 1º quartil, mediana, 3º quartil, máximo) por
duração de janela, com a carteira e os benchmarks lado a lado.

Isso preserva a ideia central da janela móvel — "a cada instante
possível", sem descartar nenhuma observação — mas troca 96 pontos
espalhados ao longo de 4 linhas por uma comparação direta e compacta:
quanto maior a caixa, mais o resultado depende de quando o investidor
entrou; quanto mais alta a caixa em relação ao benchmark, mais
consistentemente a carteira superou aquela alternativa, não só na média.

**Sobre os outliers**: algumas janelas do Estudo A (sorteios que, por
azar ou sorte, incluíram uma ação de pequena capitalização que multiplicou
de valor) produzem retornos anualizados muito acima do resto da
distribuição. Esses pontos são reais, não erros de dado — mas exibi-los
como círculos soltos no gráfico espreme visualmente todas as caixas contra
o eixo X, tornando ilegível justamente a comparação que o gráfico deveria
facilitar. Por isso os pontos além de 1,5× o intervalo interquartil
(a convenção padrão de "outlier" de um box-plot) não são desenhados como
círculos — a caixa e os bigodes continuam calculados sobre a distribuição
completa, sem remover nenhuma observação do cálculo; só o desenho dos
pontos extremos é omitido. A contagem de quantos pontos ficaram de fora do
desenho, por caixa, é impressa logo abaixo do gráfico, para não esconder
que eles existem."""
))

cells.append(nbf.v4.new_code_cell(
"""JANELAS_MOVEIS_ANOS = [1, 2, 4, 8]
SERIES_JANELA = {
    "Estudo A (mediana)": distribuicao_quota["mediana"],
    "CDI": quota_cdi,
}
if quota_ibov is not None:
    SERIES_JANELA["Ibovespa"] = quota_ibov

fig, ax = plt.subplots(figsize=(11, 5.5))
largura_grupo = len(SERIES_JANELA) + 1
caixas, cores_caixas, nomes_series = [], [], []
posicoes = []
contagem_outliers = []

for i_janela, anos in enumerate(JANELAS_MOVEIS_ANOS):
    trimestres = anos * 4
    for i_serie, (nome, serie) in enumerate(SERIES_JANELA.items()):
        tabela_mov = metrics.janelas_moveis(serie, trimestres)
        if len(tabela_mov) == 0:
            continue
        dados = tabela_mov["retorno_anualizado"].dropna().values
        pos = i_janela * largura_grupo + i_serie
        posicoes.append(pos)
        caixas.append(dados)
        cores_caixas.append(CORES_COMPARATIVO.get(nome, "grey"))
        nomes_series.append(nome)

        q1, q3 = np.percentile(dados, [25, 75])
        iqr = q3 - q1
        n_outliers = int(((dados < q1 - 1.5 * iqr) | (dados > q3 + 1.5 * iqr)).sum())
        if n_outliers > 0:
            contagem_outliers.append(f"{nome}, {anos} ano{'s' if anos > 1 else ''}: {n_outliers} de {len(dados)} janelas")

bp = ax.boxplot(caixas, positions=posicoes, widths=0.8, patch_artist=True, showmeans=False, showfliers=False)
for patch, cor in zip(bp["boxes"], cores_caixas):
    patch.set_facecolor(cor)
    patch.set_alpha(0.55)
for linha_mediana in bp["medians"]:
    linha_mediana.set_color("black")

# rótulo do valor da mediana rente à própria linha da mediana (não em
# cima do bigode, que pode ficar muito longe da caixa)
for pos, dados in zip(posicoes, caixas):
    mediana = np.median(dados)
    ax.text(pos + 0.44, mediana, f"{mediana:.0%}", ha="left", va="center", fontsize=7)

centros_grupo = [i * largura_grupo + (len(SERIES_JANELA) - 1) / 2 for i in range(len(JANELAS_MOVEIS_ANOS))]
ax.set_xticks(centros_grupo)
ax.set_xticklabels([f"{a} ano{'s' if a > 1 else ''}" for a in JANELAS_MOVEIS_ANOS])
ax.axhline(0, color="grey", linewidth=0.8)
ax.set_ylabel("retorno anualizado (todas as janelas possíveis daquela duração)")
ax.set_title("Distribuição do retorno móvel anualizado, por duração de janela\\n(outliers além de 1,5×IQR omitidos do desenho -- ver contagem abaixo)")

from matplotlib.patches import Patch
ax.legend(handles=[Patch(facecolor=CORES_COMPARATIVO[n], alpha=0.55, label=n) for n in SERIES_JANELA], fontsize=8)
fig.tight_layout()
plt.show()

if contagem_outliers:
    print("Outliers omitidos do desenho (> 1,5×IQR, cálculo da caixa não é afetado):")
    for linha in contagem_outliers:
        print(" -", linha)
else:
    print("Nenhum outlier (> 1,5×IQR) em nenhuma das distribuições acima.")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""Leitura do gráfico: cada caixa resume *todas* as janelas móveis daquela
duração (por exemplo, para "4 anos", todas as janelas de 16 trimestres
que existem dentro dos 64 trimestres da série — cerca de 49 pontos de
partida diferentes), não um ponto isolado. A linha dentro da caixa é a
mediana (mesmo número mostrado como rótulo); a caixa cobre do 1º ao 3º
quartil; os "bigodes" alcançam o mínimo e o máximo observados. Janelas
mais longas (8 anos) tendem a mostrar caixas mais estreitas — resultado
esperado, já que médias de períodos mais longos suavizam picos e vales
isolados —, o que por si só já é uma leitura útil sobre em qual horizonte
de tempo o resultado é mais ou menos sensível ao momento de entrada. Como
antes, vale lembrar que as janelas dentro de uma mesma caixa se sobrepõem
fortemente e não são observações independentes entre si (ver seção 9,
acima) — a caixa descreve a variação observada, não um intervalo de
confiança estatístico."""
))

# ---------------------------------------------------------------------------
cells.append(nbf.v4.new_markdown_cell(
"""## 10. Métricas-resumo: CAGR, volatilidade, drawdown e retorno ajustado ao risco

Até aqui este notebook mediu *retorno* de várias formas (acumulado, por
bloco, por janela móvel). Retorno isolado, porém, não diz se esse retorno
veio "de graça" ou custou muita oscilação/risco pelo caminho — duas
carteiras podem ter o mesmo CAGR e ser experiências completamente
diferentes de se viver como investidor. A literatura de avaliação de
estratégias/backtests (ver `DECISOES.md`, sessão 4, para as referências)
converge para um pequeno conjunto de métricas complementares, cada uma
respondendo uma pergunta específica:

- **CAGR** — taxa de crescimento composta anualizada: "que taxa fixa,
  aplicada todo ano, teria levado do valor inicial ao valor final".
- **Volatilidade anualizada** — dispersão do retorno período a período:
  quão "acidentada" é a trajetória.
- **Drawdown máximo** — a maior queda percentual entre um pico e o vale
  seguinte: a pior experiência que um investidor teria vivido, olhando o
  extrato, em algum momento da série.
- **Índice de Sharpe** — retorno em excesso ao ativo livre de risco
  (aqui, o CDI — a referência padrão de custo de oportunidade no mercado
  brasileiro), dividido pela volatilidade desse excesso. Responde "por
  unidade de risco total assumido, quanto retorno acima do CDI eu
  recebi". Valores acima de ~1 são considerados bons; abaixo de 0, a
  estratégia nem sequer compensou o risco frente ao CDI.
- **Índice de Sortino** — a mesma ideia do Sharpe, mas penalizando só a
  volatilidade "para baixo" (quedas), não toda a oscilação — mais
  adequado quando o que realmente preocupa é perder dinheiro, não
  oscilar para cima.
- **Índice de Calmar** — CAGR dividido pelo drawdown máximo em módulo:
  "quanto retorno anualizado por unidade da pior queda observada" — uma
  forma direta de comparar retorno contra o pior cenário já vivido,
  complementar ao Sharpe/Sortino (que usam volatilidade, não a pior
  queda, como medida de risco).

Nenhuma métrica isolada decide se a estratégia é boa — CAGR sem
volatilidade/drawdown esconde o risco assumido para chegar lá; Sharpe sem
CAGR não diz se o retorno absoluto é relevante. Por isso a tabela abaixo
reporta todas juntas."""
))

cells.append(nbf.v4.new_code_cell(
"""n_trimestres = len(periodos)

retorno_periodo_A = distribuicao_quota["mediana"].pct_change()

resumo = pd.DataFrame({
    "CAGR (índice de quota)": {
        "Estudo A (mediana)": metrics.cagr(distribuicao_quota["mediana"].iloc[0], distribuicao_quota["mediana"].iloc[-1], n_trimestres),
        "CDI": metrics.cagr(1.0, quota_cdi.iloc[-1], n_trimestres),
    },
    "Volatilidade anualizada": {
        "Estudo A (mediana)": metrics.volatilidade_anualizada(retorno_periodo_A.dropna()),
        "CDI": metrics.volatilidade_anualizada(cdi_ret),
    },
    "Drawdown máximo": {
        "Estudo A (mediana)": metrics.max_drawdown(distribuicao_quota["mediana"]),
        "CDI": metrics.max_drawdown(quota_cdi),
    },
    "Sharpe (CDI como livre de risco)": {
        "Estudo A (mediana)": metrics.sharpe_ratio(retorno_periodo_A, cdi_ret),
        "CDI": np.nan,
    },
    "Sortino (CDI como livre de risco)": {
        "Estudo A (mediana)": metrics.sortino_ratio(retorno_periodo_A, cdi_ret),
        "CDI": np.nan,
    },
})
resumo["Calmar (CAGR / |DD máx.|)"] = [
    metrics.calmar_ratio(cagr_linha, dd_linha)
    for cagr_linha, dd_linha in zip(resumo["CAGR (índice de quota)"], resumo["Drawdown máximo"])
]

if quota_ibov is not None:
    resumo.loc["Ibovespa", "CAGR (índice de quota)"] = metrics.cagr(1.0, quota_ibov.iloc[-1], n_trimestres)
    resumo.loc["Ibovespa", "Volatilidade anualizada"] = metrics.volatilidade_anualizada(ibov_ret)
    resumo.loc["Ibovespa", "Drawdown máximo"] = metrics.max_drawdown(quota_ibov)
    resumo.loc["Ibovespa", "Sharpe (CDI como livre de risco)"] = metrics.sharpe_ratio(ibov_ret, cdi_ret)
    resumo.loc["Ibovespa", "Sortino (CDI como livre de risco)"] = metrics.sortino_ratio(ibov_ret, cdi_ret)
    resumo.loc["Ibovespa", "Calmar (CAGR / |DD máx.|)"] = metrics.calmar_ratio(
        resumo.loc["Ibovespa", "CAGR (índice de quota)"], resumo.loc["Ibovespa", "Drawdown máximo"]
    )

resumo"""
))

cells.append(nbf.v4.new_markdown_cell(
"""O CDI não recebe Sharpe/Sortino próprios porque a métrica compara
retorno *em excesso ao CDI* — o CDI contra ele mesmo não tem excesso a
medir (por definição, zero). Isso é o esperado, não um erro."""
))

cells.append(nbf.v4.new_markdown_cell(
"""### 10.1 O que cada número da tabela significa, e o que costuma ser
considerado bom ou ruim

Os limiares abaixo são **referências de mercado, não limiares
estatísticos exatos** — vêm da prática comum de avaliação de estratégias
(ver as fontes da seção 15 de `DECISOES.md`), e servem para dar
intuição, não para decidir sozinhos se uma estratégia "passou" ou não.

- **CAGR (taxa de crescimento composta anualizada)** — a taxa fixa que,
  aplicada todo ano, levaria do valor inicial ao valor final do índice de
  quota. Não tem um "bom" ou "ruim" absoluto: só faz sentido comparado a
  uma referência. Aqui, duas referências importam: bater o **CDI** (custo
  de oportunidade — não bater o CDI significa que o investidor teria
  saído melhor simplesmente deixando o dinheiro render no banco, sem
  correr risco de bolsa) e bater a **inflação (IPCA)** (abaixo disso, o
  investidor perde poder de compra mesmo "ganhando dinheiro" nominalmente).
- **Volatilidade anualizada** — o quanto o retorno período a período
  oscila em torno da média. Não é "ruim" por si só (é o preço de buscar
  retorno acima do CDI), mas serve de referência de comparação: o
  Ibovespa historicamente oscila bem mais que o CDI (dezenas de pontos
  percentuais ao ano, tipicamente entre 20% e 35% a.a. em períodos mais
  turbulentos) — uma carteira com volatilidade parecida com a do Ibovespa
  está exposta a um risco de mercado comparável ao índice; muito acima
  disso sinaliza concentração/iliquidez amplificando o resultado (ver a
  nota da seção 7 sobre ações de pequena capitalização).
- **Drawdown máximo** — a pior queda entre um pico e o vale seguinte, em
  toda a série. Referência prática comum em gestão de risco: quedas de
  até ~20% costumam ser toleráveis para um investidor de ações; entre
  20% e 40% já é uma experiência psicologicamente difícil de sustentar
  sem vender no pior momento; acima de 40% está na faixa de crises
  históricas graves (2008, 2020). Drawdown de um índice de quota mede a
  experiência de quem entrou exatamente no pior momento — não a
  experiência "média".
- **Índice de Sharpe** (retorno em excesso ao CDI ÷ volatilidade desse
  excesso): abaixo de 0 — o risco assumido nem compensou o CDI; 0 a 0,5 —
  compensação fraca; 0,5 a 1,0 — adequada, mas não notável; 1,0 a 2,0 —
  boa; 2,0 a 3,0 — muito forte; acima de 3,0 — excepcional, e nesse caso
  vale desconfiar de amostra pequena ou sorte, não presumir uma
  estratégia extraordinária.
- **Índice de Sortino** (mesma ideia, penalizando só a volatilidade "para
  baixo"): lido na mesma escala do Sharpe, mas tende a vir mais alto para
  a mesma estratégia, já que o denominador ignora a variação positiva —
  útil sobretudo para comparar duas estratégias entre si, menos para um
  valor absoluto isolado.
- **Índice de Calmar** (CAGR ÷ |drawdown máximo|): abaixo de 0,5 é fraco
  frente ao pior cenário vivido; 0,5 a 1,0 é aceitável; acima de 1,0 é
  considerado bom (é comum em gestão de fundos multimercado usar 1,0
  como referência de corte); acima de 3,0, como no Sharpe, é mais raro e
  vale investigar a robustez do resultado."""
))

cells.append(nbf.v4.new_code_cell(
"""def classificar_sharpe_ou_sortino(v):
    if pd.isna(v):
        return "não aplicável"
    if v < 0:
        return "negativo -- não compensou o risco frente ao CDI"
    if v < 0.5:
        return "fraco"
    if v < 1.0:
        return "adequado, mas não notável"
    if v < 2.0:
        return "bom"
    if v < 3.0:
        return "muito forte"
    return "excepcional (checar se não é efeito de amostra pequena)"

def classificar_calmar(v):
    if pd.isna(v):
        return "não aplicável"
    if v < 0:
        return "negativo -- CAGR não compensou o pior drawdown"
    if v < 0.5:
        return "fraco"
    if v < 1.0:
        return "aceitável"
    if v < 3.0:
        return "bom"
    return "excepcional (checar robustez do resultado)"

def classificar_drawdown(v):
    if pd.isna(v):
        return "não aplicável"
    v = abs(v)
    if v < 0.20:
        return "moderado (tolerável para a maioria dos investidores de ações)"
    if v < 0.40:
        return "severo (psicologicamente difícil de sustentar sem vender no pior momento)"
    return "muito severo (faixa de crises históricas graves, como 2008 ou 2020)"

print("Leitura das métricas de risco/retorno ajustado, linha a linha:\\n")
for linha in resumo.index:
    print(f"— {linha} —")
    cagr_v = resumo.loc[linha, "CAGR (índice de quota)"]
    cdi_cagr = resumo.loc["CDI", "CAGR (índice de quota)"]
    if linha != "CDI" and pd.notna(cagr_v):
        comparativo = "acima" if cagr_v > cdi_cagr else "abaixo"
        print(f"  CAGR {cagr_v:.1%}, {comparativo} do CDI ({cdi_cagr:.1%}).")
    dd_v = resumo.loc[linha, "Drawdown máximo"]
    if pd.notna(dd_v) and dd_v != 0:
        print(f"  Drawdown máximo {dd_v:.1%} -> {classificar_drawdown(dd_v)}.")
    sharpe_v = resumo.loc[linha, "Sharpe (CDI como livre de risco)"]
    if pd.notna(sharpe_v):
        print(f"  Sharpe {sharpe_v:.2f} -> {classificar_sharpe_ou_sortino(sharpe_v)}.")
    sortino_v = resumo.loc[linha, "Sortino (CDI como livre de risco)"]
    if pd.notna(sortino_v):
        print(f"  Sortino {sortino_v:.2f} -> {classificar_sharpe_ou_sortino(sortino_v)}.")
    calmar_v = resumo.loc[linha, "Calmar (CAGR / |DD máx.|)"]
    if pd.notna(calmar_v):
        print(f"  Calmar {calmar_v:.2f} -> {classificar_calmar(calmar_v)}.")
    print()"""
))

cells.append(nbf.v4.new_markdown_cell(
"""## 11. O que este notebook mostra, e o que ele deliberadamente não decide

Este notebook mede o desempenho de um sorteio uniforme, sem nenhum
critério fundamentalista, contra dois benchmarks (CDI e Ibovespa), sob
várias formas de
recorte temporal e de risco: acumulado, valor em reais, blocos de
ano-calendário, distribuição de janelas móveis, e retorno ajustado ao
risco (Sharpe, Sortino, Calmar). Ele **não** conclui se aleatoriedade
"bate" ou "perde" do mercado — essa leitura depende de qual das métricas
acima importa mais para a pergunta que está sendo feita (retorno absoluto?
retorno por unidade de risco? pior cenário vivido?), e é justamente por
isso que o notebook mostra várias, em vez de reduzir tudo a um único
número.

## 12. Próximos passos (não implementados neste notebook)

- Este resultado já está exportado em
  `results/A_aleatorio_universo/v1/` -- `equity_curve.parquet`,
  `metrics_resumo.parquet`, `auditoria_trimestral.csv`, os gráficos desta
  análise em `graficos/` e `config_usado.json` (ver DECISOES.md, decisão
  nº33, para o que cada arquivo contém e por quê). Este notebook continua
  sendo a fonte -- os arquivos de `results/` são a exportação read-only
  para quem não quer reabrir o Jupyter.
- Repetir a mesma estrutura de análise (índice de quota, blocos, janelas
  móveis e métricas de risco) para os estudos B e C, agora que o universo
  elegível já reflete o universo investível real -- e, quando chegar lá,
  a mesma exportação para `results/B_aleatorio_setorial/` e
  `results/C_crescimento_vs_dividendos/`.
- A interface interativa das 64 janelas (navegação por trimestre, N e M
  ao vivo) já está implementada e publicada para o Estudo A (ver
  `DECISOES.md`, decisões nº25-29, 32); falta gerá-la para B e C quando
  tiverem a mesma profundidade de análise de A."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/A_aleatorio_universo", exist_ok=True)
with open("cases/A_aleatorio_universo/01_backtest_A.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook A escrito.")
