/*
 * Gráficos sobre o ECharts (nº171): linha no tempo com faixa p10–p90,
 * escala log, tooltip de eixo, zoom e legenda clicável; barras de blocos.
 * O tema é montado das variáveis CSS (tokens.css + base.css), então claro e
 * escuro seguem a página; trocar o tema refaz os gráficos.
 */
(function () {
  "use strict";
  var B3 = window.B3;
  var instancias = {};

  function tema() {
    return {
      texto: B3.css("--text-primary"),
      secundario: B3.css("--text-secondary"),
      mudo: B3.css("--text-muted"),
      borda: B3.css("--border"),
      bordaForte: B3.css("--border-strong"),
      superficie: B3.css("--surface"),
      superficie2: B3.css("--surface-2"),
      fonte: B3.css("--font-display"),
      mono: B3.css("--font-mono"),
    };
  }

  function instancia(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    var inst = instancias[id];
    if (!inst || inst.isDisposed()) {
      inst = echarts.init(el, null, { renderer: "canvas" });
      instancias[id] = inst;
    }
    return inst;
  }

  function eixoTempo(periodos, t) {
    return {
      type: "category",
      data: periodos,
      boundaryGap: false,
      axisLine: { lineStyle: { color: t.bordaForte } },
      axisTick: { show: false },
      axisLabel: {
        color: t.mudo, fontFamily: t.mono, fontSize: 10, hideOverlap: true,
        interval: function (i, p) { return marcaAno(p, periodos.length); },
        formatter: function (p) { return p.slice(0, 4); },
      },
      axisTick: { show: true, alignWithLabel: true, interval: function (i, p) { return marcaAno(p, periodos.length); },
                  lineStyle: { color: t.bordaForte } },
      splitLine: { show: false },
    };
  }

  // rótulo só em janeiro (a cada 2 anos em janelas longas)
  function marcaAno(p, total) {
    if (!p || p.slice(5, 7) !== "01") return false;
    return total <= 180 || parseInt(p.slice(0, 4), 10) % 2 === 0;
  }

  function eixoValor(t, log, formatador) {
    return {
      type: log ? "log" : "value",
      logBase: 10,
      scale: true,
      // no log, o ECharts arredonda o eixo para potências de 10; aqui a faixa segue o dado
      min: log ? function (v) { return v.min * 0.92; } : null,
      max: log ? function (v) { return v.max * 1.08; } : null,
      axisLabel: { color: t.mudo, fontFamily: t.mono, fontSize: 10, formatter: formatador },
      splitLine: { lineStyle: { color: t.borda } },
      axisLine: { show: false },
    };
  }

  function base(t) {
    return {
      backgroundColor: "transparent",
      animationDuration: 300,
      textStyle: { fontFamily: t.fonte, color: t.texto },
      grid: { left: 64, right: 24, top: 44, bottom: 64, containLabel: false },
      legend: {
        type: "scroll", top: 4, left: 0, right: 0,
        textStyle: { color: t.secundario, fontSize: 11 },
        pageIconColor: t.secundario, pageTextStyle: { color: t.mudo },
        inactiveColor: t.bordaForte,
      },
      tooltip: {
        trigger: "axis", confine: true,
        backgroundColor: t.superficie, borderColor: t.bordaForte,
        textStyle: { color: t.texto, fontSize: 12, fontFamily: t.fonte },
        axisPointer: { type: "line", lineStyle: { color: t.bordaForte } },
      },
    };
  }

  function zoom(t) {
    return [
      { type: "inside", throttle: 50 },
      {
        type: "slider", height: 18, bottom: 10, borderColor: t.borda,
        textStyle: { color: t.mudo, fontSize: 10 },
        fillerColor: "rgba(127,127,127,0.12)", dataBackground: { lineStyle: { color: t.bordaForte }, areaStyle: { color: t.superficie2 } },
        handleStyle: { color: t.superficie2, borderColor: t.bordaForte },
        labelFormatter: function (i, valor) { return B3.fmt.mes(valor); },
      },
    ];
  }

  /*
   * Linhas no tempo. `series`: [{nome, dados, cor, tracejado, pontilhado,
   * largura, faixa: {p10, p90}}]. A faixa entra como duas séries empilhadas
   * com o MESMO nome da linha, então a legenda liga/desliga as três juntas.
   */
  B3.graficos = {
    tema: tema,

    linhasTempo: function (id, cfg) {
      var inst = instancia(id);
      if (!inst) return;
      var t = tema();
      var fmtY = cfg.formatoY || B3.fmt.num2;
      var series = [];
      cfg.series.forEach(function (s, i) {
        if (s.faixa && cfg.faixa !== false) {
          var p10 = s.faixa.p10, p90 = s.faixa.p90;
          var faixaId = "faixa-" + i;
          series.push({
            id: faixaId + "-base", name: s.nome, type: "line", data: p10, stack: faixaId, symbol: "none",
            lineStyle: { opacity: 0 }, itemStyle: { color: s.cor }, silent: true, tooltip: { show: false }, z: 1,
          });
          series.push({
            id: faixaId + "-alto", name: s.nome, type: "line", stack: faixaId, symbol: "none", silent: true,
            data: p90.map(function (v, k) { return B3.fmt.ok(v) && B3.fmt.ok(p10[k]) ? v - p10[k] : null; }),
            lineStyle: { opacity: 0 }, itemStyle: { color: s.cor }, areaStyle: { color: s.cor, opacity: 0.14 }, tooltip: { show: false }, z: 1,
          });
        }
        series.push({
          id: "linha-" + i, name: s.nome, type: "line", data: s.dados, symbol: "none", showSymbol: false,
          connectNulls: false, z: 3,
          lineStyle: { color: s.cor, width: s.largura || 2, type: s.pontilhado ? "dotted" : s.tracejado ? "dashed" : "solid" },
          itemStyle: { color: s.cor },
          emphasis: { focus: "series" },
        });
      });
      var opcao = base(t);
      opcao.xAxis = eixoTempo(cfg.periodos, t);
      opcao.yAxis = eixoValor(t, cfg.log, fmtY);
      if (cfg.linhaEm !== undefined) {
        series.push({ id: "ref", name: "", type: "line", data: [], markLine: {
          silent: true, symbol: "none", lineStyle: { color: t.bordaForte, type: "solid", width: 1 },
          label: { show: false }, data: [{ yAxis: cfg.linhaEm }] } });
      }
      opcao.series = series;
      opcao.dataZoom = zoom(t);
      opcao.legend.data = cfg.series.map(function (s) { return s.nome; });
      opcao.tooltip.formatter = function (params) {
        var linhas = params.filter(function (p) { return String(p.seriesId).indexOf("linha-") === 0 && B3.fmt.ok(p.value); });
        if (!linhas.length) return "";
        linhas.sort(function (a, b) { return b.value - a.value; });
        var cab = "<div style='font-weight:700;margin-bottom:4px'>" + B3.fmt.mes(params[0].axisValue) + "</div>";
        return cab + linhas.map(function (p) {
          var s = cfg.series[parseInt(String(p.seriesId).slice(6), 10)];
          var extra = "";
          if (s && s.faixa && cfg.faixa !== false) {
            extra = " <span style='opacity:.65'>(" + fmtY(s.faixa.p10[p.dataIndex]) + " – " + fmtY(s.faixa.p90[p.dataIndex]) + ")</span>";
          }
          return p.marker + p.seriesName + ": <b>" + fmtY(p.value) + "</b>" + extra;
        }).join("<br>");
      };
      inst.setOption(opcao, true);
    },

    barras: function (id, cfg) {
      var inst = instancia(id);
      if (!inst) return;
      var t = tema();
      var fmtY = cfg.formatoY || B3.fmt.pct0;
      var opcao = base(t);
      opcao.grid.bottom = 40;
      opcao.tooltip.trigger = "axis";
      opcao.tooltip.axisPointer = { type: "shadow" };
      opcao.tooltip.formatter = function (params) {
        return "<div style='font-weight:700;margin-bottom:4px'>" + params[0].axisValue + "</div>" + params.map(function (p) {
          return p.marker + p.seriesName + ": <b>" + B3.fmt.pct(p.value) + "</b>";
        }).join("<br>");
      };
      opcao.xAxis = {
        type: "category", data: cfg.categorias,
        axisLabel: { color: t.mudo, fontFamily: t.mono, fontSize: 10, hideOverlap: true },
        axisLine: { lineStyle: { color: t.bordaForte } }, axisTick: { show: false },
      };
      opcao.yAxis = eixoValor(t, false, fmtY);
      opcao.series = cfg.series.map(function (s) {
        return { name: s.nome, type: "bar", data: s.dados, itemStyle: { color: s.cor, borderRadius: [2, 2, 0, 0] }, barMaxWidth: 14,
                 emphasis: { focus: "series" } };
      });
      opcao.dataZoom = [{ type: "inside" }];
      inst.setOption(opcao, true);
    },

    limpar: function (id) {
      var inst = instancias[id];
      if (inst && !inst.isDisposed()) inst.clear();
    },

    refazerTodos: function () {
      Object.keys(instancias).forEach(function (id) {
        if (!instancias[id].isDisposed()) instancias[id].dispose();
        delete instancias[id];
      });
    },

    redimensionar: function () {
      Object.keys(instancias).forEach(function (id) {
        var inst = instancias[id];
        if (!inst.isDisposed()) inst.resize();
      });
    },
  };

  window.addEventListener("resize", function () { B3.graficos.redimensionar(); });
})();
