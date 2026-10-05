"""
Auditoria sob demanda: reimplementação às cegas das 8 métricas de valuation.
Origem: auditor A1 da validação metodológica (DECISOES.md nº176, nº178).

O QUE PROVA: que `valuation.calcular_todas_as_metricas` (via
`estudo.Contexto.metricas()`) calcula o que a especificação em prosa diz
(nº42, nº44, nº46, nº47, nº159, nº167, nº176). As oito métricas são
recalculadas aqui direto das extrações brutas — `base_final`, proventos
estruturados, cotações mensais e demonstrativos —, SEM importar nenhuma
fórmula do motor. Do motor vêm só: o conjunto de linhas (o universo do mês,
com a classe ESCOLHIDA de cada empresa) e a tabela de ações por unit
(`engine.units`, um dado). Compara valor a valor, por (MES, TICKER):

  especificação reimplementada (toda métrica na forma de ranking, um
  rendimento em que maior é melhor -- nº179)
  - VM = preço bruto × QTD_ACOES_VIGENTE ÷ k (k = ações por unit; sem k → NaN);
    VM <= 0 → NaN
  - P/L → E/P = lucro 12m dos controladores ÷ VM, negativo incluído; consolidado
    só onde o dos controladores falta; E/P < 1 (P/L > 1)
  - EV = VM + dívida líquida (IFIN TtNetDebt), EV <= 0 → NaN; EV/EBITDA →
    EBITDA/EV com EBITDA (IFIN), senão EBIT + D&A, senão EBIT -- cada um só onde
    o anterior falta, negativo incluído
  - P/VPA → VPA/P = PL dos controladores ÷ VM (PL > 0); PL total só onde ele
    falta; VPA/P < 10
  - DY 12m = proventos em dinheiro (DIVIDENDO, JCP, AMORTIZACAO, RESTITUICAO,
    RENDIMENTO) com data-com em t-11..t, × EX/BRUTO do mês do evento (× k nas
    units), ÷ preço EX_DIVIDENDO de t; DY < 1
  - EV/Receita → Receita/EV (receita <= 0 incluída); FCF Yield = FCF 12m ÷ VM (< 5)
  - PEG → 100 g × E/P, g = lucro ÷ lucro do balanço de 1 ano antes (buscado
    pela data, e só se já público na decisão) − 1, 0 < g <= 5, E/P > 0
  - Lucro Residual = lucro − Ke × PL, Ke = mediana mensal do E/P > 0 nas classes
    escolhidas

Resultado esperado (nº178): 100% das linhas comparáveis a menos de 1% em P/L,
EV/EBITDA, P/VPA, EV/Receita, FCF Yield, PEG e Lucro Residual; DY ~98%, porque
o motor confere o valor do texto contra o fator de ajuste e troca o que
diverge (portão da nº168) — a reimplementação usa só o texto, de propósito,
para que o efeito do portão fique visível. Falha (código 1) se uma métrica
cair abaixo do limite (`LIMITES`) ou se o motor e a reimplementação
discordarem sobre QUAIS linhas têm valor em mais de 0,1% das linhas.

O QUE NÃO PROVA: que a especificação seja a melhor escolha (o gate de EV, a
cascata EV/EBIT etc. são decisões de metodologia; ver DECISOES.md nº176, nº179).

COMO RODAR (precisa de data/; ~3 min):
    python src/scripts/auditoria_metricas_cegas.py
    python src/scripts/auditoria_metricas_cegas.py --exemplos 10   # mais casos divergentes por métrica
Rodar depois de qualquer mudança em valuation, units, no DY/proventos
(portfolio.construir_mercado) ou na base final.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from engine import config, estudo, units  # noqa: E402

DATA = REPO_ROOT / "data"
DINHEIRO = ["DIVIDENDO", "JCP", "AMORTIZACAO", "RESTITUICAO", "RENDIMENTO"]
PISO_PL, PISO_PVPA, TETO_DY, TETO_FCF, TETO_G = 1.0, 0.1, 1.0, 5.0, 5.0
METRICAS = ["P_L", "EV_EBITDA", "P_VPA", "DIVIDEND_YIELD", "EV_RECEITA", "FCF_YIELD", "PEG", "LUCRO_RESIDUAL"]
# % mínimo das linhas comparáveis com diferença relativa < 1%
LIMITES = {m: 99.9 for m in METRICAS} | {"DIVIDEND_YIELD": 97.0}
COLUNAS_BASE = [
    "TICKER_ECONOMATICA", "MES", "DATA_DECISAO", "COT__PRECO_FECHAMENTO_BRUTO", "QTD__QTD_ACOES_VIGENTE",
    "DEM__DATA_BALANCO", "DEM__Net Income__12m", "DEM__Consol Net Inc__12m", "DEM__Revenues__12m", "DEM__EBIT__12m",
    "DEM__DepAmortDepl__12m", "IFIN__EBITDA__12m", "IFIN__TtNetDebt", "DEM__Stock Eq Par", "DEM__Stock Eq Total",
    "IFIN__FCF__12m",
]


def dividend_yield(linhas: pd.DataFrame) -> pd.Series:
    c = pd.read_parquet(DATA / "cotacoes_economatica" / "cotacoes_mensais.parquet",
                        columns=["TICKER", "DATA", "PRECO_FECHAMENTO_BRUTO", "PRECO_FECHAMENTO_EX_DIVIDENDO"])
    c["TICKER"] = c["TICKER"].astype(str)
    c["MES"] = c["DATA"].dt.strftime("%Y-%m")
    c = c[c["TICKER"].isin(set(linhas["TICKER"]))]
    c["R"] = c["PRECO_FECHAMENTO_EX_DIVIDENDO"] / c["PRECO_FECHAMENTO_BRUTO"]
    c.loc[~np.isfinite(c["R"]) | (c["R"] <= 0), "R"] = np.nan
    R = c.pivot(index="MES", columns="TICKER", values="R").sort_index().ffill().bfill()
    EX = c.pivot(index="MES", columns="TICKER", values="PRECO_FECHAMENTO_EX_DIVIDENDO").reindex(index=R.index, columns=R.columns)
    p = pd.read_parquet(DATA / "proventos_economatica" / "proventos_estruturados.parquet",
                        columns=["TICKER", "DATA_EX_1", "TIPO_EVENTO", "VALOR_RS_POR_ACAO"])
    p["TICKER"] = p["TICKER"].astype(str)
    p = p[p["TIPO_EVENTO"].isin(DINHEIRO) & (p["VALOR_RS_POR_ACAO"] > 0) & p["TICKER"].isin(R.columns)]
    p["MES"] = p["DATA_EX_1"].dt.strftime("%Y-%m")  # DATA_EX_1 é a data-com (último dia com direito)
    p = p[p["MES"].isin(R.index)]
    soma = p.groupby(["MES", "TICKER"])["VALOR_RS_POR_ACAO"].sum().unstack().reindex(index=R.index, columns=R.columns).fillna(0.0)
    soma = soma * pd.Series(units.acoes_por_ticker(soma.columns), index=soma.columns)  # texto por ação; unit = k ações
    dy = (soma * R).rolling(12, min_periods=1).sum() / EX.where(EX > 0)
    dy = dy.stack(future_stack=True).rename("DY")
    dy.index.names = ["MES", "TICKER"]
    return dy


def lucro_ano_anterior(d: pd.DataFrame) -> pd.Series:
    dem = pd.read_parquet(DATA / "demonstrativos_financeiros_economatica" / "demonstrativos_largo.parquet",
                          columns=["TICKER", "DATA_BALANCO", "DATA_DISPONIVEL", "Net Income__12m"])
    dem["TICKER"] = dem["TICKER"].astype(str)
    dem["DB_ANT"] = pd.to_datetime(dem["DATA_BALANCO"]) + pd.offsets.MonthEnd(0)
    dem = dem.rename(columns={"Net Income__12m": "NI_ANT", "DATA_DISPONIVEL": "DISP_ANT"}).drop(columns="DATA_BALANCO")
    x = d[["TICKER", "DEM__DATA_BALANCO", "DATA_DECISAO"]].copy()
    x["DB_ANT"] = pd.to_datetime(x["DEM__DATA_BALANCO"]) - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)
    x = x.reset_index().merge(dem, on=["TICKER", "DB_ANT"], how="left").set_index("index")
    publico = pd.to_datetime(x["DISP_ANT"]) < pd.to_datetime(x["DATA_DECISAO"])
    return x["NI_ANT"].where(publico).reindex(d.index)


def reimplementar(linhas: pd.DataFrame) -> pd.DataFrame:
    b = pd.read_parquet(DATA / "base_final" / "base_final.parquet", columns=COLUNAS_BASE)
    b = b.rename(columns={"TICKER_ECONOMATICA": "TICKER"})
    b["TICKER"] = b["TICKER"].astype(str)
    d = linhas.merge(b, on=["MES", "TICKER"], how="left", validate="1:1")
    d = d.merge(dividend_yield(linhas).reset_index(), on=["MES", "TICKER"], how="left")
    d["NI_ANT"] = lucro_ano_anterior(d)

    k = units.acoes_por_ticker(d["TICKER"])
    vm = d["COT__PRECO_FECHAMENTO_BRUTO"] * d["QTD__QTD_ACOES_VIGENTE"] / k
    vm = vm.where(vm > 0)
    ev = vm + d["IFIN__TtNetDebt"]
    ev = ev.where(ev > 0)
    ni_c, ni_t = d["DEM__Net Income__12m"], d["DEM__Consol Net Inc__12m"]
    ni = ni_c.where(ni_c.notna(), ni_t)
    e_p = ni / vm
    out = pd.DataFrame({"MES": d["MES"], "TICKER": d["TICKER"]})
    out["P_L"] = e_p.where(e_p < 1 / PISO_PL)

    ebitda, ebit = d["IFIN__EBITDA__12m"], d["DEM__EBIT__12m"]
    num = ebitda.where(ebitda.notna(), ebit + d["DEM__DepAmortDepl__12m"])
    num = num.where(num.notna(), ebit)
    out["EV_EBITDA"] = num / ev

    pl_par, pl_tot = d["DEM__Stock Eq Par"], d["DEM__Stock Eq Total"]
    patrimonio = pl_par.where(pl_par.notna(), pl_tot)
    vpa_p = (patrimonio / vm).where(patrimonio > 0)
    out["P_VPA"] = vpa_p.where(vpa_p < 1 / PISO_PVPA)

    out["DIVIDEND_YIELD"] = d["DY"].where(d["DY"] < TETO_DY)
    out["EV_RECEITA"] = d["DEM__Revenues__12m"] / ev
    fcf = d["IFIN__FCF__12m"] / vm
    out["FCF_YIELD"] = fcf.where(fcf < TETO_FCF)

    g = (ni_c / d["NI_ANT"] - 1).where(d["NI_ANT"] > 0)
    g = g.where((g > 0) & (g <= TETO_G))
    out["PEG"] = (100 * g * out["P_L"]).where(out["P_L"] > 0)

    ey = out["P_L"].where(d["ESCOLHIDO"].astype(bool) & (out["P_L"] > 0))
    ke = d["MES"].map(ey.groupby(d["MES"]).median())
    out["LUCRO_RESIDUAL"] = ni_c - ke * pl_par
    return out.set_index(["MES", "TICKER"])


def comparar(motor: pd.Series, minha: pd.Series) -> tuple[dict, pd.DataFrame]:
    amb = motor.notna() & minha.notna()
    mo, mi = motor[amb], minha[amb]
    dif = (mo - mi).abs()
    rel = (dif / mi.abs().replace(0, np.nan)).where(dif > 0, 0.0).fillna(np.inf)
    res = {"comparaveis": int(amb.sum()), "pct_<1%": round(100 * float((rel < 0.01).mean()), 2),
           "pct_<5%": round(100 * float((rel < 0.05).mean()), 2),
           "so_motor": int((motor.notna() & minha.isna()).sum()), "so_reimpl": int((motor.isna() & minha.notna()).sum())}
    piores = pd.DataFrame({"motor": mo, "reimpl": mi, "dif_rel": rel}).sort_values("dif_rel", ascending=False)
    return res, piores


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exemplos", type=int, default=3)
    args = ap.parse_args(argv)
    cfg = config.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / "E_ranking_valuation" / "config.yaml")
    ctx = estudo.preparar_contexto(cfg)
    motor = ctx.metricas()
    p = ctx.universo.painel
    linhas = p[(p["MES"] >= ctx.inicio_metricas) & (p["MES"] <= cfg.periodo_fim)][["MES", "TICKER", "ESCOLHIDO"]]
    minhas = reimplementar(linhas.reset_index(drop=True))
    motor = motor.reindex(minhas.index)
    print(f"linhas comparadas: {len(minhas):,} (universo {linhas['MES'].min()}..{linhas['MES'].max()})")
    pd.set_option("display.width", 200)
    tabela, falhou = [], []
    for m in METRICAS:
        res, piores = comparar(motor[f"valor_{m}"], minhas[m])
        presenca = (res["so_motor"] + res["so_reimpl"]) / max(res["comparaveis"], 1)
        ok = res["pct_<1%"] >= LIMITES[m] and presenca <= 0.001
        tabela.append({"metrica": m, **res, "limite_<1%": LIMITES[m], "ok": ok})
        if not ok:
            falhou.append(m)
        if args.exemplos and (piores["dif_rel"] > 0.01).any():
            print(f"\n{m}: piores casos")
            print(piores.head(args.exemplos).to_string())
    print("\n" + pd.DataFrame(tabela).to_string(index=False))
    print("\nRESULTADO:", "OK — o motor calcula o que a especificação diz" if not falhou else f"FALHOU em: {', '.join(falhou)}")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
