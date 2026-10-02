"""Interface v2 (decisão nº171): números do payload, envelope dos .js, RLE do universo, tokens e montagem do HTML."""
import math
import re

from engine import viz
from engine.interface import payload, render, tokens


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
