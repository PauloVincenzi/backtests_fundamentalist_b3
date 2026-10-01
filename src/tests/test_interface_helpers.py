"""Funções puras da exportação da interface (decisão nº156): checkpoints de composição, teto de N e pacote de abas."""
import numpy as np

from engine import interface_export


def test_m_referencia_e_unitario():
    assert interface_export.M_REFERENCIA == 1.0


def test_checkpoints_de_composicao_incluem_as_pontas():
    ns = list(range(1, 41))
    cp = interface_export._ns_checkpoint_composicao(ns)
    assert cp[0] == 1 and cp[-1] == 40 and len(cp) == 6
    assert interface_export._ns_checkpoint_composicao([1, 2, 3]) == [1, 2, 3]


def test_n_maximo_sensato_limita_pelo_universo():
    mascara = np.zeros((3, 50), dtype=bool)
    mascara[:, :7] = True
    assert interface_export.n_maximo_sensato(mascara) == 7
    assert interface_export.n_maximo_sensato(np.ones((2, 100), dtype=bool)) == 40
    assert interface_export.n_maximo_sensato(np.zeros((2, 5), dtype=bool)) == 1


def test_pacote_com_aba_pendente():
    pacote = interface_export.montar_pacote_interface("E", [
        {"chave": "P_L", "rotulo": "P/L", "payload": {"tickers": [1, 2, 3]}},
        {"chave": "DCF", "rotulo": "DCF", "pendente": {"motivo": "falta WACC"}},
    ])
    assert pacote["abas"][0]["n_universo_total"] == 3
    assert pacote["abas"][1]["pendente"]["motivo"] == "falta WACC"
