"""
Runner de estudo (decisões nº149, nº160 e nº168).

Um estudo é uma letra (A, B, ...) com variantes internas (os setores de B, os
buckets de C, as métricas de E...) rodadas nos 12 cenários: frequência das
rodadas (M, Q) × tratamento do dividendo (nenhum, acao, carteira) × custo
(bruto, corretagem — nº190), e, nos com corretagem, nos 4 aportes anuais da
grade (nº219). Os cenários são dimensões do config, nunca estudos separados.
No cenário com corretagem, o CDI e o Ibovespa são as réguas investíveis, com
o custo que a pessoa física pagava para ter cada uma (nº219).

Tudo o que é comum aos estudos vive aqui, uma vez: o contexto (universo,
mercado, métricas, benchmarks), a execução de cada variante em cada cenário
(Monte Carlo + simulação ilustrativa), as tabelas (resumo, vitórias em blocos,
robustez) e a exportação. O que é de cada estudo é a lista de variantes,
montada a partir do `config.yaml` (`variantes_do_estudo`) — o notebook e o
exportador chamam a mesma função, então rodam a mesma coisa.

Todo estudo que não é o A leva junto a variante de referência `A_ref`
(aleatório no universo inteiro, mesma janela, mesmos cenários): o excesso sobre
o aleatório é a comparação de primeira classe (D12, decisão nº157). Todo estudo
com o motor rotativo leva também `ROT_ref` (decisão nº181): o mesmo motor, o
mesmo N, o mesmo imposto e a mesma regra de venda do estudo, com a ordem do
ranking sorteada a cada rodada — a régua que separa o valor do sinal do efeito
mecânico de girar a carteira. O G (nº220) leva ainda o F na mesma métrica
(`F_<métrica>`, a regra de venda do F), para G − F no mesmo dado. O H (nº224)
usa o motor de tese e leva, por variante, o aleatório com a mesma regra de
caixa (`CX_<variante>`) e, como comparação quant, as 8 métricas do E, do F e
do G rodadas na janela dele (`QE_`, `QF_`, `QG_`). O I (nº230, nº232) usa o
mesmo motor sobre o valor justo combinado, com a `CX_` de cada variante de
seleção e, como referências fora das famílias, o núcleo do H (`H_`) e o H_ord
(`HORD_`, o núcleo do H com a ordem dos cenários exigida na compra). O J (nº244) sorteia entre as empresas
aprovadas por um critério absoluto de qualidade, no motor de tese (vende ao perder a aprovação) e no motor do A
(`<estratégia>_NUNCA`), com a `CX_` de cada simulação no grupo avaliável e, como referências, o núcleo do H (`H_`) e o
I principal (`I_`). O K (nº249) compra pela margem do I dentro das aprovadas no QMJ, com a `CX_K`, o I e o J como
réguas. O P (nº272) usa o mesmo motor com a alocação 1/n e nunca vende por regra, com a `CX_P` e a `QN_P` (a qualidade
sem preço com a mesma agenda) e o K rodado dentro dele (`K_REF`).

No cenário com corretagem, o caixa das estratégias paga o carregamento do CDI investível, a mesma régua (nº298). O
resultado de um estudo fica gravado com a chave do config, das variantes, dos cenários, da base, do motor, do dado e
das versões das bibliotecas (`rodar_ou_ler_estudo`, nº249, nº298): o notebook lê o que a exportação gravou.
"""
from __future__ import annotations

import dataclasses
import functools
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from . import (benchmarks, config as config_mod, custos, data_io, deslistagem, metrics, monte_carlo, portfolio,
               qualidade as qualidade_mod, robustez, selection, tese, timing, universe, valor_justo, valuation)

PERIODOS_POR_ANO = 12  # a marcação é sempre mensal (nº149)
NS_INTERFACE = [1, 2, 3, 5, 7, 10, 15, 20, 30, 40]  # grade de N da interface (D13, decisão nº167)
CHAVE_REFERENCIA = "A_ref"
CHAVE_ROTACAO = "ROT_ref"  # rotação com ranking sorteado, a régua do F (nº181)
CHAVES_REFERENCIA = ("A", CHAVE_REFERENCIA, CHAVE_ROTACAO)
PREFIXO_F = "F_"  # nº220: o F na mesma métrica, régua do G
FAMILIA_REFERENCIA_F = "referencia_F"
PREFIXO_CX = "CX_"  # nº224: o aleatório com a mesma regra de caixa da variante do H
FAMILIA_REFERENCIA_CX = "referencia_cx"
FAMILIA_REFERENCIA_QUANT = "referencia_quant"  # nº224: E, F e G rodados dentro do H
PREFIXOS_QUANT = {"E": "QE_", "F": "QF_", "G": "QG_"}
REFERENCIA_CX = "Aleatório com a mesma regra de caixa"
SUFIXO_OTIMISTA = "_OTIM"
SUFIXO_BETA = "_BETA"
# Estudo I (nº230, nº232): as variantes de seleção e as referências do H dentro dele
CHAVES_SELECAO = {"com_confianca": "COM_CONFIANCA", "sem_confianca": "SEM_CONFIANCA"}
ROTULOS_SELECAO = {"com_confianca": "Com confiança", "sem_confianca": "Sem confiança"}
PREFIXO_H = "H_"
PREFIXO_H_ORD = "HORD_"
FAMILIA_REFERENCIA_H = "referencia_h"
FAMILIA_REFERENCIA_H_ORD = "referencia_h_ord"
# Estudo J (nº244): as famílias das duas regras, a variante "nunca vende" e o I como referência
FAMILIA_QUALIDADE = "qualidade"
FAMILIA_NUNCA_VENDE = "nunca_vende"
SUFIXO_NUNCA = "_NUNCA"
PREFIXO_I = "I_"
FAMILIA_REFERENCIA_I = "referencia_i"
REGRAS_J = ("principal", "nunca_vende")
# o K (nº249): o valor justo do I só entre as aprovadas no QMJ do J
CHAVE_K = "K"
FAMILIA_QUALIDADE_VALOR = "qualidade_valor"
PREFIXO_J = "J_"
FAMILIA_REFERENCIA_J = "referencia_j"
REFERENCIA_I_PRINCIPAL = "I principal"
REFERENCIA_J_PRINCIPAL = "J principal"
# o P (nº272): o proprietário — a entrada do K, nunca vende, alocação 1/n; a variante P ≤ V_base,I; as réguas com a
# agenda dele (a CX no grupo do K e a qualidade sem preço entre as aprovadas) e o K rodado dentro dele
CHAVE_P = "P"
ENTRADAS_P = {"conservador": CHAVE_P, "base": CHAVE_P + "_BASE"}
FAMILIAS_P = {"conservador": "proprietario", "base": "proprietario_variante"}
PREFIXO_QN = "QN_"
FAMILIA_REFERENCIA_QUALIDADE = "referencia_qualidade"
REFERENCIA_QUALIDADE = "Qualidade sem preço"
CHAVE_K_REF = "K_REF"
FAMILIA_REFERENCIA_K = "referencia_k"


def eh_referencia(v) -> bool:
    """Régua do estudo (A_ref, ROT_ref, o F dentro do G), não variante testada."""
    return v.familia.startswith("referencia")


# ---------------------------------------------------------------------------
# Contexto: o que é calculado uma vez por estudo e compartilhado pelos cenários
# ---------------------------------------------------------------------------


@dataclass
class Contexto:
    cfg: config_mod.ConfigBacktest
    universo: universe.Universo
    mercado: portfolio.Mercado
    periodos: list[str]
    inicio_metricas: str
    _dados: dict = field(default_factory=dict)
    _metricas: pd.DataFrame | None = None
    _insumos: pd.DataFrame | None = None
    _buckets: pd.Series | None = None
    _spread: pd.DataFrame | None = None
    _valor_justo: dict = field(default_factory=dict)  # H (nº224): beta (bool) -> valor_justo.ValoresJustos
    _agendas: dict = field(default_factory=dict)  # H: a trajetória de cada variante, para a CX_ref copiar
    _valor_combinado: dict = field(default_factory=dict)  # I (nº230): (mínimo, limite de D, limite de L) -> ValorCombinado
    _qualidade: dict = field(default_factory=dict)  # J (nº244): "avaliacao", "sinais" e "insumos"

    @property
    def tickers(self) -> list[str]:
        return self.mercado.tickers

    def dados(self, tratamento: str) -> portfolio.DadosPainelVetorizado:
        if tratamento not in self._dados:
            eventos = deslistagem.carregar_eventos() if self.cfg.eventos_societarios == "migrar" else None  # nº280
            d = portfolio.construir_dados_vetorizados(self.mercado, self.periodos[0], tratamento, self.cfg.deslistagem,
                                                      eventos=eventos)
            assert d.periodos[-1] == self.periodos[-1]
            if self.cfg.extra.get("neutralizar_saltos"):  # sensibilidade, nunca o padrão (nº172)
                d, _ = portfolio.neutralizar_saltos(d, float(self.cfg.extra.get("limiar_salto", portfolio.LIMIAR_SALTO_SENSIBILIDADE)))
            self._dados[tratamento] = d
        return self._dados[tratamento]

    def mascara(self, apenas_escolhidos: bool = True, filtro=None) -> np.ndarray:
        f = None if filtro is None else (lambda painel: filtro(self, painel))
        return universe.mascara_universo(self.universo, self.tickers, self.periodos, apenas_escolhidos=apenas_escolhidos, filtro=f)

    def cdi(self) -> pd.Series:
        return benchmarks.retorno_cdi("M").reindex(self.periodos)

    def ibovespa(self) -> pd.Series:
        return benchmarks.retorno_ibovespa("M").reindex(self.periodos)

    def insumos(self) -> pd.DataFrame:
        if self._insumos is None:
            p = self.universo.painel
            linhas = p[p["MES"] >= self.inicio_metricas][["MES", "TICKER"]]
            base = data_io.load_base_final(valuation.COLUNAS_BASE, inicio=self.inicio_metricas, fim=self.cfg.periodo_fim)
            base = base.merge(linhas.rename(columns={"TICKER": "TICKER_ECONOMATICA"}), on=["MES", "TICKER_ECONOMATICA"])
            dy = valuation.dividend_yield_12m(self.mercado)
            la = valuation.lucro_um_ano_antes(data_io.load_demonstrativos(["Net Income__12m"]))
            self._insumos = valuation.preparar_insumos(base, dy, la)
        return self._insumos

    def escolhidos(self) -> pd.Series:
        """Bool por (MES, TICKER): a classe escolhida da empresa no mês (nº150)."""
        p = self.universo.painel
        return p.set_index(["MES", "TICKER"])["ESCOLHIDO"]

    def metricas(self) -> pd.DataFrame:
        if self._metricas is None:
            cdi_a = benchmarks.cdi_anualizado("M")
            self._metricas = valuation.calcular_todas_as_metricas(self.insumos(), cdi_a, mascara_ke=self.escolhidos())
        return self._metricas

    def metricas_sinal(self) -> pd.DataFrame:
        """
        As métricas como o ranking as usa: as do mês, ou as de `defasagem_sinal`
        meses antes (sensibilidade da nº172: sinal num fechamento, compra no
        fechamento seguinte, sem reaproveitar o mesmo preço na decisão e na compra).
        """
        k = int(self.cfg.extra.get("defasagem_sinal", 0))
        m = self.metricas()
        if k == 0:
            return m
        meses = (pd.PeriodIndex(m.index.get_level_values("MES"), freq="M") + k).astype(str)
        m = m.copy()
        m.index = pd.MultiIndex.from_arrays([meses, m.index.get_level_values("TICKER")], names=["MES", "TICKER"])
        return m

    def mascara_metrica(self, metrica: str) -> np.ndarray:
        col = self.metricas_sinal()[f"valor_{metrica}"]
        piv = col.unstack("TICKER").reindex(index=self.periodos, columns=self.tickers)
        return piv.notna().to_numpy()

    def empresa_por_indice(self) -> np.ndarray:
        emp = self.universo.painel.drop_duplicates("TICKER").set_index("TICKER")["ID_EMPRESA"]
        return np.array([emp.get(t, f"_sem_empresa_{t}") for t in self.tickers], dtype=object)

    def volume_por_periodo(self) -> dict[str, np.ndarray]:
        piv = self.universo.painel.pivot_table(index="MES", columns="TICKER", values="VOLUME_12M", aggfunc="last")
        piv = piv.reindex(index=self.periodos, columns=self.tickers)
        return {p: piv.loc[p].to_numpy(dtype=float) for p in self.periodos}

    def bucket_dividendos(self) -> pd.Series:
        """Estudo C: 'Crescimento'/'Dividendos'/NA por (MES, TICKER), entre as classes escolhidas (nº37/nº167)."""
        if self._buckets is None:
            dy = self.insumos()["DY_12M"]
            escolhido = self.escolhidos().reindex(dy.index).fillna(False).to_numpy()
            dy = dy[escolhido]
            self._buckets = dy.groupby(level="MES", group_keys=False).apply(universe.classificar_crescimento_dividendos)
        return self._buckets

    def com_extra(self, **extra) -> "Contexto":
        """Mesmo universo, mercado e métricas, com chaves de `cfg.extra` trocadas (as sensibilidades da nº172)."""
        cfg = dataclasses.replace(self.cfg, extra={**self.cfg.extra, **extra})
        return Contexto(cfg=cfg, universo=self.universo, mercado=self.mercado, periodos=self.periodos,
                        inicio_metricas=self.inicio_metricas, _metricas=self._metricas, _insumos=self._insumos)

    def serie_spread(self) -> pd.DataFrame:
        """Estudo D: earnings yield mediano (E/P do motor, 1 classe por empresa), CDI anualizado e spread, por mês."""
        if self._spread is None:
            e_p = self.metricas()["valor_P_L"]
            e_p = e_p[self.escolhidos().reindex(e_p.index).fillna(False).to_numpy()]
            self._spread = timing.construir_serie_spread(e_p, benchmarks.cdi_anualizado("M"))
        return self._spread

    def classificacao_timing(self, minimo_historico: int) -> pd.Series:
        """Estudo D: barato (True)/caro (False)/NA por mês (nº40)."""
        return timing.classificar_mercado_barato(self.serie_spread()["spread"], minimo_historico=minimo_historico)

    def valor_justo(self, beta: bool = False) -> valor_justo.ValoresJustos:
        """Estudo H (nº224): os 6 métodos nos 3 cenários, [mês, ticker] alinhados a `periodos` × `tickers`."""
        if beta not in self._valor_justo:
            if "insumos" not in self._valor_justo:
                base = data_io.load_base_final(["QTD__QTD_ACOES_VIGENTE", "QTD__DATA_DISPONIVEL"], fim=self.cfg.periodo_fim)
                self._valor_justo["insumos"] = valor_justo.preparar_insumos(self.mercado, self.tickers, self.periodos, base)
            metodos = valor_justo.NUCLEO if beta else valor_justo.METODOS
            self._valor_justo[beta] = valor_justo.calcular(self._valor_justo["insumos"], metodos=metodos, beta=beta)
        return self._valor_justo[beta]

    def valor_combinado(self) -> valor_justo.ValorCombinado:
        """
        Estudo I (nº230): o valor justo combinado dos métodos do núcleo, com os limites do `config.yaml`
        (`minimo_metodos`, `limite_divergencia`, `limite_largura`; padrão: os congelados de `valor_justo`). O cache leva
        os limites na chave: trocar o `extra` do config não reaproveita um combinado de outros limites.
        """
        extra = self.cfg.extra
        chave = (int(extra.get("minimo_metodos", valor_justo.MINIMO_METODOS)),
                 float(extra.get("limite_divergencia", valor_justo.LIMITE_DIVERGENCIA)),
                 float(extra.get("limite_largura", valor_justo.LIMITE_LARGURA)))
        if chave not in self._valor_combinado:
            self._valor_combinado[chave] = valor_justo.combinar(self.valor_justo(), minimo=chave[0],
                                                                limite_divergencia=chave[1], limite_largura=chave[2])
        return self._valor_combinado[chave]


    def qualidade(self) -> qualidade_mod.Qualidade:
        """Estudo J (nº244): sinais, avaliáveis, score e aprovadas de cada estratégia, [mês, ticker] como `periodos` × `tickers`."""
        if "avaliacao" not in self._qualidade:
            base = data_io.load_base_final([], fim=self.cfg.periodo_fim)
            ins = qualidade_mod.preparar_insumos(self.mercado, self.tickers, self.periodos, base)
            sinais = qualidade_mod.calcular_sinais(ins.ex, ins.beta, ins.ke_nominal, ins.rf, ins.quantidade)
            self._qualidade["insumos"] = ins
            self._qualidade["sinais"] = sinais
            self._qualidade["avaliacao"] = qualidade_mod.avaliar(sinais, ins.excluida)
        return self._qualidade["avaliacao"]


def preparar_contexto(cfg: config_mod.ConfigBacktest, inicio_metricas: str | None = None) -> Contexto:
    inicio_metricas = inicio_metricas or cfg.extra.get("inicio_metricas") or cfg.periodo_inicio
    inicio_universo = min(cfg.periodo_inicio, inicio_metricas)
    uni = universe.construir_universo(inicio_universo, cfg.periodo_fim, histerese=cfg.histerese_liquidez)
    tickers = uni.tickers(apenas_escolhidos=False)
    if cfg.eventos_societarios == "migrar":  # nº280: os destinos da troca documentada precisam estar no mercado
        tickers = sorted(set(tickers) | set(deslistagem.destinos_dos_eventos(deslistagem.carregar_eventos())))
    mercado = portfolio.carregar_mercado(tickers, cfg.periodo_fim)
    periodos = list(pd.period_range(cfg.periodo_inicio, cfg.periodo_fim, freq="M").astype(str))
    return Contexto(cfg=cfg, universo=uni, mercado=mercado, periodos=periodos, inicio_metricas=inicio_metricas)


# ---------------------------------------------------------------------------
# Variantes
# ---------------------------------------------------------------------------


@dataclass
class Variante:
    chave: str
    rotulo: str
    mascara: Callable[[Contexto], np.ndarray] | None = None
    selecionar: Callable[[Contexto], Callable] | None = None
    mecanismo: str = "nunca_vende"  # ou "rotativa" (decisão nº48)
    deterministico: bool = False  # 1 simulação basta (nº167)
    pendente: str | None = None  # motivo, sem simulação (mecanismo genérico; sem uso desde a nº222)
    familia: str = ""  # família de testes do Romano-Wolf (nº192)
    regra_venda: dict | None = None  # motor rotativo (nº220): None = a do estudo (`regra_venda` do config.yaml)
    # motor de tese (H, nº224): o método, a variante de venda ("base" | "otimista"), a variante do H que a régua
    # com a mesma regra de caixa copia, e onde a variante roda (só o N padrão; só alguns cenários)
    metodo: str = ""
    venda: str = ""
    espelho_de: str | None = None
    so_n_padrao: bool = False
    so_cenarios: tuple | None = None
    # motor de tese do I (nº230): a variante de seleção ("com_confianca" | "sem_confianca")
    selecao: str = ""
    # o motor de tese guarda a agenda da variante para a CX que a copia; a referência sem CX não guarda (o J dentro do
    # K, nº249: as 500 agendas por cenário não seriam liberadas)
    guarda_agenda: bool = True
    # a alocação do motor de tese: "teto" (1/N, H–K) ou "1n" (o P, nº272)
    alocacao: str = "teto"


def variante_aleatoria(chave: str, rotulo: str, filtro=None, familia: str = "aleatorio") -> Variante:
    """Sorteio no universo com 1 ticker por empresa (nº150), opcionalmente filtrado (setor, bucket)."""
    return Variante(
        chave=chave, rotulo=rotulo, familia=familia,
        mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True, filtro=filtro),
        selecionar=lambda ctx: selection.selecionar_aleatorio,
    )


def variante_ranking(metrica: str, mecanismo: str = "nunca_vende") -> Variante:
    """Top-N por uma métrica de valuation (E, F); dedupe antes (padrão) ou depois do ranking (nº161)."""

    def mascara(ctx: Contexto) -> np.ndarray:
        antes = ctx.cfg.dedupe_empresa == "antes"
        return ctx.mascara(apenas_escolhidos=antes) & ctx.mascara_metrica(metrica)

    # o seletor devolve os índices em ordem de ranking: o motor rotativo usa os N primeiros como o top N e os k·N
    # primeiros como a banda da regra de venda (nº220)

    def selecionar(ctx: Contexto):
        ranking = valuation.construir_ranking_por_periodo(ctx.tickers, ctx.periodos, ctx.metricas_sinal(), metrica)
        if ctx.cfg.dedupe_empresa == "depois":
            return functools.partial(selection.selecionar_top_n_ranking, ranking_por_periodo=ranking,
                                     empresa_por_indice=ctx.empresa_por_indice(),
                                     desempate_por_periodo=ctx.volume_por_periodo())
        return functools.partial(selection.selecionar_top_n_ranking, ranking_por_periodo=ranking)

    return Variante(chave=metrica, rotulo=valuation.METADADOS_METRICA[metrica]["rotulo"], mascara=mascara,
                    selecionar=selecionar, mecanismo=mecanismo, deterministico=True, familia="valuation")


def variante_timing(chave: str, rotulo: str, minimo_historico: int) -> Variante:
    """Estudo D: sorteio no universo de A, só nos meses classificados "barato"; nos "caros" o caixa espera (CDI)."""

    def mascara(ctx: Contexto) -> np.ndarray:
        base = ctx.mascara(apenas_escolhidos=True)
        barato = ctx.classificacao_timing(minimo_historico).reindex(ctx.periodos)
        meses_baratos = np.array([bool(v) if pd.notna(v) else False for v in barato], dtype=bool)
        return base & meses_baratos[:, None]

    return Variante(chave=chave, rotulo=rotulo, mascara=mascara, selecionar=lambda ctx: selection.selecionar_aleatorio,
                    familia="timing")


def variante_tese(metodo: str, venda: str = "base", beta: bool = False, ordem: bool = False) -> Variante:
    """
    Estudo H (nº224): um método de valor justo, uma variante de venda (V_base ou V_otim), no motor de tese. Compra no
    universo (1 classe por empresa) quem tem P < V_cons e margem ≤ 90%, pela maior margem, até N. `beta`: a
    sensibilidade única (ke com o beta de Blume), só no cenário principal e no N padrão. `ordem` (o H_ord, nº232): só
    compra (abre ou reforça) no mês em que os 3 cenários do método estão em ordem; desligada, o H sem mudança.
    """
    chave = metodo + (SUFIXO_OTIMISTA if venda == "otimista" else "") + (SUFIXO_BETA if beta else "")
    rotulo = valor_justo.ROTULOS[metodo] + (" · venda no V_otim" if venda == "otimista" else " · venda no V_base")
    if beta:
        rotulo += " · ke com beta"
    if ordem:
        chave, rotulo = PREFIXO_H_ORD + chave, "H_ord · " + rotulo
    nucleo = metodo in valor_justo.NUCLEO
    familia = "sensibilidade_beta" if beta else (("nucleo_" if nucleo else "reportado_") + venda)

    def selecionar(ctx: Contexto):
        v = ctx.valor_justo(beta)
        vals = v.valores[metodo]
        return tese.DecisorTese(v_cons=vals["conservador"], v_base=vals["base"],
                                v_venda=vals["otimista" if venda == "otimista" else "base"],
                                aplicavel=v.aplicavel[metodo], preco_sinal=v.preco, teto_margem=valor_justo.TETO_MARGEM,
                                filtro_compra=v.em_ordem(metodo) if ordem else None)

    return Variante(chave=chave, rotulo=rotulo, mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True),
                    selecionar=selecionar, mecanismo="tese", deterministico=True, familia=familia, metodo=metodo,
                    venda=venda, so_n_padrao=beta, so_cenarios=(config_mod.CENARIO_PRINCIPAL,) if beta else None)


def variante_espelho(v: Variante) -> Variante:
    """
    A régua `CX_ref` da variante `v` do H (nº224) ou do I (nº230): o aleatório com a mesma regra de caixa — as mesmas
    vendas, o mesmo número de posições e a mesma fração do caixa investida em cada rodada, com empresas sorteadas, no
    H, entre as avaliáveis pelo mesmo método no mês; no I, no grupo elegível da mesma variante (k ≥ 2 e ordem e, com
    confiança, D e L). 500 simulações. O decisor é montado em `rodar_variante`, com a trajetória da variante.
    """
    def mascara(ctx: Contexto) -> np.ndarray:
        if v.selecao:
            return ctx.mascara(apenas_escolhidos=True) & ctx.valor_combinado().grupo(v.selecao == "com_confianca")
        return ctx.mascara(apenas_escolhidos=True) & ctx.valor_justo().aplicavel[v.metodo]

    return Variante(chave=PREFIXO_CX + v.chave, rotulo="Caixa espelhado · " + v.rotulo, mascara=mascara,
                    selecionar=lambda ctx: None, mecanismo="tese", familia=FAMILIA_REFERENCIA_CX, metodo=v.metodo,
                    venda=v.venda, espelho_de=v.chave, selecao=v.selecao)


def variante_combinada(selecao: str, venda: str = "base") -> Variante:
    """
    Estudo I (nº230): o motor de tese sobre o valor justo combinado, numa variante de seleção (`com_confianca`, a
    principal, ou `sem_confianca`) e numa variante de venda (V_base ou V_otim). Compra no universo (1 classe por
    empresa) quem está no grupo elegível da variante com P < V_cons,I e margem ≤ 90%, pela maior margem, até N.
    """
    if selecao not in valor_justo.SELECOES:
        raise ValueError(f"seleção desconhecida: {selecao!r} (use uma de {valor_justo.SELECOES})")
    chave = CHAVES_SELECAO[selecao] + (SUFIXO_OTIMISTA if venda == "otimista" else "")
    rotulo = ROTULOS_SELECAO[selecao] + (" · venda no V_otim" if venda == "otimista" else " · venda no V_base")

    def selecionar(ctx: Contexto):
        return tese.decisor_combinado(ctx.valor_combinado(), venda=venda, confianca=selecao == "com_confianca")

    return Variante(chave=chave, rotulo=rotulo, mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True),
                    selecionar=selecionar, mecanismo="tese", deterministico=True, familia="combinado_" + venda,
                    venda=venda, selecao=selecao)


def variante_h_referencia(metodo: str, venda: str = "base", ordem: bool = False) -> Variante:
    """
    O núcleo do H (`H_`) ou o H_ord (`HORD_`, a ordem dos cenários exigida na compra, nº232) rodado dentro do I, como
    referência fora das famílias de teste: só no N padrão, nos cenários do I, sem a `CX` (nº232).
    """
    v = variante_tese(metodo, venda, ordem=ordem)
    if not ordem:
        v = dataclasses.replace(v, chave=PREFIXO_H + v.chave, rotulo="H · " + v.rotulo)
    return dataclasses.replace(v, familia=FAMILIA_REFERENCIA_H_ORD if ordem else FAMILIA_REFERENCIA_H, so_n_padrao=True)


def variante_qualidade(estrategia: str, regra: str = "principal") -> Variante:
    """
    Estudo J (nº244): sorteio entre as empresas aprovadas pela estratégia de qualidade. Regra `principal`: o motor de
    tese com `tese.DecisorAprovacao` (até N posições, peso ≤ 1/N, vende ao perder a aprovação só depois de 12 meses);
    regra `nunca_vende`: o motor do A sobre as aprovadas. 500 simulações.
    """
    if estrategia not in qualidade_mod.ESTRATEGIAS:
        raise ValueError(f"estratégia desconhecida: {estrategia!r} (use uma de {qualidade_mod.ESTRATEGIAS})")
    if regra == "principal":
        return Variante(chave=estrategia, rotulo=qualidade_mod.ROTULOS[estrategia] + " · vende ao perder a aprovação",
                        mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True),
                        selecionar=lambda ctx: tese.DecisorAprovacao(ctx.qualidade().aprovada[estrategia]),
                        mecanismo="tese", deterministico=False, familia=FAMILIA_QUALIDADE)
    if regra == "nunca_vende":
        return Variante(chave=estrategia + SUFIXO_NUNCA, rotulo=qualidade_mod.ROTULOS[estrategia] + " · nunca vende",
                        mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True) & ctx.qualidade().aprovada[estrategia],
                        selecionar=lambda ctx: selection.selecionar_aleatorio, mecanismo="nunca_vende",
                        familia=FAMILIA_NUNCA_VENDE)
    raise ValueError(f"regra desconhecida: {regra!r} (use uma de {REGRAS_J})")


def variante_espelho_qualidade(estrategia: str) -> Variante:
    """
    A `CX_` do J (nº244): em cada simulação, copia a agenda da mesma simulação da estratégia (vendas, posições e fração
    investida) e sorteia no grupo avaliável da estratégia (a mesma exigência de dado, sem a aprovação), com o teto de 1/N.
    O decisor é montado em `rodar_variante`, com as agendas da estratégia.
    """
    return Variante(chave=PREFIXO_CX + estrategia, rotulo="Caixa espelhado · " + qualidade_mod.ROTULOS[estrategia],
                    mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True) & ctx.qualidade().avaliavel[estrategia],
                    selecionar=lambda ctx: None, mecanismo="tese", familia=FAMILIA_REFERENCIA_CX, espelho_de=estrategia)


def variante_i_referencia(selecao: str = "com_confianca", venda: str = "base") -> Variante:
    """O I (nº230) rodado dentro do J como referência, fora das famílias, só no N padrão (nº244)."""
    v = variante_combinada(selecao, venda)
    return dataclasses.replace(v, chave=PREFIXO_I + v.chave, rotulo="I · " + v.rotulo, familia=FAMILIA_REFERENCIA_I,
                               so_n_padrao=True)


def variante_k() -> Variante:
    """
    Estudo K (nº249): o motor de tese do I principal (com confiança, venda no V_base) com a entrada restrita às aprovadas
    no QMJ completo do J e a perda da aprovação como tese quebrada (c), depois de 12 meses (`tese.decisor_k`).
    """
    return Variante(chave=CHAVE_K, rotulo="K · QMJ aprovado × I com confiança · venda no V_base",
                    mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True),
                    selecionar=lambda ctx: tese.decisor_k(ctx.valor_combinado(), ctx.qualidade().aprovada["QMJ"]),
                    mecanismo="tese", deterministico=True, familia=FAMILIA_QUALIDADE_VALOR, venda="base")


def grupo_k(ctx: Contexto) -> np.ndarray:
    """O grupo elegível do K (nº249): o universo (1 classe por empresa) no grupo com confiança do I e aprovado no QMJ."""
    return ctx.mascara(apenas_escolhidos=True) & ctx.valor_combinado().grupo(True) & ctx.qualidade().aprovada["QMJ"]


def variante_espelho_k() -> Variante:
    """
    A `CX_K` (nº249): o aleatório com a mesma regra de caixa do K — as vendas, as posições e a fração do caixa investida
    da trajetória do K em cada rodada, com as compras sorteadas no grupo elegível do K, teto de 1/N. 500 simulações.
    """
    return Variante(chave=PREFIXO_CX + CHAVE_K, rotulo="Caixa espelhado · K", mascara=grupo_k, selecionar=lambda ctx: None,
                    mecanismo="tese", familia=FAMILIA_REFERENCIA_CX, venda="base", espelho_de=CHAVE_K)


def variante_j_referencia(estrategia: str = "QMJ") -> Variante:
    """O J principal (a estratégia na regra principal, nº244/nº247) rodado dentro do K, só no N padrão, sem a CX (nº249)."""
    v = variante_qualidade(estrategia, "principal")
    return dataclasses.replace(v, chave=PREFIXO_J + v.chave, rotulo="J · " + v.rotulo, familia=FAMILIA_REFERENCIA_J,
                               so_n_padrao=True, guarda_agenda=False)


def variante_proprietario(entrada: str = "conservador") -> Variante:
    """
    O P (nº272): o decisor proprietário (`tese.decisor_proprietario`) — a entrada do K (`conservador`) ou P ≤ V_base,I
    (`base`, a variante) —, a alocação 1/n e nenhuma venda por regra; determinístico, sem grade de N.
    """
    rotulo = {"conservador": "P · proprietário · entrada abaixo do V_cons do I",
              "base": "P · proprietário · entrada até o V_base do I (variante)"}[entrada]
    return Variante(chave=ENTRADAS_P[entrada], rotulo=rotulo, mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True),
                    selecionar=lambda ctx: tese.decisor_proprietario(ctx.valor_combinado(), ctx.qualidade().aprovada["QMJ"],
                                                                     entrada),
                    mecanismo="tese", deterministico=True, familia=FAMILIAS_P[entrada], so_n_padrao=True, alocacao="1n")


def variante_espelho_proprietario(chave: str, regua: str) -> Variante:
    """
    As réguas do P com a agenda dele (nº272), 500 simulações, sem grade de N: `regua="cx"` sorteia as novas no grupo do K
    (`CX_`); `regua="qualidade"` entre as aprovadas no QMJ, sem o grupo do I e sem olhar preço (`QN_`).
    """
    if regua == "cx":
        return Variante(chave=PREFIXO_CX + chave, rotulo="Caixa espelhado · " + chave, mascara=grupo_k,
                        selecionar=lambda ctx: None, mecanismo="tese", familia=FAMILIA_REFERENCIA_CX, espelho_de=chave,
                        so_n_padrao=True, alocacao="1n")
    return Variante(chave=PREFIXO_QN + chave, rotulo="Qualidade sem preço · mesma agenda · " + chave,
                    mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True) & ctx.qualidade().aprovada["QMJ"],
                    selecionar=lambda ctx: None, mecanismo="tese", familia=FAMILIA_REFERENCIA_QUALIDADE, espelho_de=chave,
                    so_n_padrao=True, alocacao="1n")


def variante_k_referencia() -> Variante:
    """O K (nº249) rodado dentro do P como referência descritiva (nº272): com a saída (c) do P, difere do K exportado."""
    return dataclasses.replace(variante_k(), chave=CHAVE_K_REF, rotulo="K · referência (saída (c) ao último preço)",
                               familia=FAMILIA_REFERENCIA_K, so_n_padrao=True, guarda_agenda=False)


def variante_quant(estudo: str, metrica: str) -> Variante:
    """O E, o F ou o G na mesma métrica, rodado dentro do H na janela dele (nº224): comparação quant, fora da família."""
    mecanismo = "nunca_vende" if estudo == "E" else "rotativa"
    v = variante_ranking(metrica, mecanismo)
    regra = {"banda": 2, "permanencia_meses": 12} if estudo == "G" else ({} if estudo == "F" else None)
    return dataclasses.replace(v, chave=PREFIXOS_QUANT[estudo] + metrica, rotulo=f"{estudo} · {v.rotulo}",
                               familia=FAMILIA_REFERENCIA_QUANT, regra_venda=regra, so_n_padrao=True)


def variante_pendente(chave: str, rotulo: str, motivo: str) -> Variante:
    return Variante(chave=chave, rotulo=rotulo, pendente=motivo, familia="valuation")


def variante_referencia() -> Variante:
    return variante_aleatoria(CHAVE_REFERENCIA, "Aleatório (A, mesma janela)", familia="referencia")


ROTULO_ROTACAO_F = "Rotação sorteada (motor do F)"
ROTULO_ROTACAO_REGRA = "Rotação sorteada (mesma regra de venda)"


def variante_rotacao_sorteada(cfg: config_mod.ConfigBacktest | None = None) -> Variante:
    """
    A régua do F (nº181): o motor rotativo com o mesmo N, a mesma regra de saída
    do top-N e o mesmo imposto, mas a ordem do ranking sorteada a cada rodada —
    o top-N de uma ordem aleatória é um sorteio de N empresas no universo do A.
    Monte Carlo como os aleatórios. Usa a regra de venda do estudo (nº220): no G,
    o top 2N de uma ordem sorteada é a banda, e o rótulo diz isso.
    """
    padrao = cfg is None or portfolio.RegraVenda.de_dict(cfg.extra.get("regra_venda")).padrao
    return Variante(chave=CHAVE_ROTACAO, rotulo=ROTULO_ROTACAO_F if padrao else ROTULO_ROTACAO_REGRA, familia="referencia",
                    mascara=lambda ctx: ctx.mascara(apenas_escolhidos=True),
                    selecionar=lambda ctx: selection.selecionar_aleatorio, mecanismo="rotativa")


def variante_f_na_metrica(metrica: str) -> Variante:
    """A régua F do G (nº220): o ranking rotativo na mesma métrica, com a regra de venda do F, fora da família do G."""
    v = variante_ranking(metrica, "rotativa")
    return dataclasses.replace(v, chave=PREFIXO_F + metrica, rotulo="F · " + v.rotulo, familia=FAMILIA_REFERENCIA_F,
                               regra_venda={})


def variantes_do_estudo(cfg: config_mod.ConfigBacktest) -> list[Variante]:
    """As variantes de cada tipo de estudo, a partir de `cfg.extra['tipo']` (do `config.yaml`)."""
    tipo = cfg.extra.get("tipo", "aleatorio")
    if tipo == "aleatorio":
        return [variante_aleatoria("A", "Aleatório — universo inteiro")]
    if tipo == "setorial":
        setores = cfg.extra.get("setores", universe.SETORES_B)
        return [variante_aleatoria(s, s, filtro=lambda ctx, p, s=s: p["SETOR_MACRO"].eq(s), familia="setor") for s in setores]
    if tipo == "bucket_dividendos":
        def filtro_bucket(b):
            def f(ctx, p):
                buckets = ctx.bucket_dividendos()
                chave = pd.MultiIndex.from_arrays([p["MES"], p["TICKER"]])
                return pd.Series(buckets.reindex(chave).to_numpy() == b, index=p.index)
            return f
        return [variante_aleatoria(b, b, filtro=filtro_bucket(b), familia="bucket") for b in universe.BUCKETS_C]
    if tipo == "timing":
        return [variante_timing("D", "D — timing de valuation", int(cfg.extra.get("minimo_historico_spread", 24)))]
    if tipo in ("ranking", "ranking_rotativo"):
        mecanismo = "rotativa" if tipo == "ranking_rotativo" else "nunca_vende"
        metricas = cfg.extra.get("metricas", valuation.METRICAS_COMPUTAVEIS)
        vs = [variante_ranking(m, mecanismo) for m in metricas]
        if mecanismo == "rotativa" and cfg.extra.get("regua_f"):
            vs += [variante_f_na_metrica(m) for m in metricas]
        return vs
    if tipo == "valor_justo":
        # H (nº224): uma variante por método e venda (Bazin e Graham têm valor único: só a venda no V_base), a
        # sensibilidade de beta no núcleo, a régua com a mesma regra de caixa de cada variante e o E, o F e o G na janela
        metodos = cfg.extra.get("metodos", list(valor_justo.METODOS))
        vendas = cfg.extra.get("vendas", list(tese.VENDAS))
        vs = [variante_tese(m, venda) for m in metodos for venda in vendas
              if venda == "base" or m not in valor_justo.VALOR_UNICO]
        if cfg.extra.get("sensibilidade_beta"):
            vs += [variante_tese(m, "base", beta=True) for m in metodos if m in valor_justo.NUCLEO]
        vs += [variante_espelho(v) for v in vs if not v.chave.endswith(SUFIXO_BETA)]
        for estudo in cfg.extra.get("referencias_quant", []):
            vs += [variante_quant(estudo, m) for m in cfg.extra.get("metricas_quant", valuation.METRICAS_COMPUTAVEIS)]
        return vs
    if tipo == "valor_justo_combinado":
        # I (nº230, nº232): {com, sem confiança} × {venda no V_base, no V_otim}, a CX de cada uma (depois dela: a CX lê a
        # trajetória da variante), o núcleo do H e o H_ord como referências, só no N padrão. A 1ª variante (a principal)
        # roda a grade de N inteira: é dela que a interface lê os N do cenário.
        selecoes = cfg.extra.get("selecoes", list(valor_justo.SELECOES))
        vendas = cfg.extra.get("vendas", list(tese.VENDAS))
        vs = [variante_combinada(s, venda) for s in selecoes for venda in vendas]
        vs += [variante_espelho(v) for v in vs]
        vs += [variante_h_referencia(m, venda) for m in cfg.extra.get("referencias_h", list(valor_justo.NUCLEO))
               for venda in vendas]
        vs += [variante_h_referencia(m, venda, ordem=True)
               for m in cfg.extra.get("referencias_h_ord", list(valor_justo.NUCLEO)) for venda in vendas]
        return vs
    if tipo == "qualidade":
        # J (nº244): por estratégia, a regra principal, a CX dela (depois dela: a CX lê as agendas) e a "nunca vende";
        # no fim, o núcleo do H e o I principal como referências, só no N padrão. A 1ª variante é a principal do QMJ.
        estrategias = list(cfg.extra.get("estrategias", ["QMJ", "FSCORE", "RENTABILIDADE", "CRESCIMENTO", "SEGURANCA",
                                                         "PAYOUT"]))
        if "QMJ" in estrategias:
            estrategias = ["QMJ"] + [e for e in estrategias if e != "QMJ"]
        regras = cfg.extra.get("regras", list(REGRAS_J))
        vs = []
        for e in estrategias:
            if "principal" in regras:
                vs += [variante_qualidade(e, "principal"), variante_espelho_qualidade(e)]
            if "nunca_vende" in regras:
                vs.append(variante_qualidade(e, "nunca_vende"))
        vs += [variante_h_referencia(m, "base") for m in cfg.extra.get("referencias_h", [])]
        if cfg.extra.get("referencia_i"):
            vs.append(variante_i_referencia(cfg.extra["referencia_i"], "base"))
        return vs
    if tipo == "qualidade_valor":
        # K (nº249): uma só estratégia, a CX dela (depois dela: a CX lê a trajetória) e, só no N padrão, o I principal e
        # o J principal como réguas; o A_ref entra pelo runner
        if cfg.extra.get("referencia_i", "com_confianca") != "com_confianca" or cfg.extra.get("referencia_j", "QMJ") != "QMJ":
            raise ValueError("K (nº249): as réguas são o I principal (com_confianca) e o J principal (QMJ), congeladas")
        vs = [variante_k(), variante_espelho_k()]
        if cfg.extra.get("referencia_i"):
            vs.append(variante_i_referencia(cfg.extra["referencia_i"], "base"))
        if cfg.extra.get("referencia_j"):
            vs.append(variante_j_referencia(cfg.extra["referencia_j"]))
        return vs
    if tipo == "proprietario":
        # P (nº272): por entrada, a estratégia e as duas réguas com a agenda dela (depois dela: leem a trajetória); no fim,
        # o K de referência e o A_ref; tudo só no N do config (o P não tem N)
        vs = []
        for entrada in ("conservador", "base"):
            v = variante_proprietario(entrada)
            vs += [v, variante_espelho_proprietario(v.chave, "cx"), variante_espelho_proprietario(v.chave, "qualidade")]
        return vs + [variante_k_referencia(), dataclasses.replace(variante_referencia(), so_n_padrao=True)]
    raise ValueError(f"tipo de estudo desconhecido: {tipo!r}")


# ---------------------------------------------------------------------------
# Execução
# ---------------------------------------------------------------------------


@dataclass
class ResultadoVariante:
    quota: pd.DataFrame  # mediana/p10/p90 por período
    valor: pd.DataFrame  # mediana/p10/p90 por período, R$ com o aporte da config
    ilustrativa: portfolio.ResultadoSimulacao
    n_sims: int
    n: int
    # CAGR de cada simulação na janela do cenário (do 1º mês de rodada ao fim), para o teste de aleatorização (nº192)
    cagr_sims: np.ndarray | None = None
    # motor rotativo (nº220): giro anual, negócios, ordens, corretagem, imposto e posições médias -- a mediana das
    # simulações (a trajetória única nas determinísticas)
    operacional: dict = field(default_factory=dict)


@dataclass
class ResultadoEstudo:
    cfg: config_mod.ConfigBacktest
    periodos: list[str]
    variantes: list[Variante]
    cenarios: list[config_mod.Cenario]
    resultados: dict  # (chave_variante, nome do cenario, n) -> ResultadoVariante
    benchmarks: dict  # nome do cenario -> DataFrame (quota_cdi, valor_cdi, quota_ibovespa, valor_ibovespa, aporte)
    contexto: Contexto | None = None
    inicio_efetivo: dict = field(default_factory=dict)  # cenario -> 1º mês de rodada (a medição começa nele)
    _robustez: dict = field(default_factory=dict)  # (referencia, n) -> tabela_robustez (o bootstrap custa caro)

    def r(self, chave: str, cenario: str, n: int | None = None) -> ResultadoVariante:
        return self.resultados[(chave, cenario, self.cfg.n if n is None else n)]

    def simuladas(self) -> list[Variante]:
        return [v for v in self.variantes if v.pendente is None]

    def nomes_cenarios(self) -> list[str]:
        return [c.nome for c in self.cenarios]

    def aporte(self, cenario) -> float:
        """O aporte anual em que o cenário rodou (nº219)."""
        return config_mod.aporte_do_cenario(config_mod.como_cenario(cenario), self.cfg.aporte_anual)

    def aportes(self) -> list[float]:
        return sorted({self.aporte(c) for c in self.cenarios})

    def cenarios_do_aporte(self, aporte: float | None = None) -> list[str]:
        """Os 12 cenários de um aporte (nº219): os brutos (comuns a todos os aportes) e os com corretagem naquele aporte."""
        aporte = self.cfg.aporte_anual if aporte is None else float(aporte)
        return [c.nome for c in self.cenarios if c.custo == "bruto" or self.aporte(c) == aporte]

    def recorte(self, cenario: str, serie: pd.Series) -> pd.Series:
        """Índice a partir do 1º mês de rodada do cenário, rebaseado em 1,0 (Q começando em janeiro só compra em março)."""
        ini = self.inicio_efetivo.get(cenario, self.periodos[0])
        s = serie.loc[ini:]
        return s / s.iloc[0]


def _nome_cenario(freq: str, trat: str, custo: str = "bruto") -> str:
    return config_mod.nome_cenario(freq, trat, custo)


def _cagr_por_simulacao(quotas: pd.DataFrame, inicio: str) -> np.ndarray:
    """CAGR de cada coluna (simulação) do índice de quota, de `inicio` (1º mês de rodada) ao fim."""
    q = quotas.loc[inicio:]
    if len(q) < 2:
        return np.full(q.shape[1], np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        razao = q.iloc[-1].to_numpy(dtype=float) / q.iloc[0].to_numpy(dtype=float)
        return np.where(razao > 0, razao ** (PERIODOS_POR_ANO / (len(q) - 1)) - 1, np.nan)


def _quota_benchmark(retornos: pd.Series) -> pd.Series:
    """Índice do benchmark começando em 1,0 no fim do 1º mês, como a quota da carteira (cujo 1º retorno é 0)."""
    r = retornos.copy()
    r.iloc[0] = 0.0
    return (1 + r.fillna(0.0)).cumprod()


def regra_venda_da_variante(cfg: config_mod.ConfigBacktest, variante: Variante) -> portfolio.RegraVenda:
    """
    A regra de venda do motor rotativo para a variante (nº220): a dela (o F dentro do G: a regra padrão) ou a do estudo
    (`regra_venda` do config.yaml; a `ROT_ref` usa sempre a do estudo). Sem nenhuma, a regra do F.
    """
    regra = variante.regra_venda if variante.regra_venda is not None else cfg.extra.get("regra_venda")
    return portfolio.RegraVenda.de_dict(regra)


def _benchmarks_do_cenario(cdi_r: pd.Series, ibov_r: pd.Series, aporte: pd.Series, custo: str) -> pd.DataFrame:
    """
    CDI e Ibovespa do cenário, em quota e em R$ com os mesmos aportes da estratégia. No `bruto`, os índices sem custo;
    com corretagem, as réguas investíveis (nº219): o CDI e o Ibovespa com o custo que a pessoa física pagava para ter
    cada um (taxa de administração, custódia, taxa do ETF e a corretagem da ordem do ETF).
    """
    periodos = list(aporte.index)
    if custo == "bruto":
        return pd.DataFrame({
            "aporte": aporte,
            "quota_cdi": _quota_benchmark(cdi_r),
            "valor_cdi": metrics.valor_com_aportes(cdi_r, 0.0, periodos, aportes=aporte),
            "quota_ibovespa": _quota_benchmark(ibov_r),
            "valor_ibovespa": metrics.valor_com_aportes(ibov_r, 0.0, periodos, aportes=aporte),
        })
    corretagem = custos.corretagem_do_custo(custo)
    saida = {"aporte": aporte}
    for chave, r, alternativa in (("cdi", cdi_r, custos.CDI_INVESTIVEL), ("ibovespa", ibov_r, custos.IBOVESPA_INVESTIVEL)):
        h = benchmarks.valor_investivel(r, aporte, alternativa, corretagem)
        saida[f"quota_{chave}"] = metrics.indice_quota(h)
        saida[f"valor_{chave}"] = h["valor_carteira"]
        saida[f"custo_{chave}"] = h["carregamento_periodo"] + h["corretagem_periodo"]
        saida[f"corretagem_{chave}"] = h["corretagem_periodo"]  # nº227: o custo do instante do aporte, à parte
    return pd.DataFrame(saida)


def excesso_testavel(d: np.ndarray, rotulo: str, meses=None) -> np.ndarray:
    """
    O excesso mensal que entra num teste: erro explícito se algum mês é NaN ou infinito (um mês sem quota, ou uma quota
    que zera, log 0) -- trocá-lo por 0 contaria como mês testado um excesso que não existe (nº298, A4-03).
    """
    d = np.asarray(d, dtype=float)
    ruim = ~np.isfinite(d)
    if ruim.any():
        quais = [str(meses[i]) for i in np.flatnonzero(ruim)[:5]] if meses is not None else list(np.flatnonzero(ruim)[:5])
        raise ValueError(f"excesso com {int(ruim.sum())} mês(es) NaN ou infinito ({rotulo}): {quais}")
    return d


def aliquota_do_config(cfg: config_mod.ConfigBacktest) -> float:
    """A alíquota do imposto de ganho de capital do rotativo e do de tese: a do config (0 vale: a robustez posterior sem
    imposto, nº298, achado 9) ou, sem ela, a padrão de 15% (nº48)."""
    return portfolio.ALIQUOTA_GANHO_CAPITAL_PADRAO if cfg.aliquota_ganho_capital is None else float(cfg.aliquota_ganho_capital)


def rodar_variante(ctx: Contexto, variante: Variante, frequencia: str, tratamento: str, n: int, n_sims: int | None = None,
                   guardar_holdings: bool = True, custo: str = "bruto", aporte: float | None = None) -> ResultadoVariante:
    """`aporte`: R$ por ano (nº219); None = o do config."""
    cfg = ctx.cfg
    dados = ctx.dados(tratamento)
    rod = portfolio.calendario_rodadas(ctx.periodos, frequencia)
    mascara = variante.mascara(ctx)
    sel = variante.selecionar(ctx)
    m = (cfg.aporte_anual if aporte is None else float(aporte)) / (12 if frequencia == "M" else 4)
    cdi = ctx.cdi().to_numpy() if cfg.remunerar_caixa_cdi else None
    reinvestir = tratamento == "carteira"
    # nº190: no cenário `corretagem`, a régua A_ref, a ROT_ref e as variantes pagam a mesma corretagem; nº298 (achado 8):
    # e o caixa paga o carregamento do CDI investível, a régua do cenário
    kw = {"rebalancear": rod, "corretagem": custos.corretagem_do_custo(custo),
          "custo_caixa": portfolio.custo_caixa_do_cenario(ctx.periodos, custo) if cfg.remunerar_caixa_cdi else None}
    chave_agenda = (frequencia, tratamento, n, custo, aporte)
    if variante.mecanismo == "rotativa":
        motor = portfolio.simular_carteira_rotativa
        kw["aliquota_ganho_capital"] = aliquota_do_config(cfg)
        kw["regra_venda"] = regra_venda_da_variante(cfg, variante)
    elif variante.mecanismo == "tese":
        motor = portfolio.simular_carteira_tese
        kw["aliquota_ganho_capital"] = aliquota_do_config(cfg)
        if variante.alocacao != "teto":  # o P (nº272); H–K chamam o motor como antes
            kw["alocacao"] = variante.alocacao
        if variante.espelho_de is not None:
            agenda = ctx._agendas.get((variante.espelho_de,) + chave_agenda)
            if agenda is None:
                raise RuntimeError(f"{variante.chave}: rode antes a variante {variante.espelho_de} no mesmo cenário e N")
            # a CX do J (nº244) copia a agenda da mesma simulação; a do H e a do I, a trajetória única da variante; as
            # réguas do P (nº272), a agenda de compras novas, reforços e fração dele
            if isinstance(agenda, tese.AgendaProprietario):
                sel = tese.DecisorEspelhoProprietario(agenda)
            else:
                sel = tese.DecisorEspelhoPorSimulacao(agenda) if isinstance(agenda, dict) else tese.DecisorEspelho(agenda)
            if isinstance(agenda, dict):  # as 500 agendas só servem a esta CX: liberadas (a grade inteira não cabe na memória)
                ctx._agendas.pop((variante.espelho_de,) + chave_agenda)
    else:
        motor = portfolio.simular_carteira
    sims = 1 if variante.deterministico else (n_sims or cfg.n_sims)
    mc = monte_carlo.rodar_monte_carlo(dados, mascara, sel, n=n, m=m, n_sims=sims, seed_base=cfg.seed_base,
                                       reinvestir_dividendos=reinvestir, remunerar_caixa_cdi=cdi, motor=motor, motor_kwargs=kw)
    quotas = metrics.indice_quota_monte_carlo(mc)
    quota = metrics.agregar_distribuicao_larga(quotas)
    valor = monte_carlo.agregar_distribuicao(mc, coluna="valor_carteira")
    ilustrativa = motor(dados, mascara, sel, n=n, m=m, seed=cfg.seed_base, reinvestir_dividendos=reinvestir,
                        guardar_holdings=guardar_holdings, remunerar_caixa_cdi=cdi, **kw)
    operacional = _operacional_mediano(mc, ctx.periodos[int(np.argmax(rod))]) if variante.mecanismo in ("rotativa", "tese") else {}
    if variante.mecanismo == "tese" and variante.espelho_de is None and variante.guarda_agenda and variante.alocacao == "1n":
        ctx._agendas[(variante.chave,) + chave_agenda] = tese.AgendaProprietario.da_trajetoria(ilustrativa.historico)
    elif variante.mecanismo == "tese" and variante.espelho_de is None and variante.guarda_agenda:
        ctx._agendas[(variante.chave,) + chave_agenda] = (
            tese.Agenda.da_trajetoria(ilustrativa.historico) if variante.deterministico
            else {cfg.seed_base + int(i): tese.Agenda.da_trajetoria(g) for i, g in mc.groupby("sim", sort=True)})
    return ResultadoVariante(quota=quota.reindex(ctx.periodos), valor=valor.reindex(ctx.periodos), ilustrativa=ilustrativa,
                             n_sims=sims, n=n, cagr_sims=_cagr_por_simulacao(quotas.reindex(ctx.periodos),
                                                                            ctx.periodos[int(np.argmax(rod))]),
                             operacional=operacional)


def operacional_da_trajetoria(h: pd.DataFrame, inicio: str) -> dict:
    """
    As métricas operacionais de uma trajetória do motor rotativo (nº220), de `inicio` (1º mês de rodada) ao fim:
    giro anual = média, nos anos, do valor vendido por regra no ano ÷ o valor médio da carteira no ano; negócios
    (vendas por regra + compras), ordens e corretagem (só no cenário com corretagem), imposto pago e o número médio de
    posições.
    """
    h = h.loc[inicio:]
    ano = h.index.str[:4]
    vendido = h["valor_vendido_regra_periodo"].groupby(ano).sum() if "valor_vendido_regra_periodo" in h else None
    medio = h["valor_carteira"].where(h["valor_carteira"] > 0).groupby(ano).mean()
    giro = float((vendido / medio).replace([np.inf, -np.inf], np.nan).mean()) if vendido is not None else np.nan
    saida = {"giro_anual": giro,
             "negocios": float(h["negocios_periodo"].sum()) if "negocios_periodo" in h else np.nan,
             "ordens": float(h["ordens_periodo"].sum()), "corretagem": float(h["corretagem_periodo"].sum()),
             "imposto": float(h["imposto_pago_periodo"].sum()) if "imposto_pago_periodo" in h else 0.0,
             "posicoes_medias": float(h["n_ativos_carteira"].mean()),
             "travadas_medias": float(h["posicoes_travadas_periodo"].mean()) if "posicoes_travadas_periodo" in h else 0.0}
    if "fracao_investida_periodo" in h:  # motor de tese (nº224)
        valor = h["valor_carteira"].where(h["valor_carteira"] > 0)
        compras = float(h["compras_novas_periodo"].sum())
        saida.update({
            "fracao_caixa": float((h["caixa_ocioso_fim_periodo"] / valor).mean()),
            "meses_sem_posicao": float((h["n_ativos_carteira"] == 0).mean()),
            "margem_media_compra": float(h["margem_compra_soma_periodo"].sum() / compras) if compras else np.nan,
            "compras_novas": compras,
            "vendas_realizada": float(h["vendas_realizada_periodo"].sum()),
            "vendas_quebrada": float(h["vendas_quebrada_periodo"].sum()),
        })
        if "vendas_quebrada_qualidade_periodo" in h:  # a (c) do K (nº249); 0 nos outros estudos do motor de tese
            saida["vendas_quebrada_qualidade"] = float(h["vendas_quebrada_qualidade_periodo"].sum())
        # o I (nº230): métodos aplicáveis, divergência e largura médios nas compras novas
        for col in h.columns:
            if col.endswith("_compra_soma_periodo") and col != "margem_compra_soma_periodo":
                nome = col[: -len("_compra_soma_periodo")]
                saida[f"{nome}_media_compra"] = float(h[col].sum() / compras) if compras else np.nan
    return saida


def _operacional_mediano(mc: pd.DataFrame, inicio: str) -> dict:
    """A mediana, entre as simulações, das métricas operacionais de cada trajetória (nº220)."""
    por_sim = [operacional_da_trajetoria(g.sort_index(), inicio) for _, g in mc.groupby("sim")]
    return {k: float(np.nanmedian([d[k] for d in por_sim])) for k in por_sim[0]} if por_sim else {}


def prazo_medio_permanencia(r: ResultadoVariante, periodos: list[str]) -> float:
    """
    Prazo médio de permanência, em meses, na trajetória ilustrativa (nº220): da 1ª compra da posição à venda (por regra
    ou ao último preço por fim de série) ou, na posição aberta no fim, ao último mês da janela. A perda total entra
    também (a posição ficou até o fim da série).
    """
    pos = {p: i for i, p in enumerate(periodos)}
    prazos = [pos[v["periodo"]] - pos[v["compra"]] for v in r.ilustrativa.vendas if v.get("compra") in pos and v["periodo"] in pos]
    prazos += [len(periodos) - 1 - pos[c] for c in r.ilustrativa.compra_das_abertas.values() if c in pos]
    return float(np.mean(prazos)) if prazos else np.nan


def variantes_da_rodada(cfg: config_mod.ConfigBacktest, variantes: list[Variante] | None = None,
                        referencia_aleatoria: bool | None = None) -> list[Variante]:
    """As variantes que `rodar_estudo` roda: as do estudo (ou as dadas), mais o `A_ref` em todo estudo que não é
    aleatório e a rotação sorteada nos que usam o motor rotativo (nº181)."""
    variantes = list(variantes) if variantes is not None else variantes_do_estudo(cfg)
    if referencia_aleatoria is None:
        referencia_aleatoria = cfg.extra.get("tipo", "aleatorio") != "aleatorio"
    if referencia_aleatoria and all(v.chave != CHAVE_REFERENCIA for v in variantes):
        variantes = variantes + [variante_referencia()]
    rotativo = any(v.mecanismo == "rotativa" and v.chave not in CHAVES_REFERENCIA and not eh_referencia(v) for v in variantes)
    if referencia_aleatoria and rotativo and all(v.chave != CHAVE_ROTACAO for v in variantes):
        variantes = variantes + [variante_rotacao_sorteada(cfg)]
    return variantes


def rodar_estudo(
    cfg: config_mod.ConfigBacktest,
    variantes: list[Variante] | None = None,
    cenarios: list | None = None,
    ns: list[int] | None = None,
    contexto: Contexto | None = None,
    referencia_aleatoria: bool | None = None,
    guardar_holdings: bool = True,
    progresso: bool = False,
    n_sims_grade: int | None = None,
    ns_corretagem: list[int] | None = None,
) -> ResultadoEstudo:
    """
    Roda a matriz de um estudo: cada variante × cada cenário (frequência ×
    tratamento × custo × aporte, `config.Cenario`; padrão: os 12 no aporte do
    config; `config.cenarios_da_grade()` = os 12 + os com corretagem nos outros
    aportes, nº219) × cada N de `ns` (padrão: só `cfg.n`). `cenarios` aceita
    `Cenario`, tuplas (frequência, tratamento[, custo[, aporte]]) ou nomes. `n_sims_grade`: simulações das variantes
    aleatórias nos N diferentes de `cfg.n` (a grade da interface, nº171); o N
    padrão roda sempre `cfg.n_sims`. `ns_corretagem`: os N dos cenários com
    corretagem (padrão: os mesmos de `ns`; nº190).
    """
    ctx = contexto or preparar_contexto(cfg)
    if dataclasses.replace(cfg, extra={}) != dataclasses.replace(ctx.cfg, extra={}):
        # as simulações usam ctx.cfg e as tabelas/benchmarks usam cfg: misturar daria comparação errada (nº176)
        raise ValueError("rodar_estudo: cfg diferente do cfg do contexto -- monte o contexto com o mesmo cfg (ou use Contexto.com_extra)")
    variantes = variantes_da_rodada(cfg, variantes, referencia_aleatoria)
    cenarios = [config_mod.como_cenario(c) for c in (cenarios if cenarios is not None else config_mod.CENARIOS)]
    ns = list(ns) if ns is not None else [cfg.n]
    ns_corretagem = list(ns_corretagem) if ns_corretagem is not None else ns

    resultados, bench, inicio = {}, {}, {}
    cdi_r, ibov_r = ctx.cdi(), ctx.ibovespa()
    for c in cenarios:
        nome = c.nome
        rod = portfolio.calendario_rodadas(ctx.periodos, c.frequencia)
        inicio[nome] = ctx.periodos[int(np.argmax(rod))]
        aporte_anual = config_mod.aporte_do_cenario(c, cfg.aporte_anual)
        aporte = pd.Series(np.where(rod, aporte_anual / (12 if c.frequencia == "M" else 4), 0.0), index=ctx.periodos)
        bench[nome] = _benchmarks_do_cenario(cdi_r, ibov_r, aporte, c.custo)
        for v in variantes:
            if v.pendente is not None or (v.so_cenarios is not None and nome not in v.so_cenarios):
                continue
            for n in (ns if c.custo == "bruto" else ns_corretagem):
                if v.so_n_padrao and n != cfg.n:
                    continue
                if progresso:
                    print(f"  {nome} · {v.chave} · N={n}", flush=True)
                sims = None if (n == cfg.n or n_sims_grade is None) else n_sims_grade
                resultados[(v.chave, nome, n)] = rodar_variante(ctx, v, c.frequencia, c.tratamento, n, n_sims=sims,
                                                                guardar_holdings=guardar_holdings and n == cfg.n,
                                                                custo=c.custo, aporte=aporte_anual)
    return ResultadoEstudo(cfg=cfg, periodos=ctx.periodos, variantes=variantes, cenarios=cenarios, resultados=resultados,
                           benchmarks=bench, contexto=ctx, inicio_efetivo=inicio)


# ---------------------------------------------------------------------------
# Cache do resultado (nº249, D4): o notebook lê o que a exportação gravou com a mesma chave
# ---------------------------------------------------------------------------

CACHE_RESULTADOS_DIR = data_io.DATA_DIR / "cache" / "resultados"  # fora do git (data/ não é versionado)
MOTOR_DIR = Path(__file__).resolve().parent


def hash_motor() -> str:
    """sha256 (16 hex) do código do motor: todo `.py` de `src/engine/`, com o caminho relativo — qualquer mudança no
    código troca a chave do cache."""
    h = __import__("hashlib").sha256()
    for f in sorted(MOTOR_DIR.rglob("*.py")):
        if "__pycache__" in f.parts:
            continue
        h.update(f.relative_to(MOTOR_DIR).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def impressao_dados() -> list:
    """
    (caminho, tamanho, data de modificação) de cada `.parquet`/`.json` de `data/` (sem o cache, os backups e as
    planilhas de extração) e (caminho, sha256 do conteúdo) de cada `.csv` da raiz de `data/` -- as tabelas escritas à
    mão que o motor lê, como `eventos_societarios.csv` (nº280; nº298, A7-03): qualquer dado regravado troca a chave,
    além do sha da base final. Limitação registrada (nº298, A7-04): um parquet trocado por outro de mesmo tamanho e
    mesma data de modificação não troca a chave (o sha de todos os arquivos a cada leitura custaria minutos).
    """
    saida = []
    for f in sorted(data_io.DATA_DIR.rglob("*")):
        rel = f.relative_to(data_io.DATA_DIR)
        if not f.is_file() or rel.parts[0] == "cache" or rel.parts[0].startswith("_backup") or "atributos" in rel.parts:
            continue
        if f.suffix == ".csv" and len(rel.parts) == 1:
            saida.append([rel.as_posix(), __import__("hashlib").sha256(f.read_bytes()).hexdigest()[:16]])
        elif f.suffix in (".parquet", ".json"):
            st = f.stat()
            saida.append([rel.as_posix(), st.st_size, st.st_mtime_ns])
    return saida


def definicao_variante(v: Variante) -> dict:
    """Os campos de dado da variante (sem as funções de máscara e seleção): duas variantes com a mesma chave e outra
    regra (mecanismo, família, método, venda, alocação...) dão chaves de cache diferentes (nº298, A7-04)."""
    return {f.name: getattr(v, f.name) for f in dataclasses.fields(v) if f.name not in ("mascara", "selecionar")}


def versoes_bibliotecas() -> dict:
    """As versões que podem mudar um número: o Python e as bibliotecas numéricas (nº298, A7-04)."""
    import platform
    import scipy
    return {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__}


def chave_cache(cfg: config_mod.ConfigBacktest, variantes: list[Variante] | None = None, cenarios: list | None = None) -> str:
    """A chave do resultado (nº249, D4): o config, as variantes (com a definição de cada uma), os cenários, o sha da
    base final, o hash de `src/engine/`, a impressão dos arquivos de dado e as versões das bibliotecas. Mesma chave =
    mesmo resultado, bit a bit."""
    variantes = list(variantes) if variantes is not None else variantes_do_estudo(cfg)
    cenarios = [config_mod.como_cenario(c).nome for c in (cenarios if cenarios is not None else config_mod.CENARIOS)]
    corpo = {"cfg": dataclasses.asdict(cfg), "variantes": [definicao_variante(v) for v in variantes], "cenarios": cenarios,
             "base": data_io.versao_base_final()["sha256_12_base_final"], "motor": hash_motor(), "dados": impressao_dados(),
             "versoes": versoes_bibliotecas()}
    texto = json.dumps(corpo, sort_keys=True, default=str, ensure_ascii=False)
    return __import__("hashlib").sha256(texto.encode()).hexdigest()[:20]


def _arquivo_cache(cfg: config_mod.ConfigBacktest) -> Path:
    return CACHE_RESULTADOS_DIR / f"{cfg.estudo}.pkl"


def gravar_cache_estudo(res: ResultadoEstudo, chave: str, ns: list[int] | None = None,
                        ns_corretagem: list[int] | None = None, guardar_holdings: bool = True) -> Path | None:
    """Grava o resultado (sem o contexto, sem as tabelas de robustez já calculadas e com as variantes pelas chaves: elas
    guardam funções, refeitas na leitura) com a chave e os N rodados; 1 arquivo por estudo, o novo substitui o
    anterior. Falha ao gravar só avisa (o cache é atalho, não resultado)."""
    import pickle
    ns = list(ns) if ns is not None else [res.cfg.n]
    dados = {"chave": chave, "ns": ns, "ns_corretagem": list(ns_corretagem) if ns_corretagem is not None else ns,
             "guardar_holdings": guardar_holdings, "n_sims": res.cfg.n_sims,
             "variantes": [v.chave for v in res.variantes],
             "res": dataclasses.replace(res, contexto=None, _robustez={}, variantes=[])}
    destino = _arquivo_cache(res.cfg)
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump(dados, f, protocol=pickle.HIGHEST_PROTOCOL)
        tmp.replace(destino)
    except Exception as e:  # noqa: BLE001
        print(f"cache do estudo {res.cfg.estudo} não gravado ({type(e).__name__}: {e})")
        return None
    return destino


def ler_cache_estudo(cfg: config_mod.ConfigBacktest, chave: str, guardar_holdings: bool = True,
                     variantes: list[Variante] | None = None) -> ResultadoEstudo | None:
    """O resultado gravado com a mesma chave, só no N padrão (o da grade da exportação é, bit a bit, o de uma rodada só
    no N padrão), com as variantes refeitas por `variantes_da_rodada`; None se não há arquivo, a chave difere ou o N
    padrão não foi rodado nos dois custos."""
    import pickle
    arquivo = _arquivo_cache(cfg)
    if not arquivo.exists():
        return None
    try:
        with open(arquivo, "rb") as f:
            dados = pickle.load(f)
        # um pickle legível de outro formato (lista, dict sem os campos) também re-simula (nº298, A7-05)
        if not isinstance(dados, dict) or not isinstance(dados.get("res"), ResultadoEstudo):
            raise ValueError("formato inesperado")
        if (dados.get("chave") != chave or cfg.n not in (dados.get("ns") or []) or cfg.n not in (dados.get("ns_corretagem") or [])
                or dados.get("n_sims") != cfg.n_sims or (guardar_holdings and not dados.get("guardar_holdings"))):
            return None
    except Exception as e:  # noqa: BLE001
        print(f"cache do estudo {cfg.estudo} ilegível ({type(e).__name__}); re-simulando")
        return None
    refeitas = variantes_da_rodada(cfg, variantes)
    if [v.chave for v in refeitas] != dados.get("variantes"):
        return None
    res = dados["res"]
    res.variantes = refeitas
    res.resultados = {k: v for k, v in res.resultados.items() if k[2] == cfg.n}
    return res


def rodar_ou_ler_estudo(cfg: config_mod.ConfigBacktest, variantes: list[Variante] | None = None, cenarios: list | None = None,
                        contexto: Contexto | None = None, guardar_holdings: bool = True) -> ResultadoEstudo:
    """
    O que o notebook chama (nº249, D4): o resultado gravado pela exportação (ou por uma rodada anterior do notebook)
    com a mesma chave (`chave_cache`: config, variantes, cenários, sha da base, hash de `src/engine/`, dado), no N
    padrão; se a chave não bate, roda o runner (`rodar_estudo`) e grava. As tabelas saem iguais nos dois caminhos.
    """
    ctx = contexto or preparar_contexto(cfg)
    if dataclasses.replace(cfg, extra={}) != dataclasses.replace(ctx.cfg, extra={}):
        raise ValueError("rodar_ou_ler_estudo: cfg diferente do cfg do contexto")
    chave = chave_cache(cfg, variantes, cenarios)
    res = ler_cache_estudo(cfg, chave, guardar_holdings, variantes)
    if res is not None:
        print(f"Resultado lido do cache ({_arquivo_cache(cfg).name}, chave {chave}): sem re-simular.")
        res.contexto = ctx
        return res
    print(f"Sem resultado gravado com a chave {chave}: rodando o runner.")
    res = rodar_estudo(cfg, variantes=variantes, cenarios=cenarios, contexto=ctx, guardar_holdings=guardar_holdings)
    gravar_cache_estudo(res, chave, guardar_holdings=guardar_holdings)
    return res


# ---------------------------------------------------------------------------
# Tabelas
# ---------------------------------------------------------------------------


def blocos_12m(serie: pd.Series, janela_meses: int = 12) -> pd.DataFrame:
    """
    Blocos não sobrepostos de `janela_meses` retornos mensais. O 1º ponto do
    recorte é a base (quota 1,0 no 1º mês de rodada), então o 1º bloco também
    tem `janela_meses` retornos (nº176).
    """
    return metrics.retornos_por_bloco(serie.iloc[1:], janela_meses, base=float(serie.iloc[0]), periodos_por_ano=PERIODOS_POR_ANO)


def _linha_metricas(quota: pd.Series, cdi_r: pd.Series) -> dict:
    ret = quota.pct_change()
    ret.iloc[0] = 0.0
    # a quota vale 1,0 no fim do 1º mês (carteira e benchmarks): são len - 1 meses de retorno
    n_per = len(quota) - 1
    cagr = metrics.cagr(float(quota.iloc[0]), float(quota.iloc[-1]), n_per, periodos_por_ano=PERIODOS_POR_ANO) if quota.iloc[0] > 0 else np.nan
    dd = metrics.max_drawdown(quota)
    return {
        "CAGR": cagr,
        "Volatilidade": metrics.volatilidade_anualizada(ret.iloc[1:], periodos_por_ano=PERIODOS_POR_ANO),
        "Drawdown máximo": dd,
        "Sharpe": metrics.sharpe_ratio(ret, cdi_r.reindex(ret.index), periodos_por_ano=PERIODOS_POR_ANO),
        "Sortino": metrics.sortino_ratio(ret, cdi_r.reindex(ret.index), periodos_por_ano=PERIODOS_POR_ANO),
        "Calmar": metrics.calmar_ratio(cagr, dd),
    }


def tabela_resumo(res: ResultadoEstudo, cenarios: list[str] | None = None, n: int | None = None) -> pd.DataFrame:
    """
    Por (cenário, variante) e para CDI e Ibovespa: CAGR, volatilidade,
    drawdown, Sharpe, Sortino e Calmar sobre o índice de quota (mediana das
    simulações), mais o excesso de CAGR sobre o CDI e sobre o aleatório A, o
    valor final mediano (R$ do último mês) e o aporte total em R$ nominais e
    corrigido pelo IPCA até o último mês (nº155) — o valor final já está em R$
    do último mês, a correção que importa é a do dinheiro aportado.
    """
    cdi_r = res.contexto.cdi() if res.contexto else benchmarks.retorno_cdi("M").reindex(res.periodos)
    deflator = benchmarks.fator_deflator_ipca(res.periodos, res.periodos[-1])
    linhas = {}
    for nome in res.nomes_cenarios():
        if cenarios is not None and nome not in cenarios:
            continue
        b = res.benchmarks[nome]
        aporte = {"Aporte total (R$)": float(b["aporte"].sum()),
                  f"Aporte total (R$ de {res.periodos[-1]})": float((b["aporte"] * deflator).sum())}
        ref = res.resultados.get(("A", nome, n or res.cfg.n)) or res.resultados.get((CHAVE_REFERENCIA, nome, n or res.cfg.n))
        cagr_ref = _linha_metricas(res.recorte(nome, ref.quota["mediana"]), cdi_r)["CAGR"] if ref is not None else np.nan
        rot = res.resultados.get((CHAVE_ROTACAO, nome, n or res.cfg.n))
        cagr_rot = _linha_metricas(res.recorte(nome, rot.quota["mediana"]), cdi_r)["CAGR"] if rot is not None else None
        cagr_cdi = _linha_metricas(res.recorte(nome, b["quota_cdi"]), cdi_r)["CAGR"]
        for v in res.simuladas():
            r = res.resultados.get((v.chave, nome, n or res.cfg.n))
            if r is None:
                continue
            linha = _linha_metricas(res.recorte(nome, r.quota["mediana"]), cdi_r)
            linha["Excesso de CAGR sobre o CDI"] = linha["CAGR"] - cagr_cdi
            linha["Excesso de CAGR sobre o aleatório A"] = linha["CAGR"] - cagr_ref
            if cagr_rot is not None:
                linha["Excesso de CAGR sobre a rotação sorteada"] = linha["CAGR"] - cagr_rot
            r_f = res.resultados.get((PREFIXO_F + v.chave, nome, n or res.cfg.n))
            if r_f is not None and not eh_referencia(v):  # nº220: G − F na mesma métrica
                linha["Excesso de CAGR sobre o F (mesma métrica)"] = linha["CAGR"] - _linha_metricas(
                    res.recorte(nome, r_f.quota["mediana"]), cdi_r)["CAGR"]
            r_cx = res.resultados.get((PREFIXO_CX + v.chave, nome, n or res.cfg.n))
            if r_cx is not None and not eh_referencia(v):  # nº224: H − o aleatório com a mesma regra de caixa
                linha["Excesso de CAGR sobre o " + REFERENCIA_CX.lower()] = linha["CAGR"] - _linha_metricas(
                    res.recorte(nome, r_cx.quota["mediana"]), cdi_r)["CAGR"]
            r_qn = res.resultados.get((PREFIXO_QN + v.chave, nome, n or res.cfg.n))
            if r_qn is not None and not eh_referencia(v):  # nº272: P − a qualidade sem preço com a mesma agenda
                linha["Excesso de CAGR sobre a " + REFERENCIA_QUALIDADE.lower()] = linha["CAGR"] - _linha_metricas(
                    res.recorte(nome, r_qn.quota["mediana"]), cdi_r)["CAGR"]
            linha["Valor final mediano (R$)"] = float(r.valor["mediana"].iloc[-1])
            linha.update(aporte)
            linhas[(nome, v.rotulo)] = linha
        for chave, rot in (("cdi", "CDI"), ("ibovespa", "Ibovespa")):
            linha = _linha_metricas(res.recorte(nome, b[f"quota_{chave}"]), cdi_r)
            if chave == "cdi":
                linha.update({"Sharpe": np.nan, "Sortino": np.nan})
            linha["Excesso de CAGR sobre o CDI"] = linha["CAGR"] - cagr_cdi
            linha["Excesso de CAGR sobre o aleatório A"] = linha["CAGR"] - cagr_ref
            if cagr_rot is not None:
                linha["Excesso de CAGR sobre a rotação sorteada"] = linha["CAGR"] - cagr_rot
            linha["Valor final mediano (R$)"] = float(b[f"valor_{chave}"].iloc[-1])
            linha.update(aporte)
            linhas[(nome, rot)] = linha
    t = pd.DataFrame(linhas).T
    t.index.names = ["cenario", "serie"]
    return t


def tabela_vitorias_blocos(res: ResultadoEstudo, janela_meses: int = 12, n: int | None = None) -> pd.DataFrame:
    """Blocos não sobrepostos de `janela_meses` em que a mediana da variante bateu CDI, Ibovespa e o aleatório A."""
    linhas = {}
    for nome in res.nomes_cenarios():
        b = res.benchmarks[nome]
        refs = {"CDI": res.recorte(nome, b["quota_cdi"]), "Ibovespa": res.recorte(nome, b["quota_ibovespa"])}
        ref_a = res.resultados.get(("A", nome, n or res.cfg.n)) or res.resultados.get((CHAVE_REFERENCIA, nome, n or res.cfg.n))
        if ref_a is not None:
            refs["Aleatório A"] = res.recorte(nome, ref_a.quota["mediana"])
        ref_rot = res.resultados.get((CHAVE_ROTACAO, nome, n or res.cfg.n))
        if ref_rot is not None:
            refs["Rotação sorteada"] = res.recorte(nome, ref_rot.quota["mediana"])
        blocos_ref = {k: blocos_12m(s, janela_meses).set_index("fim")["retorno_periodo"]
                      for k, s in refs.items()}
        for v in res.simuladas():
            r = res.resultados.get((v.chave, nome, n or res.cfg.n))
            if r is None or eh_referencia(v) or v.chave == "A":
                continue
            bv = blocos_12m(res.recorte(nome, r.quota["mediana"]), janela_meses).set_index("fim")["retorno_periodo"]
            linha = {"n_blocos": int(len(bv))}
            for k, br in blocos_ref.items():
                comp = pd.concat([bv, br], axis=1, keys=["v", "r"]).dropna()
                linha[f"venceu {k}"] = int((comp["v"] > comp["r"]).sum())
            linhas[(nome, v.rotulo)] = linha
        for k in ("CDI", "Ibovespa"):
            if ref_a is None:
                continue
            comp = pd.concat([blocos_ref["Aleatório A"], blocos_ref[k]], axis=1, keys=["v", "r"]).dropna()
            linhas[(nome, "Aleatório A x " + k)] = {"n_blocos": int(len(comp)), f"venceu {k}": int((comp["v"] > comp["r"]).sum())}
    t = pd.DataFrame(linhas).T
    t.index.names = ["cenario", "serie"]
    return t


REFERENCIAS_ROBUSTEZ = ("CDI", "Ibovespa", "Aleatório A", "Rotação sorteada", "F (mesma métrica)", REFERENCIA_CX,
                         REFERENCIA_I_PRINCIPAL, REFERENCIA_J_PRINCIPAL, REFERENCIA_QUALIDADE)
# referências que são uma variante rodada dentro do estudo (o K, nº249): a chave da série de referência
REFERENCIAS_VARIANTE = {REFERENCIA_I_PRINCIPAL: PREFIXO_I + CHAVES_SELECAO["com_confianca"],
                        REFERENCIA_J_PRINCIPAL: PREFIXO_J + "QMJ"}
# referências que mudam com a variante (nº220, nº224): a chave da régua é o prefixo + a chave da variante
REFERENCIAS_PAREADAS = {"F (mesma métrica)": PREFIXO_F, REFERENCIA_CX: PREFIXO_CX, REFERENCIA_QUALIDADE: PREFIXO_QN}


def _quota_referencia(res: ResultadoEstudo, nome: str, referencia: str, n: int):
    """(quota mediana da referência no cenário, o `ResultadoVariante` dela quando é uma régua aleatória)."""
    b = res.benchmarks[nome]
    if referencia in REFERENCIAS_PAREADAS:  # a referência muda com a variante: tratada em tabela_robustez (nº220)
        return None, None
    if referencia == "CDI":
        return b["quota_cdi"], None
    if referencia == "Ibovespa":
        return b["quota_ibovespa"], None
    if referencia == "Rotação sorteada":
        r = res.resultados.get((CHAVE_ROTACAO, nome, n))
    elif referencia == "Aleatório A":
        r = res.resultados.get(("A", nome, n)) or res.resultados.get((CHAVE_REFERENCIA, nome, n))
    elif referencia in REFERENCIAS_VARIANTE:
        r = res.resultados.get((REFERENCIAS_VARIANTE[referencia], nome, n))
    else:
        raise ValueError(f"referência desconhecida: {referencia!r} (use uma de {REFERENCIAS_ROBUSTEZ})")
    return (None, None) if r is None else (r.quota["mediana"], r)


def _cagr_quota(q: pd.Series) -> float:
    # razão negativa: sem taxa composta (NaN, nunca um número complexo — nº226)
    if len(q) < 2 or not q.iloc[0] > 0 or q.iloc[-1] < 0:
        return np.nan
    return float(q.iloc[-1] / q.iloc[0]) ** (PERIODOS_POR_ANO / (len(q) - 1)) - 1


def janela_inferencia(res: ResultadoEstudo) -> str:
    """
    Base da janela comum da inferência (nº192): o último dos 1ºs meses de rodada
    dos cenários do estudo (o de março no trimestral). Os retornos testados
    começam no mês seguinte, em todas as séries — a reamostragem é conjunta.
    """
    return max(res.inicio_efetivo.get(c, res.periodos[0]) for c in res.nomes_cenarios())


def tabela_robustez(res: ResultadoEstudo, referencia: str = "CDI", n: int | None = None,
                    n_bootstrap: int = robustez.N_BOOTSTRAP, seed: int | None = None,
                    aporte: float | None = None, inicio: str | None = None) -> pd.DataFrame:
    """
    Por (cenário, variante), o teste do excesso sobre `referencia` ("CDI",
    "Ibovespa", "Aleatório A" ou "Rotação sorteada") da decisão nº192:

    - excesso de log-retorno mensal anualizado (12·d̄) e a diferença de CAGR
      (esta na janela do cenário, como a `tabela_resumo`);
    - bootstrap estacionário (bloco médio de 12 meses, `n_bootstrap` réplicas),
      studentizado pelo erro HAC de Newey-West (12 defasagens), H0 imposta por
      centragem: p unilateral; o p de Newey-West pela normal como conferência;
    - IC de 90% e 95% do excesso (percentil-t) e o menor excesso detectável com
      80% de poder a 5%;
    - Romano-Wolf sobre a distribuição bootstrap conjunta (os mesmos índices em
      todas as séries) em duas famílias — as variantes da mesma família dentro do
      cenário, e a família global do estudo (as mesmas variantes em todos os
      cenários) — e Holm dentro do cenário como conferência;
    - nas variantes determinísticas contra uma régua aleatória (A ou rotação
      sorteada): o p de aleatorização e o percentil do CAGR da estratégia na
      distribuição de CAGR das simulações da régua.

    Toda série é testada na janela comum aos cenários do estudo
    (`janela_inferencia`). O resultado fica em cache no `res` (o bootstrap custa).

    `aporte` (nº219): as famílias são as dos 12 cenários daquele aporte (os brutos, comuns a todos, e os com
    corretagem nele); None = o aporte do config, que reproduz as famílias de antes da grade de aporte.

    `inicio` (a leitura descritiva do I, nº230): a base da janela (o mês anterior ao 1º retorno testado) e do CAGR; sem
    o p de aleatorização, que usa o CAGR das simulações na janela do cenário. None = a janela comum de sempre.
    """
    n = n or res.cfg.n
    aporte = res.cfg.aporte_anual if aporte is None else float(aporte)
    chave_cache = (referencia, n, n_bootstrap, seed, aporte) + (() if inicio is None else (inicio,))
    if chave_cache in res._robustez:
        return res._robustez[chave_cache].copy()
    base = janela_inferencia(res) if inicio is None else inicio

    def cagr_janela(nome, q):
        return _cagr_quota(res.recorte(nome, q)) if inicio is None else _cagr_quota(q.loc[inicio:])

    regua = referencia in ("Aleatório A", "Rotação sorteada")
    por_variante = referencia in REFERENCIAS_PAREADAS
    variante_fixa = referencia in REFERENCIAS_VARIANTE  # o I e o J dentro do K: só as variantes testadas, sem aleatorização
    linhas, testes = [], []
    for nome in res.cenarios_do_aporte(aporte):
        q_ref, r_ref = _quota_referencia(res, nome, referencia, n)
        if q_ref is None and not por_variante:
            continue
        if not por_variante:
            ret_ref = q_ref.loc[base:].pct_change().iloc[1:]
            cagr_ref = cagr_janela(nome, q_ref)
        for v in res.simuladas():
            r = res.resultados.get((v.chave, nome, n))
            if r is None or ((regua or por_variante or variante_fixa) and (v.chave in CHAVES_REFERENCIA or eh_referencia(v))):
                continue
            if por_variante:
                r_ref = res.resultados.get((REFERENCIAS_PAREADAS[referencia] + v.chave, nome, n))
                if r_ref is None:
                    continue
                q_ref = r_ref.quota["mediana"]
                ret_ref = q_ref.loc[base:].pct_change().iloc[1:]
                cagr_ref = cagr_janela(nome, q_ref)
            ret = r.quota["mediana"].loc[base:].pct_change().iloc[1:]
            d = excesso_testavel(robustez.excesso_log(ret.to_numpy(), ret_ref.reindex(ret.index).to_numpy()),
                                 f"{v.chave} × {referencia} em {nome}", ret.index)
            cagr = cagr_janela(nome, r.quota["mediana"])
            linha = {"cenario": nome, "serie": v.rotulo, "familia": v.familia, "CAGR": cagr,
                     f"diferença de CAGR vs {referencia}": cagr - cagr_ref}
            # aleatorização contra a régua sorteada: A, rotação sorteada e, pareada por variante, a CX_ref (nº224)
            aleatoria = r_ref is not None and r_ref.cagr_sims is not None and r_ref.n_sims > 1
            if (regua or por_variante) and v.deterministico and aleatoria and inicio is None:
                linha["p aleatorização"], linha["percentil na referência"] = robustez.p_aleatorizacao(cagr, r_ref.cagr_sims)
            linhas.append(linha)
            testes.append(d)
    if not linhas:
        res._robustez[chave_cache] = pd.DataFrame()
        return pd.DataFrame()
    T = len(testes[0])
    if any(len(d) != T for d in testes):
        raise RuntimeError("tabela_robustez: séries com comprimentos diferentes na janela comum")
    rng = np.random.default_rng(res.cfg.seed_base if seed is None else seed)
    indices = robustez.indices_bootstrap_estacionario(T, n_bootstrap, robustez.BLOCO_MEDIO, rng)
    t_obs = np.full(len(linhas), np.nan)
    t_estrela = np.full((n_bootstrap, len(linhas)), np.nan)
    for i, (linha, d) in enumerate(zip(linhas, testes)):
        te = robustez.teste_excesso(d, indices)
        t_obs[i], t_estrela[:, i] = te["t"], te["t_estrela"]
        linha.update({
            "excesso anualizado (log)": te["excesso_anual"],
            "IC90 inferior": te["ic90"][0], "IC90 superior": te["ic90"][1],
            "IC95 inferior": te["ic95"][0], "IC95 superior": te["ic95"][1],
            "t (Newey-West)": te["t"], "p bootstrap (bruto)": te["p_bootstrap"], "p Newey-West": te["p_nw"],
            "excesso mínimo detectável (80%)": te["minimo_detectavel"], "meses testados": T,
        })
    t = pd.DataFrame(linhas)
    for coluna, chaves in (("cenário", ["cenario", "familia"]), ("global", ["familia"])):
        t[f"p Romano-Wolf ({coluna})"] = np.nan
        t[f"n testes ({coluna})"] = 0
        for _, grupo in t.groupby(chaves, sort=False):
            pos = grupo.index.to_numpy()
            t.loc[pos, f"p Romano-Wolf ({coluna})"] = robustez.romano_wolf(t_obs[pos], t_estrela[:, pos])
            t.loc[pos, f"n testes ({coluna})"] = int(np.isfinite(t_obs[pos]).sum())
            if coluna == "cenário":
                t.loc[pos, "p Holm (cenário)"] = robustez.holm(t.loc[pos, "p bootstrap (bruto)"].to_numpy(dtype=float))
    for c in ("p aleatorização", "percentil na referência"):
        if c not in t:
            t[c] = np.nan
    ordem = ["CAGR", f"diferença de CAGR vs {referencia}", "excesso anualizado (log)", "IC90 inferior", "IC90 superior",
             "IC95 inferior", "IC95 superior", "t (Newey-West)", "p bootstrap (bruto)", "p Newey-West",
             "p Romano-Wolf (cenário)", "p Romano-Wolf (global)", "p Holm (cenário)", "n testes (cenário)",
             "n testes (global)", "excesso mínimo detectável (80%)", "p aleatorização", "percentil na referência",
             "meses testados", "familia"]
    t = t.set_index(["cenario", "serie"])[ordem]
    res._robustez[chave_cache] = t
    return t.copy()


def tabela_reguas_rotacao(res: ResultadoEstudo, resumo: pd.DataFrame, cenario: str) -> pd.DataFrame:
    """
    As réguas de um estudo rotativo (F, G) num cenário, da `tabela_resumo`: por variante, o CAGR e o excesso de CAGR
    sobre o CDI, o Ibovespa, o aleatório A e a rotação sorteada (nº181) e a fração mecânica ((rotação − A) ÷ (variante
    − A), a parte do excesso sobre o A que a rotação sorteada já tem; só onde a variante passa o A); no G, também o CAGR
    do F na mesma métrica e G − F (nº220). Uma linha para a própria rotação sorteada.
    """
    t = resumo.loc[cenario]
    v_rot = next(v for v in res.variantes if v.chave == CHAVE_ROTACAO)
    v_a = next(v for v in res.variantes if v.chave == CHAVE_REFERENCIA)
    rot, a = t.loc[v_rot.rotulo, "CAGR"], t.loc[v_a.rotulo, "CAGR"]
    cdi, ibov = t.loc["CDI", "CAGR"], t.loc["Ibovespa", "CAGR"]
    linhas = {}
    for v in res.simuladas():
        if eh_referencia(v) or v.chave in CHAVES_REFERENCIA:
            continue
        cagr = t.loc[v.rotulo, "CAGR"]
        linha = {"CAGR": cagr}
        rotulo_f = "F · " + v.rotulo
        if rotulo_f in t.index:  # o G (nº220): o F na mesma métrica
            linha.update({"CAGR F": t.loc[rotulo_f, "CAGR"], "G − F": cagr - t.loc[rotulo_f, "CAGR"]})
        linha.update({"− CDI": cagr - cdi, "− Ibovespa": cagr - ibov, "− aleatório A": cagr - a, "− rotação sorteada": cagr - rot,
                      "fração mecânica": (rot - a) / (cagr - a) if cagr > a else float("nan")})
        linhas[v.rotulo] = linha
    linhas[v_rot.rotulo] = {"CAGR": rot, "− CDI": rot - cdi, "− Ibovespa": rot - ibov, "− aleatório A": rot - a}
    return pd.DataFrame(linhas).T


def tabela_cenarios(res: ResultadoEstudo, coluna: str = "CAGR", resumo: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    A comparação entre cenários (nº160, nº190): uma linha por série (variantes,
    CDI, Ibovespa), uma coluna por cenário com `coluna` da `tabela_resumo`, e os
    quatro efeitos isolados — frequência (M − Q, reinvestindo na carteira),
    dividendo reinvestido (carteira − nenhum, Q), destino do dividendo (ação −
    carteira, Q) e corretagem (com corretagem − bruto, Q, carteira). Só compara
    cenários que mudam uma dimensão por vez.
    """
    resumo = tabela_resumo(res) if resumo is None else resumo
    t = resumo[coluna].unstack("cenario")
    t = t[[c for c in res.nomes_cenarios() if c in t.columns]]
    efeitos = {
        "M − Q (carteira)": ("M_carteira", "Q_carteira"),
        "carteira − nenhum (Q)": ("Q_carteira", "Q_nenhum"),
        "ação − carteira (Q)": ("Q_acao", "Q_carteira"),
        "corretagem − bruto (Q, carteira)": ("Q_carteira_corretagem", "Q_carteira"),
    }
    for aporte in res.aportes():  # nº219: o mesmo efeito em cada aporte da grade
        if aporte != res.cfg.aporte_anual:
            rotulo = f"corretagem − bruto (Q, carteira, R$ {int(aporte)})"
            efeitos[rotulo] = (config_mod.nome_cenario("Q", "carteira", "corretagem", aporte), "Q_carteira")
    for nome, (a, b) in efeitos.items():
        if a in t.columns and b in t.columns:
            t[nome] = t[a] - t[b]
    ordem = [v.rotulo for v in res.simuladas()] + ["CDI", "Ibovespa"]
    return t.reindex([o for o in ordem if o in t.index]).astype(float)


def tabela_perda_corretagem(res: ResultadoEstudo, n: int | None = None, resumo: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    A perda da corretagem por aporte (nº219, hipótese H1): por cenário com corretagem (frequência × dividendo ×
    aporte) e série, o CAGR no bruto (o mesmo em todo aporte, nº218), o CAGR com corretagem e a perda (bruto −
    corretagem); a corretagem paga em R$ na trajetória ilustrativa (nas réguas aleatórias, a da semente base) e, no CDI e
    no Ibovespa investíveis, o custo pago (carregamento e corretagem do ETF, nº219).
    """
    n = n or res.cfg.n
    resumo = tabela_resumo(res, n=n) if resumo is None else resumo
    nomes = set(res.nomes_cenarios())
    linhas = []
    for c in res.cenarios:
        bruto = config_mod.nome_cenario(c.frequencia, c.tratamento)
        if c.custo == "bruto" or bruto not in nomes or c.nome not in resumo.index.get_level_values(0):
            continue
        for serie in resumo.loc[c.nome].index:
            if (bruto, serie) not in resumo.index:
                continue
            cagr_b, cagr_c = float(resumo.loc[(bruto, serie), "CAGR"]), float(resumo.loc[(c.nome, serie), "CAGR"])
            paga = np.nan
            v = next((x for x in res.simuladas() if x.rotulo == serie), None)
            if v is not None and (v.chave, c.nome, n) in res.resultados:
                paga = float(res.resultados[(v.chave, c.nome, n)].ilustrativa.historico["corretagem_periodo"].sum())
            elif serie in ("CDI", "Ibovespa"):
                coluna = f"custo_{'cdi' if serie == 'CDI' else 'ibovespa'}"
                paga = float(res.benchmarks[c.nome][coluna].sum()) if coluna in res.benchmarks[c.nome] else np.nan
            linhas.append({"cenario": c.nome, "frequencia": c.frequencia, "tratamento": c.tratamento,
                           "aporte anual (R$)": res.aporte(c), "serie": serie, "CAGR bruto": cagr_b,
                           "CAGR com corretagem": cagr_c, "perda (bruto − corretagem)": cagr_b - cagr_c,
                           "custo pago (R$)": paga, "aporte total (R$)": float(res.benchmarks[c.nome]["aporte"].sum())})
    return pd.DataFrame(linhas)


def tabela_operacional(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    Métricas operacionais das variantes do motor rotativo (nº220), por cenário: giro anual, negócios, ordens,
    corretagem, imposto, posições médias e travadas (mediana das simulações; a trajetória única nas determinísticas) e o
    prazo médio de permanência (na ilustrativa).
    """
    n = n or res.cfg.n
    linhas = []
    for nome in res.nomes_cenarios():
        for v in res.simuladas():
            r = res.resultados.get((v.chave, nome, n))
            if r is None or not r.operacional:
                continue
            linhas.append({"cenario": nome, "aporte anual (R$)": res.aporte(nome), "chave": v.chave, "serie": v.rotulo,
                           **r.operacional, "prazo_medio_meses": prazo_medio_permanencia(r, res.periodos[res.periodos.index(res.inicio_efetivo[nome]):])})
    return pd.DataFrame(linhas)


CLASSES_VENDA = ("só preço", "balanço novo", "outra")


def diagnostico_vendas(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    A medição diagnóstica da nº200, descritiva (nº220): cada venda por regra da trajetória de cada variante rotativa,
    classificada em "só preço" (a `DEM__DATA_BALANCO` vigente da empresa é a mesma da última rodada em que ela estava no
    alvo: o fundamento não mudou), "balanço novo" (mudou) e "outra" (no mês da venda a empresa saiu do universo ou
    perdeu a métrica), em número e em valor. O retorno depois da venda não entra.
    """
    n = n or res.cfg.n
    ctx = res.contexto
    bal = data_io.load_base_final(["DEM__DATA_BALANCO"], inicio=res.periodos[0], fim=res.periodos[-1])
    bal = bal.set_index(["MES", "TICKER_ECONOMATICA"])["DEM__DATA_BALANCO"]
    pos_ticker = {t: i for i, t in enumerate(ctx.tickers)}
    pos_mes = {p: i for i, p in enumerate(res.periodos)}
    linhas = []
    for v in res.simuladas():
        if v.mecanismo != "rotativa" or eh_referencia(v) or not v.deterministico:
            continue
        mascara = v.mascara(ctx)
        for nome in res.nomes_cenarios():
            r = res.resultados.get((v.chave, nome, n))
            if r is None:
                continue
            alvos = r.ilustrativa.selecionados_por_periodo
            rodadas = [p for p in res.periodos if alvos.get(p)]
            contagem = {c: [0, 0.0] for c in CLASSES_VENDA}
            for venda in r.ilustrativa.vendas:
                if venda["motivo"] != "regra":
                    continue
                p, tk = venda["periodo"], venda["ticker"]
                anteriores = [q for q in rodadas if q < p and tk in alvos[q]]
                if not mascara[pos_mes[p], pos_ticker[tk]] or not anteriores:
                    classe = "outra"
                else:
                    b0, b1 = bal.get((anteriores[-1], tk)), bal.get((p, tk))
                    classe = "só preço" if (pd.notna(b0) and pd.notna(b1) and b0 == b1) else "balanço novo"
                contagem[classe][0] += 1
                contagem[classe][1] += float(venda["valor"])
            total_n = sum(c[0] for c in contagem.values())
            total_v = sum(c[1] for c in contagem.values())
            for classe, (qtd, valor) in contagem.items():
                linhas.append({"cenario": nome, "variante": v.chave, "serie": v.rotulo, "classe": classe, "vendas": qtd,
                               "valor vendido (R$)": valor, "fração das vendas": qtd / total_n if total_n else np.nan,
                               "fração do valor": valor / total_v if total_v else np.nan})
    return pd.DataFrame(linhas)


def contagem_universo(ctx: Contexto, por: str | None = None) -> pd.DataFrame:
    """Por mês da janela: tickers elegíveis e empresas (1 classe por empresa); com `por`, empresas por categoria."""
    p = ctx.universo.painel
    p = p[p["MES"].isin(ctx.periodos)]
    if por is not None:
        return p[p["ESCOLHIDO"]].groupby(["MES", por]).size().unstack(por, fill_value=0)
    return pd.DataFrame({"tickers elegíveis": p.groupby("MES").size(),
                         "empresas": p[p["ESCOLHIDO"]].groupby("MES").size()})


def cobertura_metricas(ctx: Contexto, metricas: list[str]) -> pd.DataFrame:
    """Estudos E/F: por mês, empresas do universo (1 classe por empresa) com cada métrica calculável."""
    base = ctx.mascara(apenas_escolhidos=True)
    return pd.DataFrame({m: (base & ctx.mascara_metrica(m)).sum(axis=1) for m in metricas}, index=ctx.periodos)


def cobertura_valor_justo(ctx: Contexto, metodos=None) -> pd.DataFrame:
    """
    Estudo H (nº224), sem retorno: por mês, as empresas do universo (1 classe por empresa), quantas são avaliáveis por
    cada método (matriz de aplicabilidade) e quantas passam na regra de compra (P < V_cons e margem ≤ 90%).
    """
    vals = ctx.valor_justo()
    metodos = list(metodos or valor_justo.METODOS)
    esc = ctx.mascara(apenas_escolhidos=True)
    saida = {"universo": esc.sum(axis=1)}
    for m in metodos:
        saida[f"{m} avaliáveis"] = (vals.aplicavel[m] & esc).sum(axis=1)
        saida[f"{m} passam"] = (vals.candidata(m) & esc).sum(axis=1)
    t = pd.DataFrame(saida, index=ctx.periodos)
    t.index.name = "mes"
    return t


def cobertura_valor_combinado(ctx: Contexto) -> pd.DataFrame:
    """
    Estudo I (nº230), sem retorno: por mês, as empresas do universo (1 classe por empresa), com 0, 1, 2 e 3 métodos do
    núcleo aplicáveis, as avaliáveis (k ≥ 2), as em ordem (o grupo sem confiança), o grupo com confiança e as
    candidatas de cada variante (no grupo, P < V_cons,I e margem ≤ 90%).
    """
    vc = ctx.valor_combinado()
    esc = ctx.mascara(apenas_escolhidos=True)
    saida = {"universo": esc.sum(axis=1)}
    for k in range(len(vc.metodos) + 1):
        saida[f"com {k} métodos"] = (esc & (vc.k == k)).sum(axis=1)
    saida["avaliáveis (k ≥ 2)"] = (esc & vc.avaliavel).sum(axis=1)
    saida["em ordem (grupo sem confiança)"] = (esc & vc.grupo(False)).sum(axis=1)
    saida["grupo com confiança"] = (esc & vc.grupo(True)).sum(axis=1)
    saida["candidatas sem confiança"] = (esc & vc.candidata(False)).sum(axis=1)
    saida["candidatas com confiança"] = (esc & vc.candidata(True)).sum(axis=1)
    t = pd.DataFrame(saida, index=ctx.periodos)
    t.index.name = "mes"
    return t


CHAVE_PRINCIPAL_I = CHAVES_SELECAO["com_confianca"]  # nº230, ponto 7: com confiança, venda no V_base
INICIO_DESCRITIVA_I = "2007-12"  # nº230: a leitura descritiva da sub-janela 2008-01 a 2025-12 (a base é dez/2007)


def _chaves_referencia_h(res: ResultadoEstudo, ordem: bool, venda: str) -> list[str]:
    familia = FAMILIA_REFERENCIA_H_ORD if ordem else FAMILIA_REFERENCIA_H
    return [v.chave for v in res.variantes if v.familia == familia and v.venda == venda]


def _quota_desde(res: ResultadoEstudo, chave: str, cenario: str, n: int, inicio: str | None):
    """A quota mediana rebaseada no 1º mês de rodada do cenário (ou em `inicio`); None sem o resultado."""
    r = res.resultados.get((chave, cenario, n))
    if r is None:
        return None
    q = r.quota["mediana"]
    if inicio is None:
        return res.recorte(cenario, q)
    q = q.loc[inicio:]
    return q / q.iloc[0]


def _cagr_dd(res, chave, cenario, n, inicio=None) -> tuple[float, float]:
    q = _quota_desde(res, chave, cenario, n, inicio)
    if q is None:
        return np.nan, np.nan
    return _cagr_quota(q), float(metrics.max_drawdown(q))


def tabela_comparacao_h(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    Estudo I (nº230, nº232), por cenário e sem teste: o CAGR e o drawdown máximo de cada variante do I e da `CX` dela,
    e a mediana dos CAGR e dos drawdowns do núcleo do H e do H_ord (LR, Gordon e DCF), com cada venda — as medidas das
    Hi1, Hi2, Hi1-ord e Hi2-ord cenário a cenário.
    """
    n = n or res.cfg.n
    linhas = []
    for nome in res.nomes_cenarios():
        linha = {"cenario": nome, "aporte anual (R$)": res.aporte(nome)}
        for v in res.simuladas():
            if v.selecao and v.espelho_de is None:
                linha[f"CAGR {v.chave}"], linha[f"drawdown {v.chave}"] = _cagr_dd(res, v.chave, nome, n)
                linha[f"CAGR CX_{v.chave}"], linha[f"drawdown CX_{v.chave}"] = _cagr_dd(res, PREFIXO_CX + v.chave, nome, n)
        for ordem, rotulo in ((False, "H"), (True, "H_ord")):
            for venda in tese.VENDAS:
                chaves = _chaves_referencia_h(res, ordem, venda)
                if not chaves:
                    continue
                medidas = [_cagr_dd(res, c, nome, n) for c in chaves]
                linha[f"mediana CAGR {rotulo} (V_{venda})"] = float(np.median([m[0] for m in medidas]))
                linha[f"mediana drawdown {rotulo} (V_{venda})"] = float(np.median([m[1] for m in medidas]))
        linhas.append(linha)
    return pd.DataFrame(linhas)


def _parte(vale: bool | None) -> str:
    return "indisponível" if vale is None else ("vale" if vale else "não vale")


def _veredito_duplo(a: bool | None, b: bool | None) -> str:
    """Confirmada se as duas partes valem, parcial se uma, refutada se nenhuma (nº230, nº232)."""
    if a is None or b is None:
        return "indisponível"
    return "confirmada" if (a and b) else ("parcial" if (a or b) else "refutada")


def tabela_hipoteses_i(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    As hipóteses do I pelo critério registrado (nº230, nº232), no cenário principal e N padrão, contra o núcleo do H
    (Hi1, Hi2) e contra o H_ord (Hi1-ord, Hi2-ord), e a Hi3 e a Hi4; depois, os mesmos números na sub-janela
    2008-01 a 2025-12, como leitura descritiva (sem veredito). Uma linha por parte da hipótese:
    - Hi1: CAGR do principal > mediana dos CAGR de LR, Gordon e DCF (venda no V_base); robustez: a fração dos cenários
      em que vale e a mesma comparação com venda no V_otim;
    - Hi2: Hi2a (|drawdown máximo| do principal < a mediana dos do grupo) e Hi2b (desvio-padrão do CAGR entre os
      cenários < a mediana dos do grupo, com os 30 cenários); reportado: o IC de 95% (bootstrap estacionário) da
      diferença de volatilidade e de drawdown contra a mediana do grupo;
    - Hi3: excesso anualizado sobre a `CX` e sobre o CDI > 0 com p de Romano-Wolf (cenário, família `combinado_base`)
      < 5%; o p global fica ao lado;
    - Hi4: a diferença dos excessos sobre a própria `CX` (com confiança − sem confiança), bootstrap pareado, p < 5%.
    """
    n = n or res.cfg.n
    if ("hipoteses_i", n) in res._robustez:
        return res._robustez[("hipoteses_i", n)].copy()
    P = config_mod.CENARIO_PRINCIPAL
    if (CHAVE_PRINCIPAL_I, P, n) not in res.resultados:
        return pd.DataFrame()
    nomes = res.nomes_cenarios()
    completos = len(set(nomes)) >= len(config_mod.cenarios_da_grade())
    rotulo = {v.chave: v.rotulo for v in res.variantes}
    linhas = []

    def linha(hipotese, componente, janela, criterio, valor_i=np.nan, referencia=np.nan, p=np.nan, p_global=np.nan,
              observacao="", veredito=""):
        dif = valor_i - referencia if np.isfinite(valor_i) and np.isfinite(referencia) else np.nan
        linhas.append({"hipotese": hipotese, "componente": componente, "janela": janela, "criterio": criterio,
                       "valor I": valor_i, "referência": referencia, "diferença": dif, "p": p, "p global": p_global,
                       "observação": observacao, "veredito": veredito})

    for inicio in (None, INICIO_DESCRITIVA_I):
        janela = "2001–2025 (critério)" if inicio is None else "2008–2025 (descritiva)"
        descritiva = inicio is not None
        ver = (lambda v: "descritiva") if descritiva else (lambda v: v)

        # Hi1 e Hi1-ord
        for ordem, h in ((False, "Hi1"), (True, "Hi1-ord")):
            grupo = "H_ord" if ordem else "H"
            chaves = _chaves_referencia_h(res, ordem, "base")
            if not chaves:
                continue
            cagr_i = _cagr_dd(res, CHAVE_PRINCIPAL_I, P, n, inicio)[0]
            cagrs = {c: _cagr_dd(res, c, P, n, inicio)[0] for c in chaves}
            med = float(np.median(list(cagrs.values())))
            vale = None if not (np.isfinite(cagr_i) and np.isfinite(med)) else bool(cagr_i > med)
            linha(h, "CAGR do principal × mediana do núcleo", janela,
                  f"CAGR do principal > a mediana dos CAGR de LR, Gordon e DCF do {grupo} (venda no V_base)",
                  cagr_i, med, observacao="; ".join(f"{rotulo[c]}: {x:.2%}" for c, x in cagrs.items()),
                  veredito=ver("indisponível" if vale is None else ("confirmada" if vale else "refutada")))
            for venda in tese.VENDAS:
                ch_i = CHAVE_PRINCIPAL_I + (SUFIXO_OTIMISTA if venda == "otimista" else "")
                ch_h = _chaves_referencia_h(res, ordem, venda)
                if not ch_h:
                    continue
                if venda == "otimista":
                    ci = _cagr_dd(res, ch_i, P, n, inicio)[0]
                    mo = float(np.median([_cagr_dd(res, c, P, n, inicio)[0] for c in ch_h]))
                    linha(h, "robustez: venda no V_otim", janela, "o mesmo, com venda no V_otim (reportado)", ci, mo,
                          veredito=ver("—"))
                vale_s = []
                for nome in nomes:
                    ci = _cagr_dd(res, ch_i, nome, n, inicio)[0]
                    mh = float(np.median([_cagr_dd(res, c, nome, n, inicio)[0] for c in ch_h]))
                    if np.isfinite(ci) and np.isfinite(mh):
                        vale_s.append(ci > mh)
                linha(h, f"robustez: fração dos cenários ({'V_otim' if venda == 'otimista' else 'V_base'})", janela,
                      "fração dos cenários em que a desigualdade vale (reportado)",
                      float(np.mean(vale_s)) if vale_s else np.nan, observacao=f"{sum(vale_s)} de {len(vale_s)} cenários",
                      veredito=ver("—"))

        # Hi2 e Hi2-ord
        q_i = _quota_desde(res, CHAVE_PRINCIPAL_I, P, n, inicio)
        for ordem, h in ((False, "Hi2"), (True, "Hi2-ord")):
            grupo = "H_ord" if ordem else "H"
            chaves = _chaves_referencia_h(res, ordem, "base")
            if not chaves:
                continue
            dd_i = -_cagr_dd(res, CHAVE_PRINCIPAL_I, P, n, inicio)[1]
            dds = [-_cagr_dd(res, c, P, n, inicio)[1] for c in chaves]
            med_dd = float(np.median(dds))
            a = None if not (np.isfinite(dd_i) and np.isfinite(med_dd)) else bool(dd_i < med_dd)
            ha, hb = ("Hi2a-ord", "Hi2b-ord") if ordem else ("Hi2a", "Hi2b")
            linha(ha, "drawdown máximo (em módulo)", janela,
                  f"|drawdown máximo| do principal < a mediana dos do {grupo} (venda no V_base)", dd_i, med_dd,
                  observacao="; ".join(f"{rotulo[c]}: {x:.2%}" for c, x in zip(chaves, dds)),
                  veredito=ver(_parte(a)))
            cagr_cen_i = [_cagr_dd(res, CHAVE_PRINCIPAL_I, nome, n, inicio)[0] for nome in nomes]
            dp_i = float(np.std(cagr_cen_i, ddof=1)) if len(nomes) > 1 else np.nan
            dps = [float(np.std([_cagr_dd(res, c, nome, n, inicio)[0] for nome in nomes], ddof=1)) if len(nomes) > 1
                   else np.nan for c in chaves]
            med_dp = float(np.median(dps))
            b = (bool(dp_i < med_dp) if completos and np.isfinite(dp_i) and np.isfinite(med_dp) else None)
            linha(hb, "desvio-padrão do CAGR entre os cenários", janela,
                  f"desvio-padrão do CAGR do principal entre os 30 cenários < a mediana dos do {grupo} (venda no V_base)",
                  dp_i, med_dp, observacao=f"{len(nomes)} cenários; " + "; ".join(
                      f"{rotulo[c]}: {x:.2%}" for c, x in zip(chaves, dps)), veredito=ver(_parte(b)))
            linha(h, "geral", janela, "confirmada se as duas valem, parcial se uma, refutada se nenhuma",
                  veredito=ver(_veredito_duplo(a, b)))
            # reportado sem virar critério: IC de 95% da diferença de volatilidade e de drawdown
            qs = [_quota_desde(res, c, P, n, inicio) for c in chaves]
            if q_i is not None and all(q is not None for q in qs):
                ret_i = q_i.pct_change().iloc[1:].to_numpy()
                rets = [q.pct_change().iloc[1:].reindex(q_i.index[1:]).to_numpy() for q in qs]
                if np.isfinite(ret_i).all() and all(np.isfinite(r).all() for r in rets):
                    rng = np.random.default_rng(res.cfg.seed_base)
                    idx = robustez.indices_bootstrap_estacionario(len(ret_i), robustez.N_BOOTSTRAP, robustez.BLOCO_MEDIO, rng)
                    for nome_est, est in (("volatilidade anualizada", robustez.volatilidade_anual),
                                          ("drawdown máximo (em módulo)", lambda r: -robustez.drawdown_maximo(r))):
                        ic = robustez.ic_diferenca_mediana(ret_i, rets, idx, est)
                        linha(h, f"IC de 95%: diferença de {nome_est}", janela,
                              f"principal − a mediana do {grupo} (bootstrap estacionário, reportado; negativa = o I menor)",
                              ic["observado"], observacao=f"IC95 [{ic['ic_inferior']:.2%}; {ic['ic_superior']:.2%}]",
                              veredito=ver("—"))

        # Hi3: excesso sobre a CX e sobre o CDI, Romano-Wolf na família combinado_base (o do cenário; o global ao lado)
        partes = []
        for referencia, rot_ref in ((REFERENCIA_CX, "CX"), ("CDI", "CDI")):
            t = tabela_robustez(res, referencia, n=n, aporte=config_mod.APORTE_PRINCIPAL, inicio=inicio)
            chave_linha = (P, rotulo[CHAVE_PRINCIPAL_I])
            if not len(t) or chave_linha not in t.index:
                partes.append(None)
                continue
            r = t.loc[chave_linha]
            exc, p_rw, p_glob = float(r["excesso anualizado (log)"]), float(r["p Romano-Wolf (cenário)"]), float(r["p Romano-Wolf (global)"])
            vale = bool(exc > 0 and p_rw < 0.05) if np.isfinite(exc) and np.isfinite(p_rw) else None
            partes.append(vale)
            linha("Hi3", f"excesso sobre {rot_ref}", janela,
                  f"excesso anualizado (log) sobre {rot_ref} > 0 com p de Romano-Wolf < 5% (unicaudal, família combinado_base, no cenário)",
                  exc, 0.0, p=p_rw, p_global=p_glob,
                  observacao=f"p bruto {float(r['p bootstrap (bruto)']):.4f}; IC95 [{float(r['IC95 inferior']):.2%}; "
                             f"{float(r['IC95 superior']):.2%}]"
                             + (f"; p aleatorização {float(r['p aleatorização']):.4f}" if np.isfinite(r["p aleatorização"]) else ""),
                  veredito=ver(_parte(vale)))
        linha("Hi3", "geral", janela, "confirmada se as duas valem, parcial se uma, refutada se nenhuma",
              veredito=ver(_veredito_duplo(*partes)))

        # Hi4: o pareado da diferença dos excessos sobre a própria CX (com confiança − sem confiança, venda no V_base)
        chave_sem = CHAVES_SELECAO["sem_confianca"]
        qs = {c: res.resultados.get((c, P, n)) for c in (CHAVE_PRINCIPAL_I, PREFIXO_CX + CHAVE_PRINCIPAL_I, chave_sem,
                                                          PREFIXO_CX + chave_sem)}
        if all(r is not None for r in qs.values()):
            base = janela_inferencia(res) if inicio is None else inicio
            ret = {c: r.quota["mediana"].loc[base:].pct_change().iloc[1:].to_numpy() for c, r in qs.items()}
            d = (robustez.excesso_log(ret[CHAVE_PRINCIPAL_I], ret[PREFIXO_CX + CHAVE_PRINCIPAL_I])
                 - robustez.excesso_log(ret[chave_sem], ret[PREFIXO_CX + chave_sem]))
            d = excesso_testavel(d, f"Hi4 em {P}", qs[CHAVE_PRINCIPAL_I].quota["mediana"].loc[base:].index[1:])
            rng = np.random.default_rng(res.cfg.seed_base)
            te = robustez.teste_excesso(d, robustez.indices_bootstrap_estacionario(len(d), robustez.N_BOOTSTRAP,
                                                                                   robustez.BLOCO_MEDIO, rng))
            vale = (bool(te["excesso_anual"] > 0 and te["p_bootstrap"] < 0.05)
                    if np.isfinite(te["excesso_anual"]) and np.isfinite(te["p_bootstrap"]) else None)
            linha("Hi4", "diferença dos excessos sobre a própria CX", janela,
                  "(com confiança − CX) − (sem confiança − CX), venda no V_base: > 0 com p < 5% (bootstrap pareado, unicaudal)",
                  te["excesso_anual"], 0.0, p=te["p_bootstrap"],
                  observacao=f"IC95 [{te['ic95'][0]:.2%}; {te['ic95'][1]:.2%}]; meses {len(d)}",
                  veredito=ver("indisponível" if vale is None else ("confirmada" if vale else "refutada")))
    t = pd.DataFrame(linhas)
    res._robustez[("hipoteses_i", n)] = t
    return t.copy()


# ---------------------------------------------------------------------------
# Estudo J (nº244): cobertura, comparação das regras, hipóteses e a leitura na própria janela
# ---------------------------------------------------------------------------


def cobertura_qualidade(ctx: Contexto) -> pd.DataFrame:
    """
    Estudo J (nº244, nº247), sem retorno: por mês, as empresas do universo (1 classe por empresa), as não financeiras e,
    por estratégia, as avaliáveis e as aprovadas no universo; e a composição (nº247, D10): por componente do QMJ,
    quantas empresas com k indicadores calculáveis; no QMJ completo, com k componentes; no F-score, com k sinais.
    """
    q = ctx.qualidade()
    esc = ctx.mascara(apenas_escolhidos=True)
    ins = ctx._qualidade["insumos"]
    nao_fin = esc & ~ins.financeira[None, :]
    saida = {"universo": esc.sum(axis=1), "não financeiras": nao_fin.sum(axis=1),
             "sem exercício divulgado": (nao_fin & ins.excluida).sum(axis=1)}  # não avaliáveis em nenhuma (nº247)
    for e in qualidade_mod.ESTRATEGIAS:
        saida[f"avaliáveis {e}"] = (esc & q.avaliavel[e]).sum(axis=1)
        saida[f"aprovadas {e}"] = (esc & q.aprovada[e]).sum(axis=1)
    for e, faixa in [(c, range(1, len(qualidade_mod.SINAIS[c]) + 1)) for c in qualidade_mod.COMPONENTES_QMJ] + [
            ("QMJ", range(1, len(qualidade_mod.COMPONENTES_QMJ) + 1)),
            ("FSCORE", range(qualidade_mod.MINIMO_SINAIS_FSCORE, qualidade_mod.SINAIS_FSCORE + 1))]:
        unidade = "componentes" if e == "QMJ" else ("sinais" if e == "FSCORE" else "indicadores")
        for k in faixa:
            saida[f"{e} com {k} {unidade}"] = (esc & q.avaliavel[e] & (q.n_calculaveis[e] == k)).sum(axis=1)
    t = pd.DataFrame(saida, index=ctx.periodos)
    t.index.name = "mes"
    return t


def composicao_qmj(ctx: Contexto) -> pd.DataFrame:
    """
    Estudo J (nº247, D10), sem retorno: por mês, quantas empresas avaliáveis no QMJ completo têm cada combinação de
    componentes calculáveis (ex.: "RENTABILIDADE+SEGURANCA") — quais componentes compõem o QMJ de cada uma.
    """
    q = ctx.qualidade()
    esc = ctx.mascara(apenas_escolhidos=True) & q.avaliavel["QMJ"]
    nomes = qualidade_mod.COMPONENTES_QMJ
    saida = {}
    for bits in range(1, 2 ** len(nomes)):
        n = (esc & (q.componentes_qmj == bits)).sum(axis=1)
        if n.any():
            saida["+".join(c for j, c in enumerate(nomes) if bits >> j & 1)] = n
    t = pd.DataFrame(saida, index=ctx.periodos)
    t.index.name = "mes"
    return t


def composicao_subperiodos_j(ctx: Contexto) -> pd.DataFrame:
    """
    Estudo J (nº247, D10), sem retorno: por subperíodo (`SUBPERIODOS_J`), a média mensal das avaliáveis e das aprovadas
    de cada estratégia, da composição (as colunas "… com k …" de `cobertura_qualidade`) e das combinações de componentes
    do QMJ (`composicao_qmj`).
    """
    cob, comp = cobertura_qualidade(ctx), composicao_qmj(ctx).add_prefix("QMJ só com ")
    linhas = []
    for ini, fim in SUBPERIODOS_J:
        c, k = cob.loc[ini:fim], comp.loc[ini:fim]
        linha = {"subperiodo": f"{ini[:4]}–{fim[:4]}"}
        for e in qualidade_mod.ESTRATEGIAS:
            linha[f"avaliáveis médias {e}"] = float(c[f"avaliáveis {e}"].mean())
            linha[f"aprovadas médias {e}"] = float(c[f"aprovadas {e}"].mean())
        linha.update({f"média {col}": float(c[col].mean()) for col in c.columns if " com " in col})
        linha.update({f"média {col}": float(k[col].mean()) for col in k.columns})
        linhas.append(linha)
    return pd.DataFrame(linhas).set_index("subperiodo")


def _estrategias_j(res: ResultadoEstudo) -> list[str]:
    return [v.chave for v in res.variantes if v.familia == FAMILIA_QUALIDADE]


def tabela_regras_j(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    Estudo J (nº244), por cenário e sem teste: o CAGR e o drawdown máximo de cada estratégia na regra principal, da CX
    dela e na regra "nunca vende", e a diferença principal − nunca vende (o efeito da regra de venda, leitura sem
    critério); o A_ref ao lado.
    """
    n = n or res.cfg.n
    linhas = []
    for nome in res.nomes_cenarios():
        linha = {"cenario": nome, "aporte anual (R$)": res.aporte(nome)}
        linha["CAGR A_ref"], linha["drawdown A_ref"] = _cagr_dd(res, CHAVE_REFERENCIA, nome, n)
        for e in _estrategias_j(res):
            for chave in (e, PREFIXO_CX + e, e + SUFIXO_NUNCA):
                linha[f"CAGR {chave}"], linha[f"drawdown {chave}"] = _cagr_dd(res, chave, nome, n)
            a, b = linha[f"CAGR {e}"], linha[f"CAGR {e + SUFIXO_NUNCA}"]
            linha[f"principal − nunca vende {e}"] = a - b if np.isfinite(a) and np.isfinite(b) else np.nan
        linhas.append(linha)
    return pd.DataFrame(linhas)


def tabela_hipoteses_j(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    As hipóteses do J pelo critério registrado (nº244), no cenário principal, N padrão e janela principal. Uma linha por
    parte da hipótese:
    - Hj1 (QMJ completo) e Hj2 (F-score): excesso anualizado sobre a CX e sobre o CDI > 0 com p de Romano-Wolf
      (cenário, família `qualidade`) < 5%; confirmada se as duas, parcial se uma, refutada se nenhuma;
    - Hj3: o CAGR do QMJ completo > a mediana dos CAGR dos 4 componentes (estimativa pontual); robustez: a fração dos
      cenários em que vale;
    - Hj4: na regra "nunca vende", o QMJ completo e o F-score com excesso sobre o A_ref > 0 e p de Romano-Wolf (cenário,
      família `nunca_vende`) < 5%; confirmada se os dois, parcial se um, refutada se nenhum;
    - leitura, sem critério: principal − nunca vende (diferença de CAGR) por estratégia.
    """
    n = n or res.cfg.n
    if ("hipoteses_j", n) in res._robustez:
        return res._robustez[("hipoteses_j", n)].copy()
    P = config_mod.CENARIO_PRINCIPAL
    if ("QMJ", P, n) not in res.resultados:
        return pd.DataFrame()
    rotulo = {v.chave: v.rotulo for v in res.variantes}
    linhas = []

    def linha(hipotese, componente, criterio, valor=np.nan, referencia=np.nan, p=np.nan, p_global=np.nan, observacao="",
              veredito=""):
        dif = valor - referencia if np.isfinite(valor) and np.isfinite(referencia) else np.nan
        linhas.append({"hipotese": hipotese, "componente": componente, "criterio": criterio, "valor J": valor,
                       "referência": referencia, "diferença": dif, "p": p, "p global": p_global,
                       "observação": observacao, "veredito": veredito})

    def excesso(chave, referencia, rot_ref, h, familia):
        t = tabela_robustez(res, referencia, n=n, aporte=config_mod.APORTE_PRINCIPAL)
        k = (P, rotulo.get(chave, chave))
        if not len(t) or k not in t.index:
            linha(h, f"{chave} sobre {rot_ref}", "—", veredito="indisponível")
            return None
        r = t.loc[k]
        exc, p_rw, p_glob = float(r["excesso anualizado (log)"]), float(r["p Romano-Wolf (cenário)"]), float(r["p Romano-Wolf (global)"])
        vale = bool(exc > 0 and p_rw < 0.05) if np.isfinite(exc) and np.isfinite(p_rw) else None
        linha(h, f"{chave} sobre {rot_ref}",
              f"excesso anualizado (log) sobre {rot_ref} > 0 com p de Romano-Wolf < 5% (unicaudal, família {familia}, no cenário)",
              exc, 0.0, p=p_rw, p_global=p_glob,
              observacao=f"p bruto {float(r['p bootstrap (bruto)']):.4f}; IC95 [{float(r['IC95 inferior']):.2%}; "
                         f"{float(r['IC95 superior']):.2%}]",
              veredito=_parte(vale))
        return vale

    for h, e in (("Hj1", "QMJ"), ("Hj2", "FSCORE")):
        partes = [excesso(e, REFERENCIA_CX, "CX", h, FAMILIA_QUALIDADE), excesso(e, "CDI", "CDI", h, FAMILIA_QUALIDADE)]
        linha(h, "geral", "confirmada se as duas valem, parcial se uma, refutada se nenhuma", veredito=_veredito_duplo(*partes))

    componentes = [c for c in qualidade_mod.COMPONENTES_QMJ if (c, P, n) in res.resultados]
    cagr_qmj = _cagr_dd(res, "QMJ", P, n)[0]
    med = float(np.median([_cagr_dd(res, c, P, n)[0] for c in componentes])) if componentes else np.nan
    vale = None if not (np.isfinite(cagr_qmj) and np.isfinite(med)) else bool(cagr_qmj > med)
    nomes = [c for c in res.nomes_cenarios() if all((x, c, n) in res.resultados for x in ["QMJ"] + componentes)]
    cagrs = {c: [_cagr_dd(res, x, c, n)[0] for x in ["QMJ"] + componentes] for c in nomes}
    finitos = [c for c in nomes if np.isfinite(cagrs[c]).all()]  # cenário com algum CAGR indefinido fica fora da conta
    fr = [cagrs[c][0] > np.median(cagrs[c][1:]) for c in finitos]
    linha("Hj3", "CAGR do QMJ × mediana dos 4 componentes",
          "CAGR do QMJ completo > a mediana dos CAGR de rentabilidade, crescimento, segurança e payout (regra principal)",
          cagr_qmj, med, observacao=f"vale em {int(sum(fr))} de {len(fr)} cenários (robustez)"
          + (f"; {len(nomes) - len(finitos)} cenário(s) com CAGR indefinido fora da conta" if len(finitos) < len(nomes) else ""),
          veredito="indisponível" if vale is None else ("confirmada" if vale else "refutada"))

    partes = [excesso(e + SUFIXO_NUNCA, "Aleatório A", "A_ref", "Hj4", FAMILIA_NUNCA_VENDE) for e in ("QMJ", "FSCORE")]
    linha("Hj4", "geral", "confirmada se os dois valem, parcial se um, refutada se nenhum", veredito=_veredito_duplo(*partes))

    for e in _estrategias_j(res):
        a, b = _cagr_dd(res, e, P, n)[0], _cagr_dd(res, e + SUFIXO_NUNCA, P, n)[0]
        linha("leitura", f"principal − nunca vende {e}", "diferença de CAGR (sem critério)", a, b, veredito="leitura")
    t = pd.DataFrame(linhas)
    res._robustez[("hipoteses_j", n)] = t
    return t.copy()


def cobertura_k(ctx: Contexto) -> pd.DataFrame:
    """
    Estudo K (nº249), sem retorno: por mês, as empresas do universo (1 classe por empresa), no grupo com confiança do I,
    aprovadas no QMJ, no grupo elegível do K, candidatas do I, candidatas do K e candidatas do I sem QMJ avaliável.
    """
    vc, q = ctx.valor_combinado(), ctx.qualidade()
    esc = ctx.mascara(apenas_escolhidos=True)
    aprovada = q.aprovada["QMJ"]
    cand_i = esc & vc.candidata(True)
    saida = {"universo": esc.sum(axis=1), "grupo com confiança do I": (esc & vc.grupo(True)).sum(axis=1),
             "aprovadas no QMJ": (esc & aprovada).sum(axis=1), "grupo do K": grupo_k(ctx).sum(axis=1),
             "candidatas do I": cand_i.sum(axis=1), "candidatas do K": (cand_i & aprovada).sum(axis=1),
             "candidatas do I sem QMJ avaliável": (cand_i & ~q.avaliavel["QMJ"]).sum(axis=1)}
    t = pd.DataFrame(saida, index=ctx.periodos)
    t.index.name = "mes"
    return t


def tabela_aprovacao_k(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    Estudo K (nº249), por cenário, na trajetória do K: as vendas pela tese quebrada e, entre elas, pela perda da
    aprovação no QMJ (c) — só a (c) como motivo: com (a) ou (b) no mesmo mês, o motivo é a quebrada do I —; as empresas
    que ficaram em carteira sem a aprovação (dentro dos 12 meses, esperando a rodada ou esperando negócio) e os
    posição-mês sem aprovação.
    """
    n = n or res.cfg.n
    if res.contexto is None:
        return pd.DataFrame()
    aprovada = res.contexto.qualidade().aprovada["QMJ"]
    col = {t: k for k, t in enumerate(res.contexto.tickers)}
    pos = {p: i for i, p in enumerate(res.periodos)}
    linhas = []
    for nome in res.nomes_cenarios():
        r = res.resultados.get((CHAVE_K, nome, n))
        if r is None:
            continue
        h = r.ilustrativa.historico
        sem, meses_sem = set(), 0
        for periodo, carteira in r.ilustrativa.holdings_por_periodo.items():
            t = pos.get(periodo)
            if t is None:
                continue
            for ticker, unidades in carteira.items():
                k = col.get(ticker)
                if k is not None and unidades > 0 and not aprovada[t, k]:
                    sem.add(ticker)
                    meses_sem += 1
        qualidade = h["vendas_quebrada_qualidade_periodo"] if "vendas_quebrada_qualidade_periodo" in h else pd.Series(0)
        linhas.append({"cenario": nome, "aporte anual (R$)": res.aporte(nome),
                       "vendas pela tese quebrada": int(h["vendas_quebrada_periodo"].sum()),
                       "vendas pela perda da aprovação (c)": int(qualidade.sum()),
                       "empresas em carteira sem aprovação": len(sem), "posição-mês sem aprovação": meses_sem})
    return pd.DataFrame(linhas)


def tabela_hipoteses_k(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    As hipóteses do K pelo critério registrado (nº249), no cenário principal e N padrão: Hk1–Hk4 = excesso anualizado
    (log) do K sobre a `CX_K`, o I principal, o J principal e o CDI > 0 com p < 5% (unicaudal; o Romano-Wolf da família
    `qualidade_valor`, de uma só estratégia, é o p bruto); confirmada se as duas condições valem, refutada no resto.
    Robustez, sem virar critério: a fração dos 30 cenários com excesso > 0. Depois, os mesmos números na sub-janela
    2008-01 a 2025-12, como leitura descritiva (sem veredito).
    """
    n = n or res.cfg.n
    if ("hipoteses_k", n) in res._robustez:
        return res._robustez[("hipoteses_k", n)].copy()
    P = config_mod.CENARIO_PRINCIPAL
    if (CHAVE_K, P, n) not in res.resultados:
        return pd.DataFrame()
    rotulo_k = {v.chave: v.rotulo for v in res.variantes}[CHAVE_K]
    referencias = (("Hk1", REFERENCIA_CX, "CX_K"), ("Hk2", REFERENCIA_I_PRINCIPAL, "I principal"),
                   ("Hk3", REFERENCIA_J_PRINCIPAL, "J principal"), ("Hk4", "CDI", "CDI"))
    linhas = []
    for inicio in (None, INICIO_DESCRITIVA_I):
        janela = "2001–2025 (critério)" if inicio is None else "2008–2025 (descritiva)"
        for h, referencia, rot in referencias:
            t = tabela_robustez(res, referencia, n=n, aporte=config_mod.APORTE_PRINCIPAL, inicio=inicio)
            k = (P, rotulo_k)
            base = {"hipotese": h, "componente": f"K sobre {rot}", "janela": janela,
                    "criterio": f"excesso anualizado (log) do K sobre {rot} > 0 com p < 5% (unicaudal; Romano-Wolf da "
                                f"família {FAMILIA_QUALIDADE_VALOR} no cenário)"}
            if not len(t) or k not in t.index:
                linhas.append({**base, "veredito": "indisponível"})
                continue
            r = t.loc[k]
            exc, p_rw = float(r["excesso anualizado (log)"]), float(r["p Romano-Wolf (cenário)"])
            obs = (f"p bruto {float(r['p bootstrap (bruto)']):.4f}; IC95 [{float(r['IC95 inferior']):.2%}; "
                   f"{float(r['IC95 superior']):.2%}]")
            if inicio is None:
                positivos = total = 0
                for aporte in res.aportes():
                    ta = tabela_robustez(res, referencia, n=n, aporte=aporte)
                    if not len(ta) or rotulo_k not in ta.index.get_level_values("serie"):
                        continue
                    for (cen, _), linha_a in ta.xs(rotulo_k, level="serie", drop_level=False).iterrows():
                        if res.aporte(cen) == aporte:   # cada cenário uma vez (os brutos estão em todas as famílias)
                            total += 1
                            positivos += bool(linha_a["excesso anualizado (log)"] > 0)
                obs += f"; excesso > 0 em {positivos} de {total} cenários (robustez)"
                vale = bool(exc > 0 and p_rw < 0.05) if np.isfinite(exc) and np.isfinite(p_rw) else None
                veredito = "indisponível" if vale is None else ("confirmada" if vale else "refutada")
            else:
                veredito = "descritiva"
            linhas.append({**base, "excesso K": exc, "p": p_rw, "p global": float(r["p Romano-Wolf (global)"]),
                           "observação": obs, "veredito": veredito})
        if inicio is None:
            linhas.append({"hipotese": "nota", "componente": "Hk2 e Hk3", "janela": janela,
                           "criterio": "misturam a escolha e o tempo em caixa (como a Hi1); a Hk2 mistura também a saída "
                                       "pela perda da aprovação e a exclusão de bancos e seguradoras", "veredito": "leitura"})
    t = pd.DataFrame(linhas)
    res._robustez[("hipoteses_k", n)] = t
    return t.copy()


# ---------------------------------------------------------------------------
# Estudo P (nº272): cobertura, hipóteses, leituras descritivas e P − K
# ---------------------------------------------------------------------------


def candidatas_p(ctx: Contexto, entrada: str = "conservador") -> np.ndarray:
    """[T, K] bool: as candidatas do P (ou da `P_BASE`) no universo, com preço no mês — o alvo do decisor (nº272)."""
    d = tese.decisor_proprietario(ctx.valor_combinado(), ctx.qualidade().aprovada["QMJ"], entrada)
    with np.errstate(invalid="ignore"):
        com_preco = np.nan_to_num(ctx.valor_combinado().preco, nan=0.0) > 0
    return np.asarray(d.candidata, dtype=bool) & ctx.mascara(apenas_escolhidos=True) & com_preco


def cobertura_p(ctx: Contexto) -> pd.DataFrame:
    """Estudo P (nº272), sem retorno: por mês, o universo, o grupo elegível (o do K) e as candidatas do P e da `P_BASE`."""
    esc = ctx.mascara(apenas_escolhidos=True)
    t = pd.DataFrame({"universo": esc.sum(axis=1), "grupo elegível": grupo_k(ctx).sum(axis=1),
                      "candidatas do P": candidatas_p(ctx, "conservador").sum(axis=1),
                      "candidatas da P_BASE": candidatas_p(ctx, "base").sum(axis=1)}, index=ctx.periodos)
    t.index.name = "mes"
    return t


def tabela_hipoteses_p(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    As hipóteses do P pelo critério registrado (nº272), no cenário principal: HP1, HP2 e HP4 = excesso anualizado (log) do
    P sobre a `CX_P`, a `QN_P` e o CDI > 0 com p < 5% (unicaudal; o Romano-Wolf da família `proprietario`, de uma só
    estratégia, é o p bruto); confirmada se as duas condições valem, refutada no resto. Robustez, sem virar critério: a
    fração dos 30 cenários com excesso > 0. P − K fica em `tabela_comparacao_k_p` (descritiva).
    """
    n = n or res.cfg.n
    if ("hipoteses_p", n) in res._robustez:
        return res._robustez[("hipoteses_p", n)].copy()
    P = config_mod.CENARIO_PRINCIPAL
    if (CHAVE_P, P, n) not in res.resultados:
        return pd.DataFrame()
    rotulo = {v.chave: v.rotulo for v in res.variantes}[CHAVE_P]
    familia = FAMILIAS_P["conservador"]
    linhas = []
    for h, referencia, rot in (("HP1", REFERENCIA_CX, "CX_P"), ("HP2", REFERENCIA_QUALIDADE, "QN_P"), ("HP4", "CDI", "CDI")):
        t = tabela_robustez(res, referencia, n=n, aporte=config_mod.APORTE_PRINCIPAL)
        base = {"hipotese": h, "componente": f"P sobre {rot}",
                "criterio": f"excesso anualizado (log) do P sobre {rot} > 0 com p < 5% (unicaudal; Romano-Wolf da família "
                            f"{familia} no cenário)"}
        k = (P, rotulo)
        if not len(t) or k not in t.index:
            linhas.append({**base, "veredito": "indisponível"})
            continue
        r = t.loc[k]
        exc, p_rw = float(r["excesso anualizado (log)"]), float(r["p Romano-Wolf (cenário)"])
        obs = (f"p bruto {float(r['p bootstrap (bruto)']):.4f}; IC95 [{float(r['IC95 inferior']):.2%}; "
               f"{float(r['IC95 superior']):.2%}]; mínimo detectável {float(r['excesso mínimo detectável (80%)']):.2%}")
        positivos = total = 0
        for aporte in res.aportes():
            ta = tabela_robustez(res, referencia, n=n, aporte=aporte)
            if not len(ta) or rotulo not in ta.index.get_level_values("serie"):
                continue
            for (cen, _), linha_a in ta.xs(rotulo, level="serie", drop_level=False).iterrows():
                if res.aporte(cen) == aporte:   # cada cenário uma vez (os brutos estão em todas as famílias)
                    total += 1
                    positivos += bool(linha_a["excesso anualizado (log)"] > 0)
        obs += f"; excesso > 0 em {positivos} de {total} cenários (robustez)"
        vale = bool(exc > 0 and p_rw < 0.05) if np.isfinite(exc) and np.isfinite(p_rw) else None
        linhas.append({**base, "excesso P": exc, "p": p_rw, "p global": float(r["p Romano-Wolf (global)"]),
                       "observação": obs, "veredito": "indisponível" if vale is None else ("confirmada" if vale else "refutada")})
    linhas.append({"hipotese": "nota", "componente": "P − K e a P_BASE",
                   "criterio": "descritivos, sem teste (nº272): P − K mistura a regra de venda, a de alocação e o tempo em caixa",
                   "veredito": "leitura"})
    t = pd.DataFrame(linhas)
    res._robustez[("hipoteses_p", n)] = t
    return t.copy()


def _posicoes_da_trajetoria(r: ResultadoVariante, periodos: list[str]) -> list[dict]:
    """Cada posição da trajetória (nada sai por regra): mês da 1ª compra, mês da saída forçada (ou None, aberta no fim),
    o motivo, o valor de saída e o custo."""
    pos = {p: i for i, p in enumerate(periodos)}
    linhas = [{"ticker": v["ticker"], "compra": v["compra"], "saida": v["periodo"], "motivo": v["motivo"],
               "valor_saida": v["valor"], "custo": v.get("custo", np.nan)}
              for v in r.ilustrativa.vendas if v.get("compra") in pos]
    linhas += [{"ticker": t, "compra": c, "saida": None, "motivo": "aberta", "valor_saida": np.nan, "custo": np.nan}
               for t, c in r.ilustrativa.compra_das_abertas.items() if c in pos]
    return linhas


def _segmentos_da_posicao(dados: portfolio.DadosPainelVetorizado, k: int, s: int, fim: int,
                          mantidos: Callable[[int], set]) -> list[tuple[int, int, int]]:
    """
    Os trechos (índice do papel, mês inicial, mês final) de uma posição de `s` a `fim` que termina no papel `k`: se ela
    chegou a `k` por migração de um papel renomeado (a, nº180), o trecho do antigo vem antes — até o último mês com preço
    dele (u), com o novo a partir de u + 1, o mês em que o motor migra pelo valor ao último preço. O antigo é o que a
    carteira tinha em u (`mantidos(t)`: os índices em carteira no mês t), o que separa a migração da compra direta do
    novo. O retorno da posição é o produto dos retornos dos trechos.
    """
    trechos, atual, ate = [], k, fim
    while dados.tipo_saida is not None:
        antigos = []
        for o in np.flatnonzero((dados.sucessor == atual) & (dados.tipo_saida == deslistagem.RENOMEADO)):
            vida = np.flatnonzero(dados.presente[:, o])
            if len(vida) and s <= vida[-1] < ate and int(o) in mantidos(int(vida[-1])):
                antigos.append((int(o), int(vida[-1])))
        if not antigos:
            break
        o, u = antigos[0]
        trechos.insert(0, (atual, u + 1, ate))
        atual, ate = o, u
    trechos.insert(0, (atual, s, ate))
    return trechos


def leituras_p(res: ResultadoEstudo, chave: str = CHAVE_P, cenario: str | None = None, n: int | None = None) -> dict:
    """
    As leituras descritivas pré-registradas do P (nº272, seção 8.5 do `METODO.md`), na trajetória de `chave` no
    `cenario` (o principal por padrão), sem teste:
    - `posicoes`: cada posição — 1ª compra (safra = o ano), fim (o último mês com preço antes da saída forçada, ou o fim
      da janela), meses, retorno anualizado da ação pela série `AJUSTADO` (preço com proventos reinvestidos) da 1ª
      compra ao fim, e o ROE médio da empresa no período (a média mensal do LL ÷ PL do último exercício divulgado, PL > 0);
    - `safras`: por ano da 1ª compra, o número de posições e as medianas do retorno e do ROE;
    - `correlacao`: Pearson e Spearman entre o retorno anualizado e o ROE médio, nas posições com 12 meses ou mais;
    - `permanencia`: média e mediana dos meses de permanência e a fração das posições ainda abertas no fim;
    - `carteira`: mês a mês, posições, posições que não são candidatas, N efetivo (1 ÷ Σ w², pesos a mercado das
      posições), maior peso e peso das 5 maiores no patrimônio, fração em caixa;
    - `contribuicao` e `concentracao`: por empresa, a soma, nos meses, do peso no fim do mês anterior × o retorno total
      da ação no mês (nº262, 1.4), e a fração do total das 5 maiores;
    - `saidas`: as saídas forçadas — tipo (a, b, c), mês, valor de saída, fração do patrimônio do mês anterior, custo e
      ganho contra o custo.
    """
    n = n or res.cfg.n
    cenario = cenario or config_mod.CENARIO_PRINCIPAL
    r = res.resultados.get((chave, cenario, n))
    ctx = res.contexto
    if r is None or ctx is None:
        return {}
    tratamento = config_mod.como_cenario(cenario).tratamento
    periodos = res.periodos
    col = {t: k for k, t in enumerate(ctx.tickers)}
    empresa = ctx.empresa_por_indice()
    ajustado = ctx.dados("acao").preco
    dados = ctx.dados(tratamento)
    ctx.qualidade()
    ins = ctx._qualidade["insumos"]
    pl, ll = np.asarray(ins.ex["PL"][:, :, -1], dtype=float), np.asarray(ins.ex["LL"][:, :, -1], dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        roe = np.where(pl > 0, ll / np.where(pl > 0, pl, 1.0), np.nan)
    ipos = {p: i for i, p in enumerate(periodos)}
    T = len(periodos)

    def mantidos(t: int) -> set:
        return {col[tk] for tk in r.ilustrativa.holdings_por_periodo.get(periodos[t], {})}

    posicoes = []
    for p in _posicoes_da_trajetoria(r, periodos):
        k, s = col[p["ticker"]], ipos[p["compra"]]
        fim = T - 1 if p["saida"] is None else ipos[p["saida"]] - 1   # a saída forçada é no mês seguinte ao último preço
        meses = (T - 1 if p["saida"] is None else ipos[p["saida"]]) - s   # a permanência vai até o mês da saída
        # o papel renomeado (a) leva a 1ª compra do antigo: o retorno e o ROE encadeiam os dois (V1 da nº274)
        segmentos = _segmentos_da_posicao(dados, k, s, fim, mantidos)
        ret = np.nan
        if fim > s and all(ajustado[b, j] > 0 and ajustado[e, j] > 0 for j, b, e in segmentos):
            ret = float(np.prod([ajustado[e, j] / ajustado[b, j] for j, b, e in segmentos])) ** (12 / (fim - s)) - 1
        trecho = np.concatenate([roe[b: e + 1, j] for j, b, e in segmentos])
        roe_medio = float(np.nanmean(trecho)) if np.isfinite(trecho).any() else np.nan
        posicoes.append({"ticker": p["ticker"], "empresa": empresa[k], "safra": int(p["compra"][:4]), "compra": p["compra"],
                         "fim": periodos[fim], "motivo do fim": p["motivo"], "meses": meses, "retorno anualizado": ret,
                         "ROE médio": roe_medio})
    posicoes = pd.DataFrame(posicoes, columns=["ticker", "empresa", "safra", "compra", "fim", "motivo do fim", "meses",
                                               "retorno anualizado", "ROE médio"])
    saida = {"posicoes": posicoes}
    saida["safras"] = posicoes.groupby("safra").agg(
        posicoes=("ticker", "size"), retorno_mediano=("retorno anualizado", "median"),
        roe_mediano=("ROE médio", "median")).reset_index()
    ok = posicoes[(posicoes["meses"] >= 12) & posicoes["retorno anualizado"].notna() & posicoes["ROE médio"].notna()]
    saida["correlacao"] = pd.DataFrame([{
        "posições (≥ 12 meses)": len(ok),
        "Pearson": float(ok["retorno anualizado"].corr(ok["ROE médio"])) if len(ok) > 2 else np.nan,
        "Spearman": float(ok["retorno anualizado"].corr(ok["ROE médio"], method="spearman")) if len(ok) > 2 else np.nan}])
    saida["permanencia"] = pd.DataFrame([{
        "posições": len(posicoes), "meses médios": float(posicoes["meses"].mean()) if len(posicoes) else np.nan,
        "meses medianos": float(posicoes["meses"].median()) if len(posicoes) else np.nan,
        "fração aberta no fim": float((posicoes["motivo do fim"] == "aberta").mean()) if len(posicoes) else np.nan}])

    entrada = "base" if chave.endswith("_BASE") else "conservador"
    cand = candidatas_p(ctx, entrada)
    h = r.ilustrativa.historico
    linhas, contrib = [], {}
    w_ant = None
    for t, periodo in enumerate(periodos):
        carteira = r.ilustrativa.holdings_por_periodo.get(periodo, {})
        idx = np.array([col[tk] for tk in carteira], dtype=int)
        un = np.array(list(carteira.values()), dtype=float)
        val = un * dados.preco[t, idx] if len(idx) else np.zeros(0)
        v_total = float(h.loc[periodo, "valor_carteira"])
        if w_ant:
            for k, w in w_ant.items():
                p0 = dados.preco[t - 1, k]
                if not dados.presente[t, k] or p0 <= 0:
                    continue   # saída forçada: vira caixa ao último preço (retorno 0 no mês)
                ret_k = (dados.preco[t, k] * dados.fator_continuidade[t, k] + dados.dividendo_por_acao[t, k]) / p0 - 1
                contrib[empresa[k]] = contrib.get(empresa[k], 0.0) + w * ret_k
        w_ant = {int(k): float(v) / v_total for k, v in zip(idx, val)} if v_total > 0 else {}
        investido = float(val.sum())
        w_inv = val / investido if investido > 0 else np.zeros(0)
        w_pat = np.sort(val / v_total)[::-1] if v_total > 0 and len(val) else np.zeros(0)
        linhas.append({"mes": periodo, "posições": len(idx),
                       "posições não candidatas": int((~cand[t, idx]).sum()) if len(idx) else 0,
                       "N efetivo": float(1.0 / np.sum(w_inv ** 2)) if len(w_inv) else 0.0,
                       "maior peso": float(w_pat[0]) if len(w_pat) else 0.0,
                       "peso das 5 maiores": float(w_pat[:5].sum()) if len(w_pat) else 0.0,
                       "fração em caixa": float(h.loc[periodo, "caixa_ocioso_fim_periodo"]) / v_total if v_total > 0 else np.nan})
    saida["carteira"] = pd.DataFrame(linhas).set_index("mes")
    c = pd.Series(contrib, dtype=float).sort_values(ascending=False)
    total = float(c.sum())
    t_c = c.rename("contribuição").to_frame()
    t_c.index.name = "empresa"
    t_c["fração do total"] = t_c["contribuição"] / total if total > 0 else np.nan
    saida["contribuicao"] = t_c.reset_index()
    saida["concentracao"] = pd.DataFrame([{"empresas com contribuição": len(c), "contribuição total": total,
                                           "fração das 5 maiores": float(c.iloc[:5].sum() / total) if total > 0 else np.nan}])

    saidas = []
    for v in r.ilustrativa.vendas:
        if v["motivo"] not in ("fim_de_serie", "perda_total") or v["periodo"] not in ipos:
            continue
        t = ipos[v["periodo"]]
        k = col[v["ticker"]]
        anterior = float(h["valor_carteira"].iloc[t - 1]) if t > 0 else np.nan
        tipo = dados.tipo_saida[k] if dados.tipo_saida is not None else deslistagem.DESLISTADO
        custo = float(v.get("custo", np.nan))
        saidas.append({"ticker": v["ticker"], "mes": v["periodo"], "tipo": tipo, "compra": v.get("compra"),
                       "valor de saída": v["valor"], "fração do patrimônio anterior": v["valor"] / anterior if anterior > 0 else np.nan,
                       "custo": custo, "ganho contra o custo": v["valor"] - custo})
    # a migração (a) não é venda e não fica em `vendas`: sai das posições do mês anterior (V1 da nº274)
    for t in range(1, T):
        for tk, un in r.ilustrativa.holdings_por_periodo.get(periodos[t - 1], {}).items():
            k = col[tk]
            if dados.presente[t, k] or dados.tipo_saida is None or dados.tipo_saida[k] != deslistagem.RENOMEADO:
                continue
            suc = int(dados.sucessor[k])
            if suc < 0 or not dados.presente[t, suc] or not dados.preco[t, suc] > 0:
                continue   # sem preço do sucessor no mês a (a) é vendida e já está acima
            valor = float(un) * float(dados.preco[t - 1, k])
            anterior = float(h["valor_carteira"].iloc[t - 1])
            saidas.append({"ticker": tk, "mes": periodos[t], "tipo": deslistagem.RENOMEADO, "compra": None,
                           "valor de saída": valor, "fração do patrimônio anterior": valor / anterior if anterior > 0 else np.nan,
                           "custo": np.nan, "ganho contra o custo": np.nan})
    saida["saidas"] = pd.DataFrame(saidas, columns=["ticker", "mes", "tipo", "compra", "valor de saída",
                                                    "fração do patrimônio anterior", "custo", "ganho contra o custo"])
    return saida


def tabela_comparacao_k_p(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """P − K (nº272), descritiva, por cenário: CAGR, drawdown e fração em caixa do P, da `P_BASE` e do `K_REF` (o K
    rodado dentro do P, com a saída (c) ao último preço) e as diferenças de CAGR P − K."""
    n = n or res.cfg.n
    resumo = tabela_resumo(res, n=n)
    rotulos = {v.chave: v.rotulo for v in res.variantes}
    linhas = []
    for nome in res.nomes_cenarios():
        linha = {"cenario": nome, "aporte anual (R$)": res.aporte(nome)}
        for chave in (CHAVE_P, ENTRADAS_P["base"], CHAVE_K_REF):
            r = res.resultados.get((chave, nome, n))
            if r is None or chave not in rotulos or (nome, rotulos[chave]) not in resumo.index:
                continue
            m = resumo.loc[(nome, rotulos[chave])]
            linha[f"CAGR {chave}"] = float(m["CAGR"])
            linha[f"drawdown {chave}"] = float(m["Drawdown máximo"])
            linha[f"fração em caixa {chave}"] = r.operacional.get("fracao_caixa", np.nan)
        for chave in (CHAVE_P, ENTRADAS_P["base"]):
            if f"CAGR {chave}" in linha and f"CAGR {CHAVE_K_REF}" in linha:
                linha[f"{chave} − K (CAGR)"] = linha[f"CAGR {chave}"] - linha[f"CAGR {CHAVE_K_REF}"]
        linhas.append(linha)
    return pd.DataFrame(linhas)


SUBPERIODOS_J = (("2001-01", "2004-12"), ("2005-01", "2008-12"), ("2009-01", "2015-12"), ("2016-01", "2025-12"))


def tabela_subperiodos_j(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    Estudo J (nº247, D10), leitura descritiva sem teste e sem critério, no cenário principal e no N padrão: o CAGR e o
    drawdown máximo de cada estratégia (nas duas regras), da CX, do A_ref, do H e do I de referência, do CDI e do
    Ibovespa em cada subperíodo (2001–04, 2005–08, 2009–15, 2016–25; a base é o mês anterior ao subperíodo, ou o 1º mês
    de rodada), e a composição média das avaliáveis no período (`composicao_subperiodos_j`, sem retorno). Nenhuma
    hipótese muda por ela.
    """
    n = n or res.cfg.n
    P = config_mod.CENARIO_PRINCIPAL
    if P not in res.benchmarks:
        return pd.DataFrame()
    b = res.benchmarks[P]
    inicio_rodada = res.inicio_efetivo.get(P, res.periodos[0])
    series = {v.chave: res.resultados[(v.chave, P, n)].quota["mediana"] for v in res.simuladas()
              if (v.chave, P, n) in res.resultados}
    series.update({"CDI": b["quota_cdi"], "Ibovespa": b["quota_ibovespa"]})
    composicao = composicao_subperiodos_j(res.contexto)
    linhas = []
    for ini, fim in SUBPERIODOS_J:
        base = max(str(pd.Period(ini, freq="M") - 1), inicio_rodada)
        linha = {"subperiodo": f"{ini[:4]}–{fim[:4]}", "base": base, "fim": fim, "cenario": P}
        for chave, q in series.items():
            trecho = q.loc[base:fim]
            linha[f"CAGR {chave}"] = _cagr_quota(trecho) if len(trecho) > 1 else np.nan
            linha[f"drawdown {chave}"] = float(metrics.max_drawdown(trecho / trecho.iloc[0])) if len(trecho) > 1 else np.nan
        linha.update(composicao.loc[linha["subperiodo"]].to_dict())
        linha["leitura"] = "descritiva"
        linhas.append(linha)
    return pd.DataFrame(linhas)


def tabela_comparacao_quant(res: ResultadoEstudo, n: int | None = None) -> pd.DataFrame:
    """
    As medidas das hipóteses do H (nº224), por cenário, sem teste: a mediana dos CAGR dos 3 métodos do núcleo com venda
    no V_base e a média dos CAGR das 8 métricas do E, do F e do G rodados na mesma janela (Hh1); o drawdown máximo de
    cada método do núcleo e a mediana dos drawdowns das métricas de cada estudo quant (Hh3).
    """
    resumo = tabela_resumo(res, n=n)
    nucleo = [v for v in res.simuladas() if v.metodo in valor_justo.NUCLEO and v.venda == "base" and not eh_referencia(v)
              and not v.chave.endswith(SUFIXO_BETA)]
    linhas = []
    for nome in res.nomes_cenarios():
        if nome not in resumo.index.get_level_values(0):
            continue
        r = resumo.loc[nome]
        linha = {"cenario": nome, "aporte anual (R$)": res.aporte(nome)}
        cagr_nucleo = [float(r.loc[v.rotulo, "CAGR"]) for v in nucleo if v.rotulo in r.index]
        linha["mediana CAGR do núcleo (V_base)"] = float(np.median(cagr_nucleo)) if cagr_nucleo else np.nan
        for v in nucleo:
            if v.rotulo in r.index:
                linha[f"drawdown {v.metodo}"] = float(r.loc[v.rotulo, "Drawdown máximo"])
        for estudo, prefixo in PREFIXOS_QUANT.items():
            rot = [v.rotulo for v in res.simuladas() if v.chave.startswith(prefixo) and v.rotulo in r.index]
            if not rot:
                continue
            linha[f"média CAGR {estudo}"] = float(r.loc[rot, "CAGR"].astype(float).mean())
            linha[f"mediana drawdown {estudo}"] = float(r.loc[rot, "Drawdown máximo"].astype(float).median())
        linhas.append(linha)
    return pd.DataFrame(linhas)


def diagnostico_ilustrativa(res: ResultadoEstudo, cenario: str) -> pd.DataFrame:
    """
    A simulação ilustrativa (seed base) de cada variante no cenário: ativos no
    fim, tickers distintos comprados, rodadas com compra incompleta (menos de N
    elegíveis), caixa parado médio, posições que deslistaram dentro da janela,
    no motor rotativo, imposto pago e vendas adiadas por falta de negócio e, no
    cenário com corretagem, a corretagem paga e as ordens que a parte do caixa
    não cobria (nº190).
    """
    ctx = res.contexto
    fim = ctx.mercado.meses.index(res.periodos[-1])
    ultimo = dict(zip(ctx.mercado.tickers, ctx.mercado.ultimo_mes))
    c = config_mod.ler_cenario(cenario)
    rod = portfolio.calendario_rodadas(res.periodos, c.frequencia)
    linhas = {}
    for v in res.simuladas():
        r = res.resultados.get((v.chave, cenario, res.cfg.n))
        if r is None:
            continue
        h = r.ilustrativa.historico
        comprados = {t for ts in r.ilustrativa.selecionados_por_periodo.values() for t in ts}
        mantidos = {t for hold in r.ilustrativa.holdings_por_periodo.values() for t in hold}
        linha = {
            "ativos na carteira no fim": int(h["n_ativos_carteira"].iloc[-1]),
            "tickers distintos comprados": len(comprados),
            "rodadas": int(rod.sum()),
            "rodadas com menos de N comprados": int((h["n_selecionados"].to_numpy()[rod] < res.cfg.n).sum()),
            "caixa parado médio (% do valor)": float((h["caixa_ocioso_fim_periodo"] / h["valor_carteira"].where(h["valor_carteira"] > 0)).mean()),
            "posições deslistadas na janela": sum(1 for t in mantidos if ultimo.get(t, fim) < fim),
        }
        if "imposto_pago_periodo" in h:
            linha["imposto pago (R$)"] = float(h["imposto_pago_periodo"].sum())
            linha["vendas adiadas sem negócio"] = int(h["vendas_bloqueadas_sem_negocio"].sum())
        if c.custo != "bruto":
            linha["corretagem paga (R$)"] = float(h["corretagem_periodo"].sum())
            linha["ordens"] = int(h["ordens_periodo"].sum())
            linha["ordens que a parte não cobria"] = int(h["ordens_sem_valor_periodo"].sum())
        linhas[v.rotulo] = linha
    return pd.DataFrame(linhas).T


def sensibilidade_ranking(res: ResultadoEstudo, cenario: str = "Q_carteira", subperiodo: str = "2010-01") -> pd.DataFrame:
    """
    Estudos de ranking (E, F), nº172: o excesso de CAGR sobre o aleatório A no
    cenário, e o mesmo excesso (1) com o sinal defasado 1 mês (decide num
    fechamento, compra no seguinte -- tira o efeito de reaproveitar o preço da
    decisão na compra); (2) com todo salto de 3× ou mais tratado como mudança de
    unidade (tira movimentos extremos e erros de dado; o aleatório A também roda
    assim); (3) só de `subperiodo` em diante, quando a data de divulgação dos
    balanços é observada (antes de 2010 é estimada, nº143); (4) os dois juntos.
    """
    ctx = res.contexto
    freq, trat, custo, _ = config_mod.ler_cenario(cenario)
    aporte_c = res.aporte(cenario)
    n = res.cfg.n
    ref_v = next(v for v in res.variantes if v.chave in ("A", CHAVE_REFERENCIA))
    ref = res.r(ref_v.chave, cenario).quota["mediana"]
    ctx_lag = ctx.com_extra(defasagem_sinal=1)
    ctx_salto = ctx.com_extra(neutralizar_saltos=True)
    ref_salto = rodar_variante(ctx_salto, ref_v, freq, trat, n, guardar_holdings=False, custo=custo,
                               aporte=aporte_c).quota["mediana"]
    ini = res.inicio_efetivo[cenario]
    base_sub = str(pd.Period(subperiodo, freq="M") - 1)

    def cagr(q: pd.Series, desde: str) -> float:
        q = q.loc[desde:]
        return float(q.iloc[-1] / q.iloc[0]) ** (PERIODOS_POR_ANO / (len(q) - 1)) - 1

    linhas = {}
    for v in res.simuladas():
        if v.chave in CHAVES_REFERENCIA:
            continue
        q = res.r(v.chave, cenario).quota["mediana"]
        q_lag = rodar_variante(ctx_lag, v, freq, trat, n, guardar_holdings=False, custo=custo, aporte=aporte_c).quota["mediana"]
        q_salto = rodar_variante(ctx_salto, v, freq, trat, n, guardar_holdings=False, custo=custo,
                                 aporte=aporte_c).quota["mediana"]
        linhas[v.rotulo] = {
            "excesso sobre A": cagr(q, ini) - cagr(ref, ini),
            "sinal defasado 1 mês": cagr(q_lag, ini) - cagr(ref, ini),
            "sem saltos de 3×": cagr(q_salto, ini) - cagr(ref_salto, ini),
            f"só {subperiodo[:4]}+": cagr(q, base_sub) - cagr(ref, base_sub),
            f"só {subperiodo[:4]}+, sinal defasado": cagr(q_lag, base_sub) - cagr(ref, base_sub),
        }
    t = pd.DataFrame(linhas).T
    t.index.name = cenario
    return t


def excesso_sobre_referencia(res: ResultadoEstudo, cenario: str, n: int | None = None) -> pd.DataFrame:
    """Índice de excesso (quota da variante ÷ quota do aleatório A, medianas) por variante, no cenário."""
    ref = res.resultados.get(("A", cenario, n or res.cfg.n)) or res.resultados.get((CHAVE_REFERENCIA, cenario, n or res.cfg.n))
    if ref is None:
        raise KeyError(f"sem aleatório A no cenário {cenario}")
    cols = {}
    for v in res.simuladas():
        r = res.resultados.get((v.chave, cenario, n or res.cfg.n))
        if r is not None and v.chave not in ("A", CHAVE_REFERENCIA):
            cols[v.rotulo] = res.recorte(cenario, r.quota["mediana"]) / res.recorte(cenario, ref.quota["mediana"])
    return pd.DataFrame(cols)


def eventos_em_posicoes(res: ResultadoEstudo, tipos=("CISAO", "SUBSCRICAO")) -> pd.DataFrame:
    """Eventos de Proventos (data-ex) que caem em posições da simulação ilustrativa, por cenário e variante (nº152)."""
    pe = data_io.load_proventos()
    pe = pe[pe["TIPO_EVENTO"].isin(tipos)].copy()
    pe["MES"] = portfolio.mes_da_data_ex(pe["DATA_EX_1"])
    chave_eventos = pe.groupby(["MES", "TICKER"])["TIPO_EVENTO"].agg(list).to_dict()
    linhas = []
    for (chave, cenario, n), r in res.resultados.items():
        if n != res.cfg.n or not r.ilustrativa.holdings_por_periodo:
            continue
        contagem = {t: 0 for t in tipos}
        for mes, hold in r.ilustrativa.holdings_por_periodo.items():
            for tk in hold:
                for tipo in chave_eventos.get((mes, tk), []):
                    contagem[tipo] += 1
        linhas.append({"cenario": cenario, "variante": chave, **contagem})
    return pd.DataFrame(linhas)


# ---------------------------------------------------------------------------
# Exportação
# ---------------------------------------------------------------------------


def tabela_trocas(res: ResultadoEstudo, cenario: str | None = None, n: int | None = None) -> pd.DataFrame:
    """
    nº280: as trocas documentadas executadas na trajetória de cada variante determinística (ou ilustrativa) do cenário
    (padrão: o principal, se rodou; senão o 1º): origem, mês, destinos, dinheiro recebido e o valor no mês da troca.
    """
    nomes = res.nomes_cenarios()
    cenario = cenario or (config_mod.CENARIO_PRINCIPAL if config_mod.CENARIO_PRINCIPAL in nomes else nomes[0])
    linhas = []
    for v in res.simuladas():
        r = res.resultados.get((v.chave, cenario, res.cfg.n if n is None else n))
        if r is None:
            continue
        for x in r.ilustrativa.vendas:
            if x.get("motivo") == "troca_documentada":
                linhas.append({"variante": v.chave, "cenario": cenario, "origem": x["ticker"], "mes": x["periodo"],
                               "compra": x.get("compra"), "destinos": "+".join(x["destinos"]),
                               "dinheiro": x["dinheiro"], "valor no mês da troca": x["valor"]})
    return pd.DataFrame(linhas, columns=["variante", "cenario", "origem", "mes", "compra", "destinos", "dinheiro",
                                         "valor no mês da troca"])


def exportar_resultados(res: ResultadoEstudo, dir_estudo: Path, chave: str | None = None) -> list[Path]:
    """
    `results/<estudo>/<cenario>/`: `config_usado.json` (com o sha da base final
    e as três dimensões do cenário), `metrics_resumo`, `equity_curve`,
    `auditoria_ilustrativa`; e em `results/<estudo>/`: `resumo_cenarios`,
    `vitorias_blocos`, `robustez_vs_cdi`, `robustez_vs_aleatorio` e, com a
    régua do motor rotativo, `robustez_vs_rotacao` (colunas da nº192).
    """
    dir_estudo = Path(dir_estudo)
    gravados = []
    versao = data_io.versao_base_final()
    if chave is None:  # o notebook (com o interruptor) não passa a chave: a mesma conta do exportador (nº298, A7r-01)
        chave = chave_cache(res.cfg, None, res.nomes_cenarios())
    # uma robustez posterior (nº280, nº282: o config congelado com uma opção trocada) não tem hipótese própria: não grava
    # `hipoteses.csv` nem as leituras de posição do P, e deixa a marca em `robustez_posterior.json`
    posterior = res.cfg.extra.get("robustez_posterior")
    resumo = tabela_resumo(res)
    for nome in res.nomes_cenarios():
        d = dir_estudo / nome
        d.mkdir(parents=True, exist_ok=True)
        cfg_c = res.cfg.com_cenario(*config_mod.ler_cenario(nome))
        cfg_c.versao_base_final = versao
        # nº298 (A7-07): o hash do motor, as versões das bibliotecas e a chave do resultado, além do sha da base
        cfg_c.extra = {**cfg_c.extra, "variantes": [v.chave for v in res.variantes],
                       "n_sims_por_variante": {v.chave: (1 if v.deterministico else res.cfg.n_sims) for v in res.simuladas()},
                       "hash_motor": hash_motor(), "versoes": versoes_bibliotecas(), "chave_resultado": chave}
        cfg_c.salvar(d / "config_usado.json")
        gravados.append(d / "config_usado.json")
        r_c = resumo.loc[nome]
        r_c.to_csv(d / "metrics_resumo.csv")
        r_c.astype(float).to_parquet(d / "metrics_resumo.parquet")
        curva = res.benchmarks[nome].copy()
        for v in res.simuladas():
            r = res.resultados.get((v.chave, nome, res.cfg.n))
            if r is None:
                continue
            for parte, df in (("quota", r.quota), ("valor", r.valor)):
                for col in ("mediana", "p10", "p90"):
                    curva[f"{parte}_{v.chave}_{col}"] = df[col].to_numpy()
        curva.index.name = "periodo"
        curva.to_csv(d / "equity_curve.csv")
        curva.to_parquet(d / "equity_curve.parquet")
        aud = []
        for v in res.simuladas():
            r = res.resultados.get((v.chave, nome, res.cfg.n))
            if r is not None:
                h = r.ilustrativa.historico.copy()
                h.insert(0, "variante", v.chave)
                aud.append(h)
        if aud:
            pd.concat(aud).to_csv(d / "auditoria_ilustrativa.csv")
        gravados += [d / "metrics_resumo.csv", d / "equity_curve.csv"]
    resumo.to_csv(dir_estudo / "resumo_cenarios.csv")
    tabela_vitorias_blocos(res).to_csv(dir_estudo / "vitorias_blocos.csv")
    # nº219: uma família de testes por aporte; o do config grava os nomes de sempre, os outros ganham o sufixo
    for aporte in res.aportes():
        sufixo = "" if aporte == res.cfg.aporte_anual else f"_a{int(aporte)}"
        for referencia, arquivo in (("CDI", "robustez_vs_cdi"), ("Aleatório A", "robustez_vs_aleatorio"),
                                    ("Rotação sorteada", "robustez_vs_rotacao"), ("F (mesma métrica)", "robustez_vs_f"),
                                    (REFERENCIA_CX, "robustez_vs_cx"), (REFERENCIA_I_PRINCIPAL, "robustez_vs_i"),
                                    (REFERENCIA_J_PRINCIPAL, "robustez_vs_j"), (REFERENCIA_QUALIDADE, "robustez_vs_qualidade")):
            t = tabela_robustez(res, referencia, aporte=aporte)
            if len(t) or referencia == "CDI":
                t.to_csv(dir_estudo / f"{arquivo}{sufixo}.csv")
    perda = tabela_perda_corretagem(res, resumo=resumo)
    if len(perda):
        perda.to_csv(dir_estudo / "perda_corretagem_por_aporte.csv", index=False)
    oper = tabela_operacional(res)
    if len(oper):
        oper.to_csv(dir_estudo / "operacional.csv", index=False)
    if any(v.mecanismo == "rotativa" and not eh_referencia(v) for v in res.simuladas()):
        diagnostico_vendas(res).to_csv(dir_estudo / "diagnostico_vendas.csv", index=False)
    if res.cfg.extra.get("tipo") == "valor_justo":  # H (nº224): cobertura sem retorno e as medidas das hipóteses
        cobertura_valor_justo(res.contexto).to_csv(dir_estudo / "cobertura.csv")
        tabela_comparacao_quant(res).to_csv(dir_estudo / "comparacao_quant.csv", index=False)
        gravados += [dir_estudo / "cobertura.csv", dir_estudo / "comparacao_quant.csv"]
    if res.cfg.extra.get("tipo") == "valor_justo_combinado":  # I (nº230, nº232): cobertura, comparação com o H, hipóteses
        cobertura_valor_combinado(res.contexto).to_csv(dir_estudo / "cobertura.csv")
        tabela_comparacao_h(res).to_csv(dir_estudo / "comparacao_h.csv", index=False)
        gravados += [dir_estudo / "cobertura.csv", dir_estudo / "comparacao_h.csv"]
        if not posterior:
            tabela_hipoteses_i(res).to_csv(dir_estudo / "hipoteses.csv", index=False)
            gravados.append(dir_estudo / "hipoteses.csv")
    if res.cfg.extra.get("tipo") == "qualidade":  # J (nº244, nº247): cobertura e composição, regras, hipóteses e subperíodos
        cobertura_qualidade(res.contexto).to_csv(dir_estudo / "cobertura.csv")
        tabela_regras_j(res).to_csv(dir_estudo / "comparacao_regras.csv", index=False)
        gravados += [dir_estudo / "cobertura.csv", dir_estudo / "comparacao_regras.csv"]
        if not posterior:
            tabela_hipoteses_j(res).to_csv(dir_estudo / "hipoteses.csv", index=False)
            gravados.append(dir_estudo / "hipoteses.csv")
        composicao_qmj(res.contexto).to_csv(dir_estudo / "composicao_qmj.csv")
        tabela_subperiodos_j(res).to_csv(dir_estudo / "subperiodos.csv", index=False)
        gravados += [dir_estudo / "composicao_qmj.csv", dir_estudo / "subperiodos.csv"]
    if res.cfg.extra.get("tipo") == "qualidade_valor":  # K (nº249): cobertura, perda da aprovação e hipóteses
        cobertura_k(res.contexto).to_csv(dir_estudo / "cobertura.csv")
        tabela_aprovacao_k(res).to_csv(dir_estudo / "aprovacao_k.csv", index=False)
        gravados += [dir_estudo / "cobertura.csv", dir_estudo / "aprovacao_k.csv"]
        if not posterior:
            tabela_hipoteses_k(res).to_csv(dir_estudo / "hipoteses.csv", index=False)
            gravados.append(dir_estudo / "hipoteses.csv")
    if res.cfg.extra.get("tipo") == "proprietario":  # P (nº272): cobertura, hipóteses, P − K e as leituras descritivas
        cobertura_p(res.contexto).to_csv(dir_estudo / "cobertura.csv")
        tabela_comparacao_k_p(res).to_csv(dir_estudo / "comparacao_k.csv", index=False)
        gravados += [dir_estudo / "cobertura.csv", dir_estudo / "comparacao_k.csv"]
        if not posterior:
            tabela_hipoteses_p(res).to_csv(dir_estudo / "hipoteses.csv", index=False)
            gravados.append(dir_estudo / "hipoteses.csv")
        if res.cfg.eventos_societarios == "migrar":  # nº280: as trocas documentadas executadas
            tabela_trocas(res).to_csv(dir_estudo / "trocas.csv", index=False)
            gravados.append(dir_estudo / "trocas.csv")
        if not posterior:
            dir_leituras = dir_estudo / "leituras"
            dir_leituras.mkdir(parents=True, exist_ok=True)
            for chave in ENTRADAS_P.values():
                for nome, t in leituras_p(res, chave).items():
                    arquivo = dir_leituras / f"{nome}_{chave}.csv"
                    t.to_csv(arquivo, index=(nome == "carteira"))
                    gravados.append(arquivo)
    gravados += [dir_estudo / "resumo_cenarios.csv", dir_estudo / "vitorias_blocos.csv"]
    if posterior:
        with open(dir_estudo / "robustez_posterior.json", "w", encoding="utf-8") as f:
            json.dump({"rotulo": posterior, "deslistagem": res.cfg.deslistagem,
                       "eventos_societarios": res.cfg.eventos_societarios,
                       "aliquota_ganho_capital": res.cfg.aliquota_ganho_capital,
                       "nota": "robustez posterior aos resultados, descritiva: sem hipótese própria e sem veredito"},
                      f, ensure_ascii=False, indent=2)
        gravados.append(dir_estudo / "robustez_posterior.json")
    with open(dir_estudo / "variantes.json", "w", encoding="utf-8") as f:
        json.dump([{"chave": v.chave, "rotulo": v.rotulo, "mecanismo": v.mecanismo, "deterministico": v.deterministico,
                    "pendente": v.pendente, "familia": v.familia} for v in res.variantes], f, ensure_ascii=False, indent=2)
    return gravados
