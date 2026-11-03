"""
Auditoria de vieses do Estudo S (agente V3; `cases/S_poder_do_sinal/METODO.md`, nº287–nº288), feita por quem não
escreveu o código. As perturbações do mundo depois de uma data vêm da auditoria do K (`test_vieses_k._perturbar`, que
reúne as do I e do J: cotações, proventos, demonstrativos, indicadores financeiros, quantidade, premissas de mercado,
β, CDI diário e data de decisão), importadas, não copiadas; as métricas do E acrescentam a base final, o lucro de um ano
antes e o CDI anualizado, e o universo é refeito com a base final e o volume cortados em t. Quatro grupos:

1. dado do futuro: com tudo depois de t trocado, até t ficam bit a bit os 6 sinais auditados (P/L, EV/EBITDA, margem do
   DCF, margem do I, QMJ e F-score), o universo, a elegibilidade (`sinal.elegiveis`), os quintis
   (`sinal.quintis_painel`) e o retorno da posição (`sinal.retorno_posicao`, nas duas saídas), e até t − 1 o retorno de
   cada quintil e o IC de 1 mês; depois de t, cada um muda (o teste tem poder);
2. sobrevivente: membros de quintil cujo papel sai por (b) ou (c) nos 12 meses seguintes ficam na conta — retorno de 12
   meses finito, 0 no mês da saída e CDI depois; com a perda total, −1 na (c);
3. alinhamento: a linha t do retorno dos quintis só lê G[t + 1], e a do retorno de h meses só G[t + 1..t + h]
   (sintético e real);
4. Newey-West: `sinal.erro_padrao_hac_faltante` sem mês faltante é o HAC do `statsmodels` com o núcleo de Bartlett
   1 − l/(L + 1) e a divisão por T, sem correção de graus de liberdade.

Cada grupo mostra que uma mutação deliberada — uma cópia local, dentro do teste, da conta do `engine.sinal` com o erro
(o dado de t + 1 no sinal, o preço de t + 1 na margem, G[t] no lugar de G[t + 1], o morto fora da conta, outro peso de
Bartlett) — é pega pela mesma asserção. Nada no repositório é mudado.

R3 (nº288): nenhum teste lê `results/`, nem imprime ou asserta retorno, spread, IC, p ou veredito do dado real; as
asserções com dado real comparam matrizes bit a bit, finitude e a estrutura da saída (0, −1, o CDI), e as mensagens
nomeiam sinais, meses e tickers, nunca valores. Os testes com dado (`dados`) carregam o contexto uma vez por módulo.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import test_vieses_i as vi
import test_vieses_k as vk
from engine import (benchmarks, config, data_io, deslistagem, estudo, qualidade, robustez, sinal, universe, valor_justo,
                    valuation)
from test_point_in_time_decisao import _recorte
from test_vieses_j import _iguais

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_S = RAIZ / "cases" / "S_poder_do_sinal" / "config.yaml"
SINAIS = ("P_L", "EV_EBITDA", "H_DCF", "I_CONS", "QMJ", "FSCORE")  # um subconjunto de cada fonte do Contexto
DATAS_CORTE = ("2008-12", "2018-06")
HORIZONTE = 12
B, C = deslistagem.OUTRA_CLASSE, deslistagem.DESLISTADO


# ---------------------------------------------------------------------------
# Auxiliares (nenhum imprime valor)
# ---------------------------------------------------------------------------


def _onde(a, b, periodos, tickers=None) -> str:
    """O 1º mês (e ticker) em que duas matrizes diferem, NaN = NaN — nunca o valor."""
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape:
        return "forma"
    if a.dtype.kind in "fc" and b.dtype.kind in "fc":
        dif = ~((a == b) | (np.isnan(a) & np.isnan(b)))
    else:
        dif = a != b
    if not dif.any():
        return ""
    i = np.argwhere(dif)[0]
    return periodos[i[0]] + (f" {tickers[i[1]]}" if tickers is not None and len(i) > 1 else "")


def _adiantar(x: np.ndarray) -> np.ndarray:
    """A linha t recebe a linha t + 1 (a última fica NaN ou False): a mutação "dado de t + 1 em t"."""
    x = np.asarray(x)
    fim = np.zeros((1,) + x.shape[1:], dtype=x.dtype) if x.dtype == bool else np.full((1,) + x.shape[1:], np.nan)
    return np.concatenate([x[1:], fim])


def _medidas(c, esc=None) -> SimpleNamespace:
    """O que o S mede num contexto, pelas funções de produção do `engine.sinal`."""
    mats = sinal.matrizes_sinais(c, SINAIS)
    dados = c.dados("acao")
    cdi = c.cdi().to_numpy(dtype=float)
    eleg = sinal.elegiveis(c, dados)
    G = sinal.retorno_posicao(dados, cdi)
    Gp = sinal.retorno_posicao(dados, cdi, perda_total=True)
    R1 = sinal.retorno_horizonte(G, 1)
    q = {s: sinal.quintis_painel(mats[s], eleg) for s in SINAIS}
    return SimpleNamespace(
        ctx=c, mats=mats, dados=dados, cdi=cdi, eleg=eleg, G=G, Gp=Gp, q=q,
        esc=c.mascara(apenas_escolhidos=True) if esc is None else esc,
        rq={s: sinal.retornos_quintis(q[s], G) for s in SINAIS},
        ic1={s: sinal.ic_mensal(mats[s], R1, q[s]) for s in SINAIS})


# ---------------------------------------------------------------------------
# Fixtures (escopo de módulo: o contexto e os 2 mundos cortados levam ~1 min)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    c = estudo.preparar_contexto(config.ConfigBacktest.carregar_yaml(CONFIG_S))
    sinal.matrizes_sinais(c, SINAIS)  # métricas, valor justo, combinado e qualidade no cache do contexto
    return c


@pytest.fixture(scope="module")
def real(ctx):
    return _medidas(ctx)


@pytest.fixture(scope="module")
def brutos(ctx):
    """
    O dado bruto que o valor justo, a qualidade (o mesmo dicionário de `test_vieses_k.brutos`), as métricas do E e o
    universo leem, carregado uma vez; as perturbações partem de cópias.
    """
    fim = ctx.cfg.periodo_fim
    return {
        "i": {"dem": data_io.load_demonstrativos(valor_justo.COLUNAS_DEM), "ifin": valor_justo._ler_ifin(),
              "premissas": data_io.load_premissas_mercado(), "beta": data_io.load_beta_mensal(),
              "base": data_io.load_base_final(["QTD__QTD_ACOES_VIGENTE", "QTD__DATA_DISPONIVEL"], fim=fim)},
        "j": {"dem": data_io.load_demonstrativos(qualidade.COLUNAS_DEM), "ifin": qualidade._ler_ifin(),
              "premissas": pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH), "beta": data_io.load_beta_mensal(),
              "qtd": data_io.load_quantidade(), "cdi": data_io.load_cdi_diario(),
              "base": data_io.load_base_final([], fim=fim), "pregoes": valor_justo.ultimo_pregao_por_mes()},
        "e": {"base": data_io.load_base_final(valuation.COLUNAS_BASE, fim=fim),
              "dem": data_io.load_demonstrativos(["Net Income__12m"]), "cdi_a": benchmarks.cdi_anualizado("M"),
              "volume": data_io.load_cotacoes([data_io.VOLUME_FINANCEIRO])},
    }


def _metricas_perturbadas(ctx, brutos, mercado_p, corte: str, rng):
    """
    As métricas do E (`Contexto.metricas`) sobre o dado trocado depois de t: toda coluna numérica da base final dos
    meses > t, o lucro de 12 meses dos balanços divulgados no último pregão de t ou depois (o lucro de um ano antes do
    PEG), o CDI anualizado dos meses > t (o Ke do lucro residual) e o mercado já perturbado (o DY de 12 meses).
    """
    pregao = pd.Timestamp(brutos["j"]["pregoes"][corte])
    e = brutos["e"]
    base = e["base"].copy()
    fut = (base["MES"] > corte).to_numpy()
    for col in base.columns:
        if pd.api.types.is_float_dtype(base[col]):
            base.loc[fut, col] = base.loc[fut, col].to_numpy() * vi._fator(rng, int(fut.sum()))
    dem = e["dem"].copy()
    f = (pd.to_datetime(dem["DATA_DISPONIVEL"]) >= pregao).to_numpy()
    dem.loc[f, "Net Income__12m"] = dem.loc[f, "Net Income__12m"].to_numpy(dtype=float) * vi._fator(rng, int(f.sum()))
    cdi_a = e["cdi_a"].copy()
    fa = np.asarray(cdi_a.index.astype(str) > corte)
    cdi_a[fa] = cdi_a[fa].to_numpy() * vi._fator(rng, int(fa.sum()))
    c = estudo.Contexto(cfg=ctx.cfg, universo=ctx.universo, mercado=mercado_p, periodos=ctx.periodos,
                        inicio_metricas=ctx.inicio_metricas)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(data_io, "load_base_final", lambda colunas=None, inicio=None, fim=None: _recorte(base, colunas, inicio, fim))
        mp.setattr(data_io, "load_demonstrativos",
                   lambda colunas: dem[["TICKER", "DATA_BALANCO", "DATA_DISPONIVEL"] + list(colunas)].copy())
        mp.setattr(benchmarks, "cdi_anualizado", lambda freq="M": cdi_a.copy())
        c.metricas()
    return c._metricas, c._insumos


def _universo_cortado(ctx, brutos, corte: str) -> np.ndarray:
    """O universo refeito só com a base final e o volume financeiro até t (`universe.construir_universo`), na grade do S."""
    vol = brutos["e"]["volume"]
    vol = vol[vol["MES"].astype(str) <= corte].reset_index(drop=True)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(data_io, "load_cotacoes", lambda colunas=None: vol.copy())
        u = universe.construir_universo(ctx.universo.meses[0], fim=corte, histerese=ctx.cfg.histerese_liquidez)
    return universe.mascara_universo(u, ctx.tickers, ctx.periodos, apenas_escolhidos=True)


def _mundo(ctx, brutos, corte: str, i: int, tmp: Path) -> SimpleNamespace:
    """
    Um `Contexto` em que tudo depois de t é outro: o mercado, o valor justo, o combinado e a qualidade da perturbação
    do K; as métricas do E sobre a base final, o lucro e o CDI trocados; o universo refeito com o dado até t (e sorteado
    depois de t); o CDI mensal sorteado depois de t. Devolve as medidas do S nele.
    """
    rng = np.random.default_rng(700 + i)
    t = ctx.periodos.index(corte)
    p = vk._perturbar(ctx, brutos, corte, rng, tmp)
    met_p, ins_p = _metricas_perturbadas(ctx, brutos, p["mercado"], corte, rng)
    esc_corte = _universo_cortado(ctx, brutos, corte)
    esc_p = esc_corte.copy()
    esc_p[t + 1:] = rng.random(esc_p[t + 1:].shape) < 0.3
    cdi_p = ctx.cdi().copy()
    cdi_p.iloc[t + 1:] = rng.uniform(0.0, 0.03, len(cdi_p) - t - 1)
    chave = next(iter(ctx._valor_combinado))
    c = dataclasses.replace(ctx, mercado=p["mercado"], _dados={}, _agendas={}, _metricas=met_p, _insumos=ins_p,
                            _buckets=None, _spread=None, _valor_justo={"insumos": p["ins_vj"], False: p["vj"]},
                            _valor_combinado={chave: p["vc"]},
                            _qualidade={"insumos": p["ins_q"], "sinais": p["sinais_q"], "avaliacao": p["aval"]})
    c.mascara = lambda apenas_escolhidos=True, filtro=None: esc_p.copy()
    c.cdi = lambda: cdi_p.copy()
    m = _medidas(c, esc=esc_corte)
    m.t = t
    return m


@pytest.fixture(scope="module")
def mundos(ctx, brutos, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("premissas_perturbadas_s")
    return {corte: _mundo(ctx, brutos, corte, i, tmp) for i, corte in enumerate(DATAS_CORTE)}


# ---------------------------------------------------------------------------
# 1. Dado do futuro
# ---------------------------------------------------------------------------


@pytest.mark.dados
@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_dado_do_futuro_nao_muda_sinais_universo_quintis_e_retorno_ate_t(ctx, real, mundos, corte):
    """
    Viés de dado do futuro. Com tudo depois de t trocado (a perturbação do K mais a base final, o lucro e o CDI das
    métricas do E, e o universo refeito com a base final e o volume até t), até t ficam bit a bit: os 6 sinais
    (`sinal.matrizes_sinais`), o universo (1 classe por empresa), a elegibilidade (`sinal.elegiveis`), os quintis
    (`sinal.quintis_painel`) e o retorno da posição (`sinal.retorno_posicao`, ao último preço e com a perda total); e
    até t − 1 (o retorno realizado até t) o retorno de cada quintil e o IC de 1 mês. Depois de t, os sinais, a
    elegibilidade, os quintis e o retorno mudam (o teste tem poder).
    """
    m = mundos[corte]
    t = m.t
    per, tk = ctx.periodos, ctx.tickers
    mudou = []
    for s in SINAIS:
        if not _iguais(real.mats[s][: t + 1], m.mats[s][: t + 1]):
            mudou.append(f"sinal {s} @ {_onde(real.mats[s][: t + 1], m.mats[s][: t + 1], per, tk)}")
        if not _iguais(real.q[s][: t + 1], m.q[s][: t + 1]):
            mudou.append(f"quintis {s} @ {_onde(real.q[s][: t + 1], m.q[s][: t + 1], per, tk)}")
        if not _iguais(real.rq[s][:t], m.rq[s][:t]):
            mudou.append(f"retorno dos quintis {s} @ {_onde(real.rq[s][:t], m.rq[s][:t], per)}")
        if not _iguais(real.ic1[s][:t], m.ic1[s][:t]):
            mudou.append(f"IC de 1 mês {s} @ {_onde(real.ic1[s][:t], m.ic1[s][:t], per)}")
    if not _iguais(real.esc[: t + 1], m.esc[: t + 1]):
        mudou.append(f"universo refeito com o dado até t @ {_onde(real.esc[: t + 1], m.esc[: t + 1], per, tk)}")
    if not _iguais(real.eleg[: t + 1], m.eleg[: t + 1]):
        mudou.append(f"elegiveis @ {_onde(real.eleg[: t + 1], m.eleg[: t + 1], per, tk)}")
    for nome in ("G", "Gp"):
        a, b = getattr(real, nome)[: t + 1], getattr(m, nome)[: t + 1]
        if not _iguais(a, b):
            mudou.append(f"retorno_posicao {nome} @ {_onde(a, b, per, tk)}")
    assert not mudou, f"até {corte}, mudou com dado posterior: {mudou}"
    sem_poder = [f"sinal {s}" for s in SINAIS if _iguais(real.mats[s][t + 1:], m.mats[s][t + 1:])]
    sem_poder += [f"quintis {s}" for s in SINAIS if _iguais(real.q[s][t + 1:], m.q[s][t + 1:])]
    sem_poder += [n for n in ("eleg", "G", "Gp") if _iguais(getattr(real, n)[t + 1:], getattr(m, n)[t + 1:])]
    assert not sem_poder, f"a troca do dado depois de {corte} não mudou (sem poder): {sem_poder}"


def _margem_i(c, deslocar_preco: bool = False) -> np.ndarray:
    """Cópia local da margem do I de `sinal.matrizes_sinais` (V_cons,I ÷ P); a mutação usa o preço de t + 1."""
    vc = c.valor_combinado()
    preco = _adiantar(vc.preco) if deslocar_preco else vc.preco
    return np.where(vc.avaliavel, sinal.razao_valor_preco(vc.valores["conservador"], preco), np.nan)


@pytest.mark.dados
@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_mutacoes_com_dado_de_t_mais_1_sao_pegas(ctx, real, mundos, corte):
    """
    A comparação bit a bit até t do teste anterior pega as mutações com dado de t + 1 (cópias locais, nunca no
    repositório): (i) o sinal de t + 1 na formação de t, em todo sinal cujo valor em t + 1 a troca muda entre as
    elegíveis de t (P/L e a margem do I entre eles); (ii) a margem do I com o preço de t + 1 (a cópia sem a mutação é
    bit a bit o sinal de produção); (iii) a linha t do retorno da posição com o retorno de t + 1; (iv) a elegibilidade
    com o universo de t + 1.
    """
    m = mundos[corte]
    t = m.t
    escaparam, mudam_em_t1 = [], []
    for s in SINAIS:
        a, b = real.mats[s][t + 1], m.mats[s][t + 1]
        dentro = real.eleg[t]
        if _iguais(np.where(dentro, a, np.nan), np.where(dentro, b, np.nan)):
            continue
        mudam_em_t1.append(s)
        q0 = sinal.quintis_painel(_adiantar(real.mats[s]), real.eleg)
        q1 = sinal.quintis_painel(_adiantar(m.mats[s]), m.eleg)
        if _iguais(q0[: t + 1], q1[: t + 1]):
            escaparam.append(f"(i) sinal {s} de t + 1")
    assert {"P_L", "I_CONS"} <= set(mudam_em_t1), f"a troca não mudou o sinal em t + 1: {sorted(set(SINAIS) - set(mudam_em_t1))}"
    assert _iguais(_margem_i(ctx), real.mats["I_CONS"]), "a cópia local da margem do I não é a de produção"
    if _iguais(_margem_i(ctx, True)[: t + 1], _margem_i(m.ctx, True)[: t + 1]):
        escaparam.append("(ii) margem do I com o preço de t + 1")
    if _iguais(_adiantar(real.G)[: t + 1], _adiantar(m.G)[: t + 1]):
        escaparam.append("(iii) retorno da posição de t + 1 na linha t")
    e0 = _adiantar(real.esc) & real.dados.presente & (real.dados.preco > 0)
    e1 = _adiantar(m.ctx.mascara()) & m.dados.presente & (m.dados.preco > 0)
    if _iguais(e0[: t + 1], e1[: t + 1]):
        escaparam.append("(iv) elegibilidade com o universo de t + 1")
    assert not escaparam, f"mutações com dado de t + 1 não pegas até {corte}: {escaparam}"


# ---------------------------------------------------------------------------
# 2. Sobrevivente
# ---------------------------------------------------------------------------


def _saidas(dados) -> dict:
    """{k: e} com e o mês da saída (o 1º mês fora da vida de preço depois de u = e − 1), como `sinal.retorno_posicao`."""
    pres = np.asarray(dados.presente, dtype=bool)
    linhas, ks = np.nonzero(pres[:-1] & ~pres[1:])
    return {int(k): int(r) + 1 for r, k in zip(linhas, ks)}


def _tipo(dados, k: int) -> str:
    return (dados.tipo_saida[k] or C) if dados.tipo_saida is not None else C


def _casos_sobrevivente(real) -> list[tuple]:
    """(sinal, t, k, e, tipo): membro de quintil em t cujo papel sai por (b) ou (c) em e ∈ (t, t + 12], com t + 12 no painel."""
    T = real.G.shape[0]
    casos = []
    for k, e in _saidas(real.dados).items():
        tipo = _tipo(real.dados, k)
        if tipo not in (B, C):
            continue
        for s in SINAIS:
            for t in range(max(0, e - HORIZONTE), e):
                if real.q[s][t, k] > 0 and t + HORIZONTE <= T - 1:
                    casos.append((s, t, k, e, tipo))
    return casos


def _falhas_sobrevivente(G, Gp, cdi, casos, periodos, tickers) -> list[str]:
    """
    O que o S tem de fazer com o membro que sai: o retorno de 12 meses finito nas duas saídas; ao último preço, 0 no mês
    da saída e o CDI depois; com a perda total, −1 na (c) e 0 depois, e na (b) o mesmo que ao último preço.
    """
    R = sinal.retorno_horizonte(G, HORIZONTE)
    Rp = sinal.retorno_horizonte(Gp, HORIZONTE)
    falhas = []
    for s, t, k, e, tipo in casos:
        nome = f"{s} {periodos[t]} {tickers[k]} ({tipo}, saída {periodos[e]})"
        fim = t + HORIZONTE + 1
        if not (np.isfinite(R[t, k]) and np.isfinite(Rp[t, k])):
            falhas.append(f"{nome}: retorno de 12 meses sem número")
        if G[e, k] != 0.0 or not _iguais(G[e + 1:fim, k], cdi[e + 1:fim]):
            falhas.append(f"{nome}: saída ao último preço fora da regra")
        esperado_p = np.r_[-1.0, np.zeros(max(fim - e - 1, 0))] if tipo == C else np.r_[0.0, cdi[e + 1:fim]]
        if not _iguais(Gp[e:fim, k], esperado_p):
            falhas.append(f"{nome}: saída com perda total fora da regra")
    return falhas


@pytest.mark.dados
def test_2_membros_de_quintil_que_saem_por_b_ou_c_ficam_na_conta(ctx, real):
    """
    Viés de sobrevivente. No dado real há membros de quintil (dos 6 sinais) cujo papel sai pela (c) — e pela (b), se
    houver — nos 12 meses seguintes à formação. Para cada um: o retorno de 12 meses (`sinal.retorno_horizonte`) é finito
    ao último preço e com a perda total; ao último preço, o mês da saída rende 0 e o resto do horizonte rende o CDI; com
    `perda_total=True`, a (c) rende −1 no mês da saída e 0 depois, e a (b) fica como ao último preço. Na formação do
    mês anterior à saída, o quintil do membro tem retorno (o morto entra na média, não some).
    """
    casos = _casos_sobrevivente(real)
    tipos = {c[4] for c in casos}
    assert C in tipos, "nenhum membro de quintil sai pela (c) em 12 meses (teste vazio)"
    falhas = _falhas_sobrevivente(real.G, real.Gp, real.cdi, casos, ctx.periodos, ctx.tickers)
    for s, t, k, e, tipo in casos:
        if t == e - 1:
            qq = int(real.q[s][t, k])
            if not np.isfinite(real.rq[s][t, qq - 1]):
                falhas.append(f"{s} {ctx.periodos[t]} {ctx.tickers[k]}: quintil sem retorno no mês da saída")
    assert not falhas, falhas[:10]
    # a guarda de `sinal.rodar`: nenhuma empresa num quintil sem retorno no mês seguinte
    assert all(int(np.sum((real.q[s][:-1] > 0) & ~np.isfinite(real.G[1:]))) == 0 for s in SINAIS)


@pytest.mark.dados
def test_2_mutacoes_de_sobrevivente_sao_pegas(ctx, real):
    """
    As mesmas asserções pegam (cópias locais do retorno da posição): (i) o morto fora da conta — G NaN do mês da saída
    em diante, o painel só com sobreviventes — pela falta do retorno de 12 meses e pela guarda de `sinal.rodar`; (ii) a
    perda total ignorada na (c) — o −1 do mês da saída vira 0.
    """
    casos = _casos_sobrevivente(real)
    saidas = _saidas(real.dados)
    G_sobrev, Gp_sobrev = real.G.copy(), real.Gp.copy()
    for k, e in saidas.items():
        G_sobrev[e:, k] = np.nan
        Gp_sobrev[e:, k] = np.nan
    f1 = _falhas_sobrevivente(G_sobrev, Gp_sobrev, real.cdi, casos, ctx.periodos, ctx.tickers)
    assert any("sem número" in f for f in f1), "o painel só de sobreviventes não foi pego"
    if any(t == e - 1 for _, t, _, e, _ in casos):  # membro no último mês com preço: a guarda de `rodar` também pega
        assert any(int(np.sum((real.q[s][:-1] > 0) & ~np.isfinite(G_sobrev[1:]))) > 0 for s in SINAIS)
    f2 = _falhas_sobrevivente(real.G, real.G, real.cdi, casos, ctx.periodos, ctx.tickers)
    assert any("perda total" in f for f in f2), "a perda total ignorada não foi pega"


# ---------------------------------------------------------------------------
# 3. Alinhamento
# ---------------------------------------------------------------------------


def _retornos_quintis_com_g_de_t(quintis, G, grupos: int = sinal.GRUPOS) -> np.ndarray:
    """Cópia local de `sinal.retornos_quintis` (peso igual) com a mutação: a linha t lê G[t], não G[t + 1]."""
    Q = np.asarray(quintis)
    G = np.asarray(G, dtype=float)
    T = Q.shape[0]
    w = (Q > 0).astype(float)
    saida = np.full((T, grupos + 1), np.nan)
    g = G[:-1]  # a mutação (produção: G[1:])
    for j, alvo in enumerate(list(range(1, grupos + 1)) + [0]):
        m = (Q[:-1] == alvo) if alvo else (Q[:-1] > 0)
        ww = np.where(m, w[:-1], 0.0)
        soma = ww.sum(axis=1)
        with np.errstate(invalid="ignore"):
            num = np.where(ww > 0, ww * g, 0.0).sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            saida[:-1, j] = np.where(soma > 0, num / soma, np.nan)
    return saida


def _retorno_horizonte_de_t(G, h: int) -> np.ndarray:
    """Cópia local de `sinal.retorno_horizonte` com a mutação: o produto de G[t..t + h − 1], não de G[t + 1..t + h]."""
    G = np.asarray(G, dtype=float)
    T = G.shape[0]
    R = np.full(G.shape, np.nan)
    acc = np.ones((T - h,) + G.shape[1:])
    for j in range(0, h):
        acc = acc * (1.0 + G[j:T - h + j])
    R[:T - h] = acc - 1.0
    return R


def _t_media(d) -> float:
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(np.float64(d.mean()) / (d.std(ddof=1) / np.sqrt(len(d))))


def _painel_sintetico(T: int = 240, K: int = 300, seed: int = 7) -> np.ndarray:
    G = np.random.default_rng(seed).normal(0.01, 0.1, size=(T, K))
    G[0] = np.nan  # G[0] não existe (o retorno começa no 2º mês)
    return G


def _alinhamento_sintetico(retornos_quintis, retorno_horizonte) -> list[str]:
    """
    Sinal = o retorno do próprio mês t (sem informação sobre t + 1): o Q5 − Q1 e o IC de 1 mês têm média nula
    (|t| < 4). Sinal = o retorno de t + 1: o Q5 − Q1 é > 0 em todo mês e o IC de 1 mês é 1 em todo mês.
    """
    G = _painel_sintetico()
    T, K = G.shape
    eleg = np.ones((T, K), dtype=bool)
    falhas = []
    q = sinal.quintis_painel(G, eleg)
    r = retornos_quintis(q, G)
    ic = sinal.ic_mensal(G, retorno_horizonte(G, 1), q)
    if not abs(_t_media(r[:, 4] - r[:, 0])) < 4 or not abs(_t_media(ic)) < 4:
        falhas.append("sinal = retorno de t com informação")
    S = _adiantar(G)
    q = sinal.quintis_painel(S, eleg)
    r = retornos_quintis(q, G)
    d = (r[:, 4] - r[:, 0])[: T - 1]
    if not (np.isfinite(d).all() and (d > 0).all()):
        falhas.append("sinal = retorno de t + 1 sem Q5 − Q1 > 0 em todo mês")
    ic = sinal.ic_mensal(S, retorno_horizonte(G, 1), q)[: T - 1]
    if not (np.isfinite(ic).all() and np.allclose(ic, 1.0, rtol=0.0, atol=1e-12)):
        falhas.append("sinal = retorno de t + 1 sem IC de 1 mês = 1")
    return falhas


def test_3_alinhamento_sintetico_e_as_mutacoes():
    """
    Sintético (240 meses × 300 empresas, retornos i.i.d.): com as funções de produção, o sinal igual ao retorno do mês
    t não dá Q5 − Q1 nem IC de 1 mês (|t| < 4), e o sinal igual ao retorno de t + 1 dá Q5 − Q1 > 0 e IC de 1 mês = 1 em
    todo mês. As mutações (cópias locais) são pegas pela mesma conta: a linha t dos quintis com G[t] e o retorno de h
    meses de t a t + h − 1.
    """
    assert not _alinhamento_sintetico(sinal.retornos_quintis, sinal.retorno_horizonte)
    m1 = _alinhamento_sintetico(_retornos_quintis_com_g_de_t, sinal.retorno_horizonte)
    m2 = _alinhamento_sintetico(sinal.retornos_quintis, _retorno_horizonte_de_t)
    assert "sinal = retorno de t com informação" in m1 and "sinal = retorno de t + 1 sem Q5 − Q1 > 0 em todo mês" in m1
    assert "sinal = retorno de t com informação" in m2 and "sinal = retorno de t + 1 sem IC de 1 mês = 1" in m2


def _meses_de_teste(q, folga: int, n: int = 12) -> list[int]:
    T = q.shape[0]
    com = [t for t in range(T - folga) if (q[t] > 0).any()]
    return [com[i] for i in np.linspace(0, len(com) - 1, n).astype(int)]


def _mexer(G, linhas, rng) -> np.ndarray:
    G1 = G.copy()
    for r in np.atleast_1d(linhas):
        G1[r] = G1[r] + rng.normal(0.0, 0.05, size=G1.shape[1])  # NaN continua NaN
    return G1


def _alinhamento_real(q, G, retornos_quintis, retorno_horizonte, periodos) -> list[str]:
    """
    Linha t do retorno dos quintis: nada muda com G[t] e G[t + 2] trocados (nem com toda linha ≠ t + 1 trocada), e
    muda com G[t + 1]. Linha t do retorno de h meses (h = 1, 12, 36) e do IC: nada muda com G[t] e G[t + h + 1]
    trocados, e muda com G[t + 1] e G[t + h].
    """
    rng = np.random.default_rng(31)
    base = retornos_quintis(q, G)
    falhas = []
    for t in _meses_de_teste(q, 3):
        if not _iguais(retornos_quintis(q, _mexer(G, [t, t + 2], rng))[t], base[t]):
            falhas.append(f"quintis {periodos[t]}: G[t] ou G[t + 2] muda a linha t")
        outras = [r for r in range(G.shape[0]) if r != t + 1]
        if not _iguais(retornos_quintis(q, _mexer(G, outras, rng))[t], base[t]):
            falhas.append(f"quintis {periodos[t]}: uma linha ≠ t + 1 muda a linha t")
        if _iguais(retornos_quintis(q, _mexer(G, t + 1, rng))[t], base[t]):
            falhas.append(f"quintis {periodos[t]}: G[t + 1] não muda a linha t")
    for h in sinal.HORIZONTES:
        Rb = retorno_horizonte(G, h)
        for t in _meses_de_teste(q, h + 2):
            dentro = q[t] > 0
            fora = retorno_horizonte(_mexer(G, [t, t + h + 1], rng), h)[t]
            if not _iguais(fora, Rb[t]):
                falhas.append(f"R{h} {periodos[t]}: G[t] ou G[t + h + 1] muda a linha t")
            for r in (t + 1, t + h):
                if _iguais(retorno_horizonte(_mexer(G, r, rng), h)[t][dentro], Rb[t][dentro]):
                    falhas.append(f"R{h} {periodos[t]}: G[{'t + 1' if r == t + 1 else 't + h'}] não muda a linha t")
    return falhas


@pytest.mark.dados
@pytest.mark.parametrize("s", ("I_CONS", "P_L"))
def test_3_alinhamento_no_dado_real_e_as_mutacoes(ctx, real, s):
    """
    Real (quintis do sinal e G do dado, 12 meses de formação espalhados pela janela): a linha t de
    `sinal.retornos_quintis` só depende de G[t + 1] e a de `sinal.retorno_horizonte` (h = 1, 12, 36) só de G[t + 1..t +
    h]; o IC de h meses da linha t herda o mesmo. As mutações (a linha t dos quintis com G[t]; o retorno de h meses de
    t a t + h − 1) são pegas pela mesma conta.
    """
    q, G, per = real.q[s], real.G, ctx.periodos
    falhas = _alinhamento_real(q, G, sinal.retornos_quintis, sinal.retorno_horizonte, per)
    rng = np.random.default_rng(37)
    for h in sinal.HORIZONTES:
        R = sinal.retorno_horizonte(G, h)
        ic = sinal.ic_mensal(real.mats[s], R, q)
        for t in _meses_de_teste(q, h + 2, n=4):
            G1 = _mexer(G, [t, t + h + 1], rng)
            if not _iguais(sinal.ic_mensal(real.mats[s], sinal.retorno_horizonte(G1, h), q)[t], ic[t]):
                falhas.append(f"IC{h} {per[t]}: G[t] ou G[t + h + 1] muda a linha t")
    assert not falhas, falhas[:10]
    m1 = _alinhamento_real(q, G, _retornos_quintis_com_g_de_t, sinal.retorno_horizonte, per)
    m2 = _alinhamento_real(q, G, sinal.retornos_quintis, _retorno_horizonte_de_t, per)
    assert any(f.startswith("quintis") for f in m1), "a linha t com G[t] não foi pega"
    assert any(f.startswith("R") for f in m2), "o retorno de h meses de t a t + h − 1 não foi pego"


# ---------------------------------------------------------------------------
# 4. Newey-West contra o statsmodels
# ---------------------------------------------------------------------------


def _ar1(T: int, phi: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    e = rng.normal(0.0, 0.05, size=T + 200)
    x = np.zeros_like(e)
    for i in range(1, len(e)):
        x[i] = phi * x[i - 1] + e[i]
    return 0.002 + x[200:]


def _ep_bartlett_errado(x, L: int) -> float:
    """Cópia local de `sinal.erro_padrao_hac_faltante` (sem faltante) com a mutação: peso 1 − l/L."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    xc = x - x.mean()
    lrv = xc @ xc / n
    for lag in range(1, L + 1):
        lrv += 2.0 * (1.0 - lag / L) * (xc[lag:] @ xc[:-lag]) / n
    return float(np.sqrt(lrv / n))


def _ep_dividido_por_n_menos_l(x, L: int) -> float:
    """Cópia local com a mutação: cada autocovariância dividida por n − l, não por n."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    xc = x - x.mean()
    lrv = xc @ xc / n
    for lag in range(1, L + 1):
        lrv += 2.0 * (1.0 - lag / (L + 1.0)) * (xc[lag:] @ xc[:-lag]) / (n - lag)
    return float(np.sqrt(lrv / n))


@pytest.mark.parametrize("L", (12, 36))
def test_4_newey_west_igual_ao_statsmodels(L):
    """
    Num AR(1) (φ = 0,6, T = 300, e uma matriz de 5 séries), `sinal.erro_padrao_hac_faltante` sem mês faltante é o erro
    HAC da média do `statsmodels` — `OLS(x, 1).fit(cov_type="HAC", cov_kwds={"maxlags": L, "use_correction": False})` e
    `sandwich_covariance.cov_hac(..., use_correction=False)` —, a convenção que bate: núcleo de Bartlett
    w_l = 1 − l/(L + 1) (`weights_bartlett`), autocovariâncias e variância de longo prazo divididas por T, sem correção
    de graus de liberdade (a `use_correction=True` do `cov_hac` multiplica por T/(T − 1) e não bate). O
    `robustez.erro_padrao_hac` também bate. As mutações (peso 1 − l/L; autocovariância ÷ (T − l)) não batem.
    """
    sm = pytest.importorskip("statsmodels.api")
    from statsmodels.stats.sandwich_covariance import cov_hac, weights_bartlett

    np.testing.assert_allclose(weights_bartlett(L), 1.0 - np.arange(L + 1) / (L + 1.0), rtol=0, atol=1e-15)
    T = 300
    X = np.vstack([_ar1(T, 0.6, seed) for seed in range(5)])
    um = np.ones(T)

    def referencia(x):
        return float(sm.OLS(x, um).fit(cov_type="HAC", cov_kwds={"maxlags": L, "use_correction": False}).bse[0])

    def bate(a, b):
        return bool(np.isclose(a, b, rtol=1e-10, atol=0.0))

    ref = np.array([referencia(x) for x in X])
    ep = np.asarray(sinal.erro_padrao_hac_faltante(X, L), dtype=float)
    assert ep.shape == (5,)
    assert all(bate(a, b) for a, b in zip(ep, ref)), "o erro HAC do S não é o do statsmodels"
    assert all(bate(float(sinal.erro_padrao_hac_faltante(x, L)), r) for x, r in zip(X, ref))
    assert all(bate(float(robustez.erro_padrao_hac(x, L)), r) for x, r in zip(X, ref))
    ols = sm.OLS(X[0], um).fit()
    assert bate(float(np.sqrt(cov_hac(ols, nlags=L, use_correction=False)[0, 0])), ref[0])
    corrigido = float(np.sqrt(cov_hac(ols, nlags=L, use_correction=True)[0, 0]))
    assert not bate(corrigido, ref[0]) and bate(corrigido, ref[0] * np.sqrt(T / (T - 1.0)))
    # as mutações são pegas pela mesma comparação
    assert not any(bate(_ep_bartlett_errado(x, L), r) for x, r in zip(X, ref)), "peso 1 − l/L não foi pego"
    assert not any(bate(_ep_dividido_por_n_menos_l(x, L), r) for x, r in zip(X, ref)), "÷ (T − l) não foi pego"
