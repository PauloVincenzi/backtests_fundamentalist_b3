"""
Regressão bit a bit de A–K com as opções novas do P desligadas (nº272): a alocação 1/n (`alocacao="teto"` é o padrão do
motor de tese) e a saída (c) ao último preço (`deslistagem: sucessao`, o padrão); e de A–P com a troca documentada
desligada (`eventos_societarios: nenhum`, o padrão; nº280). Uma variante de cada estudo, no
cenário principal, re-simulada com o motor atual, tem de reproduzir exatamente a quota mediana exportada em
`results/<estudo>/Q_carteira_corretagem_a12000/equity_curve.parquet`. Só a igualdade é conferida; nenhum número é
mostrado. Precisa de `data/` e de `results/` exportado (pula sem eles).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, estudo

pytestmark = pytest.mark.dados

RAIZ = Path(__file__).resolve().parents[2]
PRINCIPAL = config.CENARIO_PRINCIPAL
# (pasta do estudo, chave da variante): a 1ª estratégia de cada estudo, e a régua aleatória onde ela é a variante
CASOS = [("A_aleatorio_universo", "A"), ("B_aleatorio_setorial", "Financeiro"), ("C_crescimento_vs_dividendos", "Dividendos"), ("D_aleatorio_timing_valuation", "D"),
         ("E_ranking_valuation", "P_L"), ("F_rotacao_valuation", "P_L"), ("G_rotacao_venda_lenta", "P_L"),
         ("H_valor_justo", "LR"), ("I_valor_justo_combinado", "COM_CONFIANCA"), ("J_qualidade", "QMJ_NUNCA"),
         ("K_qualidade_valor", "K"), ("P_proprietario", "P"), ("P_proprietario", "P_BASE")]


@pytest.mark.parametrize("pasta, chave", CASOS, ids=[f"{p}-{c}" for p, c in CASOS])
def test_a_k_reproduzidos_bit_a_bit_com_as_opcoes_do_p_desligadas(pasta, chave):
    exportado = RAIZ / "results" / pasta / PRINCIPAL / "equity_curve.parquet"
    if not exportado.exists():
        pytest.skip(f"{pasta}: sem exportação do cenário principal")
    cfg = config.ConfigBacktest.carregar_yaml(RAIZ / "cases" / pasta / "config.yaml")
    assert cfg.eventos_societarios == "nenhum"  # a troca documentada (nº280) fica desligada em A–P
    if not pasta.startswith("P_"):
        assert cfg.deslistagem == "sucessao"  # a opção (c) ao último preço fica desligada em A–K
    ctx = estudo.preparar_contexto(cfg)
    variantes = {v.chave: v for v in estudo.variantes_da_rodada(cfg)}
    v = variantes[chave]
    assert v.alocacao == ("1n" if pasta.startswith("P_") else "teto")
    c = config.como_cenario(PRINCIPAL)
    aporte = config.aporte_do_cenario(c, cfg.aporte_anual)
    r = estudo.rodar_variante(ctx, v, c.frequencia, c.tratamento, cfg.n, custo=c.custo, aporte=aporte, guardar_holdings=False)
    esperado = pd.read_parquet(exportado)[f"quota_{chave}_mediana"]
    obtido = r.quota["mediana"].reindex(esperado.index)
    a, b = obtido.to_numpy(dtype=float), esperado.to_numpy(dtype=float)
    assert np.array_equal(np.isnan(a), np.isnan(b))
    assert np.array_equal(a[~np.isnan(a)], b[~np.isnan(b)]), f"{pasta} · {chave}: a quota mudou com o motor do P"
