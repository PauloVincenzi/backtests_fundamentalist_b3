"""
Gera a interface interativa (painel de tickers + gráficos "ao vivo") do
Estudo A -- ver DECISOES.md, sessão 6, decisão nº27.

Este script só faz a fiação específica do Estudo A (qual universo, qual
regra de seleção -- os mesmos objetos já usados em `build_notebook_A.py`).
Toda a lógica reaproveitável mora em `src/engine/interface_export.py`
(exportação dos dados) e `src/engine/interface_template.html` (HTML/CSS/JS
único, compartilhado por qualquer estudo). Nenhuma lógica do motor é
duplicada aqui -- é exatamente o padrão de `build_notebook_A.py`, só que
produzindo uma página interativa em vez de um notebook.

Uso: python src/scripts/A_build_interface.py
Saída: results/A_aleatorio_universo/interface.html (autossuficiente,
pode ser aberto direto no navegador ou publicado via Artifact) -- **não**
mais em `cases/A_aleatorio_universo/`: a interface é um resultado gerado a
partir do `config.yaml` do estudo, não parte da definição/código do estudo
em si (ver DECISOES.md, decisão nº33, para o racional completo da separação
cases/ vs. results/).

A é um estudo de 1 backtest só, então o pacote da interface tem 1 aba só
(`interface_export.montar_pacote_interface`) -- a mesma função e o mesmo
template que o Estudo B usa para as 10 abas setoriais (ver
`B_build_interface.py` e DECISOES.md, decisão nº35); a barra de abas fica
escondida automaticamente quando há 1 aba só.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import data_io, interface_export, portfolio, selection, universe, valuation  # noqa: E402

CASE_DIR = REPO_ROOT / "cases" / "A_aleatorio_universo"
RESULTS_DIR = REPO_ROOT / "results" / "A_aleatorio_universo"


def main() -> None:
    cfg = yaml.safe_load((CASE_DIR / "config.yaml").read_text(encoding="utf-8"))

    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    # -- ver mesmo bloco em A_export_resultados.py.
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    def obter_universo_A(painel, periodo):
        return universe.universo_elegivel(painel, periodo)

    universos_A = universe.construir_universos(painel, periodos, obter_universo_A)
    mascara_A = portfolio.construir_mascara_universo(
        dados, universos_A, mascara_excluir=mascara_descontinuidade
    )

    print("Exportando dados da interface (40 cenários de N x 500 simulações cada)...")
    t0 = time.time()
    payload = interface_export.exportar_dados_interface(
        painel=painel,
        periodos=periodos,
        mascara_universo=mascara_A,
        selecionar=selection.selecionar_aleatorio,
        nome_estudo="A — Baseline aleatório",
        n_sims=cfg["n_sims"],
        seed_base=cfg["seed_base"],
        motor_kwargs={"preco_marcacao": preco_marcacao},
    )
    print(f"  concluído em {time.time() - t0:.1f}s")

    pacote = interface_export.montar_pacote_interface(
        nome_estudo="A — Baseline aleatório",
        abas=[{"chave": "A", "rotulo": "A — Baseline aleatório", "payload": payload}],
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saida = RESULTS_DIR / "interface.html"
    interface_export.renderizar_html(pacote, saida)
    print(f"Interface gerada em {saida} ({saida.stat().st_size / 1024:.1f} KB)")

    interface_export.salvar_json(pacote, RESULTS_DIR / "dados_interface.json")


if __name__ == "__main__":
    main()
