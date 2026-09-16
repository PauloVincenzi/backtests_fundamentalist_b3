"""Gera a interface interativa (painel de tickers + gráficos "ao vivo") do
Estudo B -- 10 abas, uma por setor macro, no mesmo template compartilhado
por A (ver DECISOES.md, decisão nº35, para o racional completo da
arquitetura multi-aba).

Este script só faz a fiação específica do Estudo B (os 10 sub-universos
setoriais -- os mesmos objetos já usados em `B_build_notebook.py`). Toda a
lógica reaproveitável mora em `src/engine/interface_export.py` (exportação
dos dados, agora com `montar_pacote_interface` para empacotar N abas) e
`src/engine/interface_template.html` (HTML/CSS/JS único, compartilhado por
qualquer estudo -- o mesmo arquivo que A usa, sem nenhuma cópia).

Cada setor pré-computa cenários de N só até `interface_export.
n_maximo_sensato(mascara_setor)` -- min(40, nº de tickers distintos que já
estiveram elegíveis naquele setor em algum trimestre) -- em vez de sempre
até 40: setores pequenos (ex. Petróleo, Gás e Biocombustíveis, com só 11
tickers distintos no período todo) não têm por que pré-computar N=12..40,
já que o motor nunca vai comprar mais do que os tickers existentes naquele
trimestre (mecanismo `min(n, disponível)` de `selection.
selecionar_aleatorio`, pré-existente -- ver DECISOES.md, decisão nº35). Ao
carregar essa aba, o slider de N no navegador já nasce limitado a esse
teto por setor (`ajustarControleN` em interface_template.html).

Uso: python src/scripts/B_build_interface.py
Saída: results/B_aleatorio_setorial/interface.html (autossuficiente) e
results/B_aleatorio_setorial/dados_interface.json (mesmo payload, para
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

from engine import data_io, interface_export, portfolio, selection, universe, valuation  # noqa: E402

CASE_DIR = REPO_ROOT / "cases" / "B_aleatorio_setorial"
RESULTS_DIR = REPO_ROOT / "results" / "B_aleatorio_setorial"


def main() -> None:
    cfg = yaml.safe_load((CASE_DIR / "config.yaml").read_text(encoding="utf-8"))
    setores = cfg["setores"]

    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    abas = []
    t_total0 = time.time()
    for i, setor in enumerate(setores, start=1):
        obter = functools.partial(universe.universo_elegivel_por_setor, setor_macro=setor)
        universos_setor = universe.construir_universos(painel, periodos, obter)
        mascara_setor = portfolio.construir_mascara_universo(
            dados, universos_setor, mascara_excluir=mascara_descontinuidade
        )

        teto = interface_export.n_maximo_sensato(mascara_setor)
        ns = list(range(1, teto + 1))

        # universo "disponível" (investível, sem exigir dado fundamentalista
        # utilizável) restrito a ESTE setor -- sem isso, o painel de
        # tickers de toda aba mostraria os ~470 tickers investíveis do
        # mercado inteiro (o padrão de exportar_dados_interface, correto
        # só para um estudo de 1 aba como A), e nunca encolheria entre
        # setores. Ver universe.universo_investivel_por_setor e
        # DECISOES.md, decisão nº36.
        disponivel_setor = {p: universe.universo_investivel_por_setor(p, setor) for p in periodos}
        mascara_disponivel_setor = interface_export.mascara_de_conjunto(dados, disponivel_setor)

        print(f"[{i}/{len(setores)}] {setor}: {len(ns)} cenários de N (teto={teto})...")
        t0 = time.time()
        payload = interface_export.exportar_dados_interface(
            painel=painel,
            periodos=periodos,
            mascara_universo=mascara_setor,
            selecionar=selection.selecionar_aleatorio,
            nome_estudo=f"B — {setor}",
            ns=ns,
            n_sims=cfg["n_sims"],
            seed_base=cfg["seed_base"],
            mascara_disponivel=mascara_disponivel_setor,
            motor_kwargs={"preco_marcacao": preco_marcacao},
        )
        print(f"    concluído em {time.time() - t0:.1f}s")

        abas.append({"chave": setor, "rotulo": setor, "payload": payload})

    print(f"\nTodos os setores concluídos em {time.time() - t_total0:.1f}s")

    pacote = interface_export.montar_pacote_interface(
        nome_estudo="B — Aleatório setorial",
        abas=abas,
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saida = RESULTS_DIR / "interface.html"
    interface_export.renderizar_html(pacote, saida)
    print(f"Interface gerada em {saida} ({saida.stat().st_size / 1024:.1f} KB)")

    interface_export.salvar_json(pacote, RESULTS_DIR / "dados_interface.json")


if __name__ == "__main__":
    main()
