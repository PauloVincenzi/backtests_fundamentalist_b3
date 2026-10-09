/*
 * Vista de 1 estudo (nº171, nº190, nº219, nº220): estudo, frequência, dividendo,
 * custo, métrica (variante), N, aporte anual e escala como controles. Trocar de
 * estudo mantém frequência, dividendo, custo, N, aporte e escala (a variante
 * volta à 1ª do estudo novo se a escolhida não existir nele). O aporte é
 * dimensão de cenário: no bruto, a rentabilidade não depende dele e o R$ é
 * reescalado; com corretagem, cada aporte da grade é um cenário pré-calculado.
 */
(function () {
  "use strict";
  var B3 = window.B3;
  var C = B3.componentes, G = B3.graficos, fmt = B3.fmt, el = B3.el;
  var TODAS = "__todas__";

  var estado = {
    estudo: null,
    freq: B3.lerPreferencia("freq", "Q"),
    div: B3.lerPreferencia("div", "carteira"),
    custo: B3.lerPreferencia("custo", "bruto"),
    n: B3.lerPreferencia("n", 10),
    aporte: B3.lerPreferencia("aporte", 12000),
    escala: B3.lerPreferencia("escala", "log"),
    variante: {},
    checkpoint: null,
  };

  function infoEstudo(letra) {
    return (B3.indice.estudos || []).filter(function (e) { return e.letra === letra; })[0];
  }
  function aportesDoEstudo(info) { return (info && info.aportes && info.aportes.length) ? info.aportes : B3.APORTES_PADRAO; }
  function cenarioAtual() { return B3.cenario(estado.freq, estado.div, estado.custo, estado.aporte); }
  function chaveDados() { return estado.estudo + "_" + cenarioAtual(); }

  function corVariante(dado, chave) {
    if (chave === "A") return B3.corEstudo("A");
    if (chave === "A_ref") return B3.css("--cor-ref-a");
    if (chave === "ROT_ref") return B3.css("--cor-ref-rot");
    var simuladas = dado.variantes.filter(function (v) { return !v.pendente && !v.referencia && v.chave !== "A"; });
    var i = simuladas.map(function (v) { return v.chave; }).indexOf(chave);
    return simuladas.length === 1 ? B3.corEstudo(dado.estudo) : B3.corPaleta(Math.max(i, 0));
  }

  function porN(v, n) {
    if (!v || !v.por_n) return null;
    return v.por_n[String(n)] || null;
  }
  function referenciaA(dado) {
    return dado.variantes.filter(function (v) { return v.chave === "A" || v.chave === "A_ref"; })[0];
  }
  // a régua do motor rotativo (nº181): rotação com ranking sorteado; só existe nos estudos rotativos (F)
  function referenciaRotacao(dado) {
    return dado.variantes.filter(function (v) { return v.chave === "ROT_ref"; })[0];
  }
  function rotuloVariante(v, curto) {
    if (v.chave === "A_ref") return curto ? "Aleatório A" : "Aleatório A (mesma janela)";
    if (v.chave === "ROT_ref") return curto ? "Rotação sorteada" : v.rotulo;
    return v.rotulo;
  }
  function ehReguaF(v) { return v.familia === "referencia_F"; }
  // com corretagem (parte fixa), o resultado só vale no aporte em que foi calculado (nº190): o arquivo já é o do aporte
  function aporteReescalavel(dado) { return !dado.cenario || dado.cenario.aporte_reescalavel !== false; }
  function aporteEfetivo(dado) { return aporteReescalavel(dado) && estado.aporte ? estado.aporte : dado.config.aporte_anual; }
  function fatorAporte(dado) {
    var base = dado.config.aporte_anual;
    return aporteReescalavel(dado) && estado.aporte && base ? estado.aporte / base : 1;
  }
  function nsDisponiveis(dado) { return dado.ns || [dado.n_padrao]; }
  function nValido(dado) {
    var ns = nsDisponiveis(dado);
    if (ns.indexOf(estado.n) >= 0) return estado.n;
    return ns.indexOf(dado.n_padrao) >= 0 ? dado.n_padrao : ns[0];
  }

  // ---- controles -----------------------------------------------------------
  function desenharControles(dado) {
    var info = infoEstudo(estado.estudo);
    C.segmentado(document.getElementById("seg-estudo"), (B3.indice.estudos || []).map(function (e) {
      return { valor: e.letra, rotulo: e.letra, titulo: e.letra + " — " + e.nome, cor: B3.corEstudo(e.letra) };
    }), estado.estudo, function (l) { estado.estudo = l; atualizar(); });

    C.segmentado(document.getElementById("seg-freq"), B3.FREQUENCIAS.map(function (f) {
      return { valor: f, rotulo: B3.ROTULO_FREQ[f], desabilitado: info.cenarios.indexOf(B3.cenario(f, estado.div, estado.custo, estado.aporte)) < 0 };
    }), estado.freq, function (f) { estado.freq = f; B3.gravarPreferencia("freq", f); atualizar(); });

    C.segmentado(document.getElementById("seg-div"), B3.TRATAMENTOS.map(function (t) {
      return { valor: t, rotulo: B3.ROTULO_DIV[t], desabilitado: info.cenarios.indexOf(B3.cenario(estado.freq, t, estado.custo, estado.aporte)) < 0 };
    }), estado.div, function (t) { estado.div = t; B3.gravarPreferencia("div", t); atualizar(); });

    C.segmentado(document.getElementById("seg-custo"), B3.CUSTOS.map(function (c) {
      return {
        valor: c, rotulo: B3.ROTULO_CUSTO[c], desabilitado: info.cenarios.indexOf(B3.cenario(estado.freq, estado.div, c, estado.aporte)) < 0,
        titulo: c === "bruto" ? "Sem custo de transação" :
          "Corretagem histórica de pessoa física por ordem, + ISS de 5%: tabela Bovespa até 1999, R$ 20 em 2000–2009, R$ 10 em 2010–2018/08, zero depois (nº189)",
      };
    }), estado.custo, function (c) { estado.custo = c; B3.gravarPreferencia("custo", c); atualizar(); });

    var opcoes = [];
    var simuladas = dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; });  // as réguas (A, rotação, F) ficam fora
    if (simuladas.length > 1) opcoes.push({ valor: TODAS, rotulo: "Todas as variantes (medianas)" });
    dado.variantes.forEach(function (v) {
      if (v.referencia) return;
      opcoes.push({ valor: v.chave, rotulo: v.rotulo + (v.pendente ? " (pendente)" : ""), grupo: v.pendente ? "Pendentes" : null });
    });
    C.seletor(document.getElementById("sel-variante"), opcoes, varianteAtual(dado), function (v) {
      estado.variante[estado.estudo] = v; estado.checkpoint = null; desenhar();
    });

    var ns = nsDisponiveis(dado);
    var slider = document.getElementById("ctl-n");
    // nº190: o cenário com corretagem pode ter sido exportado só no N padrão
    var soPadrao = ns.length === 1 && (info.ns || []).length > 1;
    var rotuloN = function (v) {
      return String(v) + (v === dado.n_padrao ? " (padrão)" : "") + (soPadrao ? " — só o N padrão neste cenário" : "");
    };
    slider.max = String(ns.length - 1);
    slider.value = String(Math.max(0, ns.indexOf(nValido(dado))));
    slider.disabled = ns.length <= 1;
    document.getElementById("rotulo-n").textContent = rotuloN(nValido(dado));
    slider.oninput = function () {
      estado.n = ns[parseInt(slider.value, 10)];
      B3.gravarPreferencia("n", estado.n);
      document.getElementById("rotulo-n").textContent = rotuloN(estado.n);
      desenhar();
    };

    // nº219: 4 aportes; no bruto só o R$ escala (mesmo arquivo), com corretagem cada aporte é outro cenário
    var reescala = aporteReescalavel(dado);
    var aportes = aportesDoEstudo(info);
    if (aportes.indexOf(estado.aporte) < 0) estado.aporte = aportes.indexOf(12000) >= 0 ? 12000 : aportes[0];
    C.segmentado(document.getElementById("seg-aporte"), aportes.map(function (a) {
      var existe = reescala || info.cenarios.indexOf(B3.cenario(estado.freq, estado.div, estado.custo, a)) >= 0;
      return { valor: a, rotulo: fmt.reais(a).replace(",00", "") + (a === 12000 ? " ★" : ""), desabilitado: !existe,
               titulo: (reescala ? B3.AVISO_APORTE_BRUTO : B3.AVISO_APORTE_CORRETAGEM) + (a === 12000 ? " ★ = aporte do cenário principal." : "") };
    }), estado.aporte, function (a) {
      estado.aporte = a; B3.gravarPreferencia("aporte", a);
      if (aporteReescalavel(dado)) desenhar(); else atualizar();
    });
    var avisoCusto = document.getElementById("aviso-custo");
    avisoCusto.innerHTML = reescala ? "<strong>Resultado bruto:</strong> " + B3.AVISO_APORTE_BRUTO
      : "<strong>Com corretagem, " + B3.rotuloAporte(dado.cenario.aporte || dado.config.aporte_anual) + ":</strong> " + B3.AVISO_APORTE_CORRETAGEM +
        (soPadrao ? " Este cenário foi exportado só no N padrão." : "");
    avisoCusto.hidden = false;

    C.segmentado(document.getElementById("seg-escala"), [{ valor: "log", rotulo: "Log" }, { valor: "linear", rotulo: "Linear" }],
      estado.escala, function (e) { estado.escala = e; B3.gravarPreferencia("escala", e); desenharControles(dado); desenharGraficos(dado); });
  }

  function varianteAtual(dado) {
    var escolhida = estado.variante[estado.estudo];
    var existe = escolhida === TODAS || dado.variantes.some(function (v) { return v.chave === escolhida; });
    if (escolhida && existe) return escolhida;
    var primeira = dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; })[0];
    return primeira ? primeira.chave : dado.variantes[0].chave;
  }

  function simulacoes(dado, v) {
    var pn = porN(v, nValido(dado));
    if (pn && pn.n_sims) return String(pn.n_sims);
    if (!v || !v.n_sims) return "—";
    return v.deterministico ? "1" : (nValido(dado) === dado.n_padrao ? String(dado.config.n_sims) : "grade");
  }

  // ---- cartão --------------------------------------------------------------
  function desenharCartao(dado, de) {
    var info = infoEstudo(estado.estudo);
    document.getElementById("estudo-titulo").textContent = "Estudo " + info.letra + " — " + info.nome;
    document.getElementById("estudo-descricao").textContent = info.descricao || "";
    var fatos = document.getElementById("estudo-fatos");
    fatos.innerHTML = "";
    var v = dado.variantes.filter(function (x) { return x.chave === varianteAtual(dado); })[0];
    var chips = [
      ["janela", fmt.mes(dado.periodos[0]) + " a " + fmt.mes(dado.periodos[dado.periodos.length - 1])],
      ["cenário", dado.cenario.rotulo + (dado.cenario.principal ? " ★ principal" : "")],
      ["aporte", B3.rotuloAporte(aporteEfetivo(dado))],
      ["rodadas", String(dado.rodada.filter(function (x) { return x; }).length) + " de R$ " + fmt.num2(dado.aporte_por_rodada * fatorAporte(dado))],
      ["N padrão", String(dado.n_padrao)],
      ["simulações", simulacoes(dado, v)],
      ["base final", (dado.proveniencia || {}).sha256_12_base_final || "—"],
      ["gerado em", ((dado.proveniencia || {}).gerado_em || "").slice(0, 10)],
    ];
    if (de) chips.push(["universo", de.tickers.length + " tickers"]);
    chips.forEach(function (c) { fatos.appendChild(el("span", { classe: "chip" }, [c[0] + ": ", el("strong", { texto: c[1] })])); });
  }

  // ---- gráficos ------------------------------------------------------------
  function seriesQuota(dado, n, chaves, comFaixa) {
    var out = [];
    chaves.forEach(function (chave) {
      var v = dado.variantes.filter(function (x) { return x.chave === chave; })[0];
      var d = porN(v, n);
      if (!d) return;
      var s = { nome: rotuloVariante(v), dados: d.quota.p50, cor: corVariante(dado, chave), largura: v.referencia ? 1.6 : 2.2 };
      if (comFaixa && v.n_sims > 1) s.faixa = { p10: d.quota.p10, p90: d.quota.p90 };
      if (v.referencia) s.tracejado = false;
      out.push(s);
    });
    return out;
  }

  function benchmarks(dado, campo, fator) {
    fator = fator || 1;
    var esc = function (a) { return a.map(function (x) { return fmt.ok(x) ? x * fator : null; }); };
    return [
      { nome: "CDI", dados: esc(dado.benchmarks.cdi[campo]), cor: B3.css("--cor-cdi"), tracejado: true, largura: 1.4 },
      { nome: "Ibovespa", dados: esc(dado.benchmarks.ibovespa[campo]), cor: B3.css("--cor-ibov"), pontilhado: true, largura: 2 },
    ];
  }

  function chavesVisiveis(dado) {
    var atual = varianteAtual(dado);
    var ref = referenciaA(dado);
    if (atual === TODAS) {
      return dado.variantes.filter(function (v) { return !v.pendente && !ehReguaF(v); }).map(function (v) { return v.chave; });
    }
    var out = [atual];
    var f = dado.variantes.filter(function (v) { return v.chave === "F_" + atual; })[0];
    if (f) out.push(f.chave);  // no G (nº220): o F na mesma métrica, a régua da regra de venda
    if (ref && ref.chave !== atual) out.push(ref.chave);
    var rot = referenciaRotacao(dado);
    if (rot && rot.chave !== atual) out.push(rot.chave);
    return out;
  }

  function desenharGraficos(dado) {
    var n = nValido(dado);
    var log = estado.escala === "log";
    var todas = varianteAtual(dado) === TODAS;
    var chaves = chavesVisiveis(dado);
    var fmtQ = function (v) { return fmt.ok(v) ? fmt.num2(v) + "×" : "—"; };

    G.linhasTempo("g-quota", {
      periodos: dado.periodos, log: log, formatoY: fmtQ, faixa: !todas, linhaEm: 1,
      series: seriesQuota(dado, n, chaves, !todas).concat(benchmarks(dado, "quota")),
    });
    document.getElementById("leg-quota").textContent =
      "Base 1,0 no 1º mês de rodada (" + fmt.mes(dado.periodos[0]) + "). " +
      (todas ? "Medianas de todas as variantes." : "Mediana e faixa p10–p90 das simulações (variantes determinísticas não têm faixa); ") +
      "N = " + n + ". Arraste para dar zoom; clique na legenda para esconder uma série.";

    // excesso sobre A
    var ref = referenciaA(dado), refN = porN(ref, n);
    var painelExc = document.getElementById("painel-excesso");
    var semRef = !ref || (chaves.length === 1 && chaves[0] === ref.chave) || dado.estudo === "A";
    painelExc.hidden = semRef;
    document.getElementById("painel-valor").style.gridColumn = semRef ? "1 / -1" : "";
    if (!semRef && refN) {
      G.linhasTempo("g-excesso", {
        periodos: dado.periodos, log: log, formatoY: fmtQ, linhaEm: 1,
        series: chaves.filter(function (c) { return c !== ref.chave; }).map(function (c) {
          var v = dado.variantes.filter(function (x) { return x.chave === c; })[0];
          var d = porN(v, n);
          return d ? { nome: v.rotulo, dados: B3.razao(d.quota.p50, refN.quota.p50), cor: corVariante(dado, c) } : null;
        }).filter(Boolean),
      });
    }

    // valor em R$
    var fator = fatorAporte(dado);
    var seriesValor = [];
    chaves.forEach(function (c) {
      var v = dado.variantes.filter(function (x) { return x.chave === c; })[0];
      var d = porN(v, n);
      if (!d) return;
      var esc = function (a) { return a.map(function (x) { return fmt.ok(x) ? x * fator : null; }); };
      var s = { nome: rotuloVariante(v), dados: esc(d.valor.p50), cor: corVariante(dado, c), largura: v.referencia ? 1.6 : 2.2 };
      if (!todas && v.n_sims > 1) s.faixa = { p10: esc(d.valor.p10), p90: esc(d.valor.p90) };
      seriesValor.push(s);
    });
    G.linhasTempo("g-valor", {
      periodos: dado.periodos, log: false, faixa: !todas, formatoY: fmt.compacto,
      series: seriesValor.concat(benchmarks(dado, "valor", fator)),
    });
    document.getElementById("leg-valor").textContent =
      "Aporte de " + fmt.reais(aporteEfetivo(dado)) + "/ano ("+ dado.cenario.rotulo.split(" · ")[0] + ": " + fmt.reais(dado.aporte_por_rodada * fator) +
      " por rodada), o mesmo fluxo no CDI e no Ibovespa. Mediana das simulações em R$ — não é o valor implícito pela quota mediana.";

    // blocos
    var cats = dado.blocos_fim.map(function (p) { return p.slice(0, 4) + "/" + p.slice(5, 7); });
    var seriesBlocos = chaves.slice(0, todas ? 12 : 2).map(function (c) {
      var v = dado.variantes.filter(function (x) { return x.chave === c; })[0];
      var d = porN(v, n);
      return d ? { nome: rotuloVariante(v, true), dados: d.blocos, cor: corVariante(dado, c) } : null;
    }).filter(Boolean);
    seriesBlocos.push({ nome: "CDI", dados: dado.benchmarks.cdi.blocos, cor: B3.css("--cor-cdi") });
    seriesBlocos.push({ nome: "Ibovespa", dados: dado.benchmarks.ibovespa.blocos, cor: B3.css("--cor-ibov") });
    G.barras("g-blocos", { categorias: cats, series: seriesBlocos });
  }

  // ---- tabela resumo -------------------------------------------------------
  function desenharTabela(dado) {
    var n = nValido(dado);
    var fator = fatorAporte(dado);
    var ref = porN(referenciaA(dado), n);
    var cagrA = ref && ref.resumo ? ref.resumo.cagr : null;
    var rot = porN(referenciaRotacao(dado), n);
    var cagrRot = rot && rot.resumo ? rot.resumo.cagr : null;
    document.getElementById("resumo-cenario").textContent = "· " + dado.cenario.rotulo + " · N = " + n;
    var linhas = [], temAleat = false;
    dado.variantes.forEach(function (v) {
      var d = porN(v, n);
      if (!d) return;
      var r = d.resumo || {};
      var rob = (v.robustez || {}).vs_a || {};
      if (fmt.ok(rob.p_aleat)) temAleat = true;
      var ehA = v.chave === "A" || v.chave === "A_ref";
      linhas.push({
        serie: rotuloVariante(v), _marca: corVariante(dado, v.chave), _classe: v.referencia || v.chave === "A" ? "destaque" : "",
        cagr: r.cagr, exc_a: ehA ? null : r.exc_a, exc_rot: v.chave === "ROT_ref" ? null : r.exc_rot, exc_cdi: r.exc_cdi, vol: r.vol, dd: r.dd,
        sharpe: r.sharpe, sortino: r.sortino, calmar: r.calmar, valor: fmt.ok(r.valor_final) ? r.valor_final * fator : null,
        p: n === dado.n_padrao ? rob.p_rw : null,
        p_aleat: n === dado.n_padrao ? rob.p_aleat : null,
      });
    });
    ["cdi", "ibovespa"].forEach(function (b) {
      var r = dado.benchmarks[b].resumo || {};
      linhas.push({
        serie: b === "cdi" ? "CDI" : "Ibovespa", _marca: B3.css(b === "cdi" ? "--cor-cdi" : "--cor-ibov"), _classe: "benchmark",
        cagr: r.cagr, exc_a: fmt.ok(cagrA) && fmt.ok(r.cagr) ? r.cagr - cagrA : null,
        exc_rot: fmt.ok(cagrRot) && fmt.ok(r.cagr) ? r.cagr - cagrRot : null, exc_cdi: r.exc_cdi, vol: r.vol, dd: r.dd,
        sharpe: r.sharpe, sortino: r.sortino, calmar: r.calmar, valor: fmt.ok(r.valor_final) ? r.valor_final * fator : null,
        p: null, p_aleat: null,
      });
    });
    var aporteReal = (porN(dado.variantes.filter(function (v) { return !v.pendente; })[0], n) || {}).resumo || {};
    var colunas = [
      { chave: "serie", rotulo: "Série" },
      { chave: "cagr", rotulo: "CAGR", formato: fmt.pct },
      { chave: "exc_a", rotulo: "− aleatório A", titulo: "Excesso de CAGR sobre o aleatório A (mesma janela, mesmo cenário, mesmo N)", formato: fmt.pctSinal, classe: C.sinal },
    ];
    if (fmt.ok(cagrRot)) {
      colunas.push({ chave: "exc_rot", rotulo: "− rotação sorteada", titulo: "Excesso de CAGR sobre a rotação sorteada: o mesmo motor rotativo, N e imposto, com o ranking sorteado a cada rodada (nº181)", formato: fmt.pctSinal, classe: C.sinal });
    }
    C.tabela(document.getElementById("tabela-resumo"), colunas.concat([
      { chave: "exc_cdi", rotulo: "− CDI", titulo: "Excesso de CAGR sobre o CDI", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "vol", rotulo: "Vol.", formato: fmt.pct },
      { chave: "dd", rotulo: "Drawdown", formato: fmt.pct },
      { chave: "sharpe", rotulo: "Sharpe", formato: fmt.num2 },
      { chave: "sortino", rotulo: "Sortino", formato: fmt.num2 },
      { chave: "calmar", rotulo: "Calmar", formato: fmt.num2 },
      { chave: "valor", rotulo: "Valor final", titulo: "Mediana em R$ com o aporte escolhido (aporte total corrigido pelo IPCA: " + fmt.reais((aporteReal.aporte_total_real || 0) * fator) + ")", formato: fmt.reais },
      { chave: "p", rotulo: "p ajust. vs A", titulo: "Excesso sobre o aleatório A: bootstrap estacionário studentizado com H0 imposta, p ajustado por Romano-Wolf entre as variantes do cenário (só no N padrão; o ajuste global do estudo está em robustez_vs_aleatorio.csv), nº192", formato: fmt.num3 },
    ]).concat(temAleat ? [
      { chave: "p_aleat", rotulo: "p aleat. vs A", titulo: "Aleatorização: (1 + simulações do aleatório A com CAGR ≥ o da variante) ÷ (1 + simulações), só nas variantes determinísticas, nº192", formato: fmt.num3 },
    ] : []), linhas, { chave: "cagr", dir: "desc" });
  }

  // ---- os 6 cenários do custo escolhido (frequência × dividendo) ----------
  function desenharCenarios(dado) {
    var info = infoEstudo(estado.estudo);
    var atual = varianteAtual(dado);
    var chave = atual === TODAS ? (dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; })[0] || {}).chave : atual;
    var n = nValido(dado);
    var estudo = estado.estudo;
    var custo = estado.custo;
    var doCusto = info.cenarios.filter(function (c) {
      var lc = B3.lerCenario(c);
      return lc.custo === custo && (custo === "bruto" || lc.aporte === Number(estado.aporte));
    });
    document.getElementById("leg-cenarios").textContent = "Quota mediana no N escolhido; cada cenário medido a partir da sua 1ª rodada. " +
      "Cor = frequência; traço = tratamento do dividendo. Custo: " + B3.ROTULO_CUSTO[custo].toLowerCase() + ".";
    Promise.all(doCusto.map(function (c) { return B3.carregar(estudo + "_" + c); })).then(function (todos) {
      if (estudo !== estado.estudo) return;
      var eixo = todos.reduce(function (a, d) { return d.periodos.length > a.length ? d.periodos : a; }, []);
      var series = todos.map(function (d) {
        var v = d.variantes.filter(function (x) { return x.chave === chave; })[0];
        var pn = porN(v, n);
        if (!pn) return null;
        var mapa = {};
        d.periodos.forEach(function (p, i) { mapa[p] = pn.quota.p50[i]; });
        var f = d.cenario.frequencia, t = d.cenario.tratamento;
        return {
          nome: d.cenario.rotulo, dados: eixo.map(function (p) { return mapa[p] === undefined ? null : mapa[p]; }),
          cor: f === "Q" ? B3.corPaleta(0) : B3.corPaleta(1), largura: t === "carteira" ? 2.4 : 1.8,
          tracejado: t === "acao", pontilhado: t === "nenhum",
        };
      }).filter(Boolean);
      var cdi = todos.filter(function (d) { return d.cenario.frequencia === "M"; })[0] || todos[0];
      series.push({ nome: "CDI", dados: eixo.map(function (p) { var i = cdi.periodos.indexOf(p); return i < 0 ? null : cdi.benchmarks.cdi.quota[i]; }),
                    cor: B3.css("--cor-cdi"), tracejado: true, largura: 1.2 });
      G.linhasTempo("g-cenarios", { periodos: eixo, log: estado.escala === "log", series: series, linhaEm: 1,
                                     formatoY: function (v) { return fmt.ok(v) ? fmt.num2(v) + "×" : "—"; } });
    }).catch(function (e) { G.limpar("g-cenarios"); B3.aviso("<strong>Cenários:</strong> " + e.message); });
  }

  // ---- custo × aporte (nº219) -------------------------------------------------
  function resumoDe(d, chave) {
    var v = d.variantes.filter(function (x) { return x.chave === chave; })[0];
    var pn = porN(v, d.n_padrao);
    return pn && pn.resumo ? pn.resumo : {};
  }
  function desenharAporte(dado) {
    var info = infoEstudo(estado.estudo);
    var atual = varianteAtual(dado);
    var chave = atual === TODAS ? (dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; })[0] || {}).chave : atual;
    var estudo = estado.estudo;
    var aportes = aportesDoEstudo(info);
    var bruto = B3.cenario(estado.freq, estado.div, "bruto");
    var nomes = aportes.map(function (a) { return B3.cenario(estado.freq, estado.div, "corretagem", a); });
    var existentes = [bruto].concat(nomes).filter(function (c) { return info.cenarios.indexOf(c) >= 0; });
    var painel = document.getElementById("painel-aporte");
    painel.hidden = existentes.length < 2;
    if (painel.hidden) return;
    var v = dado.variantes.filter(function (x) { return x.chave === chave; })[0] || {};
    document.getElementById("aporte-cenario").textContent = "· " + (v.rotulo || "") + " · " + B3.ROTULO_FREQ[estado.freq].toLowerCase() +
      " · " + B3.ROTULO_DIV[estado.div].toLowerCase() + " · N = " + dado.n_padrao;
    Promise.all(existentes.map(function (c) { return B3.carregar(estudo + "_" + c); })).then(function (todos) {
      if (estudo !== estado.estudo) return;
      var porNome = {};
      existentes.forEach(function (c, i) { porNome[c] = todos[i]; });
      var db = porNome[bruto] || {};
      var rb = db.variantes ? resumoDe(db, chave) : {};
      var ab = db.variantes ? resumoDe(db, (referenciaA(db) || {}).chave) : {};
      var cdiB = db.benchmarks ? db.benchmarks.cdi.resumo.cagr : null;
      var linhas = [];
      aportes.forEach(function (a, i) {
        var d = porNome[nomes[i]];
        if (!d) return;
        var rc = resumoDe(d, chave), ac = resumoDe(d, (referenciaA(d) || {}).chave);
        linhas.push({ aporte: fmt.reais(a) + "/ano" + (d.cenario.principal ? " ★" : ""), _classe: d.cenario.principal ? "destaque" : "",
                      _a: a, cagr_b: rb.cagr, cagr_c: rc.cagr, perda: fmt.ok(rb.cagr) && fmt.ok(rc.cagr) ? rb.cagr - rc.cagr : null,
                      a_b: ab.cagr, a_c: ac.cagr, cdi_b: cdiB, cdi_c: d.benchmarks.cdi.resumo.cagr,
                      exc_a: fmt.ok(rc.cagr) && fmt.ok(ac.cagr) ? rc.cagr - ac.cagr : null,
                      exc_cdi: fmt.ok(rc.cagr) && fmt.ok(d.benchmarks.cdi.resumo.cagr) ? rc.cagr - d.benchmarks.cdi.resumo.cagr : null });
      });
      G.barras("g-aporte", {
        categorias: linhas.map(function (l) { return l.aporte; }),
        series: [
          { nome: (v.rotulo || chave) + " · bruto", dados: linhas.map(function (l) { return l.cagr_b; }), cor: B3.corPaleta(0) },
          { nome: (v.rotulo || chave) + " · com corretagem", dados: linhas.map(function (l) { return l.cagr_c; }), cor: B3.corPaleta(1) },
          { nome: "Aleatório A · com corretagem", dados: linhas.map(function (l) { return l.a_c; }), cor: B3.css("--cor-ref-a") },
          { nome: "CDI investível", dados: linhas.map(function (l) { return l.cdi_c; }), cor: B3.css("--cor-cdi") },
        ],
      });
      C.tabela(document.getElementById("tabela-aporte"), [
        { chave: "aporte", rotulo: "Aporte" },
        { chave: "cagr_b", rotulo: "CAGR bruto", formato: fmt.pct },
        { chave: "cagr_c", rotulo: "CAGR com corretagem", formato: fmt.pct },
        { chave: "perda", rotulo: "Perda da corretagem", titulo: "CAGR bruto − CAGR com corretagem (nº219, H1: cai com o aporte)", formato: fmt.pctSinal, classe: C.sinal },
        { chave: "a_c", rotulo: "Aleatório A (corretagem)", formato: fmt.pct },
        { chave: "exc_a", rotulo: "− aleatório A", formato: fmt.pctSinal, classe: C.sinal },
        { chave: "cdi_b", rotulo: "CDI (índice)", formato: fmt.pct },
        { chave: "cdi_c", rotulo: "CDI investível", titulo: "O CDI com o custo da época: fundo DI até 2001, Tesouro Selic depois (nº219)", formato: fmt.pct },
        { chave: "exc_cdi", rotulo: "− CDI investível", formato: fmt.pctSinal, classe: C.sinal },
      ], linhas, { chave: "_a", dir: "asc" });
    }).catch(function (e) { G.limpar("g-aporte"); B3.aviso("<strong>Custo × aporte:</strong> " + e.message); });
  }

  // ---- G × F × rotação sorteada (nº220) --------------------------------------
  function desenharG(dado) {
    var refsF = dado.variantes.filter(ehReguaF);
    var painel = document.getElementById("painel-g");
    painel.hidden = !refsF.length;
    if (!refsF.length) return;
    document.getElementById("g-cenario").textContent = "· " + dado.cenario.rotulo + (dado.cenario.principal ? " ★ principal" : "");
    var rot = resumoDe(dado, "ROT_ref");
    var vRot = dado.variantes.filter(function (x) { return x.chave === "ROT_ref"; })[0] || {};
    var oRot = vRot.operacional || {};
    var fator = fatorAporte(dado);
    var atual = varianteAtual(dado);
    var linhas = dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; }).map(function (v) {
      var f = dado.variantes.filter(function (x) { return x.chave === "F_" + v.chave; })[0];
      var rg = resumoDe(dado, v.chave), rf = f ? resumoDe(dado, f.chave) : {};
      var og = v.operacional || {}, of = (f && f.operacional) || {};
      var rob = v.robustez || {};
      return {
        serie: v.rotulo, _classe: v.chave === atual ? "destaque" : "",
        cagr_g: rg.cagr, cagr_f: rf.cagr, g_f: fmt.ok(rg.cagr) && fmt.ok(rf.cagr) ? rg.cagr - rf.cagr : null,
        cagr_rot: rot.cagr, g_rot: fmt.ok(rg.cagr) && fmt.ok(rot.cagr) ? rg.cagr - rot.cagr : null,
        giro_g: og.giro_anual, giro_f: of.giro_anual, imp_g: fmt.ok(og.imposto) ? og.imposto * fator : null,
        imp_f: fmt.ok(of.imposto) ? of.imposto * fator : null, cor_g: og.corretagem, cor_f: of.corretagem,
        prazo_g: og.prazo_medio_meses, prazo_f: of.prazo_medio_meses, pos_g: og.posicoes_medias,
        p_f: (rob.vs_f || {}).p_rw, p_rot: (rob.vs_rot || {}).p_rw,
      };
    });
    linhas.push({ serie: rotuloVariante(vRot), _classe: "benchmark", cagr_rot: rot.cagr, giro_g: oRot.giro_anual,
                  imp_g: fmt.ok(oRot.imposto) ? oRot.imposto * fator : null, cor_g: oRot.corretagem, prazo_g: oRot.prazo_medio_meses,
                  pos_g: oRot.posicoes_medias });
    var fmtMeses = function (v) { return fmt.ok(v) ? fmt.num2(v).replace(/,\d+$/, "") : "—"; };
    C.tabela(document.getElementById("tabela-g"), [
      { chave: "serie", rotulo: "Métrica" },
      { chave: "cagr_g", rotulo: "CAGR G", formato: fmt.pct },
      { chave: "cagr_f", rotulo: "CAGR F", formato: fmt.pct },
      { chave: "g_f", rotulo: "G − F", titulo: "Efeito da regra de venda, mesma métrica, cenário e aporte (nº220)", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "p_f", rotulo: "p vs F", titulo: "Romano-Wolf entre as 8 métricas, excesso do G sobre o F (nº192)", formato: fmt.num3 },
      { chave: "g_rot", rotulo: "− rotação", titulo: "G menos a rotação sorteada com a mesma regra de venda", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "p_rot", rotulo: "p vs rotação", formato: fmt.num3 },
      { chave: "giro_g", rotulo: "Giro G", formato: fmt.pct0 },
      { chave: "giro_f", rotulo: "Giro F", formato: fmt.pct0 },
      { chave: "imp_g", rotulo: "Imposto G", formato: fmt.reais },
      { chave: "imp_f", rotulo: "Imposto F", formato: fmt.reais },
      { chave: "cor_g", rotulo: "Corretagem G", formato: fmt.reais },
      { chave: "cor_f", rotulo: "Corretagem F", formato: fmt.reais },
      { chave: "prazo_g", rotulo: "Permanência G (meses)", formato: fmtMeses },
      { chave: "prazo_f", rotulo: "Permanência F (meses)", formato: fmtMeses },
      { chave: "pos_g", rotulo: "Posições médias", formato: fmt.num2 },
    ], linhas, { chave: "g_f", dir: "desc" });
  }

  // ---- carteira ilustrativa e universo -------------------------------------
  function estadosNoMes(de, periodo) {
    var t = de.periodos.indexOf(periodo);
    var out = new Int8Array(de.tickers.length);
    if (t < 0) return out;
    de.estados.forEach(function (rle, k) {
      for (var i = 0; i < rle.length; i += 3) {
        if (t >= rle[i] && t < rle[i] + rle[i + 1]) { out[k] = rle[i + 2]; break; }
      }
    });
    return out;
  }

  function desenharCarteira(dado, de) {
    var atual = varianteAtual(dado);
    var chave = atual === TODAS ? (dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; })[0] || {}).chave : atual;
    var v = dado.variantes.filter(function (x) { return x.chave === chave; })[0];
    var sel = document.getElementById("sel-checkpoint");
    var comp = (v && v.composicao) || [];
    if (!comp.length) {
      sel.innerHTML = ""; document.getElementById("tabela-composicao").innerHTML = "";
      document.getElementById("grade-tickers").innerHTML = ""; return;
    }
    var periodosCk = comp.map(function (c) { return c.periodo; });
    if (periodosCk.indexOf(estado.checkpoint) < 0) estado.checkpoint = periodosCk[periodosCk.length - 1];
    C.seletor(sel, periodosCk.map(function (p) { return { valor: p, rotulo: fmt.mes(p) }; }), estado.checkpoint, function (p) {
      estado.checkpoint = p; desenharCarteira(dado, de);
    });
    var ck = comp[periodosCk.indexOf(estado.checkpoint)];
    var fator = fatorAporte(dado);
    document.getElementById("checkpoint-resumo").textContent =
      v.rotulo + " · N = " + dado.n_padrao + " · " + ck.n_ativos + " posições · " + fmt.reais(ck.total * fator) +
      (ck.caixa > 0 ? " (caixa " + fmt.reais(ck.caixa * fator) + ")" : "");
    var linhas = ck.itens.map(function (it) {
      var tk = de.tickers[it[0]] || { t: "?", nome: "", setor: "" };
      return { ticker: tk.t, nome: tk.nome, setor: tk.setor, valor: it[1] * fator, peso: ck.total > 0 ? it[1] / ck.total : null };
    });
    if (ck.outros > 0) linhas.push({ ticker: "outras " + (ck.n_ativos - ck.itens.length), nome: "", setor: "", valor: ck.outros * fator, peso: ck.outros / ck.total, _fim: true });
    C.tabela(document.getElementById("tabela-composicao"), [
      { chave: "ticker", rotulo: "Ticker" },
      { chave: "nome", rotulo: "Empresa", texto: true },
      { chave: "setor", rotulo: "Setor", texto: true },
      { chave: "valor", rotulo: "Valor", formato: fmt.reais },
      { chave: "peso", rotulo: "% carteira", formato: fmt.pct },
    ], linhas, { chave: "valor", dir: "desc" });

    // grade do universo no mês do checkpoint, compras da rodada destacadas
    var est = estadosNoMes(de, ck.periodo);
    var i = dado.periodos.indexOf(ck.periodo);
    var comprados = {};
    ((v.selecionados || {})[String(i)] || []).forEach(function (k) { comprados[k] = true; });
    var porSetor = {};
    de.tickers.forEach(function (tk, k) {
      if (!est[k]) return;
      (porSetor[tk.setor] = porSetor[tk.setor] || []).push(k);
    });
    var grade = document.getElementById("grade-tickers");
    grade.innerHTML = "";
    Object.keys(porSetor).sort().forEach(function (setor) {
      var ks = porSetor[setor];
      var g = el("div", { classe: "grupo-setor" }, [el("div", { classe: "nome-setor", texto: setor + " · " + ks.length })]);
      var chips = el("div", { classe: "grade-tickers" });
      ks.forEach(function (k) {
        var tk = de.tickers[k];
        chips.appendChild(el("span", { classe: "ticker estado-" + est[k] + (comprados[k] ? " comprado" : ""), title: tk.t + " — " + tk.nome, texto: tk.t }));
      });
      g.appendChild(chips);
      grade.appendChild(g);
    });
  }

  // ---- ciclo ---------------------------------------------------------------
  var dadoAtual = null, estudoAtual = null;

  function desenhar() {
    if (!dadoAtual) return;
    var dado = dadoAtual, de = estudoAtual;
    desenharControles(dado);
    desenharCartao(dado, de);
    var v = dado.variantes.filter(function (x) { return x.chave === varianteAtual(dado); })[0];
    var pendente = v && v.pendente;
    document.getElementById("painel-pendente").hidden = !pendente;
    document.getElementById("bloco-graficos").hidden = !!pendente;
    if (pendente) {
      document.getElementById("pendente-titulo").textContent = v.rotulo + " — sem simulação";
      document.getElementById("pendente-motivo").textContent = v.pendente;
      return;
    }
    desenharGraficos(dado);
    desenharTabela(dado);
    desenharAporte(dado);
    desenharG(dado);
    desenharCenarios(dado);
    if (de) desenharCarteira(dado, de);
  }

  function atualizar() {
    var info = infoEstudo(estado.estudo);
    if (!info) return;
    if (info.cenarios.indexOf(cenarioAtual()) < 0) {
      var mesmoCusto = info.cenarios.filter(function (c) { return B3.lerCenario(c).custo === estado.custo; });
      // o mais perto do pedido: mesma frequência e dividendo (muda só o aporte), senão o 1º do mesmo custo
      var perto = mesmoCusto.filter(function (c) { var l = B3.lerCenario(c); return l.freq === estado.freq && l.div === estado.div; });
      var c = B3.lerCenario(perto[0] || mesmoCusto[0] || info.cenarios[0]);
      estado.freq = c.freq; estado.div = c.div; estado.custo = c.custo;
      if (c.custo !== "bruto") estado.aporte = c.aporte;
    }
    B3.gravarPreferencia("estudo", estado.estudo);
    B3.ocupado(true);
    var alvo = chaveDados();
    Promise.all([B3.carregar(alvo), B3.carregar(estado.estudo + "_estudo").catch(function () { return null; })])
      .then(function (r) {
        if (alvo !== chaveDados()) return;
        dadoAtual = r[0]; estudoAtual = r[1];
        B3.aviso("");
        desenhar();
      })
      .catch(function (e) { B3.aviso("<strong>Dado não carregado:</strong> " + e.message); })
      .then(function () { B3.ocupado(false); });
  }

  B3.vistaEstudo = {
    iniciar: function () {
      ["freq", "div", "custo", "n", "aporte", "escala"].forEach(function (k) { estado[k] = B3.lerPreferencia(k, estado[k]); });
      var pref = B3.lerPreferencia("estudo", "A");
      if (!B3.lerPreferencia("aberto_v4", false)) {  // nº219: a 1ª abertura mostra o cenário principal
        estado.freq = "Q"; estado.div = "carteira"; estado.custo = "corretagem"; estado.aporte = 12000; estado.n = 10;
        B3.gravarPreferencia("aberto_v4", true);
      }
      estado.estudo = infoEstudo(pref) ? pref : (B3.indice.estudos[0] || {}).letra;
      atualizar();
    },
    redesenhar: function () { desenhar(); },
  };
})();
