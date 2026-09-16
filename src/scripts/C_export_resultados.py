"""Exporta os resultados duráveis do Estudo C para `results/C_crescimento_vs_dividendos/`.

Ver DECISOES.md, decisão nº33, para o racional geral da separação cases/
(definição/fonte do estudo) vs. results/ (saída gerada, versionada,
read-only), decisão nº35 para o formato "longo" (aqui, com coluna
`bucket` em vez de `setor`) e decisão nº37 para o racional completo do
Estudo C -- corte pela mediana (não valor fixo), tratamento de
`DIVIDEND_YIELD` ausente como não classificável (não como `Crescimento`
por omissão), e `periodo_inicio` em `2011Q4`.

Este script não duplica nenhuma lógica de cálculo: reexecuta exatamente os
mesmos passos e as mesmas chamadas de `src/engine/` que
`cases/C_crescimento_vs_dividendos/C_backtests.ipynb` usa nas seções 3,
3.1, 5, 6, 7 e 8 -- só troca `plt.show()`/saída de célula por
`fig.savefig(...)` e DataFrame solto por `to_parquet`/`to_csv`, e junta os
2 buckets em tabelas "longas" (uma linha por combinação período×bucket, ou
bucket×métrica). Rodar este script não substitui o notebook como
documento metodológico; produz a exportação read-only dele.

Uso: python src/scripts/C_export_resultados.py
Saída, em results/C_crescimento_vs_dividendos/:
  - config_usado.json                   (ConfigBacktest.salvar(), + hash/
                                           commit do snapshot do painel +
                                           contagem de vitórias por bucket
                                           + cobertura de DIVIDEND_YIELD)
  - resumo_buckets.parquet/csv          (CAGR/Vol/Drawdown/Sharpe/Sortino/
                                           Calmar por bucket, formato
                                           longo, + linhas CDI/Ibovespa)
  - equity_curve_por_bucket.parquet/csv (índice de quota e valor em R$,
                                           mediana + p10 + p90 das 500
                                           simulações, por período×bucket,
                                           formato longo)
  - auditoria_trimestral_por_bucket.csv (uma simulação ilustrativa por
                                           bucket, formato longo)
  - graficos/*.png                      (3 figuras: cobertura de
                                           DIVIDEND_YIELD/composição do
                                           universo, comparação
                                           sobreposta com faixa p10-p90,
                                           taxa de vitória por bloco de
                                           1 ano)
"""
from __future__ import annotations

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

CASE_DIR = REPO_ROOT / "cases" / "C_crescimento_vs_dividendos"
RESULTS_DIR = REPO_ROOT / "results" / "C_crescimento_vs_dividendos"
GRAFICOS_DIR = RESULTS_DIR / "graficos"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAFICOS_DIR.mkdir(parents=True, exist_ok=True)

    caminho_yaml = CASE_DIR / "config.yaml"
    with open(caminho_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    buckets = cfg["buckets"]
    cores_bucket = dict(zip(buckets, viz.PALETA_CATEGORICA_LARGA))

    manifest = json.loads((REPO_ROOT / "data" / "snapshot_painel" / "manifest.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # 1. Setup -- painel + 2 máscaras de universo por bucket (seção 3)
    # ------------------------------------------------------------------
    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)
    x = range(len(periodos))

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    mascaras_bucket = {}
    for bucket in buckets:
        def obter(painel, periodo, bucket=bucket):
            return universe.universo_elegivel_por_bucket(painel, periodo, bucket)
        universos = universe.construir_universos(painel, periodos, obter)
        mascaras_bucket[bucket] = portfolio.construir_mascara_universo(
            dados, universos, mascara_excluir=mascara_descontinuidade
        )

    # ------------------------------------------------------------------
    # 2. Cobertura de DIVIDEND_YIELD (seção 3.1) -- gráfico 1
    # ------------------------------------------------------------------
    cobertura_rows = []
    for periodo in periodos:
        universo_a = universe.universo_elegivel(painel, periodo)
        classe = universe.classificar_crescimento_dividendos(universo_a)
        cobertura_rows.append({
            "periodo": periodo,
            "elegivel_em_A": len(universo_a),
            "Crescimento": int((classe == "Crescimento").sum()),
            "Dividendos": int((classe == "Dividendos").sum()),
            "Nao_classificavel": int(classe.isna().sum()),
        })
    cobertura = pd.DataFrame(cobertura_rows).set_index("periodo")
    cobertura["cobertura_dy_pct"] = 1 - cobertura["Nao_classificavel"] / cobertura["elegivel_em_A"]

    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.stackplot(
        x,
        cobertura["Crescimento"], cobertura["Dividendos"], cobertura["Nao_classificavel"],
        colors=[cores_bucket["Crescimento"], cores_bucket["Dividendos"], "#c9cdd6"],
        labels=["Crescimento", "Dividendos", "Não classificável (DIVIDEND_YIELD ausente)"],
        alpha=0.85,
    )
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel("nº de empresas do universo elegível de A")
    ax.set_title("Composição do universo elegível de A: Crescimento vs. Dividendos vs. não classificável")
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "01_cobertura_dividend_yield.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 3. Auditoria trimestral por bucket (simulação ilustrativa única)
    # ------------------------------------------------------------------
    auditorias = []
    for bucket in buckets:
        resultado = portfolio.simular_carteira(
            dados, mascaras_bucket[bucket], selection.selecionar_aleatorio,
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
        tabela["bucket"] = bucket
        tabela["periodo"] = tabela.index
        auditorias.append(tabela[[
            "bucket", "periodo", "valor_inicio_trimestre", "aporte_trimestre",
            "dividendos_reinvestidos", "valor_fim_trimestre", "aporte_acumulado",
            "indice_quota", "n_ativos_carteira",
        ]])
    auditoria_longa = pd.concat(auditorias, ignore_index=True)
    auditoria_longa.to_csv(RESULTS_DIR / "auditoria_trimestral_por_bucket.csv", index=False)

    # ------------------------------------------------------------------
    # 4. Monte Carlo dos 2 buckets (500 simulações cada, seção 5)
    # ------------------------------------------------------------------
    print(f"Rodando {cfg['n_sims']} simulações Monte Carlo para {len(buckets)} buckets...")
    distribuicoes_quota, distribuicoes_valor = {}, {}
    for bucket in buckets:
        mc = monte_carlo.rodar_monte_carlo(
            dados, mascaras_bucket[bucket], selection.selecionar_aleatorio,
            n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
            motor_kwargs={"preco_marcacao": preco_marcacao},
        )
        quotas_mc = metrics.indice_quota_monte_carlo(mc)
        distribuicoes_quota[bucket] = metrics.agregar_distribuicao_larga(quotas_mc)
        distribuicoes_valor[bucket] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    print("  concluído.")

    # ------------------------------------------------------------------
    # 5. Benchmarks (uma vez só, reaproveitados pelos 2 buckets)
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

    # --- equity_curve_por_bucket.parquet/csv (formato longo) ---
    linhas_equity = []
    for bucket in buckets:
        dq, dv = distribuicoes_quota[bucket], distribuicoes_valor[bucket]
        bloco = pd.DataFrame({
            "periodo": periodos,
            "bucket": bucket,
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
    equity_longa.to_parquet(RESULTS_DIR / "equity_curve_por_bucket.parquet")
    equity_longa.to_csv(RESULTS_DIR / "equity_curve_por_bucket.csv", index=False)

    # --- gráfico 2: Crescimento vs. Dividendos, sobreposto com faixa p10-p90 ---
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for bucket in buckets:
        dq = distribuicoes_quota[bucket]
        ax.fill_between(x, dq["p10"], dq["p90"], alpha=0.15, color=cores_bucket[bucket])
        ax.plot(x, dq["mediana"], label=f"{bucket} (mediana + faixa p10-p90)", color=cores_bucket[bucket], linewidth=2.0)
    ax.plot(x, quota_cdi.values, label="CDI", color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    if quota_ibov is not None:
        ax.plot(x, quota_ibov.values, label="Ibovespa", color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    ax.set_yscale("log")
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel(f"Índice de rentabilidade acumulada (base = 1,0 em {periodos[0]}, escala log)")
    ax.set_title(f"Estudo C — Crescimento vs. Dividendos (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre)")
    x_fim = list(x)[-1]
    rotulos = [
        {"x": x_fim, "y": distribuicoes_quota[b]["mediana"].iloc[-1], "cor": cores_bucket[b], "texto": f"{distribuicoes_quota[b]['mediana'].iloc[-1] - 1:+.0%}"}
        for b in buckets
    ]
    rotulos.append({"x": x_fim, "y": quota_cdi.iloc[-1], "cor": viz.COR_CDI, "texto": f"{quota_cdi.iloc[-1] - 1:+.0%}"})
    if quota_ibov is not None:
        rotulos.append({"x": x_fim, "y": quota_ibov.iloc[-1], "cor": viz.COR_IBOVESPA, "texto": f"{quota_ibov.iloc[-1] - 1:+.0%}"})
    viz.rotular_extremidades(ax, rotulos)
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "02_comparacao_buckets.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 6. Blocos de 1 ano: taxa de vitória por bucket (seção 7)
    # ------------------------------------------------------------------
    vitorias_rows = []
    for bucket in buckets:
        bloco_bucket = metrics.retornos_por_bloco(distribuicoes_quota[bucket]["mediana"], 4)
        bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4)
        tabela = pd.DataFrame({
            "bucket_ret": bloco_bucket.set_index("fim")["retorno_anualizado"],
            "cdi_ret": bloco_cdi.set_index("fim")["retorno_anualizado"],
        })
        vs_cdi = int((tabela["bucket_ret"] > tabela["cdi_ret"]).sum())
        linha = {"bucket": bucket, "vs_cdi": vs_cdi, "n_blocos": int(len(tabela))}
        if quota_ibov is not None:
            bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4)
            tabela["ibov_ret"] = bloco_ibov.set_index("fim")["retorno_anualizado"]
            linha["vs_ibovespa"] = int((tabela["bucket_ret"] > tabela["ibov_ret"]).sum())
        vitorias_rows.append(linha)
    tabela_vitorias = pd.DataFrame(vitorias_rows).set_index("bucket")

    n_blocos_ref = int(tabela_vitorias["n_blocos"].iloc[0])
    ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
        kind="bar", figsize=(8, 4.5), color=[viz.COR_CDI, viz.COR_IBOVESPA][:tabela_vitorias.shape[1] - 1],
        title=f"Blocos de 1 ano vencidos pela mediana do bucket, de {n_blocos_ref} possíveis (não sobrepostos)",
    )
    ax.axhline(n_blocos_ref / 2, color="grey", linewidth=0.8, linestyle=":")
    ax.set_ylabel("nº de blocos de 1 ano vencidos")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
    plt.tight_layout()
    ax.figure.savefig(GRAFICOS_DIR / "03_taxa_vitoria_blocos_1_ano.png", dpi=150)
    plt.close(ax.figure)

    # ------------------------------------------------------------------
    # 7. Métricas-resumo por bucket (formato longo, seção 8) -- resumo_buckets
    # ------------------------------------------------------------------
    n_trimestres = len(periodos)
    linhas_resumo = []
    for bucket in buckets:
        dq = distribuicoes_quota[bucket]
        ret_periodo = dq["mediana"].pct_change()
        cagr_bucket = metrics.cagr(dq["mediana"].iloc[0], dq["mediana"].iloc[-1], n_trimestres)
        dd_bucket = metrics.max_drawdown(dq["mediana"])
        linhas_resumo.append({
            "bucket": bucket,
            "CAGR (índice de quota)": cagr_bucket,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
            "Drawdown máximo": dd_bucket,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_bucket, dd_bucket),
        })
    linhas_resumo.append({
        "bucket": "CDI",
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
            "bucket": "Ibovespa",
            "CAGR (índice de quota)": cagr_ibov,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ibov_ret),
            "Drawdown máximo": dd_ibov,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ibov_ret, cdi_ret),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ibov_ret, cdi_ret),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_ibov, dd_ibov),
        })
    resumo_buckets = pd.DataFrame(linhas_resumo).set_index("bucket")
    resumo_buckets.to_parquet(RESULTS_DIR / "resumo_buckets.parquet")
    resumo_buckets.to_csv(RESULTS_DIR / "resumo_buckets.csv")

    # ------------------------------------------------------------------
    # 8. config_usado.json -- via ConfigBacktest, + proveniência + vitórias + cobertura
    # ------------------------------------------------------------------
    manifest_parquet = manifest.get("files", {}).get("painel_fundamentalista_wide.parquet", {})
    cfg_obj = config.ConfigBacktest.carregar_yaml(
        caminho_yaml,
        extra={
            **(cfg.get("extra") or {}),
            "snapshot_painel_sha256": manifest_parquet.get("sha256"),
            "snapshot_painel_source_commit": manifest.get("source_commit"),
            "snapshot_painel_copied_at_utc": manifest.get("copied_at_utc"),
            "vitorias_blocos_1_ano_por_bucket": tabela_vitorias.reset_index().to_dict(orient="records"),
            "universo_por_bucket_min_max_distintos": {
                bucket: {
                    "min": int(mascaras_bucket[bucket].sum(axis=1).min()),
                    "max": int(mascaras_bucket[bucket].sum(axis=1).max()),
                    "distintos_no_periodo_todo": int(mascaras_bucket[bucket].any(axis=0).sum()),
                }
                for bucket in buckets
            },
            "cobertura_dividend_yield_media_por_ano": {
                ano: round(float(grupo), 4)
                for ano, grupo in cobertura.assign(ano=[p[:4] for p in cobertura.index]).groupby("ano")["cobertura_dy_pct"].mean().items()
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
