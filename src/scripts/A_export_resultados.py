"""Exporta os resultados duráveis do Estudo A para `results/A_aleatorio_universo/`.

Ver DECISOES.md, decisão nº33, para o racional completo da separação
cases/ (definição/fonte do estudo -- notebook + config.yaml) vs. results/
(saída gerada, versionada, read-only -- o que este script produz).

Este script não duplica nenhuma lógica de cálculo: reexecuta exatamente os
mesmos passos e as mesmas chamadas de `src/engine/` que
`cases/A_aleatorio_universo/A_backtests.ipynb` usa nas seções 3, 4, 5, 6,
7, 8, 9 e 10 -- só troca `plt.show()`/saída de célula por `fig.savefig(...)`
e DataFrame solto por `to_parquet`/`to_csv`. Rodar este script não substitui
o notebook como documento metodológico; produz a exportação read-only dele.

Uso: python src/scripts/build/exportar_resultados_A.py
Saída, em results/A_aleatorio_universo/:
  - config_usado.json          (ConfigBacktest.salvar(), + hash/commit do
                                  snapshot do painel usado)
  - metrics_resumo.parquet/csv (tabela de CAGR/Vol/Drawdown/Sharpe/Sortino/
                                  Calmar -- seção 10 do notebook)
  - equity_curve.parquet/csv   (índice de quota e valor em R$, mediana +
                                  p10 + p90 das 500 simulações, por período,
                                  lado a lado com CDI e Ibovespa -- seções
                                  5 a 8)
  - auditoria_trimestral.csv   (a simulação ilustrativa única, 64 linhas --
                                  seção 4.1)
  - graficos/*.png             (as 8 figuras do notebook, seções 3.1, 7, 8,
                                  9.1 e 9.2, com a paleta/estilo de viz.py)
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

CASE_DIR = REPO_ROOT / "cases" / "A_aleatorio_universo"
RESULTS_DIR = REPO_ROOT / "results" / "A_aleatorio_universo"
GRAFICOS_DIR = RESULTS_DIR / "graficos"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAFICOS_DIR.mkdir(parents=True, exist_ok=True)

    caminho_yaml = CASE_DIR / "config.yaml"
    with open(caminho_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    manifest = json.loads((REPO_ROOT / "data" / "snapshot_painel" / "manifest.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # 1. Mesmos passos de setup do notebook (seções 2 e 3)
    # ------------------------------------------------------------------
    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    # -- diagnóstico e máscara genéricos, aplicáveis a qualquer estudo que
    # marque posições a mercado usando dados.preco, independente do critério
    # de seleção (aqui, aleatório -- não é a métrica de valuation que causa
    # o efeito, é a marcação a mercado de um ticker já em carteira no
    # trimestre em que o preço dele dá um salto/queda não confiável).
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    def obter_universo_A(painel, periodo):
        return universe.universo_elegivel(painel, periodo)

    universos_A = universe.construir_universos(painel, periodos, obter_universo_A)
    mascara_A = portfolio.construir_mascara_universo(
        dados, universos_A, mascara_excluir=mascara_descontinuidade
    )

    investivel_bruto = data_io.load_universo_investivel_por_codigo_cvm()
    tamanho_elegivel = pd.Series(mascara_A.sum(axis=1), index=periodos, name="elegivel_no_motor")
    tamanho_investivel = pd.Series(
        [len(investivel_bruto.get(p, [])) for p in periodos], index=periodos, name="investivel_de_mercado"
    )
    cobertura = pd.DataFrame({
        "investivel_de_mercado": tamanho_investivel,
        "elegivel_no_motor": tamanho_elegivel,
    })
    cobertura["cobertura_pct"] = cobertura["elegivel_no_motor"] / cobertura["investivel_de_mercado"]

    x = range(len(periodos))
    cor_A = viz.cor_estudo("A")

    # --- gráfico 1: tamanho do universo (investível de mercado vs elegível) ---
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(x, tamanho_investivel.values, label="investivel_de_mercado")
    ax.plot(x, tamanho_elegivel.values, label="elegivel_no_motor")
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel("nº de ativos")
    ax.set_title("Tamanho do universo por trimestre: negociável no mercado vs. efetivamente elegível no motor")
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "01_tamanho_universo.png", dpi=150)
    plt.close(fig)

    # --- gráfico 2: cobertura % ---
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(range(len(cobertura)), cobertura["cobertura_pct"].values, color=cor_A, linewidth=2)
    ax.axhline(1.0, color="grey", linewidth=0.8, linestyle=":")
    ax.set_xticks(list(range(len(periodos)))[::4])
    ax.set_xticklabels([periodos[i] for i in range(len(periodos))][::4], rotation=45, ha="right")
    ax.set_ylabel("cobertura (elegível ÷ investível de mercado)")
    ax.set_title("Cobertura de dado fundamentalista utilizável, por trimestre")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "02_cobertura_dado_fundamentalista.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 2. Simulação ilustrativa (seção 4/4.1) -- auditoria trimestral
    # ------------------------------------------------------------------
    resultado_ilustrativo = portfolio.simular_carteira(
        dados, mascara_A, selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"],
        guardar_holdings=True, preco_marcacao=preco_marcacao,
    )
    tabela_evolucao = resultado_ilustrativo.historico.copy()
    tabela_evolucao["indice_quota"] = metrics.indice_quota(tabela_evolucao)
    tabela_evolucao = tabela_evolucao.rename(columns={
        "valor_antes_aporte": "valor_inicio_trimestre",
        "aporte_periodo": "aporte_trimestre",
        "dividendos_periodo": "dividendos_reinvestidos",
        "valor_carteira": "valor_fim_trimestre",
    })
    colunas_auditoria = [
        "valor_inicio_trimestre", "aporte_trimestre", "dividendos_reinvestidos",
        "valor_fim_trimestre", "aporte_acumulado", "indice_quota", "n_ativos_carteira",
    ]
    tabela_evolucao[colunas_auditoria].to_csv(RESULTS_DIR / "auditoria_trimestral.csv", index=True)

    # ------------------------------------------------------------------
    # 3. Monte Carlo (500 simulações) -- seção 4 (código), consumido nas seções 5-10
    # ------------------------------------------------------------------
    print(f"Rodando {cfg['n_sims']} simulações Monte Carlo (N={cfg['n']}, M={cfg['m']})...")
    mc = monte_carlo.rodar_monte_carlo(
        dados, mascara_A, selection.selecionar_aleatorio,
        n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
        motor_kwargs={"preco_marcacao": preco_marcacao},
    )

    quotas_mc = metrics.indice_quota_monte_carlo(mc)
    distribuicao_quota = metrics.agregar_distribuicao_larga(quotas_mc)
    distribuicao_valor = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")

    # ------------------------------------------------------------------
    # 4. Benchmarks (seção 6)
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

    # --- equity_curve.parquet/csv ---
    equity_curve = pd.DataFrame({
        "periodo": periodos,
        "quota_estudo_a_mediana": distribuicao_quota["mediana"].values,
        "quota_estudo_a_p10": distribuicao_quota["p10"].values,
        "quota_estudo_a_p90": distribuicao_quota["p90"].values,
        "valor_estudo_a_mediana": distribuicao_valor["mediana"].values,
        "valor_estudo_a_p10": distribuicao_valor["p10"].values,
        "valor_estudo_a_p90": distribuicao_valor["p90"].values,
        "quota_cdi": quota_cdi.values,
        "valor_cdi": valor_cdi.values,
    }).set_index("periodo")
    if quota_ibov is not None:
        equity_curve["quota_ibovespa"] = quota_ibov.values
        equity_curve["valor_ibovespa"] = valor_ibov.values
    equity_curve.to_parquet(RESULTS_DIR / "equity_curve.parquet")
    equity_curve.to_csv(RESULTS_DIR / "equity_curve.csv")

    # --- gráfico 3: rentabilidade acumulada (principal) ---
    fig, ax = plt.subplots(figsize=(11, 6))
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
    fig.savefig(GRAFICOS_DIR / "03_rentabilidade_acumulada.png", dpi=150)
    plt.close(fig)

    # --- gráfico 4: valor em R$ ---
    def _fmt_reais(v):
        if v >= 1_000_000:
            return f"R$ {v/1_000_000:,.1f}mi"
        if v >= 1_000:
            return f"R$ {v/1_000:,.0f}mil"
        return f"R$ {v:,.0f}"

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.fill_between(x, distribuicao_valor["p10"], distribuicao_valor["p90"], alpha=0.15, color=cor_A, label="Estudo A — faixa p10-p90")
    ax.plot(x, distribuicao_valor["mediana"], label="Estudo A — mediana", color=cor_A, linestyle=viz.ESTILO_LINHA_ESTUDO, linewidth=viz.LARGURA_LINHA_ESTUDO)
    ax.plot(x, valor_cdi.values, label="CDI (mesmos aportes)", color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    if valor_ibov is not None:
        ax.plot(x, valor_ibov.values, label="Ibovespa (mesmos aportes)", color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=viz.LARGURA_LINHA_BENCHMARK)
    ax.set_yscale("log")
    ax.set_xticks(list(x)[::4])
    ax.set_xticklabels([periodos[i] for i in x][::4], rotation=45, ha="right")
    ax.set_ylabel("Valor da carteira (R$, escala log)")
    ax.set_title("Quanto dinheiro de verdade -- mesmo fluxo de aportes em cada alternativa")
    rotulos_valor = [
        {"x": x_fim, "y": distribuicao_valor["mediana"].iloc[-1], "cor": cor_A, "texto": _fmt_reais(distribuicao_valor["mediana"].iloc[-1])},
        {"x": x_fim, "y": valor_cdi.iloc[-1], "cor": viz.COR_CDI, "texto": _fmt_reais(valor_cdi.iloc[-1])},
    ]
    if valor_ibov is not None:
        rotulos_valor.append({"x": x_fim, "y": valor_ibov.iloc[-1], "cor": viz.COR_IBOVESPA, "texto": _fmt_reais(valor_ibov.iloc[-1])})
    viz.rotular_extremidades(ax, rotulos_valor)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "04_valor_em_reais.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 5. Blocos de ano-calendário (seção 9.1) -- 3 gráficos (1, 2, 4 anos)
    # ------------------------------------------------------------------
    CORES_COMPARATIVO = {"Estudo A (mediana)": cor_A, "CDI": viz.COR_CDI, "Ibovespa": viz.COR_IBOVESPA}

    def blocos_comparativo(janela_trimestres, label, nome_arquivo):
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
        ax.figure.savefig(GRAFICOS_DIR / nome_arquivo, dpi=150)
        plt.close(ax.figure)

        vitorias = {}
        for coluna in [c for c in tabela.columns if c != "Estudo A (mediana)"]:
            comparaveis = tabela[["Estudo A (mediana)", coluna]].dropna()
            venceu = int((comparaveis["Estudo A (mediana)"] > comparaveis[coluna]).sum())
            vitorias[coluna] = {"venceu": venceu, "de": int(len(comparaveis))}
        return tabela, vitorias

    tabela_1a, vitorias_1a = blocos_comparativo(4, "1 ano", "05_blocos_1_ano.png")
    tabela_2a, vitorias_2a = blocos_comparativo(8, "2 anos", "06_blocos_2_anos.png")
    tabela_4a, vitorias_4a = blocos_comparativo(16, "4 anos", "07_blocos_4_anos.png")

    # ------------------------------------------------------------------
    # 6. Box-plot de janela móvel (seção 9.2)
    # ------------------------------------------------------------------
    JANELAS_MOVEIS_ANOS = [1, 2, 4, 8]
    SERIES_JANELA = {"Estudo A (mediana)": distribuicao_quota["mediana"], "CDI": quota_cdi}
    if quota_ibov is not None:
        SERIES_JANELA["Ibovespa"] = quota_ibov

    fig, ax = plt.subplots(figsize=(11, 5.5))
    largura_grupo = len(SERIES_JANELA) + 1
    caixas, cores_caixas, posicoes, contagem_outliers = [], [], [], []

    for i_janela, anos in enumerate(JANELAS_MOVEIS_ANOS):
        trimestres = anos * 4
        for i_serie, (nome, serie) in enumerate(SERIES_JANELA.items()):
            tabela_mov = metrics.janelas_moveis(serie, trimestres)
            if len(tabela_mov) == 0:
                continue
            valores = tabela_mov["retorno_anualizado"].dropna().values
            pos = i_janela * largura_grupo + i_serie
            posicoes.append(pos)
            caixas.append(valores)
            cores_caixas.append(CORES_COMPARATIVO.get(nome, "grey"))

            q1, q3 = np.percentile(valores, [25, 75])
            iqr = q3 - q1
            n_outliers = int(((valores < q1 - 1.5 * iqr) | (valores > q3 + 1.5 * iqr)).sum())
            if n_outliers > 0:
                contagem_outliers.append(f"{nome}, {anos} ano{'s' if anos > 1 else ''}: {n_outliers} de {len(valores)} janelas")

    bp = ax.boxplot(caixas, positions=posicoes, widths=0.8, patch_artist=True, showmeans=False, showfliers=False)
    for patch, cor in zip(bp["boxes"], cores_caixas):
        patch.set_facecolor(cor)
        patch.set_alpha(0.55)
    for linha_mediana in bp["medians"]:
        linha_mediana.set_color("black")
    for pos, valores in zip(posicoes, caixas):
        mediana = np.median(valores)
        ax.text(pos + 0.44, mediana, f"{mediana:.0%}", ha="left", va="center", fontsize=7)

    centros_grupo = [i * largura_grupo + (len(SERIES_JANELA) - 1) / 2 for i in range(len(JANELAS_MOVEIS_ANOS))]
    ax.set_xticks(centros_grupo)
    ax.set_xticklabels([f"{a} ano{'s' if a > 1 else ''}" for a in JANELAS_MOVEIS_ANOS])
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.set_ylabel("retorno anualizado (todas as janelas possíveis daquela duração)")
    ax.set_title("Distribuição do retorno móvel anualizado, por duração de janela\n(outliers além de 1,5×IQR omitidos do desenho -- ver contagem abaixo)")

    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(facecolor=CORES_COMPARATIVO[n], alpha=0.55, label=n) for n in SERIES_JANELA], fontsize=8)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "08_boxplot_janela_movel.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 7. Métricas-resumo (seção 10) -- metrics_resumo.parquet/csv
    # ------------------------------------------------------------------
    n_trimestres = len(periodos)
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

    resumo.to_parquet(RESULTS_DIR / "metrics_resumo.parquet")
    resumo.to_csv(RESULTS_DIR / "metrics_resumo.csv")

    # ------------------------------------------------------------------
    # 8. config_usado.json -- via ConfigBacktest, + proveniência do snapshot
    # ------------------------------------------------------------------
    manifest_parquet = manifest.get("files", {}).get("painel_fundamentalista_wide.parquet", {})
    cfg_obj = config.ConfigBacktest.carregar_yaml(
        caminho_yaml,
        extra={
            **(cfg.get("extra") or {}),
            "snapshot_painel_sha256": manifest_parquet.get("sha256"),
            "snapshot_painel_source_commit": manifest.get("source_commit"),
            "snapshot_painel_copied_at_utc": manifest.get("copied_at_utc"),
            "vitorias_blocos_1_ano": vitorias_1a,
            "vitorias_blocos_2_anos": vitorias_2a,
            "vitorias_blocos_4_anos": vitorias_4a,
            "outliers_janela_movel_omitidos_do_desenho": contagem_outliers,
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
