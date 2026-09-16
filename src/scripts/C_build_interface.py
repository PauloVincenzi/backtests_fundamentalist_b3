"""Gera a interface interativa (painel de tickers + gráficos "ao vivo") do
Estudo C -- 2 abas, uma por bucket de estilo (Crescimento / Dividendos),
no mesmo template compartilhado por A e B (ver DECISOES.md, decisão
nº35, para o racional completo da arquitetura multi-aba, e decisão nº37
para o racional do próprio Estudo C).

Este script só faz a fiação específica do Estudo C (os 2 sub-universos de
bucket -- os mesmos objetos já usados em `C_build_notebook.py`). Toda a
lógica reaproveitável mora em `src/engine/interface_export.py` e
`src/engine/interface_template.html` (HTML/CSS/JS único, o mesmo arquivo
que A e B usam, sem nenhuma cópia).

Cada bucket pré-computa cenários de N só até `interface_export.
n_maximo_sensato(mascara_bucket)` -- na prática os dois buckets de C têm
bastante gente (234-261 tickers distintos no período todo), então o teto
sai em 40 para os dois, igual a A (ao contrário de B, onde vários setores
pequenos ficavam bem abaixo de 40).

**"Disponível mas não elegível" aqui é diferente de B**: em B, o
universo "disponível" de uma aba setorial é o universo investível restrito
àquele setor (`universe.universo_investivel_por_setor`) -- setor é um
atributo da empresa, independente de o dado fundamentalista estar
completo. Em C não existe essa noção: pertencer a um bucket **depende**
de `DIVIDEND_YIELD` estar disponível -- não há "essa empresa seria
Crescimento se o DY dela fosse conhecido" (ver DECISOES.md, decisão
nº37). Por isso aqui `mascara_disponivel` é o universo elegível de A
inteiro (`universe.universo_elegivel`, sem filtro de bucket) -- o painel
de uma aba mostra: elegível NESTE bucket (verde), elegível em A mas não
classificado neste bucket (hachurado -- inclui tanto "está no outro
bucket" quanto "DIVIDEND_YIELD ausente"), e indisponível em A (cinza).

Uso: python src/scripts/C_build_interface.py
Saída: results/C_crescimento_vs_dividendos/interface.html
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

from engine import data_io, interface_export, portfolio, selection, universe, valuation  # noqa: E402

CASE_DIR = REPO_ROOT / "cases" / "C_crescimento_vs_dividendos"
RESULTS_DIR = REPO_ROOT / "results" / "C_crescimento_vs_dividendos"


def main() -> None:
    cfg = yaml.safe_load((CASE_DIR / "config.yaml").read_text(encoding="utf-8"))
    buckets = cfg["buckets"]

    painel = data_io.load_painel()
    periodos = sorted(p for p in painel["periodo"].unique() if cfg["periodo_inicio"] <= p <= cfg["periodo_fim"])
    dados = portfolio.construir_dados_vetorizados(painel, periodos)

    # correção de descontinuidades de preço não explicadas (decisão nº56/57)
    eventos_descontinuidade = valuation.diagnosticar_descontinuidades_preco(dados)
    mascara_descontinuidade = portfolio.mascara_de_eventos(dados, eventos_descontinuidade)
    preco_marcacao = portfolio.neutralizar_preco_marcacao(dados, mascara_descontinuidade)

    # universo elegível de A (sem filtro de bucket) -- referência de
    # "disponível" para as duas abas, ver docstring do módulo.
    universos_a = universe.construir_universos(painel, periodos, universe.universo_elegivel)
    mascara_disponivel_a = portfolio.construir_mascara_universo(dados, universos_a)

    abas = []
    t_total0 = time.time()
    for i, bucket in enumerate(buckets, start=1):
        def obter(painel, periodo, bucket=bucket):
            return universe.universo_elegivel_por_bucket(painel, periodo, bucket)
        universos_bucket = universe.construir_universos(painel, periodos, obter)
        mascara_bucket = portfolio.construir_mascara_universo(
            dados, universos_bucket, mascara_excluir=mascara_descontinuidade
        )

        teto = interface_export.n_maximo_sensato(mascara_bucket)
        ns = list(range(1, teto + 1))

        print(f"[{i}/{len(buckets)}] {bucket}: {len(ns)} cenários de N (teto={teto})...")
        t0 = time.time()
        payload = interface_export.exportar_dados_interface(
            painel=painel,
            periodos=periodos,
            mascara_universo=mascara_bucket,
            selecionar=selection.selecionar_aleatorio,
            nome_estudo=f"C — {bucket}",
            ns=ns,
            n_sims=cfg["n_sims"],
            seed_base=cfg["seed_base"],
            mascara_disponivel=mascara_disponivel_a,
            motor_kwargs={"preco_marcacao": preco_marcacao},
        )
        print(f"    concluído em {time.time() - t0:.1f}s")

        abas.append({"chave": bucket, "rotulo": bucket, "payload": payload})

    print(f"\nTodos os buckets concluídos em {time.time() - t_total0:.1f}s")

    pacote = interface_export.montar_pacote_interface(
        nome_estudo="C — Crescimento vs. Dividendos",
        abas=abas,
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saida = RESULTS_DIR / "interface.html"
    interface_export.renderizar_html(pacote, saida)
    print(f"Interface gerada em {saida} ({saida.stat().st_size / 1024:.1f} KB)")

    interface_export.salvar_json(pacote, RESULTS_DIR / "dados_interface.json")


if __name__ == "__main__":
    main()
