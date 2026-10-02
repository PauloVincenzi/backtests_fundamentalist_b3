"""
Exportador genérico dos estudos (decisões nº154, nº168 e nº171): roda a matriz
de um estudo (variantes × cenários) com o runner do motor e grava
`results/<pasta do estudo>/<frequencia>_<tratamento>/` + as tabelas do estudo
+ os gráficos padrão; com a interface (padrão), roda também a grade de N e
grava `results/dados/<L>_*.js` e o `interface.html` da raiz. Substitui os
antigos `{A..F}_export_resultados.py` e `{A..F}_build_interface.py`.

Uso:
    python src/scripts/exportar_estudo.py --estudo A
    python src/scripts/exportar_estudo.py --estudo E --freq Q --dividendo carteira --sem-interface
    python src/scripts/exportar_estudo.py --so-interface        # só refaz o interface.html (sem rodar nada)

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

import yaml  # noqa: E402

from engine import config, estudo, viz  # noqa: E402
from engine.interface import payload, render  # noqa: E402


def pasta_do_estudo(letra: str) -> Path:
    candidatas = sorted((REPO_ROOT / "cases").glob(f"{letra.upper()}_*/config.yaml"))
    if len(candidatas) != 1:
        raise SystemExit(f"esperava 1 pasta cases/{letra.upper()}_*/ com config.yaml, achei {len(candidatas)}")
    return candidatas[0].parent


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--estudo", help="letra do estudo (A..F)")
    p.add_argument("--freq", choices=config.FREQUENCIAS, help="só esta frequência (padrão: as duas)")
    p.add_argument("--dividendo", choices=config.TRATAMENTOS_DIVIDENDO, help="só este tratamento (padrão: os três)")
    p.add_argument("--n-sims", type=int, help="simulações por variante aleatória no N padrão (padrão: o config.yaml)")
    p.add_argument("--n-sims-grade", type=int, default=100, help="simulações nos outros N da grade da interface (padrão: 100)")
    p.add_argument("--sem-graficos", action="store_true")
    p.add_argument("--sem-resultados", action="store_true",
                   help="não regrava results/<estudo>/ (o notebook do estudo já grava; útil para só gerar o dado da interface)")
    p.add_argument("--sem-interface", action="store_true", help="não roda a grade de N nem grava results/dados/")
    p.add_argument("--so-interface", action="store_true", help="só regera o interface.html da raiz")
    args = p.parse_args(argv)

    if args.so_interface:
        print(f"gravado {render.renderizar_interface().relative_to(REPO_ROOT)}")
        return
    if not args.estudo:
        p.error("--estudo é obrigatório (ou --so-interface)")

    pasta = pasta_do_estudo(args.estudo)
    overrides = {"n_sims": args.n_sims} if args.n_sims else {}
    cfg = config.ConfigBacktest.carregar_yaml(pasta / "config.yaml", **overrides)
    descricao = " ".join(str(yaml.safe_load((pasta / "config.yaml").read_text(encoding="utf-8")).get("descricao", "")).split())
    cenarios = [(f, t) for f, t in config.CENARIOS
                if (args.freq is None or f == args.freq) and (args.dividendo is None or t == args.dividendo)]
    ns = None if args.sem_interface else estudo.NS_INTERFACE
    print(f"Estudo {cfg.estudo} ({pasta.name}): {len(cenarios)} cenário(s), janela {cfg.periodo_inicio}–{cfg.periodo_fim}, "
          f"N {ns or [cfg.n]}")
    t0 = time.time()
    res = estudo.rodar_estudo(cfg, cenarios=cenarios, ns=ns, n_sims_grade=args.n_sims_grade, progresso=True)
    destino = REPO_ROOT / "results" / pasta.name
    gravados = [] if args.sem_resultados else estudo.exportar_resultados(res, destino)
    if not (args.sem_graficos or args.sem_resultados):
        gravados += viz.salvar_graficos_estudo(res, destino / "graficos")
    if not args.sem_interface:
        gravados += payload.escrever_dados(res, pasta=pasta.name, descricao=descricao)
        gravados.append(render.renderizar_interface())
    print(f"{len(gravados)} arquivos gravados ({time.time() - t0:.0f}s)")
    for g in gravados:
        if str(g).endswith(".js") or str(g).endswith(".html"):
            print(f"  {Path(g).relative_to(REPO_ROOT)}  {Path(g).stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
