"""
Qualidade empresa a empresa do Estudo J (decisões nº240–nº244 e nº247): o F-score de Piotroski (2000) e o QMJ de
Asness, Frazzini & Pedersen (2019, com o payout da definição alternativa) traduzidos para sinais **absolutos** — cada
indicador binário contra o seu limite econômico — e a aprovação de cada estratégia. Não olha preço (o β de 60 meses é
risco de mercado, não valuation).

Convenções (`cases/J_qualidade/METODO.md`, seção 3):
- os exercícios **anuais** (balanço de dezembro, 12 meses) já divulgados na decisão, pela janela do H
  (`valor_justo._janela`) com os campos do J e 7 exercícios: posição 6 = o exercício t, o mais novo já divulgado; 5 =
  t−1; ...; 0 = t−6; NaN = ausente ou ainda não divulgado;
- razões em R$ correntes de cada exercício; quantidade de ações de dezembro de cada exercício na base invariante a
  evento estrutural (o padrão de `valor_justo._quantidade`);
- caixa = dívida bruta − dívida líquida; lucros retidos = PL − capital social (nº244);
- bancos e seguradoras (o `Format` do último exercício já divulgado) e a empresa sem exercício divulgado nunca são
  avaliáveis; holdings são avaliáveis;
- com dado parcial (nº247): o componente é a média dos seus indicadores calculáveis, o QMJ a média dos componentes
  calculáveis da empresa no mês e o F-score a fração dos sinais calculáveis — a composição muda no tempo, empresa a
  empresa, sem data fixada à mão.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import data_io, units, valor_justo

# ---------------------------------------------------------------------------
# Parâmetros congelados (nº244)
# ---------------------------------------------------------------------------

ESTRATEGIAS = ("RENTABILIDADE", "CRESCIMENTO", "SEGURANCA", "PAYOUT", "QMJ", "FSCORE")
COMPONENTES_QMJ = ("RENTABILIDADE", "CRESCIMENTO", "SEGURANCA", "PAYOUT")
SINAIS = {
    "FSCORE": ("ROA", "CFO", "DROA", "ACCRUAL", "DLEVER", "DLIQUID", "EQ_OFFER", "DMARGIN", "DTURN"),
    "RENTABILIDADE": ("GPOA", "ROE", "ROA_QMJ", "CFOA", "GMAR", "ACC"),
    "CRESCIMENTO": ("DGPOA", "DROE", "DROA_QMJ", "DCFOA", "DGMAR"),
    "SEGURANCA": ("BAB", "EM_SCORE", "ESTABILIDADE"),
    "PAYOUT": ("EISS", "DISS", "NPOP"),
}
ROTULOS = {"RENTABILIDADE": "Rentabilidade (QMJ)", "CRESCIMENTO": "Crescimento (QMJ)", "SEGURANCA": "Segurança (QMJ)",
           "PAYOUT": "Payout (QMJ)", "QMJ": "QMJ completo", "FSCORE": "F-score (Piotroski)"}

CORTE_FSCORE = 8  # o "high" de Piotroski (2000), F de 8 ou 9 (nº244): aprovada com sinais aprovados ÷ calculáveis ≥ 8/9 (nº247)
SINAIS_FSCORE = 9
MINIMO_SINAIS_FSCORE = 7  # nº247: pelo menos 7 dos 9 calculáveis (antes da DFC, sem CFO e ACCRUAL, os outros 7)
CORTE_MEDIA = 0.5  # componente e QMJ aprovados com a média dos sinais > ½ (nº242)
MINIMO_INDICADORES = 1  # nº247: o componente é a média dos indicadores calculáveis, com pelo menos 1 (a regra de AFP)
MINIMO_COMPONENTES = 1  # nº247: o QMJ é a média dos componentes calculáveis da empresa no mês, com pelo menos 1
CORTE_BETA = 1.0  # β < 1: abaixo do mercado
CORTE_EM_SCORE = 5.65  # o EM Score médio da classe BBB− (Altman, 2000, Tabela 7; nº244)
CONSTANTE_EM = 3.25  # EM Score = Z'' + 3,25 (Altman, 2000, p. 27)
COEFICIENTES_Z2 = (6.56, 3.26, 6.72, 1.05)  # Z'' (Altman, 2000, p. 27): X1, X2, X3, X4 (PL contábil ÷ passivo total)
TOLERANCIA_EMISSAO = 1e-4  # não emitiu ações se log(Q_t ÷ Q_{t−1}) ≤ 10⁻⁴ (ruído numérico do ajuste por evento)
MAX_PREJUIZOS = 1  # estabilidade: prejuízo em no máximo 1 dos 5 exercícios (nº201)
ANOS_ESTABILIDADE = 5
JANELA_EXERCICIOS = 7  # t..t−6: o crescimento de 5 anos com os denominadores defasados
PREMIO_KE = valor_justo.CENARIOS["base"].premio  # o prêmio de risco do cenário base do H, 5% (nº224)
T_, T1, T2, T4, T5, T6 = 6, 5, 4, 2, 1, 0  # posições na janela de exercícios

# Campos do exercício (seção 3.2 do METODO): coluna e, na falta, as seguintes
COLUNAS_DEM = ["Format", "Net Income__12m", "Consol Net Inc__12m", "Total Assets", "Stock Eq Par", "Stock Eq Total",
               "Revenues__12m", "Gross Profit__12m", "Cost Goods Sold__12m", "Curr Assets", "Curr Liab", "NCurLiab",
               "LT Liab", "TotDebtST", "ST Debt", "ST Debent", "TotDebtLT", "LT Debt", "LT Total Bonds",
               "Tot Cash Ope Act__12m", "DepAmortDepl__12m", "DeprecAmorDepl__12m", "Net Pu Per Ast__12m",
               "Purc Fxd Ast__12m", "EBIT__12m", "Capital Stock"]
COLUNAS_IFIN = ["TtDebtGr", "TtNetDebt", "Depr & Amor__12m", "Capex__12m"]
CAMPOS = ("LL", "AT", "PL", "REC", "LB", "AC", "PC", "PT", "DCP", "DLP", "DB", "DL", "FCO", "DA", "CAPEX", "EBIT", "CS")


def _na_falta(*series):
    """A 1ª série com valor em cada linha (NaN se nenhuma tem)."""
    saida = series[0].astype(float).copy()
    for s in series[1:]:
        saida = saida.fillna(s.astype(float))
    return saida


def _soma_componentes(a, b):
    """Soma de componentes de uma mesma conta: NaN só se os dois faltam (o que falta vale 0)."""
    return pd.Series(np.where(a.isna() & b.isna(), np.nan, a.fillna(0.0) + b.fillna(0.0)), index=a.index)


def exercicios_anuais(dem: pd.DataFrame, ifin: pd.DataFrame) -> pd.DataFrame:
    """Os exercícios anuais (balanço de dezembro) com os campos do J, por ticker e ano (a tabela da seção 3.2)."""
    d = dem.merge(ifin, on=["TICKER", "DATA_BALANCO"], how="left")
    d = d[pd.to_datetime(d["DATA_BALANCO"]).dt.month == 12].copy()
    nao_circulante = _na_falta(d["NCurLiab"], d["LT Liab"])
    out = pd.DataFrame({
        "TICKER": d["TICKER"].astype(str), "ANO": pd.to_datetime(d["DATA_BALANCO"]).dt.year,
        "DISP": pd.to_datetime(d["DATA_DISPONIVEL"]), "FORMATO": d["Format"].astype(str),
        "LL": _na_falta(d["Net Income__12m"], d["Consol Net Inc__12m"]),
        "AT": d["Total Assets"].astype(float),
        "PL": _na_falta(d["Stock Eq Par"], d["Stock Eq Total"]),
        "REC": d["Revenues__12m"].astype(float),
        "LB": _na_falta(d["Gross Profit__12m"], d["Revenues__12m"] - d["Cost Goods Sold__12m"]),
        "AC": d["Curr Assets"].astype(float), "PC": d["Curr Liab"].astype(float),
        "PT": _na_falta(d["Curr Liab"] + nao_circulante, d["Total Assets"] - d["Stock Eq Total"]),
        "DCP": _na_falta(d["TotDebtST"], _soma_componentes(d["ST Debt"], d["ST Debent"])),
        "DLP": _na_falta(d["TotDebtLT"], _soma_componentes(d["LT Debt"], d["LT Total Bonds"])),
        "DB": d["TtDebtGr"].astype(float), "DL": d["TtNetDebt"].astype(float),
        "FCO": d["Tot Cash Ope Act__12m"].astype(float),
        "DA": _na_falta(d["DepAmortDepl__12m"], d["DeprecAmorDepl__12m"], d["Depr & Amor__12m"]),
        "CAPEX": _na_falta(-d["Net Pu Per Ast__12m"], d["Purc Fxd Ast__12m"], d["Capex__12m"]),
        "EBIT": d["EBIT__12m"].astype(float), "CS": d["Capital Stock"].astype(float),
    })
    return out.dropna(subset=["DISP"]).sort_values(["TICKER", "ANO"]).drop_duplicates(["TICKER", "ANO"], keep="last")


def _ler_ifin() -> pd.DataFrame:
    df = pd.read_parquet(data_io._exigir(data_io.INDICADORES_FINANCEIROS_PATH), columns=["TICKER", "DATA_BALANCO"] + COLUNAS_IFIN)
    df["TICKER"] = df["TICKER"].astype(str)
    return df


DIAS_FALLBACK_DFP = 140  # disponibilidade da quantidade de dezembro sem balanço: 31/12 + 140 dias (a regra da base final, nº143)


def quantidade_por_exercicio(mercado, tickers: list[str], ano_final: np.ndarray, decisoes: np.ndarray | None = None,
                             dem: pd.DataFrame | None = None) -> np.ndarray:
    """
    [T, K, 7]: a quantidade de ações de dezembro de cada exercício da janela (posição j = o exercício ano_final − 6 + j),
    da extração de quantidade, ÷ ações por unit e ÷ a razão EX/BRUTO do mês (a base invariante a evento estrutural de
    `valor_justo._quantidade`: Q ÷ (EX/BRUTO) não muda sem emissão); NaN sem a quantidade de dezembro. Com `decisoes`
    e `dem`, a quantidade de dezembro de um ano só entra depois de pública pela regra da base final: a `DATA_DISPONIVEL`
    do balanço de dezembro daquele ano, ou, sem ele, 31/12 + 140 dias (V3 da nº245: um exercício reapresentado depois
    do t deixava a quantidade entrar antes).
    """
    from .portfolio import razao_base_ajustada

    razao = razao_base_ajustada(mercado)
    pos_mes = {m: i for i, m in enumerate(mercado.meses)}
    q = data_io.load_quantidade()
    q = q[q["TICKER"].isin(set(tickers)) & (pd.to_datetime(q["DATA"]).dt.month == 12) & (q["QTD_ACOES"] > 0)]
    acoes_unit = dict(zip(tickers, units.acoes_por_ticker(pd.Series(tickers)).astype(float)))
    pos_tk = {t: k for k, t in enumerate(tickers)}
    ano0, ano1 = 1980, 2030
    tab = np.full((len(tickers), ano1 - ano0 + 1), np.nan)
    for tk, data, qtd in zip(q["TICKER"], pd.to_datetime(q["DATA"]), q["QTD_ACOES"].astype(float)):
        m = f"{data.year}-12"
        if m not in pos_mes or not (ano0 <= data.year <= ano1):
            continue
        k = pos_tk[tk]
        rz = razao[pos_mes[m], k]
        if np.isfinite(rz) and rz > 0:
            tab[k, data.year - ano0] = qtd / acoes_unit[tk] / rz
    T, K = ano_final.shape
    anos = ano_final[:, :, None] - (JANELA_EXERCICIOS - 1) + np.arange(JANELA_EXERCICIOS)[None, None, :]
    valido = (ano_final[:, :, None] >= 0) & (anos >= ano0) & (anos <= ano1)
    kk = np.broadcast_to(np.arange(K)[None, :, None], anos.shape)
    y = np.clip(anos - ano0, 0, ano1 - ano0)
    if decisoes is not None and dem is not None:
        fallback = np.array([np.datetime64(f"{a}-12-31") + np.timedelta64(DIAS_FALLBACK_DFP, "D")
                             for a in range(ano0, ano1 + 1)], dtype="datetime64[ns]")
        disp = np.broadcast_to(fallback[None, :], tab.shape).copy()
        d = dem[pd.to_datetime(dem["DATA_BALANCO"]).dt.month == 12]
        for tk, bal, data in zip(d["TICKER"].astype(str), pd.to_datetime(d["DATA_BALANCO"]), pd.to_datetime(d["DATA_DISPONIVEL"])):
            if tk in pos_tk and ano0 <= bal.year <= ano1 and pd.notna(data):
                disp[pos_tk[tk], bal.year - ano0] = np.datetime64(data, "ns")
        publico = disp[kk, y] < np.asarray(decisoes, dtype="datetime64[ns]")[:, None, None]
        valido = valido & publico
    return np.where(valido, tab[kk, y], np.nan)


def rf_por_exercicio(ano_final: np.ndarray) -> np.ndarray:
    """[T, K, 7]: o CDI acumulado no ano-calendário de cada exercício da janela (decimal); o rf do lucro residual."""
    cdi = data_io.load_cdi_diario()
    fator = (1 + cdi / 100.0) ** (1 / 252)
    por_ano = fator.groupby(cdi.index.year).prod() - 1.0
    anos = ano_final[:, :, None] - (JANELA_EXERCICIOS - 1) + np.arange(JANELA_EXERCICIOS)[None, None, :]
    serie = pd.Series(por_ano)
    tab = serie.reindex(range(1980, 2031)).to_numpy(dtype=float)
    valido = (ano_final[:, :, None] >= 0) & (anos >= 1980) & (anos <= 2030)
    return np.where(valido, tab[np.clip(anos - 1980, 0, len(tab) - 1)], np.nan)


@dataclass
class InsumosQualidade:
    """Os insumos alinhados a `periodos` × `tickers` do mercado do estudo."""

    periodos: list[str]
    tickers: list[str]
    ex: dict  # campo -> [T, K, 7]
    beta: np.ndarray  # [T, K]
    ke_nominal: np.ndarray  # [T]
    rf: np.ndarray  # [T, K, 7]
    quantidade: np.ndarray  # [T, K, 7]
    financeira: np.ndarray  # [K] banco ou seguradora pelo Format (estático por ticker; só para relatório)
    excluida: np.ndarray  # [T, K] não avaliável no mês: o último exercício já divulgado é de banco ou seguradora, ou não há
    ano_final: np.ndarray  # [T, K] o exercício t (−1 sem exercício)
    decisoes: np.ndarray  # [T] a data de decisão (o último pregão)
    extra: dict = field(default_factory=dict)


def inflacao_do_ke(meses: list[str]) -> np.ndarray:
    """
    [T]: a inflação que leva o ke real (juro real + prêmio) a nominal no mês: o IPCA esperado de 12 meses do Focus e,
    antes do Focus (até 2001-11), o IPCA de 12 meses já divulgado — a mesma cadeia do juro real do H (nº204; nº247).
    """
    p = pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH, columns=["mes", "ipca_esperado_12m", "ipca_12m_divulgado"])
    p = p.assign(mes=p["mes"].astype(str)).set_index("mes").reindex(meses)
    return p["ipca_esperado_12m"].fillna(p["ipca_12m_divulgado"]).to_numpy(dtype=float)


def preparar_insumos(mercado, tickers: list[str], meses: list[str], base: pd.DataFrame) -> InsumosQualidade:
    """
    Lê os exercícios, o β e as premissas e alinha a `meses` × `tickers`. `base`: a base final com `MES`,
    `TICKER_ECONOMATICA` e `DATA_DECISAO` (para a data de decisão, `valor_justo.datas_de_decisao`).
    """
    premissas = data_io.load_premissas_mercado()
    pregoes = valor_justo.ultimo_pregao_por_mes()
    decisoes = valor_justo.datas_de_decisao(meses, base, premissas, pregoes)
    ref = [str(premissas.loc[m, "ipca_mes_ref_divulgado"]) for m in meses]
    dem = data_io.load_demonstrativos(COLUNAS_DEM)
    dem = dem[dem["TICKER"].isin(set(tickers))]
    ifin = _ler_ifin()
    ifin = ifin[ifin["TICKER"].isin(set(tickers))]
    anuais = exercicios_anuais(dem, ifin)
    janela, form = valor_justo._janela(anuais, tickers, decisoes, premissas["ipca_indice"], ref, campos=CAMPOS,
                                       janela_anos=JANELA_EXERCICIOS)
    # point-in-time (nº247): banco ou seguradora pelo Format do último exercício já divulgado, como no H; sem exercício
    # divulgado não se sabe se é financeira, e a empresa não é avaliada ("na dúvida, não aprova")
    excluida = np.isin(form, [valor_justo.FORMATO_BANCO, valor_justo.FORMATO_SEGURADORA]) | (form == "")
    ex = {c: janela[c] for c in CAMPOS}  # nominais de cada exercício (as razões não precisam de correção)
    ano_final = janela["ANO_FINAL"].astype(int)
    formato = dem.drop_duplicates("TICKER").set_index("TICKER")["Format"].astype(str)
    financeira = np.array([formato.get(t, "") in (valor_justo.FORMATO_BANCO, valor_justo.FORMATO_SEGURADORA)
                           for t in tickers], dtype=bool)
    b = data_io.load_beta_mensal()
    beta = b.pivot_table(index="MES", columns="TICKER", values="BETA", aggfunc="last").reindex(
        index=meses, columns=tickers).to_numpy(dtype=float)
    juro = premissas.loc[meses, "juro_real_10a"].to_numpy(dtype=float)
    ke_nominal = (1 + juro + PREMIO_KE) * (1 + inflacao_do_ke(meses)) - 1
    return InsumosQualidade(periodos=list(meses), tickers=list(tickers), ex=ex, beta=beta, ke_nominal=ke_nominal,
                            rf=rf_por_exercicio(ano_final), quantidade=quantidade_por_exercicio(mercado, tickers, ano_final, decisoes, dem),
                            financeira=financeira, excluida=excluida, ano_final=ano_final, decisoes=decisoes)


# ---------------------------------------------------------------------------
# Os sinais (seção 3.3 do METODO): 1.0 passa, 0.0 não passa, NaN não calculável
# ---------------------------------------------------------------------------


def _finito(*arrs) -> np.ndarray:
    ok = np.ones(np.shape(arrs[0]), dtype=bool)
    for a in arrs:
        ok &= np.isfinite(a)
    return ok


def _sinal(passa, *insumos) -> np.ndarray:
    """1.0/0.0 onde todos os insumos existem; NaN onde algum falta."""
    with np.errstate(invalid="ignore"):
        return np.where(_finito(*insumos), np.asarray(passa, dtype=bool).astype(float), np.nan)


def _razao(a, b) -> np.ndarray:
    """a ÷ b com b > 0 (ativo, passivo, quantidade); NaN onde b falta ou não é positivo."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.isfinite(a) & np.isfinite(b) & (b > 0), a / np.where(b > 0, b, 1.0), np.nan)


def calcular_sinais(ex: dict, beta: np.ndarray, ke_nominal: np.ndarray, rf: np.ndarray, quantidade: np.ndarray) -> dict:
    """
    Os sinais de cada estratégia, [T, K] (1.0 passa, 0.0 não passa, NaN não calculável). `ex`: campo -> [T, K, 7] (posição
    6 = o exercício t, 0 = t−6); `beta` [T, K]; `ke_nominal` [T]; `rf` e `quantidade` [T, K, 7] (o CDI do ano de cada
    exercício e a quantidade de dezembro dele, na base invariante). As regras exatas: seção 3.3 do `METODO.md`.
    """
    def x(c, p):
        return np.asarray(ex[c][:, :, p], dtype=float)

    def q(p):
        return np.asarray(quantidade[:, :, p], dtype=float)

    def r(p):
        return np.asarray(rf[:, :, p], dtype=float)

    def caixa(p):
        return x("DB", p) - x("DL", p)

    def capital_de_giro(p):  # (AC − caixa) − (PC − dívida de curto prazo): o capital de giro não caixa
        return (x("AC", p) - caixa(p)) - (x("PC", p) - x("DCP", p))

    def dwc(p):
        return capital_de_giro(p) - capital_de_giro(p - 1)

    def fc(p):  # o fluxo de caixa de AFP: LL + DA − ΔWC − CAPEX
        return x("LL", p) + x("DA", p) - dwc(p) - x("CAPEX", p)

    s = {}
    ke = np.asarray(ke_nominal, dtype=float)[:, None] * np.ones_like(x("LL", T_))
    with np.errstate(invalid="ignore", divide="ignore"):
        # --- F-score (Piotroski, 2000)
        roa_t, roa_t1 = _razao(x("LL", T_), x("AT", T1)), _razao(x("LL", T1), x("AT", T2))
        s["ROA"] = _sinal(roa_t > 0, roa_t)
        cfo = _razao(x("FCO", T_), x("AT", T1))
        s["CFO"] = _sinal(cfo > 0, cfo)
        s["DROA"] = _sinal(roa_t > roa_t1, roa_t, roa_t1)
        s["ACCRUAL"] = _sinal(x("FCO", T_) > x("LL", T_), x("FCO", T_), x("LL", T_), cfo)
        lev_t = _razao(x("DLP", T_), (x("AT", T_) + x("AT", T1)) / 2)
        lev_t1 = _razao(x("DLP", T1), (x("AT", T1) + x("AT", T2)) / 2)
        s["DLEVER"] = _sinal(lev_t < lev_t1, lev_t, lev_t1)
        liq_t, liq_t1 = _razao(x("AC", T_), x("PC", T_)), _razao(x("AC", T1), x("PC", T1))
        s["DLIQUID"] = _sinal(liq_t > liq_t1, liq_t, liq_t1)
        emissao = np.log(_razao(q(T_), q(T1)))
        s["EQ_OFFER"] = _sinal(emissao <= TOLERANCIA_EMISSAO, emissao)
        # receita ≤ 0 num dos dois anos: a margem não existe e o sinal vale 0 (como o GMAR; V2 da nº245)
        rec_t, rec_t1 = x("REC", T_), x("REC", T1)
        mg_t, mg_t1 = _razao(x("LB", T_), rec_t), _razao(x("LB", T1), rec_t1)
        receita_ok = (rec_t > 0) & (rec_t1 > 0)
        s["DMARGIN"] = _sinal(receita_ok & (mg_t > mg_t1), x("LB", T_), rec_t, x("LB", T1), rec_t1)
        giro_t, giro_t1 = _razao(x("REC", T_), x("AT", T1)), _razao(x("REC", T1), x("AT", T2))
        s["DTURN"] = _sinal(giro_t > giro_t1, giro_t, giro_t1)

        # --- QMJ: rentabilidade
        gpoa = _razao(x("LB", T_), x("AT", T_))
        s["GPOA"] = _sinal(gpoa > 0, gpoa)
        pl, ll = x("PL", T_), x("LL", T_)
        roe_passa = (pl > 0) & (ll / np.where(pl > 0, pl, 1.0) > ke)
        s["ROE"] = _sinal(roe_passa, pl, ll, ke)
        roa = _razao(x("LL", T_), x("AT", T_))
        s["ROA_QMJ"] = _sinal(roa > 0, roa)
        cfoa = _razao(fc(T_), x("AT", T_))
        s["CFOA"] = _sinal(cfoa > 0, cfoa)
        rec, lb = x("REC", T_), x("LB", T_)
        s["GMAR"] = _sinal((rec > 0) & (lb / np.where(rec > 0, rec, 1.0) > 0), rec, lb)
        acc = _razao(-(dwc(T_) - x("DA", T_)), x("AT", T_))
        s["ACC"] = _sinal(acc >= 0, acc)

        # --- QMJ: crescimento de 5 anos, lucro residual por ação (rf × o denominador defasado)
        def cresce(agora, antes):
            return _sinal(agora > antes, agora, antes)

        def por_acao(v, p):
            return _razao(v, q(p))

        s["DGPOA"] = cresce(por_acao(x("LB", T_) - r(T_) * x("AT", T1), T_), por_acao(x("LB", T5) - r(T5) * x("AT", T6), T5))
        s["DROE"] = cresce(por_acao(x("LL", T_) - r(T_) * x("PL", T1), T_), por_acao(x("LL", T5) - r(T5) * x("PL", T6), T5))
        s["DROA_QMJ"] = cresce(por_acao(x("LL", T_) - r(T_) * x("AT", T1), T_), por_acao(x("LL", T5) - r(T5) * x("AT", T6), T5))
        s["DCFOA"] = cresce(por_acao(fc(T_) - r(T_) * x("AT", T1), T_), por_acao(fc(T5) - r(T5) * x("AT", T6), T5))
        s["DGMAR"] = cresce(por_acao(x("LB", T_), T_), por_acao(x("LB", T5), T5))

        # --- QMJ: segurança
        b = np.asarray(beta, dtype=float)
        s["BAB"] = _sinal(b < CORTE_BETA, b)
        a1, a2, a3, a4 = COEFICIENTES_Z2
        em = (CONSTANTE_EM + a1 * _razao(x("AC", T_) - x("PC", T_), x("AT", T_)) + a2 * _razao(x("PL", T_) - x("CS", T_), x("AT", T_))
              + a3 * _razao(x("EBIT", T_), x("AT", T_)) + a4 * _razao(x("PL", T_), x("PT", T_)))
        s["EM_SCORE"] = _sinal(em >= CORTE_EM_SCORE, em)
        lucros = [x("LL", p) for p in range(T_ - ANOS_ESTABILIDADE + 1, T_ + 1)]
        prejuizos = np.sum([lucro < 0 for lucro in lucros], axis=0)
        s["ESTABILIDADE"] = _sinal(prejuizos <= MAX_PREJUIZOS, *lucros)

        # --- QMJ: payout (a definição alternativa de AFP, 2019)
        s["EISS"] = _sinal(emissao <= TOLERANCIA_EMISSAO, emissao)
        s["DISS"] = _sinal(x("DB", T_) <= x("DB", T1), x("DB", T_), x("DB", T1))
        anos5 = range(T_ - 4, T_ + 1)
        soma_lb = np.sum([x("LB", p) for p in anos5], axis=0)
        soma_ll = np.sum([x("LL", p) for p in anos5], axis=0)
        liquido = soma_ll - (x("PL", T_) - x("PL", T5))
        s["NPOP"] = _sinal((soma_lb > 0) & (liquido > 0), soma_lb, liquido)
    return s


# ---------------------------------------------------------------------------
# Avaliável, score e aprovada (seção 3.4 do METODO)
# ---------------------------------------------------------------------------


@dataclass
class Qualidade:
    """
    Por estratégia de `ESTRATEGIAS`: avaliável, score (NaN fora das avaliáveis) e aprovada, [T, K]; `n_calculaveis` (os
    indicadores calculáveis de cada componente, os sinais calculáveis do F-score e, no QMJ, os componentes calculáveis)
    e `componentes_qmj` (bits na ordem de `COMPONENTES_QMJ`) para a composição (nº247).
    """

    avaliavel: dict
    score: dict
    aprovada: dict
    n_calculaveis: dict = field(default_factory=dict)
    componentes_qmj: np.ndarray | None = None


def avaliar(sinais: dict, financeira: np.ndarray) -> Qualidade:
    """
    Com dado parcial (nº247), empresa a empresa e mês a mês:
    - componente do QMJ: a média simples dos seus indicadores calculáveis, com pelo menos `MINIMO_INDICADORES`;
      aprovado com a média > ½;
    - QMJ completo: a média simples das médias dos componentes calculáveis, com pelo menos `MINIMO_COMPONENTES`;
      aprovado com a média > ½;
    - F-score: com pelo menos `MINIMO_SINAIS_FSCORE` sinais calculáveis; aprovado com sinais aprovados ÷ calculáveis
      ≥ 8/9 (o F ≥ 8 de Piotroski com os 9; 8 de 8; 7 de 7); o score é essa fração.
    Bancos e seguradoras nunca são avaliáveis. `financeira`: [K] (estático) ou [T, K] (mês a mês: o `excluida` dos
    insumos, que exclui também a empresa sem exercício divulgado).
    """
    fin = np.asarray(financeira, dtype=bool)
    fin = fin[None, :] if fin.ndim == 1 else fin
    avaliavel, score, aprovada, n_calc = {}, {}, {}, {}
    for comp, nomes in SINAIS.items():
        m = np.stack([np.asarray(sinais[n], dtype=float) for n in nomes], axis=0)
        calc = np.isfinite(m).sum(axis=0)
        passa = np.nansum(m, axis=0)
        n_calc[comp] = calc
        if comp == "FSCORE":
            ok = (calc >= MINIMO_SINAIS_FSCORE) & ~fin
            aprovada[comp] = ok & (SINAIS_FSCORE * passa >= CORTE_FSCORE * calc)  # passa ÷ calc ≥ 8/9, em inteiros
        else:
            ok = (calc >= MINIMO_INDICADORES) & ~fin
            with np.errstate(invalid="ignore", divide="ignore"):
                aprovada[comp] = ok & (passa / np.where(calc > 0, calc, 1) > CORTE_MEDIA)
        with np.errstate(invalid="ignore", divide="ignore"):
            score[comp] = np.where(ok, passa / np.where(calc > 0, calc, 1), np.nan)
        avaliavel[comp] = ok
    medias = np.stack([score[c] for c in COMPONENTES_QMJ], axis=0)  # NaN onde o componente não é avaliável
    n_comp = np.isfinite(medias).sum(axis=0)
    ok = (n_comp >= MINIMO_COMPONENTES) & ~fin
    with np.errstate(invalid="ignore"):
        media = np.where(ok, np.nansum(medias, axis=0) / np.where(n_comp > 0, n_comp, 1), np.nan)
        aprovada["QMJ"] = ok & (media > CORTE_MEDIA)
    avaliavel["QMJ"], score["QMJ"], n_calc["QMJ"] = ok, media, n_comp
    bits = sum(np.isfinite(medias[j]).astype(int) << j for j in range(len(COMPONENTES_QMJ)))
    return Qualidade(avaliavel=avaliavel, score=score, aprovada=aprovada, n_calculaveis=n_calc, componentes_qmj=bits)
