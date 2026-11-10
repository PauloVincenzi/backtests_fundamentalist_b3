"""
Schema e gravação do `config_usado.json` que acompanha cada resultado salvo em
`results/<estudo>/<frequencia>_<tratamento>/` (ver README.md).

Os 12 cenários de um estudo são 3 dimensões do config (decisões nº149,
nº160 e nº190): `frequencia` (M ou Q) × `tratamento_dividendo` (nenhum, acao,
carteira) × `custo` (bruto, corretagem). A 4ª dimensão é o aporte anual
(nº219): os 6 cenários com corretagem rodam nos 4 aportes de `APORTES`; os 6
brutos rodam só no aporte do config, porque no bruto a quota não depende do
aporte (nº218) e o R$ é reescalado. A identidade do estudo continua sendo a
letra.
"""
from __future__ import annotations

import dataclasses
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

FREQUENCIAS = ("M", "Q")
TRATAMENTOS_DIVIDENDO = ("nenhum", "acao", "carteira")
CUSTOS = ("bruto", "corretagem")  # nº190: sem custo × corretagem histórica de pessoa física (nº189)
DEDUPE_EMPRESA = ("antes", "depois")
DESLISTAGEM = ("sucessao", "perda_total", "sucessao_ultimo_preco")  # decisões nº180 e nº272 (`engine.deslistagem`)
EVENTOS_SOCIETARIOS = ("nenhum", "migrar")  # nº280: "migrar" = a troca documentada de `data/eventos_societarios.csv`
APORTES = (4000.0, 12000.0, 36000.0, 60000.0)  # nº219: R$ por ano, fixados antes de qualquer resultado com eles
APORTE_SEM_SUFIXO = 4000.0  # o aporte dos config.yaml: o cenário dele mantém o nome de sempre (`Q_carteira_corretagem`)
APORTE_PRINCIPAL = 12000.0  # nº219: o cenário principal tem N = 10 e R$ 12.000 por ano


class Cenario(NamedTuple):
    """
    Um cenário: frequência × tratamento do dividendo × custo × aporte anual. `nome` é a pasta em results/ (ex.
    `Q_carteira_corretagem`, `Q_carteira_corretagem_a12000`). `aporte` None = o aporte do config.
    """

    frequencia: str
    tratamento: str
    custo: str = "bruto"
    aporte: float | None = None

    @property
    def nome(self) -> str:
        return nome_cenario(self.frequencia, self.tratamento, self.custo, self.aporte)


def nome_cenario(frequencia: str, tratamento: str, custo: str = "bruto", aporte: float | None = None) -> str:
    """
    `Q_carteira` no bruto (o nome de sempre), `Q_carteira_corretagem` com corretagem (nº190) e, fora do aporte de
    `APORTE_SEM_SUFIXO`, o sufixo do aporte: `Q_carteira_corretagem_a12000` (nº219).
    """
    nome = f"{frequencia}_{tratamento}" + ("" if custo == "bruto" else f"_{custo}")
    if aporte is not None and float(aporte) != APORTE_SEM_SUFIXO:
        nome += f"_a{int(round(float(aporte)))}"
    return nome


def ler_cenario(nome: str) -> Cenario:
    """O inverso de `nome_cenario`."""
    partes = nome.split("_")
    aporte = None
    if len(partes) >= 3 and partes[-1].startswith("a") and partes[-1][1:].isdigit():
        aporte = float(partes[-1][1:])
        partes = partes[:-1]
    if len(partes) not in (2, 3) or partes[0] not in FREQUENCIAS or partes[1] not in TRATAMENTOS_DIVIDENDO:
        raise ValueError(f"nome de cenário inválido: {nome!r}")
    custo = partes[2] if len(partes) == 3 else "bruto"
    if custo not in CUSTOS:
        raise ValueError(f"custo inválido no cenário {nome!r}")
    return Cenario(partes[0], partes[1], custo, aporte)


def como_cenario(c) -> Cenario:
    """Aceita um `Cenario`, uma tupla (frequência, tratamento[, custo]) ou um nome."""
    if isinstance(c, Cenario):
        return c
    if isinstance(c, str):
        return ler_cenario(c)
    return Cenario(*c)


CENARIOS_BRUTOS = [Cenario(f, t) for f in ("Q", "M") for t in TRATAMENTOS_DIVIDENDO]
CENARIOS = CENARIOS_BRUTOS + [Cenario(f, t, "corretagem") for f in ("Q", "M") for t in TRATAMENTOS_DIVIDENDO]
CENARIO_PRINCIPAL = nome_cenario("Q", "carteira", "corretagem", APORTE_PRINCIPAL)  # nº219, com N = 10


def cenarios_da_grade(aportes=APORTES, base: float = APORTE_SEM_SUFIXO) -> list[Cenario]:
    """
    Os 12 cenários no aporte `base` e, em cada outro aporte da grade, os 6 com corretagem (nº219): no bruto a quota não
    depende do aporte, e o R$ é reescalado.
    """
    outros = [float(a) for a in aportes if float(a) != float(base)]
    return CENARIOS + [Cenario(f, t, "corretagem", a) for a in outros for f in ("Q", "M") for t in TRATAMENTOS_DIVIDENDO]


def aporte_do_cenario(c: "Cenario", aporte_config: float) -> float:
    """O aporte anual em que o cenário roda: o dele, ou o do config."""
    return float(aporte_config if c.aporte is None else c.aporte)

@dataclass
class ConfigBacktest:
    estudo: str  # "A", "B", "C", ...
    n: int  # 1 <= n <= 40 -- ativos por rodada (decisão de design nº1)
    aporte_anual: float  # R$ por ano, dividido igualmente pelas rodadas (decisão nº149)
    seed_base: int
    n_sims: int
    periodo_inicio: str  # "AAAA-MM"
    periodo_fim: str  # "AAAA-MM"
    frequencia: str = "Q"
    tratamento_dividendo: str = "carteira"
    unidade: str = "nominal"
    deslistagem: str = "sucessao"  # nº180: "sucessao" (padrão) | "perda_total" (a regra antiga, sensibilidade) | "sucessao_ultimo_preco" (nº272: a (c) ao último preço, o P)
    eventos_societarios: str = "nenhum"  # nº280: "nenhum" (padrão, A–P) | "migrar" (a troca documentada, robustez posterior P_MIG)
    custo: str = "bruto"  # nº190: "bruto" (sem custo) | "corretagem" (corretagem histórica, nº189)
    mecanismo_carteira: str = "nunca_vende"  # "nunca_vende" | "rotativa" (F, G) | "tese" (H–K, P)
    aliquota_ganho_capital: float | None = None  # o rotativo e o de tese (None = 15%, nº48; 0 = sem imposto)
    dedupe_empresa: str = "antes"  # decisão nº161
    histerese_liquidez: float = 1.5  # decisão nº150
    remunerar_caixa_cdi: bool = True  # decisão nº160: todo caixa parado rende CDI
    universo_filtro: str | None = None  # ex.: setor (B) ou bucket (C)
    versao_base_final: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.frequencia not in FREQUENCIAS:
            raise ValueError(f"frequencia deve ser um de {FREQUENCIAS}: {self.frequencia!r}")
        if self.tratamento_dividendo not in TRATAMENTOS_DIVIDENDO:
            raise ValueError(f"tratamento_dividendo deve ser um de {TRATAMENTOS_DIVIDENDO}: {self.tratamento_dividendo!r}")
        if self.custo not in CUSTOS:
            raise ValueError(f"custo deve ser um de {CUSTOS}: {self.custo!r}")
        if self.deslistagem not in DESLISTAGEM:
            raise ValueError(f"deslistagem deve ser uma de {DESLISTAGEM}: {self.deslistagem!r}")
        if self.eventos_societarios not in EVENTOS_SOCIETARIOS:
            raise ValueError(f"eventos_societarios deve ser um de {EVENTOS_SOCIETARIOS}: {self.eventos_societarios!r}")
        if self.dedupe_empresa not in DEDUPE_EMPRESA:
            raise ValueError(f"dedupe_empresa deve ser um de {DEDUPE_EMPRESA}: {self.dedupe_empresa!r}")
        for nome in ("periodo_inicio", "periodo_fim"):
            valor = str(getattr(self, nome))
            if len(valor) != 7 or valor[4] != "-":
                raise ValueError(f"{nome} deve ser 'AAAA-MM': {valor!r}")

    @property
    def rodadas_por_ano(self) -> int:
        return 12 if self.frequencia == "M" else 4

    @property
    def aporte_por_rodada(self) -> float:
        return self.aporte_anual / self.rodadas_por_ano

    @property
    def cenario(self) -> str:
        """Nome da execução: `<frequencia>_<tratamento>[_corretagem]`, ex. `Q_carteira` (pasta em results/)."""
        return nome_cenario(self.frequencia, self.tratamento_dividendo, self.custo, self.aporte_anual)

    def com_cenario(self, frequencia: str, tratamento_dividendo: str, custo: str = "bruto",
                    aporte: float | None = None) -> "ConfigBacktest":
        novo = dataclasses.replace(self, frequencia=frequencia, tratamento_dividendo=tratamento_dividendo, custo=custo)
        return novo if aporte is None else dataclasses.replace(novo, aporte_anual=float(aporte))

    def salvar(self, destino: Path) -> None:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(self)
        payload["cenario"] = self.cenario
        payload["aporte_por_rodada"] = self.aporte_por_rodada
        payload["gerado_em_utc"] = datetime.now(timezone.utc).isoformat()
        with open(destino, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)

    @classmethod
    def carregar_yaml(cls, caminho_yaml: Path, **overrides) -> "ConfigBacktest":
        import yaml

        with open(caminho_yaml, "r", encoding="utf-8") as f:
            dados = yaml.safe_load(f)
        campos_validos = {k: v for k, v in dados.items() if k in cls.__dataclass_fields__}
        # chaves do estudo que não são campos (tipo, setores, metricas, ...) vão para `extra`
        extra = dict(campos_validos.get("extra") or {})
        extra.update({k: v for k, v in dados.items() if k not in cls.__dataclass_fields__ and k != "descricao"})
        campos_validos["extra"] = extra
        campos_validos.update(overrides)
        for nome in ("periodo_inicio", "periodo_fim"):
            if nome in campos_validos:
                campos_validos[nome] = str(campos_validos[nome])
        return cls(**campos_validos)
