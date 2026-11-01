"""
As regras do motor de tese (Estudo H, nº224), separadas do motor (`portfolio.simular_carteira_tese`) como a seleção
fica separada dos outros motores (`selection.py`):

- `DecisorTese` — a regra do H para um método e uma variante de venda: compra quem tem P < V_cons e margem ≤ 90%
  (no universo, 1 classe por empresa), pela maior margem, até N empresas na carteira, sem obrigação de completar;
  vende pela tese realizada (P ≥ V_base, ou V_otim na variante 2) ou pela tese quebrada (o método deixou de se
  aplicar, ou V_base < o V_cons da 1ª compra), esta só depois de 12 meses da 1ª compra; nunca pelo ranking.
- `DecisorEspelho` — a régua `CX_ref`: o aleatório com a mesma regra de caixa. Em cada rodada lê a trajetória do H
  na mesma variante, cenário e N (vendas por regra, posições depois da rodada, fração do caixa investida), vende o
  mesmo número de posições sorteadas, compra empresas sorteadas entre as avaliáveis pelo mesmo método até ter o mesmo
  número de posições e investe a mesma fração do caixa, em partes iguais, com o mesmo teto de 1/N.
- `decisor_combinado` — o decisor do Estudo I (nº230): o `DecisorTese` sobre o valor justo combinado, com o grupo
  elegível da variante (ordem dos cenários e, com confiança, D e L) como filtro de compra. O H_ord (nº232) é o
  `DecisorTese` de um método com a ordem dos cenários dele como filtro de compra.
- `DecisorAprovacao` — o decisor do Estudo J (nº244): sorteia, até N posições, entre as empresas aprovadas pela
  estratégia de qualidade; vende a que perde a aprovação, só depois de 12 meses; não olha preço.
- `DecisorEspelhoPorSimulacao` — a `CX_` do J: o `DecisorEspelho` com a agenda da mesma simulação da estratégia (a
  semente chega pelo `iniciar_semente` do motor).
- `decisor_k` — o decisor do Estudo K (nº249): o do I com a entrada restrita às aprovadas no QMJ e a perda da aprovação
  como tese quebrada (c), com a mesma permanência mínima.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .portfolio import DecisaoRodada

PERMANENCIA_QUEBRADA_MESES = 12  # nº224: a tese quebrada só vende depois de 12 meses da 1ª compra (o prazo do G)
VENDAS = ("base", "otimista")


@dataclass
class DecisorTese:
    """
    Matrizes [T, K] alinhadas aos `dados` do motor: `v_cons`, `v_base`, `v_venda` (V_base ou V_otim), `aplicavel`
    (matriz do método; no I, k ≥ 2) e `preco_sinal` (o preço bruto do mês, com que o valor é comparado — nº159).

    `filtro_compra` (opcional, [T, K] bool): fora dele a empresa não é candidata — não é comprada nem recebe caixa —,
    e a venda (tese realizada e quebrada) não muda. No I é o grupo elegível da variante (nº230); no H_ord, a ordem dos
    cenários do método (nº232). None é o H, sem mudança. `quebra_aprovacao` (opcional, [T, K] bool, o K, nº249): True
    onde a empresa não está aprovada no mês — a tese quebrada (c), com o mesmo prazo das outras; vende com o motivo
    `quebrada_qualidade` quando (a) e (b) não valem. `diagnostico_compra` (opcional, nome -> [T, K]): o valor de
    cada matriz na compra nova vai para a decisão da rodada (no I: métodos aplicáveis, divergência e largura).
    """

    v_cons: np.ndarray
    v_base: np.ndarray
    v_venda: np.ndarray
    aplicavel: np.ndarray
    preco_sinal: np.ndarray
    teto_margem: float = 0.90
    permanencia_quebrada: int = PERMANENCIA_QUEBRADA_MESES
    filtro_compra: np.ndarray | None = None
    diagnostico_compra: dict | None = None
    quebra_aprovacao: np.ndarray | None = None

    def __post_init__(self):
        with np.errstate(invalid="ignore", divide="ignore"):
            margem = 1.0 - self.preco_sinal / self.v_cons
        self.margem = np.where(self.aplicavel & (self.preco_sinal > 0), margem, np.nan)
        self.candidata = np.isfinite(self.margem) & (self.margem > 0) & (self.margem <= self.teto_margem)
        if self.filtro_compra is not None:
            self.candidata = self.candidata & np.asarray(self.filtro_compra, dtype=bool)

    def iniciar(self, dados, mascara_universo, n, rng):
        return _EstadoTese(self, mascara_universo, n, dados.preco_negociado)


class _EstadoTese:
    def __init__(self, regra: DecisorTese, universo: np.ndarray, n: int, negociado: np.ndarray | None):
        self.r = regra
        self.universo = universo
        self.n = n
        self.negociado = negociado
        self.v_cons_compra: dict[int, float] = {}

    def _negocia(self, t, i):
        return self.negociado is None or bool(self.negociado[t, i])

    def rodada(self, t, holdings, mes_compra, preco_t) -> DecisaoRodada:
        r = self.r
        abertas = [int(i) for i in np.flatnonzero(holdings > 0)]
        vender = []
        for i in abertas:
            p, v = r.preco_sinal[t, i], r.v_venda[t, i]
            if r.aplicavel[t, i] and p > 0 and np.isfinite(v) and p >= v:
                vender.append((i, "realizada"))
                continue
            if mes_compra[i] >= 0 and t - mes_compra[i] < r.permanencia_quebrada:
                continue
            quebra_matriz = not r.aplicavel[t, i]
            quebra_valor = bool(r.aplicavel[t, i] and r.v_base[t, i] < self.v_cons_compra.get(i, -np.inf))
            if quebra_matriz or quebra_valor:
                vender.append((i, "quebrada"))
            elif r.quebra_aprovacao is not None and bool(r.quebra_aprovacao[t, i]):
                vender.append((i, "quebrada_qualidade"))   # o K (nº249): perdeu a aprovação no QMJ
        saem = {i for i, _ in vender if self._negocia(t, i)}
        ficam = [i for i in abertas if i not in saem]
        cand = r.candidata[t] & self.universo[t] & (preco_t > 0)
        mantidas = [i for i in ficam if cand[i]]
        vendidas = {i for i, _ in vender}
        novas = [int(i) for i in np.flatnonzero(cand) if int(i) not in ficam and int(i) not in vendidas]
        # maior margem primeiro; empate pela ordem do ticker (ordenação estável)
        novas = sorted(novas, key=lambda i: -r.margem[t, i])[: max(0, self.n - len(ficam))]
        diagnosticos = ({nome: {i: float(m[t, i]) for i in novas} for nome, m in r.diagnostico_compra.items()}
                        if r.diagnostico_compra else {})
        return DecisaoRodada(vender=vender, alvo=mantidas + novas, fracao=1.0,
                             margens={i: float(r.margem[t, i]) for i in novas}, diagnosticos=diagnosticos)

    def abriu(self, t, i, margem):
        self.v_cons_compra[i] = float(self.r.v_cons[t, i])

    def fechou(self, i):
        self.v_cons_compra.pop(i, None)

    def migrou(self, origem, destino):
        if origem in self.v_cons_compra and destino not in self.v_cons_compra:
            self.v_cons_compra[destino] = self.v_cons_compra.pop(origem)


@dataclass
class Agenda:
    """A trajetória do H que a `CX_ref` copia, por mês: vendas por regra, posições depois da rodada, fração investida."""

    vendas: np.ndarray
    posicoes: np.ndarray
    fracao: np.ndarray

    @classmethod
    def da_trajetoria(cls, historico: pd.DataFrame) -> "Agenda":
        return cls(historico["vendas_regra_periodo"].to_numpy(dtype=int), historico["n_ativos_carteira"].to_numpy(dtype=int),
                   historico["fracao_investida_periodo"].to_numpy(dtype=float))


@dataclass
class DecisorEspelho:
    """A `CX_ref` (nº224). `mascara_universo` do motor = as avaliáveis pelo método no mês (1 classe por empresa)."""

    agenda: Agenda

    def iniciar(self, dados, mascara_universo, n, rng):
        return _EstadoEspelho(self.agenda, mascara_universo, n, rng, dados.preco_negociado)


class _EstadoEspelho:
    def __init__(self, agenda: Agenda, avaliaveis: np.ndarray, n: int, rng, negociado):
        self.a = agenda
        self.avaliaveis = avaliaveis
        self.n = n
        self.rng = rng
        self.negociado = negociado

    def rodada(self, t, holdings, mes_compra, preco_t) -> DecisaoRodada:
        abertas = np.flatnonzero(holdings > 0)
        com_negocio = abertas if self.negociado is None else abertas[self.negociado[t, abertas]]
        k = min(int(self.a.vendas[t]), len(com_negocio))
        vendidas = self.rng.choice(com_negocio, size=k, replace=False) if k else np.array([], dtype=int)
        ficam = [int(i) for i in abertas if i not in set(vendidas.tolist())]
        falta = int(self.a.posicoes[t]) - len(ficam)
        novas = []
        if falta > 0:
            pool = np.flatnonzero(self.avaliaveis[t] & (preco_t > 0) & (holdings <= 0))
            pool = np.setdiff1d(pool, vendidas)
            if len(pool):
                novas = [int(i) for i in self.rng.choice(pool, size=min(falta, len(pool)), replace=False)]
        # a posição sem negócio no mês fica, mas não recebe caixa (seria compra ao preço carregado); a variante nunca
        # reforça sem negócio, porque a candidata precisa do preço bruto do mês (nº235)
        reforco = [i for i in ficam if self.negociado is None or bool(self.negociado[t, i])]
        return DecisaoRodada(vender=[(int(i), "espelho") for i in vendidas], alvo=reforco + novas,
                             fracao=float(self.a.fracao[t]), margens={})

    def abriu(self, t, i, margem):
        pass

    def fechou(self, i):
        pass

    def migrou(self, origem, destino):
        pass


@dataclass
class DecisorEspelhoPorSimulacao:
    """
    A `CX_` do J (nº244): uma agenda por simulação da estratégia (semente -> `Agenda`); a simulação com a semente s copia
    a agenda da simulação s da estratégia. O motor de tese passa a semente por `iniciar_semente`. O sorteio da CX usa um
    fluxo próprio da semente, `default_rng([s, 1])`, e não o da estratégia: com o mesmo fluxo, as compras da CX se
    sobrepunham às da estratégia (V3 da nº245), e o pareamento deixava de ser independente.
    """

    agendas: dict

    def iniciar_semente(self, dados, mascara_universo, n, rng, seed):
        return DecisorEspelho(self.agendas[int(seed)]).iniciar(dados, mascara_universo, n,
                                                              np.random.default_rng([int(seed), 1]))

    def iniciar(self, dados, mascara_universo, n, rng):
        raise TypeError("DecisorEspelhoPorSimulacao precisa da semente: use o motor de tese (iniciar_semente)")


@dataclass
class DecisorAprovacao:
    """
    O decisor do J (nº244) na regra principal: compra, por sorteio, empresas aprovadas pela estratégia de qualidade, até
    N posições (o peso de 1/N é do motor); vende a posição que perdeu a aprovação, só depois de `permanencia` meses da
    1ª compra; não há tese realizada (o J não olha preço). `aprovada`: [T, K] bool, alinhada aos `dados` do motor.
    """

    aprovada: np.ndarray
    permanencia: int = PERMANENCIA_QUEBRADA_MESES

    def iniciar(self, dados, mascara_universo, n, rng):
        return _EstadoAprovacao(self, mascara_universo, n, rng, dados.preco_negociado)


class _EstadoAprovacao:
    def __init__(self, regra: DecisorAprovacao, universo: np.ndarray, n: int, rng, negociado):
        self.r = regra
        self.universo = universo
        self.n = n
        self.rng = rng
        self.negociado = negociado

    def _negocia(self, t, i):
        return self.negociado is None or bool(self.negociado[t, i])

    def rodada(self, t, holdings, mes_compra, preco_t) -> DecisaoRodada:
        aprovada = np.asarray(self.r.aprovada[t], dtype=bool)
        abertas = [int(i) for i in np.flatnonzero(holdings > 0)]
        # sem o mês da 1ª compra (não ocorre: a migração leva o mês), sem proteção de prazo, como no DecisorTese do H
        vender = [(i, "quebrada") for i in abertas
                  if not aprovada[i] and (mes_compra[i] < 0 or t - mes_compra[i] >= self.r.permanencia)]
        vendidas = {i for i, _ in vender}
        saem = {i for i in vendidas if self._negocia(t, i)}
        ficam = [i for i in abertas if i not in saem]
        # reforço: só a aberta que continua aprovada, no universo, com negócio no mês (a candidata do H, V1 da nº245)
        mantidas = [i for i in ficam if aprovada[i] and self.universo[t, i] and self._negocia(t, i) and preco_t[i] > 0]
        # compra nova só com negócio no mês: nunca ao preço carregado (a candidata do H precisa do preço bruto do mês)
        cand = aprovada & self.universo[t] & (preco_t > 0)
        if self.negociado is not None:
            cand = cand & np.asarray(self.negociado[t], dtype=bool)
        pool = np.array([int(i) for i in np.flatnonzero(cand) if int(i) not in ficam and int(i) not in vendidas], dtype=int)
        vagas = max(0, self.n - len(ficam))
        novas = [int(i) for i in self.rng.choice(pool, size=min(vagas, len(pool)), replace=False)] if vagas and len(pool) else []
        return DecisaoRodada(vender=vender, alvo=mantidas + novas, fracao=1.0, margens={})

    def abriu(self, t, i, margem):
        pass

    def fechou(self, i):
        pass

    def migrou(self, origem, destino):
        pass


def decisor_combinado(vc, venda: str = "base", confianca: bool = True) -> DecisorTese:
    """
    O decisor do I (nº230) sobre um `valor_justo.ValorCombinado`: candidata no grupo elegível da variante com P < V_cons,I
    e margem ≤ 90%, pela maior margem; tese realizada com k ≥ 2 e P ≥ V_base,I (ou V_otim,I); tese quebrada com k < 2 ou
    V_base,I < o V_cons,I da 1ª compra, só depois de 12 meses. A ordem, D e L valem só na entrada (o filtro de compra).
    """
    from .valor_justo import TETO_MARGEM

    v = vc.valores
    return DecisorTese(v_cons=v["conservador"], v_base=v["base"], v_venda=v["otimista" if venda == "otimista" else "base"],
                       aplicavel=vc.avaliavel, preco_sinal=vc.preco, teto_margem=TETO_MARGEM,
                       filtro_compra=vc.grupo(confianca),
                       diagnostico_compra={"metodos": vc.k.astype(float), "divergencia": vc.divergencia,
                                           "largura": vc.largura})


def decisor_k(vc, aprovada) -> DecisorTese:
    """
    O decisor do K (nº249) sobre um `valor_justo.ValorCombinado` e a aprovação do QMJ completo do J ([T, K]): candidata
    no grupo com confiança do I e aprovada no QMJ, com P < V_cons,I e margem ≤ 90%, pela maior margem; tese realizada
    com k ≥ 2 e P ≥ V_base,I; tese quebrada com (a) k < 2, (b) V_base,I < o V_cons,I da 1ª compra ou (c) não aprovada
    no QMJ no mês, só depois de 12 meses. A ordem, D e L valem só na entrada (o filtro de compra), como no I.
    """
    from .valor_justo import TETO_MARGEM

    aprovada = np.asarray(aprovada, dtype=bool)
    v = vc.valores
    return DecisorTese(v_cons=v["conservador"], v_base=v["base"], v_venda=v["base"], aplicavel=vc.avaliavel,
                       preco_sinal=vc.preco, teto_margem=TETO_MARGEM, filtro_compra=vc.grupo(True) & aprovada,
                       diagnostico_compra={"metodos": vc.k.astype(float), "divergencia": vc.divergencia,
                                           "largura": vc.largura},
                       quebra_aprovacao=~aprovada)


# ---------------------------------------------------------------------------
# Estudo P (nº272): o proprietário — compra pela entrada do K, nunca vende, alocação 1/n no motor
# ---------------------------------------------------------------------------


@dataclass
class DecisorProprietario:
    """
    O decisor do P (nº272): o alvo da rodada é toda candidata no universo com preço no mês — as abertas que continuam
    candidatas (reforço) e as novas —, sem limite de número de empresas (o `n` do motor não vale) e sem ordem; nunca
    vende (as saídas são só as forçadas do motor). `candidata` e `margem`: [T, K], alinhadas aos `dados` do motor; a
    margem vai para o diagnóstico das compras novas.
    """

    candidata: np.ndarray
    margem: np.ndarray

    def iniciar(self, dados, mascara_universo, n, rng):
        return _EstadoProprietario(self, mascara_universo)


class _EstadoProprietario:
    def __init__(self, regra: DecisorProprietario, universo: np.ndarray):
        self.r = regra
        self.universo = universo

    def rodada(self, t, holdings, mes_compra, preco_t) -> DecisaoRodada:
        cand = np.asarray(self.r.candidata[t], dtype=bool) & self.universo[t] & (preco_t > 0)
        alvo = [int(i) for i in np.flatnonzero(cand)]
        return DecisaoRodada(vender=[], alvo=alvo, fracao=1.0,
                             margens={i: float(self.r.margem[t, i]) for i in alvo if holdings[i] <= 0})

    def abriu(self, t, i, margem):
        pass

    def fechou(self, i):
        pass

    def migrou(self, origem, destino):
        pass


def decisor_proprietario(vc, aprovada, entrada: str = "conservador") -> DecisorProprietario:
    """
    O decisor do P (nº272) sobre um `valor_justo.ValorCombinado` e a aprovação do QMJ completo do J ([T, K]), no grupo
    com confiança do I ∩ aprovadas: `entrada="conservador"` (o P) = a candidata do K, P < V_cons,I e margem ≤ 90%;
    `entrada="base"` (a `P_BASE`, D1) = P ≤ V_base,I com a mesma guarda de margem sobre V_cons,I ≤ 90%. Margem =
    1 − P/V_cons,I.
    """
    from .valor_justo import TETO_MARGEM

    k = decisor_k(vc, aprovada)
    if entrada == "conservador":
        return DecisorProprietario(candidata=k.candidata, margem=k.margem)
    if entrada != "base":
        raise ValueError(f"entrada deve ser 'conservador' ou 'base': {entrada!r}")
    with np.errstate(invalid="ignore"):
        ate_base = vc.preco <= vc.valores["base"]
        candidata = (np.isfinite(k.margem) & (k.margem <= TETO_MARGEM) & ate_base
                     & vc.grupo(True) & np.asarray(aprovada, dtype=bool))
    return DecisorProprietario(candidata=candidata, margem=k.margem)


@dataclass
class AgendaProprietario:
    """A trajetória do P que a `CX_P` e a `QN_P` copiam, por mês: compras novas, reforços e fração investida."""

    novas: np.ndarray
    reforcos: np.ndarray
    fracao: np.ndarray

    @classmethod
    def da_trajetoria(cls, historico: pd.DataFrame) -> "AgendaProprietario":
        return cls(historico["compras_novas_periodo"].to_numpy(dtype=int), historico["reforcos_periodo"].to_numpy(dtype=int),
                   historico["fracao_investida_periodo"].to_numpy(dtype=float))


@dataclass
class DecisorEspelhoProprietario:
    """
    A `CX_P` e a `QN_P` (nº272): em cada rodada, sorteia entre as abertas com negócio no mês tantos reforços quantos o P
    fez e, entre as empresas da máscara do motor (o grupo do K na `CX_P`; as aprovadas no QMJ na `QN_P`) fora da
    carteira, com negócio e preço no mês, tantas novas quantas o P comprou (menos, se não houver); investe a mesma
    fração do caixa nesse alvo (a alocação 1/n é do motor); nunca vende.
    """

    agenda: AgendaProprietario

    def iniciar(self, dados, mascara_universo, n, rng):
        return _EstadoEspelhoProprietario(self.agenda, mascara_universo, rng, dados.preco_negociado)


class _EstadoEspelhoProprietario:
    def __init__(self, agenda: AgendaProprietario, mascara: np.ndarray, rng, negociado):
        self.a = agenda
        self.mascara = mascara
        self.rng = rng
        self.negociado = negociado

    def rodada(self, t, holdings, mes_compra, preco_t) -> DecisaoRodada:
        negocia = np.ones(len(holdings), dtype=bool) if self.negociado is None else np.asarray(self.negociado[t], dtype=bool)
        abertas = np.flatnonzero((holdings > 0) & negocia & (preco_t > 0))
        k = min(int(self.a.reforcos[t]), len(abertas))
        reforco = [int(i) for i in self.rng.choice(abertas, size=k, replace=False)] if k else []
        pool = np.flatnonzero(self.mascara[t] & (preco_t > 0) & negocia & (holdings <= 0))
        k = min(int(self.a.novas[t]), len(pool))
        novas = [int(i) for i in self.rng.choice(pool, size=k, replace=False)] if k else []
        return DecisaoRodada(vender=[], alvo=reforco + novas, fracao=float(self.a.fracao[t]), margens={})

    def abriu(self, t, i, margem):
        pass

    def fechou(self, i):
        pass

    def migrou(self, origem, destino):
        pass
