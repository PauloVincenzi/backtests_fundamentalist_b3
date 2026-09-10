"""Gera cases/B_aleatorio_setorial/01_backtest_B.ipynb via nbformat."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

cells.append(nbf.v4.new_markdown_cell(
"""# Estudo B — Aleatório setorial

Repete o procedimento do estudo A (sorteio uniforme, aporte trimestral M,
N ativos por trimestre) restringindo o universo elegível a **cada um dos
10 setores macro** por vez (ver `data/setor_mapping.csv` e `DECISOES.md`,
seção 1, para como e por que os 53 `setor_atividade` do painel foram
consolidados nesses 10).

**Notebook intencionalmente incompleto** — monta a estrutura (1 laço sobre
os 10 setores, reaproveitando o motor de A) e roda uma simulação
ilustrativa por setor só para validar que cada universo setorial tem
ativos suficientes. Monte Carlo por setor, comparação entre setores, e
gravação em `results/B/<setor>/` ficam para completar depois — ver seção
final."""
))

cells.append(nbf.v4.new_markdown_cell("## 1. Setup"))

cells.append(nbf.v4.new_code_cell(
"""import sys
from pathlib import Path

REPO_ROOT = Path.cwd().parents[1] if (Path.cwd().name == "B_aleatorio_setorial") else Path.cwd()
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml
import numpy as np
import pandas as pd

from engine import data_io, universe, selection, portfolio, monte_carlo, benchmarks, metrics, config as engine_config

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

with open("config.yaml", "r", encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
cfg["setores"]"""
))

cells.append(nbf.v4.new_markdown_cell("## 2. Painel + matrizes vetorizadas (calculado 1x, reaproveitado pelos 10 setores)"))

cells.append(nbf.v4.new_code_cell(
"""painel = data_io.load_painel()
periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
dados = portfolio.construir_dados_vetorizados(painel, periodos)
print(f"{len(periodos)} periodos, {len(dados.tickers)} ativos no painel completo")"""
))

cells.append(nbf.v4.new_markdown_cell(
"""## 3. Laço sobre os 10 setores

Cada iteração: universo elegível restrito ao setor (`universe.universo_elegivel_por_setor`),
máscara vetorizada, e **1 simulação ilustrativa** (não Monte Carlo ainda) só
para checar o tamanho do universo e ter um número de referência."""
))

cells.append(nbf.v4.new_code_cell(
"""resultados_por_setor = {}

for setor in cfg["setores"]:
    def obter_universo_setor(painel, periodo, setor=setor):
        return universe.universo_elegivel_por_setor(painel, periodo, setor)

    universos_setor = universe.construir_universos(painel, periodos, obter_universo_setor)
    mascara_setor = portfolio.construir_mascara_universo(dados, universos_setor)
    tamanhos = mascara_setor.sum(axis=1)

    resultado = portfolio.simular_carteira(
        dados, mascara_setor, selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"],
    )
    resultados_por_setor[setor] = {
        "mascara": mascara_setor,
        "resultado": resultado,
        "universo_min": int(tamanhos.min()),
        "universo_max": int(tamanhos.max()),
    }

resumo_setores = pd.DataFrame({
    setor: {
        "universo_min": r["universo_min"],
        "universo_max": r["universo_max"],
        "valor_final_1_simulacao": r["resultado"].historico["valor_carteira"].iloc[-1],
    }
    for setor, r in resultados_por_setor.items()
}).T
resumo_setores"""
))

cells.append(nbf.v4.new_markdown_cell(
"""**Atenção**: `valor_final_1_simulacao` é uma única simulação por setor —
não usar isso para "rankear setores" (ver DECISOES.md, seção 6). Setores
com poucos ativos elegíveis no início da série (`universo_min` baixo,
possivelmente 0-2) terão dispersão Monte Carlo enorme -- é esperado.

## 4. Próximos passos (não implementados neste notebook)

- Substituir a simulação ilustrativa por `monte_carlo.rodar_monte_carlo`
  (500 sims) para cada setor, como no notebook de A.
- Comparar as distribuições dos 10 setores entre si e contra o baseline A
  (mesmo N, M, seed_base) — isso é o que realmente responde "esse setor
  ajuda ou atrapalha", não a comparação bruta de valores finais.
- Salvar cada setor em `results/B/<setor>/` com `equity_curve.parquet`,
  `metrics.parquet` e `config_usado.json` (`universo_filtro=<setor>`)."""
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.11"},
}

import os
os.makedirs("cases/B_aleatorio_setorial", exist_ok=True)
with open("cases/B_aleatorio_setorial/01_backtest_B.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("notebook B escrito.")
