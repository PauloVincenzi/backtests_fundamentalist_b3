"""
A medição sem retorno do viés da perda total (nº282, `src/scripts/vies_perda_total.py`): o preço constante transforma
unidades em custo, e o evento (c) sai com o peso a custo do mês anterior. Resposta calculada à mão.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "scripts"))

import vies_perda_total as v  # noqa: E402
from engine import portfolio  # noqa: E402
from sintetico import dados, selecionar_por_periodo  # noqa: E402


def test_peso_a_custo_do_evento_c():
    # 3 papéis; T2 sai depois de P2 (c); T0 sai depois de P2 também, mas é (b) e não conta
    preco = np.array([[10.0, 50.0, 3.0], [20.0, 40.0, 6.0], [30.0, 30.0, 9.0], [0.0, 20.0, 0.0], [0.0, 10.0, 0.0]])
    presente = preco > 0
    d = dados(preco, presente=presente, tipo_saida=np.array(["b", "", "c"], dtype=object), sucessor=np.full(3, -1))
    custo = v.dados_a_custo(d)
    assert (custo.preco == np.where(presente, 1.0, 0.0)).all() and not custo.dividendo_por_acao.any()
    # P0 compra T0 e T2 (500 cada); P1 compra T1 e T2 (500 cada): T2 custa 1000 de 2000 no fim de P2
    sel = selecionar_por_periodo({"P0": [0, 2], "P1": [1, 2]})
    r = portfolio.simular_carteira(custo, np.ones((5, 3), bool), sel, n=2, m=1000.0, seed=0, reinvestir_dividendos=False,
                                   guardar_holdings=True, rebalancear=np.array([True, True, False, False, False]))
    ev = v.eventos_c(custo, r)
    assert len(ev) == 1
    assert ev[0]["ticker"] == "T2" and ev[0]["mes"] == "P3" and ev[0]["custo"] == 1000.0
    assert ev[0]["peso a custo"] == 0.5 and ev[0]["posições"] == 3
