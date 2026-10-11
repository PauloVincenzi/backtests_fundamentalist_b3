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
    (matriz do método) e `preco_sinal` (o preço bruto do mês, com que o valor é comparado — nº159).
    """

    v_cons: np.ndarray
    v_base: np.ndarray
    v_venda: np.ndarray
    aplicavel: np.ndarray
    preco_sinal: np.ndarray
    teto_margem: float = 0.90
    permanencia_quebrada: int = PERMANENCIA_QUEBRADA_MESES

    def __post_init__(self):
        with np.errstate(invalid="ignore", divide="ignore"):
            margem = 1.0 - self.preco_sinal / self.v_cons
        self.margem = np.where(self.aplicavel & (self.preco_sinal > 0), margem, np.nan)
        self.candidata = np.isfinite(self.margem) & (self.margem > 0) & (self.margem <= self.teto_margem)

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
        saem = {i for i, _ in vender if self._negocia(t, i)}
        ficam = [i for i in abertas if i not in saem]
        cand = r.candidata[t] & self.universo[t] & (preco_t > 0)
        mantidas = [i for i in ficam if cand[i]]
        vendidas = {i for i, _ in vender}
        novas = [int(i) for i in np.flatnonzero(cand) if int(i) not in ficam and int(i) not in vendidas]
        # maior margem primeiro; empate pela ordem do ticker (ordenação estável)
        novas = sorted(novas, key=lambda i: -r.margem[t, i])[: max(0, self.n - len(ficam))]
        return DecisaoRodada(vender=vender, alvo=mantidas + novas, fracao=1.0,
                             margens={i: float(r.margem[t, i]) for i in novas})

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
        return DecisaoRodada(vender=[(int(i), "espelho") for i in vendidas], alvo=ficam + novas,
                             fracao=float(self.a.fracao[t]), margens={})

    def abriu(self, t, i, margem):
        pass

    def fechou(self, i):
        pass

    def migrou(self, origem, destino):
        pass
