"""Exporta os resultados duráveis do Estudo F para `results/F_rotacao_valuation/`.

Ver DECISOES.md, decisões nº48 e nº49, para o racional completo: a
mecânica de rotação + imposto de ganho de capital
(`portfolio.simular_carteira_rotativa`), por que F reaproveita as mesmas
8 métricas/universo de E sem qualquer alteração, e os números reais de
giro/imposto/robustez medidos ao construir este estudo.

Este script não duplica nenhuma lógica de cálculo: reexecuta exatamente
os mesmos passos de `cases/F_rotacao_valuation/F_backtests.ipynb` --
só troca `plt.show()` por `fig.savefig(...)` e junta as 8 métricas em
tabelas "longas", mesmo padrão de `E_export_resultados.py`.

Uso: python src/scripts/F_export_resultados.py
Saída, em results/F_rotacao_valuation/:
  - config_usado.json
  - resumo_metricas.parquet/csv           (inclui imposto pago e CAGR F-E
                                             por métrica, além das 6
                                             métricas de risco/retorno
                                             padrão)
  - giro_carteira_por_metrica.parquet/csv (vendas/trimestre, trimestres
                                             com venda, imposto total,
                                             prejuízo acumulado final)
  - robustez_metricas.parquet/csv         (IC90 bootstrap do CAGR,
                                             significância vs. CDI/
                                             Ibovespa com correção de
                                             Bonferroni, estabilidade
                                             fora da amostra -- ver
                                             DECISOES.md, decisão nº49)
  - equity_curve_por_metrica.parquet/csv  (F e a versão "nunca vende" (E)
                                             lado a lado, formato longo)
  - auditoria_trimestral_por_metrica.csv
  - graficos/*.png                        (5 figuras: comparação F vs. E
                                             por métrica, taxa de vitória
                                             por bloco de 1 ano vs. os
                                             três referenciais)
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

from engine import (  # noqa: E402
    benchmarks, config, data_io, metrics, monte_carlo, portfolio, robustez,
    selection, universe, valuation, viz,
)

CASE_DIR = REPO_ROOT / "cases" / "F_rotacao_valuation"
RESULTS_DIR = REPO_ROOT / "results" / "F_rotacao_valuation"
GRAFICOS_DIR = RESULTS_DIR / "graficos"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    GRAFICOS_DIR.mkdir(parents=True, exist_ok=True)

    caminho_yaml = CASE_DIR / "config.yaml"
    with open(caminho_yaml, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    metricas_lista = valuation.METRICAS_COMPUTAVEIS
    cores_metrica = dict(zip(metricas_lista, viz.PALETA_CATEGORICA_LARGA))
    aliquota = cfg.get("aliquota_ganho_capital", portfolio.ALIQUOTA_GANHO_CAPITAL_PADRAO)

    manifest = json.loads((REPO_ROOT / "data" / "snapshot_painel" / "manifest.json").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # 1. Setup -- painel + as 8 métricas + 8 máscaras/rankings (idêntico a E)
    # ------------------------------------------------------------------
    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)
    x = range(len(periodos))
    metricas_completas = valuation.calcular_todas_as_metricas(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    # -- ver DECISOES.md para o racional completo. Em F, três mecanismos
    # agem juntos: `mascara_excluir` impede comprar/manter elegibilidade
    # num trimestre sinalizado, `mascara_saida_neutra` zera o ganho/imposto
    # de uma venda forçada nesse trimestre (em vez de tributar o salto de
    # preço não confiável), e `preco_marcacao` impede que a marcação a
    # mercado (`valor_antes_aporte`, calculada ANTES da decisão de venda)
    # capture esse mesmo salto -- essa terceira peça é a que domina o
    # índice de quota; as duas primeiras sozinhas corrigem só a
    # tributação/fluxo de caixa da venda, não a performance medida.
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

    # ------------------------------------------------------------------
    # 2. Auditoria trimestral por métrica (simulação ilustrativa com rotação)
    # ------------------------------------------------------------------
    ilustrativas = {}
    auditorias = []
    for m in metricas_lista:
        resultado = portfolio.simular_carteira_rotativa(
            dados, mascaras_metrica[m], selecionar_metrica[m],
            n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"],
            guardar_holdings=True, remunerar_caixa_cdi=cdi_ret_array, aliquota_ganho_capital=aliquota,
            mascara_saida_neutra=mascara_descontinuidade, preco_marcacao=preco_marcacao,
        )
        ilustrativas[m] = resultado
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
            "dividendos_reinvestidos", "juros_caixa_periodo", "valor_vendido_bruto_periodo",
            "ganho_liquido_realizado_periodo", "imposto_pago_periodo", "prejuizo_acumulado_fim_periodo",
            "perda_delistagem_periodo", "valor_fim_trimestre", "aporte_acumulado", "indice_quota",
            "n_ativos_carteira",
        ]])
    auditoria_longa = pd.concat(auditorias, ignore_index=True)
    auditoria_longa.to_csv(RESULTS_DIR / "auditoria_trimestral_por_metrica.csv", index=False)

    # ------------------------------------------------------------------
    # 3. Monte Carlo das 8 métricas com rotação + comparação "nunca vende" (E)
    # ------------------------------------------------------------------
    print(f"Rodando {cfg['n_sims']} simulações (rotação) para {len(metricas_lista)} métricas...")
    distribuicoes_quota, distribuicoes_valor = {}, {}
    quota_nunca_vende = {}
    for m in metricas_lista:
        mc = monte_carlo.rodar_monte_carlo(
            dados, mascaras_metrica[m], selecionar_metrica[m],
            n=cfg["n"], m=cfg["m"], n_sims=cfg["n_sims"], seed_base=cfg["seed_base"],
            remunerar_caixa_cdi=cdi_ret_array,
            motor=portfolio.simular_carteira_rotativa,
            motor_kwargs={
                "aliquota_ganho_capital": aliquota,
                "mascara_saida_neutra": mascara_descontinuidade,
                "preco_marcacao": preco_marcacao,
            },
        )
        quotas_mc = metrics.indice_quota_monte_carlo(mc)
        distribuicoes_quota[m] = metrics.agregar_distribuicao_larga(quotas_mc)
        distribuicoes_valor[m] = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")

        comparacao = portfolio.simular_carteira(
            dados, mascaras_metrica[m], selecionar_metrica[m],
            n=cfg["n"], m=cfg["m"], seed=cfg["seed_base"], guardar_holdings=False,
            remunerar_caixa_cdi=cdi_ret_array, preco_marcacao=preco_marcacao,
        )
        quota_nunca_vende[m] = metrics.indice_quota(comparacao.historico)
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

    # --- equity_curve_por_metrica.parquet/csv (F e E lado a lado, formato longo) ---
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
            "quota_nunca_vende_E": quota_nunca_vende[m].values,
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

    # --- gráfico 1: F (rotação) vs. E (nunca vende), pequenos múltiplos ---
    fig, eixos = plt.subplots(4, 2, figsize=(11, 13), sharex=True)
    for ax, m in zip(eixos.flat, metricas_lista):
        dq = distribuicoes_quota[m]
        ax.plot(x, dq["mediana"], color=cores_metrica[m], linewidth=1.8, label="F (rotação)")
        ax.plot(x, quota_nunca_vende[m].values, color=cores_metrica[m], linewidth=1.1, linestyle="--", alpha=0.7, label="E (nunca vende)")
        ax.plot(x, quota_cdi.values, color=viz.COR_CDI, linestyle=viz.ESTILO_LINHA_CDI, linewidth=0.9)
        if quota_ibov is not None:
            ax.plot(x, quota_ibov.values, color=viz.COR_IBOVESPA, linestyle=viz.ESTILO_LINHA_IBOVESPA, linewidth=0.9)
        ax.set_yscale("log")
        diferenca_final = dq["mediana"].iloc[-1] - quota_nunca_vende[m].iloc[-1]
        ax.set_title(f"{valuation.METADADOS_METRICA[m]['rotulo']} (F-E final: {diferenca_final:+.2f}x)", fontsize=8.5, loc="left")
        if m == metricas_lista[0]:
            ax.legend(fontsize=7, loc="upper left")
    for ax in eixos[-1, :]:
        ax.set_xticks(list(x)[::8])
        ax.set_xticklabels([periodos[i] for i in x][::8], rotation=45, ha="right", fontsize=7)
    fig.suptitle("Rotação (F, linha cheia) vs. nunca vender (E, tracejada)", y=1.0)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "01_rotacao_vs_nunca_vende_por_metrica.png", dpi=150)
    plt.close(fig)

    # --- gráfico 2: comparação entre métricas, sobreposta (só F) ---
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
    ax.set_title(f"Estudo F — mediana por métrica, com rotação (N={cfg['n']}, M=R$ {cfg['m']:,.0f}/trimestre)")
    ax.legend(loc="upper left", ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(GRAFICOS_DIR / "02_comparacao_metricas.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 5. Giro de carteira e imposto pago
    # ------------------------------------------------------------------
    giro_rows = []
    for m in metricas_lista:
        hist = ilustrativas[m].historico
        giro_rows.append({
            "metrica": valuation.METADADOS_METRICA[m]["rotulo"],
            "vendas_medias_por_trimestre": float((hist["valor_vendido_bruto_periodo"] > 0).sum() / len(periodos) * cfg["n"]),
            "trimestres_com_venda": int((hist["valor_vendido_bruto_periodo"] > 0).sum()),
            "imposto_total_pago_reais": float(hist["imposto_pago_periodo"].sum()),
            "prejuizo_acumulado_final_reais": float(hist["prejuizo_acumulado_fim_periodo"].iloc[-1]),
        })
    tabela_giro = pd.DataFrame(giro_rows).set_index("metrica")
    tabela_giro.to_parquet(RESULTS_DIR / "giro_carteira_por_metrica.parquet")
    tabela_giro.to_csv(RESULTS_DIR / "giro_carteira_por_metrica.csv")

    # ------------------------------------------------------------------
    # 6. Blocos de 1 ano: taxa de vitória (vs. CDI, Ibovespa, E-nunca-vende)
    # ------------------------------------------------------------------
    vitorias_rows = []
    for m in metricas_lista:
        bloco_m = metrics.retornos_por_bloco(distribuicoes_quota[m]["mediana"], 4)
        bloco_e = metrics.retornos_por_bloco(quota_nunca_vende[m], 4)
        bloco_cdi = metrics.retornos_por_bloco(quota_cdi, 4)
        tabela = pd.DataFrame({
            "metrica_ret": bloco_m.set_index("fim")["retorno_anualizado"],
            "e_ret": bloco_e.set_index("fim")["retorno_anualizado"],
            "cdi_ret": bloco_cdi.set_index("fim")["retorno_anualizado"],
        })
        vs_cdi = int((tabela["metrica_ret"] > tabela["cdi_ret"]).sum())
        vs_e = int((tabela["metrica_ret"] > tabela["e_ret"]).sum())
        linha = {
            "metrica": valuation.METADADOS_METRICA[m]["rotulo"],
            "vs_cdi": vs_cdi, "vs_E_nunca_vende": vs_e, "n_blocos": int(len(tabela)),
        }
        if quota_ibov is not None:
            bloco_ibov = metrics.retornos_por_bloco(quota_ibov, 4)
            tabela["ibov_ret"] = bloco_ibov.set_index("fim")["retorno_anualizado"]
            linha["vs_ibovespa"] = int((tabela["metrica_ret"] > tabela["ibov_ret"]).sum())
        vitorias_rows.append(linha)
    tabela_vitorias = pd.DataFrame(vitorias_rows).set_index("metrica")

    colunas_plot = [c for c in ["vs_cdi", "vs_ibovespa", "vs_E_nunca_vende"] if c in tabela_vitorias.columns]
    ax = tabela_vitorias[colunas_plot].plot(
        kind="bar", figsize=(11, 4.5),
        title=f"Blocos de 1 ano vencidos pela mediana de F, de {tabela_vitorias['n_blocos'].iloc[0]} blocos possíveis",
    )
    ax.axhline(tabela_vitorias["n_blocos"].iloc[0] / 2, color="grey", linewidth=0.8, linestyle=":")
    ax.set_ylabel("nº de blocos de 1 ano vencidos")
    plt.tight_layout()
    ax.figure.savefig(GRAFICOS_DIR / "03_taxa_vitoria_blocos_1_ano.png", dpi=150)
    plt.close(ax.figure)

    # ------------------------------------------------------------------
    # 7. Métricas-resumo por métrica de ranking (formato longo)
    # ------------------------------------------------------------------
    n_trimestres = len(periodos)
    linhas_resumo = []
    for m in metricas_lista:
        dq = distribuicoes_quota[m]
        ret_periodo = dq["mediana"].pct_change()
        cagr_m = metrics.cagr(dq["mediana"].iloc[0], dq["mediana"].iloc[-1], n_trimestres)
        cagr_e = metrics.cagr(quota_nunca_vende[m].iloc[0], quota_nunca_vende[m].iloc[-1], n_trimestres)
        dd_m = metrics.max_drawdown(dq["mediana"])
        linhas_resumo.append({
            "metrica": valuation.METADADOS_METRICA[m]["rotulo"],
            "CAGR (índice de quota)": cagr_m,
            "Volatilidade anualizada": metrics.volatilidade_anualizada(ret_periodo.dropna()),
            "Drawdown máximo": dd_m,
            "Sharpe (CDI como livre de risco)": metrics.sharpe_ratio(ret_periodo, cdi_ret),
            "Sortino (CDI como livre de risco)": metrics.sortino_ratio(ret_periodo, cdi_ret),
            "Calmar (CAGR / |DD máx.|)": metrics.calmar_ratio(cagr_m, dd_m),
            "Imposto total pago (R$)": tabela_giro.loc[valuation.METADADOS_METRICA[m]["rotulo"], "imposto_total_pago_reais"],
            "CAGR F - CAGR E": cagr_m - cagr_e,
        })
    linhas_resumo.append({
        "metrica": "CDI",
        "CAGR (índice de quota)": metrics.cagr(1.0, quota_cdi.iloc[-1], n_trimestres),
        "Volatilidade anualizada": metrics.volatilidade_anualizada(cdi_ret),
        "Drawdown máximo": metrics.max_drawdown(quota_cdi),
        "Sharpe (CDI como livre de risco)": np.nan,
        "Sortino (CDI como livre de risco)": np.nan,
        "Calmar (CAGR / |DD máx.|)": np.nan,
        "Imposto total pago (R$)": np.nan,
        "CAGR F - CAGR E": np.nan,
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
            "Imposto total pago (R$)": np.nan,
            "CAGR F - CAGR E": np.nan,
        })
    resumo_metricas = pd.DataFrame(linhas_resumo).set_index("metrica")
    resumo_metricas.to_parquet(RESULTS_DIR / "resumo_metricas.parquet")
    resumo_metricas.to_csv(RESULTS_DIR / "resumo_metricas.csv")

    # ------------------------------------------------------------------
    # 8. Robustez estatística (bootstrap de blocos + Bonferroni + fora da amostra)
    # ------------------------------------------------------------------
    primeira_metade, segunda_metade = robustez.dividir_periodos_meio(periodos)
    linhas_robustez = []
    p_valores_cdi, p_valores_ibov = {}, {}
    for m in metricas_lista:
        rotulo = valuation.METADADOS_METRICA[m]["rotulo"]
        quota_mediana = distribuicoes_quota[m]["mediana"]
        ret_estrategia = quota_mediana.pct_change().dropna()

        ic_cagr = robustez.intervalo_confianca_cagr(ret_estrategia)
        teste_cdi = robustez.teste_bootstrap_vs_benchmark(ret_estrategia, cdi_ret.reindex(ret_estrategia.index))
        p_valores_cdi[rotulo] = teste_cdi["p_valor_unilateral"]

        linha = {
            "metrica": rotulo,
            "cagr_pontual": ic_cagr["cagr_pontual"],
            "cagr_ic90_inferior": ic_cagr["ic_inferior"],
            "cagr_ic90_superior": ic_cagr["ic_superior"],
            "diferenca_cagr_vs_cdi": teste_cdi["diferenca_cagr_pontual"],
            "p_valor_unilateral_vs_cdi_bruto": teste_cdi["p_valor_unilateral"],
        }
        if quota_ibov is not None:
            teste_ibov = robustez.teste_bootstrap_vs_benchmark(ret_estrategia, ibov_ret.reindex(ret_estrategia.index))
            p_valores_ibov[rotulo] = teste_ibov["p_valor_unilateral"]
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

        linhas_robustez.append(linha)

    correcao_cdi = robustez.correcao_bonferroni(p_valores_cdi)
    for linha in linhas_robustez:
        linha["p_valor_ajustado_vs_cdi_bonferroni"] = correcao_cdi[linha["metrica"]]["p_valor_ajustado"]
    if p_valores_ibov:
        correcao_ibov = robustez.correcao_bonferroni(p_valores_ibov)
        for linha in linhas_robustez:
            linha["p_valor_ajustado_vs_ibovespa_bonferroni"] = correcao_ibov[linha["metrica"]]["p_valor_ajustado"]

    tabela_robustez = pd.DataFrame(linhas_robustez).set_index("metrica")
    tabela_robustez.to_parquet(RESULTS_DIR / "robustez_metricas.parquet")
    tabela_robustez.to_csv(RESULTS_DIR / "robustez_metricas.csv")

    # ------------------------------------------------------------------
    # 9. config_usado.json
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
            "giro_e_imposto_por_metrica": tabela_giro.reset_index().to_dict(orient="records"),
            "robustez_por_metrica": tabela_robustez.reset_index().to_dict(orient="records"),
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
                "mecanismo": "mascara_excluir (universo) + mascara_saida_neutra (venda) + preco_marcacao (marcação a mercado)",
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
