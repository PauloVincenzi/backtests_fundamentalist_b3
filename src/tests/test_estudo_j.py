"""
Estudo J (nº244, nº245): testes da implementação, ao lado dos de especificação (`test_estudo_j_spec.py`, do agente T) e
da auditoria de vieses (`test_vieses_j.py`, do agente V3):

- o ΔMARGIN com receita ≤ 0 vale 0, como o GMAR (achado da reimplementação independente, V2);
- o Monte Carlo em processos (`B3_PROCESSOS`) dá o mesmo resultado, bit a bit, que o laço sequencial, nos três
  motores e na CX do J por simulação;
- o `_janela` do H com os parâmetros padrão é o de antes (o J lê os mesmos exercícios com mais campos);
- com `data/`: os inícios do `config.yaml` são os da regra (seção 8.1 do `METODO.md`) e as agendas por simulação da CX
  são liberadas depois do uso.
"""
from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, data_io, estudo, monte_carlo, portfolio, qualidade, selection, tese
from sintetico import painel_aleatorio

RAIZ = Path(__file__).resolve().parents[2]
CONFIG_J = RAIZ / "cases" / "J_qualidade" / "config.yaml"


def _ex_base(T=1, K=1):
    """Exercícios com todos os campos = 1 nas 7 posições (a forma de `qualidade.calcular_sinais`)."""
    return {c: np.ones((T, K, qualidade.JANELA_EXERCICIOS)) for c in qualidade.CAMPOS}


def _sinais(ex):
    T, K = ex["LL"].shape[:2]
    um = np.ones((T, K, qualidade.JANELA_EXERCICIOS))
    return qualidade.calcular_sinais(ex, np.full((T, K), 0.8), np.full(T, 0.1), 0.05 * um, um)


@pytest.mark.parametrize("rec_t, rec_t1", [(0.0, 10.0), (10.0, -5.0), (-1.0, -1.0)])
def test_dmargin_com_receita_nao_positiva_vale_zero(rec_t, rec_t1):
    # V2 (nº245): sem receita positiva a margem não existe; o sinal vale 0 (não passa), como o GMAR, e o F-score continua
    # avaliável (antes, NaN tirava a empresa das avaliáveis e do grupo da CX)
    ex = _ex_base()
    ex["REC"][0, 0, qualidade.T_], ex["REC"][0, 0, qualidade.T1] = rec_t, rec_t1
    ex["LB"][0, 0, qualidade.T_], ex["LB"][0, 0, qualidade.T1] = 5.0, 1.0
    s = _sinais(ex)
    assert s["DMARGIN"][0, 0] == 0.0
    q = qualidade.avaliar(s, np.array([False]))
    assert q.avaliavel["FSCORE"][0, 0]


def test_dmargin_com_receita_positiva_compara_as_margens():
    ex = _ex_base()
    ex["REC"][0, 0, qualidade.T_], ex["REC"][0, 0, qualidade.T1] = 10.0, 10.0
    ex["LB"][0, 0, qualidade.T_], ex["LB"][0, 0, qualidade.T1] = 5.0, 4.0
    assert _sinais(ex)["DMARGIN"][0, 0] == 1.0
    ex["LB"][0, 0, qualidade.T_] = 3.0
    assert _sinais(ex)["DMARGIN"][0, 0] == 0.0
    ex["LB"][0, 0, qualidade.T_] = np.nan
    assert np.isnan(_sinais(ex)["DMARGIN"][0, 0])


# ---------------------------------------------------------------------------
# Monte Carlo em processos = laço sequencial, bit a bit (nº245)
# ---------------------------------------------------------------------------


def _painel():
    d = painel_aleatorio(T=36, K=12, seed=3)
    negociado = np.ones_like(d.presente, dtype=bool)
    negociado[5:8, 2] = False
    return dataclasses.replace(d, preco_negociado=negociado)


def _comparar(motor, sel, mascara, **extras):
    d = _painel()
    kw = dict(n=4, m=100.0, n_sims=monte_carlo.MINIMO_PARALELO + 5, seed_base=11, remunerar_caixa_cdi=np.full(36, 0.005),
              motor=motor, motor_kwargs=extras)
    um = monte_carlo.rodar_monte_carlo(d, mascara, sel, processos=1, **kw)
    varios = monte_carlo.rodar_monte_carlo(d, mascara, sel, processos=3, **kw)
    pd.testing.assert_frame_equal(um, varios)
    return um


def test_monte_carlo_em_processos_igual_ao_sequencial_nunca_vende():
    _comparar(portfolio.simular_carteira, selection.selecionar_aleatorio, _painel().presente.copy())


def test_monte_carlo_em_processos_igual_ao_sequencial_tese_e_cx_por_simulacao():
    d = _painel()
    rng = np.random.default_rng(5)
    aprovada = rng.random(d.preco.shape) < 0.4
    mascara = d.presente.copy()
    mc = _comparar(portfolio.simular_carteira_tese, tese.DecisorAprovacao(aprovada, permanencia=6), mascara,
                   aliquota_ganho_capital=0.15)
    agendas = {11 + int(i): tese.Agenda.da_trajetoria(g) for i, g in mc.groupby("sim", sort=True)}
    _comparar(portfolio.simular_carteira_tese, tese.DecisorEspelhoPorSimulacao(agendas), mascara, aliquota_ganho_capital=0.15)


def test_monte_carlo_em_processos_igual_ao_sequencial_rotativo():
    _comparar(portfolio.simular_carteira_rotativa, selection.selecionar_aleatorio, _painel().presente.copy(),
              aliquota_ganho_capital=0.15)


def test_monte_carlo_seletor_nao_serializavel_roda_no_laco():
    # uma função local não vai a outro processo: o Monte Carlo volta ao laço, com o mesmo resultado
    def local(idx, n, rng, periodo):
        return selection.selecionar_aleatorio(idx, n, rng, periodo)

    _comparar(portfolio.simular_carteira, local, _painel().presente.copy())


def test_janela_do_h_com_os_parametros_padrao_e_a_de_antes():
    # o J lê os exercícios pelo mesmo `_janela` com campos e tamanho próprios; o padrão continua o do H (nº224)
    import inspect

    from engine import valor_justo

    assinatura = inspect.signature(valor_justo._janela)
    assert assinatura.parameters["campos"].default == valor_justo.CAMPOS_ANUAIS
    assert assinatura.parameters["janela_anos"].default == valor_justo.JANELA_ANOS == 5


# ---------------------------------------------------------------------------
# Com dados
# ---------------------------------------------------------------------------


@pytest.mark.dados
def test_inicios_do_config_sao_os_da_regra():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_J)
    ctx = estudo.preparar_contexto(dataclasses.replace(cfg, periodo_inicio="1997-01"))
    inicios = estudo.inicios_por_cobertura(ctx)
    assert inicios == cfg.extra["inicio_estrategia"]
    assert cfg.periodo_inicio == max(inicios.values())


@pytest.mark.dados
def test_cx_do_j_usa_a_agenda_de_cada_simulacao_e_a_libera():
    if not data_io.BASE_FINAL_PATH.exists():
        pytest.skip("data/ não existe neste ambiente")
    cfg = config.ConfigBacktest.carregar_yaml(CONFIG_J)
    ctx = estudo.preparar_contexto(cfg)
    vs = {v.chave: v for v in estudo.variantes_do_estudo(cfg)}
    args = ("Q", "carteira", cfg.n)
    kw = dict(n_sims=3, custo="corretagem", aporte=12000.0)
    estudo.rodar_variante(ctx, vs["FSCORE"], *args, **kw)
    chave = ("FSCORE", "Q", "carteira", cfg.n, "corretagem", 12000.0)
    agendas = ctx._agendas[chave]
    assert sorted(agendas) == [cfg.seed_base + i for i in range(3)]
    r = estudo.rodar_variante(ctx, vs["CX_FSCORE"], *args, **kw)
    assert chave not in ctx._agendas  # liberadas depois de a CX ler
    # a ilustrativa da CX (semente base) segue as posições da agenda da semente base; difere só quando a posição sorteada
    # pela CX fica sem negócio ou tem fim de série num mês diferente do da estratégia (o espelho do H, nº224/nº235)
    pos_cx = r.ilustrativa.historico["n_ativos_carteira"].to_numpy()
    aderencia = float((pos_cx == agendas[cfg.seed_base].posicoes).mean())
    assert aderencia > 0.8, aderencia


# ---------------------------------------------------------------------------
# DecisorAprovacao: as decisões de implementação da nº245
# ---------------------------------------------------------------------------


class _Dados:
    preco_negociado = None


def test_posicao_sem_mes_de_compra_vende_sem_prazo():
    # como no DecisorTese do H: sem o mês da 1ª compra não há proteção de prazo
    aprovada = np.zeros((3, 2), dtype=bool)
    estado = tese.DecisorAprovacao(aprovada, permanencia=12).iniciar(_Dados(), np.ones((3, 2), dtype=bool), 10,
                                                                   np.random.default_rng(0))
    d = estado.rodada(1, np.array([5.0, 0.0]), np.array([-1, -1]), np.array([10.0, 10.0]))
    assert d.vender == [(0, "quebrada")]
    d = estado.rodada(1, np.array([5.0, 0.0]), np.array([0, -1]), np.array([10.0, 10.0]))
    assert d.vender == []  # com o mês da compra, o prazo de 12 meses vale


def test_reforco_so_no_universo():
    # a aberta aprovada fora do universo do mês fica, mas não recebe caixa (a candidata do H exige o universo)
    aprovada = np.ones((2, 2), dtype=bool)
    universo = np.array([[True, True], [False, True]])
    estado = tese.DecisorAprovacao(aprovada).iniciar(_Dados(), universo, 10, np.random.default_rng(0))
    d = estado.rodada(1, np.array([5.0, 5.0]), np.array([0, 0]), np.array([10.0, 10.0]))
    assert d.vender == [] and d.alvo == [1]
