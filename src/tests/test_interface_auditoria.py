"""
As correções da interface da auditoria final (nº297, nº298: A5-01 a A5-14). O texto do JS é conferido sem dado; a
página inteira roda no Chrome headless sobre o dado de `results/dados/` (pula sem Chrome ou sem o dado), em estados
reais, e cada correção é conferida contra o payload, sem nenhum erro de JavaScript.
"""
import html
import json
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from engine.interface import render

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "results" / "dados"
CHROME = next((p for p in (Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                           Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")) if p.exists()), None)
JS = render.PASTA / "js"


def test_texto_das_correcoes_da_interface():
    estudo = (JS / "estudo.js").read_text(encoding="utf-8")
    comparador = (JS / "comparador.js").read_text(encoding="utf-8")
    template = (render.PASTA / "templates" / "interface.html").read_text(encoding="utf-8")
    assert 'replace(/,\\d+$/, "")' not in estudo  # A5-13: nada truncado
    assert "geracao !== geracaoCenarios" in estudo and "geracao !== geracaoAporte" in estudo  # A5-12
    assert "desenharGraficos(dado); desenharCenarios(dado);" in estudo  # A5-01
    assert "titulo: tituloCx(dado)" in estudo and "a mesma agenda do P" in estudo  # A5-04
    assert "!ehDescritiva(v) ? rob.p_rw" in estudo  # A5-05
    assert "Medianas de todas as variantes; " in estudo  # A5-06
    assert "na família do teste" in estudo and "na família do teste" in template  # A5-09
    assert "entre as variantes do cenário" not in estudo + template
    assert "ehI(dado) && FAMILIAS_H_NO_I" in estudo  # A5-11
    assert "Estudos A–J" not in template and "Estudos A–K e P · aba S" in template  # A5-10
    assert 'n: semN ? "—" : nUsado' in comparador and "sobre a rotação sorteada" not in comparador.replace(
        '"a rotação sorteada (de cada série)"', "")  # A5-14
    assert '"Excesso acumulado sobre " + nomeRef' in comparador


SONDA = r"""
window.__erros = [];
window.addEventListener("error", function (e) { window.__erros.push("erro: " + e.message + " @" + (e.filename || "").split("/").pop() + ":" + e.lineno); });
window.addEventListener("unhandledrejection", function (e) { window.__erros.push("promessa: " + (e.reason && e.reason.message || e.reason)); });
(function () { var ce = console.error; console.error = function () { window.__erros.push("console: " + Array.prototype.slice.call(arguments).join(" ")); ce.apply(console, arguments); }; })();
function esperar(ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); }
function clicar(seg, valor) {
  var b = document.querySelector("#" + seg + ' [data-valor="' + valor + '"]');
  if (!b) throw new Error("sem " + seg + "=" + valor);
  b.click();
}
function variante(v) { var s = document.getElementById("sel-variante"); s.value = v; s.dispatchEvent(new Event("change")); }
function tabela(id) {
  var cab = Array.prototype.map.call(document.querySelectorAll("#" + id + " thead tr:last-child th"), function (t) { return t.textContent; });
  var linhas = Array.prototype.map.call(document.querySelectorAll("#" + id + " tbody tr"), function (tr) {
    var o = {}; Array.prototype.forEach.call(tr.cells, function (c, i) { o[cab[i]] = c.textContent; }); return o;
  });
  return linhas;
}
function opcao(id) { var e = document.getElementById(id), i = e && echarts.getInstanceByDom(e); return i ? i.getOption() : null; }
document.addEventListener("DOMContentLoaded", function () {
  var r = {};
  (async function () {
    await esperar(3000);
    clicar("seg-custo", "corretagem"); await esperar(1500);
    clicar("seg-freq", "Q"); clicar("seg-div", "carteira"); await esperar(1500);
    clicar("seg-aporte", "12000"); await esperar(2500);
    // P principal: a P_BASE sem p; o N efetivo com 2 casas; o subtítulo
    clicar("seg-estudo", "P"); await esperar(4000);
    var tP = tabela("tabela-resumo");
    var base = tP.filter(function (l) { return /V_base/.test(l["Série"] || ""); })[0] || {};
    r.p_base = [base["p ajust. vs A"], base["p aleat. vs A"]];
    var oP = opcao("g-p-empresas");
    r.n_efetivo = oP && typeof oP.yAxis[0].axisLabel.formatter === "function" ? oP.yAxis[0].axisLabel.formatter(1.8721) : null;
    r.dica_cx_p = (Array.prototype.filter.call(document.querySelectorAll("#tabela-resumo th"), function (t) { return t.textContent === "− caixa espelhado"; })[0] || {}).title || "";
    r.subtitulo = document.querySelector(".subtitulo").textContent;
    // H principal: a permanência arredondada (Graham), contra o payload
    clicar("seg-estudo", "H"); await esperar(5000);
    var dH = B3.dados["H_Q_carteira_corretagem_a12000"];
    var gr = dH.variantes.filter(function (v) { return v.metodo === "GRAHAM" && (v.venda || "base") === "base" && !v.referencia; })[0];
    var linhaG = tabela("tabela-h").filter(function (l) { return /Graham/.test(l[Object.keys(l)[0]] || ""); })[0] || {};
    r.permanencia_graham = [linhaG["Permanência (meses)"], gr && gr.operacional ? Math.round(gr.operacional.prazo_medio_meses) : null];
    // G: a linha da rotação sorteada com o CAGR dela
    clicar("seg-estudo", "G"); await esperar(4000);
    var dG = B3.dados["G_Q_carteira_corretagem_a12000"];
    var rot = dG.variantes.filter(function (v) { return v.chave === "ROT_ref"; })[0];
    var linhaRot = tabela("tabela-g").filter(function (l) { return /Rotação sorteada/.test(l["Métrica"] || ""); })[0] || {};
    r.cagr_rotacao = [linhaRot["CAGR G"], B3.fmt.pct(rot.por_n[String(dG.n_padrao)].resumo.cagr)];
    // a escala vale também para o gráfico dos 6 cenários
    clicar("seg-escala", "linear"); await esperar(3000);
    var oC = opcao("g-cenarios");
    r.escala_cenarios = oC ? oC.yAxis[0].type : null;
    clicar("seg-escala", "log"); await esperar(1500);
    // J "Todas": o gráfico de blocos guarda o aleatório A
    clicar("seg-estudo", "J"); await esperar(5000);
    variante("__todas__"); await esperar(3000);
    var oB = opcao("g-blocos");
    r.blocos_j = oB ? oB.series.map(function (s) { return s.name; }) : [];
    // H no mensal bruto a R$ 12.000: o aporte por rodada sem o arredondamento (A5-03); a variante de beta desabilitada (A5-08)
    clicar("seg-estudo", "H"); await esperar(4000);
    clicar("seg-custo", "bruto"); await esperar(2000);
    clicar("seg-freq", "M"); await esperar(3000);
    clicar("seg-aporte", "12000"); await esperar(2000);
    r.rodadas = (Array.prototype.filter.call(document.querySelectorAll("#estudo-fatos .chip"), function (c) { return /^rodadas/.test(c.textContent); })[0] || {}).textContent || "";
    r.beta = Array.prototype.filter.call(document.querySelectorAll("#sel-variante option"), function (o) { return /_BETA$/.test(o.value); })
      .map(function (o) { return o.disabled; });
    r.erros = window.__erros;
    r.aviso = (document.getElementById("aviso-geral") || {}).innerText || "";
  })().catch(function (e) { r.falha = String(e && e.stack || e); }).then(function () {
    document.body.insertAdjacentHTML("beforeend", "<pre id='sonda'>" + JSON.stringify(r).replace(/</g, "&lt;") + "</pre>");
  });
});
"""


@pytest.mark.dados
@pytest.mark.skipif(CHROME is None, reason="sem Chrome")
def test_interface_no_chrome_com_as_correcoes():
    if not (DADOS / "indice.js").exists() or not (DADOS / "H_Q_carteira_corretagem_a12000.js").exists():
        pytest.skip("results/dados não existe")
    with tempfile.TemporaryDirectory() as d:
        pagina = Path(d) / "interface.html"
        render.renderizar_interface(pagina)
        h = pagina.read_text(encoding="utf-8")
        i = h.index("<script>")
        caminho = DADOS.as_uri() + "/"
        h = h[:i] + "<script>" + SONDA + "</script><script>window.B3 = window.B3 || {};</script>\n" + h[i:]
        h = h.replace('B3.caminhoDados = "results/dados/";', f'B3.caminhoDados = "{caminho}";')
        pagina.write_text(h, encoding="utf-8")
        out = subprocess.run([str(CHROME), "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                              "--allow-file-access-from-files", "--host-resolver-rules=MAP * ~NOTFOUND",
                              f"--user-data-dir={Path(d) / 'perfil'}", "--virtual-time-budget=90000", "--dump-dom",
                              pagina.as_uri()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    m = re.search(r"<pre id=\"sonda\">(.*?)</pre>", out.stdout, re.S)
    assert m, out.stderr[-2000:]
    r = json.loads(html.unescape(m.group(1)))
    assert "falha" not in r, r.get("falha")
    assert r["erros"] == [] and r["aviso"] == "", (r["erros"], r["aviso"])
    assert r["p_base"] == ["—", "—"], r["p_base"]  # A5-05
    assert r["n_efetivo"] == "1,87"  # A5-13 (sem a correção, "1")
    assert "a mesma agenda do P" in r["dica_cx_p"] and "as mesmas vendas" not in r["dica_cx_p"]  # A5-04
    assert "A–K e P" in r["subtitulo"]  # A5-10
    assert r["permanencia_graham"][0] == str(r["permanencia_graham"][1])  # A5-13
    assert r["cagr_rotacao"][0] == r["cagr_rotacao"][1] != "—"  # A5-07
    assert r["escala_cenarios"] == "value"  # A5-01
    assert "Aleatório A" in r["blocos_j"]  # A5-11
    assert r["rodadas"].endswith("R$ 1.000,00"), r["rodadas"]  # A5-03 (sem a correção, R$ 999,99)
    assert r["beta"] and all(r["beta"]), r["beta"]  # A5-08
