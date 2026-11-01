"""
Sensibilidade do P à data de início (nº281; descritiva, POSTERIOR aos resultados do P; nenhuma inferência nova).

Para cada ano de início (janeiro de 2001 a 2015, fim em 2025-12), o config congelado do P com `periodo_inicio` trocado,
só no cenário principal: o P, a `P_BASE`, as réguas com a agenda de cada um (`CX_`, `QN_`), o `K_REF` e o `A_ref` —
as aleatórias com `--n-sims` simulações (100) —, o CDI e o Ibovespa. Antes de simular, confere que as candidatas do P e
da `P_BASE` e o grupo do K são as mesmas da janela de 2001 em todos os meses comuns (o sinal não depende do início) e
para se não forem.

Grava em `results/sensibilidade_inicio_p/`: `por_inicio.csv` (CAGR — p5, mediana, p95 nas aleatórias — e o excesso
de CAGR sobre o CDI investível, por ano e série), `excesso_sobre_cx.csv` (P − `CX_P` e `P_BASE` − `CX_P_BASE`,
simulação a simulação: p5, mediana, p95 e a fração das simulações da régua abaixo da estratégia), `maior_peso.csv`
(o peso da maior posição no patrimônio: mediana nos meses com posição, máximo e 2025-12), `entre_inicios.csv`
(mínimo, mediana e máximo de cada medida entre os anos e o número de anos com excesso > 0) e `conferencia_sinal.csv`.

Uso: python src/scripts/sensibilidade_inicio_p.py [--anos 2001 2015] [--n-sims 100] [--saida results/sensibilidade_inicio_p]
     python src/scripts/sensibilidade_inicio_p.py --conferir   # só confere a estrutura das tabelas gravadas (sem números)
"""
from __future__ import annotations

import argparse
import dataclasses
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from engine import config, estudo  # noqa: E402

CONFIG_P = REPO_ROOT / "cases" / "P_proprietario" / "config.yaml"
SERIES = ("P", "P_BASE", "CX_P", "QN_P", "CX_P_BASE", "QN_P_BASE", "K_REF", "A_ref")
REGUA_CX = {"P": "CX_P", "P_BASE": "CX_P_BASE"}


def _alinhar(ref: estudo.Contexto, ctx: estudo.Contexto, m: np.ndarray) -> np.ndarray:
    """[meses de ctx, tickers de ref]: a matriz de `ctx` nos tickers da janela de referência (0 onde não há)."""
    pos = {t: k for k, t in enumerate(ctx.tickers)}
    saida = np.zeros((m.shape[0], len(ref.tickers)), dtype=m.dtype)
    for j, t in enumerate(ref.tickers):
        if t in pos:
            saida[:, j] = m[:, pos[t]]
    extras = set(ctx.tickers) - set(ref.tickers)
    if extras and m[:, [pos[t] for t in extras]].any():
        raise RuntimeError(f"sinal em tickers fora da janela de referência: {sorted(extras)[:5]}")
    return saida


def conferir_sinal(ref: estudo.Contexto, ctx: estudo.Contexto) -> dict:
    """As candidatas do P e da `P_BASE` e o grupo do K de `ctx` iguais às da janela de referência nos meses comuns."""
    off = ref.periodos.index(ctx.periodos[0])
    linha = {"inicio": ctx.periodos[0]}
    for nome, f in (("candidatas P", lambda c: estudo.candidatas_p(c, "conservador")),
                    ("candidatas P_BASE", lambda c: estudo.candidatas_p(c, "base")), ("grupo do K", estudo.grupo_k)):
        a = np.asarray(f(ref), dtype=bool)[off:]
        b = _alinhar(ref, ctx, np.asarray(f(ctx), dtype=bool))
        linha[f"{nome}: diferenças"] = int((a != b).sum())
        linha[f"{nome}: total"] = int(a.sum())
    if any(v for k, v in linha.items() if k.endswith("diferenças")):
        raise RuntimeError(f"o sinal muda com o início {ctx.periodos[0]}: {linha}")
    return linha


def maior_peso(res: estudo.ResultadoEstudo, chave: str, cenario: str) -> dict:
    r = res.r(chave, cenario)
    dados = res.contexto.dados(config.como_cenario(cenario).tratamento)
    pos = {t: k for k, t in enumerate(dados.tickers)}
    h = r.ilustrativa.historico
    pesos = {}
    for t, p in enumerate(res.periodos):
        hold = r.ilustrativa.holdings_por_periodo.get(p, {})
        if hold and h.loc[p, "valor_carteira"] > 0:
            pesos[p] = max(u * dados.preco[t, pos[tk]] for tk, u in hold.items()) / h.loc[p, "valor_carteira"]
    s = pd.Series(pesos, dtype=float)
    return {"meses com posição": len(s), "maior peso (mediana)": s.median(), "maior peso (máximo)": s.max(),
            f"maior peso em {res.periodos[-1]}": s.get(res.periodos[-1], np.nan)}


def medir_inicio(cfg: config.ConfigBacktest, ref: estudo.Contexto, ano: int) -> tuple[list, list, list, dict]:
    cfg_a = dataclasses.replace(cfg, periodo_inicio=f"{ano}-01")
    if ref.periodos[0] == cfg_a.periodo_inicio:  # a própria janela de referência
        ctx, conferencia = ref, {"inicio": ref.periodos[0]}
    else:
        ctx = estudo.preparar_contexto(cfg_a)
        conferencia = conferir_sinal(ref, ctx)
    c = config.CENARIO_PRINCIPAL
    res = estudo.rodar_estudo(cfg_a, cenarios=[c], contexto=ctx, guardar_holdings=True)
    inicio = res.inicio_efetivo[c]
    bench = {nome: estudo._cagr_quota(res.recorte(c, res.benchmarks[c][f"quota_{col}"]))
             for nome, col in (("CDI", "cdi"), ("Ibovespa", "ibovespa"))}
    por_inicio, excesso_cx, pesos = [], [], []
    cagr = {k: res.r(k, c).cagr_sims for k in SERIES}
    for k in SERIES:
        x = cagr[k]
        por_inicio.append({"ano de início": ano, "1º mês de rodada": inicio, "série": k, "simulações": len(x),
                           "CAGR p5": np.nanpercentile(x, 5), "CAGR mediana": np.nanmedian(x),
                           "CAGR p95": np.nanpercentile(x, 95), "excesso sobre o CDI (mediana)": np.nanmedian(x) - bench["CDI"]})
    for nome, v in bench.items():
        por_inicio.append({"ano de início": ano, "1º mês de rodada": inicio, "série": nome, "simulações": 1,
                           "CAGR p5": v, "CAGR mediana": v, "CAGR p95": v, "excesso sobre o CDI (mediana)": v - bench["CDI"]})
    for k, cx in REGUA_CX.items():
        dif = float(cagr[k][0]) - cagr[cx]
        excesso_cx.append({"ano de início": ano, "estratégia": k, "régua": cx, "simulações": len(dif),
                           "excesso p5": np.nanpercentile(dif, 5), "excesso mediana": np.nanmedian(dif),
                           "excesso p95": np.nanpercentile(dif, 95),
                           "fração da régua abaixo": float(np.mean(cagr[cx] < cagr[k][0]))})
        pesos.append({"ano de início": ano, "estratégia": k, **maior_peso(res, k, c)})
    return por_inicio, excesso_cx, pesos, conferencia


def entre_inicios(por_inicio: pd.DataFrame, excesso_cx: pd.DataFrame, pesos: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for s, g in por_inicio.groupby("série", sort=False):
        for col in ("CAGR mediana", "excesso sobre o CDI (mediana)"):
            linhas.append({"série": s, "medida": col, "mínimo": g[col].min(), "mediana": g[col].median(),
                           "máximo": g[col].max(), "anos com valor > 0": int((g[col] > 0).sum()), "anos": len(g)})
    for s, g in excesso_cx.groupby("estratégia", sort=False):
        linhas.append({"série": s, "medida": "excesso sobre a CX (mediana)", "mínimo": g["excesso mediana"].min(),
                       "mediana": g["excesso mediana"].median(), "máximo": g["excesso mediana"].max(),
                       "anos com valor > 0": int((g["excesso mediana"] > 0).sum()), "anos": len(g)})
    for s, g in pesos.groupby("estratégia", sort=False):
        for col in [c for c in g.columns if c.startswith("maior peso")]:
            linhas.append({"série": s, "medida": col, "mínimo": g[col].min(), "mediana": g[col].median(),
                           "máximo": g[col].max(), "anos com valor > 0": int((g[col] > 0).sum()), "anos": len(g)})
    return pd.DataFrame(linhas)


def conferir(saida: Path, anos: list[int], n_sims: int) -> list[str]:
    """A estrutura das tabelas gravadas: todos os anos, todas as séries, as simulações pedidas e o sinal sem diferença."""
    erros = []
    arquivos = ("por_inicio", "excesso_sobre_cx", "maior_peso", "entre_inicios", "conferencia_sinal")
    faltam = [a for a in arquivos if not (saida / f"{a}.csv").exists()]
    if faltam:
        return [f"falta {saida / (a + '.csv')}" for a in faltam]
    esperados = set(range(anos[0], anos[1] + 1))
    t = pd.read_csv(saida / "por_inicio.csv")
    for s in SERIES + ("CDI", "Ibovespa"):
        x = t[t["série"] == s]
        if set(x["ano de início"]) != esperados:
            erros.append(f"por_inicio.csv: {s} sem os anos {sorted(esperados - set(x['ano de início']))}")
        if s in SERIES and not s.startswith(("P", "K_")) and not (x["simulações"] == n_sims).all():
            erros.append(f"por_inicio.csv: {s} sem {n_sims} simulações em todos os anos")
    for nome in ("excesso_sobre_cx", "maior_peso"):
        x = pd.read_csv(saida / f"{nome}.csv")
        if len(x) != 2 * len(esperados):
            erros.append(f"{nome}.csv com {len(x)} linhas (esperava {2 * len(esperados)})")
    c = pd.read_csv(saida / "conferencia_sinal.csv")
    dif = c[[k for k in c.columns if k.endswith("diferenças")]].fillna(0)
    if len(c) != len(esperados) or dif.to_numpy().any():
        erros.append("conferencia_sinal.csv: falta ano ou há diferença de sinal")
    return erros


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--anos", nargs=2, type=int, default=[2001, 2015], metavar=("PRIMEIRO", "ULTIMO"))
    p.add_argument("--n-sims", type=int, default=100)
    p.add_argument("--saida", type=Path, default=REPO_ROOT / "results" / "sensibilidade_inicio_p")
    p.add_argument("--conferir", action="store_true", help="só confere as tabelas gravadas em --saida")
    args = p.parse_args(argv)
    if args.conferir:
        erros = conferir(args.saida, args.anos, args.n_sims)
        print("sensibilidade à data de início: " + ("tabelas completas e consistentes" if not erros else f"{len(erros)} problema(s)"))
        for e in erros:
            print("  -", e)
        return 1 if erros else 0
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_P, n_sims=args.n_sims)
    ref = estudo.preparar_contexto(dataclasses.replace(cfg, periodo_inicio="2001-01"))
    tabelas = {"por_inicio": [], "excesso_sobre_cx": [], "maior_peso": [], "conferencia_sinal": []}
    for ano in range(args.anos[0], args.anos[1] + 1):
        t0 = time.time()
        a, b, c, d = medir_inicio(cfg, ref, ano)
        tabelas["por_inicio"] += a
        tabelas["excesso_sobre_cx"] += b
        tabelas["maior_peso"] += c
        tabelas["conferencia_sinal"].append(d)
        print(f"  início {ano}: {time.time() - t0:.0f} s", flush=True)
    args.saida.mkdir(parents=True, exist_ok=True)
    df = {k: pd.DataFrame(v) for k, v in tabelas.items()}
    for k, t in df.items():
        t.to_csv(args.saida / f"{k}.csv", index=False)
    entre_inicios(df["por_inicio"], df["excesso_sobre_cx"], df["maior_peso"]).to_csv(args.saida / "entre_inicios.csv",
                                                                                      index=False)
    print(f"gravado em {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
