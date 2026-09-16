"""
Gera a interface interativa (painel de tickers + gráficos "ao vivo") do
Estudo D -- 1 aba só (como A: D não tem sub-séries, é um único backtest
com uma condição de timing sobreposta), no mesmo template compartilhado
por A, B e C (ver DECISOES.md, decisão nº35 para a arquitetura multi-aba,
decisão nº40 para o racional do Estudo D).

Diferença em relação a A/B/C: `mascara_universo` passada aqui
(`mascara_D`) já é vazia em todo trimestre classificado "caro" -- então o
painel de tickers mostra, sem nenhuma lógica nova em
`interface_export.py`, "elegível" (estado 2, verde) só nos trimestres
"barato", e "disponível mas não elegível" (estado 1, hachurado) em TODOS
os tickers do mercado durante um trimestre "caro" -- reflete o
comportamento real do motor (nada é comprado nesse trimestre, então nada
está "elegível" para D especificamente). `mascara_disponivel` fica no
padrão (`None` -- universo investível de todo o mercado), igual a A: D
não filtra por sub-população de empresas como B (setor) ou C (bucket),
só filtra POR TRIMESTRE.

`remunerar_caixa_cdi` (CDI trimestral por período) é passado para que os
40 cenários de N pré-computados reflitam o caixa ocioso rendendo CDI nos
trimestres "caro", igual ao notebook e ao export. `rotulos_periodo` marca
cada trimestre como "Barato — comprando" / "Caro — só caixa (CDI)" na
interface (badge ao lado do período atual).

Uso: python src/scripts/D_build_interface.py
Saída: results/D_aleatorio_timing_valuation/interface.html
(autossuficiente) e .../dados_interface.json (mesmo payload, para
inspeção/depuração fora do HTML).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import benchmarks, data_io, interface_export, portfolio, selection, timing, universe, valuation  # noqa: E402

CASE_DIR = REPO_ROOT / "cases" / "D_aleatorio_timing_valuation"
RESULTS_DIR = REPO_ROOT / "results" / "D_aleatorio_timing_valuation"


def main() -> None:
    cfg = yaml.safe_load((CASE_DIR / "config.yaml").read_text(encoding="utf-8"))

    painel = data_io.load_painel()
    periodos_spread = sorted(
        p for p in painel["periodo"].unique() if cfg["periodo_inicio_serie_spread"] <= p <= cfg["periodo_fim"]
    )
    serie_spread = timing.construir_serie_spread(painel, periodos_spread, universe.universo_elegivel)
    classificacao = timing.classificar_mercado_barato(serie_spread["spread"])

    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    classificacao_estudo = classificacao.loc[periodos]

    dados = portfolio.construir_dados_vetorizados(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    universo_vazio_modelo = universe.universo_elegivel(painel, periodos[0]).iloc[0:0]

    def obter_universo_D(painel, periodo):
        barato = classificacao_estudo.get(periodo)
        return universe.universo_elegivel(painel, periodo) if barato is True else universo_vazio_modelo

    universos_D = universe.construir_universos(painel, periodos, obter_universo_D)
    mascara_D = portfolio.construir_mascara_universo(
        dados, universos_D, mascara_excluir=mascara_descontinuidade
    )

    cdi_ret_array = benchmarks.retorno_trimestral_cdi().reindex(periodos).to_numpy()

    rotulos_periodo = []
    for periodo in periodos:
        barato = classificacao_estudo.get(periodo)
        if barato is True:
            rotulos_periodo.append(["Barato — comprando", "positivo"])
        elif barato is False:
            rotulos_periodo.append(["Caro — só caixa (CDI)", "neutro"])
        else:
            rotulos_periodo.append(None)

    teto = interface_export.n_maximo_sensato(mascara_D)
    ns = list(range(1, teto + 1))
    print(f"Exportando dados da interface ({len(ns)} cenários de N, teto={teto}, x {cfg['n_sims']} simulações cada)...")
    t0 = time.time()
    payload = interface_export.exportar_dados_interface(
        painel=painel,
        periodos=periodos,
        mascara_universo=mascara_D,
        selecionar=selection.selecionar_aleatorio,
        nome_estudo="D — Timing de valuation",
        ns=ns,
        n_sims=cfg["n_sims"],
        seed_base=cfg["seed_base"],
        remunerar_caixa_cdi=cdi_ret_array,
        rotulos_periodo=rotulos_periodo,
        motor_kwargs={"preco_marcacao": preco_marcacao},
    )
    print(f"  concluído em {time.time() - t0:.1f}s")

    pacote = interface_export.montar_pacote_interface(
        nome_estudo="D — Timing de valuation",
        abas=[{"chave": "D", "rotulo": "D — Timing de valuation", "payload": payload}],
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saida = RESULTS_DIR / "interface.html"
    interface_export.renderizar_html(pacote, saida)
    print(f"Interface gerada em {saida} ({saida.stat().st_size / 1024:.1f} KB)")

    interface_export.salvar_json(pacote, RESULTS_DIR / "dados_interface.json")


if __name__ == "__main__":
    main()
