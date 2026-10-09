"""
Corretagem histórica de pessoa física em ações na B3 (decisões nº189 e nº190).

A regra vale pelo mês da rodada ("AAAA-MM"), em R$ nominais, com ISS de 5%
somado à corretagem (o teto da LC 116/2003):

| Rodadas | Corretagem por ordem |
|---|---|
| até 1999-12 | tabela da Bovespa sobre o valor da ordem (teto obrigatório até a Resolução CMN nº 2.690/2000) |
| 2000-01 a 2009-12 | R$ 20,00 (home broker dos bancos e corretoras grandes) |
| 2010-01 a 2018-08 | R$ 10,00 (mediana das tabelas levantadas) |
| 2018-09 em diante | zero (Clear, 26/09/2018) |

As fontes de cada número estão na nº189. Emolumentos e taxa de liquidação da
B3, spread, impacto de mercado e custódia não são modelados.

Cada compra e cada venda de um ticker numa rodada é 1 ordem (nº190). Na
compra, a parte do caixa que cabe ao ticker paga a corretagem e o resto vira
ação: `alocar` resolve V + corretagem(V) = parte, de forma exata em cada faixa.
Parte que não cobre a corretagem não vira ordem (o dinheiro espera em caixa).
Na venda, a corretagem incide sobre o valor vendido, limitada a ele.

A parte fixa faz o resultado deixar de ser proporcional ao aporte (nº26,
nº166): o cenário `corretagem` só vale no aporte em que foi calculado — por
isso ele roda nos 4 aportes da grade (nº219).

No cenário `corretagem`, as réguas CDI e Ibovespa também pagam o custo que a
pessoa física pagava para ter cada uma (nº219, `CDI_INVESTIVEL` e
`IBOVESPA_INVESTIVEL`): taxa de administração do fundo DI ou do fundo indexado,
custódia do Tesouro Direto, taxa do ETF e a corretagem da ordem de compra do
ETF.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ISS = 0.05
INF = float("inf")

# (limite superior da faixa em R$, percentual sobre o valor, parte fixa em R$), sem o ISS
TABELA_BOVESPA = (
    (135.07, 0.0, 2.70),
    (498.62, 0.02, 0.0),
    (1514.69, 0.015, 2.49),
    (3029.38, 0.01, 10.06),
    (INF, 0.005, 25.21),
)


def taxa_fixa(valor: float) -> tuple:
    return ((INF, 0.0, float(valor)),)


@dataclass(frozen=True)
class Regime:
    ate: str  # último mês ("AAAA-MM", inclusive) em que a regra vale
    faixas: tuple  # ((limite superior, percentual, fixo), ...) em ordem crescente


REGIMES_HISTORICOS = (
    Regime("1999-12", TABELA_BOVESPA),
    Regime("2009-12", taxa_fixa(20.0)),
    Regime("2018-08", taxa_fixa(10.0)),
    Regime("9999-12", taxa_fixa(0.0)),
)


@dataclass(frozen=True)
class Corretagem:
    """A corretagem de uma ordem pelo mês da rodada. Sem estado: a mesma instância serve a todas as simulações."""

    regimes: tuple = REGIMES_HISTORICOS
    iss: float = ISS

    def faixas(self, periodo: str) -> tuple:
        for r in self.regimes:
            if periodo <= r.ate:
                return r.faixas
        return self.regimes[-1].faixas

    def custo(self, valor, periodo: str):
        """Corretagem (com ISS) de ordens de valor `valor` (escalar ou array); 0 para valor <= 0."""
        v = np.asarray(valor, dtype=float)
        faixas = self.faixas(periodo)
        limites = np.array([f[0] for f in faixas])
        k = np.minimum(np.searchsorted(limites, v, side="left"), len(faixas) - 1)
        pct = np.array([f[1] for f in faixas])[k]
        fixo = np.array([f[2] for f in faixas])[k]
        c = np.where(v > 0, (1.0 + self.iss) * (fixo + pct * v), 0.0)
        return float(c) if c.ndim == 0 else c

    def custo_venda(self, valor, periodo: str):
        """Corretagem de venda: a da ordem, nunca maior que o valor vendido."""
        v = np.asarray(valor, dtype=float)
        c = np.minimum(np.asarray(self.custo(v, periodo)), np.maximum(v, 0.0))
        return float(c) if c.ndim == 0 else c

    def alocar(self, parte: float, periodo: str) -> tuple[float, float]:
        """
        (valor da ordem, corretagem) com valor + corretagem(valor) = `parte`.
        (0, 0) quando a parte não cobre a corretagem mínima: a ordem não é enviada.
        """
        parte = float(parte)
        if parte <= 0:
            return 0.0, 0.0
        g = 1.0 + self.iss
        inferior = 0.0
        for limite, pct, fixo in self.faixas(periodo):
            # na faixa (inferior, limite]: V + g (fixo + pct V) = parte
            valor = (parte - g * fixo) / (1.0 + g * pct)
            if valor <= limite or limite == INF:
                if valor <= inferior:
                    return 0.0, 0.0  # só na 1ª faixa: a parte não paga nem a parte fixa
                return valor, parte - valor
            inferior = limite
        return 0.0, 0.0


CORRETAGEM_HISTORICA = Corretagem()


def corretagem_do_custo(custo: str) -> Corretagem | None:
    """O que os motores recebem no parâmetro `corretagem` para cada valor de `ConfigBacktest.custo`."""
    if custo == "bruto":
        return None
    if custo == "corretagem":
        return CORRETAGEM_HISTORICA
    raise ValueError(f"custo desconhecido: {custo!r}")


# ---------------------------------------------------------------------------
# nº219: o custo de investir nas réguas (CDI e Ibovespa investíveis)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CustoAlternativa:
    """
    O custo de carregar uma alternativa de investimento da pessoa física, pelo mês ("AAAA-MM"):
    - `carregamento`: ((último mês, taxa ao ano), ...) em ordem -- taxa de administração ou de custódia sobre o saldo;
    - `isencao`: ((desde, R$), ...) -- saldo isento do carregamento a partir do mês (Tesouro Selic, 2020-08);
    - `ordem_desde`: a partir deste mês, cada aporte é uma ordem de compra na bolsa e paga a corretagem (ETF).
    """

    nome: str
    carregamento: tuple
    isencao: tuple = ()
    ordem_desde: str | None = None

    def taxa_anual(self, periodo: str) -> float:
        for ate, taxa in self.carregamento:
            if periodo <= ate:
                return float(taxa)
        return float(self.carregamento[-1][1])

    def saldo_isento(self, periodo: str) -> float:
        isento = 0.0
        for desde, valor in self.isencao:
            if periodo >= desde:
                isento = float(valor)
        return isento

    def paga_ordem(self, periodo: str) -> bool:
        return self.ordem_desde is not None and periodo >= self.ordem_desde


# Fontes e datas na nº219. Até 2001: fundo DI de varejo (Anbid, 3,01% em 2001); 2002 em diante: Tesouro Selic (custódia
# da CBLC/B3: 0,5% no início, 0,4% no fim de 2008, 0,3% depois, 0,25% de 2019, 0,20% de 2022; Selic isento até R$ 10 mil
# desde 2020-08; agente de custódia: zero).
CDI_INVESTIVEL = CustoAlternativa(
    "CDI investível",
    carregamento=(("2001-12", 0.030), ("2008-11", 0.005), ("2008-12", 0.004), ("2018-12", 0.003), ("2021-12", 0.0025),
                  ("9999-12", 0.0020)),
    isencao=(("2020-08", 10000.0),),
)
# Até 2008-11: fundo de ações indexado ao Ibovespa de banco grande (1,5% a.a., PUC-Rio/Anbid 2002-2006); de 2008-12: BOVA11
# (0,54% a.a. até 2019-06, 0,30% até 2021-08, 0,10% depois), comprado por ordem na bolsa com a corretagem da nº189.
IBOVESPA_INVESTIVEL = CustoAlternativa(
    "Ibovespa investível",
    carregamento=(("2008-11", 0.015), ("2019-06", 0.0054), ("2021-08", 0.0030), ("9999-12", 0.0010)),
    ordem_desde="2008-12",
)
