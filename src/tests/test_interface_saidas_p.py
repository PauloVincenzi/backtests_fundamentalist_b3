"""
A exibição do P na interface (sessão 37): o P não tem N e não vende por regra, então a grade da carteira rotula o que sai
pela saída forçada do fim de série (o tipo da nº180 e o motivo), e não como "vendido". As funções puras de `nucleo.js`
rodam no Chrome headless (pula sem ele); o uso delas em `estudo.js` é conferido no texto.
"""
import json
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from engine.interface import render

CHROME = next((p for p in (Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                           Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")) if p.exists()), None)

CASOS = r"""
var saidas = [{ticker: "CPLE6", mes: "2025-12", tipo: "b"}, {ticker: "CIEL3", mes: "2024-09", tipo: "c"},
              {ticker: "ARCZ6", mes: "2009-12", tipo: "c"}];
var achar = function (t, de, ate) { var s = B3.saidaForcadaDe(saidas, t, de, ate); return s ? s.tipo + "@" + s.mes : null; };
var r = {
  intervalo: [achar("CPLE6", "2024-12", "2025-12"), achar("CIEL3", "2023-12", "2024-12"), achar("ARCZ6", null, "2009-12"),
              achar("ARCZ6", "2009-12", "2010-12"), achar("CIEL3", "2024-09", "2024-12"), achar("VALE3", "2016-12", "2017-12")],
  rotulos: ["a", "b", "c"].map(function (t) { return B3.SAIDA_FORCADA[t].rotulo; }),
  motivos: ["a", "b", "c"].map(function (t) { return B3.SAIDA_FORCADA[t].motivo; }),
  sem_n: [B3.semN({variantes: [{chave: "P", proprietario: {}}, {chave: "K_REF"}]}), B3.semN({variantes: [{chave: "K"}]}), B3.semN(null)],
};
"""


def _rodar_no_chrome(js: str) -> dict:
    nucleo = (render.PASTA / "js" / "nucleo.js").read_text(encoding="utf-8")
    pagina = ("<!doctype html><html><head><meta charset='utf-8'><script>" + nucleo + "</script></head><body><script>"
              "try {" + js + "document.body.setAttribute('data-r', JSON.stringify(r));} catch (e) {"
              "document.body.setAttribute('data-r', JSON.stringify({erro: String(e)}));}</script></body></html>")
    with tempfile.TemporaryDirectory() as d:
        alvo = Path(d) / "teste.html"
        alvo.write_text(pagina, encoding="utf-8")
        out = subprocess.run([str(CHROME), "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                              f"--user-data-dir={Path(d) / 'perfil'}", "--dump-dom", alvo.as_uri()],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    m = re.search(r"data-r=\"(.*?)\"", out.stdout, re.S)
    assert m, out.stderr[-1000:]
    import html
    return json.loads(html.unescape(m.group(1)))


@pytest.mark.skipif(CHROME is None, reason="sem Chrome")
def test_saida_forcada_rotulada_pelo_tipo_e_pelo_intervalo_da_grade():
    r = _rodar_no_chrome(CASOS)
    assert "erro" not in r, r
    # a saída conta no intervalo (checkpoint anterior, checkpoint]: a do próprio checkpoint entra, a do anterior não
    assert r["intervalo"] == ["b@2025-12", "c@2024-09", "c@2009-12", None, None, None]
    assert all(x.startswith(f"saída forçada ({t}): ") for x, t in zip(r["rotulos"], "abc"))
    assert all("vend" not in x for x in r["rotulos"])  # o rótulo não diz "vendido"
    assert "outra classe da mesma empresa continua" in r["motivos"][1] and "último preço" in r["motivos"][1]
    assert "a base não diz qual" in r["motivos"][2] and "último preço" in r["motivos"][2]
    assert r["sem_n"] == [True, False, False]


def test_estudo_js_usa_os_rotulos_do_p():
    js = (render.PASTA / "js" / "estudo.js").read_text(encoding="utf-8")
    # a grade usa a saída forçada do payload do P; o resumo do checkpoint e as legendas não dizem "N = 10" no P
    assert "B3.saidaForcadaDe(saidasP" in js and "B3.SAIDA_FORCADA[s.tipo]" in js
    assert '(v.proprietario ? "sem N" : "N = " + dado.n_padrao)' in js
    assert '"N = " + n + ". Arraste' not in js and "textoN(dado, n)" in js
    assert 'getElementById("tabela-p-saidas")' in js
    html = (render.PASTA / "templates" / "interface.html").read_text(encoding="utf-8")
    assert 'id="tabela-p-saidas"' in html and 'class="amostra saida"' in html
