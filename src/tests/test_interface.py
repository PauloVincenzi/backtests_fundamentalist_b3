"""Interface v2 (decisões nº171, nº190 e nº192): números do payload, envelope dos .js, RLE do universo, tokens, montagem do HTML, schema 3."""
import math
import re

import pandas as pd

from engine import config, viz
from engine.interface import payload, render, tokens


def test_schema_3_igual_no_payload_e_na_interface():
    # nº190: cenários com custo e robustez nova; o JS recusa dado de outro schema
    nucleo = (render.PASTA / "js" / "nucleo.js").read_text(encoding="utf-8")
    assert payload.SCHEMA == 3 and f"B3.SCHEMA = {payload.SCHEMA};" in nucleo
    assert "_corretagem" in nucleo and "B3.CUSTOS" in nucleo


def test_rotulo_dos_12_cenarios():
    assert set(viz.CENARIO_ROTULO) == {c.nome for c in config.CENARIOS} and len(viz.CENARIO_ROTULO) == 12
    assert viz.CENARIO_ROTULO["Q_carteira"] == "trimestral · na carteira"
    # com corretagem, o aporte sempre no rótulo, também o do config sem sufixo (nº298, A5-02)
    assert viz.CENARIO_ROTULO["M_acao_corretagem"] == "mensal · na própria ação · com corretagem · R$ 4.000/ano"
    assert viz.rotulo_cenario("Q_carteira_corretagem_a12000") == "trimestral · na carteira · com corretagem · R$ 12.000/ano"


def test_linha_de_robustez_no_payload():
    t = pd.DataFrame([{"diferença de CAGR vs Aleatório A": 0.0123456, "excesso anualizado (log)": 0.01, "IC90 inferior": -0.01,
                       "IC90 superior": 0.03, "IC95 inferior": -0.02, "IC95 superior": 0.04, "p bootstrap (bruto)": 0.04,
                       "p Newey-West": 0.05, "p Romano-Wolf (cenário)": 0.09, "p Romano-Wolf (global)": 0.3,
                       "p Holm (cenário)": 0.12, "n testes (cenário)": 8, "n testes (global)": 96,
                       "excesso mínimo detectável (80%)": 0.05, "p aleatorização": 0.2, "percentil na referência": 0.8}])
    r = payload._robustez_linha(t, t.iloc[0])
    assert r["diferenca"] == 0.012346 and r["p_rw"] == 0.09 and r["p_rw_global"] == 0.3 and r["n_testes_global"] == 96
    assert r["ic95"] == [-0.02, 0.04] and r["p_aleat"] == 0.2 and r["mde"] == 0.05


def test_numero_com_5_algarismos_significativos():
    assert payload._num(1.234567) == 1.2346
    assert payload._num(123456.7) == 123460.0
    assert payload._num(0.000123456) == 0.00012346
    assert payload._num(float("nan")) is None and payload._num(math.inf) is None and payload._num(None) is None


def test_envelope_js_ida_e_volta(tmp_path):
    dado = {"schema": payload.SCHEMA, "x": [1.5, None], "texto": "ação"}
    caminho = tmp_path / "indice.js"
    caminho.write_text(payload._envolver("indice", dado), encoding="utf-8")
    assert caminho.read_text(encoding="utf-8").startswith('window.B3.registrar("indice", {')
    assert payload._ler_envolvido(caminho) == dado


def test_rle_guarda_so_os_trechos_no_universo():
    assert payload.codificar_rle([0, 1, 1, 2, 2, 2, 0, 1]) == [1, 2, 1, 3, 3, 2, 7, 1, 1]
    assert payload.codificar_rle([0, 0]) == []
    assert payload.codificar_rle([2, 2, 2]) == [0, 3, 2]


def test_tokens_css_vem_do_viz():
    css = tokens.gerar_tokens_css()
    for letra, cor in viz.CORES_ESTUDOS.items():
        assert f"--cor-estudo-{letra}: {cor};" in css
    assert f"--cor-cdi: {viz.COR_CDI};" in css and f"--cor-ibov: {viz.COR_IBOVESPA};" in css


def test_interface_html_autocontido(tmp_path):
    html = render.renderizar_interface(tmp_path / "interface.html").read_text(encoding="utf-8")
    assert "/*__" not in html and "__VERSAO_ECHARTS__" not in html
    assert render.VERSAO_ECHARTS in html
    # nada externo: sem CDN, sem fonte remota, sem fetch
    assert not re.search(r"<script[^>]+src=\"https?:", html) and "fonts.googleapis" not in html and "fetch(" not in html
    # só as 2 tags <script> do template fecham: um "</script" dentro do JS embutido quebraria a página
    assert html.lower().count("</script") == 2
    assert "window.B3" in html and "echarts" in html
