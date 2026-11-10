"""
Valor justo por ação, empresa a empresa, do Estudo H (decisão nº224; métodos das nº197 e nº205, premissas da nº204,
cenários da nº206). Para cada (mês, ticker), seis métodos em três cenários (conservador, base, otimista), só onde a
matriz de aplicabilidade permite:

- núcleo: lucro residual com persistência (Ohlson), Gordon sobre proventos normalizados e DCF por value drivers em 2
  estágios (Koller, Goedhart & Wessels);
- referência e variantes reportadas: EPV (o DCF com g = 0), Bazin (D ÷ 6%) e o número de Graham (√(22,5·LPA·VPA)),
  esses dois com valor único.

Convenções (`cases/H_valor_justo/METODO.md`, seção 3):
- fundamentos normalizados pelos **exercícios anuais** (balanço de dezembro, 12 meses) da extração de demonstrativos,
  até os 5 últimos já divulgados na decisão, mínimo de 3 (nº216: o anual tem 97–99% de cobertura; o trimestral tem
  um buraco em 1998–1999); cada exercício em R$ do mês pelo IPCA já divulgado;
- termos reais: ke = juro real do mês + prêmio do cenário; g real. O lucro contábil é nominal: o lucro anormal usa o
  custo nominal do ano, (1 + ke)(1 + π_y) − 1, e o ROIC e o kd são trazidos a termos reais pela inflação do ano;
- balanço vigente (PL, dívida, minoritários): o de maior data entre os já divulgados (nº147);
- por ação na quantidade vigente da empresa (÷ ações por unit) e comparado com o preço bruto da classe (nº159);
- proventos em 5 blocos de 12 meses até o mês da decisão (data-ex), por ação na base de hoje, em R$ do mês; Gordon
  usa o JCP líquido do IR (nº188), Bazin o bruto.

Tudo é point-in-time: um exercício só entra depois da sua `DATA_DISPONIVEL` (a observada desde ~2011; antes, a
estimativa de 90/140 dias da nº143), e as premissas de mercado são as do mês (nº215).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import data_io, units

# ---------------------------------------------------------------------------
# Parâmetros congelados (nº224)
# ---------------------------------------------------------------------------

METODOS = ("LR", "GORDON", "DCF", "EPV", "BAZIN", "GRAHAM")
NUCLEO = ("LR", "GORDON", "DCF")
VALOR_UNICO = ("BAZIN", "GRAHAM")
ROTULOS = {"LR": "Lucro residual", "GORDON": "Gordon", "DCF": "DCF (value drivers)", "EPV": "EPV",
           "BAZIN": "Bazin", "GRAHAM": "Graham"}
CENARIOS_VJ = ("conservador", "base", "otimista")

JANELA_ANOS = 5  # exercícios na normalização (nº204)
MINIMO_ANOS = 3  # mínimo de exercícios para avaliar (nº204)
TETO_G_LONGO = 0.03  # teto do g de longo prazo (nº204 (d)); a série já vem com ele, o otimista o reaplica
DESLOCAMENTO_G_OTIMISTA = 0.005
TETO_G1 = 0.10  # teto do g do estágio 1 (nº204)
TETO_G1_OTIMISTA = 0.15  # 1,5 × o teto (nº206)
SPREAD_TETO_KD = 0.08  # kd entre o juro real e o juro real + 8 pp (nº204)
ALIQUOTA_FALTA = 0.34  # alíquota de IR na falta da efetiva (nº204)
ALIQUOTA_MAXIMA = 0.40
HORIZONTE_DCF = 10  # anos do estágio 1 (Koller et al.)
BAZIN_TAXA = 0.06
GRAHAM_CONSTANTE = 22.5
TETO_MARGEM = 0.90  # margem sobre V_cons ≤ 90% (o piso de 10× do E, nº44/nº179)
JANELA_GRAHAM = 3  # LPA médio de 3 anos (o investidor defensivo)
BLOCOS_PROVENTO = 5  # blocos de 12 meses
MINIMO_BLOCOS_PAGADORA = 3  # pagadora regular: provento em pelo menos 3 dos 5 blocos
SETOR_HOLDING = "Administração de empresas e empreendimentos"  # NAICS do cadastro (nº197)
FORMATO_BANCO = "Banco Bra"
FORMATO_SEGURADORA = "Insur Bra"


@dataclass(frozen=True)
class CenarioVJ:
    """Um cenário de valuation (nº206): deslocamento conjunto das premissas, nunca grade."""

    premio: float
    g_longo: str  # "zero" | "focus" | "focus+"
    fator_g1: float  # multiplica o g do estágio 1 já limitado ao teto
    teto_g1: float
    convergencia: int  # anos para o RONIC chegar ao WACC
    estatistica: str  # "p25" | "media" | "segundo_maior" (lucro anormal, margem EBIT)
    omega: float
    dividendo: str  # "minimo" | "media"


CENARIOS = {
    "conservador": CenarioVJ(0.06, "zero", 0.5, TETO_G1, 5, "p25", 0.42, "minimo"),
    "base": CenarioVJ(0.05, "focus", 1.0, TETO_G1, 10, "media", 0.62, "media"),
    "otimista": CenarioVJ(0.04, "focus+", 1.0, TETO_G1_OTIMISTA, 15, "segundo_maior", 0.82, "media"),
}


# ---------------------------------------------------------------------------
# As fórmulas (puras, sobre arrays; testadas contra casos de livro-texto)
# ---------------------------------------------------------------------------


def estatistica(valores: np.ndarray, tipo: str) -> np.ndarray:
    """A estatística do cenário sobre o último eixo, ignorando NaN: percentil 25, média ou o 2º maior."""
    v = np.asarray(valores, dtype=float)
    with np.errstate(invalid="ignore"), _sem_aviso():
        if tipo == "media":
            return np.nanmean(v, axis=-1)
        if tipo == "p25":
            return np.nanpercentile(v, 25, axis=-1)
        if tipo == "segundo_maior":
            ordenado = -np.sort(-np.where(np.isfinite(v), v, -np.inf), axis=-1)
            segundo = ordenado[..., 1] if v.shape[-1] > 1 else np.full(v.shape[:-1], -np.inf)
            return np.where(np.isfinite(segundo), segundo, np.nan)
        if tipo == "minimo":
            return np.nanmin(v, axis=-1)
    raise ValueError(f"estatística desconhecida: {tipo!r}")


class _sem_aviso:
    """Silencia o RuntimeWarning de fatia toda NaN (a aplicabilidade já exige o mínimo de valores)."""

    def __enter__(self):
        import warnings
        self._w = warnings.catch_warnings()
        self._w.__enter__()
        warnings.simplefilter("ignore", category=RuntimeWarning)

    def __exit__(self, *a):
        self._w.__exit__(*a)


def valor_lucro_residual(pl: np.ndarray, lucro_anormal: np.ndarray, ke: np.ndarray, omega: float) -> np.ndarray:
    """Ohlson (1995) sem a "outra informação": V = PL + ω/(1 + ke − ω) · xᵃ (em R$; por ação, divida por Q)."""
    return pl + omega / (1.0 + ke - omega) * lucro_anormal


def valor_gordon(dividendo: np.ndarray, ke: np.ndarray, g: np.ndarray) -> np.ndarray:
    """Gordon (1962): V = D·(1 + g)/(ke − g); NaN onde ke − g ≤ 0."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(ke - g > 0, dividendo * (1.0 + g) / (ke - g), np.nan)


def valor_bazin(dividendo: np.ndarray) -> np.ndarray:
    """Preço-teto de Bazin: V = D ÷ 6%."""
    return dividendo / BAZIN_TAXA


def valor_graham(lpa: np.ndarray, vpa: np.ndarray) -> np.ndarray:
    """Número de Graham: V = √(22,5 × LPA × VPA); NaN sem LPA e VPA positivos."""
    with np.errstate(invalid="ignore"):
        return np.where((lpa > 0) & (vpa > 0), np.sqrt(GRAHAM_CONSTANTE * lpa * vpa), np.nan)


def wacc(ke: np.ndarray, kd: np.ndarray, aliquota: np.ndarray, pl: np.ndarray, divida_bruta: np.ndarray) -> np.ndarray:
    """WACC com pesos contábeis (PL e dívida bruta do balanço vigente): ke·PL/(PL + DB) + kd·(1 − t)·DB/(PL + DB)."""
    with np.errstate(invalid="ignore", divide="ignore"):
        total = pl + divida_bruta
        return ke * pl / total + kd * (1.0 - aliquota) * divida_bruta / total


def valor_firma_dcf(nopat1: np.ndarray, g1: np.ndarray, g_longo: np.ndarray, ronic0: np.ndarray, custo: np.ndarray,
                    convergencia: int, horizonte: int = HORIZONTE_DCF) -> np.ndarray:
    """
    Valor da firma no DCF por value drivers em 2 estágios (nº205; Koller, Goedhart & Wessels), em termos reais:
    no ano t = 1…horizonte, gₜ = g₁ + (g_LP − g₁)·t/horizonte e RONICₜ = RONIC₀ + (WACC − RONIC₀)·min(t/T, 1);
    FCFₜ = NOPATₜ·(1 − gₜ/RONICₜ) e NOPATₜ₊₁ = NOPATₜ·(1 + gₜ); estágio 2 com RONIC = WACC, terminal = NOPAT₁₁ ÷ WACC
    (crescer com retorno igual ao custo não cria valor). Valor = Σ FCFₜ/(1 + WACC)ᵗ + terminal/(1 + WACC)^horizonte.
    """
    nopat = np.asarray(nopat1, dtype=float).copy()
    total = np.zeros_like(nopat)
    with np.errstate(invalid="ignore", divide="ignore"):
        for t in range(1, horizonte + 1):
            g_t = g1 + (g_longo - g1) * t / horizonte
            ronic_t = ronic0 + (custo - ronic0) * min(t / convergencia, 1.0)
            fcf = nopat * (1.0 - g_t / ronic_t)
            total = total + fcf / (1.0 + custo) ** t
            nopat = nopat * (1.0 + g_t)
        return total + nopat / custo / (1.0 + custo) ** horizonte


def valor_firma_epv(nopat1: np.ndarray, custo: np.ndarray) -> np.ndarray:
    """Earnings Power Value (Greenwald): NOPAT ÷ WACC — o DCF com g = 0."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return nopat1 / custo


def g_do_cenario(g_focus: np.ndarray, cenario: CenarioVJ) -> np.ndarray:
    """g de longo prazo do cenário: 0 no conservador, o Focus no base, o Focus + 0,5 pp (teto 3%) no otimista."""
    g_focus = np.asarray(g_focus, dtype=float)
    if cenario.g_longo == "zero":
        return np.zeros_like(g_focus)
    if cenario.g_longo == "focus":
        return g_focus
    return np.minimum(g_focus + DESLOCAMENTO_G_OTIMISTA, TETO_G_LONGO)


# ---------------------------------------------------------------------------
# Insumos point-in-time
# ---------------------------------------------------------------------------

CAMPOS_ANUAIS = ("LL", "PL", "EBIT", "REC", "IR", "LAIR", "DFIN", "MI", "DB", "DL")


@dataclass
class Insumos:
    """Matrizes [T meses, K tickers] (e [T, K, 5] na janela de exercícios), alinhadas a `periodos` × `tickers`."""

    periodos: list[str]
    tickers: list[str]
    preco: np.ndarray  # bruto do mês (NaN sem negócio)
    q: np.ndarray  # ações (÷ por unit) vigentes
    juro_real: np.ndarray  # [T]
    g_focus: np.ndarray  # [T]
    janela: dict  # campo -> [T, K, 5] em R$ do mês (LL, EBIT, REC...), "PL_ANT", "DB_ANT", "IC_ANT", "PI", "N_ANOS"
    vigente: dict  # "PL", "MI", "DB", "DL" -> [T, K]
    formato: np.ndarray  # [T, K] o do último exercício
    holding: np.ndarray  # [K] bool
    dividendo_liquido: np.ndarray  # [T, K, 5] blocos de 12 meses, R$ do mês por ação de hoje
    dividendo_bruto: np.ndarray
    beta: np.ndarray | None = None  # [T, K]
    extra: dict = field(default_factory=dict)


def _anuais(dem: pd.DataFrame, ifin: pd.DataFrame) -> pd.DataFrame:
    """Os exercícios anuais (balanço de dezembro) com os campos usados, por ticker e ano."""
    d = dem.merge(ifin, on=["TICKER", "DATA_BALANCO"], how="left")
    d = d[pd.to_datetime(d["DATA_BALANCO"]).dt.month == 12].copy()
    out = pd.DataFrame({
        "TICKER": d["TICKER"].astype(str), "ANO": pd.to_datetime(d["DATA_BALANCO"]).dt.year,
        "DISP": pd.to_datetime(d["DATA_DISPONIVEL"]),
        "LL": d["Net Income__12m"].fillna(d["Consol Net Inc__12m"]),
        "PL": d["Stock Eq Par"].fillna(d["Stock Eq Total"]),
        "EBIT": d["EBIT__12m"], "REC": d["Revenues__12m"],
        # IR + diferido = o total de IR e contribuição social da Economatica (InTx&SoCo); sem o diferido, só o corrente
        "IR": d["Income Tax__12m"] + d["DeInTa__12m"].fillna(0.0), "LAIR": d["Pretax Income__12m"],
        "DFIN": d["Financ Exp__12m"], "MI": d["MinInt"], "DB": d["TtDebtGr"], "DL": d["TtNetDebt"],
        "FORMATO": d["Format"].astype(str),
    })
    return out.dropna(subset=["DISP"]).sort_values(["TICKER", "ANO"]).drop_duplicates(["TICKER", "ANO"], keep="last")


COLUNAS_DEM = ["Format", "Net Income__12m", "Consol Net Inc__12m", "Stock Eq Par", "Stock Eq Total", "EBIT__12m",
               "Revenues__12m", "Income Tax__12m", "DeInTa__12m", "Pretax Income__12m", "Financ Exp__12m", "MinInt"]


def _ler_ifin() -> pd.DataFrame:
    df = pd.read_parquet(data_io._exigir(data_io.INDICADORES_FINANCEIROS_PATH), columns=["TICKER", "DATA_BALANCO", "TtDebtGr", "TtNetDebt"])
    df["TICKER"] = df["TICKER"].astype(str)
    return df


def _vigente(dem: pd.DataFrame, ifin: pd.DataFrame, tickers: list[str], decisoes: np.ndarray) -> dict:
    """[T, K] do balanço vigente (o de maior data entre os já divulgados, nº147): PL, MI, DB, DL."""
    d = dem.merge(ifin, on=["TICKER", "DATA_BALANCO"], how="left")
    d["PL"] = d["Stock Eq Par"].fillna(d["Stock Eq Total"])
    d["DATA_DISPONIVEL"] = pd.to_datetime(d["DATA_DISPONIVEL"])
    d["DATA_BALANCO"] = pd.to_datetime(d["DATA_BALANCO"])
    T, K = len(decisoes), len(tickers)
    saida = {c: np.full((T, K), np.nan) for c in ("PL", "MI", "DB", "DL")}
    pos = {t: k for k, t in enumerate(tickers)}
    dec = decisoes.astype("datetime64[ns]")
    for tk, g in d[d["TICKER"].isin(pos)].dropna(subset=["DATA_DISPONIVEL"]).groupby("TICKER"):
        g = g.sort_values(["DATA_DISPONIVEL", "DATA_BALANCO"])
        disp = g["DATA_DISPONIVEL"].to_numpy(dtype="datetime64[ns]")
        bal = g["DATA_BALANCO"].to_numpy(dtype="datetime64[ns]").astype(np.int64)
        # entre as linhas já divulgadas, a de maior DATA_BALANCO: argmax acumulado na ordem de divulgação
        melhor = np.zeros(len(bal), dtype=int)
        for i in range(1, len(bal)):
            melhor[i] = i if bal[i] >= bal[melhor[i - 1]] else melhor[i - 1]
        n_disp = np.searchsorted(disp, dec, side="left")  # divulgado estritamente antes da decisão
        ok = n_disp > 0
        linha = melhor[np.clip(n_disp - 1, 0, None)]
        k = pos[tk]
        for c, col in (("PL", "PL"), ("MI", "MinInt"), ("DB", "TtDebtGr"), ("DL", "TtNetDebt")):
            vals = g[col].to_numpy(dtype=float)
            saida[c][ok, k] = vals[linha[ok]]
    return saida


def _janela(anuais: pd.DataFrame, tickers: list[str], decisoes: np.ndarray, ipca: pd.Series, ref: list[str],
            campos: tuple = CAMPOS_ANUAIS, janela_anos: int = JANELA_ANOS) -> tuple:
    """
    A janela de até 5 exercícios por (mês, ticker): o último exercício y* já divulgado na decisão e os 4 anteriores, cada
    um só se já tinha sido divulgado (`DATA_DISPONIVEL` < decisão: um exercício reapresentado depois fica de fora até a
    data dele, sem atrasar a janela). Devolve os campos [T, K, 5] em R$ do mês (índice do IPCA do mês de referência ÷ índice de dezembro do
    exercício), os do exercício anterior (PL, DB, capital investido) na mesma moeda, a inflação de cada ano e o formato
    do último exercício. `campos` e `janela_anos` (padrão: os do H) servem a outros estudos que leem os mesmos
    exercícios (o J, com mais campos e 7 exercícios); os campos "PL", "DB", "DL" e "MI" ganham também o `_ANT`.
    """
    T, K = len(decisoes), len(tickers)
    pos = {t: k for k, t in enumerate(tickers)}
    a = anuais[anuais["TICKER"].isin(pos)]
    ano0 = int(a["ANO"].min()) - 1 if len(a) else 1990
    ano1 = int(a["ANO"].max()) if len(a) else 1990
    Y = ano1 - ano0 + 1
    tab = {c: np.full((K, Y), np.nan) for c in campos}
    disp = np.full((K, Y), np.datetime64("NaT"), dtype="datetime64[ns]")
    formato = np.full((K, Y), "", dtype=object)
    k_idx = a["TICKER"].map(pos).to_numpy()
    y_idx = a["ANO"].to_numpy() - ano0
    for c in campos:
        tab[c][k_idx, y_idx] = a[c].to_numpy(dtype=float)
    disp[k_idx, y_idx] = a["DISP"].to_numpy(dtype="datetime64[ns]")
    formato[k_idx, y_idx] = a["FORMATO"].to_numpy()
    existe = ~np.isnat(disp)

    # o último exercício já divulgado na decisão: na ordem de divulgação, o maior ano entre os divulgados até a data
    disp_i = np.where(existe, disp.astype(np.int64), np.iinfo(np.int64).max)
    dec = decisoes.astype("datetime64[ns]").astype(np.int64)
    ultimo = np.full((T, K), -1, dtype=int)
    for k in range(K):
        validos = np.flatnonzero(existe[k])
        if not len(validos):
            continue
        ordem = np.argsort(disp_i[k, validos], kind="stable")
        datas = disp_i[k, validos][ordem]
        maior_ano = np.maximum.accumulate(validos[ordem])
        n = np.searchsorted(datas, dec, side="left")  # divulgados estritamente antes da decisão
        ultimo[:, k] = np.where(n > 0, maior_ano[np.clip(n - 1, 0, None)], -1)

    # IPCA: índice de dezembro de cada ano e o do mês de referência de cada decisão
    idx_ipca = ipca.copy()
    dez = np.array([idx_ipca.get(f"{ano0 + y}-12", np.nan) for y in range(Y)], dtype=float)
    dez_ant = np.array([idx_ipca.get(f"{ano0 + y - 1}-12", np.nan) for y in range(Y)], dtype=float)
    i_ref = np.array([idx_ipca.get(m, np.nan) for m in ref], dtype=float)

    anos = ultimo[:, :, None] - (janela_anos - 1) + np.arange(janela_anos)[None, None, :]  # [T, K, janela]
    valido = (ultimo[:, :, None] >= 0) & (anos >= 0)
    anos_c = np.clip(anos, 0, Y - 1)
    kk = np.broadcast_to(np.arange(K)[None, :, None], anos.shape)
    janela = {}
    f = i_ref[:, None, None] / dez[anos_c]  # R$ de dez/y -> R$ do mês
    f_ant = i_ref[:, None, None] / dez[np.clip(anos_c - 1, 0, None)]
    # cada exercício (e o anterior, de onde vêm o PL e o capital de abertura) só entra se já tinha sido divulgado
    publico = disp_i[kk, anos_c] < dec[:, None, None]
    anos_ant = np.clip(anos_c - 1, 0, None)
    publico_ant = disp_i[kk, anos_ant] < dec[:, None, None]
    existe_j = valido & existe[kk, anos_c] & publico
    for c in campos:
        v = tab[c][kk, anos_c]
        janela[c] = np.where(existe_j, v, np.nan)
        janela[c + "_R"] = janela[c] * f if c not in ("IR", "LAIR") else janela[c]
    ant_ok = valido & (anos_c >= 1) & existe[kk, anos_ant] & publico_ant
    for c in [c for c in ("PL", "DB", "DL", "MI") if c in tab]:
        janela[c + "_ANT"] = np.where(ant_ok, tab[c][kk, np.clip(anos_c - 1, 0, None)], np.nan)
    janela["F"] = np.where(existe_j, f, np.nan)
    janela["F_ANT"] = np.where(ant_ok, f_ant, np.nan)
    janela["PI"] = np.where(valido, dez[anos_c] / dez_ant[anos_c] - 1.0, np.nan)
    janela["N_ANOS"] = existe_j.sum(axis=2)
    janela["ANO_FINAL"] = np.where(ultimo >= 0, ano0 + ultimo, -1)  # o exercício y* (diagnóstico: idade da janela)
    form = np.where(ultimo >= 0, formato[np.arange(K)[None, :], np.clip(ultimo, 0, None)], "")
    return janela, form


def _blocos_proventos(mercado, meses: list[str], ipca_por_mes: pd.Series, ref: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """
    Proventos em dinheiro (data-ex) por ação, em 5 blocos de 12 meses até cada mês de `meses`, na base de ações do mês
    e em R$ do mês: cada provento é levado à base da série EX_DIVIDENDO (nº159; pela razão do dia da data-com, nº298) e
    deflacionado pelo IPCA do mês anterior ao da data-ex (o último divulgado no fim daquele mês); no fim, volta à base de
    ações do mês da decisão. A razão EX/BRUTO inclui a cisão e a subscrição, além dos eventos de quantidade: o provento
    anterior a uma cisão é reduzido pela fração de valor que ficou na empresa (a convenção da série, nº298, A3-02).
    Devolve (líquido do IR do JCP, bruto), [T, K, 5], bloco 4 = os 12 meses até o mês.
    """
    from .portfolio import razao_base_ajustada

    razao = razao_base_ajustada(mercado)  # [Tm, K] EX/BRUTO
    mm = pd.PeriodIndex(mercado.meses, freq="M")
    i_ant = np.array([ipca_por_mes.get(str(p - 1), np.nan) for p in mm], dtype=float)
    saida = []
    pos_mes = {m: i for i, m in enumerate(mercado.meses)}
    t_dec = np.array([pos_mes[m] for m in meses])
    i_ref = np.array([ipca_por_mes.get(m, np.nan) for m in ref], dtype=float)
    for prov in (mercado.provento_ex, mercado.provento_ex_bruto):
        x = np.nan_to_num(prov * np.nan_to_num(razao, nan=0.0) / i_ant[:, None], nan=0.0)
        # cada bloco é a soma direta dos seus 12 meses (soma12[i] = x[i] + ... + x[i + 11]): a diferença de duas somas
        # acumuladas desde 1986 perdia ~6 dígitos e fazia o bloco depender do nível retroativo da série (nº298, A1-06)
        soma12 = np.lib.stride_tricks.sliding_window_view(x, 12, axis=0).sum(axis=-1)
        blocos = np.full((len(meses), x.shape[1], BLOCOS_PROVENTO), np.nan)
        for j in range(BLOCOS_PROVENTO):
            fim = t_dec - 12 * (BLOCOS_PROVENTO - 1 - j) + 1
            ini = fim - 12
            ok = (ini >= 0) & (ini < len(soma12))
            soma = np.where(ok[:, None], soma12[np.clip(ini, 0, len(soma12) - 1)], np.nan)
            blocos[:, :, j] = soma
        with np.errstate(invalid="ignore", divide="ignore"):
            blocos = blocos * i_ref[:, None, None] / razao[t_dec][:, :, None]
        saida.append(blocos)
    return saida[0], saida[1]


def quantidade_ja_divulgada(base: pd.DataFrame, premissas: pd.DataFrame, pregoes: pd.Series | None) -> pd.DataFrame:
    """
    As linhas da base final cuja quantidade vigente (`QTD__QTD_ACOES_VIGENTE`) já tinha sido divulgada na decisão do mês
    (`QTD__DATA_DISPONIVEL` estritamente antes do último pregão, `datas_de_decisao`). A base alinha a quantidade pela
    `DATA_DECISAO` dela, que desde a nº239 é o último pregão: a guarda (da nº235, quando ela caía depois do pregão em
    8 feriados e em todo dezembro) não tira mais nenhuma linha da base atual. Sem a coluna de divulgação, a base volta
    inteira.
    """
    if "QTD__DATA_DISPONIVEL" not in base.columns:
        return base
    meses = sorted(base["MES"].unique())
    decisao = pd.Series(datas_de_decisao(meses, base, premissas, pregoes), index=meses)
    disp = pd.to_datetime(base["QTD__DATA_DISPONIVEL"])
    depois = disp.notna() & (disp >= pd.to_datetime(base["MES"].map(decisao)))
    return base[~depois.to_numpy()]


def _quantidade(base: pd.DataFrame, mercado, tickers: list[str], meses: list[str]) -> np.ndarray:
    """
    Ações vigentes por (mês, ticker), ÷ ações por unit. Nos meses em que o ticker está na base final, a
    `QTD__QTD_ACOES_VIGENTE` dela (já divulgada na decisão: `quantidade_ja_divulgada`); fora (empresa que saiu do
    universo, ou quantidade divulgada só depois do último pregão), a última conhecida levada pelos eventos estruturais
    do mês até a data (Q ÷ (EX/BRUTO) não muda sem emissão: a série EX_DIVIDENDO é reescrita pelo evento).
    """
    from .portfolio import razao_base_ajustada

    q = base.pivot_table(index="MES", columns="TICKER_ECONOMATICA", values="QTD__QTD_ACOES_VIGENTE", aggfunc="last")
    q = q.reindex(index=mercado.meses, columns=tickers).to_numpy(dtype=float)
    q = q / units.acoes_por_ticker(pd.Series(tickers)).astype(float)[None, :]
    razao = razao_base_ajustada(mercado)
    with np.errstate(invalid="ignore", divide="ignore"):
        q_ex = pd.DataFrame(np.where(q > 0, q / razao, np.nan)).ffill().to_numpy() * razao
    pos = [mercado.meses.index(m) for m in meses]
    return q_ex[pos]


def ultimo_pregao_por_mes() -> pd.Series:
    """O último pregão da B3 em cada mês ("AAAA-MM" -> data): o último dia com o Ibovespa (o mesmo calendário do COTAHIST)."""
    dias = pd.DatetimeIndex(data_io.load_ibovespa_diario().dropna().index)
    return pd.Series(dias, index=dias).groupby(dias.strftime("%Y-%m")).max()


def datas_de_decisao(meses: list[str], base: pd.DataFrame, premissas: pd.DataFrame,
                     pregoes: pd.Series | None = None) -> np.ndarray:
    """
    A data de decisão de cada mês: o fechamento do último pregão da B3 no mês (`pregoes`, de `ultimo_pregao_por_mes`);
    na falta dele, a `data_decisao` das premissas de mercado e, por fim, a `DATA_DECISAO` da base final. Desde a nº239
    as três são o último pregão (antes, a da base final caía depois dele em 8 feriados da B3 e a das premissas em todo
    dezembro, nº235). Um exercício só entra se divulgado estritamente antes dessa data.
    """
    decisao_base = base.drop_duplicates("MES").set_index("MES")["DATA_DECISAO"]
    saida = []
    for m in meses:
        candidatas = (pregoes.get(m) if pregoes is not None else None,
                      premissas["data_decisao"].get(m) if m in premissas.index else None, decisao_base.get(m))
        saida.append(next(pd.Timestamp(d) for d in candidatas if d is not None and pd.notna(d)))
    return np.array(saida, dtype="datetime64[ns]")


def preparar_insumos(mercado, tickers: list[str], meses: list[str], base: pd.DataFrame, com_beta: bool = True) -> Insumos:
    """
    Lê tudo o que os métodos usam e alinha a `meses` × `tickers` (os do mercado do estudo). `base`: a base final com
    `MES`, `TICKER_ECONOMATICA`, `DATA_DECISAO`, `QTD__QTD_ACOES_VIGENTE` e `QTD__DATA_DISPONIVEL` (a quantidade só
    vale depois de divulgada; sem a coluna, a quantidade vigente da base final como está).
    """
    premissas = data_io.load_premissas_mercado()
    falta = [m for m in meses if m not in premissas.index or pd.isna(premissas.loc[m, "juro_real_10a"])]
    if falta:
        raise ValueError(f"premissas de mercado sem juro real em {falta[:3]}… — rode o notebook das séries macro")
    pregoes = ultimo_pregao_por_mes()
    decisoes = datas_de_decisao(meses, base, premissas, pregoes)
    ref = [str(premissas.loc[m, "ipca_mes_ref_divulgado"]) for m in meses]
    ipca = premissas["ipca_indice"]

    dem = data_io.load_demonstrativos(COLUNAS_DEM)
    dem = dem[dem["TICKER"].isin(set(tickers))]
    ifin = _ler_ifin()
    ifin = ifin[ifin["TICKER"].isin(set(tickers))]
    janela, formato = _janela(_anuais(dem, ifin), tickers, decisoes, ipca, ref)
    vig = _vigente(dem, ifin, tickers, decisoes)
    liq, bru = _blocos_proventos(mercado, meses, ipca, ref)
    cad = data_io.load_cadastrais().drop_duplicates("TICKER").set_index("TICKER")
    holding = np.array([cad["SETOR_NAICS"].get(t, "") == SETOR_HOLDING for t in tickers], dtype=bool)
    pos = [mercado.meses.index(m) for m in meses]
    beta = None
    if com_beta:
        b = data_io.load_beta_mensal()
        beta = b.pivot_table(index="MES", columns="TICKER", values="BETA", aggfunc="last").reindex(
            index=meses, columns=tickers).to_numpy(dtype=float)
    return Insumos(
        periodos=list(meses), tickers=list(tickers), preco=mercado.bruto[pos],
        q=_quantidade(quantidade_ja_divulgada(base, premissas, pregoes), mercado, tickers, meses),
        juro_real=premissas.loc[meses, "juro_real_10a"].to_numpy(dtype=float),
        g_focus=premissas.loc[meses, "g_longo_prazo"].to_numpy(dtype=float),
        janela=janela, vigente=vig, formato=formato, holding=holding, dividendo_liquido=liq, dividendo_bruto=bru,
        beta=beta, extra={"origem_juro_real": premissas.loc[meses, "origem_juro_real"].to_numpy(), "decisoes": decisoes},
    )


# ---------------------------------------------------------------------------
# Os seis métodos nos três cenários, com a matriz de aplicabilidade
# ---------------------------------------------------------------------------


@dataclass
class ValoresJustos:
    """Por método: V em R$ por ação [T, K] em cada cenário e se o método se aplica (matriz, seção 3.7 do METODO)."""

    periodos: list[str]
    tickers: list[str]
    preco: np.ndarray
    valores: dict  # metodo -> {"conservador": [T, K], "base": ..., "otimista": ...}
    aplicavel: dict  # metodo -> [T, K] bool

    def margem(self, metodo: str) -> np.ndarray:
        """1 − P/V_cons onde o método se aplica e há preço; NaN no resto."""
        v = self.valores[metodo]["conservador"]
        with np.errstate(invalid="ignore", divide="ignore"):
            m = 1.0 - self.preco / v
        return np.where(self.aplicavel[metodo] & (self.preco > 0), m, np.nan)

    def candidata(self, metodo: str) -> np.ndarray:
        """P < V_cons e margem ≤ 90% (nº224): a regra de compra, sem o universo."""
        m = self.margem(metodo)
        return np.isfinite(m) & (m > 0) & (m <= TETO_MARGEM)

    def largura(self, metodo: str) -> np.ndarray:
        """(V_otim − V_cons) ÷ V_base: reportada, sem limite no H (nº224)."""
        v = self.valores[metodo]
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(self.aplicavel[metodo], (v["otimista"] - v["conservador"]) / v["base"], np.nan)

    def em_ordem(self, metodo: str) -> np.ndarray:
        """
        Os 3 cenários do método em ordem no mês, V_cons ≤ V_base ≤ V_otim, onde ele se aplica (nº230, ponto 4): a regra
        de ordem do I, e o filtro de compra do H_ord (nº232). Fora da matriz, False.
        """
        v = self.valores[metodo]
        with np.errstate(invalid="ignore"):
            return self.aplicavel[metodo] & (v["conservador"] <= v["base"]) & (v["base"] <= v["otimista"])


def _ke(ins: Insumos, premio: float, beta: bool) -> np.ndarray:
    """ke real [T, K]: juro real + prêmio; na sensibilidade, juro real + β_Blume·prêmio (β = 1 sem beta)."""
    r = ins.juro_real[:, None] * np.ones((1, len(ins.tickers)))
    if not beta:
        return r + premio
    b = ins.beta if ins.beta is not None else np.full(r.shape, np.nan)
    blume = np.where(np.isfinite(b), 2.0 / 3.0 * b + 1.0 / 3.0, 1.0)
    return r + blume * premio


def calcular(ins: Insumos, metodos=METODOS, beta: bool = False) -> ValoresJustos:
    """Os métodos pedidos nos 3 cenários. `beta`: a sensibilidade única (ke com o beta de Blume, nº224)."""
    j, vig = ins.janela, ins.vigente
    T, K = ins.preco.shape
    q = np.where(ins.q > 0, ins.q, np.nan)
    pl_vig = vig["PL"]
    n_anos = j["N_ANOS"]
    base_ok = (n_anos >= MINIMO_ANOS) & (pl_vig > 0) & np.isfinite(q)
    banco = ins.formato == FORMATO_BANCO
    seguradora = ins.formato == FORMATO_SEGURADORA
    holding = np.broadcast_to(ins.holding[None, :], (T, K))
    with _sem_aviso():
        ll_norm = np.nanmean(j["LL_R"], axis=2)
    pagadora = (np.nan_to_num(ins.dividendo_liquido, nan=0.0) > 0).sum(axis=2) >= MINIMO_BLOCOS_PAGADORA
    sem_prejuizo = ll_norm > 0

    # DCF/EPV: margem EBIT, alíquota, RONIC₀, kd, capital investido, g do estágio 1
    with np.errstate(invalid="ignore", divide="ignore"):
        margem_y = np.where(j["REC"] > 0, j["EBIT"] / j["REC"], np.nan)
        aliq_y = np.where(j["LAIR"] > 0, np.clip(j["IR"] / j["LAIR"], 0.0, ALIQUOTA_MAXIMA), np.nan)
    with _sem_aviso():
        aliquota = np.nanmean(aliq_y, axis=2)
    aliquota = np.where(np.isfinite(aliquota), aliquota, ALIQUOTA_FALTA)
    rec_real = j["REC_R"]
    ultimo_rec = _ultimo_valido(rec_real)
    with np.errstate(invalid="ignore", divide="ignore"):
        ic_ant = j["PL_ANT"] + j["DL_ANT"] + np.nan_to_num(j["MI_ANT"], nan=0.0)  # minoritário ausente = 0
        roic_y = np.where(ic_ant > 0, (1.0 + j["EBIT"] * (1.0 - aliquota[:, :, None]) / ic_ant) / (1.0 + j["PI"]) - 1.0, np.nan)
        db_medio = np.where(np.isfinite(j["DB_ANT"]), (j["DB"] + j["DB_ANT"]) / 2.0, j["DB"])
        kd_nom = np.where(db_medio > 0, np.abs(j["DFIN"]) / db_medio, np.nan)
        kd_real_y = (1.0 + kd_nom) / (1.0 + j["PI"]) - 1.0
    with _sem_aviso():
        ronic0 = np.where((np.isfinite(roic_y).sum(axis=2) >= MINIMO_ANOS), np.nanmean(roic_y, axis=2), np.nan)
        kd_real = np.nanmean(kd_real_y, axis=2)
    r = ins.juro_real[:, None]
    kd = np.clip(np.where(np.isfinite(kd_real), kd_real, r + SPREAD_TETO_KD), r, r + SPREAD_TETO_KD)
    g1_hist = _cagr_janela(rec_real)
    capital_vig = pl_vig + vig["DL"] + np.nan_to_num(vig["MI"], nan=0.0)
    n_margem = np.isfinite(margem_y).sum(axis=2)
    nao_fin = ~(banco | seguradora | holding)
    dcf_ok = (base_ok & nao_fin & (n_margem >= MINIMO_ANOS) & np.isfinite(ronic0) & (ronic0 > 0) & (capital_vig > 0)
              & np.isfinite(vig["DB"]) & np.isfinite(vig["DL"]) & np.isfinite(ultimo_rec))
    mi_vig = np.nan_to_num(vig["MI"], nan=0.0)

    valores, aplicavel = {}, {}
    for metodo in metodos:
        valores[metodo] = {}
        for nome, c in CENARIOS.items():
            ke = _ke(ins, c.premio, beta)
            g_lp = g_do_cenario(ins.g_focus, c)[:, None] * np.ones((1, K))
            if metodo == "LR":
                knom = (1.0 + ke[:, :, None]) * (1.0 + j["PI"]) - 1.0
                xa = (j["LL"] - knom * j["PL_ANT"]) * j["F"]
                xa = np.where(np.isfinite(j["F_ANT"]), xa, np.nan)
                ok_xa = np.isfinite(xa).sum(axis=2) >= MINIMO_ANOS
                v = valor_lucro_residual(pl_vig, estatistica(xa, c.estatistica), ke, c.omega) / q
                v = np.where(ok_xa, v, np.nan)
            elif metodo == "GORDON":
                d = estatistica(ins.dividendo_liquido, c.dividendo)
                v = valor_gordon(d, ke, g_lp)
            elif metodo == "BAZIN":
                v = valor_bazin(estatistica(ins.dividendo_bruto, "media"))
            elif metodo == "GRAHAM":
                with _sem_aviso():
                    ultimos = j["LL_R"][:, :, -JANELA_GRAHAM:]
                    lpa3 = np.where(np.isfinite(ultimos).sum(axis=2) == JANELA_GRAHAM, np.nanmean(ultimos, axis=2), np.nan) / q
                v = valor_graham(lpa3, pl_vig / q)
            else:  # DCF, EPV
                ebit_norm = estatistica(margem_y, c.estatistica) * ultimo_rec
                nopat1 = ebit_norm * (1.0 - aliquota)
                custo = wacc(ke, kd, aliquota, pl_vig, vig["DB"])
                if metodo == "EPV":
                    firma = valor_firma_epv(nopat1, custo)
                else:
                    g1 = np.minimum(np.maximum(g1_hist, 0.0), c.teto_g1) * c.fator_g1
                    firma = valor_firma_dcf(nopat1, g1, g_lp, ronic0, custo, c.convergencia)
                v = np.where(nopat1 > 0, (firma - vig["DL"] - mi_vig) / q, np.nan)
            valores[metodo][nome] = v
        # matriz de aplicabilidade (seção 3.7); o cenário conservador precisa de V > 0
        if metodo == "LR":
            ok = base_ok
        elif metodo == "GORDON":
            ok = base_ok & pagadora & sem_prejuizo
        elif metodo == "BAZIN":
            ok = base_ok & pagadora & sem_prejuizo
        elif metodo == "GRAHAM":
            ok = base_ok & sem_prejuizo
        else:
            ok = dcf_ok
        ok = ok & np.isfinite(valores[metodo]["conservador"]) & (valores[metodo]["conservador"] > 0)
        for nome in CENARIOS_VJ:
            valores[metodo][nome] = np.where(ok, valores[metodo][nome], np.nan)
        aplicavel[metodo] = ok & np.isfinite(valores[metodo]["base"]) & np.isfinite(valores[metodo]["otimista"])
    return ValoresJustos(periodos=ins.periodos, tickers=ins.tickers, preco=ins.preco, valores=valores, aplicavel=aplicavel)


def _ultimo_valido(v: np.ndarray) -> np.ndarray:
    """O valor do exercício mais recente com dado, no último eixo."""
    finito = np.isfinite(v)
    idx = np.where(finito.any(axis=-1), v.shape[-1] - 1 - np.argmax(finito[..., ::-1], axis=-1), -1)
    out = np.take_along_axis(v, np.clip(idx, 0, None)[..., None], axis=-1)[..., 0]
    return np.where(idx >= 0, out, np.nan)


def _cagr_janela(v: np.ndarray) -> np.ndarray:
    """CAGR entre o 1º e o último exercício com dado (≥ 3 exercícios), no último eixo; NaN com valor ≤ 0."""
    finito = np.isfinite(v) & (v > 0)
    n = v.shape[-1]
    primeiro = np.argmax(finito, axis=-1)
    ultimo = n - 1 - np.argmax(finito[..., ::-1], axis=-1)
    a = np.take_along_axis(v, primeiro[..., None], axis=-1)[..., 0]
    b = np.take_along_axis(v, ultimo[..., None], axis=-1)[..., 0]
    anos = ultimo - primeiro
    with np.errstate(invalid="ignore", divide="ignore"):
        g = (b / a) ** (1.0 / anos) - 1.0
    return np.where((finito.sum(axis=-1) >= MINIMO_ANOS) & (anos > 0), g, np.nan)


# ---------------------------------------------------------------------------
# O valor justo combinado do Estudo I (nº230)
# ---------------------------------------------------------------------------

MINIMO_METODOS = 2  # nº230, ponto 2: a divergência só se mede com pelo menos 2 métodos; com 1 seria o H
LIMITE_DIVERGENCIA = 3.0  # nº230, ponto 5: máximo ÷ mínimo dos V_base ≤ 3 (máx − mín ≤ (máx + mín)/2)
LIMITE_LARGURA = 1.0  # nº230, ponto 5 (nº224, ponto 19): (V_otim,I − V_cons,I) ÷ V_base,I ≤ 1
SELECOES = ("com_confianca", "sem_confianca")  # nº230, pontos 6 e 7: a principal e a variante sem D e L


@dataclass
class ValorCombinado:
    """
    O valor justo do I por (mês, ticker), [T, K], alinhado ao `ValoresJustos` de onde vem (nº230):
    - `k`: os métodos do núcleo aplicáveis (a matriz do H), 0 a 3; `avaliavel`: k ≥ `minimo`;
    - `valores[cenário]`: a mediana dos V daquele cenário entre os métodos aplicáveis (NaN onde não avaliável);
    - `em_ordem`: avaliável e todo método aplicável com V_cons ≤ V_base ≤ V_otim (método fora da matriz não conta);
    - `divergencia`: D = máximo ÷ mínimo dos V_base aplicáveis (∞ com algum V_base ≤ 0; NaN onde não avaliável);
    - `largura`: L = (V_otim,I − V_cons,I) ÷ V_base,I (∞ com V_base,I ≤ 0; NaN onde não avaliável).
    Tudo é função só do próprio mês: nenhuma conta mistura meses.
    """

    periodos: list[str]
    tickers: list[str]
    preco: np.ndarray
    metodos: tuple
    aplicavel: dict  # método -> [T, K] bool
    k: np.ndarray
    avaliavel: np.ndarray
    em_ordem: np.ndarray
    valores: dict  # cenário -> [T, K]
    divergencia: np.ndarray
    largura: np.ndarray
    limite_divergencia: float = LIMITE_DIVERGENCIA
    limite_largura: float = LIMITE_LARGURA

    def grupo(self, confianca: bool) -> np.ndarray:
        """
        O grupo elegível (seção 3.5 do `METODO.md` do I): sem confiança, avaliável e em ordem; com confiança, também
        D ≤ limite e L ≤ limite. É onde a variante pode comprar e onde a `CX` dela sorteia (sem o universo).
        """
        g = self.em_ordem.copy()
        if confianca:
            with np.errstate(invalid="ignore"):
                g &= (self.divergencia <= self.limite_divergencia) & (self.largura <= self.limite_largura)
        return g

    def margem(self) -> np.ndarray:
        """1 − P/V_cons,I onde avaliável e com preço; NaN no resto."""
        with np.errstate(invalid="ignore", divide="ignore"):
            m = 1.0 - self.preco / self.valores["conservador"]
        return np.where(self.avaliavel & (self.preco > 0), m, np.nan)

    def candidata(self, confianca: bool) -> np.ndarray:
        """A regra de compra do I, sem o universo: no grupo, P < V_cons,I e margem ≤ 90%."""
        m = self.margem()
        with np.errstate(invalid="ignore"):
            return self.grupo(confianca) & np.isfinite(m) & (m > 0) & (m <= TETO_MARGEM)


def combinar(vj: ValoresJustos, metodos=NUCLEO, minimo: int = MINIMO_METODOS, limite_divergencia: float = LIMITE_DIVERGENCIA,
             limite_largura: float = LIMITE_LARGURA) -> ValorCombinado:
    """
    O valor justo combinado (nº230): em cada cenário, a mediana dos V dos métodos de `metodos` aplicáveis no mês (a
    matriz do H, `ValoresJustos.aplicavel`, nunca só o valor finito); com 2 métodos é a média. Os arrays de `vj` não são
    alterados (o núcleo do H e o H_ord rodam sobre eles).
    """
    metodos = tuple(metodos)
    aplic = np.stack([np.asarray(vj.aplicavel[m], dtype=bool) for m in metodos])  # [M, T, K]
    k = aplic.sum(axis=0).astype(int)
    avaliavel = k >= int(minimo)
    ordem_metodo = np.stack([vj.em_ordem(m) for m in metodos])
    # todo método aplicável em ordem: ∀m (não aplicável ou em ordem) — o método fora da matriz não tira a empresa
    em_ordem = avaliavel & np.all(~aplic | ordem_metodo, axis=0)
    valores = {}
    for c in CENARIOS_VJ:
        v = np.stack([np.where(a, vj.valores[m][c], np.nan) for m, a in zip(metodos, aplic)])
        with _sem_aviso():
            med = np.nanmedian(v, axis=0)  # mediana entre os métodos (eixo 0), mês a mês
        valores[c] = np.where(avaliavel, med, np.nan)
    v_base = np.stack([np.where(a, vj.valores[m]["base"], np.nan) for m, a in zip(metodos, aplic)])
    with _sem_aviso(), np.errstate(invalid="ignore", divide="ignore"):
        maximo, minimo_vb = np.nanmax(v_base, axis=0), np.nanmin(v_base, axis=0)
        divergencia = np.where(minimo_vb > 0, maximo / minimo_vb, np.inf)  # algum V_base ≤ 0: D = ∞
        vb = valores["base"]
        largura = np.where(vb > 0, (valores["otimista"] - valores["conservador"]) / vb, np.inf)
    return ValorCombinado(
        periodos=list(vj.periodos), tickers=list(vj.tickers), preco=vj.preco, metodos=metodos,
        aplicavel={m: a for m, a in zip(metodos, aplic)}, k=k, avaliavel=avaliavel, em_ordem=em_ordem, valores=valores,
        divergencia=np.where(avaliavel, divergencia, np.nan), largura=np.where(avaliavel, largura, np.nan),
        limite_divergencia=float(limite_divergencia), limite_largura=float(limite_largura))
