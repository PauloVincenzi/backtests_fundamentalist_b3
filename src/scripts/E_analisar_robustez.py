"""Aplica a bateria de robustez estatística (bootstrap de blocos + Bonferroni
+ estabilidade fora da amostra -- `src/engine/robustez.py`, DECISOES.md,
decisão nº49) ao Estudo E, gerando `robustez_metricas.parquet/csv` em
`results/E_ranking_valuation/v1/` -- o mesmo artefato que
`F_export_resultados.py` já gera nativamente para F.

**Por que um script separado, em vez de regenerar `E_backtests.ipynb`
inteiro**: a análise de robustez só precisa da série de `quota_mediana`
por métrica e dos benchmarks -- já salvos em
`equity_curve_por_metrica.csv/parquet` pela rodada de exportação de E
que já existia antes desta sessão. Reexecutar as 8×500 simulações de E
inteiras só para acrescentar esta tabela seria refazer trabalho já
correto e já publicado, sem necessidade -- este script lê o resultado já
exportado (não reimplementa nada do motor) e só acrescenta a tabela nova.
O notebook `E_backtests.ipynb` em si não foi reescrito para embutir esta
seção (ao contrário de F, que já nasce com ela, seção 10) -- ver
DECISOES.md, decisão nº49, para o registro explícito dessa escolha de
escopo.

Uso: python src/scripts/E_analisar_robustez.py
Saída: results/E_ranking_valuation/v1/robustez_metricas.parquet/csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import metrics, robustez  # noqa: E402

RESULTS_DIR = REPO_ROOT / "results" / "E_ranking_valuation" / "v1"


def main() -> None:
    equity = pd.read_csv(RESULTS_DIR / "equity_curve_por_metrica.csv")
    periodos = sorted(equity["periodo"].unique())
    metricas_lista = list(equity["metrica"].unique())

    quota_por_metrica = {
        m: equity[equity["metrica"] == m].set_index("periodo")["quota_mediana"].reindex(periodos)
        for m in metricas_lista
    }
    quota_cdi = equity.drop_duplicates("periodo").set_index("periodo")["quota_cdi"].reindex(periodos)
    tem_ibov = "quota_ibovespa" in equity.columns
    quota_ibov = (
        equity.drop_duplicates("periodo").set_index("periodo")["quota_ibovespa"].reindex(periodos)
        if tem_ibov else None
    )
    cdi_ret = quota_cdi.pct_change()
    ibov_ret = quota_ibov.pct_change() if quota_ibov is not None else None

    primeira_metade, segunda_metade = robustez.dividir_periodos_meio(periodos)
    print(f"Primeira metade: {primeira_metade[0]}-{primeira_metade[-1]} ({len(primeira_metade)} trimestres)")
    print(f"Segunda metade: {segunda_metade[0]}-{segunda_metade[-1]} ({len(segunda_metade)} trimestres)")

    linhas, p_valores_cdi, p_valores_ibov = [], {}, {}
    for m in metricas_lista:
        quota_mediana = quota_por_metrica[m]
        ret_estrategia = quota_mediana.pct_change().dropna()

        ic_cagr = robustez.intervalo_confianca_cagr(ret_estrategia)
        teste_cdi = robustez.teste_bootstrap_vs_benchmark(ret_estrategia, cdi_ret.reindex(ret_estrategia.index))
        p_valores_cdi[m] = teste_cdi["p_valor_unilateral"]

        linha = {
            "metrica": m,
            "cagr_pontual": ic_cagr["cagr_pontual"],
            "cagr_ic90_inferior": ic_cagr["ic_inferior"],
            "cagr_ic90_superior": ic_cagr["ic_superior"],
            "diferenca_cagr_vs_cdi": teste_cdi["diferenca_cagr_pontual"],
            "p_valor_unilateral_vs_cdi_bruto": teste_cdi["p_valor_unilateral"],
        }
        if ibov_ret is not None:
            teste_ibov = robustez.teste_bootstrap_vs_benchmark(ret_estrategia, ibov_ret.reindex(ret_estrategia.index))
            p_valores_ibov[m] = teste_ibov["p_valor_unilateral"]
            linha["diferenca_cagr_vs_ibovespa"] = teste_ibov["diferenca_cagr_pontual"]
            linha["p_valor_unilateral_vs_ibovespa_bruto"] = teste_ibov["p_valor_unilateral"]

        for rotulo_metade, periodos_metade in [("primeira_metade", primeira_metade), ("segunda_metade", segunda_metade)]:
            cagr_metrica_metade = metrics.cagr(
                quota_mediana.loc[periodos_metade[0]], quota_mediana.loc[periodos_metade[-1]], len(periodos_metade)
            )
            quota_cdi_metade = quota_cdi.loc[periodos_metade] / quota_cdi.loc[periodos_metade[0]]
            cagr_cdi_metade = metrics.cagr(quota_cdi_metade.iloc[0], quota_cdi_metade.iloc[-1], len(periodos_metade))
            linha[f"cagr_{rotulo_metade}"] = cagr_metrica_metade
            linha[f"bate_cdi_{rotulo_metade}"] = bool(cagr_metrica_metade > cagr_cdi_metade)
        linha["estavel_vs_cdi_entre_metades"] = linha["bate_cdi_primeira_metade"] == linha["bate_cdi_segunda_metade"]

        linhas.append(linha)

    correcao_cdi = robustez.correcao_bonferroni(p_valores_cdi)
    for linha in linhas:
        linha["p_valor_ajustado_vs_cdi_bonferroni"] = correcao_cdi[linha["metrica"]]["p_valor_ajustado"]
    if p_valores_ibov:
        correcao_ibov = robustez.correcao_bonferroni(p_valores_ibov)
        for linha in linhas:
            linha["p_valor_ajustado_vs_ibovespa_bonferroni"] = correcao_ibov[linha["metrica"]]["p_valor_ajustado"]

    tabela = pd.DataFrame(linhas).set_index("metrica")
    tabela.to_parquet(RESULTS_DIR / "robustez_metricas.parquet")
    tabela.to_csv(RESULTS_DIR / "robustez_metricas.csv")
    print(f"\nrobustez_metricas.parquet/csv escritos em {RESULTS_DIR}")
    print(tabela)


if __name__ == "__main__":
    main()
