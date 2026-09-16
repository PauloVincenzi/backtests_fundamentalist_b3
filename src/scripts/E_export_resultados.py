"""Exporta os resultados duráveis do Estudo E para `results/E_ranking_valuation/`.

Ver DECISOES.md, decisões nº42 e nº43, para o racional completo: as oito
fórmulas de valuation com suas cascatas de variantes hierárquicas
(`src/engine/valuation.py`), por que DCF e NAV ficam de fora desta
versão, e os números reais de cobertura/resultado medidos ao construir
este estudo.

Este script não duplica nenhuma lógica de cálculo: reexecuta exatamente
os mesmos passos de `cases/E_ranking_valuation/E_backtests.ipynb` (seções
3, 6, 7, 8 e 9) -- só troca `plt.show()` por `fig.savefig(...)` e junta as
8 métricas em tabelas "longas" (uma linha por período×métrica, ou
métrica×indicador), mesmo padrão de `B_export_resultados.py`.

Uso: python src/scripts/E_export_resultados.py
Saída, em results/E_ranking_valuation/:
  - config_usado.json                     (ConfigBacktest.salvar(), + hash/
                                             commit do snapshot do painel,
                                             cobertura por métrica, vitórias)
  - resumo_metricas.parquet/csv           (CAGR/Vol/Drawdown/Sharpe/Sortino/
                                             Calmar por métrica, formato
                                             longo, + linhas CDI/Ibovespa)
  - equity_curve_por_metrica.parquet/csv  (índice de quota e valor em R$,
                                             mediana + p10 + p90, por
                                             período × métrica, formato
                                             longo)
  - auditoria_trimestral_por_metrica.csv  (uma simulação ilustrativa por
                                             métrica, formato longo)
  - graficos/*.png                        (4 figuras: cobertura por
                                             métrica, comparação sobreposta,
                                             pequenos múltiplos, taxa de
                                             vitória por bloco de 1 ano)
"""
from __future__ import annotations

import functools
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import benchmarks, config, data_io, metrics, monte_carlo, portfolio, selection, universe, valuation, viz  # noqa: E402

CASE_DIR = REPO_ROOT / "cases" / "E_ranking_valuation"
RESULTS_DIR = REPO_ROOT / "results" / "E_ranking_valuation"
GRAFICOS_DIR = RESULTS_DIR / "graficos"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAFICOS_DIR.mkdir(parents=True, exist_ok=True)

    caminho_yaml = CASE_DIR / "config.yaml"
    with open(caminho_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    metricas_lista = valuation.METRICAS_COMPUTAVEIS
    cores_metrica = dict(zip(metricas_lista, viz.PALETA_CATEGORICA_LARGA))

    manifest = json.loads((REPO_ROOT / "data" / "snapshot_painel" / "manifest.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # 1. Setup -- painel + as 8 métricas + 8 máscaras/rankings (seção 3)
    # ------------------------------------------------------------------
    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)
    x = range(len(periodos))
    metricas_completas = valuation.calcular_todas_as_metricas(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    # -- ver DECISOES.md para o racional completo: `valor_antes_aporte` usa
    # `holdings @ preco_t` incondicionalmente e é essa marcação a mercado,
    # não a métrica de ranking em si, que capturava o salto/queda
    # implausível de um ticker já em carteira no trimestre sinalizado.
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    mascaras_metrica, rankings_metrica, selecionar_metrica = {}, {}, {}
    for m in metricas_lista:
        obter = functools.partial(valuation.universo_elegivel_com_metrica, metrica=m, metricas=metricas_completas)
        universos = universe.construir_universos(painel, periodos, obter)
        mascaras_metrica[m] = portfolio.construir_mascara_universo(
            dados, universos, mascara_excluir=mascara_descontinuidade
        )
        rankings_metrica[m] = valuation.construir_ranking_por_periodo(dados.tickers, periodos, metricas_completas, m)
        selecionar_metrica[m] = functools.partial(selection.selecionar_top_n_ranking, ranking_por_periodo=rankings_metrica[m])

    cdi_ret_array = benchmarks.retorno_trimestral_cdi().reindex(periodos).to_numpy()

    # --- gráfico 1: cobertura de cada métrica (pequenos múltiplos 4x2) ---
    fig, eixos = plt.subplots(4, 2, figsize=(11, 11), sharex=True)
    for ax, m in zip(eixos.flat, metricas_lista):
        tamanhos = mascaras_metrica[m].sum(axis=1)
        ax.plot(x, tamanhos, color=cores_metrica[m], linewidth=1.6)
        ax.set_title(valuation.METADADOS_METRICA[m]["rotulo"], fontsize=9)
        ax.text(0.02, 0.92, f"min={int(tamanhos.min())}  max={int(tamanhos.max())}",
                 transform=ax.transAxes, fontsize=7, va="top", color="grey")
    for ax in eixos[-1, :]:
        ax.set_xticks(list(x)[::8])
        ax.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
    fig.suptitle("Tamanho do universo elegível por métrica de valuation", y=1.0)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "01_cobertura_por_metrica.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 2. Auditoria trimestral por métrica (simulação ilustrativa única)
    # ------------------------------------------------------------------
    auditorias = []
    for m in metricas_lista:
        resultado = portfolio.simular_carteira(
            dados, mascaras_metrica[m], selecionar_metrica[m],
            n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"],
            guardar_holdings=True, remunerar_caixa_cdi=cdi_ret_array,
            preco_marcacao=preco_marcacao,
        )
        tabela = resultado.historico.copy()
        tabela["indice_quota"] = metrics.indice_quota(tabela)
        tabela = tabela.rename(columns={
            "valor_antes_aporte": "valor_inicio_trimestre",
            "aporte_periodo": "aporte_trimestre",
            "dividendos_periodo": "dividendos_reinvestidos",
            "valor_carteira": "valor_fim_trimestre",
        })
        tabela["metrica"] = valuation.METADADOS_METRICA[m]["rotulo"]
        tabela["periodo"] = tabela.index
        auditorias.append(tabela[[
            "metrica", "periodo", "valor_inicio_trimestre", "aporte_trimestre",
            "dividendos_reinvestidos", "juros_caixa_periodo", "valor_fim_trimestre",
            "aporte_acumulado", "indice_quota", "n_ativos_carteira",
        ]])
    auditoria_longa = pd.concat(auditorias, ignore_index=True)
    auditoria_longa.to_csv(RESULTS_DIR / "auditoria_trimestral_por_metrica.csv", index=False)

    # ------------------------------------------------------------------
    # 3. Monte Carlo das 8 métricas (500 "simulações" cada -- dispersão
    #    esperada ~zero, ranking é determinístico, ver decisão nº43)
    # ------------------------------------------------------------------
    print(f"Rodando {cfg['n_sims']} simulações para {len(metricas_lista)} métricas...")
    distribuicoes_quota, distribuicoes_valor = {}, {}
    for m in metricas_lista:
        mc = monte_carlo.rodar_monte_carlo(
            dados, mascaras_metrica[m], selecionar_metrica[m],
            n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
            remunerar_caixa_cdi=cdi_ret_array, motor_kwargs={"preco_marcacao": preco_marcacao},
        )
        quotas_mc = metrics.indice_quota_monte_carlo(mc)
        distribuicoes_quota[m] = metrics.agregar_distribuicao_larga(quotas_mc)
        distribuicoes_valor[m] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    print("  concluído.")

    # ------------------------------------------------------------------
    # 4. Benchmarks
    # ------------------------------------------------------------------
    cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
    quota_cdi = (1 + cdi_ret).cumprod()
    try:
        ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
        quota_ibov = (1 + ibov_ret).cumprod()
    except FileNotFoundError as e:
        print(e)
        ibov_ret, quota_ibov = None, None
    valor_cdi = metrics.valor_com_aportes(cdi_ret, cfg["m"], periodos)
    valor_ibov = metrics.valor_com_aportes(ibov_ret, cfg["m"], periodos) if quota_ibov is not None else None

    # --- equity_curve_por_metrica.parquet/csv (formato longo) ---
    linhas_equity = []
    for m in metricas_lista:
        dq, dv = distribuicoes_quota[m], distribuicoes_valor[m]
        bloco = pd.DataFrame({
            "periodo": periodos,
            "metrica": valuation.METADADOS_METRICA[m]["rotulo"],
            "quota_mediana": dq["mediana"].values,
            "quota_p10": dq["p10"].values,
            "quota_p90": dq["p90"].values,
            "valor_mediana": dv["mediana"].values,
            "valor_p10": dv["p10"].values,
            "valor_p90": dv["p90"].values,
            "quota_cdi": quota_cdi.values,
            "valor_cdi": valor_cdi.values,
        })
        if quota_ibov is not None:
            bloco["quota_ibovespa"] = quota_ibov.values
            bloco["valor_ibovespa"] = valor_ibov.values
        linhas_equity.append(bloco)
    equity_longa = pd.concat(linhas_equity, ignore_index=True)
    equity_longa.to_parquet(RESULTS_DIR / "equity_curve_por_metrica.parquet")
    equity_longa.to_csv(RESULTS_DIR / "equity_curve_por_metrica.csv", index=False)

    # --- gráfico 2: comparação entre métricas, sobreposta ---
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for m in metricas_lista:
        dq = distribuicoes_quota[m]
        ax.plot(x, dq["mediana"], label=valuation.METADADOS_METRICA[m]["rotulo"], color=cores_metrica[m], linewidth=1.8)
    ax.plot(x, quota_cdi.values, label="CDI", color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    if quota_ibov is not None:
        ax.plot(x, quota_ibov.values, label="Ibovespa", color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    ax.set_yscale("log")
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel(f"Índice de rentabilidade acumulada (base = 1,0 em {periodos[0]}, escala log)")
    ax.set_title(f"Estudo E — mediana por métrica (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre)")
    ax.legend(loc="upper left", ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "02_comparacao_metricas.png", dpi=150)
    plt.close(fig)

    # --- gráfico 3: pequenos múltiplos ---
    fig, eixos = plt.subplots(4, 2, figsize=(11, 12), sharex=True)
    for ax, m in zip(eixos.flat, metricas_lista):
        dq = distribuicoes_quota[m]
        ax.fill_between(x, dq["p10"], dq["p90"], alpha=0.15, color=cores_metrica[m])
        ax.plot(x, dq["mediana"], color=cores_metrica[m], linewidth=1.8)
        ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=1.0)
        if quota_ibov is not None:
            ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=1.0)
        ax.set_yscale("log")
        ax.set_title(f"{valuation.METADADOS_METRICA[m]['rotulo']} ({dq['mediana'].iloc[-1] - 1:+.0%})", fontsize=9)
    for ax in eixos[-1, :]:
        ax.set_xticks(list(x)[::8])
        ax.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
    fig.suptitle("Rentabilidade por métrica -- mediana + faixa p10-p90 (largura ~0, ranking determinístico)", y=1.0)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "03_pequenos_multiplos_por_metrica.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 5. Blocos de 1 ano: taxa de vitória por métrica
    # ------------------------------------------------------------------
    vitorias_rows = []
    for m in metricas_lista:
        bloco_m = metrics.retornos_por_bloco(distribuicoes_quota[m]["mediana"], 4)
        bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4)
        tabela = pd.DataFrame({
            "metrica_ret": bloco_m.set_index("fim")["retorno_anualizado"],
            "cdi_ret": bloco_cdi.set_index("fim")["retorno_anualizado"],
        })
        vs_cdi = int((tabela["metrica_ret"] > tabela["cdi_ret"]).sum())
        linha = {"metrica": valuation.METADADOS_METRICA[m]["rotulo"], "vs_cdi": vs_cdi, "n_blocos": int(len(tabela))}
        if quota_ibov is not None:
            bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4)
            tabela["ibov_ret"] = bloco_ibov.set_index("fim")["retorno_anualizado"]
            linha["vs_ibovespa"] = int((tabela["metrica_ret"] > tabela["ibov_ret"]).sum())
        vitorias_rows.append(linha)
    tabela_vitorias = pd.DataFrame(vitorias_rows).set_index("metrica")

    ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
        kind="bar", figsize=(11, 4.5),
        title=f"Blocos de 1 ano vencidos pela mediana da métrica, de {tabela_vitorias['n_blocos'].iloc[0]} blocos possíveis (não sobrepostos)",
    )
    ax.axhline(tabela_vitorias["n_blocos"].iloc[0] / 2, color="grey", linewidth=0.8, linestyle=":")
    ax.set_ylabel("nº de blocos de 1 ano vencidos")
    plt.tight_layout()
    ax.figure.savefig(GRAFICOS_DIR / "04_taxa_vitoria_blocos_1_ano.png", dpi=150)
    plt.close(ax.figure)

    # ------------------------------------------------------------------
    # 6. Métricas-resumo por métrica de ranking (formato longo)
    # ------------------------------------------------------------------
    n_trimestres = len(periodos)
    linhas_resumo = []
    for m in metricas_lista:
        dq = distribuicoes_quota[m]
        ret_periodo = dq["mediana"].pct_change()
        cagr_m = metrics.cagr(dq["mediana"].iloc[0], dq["mediana"].iloc[-1], n_trimestres)
        dd_m = metrics.max_drawdown(dq["mediana"])
        linhas_resumo.append({
            "metrica": valuation.METADADOS_METRICA[m]["rotulo"],
            "CAGR (índice de quota)": cagr_m,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
            "Drawdown máximo": dd_m,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_m, dd_m),
        })
    linhas_resumo.append({
        "metrica": "CDI",
        "CAGR (índice de quota)": metrics.cagr(1.0, quota_cdi.iloc[-1], n_trimestres),
        "Volatilidade anualizada": metrics.volatilidade_anualizada(cdi_ret),
        "Drawdown máximo": metrics.max_drawdown(quota_cdi),
        "Sharpe (CDI como livre de risco)": np.nan,
        "Sortino (CDI como livre de risco)": np.nan,
        "Calmar (CAGR / |DD máx.|)": np.nan,
    })
    if quota_ibov is not None:
        cagr_ibov = metrics.cagr(1.0, quota_ibov.iloc[-1], n_trimestres)
        dd_ibov = metrics.max_drawdown(quota_ibov)
        linhas_resumo.append({
            "metrica": "Ibovespa",
            "CAGR (índice de quota)": cagr_ibov,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ibov_ret),
            "Drawdown máximo": dd_ibov,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ibov_ret, cdi_ret),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ibov_ret, cdi_ret),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_ibov, dd_ibov),
        })
    resumo_metricas = pd.DataFrame(linhas_resumo).set_index("metrica")
    resumo_metricas.to_parquet(RESULTS_DIR / "resumo_metricas.parquet")
    resumo_metricas.to_csv(RESULTS_DIR / "resumo_metricas.csv")

    # ------------------------------------------------------------------
    # 7. config_usado.json
    # ------------------------------------------------------------------
    manifest_parquet = manifest.get("files", {}).get("painel_fundamentalista_wide.parquet", {})
    universo_a_por_periodo = np.array([len(universe.universo_elegivel(painel, p)) for p in periodos])
    cfg_obj = config.ConfigBacktest.carregar_yaml(
        caminho_yaml,
        extra={
            **(cfg.get("extra") or {}),
            "snapshot_painel_sha256": manifest_parquet.get("sha256"),
            "snapshot_painel_source_commit": manifest.get("source_commit"),
            "snapshot_painel_copied_at_utc": manifest.get("copied_at_utc"),
            "vitorias_blocos_1_ano_por_metrica": tabela_vitorias.reset_index().to_dict(orient="records"),
            "cobertura_por_metrica": {
                m: {
                    "min": int(mascaras_metrica[m].sum(axis=1).min()),
                    "max": int(mascaras_metrica[m].sum(axis=1).max()),
                    "cobertura_media_pct_do_universo_A": round(
                        float((mascaras_metrica[m].sum(axis=1) / universo_a_por_periodo).mean()) * 100, 1
                    ),
                    "trimestres_com_0_elegiveis": int((mascaras_metrica[m].sum(axis=1) == 0).sum()),
                    "distintos_no_periodo_todo": int(mascaras_metrica[m].any(axis=0).sum()),
                }
                for m in metricas_lista
            },
            "metricas_pendentes": valuation.METRICAS_PENDENTES,
            "correcao_descontinuidade_preco_decisao_57": {
                "n_eventos_sinalizados": int(len(eventos_descontinuidade)),
                "n_tickers_afetados": int(eventos_descontinuidade["ticker"].nunique()) if len(eventos_descontinuidade) else 0,
                "mecanismo": "mascara_excluir (universo) + preco_marcacao (marcação a mercado)",
            },
        },
    )
    cfg_obj.salvar(RESULTS_DIR / "config_usado.json")

    print(f"\nResultados exportados em {RESULTS_DIR}")
    for p in sorted(RESULTS_DIR.rglob("*")):
        if p.is_file():
            print(f"  {p.relative_to(RESULTS_DIR)} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
