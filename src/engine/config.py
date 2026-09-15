"""
Schema e utilitário de gravação do config_usado.json que acompanha cada
resultado salvo em results/<estudo>/<versao>/ (ver README.md).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class ConfigBacktest:
    estudo: str  # "A", "B", "C", ...
    n: int  # 1 <= n <= 40
    m: float  # aporte trimestral, em R$
    seed_base: int
    n_sims: int
    periodo_inicio: str
    periodo_fim: str
    reinvestir_dividendos: bool = True
    deslistagem: str = "perda_total"
    custo_transacao: bool = False
    mecanismo_carteira: str = "nunca_vende"  # "nunca_vende" (A-E) | "rotativa" (F, decisão nº49)
    aliquota_ganho_capital: float | None = None  # só relevante quando mecanismo_carteira="rotativa"
    universo_filtro: str | None = None  # ex.: nome do setor (B) ou bucket (C)
    extra: dict = field(default_factory=dict)

    def salvar(self, destino: Path) -> None:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(self)
        payload["gerado_em_utc"] = datetime.now(timezone.utc).isoformat()
        with open(destino, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    @classmethod
    def carregar_yaml(cls, caminho_yaml: Path, **overrides) -> "ConfigBacktest":
        import yaml

        with open(caminho_yaml, "r", encoding="utf-8") as f:
            dados = yaml.safe_load(f)
        campos_validos = {k: v for k, v in dados.items() if k in cls.__dataclass_fields__}
        campos_validos.update(overrides)
        return cls(**campos_validos)
