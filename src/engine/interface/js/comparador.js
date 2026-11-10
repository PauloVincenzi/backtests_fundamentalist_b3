/*
 * Comparador (nº171): séries de qualquer estudo × variante × cenário,
 * rebaseadas no início da janela comum, contra uma referência — o aleatório
 * A do próprio arquivo de cada série (mesma janela e mesmo cenário dela), a
 * rotação sorteada do próprio arquivo (a régua dos estudos rotativos, nº181;
 * série de estudo sem ela fica sem referência, com aviso), o CDI, o Ibovespa
 * ou nenhuma. Misturar frequência, tratamento do dividendo, custo (bruto ×
 * com corretagem, nº190) ou aporte (nº219) é permitido, mas vem rotulado em
 * aviso: muda o CAGR por construção. O aporte só existe com corretagem (no
 * bruto, a rentabilidade não depende dele).
 */
(function () {
  "use strict";
  var B3 = window.B3;
  var C = B3.componentes, G = B3.graficos, fmt = B3.fmt, el = B3.el;
  var NS = [1, 2, 3, 5, 7, 10, 15, 20, 30, 40];

  var estado = {
    linhas: B3.lerPreferencia("cmp.linhas", null),
    ref: B3.lerPreferencia("cmp.ref", "A"),
    n: B3.lerPreferencia("cmp.n", 10),
    escala: B3.lerPreferencia("cmp.escala", "log"),
  };

  function estudos() { return B3.indice.estudos || []; }
  function cenarioDa(l) { return B3.cenario(l.freq, l.div, l.custo, l.aporte); }
  function info(letra) { return estudos().filter(function (e) { return e.letra === letra; })[0]; }
  // a rotação sorteada (ROT_ref) pode ser série; o A_ref não (é o próprio A)
  function variantesSimuladas(letra) {
    var e = info(letra);
    return e ? e.variantes.filter(function (v) { return !v.pendente && v.chave !== "A_ref"; }) : [];
  }

  function padrao() {
    var linhas = [];
    if (info("A")) linhas.push({ estudo: "A", variante: "A", freq: "Q", div: "carteira", custo: "bruto" });
    if (info("E")) {
      var e = variantesSimuladas("E").map(function (v) { return v.chave; });
      linhas.push({ estudo: "E", variante: e.indexOf("DIVIDEND_YIELD") >= 0 ? "DIVIDEND_YIELD" : e[0], freq: "Q", div: "carteira", custo: "bruto" });
    }
    if (!linhas.length && estudos()[0]) {
      var s = estudos()[0];
      linhas.push({ estudo: s.letra, variante: variantesSimuladas(s.letra)[0].chave, freq: "Q", div: "carteira", custo: "bruto" });
    }
    return linhas;
  }

  function valida(l) {
    var e = info(l.estudo);
    if (!e) return false;
    var vs = variantesSimuladas(l.estudo).map(function (v) { return v.chave; });
    if (vs.indexOf(l.variante) < 0) l.variante = vs[0];
    if (B3.CUSTOS.indexOf(l.custo) < 0) l.custo = "bruto";  // linha gravada antes do custo (nº190)
    if (!l.aporte) l.aporte = B3.APORTE_SEM_SUFIXO;  // linha gravada antes do aporte (nº219)
    if (e.cenarios.indexOf(cenarioDa(l)) < 0) {
      var c = B3.lerCenario(e.cenarios[0]);
      l.freq = c.freq; l.div = c.div; l.custo = c.custo; l.aporte = c.aporte || B3.APORTE_SEM_SUFIXO;
    }
    return true;
  }

  function gravar() {
    B3.gravarPreferencia("cmp.linhas", estado.linhas);
    B3.gravarPreferencia("cmp.ref", estado.ref);
    B3.gravarPreferencia("cmp.n", estado.n);
    B3.gravarPreferencia("cmp.escala", estado.escala);
  }

  function rotulo(l) {
    var v = variantesSimuladas(l.estudo).filter(function (x) { return x.chave === l.variante; })[0];
    // no P, o K de referência leva o N e a regra dele, como na vista de estudo (nº298, A5-14)
    var nome = v ? v.rotulo : l.variante;
    if (v && v.chave === "K_REF") nome += " · N = 10, vende pela tese";
    return l.estudo + " · " + nome + " · " + B3.rotuloCenario(cenarioDa(l));
  }

  function desenharLinhas() {
    var lista = document.getElementById("lista-series");
    lista.innerHTML = "";
    estado.linhas.forEach(function (l, i) {
      var linha = el("div", { classe: "linha-serie" });
      linha.appendChild(el("span", { classe: "marca-serie", style: "background:" + B3.corPaleta(i) }));
      var sE = el("select", { "aria-label": "Estudo" });
      C.seletor(sE, estudos().map(function (e) { return { valor: e.letra, rotulo: e.letra + " — " + e.nome }; }), l.estudo, function (v) {
        l.estudo = v; valida(l); gravar(); desenharLinhas(); atualizar();
      });
      var sV = el("select", { "aria-label": "Variante" });
      C.seletor(sV, variantesSimuladas(l.estudo).map(function (v) { return { valor: v.chave, rotulo: v.rotulo }; }), l.variante, function (v) {
        l.variante = v; gravar(); atualizar();
      });
      var sF = el("select", { "aria-label": "Frequência" });
      C.seletor(sF, B3.FREQUENCIAS.map(function (f) { return { valor: f, rotulo: B3.ROTULO_FREQ[f] }; }), l.freq, function (v) {
        l.freq = v; valida(l); gravar(); desenharLinhas(); atualizar();
      });
      var sD = el("select", { "aria-label": "Dividendo" });
      C.seletor(sD, B3.TRATAMENTOS.map(function (t) { return { valor: t, rotulo: B3.ROTULO_DIV[t] }; }), l.div, function (v) {
        l.div = v; valida(l); gravar(); desenharLinhas(); atualizar();
      });
      var sC = el("select", { "aria-label": "Custo" });
      C.seletor(sC, B3.CUSTOS.map(function (c) { return { valor: c, rotulo: B3.ROTULO_CUSTO[c] }; }), l.custo, function (v) {
        l.custo = v; valida(l); gravar(); desenharLinhas(); atualizar();
      });
      var sA = el("select", { "aria-label": "Aporte anual" });
      var aportes = (info(l.estudo) || {}).aportes || B3.APORTES_PADRAO;
      C.seletor(sA, aportes.map(function (a) { return { valor: String(a), rotulo: B3.rotuloAporte(a) }; }), String(l.aporte), function (v) {
        l.aporte = Number(v); valida(l); gravar(); desenharLinhas(); atualizar();
      });
      sA.disabled = l.custo === "bruto";
      sA.title = l.custo === "bruto" ? B3.AVISO_APORTE_BRUTO : B3.AVISO_APORTE_CORRETAGEM;
      var rm = el("button", { classe: "botao pequeno", type: "button", title: "Remover série", texto: "×" });
      rm.disabled = estado.linhas.length <= 1;
      rm.addEventListener("click", function () { estado.linhas.splice(i, 1); gravar(); desenharLinhas(); atualizar(); });
      [sE, sV, sF, sD, sC, sA, rm].forEach(function (x) { linha.appendChild(x); });
      lista.appendChild(linha);
    });
  }

  function desenharControles() {
    C.segmentado(document.getElementById("seg-ref"), [
      { valor: "A", rotulo: "Aleatório A" }, { valor: "rot", rotulo: "Rotação sorteada" }, { valor: "cdi", rotulo: "CDI" },
      { valor: "ibov", rotulo: "Ibovespa" }, { valor: "nenhuma", rotulo: "Nenhuma" },
    ], estado.ref, function (r) { estado.ref = r; gravar(); desenharControles(); atualizar(); });
    C.segmentado(document.getElementById("cmp-escala"), [{ valor: "log", rotulo: "Log" }, { valor: "linear", rotulo: "Linear" }],
      estado.escala, function (e) { estado.escala = e; gravar(); desenharControles(); atualizar(); });
    var s = document.getElementById("cmp-n");
    s.max = String(NS.length - 1);
    s.value = String(Math.max(0, NS.indexOf(estado.n)));
    document.getElementById("cmp-rotulo-n").textContent = String(estado.n);
    s.oninput = function () {
      estado.n = NS[parseInt(s.value, 10)];
      document.getElementById("cmp-rotulo-n").textContent = String(estado.n);
      gravar(); atualizar();
    };
  }

  function serieDe(dado, l) {
    var v = dado.variantes.filter(function (x) { return x.chave === l.variante; })[0];
    var pn = v && v.por_n ? (v.por_n[String(estado.n)] || v.por_n[String(dado.n_padrao)]) : null;
    var nUsado = v && v.por_n && v.por_n[String(estado.n)] ? estado.n : dado.n_padrao;
    var chaveRef = estado.ref === "rot" ? ["ROT_ref"] : ["A", "A_ref"];
    var refV = dado.variantes.filter(function (x) { return chaveRef.indexOf(x.chave) >= 0; })[0];
    var refN = refV && refV.por_n ? (refV.por_n[String(nUsado)] || refV.por_n[String(dado.n_padrao)]) : null;
    var ref = null;
    if ((estado.ref === "A" || estado.ref === "rot") && refN) ref = refN.quota.p50;
    if (estado.ref === "cdi") ref = dado.benchmarks.cdi.quota;
    if (estado.ref === "ibov") ref = dado.benchmarks.ibovespa.quota;
    // o P não tem N (nº272): a coluna N fica "—" e a série não entra no aviso de N (nº298, A5-14)
    var semN = !!(v && v.proprietario);
    return { periodos: dado.periodos, valores: pn ? pn.quota.p50 : null, ref: ref, n: semN ? "—" : nUsado, semN: semN,
             semRef: estado.ref === "rot" && !refN,
             mesmaSerieQueRef: (estado.ref === "A" || estado.ref === "rot") && refV && refV.chave === l.variante };
  }

  function desenhar(dados) {
    var series = estado.linhas.map(function (l, i) { return serieDe(dados[i], l); });
    var ini = series.reduce(function (a, s) { return s.periodos[0] > a ? s.periodos[0] : a; }, "");
    var fim = series.reduce(function (a, s) { var u = s.periodos[s.periodos.length - 1]; return a === null || u < a ? u : a; }, null);
    var eixo = (series.filter(function (s) { return s.periodos[0] === ini; })[0] || series[0]).periodos.filter(function (p) { return p >= ini && p <= fim; });

    var cenarios = {};
    estado.linhas.forEach(function (l) { var c = cenarioDa(l); cenarios[c] = (cenarios[c] || 0) + 1; });
    var nomes = Object.keys(cenarios);
    var aviso = document.getElementById("aviso-mistura");
    var avisos = [];
    if (nomes.length > 1) {
      avisos.push("<strong>Mistura de cenários:</strong> " + nomes.map(function (c) { return B3.rotuloCenario(c) + " (" + cenarios[c] + ")"; }).join(", ") +
        ". Frequência, tratamento do dividendo, custo e aporte mudam o CAGR por construção — compare primeiro dentro do mesmo cenário.");
    }
    var custos = {};
    estado.linhas.forEach(function (l) { custos[l.custo] = true; });
    if (Object.keys(custos).length > 1) {
      avisos.push("<strong>Mistura de custos:</strong> séries com e sem corretagem lado a lado. A corretagem (nº189) é paga pela " +
        "estratégia e pelas réguas do mesmo arquivo; com ela, o CDI e o Ibovespa de referência são os investíveis, com o custo da época " +
        "(nº219), e o resultado vale só no aporte do cenário.");
    }
    var nFora = series.filter(function (s) { return !s.semN && s.n !== estado.n; });
    if (nFora.length) avisos.push("<strong>N:</strong> " + nFora.length + " série(s) sem o N = " + estado.n + " exportado; usado o N padrão do estudo.");
    var semRot = series.filter(function (s) { return s.semRef; });
    if (semRot.length) avisos.push("<strong>Rotação sorteada:</strong> só existe nos estudos com motor rotativo (F); " + semRot.length +
      " série(s) de outro estudo ficam sem referência e aparecem como índice de quota.");
    aviso.innerHTML = avisos.join("<br>");
    aviso.hidden = !avisos.length;

    var nomeRef = { A: "o aleatório A (de cada série)", rot: "a rotação sorteada (de cada série)", cdi: "o CDI", ibov: "o Ibovespa", nenhuma: "" }[estado.ref];
    document.getElementById("cmp-titulo").textContent = estado.ref === "nenhuma" ? "Rentabilidade acumulada (índice de quota)" : "Excesso acumulado sobre " + nomeRef;
    document.getElementById("cmp-janela").textContent = "Janela comum: " + fmt.mes(ini) + " a " + fmt.mes(fim) + " (" + (eixo.length - 1) + " meses), base 1,0 no início." +
      (estado.ref === "nenhuma" ? "" : " Razão entre os índices de quota: acima de 1, a série vai à frente da referência.");

    var plot = [], tabela = [];
    series.forEach(function (s, i) {
      var l = estado.linhas[i];
      if (!s.valores) return;
      var mapa = {}, mapaRef = {};
      s.periodos.forEach(function (p, k) { mapa[p] = s.valores[k]; if (s.ref) mapaRef[p] = s.ref[k]; });
      var q = B3.rebase(eixo.map(function (p) { return mapa[p]; }), 0);
      var r = s.ref ? B3.rebase(eixo.map(function (p) { return mapaRef[p]; }), 0) : null;
      var y = estado.ref === "nenhuma" || !r ? q : B3.razao(q, r);
      plot.push({ nome: rotulo(l), dados: y, cor: B3.corPaleta(i), largura: 2 });
      var u = eixo.length - 1;
      var cq = B3.cagr(q, 0, u), cr = r ? B3.cagr(r, 0, u) : null;
      tabela.push({
        serie: rotulo(l), _marca: B3.corPaleta(i), cagr: cq, ref: cr, exc: fmt.ok(cq) && fmt.ok(cr) ? cq - cr : null,
        vol: B3.volatilidade(q, 0, u), dd: B3.drawdownMax(q, 0, u), n: s.n,
      });
    });
    G.linhasTempo("g-comparador", {
      periodos: eixo, log: estado.escala === "log", series: plot, linhaEm: 1,
      formatoY: function (v) { return fmt.ok(v) ? fmt.num2(v) + "×" : "—"; },
    });
    C.tabela(document.getElementById("tabela-comparador"), [
      { chave: "serie", rotulo: "Série" },
      { chave: "cagr", rotulo: "CAGR", formato: fmt.pct },
      { chave: "ref", rotulo: estado.ref === "nenhuma" ? "—" : "CAGR da referência", formato: fmt.pct },
      { chave: "exc", rotulo: "Excesso", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "vol", rotulo: "Vol.", formato: fmt.pct },
      { chave: "dd", rotulo: "Drawdown", formato: fmt.pct },
      { chave: "n", rotulo: "N" },
    ], tabela, { chave: "exc", dir: "desc" });
  }

  function atualizar() {
    estado.linhas = (estado.linhas || []).filter(valida);
    if (!estado.linhas.length) estado.linhas = padrao();
    B3.ocupado(true);
    Promise.all(estado.linhas.map(function (l) { return B3.carregar(l.estudo + "_" + cenarioDa(l)); }))
      .then(function (dados) { desenhar(dados); })
      .catch(function (e) { B3.aviso("<strong>Comparador:</strong> " + e.message); })
      .then(function () { B3.ocupado(false); });
  }

  var iniciado = false;
  B3.vistaComparador = {
    iniciar: function () {
      ["linhas", "ref", "n", "escala"].forEach(function (k) { estado[k] = B3.lerPreferencia("cmp." + k, estado[k]); });
      if (!estado.linhas || !estado.linhas.length) estado.linhas = padrao();
      document.getElementById("adicionar-serie").onclick = function () {
        var ultima = estado.linhas[estado.linhas.length - 1] || padrao()[0];
        estado.linhas.push({ estudo: ultima.estudo, variante: ultima.variante, freq: ultima.freq, div: ultima.div, custo: ultima.custo || "bruto",
                             aporte: ultima.aporte || B3.APORTE_SEM_SUFIXO });
        gravar(); desenharLinhas(); atualizar();
      };
      desenharControles();
      desenharLinhas();
      atualizar();
      iniciado = true;
    },
    redesenhar: function () { if (iniciado) { desenharControles(); desenharLinhas(); atualizar(); } },
    iniciado: function () { return iniciado; },
  };
})();
