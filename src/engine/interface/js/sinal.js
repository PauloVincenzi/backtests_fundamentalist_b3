/*
 * Vista do estudo S (nº288): o poder dos sinais congelados no universo inteiro. Lê `results/dados/S_sinal.js`
 * (a entrada `sinal` do índice): os 5 quintis acumulados do sinal escolhido, o retorno médio por quintil, o IC no
 * tempo e a tabela das duas famílias com as hipóteses. Toda conta vem do motor (`sinal.py`); aqui só se desenha.
 */
(function () {
  "use strict";
  var B3 = window.B3;
  var estado = { dado: null, sinal: null, escala: "log", iniciado: false };

  function corQuintil(i) { return B3.css("--quintil-" + i) || B3.corPaleta(i - 1); }
  function fmtP(v) { return !B3.fmt.ok(v) ? "—" : v < 0.001 ? "< 0,001" : B3.fmt.num3(v); }
  function rotuloFamilia(f) { return f === "quant" ? "Quant (métricas do E)" : "Fundamentalista (H, I, J)"; }

  function controles() {
    var d = estado.dado;
    B3.componentes.seletor(document.getElementById("sel-sinal"), d.sinais.map(function (s) {
      return { valor: s.chave, rotulo: s.rotulo, grupo: rotuloFamilia(s.familia) };
    }), estado.sinal, function (v) { estado.sinal = v; B3.gravarPreferencia("sinal.sinal", v); redesenhar(); });
    B3.componentes.segmentado(document.getElementById("seg-sinal-escala"),
      [{ valor: "log", rotulo: "Log" }, { valor: "linear", rotulo: "Linear" }], estado.escala,
      function (v) { estado.escala = v; B3.gravarPreferencia("sinal.escala", v); controles(); redesenhar(); });
  }

  function cartao() {
    var d = estado.dado, ind = B3.indice.sinal || {};
    document.getElementById("sinal-titulo").textContent = "Estudo S — " + (ind.nome || "poder do sinal");
    document.getElementById("sinal-descricao").textContent = ind.descricao || "";
    document.getElementById("sinal-minimo").textContent = String(d.minimo_empresas);
    var fatos = document.getElementById("sinal-fatos");
    fatos.innerHTML = "";
    [["Janela", B3.fmt.mes(d.periodo_inicio) + " – " + B3.fmt.mes(d.periodo_fim)], ["Sinais", String(d.sinais.length)],
     ["Grupos", String(d.grupos)], ["Gerado", (d.proveniencia && d.proveniencia.gerado_em || "").slice(0, 10)]]
      .forEach(function (f) { fatos.appendChild(B3.el("span", { classe: "chip" }, [B3.el("b", { texto: f[0] + " " }), f[1]])); });
  }

  function redesenhar() {
    var d = estado.dado;
    if (!d) return;
    if (!d.quintis[estado.sinal]) estado.sinal = d.sinais[0].chave;
    var s = estado.sinal;
    var info = d.sinais.filter(function (x) { return x.chave === s; })[0];
    document.getElementById("sinal-rotulo").textContent = "· " + info.rotulo;
    var q = d.quintis[s];
    var series = [];
    for (var i = 1; i <= d.grupos; i++) {
      series.push({ nome: "Q" + i + (i === 1 ? " (menor sinal)" : i === d.grupos ? " (maior sinal)" : ""),
                    dados: q["Q" + i], cor: corQuintil(i), largura: i === 1 || i === d.grupos ? 2.4 : 1.6 });
    }
    series.push({ nome: "Universo do sinal", dados: q.U, cor: B3.css("--text-muted"), tracejado: true, largura: 1.6 });
    B3.graficos.linhasTempo("g-sinal-quintis", { periodos: d.meses_retorno, series: series, log: estado.escala === "log",
                                                formatoY: B3.fmt.num2 });
    var medias = d.medias[s] || [];
    B3.graficos.barras("g-sinal-medias", {
      categorias: medias.map(function (_, j) { return "Q" + (j + 1); }),
      series: [{ nome: info.rotulo, dados: medias, cor: corQuintil(3) }], formatoY: B3.fmt.pct0 });
    var ic = d.ic[s];
    var cores = [B3.corPaleta(0), B3.corPaleta(1), B3.corPaleta(2)];
    B3.graficos.linhasTempo("g-sinal-ic", {
      periodos: d.meses_formacao, linhaEm: 0, formatoY: B3.fmt.num2,
      series: Object.keys(ic).sort(function (a, b) { return Number(a) - Number(b); }).map(function (h, j) {
        return { nome: "IC de " + h + (h === "1" ? " mês" : " meses"), dados: ic[h], cor: cores[j % cores.length],
                 largura: h === "12" ? 2.2 : 1.2 };
      }) });
    var colunas = [
      { chave: "rotulo", rotulo: "Sinal", texto: true },
      { chave: "familia", rotulo: "Família", texto: true, formato: function (v) { return v === "quant" ? "quant" : "fundamentalista"; } },
      { chave: "q5_q1", rotulo: "Q5 − Q1 (a.a.)", numerica: true, formato: B3.fmt.pctSinal, classe: B3.componentes.sinal },
      { chave: "p_rw_q5_q1", rotulo: "p RW", numerica: true, formato: fmtP },
      { chave: "mde_q5_q1", rotulo: "Mín. detectável", numerica: true, formato: B3.fmt.pct },
      { chave: "ic12", rotulo: "IC 12m", numerica: true, formato: B3.fmt.num3, classe: B3.componentes.sinal },
      { chave: "p_rw_ic12", rotulo: "p RW", numerica: true, formato: fmtP },
      { chave: "mde_ic12", rotulo: "Mín. detectável", numerica: true, formato: B3.fmt.num3 },
      { chave: "hipotese", rotulo: "Hipótese", texto: true, formato: function (v) { return v || "—"; } },
      { chave: "veredito", rotulo: "Veredito", texto: true, formato: function (v) { return v || "—"; } },
    ];
    var linhas = d.tabela.map(function (l) {
      return Object.assign({}, l, { _classe: l.sinal === s ? "destaque" : "" });
    });
    B3.componentes.tabela(document.getElementById("tabela-sinal"), colunas, linhas);
  }

  B3.vistaSinal = {
    iniciado: function () { return estado.iniciado; },
    iniciar: function () {
      estado.iniciado = true;
      var bloco = document.getElementById("bloco-sinal");
      if (!B3.indice || !B3.indice.sinal) {
        bloco.hidden = true;
        document.getElementById("sinal-descricao").textContent =
          "Sem o dado do estudo S. Gere com python src/scripts/exportar_estudo.py --estudo S.";
        return;
      }
      B3.ocupado(true);
      B3.carregar(B3.indice.sinal.letra + "_sinal").then(function (d) {
        estado.dado = d;
        estado.escala = B3.lerPreferencia("sinal.escala", "log");
        var preferido = B3.lerPreferencia("sinal.sinal", null);
        estado.sinal = d.quintis[preferido] ? preferido : d.sinais[0].chave;
        bloco.hidden = false;
        cartao();
        controles();
        redesenhar();
      }).catch(function (e) {
        bloco.hidden = true;
        B3.aviso("<strong>Sem o dado do estudo S:</strong> " + e.message);
      }).then(function () { B3.ocupado(false); });
    },
    redesenhar: redesenhar,
  };
})();
