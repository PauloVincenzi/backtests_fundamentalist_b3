/*
 * Inicialização (nº171): lê results/dados/indice.js, liga as abas e o tema
 * claro/escuro, e abre a vista de estudo.
 */
(function () {
  "use strict";
  var B3 = window.B3;

  function aplicarTema(tema) {
    if (tema === "light" || tema === "dark") document.documentElement.setAttribute("data-theme", tema);
    else document.documentElement.removeAttribute("data-theme");
  }
  function temaEfetivo() {
    var t = document.documentElement.getAttribute("data-theme");
    if (t) return t;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  function redesenharTudo() {
    B3.graficos.refazerTodos();
    if (!document.getElementById("vista-estudo").hidden) B3.vistaEstudo.redesenhar();
    if (B3.vistaComparador.iniciado() && !document.getElementById("vista-comparador").hidden) B3.vistaComparador.redesenhar();
    if (B3.vistaSinal.iniciado() && !document.getElementById("vista-sinal").hidden) B3.vistaSinal.redesenhar();
  }

  function trocarVista(vista) {
    document.querySelectorAll(".aba-vista").forEach(function (b) {
      var ativa = b.getAttribute("data-vista") === vista;
      b.classList.toggle("ativa", ativa);
      b.setAttribute("aria-selected", ativa ? "true" : "false");
    });
    document.getElementById("vista-estudo").hidden = vista !== "estudo";
    document.getElementById("vista-comparador").hidden = vista !== "comparador";
    document.getElementById("vista-sinal").hidden = vista !== "sinal";
    B3.gravarPreferencia("vista", vista);
    if (vista === "comparador") {
      if (!B3.vistaComparador.iniciado()) B3.vistaComparador.iniciar();
      else B3.vistaComparador.redesenhar();
    } else if (vista === "sinal") {  // o S (nº288): vista própria, sem cenários
      if (!B3.vistaSinal.iniciado()) B3.vistaSinal.iniciar();
      else B3.vistaSinal.redesenhar();
    } else {
      B3.vistaEstudo.redesenhar();
    }
  }

  // #vista=comparador&estudo=E&freq=M&div=acao&custo=corretagem&tema=light -- link direto para um estado (sobrepõe as preferências)
  function lerHash() {
    var h = {};
    (window.location.hash || "").replace(/^#/, "").split("&").forEach(function (par) {
      var kv = par.split("=");
      if (kv[0]) h[decodeURIComponent(kv[0])] = decodeURIComponent(kv[1] || "");
    });
    ["estudo", "freq", "div", "custo", "vista", "tema"].forEach(function (k) { if (h[k]) B3.gravarPreferencia(k, h[k]); });
    if (h.n) B3.gravarPreferencia("n", parseInt(h.n, 10));
    if (h.aporte) B3.gravarPreferencia("aporte", Number(h.aporte));  // nº219
    if (h.ref) B3.gravarPreferencia("cmp.ref", h.ref);
    if (h.cmp) {  // cmp=A.A.Q.carteira,E.DIVIDEND_YIELD.M.nenhum.corretagem
      B3.gravarPreferencia("cmp.linhas", h.cmp.split(",").map(function (x) {
        var p = x.split(".");
        return { estudo: p[0], variante: p[1], freq: p[2] || "Q", div: p[3] || "carteira", custo: p[4] || "bruto",
                 aporte: Number(p[5]) || B3.APORTE_SEM_SUFIXO };
      }));
    }
    return h;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var hash = lerHash();
    aplicarTema(hash.tema || B3.lerPreferencia("tema", null));
    document.getElementById("botao-tema").addEventListener("click", function () {
      var novo = temaEfetivo() === "dark" ? "light" : "dark";
      aplicarTema(novo);
      B3.gravarPreferencia("tema", novo);
      redesenharTudo();
    });
    if (window.matchMedia) {
      window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function () {
        if (!B3.lerPreferencia("tema", null)) redesenharTudo();
      });
    }
    document.querySelectorAll(".aba-vista").forEach(function (b) {
      b.addEventListener("click", function () { trocarVista(b.getAttribute("data-vista")); });
    });

    if (typeof window.echarts === "undefined") {
      B3.aviso("<strong>ECharts não carregou.</strong> O interface.html foi gerado sem a biblioteca embutida — rode src/engine/interface/render.py.");
      return;
    }
    B3.ocupado(true);
    B3.carregar("indice").then(function (indice) {
      B3.indice = indice;
      var temEstudos = !!(indice.estudos && indice.estudos.length);
      if (!temEstudos && !indice.sinal) throw new Error("o índice não lista nenhum estudo");
      if (temEstudos) B3.vistaEstudo.iniciar();
      var vistaInicial = temEstudos ? (hash.vista || B3.lerPreferencia("vista", "estudo")) : "sinal";  // só o S: a aba dele
      if (vistaInicial === "comparador" || vistaInicial === "sinal") trocarVista(vistaInicial);
    }).catch(function (e) {
      B3.aviso("<strong>Sem dado da interface:</strong> " + e.message +
        ". Gere com <code>python src/scripts/exportar_estudo.py --estudo A</code> (grava results/dados/) e abra este arquivo da raiz do repositório.");
    }).then(function () { B3.ocupado(false); });
  });
})();
