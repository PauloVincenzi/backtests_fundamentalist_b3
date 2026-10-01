"""
Exportador genérico dos estudos (decisões nº154 e nº168): roda a matriz de um
estudo (variantes × cenários) com o runner do motor e grava
`results/<pasta do estudo>/<frequencia>_<tratamento>/` + as tabelas do estudo
+ os gráficos padrão. Substitui os antigos `{A..F}_export_resultados.py` e
`{A..F}_build_interface.py`.

Uso:
    python src/scripts/exportar_estudo.py --estudo A
    python src/scripts/exportar_estudo.py --estudo E --freq Q --dividendo carteira
    python src/scripts/exportar_estudo.py --estudo B --sem-graficos

Sem `--freq`/`--dividendo`, roda a matriz completa (6 cenários). As variantes
vêm de `cases/<estudo>/config.yaml` (`estudo.variantes_do_estudo`), as mesmas
que o notebook do estudo roda.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

from engine import config, estudo, viz  # noqa: E402


def pasta_do_estudo(letra: str) -> Path:
    candidatas = sorted((REPO_ROOT / "cases").glob(f"{letra.upper()}_*/config.yaml"))
    if len(candidatas) != 1:
        raise SystemExit(f"esperava 1 pasta cases/{letra.upper()}_*/ com config.yaml, achei {len(candidatas)}")
    return candidatas[0].parent


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--estudo", required=True, help="letra do estudo (A..F)")
    p.add_argument("--freq", choices=config.FREQUENCIAS, help="só esta frequência (padrão: as duas)")
    p.add_argument("--dividendo", choices=config.TRATAMENTOS_DIVIDENDO, help="só este tratamento (padrão: os três)")
    p.add_argument("--n-sims", type=int, help="simulações por variante aleatória (padrão: o config.yaml)")
    p.add_argument("--sem-graficos", action="store_true")
    args = p.parse_args(argv)

    pasta = pasta_do_estudo(args.estudo)
    overrides = {"n_sims": args.n_sims} if args.n_sims else {}
    cfg = config.ConfigBacktest.carregar_yaml(pasta / "config.yaml", **overrides)
    cenarios = [(f, t) for f, t in config.CENARIOS
                if (args.freq is None or f == args.freq) and (args.dividendo is None or t == args.dividendo)]
    print(f"Estudo {cfg.estudo} ({pasta.name}): {len(cenarios)} cenário(s), janela {cfg.periodo_inicio}–{cfg.periodo_fim}")
    t0 = time.time()
    res = estudo.rodar_estudo(cfg, cenarios=cenarios, progresso=True)
    destino = REPO_ROOT / "results" / pasta.name
    gravados = estudo.exportar_resultados(res, destino)
    if not args.sem_graficos:
        gravados += viz.salvar_graficos_estudo(res, destino / "graficos")
    print(f"{len(gravados)} arquivos em {destino.relative_to(REPO_ROOT)} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
