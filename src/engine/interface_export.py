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

from typing import Callable

import numpy as np
import pandas as pd

from . import benchmarks, data_io, metrics, monte_carlo, portfolio

M_REFERENCIA = 1.0  # "valor por unidade de M" -- ver docstring do módulo


def mascara_de_conjunto(dados: portfolio.DadosPainelVetorizado, conjunto_por_periodo: dict) -> np.ndarray:
    """Converte um dict periodo -> conjunto de codigo_cvm numa máscara [T, K] (mesmo formato de portfolio.construir_mascara_universo, mas para um dict de conjuntos, não de DataFrames).

    Público (não `_`) desde a sessão 6, continuação (decisão nº36) -- passou
    a ser usado também por `B_build_interface.py` para montar a máscara de
    "disponível" por setor (ver `_estados_disponibilidade`), não só
    internamente por este módulo.
    """
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}
    T, K = len(dados.periodos), len(dados.tickers)
    mascara = np.zeros((T, K), dtype=bool)
    for t, periodo in enumerate(dados.periodos):
        idx = [ticker_pos[c] for c in conjunto_por_periodo.get(periodo, ()) if c in ticker_pos]
        mascara[t, idx] = True
    return mascara


def _estados_disponibilidade(
    dados: portfolio.DadosPainelVetorizado,
    mascara_elegivel: np.ndarray,
    mascara_disponivel: np.ndarray | None = None,
) -> np.ndarray:
    """
    Estado [T, K] de cada ticker em cada período, independente de N:
      0 = indisponível (não negociado/sem liquidez mínima naquele trimestre,
          dentro do universo de referência de "disponível" -- ver abaixo)
      1 = disponível mas não elegível (negociado, mas sem dado fundamentalista utilizável -- ver DECISOES.md, decisão nº19)
      2 = elegível (pode ser sorteado pelo motor)

    `mascara_disponivel` (opcional, [T, K] bool) é o universo de referência
    usado para o estado 1 -- por padrão (None), é o universo investível
    **de todo o mercado** (`data_io.load_universo_investivel_por_codigo_cvm`),
    correto para um estudo de 1 aba só como A. Para uma interface multi-aba
    como a do Estudo B, passar aqui o universo investível **restrito ao
    setor daquela aba** -- sem isso, o estado 1 de toda aba inclui os
    ~470 tickers investíveis do mercado inteiro (não só os do setor), o
    painel de tickers nunca encolhe entre abas, e o rótulo de contagem da
    aba fica igual para todos os setores -- bug real encontrado e
    corrigido ao smoke-testar a interface real do Estudo B, ver
    DECISOES.md, decisão nº36.
    """
    if mascara_disponivel is None:
        investivel_bruto = data_io.load_universo_investivel_por_codigo_cvm()
        mascara_disponivel = mascara_de_conjunto(dados, {p: investivel_bruto.get(p, frozenset()) for p in dados.periodos})
    estados = np.where(mascara_elegivel, 2, np.where(mascara_disponivel, 1, 0)).astype(np.int8)
    return estados


def _serie_para_lista(serie: pd.Series, casas: int = 6) -> list:
    return [None if pd.isna(v) else round(float(v), casas) for v in serie]


def _ns_checkpoint_composicao(ns: list[int], alvo: int = 6) -> list[int]:
    """
    Escolhe um subconjunto pequeno e uniformemente espaçado de `ns` (padrão
    ~6 valores, sempre incluindo o menor e o maior) para pré-computar a
    composição completa da carteira (ver `exportar_dados_interface`,
    parâmetro `ns_composicao`, e DECISOES.md, decisão nº52).

    Por quê não todos os `ns` (1 a 40): ao contrário de quota/valor (que só
    guardam 3 números por período por cenário de N), a composição guarda 1
    entrada por posição detida -- e um estudo que nunca vende (A-E, decisão
    nº1) acumula posições sem limite ao longo de 56-64 trimestres. Medido
    com dados reais do Estudo A: exportar a composição completa para os 40
    valores de N custaria ~7 MB só para 1 aba -- inviável para B (10 abas) e
    ainda pesado sem necessidade para os demais. Um pequeno conjunto de
    "checkpoints" (a interface usa o mais próximo do N escolhido no slider
    principal, ver `interface_script.js`) mantém o custo baixo (dezenas a
    poucas centenas de KB por aba) preservando a mesma interatividade visual
    percebida -- o usuário raramente precisa da composição exata em todos os
    40 valores de N, só de uma leitura representativa perto do N escolhido.
    """
    if len(ns) <= alvo:
        return list(ns)
    passo = (len(ns) - 1) / (alvo - 1)
    indices = sorted(set(round(i * passo) for i in range(alvo)))
    return [ns[i] for i in indices]


def exportar_dados_interface(
    painel: pd.DataFrame,
    periodos: list[str],
    mascara_universo: np.ndarray,
    selecionar,
    nome_estudo: str,
    ns: list[int] | None = None,
    n_sims: int = 500,
    seed_base: int = 42,
    mascara_disponivel: np.ndarray | None = None,
    remunerar_caixa_cdi: np.ndarray | None = None,
    rotulos_periodo: list | None = None,
    motor: Callable[..., portfolio.ResultadoSimulacao] = portfolio.simular_carteira,
    motor_kwargs: dict | None = None,
    ns_composicao: list[int] | None = None,
    deterministico: bool = False,
    mecanismo_carteira: str = "nunca_vende",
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
    mascara_disponivel : [T, K] bool, opcional -- repassado para
        `_estados_disponibilidade` (ver lá). Deixe `None` para um estudo
        de aba única (A: "disponível" = investível em todo o mercado);
        para uma aba de um estudo multi-aba (B: 1 por setor), passe aqui o
        universo investível restrito àquele setor -- ver
        `B_build_interface.py` e DECISOES.md, decisão nº36.
    remunerar_caixa_cdi : opcional, `[T]` -- repassado para
        `monte_carlo.rodar_monte_carlo` e para a simulação ilustrativa
        (ver `portfolio.simular_carteira`). Usado pelo Estudo D, onde o
        caixa ocioso nos trimestres "caro" rende CDI -- ver DECISOES.md,
        decisão nº39. `None` (padrão) preserva o comportamento de A/B/C.
    rotulos_periodo : opcional, lista alinhada a `periodos` (mesmo `len`).
        Cada item é `None` (sem rótulo especial naquele trimestre) ou um
        par `[texto, tom]`, `tom` em `"positivo"`/`"neutro"` (cor do badge
        na interface -- reaproveita `--cor-selecionado`/`--cor-parcial` já
        existentes, nenhuma cor nova). Genérico -- pensado para o Estudo D
        marcar cada trimestre como "Barato — comprando" / "Caro — só
        caixa (CDI)" (ver `D_build_interface.py`), mas qualquer estudo
        futuro pode reusar. `None` (padrão) = nenhum trimestre rotulado.
    motor, motor_kwargs : mesmo mecanismo de `monte_carlo.rodar_monte_carlo`
        (ver lá) -- qual função de simulação usar (`portfolio.simular_carteira`,
        o padrão, ou `portfolio.simular_carteira_rotativa` para o Estudo F)
        e seus kwargs extras (ex. `{"aliquota_ganho_capital": 0.15}`).
        **Generalizado na sessão em que F foi construído** (DECISOES.md,
        decisão nº49) -- antes disso a simulação ilustrativa desta função
        chamava `portfolio.simular_carteira` diretamente, hardcoded, o que
        teria exigido duplicar toda a função para F. `None`/padrão
        preserva o comportamento de A-E.
    ns_composicao : subconjunto de `ns` para o qual a composição completa
        da carteira (ticker + valor em R$ + % da carteira, por período) é
        pré-computada -- alimenta a seção "Composição da carteira" da
        interface (decisão nº52). Padrão `None` = `_ns_checkpoint_composicao(ns)`
        (~6 valores espaçados, não os 40 -- ver docstring dessa função para
        o porquê). Passar `ns` inteiro aqui é possível mas caro para um
        estudo que nunca vende (custo cresce com nº de posições acumuladas,
        não é limitado por N).
    deterministico : `True` para um estudo de seleção determinística (E,
        F -- toda simulação com a mesma seed produz a mesma carteira, não
        há distribuição Monte Carlo real) -- controla só o texto de aviso
        mostrado ao lado da composição ("esta é a carteira exata" vs. "esta
        é 1 simulação ilustrativa entre 500"). `False` (padrão, A-D) não
        muda nenhum cálculo, só a legenda.
    mecanismo_carteira : `"nunca_vende"` (padrão, A-E) ou `"rotativo"` (F)
        -- controla só o texto usado para rotular uma posição que
        desaparece de um período para o outro na composição ("saiu
        (deslistagem)" vs. "saiu (vendida na rotação)"). Não afeta nenhum
        cálculo -- o motor já decide isso sozinho (`motor`/`motor_kwargs`
        acima); este parâmetro só evita que a interface rotule uma venda
        deliberada de F como se fosse uma deslistagem.

    Retorna um dict pronto para `json.dumps` -- ver DECISOES.md, sessão
    6, decisão nº27 (e decisão nº52 para a seção de composição), para o
    schema completo comentado.
    """
    ns = list(ns) if ns is not None else list(range(1, 41))
    ns_composicao_set = set(ns_composicao) if ns_composicao is not None else set(_ns_checkpoint_composicao(ns))

    dados = portfolio.construir_dados_vetorizados(painel, periodos)
    ticker_pos = {t: i for i, t in enumerate(dados.tickers)}

    estados = _estados_disponibilidade(dados, mascara_universo, mascara_disponivel)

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
    extras = motor_kwargs or {}
    cenarios_n = {}
    for n in ns:
        mc = monte_carlo.rodar_monte_carlo(
            dados, mascara_universo, selecionar, n=n, m=M_REFERENCIA, n_sims=n_sims, seed_base=seed_base,
            remunerar_caixa_cdi=remunerar_caixa_cdi, motor=motor, motor_kwargs=motor_kwargs,
        )
        quotas_mc = metrics.indice_quota_monte_carlo(mc)
        dist_quota = metrics.agregar_distribuicao_larga(quotas_mc)
        dist_valor = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")

        guardar_composicao = n in ns_composicao_set
        ilustrativa = motor(
            dados, mascara_universo, selecionar, n=n, m=M_REFERENCIA, seed=seed_base,
            guardar_holdings=guardar_composicao,
            remunerar_caixa_cdi=remunerar_caixa_cdi, **extras,
        )
        selecionados_por_periodo = []
        for periodo in periodos:
            codigos = ilustrativa.selecionados_por_periodo.get(periodo, [])
            posicoes = [pos_exportada[ticker_pos[c]] for c in codigos if ticker_pos.get(c) in pos_exportada]
            selecionados_por_periodo.append(posicoes)

        cenario = {
            "quota_p10": _serie_para_lista(dist_quota["p10"]),
            "quota_mediana": _serie_para_lista(dist_quota["mediana"]),
            "quota_p90": _serie_para_lista(dist_quota["p90"]),
            "valor_por_unidade_m_p10": _serie_para_lista(dist_valor["p10"]),
            "valor_por_unidade_m_mediana": _serie_para_lista(dist_valor["mediana"]),
            "valor_por_unidade_m_p90": _serie_para_lista(dist_valor["p90"]),
            "selecionados": selecionados_por_periodo,
        }

        if guardar_composicao:
            # composição completa da carteira ilustrativa, por período --
            # ver DECISOES.md, decisão nº52. Cada item é
            # [posicao_ticker_exportada, valor_por_unidade_m, percentual_0_100],
            # já ordenado por valor decrescente (a interface não precisa
            # reordenar). `valor_por_unidade_m` segue a mesma convenção do
            # resto do payload (M=1; a interface multiplica pelo M real) --
            # o sistema é exatamente linear em M (ver docstring do módulo),
            # então o percentual não muda com M e não precisa ser recalculado
            # no navegador.
            #
            # Posições que SAEM da carteira entre um período e o próximo
            # (venda por rotação ou deslistagem) são exportadas à parte, em
            # `saidas` -- ver DECISOES.md, decisão nº53. Cada item usa a
            # MESMA cotação `preco_t` deste período (nunca a do período
            # anterior): valor = unidades detidas no período anterior ×
            # cotação atual, exatamente a fórmula pedida pelo usuário e
            # consistente com o que o motor de fato realiza numa venda por
            # rotação (`portfolio.simular_carteira_rotativa`, `valor_venda =
            # holdings[i] * preco_t[i]`) -- e com a decisão nº2 (deslistagem
            # = perda total) no mecanismo "nunca vende", onde `preco_t` do
            # ticker deslistado já é 0 por construção
            # (`construir_dados_vetorizados` zera o preço fora do bloco
            # "presente"), então `valor` sai naturalmente como 0 sem
            # nenhuma lógica condicional adicional aqui.
            composicao_por_periodo = []
            saidas_por_periodo = []
            holdings_anterior: dict[str, float] = {}
            for t, periodo in enumerate(periodos):
                holdings_periodo = ilustrativa.holdings_por_periodo.get(periodo, {})
                preco_t = dados.preco[t]

                itens = []
                valor_total = 0.0
                for codigo, unidades in holdings_periodo.items():
                    idx_original = ticker_pos.get(codigo)
                    if idx_original is None or idx_original not in pos_exportada:
                        continue
                    valor_ref = float(unidades) * float(preco_t[idx_original])
                    if valor_ref <= 0:
                        continue
                    itens.append((pos_exportada[idx_original], valor_ref))
                    valor_total += valor_ref
                itens.sort(key=lambda par: -par[1])
                if valor_total > 0:
                    composicao_por_periodo.append(
                        [[pos, round(v, 6), round(v / valor_total * 100, 4)] for pos, v in itens]
                    )
                else:
                    composicao_por_periodo.append([])

                # saídas: tickers que a carteira detinha no período anterior
                # e não detém mais neste. `%` usa como base a carteira
                # inteira do período anterior revalorizada em `preco_t`
                # (mesma cotação do valor de saída) -- representa o peso da
                # posição vendida imediatamente antes do rebalanceamento
                # deste trimestre, numa base de preço consistente com o
                # valor mostrado ao lado (em vez do peso obsoleto, calculado
                # com a cotação do trimestre anterior).
                codigos_saida = [c for c in holdings_anterior if c not in holdings_periodo]
                saida_valores = []
                for codigo in codigos_saida:
                    idx_original = ticker_pos.get(codigo)
                    if idx_original is None or idx_original not in pos_exportada:
                        continue
                    valor_saida = float(holdings_anterior[codigo]) * float(preco_t[idx_original])
                    saida_valores.append((pos_exportada[idx_original], valor_saida))
                total_anterior_revalorizado = 0.0
                for codigo, unidades_anteriores in holdings_anterior.items():
                    idx_original = ticker_pos.get(codigo)
                    if idx_original is None:
                        continue
                    total_anterior_revalorizado += float(unidades_anteriores) * float(preco_t[idx_original])
                saida_valores.sort(key=lambda par: -par[1])
                if total_anterior_revalorizado > 0:
                    saidas_por_periodo.append(
                        [
                            [pos, round(v, 6), round(v / total_anterior_revalorizado * 100, 4)]
                            for pos, v in saida_valores
                        ]
                    )
                else:
                    saidas_por_periodo.append([[pos, round(v, 6), 0.0] for pos, v in saida_valores])

                holdings_anterior = holdings_periodo

            cenario["composicao"] = composicao_por_periodo
            cenario["saidas"] = saidas_por_periodo

        cenarios_n[str(n)] = cenario

    return {
        "estudo": nome_estudo,
        "periodos": list(periodos),
        "rotulos_periodo": list(rotulos_periodo) if rotulos_periodo is not None else [None] * len(periodos),
        "tickers": tickers_export,
        "estados": estados_export,
        "benchmarks": payload_benchmarks,
        "cenarios_n": cenarios_n,
        "meta": {
            "m_referencia": M_REFERENCIA,
            "n_sims": n_sims,
            "seed_base": seed_base,
            "ns_disponiveis": ns,
            "ns_composicao": sorted(ns_composicao_set),
            "deterministico": bool(deterministico),
            "mecanismo_carteira": mecanismo_carteira,
        },
    }


def n_maximo_sensato(mascara_universo: np.ndarray, teto_global: int = 40) -> int:
    """
    Quantos valores de N vale a pena pré-computar para um (sub-)universo.

    Pedir ao motor N maior que o universo elegível nunca quebra --
    `selection.selecionar_aleatorio` já sorteia
    `min(n, len(idx_disponiveis))` desde a primeira versão do motor (não é
    uma mudança desta sessão, ver DECISOES.md, decisão nº35). Mas pré-computar
    cenários de N muito além do total de tickers que **algum dia** foram
    elegíveis nesse universo é desperdício puro: o cenário N=35 de um setor
    que nunca teve mais que 11 tickers elegíveis ao mesmo tempo produz
    exatamente a mesma seleção (e a mesma distribuição) do cenário N=11 --
    o motor já limita internamente. Esta função devolve o teto certo para
    `ns` em `exportar_dados_interface`: o menor entre o teto global da
    interface (40, decisão nº32) e o nº de tickers distintos que estiveram
    elegíveis em pelo menos um período desse universo.
    """
    n_elegivel_total = int(mascara_universo.any(axis=0).sum())
    return max(1, min(teto_global, n_elegivel_total))


def montar_pacote_interface(nome_estudo: str, abas: list[dict]) -> dict:
    """
    Empacota 1 ou mais payloads de `exportar_dados_interface` num único
    pacote consumido pela interface (`interface_template.html`).

    `abas`: lista de `{"chave": str, "rotulo": str, "payload": dict}` --
    `payload` é exatamente o retorno de `exportar_dados_interface` para
    aquele recorte (o estudo inteiro, no caso de A; um setor, no caso de
    B; um bucket, no caso de C). Um estudo com 1 backtest só (A) gera uma
    lista de 1 aba -- a interface trata os dois casos de forma idêntica,
    só esconde a barra de abas quando há 1 só (ver DECISOES.md, decisão
    nº35).

    Desde o Estudo E (decisão nº43), uma aba pode ser **pendente** em vez
    de ter `payload`: `{"chave": str, "rotulo": str, "pendente": {"motivo": str}}`
    -- usado para uma métrica cujo backtest não foi implementado por
    falta de dado externo (ver decisão nº42/43). A interface mostra essa
    aba na barra (com um estilo tracejado distinto) mas, ao selecioná-la,
    esconde os controles/gráficos/painel de tickers normais e mostra só
    o texto do motivo -- nenhuma simulação é fingida.
    """
    saida = []
    for aba in abas:
        if "pendente" in aba:
            saida.append({"chave": aba["chave"], "rotulo": aba["rotulo"], "pendente": aba["pendente"]})
        else:
            saida.append(
                {
                    "chave": aba["chave"],
                    "rotulo": aba["rotulo"],
                    "n_universo_total": len(aba["payload"]["tickers"]),
                    "dados": aba["payload"],
                }
            )
    return {"estudo": nome_estudo, "abas": saida}


def salvar_json(payload: dict, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))


_TEMPLATE_PADRAO = Path(__file__).resolve().parent / "interface_template.html"
_SCRIPT_PADRAO = Path(__file__).resolve().parent / "interface_script.js"
_ESTILO_PADRAO = Path(__file__).resolve().parent / "interface_style.css"


def renderizar_html(
    payload: dict,
    caminho_saida: Path,
    template: Path | None = None,
    script: Path | None = None,
    estilo: Path | None = None,
) -> None:
    """
    Injeta `payload` no template HTML + o CSS e o JS da interface
    interativa e escreve a página final, autossuficiente (1 único arquivo
    -- pode ser aberta direto no navegador ou publicada via Artifact).

    O template (`interface_template.html`), o script (`interface_script.js`)
    e a folha de estilo (`interface_style.css`, os três ao lado deste
    módulo) são **compartilhados por qualquer estudo** -- não existe um
    HTML/CSS/JS por `cases/<estudo>/`. Quem muda de um estudo para outro é
    só o `payload` (gerado por `exportar_dados_interface`); o HTML/CSS/JS
    em si nunca precisa ser tocado por um novo estudo. Ver DECISOES.md,
    sessão 6, decisão nº27.

    **Desde a decisão nº52**: o JS deixou de ficar embutido dentro de
    `interface_template.html` e passou a viver em `interface_script.js`,
    um arquivo próprio. **Desde a decisão nº54**: o mesmo valendo para o
    CSS, agora em `interface_style.css` -- completando a separação
    estrutura (`.html`) / comportamento (`.js`) / aparência (`.css`) em
    três arquivos de verdade, cada um com realce de sintaxe e diff de
    `git` próprios. Isso **não muda nada para quem abre a página**:
    `renderizar_html` sempre inlina o conteúdo de `interface_script.js` e
    de `interface_style.css` de volta dentro de tags `<script>`/`<style>`
    no HTML final -- a saída continua sendo 1 único arquivo autossuficiente,
    exatamente como antes. Separar em arquivos próprios só ajuda quem edita
    o motor, não muda a experiência visual/interativa de quem usa a
    interface -- ver DECISOES.md, decisões nº52 e nº54, para a discussão
    completa (inclusive por que isso NÃO é a mesma coisa que "mais
    arquivos deixam a interface melhor" -- o que de fato melhora a
    experiência são os ajustes de conforto de leitura feitos dentro do
    novo `interface_style.css`, não a separação de arquivo em si).
    """
    caminho_template = template or _TEMPLATE_PADRAO
    caminho_script = script or _SCRIPT_PADRAO
    caminho_estilo = estilo or _ESTILO_PADRAO
    tpl = caminho_template.read_text(encoding="utf-8")
    if "__DADOS_JSON__" not in tpl:
        raise ValueError(f"placeholder __DADOS_JSON__ não encontrado em {caminho_template}")
    if "__SCRIPT_JS__" not in tpl:
        raise ValueError(f"placeholder __SCRIPT_JS__ não encontrado em {caminho_template}")
    if "__ESTILO_CSS__" not in tpl:
        raise ValueError(f"placeholder __ESTILO_CSS__ não encontrado em {caminho_template}")

    script_js = caminho_script.read_text(encoding="utf-8")
    estilo_css = caminho_estilo.read_text(encoding="utf-8")

    dados_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # evita que um valor textual contendo "</script>" feche a tag prematuramente
    dados_json = dados_json.replace("</script>", "<\\/script>")

    # <title> por estudo -- o template é compartilhado (1 arquivo para
    # todos os estudos), então sem isso A e B publicavam com o mesmo
    # título "Explorador de Backtest B3" e ficavam indistinguíveis na
    # galeria de Artifacts. `payload["estudo"]` é algo como "A — Baseline
    # aleatório" ou "B — Aleatório setorial"; usamos só a letra.
    letra_estudo = str(payload.get("estudo", "")).strip()[:1] or "?"
    titulo = f"Explorador B3 — Estudo {letra_estudo}"
    final = tpl.replace("__TITULO__", titulo)
    final = final.replace("__DADOS_JSON__", dados_json)
    final = final.replace("__SCRIPT_JS__", script_js)
    final = final.replace("__ESTILO_CSS__", estilo_css)
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    caminho_saida.write_text(final, encoding="utf-8")
