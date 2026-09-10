"""Gera cases/C_crescimento_vs_dividendos/01_backtest_C.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

cells.append(nbf.v4.new_markdown_cell(
"""# Estudo C — Crescimento vs. Dividendos

Repete o procedimento do estudo A restringindo o universo elegível a dois
buckets por período: **Crescimento** e **Dividendos**, classificados pelo
`DIVIDEND_YIELD` (TTM) do próprio período via corte pela mediana (ver
`universe.classificar_crescimento_dividendos` e `DECISOES.md`, seção 2 —
é uma proxy simples, não uma classificação fundamentalista rigorosa de
estilo).

**Notebook intencionalmente incompleto** — mesma lógica do notebook de B,
adaptada para 2 buckets em vez de 10 setores. Monte Carlo, comparação
Crescimento vs. Dividendos, e gravação em `results/C/<bucket>/` ficam para
completar depois."""
))

cells.append(nbf.v4.new_markdown_cell("## 1. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "C_crescimento_vs_dividendos") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml
import numpy as np
import pandas as pd

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, config as engine_config

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
cfg["buckets"]"""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Painel + matrizes vetorizadas"))

cells.append(nbf.v4.new_code_cell(
"""painel = data_io.load_painel()
periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
dados = portfolio.construir_dados_vetorizados(painel, periodos)
print(f"{len(periodos)} periodos, {len(dados.tickers)} ativos no painel completo")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""## 3. Checagem prévia: quantas empresas caem em cada bucket, por período?

Vale olhar isso antes de simular -- se um bucket tiver 0 empresas em
vários trimestres iniciais (esperado para 'Dividendos': o `DIVIDEND_YIELD`
ainda não tem cobertura suficiente em 2010-2011), o motor trata isso como
caixa ocioso (ver DECISOES.md, seção 5), não como erro."""
))

cells.append(nbf.v4.new_code_cell(
"""contagem_buckets = []
for periodo in periodos:
    universo = universe.universo_elegivel(painel, periodo)
    classificacao = universe.classificar_crescimento_dividendos(universo)
    contagem_buckets.append({
        "periodo": periodo,
        "Crescimento": int((classificacao == "Crescimento").sum()),
        "Dividendos": int((classificacao == "Dividendos").sum()),
    })
contagem_buckets = pd.DataFrame(contagem_buckets).set_index("periodo")
contagem_buckets.plot(figsize=(10, 4), title="Nº de empresas elegíveis por bucket, por trimestre")"""
))

cells.append(nbf.v4.new_markdown_cell("## 4. Simulação ilustrativa por bucket (não Monte Carlo ainda)"))

cells.append(nbf.v4.new_code_cell(
"""resultados_por_bucket = {}

for bucket in cfg["buckets"]:
    def obter_universo_bucket(painel, periodo, bucket=bucket):
        return universe.universo_elegivel_por_bucket(painel, periodo, bucket)

    universos_bucket = universe.construir_universos(painel, periodos, obter_universo_bucket)
    mascara_bucket = portfolio.construir_mascara_universo(dados, universos_bucket)

    resultado = portfolio.simular_carteira(
        dados, mascara_bucket, selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"],
    )
    resultados_por_bucket[bucket] = resultado
    print(f"{bucket:12s} -- caixa ocioso acumulado nos primeiros trimestres: "
          f"{resultado.historico['caixa_ocioso_fim_periodo'].iloc[:8].tolist()}")
    print(f"{'':12s}   valor final (1 simulação): {resultado.historico['valor_carteira'].iloc[-1]:,.0f}")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""## 5. Próximos passos (não implementados neste notebook)

- Substituir a simulação ilustrativa por `monte_carlo.rodar_monte_carlo`
  (500 sims) para cada bucket.
- Comparar as distribuições de Crescimento vs. Dividendos entre si e
  contra o baseline A.
- Salvar cada bucket em `results/C/<bucket>/` com `equity_curve.parquet`,
  `metrics.parquet` e `config_usado.json` (`universo_filtro=<bucket>`)."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/C_crescimento_vs_dividendos", exist_ok=True)
with open("cases/C_crescimento_vs_dividendos/01_backtest_C.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook C escrito.")
