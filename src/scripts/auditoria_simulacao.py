"""
Auditoria sob demanda: o motor de simulação contra casos calculados à mão.
Origem: auditor A3 da validação metodológica (DECISOES.md nº176, nº178).

O QUE PROVA:
  (a) Carteira de 1 ação: com a máscara do universo contendo só um ticker,
      `portfolio.simular_carteira` reproduz um fundo de 1 ação calculado aqui
      num laço independente (unidades + caixa no CDI; quota pelo retorno antes
      do aporte; aporte compra no fechamento), nos 6 cenários (Q/M × nenhum,
      acao, carteira) e com duas máscaras: "vida" (todo mês da vida do ticker)
      e "negociado" (só meses com negócio, como o universo real). Os tickers
      cobrem fim de série (perda total e venda ao último preço da mesma empresa
      com outra classe, nº180 -- o tipo da saída é lido de
      `Contexto.mercado.saidas`, como os preços), units, meses sem negócio,
      preço zero e as transições
      corrigidas pela guarda de ajuste inconsistente (nº172), em que a posição
      segue o preço bruto — conferida aqui com o fator calculado à mão.
  (b) Carteira toda em caixa: com o universo vazio, os dois motores
      (`simular_carteira` e `simular_carteira_rotativa`) rendem exatamente o
      CDI lido direto do CSV do BCB, e o valor em R$ é o de aportes que rendem
      a partir do mês seguinte (nº176, item 6).
  (c) Benchmarks publicados: `quota_cdi` e `valor_cdi` de
      results/{A,F}/*_carteira/equity_curve.parquet batem com esse mesmo CDI.

O QUE NÃO PROVA: que os PREÇOS e PROVENTOS de entrada estejam certos — o
fundo à mão usa as séries de `estudo.Contexto.mercado` (para isso, ver
`auditoria_metricas_cegas.py` e os testes de `src/tests/`). Também não cobre
seleção com N > 1 nem o imposto do motor rotativo.

COMO RODAR (precisa de data/ e de results/; ~3 min):
    python src/scripts/auditoria_simulacao.py
Saída: tabela por ticker × cenário × máscara; código 1 se alguma diferença
relativa passar de 1e-9. Rodar depois de qualquer mudança em
portfolio.simular_carteira*, construir_dados_vetorizados, metrics ou
benchmarks.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from engine import config, estudo, metrics, portfolio  # noqa: E402

TOLERANCIA = 1e-9
TICKERS = ["BBDC4", "ITSA4", "PETR4", "LEVE3", "CGRA3", "PATI3", "VIVT4", "MTIG4", "LAME4", "GSHP3", "RPAD3", "TAEE11"]
APORTE = {"Q": 1000.0, "M": 4000.0 / 12}


def cdi_do_bcb(periodos: list[str]) -> pd.Series:
    """CDI mensal direto do CSV do BCB (série 4389, % a.a. base 252), sem passar por data_io/benchmarks."""
    raw = pd.read_csv(REPO_ROOT / "data" / "external" / "percen_cdi_diario_1986-2026.csv", sep=";", encoding="latin-1", dtype=str)
    raw = raw[~raw.iloc[:, 0].str.contains("Fonte", na=False)].dropna()
    datas = pd.to_datetime(raw.iloc[:, 0], format="%d/%m/%Y")
    taxa = raw.iloc[:, 1].str.replace(".", "", regex=False).str.replace(",", ".", regex=False).astype(float).to_numpy()
    fator = pd.Series(np.power(1 + taxa / 100, 1 / 252), index=datas.dt.strftime("%Y-%m").to_numpy())
    return (fator.groupby(level=0).prod() - 1).reindex(periodos)


def calendario(periodos: list[str], freq: str) -> np.ndarray:
    return np.ones(len(periodos), bool) if freq == "M" else np.array([int(p[5:]) % 3 == 0 for p in periodos])


def _carregado(col: np.ndarray, vivo: np.ndarray) -> np.ndarray:
    s = pd.Series(np.where(np.isfinite(col) & (col > 0), col, np.nan)).ffill().to_numpy()
    return np.where(vivo, np.nan_to_num(s, nan=0.0), 0.0)


def fundo_a_mao(mk, t0: int, k: int, freq: str, trat: str, mascara: str, cdi: np.ndarray, corrigidas: set[int],
                tipo_saida: str = "") -> np.ndarray:
    """Fundo de 1 ação: unidades u, caixa c no CDI; quota pelo retorno antes do aporte."""
    br, ex, aj, prov = mk.bruto[:, k], mk.ex_dividendo[:, k], mk.ajustado[:, k], mk.provento_ex[:, k]
    idx = np.arange(len(br))
    vivo = (idx >= int(mk.primeiro_mes[k])) & (idx <= int(mk.ultimo_mes[k]))
    razao = pd.Series(np.where((br > 0) & (ex > 0), ex / br, np.nan)).ffill().to_numpy()  # EX/BRUTO, carregada
    d_ex = np.where(vivo, np.nan_to_num(prov * razao, nan=0.0), 0.0)  # provento por unidade da série EX_DIVIDENDO
    serie = aj if trat == "acao" else ex
    preco = _carregado(serie, vivo)[t0:]
    negociado = (np.isfinite(serie) & (serie > 0))[t0:]
    BR, D, d_ex, vivo = _carregado(br, vivo)[t0:], prov[t0:], d_ex[t0:], vivo[t0:]
    rod = calendario(mk.meses[t0:], freq)
    u = c = v_ant = 0.0
    quota = [1.0]
    for i in range(len(preco)):
        venda = 0.0
        if not vivo[i]:
            if u > 0 and tipo_saida == "b":
                venda = u * preco[i - 1]  # mesma empresa, outra classe: vende ao último preço (nº180)
            u = 0.0  # deslistagem de verdade: perda total (decisão de design nº2)
        if i in corrigidas and u > 0:
            # guarda de ajuste inconsistente (nº172): a posição segue o bruto (+ provento no `acao`)
            alvo = (BR[i] + (D[i] if trat == "acao" else 0.0)) / BR[i - 1]
            u *= alvo / (preco[i] / preco[i - 1])
        c *= 1 + cdi[i]
        c += venda
        div = u * d_ex[i] if trat != "acao" else 0.0
        v_antes = u * preco[i] + c + (div if trat == "carteira" else 0.0)
        if i > 0:
            quota.append(quota[-1] * (v_antes / v_ant if v_ant > 0 else 1.0))
        caixa = (APORTE[freq] if rod[i] else 0.0) + c + (div if trat == "carteira" else 0.0)
        if rod[i] and preco[i] > 0 and (vivo[i] if mascara == "vida" else negociado[i]):
            u += caixa / preco[i]
            c = 0.0
        else:
            c = caixa
        v_ant = u * preco[i] + c
    return np.array(quota)


def teste_um_ticker(ctx, cdi: np.ndarray) -> pd.DataFrame:
    mk = ctx.mercado
    t0 = mk.meses.index(ctx.periodos[0])
    tipos = dict(zip(mk.saidas["TICKER"], mk.saidas["TIPO"])) if ctx.cfg.deslistagem == "sucessao" else {}
    linhas = []
    for trat in ("nenhum", "acao", "carteira"):
        d = ctx.dados(trat)
        for t in TICKERS:
            k_mk, k = mk.tickers.index(t), d.tickers.index(t)
            corrigidas = set(np.flatnonzero(d.fator_continuidade[:, k] != 1.0).tolist())
            for freq in ("Q", "M"):
                rod = portfolio.calendario_rodadas(d.periodos, freq)
                ini = int(np.argmax(rod))
                for mascara in ("vida", "negociado"):
                    mask = np.zeros_like(d.presente)
                    mask[:, k] = d.presente[:, k] if mascara == "vida" else (d.presente[:, k] & d.preco_negociado[:, k])
                    res = portfolio.simular_carteira(d, mask, lambda idx, n, rng, p: np.asarray(idx[:n], int), 1, APORTE[freq], 0,
                                                     reinvestir_dividendos=(trat == "carteira"), remunerar_caixa_cdi=cdi, rebalancear=rod)
                    qm = metrics.indice_quota(res.historico).to_numpy()[ini:]
                    qe = fundo_a_mao(mk, t0, k_mk, freq, trat, mascara, cdi, corrigidas, tipos.get(t, ""))[ini:]
                    qm, qe = qm / qm[0], qe / qe[0]
                    dif = float(np.nanmax(np.abs(qm - qe) / np.maximum(np.abs(qe), 1e-12)))
                    linhas.append({"ticker": t, "saida": tipos.get(t, "-"), "cenario": f"{freq}_{trat}", "mascara": mascara,
                                   "transicoes_guarda": len(corrigidas),
                                   "quota_fim_mao": qe[-1], "quota_fim_motor": qm[-1], "dif_rel_max": dif})
    return pd.DataFrame(linhas)


def teste_caixa(ctx, cdi_bcb: pd.Series) -> list[dict]:
    d = ctx.dados("nenhum")
    vazio = np.zeros_like(d.presente)
    linhas = []
    for motor in (portfolio.simular_carteira, portfolio.simular_carteira_rotativa):
        for freq in ("Q", "M"):
            rod = portfolio.calendario_rodadas(d.periodos, freq)
            ini = int(np.argmax(rod))
            h = motor(d, vazio, lambda i, n, r, p: i[:n], 10, APORTE[freq], 0, remunerar_caixa_cdi=ctx.cdi().to_numpy(),
                      rebalancear=rod).historico
            q = metrics.indice_quota(h).to_numpy()[ini:]
            esp = np.concatenate([[1.0], np.cumprod(1 + cdi_bcb.to_numpy()[ini + 1:])])
            v = 0.0
            for i in range(len(d.periodos)):
                v = v * (1 + cdi_bcb.iloc[i]) + (APORTE[freq] if rod[i] else 0.0)  # aporte rende do mês seguinte
            linhas.append({"caso": f"{motor.__name__} {freq} (universo vazio)",
                           "dif_rel_quota": float(np.max(np.abs(q / q[0] / esp - 1))),
                           "dif_rel_valor": abs(float(h["valor_carteira"].iloc[-1]) / v - 1)})
    for estudo_ in ("A_aleatorio_universo", "F_rotacao_valuation"):
        for cen in ("Q_carteira", "M_carteira"):
            ec = pd.read_parquet(REPO_ROOT / "results" / estudo_ / cen / "equity_curve.parquet")
            ec.index = ec.index.astype(str)
            aporte = ec["aporte"].to_numpy()
            ini = int(np.argmax(aporte > 0))
            c = cdi_bcb.reindex(ec.index).to_numpy()
            qc = ec["quota_cdi"].to_numpy()[ini:]
            esp = np.concatenate([[1.0], np.cumprod(1 + c[ini + 1:])])
            v = 0.0
            for i in range(len(ec)):
                v = v * (1 + c[i]) + aporte[i]
            linhas.append({"caso": f"publicado {estudo_} {cen}", "dif_rel_quota": float(np.max(np.abs(qc / qc[0] / esp - 1))),
                           "dif_rel_valor": abs(float(ec["valor_cdi"].iloc[-1]) / v - 1)})
    return linhas


def main() -> int:
    cfg = config.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / "A_aleatorio_universo" / "config.yaml")
    ctx = estudo.preparar_contexto(cfg)
    cdi_bcb = cdi_do_bcb(ctx.periodos)
    dif_cdi = float((cdi_bcb - ctx.cdi()).abs().max())
    print(f"CDI mensal do CSV do BCB × benchmarks.retorno_cdi: max |dif| = {dif_cdi:.2e}")
    pd.set_option("display.width", 200)
    pd.set_option("display.max_rows", 500)
    a = teste_um_ticker(ctx, ctx.cdi().to_numpy())
    print("\n(a) carteira de 1 ação × fundo calculado à mão")
    print(a.to_string(index=False, float_format=lambda x: f"{x:.6g}"))
    b = pd.DataFrame(teste_caixa(ctx, cdi_bcb))
    print("\n(b, c) carteira toda em caixa e benchmarks publicados × CDI do BCB")
    print(b.to_string(index=False, float_format=lambda x: f"{x:.2e}"))
    falhas = int((a["dif_rel_max"] > TOLERANCIA).sum()) + int((b[["dif_rel_quota", "dif_rel_valor"]] > TOLERANCIA).any(axis=1).sum())
    falhas += int(dif_cdi > TOLERANCIA)
    print(f"\n(a) {int((a['dif_rel_max'] <= TOLERANCIA).sum())} de {len(a)} casos a menos de {TOLERANCIA:g}; maior diferença {a['dif_rel_max'].max():.2e}")
    print("RESULTADO:", "OK — o motor reproduz os casos calculados à mão" if not falhas else f"FALHOU em {falhas} caso(s)")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
