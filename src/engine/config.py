"""
Schema e gravação do `config_usado.json` que acompanha cada resultado salvo em
`results/<estudo>/<frequencia>_<tratamento>/` (ver README.md).

Os 6 cenários de um estudo são 2 dimensões do config (decisões nº149 e
nº160): `frequencia` (M ou Q) × `tratamento_dividendo` (nenhum, acao,
carteira). A identidade do estudo continua sendo a letra.
"""
from __future__ import annotations

import dataclasses
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

FREQUENCIAS = ("M", "Q")
TRATAMENTOS_DIVIDENDO = ("nenhum", "acao", "carteira")
DEDUPE_EMPRESA = ("antes", "depois")
DESLISTAGEM = ("sucessao", "perda_total")  # decisão nº180 (`engine.deslistagem`)
CENARIOS = [(f, t) for f in ("Q", "M") for t in TRATAMENTOS_DIVIDENDO]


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
    deslistagem: str = "sucessao"  # nº180: "sucessao" (padrão) | "perda_total" (a regra antiga, sensibilidade)
    custo_transacao: bool = False
    mecanismo_carteira: str = "nunca_vende"  # "nunca_vende" | "rotativa" (F)
    aliquota_ganho_capital: float | None = None  # só com mecanismo_carteira="rotativa"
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
        if self.deslistagem not in DESLISTAGEM:
            raise ValueError(f"deslistagem deve ser uma de {DESLISTAGEM}: {self.deslistagem!r}")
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
        """Nome da execução: `<frequencia>_<tratamento>`, ex. `Q_carteira` (pasta em results/)."""
        return f"{self.frequencia}_{self.tratamento_dividendo}"

    def com_cenario(self, frequencia: str, tratamento_dividendo: str) -> "ConfigBacktest":
        return dataclasses.replace(self, frequencia=frequencia, tratamento_dividendo=tratamento_dividendo)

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
