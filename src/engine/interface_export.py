"""
Gera o pacote de dados (um único JSON compacto) que alimenta a interface
visual interativa (ver `cases/*/interface/`) — a "janela iterativa e
expositiva" pedida na sessão 6 (ver DECISOES.md).

Este módulo **não duplica nenhuma lógica do motor**: só chama
`portfolio`/`monte_carlo`/`metrics`/`benchmarks` (as mesmas funções já
usadas pelos notebooks) e serializa o resultado. Reaproveitável por
qualquer estudo — quem chama passa a própria máscara de universo do
estudo (`mascara_universo`, já calculada como em qualquer notebook de
`cases/`).

## Por que dá para ter N "ao vivo" e M "ao vivo" sem servidor

Duas propriedades do motor (`portfolio.simular_carteira`), verificadas
por inspeção do código e confirmadas numericamente antes desta função
existir (ver DECISOES.md, sessão 6, decisão nº26), tornam isso possível
sem reimplementar o motor em JavaScript:

1. **A seleção de tickers depende só de N (e do seed), nunca de M** — o
   valor de M não entra em `selection.selecionar_aleatorio`. Por isso
   basta pré-computar os 40 valores possíveis de N (1 a 40 -- ver
   DECISOES.md, decisão nº32) uma única vez; trocar N no navegador é só
   trocar qual cenário pré-computado é exibido.
2. **O sistema é linear em M** — dobrar M dobra exatamente
   `valor_carteira` em todo período, e o retorno percentual (índice de
   quota) não muda nada. Por isso cada cenário de N é exportado com o
   valor da carteira calculado para **M = 1** (`valor_por_unidade_m`);
   o navegador reconstrói o valor em R$ de qualquer M real só
   multiplicando -- sem rodar Python de novo.

O resultado: N (as 40 opções inteiras) e M (qualquer valor real) ficam
totalmente interativos no navegador, sem backend, sem duplicar o motor.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import benchmarks, data_io, metrics, monte_carlo, portfolio

M_REFERENCIA = 1.0  # "valor por unidade de M" -- ver docstring do módulo


def _mascara_de_conjunto(dados: portfolio.DadosPainelVetorizado, conjunto_por_periodo: dict) -> np.ndarray:
    """Converte um dict periodo -> conjunto de codigo_cvm numa máscara [T, K] (mesmo formato de portfolio.construir_mascara_universo, mas para um dict de conjuntos, não de DataFrames)."""
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}
    T, K = len(dados.periodos), len(dados.tickers)
    mascara = np.zeros((T, K), dtype=bool)
    for t, periodo in enumerate(dados.periodos):
        idx = [ticker_pos[c] for c in conjunto_por_periodo.get(periodo, ()) if c in ticker_pos]
        mascara[t, idx] = True
    return mascara


def _estados_disponibilidade(
    dados: portfolio.DadosPainelVetorizado, mascara_elegivel: np.ndarray
) -> np.ndarray:
    """
    Estado [T, K] de cada ticker em cada período, independente de N:
      0 = indisponível (não negociado/sem liquidez mínima naquele trimestre)
      1 = disponível mas não elegível (negociado, mas sem dado fundamentalista utilizável -- ver DECISOES.md, decisão nº19)
      2 = elegível (pode ser sorteado pelo motor)
    """
    investivel_bruto = data_io.load_universo_investivel_por_codigo_cvm()
    mascara_investivel = _mascara_de_conjunto(dados, {p: investivel_bruto.get(p, frozenset()) for p in dados.periodos})
    estados = np.where(mascara_elegivel, 2, np.where(mascara_investivel, 1, 0)).astype(np.int8)
    return estados


def _serie_para_lista(serie: pd.Series, casas: int = 6) -> list:
    return [None if pd.isna(v) else round(float(v), casas) for v in serie]


def exportar_dados_interface(
    painel: pd.DataFrame,
    periodos: list[str],
    mascara_universo: np.ndarray,
    selecionar,
    nome_estudo: str,
    ns: list[int] | None = None,
    n_sims: int = 500,
    seed_base: int = 42,
) -> dict:
    """
    Monta o payload completo para a interface interativa de um estudo.

    Parâmetros
    ----------
    painel, periodos : como em qualquer notebook de `cases/`.
    mascara_universo : [T, K] bool -- a máscara de elegibilidade do
        estudo (a mesma usada em `monte_carlo.rodar_monte_carlo`).
    selecionar : regra de seleção do estudo (`selection.selecionar_*`).
    nome_estudo : rótulo (ex. "A — Baseline aleatório").
    ns : valores de N a pré-computar (padrão: 1 a 40 -- ver DECISOES.md,
        decisão nº32; cada valor extra de N custa uma rodada inteira de
        500 simulações Monte Carlo, então mudar este intervalo tem custo
        de geração linear no tamanho do intervalo).
    n_sims, seed_base : mesmos parâmetros de sempre (500 / 42).

    Retorna um dict pronto para `json.dumps` -- ver DECISOES.md, sessão
    6, decisão nº27, para o schema completo comentado.
    """
    ns = list(ns) if ns is not None else list(range(1, 41))

    dados = portfolio.construir_dados_vetorizados(painel, periodos)
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}

    estados = _estados_disponibilidade(dados, mascara_universo)

    # só exportamos tickers que aparecem em algum estado >= 1 (investível)
    # em algum momento -- omitir os que nunca existiram nesse recorte
    # economiza espaço sem perder nenhuma informação visível na interface.
    aparece = (estados >= 1).any(axis=0)
    indices_exportados = np.flatnonzero(aparece)

    mapa_setor = data_io.build_codigo_cvm_to_setor_macro()
    mapa_ticker = data_io.build_codigo_cvm_to_ticker()

    tickers_export = []
    pos_exportada = {}  # codigo_cvm_original_idx -> posição no array exportado
    for nova_pos, idx_original in enumerate(indices_exportados):
        codigo = dados.tickers[idx_original]
        pos_exportada[idx_original] = nova_pos
        tickers_export.append(
            {
                "codigo_cvm": codigo,
                "ticker": mapa_ticker.get(codigo, codigo),
                "setor": mapa_setor.get(codigo, "Não Classificado"),
            }
        )

    estados_export = estados[:, indices_exportados].tolist()  # [T][K_export] de 0/1/2

    # --- benchmarks, na mesma unidade M=1 usada pelos cenários de N ---
    cdi_ret = benchmarks.retorno_trimestral_cdi().reindex(periodos)
    quota_cdi = (1 + cdi_ret).cumprod()
    valor_cdi_unitario = metrics.valor_com_aportes(cdi_ret, M_REFERENCIA, periodos)
    try:
        ibov_ret = benchmarks.retorno_trimestral_ibovespa().reindex(periodos)
        quota_ibov = (1 + ibov_ret).cumprod()
        valor_ibov_unitario = metrics.valor_com_aportes(ibov_ret, M_REFERENCIA, periodos)
    except FileNotFoundError:
        quota_ibov = None
        valor_ibov_unitario = None

    payload_benchmarks = {
        "cdi": {"quota": _serie_para_lista(quota_cdi), "valor_por_unidade_m": _serie_para_lista(valor_cdi_unitario)},
    }
    if quota_ibov is not None:
        payload_benchmarks["ibovespa"] = {
            "quota": _serie_para_lista(quota_ibov),
            "valor_por_unidade_m": _serie_para_lista(valor_ibov_unitario),
        }

    # --- um cenário por N: distribuição Monte Carlo (M=1) + seleção ilustrativa ---
    cenarios_n = {}
    for n in ns:
        mc = monte_carlo.rodar_monte_carlo(
            dados, mascara_universo, selecionar, n=n, m=M_REFERENCIA, n_sims=n_sims, seed_base=seed_base
        )
        quotas_mc = metrics.indice_quota_monte_carlo(mc)
        dist_quota = metrics.agregar_distribuicao_larga(quotas_mc)
        dist_valor = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")

        ilustrativa = portfolio.simular_carteira(
            dados, mascara_universo, selecionar, n=n, m=M_REFERENCIA, seed=seed_base, guardar_holdings=False
        )
        selecionados_por_periodo = []
        for periodo in periodos:
            codigos = ilustrativa.selecionados_por_periodo.get(periodo, [])
            posicoes = [pos_exportada[ticker_pos[c]] for c in codigos if ticker_pos.get(c) in pos_exportada]
            selecionados_por_periodo.append(posicoes)

        cenarios_n[str(n)] = {
            "quota_p10": _serie_para_lista(dist_quota["p10"]),
            "quota_mediana": _serie_para_lista(dist_quota["mediana"]),
            "quota_p90": _serie_para_lista(dist_quota["p90"]),
            "valor_por_unidade_m_p10": _serie_para_lista(dist_valor["p10"]),
            "valor_por_unidade_m_mediana": _serie_para_lista(dist_valor["mediana"]),
            "valor_por_unidade_m_p90": _serie_para_lista(dist_valor["p90"]),
            "selecionados": selecionados_por_periodo,
        }

    return {
        "estudo": nome_estudo,
        "periodos": list(periodos),
        "tickers": tickers_export,
        "estados": estados_export,
        "benchmarks": payload_benchmarks,
        "cenarios_n": cenarios_n,
        "meta": {
            "m_referencia": M_REFERENCIA,
            "n_sims": n_sims,
            "seed_base": seed_base,
            "ns_disponiveis": ns,
        },
    }


def salvar_json(payload: dict, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))


_TEMPLATE_PADRAO = Path(__file__).resolve().parent / "interface_template.html"


def renderizar_html(payload: dict, caminho_saida: Path, template: Path | None = None) -> None:
    """
    Injeta `payload` no template HTML/CSS/JS único da interface interativa
    e escreve a página final, autossuficiente (pode ser aberta direto no
    navegador ou publicada via Artifact).

    O template (`interface_template.html`, ao lado deste módulo) é
    **compartilhado por qualquer estudo** -- não existe um HTML por
    `cases/<estudo>/`. Quem muda de um estudo para outro é só o `payload`
    (gerado por `exportar_dados_interface`); o HTML/CSS/JS em si nunca
    precisa ser tocado por um novo estudo. Ver DECISOES.md, sessão 6,
    decisão nº27.
    """
    caminho_template = template or _TEMPLATE_PADRAO
    tpl = caminho_template.read_text(encoding="utf-8")
    if "__DADOS_JSON__" not in tpl:
        raise ValueError(f"placeholder __DADOS_JSON__ não encontrado em {caminho_template}")

    dados_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # evita que um valor textual contendo "</script>" feche a tag prematuramente
    dados_json = dados_json.replace("</script>", "<\\/script>")

    final = tpl.replace("__DADOS_JSON__", dados_json)
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    caminho_saida.write_text(final, encoding="utf-8")
