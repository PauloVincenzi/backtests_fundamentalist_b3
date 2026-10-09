"""
Auditoria sob demanda: vazamento point-in-time (viés de antecipação).
Origem: auditor A2 da validação metodológica (DECISOES.md nº176, nº178).

O QUE PROVA (cada item falha a auditoria se der errado):
  1. Regra global: em toda linha do universo (1997-01..2025-12), o balanço
     (DEM) e a quantidade de ações (QTD) usados ficaram públicos ANTES da data
     de decisão (`DATA_DISPONIVEL < DATA_DECISAO`). Esperado: 0 violações.
  2. PEG: o lucro "de um ano antes" só é usado se o balanço de um ano antes já
     era público na decisão (nº176). Esperado: 0 violações.
  3. Amostra de decisões (padrão 44, metade antes de 2010): cada insumo usado
     pelo motor (lucro, PL, receita, EBITDA, dívida líquida, FCF, lucro do ano
     anterior, preço, quantidade de ações, volume de 12 meses) é recalculado a
     partir das extrações brutas em data/*_economatica/ e conferido em VALOR e
     em DATA (público antes da decisão; última data-com dos proventos <=
     decisão; quantidade vigente = quantidade da referência × fatores dos
     eventos de quantidade com data-ex entre a referência e a decisão, e só
     deles).
  4. Seleção dentro da vida do ticker: nenhuma linha do universo fica fora da
     vida de preço nem tem preço de compra <= 0.
  5. Universo investível pelo critério do NEFIN (nº191, nº193): toda linha da
     base final traz a medição do ano anterior (a lista do ano t só usa t−1);
     todo (ticker, ano) da base está na lista; e, numa amostra de anos (os
     tickers mais perto do corte de 80% e alguns sorteados), os pregões com
     volume acima do limiar são recontados direto do COTAHIST de t−1, somando
     as linhas da B3 que a identidade liga ao ticker.
Só informa (não falha): uso do fallback de disponibilidade (+90/+140 dias)
por era e, em 2010+, quantos balanços saíram depois do fallback — a limitação
documentada da nº176 (antes de 2010 a data é estimada).

O QUE NÃO PROVA: que o fallback de 1997–2010 seja conservador (não há data
real de entrega antes de 2010) nem que os valores sejam os "como entregues"
(a Economatica reprocessa balanços antigos).

COMO RODAR (precisa de data/, inclusive o COTAHIST; ~5 min):
    python src/scripts/auditoria_point_in_time.py
    python src/scripts/auditoria_point_in_time.py --amostra 100 --semente 7 --anos-nefin 5
Saída: o relatório no terminal; código de saída 1 se algum item 1–5 falhar.
Rodar depois de qualquer mudança em data_io, universe, valuation, no
pipeline de dado (universo, _consolidar_dados) ou na base final.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from engine import config, data_io, estudo  # noqa: E402

DATA = REPO_ROOT / "data"
DINHEIRO = ("DIVIDENDO", "JCP", "AMORTIZACAO", "RESTITUICAO", "RENDIMENTO")
EVENTOS_QTD = ("DESDOBRAMENTO", "GRUPAMENTO", "BONIFICACAO", "AJUSTE_CAPITAL")


def regra_global(painel: pd.DataFrame) -> dict:
    base = data_io.load_base_final(["DATA_DECISAO", "DEM__DATA_DISPONIVEL", "QTD__DATA_DISPONIVEL", "DEM__ORIGEM_DATA_DISPONIVEL"],
                                   inicio="1997-01")
    base = base.rename(columns={"TICKER_ECONOMATICA": "TICKER"})
    b = painel[["MES", "TICKER"]].merge(base, on=["MES", "TICKER"], how="left")
    dd = pd.to_datetime(b["DATA_DECISAO"])
    viol_dem = int((pd.to_datetime(b["DEM__DATA_DISPONIVEL"]) >= dd).sum())
    viol_qtd = int((pd.to_datetime(b["QTD__DATA_DISPONIVEL"]) >= dd).sum())
    print(f"1. regra global: {len(b):,} linhas do universo | DEM disponível >= decisão: {viol_dem} | QTD: {viol_qtd}")
    era = pd.cut(b["MES"].str[:4].astype(int), [1996, 2010, 2012, 2025], labels=["1997–2010", "2011–2012", "2013–2025"])
    origem = pd.crosstab(era, b["DEM__ORIGEM_DATA_DISPONIVEL"].fillna("sem_balanco"), normalize="index").round(3)
    print("   (informativo) origem da data de disponibilidade do balanço usado, por era:")
    print("   " + origem.to_string().replace("\n", "\n   "))
    return {"ok": viol_dem == 0 and viol_qtd == 0}


def fallback_2010(dem: pd.DataFrame) -> None:
    """Informativo: com a data real (FiAODa) de 2010+, quantos balanços saíram depois do fallback +90/+140."""
    f = dem[dem["FiAODa"].notna()].copy()
    fb = f["DATA_BALANCO"] + pd.to_timedelta(np.where(f["DATA_BALANCO"].dt.month == 12, 140, 90), unit="D")
    reap = (f["FiAODa"] - f["DATA_BALANCO"]).dt.days > 365
    tarde = f["FiAODa"] > fb
    print(f"   (informativo) 2010+: balanços divulgados depois do fallback = {tarde.mean():.2%} "
          f"({tarde[~reap].mean():.2%} sem reapresentações); com lucro 12m <= 0: atrasados "
          f"{(f.loc[tarde & ~reap, 'Net Income__12m'] <= 0).mean():.1%} × pontuais {(f.loc[~tarde, 'Net Income__12m'] <= 0).mean():.1%}")


def peg_ano_anterior(ins: pd.DataFrame, dem: pd.DataFrame) -> dict:
    x = ins.reset_index()[["MES", "TICKER", "DATA_DECISAO", "DEM__DATA_BALANCO", "LUCRO_12M_ANO_ANTERIOR"]]
    x["DATA_ANT"] = pd.to_datetime(x["DEM__DATA_BALANCO"]) - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)
    d = dem[["TICKER", "DATA_BALANCO", "DATA_DISPONIVEL", "Net Income__12m"]].copy()
    d["DATA_ANT"] = d["DATA_BALANCO"] + pd.offsets.MonthEnd(0)
    y = x.merge(d.rename(columns={"DATA_DISPONIVEL": "DISP_ANT", "Net Income__12m": "LUCRO_REF"}).drop(columns="DATA_BALANCO"),
                on=["TICKER", "DATA_ANT"], how="left")
    usa = y["LUCRO_12M_ANO_ANTERIOR"].notna()
    viol = int((usa & (pd.to_datetime(y["DISP_ANT"]) >= pd.to_datetime(y["DATA_DECISAO"]))).sum())
    valor_ok = bool(np.allclose(y.loc[usa, "LUCRO_12M_ANO_ANTERIOR"], y.loc[usa, "LUCRO_REF"], equal_nan=True))
    print(f"2. PEG: {int(usa.sum()):,} linhas usam o lucro de um ano antes | balanço anterior ainda não público: {viol} | "
          f"lucro = o do balanço de 1 ano antes (busca pela data): {valor_ok}")
    return {"ok": viol == 0 and valor_ok}


def amostra(ctx, met: pd.DataFrame, ins: pd.DataFrame, dem: pd.DataFrame, n: int, semente: int) -> dict:
    x = met.reset_index()[["MES", "TICKER", "valor_P_L", "valor_PEG"]].merge(ins.reset_index(), on=["MES", "TICKER"])
    x = x.merge(ctx.universo.painel[["MES", "TICKER", "ESCOLHIDO", "VOLUME_12M"]], on=["MES", "TICKER"])
    x = x[x["ESCOLHIDO"] & x["valor_P_L"].notna()]
    rng = np.random.default_rng(semente)
    partes = []
    for antes_2010 in (True, False):
        s = x[(x["MES"] < "2010-01") == antes_2010]
        com_peg = s[s["valor_PEG"].notna() & (s["DY_12M"] > 0)]
        k = n // 2
        k_peg = min(len(com_peg), (k * 6) // 11)
        partes.append(com_peg.loc[rng.choice(com_peg.index, k_peg, replace=False)])
        resto = s[~s.index.isin(com_peg.index)]
        partes.append(resto.loc[rng.choice(resto.index, k - k_peg, replace=False)])
    am = pd.concat(partes).sort_values("MES").reset_index(drop=True)
    tks = set(am["TICKER"])

    d = dem[dem["TICKER"].isin(tks)]
    ifn = pd.read_parquet(DATA / "indicadores_financeiros_economatica" / "indicadores_financeiros_largo.parquet",
                          columns=["TICKER", "DATA_BALANCO", "EBITDA__12m", "TtNetDebt", "FCF__12m"])
    ifn = ifn[ifn["TICKER"].isin(tks)].set_index(["TICKER", "DATA_BALANCO"])
    pe = data_io.load_proventos()
    pe = pe[pe["TICKER"].isin(tks)]
    cot = data_io.load_cotacoes([data_io.PRECO_BRUTO, data_io.VOLUME_FINANCEIRO])
    cot = cot[cot["TICKER"].isin(tks)]
    bf = data_io.load_base_final(["QTD__DATA_REFERENCIA", "QTD__DATA_DISPONIVEL", "QTD__QTD_ACOES", "QTD__QTD_ACOES_VIGENTE"],
                                 inicio="1997-01")
    bf = bf.rename(columns={"TICKER_ECONOMATICA": "TICKER"}).merge(am[["MES", "TICKER"]], on=["MES", "TICKER"])
    qtd = data_io.load_quantidade()
    qtd = qtd[qtd["TICKER"].isin(tks)].set_index(["TICKER", "DATA"])["QTD_ACOES"]

    linhas = []
    for _, r in am.iterrows():
        t, mes, dd = r["TICKER"], r["MES"], pd.Timestamp(r["DATA_DECISAO"])
        g = d[d["TICKER"] == t]
        disp = g[g["DATA_DISPONIVEL"] < dd]
        bal = disp["DATA_BALANCO"].max()
        row = disp[disp["DATA_BALANCO"] == bal].iloc[0]
        ok_dem = bal == pd.Timestamp(r["DEM__DATA_BALANCO"]) and all(
            np.isclose(row[c], r["DEM__" + c], equal_nan=True) for c in ("Net Income__12m", "Stock Eq Par", "Revenues__12m"))
        fi = ifn.loc[(t, bal)] if (t, bal) in ifn.index else None
        ok_ifin = fi is not None and all(np.isclose(fi[c], r["IFIN__" + c], equal_nan=True) for c in ("EBITDA__12m", "TtNetDebt", "FCF__12m"))
        ant = bal - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)
        ga = g[(g["DATA_BALANCO"] + pd.offsets.MonthEnd(0)) == ant]
        disp_ant = ga["DATA_DISPONIVEL"].iloc[0] if len(ga) else pd.NaT
        # o motor só usa o lucro anterior se o balanço anterior já era público (nº176)
        esperado_ant = ga["Net Income__12m"].iloc[0] if (len(ga) and disp_ant < dd) else np.nan
        ok_ant = bool(np.isclose(esperado_ant, r["LUCRO_12M_ANO_ANTERIOR"], equal_nan=True))
        p0 = pd.Period(mes, "M")
        pp = pe[(pe["TICKER"] == t) & pe["TIPO_EVENTO"].isin(DINHEIRO) & pe["VALOR_RS_POR_ACAO"].notna()]
        janela = pp[(pp["DATA_EX_1"].dt.to_period("M") > p0 - 12) & (pp["DATA_EX_1"].dt.to_period("M") <= p0)]
        ult_com = janela["DATA_EX_1"].max() if len(janela) else pd.NaT
        c = cot[cot["TICKER"] == t].set_index("MES")
        ok_preco = mes in c.index and bool(np.isclose(c.loc[mes, data_io.PRECO_BRUTO], r["COT__PRECO_FECHAMENTO_BRUTO"]))
        vol = c[data_io.VOLUME_FINANCEIRO].reindex(pd.period_range(p0 - 11, p0, freq="M").astype(str)).fillna(0).sum()
        ok_vol = bool(np.isclose(vol, r["VOLUME_12M"], rtol=1e-6))
        q = bf[(bf["TICKER"] == t) & (bf["MES"] == mes)].iloc[0]
        ref = q["QTD__DATA_REFERENCIA"]
        ok_qtd_valor = bool(np.isclose(qtd.get((t, ref), np.nan), q["QTD__QTD_ACOES"]))
        # evento de quantidade entre a referência e a decisão entra pelo fator (FATOR_AJUSTE = ações antigas por nova)
        ev = pe[(pe["TICKER"] == t) & pe["TIPO_EVENTO"].isin(EVENTOS_QTD) & (pe["DATA_EX_1"] > ref) & (pe["DATA_EX_1"] <= dd)]
        vigente_esperada = q["QTD__QTD_ACOES"] * float(np.prod(1.0 / ev["FATOR_AJUSTE"].to_numpy(dtype=float)))
        linhas.append({
            "MES": mes, "TICKER": t, "DATA_DECISAO": dd.date(), "BALANCO": bal.date(), "DISP_BALANCO": row["DATA_DISPONIVEL"].date(),
            "ORIGEM": row["ORIGEM_DATA_DISPONIVEL"], "valores_DEM_IFIN": bool(ok_dem and ok_ifin), "lucro_ano_anterior": ok_ant,
            "preco": ok_preco, "volume_12m": ok_vol, "quantidade": ok_qtd_valor,
            "balanco_publico": row["DATA_DISPONIVEL"] < dd,
            "balanco_anterior_publico_ou_nao_usado": pd.isna(r["LUCRO_12M_ANO_ANTERIOR"]) or (pd.notna(disp_ant) and disp_ant < dd),
            "ultima_data_com_ate_decisao": pd.isna(ult_com) or ult_com <= dd,
            "quantidade_publica": pd.Timestamp(q["QTD__DATA_DISPONIVEL"]) < dd,
            "qtd_vigente_so_eventos_ate_decisao": bool(np.isclose(vigente_esperada, q["QTD__QTD_ACOES_VIGENTE"], rtol=1e-6)),
            "folga_dias": (dd - row["DATA_DISPONIVEL"]).days})
    T = pd.DataFrame(linhas)
    checagens = ["valores_DEM_IFIN", "lucro_ano_anterior", "preco", "volume_12m", "quantidade", "balanco_publico",
                 "balanco_anterior_publico_ou_nao_usado", "ultima_data_com_ate_decisao", "quantidade_publica", "qtd_vigente_so_eventos_ate_decisao"]
    print(f"3. amostra de {len(T)} decisões (semente {semente}; {int((T['MES'] < '2010-01').sum())} antes de 2010):")
    for c in checagens:
        print(f"   {c:40s} {int(T[c].sum())} de {len(T)}")
    print(f"   folga entre a disponibilidade do balanço e a decisão: mínima {T['folga_dias'].min()} dias, mediana {T['folga_dias'].median():.0f}")
    falhas = T[~T[checagens].all(axis=1)]
    if len(falhas):
        pd.set_option("display.width", 250)
        print("   FALHAS:\n" + falhas.to_string(index=False))
    return {"ok": len(falhas) == 0}


def presenca(ctx) -> dict:
    d = ctx.dados("nenhum")
    pos_t = {p: i for i, p in enumerate(d.periodos)}
    pos_k = {t: i for i, t in enumerate(d.tickers)}
    p = ctx.universo.painel
    i = p["MES"].map(pos_t)
    k = p["TICKER"].map(pos_k)
    ok = i.notna() & k.notna()
    ii, kk = i[ok].astype(int).to_numpy(), k[ok].astype(int).to_numpy()
    fora = int((~d.presente[ii, kk]).sum())
    sem_preco = int((d.preco[ii, kk] <= 0).sum())
    print(f"4. presença: {int(ok.sum()):,} linhas do universo | fora da vida do ticker: {fora} | preço de compra <= 0: {sem_preco}")
    return {"ok": fora == 0 and sem_preco == 0}


BDI_NEGOCIACAO_ACAO = {2, 5, 6, 7, 8, 9, 11, 58, 61}  # os mesmos do notebook do universo (nº118)
TIPOS_ISIN_ACAO = {"ACN", "UNT", "CDA"}  # tipo do papel pelo ISIN da B3, posições 7–9 (nº118)


def _isin_de_acao(isin: str) -> bool:
    """Ação ou unit pelo ISIN da B3 (o código de 12 caracteres; antes de 1995, o código curto com AC nas posições 5–6).
    Fica de fora o código temporário de oferta/subscrição (A01...), que usa o mesmo ticker por algumas semanas."""
    isin = isin.strip()
    return isin[6:9] in TIPOS_ISIN_ACAO if len(isin) == 12 else isin[4:6] == "AC"


def _cotahist_do_ano(ano: int, linhas_b3: set[str]) -> tuple[pd.DataFrame, np.ndarray]:
    """Leitura mínima e independente do COTAHIST de um ano: volume do dia das linhas da B3 pedidas (mercado à vista,
    BDIs de negociação de ação, ISIN de ação) e os pregões do mercado à vista."""
    registros, dias = [], set()
    with open(DATA / "B3_COTAHIST" / f"COTAHIST_A{ano}.TXT", encoding="latin1") as f:
        for linha in f:
            if linha[:2] != "01" or linha[24:27] != "010":
                continue
            data = int(linha[2:10])
            dias.add(data)
            ticker = linha[12:24].replace(" ", "")
            if ticker in linhas_b3 and int(linha[10:12]) in BDI_NEGOCIACAO_ACAO and _isin_de_acao(linha[230:242]):
                registros.append((ticker, data, int(linha[170:188]) / 100.0))
    return pd.DataFrame(registros, columns=["TICKER_B3", "DATA", "VOLUME"]), np.array(sorted(dias))


def elegibilidade_anual(painel: pd.DataFrame, n_anos: int, semente: int) -> dict:
    """
    5. Universo investível (NEFIN, nº191): (a) toda linha da base final traz a medição do ano anterior; (b) todo
    (ticker, ano) da base é elegível na lista; (c) numa amostra de anos, os pregões acima de R$ 500 mil de cada ticker
    são recontados direto do COTAHIST de t−1, somando as linhas da B3 que a identidade (Etapa B) liga ao ticker.
    """
    base = data_io.load_base_final(["UNIV__NEFIN_ANO_MEDICAO"])
    viol_t1 = int((base["UNIV__NEFIN_ANO_MEDICAO"] != base["MES"].str[:4].astype(int) - 1).sum())
    e = pd.read_parquet(DATA / "universo_investivel" / "elegibilidade_nefin.parquet")
    elegiveis = set(zip(e.loc[e["ELEGIVEL_NEFIN"], "TICKER_ECONOMATICA"], e.loc[e["ELEGIVEL_NEFIN"], "ANO"]))
    chaves = set(zip(base["TICKER_ECONOMATICA"], base["MES"].str[:4].astype(int)))
    fora_da_lista = len(chaves - elegiveis)
    print(f"5. universo NEFIN: {len(base):,} linhas da base | medição fora de t-1: {viol_t1} | (ticker, ano) fora da lista: {fora_da_lista}")
    ident = pd.read_parquet(DATA / "universo_investivel" / "universo_etapa_B_identidade.parquet").dropna(subset=["TICKER_ECONOMATICA"])
    linhas_do_candidato = {c: set(s.split(",")) for c, s in zip(ident["ID_CANDIDATO"], ident["TICKERS_B3"])}
    padrao = dict(zip(ident["ID_CANDIDATO"], ident["TICKER_ECONOMATICA"]))
    # mapa por período da Etapa B (nº119): dentro da janela verificada, o candidato vira outro TICKER_ECONOMATICA
    manifest = json.loads((DATA / "universo_investivel" / "universo_manifest.json").read_text(encoding="utf-8"))
    por_periodo = [r for r in manifest.get("mapa_por_periodo") or [] if r.get("RESULTADO") == "VERIFICADO_PRECO"]

    def linhas_por_ticker(t: str, ano: int) -> set[str] | None:
        """Linhas da B3 do ticker no ano; None se uma janela do mapa por período corta o ano (não recontado)."""
        dono = dict(padrao)
        for r in por_periodo:
            ini, fim = (r["DATA_INICIO"] or "0000-01"), (r["DATA_FIM"] or "9999-12")
            if ini <= f"{ano}-01" and f"{ano}-12" <= fim:
                dono[r["ID_CANDIDATO"]] = r["TICKER_ECONOMATICA"]
            elif ini <= f"{ano}-12" and f"{ano}-01" <= fim and t in (r["TICKER_ECONOMATICA"], padrao.get(r["ID_CANDIDATO"])):
                return None
        return set().union(*[linhas_do_candidato[c] for c, d in dono.items() if d == t])

    rng = np.random.default_rng(semente)
    anos = sorted(rng.choice(sorted(e["ANO"].unique()), n_anos, replace=False))
    divergencias = []
    for ano in anos:
        x = e[e["ANO"] == ano]
        limite = pd.Timestamp(f"{ano - 1}-01-01")
        perto = x.assign(dist=(x["PREGOES_ACIMA_LIMIAR"] / x["PREGOES_JANELA"] - 0.8).abs()).sort_values("dist")
        amostra_t = pd.concat([perto.head(8), x[x["ELEGIVEL_NEFIN"]].sample(min(4, int(x["ELEGIVEL_NEFIN"].sum())), random_state=semente),
                               x[~x["ELEGIVEL_NEFIN"]].sample(min(4, int((~x["ELEGIVEL_NEFIN"]).sum())), random_state=semente)]).drop_duplicates("TICKER_ECONOMATICA")
        linhas = {t: linhas_por_ticker(t, ano - 1) for t in amostra_t["TICKER_ECONOMATICA"]}
        amostra_t = amostra_t[[linhas[t] is not None for t in amostra_t["TICKER_ECONOMATICA"]]]
        diario, dias = _cotahist_do_ano(ano - 1, set().union(*[l for l in linhas.values() if l]))
        lim = float(amostra_t["LIMIAR_VOLUME_DIA"].iloc[0])
        for r in amostra_t.itertuples():
            d = diario[diario["TICKER_B3"].isin(linhas[r.TICKER_ECONOMATICA])].groupby("DATA")["VOLUME"].sum()
            acima = int((d > lim).sum())
            janela_cheia = r.LISTAGEM < limite
            ok = acima == r.PREGOES_ACIMA_LIMIAR and (not janela_cheia or len(dias) == r.PREGOES_JANELA)
            ok = ok and (r.ELEGIVEL_NEFIN == ((acima > 0.8 * r.PREGOES_JANELA) and r.LISTADA_ANTES_DE_DEZEMBRO))
            if not ok:
                divergencias.append({"ANO": ano, "TICKER": r.TICKER_ECONOMATICA, "acima_cotahist": acima,
                                     "acima_lista": r.PREGOES_ACIMA_LIMIAR, "pregoes_cotahist": len(dias),
                                     "pregoes_lista": r.PREGOES_JANELA, "elegivel": r.ELEGIVEL_NEFIN})
        print(f"   {ano} (medido em {ano - 1}): {len(amostra_t)} tickers recontados do COTAHIST, {len(dias)} pregões")
    if divergencias:
        print("   DIVERGÊNCIAS:\n" + pd.DataFrame(divergencias).to_string(index=False))
    return {"ok": viol_t1 == 0 and fora_da_lista == 0 and not divergencias}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--amostra", type=int, default=44)
    ap.add_argument("--semente", type=int, default=20261002)
    ap.add_argument("--anos-nefin", type=int, default=3, help="anos recontados do COTAHIST no item 5 (padrão: 3)")
    args = ap.parse_args(argv)
    cfg = config.ConfigBacktest.carregar_yaml(REPO_ROOT / "cases" / "E_ranking_valuation" / "config.yaml")
    ctx = estudo.preparar_contexto(cfg)
    ins, met = ctx.insumos(), ctx.metricas()
    dem = data_io.load_demonstrativos(["Net Income__12m", "Stock Eq Par", "Revenues__12m", "FiAODa", "ORIGEM_DATA_DISPONIVEL"])
    dem["DATA_BALANCO"] = pd.to_datetime(dem["DATA_BALANCO"])
    dem["DATA_DISPONIVEL"] = pd.to_datetime(dem["DATA_DISPONIVEL"])
    painel = ctx.universo.painel[ctx.universo.painel["MES"].isin(ctx.periodos)]
    resultados = {
        "regra global": regra_global(painel),
        "PEG": peg_ano_anterior(ins, dem),
        "amostra": amostra(ctx, met, ins, dem, args.amostra, args.semente),
        "presença": presenca(ctx),
        "universo NEFIN": elegibilidade_anual(painel, args.anos_nefin, args.semente),
    }
    fallback_2010(dem)
    falhou = [k for k, v in resultados.items() if not v["ok"]]
    print("\nRESULTADO:", "OK — nenhum vazamento detectado" if not falhou else f"FALHOU em: {', '.join(falhou)}")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
