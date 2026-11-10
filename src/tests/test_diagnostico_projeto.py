"""
Testes sintéticos do diagnóstico do projeto (nº262), de resultado conhecido, antes de aplicar as medidas aos dados:
o Sharpe deflacionado contra o exemplo numérico de Bailey & López de Prado (2014), o N efetivo nos dois extremos da
eq. 9, o PBO por CSCV em ruído puro e com uma estratégia de habilidade real, a exposição numa trajetória montada à mão
e as medidas contra o CDI.
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import diagnostico_projeto as dp  # noqa: E402


def test_dsr_reproduz_o_exemplo_do_artigo():
    # SR anualizado 2,5 em 5 anos diários (T = 1250, 250 por ano), V[SR] anualizada 1/2, N = 100, γ₃ = −3, γ₄ = 10:
    # o artigo dá DSR ≈ 0,9004 e, com N = 46, ≈ 0,9505
    sr, var = 2.5 / math.sqrt(250), 0.5 / 250
    assert dp.sharpe_deflacionado(sr, 1250, -3, 10, var, 100) == pytest.approx(0.9004, abs=5e-4)
    assert dp.sharpe_deflacionado(sr, 1250, -3, 10, var, 46) == pytest.approx(0.9505, abs=5e-4)


def test_dsr_normal_aceita_mais_tentativas():
    # com retornos normais (γ₃ = 0, γ₄ = 3) o artigo diz que o DSR só cai abaixo de 0,95 depois de N = 88
    sr, var = 2.5 / math.sqrt(250), 0.5 / 250
    assert dp.sharpe_deflacionado(sr, 1250, 0, 3, var, 87) >= 0.95
    assert dp.sharpe_deflacionado(sr, 1250, 0, 3, var, 90) < 0.95


def test_sr0_cresce_com_n_e_e_zero_com_uma_tentativa():
    assert dp.sr0_esperado(0.01, 1) == 0.0
    assert dp.sr0_esperado(0.01, 10) < dp.sr0_esperado(0.01, 100)


def test_n_efetivo_nos_extremos():
    assert dp.n_efetivo(0.0, 60) == 60
    assert dp.n_efetivo(1.0, 60) == 1
    x = np.random.default_rng(0).normal(size=(500, 1))
    assert dp.correlacao_media(np.hstack([x, x, x])) == pytest.approx(1.0)


def test_pbo_ruido_puro_perto_de_meio():
    m = np.random.default_rng(1).normal(0, 0.05, size=(480, 30))
    assert 0.3 < dp.pbo_cscv(m)["pbo"] < 0.7


def test_pbo_com_habilidade_real_perto_de_zero():
    rng = np.random.default_rng(2)
    m = rng.normal(0, 0.05, size=(480, 30))
    m[:, 7] += 0.04  # Sharpe mensal ~0,8: a melhor no treino é ela e ela continua no topo do teste
    r = dp.pbo_cscv(m)
    assert r["pbo"] < 0.05
    assert int(np.argmax(r["escolhidas"])) == 7


def test_pbo_numero_de_combinacoes_e_t_multiplo_de_s():
    m = np.random.default_rng(3).normal(size=(64, 5))
    assert dp.pbo_cscv(m, s=8)["n_combinacoes"] == math.comb(8, 4)
    with pytest.raises(ValueError):
        dp.pbo_cscv(np.zeros((65, 5)), s=8)


def test_exposicao_metade_investida():
    # metade em ações (2% ao mês), metade no caixa (1% ao mês), rebalanceado a 50/50 todo mês, sem aporte
    meses = [f"2001-{k:02d}" for k in range(1, 14)]
    v, linhas = 100.0, []
    for k, p in enumerate(meses):
        if k == 0:
            linhas.append({"periodo": p, "valor_carteira": v, "valor_antes_aporte": 0.0, "caixa_ocioso_fim_periodo": v / 2,
                           "juros_caixa_periodo": 0.0})
            continue
        juros = 0.01 * v / 2
        antes = v + 0.02 * v / 2 + juros
        v = antes
        linhas.append({"periodo": p, "valor_carteira": v, "valor_antes_aporte": antes, "caixa_ocioso_fim_periodo": v / 2,
                       "juros_caixa_periodo": juros})
    d = dp.exposicao(pd.DataFrame(linhas).set_index("periodo"))
    assert d["fracao_tempo_investido"] == 1.0
    assert d["fracao_capital_investido"] == pytest.approx(0.5)
    assert d["retorno_anual_investido"] == pytest.approx(1.02 ** 12 - 1)
    assert d["retorno_anual_caixa"] == pytest.approx(1.01 ** 12 - 1)
    assert d["contribuicao_investido"] == pytest.approx(0.12)
    assert d["contribuicao_caixa"] == pytest.approx(0.06)
    assert d["contribuicao_investido"] + d["contribuicao_caixa"] == pytest.approx(d["retorno_medio_anual"])


def test_maior_periodo_abaixo_e_janelas():
    q_ref = pd.Series(np.ones(10))
    q = pd.Series([1.0, 1.1, 1.0, 0.9, 1.05, 1.12, 1.0, 1.0, 1.0, 1.0])
    # do pico 1,1 (t=1) à recuperação em t=5: 4 meses; do pico 1,12 (t=5) ao fim sem recuperar: 4 meses, empata,
    # fica o primeiro, recuperado
    assert dp.maior_periodo_abaixo(q, q_ref) == (4, True)
    q2 = pd.Series([1.0, 1.1, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0])
    assert dp.maior_periodo_abaixo(q2, q_ref) == (8, False)
    sobe = pd.Series(1.01 ** np.arange(10))
    assert dp.fracao_janelas_acima(sobe, q_ref, 3) == 1.0
    assert dp.fracao_janelas_acima(q_ref, sobe, 3) == 0.0


def test_conjunto_de_60_estrategias():
    e = dp.estrategias()
    assert len(e) == 60 and e["id"].is_unique
    assert e.groupby("estudo").size().to_dict() == {"E": 8, "F": 8, "G": 8, "H": 13, "H_ord": 6, "I": 4, "J": 12, "K": 1}


def test_inicio_unico_pelas_copias_de_2001():
    # nº298, A8-10: o E, o F e o G entram pelas cópias que nascem em 2001 dentro do H, como H–K
    e = dp.estrategias().set_index("id")
    assert (e.loc[[i for i in e.index if i[0] in "EFG" and i[1] == ":"], "pasta"] == "H").all()
    assert e.loc["E:QE_P_L", "regua"] == "A_ref" and e.loc["F:QF_P_L", "regua_sem_cx"]
    assert all(p == "H" for bloco in ("E", "F", "G") for p, _ in dp.principais()[bloco])


def test_pbo_recusa_colunas_identicas_e_as_copias_saem():
    # nº298, A4-04 e A4-05: as cópias exatas empatam no treino e no teste (logit 0, contado como sobreajuste)
    rng = np.random.default_rng(1)
    m = rng.normal(size=(64, 4))
    m = np.column_stack([m, m[:, 1]])
    with pytest.raises(ValueError, match="idênticas"):
        dp.pbo_cscv(m, 8)
    df = pd.DataFrame(m, columns=["a", "b", "c", "d", "b2"])
    sem, saem = dp.sem_copias(df)
    assert list(sem.columns) == ["a", "b", "c", "d"] and saem == [("b2", "b")]
    nulo = dp.pbo_nulo(64, 6, 0.5, s=8, sementes=5)
    assert len(nulo) == 5 and ((nulo >= 0) & (nulo <= 1)).all()
