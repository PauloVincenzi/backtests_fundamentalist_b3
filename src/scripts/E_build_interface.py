"""Gera a interface interativa (painel de tickers + gráficos "ao vivo") do
Estudo E -- 10 abas: 8 métricas de valuation com backtest real + DCF e NAV
como abas "pendentes" (sem simulação, só o motivo -- ver DECISOES.md,
decisões nº42 e nº43), no mesmo template compartilhado por A/B/C/D.

Diferença em relação a B (10 abas de setor): aqui todas as 8 abas reais
compartilham o **mesmo** universo de referência (o de A, mercado
inteiro) -- o que muda entre elas é o critério de ranking, não a
população de empresas. Por isso `mascara_disponivel` fica em `None`
(padrão -- investível de todo o mercado) em vez de uma versão restrita
por aba, ao contrário de `B_build_interface.py`.

As duas abas pendentes usam o mecanismo genérico `pendente={"motivo": ...}`
de `interface_export.montar_pacote_interface` (novo nesta versão, decisão
nº43) -- nenhuma simulação é rodada nem fingida para DCF/NAV.

Uso: python src/scripts/E_build_interface.py
Saída: results/E_ranking_valuation/interface.html (autossuficiente) e
results/E_ranking_valuation/dados_interface.json (mesmo payload, para
inspeção/depuração fora do HTML).
"""
from __future__ import annotations

import functools
import sys
import time
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import benchmarks, data_io, interface_export, portfolio, selection, universe, valuation  # noqa: E402

CASE_DIR = REPO_ROOT / "cases" / "E_ranking_valuation"
RESULTS_DIR = REPO_ROOT / "results" / "E_ranking_valuation"


def main() -> None:
    cfg = yaml.safe_load((CASE_DIR / "config.yaml").read_text(encoding="utf-8"))
    metricas_lista = valuation.METRICAS_COMPUTAVEIS

    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)
    metricas_completas = valuation.calcular_todas_as_metricas(painel, periodos)
    cdi_ret_array = benchmarks.retorno_trimestral_cdi().reindex(periodos).to_numpy()

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    abas = []
    t_total0 = time.time()
    for i, m in enumerate(metricas_lista, start=1):
        obter = functools.partial(valuation.universo_elegivel_com_metrica, metrica=m, metricas=metricas_completas)
        universos = universe.construir_universos(painel, periodos, obter)
        mascara_m = portfolio.construir_mascara_universo(
            dados, universos, mascara_excluir=mascara_descontinuidade
        )
        ranking_m = valuation.construir_ranking_por_periodo(dados.tickers, periodos, metricas_completas, m)
        selecionar_m = functools.partial(selection.selecionar_top_n_ranking, ranking_por_periodo=ranking_m)

        teto = interface_export.n_maximo_sensato(mascara_m)
        ns = list(range(1, teto + 1))

        rotulo = valuation.METADADOS_METRICA[m]["rotulo"]
        # sem `rotulos_periodo` aqui -- não há condição temporal como em D
        # (o ranking roda igual em todo trimestre), então nenhum badge por
        # período faz sentido nesta aba.

        print(f"[{i}/{len(metricas_lista)}] {rotulo}: {len(ns)} cenários de N (teto={teto})...")
        t0 = time.time()
        payload = interface_export.exportar_dados_interface(
            painel=painel,
            periodos=periodos,
            mascara_universo=mascara_m,
            selecionar=selecionar_m,
            nome_estudo=f"E — {rotulo}",
            ns=ns,
            n_sims=cfg["n_sims"],
            seed_base=cfg["seed_base"],
            remunerar_caixa_cdi=cdi_ret_array,
            deterministico=True,  # seleção por ranking -- toda simulação com a mesma seed é a mesma carteira (decisão nº52)
            motor_kwargs={"preco_marcacao": preco_marcacao},
        )
        print(f"    concluído em {time.time() - t0:.1f}s")

        abas.append({"chave": m, "rotulo": rotulo, "payload": payload})

    for chave, motivo in valuation.METRICAS_PENDENTES.items():
        abas.append({"chave": chave, "rotulo": chave, "pendente": {"motivo": motivo}})

    print(f"\nTodas as métricas concluídas em {time.time() - t_total0:.1f}s")

    pacote = interface_export.montar_pacote_interface(
        nome_estudo="E — Ranking por métrica de valuation",
        abas=abas,
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saida = RESULTS_DIR / "interface.html"
    interface_export.renderizar_html(pacote, saida)
    print(f"Interface gerada em {saida} ({saida.stat().st_size / 1024:.1f} KB)")

    interface_export.salvar_json(pacote, RESULTS_DIR / "dados_interface.json")


if __name__ == "__main__":
    main()
