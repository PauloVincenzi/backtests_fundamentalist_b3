"""
Auditoria sob demanda: o motor de simulação contra casos calculados à mão.
Origem: auditor A3 da validação metodológica (DECISOES.md nº176, nº178);
estendida para o imposto na quota, o JCP líquido e a corretagem (nº187–nº190, nº193).

O QUE PROVA:
  (a) Carteira de 1 ação: com a máscara do universo contendo só um ticker,
      `portfolio.simular_carteira` reproduz um fundo de 1 ação calculado aqui
      num laço independente (unidades + caixa no CDI; quota pelo retorno antes
      do aporte; aporte compra no fechamento), nos 12 cenários (Q/M × nenhum,
      acao, carteira × bruto, corretagem) e com duas máscaras: "vida" (todo mês
      da vida do ticker) e "negociado" (só meses com negócio, como o universo
      real). Os tickers cobrem fim de série (perda total e venda ao último preço
      da mesma empresa com outra classe, nº180 -- o tipo da saída é lido de
      `Mercado.saidas`, como os preços), units, meses sem negócio, preço zero e
      as transições corrigidas pela guarda de ajuste inconsistente (nº172), em
      que a posição segue o preço bruto — conferida aqui com o fator calculado à
      mão. No `acao`, a correção do JCP líquido (nº188) é refeita à mão a partir
      dos eventos brutos de Proventos (c = 1 − alíquota × (1 − fator)); no
      cenário `corretagem`, a corretagem de cada ordem é a da regra da nº189,
      reimplementada aqui, com a ordem achada por bisseção (não pela inversão
      fechada do motor), e sai do valor antes do aporte.
  (b) Carteira toda em caixa: com o universo vazio, os dois motores
      (`simular_carteira` e `simular_carteira_rotativa`) rendem exatamente o
      CDI lido direto do CSV do BCB, e o valor em R$ é o de aportes que rendem
      a partir do mês seguinte (nº176, item 6).
  (c) Benchmarks publicados: `quota_cdi` e `valor_cdi` de
      results/{A,F}/*_carteira/equity_curve.parquet batem com esse mesmo CDI.
  (d) Rotação à mão (nº187): duas ações (PETR4 e ITSA4) alternadas a cada
      rodada trimestral pelo motor rotativo, com imposto de 15% sobre o ganho e
      compensação de prejuízo, contra um laço independente em que o imposto (e,
      no cenário `corretagem`, a corretagem) é custo do mês na quota, medido
      contra o capital do instante da rodada, V(t) + custo (nº227; o mesmo no
      fundo de 1 ação).
  (e) JCP líquido (nº188): nos meses em que o provento do motor é o texto da
      Economatica (sem a troca pelo fator da nº168), a diferença entre o
      provento bruto e o creditado é exatamente a alíquota × o JCP dos eventos
      brutos de Proventos.
  Regras da nº298 refeitas aqui: a data-ex é o 1º pregão da B3 depois da data-com (os dias com o Ibovespa, lidos de
  novo); no cenário `corretagem`, o caixa paga o carregamento do CDI investível (a mesma taxa da régua, escrita aqui
  de novo); a perda total recebe o resgate e o provento depois do último preço que a base registra (APER3, STBP3).

O QUE NÃO PROVA: que os PREÇOS e PROVENTOS de entrada estejam certos — o
fundo à mão usa as séries de `portfolio.carregar_mercado` (para isso, ver
`auditoria_metricas_cegas.py` e os testes de `src/tests/`). Também não cobre
seleção com N > 1.

COMO RODAR (precisa de data/ e de results/; ~6 min):
    python src/scripts/auditoria_simulacao.py
Saída: tabelas por caso; código 1 se alguma diferença relativa passar de 1e-9.
Rodar depois de qualquer mudança em portfolio.simular_carteira*,
construir_dados_vetorizados, custos, metrics ou benchmarks.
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

from engine import benchmarks, custos, data_io, deslistagem, metrics, portfolio, units  # noqa: E402

TOLERANCIA = 1e-9
INICIO = "1997-01"
TICKERS = ["BBDC4", "ITSA4", "PETR4", "LEVE3", "CGRA3", "PATI3", "VIVT4", "MTIG4", "LAME4", "GSHP3", "RPAD3", "TAEE11",
           "APER3", "STBP3"]  # os dois últimos: o resgate de fator 1 no fim da série (nº298, achado 3)
ROTACAO = ("PETR4", "ITSA4")
APORTE = {"Q": 1000.0, "M": 4000.0 / 12}


def cdi_do_indice(periodos: list[str]) -> pd.Series:
    """CDI mensal direto do índice `CDI Acumulado` da Economatica (nº216): último valor do mês sobre o do mês
    anterior, sem passar por data_io/benchmarks."""
    longo = pd.read_parquet(REPO_ROOT / "data" / "series_macro_economatica" / "series_macro_longo.parquet",
                            columns=["serie", "data", "valor"])
    cdi = longo[longo["serie"] == "cdi_indice"].sort_values("data")
    fim_mes = cdi.groupby(pd.to_datetime(cdi["data"]).dt.strftime("%Y-%m"))["valor"].last()
    return (fim_mes / fim_mes.shift(1) - 1).reindex(periodos)


def calendario(periodos: list[str], freq: str) -> np.ndarray:
    return np.ones(len(periodos), bool) if freq == "M" else np.array([int(p[5:]) % 3 == 0 for p in periodos])


def _carregado(col: np.ndarray, vivo: np.ndarray) -> np.ndarray:
    s = pd.Series(np.where(np.isfinite(col) & (col > 0), col, np.nan)).ffill().to_numpy()
    return np.where(vivo, np.nan_to_num(s, nan=0.0), 0.0)


# ---------------------------------------------------------------------------
# Corretagem e JCP refeitos à mão (nº188, nº189)
# ---------------------------------------------------------------------------


def corretagem_a_mao(valor: float, mes: str) -> float:
    """A regra da nº189 escrita de novo: tabela Bovespa até 1999-12, R$ 20 até 2009-12, R$ 10 até 2018-08, zero depois; + ISS 5%."""
    if valor <= 0:
        return 0.0
    if mes <= "1999-12":
        if valor <= 135.07:
            c = 2.70
        elif valor <= 498.62:
            c = 0.02 * valor
        elif valor <= 1514.69:
            c = 0.015 * valor + 2.49
        elif valor <= 3029.38:
            c = 0.01 * valor + 10.06
        else:
            c = 0.005 * valor + 25.21
    elif mes <= "2009-12":
        c = 20.0
    elif mes <= "2018-08":
        c = 10.0
    else:
        c = 0.0
    return 1.05 * c


def alocar_a_mao(parte: float, mes: str) -> tuple[float, float]:
    """Valor da ordem V com V + corretagem(V) = parte, por bisseção; (0, 0) se a parte não cobre a corretagem mínima."""
    if parte <= corretagem_a_mao(1e-12, mes):
        return 0.0, 0.0
    lo, hi = 0.0, parte
    for _ in range(200):
        meio = (lo + hi) / 2
        if meio + corretagem_a_mao(meio, mes) > parte:
            hi = meio
        else:
            lo = meio
    return lo, parte - lo


_PREGOES: list = []


def _mes_ex(datas_com: pd.Series) -> pd.Series:
    """O mês do 1º pregão da B3 depois da data-com (nº298): os dias com o Ibovespa, lidos aqui do arquivo das séries."""
    if not _PREGOES:
        longo = pd.read_parquet(REPO_ROOT / "data" / "series_macro_economatica" / "series_macro_longo.parquet",
                                columns=["serie", "data", "valor"])
        ib = longo[(longo["serie"] == "ibovespa") & longo["valor"].notna()]
        _PREGOES.append(np.array(sorted(pd.to_datetime(ib["data"]).dt.normalize().unique()), dtype="datetime64[ns]"))
    dias = _PREGOES[0]
    d = pd.to_datetime(datas_com).dt.normalize().to_numpy(dtype="datetime64[ns]")
    pos = np.searchsorted(dias, d, side="right")
    dentro = (pos < len(dias)) & (d >= dias[0])
    seguinte = (pd.to_datetime(datas_com) + pd.offsets.BDay(1)).to_numpy(dtype="datetime64[ns]")
    return pd.Series(np.where(dentro, dias[np.clip(pos, 0, len(dias) - 1)], seguinte), index=datas_com.index).dt.strftime("%Y-%m")


def jcp_a_mao(mk, meses: list[str]) -> tuple[dict, pd.DataFrame]:
    """
    Dos eventos brutos de Proventos: (1) por ticker, o c do mês da data-ex na série AJUSTADO, c = Π (1 − alíquota ×
    (1 − fator)), com 1 − fator ≈ valor ÷ bruto do mês anterior quando o fator falta; (2) por (ticker, mês), o JCP e o
    total em dinheiro do texto (×k nas units), para a conferência da retenção.
    """
    p = data_io.load_proventos()
    p = p[p["TICKER"].isin(mk.tickers)].copy()
    p["MES"] = _mes_ex(p["DATA_EX_1"])
    p["ALIQ"] = np.where(pd.to_datetime(p["DATA_EX_1"]) <= pd.Timestamp("2025-12-31"), 0.15, 0.175)
    k = units.acoes_por_ticker(p["TICKER"])
    p["VALOR"] = p["VALOR_RS_POR_ACAO"].to_numpy(dtype=float) * np.where(np.isfinite(k), k, 1.0)
    dinheiro = p[p["TIPO_EVENTO"].isin(["DIVIDENDO", "JCP", "AMORTIZACAO", "RESTITUICAO", "RENDIMENTO"]) & p["VALOR_RS_POR_ACAO"].notna()]
    c = {t: np.ones(len(meses)) for t in mk.tickers}
    pos = {m: i for i, m in enumerate(meses)}
    for r in dinheiro[dinheiro["TIPO_EVENTO"] == "JCP"].itertuples():
        if r.MES not in pos:
            continue
        i, kk = pos[r.MES], mk.tickers.index(r.TICKER)
        f = r.FATOR_AJUSTE
        if np.isfinite(f) and 0 < f <= 1:
            rend = 1 - f
        else:
            i_ant = mk.meses.index(r.MES) - 1
            p_ant = mk.bruto[i_ant, kk] if i_ant >= 0 else np.nan
            rend = r.VALOR / p_ant if np.isfinite(p_ant) and p_ant > 0 else 0.0
        c[r.TICKER][i] *= 1 - r.ALIQ * rend
    tabela = dinheiro.assign(JCP=np.where(dinheiro["TIPO_EVENTO"] == "JCP", dinheiro["VALOR"], 0.0),
                             RETIDO=np.where(dinheiro["TIPO_EVENTO"] == "JCP", dinheiro["VALOR"] * dinheiro["ALIQ"], 0.0))
    tabela = tabela.groupby(["TICKER", "MES"])[["VALOR", "JCP", "RETIDO"]].sum()
    return c, tabela


# ---------------------------------------------------------------------------
# (a) Fundo de 1 ação
# ---------------------------------------------------------------------------


def fundo_a_mao(mk, t0: int, k: int, freq: str, trat: str, mascara: str, cdi: np.ndarray, guarda: set[int],
                tipo_saida: str = "", c_jcp: np.ndarray | None = None, corretagem: bool = False) -> np.ndarray:
    """Fundo de 1 ação: unidades u, caixa c no CDI; quota pelo retorno antes do aporte, sem custo como saque."""
    br, ex, aj, prov = mk.bruto[:, k], mk.ex_dividendo[:, k], mk.ajustado[:, k], mk.provento_ex[:, k]
    idx = np.arange(len(br))
    vivo = (idx >= int(mk.primeiro_mes[k])) & (idx <= int(mk.ultimo_mes[k]))
    razao = pd.Series(np.where((br > 0) & (ex > 0), ex / br, np.nan)).ffill().to_numpy()  # EX/BRUTO, carregada
    d_ex = np.where(vivo, np.nan_to_num(prov * razao, nan=0.0), 0.0)  # provento por unidade da série EX_DIVIDENDO
    serie = aj if trat == "acao" else ex
    # nº298, achado 3: o resgate e o provento depois do último preço, por unidade da série no último mês com preço
    u_fim = int(mk.ultimo_mes[k])
    conv = float(np.nan_to_num(pd.Series(np.where((br > 0) & (serie > 0), serie / br, np.nan)).ffill().to_numpy()[min(u_fim, len(br) - 1)]))
    r_cap = float(mk.resgate_capital[k]) * conv if mk.resgate_capital is not None else 0.0
    r_prov = float(mk.resgate_provento[k]) * conv if mk.resgate_provento is not None else 0.0
    if trat == "acao":
        r_cap, r_prov = r_cap + r_prov, 0.0
    preco = _carregado(serie, vivo)[t0:]
    negociado = (np.isfinite(serie) & (serie > 0))[t0:]
    BR, D, d_ex, vivo = _carregado(br, vivo)[t0:], prov[t0:], d_ex[t0:], vivo[t0:]
    meses = mk.meses[t0:]
    rod = calendario(meses, freq)
    u = c = v_ant = 0.0
    quota = [1.0]
    for i in range(len(preco)):
        venda = taxa_venda = resgate = div_resgate = 0.0
        if not vivo[i]:
            if u > 0 and tipo_saida == "b":
                venda = u * preco[i - 1]  # mesma empresa, outra classe: vende ao último preço (nº180)
                taxa_venda = min(corretagem_a_mao(venda, meses[i]), venda) if corretagem else 0.0
            elif u > 0:  # deslistagem de verdade: perda total, com o resgate que a base registra (nº298)
                resgate, div_resgate = u * r_cap, u * r_prov
            u = 0.0
        if i in guarda and u > 0:
            # guarda de ajuste inconsistente (nº172): a posição segue o bruto (+ provento líquido no `acao`)
            alvo = (BR[i] + (D[i] if trat == "acao" else 0.0)) / BR[i - 1]
            u *= alvo / (preco[i] / preco[i - 1])
        elif trat == "acao" and c_jcp is not None:
            u *= c_jcp[i]  # a série reinveste o JCP bruto; o acionista só recebe o líquido (nº188)
        taxa_cx, isento = custo_cdi_investivel_a_mao(meses[i]) if corretagem else (0.0, 0.0)
        c = c * (1 + cdi[i]) - taxa_cx / 12 * max(0.0, c - isento)  # com corretagem, o CDI investível (nº298)
        c += venda - taxa_venda + resgate
        div = (u * d_ex[i] + div_resgate) if trat != "acao" else 0.0
        v_antes = u * preco[i] + c + (div if trat == "carteira" else 0.0)
        caixa = (APORTE[freq] if rod[i] else 0.0) + c + (div if trat == "carteira" else 0.0)
        custo = taxa_venda
        if rod[i] and preco[i] > 0 and (vivo[i] if mascara == "vida" else negociado[i]):
            valor, taxa = alocar_a_mao(caixa, meses[i]) if corretagem else (caixa, 0.0)
            if valor > 0:
                u += valor / preco[i]
                c = 0.0
                v_antes -= taxa  # a corretagem é custo do mês (nº190)
                custo += taxa
            else:
                c = caixa
        else:
            c = caixa
        v_fim = u * preco[i] + c
        if i > 0:
            # nº227: o mercado sobre o capital anterior e o custo do instante sobre o capital daquele instante
            fator = v_fim / (v_fim + custo) if custo and v_fim + custo > 0 else 1.0
            quota.append(quota[-1] * ((v_antes + custo) / v_ant * fator if v_ant > 0 else 1.0))
        v_ant = v_fim
    return np.array(quota)


def teste_um_ticker(mk, t0: int, cdi: np.ndarray) -> pd.DataFrame:
    tipos = dict(zip(mk.saidas["TICKER"], mk.saidas["TIPO"]))
    c_jcp, _ = jcp_a_mao(mk, mk.meses[t0:])
    linhas = []
    for trat in ("nenhum", "acao", "carteira"):
        d = portfolio.construir_dados_vetorizados(mk, INICIO, trat, deslistagem.SUCESSAO)
        serie = mk.serie(portfolio.SERIE_PRECO_POR_TRATAMENTO[trat])
        guarda_todo = portfolio.fator_ajuste_inconsistente(mk, serie, inclui_proventos=(trat == "acao"))[t0:]
        for t in TICKERS:
            k = d.tickers.index(t)
            guarda = set(np.flatnonzero(guarda_todo[:, k] != 1.0).tolist())
            for freq in ("Q", "M"):
                rod = portfolio.calendario_rodadas(d.periodos, freq)
                ini = int(np.argmax(rod))
                for custo in ("bruto", "corretagem"):
                    for mascara in ("vida", "negociado"):
                        mask = np.zeros_like(d.presente)
                        mask[:, k] = d.presente[:, k] if mascara == "vida" else (d.presente[:, k] & d.preco_negociado[:, k])
                        res = portfolio.simular_carteira(d, mask, lambda idx, n, rng, p: np.asarray(idx[:n], int), 1, APORTE[freq], 0,
                                                         reinvestir_dividendos=(trat == "carteira"), remunerar_caixa_cdi=cdi,
                                                         rebalancear=rod, corretagem=custos.corretagem_do_custo(custo),
                                                         custo_caixa=portfolio.custo_caixa_do_cenario(d.periodos, custo))
                        qm = metrics.indice_quota(res.historico).to_numpy()[ini:]
                        qe = fundo_a_mao(mk, t0, k, freq, trat, mascara, cdi, guarda, tipos.get(t, ""), c_jcp[t],
                                         corretagem=(custo == "corretagem"))[ini:]
                        qm, qe = qm / qm[0], qe / qe[0]
                        dif = float(np.nanmax(np.abs(qm - qe) / np.maximum(np.abs(qe), 1e-12)))
                        linhas.append({"ticker": t, "saida": tipos.get(t, "-"), "cenario": f"{freq}_{trat}", "custo": custo,
                                       "mascara": mascara, "transicoes_guarda": len(guarda),
                                       "meses_jcp_acao": int((c_jcp[t] != 1.0).sum()) if trat == "acao" else 0,
                                       "corretagem_paga": float(res.historico["corretagem_periodo"].sum()),
                                       "quota_fim_mao": qe[-1], "quota_fim_motor": qm[-1], "dif_rel_max": dif})
    return pd.DataFrame(linhas)


# ---------------------------------------------------------------------------
# (b, c) Carteira em caixa e benchmarks publicados
# ---------------------------------------------------------------------------


def custo_cdi_investivel_a_mao(periodo: str) -> tuple[float, float]:
    """(taxa anual, saldo isento) do CDI investível da nº219, escrito aqui de novo, sem passar por `custos`."""
    if periodo <= "2001-12":
        return 0.030, 0.0  # fundo DI de varejo
    if periodo <= "2008-11":
        return 0.005, 0.0  # Tesouro Selic, custódia da CBLC
    if periodo <= "2008-12":
        return 0.004, 0.0
    if periodo <= "2018-12":
        return 0.003, 0.0
    isento = 10000.0 if periodo >= "2020-08" else 0.0
    return (0.0025 if periodo <= "2021-12" else 0.0020), isento


def teste_caixa(mk, cdi: np.ndarray, cdi_bcb: pd.Series) -> list[dict]:
    d = portfolio.construir_dados_vetorizados(mk, INICIO, "nenhum")
    vazio = np.zeros_like(d.presente)
    linhas = []
    for motor in (portfolio.simular_carteira, portfolio.simular_carteira_rotativa):
        for freq in ("Q", "M"):
            rod = portfolio.calendario_rodadas(d.periodos, freq)
            ini = int(np.argmax(rod))
            h = motor(d, vazio, lambda i, n, r, p: i[:n], 10, APORTE[freq], 0, remunerar_caixa_cdi=cdi, rebalancear=rod).historico
            q = metrics.indice_quota(h).to_numpy()[ini:]
            esp = np.concatenate([[1.0], np.cumprod(1 + cdi_bcb.to_numpy()[ini + 1:])])
            v = 0.0
            for i in range(len(d.periodos)):
                v = v * (1 + cdi_bcb.iloc[i]) + (APORTE[freq] if rod[i] else 0.0)  # aporte rende do mês seguinte
            linhas.append({"caso": f"{motor.__name__} {freq} (universo vazio)",
                           "dif_rel_quota": float(np.max(np.abs(q / q[0] / esp - 1))),
                           "dif_rel_valor": abs(float(h["valor_carteira"].iloc[-1]) / v - 1)})
            # com corretagem, o caixa paga o carregamento do CDI investível: a carteira toda em caixa é a régua (nº298)
            hc = motor(d, vazio, lambda i, n, r, p: i[:n], 10, APORTE[freq], 0, remunerar_caixa_cdi=cdi, rebalancear=rod,
                       custo_caixa=portfolio.custo_caixa_do_cenario(d.periodos, "corretagem")).historico
            v, quota_mao = 0.0, [1.0]
            for i, per in enumerate(d.periodos):
                taxa, isento = custo_cdi_investivel_a_mao(per)
                antes = v * (1 + cdi_bcb.iloc[i]) - taxa / 12 * max(0.0, v - isento)
                if i > ini and v > 0:
                    quota_mao.append(quota_mao[-1] * antes / v)
                v = antes + (APORTE[freq] if rod[i] else 0.0)
            qc = metrics.indice_quota(hc).to_numpy()[ini:]
            linhas.append({"caso": f"{motor.__name__} {freq} (universo vazio, CDI investível)",
                           "dif_rel_quota": float(np.max(np.abs(qc / qc[0] / np.asarray(quota_mao) - 1))),
                           "dif_rel_valor": abs(float(hc["valor_carteira"].iloc[-1]) / v - 1)})
    # no bruto o CDI publicado é o índice; com corretagem, o CDI investível (nº219), refeito aqui com a taxa de cada época
    for estudo_ in ("A_aleatorio_universo", "F_rotacao_valuation", "G_rotacao_venda_lenta"):
        for cen in ("Q_carteira", "M_carteira", "Q_carteira_corretagem", "Q_carteira_corretagem_a12000"):
            caminho = REPO_ROOT / "results" / estudo_ / cen / "equity_curve.parquet"
            if not caminho.exists():
                continue
            ec = pd.read_parquet(caminho)
            ec.index = ec.index.astype(str)
            aporte = ec["aporte"].to_numpy()
            ini = int(np.argmax(aporte > 0))
            c = cdi_bcb.reindex(ec.index).to_numpy()
            com_custo = "corretagem" in cen
            v, quota, quotas = 0.0, 1.0, []
            for i, p in enumerate(ec.index):
                taxa, isento = custo_cdi_investivel_a_mao(p) if com_custo else (0.0, 0.0)
                antes = v * (1 + c[i]) - taxa / 12 * max(0.0, v - isento)
                if i > ini and v > 0:
                    quota *= antes / v
                if i >= ini:
                    quotas.append(quota)
                v = antes + aporte[i]
            qc = ec["quota_cdi"].to_numpy()[ini:]
            linhas.append({"caso": f"publicado {estudo_} {cen}" + (" (CDI investível)" if com_custo else ""),
                           "dif_rel_quota": float(np.max(np.abs(qc / qc[0] / np.asarray(quotas) - 1))),
                           "dif_rel_valor": abs(float(ec["valor_cdi"].iloc[-1]) / v - 1)})
    return linhas


# ---------------------------------------------------------------------------
# (d) Rotação à mão: imposto (e corretagem) como custo do mês na quota
# ---------------------------------------------------------------------------


def _alvo(periodo: str) -> int:
    """0 ou 1, alternando a cada trimestre do calendário."""
    return (int(periodo[:4]) * 4 + (int(periodo[5:7]) - 1) // 3) % 2


def rotacao_a_mao(d, ks: tuple[int, int], cdi: np.ndarray, aliquota: float, corretagem: bool) -> np.ndarray:
    rod = calendario(d.periodos, "Q")
    u, cb = {k: 0.0 for k in ks}, {k: 0.0 for k in ks}
    c = prejuizo = v_ant = 0.0
    quota = [1.0]
    for i, mes in enumerate(d.periodos):
        p = {k: d.preco[i, k] for k in ks}
        taxa_cx, isento = custo_cdi_investivel_a_mao(mes) if corretagem else (0.0, 0.0)
        c = c * (1 + cdi[i]) - taxa_cx / 12 * max(0.0, c - isento)  # com corretagem, o CDI investível (nº298)
        div = sum(u[k] * d.dividendo_por_acao[i, k] for k in ks)
        v_antes = sum(u[k] * p[k] for k in ks) + c + div
        if rod[i]:
            alvo, outro = ks[_alvo(mes)], ks[1 - _alvo(mes)]
            venda = taxa_v = ganho = 0.0
            if u[outro] > 0 and d.preco_negociado[i, outro]:
                venda = u[outro] * p[outro]
                taxa_v = min(corretagem_a_mao(venda, mes), venda) if corretagem else 0.0
                ganho = venda - taxa_v - cb[outro]
                u[outro] = cb[outro] = 0.0
            if ganho >= 0:
                usado = min(prejuizo, ganho)
                prejuizo -= usado
                imposto = aliquota * (ganho - usado)
            else:
                prejuizo += -ganho
                imposto = 0.0
            caixa = APORTE["Q"] + div + (venda - taxa_v - imposto) + c
            valor, taxa_c = alocar_a_mao(caixa, mes) if corretagem else (caixa, 0.0)
            if valor > 0 and p[alvo] > 0:
                u[alvo] += valor / p[alvo]
                cb[alvo] += valor + taxa_c
                c = 0.0
            else:
                c, taxa_c = caixa, 0.0
            custo = imposto + taxa_v + taxa_c
            v_antes -= custo  # custo do mês, não saque (nº187, nº190)
        else:
            c += div
            custo = 0.0
        v_fim = sum(u[k] * p[k] for k in ks) + c
        if i > 0:
            # nº227: o custo da rodada medido contra o capital do instante dela, V(t) + custo
            fator = v_fim / (v_fim + custo) if custo and v_fim + custo > 0 else 1.0
            quota.append(quota[-1] * ((v_antes + custo) / v_ant * fator if v_ant > 0 else 1.0))
        v_ant = v_fim
    return np.array(quota)


def teste_rotacao(mk, cdi: np.ndarray) -> list[dict]:
    d = portfolio.construir_dados_vetorizados(mk, INICIO, "carteira", deslistagem.SUCESSAO)
    ks = tuple(d.tickers.index(t) for t in ROTACAO)
    mask = np.zeros_like(d.presente)
    for k in ks:
        mask[:, k] = d.presente[:, k] & (d.preco[:, k] > 0)
    rod = portfolio.calendario_rodadas(d.periodos, "Q")
    ini = int(np.argmax(rod))

    def selecionar(idx, n, rng, periodo):
        k = ks[_alvo(periodo)]
        return np.array([k] if k in set(int(i) for i in idx) else [], dtype=int)

    linhas = []
    for custo in ("bruto", "corretagem"):
        h = portfolio.simular_carteira_rotativa(d, mask, selecionar, 1, APORTE["Q"], 0, aliquota_ganho_capital=0.15,
                                                remunerar_caixa_cdi=cdi, rebalancear=rod,
                                                corretagem=custos.corretagem_do_custo(custo),
                                                custo_caixa=portfolio.custo_caixa_do_cenario(d.periodos, custo)).historico
        qm = metrics.indice_quota(h).to_numpy()[ini:]
        qe = rotacao_a_mao(d, ks, cdi, 0.15, custo == "corretagem")[ini:]
        qm, qe = qm / qm[0], qe / qe[0]
        linhas.append({"caso": f"rotação {'/'.join(ROTACAO)} Q_carteira {custo}", "imposto_pago": float(h["imposto_pago_periodo"].sum()),
                       "corretagem_paga": float(h["corretagem_periodo"].sum()), "quota_fim_mao": qe[-1], "quota_fim_motor": qm[-1],
                       "dif_rel_max": float(np.max(np.abs(qm - qe) / np.abs(qe)))})
    return linhas


# ---------------------------------------------------------------------------
# (e) Retenção do JCP
# ---------------------------------------------------------------------------


def teste_retencao_jcp(mk, t0: int) -> dict:
    _, tabela = jcp_a_mao(mk, mk.meses[t0:])
    conferidos = pulados = 0
    pior = 0.0
    for (t, mes), r in tabela.iterrows():
        if mes not in mk.meses[t0:] or r["JCP"] == 0:
            continue
        i, k = mk.meses.index(mes), mk.tickers.index(t)
        bruto, liquido = mk.provento_ex_bruto[i, k], mk.provento_ex[i, k]
        if abs(bruto - r["VALOR"]) > 1e-9 * max(1.0, abs(bruto)):
            pulados += 1  # o provento do motor não é o texto (troca pelo fator da nº168): fora da conferência
            continue
        conferidos += 1
        pior = max(pior, abs((bruto - liquido) - r["RETIDO"]) / max(r["RETIDO"], 1e-12))
    return {"meses_com_jcp_conferidos": conferidos, "pulados_pela_troca_da_n168": pulados, "dif_rel_max": pior}


def main() -> int:
    mk = portfolio.carregar_mercado(sorted(set(TICKERS) | set(ROTACAO)))
    t0 = mk.meses.index(INICIO)
    periodos = mk.meses[t0:]
    cdi = benchmarks.retorno_cdi("M").reindex(periodos)
    cdi_bcb = cdi_do_indice(periodos)
    dif_cdi = float((cdi_bcb - cdi).abs().max())
    print(f"CDI mensal do índice CDI Acumulado × benchmarks.retorno_cdi: max |dif| = {dif_cdi:.2e}")
    pd.set_option("display.width", 220)
    pd.set_option("display.max_rows", 600)
    a = teste_um_ticker(mk, t0, cdi.to_numpy())
    print("\n(a) carteira de 1 ação × fundo calculado à mão (bruto e com corretagem)")
    print(a.to_string(index=False, float_format=lambda x: f"{x:.6g}"))
    b = pd.DataFrame(teste_caixa(mk, cdi.to_numpy(), cdi_bcb))
    print("\n(b, c) carteira toda em caixa e benchmarks publicados × CDI do índice CDI Acumulado")
    print(b.to_string(index=False, float_format=lambda x: f"{x:.2e}"))
    d = pd.DataFrame(teste_rotacao(mk, cdi.to_numpy()))
    print("\n(d) rotação à mão: imposto (e corretagem) como custo do mês na quota")
    print(d.to_string(index=False, float_format=lambda x: f"{x:.6g}"))
    e = teste_retencao_jcp(mk, t0)
    print(f"\n(e) JCP líquido: {e}")
    falhas = int((a["dif_rel_max"] > TOLERANCIA).sum()) + int((b[["dif_rel_quota", "dif_rel_valor"]] > TOLERANCIA).any(axis=1).sum())
    falhas += int((d["dif_rel_max"] > TOLERANCIA).sum()) + int(e["dif_rel_max"] > TOLERANCIA) + int(dif_cdi > TOLERANCIA)
    print(f"\n(a) {int((a['dif_rel_max'] <= TOLERANCIA).sum())} de {len(a)} casos a menos de {TOLERANCIA:g}; maior diferença {a['dif_rel_max'].max():.2e}")
    print("RESULTADO:", "OK — o motor reproduz os casos calculados à mão" if not falhas else f"FALHOU em {falhas} caso(s)")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
