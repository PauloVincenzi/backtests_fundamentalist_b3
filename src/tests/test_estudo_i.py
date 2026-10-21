"""
O Estudo I (nº230, nº232) no código: o valor combinado sobre as fórmulas do H (`calcular`), o `config.yaml` congelado,
a lista de variantes, as medidas na compra, as peças novas da inferência (o IC da Hi2) e a janela opcional da
robustez. Os casos da especificação escritos antes da implementação estão em `test_estudo_i_spec.py`.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine import config, estudo, metrics, portfolio, robustez, tese, valor_justo as vj
from sintetico import dados
from test_valor_justo import _insumos

RAIZ = Path(__file__).resolve().parents[2]
CFG_I = RAIZ / "cases" / "I_valor_justo_combinado" / "config.yaml"


def test_lucro_residual_com_lucro_anormal_negativo_inverte_os_cenarios_e_tira_a_empresa():
    # LL = 5 com PL 100: xᵃ = 5 − ke·100 < 0 nos 3 cenários (ke 11%, 10%, 9%: −6, −5, −4); um ω maior baixa o valor:
    # V_cons = (100 + 0,42/0,69·(−6))/10 ≈ 9,635 > V_base = (100 + 0,62/0,48·(−5))/10 ≈ 9,354 > V_otim ≈ 8,785
    ll = np.full((1, 2, 5), 10.0)
    ll[0, 0] = 5.0
    ins = _insumos(2, janela={"LL": ll, "LL_R": ll.copy()})
    v = vj.calcular(ins, metodos=vj.NUCLEO)
    assert v.valores["LR"]["conservador"][0, 0] == pytest.approx((100 - 0.42 / 0.69 * 6) / 10)
    assert v.valores["LR"]["base"][0, 0] == pytest.approx((100 - 0.62 / 0.48 * 5) / 10)
    assert v.em_ordem("LR")[0].tolist() == [False, True]  # T1 (LL = 10): 9,939 ≤ 10 ≤ 10,304
    vc = vj.combinar(v)
    assert vc.k[0].tolist() == [3, 3]
    assert vc.em_ordem[0].tolist() == [False, True]  # o LR fora de ordem tira T0 do grupo, nas duas variantes
    assert not vc.grupo(False)[0, 0] and not vc.grupo(True)[0, 0]


def test_combinar_nao_altera_os_valores_do_h():
    # o núcleo do H e o H_ord rodam sobre os mesmos arrays: o combinado não pode mexer neles (nº232)
    ins = _insumos(3)
    v = vj.calcular(ins, metodos=vj.NUCLEO)
    v.aplicavel["GORDON"][0, 1] = False  # um método fora da matriz com valor finito
    antes = {m: {c: a.copy() for c, a in d.items()} for m, d in v.valores.items()}
    aplic = {m: a.copy() for m, a in v.aplicavel.items()}
    vj.combinar(v)
    for m in vj.NUCLEO:
        np.testing.assert_array_equal(v.aplicavel[m], aplic[m])
        for c in vj.CENARIOS_VJ:
            np.testing.assert_array_equal(v.valores[m][c], antes[m][c])


def test_config_do_i_congelado():
    """O `config.yaml` do I traz os valores congelados da nº230 (as mesmas constantes do `valor_justo`)."""
    cfg = config.ConfigBacktest.carregar_yaml(CFG_I)
    e = cfg.extra
    assert e["tipo"] == "valor_justo_combinado"
    assert (e["minimo_metodos"], e["limite_divergencia"], e["limite_largura"]) == (
        vj.MINIMO_METODOS, vj.LIMITE_DIVERGENCIA, vj.LIMITE_LARGURA) == (2, 3.0, 1.0)
    assert e["selecoes"] == ["com_confianca", "sem_confianca"] and e["vendas"] == ["base", "otimista"]
    assert e["referencias_h"] == e["referencias_h_ord"] == list(vj.NUCLEO)
    assert (cfg.periodo_inicio, cfg.periodo_fim, cfg.n, cfg.n_sims, cfg.seed_base) == ("2001-01", "2025-12", 10, 500, 42)
    assert cfg.aliquota_ganho_capital == 0.15 and cfg.deslistagem == "sucessao" and cfg.remunerar_caixa_cdi


def test_variantes_do_i():
    """
    As 4 variantes do I (a principal primeiro: a interface lê dela os N), a CX de cada uma depois dela, o núcleo do H e o
    H_ord só no N padrão, sem CX e fora das famílias; chaves e rótulos únicos; nenhum E, F ou G.
    """
    vs = estudo.variantes_do_estudo(config.ConfigBacktest.carregar_yaml(CFG_I))
    chaves = [v.chave for v in vs]
    assert len(set(chaves)) == len(chaves) and len({v.rotulo for v in vs}) == len(vs)
    assert chaves[0] == estudo.CHAVE_PRINCIPAL_I == "COM_CONFIANCA"
    i_vars = [v for v in vs if v.selecao and v.espelho_de is None]
    assert [(v.chave, v.familia) for v in i_vars] == [
        ("COM_CONFIANCA", "combinado_base"), ("COM_CONFIANCA_OTIM", "combinado_otimista"),
        ("SEM_CONFIANCA", "combinado_base"), ("SEM_CONFIANCA_OTIM", "combinado_otimista")]
    for v in i_vars:
        cx = chaves.index("CX_" + v.chave)
        assert cx > chaves.index(v.chave) and vs[cx].selecao == v.selecao and not vs[cx].so_n_padrao
    refs = [v for v in vs if v.familia in (estudo.FAMILIA_REFERENCIA_H, estudo.FAMILIA_REFERENCIA_H_ORD)]
    assert len(refs) == 12 and all(v.so_n_padrao and v.deterministico and estudo.eh_referencia(v) for v in refs)
    assert {v.chave for v in refs} == {p + m + s for p in ("H_", "HORD_") for m in vj.NUCLEO for s in ("", "_OTIM")}
    assert not any(c.startswith("CX_H") for c in chaves)
    assert not any(c.startswith(("QE_", "QF_", "QG_")) for c in chaves)


def test_h_ord_e_o_h_sem_ordem_tem_chaves_proprias_e_o_h_continua_igual():
    # o H (nº224) não muda: mesma chave, rótulo e família; o H_ord ganha prefixo e rótulo próprios
    h, h_ord = estudo.variante_tese("LR", "otimista"), estudo.variante_tese("LR", "otimista", ordem=True)
    assert (h.chave, h.rotulo, h.familia) == ("LR_OTIM", "Lucro residual · venda no V_otim", "nucleo_otimista")
    assert h_ord.chave == "HORD_LR_OTIM" and h_ord.rotulo.startswith("H_ord · ")


def test_medidas_na_compra_somadas_e_medidas_no_operacional():
    """k, D e L de cada compra nova vão para o histórico (somados como a margem) e a média vai para o operacional."""
    T, K = 2, 2
    v = valor_justo_sintetico(T, K)
    preco = np.full((T, K), 10.0)
    vc = vj.combinar(v)
    r = portfolio.simular_carteira_tese(dados(preco), np.ones((T, K), bool), tese.decisor_combinado(vc), n=2, m=100.0,
                                        seed=0, guardar_holdings=True)
    h = r.historico
    # mês 0: T0 (k = 2, D = 18/16, L = 4/17); mês 1: T1 (k = 3, D = 20/12, L = (20 − 14)/18 = 1/3)
    assert h["compras_novas_periodo"].tolist() == [1, 1]
    assert h["metodos_compra_soma_periodo"].tolist() == [2.0, 3.0]
    np.testing.assert_allclose(h["divergencia_compra_soma_periodo"], [18 / 16, 20 / 12])
    np.testing.assert_allclose(h["largura_compra_soma_periodo"], [4 / 17, 1 / 3])
    op = estudo.operacional_da_trajetoria(h, "P0")
    assert op["metodos_media_compra"] == pytest.approx(2.5)
    assert op["divergencia_media_compra"] == pytest.approx((18 / 16 + 20 / 12) / 2)


def valor_justo_sintetico(T, K):
    """T0 candidata desde o mês 0 (LR + Gordon); T1 só no mês 1, com os 3 métodos."""
    nan = np.full((T, K), np.nan)
    valores = {m: {c: nan.copy() for c in vj.CENARIOS_VJ} for m in vj.NUCLEO}
    aplic = {m: np.zeros((T, K), bool) for m in vj.NUCLEO}

    def por(m, t, k, trio):
        for c, x in zip(vj.CENARIOS_VJ, trio):
            valores[m][c][t, k] = x
        aplic[m][t, k] = True

    for t in range(T):
        por("LR", t, 0, (14, 16, 18))
        por("GORDON", t, 0, (16, 18, 20))
    por("LR", 1, 1, (12, 12, 14))
    por("GORDON", 1, 1, (14, 18, 20))
    por("DCF", 1, 1, (16, 20, 26))  # V_I = (14, 18, 20)
    return vj.ValoresJustos(periodos=[f"P{t}" for t in range(T)], tickers=[f"T{k}" for k in range(K)],
                            preco=np.full((T, K), 10.0), valores=valores, aplicavel=aplic)


def test_o_h_nao_ganha_colunas_novas_no_historico():
    # sem `diagnostico_compra` (o H), o histórico do motor não muda de colunas
    preco = np.full((2, 2), 10.0)
    dec = tese.DecisorTese(v_cons=np.full((2, 2), 12.0), v_base=np.full((2, 2), 15.0), v_venda=np.full((2, 2), 15.0),
                           aplicavel=np.ones((2, 2), bool), preco_sinal=preco)
    h = portfolio.simular_carteira_tese(dados(preco), np.ones((2, 2), bool), dec, n=2, m=100.0, seed=0).historico
    assert not [c for c in h.columns if c.endswith("_compra_soma_periodo") and c != "margem_compra_soma_periodo"]


def test_drawdown_e_volatilidade_do_bootstrap_batem_com_o_metrics():
    rng = np.random.default_rng(1)
    r = rng.normal(0.01, 0.06, size=60)
    q = pd.Series(np.concatenate([[1.0], np.cumprod(1 + r)]))
    assert robustez.drawdown_maximo(r) == pytest.approx(metrics.max_drawdown(q))
    assert robustez.volatilidade_anual(r) == pytest.approx(metrics.volatilidade_anualizada(pd.Series(r), periodos_por_ano=12))
    assert robustez.drawdown_maximo(np.array([0.1, 0.2])) == 0.0  # só alta: sem drawdown


def test_ic_da_diferenca_contra_a_mediana_do_grupo():
    # o observado é a estatística da série menos a mediana das do grupo; o IC contém o observado numa série longa
    rng = np.random.default_rng(2)
    a = rng.normal(0.01, 0.03, 240)
    grupo = [rng.normal(0.01, s, 240) for s in (0.05, 0.06, 0.08)]
    idx = robustez.indices_bootstrap_estacionario(240, 2000, 12, np.random.default_rng(3))
    ic = robustez.ic_diferenca_mediana(a, grupo, idx, robustez.volatilidade_anual)
    esperado = robustez.volatilidade_anual(a) - np.median([robustez.volatilidade_anual(g) for g in grupo])
    assert ic["observado"] == pytest.approx(esperado)
    assert ic["ic_inferior"] <= ic["observado"] <= ic["ic_superior"]
    assert ic["ic_superior"] < 0  # vol de 3% contra a mediana de 6%: a diferença é negativa com folga


def test_veredito_das_hipoteses_de_duas_partes():
    assert estudo._veredito_duplo(True, True) == "confirmada"
    assert estudo._veredito_duplo(True, False) == estudo._veredito_duplo(False, True) == "parcial"
    assert estudo._veredito_duplo(False, False) == "refutada"
    assert estudo._veredito_duplo(None, True) == "indisponível"


# ---------------------------------------------------------------------------
# As tabelas do I sobre um resultado sintético com a resposta conhecida (achados da revisão V1, Fase 3)
# ---------------------------------------------------------------------------


def _resultado_sintetico():
    """
    Um `ResultadoEstudo` do I com quotas montadas à mão nos 30 cenários: o I (com confiança) rende 2% ao mês sobre a
    sua CX, tem um tombo de 10% no mês 100 e varia pouco entre os cenários; o H rende menos, cai 20% e varia mais; o
    H_ord rende mais que o I, cai só 5% e só varia pela janela de cada cenário (Q começa em março); a variante sem
    confiança é igual à CX dela (excesso zero).
    """
    cfg = config.ConfigBacktest.carregar_yaml(CFG_I)
    periodos = list(pd.period_range("2001-01", "2025-12", freq="M").astype(str))
    T = len(periodos)
    ruido = np.random.default_rng(7).normal(0.0, 0.005, T)
    ruido_i = np.random.default_rng(8).normal(0.0, 0.01, T)

    def quota(r):
        r = np.asarray(r, dtype=float).copy()
        r[0] = 0.0
        q = pd.Series(np.cumprod(1 + r), index=periodos)
        return pd.DataFrame({"mediana": q, "p10": q, "p90": q})

    def resultado(r, sims=1, cagr_sims=None):
        q = quota(r)
        return estudo.ResultadoVariante(quota=q, valor=q * 1000, ilustrativa=None, n_sims=sims, n=10, cagr_sims=cagr_sims)

    variantes = estudo.variantes_do_estudo(cfg)
    cenarios = config.cenarios_da_grade(base=cfg.aporte_anual)
    resultados, bench, inicio = {}, {}, {}
    for j, c in enumerate(cenarios):
        nome = c.nome
        inicio[nome] = "2001-03" if c.frequencia == "Q" else "2001-01"
        cx = 0.005 + ruido
        i_com = cx + 0.02 + ruido_i  # ruído próprio: um excesso quase constante degenera o t studentizado
        i_com_choque = i_com + 0.0001 * j  # varia um pouco entre os cenários (o H varia mais; o H_ord, menos)
        i_com_choque[100] = -0.10
        for chave, r in (("COM_CONFIANCA", i_com_choque), ("COM_CONFIANCA_OTIM", i_com_choque),
                         ("SEM_CONFIANCA", cx), ("SEM_CONFIANCA_OTIM", cx)):
            resultados[(chave, nome, 10)] = resultado(r)
            resultados[("CX_" + chave, nome, 10)] = resultado(cx, sims=50, cagr_sims=np.full(50, 0.06))
        for m_i, m in enumerate(vj.NUCLEO):
            h = 0.003 + 0.0002 * j + 0.0001 * m_i + ruido
            h[100] = -0.20
            o = i_com + 0.005
            o[100] = -0.05
            for suf in ("", "_OTIM"):
                resultados[("H_" + m + suf, nome, 10)] = resultado(h)
                resultados[("HORD_" + m + suf, nome, 10)] = resultado(o)
        aporte = pd.Series(1000.0, index=periodos)
        bench[nome] = pd.DataFrame({"aporte": aporte, "quota_cdi": quota(np.full(T, 0.005))["mediana"],
                                    "quota_ibovespa": quota(np.full(T, 0.004))["mediana"]})
    return estudo.ResultadoEstudo(cfg=cfg, periodos=periodos, variantes=variantes, cenarios=cenarios,
                                  resultados=resultados, benchmarks=bench, contexto=None, inicio_efetivo=inicio)


@pytest.fixture(scope="module")
def tabela_hip():
    original, n_boot = estudo.tabela_robustez, robustez.N_BOOTSTRAP
    estudo.tabela_robustez = lambda *a, **k: original(*a, **{**k, "n_bootstrap": 400})
    robustez.N_BOOTSTRAP = 400
    try:
        res = _resultado_sintetico()
        return res, estudo.tabela_hipoteses_i(res)
    finally:
        estudo.tabela_robustez, robustez.N_BOOTSTRAP = original, n_boot


def _linha(t, hipotese, componente, janela="2001–2025 (critério)"):
    linha = t[(t["hipotese"] == hipotese) & (t["componente"] == componente) & (t["janela"] == janela)]
    assert len(linha) == 1, (hipotese, componente)
    return linha.iloc[0]


def test_hipoteses_do_i_pelo_criterio_registrado(tabela_hip):
    _, t = tabela_hip
    assert _linha(t, "Hi1", "CAGR do principal × mediana do núcleo")["veredito"] == "confirmada"
    assert _linha(t, "Hi1-ord", "CAGR do principal × mediana do núcleo")["veredito"] == "refutada"
    assert _linha(t, "Hi2a", "drawdown máximo (em módulo)")["veredito"] == "vale"
    assert _linha(t, "Hi2b", "desvio-padrão do CAGR entre os cenários")["veredito"] == "vale"  # o H varia mais
    assert _linha(t, "Hi2", "geral")["veredito"] == "confirmada"
    assert _linha(t, "Hi2a-ord", "drawdown máximo (em módulo)")["veredito"] == "não vale"
    assert _linha(t, "Hi2b-ord", "desvio-padrão do CAGR entre os cenários")["veredito"] == "não vale"  # o H_ord varia menos
    assert _linha(t, "Hi2-ord", "geral")["veredito"] == "refutada"
    assert _linha(t, "Hi3", "geral")["veredito"] == "confirmada"
    assert _linha(t, "Hi4", "diferença dos excessos sobre a própria CX")["veredito"] == "confirmada"
    # a fração dos cenários: o I bate a mediana do H nos 30
    assert _linha(t, "Hi1", "robustez: fração dos cenários (V_base)")["valor I"] == pytest.approx(1.0)


def test_hipoteses_do_i_numeros_a_mao(tabela_hip):
    res, t = tabela_hip
    P = config.CENARIO_PRINCIPAL
    q = res.recorte(P, res.resultados[("COM_CONFIANCA", P, 10)].quota["mediana"])
    linha = _linha(t, "Hi1", "CAGR do principal × mediana do núcleo")
    assert linha["valor I"] == pytest.approx(float(q.iloc[-1]) ** (12 / (len(q) - 1)) - 1)
    hi2a = _linha(t, "Hi2a", "drawdown máximo (em módulo)")
    assert hi2a["valor I"] == pytest.approx(-metrics.max_drawdown(q))
    assert hi2a["diferença"] < 0  # |DD| do I (~10%) menor que o do H (~20%)


def test_leitura_descritiva_sem_veredito_e_ic_com_o_sinal_da_hi2a(tabela_hip):
    _, t = tabela_hip
    sub = t[t["janela"] == "2008–2025 (descritiva)"]
    assert len(sub) and (sub["veredito"] == "descritiva").all()  # toda linha da sub-janela, inclusive as reportadas
    ic = _linha(t, "Hi2", "IC de 95%: diferença de drawdown máximo (em módulo)")
    hi2a = _linha(t, "Hi2a", "drawdown máximo (em módulo)")
    assert np.sign(ic["valor I"]) == np.sign(hi2a["diferença"]) == -1  # o mesmo sinal: negativo = o I com drawdown menor


def test_comparacao_com_o_h_traz_o_drawdown_da_cx(tabela_hip):
    res, _ = tabela_hip
    P = config.CENARIO_PRINCIPAL
    c = estudo.tabela_comparacao_h(res).set_index("cenario").loc[P]
    assert "drawdown CX_COM_CONFIANCA" in c.index and np.isfinite(c["drawdown CX_COM_CONFIANCA"])
    cagrs_h = [estudo._cagr_dd(res, "H_" + m, P, 10)[0] for m in vj.NUCLEO]
    assert c["mediana CAGR H (V_base)"] == pytest.approx(np.median(cagrs_h))


def test_marcas_do_payload_so_no_universo():
    """Grupo e candidata na grade da carteira valem no universo (a classe escolhida), como o grupo da seção 3.5."""
    from engine.interface import payload

    v = valor_justo_sintetico(2, 2)
    vc = vj.combinar(v)
    esc = np.array([[True, False], [False, True]])  # T1 fora no mês 0; T0 fora no mês 1

    class Ctx:
        def valor_combinado(self):
            return vc

        def mascara(self, apenas_escolhidos=True, filtro=None):
            return esc

    class Res:
        contexto = Ctx()
        periodos = ["2001-12", "2002-12"]

    vc.periodos = Res.periodos
    saida = payload._valor_combinado_checkpoints(Res(), ["T0", "T1"])
    marcas = {(p, linha[0]): linha[8] for p, linhas in saida["por_mes"].items() for linha in linhas}
    assert marcas[("2001-12", 0)] == 16 | 1 | 2 | 4 | 8  # no universo, nos dois grupos e candidata nas duas
    assert marcas[("2002-12", 0)] == 0  # no grupo, mas fora do universo no mês: nenhuma marca
    assert marcas[("2002-12", 1)] & 16 and marcas[("2002-12", 1)] & 8
