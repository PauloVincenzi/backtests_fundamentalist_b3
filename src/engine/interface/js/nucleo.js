/*
 * Núcleo da interface v2 (nº171): registro e carga do dado, formatadores
 * pt-BR e utilidades de série. Tudo sob window.B3; sem import, sem build.
 *
 * O dado vem de results/dados/*.js, cada arquivo chama
 * B3.registrar(chave, dado). Em file:// só <script src> funciona (fetch é
 * bloqueado), então carregar = inserir uma tag <script> e esperar o registro.
 */
(function () {
  "use strict";
  var B3 = (window.B3 = window.B3 || {});
  B3.SCHEMA = 3;
  B3.caminhoDados = "results/dados/";
  B3.dados = {};
  var esperando = {};

  B3.registrar = function (chave, dado) {
    B3.dados[chave] = dado;
    var fila = esperando[chave] || [];
    delete esperando[chave];
    fila.forEach(function (f) { f.ok(dado); });
  };

  B3.carregar = function (chave) {
    if (B3.dados[chave]) return Promise.resolve(B3.dados[chave]);
    return new Promise(function (ok, falha) {
      var fila = (esperando[chave] = esperando[chave] || []);
      fila.push({ ok: ok, falha: falha });
      if (fila.length > 1) return;
      var s = document.createElement("script");
      s.src = B3.caminhoDados + chave + ".js";
      s.onerror = function () {
        var f = esperando[chave] || [];
        delete esperando[chave];
        f.forEach(function (x) { x.falha(new Error("arquivo não encontrado: " + s.src)); });
      };
      document.head.appendChild(s);
    }).then(function (dado) {
      if (dado && dado.schema !== B3.SCHEMA) {
        throw new Error(chave + ": schema " + dado.schema + ", a interface espera " + B3.SCHEMA + " — regenere com src/scripts/exportar_estudo.py");
      }
      return dado;
    });
  };

  B3.ocupado = function (sim) {
    var el = document.getElementById("carregando");
    if (el) el.hidden = !sim;
  };

  // ---- rótulos -------------------------------------------------------------
  B3.FREQUENCIAS = ["Q", "M"];
  B3.TRATAMENTOS = ["nenhum", "acao", "carteira"];
  B3.CUSTOS = ["bruto", "corretagem"];  // nº190
  B3.ROTULO_FREQ = { Q: "Trimestral", M: "Mensal" };
  B3.ROTULO_DIV = { nenhum: "Sem reinvestir", acao: "Na própria ação", carteira: "Na carteira" };
  B3.ROTULO_CUSTO = { bruto: "Resultado bruto", corretagem: "Com corretagem" };
  // nº219: o aporte anual é dimensão de cenário. O aporte dos config.yaml mantém o nome de sempre; os outros ganham o
  // sufixo (Q_carteira_corretagem_a12000). No bruto a quota não depende do aporte: há um arquivo só, e o R$ escala.
  B3.APORTE_SEM_SUFIXO = 4000;
  B3.APORTES_PADRAO = [4000, 12000, 36000, 60000];
  B3.cenario = function (freq, trat, custo, aporte) {
    var nome = freq + "_" + trat + (custo && custo !== "bruto" ? "_" + custo : "");
    if (custo && custo !== "bruto" && aporte && Number(aporte) !== B3.APORTE_SEM_SUFIXO) nome += "_a" + Math.round(Number(aporte));
    return nome;
  };
  B3.lerCenario = function (nome) {
    var p = nome.split("_");
    var aporte = null;
    if (p.length >= 3 && /^a\d+$/.test(p[p.length - 1])) aporte = Number(p.pop().slice(1));
    var custo = p[2] || "bruto";
    return { freq: p[0], div: p[1], custo: custo, aporte: aporte === null && custo !== "bruto" ? B3.APORTE_SEM_SUFIXO : aporte };
  };
  B3.rotuloAporte = function (aporte) { return "R$ " + Number(aporte).toLocaleString("pt-BR") + "/ano"; };
  B3.rotuloCenario = function (nome) {
    var c = B3.lerCenario(nome);
    return B3.ROTULO_FREQ[c.freq].toLowerCase() + " · " + B3.ROTULO_DIV[c.div].toLowerCase() +
      (c.custo === "bruto" ? "" : " · " + B3.ROTULO_CUSTO[c.custo].toLowerCase() + " · " + B3.rotuloAporte(c.aporte));
  };
  B3.AVISO_APORTE_CORRETAGEM = "Com corretagem, o resultado não é proporcional ao aporte: a parte fixa da corretagem " +
    "pesa mais em ordens pequenas. Cada aporte da grade é um cenário calculado à parte (nº219).";
  B3.AVISO_APORTE_BRUTO = "No resultado bruto, a rentabilidade não depende do aporte (nº218): o mesmo cenário serve a " +
    "qualquer aporte, e só o valor em R$ escala.";

  // ---- o P (nº272): sem N e saídas forçadas pelo tipo da nº180 -------------
  // O estudo sem N: alguma variante traz a carteira no tempo do proprietário (o N do config só vale para o K de
  // referência e o aleatório A rodados dentro dele).
  B3.semN = function (dado) {
    return !!(dado && dado.variantes && dado.variantes.some(function (v) { return !!v.proprietario; }));
  };
  // O fim de série não é venda por regra: o rótulo diz o tipo e o motivo (a base não diz qual evento societário foi).
  B3.SAIDA_FORCADA = {
    a: { rotulo: "saída forçada (a): papel renomeado",
         motivo: "o ticker mudou e a posição migrou para o papel novo pelo valor ao último preço" },
    b: { rotulo: "saída forçada (b): fim da classe",
         motivo: "a classe parou de negociar e outra classe da mesma empresa continua listada; sem razão de troca na base, " +
           "vendida ao último preço e o valor reaplicado" },
    c: { rotulo: "saída forçada (c): fim do papel",
         motivo: "o papel parou de negociar sem outra classe da mesma empresa listada (fechamento de capital, " +
           "incorporação por outra empresa ou falência: a base não diz qual); vendida ao último preço e o valor reaplicado" },
  };
  // A saída forçada do ticker com mês em (de, ate] — o intervalo da grade entre dois checkpoints — ou null.
  B3.saidaForcadaDe = function (saidas, ticker, de, ate) {
    return (saidas || []).filter(function (s) { return s.ticker === ticker && (!de || s.mes > de) && s.mes <= ate; })[0] || null;
  };

  // ---- formatadores pt-BR --------------------------------------------------
  var fPct = new Intl.NumberFormat("pt-BR", { style: "percent", minimumFractionDigits: 2, maximumFractionDigits: 2 });
  var fPct0 = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 0 });
  var fNum2 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  var fNum3 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  var fReais = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
  var fCompacto = new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 1 });
  function ok(v) { return v !== null && v !== undefined && isFinite(v); }
  B3.fmt = {
    ok: ok,
    pct: function (v) { return ok(v) ? fPct.format(v) : "—"; },
    pct0: function (v) { return ok(v) ? fPct0.format(v) : "—"; },
    pctSinal: function (v) { return ok(v) ? (v > 0 ? "+" : "") + fPct.format(v) : "—"; },
    num2: function (v) { return ok(v) ? fNum2.format(v) : "—"; },
    inteiro: function (v) { return ok(v) ? String(Math.round(v)) : "—"; },  // arredonda, não trunca (nº298, A5-13)
    num3: function (v) { return ok(v) ? fNum3.format(v) : "—"; },
    reais: function (v) { return ok(v) ? fReais.format(v) : "—"; },
    compacto: function (v) { return ok(v) ? fCompacto.format(v) : "—"; },
    multiplo: function (v) { return ok(v) ? fNum2.format(v) + "×" : "—"; },
    mes: function (p) { return p ? p.slice(5, 7) + "/" + p.slice(0, 4) : "—"; },
  };

  // ---- séries --------------------------------------------------------------
  B3.rebase = function (arr, i0) {
    var base = arr[i0];
    return arr.map(function (v, i) { return i < i0 || !ok(v) || !ok(base) || base === 0 ? null : v / base; });
  };
  B3.razao = function (a, b) {
    return a.map(function (v, i) { return ok(v) && ok(b[i]) && b[i] !== 0 ? v / b[i] : null; });
  };
  B3.cagr = function (q, i0, i1) {
    if (!ok(q[i0]) || !ok(q[i1]) || q[i0] <= 0 || i1 <= i0) return null;
    return Math.pow(q[i1] / q[i0], 12 / (i1 - i0)) - 1;
  };
  B3.drawdownMax = function (q, i0, i1) {
    var pico = -Infinity, pior = 0;
    for (var i = i0; i <= i1; i++) {
      if (!ok(q[i])) continue;
      pico = Math.max(pico, q[i]);
      pior = Math.min(pior, q[i] / pico - 1);
    }
    return pior;
  };
  B3.volatilidade = function (q, i0, i1) {
    var r = [];
    for (var i = i0 + 1; i <= i1; i++) if (ok(q[i]) && ok(q[i - 1]) && q[i - 1] > 0) r.push(q[i] / q[i - 1] - 1);
    if (r.length < 2) return null;
    var m = r.reduce(function (a, b) { return a + b; }, 0) / r.length;
    var v = r.reduce(function (a, b) { return a + (b - m) * (b - m); }, 0) / (r.length - 1);
    return Math.sqrt(v) * Math.sqrt(12);
  };

  // ---- estado persistente leve (preferências do leitor) --------------------
  B3.lerPreferencia = function (chave, padrao) {
    try { var v = window.localStorage.getItem("b3." + chave); return v === null ? padrao : JSON.parse(v); }
    catch (e) { return padrao; }
  };
  B3.gravarPreferencia = function (chave, valor) {
    try { window.localStorage.setItem("b3." + chave, JSON.stringify(valor)); } catch (e) { /* sem armazenamento: só não lembra */ }
  };

  B3.css = function (nome) {
    return getComputedStyle(document.documentElement).getPropertyValue(nome).trim();
  };
  B3.corEstudo = function (letra) { return B3.css("--cor-estudo-" + letra) || B3.css("--accent"); };
  B3.corPaleta = function (i) {
    var n = parseInt(B3.css("--paleta-n"), 10) || 10;
    return B3.css("--paleta-" + ((i % n) + 1));
  };

  B3.el = function (tag, atributos, filhos) {
    var e = document.createElement(tag);
    Object.keys(atributos || {}).forEach(function (k) {
      if (k === "texto") e.textContent = atributos[k];
      else if (k === "html") e.innerHTML = atributos[k];
      else if (k === "classe") e.className = atributos[k];
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), atributos[k]);
      else e.setAttribute(k, atributos[k]);
    });
    (filhos || []).forEach(function (f) { if (f) e.appendChild(typeof f === "string" ? document.createTextNode(f) : f); });
    return e;
  };

  B3.aviso = function (html) {
    var el = document.getElementById("aviso-geral");
    if (!el) return;
    el.innerHTML = html || "";
    el.hidden = !html;
  };
})();
