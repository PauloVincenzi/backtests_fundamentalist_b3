"""
Auditoria de vieses do Estudo K (agente V3; `cases/K_qualidade_valor/METODO.md`, nº249), feita por quem não escreveu o
código, no modelo de `test_vieses_j.py` e `test_vieses_i.py` — as funções de perturbação, o `Gravador` e os
auxiliares de comparação vêm de lá (importados, não copiados). Um grupo de testes por viés:

1. dado do futuro: todo dado divulgado no último pregão de t ou depois é perturbado (demonstrativos e indicadores
   financeiros, quantidade, β, premissas, CDI, preço e provento; o universo e o CDI do caixa sorteados depois de t),
   num mesmo mercado perturbado para o valor justo do I e para a qualidade do J, em 3 datas de corte (uma antes de
   2004). Até t ficam bit a bit: o valor combinado, a aprovação no QMJ, o grupo elegível do K (`estudo.grupo_k`), a
   cobertura (`estudo.cobertura_k`), a candidata do `tese.decisor_k`, e as decisões do K, da CX_K, do I principal e do
   J principal pelo caminho de produção (`estudo.rodar_variante`, cenário principal); depois de t, cada um muda (poder);
2. a CX_K: sorteio uniforme no grupo do K (qui-quadrado) e cópia da agenda da trajetória do K (vendas, posições e
   fração investida em cada rodada), também no caminho de produção;
3. as regras do K: a tese quebrada (c) — perda da aprovação no QMJ — só depois de 12 meses e sempre que a regra manda;
   nenhuma compra fora do grupo do K; nenhuma compra (abertura ou reforço) sem a aprovação no QMJ no mês;
4. a régua do J dentro do K é o J principal rodado sozinho (contexto do J, mesma semente), e `guarda_agenda=False` não
   muda nenhuma decisão.

R3 / D5 da nº249: nenhum teste lê `results/`, `interface.html` ou saídas de notebook, nem imprime ou asserta quota,
CAGR, excesso, p-valor ou veredito; as asserções comparam decisões, matrizes, contagens de decisões e igualdades de
trajetória (bit a bit até t, diferente depois), e as mensagens nomeiam colunas, meses e tickers, nunca valores.
Precisa de `data/` (marcador `dados`).
"""
from __future__ import annotations

import dataclasses
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import test_vieses_i as vi
import test_vieses_j as vj
from engine import config, data_io, estudo, monte_carlo, portfolio, qualidade, tese, valor_justo
from test_vieses_j import CEN_M, CEN_Q, DATAS_CORTE, Gravador, _comparar_ate, _compras, _difs, _iguais, _kw, _m

pytestmark = pytest.mark.dados

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_K = RAIZ / "cases" / "K_qualidade_valor" / "config.yaml"
CONFIG_J = RAIZ / "cases" / "J_qualidade" / "config.yaml"
CENARIOS = (CEN_Q, CEN_M)
SEMENTES = (0, 1)        # somadas à seed_base
N_SIMS = 2               # simulações das réguas aleatórias (CX_K e J principal) nos testes de produção
CHAVES = (estudo.CHAVE_K, estudo.PREFIXO_CX + estudo.CHAVE_K, "I_COM_CONFIANCA", "J_QMJ")


# ---------------------------------------------------------------------------
# Auxiliares (nenhum imprime valor)
# ---------------------------------------------------------------------------


def _rodar_com_mc(ctx, v, cen, n_sims=N_SIMS):
    """`estudo.rodar_variante` no cenário, com um espião que guarda o quadro longo das simulações (`rodar_monte_carlo`)."""
    f, tr, cu, ap = cen
    capturado = {}
    original = monte_carlo.rodar_monte_carlo

    def espiao(*args, **kwargs):
        capturado["mc"] = original(*args, **kwargs)
        return capturado["mc"]

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(monte_carlo, "rodar_monte_carlo", espiao)
        r = estudo.rodar_variante(ctx, v, f, tr, ctx.cfg.n, n_sims=n_sims, custo=cu, aporte=ap)
    return r, capturado["mc"]


def _ate(df: pd.DataFrame, corte: str) -> pd.DataFrame:
    return df.loc[np.asarray(df.index.astype(str) <= corte)]


def _depois(df: pd.DataFrame, corte: str) -> pd.DataFrame:
    return df.loc[np.asarray(df.index.astype(str) > corte)]


def _variantes_k(cfg) -> dict:
    return {v.chave: v for v in estudo.variantes_do_estudo(cfg)}


# ---------------------------------------------------------------------------
# Fixtures (escopo de módulo)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    c = estudo.preparar_contexto(config.ConfigBacktest.carregar_yaml(CONFIG_K))
    c.valor_combinado()
    c.qualidade()
    return c


@pytest.fixture(scope="module")
def variantes(ctx):
    return _variantes_k(ctx.cfg)


@pytest.fixture(scope="module")
def esc(ctx):
    return ctx.mascara(apenas_escolhidos=True)


@pytest.fixture(scope="module")
def brutos(ctx):
    """
    O dado bruto que o valor justo (`brutos` do `test_vieses_i`) e a qualidade (`brutos` do `test_vieses_j`) leem,
    carregado uma vez; as perturbações partem de cópias.
    """
    return {
        "i": {"dem": data_io.load_demonstrativos(valor_justo.COLUNAS_DEM), "ifin": valor_justo._ler_ifin(),
              "premissas": data_io.load_premissas_mercado(), "beta": data_io.load_beta_mensal(),
              "base": data_io.load_base_final(["QTD__QTD_ACOES_VIGENTE", "QTD__DATA_DISPONIVEL"], fim=ctx.cfg.periodo_fim)},
        "j": {"dem": data_io.load_demonstrativos(qualidade.COLUNAS_DEM), "ifin": qualidade._ler_ifin(),
              "premissas": pd.read_parquet(data_io.PREMISSAS_MERCADO_PATH), "beta": data_io.load_beta_mensal(),
              "qtd": data_io.load_quantidade(), "cdi": data_io.load_cdi_diario(),
              "base": data_io.load_base_final([], fim=ctx.cfg.periodo_fim), "pregoes": valor_justo.ultimo_pregao_por_mes()},
    }


def _perturbar(ctx, brutos, corte: str, rng, tmp: Path) -> dict:
    """
    O dado depois de `corte` perturbado e o valor justo e a qualidade refeitos sobre ele. O valor justo pela perturbação
    do I (`test_vieses_i._insumos_perturbados`: preço, provento, demonstrativos e indicadores divulgados no último
    pregão de t ou depois, exercícios inventados, premissas, β, quantidade e data de decisão); a qualidade pela do J
    (`test_vieses_j._qualidade_perturbada`: demonstrativos, indicadores, quantidade já pública só depois de t, β,
    premissas, CDI diário e data de decisão), sobre o MESMO mercado perturbado do valor justo (o motor e as duas
    avaliações leem um só preço e um só provento).
    """
    ins_vj, mercado_p = vi._insumos_perturbados(ctx, brutos["i"], corte, rng)
    vj_p = valor_justo.calcular(ins_vj, metodos=valor_justo.NUCLEO, beta=False)  # o combinado só lê o núcleo
    minimo, lim_d, lim_l = next(iter(ctx._valor_combinado))
    vc_p = valor_justo.combinar(vj_p, minimo=minimo, limite_divergencia=lim_d, limite_largura=lim_l)
    sombra = SimpleNamespace(mercado=mercado_p, tickers=ctx.tickers, periodos=ctx.periodos)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(vj, "_mercado_perturbado", lambda mercado, c, r: mercado)  # o mercado já perturbado acima
        ins_q, sinais_q, aval_q, _ = vj._qualidade_perturbada(sombra, brutos["j"], corte, rng, tmp)
    return {"mercado": mercado_p, "ins_vj": ins_vj, "vj": vj_p, "vc": vc_p, "ins_q": ins_q, "sinais_q": sinais_q,
            "aval": aval_q}


@pytest.fixture(scope="module")
def perturbados(ctx, brutos, tmp_path_factory):
    tmp = tmp_path_factory.mktemp("premissas_perturbadas_k")
    return {corte: _perturbar(ctx, brutos, corte, np.random.default_rng(100 + i), tmp)
            for i, corte in enumerate(DATAS_CORTE)}


def _contexto_perturbado(ctx, p: dict, corte: str, rng):
    """
    Um `Contexto` com o mercado, o valor justo, o combinado e a qualidade perturbados depois de `corte`, o universo
    (1 classe por empresa) sorteado depois de t e o CDI mensal do caixa sorteado depois de t; até t, tudo como o real.
    """
    t = ctx.periodos.index(corte)
    chave = next(iter(ctx._valor_combinado))
    c = dataclasses.replace(ctx, mercado=p["mercado"], _dados={}, _agendas={},
                            _valor_justo={"insumos": p["ins_vj"], False: p["vj"]}, _valor_combinado={chave: p["vc"]},
                            _qualidade={"insumos": p["ins_q"], "sinais": p["sinais_q"], "avaliacao": p["aval"]})
    esc_p = ctx.mascara(apenas_escolhidos=True).copy()
    esc_p[t + 1:] = rng.random(esc_p[t + 1:].shape) < 0.3
    cdi_p = ctx.cdi().copy()
    cdi_p.iloc[t + 1:] = rng.uniform(0.0, 0.03, len(cdi_p) - t - 1)
    c.mascara = lambda apenas_escolhidos=True, filtro=None: esc_p.copy()
    c.cdi = lambda: cdi_p.copy()
    return c


@pytest.fixture(scope="module")
def producao(ctx, variantes):
    """O K, a CX_K, o I principal e o J principal no cenário principal pelo caminho de produção, com o quadro das simulações."""
    return {chave: _rodar_com_mc(ctx, variantes[chave], CEN_Q) for chave in CHAVES}


@pytest.fixture(scope="module")
def trajetorias(ctx, esc):
    """
    Nos dois cenários: a trajetória do K pelo motor de tese com `tese.decisor_k` (com o `Gravador`) e a CX_K com a
    agenda dela (`tese.DecisorEspelho`, no grupo do K, com o `Gravador`) em 2 sementes, com os argumentos de
    `rodar_variante`.
    """
    vc, aprov = ctx.valor_combinado(), ctx.qualidade().aprovada["QMJ"]
    grupo = estudo.grupo_k(ctx)
    saida = {}
    for cen in CENARIOS:
        dados, kw = ctx.dados(cen[1]), _kw(ctx, cen)
        g = Gravador(tese.decisor_k(vc, aprov))
        rk = portfolio.simular_carteira_tese(dados, esc, g, ctx.cfg.n, _m(cen), ctx.cfg.seed_base, **kw)
        saida[("K", cen, 0)] = (rk, g)
        agenda = tese.Agenda.da_trajetoria(rk.historico)
        for s in SEMENTES:
            gx = Gravador(tese.DecisorEspelho(agenda))
            rx = portfolio.simular_carteira_tese(dados, grupo, gx, ctx.cfg.n, _m(cen), ctx.cfg.seed_base + s, **kw)
            saida[("CX_K", cen, s)] = (rx, gx)
    return saida


# ---------------------------------------------------------------------------
# 1. Dado do futuro (perturbação)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_dado_do_futuro_nao_muda_grupo_candidata_e_cobertura_ate_t(ctx, perturbados, corte):
    """
    Viés de dado do futuro na elegibilidade do K. Com todo dado divulgado no último pregão de t ou depois perturbado
    (e o universo sorteado depois de t), até t ficam bit a bit: o valor combinado do I (k, ordem, D, L, valores, grupo e
    candidata), o avaliável e a aprovada do QMJ, o grupo elegível do K (`estudo.grupo_k`), a candidata, a margem e o
    filtro de compra do `tese.decisor_k`, a matriz da tese quebrada (c) e as 7 colunas de `estudo.cobertura_k`. Depois
    de t, o combinado, a aprovação e o grupo do K mudam (o teste tem poder).
    """
    t = ctx.periodos.index(corte)
    p = perturbados[corte]
    ctx_p = _contexto_perturbado(ctx, p, corte, np.random.default_rng(200 + t))
    vc, vc_p = ctx.valor_combinado(), ctx_p.valor_combinado()
    aval, aval_p = ctx.qualidade(), ctx_p.qualidade()
    assert vc_p is p["vc"] and aval_p is p["aval"]
    mudou = []
    co, cp = vi._campos_combinado(vc), vi._campos_combinado(vc_p)
    mudou += [f"combinado.{k}" for k in co if not _iguais(cp[k][: t + 1], co[k][: t + 1])]
    mudou += [f"QMJ.{nome}" for nome in ("avaliavel", "score", "aprovada")
              if not _iguais(getattr(aval, nome)["QMJ"][: t + 1], getattr(aval_p, nome)["QMJ"][: t + 1])]
    g, g_p = estudo.grupo_k(ctx), estudo.grupo_k(ctx_p)
    if not _iguais(g[: t + 1], g_p[: t + 1]):
        mudou.append("grupo_k")
    d, d_p = tese.decisor_k(vc, aval.aprovada["QMJ"]), tese.decisor_k(vc_p, aval_p.aprovada["QMJ"])
    for nome in ("candidata", "margem", "filtro_compra", "quebra_aprovacao", "v_cons", "v_base", "v_venda", "aplicavel",
                 "preco_sinal"):
        if not _iguais(np.asarray(getattr(d, nome))[: t + 1], np.asarray(getattr(d_p, nome))[: t + 1]):
            mudou.append(f"decisor_k.{nome}")
    cob, cob_p = estudo.cobertura_k(ctx), estudo.cobertura_k(ctx_p)
    mudou += [f"cobertura_k {x}" for x in _difs(_ate(cob, corte), _ate(cob_p, corte))]
    assert not mudou, f"até {corte}, mudou com dado posterior: {mudou}"
    assert not _iguais(cp["valores.base"][t + 1:], co["valores.base"][t + 1:]), "o futuro não mudou o combinado"
    assert not _iguais(aval.aprovada["QMJ"][t + 1:], aval_p.aprovada["QMJ"][t + 1:]), "o futuro não mudou a aprovação"
    assert not _iguais(g[t + 1:], g_p[t + 1:]), "o futuro não mudou o grupo do K"
    assert _difs(_depois(cob, corte), _depois(cob_p, corte)), "o futuro não mudou a cobertura"


@pytest.mark.parametrize("corte", DATAS_CORTE)
def test_1_dado_do_futuro_nao_muda_as_decisoes_ate_t(ctx, perturbados, producao, corte):
    """
    Viés de dado do futuro no motor. No contexto perturbado depois de t (mercado, valor justo, qualidade, universo e
    CDI do caixa), pelo caminho de produção (`rodar_variante`, cenário principal; o K e o I com 1 trajetória, a CX_K e o
    J principal com 2 simulações): até t ficam bit a bit a trajetória ilustrativa (alvo, vendas, posições e todas as
    colunas do histórico) do K (`tese.decisor_k`), da CX_K (com a agenda tirada da trajetória perturbada do K), do I
    principal e do J principal, o quadro de cada simulação e a agenda do K guardada para a CX_K. Depois de t, cada um
    muda (o teste tem poder).
    """
    t = ctx.periodos.index(corte)
    ctx_p = _contexto_perturbado(ctx, perturbados[corte], corte, np.random.default_rng(300 + t))
    var_p = _variantes_k(ctx_p.cfg)
    falhas, sem_poder = [], []
    for chave in CHAVES:
        r0, mc0 = producao[chave]
        r1, mc1 = _rodar_com_mc(ctx_p, var_p[chave], CEN_Q)
        falhas += [f"{chave}: {x}" for x in _comparar_ate(r0.ilustrativa, r1.ilustrativa, ctx.periodos, t)]
        falhas += [f"{chave} simulações: {x}" for x in _difs(_ate(mc0, corte), _ate(mc1, corte))]
        if not _difs(r0.ilustrativa.historico, r1.ilustrativa.historico) or not _difs(mc0, mc1):
            sem_poder.append(chave)
        if chave == estudo.CHAVE_K:
            ag0 = ctx._agendas[(chave,) + (CEN_Q[0], CEN_Q[1], ctx.cfg.n, CEN_Q[2], CEN_Q[3])]
            ag1 = ctx_p._agendas[(chave,) + (CEN_Q[0], CEN_Q[1], ctx.cfg.n, CEN_Q[2], CEN_Q[3])]
            for campo in ("vendas", "posicoes", "fracao"):
                if not _iguais(getattr(ag0, campo)[: t + 1], getattr(ag1, campo)[: t + 1]):
                    falhas.append(f"agenda do K: {campo}")
    assert not falhas, f"decisões até {corte} mudaram com dado posterior: {falhas[:10]}"
    assert not sem_poder, f"a perturbação não mudou nada depois de t (sem poder): {sem_poder}"


# ---------------------------------------------------------------------------
# 2. A régua CX_K
# ---------------------------------------------------------------------------


def test_2_mascara_da_cx_k_e_o_grupo_do_k(ctx, esc, variantes):
    """
    Viés da régua: a CX_K sorteia no grupo elegível do K refeito aqui — universo (1 classe por empresa) ∩ grupo com
    confiança do I ∩ aprovadas no QMJ —, sem banco nem seguradora, copia o K (`espelho_de`) e roda depois dele; o K
    decide no universo com o `tese.decisor_k` sobre o mesmo combinado e a mesma aprovação.
    """
    vc, q = ctx.valor_combinado(), ctx.qualidade()
    esperado = esc & vc.grupo(True) & q.aprovada["QMJ"]
    cx, k = variantes["CX_K"], variantes[estudo.CHAVE_K]
    assert np.array_equal(cx.mascara(ctx), esperado) and np.array_equal(estudo.grupo_k(ctx), esperado)
    assert cx.espelho_de == estudo.CHAVE_K and cx.mecanismo == "tese" and not cx.deterministico
    assert list(variantes).index("CX_K") > list(variantes).index(estudo.CHAVE_K)
    assert k.deterministico and k.mecanismo == "tese" and np.array_equal(k.mascara(ctx), esc)
    dec = k.selecionar(ctx)
    assert isinstance(dec, tese.DecisorTese) and dec.permanencia_quebrada == tese.PERMANENCIA_QUEBRADA_MESES == 12
    assert _iguais(dec.filtro_compra, vc.grupo(True) & q.aprovada["QMJ"])
    assert _iguais(dec.quebra_aprovacao, ~q.aprovada["QMJ"])
    assert not esperado[:, ctx._qualidade["insumos"].financeira].any(), "banco ou seguradora no grupo do K"


def test_2_cx_k_sorteia_uniformemente_no_grupo_do_k(ctx, esc):
    """
    Viés da ordem dos tickers no sorteio: numa rodada com a carteira vazia (o mês de rodada com o maior grupo do K), em
    3.000 sementes, cada empresa do grupo do K com preço é sorteada pela CX_K (`tese.DecisorEspelho` na máscara de
    produção) com a mesma frequência (qui-quadrado, p > 10⁻³); nenhuma fora do grupo, sem repetição.
    """
    dados = ctx.dados(CEN_Q[1])
    rod = portfolio.calendario_rodadas(ctx.periodos, "Q")
    grupo = estudo.variante_espelho_k().mascara(ctx)
    com_preco = grupo & (dados.preco > 0)
    t = int(np.argmax(np.where(rod, com_preco.sum(axis=1), -1)))
    pool = np.flatnonzero(com_preco[t])
    N = ctx.cfg.n
    assert len(pool) > N, "grupo do K pequeno demais para o teste"
    T, K = len(ctx.periodos), len(ctx.tickers)
    agenda = tese.Agenda(vendas=np.zeros(T, dtype=int), posicoes=np.full(T, N), fracao=np.ones(T))
    zeros, sem_compra = np.zeros(K), np.full(K, -1, dtype=int)
    cont = defaultdict(int)
    for s in range(3000):
        d = tese.DecisorEspelho(agenda).iniciar(dados, grupo, N, np.random.default_rng(s)).rodada(
            t, zeros, sem_compra, dados.preco[t])
        assert len(d.alvo) == N == len(set(d.alvo)) and set(d.alvo) <= set(pool.tolist())
        for i in d.alvo:
            cont[i] += 1
    obs = np.array([cont[i] for i in pool], dtype=float)
    assert stats.chisquare(obs).pvalue > 1e-3, "sorteio da CX_K não uniforme no grupo do K"


def test_2_cx_k_copia_a_agenda_do_k(ctx, esc, trajetorias):
    """
    Viés da régua: em cada rodada da CX_K (2 sementes, os dois cenários) a fração investida é a da agenda do K; o
    número de vendas é o da agenda (limitado às posições com negócio) e só entre as com negócio; as abertas que ficam
    e têm negócio vêm antes no alvo; as novas são do grupo do K, com preço, fora da carteira e das vendidas, sem
    repetição, e completam as posições da agenda até onde o grupo deixa; e as vendas executadas são as do histórico.
    A agenda é a do histórico do K (vendas pela regra, posições, fração), e a CX muda com outra agenda (poder).
    """
    grupo = estudo.grupo_k(ctx)
    falhas = []
    for (nome, cen, s), (r, g) in trajetorias.items():
        if nome != "CX_K":
            continue
        dados = ctx.dados(cen[1])
        hk = trajetorias[("K", cen, 0)][0].historico
        agenda = tese.Agenda.da_trajetoria(hk)
        assert _iguais(agenda.vendas, hk["vendas_regra_periodo"].to_numpy()) and _iguais(
            agenda.posicoes, hk["n_ativos_carteira"].to_numpy()) and _iguais(agenda.fracao, hk["fracao_investida_periodo"].to_numpy())
        h = r.historico
        for reg in g.rodadas:
            t = reg["t"]
            vend = [i for i, _ in reg["vender"]]
            com_negocio = [i for i in reg["abertas"] if dados.preco_negociado[t, i]]
            ficam = [i for i in reg["abertas"] if i not in vend]
            reforco = [i for i in ficam if dados.preco_negociado[t, i]]
            novas = reg["alvo"][len(reforco):]
            pool = grupo[t] & (dados.preco[t] > 0)
            pool[reg["abertas"]] = False
            falta = int(agenda.posicoes[t]) - len(ficam)
            if not (len(vend) == min(int(agenda.vendas[t]), len(com_negocio)) and set(vend) <= set(com_negocio)
                    and reg["fracao"] == agenda.fracao[t] and reg["alvo"][: len(reforco)] == reforco
                    and all(pool[i] for i in novas) and len(set(novas)) == len(novas)
                    and len(novas) == (min(falta, int(pool.sum())) if falta > 0 else 0)
                    and int(h["vendas_regra_periodo"].iloc[t]) == len(vend)):
                falhas.append(f"CX_K {cen[0]} s{s} {ctx.periodos[t]}: rodada fora da agenda")
    assert not falhas, falhas[:10]
    # poder: a CX_K com a agenda do outro cenário (mesma semente, mesmo painel) não é a mesma trajetória
    dados, kw = ctx.dados(CEN_Q[1]), _kw(ctx, CEN_Q)
    outra = tese.Agenda.da_trajetoria(trajetorias[("K", CEN_M, 0)][0].historico)
    rx = portfolio.simular_carteira_tese(dados, grupo, tese.DecisorEspelho(outra), ctx.cfg.n, _m(CEN_Q), ctx.cfg.seed_base, **kw)
    assert _difs(rx.historico, trajetorias[("CX_K", CEN_Q, 0)][0].historico), "a agenda não muda a CX_K (sem poder)"


def test_2_cx_k_de_producao_e_a_refeita_com_a_agenda_do_k(ctx, trajetorias, producao):
    """
    O caminho de produção (`rodar_variante`, cenário principal) faz o que o teste anterior conferiu: a trajetória do K é
    a do motor com `tese.decisor_k`; a agenda guardada para a CX_K é a do histórico dela; a ilustrativa da CX_K é,
    bit a bit, a CX refeita com essa agenda no grupo do K na semente base; e cada simulação da CX_K tem as posições,
    as vendas pela regra e a fração investida da CX refeita com a semente dela.
    """
    rk, _ = producao[estudo.CHAVE_K]
    tk = trajetorias[("K", CEN_Q, 0)][0]
    falhas = [f"K: {x}" for x in _comparar_ate(rk.ilustrativa, tk, ctx.periodos, len(ctx.periodos) - 1)]
    ag = ctx._agendas[(estudo.CHAVE_K, CEN_Q[0], CEN_Q[1], ctx.cfg.n, CEN_Q[2], CEN_Q[3])]
    ref = tese.Agenda.da_trajetoria(tk.historico)
    falhas += [f"agenda {c}" for c in ("vendas", "posicoes", "fracao") if not _iguais(getattr(ag, c), getattr(ref, c))]
    rx, mcx = producao["CX_K"]
    falhas += [f"CX_K: {x}" for x in _comparar_ate(rx.ilustrativa, trajetorias[("CX_K", CEN_Q, 0)][0], ctx.periodos,
                                                   len(ctx.periodos) - 1)]
    colunas = ["n_ativos_carteira", "vendas_regra_periodo", "fracao_investida_periodo"]
    for i, gsim in mcx.groupby("sim", sort=True):
        s = int(i)
        if s not in SEMENTES:
            continue
        h = trajetorias[("CX_K", CEN_Q, s)][0].historico
        falhas += [f"CX_K sim {s}: {x}" for x in _difs(gsim.sort_index()[colunas], h[colunas])]
    assert not falhas, falhas[:10]


# ---------------------------------------------------------------------------
# 3. As regras do K nas trajetórias
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cen", CENARIOS)
def test_3_tese_quebrada_c_compras_no_grupo_e_aprovadas(ctx, esc, trajetorias, cen):
    """
    Na trajetória do K (e nas aberturas da CX_K):
    - toda compra do K (abertura ou reforço) é numa rodada, com negócio, de empresa do grupo do K no mês (universo,
      grupo com confiança do I, aprovada no QMJ), candidata do `decisor_k` (P < V_cons,I, margem ≤ 90%) e não banco nem
      seguradora; nenhuma compra sem a aprovação no QMJ no mês da compra; toda abertura da CX_K é do grupo do K;
    - toda venda pela tese quebrada (c) é de posição não aprovada no mês, com 12 meses ou mais desde a 1ª compra, com
      k ≥ 2 e sem tese realizada; nenhuma tese quebrada antes de 12 meses; toda posição não aprovada com 12 meses ou mais
      é vendida na rodada (a regra é cumprida); a não aprovada dentro dos 12 meses fica e não recebe caixa;
    - as vendas (c) executadas são as decididas com negócio, e a coluna `vendas_quebrada_qualidade_periodo` as conta.
    Há vendas (c) e posições mantidas sem aprovação dentro dos 12 meses (o teste não é vazio).
    """
    vc, aval = ctx.valor_combinado(), ctx.qualidade()
    aprov = aval.aprovada["QMJ"]
    fin = ctx._qualidade["insumos"].financeira
    grupo = estudo.grupo_k(ctx)
    dec = tese.decisor_k(vc, aprov)
    pos = {tk: k for k, tk in enumerate(ctx.tickers)}
    per, dados = ctx.periodos, ctx.dados(cen[1])
    rod = portfolio.calendario_rodadas(per, cen[0])
    falhas = []
    contagem = defaultdict(int)
    r, g = trajetorias[("K", cen, 0)]
    hp = r.holdings_por_periodo
    for t, k, _ in _compras(r, dados, per, pos):
        tk = ctx.tickers[k]
        nova = tk not in (hp[per[t - 1]] if t else {})
        contagem["aberturas" if nova else "reforços"] += 1
        if not rod[t] or not dados.preco_negociado[t, k]:
            falhas.append(f"K {per[t]} {tk}: compra fora de rodada ou sem negócio")
        if not aprov[t, k]:
            falhas.append(f"K {per[t]} {tk}: compra sem aprovação no QMJ no mês")
        if not grupo[t, k]:
            falhas.append(f"K {per[t]} {tk}: compra fora do grupo do K")
        if not dec.candidata[t, k]:
            falhas.append(f"K {per[t]} {tk}: compra de não candidata")
        if fin[k]:
            falhas.append(f"K {per[t]} {tk}: banco/seguradora comprado")
    for s in SEMENTES:
        rx, _ = trajetorias[("CX_K", cen, s)]
        for t, k, _ in _compras(rx, dados, per, pos):
            tk = ctx.tickers[k]
            if tk not in (rx.holdings_por_periodo[per[t - 1]] if t else {}) and not grupo[t, k]:
                falhas.append(f"CX_K s{s} {per[t]} {tk}: abertura fora do grupo do K")
    decididas_c = set()
    for reg in g.rodadas:
        t = reg["t"]
        vend = dict(reg["vender"])
        for i in reg["abertas"]:
            tk, mc = ctx.tickers[i], reg["mes_compra"][i]
            motivo = vend.get(i)
            dentro = mc >= 0 and t - mc < tese.PERMANENCIA_QUEBRADA_MESES
            realizada = bool(vc.avaliavel[t, i] and dec.preco_sinal[t, i] > 0 and np.isfinite(dec.v_venda[t, i])
                             and dec.preco_sinal[t, i] >= dec.v_venda[t, i])
            if motivo == "quebrada_qualidade":
                contagem["(c) decididas"] += 1
                if aprov[t, i] or dentro or mc < 0 or not vc.avaliavel[t, i] or realizada:
                    falhas.append(f"K {per[t]} {tk}: tese quebrada (c) fora da regra")
                if dados.preco_negociado[t, i]:
                    decididas_c.add((per[t], tk))
            if motivo in ("quebrada", "quebrada_qualidade") and dentro:
                falhas.append(f"K {per[t]} {tk}: tese quebrada antes de 12 meses")
            if not aprov[t, i] and not dentro and motivo is None:
                falhas.append(f"K {per[t]} {tk}: a regra (c) mandava vender")
            if not aprov[t, i] and dentro and motivo is None:
                contagem["mantidas sem aprovação nos 12 meses"] += 1
                if i in reg["alvo"]:
                    falhas.append(f"K {per[t]} {tk}: não aprovada recebeu caixa")
    executadas = {(v["periodo"], v["ticker"]) for v in r.vendas if v["motivo"] == "quebrada_qualidade"}
    if executadas != decididas_c:
        falhas.append("vendas (c) executadas ≠ decididas com negócio")
    por_mes = defaultdict(int)
    for p, _ in executadas:
        por_mes[p] += 1
    col = r.historico["vendas_quebrada_qualidade_periodo"]
    if [int(col.loc[p]) for p in per] != [por_mes[p] for p in per]:
        falhas.append("vendas_quebrada_qualidade_periodo ≠ vendas (c) executadas")
    if not (r.historico["vendas_quebrada_periodo"] >= col).all():
        falhas.append("vendas (c) fora das vendas pela tese quebrada")
    assert not falhas, falhas[:10]
    assert contagem["aberturas"] > 0 and contagem["(c) decididas"] > 0, dict(contagem)
    assert contagem["mantidas sem aprovação nos 12 meses"] > 0, dict(contagem)


# ---------------------------------------------------------------------------
# 4. A régua do J dentro do K
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ctx_j():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    c = estudo.preparar_contexto(config.ConfigBacktest.carregar_yaml(CONFIG_J))
    c.qualidade()
    return c


def test_4_regua_do_j_dentro_do_k_e_o_j_principal_sozinho(ctx, ctx_j, esc, producao):
    """
    A régua do J dentro do K (`J_QMJ`, `guarda_agenda=False`) é o J principal (QMJ, regra principal) do estudo J rodado
    sozinho no contexto do J, com a mesma semente: o mesmo painel (meses, tickers, universo), a mesma aprovação do QMJ,
    a mesma semente, N e aporte; no cenário principal, cada simulação (o quadro inteiro) e a trajetória ilustrativa
    (alvo, vendas, posições, histórico) são bit a bit as do J sozinho. A mesma régua com `guarda_agenda=True` dá as
    mesmas decisões e guarda, por semente, a agenda que o J sozinho guarda; com `False`, nada é guardado.
    """
    assert list(ctx_j.periodos) == list(ctx.periodos) and list(ctx_j.tickers) == list(ctx.tickers)
    assert np.array_equal(ctx_j.mascara(apenas_escolhidos=True), esc)
    assert _iguais(ctx_j.qualidade().aprovada["QMJ"], ctx.qualidade().aprovada["QMJ"])
    for campo in ("seed_base", "n", "periodo_inicio", "periodo_fim", "aliquota_ganho_capital", "remunerar_caixa_cdi",
                  "deslistagem"):
        assert getattr(ctx_j.cfg, campo) == getattr(ctx.cfg, campo), campo
    v_k = _variantes_k(ctx.cfg)["J_QMJ"]
    assert not v_k.guarda_agenda and v_k.mecanismo == "tese" and not v_k.deterministico
    v_j = estudo.variante_qualidade("QMJ", "principal")
    chave_ag = (CEN_Q[0], CEN_Q[1], ctx.cfg.n, CEN_Q[2], CEN_Q[3])
    r_k, mc_k = producao["J_QMJ"]
    assert ("J_QMJ",) + chave_ag not in ctx._agendas, "a régua do J guardou agendas"
    r_j, mc_j = _rodar_com_mc(ctx_j, v_j, CEN_Q)
    fim = len(ctx.periodos) - 1
    falhas = [f"J dentro do K × J sozinho: {x}" for x in _comparar_ate(r_k.ilustrativa, r_j.ilustrativa, ctx.periodos, fim)]
    falhas += [f"simulações J dentro do K × J sozinho: {x}" for x in _difs(mc_k, mc_j)]
    r_g, mc_g = _rodar_com_mc(ctx, dataclasses.replace(v_k, guarda_agenda=True), CEN_Q)
    falhas += [f"guarda_agenda: {x}" for x in _comparar_ate(r_k.ilustrativa, r_g.ilustrativa, ctx.periodos, fim)]
    falhas += [f"guarda_agenda simulações: {x}" for x in _difs(mc_k, mc_g)]
    ag_k = ctx._agendas.pop(("J_QMJ",) + chave_ag)
    ag_j = ctx_j._agendas[("QMJ",) + chave_ag]
    if sorted(ag_k) != sorted(ag_j):
        falhas.append("sementes das agendas")
    else:
        falhas += [f"agenda s{s} {c}" for s in ag_k for c in ("vendas", "posicoes", "fracao")
                   if not _iguais(getattr(ag_k[s], c), getattr(ag_j[s], c))]
    assert not falhas, falhas[:10]
