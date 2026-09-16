"""Sensibilidade a N=5/10/15 para as 8 métricas de valuation, em E (nunca
vende) e F (rotação) -- pendência explícita da rodada anterior (ver
DECISOES.md, decisão nº48, item 1) e retomada nesta sessão junto com a
construção do Estudo F.

O `config.yaml` de E e F fixa N=10 (mesmo valor para as 8 métricas, para
a comparação entre métricas ser justa -- ver os dois `config.yaml`).
Antes de comparar métricas entre si é preciso saber **o quanto o
resultado de cada métrica muda s6 por causa da escolha de N=10**, sem
misturar essa sensibilidade com o mérito da métrica em si -- é isso que
este script mede, recalculando cada uma das 8 métricas com N=5, 10 e 15
(o próprio N=10 recalculado aqui bate com o `resumo_metricas.csv` já
publicado, o que serve de conferência cruzada).

**Só 1 simulação por (métrica, N), não 500**: o ranking de E/F é
determinístico (verificado nas seções 6.1 dos dois notebooks -- dispersão
Monte Carlo ~0), então rodar 500 simulações idênticas para cada um dos
3 valores de N x 8 métricas x 2 estudos (48 combinações) seria 24.000
simulações desperdiçadas repetindo o mesmo resultado -- 1 simulação por
combinação já é exata, não uma aproximação.

Uso: python src/scripts/EF_sensibilidade_n.py
Saída: results/E_ranking_valuation/sensibilidade_n.parquet/csv e
       results/F_rotacao_valuation/sensibilidade_n.parquet/csv
"""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import benchmarks, data_io, metrics, portfolio, selection, universe, valuation  # noqa: E402

NS_SENSIBILIDADE = [5, 10, 15]

ESTUDOS = [
    {
        "nome": "E",
        "case_dir": REPO_ROOT / "cases" / "E_ranking_valuation",
        "results_dir": REPO_ROOT / "results" / "E_ranking_valuation",
        "motor": portfolio.simular_carteira,
        "motor_kwargs": {},
    },
    {
        "nome": "F",
        "case_dir": REPO_ROOT / "cases" / "F_rotacao_valuation",
        "results_dir": REPO_ROOT / "results" / "F_rotacao_valuation",
        "motor": portfolio.simular_carteira_rotativa,
        "motor_kwargs": None,  # preenchido com a alíquota do config.yaml, abaixo
    },
]


def main() -> None:
    painel = data_io.load_painel()

    for estudo in ESTUDOS:
        cfg = yaml.safe_load((estudo["case_dir"] / "config.yaml").read_text(encoding="utf-8"))
        periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
        dados = portfolio.construir_dados_vetorizados(painel, periodos)
        metricas_completas = valuation.calcular_todas_as_metricas(painel, periodos)
        cdi_ret_array = benchmarks.retorno_trimestral_cdi().reindex(periodos).to_numpy()
        n_trimestres = len(periodos)

        # correção de descontinuidades de preço não explicadas (decisão
        # nº56/57) -- mesma correção usada em E_export_resultados.py e
        # F_export_resultados.py, recalculada aqui porque este script roda
        # o motor do zero (não lê nenhum resultado já exportado).
        eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
        mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
        preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

        motor_kwargs = estudo["motor_kwargs"]
        if motor_kwargs is None:
            motor_kwargs = {"aliquota_ganho_capital": cfg.get("aliquota_ganho_capital", portfolio.ALIQUOTA_GANHO_CAPITAL_PADRAO)}
        motor_kwargs = {**motor_kwargs, "preco_marcacao": preco_marcacao}
        if estudo["nome"] == "F":
            motor_kwargs["mascara_saida_neutra"] = mascara_descontinuidade

        cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
        quota_cdi = (1 + cdi_ret).cumprod()
        try:
            ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
            quota_ibov = (1 + ibov_ret).cumprod()
        except FileNotFoundError:
            quota_ibov = None

        linhas = []
        for m in valuation.METRICAS_COMPUTAVEIS:
            obter = functools.partial(valuation.universo_elegivel_com_metrica, metrica=m, metricas=metricas_completas)
            universos = universe.construir_universos(painel, periodos, obter)
            mascara_m = portfolio.construir_mascara_universo(
                dados, universos, mascara_excluir=mascara_descontinuidade
            )
            ranking_m = valuation.construir_ranking_por_periodo(dados.tickers, periodos, metricas_completas, m)
            selecionar_m = functools.partial(selection.selecionar_top_n_ranking, ranking_por_periodo=ranking_m)

            for n in NS_SENSIBILIDADE:
                resultado = estudo["motor"](
                    dados, mascara_m, selecionar_m, n=n, m=cfg["m"], seed=cfg["seed_base"],
                    guardar_holdings=False, remunerar_caixa_cdi=cdi_ret_array, **motor_kwargs,
                )
                quota = metrics.indice_quota(resultado.historico)
                cagr_n = metrics.cagr(quota.iloc[0], quota.iloc[-1], n_trimestres)
                dd_n = metrics.max_drawdown(quota)
                linha = {
                    "estudo": estudo["nome"],
                    "metrica": valuation.METADADOS_METRICA[m]["rotulo"],
                    "n": n,
                    "cagr": cagr_n,
                    "drawdown_maximo": dd_n,
                    "valor_final_R$_por_unidade_m": float(resultado.historico["valor_carteira"].iloc[-1]),
                    "n_medio_tickers_carteira": float(resultado.historico["n_ativos_carteira"].mean()),
                }
                linhas.append(linha)

        tabela = pd.DataFrame(linhas)
        # sensibilidade: quanto o CAGR varia entre N=5 e N=15, por métrica
        largura = (
            tabela.pivot(index="metrica", columns="n", values="cagr")
            .assign(amplitude_cagr_n5_a_n15=lambda d: d[15] - d[5])
        )
        print(f"\n=== Estudo {estudo['nome']}: sensibilidade a N (CAGR por N) ===")
        print(largura)

        estudo["results_dir"].mkdir(parents=True, exist_ok=True)
        tabela.to_parquet(estudo["results_dir"] / "sensibilidade_n.parquet", index=False)
        tabela.to_csv(estudo["results_dir"] / "sensibilidade_n.csv", index=False)
        print(f"sensibilidade_n.parquet/csv escritos em {estudo['results_dir']}")


if __name__ == "__main__":
    main()
