"""Exporta os resultados duráveis do Estudo D para `results/D_aleatorio_timing_valuation/`.

Ver DECISOES.md, decisão nº33, para o racional completo da separação
cases/ (definição/fonte do estudo) vs. results/ (saída gerada,
versionada). Este script não duplica nenhuma lógica de cálculo: reexecuta
exatamente os mesmos passos de `cases/D_aleatorio_timing_valuation/D_backtests.ipynb`
-- só troca `plt.show()` por `fig.savefig(...)` e DataFrame solto por
`to_parquet`/`to_csv`.

Uso: python src/scripts/D_export_resultados.py
Saída, em results/D_aleatorio_timing_valuation/:
  - config_usado.json      (ConfigBacktest.salvar(), + hash/commit do
                              snapshot, classificação barato/caro, cobertura
                              de P_L por ano, vitórias por bloco de 1 ano)
  - resumo_D.parquet/csv   (CAGR/Vol/Drawdown/Sharpe/Sortino/Calmar -- D,
                              A na mesma janela, CDI, Ibovespa)
  - equity_curve.parquet/csv (índice de quota e valor em R$, D e A --
                              mediana + p10 + p90 -- lado a lado com CDI e
                              Ibovespa)
  - classificacao_trimestral.csv (earnings yield, CDI anualizado, spread,
                              limiar, classificação barato/caro -- 1 linha
                              por trimestre da série de spread inteira)
  - auditoria_trimestral.csv (simulação ilustrativa de D, 48 linhas, com
                              juros_caixa_periodo)
  - graficos/*.png          (4 figuras: spread/classificação, comparação
                              D vs A, taxa de vitória, fração investida)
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

from engine import benchmarks, config, data_io, metrics, monte_carlo, portfolio, selection, timing, universe, valuation, viz  # noqa: E402

CASE_DIR = REPO_ROOT / "cases" / "D_aleatorio_timing_valuation"
RESULTS_DIR = REPO_ROOT / "results" / "D_aleatorio_timing_valuation"
GRAFICOS_DIR = RESULTS_DIR / "graficos"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAFICOS_DIR.mkdir(parents=True, exist_ok=True)

    caminho_yaml = CASE_DIR / "config.yaml"
    with open(caminho_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    manifest = json.loads((REPO_ROOT / "data" / "snapshot_painel" / "manifest.json").read_text(encoding="utf-8"))

    cor_D = viz.cor_estudo("D")
    cor_A = viz.cor_estudo("A")

    # ------------------------------------------------------------------
    # 1. Série de spread e classificação (seção 3 do notebook)
    # ------------------------------------------------------------------
    painel = data_io.load_painel()
    periodos_spread = sorted(
        p for p in painel["periodo"].unique() if cfg["periodo_inicio_serie_spread"] <= p <= cfg["periodo_fim"]
    )
    serie_spread = timing.construir_serie_spread(painel, periodos_spread, universe.universo_elegivel)
    classificacao = timing.classificar_mercado_barato(serie_spread["spread"])

    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    classificacao_estudo = classificacao.loc[periodos]

    limiar = serie_spread["spread"].shift(1).expanding().median()
    classificacao_export = serie_spread.copy()
    classificacao_export["limiar_expansivel_anterior"] = limiar
    classificacao_export["classificacao"] = classificacao.map({True: "barato", False: "caro"}).fillna("nao_classificavel")
    classificacao_export.to_csv(RESULTS_DIR / "classificacao_trimestral.csv")

    n_barato = int((classificacao_estudo == True).sum())
    n_caro = int((classificacao_estudo == False).sum())
    n_nao_classificavel = int(classificacao_estudo.isna().sum())

    # --- gráfico 1: earnings yield vs CDI + spread/classificação ---
    x_spread = range(len(periodos_spread))
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    ax1.plot(x_spread, serie_spread["earnings_yield"].values, color=cor_D, linewidth=1.8, label="Earnings yield mediano (1/P_L)")
    ax1.plot(x_spread, serie_spread["cdi_anualizado"].values, color=viz.COR_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK, linestyle=viz.ESTILO_LINHA_CDI, label="CDI anualizado")
    ax1.set_ylabel("taxa anualizada")
    ax1.set_title("Earnings yield do universo elegível vs. CDI -- a base do sinal de timing de D")
    ax1.legend(loc="upper right", fontsize=8)

    ax2.plot(x_spread, serie_spread["spread"].values, color="#5b6270", linewidth=1.2, label="spread (earnings yield − CDI)")
    ax2.plot(x_spread, limiar.values, color="#5b6270", linewidth=1.0, linestyle=":", label="limiar (mediana expansível anterior)")
    barato_bool = (classificacao == True).reindex(periodos_spread).fillna(False).values
    ax2.fill_between(x_spread, ax2.get_ylim()[0], ax2.get_ylim()[1], where=barato_bool, color=cor_D, alpha=0.12, step="mid", label='classificado "barato"')
    ax2.axhline(0, color="#c9cdd6", linewidth=0.8)
    ax2.set_ylabel("spread")
    ax2.legend(loc="lower left", fontsize=8)
    ax2.set_xticks(list(x_spread)[::4])
    ax2.set_xticklabels([periodos_spread[i] for i in x_spread][::4], rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "01_spread_classificacao.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 2. Monte Carlo: D vs. A na mesma janela (seção 5/6 do notebook)
    # ------------------------------------------------------------------
    dados = portfolio.construir_dados_vetorizados(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    universos_A = universe.construir_universos(painel, periodos, universe.universo_elegivel)
    mascara_A = portfolio.construir_mascara_universo(
        dados, universos_A, mascara_excluir=mascara_descontinuidade
    )

    universo_vazio_modelo = universe.universo_elegivel(painel, periodos[0]).iloc[0:0]

    def obter_universo_D(painel, periodo):
        barato = classificacao_estudo.get(periodo)
        return universe.universo_elegivel(painel, periodo) if barato is True else universo_vazio_modelo

    universos_D = universe.construir_universos(painel, periodos, obter_universo_D)
    mascara_D = portfolio.construir_mascara_universo(
        dados, universos_D, mascara_excluir=mascara_descontinuidade
    )

    cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
    cdi_ret_array = cdi_ret.to_numpy()

    print(f"Rodando 2 x {cfg['n_sims']} simulações Monte Carlo (N={cfg['n']}, M={cfg['m']})...")
    mc_A = monte_carlo.rodar_monte_carlo(
        dados, mascara_A, selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
        motor_kwargs={"preco_marcacao": preco_marcacao},
    )
    mc_D = monte_carlo.rodar_monte_carlo(
        dados, mascara_D, selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
        remunerar_caixa_cdi=cdi_ret_array, motor_kwargs={"preco_marcacao": preco_marcacao},
    )

    distribuicoes_quota = {
        "A (mesma janela)": metrics.agregar_distribuicao_larga(metrics.indice_quota_monte_carlo(mc_A)),
        "D (timing)": metrics.agregar_distribuicao_larga(metrics.indice_quota_monte_carlo(mc_D)),
    }
    distribuicoes_valor = {
        "A (mesma janela)": monte_carlo.agregar_distribuicao(mc_A, coluna="valor_carteira"),
        "D (timing)": monte_carlo.agregar_distribuicao(mc_D, coluna="valor_carteira"),
    }

    ilustrativa_D = portfolio.simular_carteira(
        dados, mascara_D, selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=True,
        remunerar_caixa_cdi=cdi_ret_array, preco_marcacao=preco_marcacao,
    )
    tabela_evolucao = ilustrativa_D.historico.copy()
    tabela_evolucao["indice_quota"] = metrics.indice_quota(tabela_evolucao)
    tabela_evolucao["classificacao"] = classificacao_estudo.reindex(tabela_evolucao.index).map({True: "barato", False: "caro"}).fillna("nao_classificavel")
    tabela_evolucao = tabela_evolucao.rename(columns={
        "valor_antes_aporte": "valor_inicio_trimestre",
        "aporte_periodo": "aporte_trimestre",
        "dividendos_periodo": "dividendos_reinvestidos",
        "valor_carteira": "valor_fim_trimestre",
    })
    colunas_auditoria = [
        "classificacao", "valor_inicio_trimestre", "aporte_trimestre", "dividendos_reinvestidos",
        "caixa_ocioso_fim_periodo", "juros_caixa_periodo", "valor_fim_trimestre", "aporte_acumulado",
        "indice_quota", "n_ativos_carteira",
    ]
    tabela_evolucao[colunas_auditoria].to_csv(RESULTS_DIR / "auditoria_trimestral.csv", index=True)
    juros_total = float(tabela_evolucao["juros_caixa_periodo"].sum())

    cdi_ret_full = cdi_ret
    quota_cdi = (1 + cdi_ret_full).cumprod()
    try:
        ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
        quota_ibov = (1 + ibov_ret).cumprod()
    except FileNotFoundError as e:
        print(e)
        ibov_ret, quota_ibov = None, None

    valor_cdi = metrics.valor_com_aportes(cdi_ret_full, cfg["m"], periodos)
    valor_ibov = metrics.valor_com_aportes(ibov_ret, cfg["m"], periodos) if quota_ibov is not None else None

    equity_curve = pd.DataFrame({"periodo": periodos}).set_index("periodo")
    for nome, chave in [("A (mesma janela)", "a"), ("D (timing)", "d")]:
        equity_curve[f"quota_{chave}_mediana"] = distribuicoes_quota[nome]["mediana"].values
        equity_curve[f"quota_{chave}_p10"] = distribuicoes_quota[nome]["p10"].values
        equity_curve[f"quota_{chave}_p90"] = distribuicoes_quota[nome]["p90"].values
        equity_curve[f"valor_{chave}_mediana"] = distribuicoes_valor[nome]["mediana"].values
        equity_curve[f"valor_{chave}_p10"] = distribuicoes_valor[nome]["p10"].values
        equity_curve[f"valor_{chave}_p90"] = distribuicoes_valor[nome]["p90"].values
    equity_curve["quota_cdi"] = quota_cdi.values
    equity_curve["valor_cdi"] = valor_cdi.values
    if quota_ibov is not None:
        equity_curve["quota_ibovespa"] = quota_ibov.values
        equity_curve["valor_ibovespa"] = valor_ibov.values
    equity_curve.to_parquet(RESULTS_DIR / "equity_curve.parquet")
    equity_curve.to_csv(RESULTS_DIR / "equity_curve.csv")

    # --- gráfico 2: comparação D vs A ---
    CORES_SERIE = {"A (mesma janela)": cor_A, "D (timing)": cor_D}
    x = range(len(periodos))
    fig, ax = plt.subplots(figsize=(11, 6.5))
    for nome in ["A (mesma janela)", "D (timing)"]:
        dist = distribuicoes_quota[nome]
        ax.fill_between(x, dist["p10"], dist["p90"], alpha=0.15, color=CORES_SERIE[nome])
        ax.plot(x, dist["mediana"], color=CORES_SERIE[nome], linewidth=2.0, label=f"{nome} (mediana + faixa p10-p90)")
    ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="CDI")
    if quota_ibov is not None:
        ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK, label="Ibovespa")
    ax.set_yscale("log")
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel(f"Índice de rentabilidade acumulada (base = 1,0 em {periodos[0]}, escala log)")
    ax.set_title(f"Estudo D — timing de valuation vs. A na mesma janela (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre, 500 sims cada)")
    x_fim = list(x)[-1]
    entradas = [
        {"x": x_fim, "y": distribuicoes_quota[n]["mediana"].iloc[-1], "cor": CORES_SERIE[n], "texto": f"{distribuicoes_quota[n]['mediana'].iloc[-1] - 1:+.0%}"}
        for n in ["A (mesma janela)", "D (timing)"]
    ]
    entradas.append({"x": x_fim, "y": quota_cdi.iloc[-1], "cor": viz.COR_CDI, "texto": f"{quota_cdi.iloc[-1] - 1:+.0%}"})
    if quota_ibov is not None:
        entradas.append({"x": x_fim, "y": quota_ibov.iloc[-1], "cor": viz.COR_IBOVESPA, "texto": f"{quota_ibov.iloc[-1] - 1:+.0%}"})
    viz.rotular_extremidades(ax, entradas)
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "02_comparacao_d_vs_a.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 3. Blocos de 1 ano: taxa de vitória (seção 7 do notebook)
    # ------------------------------------------------------------------
    vitorias = []
    for nome in ["A (mesma janela)", "D (timing)"]:
        bloco_serie = metrics.retornos_por_bloco(distribuicoes_quota[nome]["mediana"], 4).set_index("fim")["retorno_anualizado"]
        bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4).set_index("fim")["retorno_anualizado"]
        comp_cdi = pd.concat([bloco_serie, bloco_cdi], axis=1, keys=["serie", "cdi"]).dropna()
        linha = {"serie": nome, "vs_cdi": int((comp_cdi["serie"] > comp_cdi["cdi"]).sum()), "n_blocos": int(len(comp_cdi))}
        if quota_ibov is not None:
            bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4).set_index("fim")["retorno_anualizado"]
            comp_ibov = pd.concat([bloco_serie, bloco_ibov], axis=1, keys=["serie", "ibov"]).dropna()
            linha["vs_ibovespa"] = int((comp_ibov["serie"] > comp_ibov["ibov"]).sum())
        vitorias.append(linha)
    tabela_vitorias = pd.DataFrame(vitorias).set_index("serie")

    n_blocos_ref = int(tabela_vitorias["n_blocos"].iloc[0])
    ax = tabela_vitorias[[c for c in ["vs_cdi", "vs_ibovespa"] if c in tabela_vitorias.columns]].plot(
        kind="bar", figsize=(8, 4.5), color=[viz.COR_CDI, viz.COR_IBOVESPA][: tabela_vitorias.shape[1] - 1],
        title=f"Blocos de 1 ano (de {n_blocos_ref}) em que a mediana bateu cada benchmark",
    )
    ax.set_ylabel("nº de blocos de 1 ano vencidos")
    ax.axhline(n_blocos_ref / 2, color="grey", linewidth=0.8, linestyle=":")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
    for container in ax.containers:
        ax.bar_label(container, fontsize=8, padding=2)
    plt.tight_layout()
    ax.figure.savefig(GRAFICOS_DIR / "03_taxa_vitoria_blocos_1_ano.png", dpi=150)
    plt.close(ax.figure)

    # ------------------------------------------------------------------
    # 4. Fração do tempo investido vs. caixa (seção 8 do notebook)
    # ------------------------------------------------------------------
    fracao_investido = (classificacao_estudo == True).expanding().mean()
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(x, fracao_investido.values, color=cor_D, linewidth=2.0)
    ax.axhline(0.5, color="grey", linewidth=0.8, linestyle=":")
    ax.set_ylim(0, 1)
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel('fração acumulada de trimestres "barato" (investido)')
    ax.set_title("Estudo D — fração do tempo investido em ações (acumulada) vs. em caixa")
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "04_fracao_investido.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 5. Métricas-resumo (seção 9 do notebook)
    # ------------------------------------------------------------------
    n_trimestres = len(periodos)
    linhas = {}
    for nome in ["A (mesma janela)", "D (timing)"]:
        quota_mediana = distribuicoes_quota[nome]["mediana"]
        ret_periodo = quota_mediana.pct_change()
        dd = metrics.max_drawdown(quota_mediana)
        cagr_serie = metrics.cagr(quota_mediana.iloc[0], quota_mediana.iloc[-1], n_trimestres)
        linhas[nome] = {
            "CAGR (índice de quota)": cagr_serie,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
            "Drawdown máximo": dd,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret_full),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret_full),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_serie, dd),
        }
    linhas["CDI"] = {
        "CAGR (índice de quota)": metrics.cagr(1.0, quota_cdi.iloc[-1], n_trimestres),
        "Volatilidade anualizada": metrics.volatilidade_anualizada(cdi_ret_full),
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
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ibov_ret, cdi_ret_full),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ibov_ret, cdi_ret_full),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_ibov, dd_ibov),
        }
    resumo_D = pd.DataFrame(linhas).T
    resumo_D.to_parquet(RESULTS_DIR / "resumo_D.parquet")
    resumo_D.to_csv(RESULTS_DIR / "resumo_D.csv")

    # ------------------------------------------------------------------
    # 6. Cobertura de P_L por ano (para config_usado.json)
    # ------------------------------------------------------------------
    cobertura_pl_ano = {}
    for periodo in periodos_spread:
        uni = universe.universo_elegivel(painel, periodo)
        pl_validos = uni["P_L"][(uni["P_L"].notna()) & (uni["P_L"] > 0)] if "P_L" in uni.columns else pd.Series(dtype=float)
        ano = periodo[:4]
        cobertura_pl_ano.setdefault(ano, []).append(len(pl_validos) / len(uni) if len(uni) else np.nan)
    cobertura_pl_media_por_ano = {ano: float(np.nanmean(v)) for ano, v in cobertura_pl_ano.items()}

    # ------------------------------------------------------------------
    # 7. config_usado.json
    # ------------------------------------------------------------------
    manifest_parquet = manifest.get("files", {}).get("painel_fundamentalista_wide.parquet", {})
    cfg_obj = config.ConfigBacktest.carregar_yaml(
        caminho_yaml,
        extra={
            **(cfg.get("extra") or {}),
            "snapshot_painel_sha256": manifest_parquet.get("sha256"),
            "snapshot_painel_source_commit": manifest.get("source_commit"),
            "snapshot_painel_copied_at_utc": manifest.get("copied_at_utc"),
            "vitorias_blocos_1_ano": tabela_vitorias.to_dict(orient="index"),
            "trimestres_barato": n_barato,
            "trimestres_caro": n_caro,
            "trimestres_nao_classificavel": n_nao_classificavel,
            "juros_cdi_total_caixa_ocioso_simulacao_ilustrativa_m1": juros_total,
            "cobertura_p_l_media_por_ano": cobertura_pl_media_por_ano,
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
