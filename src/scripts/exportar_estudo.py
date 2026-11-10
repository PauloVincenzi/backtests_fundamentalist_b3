"""
Exportador genérico dos estudos (decisões nº154, nº168, nº171, nº190 e nº219): roda
a matriz de um estudo (variantes × cenários) com o runner do motor e grava
`results/<pasta do estudo>/<cenário>/` + as tabelas do estudo + os gráficos
padrão; com a interface (padrão), roda também a grade de N e grava
`results/dados/<L>_*.js` e o `interface.html` da raiz.

Uso:
    python src/scripts/exportar_estudo.py --estudo A
    python src/scripts/exportar_estudo.py --estudo E --freq Q --dividendo carteira --custo bruto --sem-interface --saida /tmp/x
    python src/scripts/exportar_estudo.py --estudo F --aporte 12000 --saida /tmp/x   # só os 6 com corretagem em R$ 12.000
    python src/scripts/exportar_estudo.py --estudo A --saida /tmp/x          # grava em /tmp/x/results e /tmp/x/interface.html
    python src/scripts/exportar_estudo.py --estudo I --cenarios Q_carteira Q_carteira_corretagem_a12000 --saida /tmp/x  # fumaça
    python src/scripts/exportar_estudo.py --so-interface        # só refaz o interface.html (sem rodar nada)

Sem `--freq`/`--dividendo`/`--custo`, roda a matriz completa: os 12 cenários no
aporte do config e os 6 com corretagem em cada outro aporte da grade
(`config.APORTES`, nº219; `--sem-grade-aporte` roda só os 12). A grade de N da
interface roda em todos os cenários (`--so-n-padrao-corretagem` limita os com
corretagem ao N padrão, como era na nº194). As variantes vêm de
`cases/<estudo>/config.yaml` (`estudo.variantes_do_estudo`), as mesmas que o
notebook do estudo roda.

`--deslistagem`, `--eventos-societarios` e `--sem-imposto` rodam o config congelado com a opção trocada, como
**robustez posterior** (nº280, nº282, nº298): exigem `--subpasta NOME`, gravam em `results/<estudo>/NOME/` sem
`hipoteses.csv` (nem as leituras do P), sem a interface e sem o cache do notebook, e deixam `robustez_posterior.json`.
`--sem-imposto` zera a alíquota do imposto de ganho de capital (o arrasto do imposto, nº298, achado 9). Ex.:
    python src/scripts/exportar_estudo.py --estudo P --eventos-societarios migrar --subpasta robustez_mig
    python src/scripts/exportar_estudo.py --estudo A --deslistagem sucessao_ultimo_preco --subpasta robustez_c_ultimo_preco         --cenarios Q_carteira_corretagem_a12000 Q_nenhum Q_acao Q_carteira M_nenhum M_acao M_carteira
    python src/scripts/exportar_estudo.py --estudo H --sem-imposto --subpasta robustez_sem_imposto --cenarios Q_carteira_corretagem_a12000

O S (nº288) não tem cenários, N nem aporte: `--estudo S` roda `sinal.rodar` e grava `results/S_poder_do_sinal/`,
`results/dados/S_sinal.js` e o `interface.html`; na fumaça, `--metricas` escolhe os sinais, `--n-sims` as sementes do
placebo e `--n-bootstrap` as réplicas (só com `--saida`); `--pre-registro` grava só a cobertura e o placebo (nº289),
sem nenhum retorno de quintil do sinal. Ex.:
    python src/scripts/exportar_estudo.py --estudo S --pre-registro
    python src/scripts/exportar_estudo.py --estudo S --metricas I_CONS P_L --n-sims 2 --n-bootstrap 50 --saida /tmp/x

`--saida RAIZ` troca a raiz de tudo o que é gravado: `RAIZ/results/<estudo>/`,
`RAIZ/results/dados/` e `RAIZ/interface.html` (o diretório do dado é argumento
de `payload.escrever_dados`, nº194); o `tokens.css` de `src/` só é regravado na
interface da raiz (nº298). O cache do notebook só é gravado pela exportação
padrão da grade completa de cenários (uma exportação parcial não o substitui).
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


def grava_cache_do_notebook(cfg, cenarios, overrides, metricas, saida) -> bool:
    """O cache que o notebook lê (nº249, D4): só a exportação padrão (sem override, sem `--metricas`, sem `--saida`) da
    grade completa de cenários o grava -- uma parcial (`--cenarios`, `--freq`, `--aporte`...) não substitui o da grade
    (nº298, A7-06)."""
    grade_completa = [c.nome for c in cenarios] == [c.nome for c in config.cenarios_da_grade(base=cfg.aporte_anual)]
    return not overrides and not metricas and saida is None and grade_completa


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--estudo", help="letra do estudo (A–K, P ou S)")
    p.add_argument("--freq", choices=config.FREQUENCIAS, help="só esta frequência (padrão: as duas)")
    p.add_argument("--dividendo", choices=config.TRATAMENTOS_DIVIDENDO, help="só este tratamento (padrão: os três)")
    p.add_argument("--custo", choices=config.CUSTOS, help="só este custo (padrão: os dois, nº190)")
    p.add_argument("--so-n-padrao-corretagem", action="store_true",
                   help="só o N padrão nos cenários com corretagem (padrão: a grade de N inteira, nº219)")
    p.add_argument("--aporte", type=float,
                   help="só os cenários deste aporte anual (o do config: os 12; outro: os 6 com corretagem nele, nº219)")
    p.add_argument("--sem-grade-aporte", action="store_true", help="só os 12 cenários do aporte do config (nº219)")
    p.add_argument("--cenarios", nargs="+", help="só estes cenários, pelo nome (ex.: Q_carteira Q_carteira_corretagem_a12000); fumaça")
    p.add_argument("--saida", type=Path, help="raiz alternativa de results/ e do interface.html (padrão: o repositório)")
    p.add_argument("--metricas", nargs="+",
                   help="só estas métricas (E/F/G), métodos (H: LR, GORDON, DCF, EPV, BAZIN, GRAHAM), seleções (I: com_confianca, "
                        "sem_confianca, cada uma com a sua CX) ou estratégias (J: QMJ, FSCORE, RENTABILIDADE, CRESCIMENTO, "
                        "SEGURANCA, PAYOUT); fumaça")
    p.add_argument("--n-sims", type=int, help="simulações por variante aleatória no N padrão (padrão: o config.yaml)")
    p.add_argument("--n-sims-grade", type=int, default=100, help="simulações nos outros N da grade da interface (padrão: 100)")
    p.add_argument("--n-bootstrap", type=int, help="só no S (nº288): réplicas do bootstrap (padrão: o config.yaml); fumaça")
    p.add_argument("--pre-registro", action="store_true",
                   help="só no S (nº289): grava só a cobertura e o placebo do mínimo detectável em "
                        "results/S_poder_do_sinal/pre_registro/, sem nenhum retorno de quintil do sinal")
    p.add_argument("--sem-graficos", action="store_true")
    p.add_argument("--sem-resultados", action="store_true",
                   help="não regrava results/<estudo>/ (o notebook do estudo já grava; útil para só gerar o dado da interface)")
    p.add_argument("--sem-interface", action="store_true", help="não roda a grade de N nem grava results/dados/")
    p.add_argument("--so-interface", action="store_true", help="só regera o interface.html da raiz")
    p.add_argument("--deslistagem", choices=config.DESLISTAGEM,
                   help="robustez posterior (nº282): a regra de fim de série no lugar da do config; exige --subpasta")
    p.add_argument("--eventos-societarios", choices=config.EVENTOS_SOCIETARIOS,
                   help="robustez posterior (nº280): 'migrar' = a troca documentada de data/eventos_societarios.csv; exige --subpasta")
    p.add_argument("--sem-imposto", action="store_true",
                   help="robustez posterior (nº298, achado 9): alíquota 0 no rotativo e no de tese; exige --subpasta")
    p.add_argument("--subpasta", help="grava em results/<estudo>/SUBPASTA/ (as robustezes posteriores)")
    args = p.parse_args(argv)

    raiz = (args.saida or REPO_ROOT).resolve()
    dir_results = raiz / "results"
    dir_dados = dir_results / "dados"
    destino_html = raiz / "interface.html"
    if args.so_interface:
        print(f"gravado {render.renderizar_interface(destino_html)}")
        return
    if not args.estudo:
        p.error("--estudo é obrigatório (ou --so-interface)")

    pasta = pasta_do_estudo(args.estudo)
    overrides = {"n_sims": args.n_sims} if args.n_sims else {}
    posterior = {k: v for k, v in (("deslistagem", args.deslistagem), ("eventos_societarios", args.eventos_societarios),
                                   ("aliquota_ganho_capital", 0.0 if args.sem_imposto else None)) if v is not None}
    if posterior and not args.subpasta:
        p.error("--deslistagem/--eventos-societarios/--sem-imposto são robustez posterior: diga a --subpasta "
                "(o resultado congelado não é regravado)")
    if args.subpasta and not posterior:
        p.error("--subpasta só com --deslistagem, --eventos-societarios ou --sem-imposto")
    overrides.update(posterior)
    cfg = config.ConfigBacktest.carregar_yaml(pasta / "config.yaml", **overrides)
    if posterior:  # nº280, nº282: sem hipótese própria, sem interface, sem cache
        cfg.extra["robustez_posterior"] = args.subpasta
        args.sem_interface = True
    if cfg.extra.get("tipo") == "sinal":  # o S (nº288): teste de sinal, sem cenários, N nem aporte
        return _exportar_sinal(args, cfg, pasta, raiz, dir_results, dir_dados, destino_html, overrides)
    if args.metricas:  # no H (nº224), os métodos de valor justo; no I (nº230), as variantes de seleção
        chave = {"valor_justo": "metodos", "valor_justo_combinado": "selecoes",
                 "qualidade": "estrategias"}.get(cfg.extra.get("tipo"), "metricas")
        cfg.extra[chave] = list(args.metricas)
    descricao = " ".join(str(yaml.safe_load((pasta / "config.yaml").read_text(encoding="utf-8")).get("descricao", "")).split())
    grade = config.CENARIOS if args.sem_grade_aporte else config.cenarios_da_grade(base=cfg.aporte_anual)
    if args.aporte is not None:
        if float(args.aporte) == cfg.aporte_anual:
            grade = config.CENARIOS
        else:
            grade = [config.Cenario(f, t, "corretagem", float(args.aporte)) for f in ("Q", "M") for t in config.TRATAMENTOS_DIVIDENDO]
    cenarios = [c for c in grade
                if (args.freq is None or c.frequencia == args.freq) and (args.dividendo is None or c.tratamento == args.dividendo)
                and (args.custo is None or c.custo == args.custo)]
    if args.cenarios:  # pelo nome, dentro da grade completa (os nomes de `config.nome_cenario`)
        todos = {c.nome: c for c in config.cenarios_da_grade(base=cfg.aporte_anual)}
        faltam = [n for n in args.cenarios if n not in todos]
        if faltam:
            p.error(f"cenários fora da grade: {faltam}")
        cenarios = [todos[n] for n in args.cenarios]
    completa = [c.nome for c in cenarios] == [c.nome for c in config.cenarios_da_grade(base=cfg.aporte_anual)]
    if not completa and args.saida is None and not args.subpasta and not args.sem_resultados:
        # regravaria as tabelas do estudo em results/<estudo>/ só com o recorte (nº298, A7r-03)
        p.error("exportação parcial (--cenarios, --freq, --dividendo, --custo, --aporte, --sem-grade-aporte) só com --saida, "
                "numa robustez posterior (--subpasta) ou com --sem-resultados")
    ns = None if args.sem_interface else estudo.NS_INTERFACE
    ns_corretagem = [cfg.n] if args.so_n_padrao_corretagem else ns
    print(f"Estudo {cfg.estudo} ({pasta.name}): {len(cenarios)} cenário(s), janela {cfg.periodo_inicio}–{cfg.periodo_fim}, "
          f"N {ns or [cfg.n]} (com corretagem: {ns_corretagem or [cfg.n]}); saída em {raiz}")
    t0 = time.time()
    res = estudo.rodar_estudo(cfg, cenarios=cenarios, ns=ns, n_sims_grade=args.n_sims_grade, progresso=True,
                              ns_corretagem=ns_corretagem)
    chave = estudo.chave_cache(cfg, None, cenarios)
    if grava_cache_do_notebook(cfg, cenarios, overrides, args.metricas, args.saida):
        if estudo.gravar_cache_estudo(res, chave, ns=ns, ns_corretagem=ns_corretagem):
            print(f"cache gravado: {estudo.CACHE_RESULTADOS_DIR / (cfg.estudo + '.pkl')} (chave {chave})")
    destino = dir_results / pasta.name / args.subpasta if args.subpasta else dir_results / pasta.name
    gravados = [] if args.sem_resultados else estudo.exportar_resultados(res, destino, chave=chave)
    if not (args.sem_graficos or args.sem_resultados):
        gravados += viz.salvar_graficos_estudo(res, destino / "graficos")
    if not args.sem_interface:
        gravados += payload.escrever_dados(res, dir_dados=dir_dados, pasta=pasta.name, descricao=descricao)
        gravados.append(render.renderizar_interface(destino_html))
    print(f"{len(gravados)} arquivos gravados ({time.time() - t0:.0f}s)")
    for g in gravados:
        if str(g).endswith(".js") or str(g).endswith(".html"):
            print(f"  {Path(g).relative_to(raiz)}  {Path(g).stat().st_size / 1e6:.2f} MB")
    if not args.sem_interface:
        tamanhos = [f.stat().st_size for f in dir_dados.glob("*.js")]
        print(f"{dir_dados}: {sum(tamanhos) / 1e6:.1f} MB no total, maior arquivo {max(tamanhos) / 1e6:.2f} MB")


def _exportar_sinal(args, cfg, pasta, raiz, dir_results, dir_dados, destino_html, overrides) -> None:
    """
    O S (nº288): `sinal.rodar` grava `results/S_poder_do_sinal/` (as tabelas e o `config_usado.json`), o dado da aba
    do S em `results/dados/S_sinal.js` e o `interface.html`. Os cenários, o N, o aporte e as opções de robustez
    posterior não se aplicam; `--metricas` escolhe os sinais, `--n-sims` as sementes do placebo e `--n-bootstrap` as
    réplicas (fumaça).
    """
    from engine import sinal

    if args.subpasta or args.cenarios or args.freq or args.dividendo or args.custo or args.aporte is not None:
        raise SystemExit("o estudo S não tem cenários nem robustez posterior (nº288): sem --subpasta, --cenarios, "
                         "--freq, --dividendo, --custo e --aporte")
    fumaca = bool(args.metricas or args.n_sims or args.n_bootstrap)
    if fumaca and args.saida is None:  # uma fumaça não sobrescreve results/S_poder_do_sinal/ com tabelas parciais
        raise SystemExit("fumaça do S (--metricas, --n-sims ou --n-bootstrap) só com --saida")
    if args.metricas:
        cfg.extra["sinais"] = list(args.metricas)
    if args.n_sims:
        cfg.extra["sementes_placebo"] = int(args.n_sims)
    if args.n_bootstrap:
        cfg.extra["n_bootstrap"] = int(args.n_bootstrap)
    if args.pre_registro:  # nº289: o que se registra antes de abrir qualquer resultado
        destino = dir_results / pasta.name / "pre_registro"
        destino.mkdir(parents=True, exist_ok=True)
        cobertura, minimo = sinal.cobertura_e_minimo_detectavel(cfg, progresso=True)
        cobertura.to_csv(destino / "cobertura.csv", index=False, encoding="utf-8")
        minimo.to_csv(destino / "minimo_detectavel.csv", index=False, encoding="utf-8")
        print(f"pré-registro gravado em {destino}")
        return
    print(f"Estudo S ({pasta.name}): {len(sinal.parametros(cfg)['sinais'])} sinais, janela {cfg.periodo_inicio}–"
          f"{cfg.periodo_fim}; saída em {raiz}")
    t0 = time.time()
    res = sinal.rodar(cfg, progresso=True)
    padrao = not (fumaca or overrides) and args.saida is None
    if padrao:  # o cache que o notebook lê
        arquivo = sinal.gravar_cache(res, sinal.chave(cfg))
        if arquivo:
            print(f"cache gravado: {arquivo}")
    gravados = [] if args.sem_resultados else sinal.exportar(res, dir_results / pasta.name)
    if not args.sem_interface:
        descricao = " ".join(str(yaml.safe_load((pasta / "config.yaml").read_text(encoding="utf-8")).get("descricao", "")).split())
        gravados += payload.escrever_dados_sinal(res, dir_dados=dir_dados, pasta=pasta.name, descricao=descricao)
        gravados.append(render.renderizar_interface(destino_html))
    print(f"{len(gravados)} arquivos gravados ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
