"""Exporta os resultados duráveis do Estudo B para `results/B_aleatorio_setorial/`.

Ver DECISOES.md, decisão nº33, para o racional geral da separação cases/
(definição/fonte do estudo) vs. results/ (saída gerada, versionada,
read-only) e decisão nº35 para o racional específico do formato "longo"
usado aqui (uma tabela só, com coluna `setor`, em vez de uma subpasta por
setor) e do mecanismo de N-cap por sub-universo.

Este script não duplica nenhuma lógica de cálculo: reexecuta exatamente os
mesmos passos e as mesmas chamadas de `src/engine/` que
`cases/B_aleatorio_setorial/B_backtests.ipynb` usa nas seções 3, 6, 7, 8 e
9 -- só troca `plt.show()`/saída de célula por `fig.savefig(...)` e
DataFrame solto por `to_parquet`/`to_csv`, e junta os 10 setores em tabelas
"longas" (uma linha por combinação período×setor, ou setor×métrica) em vez
de uma pasta por setor -- mais fácil de carregar e comparar de uma vez só
(`df[df.setor == "Financeiro"]`) do que abrir 10 arquivos. Rodar este
script não substitui o notebook como documento metodológico; produz a
exportação read-only dele.

Uso: python src/scripts/B_export_resultados.py
Saída, em results/B_aleatorio_setorial/:
  - config_usado.json                  (ConfigBacktest.salvar(), + hash/
                                          commit do snapshot do painel +
                                          contagem de vitórias por setor)
  - resumo_setores.parquet/csv         (CAGR/Vol/Drawdown/Sharpe/Sortino/
                                          Calmar por setor, formato longo,
                                          + linhas CDI/Ibovespa -- seção 9)
  - equity_curve_por_setor.parquet/csv (índice de quota e valor em R$,
                                          mediana + p10 + p90 das 500
                                          simulações, por período × setor,
                                          formato longo -- seções 6 a 8)
  - auditoria_trimestral_por_setor.csv (uma simulação ilustrativa por
                                          setor, formato longo -- seção 4.1)
  - graficos/*.png                     (4 figuras: tamanho de universo por
                                          setor, comparação sobreposta,
                                          pequenos múltiplos, taxa de
                                          vitória por bloco de 1 ano --
                                          seções 4, 7, 7.1 e 8)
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

CASE_DIR = REPO_ROOT / "cases" / "B_aleatorio_setorial"
RESULTS_DIR = REPO_ROOT / "results" / "B_aleatorio_setorial"
GRAFICOS_DIR = RESULTS_DIR / "graficos"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAFICOS_DIR.mkdir(parents=True, exist_ok=True)

    caminho_yaml = CASE_DIR / "config.yaml"
    with open(caminho_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    setores = cfg["setores"]
    cores_setor = dict(zip(setores, viz.PALETA_CATEGORICA_LARGA))

    manifest = json.loads((REPO_ROOT / "data" / "snapshot_painel" / "manifest.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # 1. Setup -- painel + 10 máscaras de universo setorial (seção 3)
    # ------------------------------------------------------------------
    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)
    x = range(len(periodos))

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    # -- ver A_export_resultados.py para o detalhe completo; aqui é a mesma
    # correção genérica, aplicada uma vez sobre `dados` e reaproveitada
    # pelos 10 sub-universos setoriais.
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    mascaras_setor = {}
    for setor in setores:
        obter = functools.partial(universe.universo_elegivel_por_setor, setor_macro=setor)
        universos_setor = universe.construir_universos(painel, periodos, obter)
        mascaras_setor[setor] = portfolio.construir_mascara_universo(
            dados, universos_setor, mascara_excluir=mascara_descontinuidade
        )

    # --- gráfico 1: tamanho de cada universo setorial (pequenos múltiplos 5x2) ---
    fig, eixos = plt.subplots(5, 2, figsize=(11, 13), sharex=True)
    for ax, setor in zip(eixos.flat, setores):
        tamanhos = mascaras_setor[setor].sum(axis=1)
        ax.plot(x, tamanhos, color=cores_setor[setor], linewidth=1.6)
        ax.set_title(setor, fontsize=9)
        ax.text(0.02, 0.92, f"min={int(tamanhos.min())}  max={int(tamanhos.max())}",
                 transform=ax.transAxes, fontsize=7, va="top", color="grey")
    for ax in eixos[-1, :]:
        ax.set_xticks(list(x)[::8])
        ax.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
    fig.suptitle("Tamanho do universo elegível por setor, ao longo do tempo", y=1.0)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "01_tamanho_universo_por_setor.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 2. Auditoria trimestral por setor (simulação ilustrativa única, seção 4.1)
    # ------------------------------------------------------------------
    auditorias = []
    for setor in setores:
        resultado = portfolio.simular_carteira(
            dados, mascaras_setor[setor], selection.selecionar_aleatorio,
            n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"],
            guardar_holdings=True, preco_marcacao=preco_marcacao,
        )
        tabela = resultado.historico.copy()
        tabela["indice_quota"] = metrics.indice_quota(tabela)
        tabela = tabela.rename(columns={
            "valor_antes_aporte": "valor_inicio_trimestre",
            "aporte_periodo": "aporte_trimestre",
            "dividendos_periodo": "dividendos_reinvestidos",
            "valor_carteira": "valor_fim_trimestre",
        })
        tabela["setor"] = setor
        tabela["periodo"] = tabela.index
        auditorias.append(tabela[[
            "setor", "periodo", "valor_inicio_trimestre", "aporte_trimestre",
            "dividendos_reinvestidos", "valor_fim_trimestre", "aporte_acumulado",
            "indice_quota", "n_ativos_carteira",
        ]])
    auditoria_longa = pd.concat(auditorias, ignore_index=True)
    auditoria_longa.to_csv(RESULTS_DIR / "auditoria_trimestral_por_setor.csv", index=False)

    # ------------------------------------------------------------------
    # 3. Monte Carlo dos 10 setores (500 simulações cada, seção 6)
    # ------------------------------------------------------------------
    print(f"Rodando {cfg['n_sims']} simulações Monte Carlo para {len(setores)} setores...")
    distribuicoes_quota, distribuicoes_valor = {}, {}
    for setor in setores:
        mc = monte_carlo.rodar_monte_carlo(
            dados, mascaras_setor[setor], selection.selecionar_aleatorio,
            n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
            motor_kwargs={"preco_marcacao": preco_marcacao},
        )
        quotas_mc = metrics.indice_quota_monte_carlo(mc)
        distribuicoes_quota[setor] = metrics.agregar_distribuicao_larga(quotas_mc)
        distribuicoes_valor[setor] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    print("  concluído.")

    # ------------------------------------------------------------------
    # 4. Benchmarks (uma vez só, reaproveitados por todos os setores)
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

    # --- equity_curve_por_setor.parquet/csv (formato longo) ---
    linhas_equity = []
    for setor in setores:
        dq, dv = distribuicoes_quota[setor], distribuicoes_valor[setor]
        bloco = pd.DataFrame({
            "periodo": periodos,
            "setor": setor,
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
    equity_longa.to_parquet(RESULTS_DIR / "equity_curve_por_setor.parquet")
    equity_longa.to_csv(RESULTS_DIR / "equity_curve_por_setor.csv", index=False)

    # --- gráfico 2: comparação entre setores, sobreposta ---
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for setor in setores:
        dq = distribuicoes_quota[setor]
        ax.plot(x, dq["mediana"], label=setor, color=cores_setor[setor], linewidth=1.8)
    ax.plot(x, quota_cdi.values, label="CDI", color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    if quota_ibov is not None:
        ax.plot(x, quota_ibov.values, label="Ibovespa", color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    ax.set_yscale("log")
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel("Índice de rentabilidade acumulada (base = 1,0 em 2010Q1, escala log)")
    ax.set_title(f"Estudo B — mediana por setor (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre)")
    ax.legend(loc="upper left", ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "02_comparacao_setores.png", dpi=150)
    plt.close(fig)

    # --- gráfico 3: pequenos múltiplos (1 subplot por setor, com faixa p10-p90) ---
    fig, eixos = plt.subplots(5, 2, figsize=(11, 14), sharex=True)
    for ax, setor in zip(eixos.flat, setores):
        dq = distribuicoes_quota[setor]
        ax.fill_between(x, dq["p10"], dq["p90"], alpha=0.15, color=cores_setor[setor])
        ax.plot(x, dq["mediana"], color=cores_setor[setor], linewidth=1.8)
        ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=1.0)
        if quota_ibov is not None:
            ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=1.0)
        ax.set_yscale("log")
        ax.set_title(f"{setor} ({dq['mediana'].iloc[-1] - 1:+.0%})", fontsize=9)
    for ax in eixos[-1, :]:
        ax.set_xticks(list(x)[::8])
        ax.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
    fig.suptitle("Rentabilidade por setor -- mediana + faixa p10-p90 (500 sims cada)", y=1.0)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "03_pequenos_multiplos_por_setor.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 5. Blocos de 1 ano: taxa de vitória por setor (seção 8)
    # ------------------------------------------------------------------
    vitorias_rows = []
    for setor in setores:
        bloco_setor = metrics.retornos_por_bloco(distribuicoes_quota[setor]["mediana"], 4)
        bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4)
        tabela = pd.DataFrame({
            "setor_ret": bloco_setor.set_index("fim")["retorno_anualizado"],
            "cdi_ret": bloco_cdi.set_index("fim")["retorno_anualizado"],
        })
        vs_cdi = int((tabela["setor_ret"] > tabela["cdi_ret"]).sum())
        linha = {"setor": setor, "vs_cdi": vs_cdi, "n_blocos": int(len(tabela))}
        if quota_ibov is not None:
            bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4)
            tabela["ibov_ret"] = bloco_ibov.set_index("fim")["retorno_anualizado"]
            linha["vs_ibovespa"] = int((tabela["setor_ret"] > tabela["ibov_ret"]).sum())
        vitorias_rows.append(linha)
    tabela_vitorias = pd.DataFrame(vitorias_rows).set_index("setor")

    ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
        kind="bar", figsize=(11, 4.5),
        title="Blocos de 1 ano vencidos pela mediana do setor, de 16 blocos possíveis (não sobrepostos)",
    )
    ax.axhline(8, color="grey", linewidth=0.8, linestyle=":")
    ax.set_ylabel("nº de blocos de 1 ano vencidos")
    plt.tight_layout()
    ax.figure.savefig(GRAFICOS_DIR / "04_taxa_vitoria_blocos_1_ano.png", dpi=150)
    plt.close(ax.figure)

    # ------------------------------------------------------------------
    # 6. Métricas-resumo por setor (formato longo, seção 9) -- resumo_setores
    # ------------------------------------------------------------------
    n_trimestres = len(periodos)
    linhas_resumo = []
    for setor in setores:
        dq = distribuicoes_quota[setor]
        ret_periodo = dq["mediana"].pct_change()
        cagr_setor = metrics.cagr(dq["mediana"].iloc[0], dq["mediana"].iloc[-1], n_trimestres)
        dd_setor = metrics.max_drawdown(dq["mediana"])
        linhas_resumo.append({
            "setor": setor,
            "CAGR (índice de quota)": cagr_setor,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
            "Drawdown máximo": dd_setor,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_setor, dd_setor),
        })
    linhas_resumo.append({
        "setor": "CDI",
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
            "setor": "Ibovespa",
            "CAGR (índice de quota)": cagr_ibov,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ibov_ret),
            "Drawdown máximo": dd_ibov,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ibov_ret, cdi_ret),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ibov_ret, cdi_ret),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_ibov, dd_ibov),
        })
    resumo_setores = pd.DataFrame(linhas_resumo).set_index("setor")
    resumo_setores.to_parquet(RESULTS_DIR / "resumo_setores.parquet")
    resumo_setores.to_csv(RESULTS_DIR / "resumo_setores.csv")

    # ------------------------------------------------------------------
    # 7. config_usado.json -- via ConfigBacktest, + proveniência + vitórias
    # ------------------------------------------------------------------
    manifest_parquet = manifest.get("files", {}).get("painel_fundamentalista_wide.parquet", {})
    cfg_obj = config.ConfigBacktest.carregar_yaml(
        caminho_yaml,
        extra={
            **(cfg.get("extra") or {}),
            "snapshot_painel_sha256": manifest_parquet.get("sha256"),
            "snapshot_painel_source_commit": manifest.get("source_commit"),
            "snapshot_painel_copied_at_utc": manifest.get("copied_at_utc"),
            "vitorias_blocos_1_ano_por_setor": tabela_vitorias.reset_index().to_dict(orient="records"),
            "universo_por_setor_min_max_distintos": {
                setor: {
                    "min": int(mascaras_setor[setor].sum(axis=1).min()),
                    "max": int(mascaras_setor[setor].sum(axis=1).max()),
                    "distintos_no_periodo_todo": int(mascaras_setor[setor].any(axis=0).sum()),
                }
                for setor in setores
            },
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
