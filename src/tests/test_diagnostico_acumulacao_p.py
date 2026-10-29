"""
Testes sintéticos da alocação 1/n do diagnóstico de acumulação do P (nº269, `src/scripts/diagnostico_acumulacao_p.py`):
a regra da 4.4 da nº270 com o custo como valor das posições, sem dado.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))
from diagnostico_acumulacao_p import alocar_1n  # noqa: E402


def test_sem_candidata_nada_e_comprado():
    assert alocar_1n(1000.0, np.array([500.0, 0.0]), np.array([False, False])).sum() == 0


def test_carteira_vazia_e_uma_candidata_recebe_todo_o_caixa():
    # n = 1: o alvo é o patrimônio inteiro — a concentração da fase de construção
    compra = alocar_1n(84000.0, np.zeros(3), np.array([False, True, False]))
    assert compra.tolist() == [0.0, 84000.0, 0.0]


def test_primeiro_ate_o_alvo_as_abaixo_dele():
    # posições 600 (A, candidata) e 0; caixa 300; candidatas A e B; n = 2, alvo = 450: A já passa do alvo, B recebe tudo
    compra = alocar_1n(300.0, np.array([600.0, 0.0]), np.array([True, True]))
    assert compra.tolist() == pytest.approx([0.0, 300.0])


def test_sobra_em_partes_iguais_entre_todas_as_candidatas():
    # A 100, B 100 (candidatas), caixa 400: n = 2, alvo 300; (i) 200 para cada uma; nada sobra
    assert alocar_1n(400.0, np.array([100.0, 100.0]), np.array([True, True])).tolist() == pytest.approx([200.0, 200.0])
    # A 300 (candidata), B 100 (não candidata), C nova; caixa 200: n = 3, alvo 200; (i) C recebe 200 e a sobra é 0
    compra = alocar_1n(200.0, np.array([300.0, 100.0, 0.0]), np.array([True, False, True]))
    assert compra.tolist() == pytest.approx([0.0, 0.0, 200.0])
    # A 100, B 100, caixa 1000 (n = 2, alvo 600): (i) 500 + 500; uma só candidata, A: (i) 500, (ii) sobra 500 para A
    compra = alocar_1n(1000.0, np.array([100.0, 100.0]), np.array([True, False]))
    assert compra.tolist() == pytest.approx([1000.0, 0.0])


def test_posicao_nao_candidata_conta_em_n_e_nao_recebe():
    compra = alocar_1n(300.0, np.array([0.0, 900.0, 0.0]), np.array([True, False, True]))
    # n = 3, alvo 400: A e C abaixo, 150 cada; B não recebe
    assert compra.tolist() == pytest.approx([150.0, 0.0, 150.0])


def test_teto_prende_o_caixa():
    # carteira vazia, 1 candidata, teto de 10%: compra só 10% do patrimônio, o resto espera
    compra = alocar_1n(1000.0, np.zeros(2), np.array([True, False]), teto=0.10)
    assert compra.tolist() == pytest.approx([100.0, 0.0])


def test_caixa_sempre_conservado():
    rng = np.random.default_rng(0)
    for _ in range(200):
        custo = rng.choice([0.0, 1.0], size=8) * rng.uniform(0, 1000, size=8)
        cand = rng.random(8) < 0.4
        caixa = float(rng.uniform(0, 3000))
        compra = alocar_1n(caixa, custo, cand)
        assert compra.min() >= -1e-9
        assert (compra[~cand] == 0).all()
        assert compra.sum() == pytest.approx(caixa if cand.any() else 0.0)
