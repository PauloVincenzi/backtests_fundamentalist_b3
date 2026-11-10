/*
 * Vista de 1 estudo (nº171, nº190, nº219, nº220): estudo, frequência, dividendo,
 * custo, métrica (variante), N, aporte anual e escala como controles. Trocar de
 * estudo mantém frequência, dividendo, custo, N, aporte e escala (a variante
 * volta à 1ª do estudo novo se a escolhida não existir nele). O aporte é
 * dimensão de cenário: no bruto, a rentabilidade não depende dele e o R$ é
 * reescalado; com corretagem, cada aporte da grade é um cenário pré-calculado.
 * No H (nº224), o seletor lista os métodos (uma aba por método) e o controle
 * "Venda" escolhe a variante da tese realizada (V_base, a principal, ou V_otim);
 * o caixa espelhado da variante entra nos gráficos e o painel do H a compara
 * com as réguas e com o E, o F e o G rodados na mesma janela. No I (nº230,
 * nº232), o seletor lista as variantes de seleção (com e sem confiança), o
 * mesmo controle "Venda" escolhe a tese realizada, o painel do I compara com a
 * CX, o CDI, o Ibovespa, o núcleo do H e o H_ord e mostra as hipóteses, e a
 * carteira ilustrativa traz os métodos aplicáveis, a mediana, D e L.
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
    venda: B3.lerPreferencia("venda", "base"),  // H (nº224): tese realizada no V_base (principal) ou no V_otim
    variante: {},
    checkpoint: null,
  };
  var SUFIXO_OTIM = "_OTIM";
  var ROTULO_VENDA = { base: "V_base", otimista: "V_otimista" };
  function temVenda(dado) { return dado.variantes.some(function (v) { return !!v.venda && !v.referencia; }); }
  function existe(dado, chave) { return dado.variantes.some(function (v) { return v.chave === chave; }); }
  function rotuloMetodo(v) { return v.rotulo.replace(" · venda no V_base", ""); }
  // o I (nº230): variantes de seleção (com e sem confiança) sobre o valor combinado
  function ehI(dado) { return dado.variantes.some(function (v) { return !!v.selecao && !v.referencia; }); }
  var FAMILIAS_H_NO_I = ["referencia_h", "referencia_h_ord"];
  var ROTULO_METODO_CURTO = { LR: "LR", GORDON: "Gordon", DCF: "DCF" };

  function infoEstudo(letra) {
    return (B3.indice.estudos || []).filter(function (e) { return e.letra === letra; })[0];
  }
  function aportesDoEstudo(info) { return (info && info.aportes && info.aportes.length) ? info.aportes : B3.APORTES_PADRAO; }
  function cenarioAtual() { return B3.cenario(estado.freq, estado.div, estado.custo, estado.aporte); }
  function chaveDados() { return estado.estudo + "_" + cenarioAtual(); }

  function corVariante(dado, chave) {
    if (chave === "A") return B3.corEstudo("A");
    if (chave === "A_ref") return B3.css("--cor-ref-a");
    if (chave === "ROT_ref" || chave.indexOf("CX_") === 0) return B3.css("--cor-ref-rot");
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
  // o P (nº272) não tem N: o N do config só vale para o K de referência e o aleatório A rodados dentro dele
  function textoN(dado, n) {
    return B3.semN(dado) ? "o P não tem N (o K de referência e o aleatório A: N = " + n + ")" : "N = " + n;
  }
  function rotuloVariante(v, curto) {
    if (B3.semN(dadoAtual) && (v.chave === "A_ref" || v.chave === "K_REF")) {  // as réguas com N e venda, no P
      var n = dadoAtual.n_padrao;
      if (v.chave === "A_ref") return curto ? "Aleatório A (N = " + n + ")" : "Aleatório A (mesma janela, N = " + n + ", sorteio, saída (c) ao último preço)";
      return curto ? "K de referência (N = " + n + ")" : v.rotulo + " · N = " + n + ", vende pela tese";
    }
    if (v.chave === "A_ref") return curto ? "Aleatório A" : "Aleatório A (mesma janela)";
    if (v.chave === "ROT_ref") return curto ? "Rotação sorteada" : v.rotulo;
    if (curto && v.chave.indexOf("CX_") === 0) return "Caixa espelhado";
    return v.rotulo;
  }
  function ehReguaF(v) { return v.familia === "referencia_F"; }
  // a P_BASE é variante descritiva do P, sem teste (METODO do P, 8.4)
  function ehDescritiva(v) { return !!v && v.chave === "P_BASE"; }
  // a variante tem dado em algum N deste cenário
  function temDado(v) { return !!(v && v.por_n && Object.keys(v.por_n).length); }
  // o aporte por rodada do cenário: o aporte efetivo ÷ 4 ou 12, sem o arredondamento do payload (nº298, A5-03)
  function aportePorRodada(dado) { return aporteEfetivo(dado) / ((dado.cenario || {}).frequencia === "M" ? 12 : 4); }
  // a definição da régua CX do estudo (nº298, A5-04: cada estudo tem a sua)
  function tituloCx(dado) {
    var e = "Excesso de CAGR sobre o caixa espelhado: ";
    if (B3.semN(dado)) return e + "a mesma agenda do P — as mesmas compras novas, os mesmos reforços e a mesma fração investida, com as novas sorteadas entre as empresas do grupo elegível (sem olhar margem); nunca vende (nº272)";
    if (dado.estudo === "J") return e + "a mesma agenda de cada simulação — o mesmo caixa e o mesmo giro —, com as compras sorteadas no grupo avaliável da estratégia (nº244)";
    if (dado.estudo === "K") return e + "as mesmas vendas, posições e fração investida do K, com as compras sorteadas no grupo elegível do K (nº249)";
    if (ehI(dado)) return e + "as mesmas vendas, posições e fração investida da variante, com as compras sorteadas no grupo elegível da mesma variante (nº230)";
    return e + "as mesmas vendas, posições e fração investida da variante, com as compras sorteadas entre as avaliáveis pelo método (nº224)";
  }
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
    var simuladas = dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; });  // as réguas (A, rotação, F, CX) ficam fora
    if (simuladas.length > 1) opcoes.push({ valor: TODAS, rotulo: "Todas as variantes (medianas)" });
    var h = temVenda(dado);
    dado.variantes.forEach(function (v) {
      if (v.referencia) return;
      if (h && v.venda === "otimista") return;  // H: um método por aba; a venda no V_otim vem do controle "Venda"
      var grupo = v.pendente ? "Pendentes" : (h && v.familia === "sensibilidade_beta" ? "Sensibilidade (cenário principal)" : null);
      // a variante sem dado neste cenário (as de sensibilidade do beta do H: só o principal, N padrão) fica visível e
      // desabilitada, com o motivo (nº298, A5-08)
      var semDado = !v.pendente && !temDado(v);
      opcoes.push({ valor: v.chave, rotulo: (h ? rotuloMetodo(v) : v.rotulo) + (v.pendente ? " (pendente)" : "") +
                    (ehDescritiva(v) ? " (descritiva, sem teste)" : "") + (semDado ? " (só no cenário principal, N padrão)" : ""),
                    grupo: grupo, desabilitado: semDado });
    });
    C.seletor(document.getElementById("sel-variante"), opcoes, varianteSelecionada(dado), function (v) {
      estado.variante[estado.estudo] = v; estado.checkpoint = null; desenhar();
    });
    document.getElementById("campo-venda").hidden = !h;
    if (h) {
      var sel = varianteSelecionada(dado);
      C.segmentado(document.getElementById("seg-venda"), ["base", "otimista"].map(function (venda) {
        return { valor: venda, rotulo: ROTULO_VENDA[venda] + (venda === "base" ? " ★" : ""),
                 desabilitado: venda === "otimista" && sel !== TODAS && !existe(dado, sel + SUFIXO_OTIM),
                 titulo: venda === "base" ? "Variante principal: vende quando P ≥ V_base (nº224; no I, o V_base combinado)" :
                   (ehI(dado) ? "Variante 2: vende quando P ≥ V_otimista combinado (nº230)" :
                     "Variante 2: vende quando P ≥ V_otimista; Bazin e Graham têm valor único (as duas coincidem)") };
      }), estado.venda, function (venda) { estado.venda = venda; B3.gravarPreferencia("venda", venda); estado.checkpoint = null; desenhar(); });
    }

    var ns = nsDisponiveis(dado);
    var slider = document.getElementById("ctl-n");
    // nº190: o cenário com corretagem pode ter sido exportado só no N padrão
    var soPadrao = ns.length === 1 && (info.ns || []).length > 1;
    var rotuloN = function (v) {
      if (B3.semN(dado)) return String(v) + " — só o K de referência e o aleatório A (o P não tem N)";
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
      estado.escala, function (e) {
        estado.escala = e; B3.gravarPreferencia("escala", e); desenharControles(dado); desenharGraficos(dado); desenharCenarios(dado);
      });
  }

  // a opção do seletor (no H, o método com a venda no V_base)
  function varianteSelecionada(dado) {
    var escolhida = estado.variante[estado.estudo];
    if (escolhida && escolhida.slice(-SUFIXO_OTIM.length) === SUFIXO_OTIM) escolhida = escolhida.slice(0, -SUFIXO_OTIM.length);
    var ok = escolhida === TODAS || existe(dado, escolhida);
    if (escolhida && ok) return escolhida;
    var primeira = dado.variantes.filter(function (v) { return !v.pendente && !v.referencia; })[0];
    return primeira ? primeira.chave : dado.variantes[0].chave;
  }
  // a variante desenhada: no H, a do método na venda escolhida (Bazin e Graham só têm a do V_base)
  function varianteAtual(dado) {
    var c = varianteSelecionada(dado);
    if (c !== TODAS && estado.venda === "otimista" && existe(dado, c + SUFIXO_OTIM)) return c + SUFIXO_OTIM;
    return c;
  }

  function simulacoes(dado, v) {
    var pn = porN(v, nValido(dado));
    if (pn && pn.n_sims) return String(pn.n_sims);
    if (!v || !v.n_sims || !pn) return "—";  // sem dado no N escolhido (nº298, A5-08)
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
      ["rodadas", String(dado.rodada.filter(function (x) { return x; }).length) + " de R$ " + fmt.num2(aportePorRodada(dado))],
      B3.semN(dado) ? ["N", "sem N (" + dado.n_padrao + " só no K de referência e no aleatório A)"] : ["N padrão", String(dado.n_padrao)],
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
      return dado.variantes.filter(function (v) {
        if (v.pendente || ehReguaF(v) || v.familia === "referencia_quant" || v.chave.indexOf("CX_") === 0 || v.chave.indexOf("QN_") === 0) return false;
        if (ehI(dado) && FAMILIAS_H_NO_I.indexOf(v.familia) >= 0) return false;  // I: o núcleo do H e o H_ord estão no painel do I
        if (!v.venda || v.venda === estado.venda) return true;
        // H com a venda no V_otim: Bazin e Graham têm valor único, a variante do V_base vale pelas duas
        return estado.venda === "otimista" && !existe(dado, v.chave + SUFIXO_OTIM) && v.familia !== "sensibilidade_beta";
      }).map(function (v) { return v.chave; });
    }
    var out = [atual];
    var f = dado.variantes.filter(function (v) { return v.chave === "F_" + atual; })[0];
    if (f) out.push(f.chave);  // no G (nº220): o F na mesma métrica, a régua da regra de venda
    if (existe(dado, "CX_" + atual)) out.push("CX_" + atual);  // no H (nº224): o aleatório com a mesma regra de caixa
    if (existe(dado, "QN_" + atual)) out.push("QN_" + atual);  // no P (nº272): a qualidade sem preço com a mesma agenda
    if (existe(dado, "K_REF") && atual !== "K_REF") out.push("K_REF");  // no P: o K rodado dentro dele (descritivo)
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
      (todas ? "Medianas de todas as variantes; " : "Mediana e faixa p10–p90 das simulações (variantes determinísticas não têm faixa); ") +
      textoN(dado, n) + ". Arraste para dar zoom; clique na legenda para esconder uma série.";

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
          return d ? { nome: rotuloVariante(v), dados: B3.razao(d.quota.p50, refN.quota.p50), cor: corVariante(dado, c) } : null;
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
      "Aporte de " + fmt.reais(aporteEfetivo(dado)) + "/ano ("+ dado.cenario.rotulo.split(" · ")[0] + ": " + fmt.reais(aportePorRodada(dado)) +
      " por rodada), o mesmo fluxo no CDI e no Ibovespa. Mediana das simulações em R$ — não é o valor implícito pela quota mediana.";

    // blocos
    var cats = dado.blocos_fim.map(function (p) { return p.slice(0, 4) + "/" + p.slice(5, 7); });
    // em "Todas", até 11 variantes e sempre o aleatório A, a comparação de primeira classe (nº298, A5-11)
    var refBlocos = referenciaA(dado);
    var chavesBlocos = !todas ? chaves.slice(0, 2) : chaves.filter(function (c) { return !refBlocos || c !== refBlocos.chave; }).slice(0, 11)
      .concat(refBlocos && chaves.indexOf(refBlocos.chave) >= 0 ? [refBlocos.chave] : []);
    var seriesBlocos = chavesBlocos.map(function (c) {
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
    document.getElementById("resumo-cenario").textContent = "· " + dado.cenario.rotulo + " · " + textoN(dado, n);
    var linhas = [], temAleat = false, temCx = false, temQn = false;
    dado.variantes.forEach(function (v) {
      var d = porN(v, n);
      if (!d) return;
      var r = d.resumo || {};
      var rob = (v.robustez || {}).vs_a || {};
      if (fmt.ok(rob.p_aleat)) temAleat = true;
      var ehA = v.chave === "A" || v.chave === "A_ref";
      if (r.exc_cx !== undefined && r.exc_cx !== null) temCx = true;
      if (r.exc_qn !== undefined && r.exc_qn !== null) temQn = true;
      linhas.push({
        serie: rotuloVariante(v), _marca: corVariante(dado, v.chave), _classe: v.referencia || v.chave === "A" ? "destaque" : "",
        cagr: r.cagr, exc_a: ehA ? null : r.exc_a, exc_rot: v.chave === "ROT_ref" ? null : r.exc_rot, exc_cx: r.exc_cx, exc_qn: r.exc_qn, exc_cdi: r.exc_cdi, vol: r.vol, dd: r.dd,
        sharpe: r.sharpe, sortino: r.sortino, calmar: r.calmar, valor: fmt.ok(r.valor_final) ? r.valor_final * fator : null,
        p: n === dado.n_padrao && !ehDescritiva(v) ? rob.p_rw : null,  // a P_BASE é descritiva: sem p (nº272, 8.4)
        p_aleat: n === dado.n_padrao && !ehDescritiva(v) ? rob.p_aleat : null,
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
    if (temCx) {
      colunas.push({ chave: "exc_cx", rotulo: "− caixa espelhado", titulo: tituloCx(dado), formato: fmt.pctSinal, classe: C.sinal });
    }
    if (temQn) {
      colunas.push({ chave: "exc_qn", rotulo: "− qualidade sem preço", titulo: "Excesso de CAGR sobre a qualidade sem preço com a mesma agenda do P: as mesmas compras novas, reforços e fração investida, com as novas sorteadas entre as aprovadas no QMJ (nº272)", formato: fmt.pctSinal, classe: C.sinal });
    }
    C.tabela(document.getElementById("tabela-resumo"), colunas.concat([
      { chave: "exc_cdi", rotulo: "− CDI", titulo: "Excesso de CAGR sobre o CDI", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "vol", rotulo: "Vol.", formato: fmt.pct },
      { chave: "dd", rotulo: "Drawdown", formato: fmt.pct },
      { chave: "sharpe", rotulo: "Sharpe", formato: fmt.num2 },
      { chave: "sortino", rotulo: "Sortino", formato: fmt.num2 },
      { chave: "calmar", rotulo: "Calmar", formato: fmt.num2 },
      { chave: "valor", rotulo: "Valor final", titulo: "Mediana em R$ com o aporte escolhido (aporte total corrigido pelo IPCA: " + fmt.reais((aporteReal.aporte_total_real || 0) * fator) + ")", formato: fmt.reais },
      { chave: "p", rotulo: "p ajust. vs A", titulo: "Excesso sobre o aleatório A: bootstrap estacionário studentizado com H0 imposta, p ajustado por Romano-Wolf na família do teste — as variantes do cenário em A–G, as famílias do METODO.md em H–P; com uma estratégia só na família, é o p bruto (só no N padrão; o ajuste global do estudo está em robustez_vs_aleatorio.csv), nº192", formato: fmt.num3 },
    ]).concat(temAleat ? [
      { chave: "p_aleat", rotulo: "p aleat. vs A", titulo: "Aleatorização: (1 + simulações do aleatório A com CAGR ≥ o da variante) ÷ (1 + simulações), só nas variantes determinísticas, nº192", formato: fmt.num3 },
    ] : []), linhas, { chave: "cagr", dir: "desc" });
  }

  // ---- os 6 cenários do custo escolhido (frequência × dividendo) ----------
  // o resultado de uma carga só é desenhado se nenhuma outra foi pedida depois (nº298, A5-12: trocar o aporte ou o
  // cenário durante a carga deixava as séries do pedido anterior)
  var geracaoCenarios = 0, geracaoAporte = 0;
  function desenharCenarios(dado) {
    var geracao = ++geracaoCenarios;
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
      if (geracao !== geracaoCenarios || estudo !== estado.estudo) return;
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
    var geracao = ++geracaoAporte;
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
      " · " + B3.ROTULO_DIV[estado.div].toLowerCase() + " · " + textoN(dado, dado.n_padrao);
    Promise.all(existentes.map(function (c) { return B3.carregar(estudo + "_" + c); })).then(function (todos) {
      if (geracao !== geracaoAporte || estudo !== estado.estudo) return;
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
    // a linha da régua: o CAGR e o operacional são os da rotação sorteada, nas colunas do G (nº298, A5-07)
    linhas.push({ serie: rotuloVariante(vRot) + " (nas colunas do G)", _classe: "benchmark", cagr_g: rot.cagr, cagr_rot: rot.cagr, giro_g: oRot.giro_anual,
                  imp_g: fmt.ok(oRot.imposto) ? oRot.imposto * fator : null, cor_g: oRot.corretagem, prazo_g: oRot.prazo_medio_meses,
                  pos_g: oRot.posicoes_medias });
    var fmtMeses = fmt.inteiro;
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

  // ---- H: valor justo × réguas × estudos quant (nº224) ----------------------
  function desenharH(dado) {
    var painel = document.getElementById("painel-h");
    painel.hidden = !temVenda(dado) || ehI(dado);
    if (painel.hidden) return;
    document.getElementById("h-cenario").textContent = "· " + dado.cenario.rotulo + (dado.cenario.principal ? " ★ principal" : "") +
      " · venda no " + ROTULO_VENDA[estado.venda] + " · N = " + dado.n_padrao;
    var fator = fatorAporte(dado);
    var atual = varianteAtual(dado);
    var metodos = dado.variantes.filter(function (v) {
      if (v.referencia || !v.venda) return false;
      if (v.familia === "sensibilidade_beta") return estado.venda === "base";
      return v.venda === estado.venda || (estado.venda === "otimista" && !existe(dado, v.chave + SUFIXO_OTIM));
    });
    var linhas = metodos.map(function (v) {
      var r = resumoDe(dado, v.chave), o = v.operacional || {}, rob = v.robustez || {};
      var cx = resumoDe(dado, "CX_" + v.chave);
      return {
        serie: rotuloMetodo(v).replace(" · venda no V_otim", ""), _classe: v.chave === atual ? "destaque" : "",
        grupo: v.familia.indexOf("nucleo") === 0 ? "núcleo" : (v.familia === "sensibilidade_beta" ? "sensibilidade" : "reportado"),
        cagr: r.cagr, cagr_cx: cx.cagr, exc_cx: r.exc_cx, p_cx: (rob.vs_cx || {}).p_rw, p_aleat_cx: (rob.vs_cx || {}).p_aleat,
        exc_cdi: r.exc_cdi, p_cdi: (rob.vs_cdi || {}).p_rw, dd: r.dd, caixa: o.fracao_caixa, pos: o.posicoes_medias,
        margem: o.margem_media_compra, giro: o.giro_anual, imp: fmt.ok(o.imposto) ? o.imposto * fator : null,
        cor: fmt.ok(o.corretagem) ? o.corretagem : null, realizada: o.vendas_realizada, quebrada: o.vendas_quebrada,
        prazo: o.prazo_medio_meses,
      };
    });
    var fmtInt = function (v) { return fmt.ok(v) ? String(Math.round(v)) : "—"; };
    C.tabela(document.getElementById("tabela-h"), [
      { chave: "serie", rotulo: "Método" },
      { chave: "grupo", rotulo: "Papel", texto: true },
      { chave: "cagr", rotulo: "CAGR", formato: fmt.pct },
      { chave: "cagr_cx", rotulo: "CAGR caixa espelhado", formato: fmt.pct },
      { chave: "exc_cx", rotulo: "− caixa espelhado", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "p_cx", rotulo: "p vs caixa", titulo: "Romano-Wolf entre os métodos da família, excesso sobre o caixa espelhado (nº192)", formato: fmt.num3 },
      { chave: "p_aleat_cx", rotulo: "p aleat. vs caixa", titulo: "(1 + simulações do caixa espelhado com CAGR ≥ o do método) ÷ (1 + simulações)", formato: fmt.num3 },
      { chave: "exc_cdi", rotulo: "− CDI", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "p_cdi", rotulo: "p vs CDI", formato: fmt.num3 },
      { chave: "dd", rotulo: "Drawdown", formato: fmt.pct },
      { chave: "caixa", rotulo: "Em caixa", titulo: "Fração média do patrimônio no CDI, da 1ª rodada ao fim", formato: fmt.pct0 },
      { chave: "pos", rotulo: "Posições médias", formato: fmt.num2 },
      { chave: "margem", rotulo: "Margem na compra", titulo: "1 − P/V_cons, média das compras novas", formato: fmt.pct0 },
      { chave: "giro", rotulo: "Giro", formato: fmt.pct0 },
      { chave: "imp", rotulo: "Imposto", formato: fmt.reais },
      { chave: "cor", rotulo: "Corretagem", formato: fmt.reais },
      { chave: "realizada", rotulo: "Vendas: tese realizada", formato: fmtInt },
      { chave: "quebrada", rotulo: "Vendas: tese quebrada", formato: fmtInt },
      { chave: "prazo", rotulo: "Permanência (meses)", formato: fmt.inteiro },
    ], linhas, { chave: "cagr", dir: "desc" });

    // o E, o F e o G na janela do H: média do CAGR e mediana do drawdown das 8 métricas; a mediana do núcleo
    var mediana = function (xs) {
      xs = xs.filter(fmt.ok).sort(function (a, b) { return a - b; });
      if (!xs.length) return null;
      var k = Math.floor(xs.length / 2);
      return xs.length % 2 ? xs[k] : (xs[k - 1] + xs[k]) / 2;
    };
    var media = function (xs) { xs = xs.filter(fmt.ok); return xs.length ? xs.reduce(function (a, b) { return a + b; }, 0) / xs.length : null; };
    var nucleo = metodos.filter(function (v) { return v.familia.indexOf("nucleo") === 0; });
    var quant = [{ serie: "Núcleo do H (mediana dos 3 métodos)", _classe: "destaque",
                   cagr: mediana(nucleo.map(function (v) { return resumoDe(dado, v.chave).cagr; })),
                   dd: mediana(nucleo.map(function (v) { return resumoDe(dado, v.chave).dd; })), n: nucleo.length }];
    [["E", "QE_"], ["F", "QF_"], ["G", "QG_"]].forEach(function (par) {
      var vs = dado.variantes.filter(function (v) { return v.chave.indexOf(par[1]) === 0; });
      if (!vs.length) return;
      quant.push({ serie: par[0] + " na janela do H (média das métricas)", cagr: media(vs.map(function (v) { return resumoDe(dado, v.chave).cagr; })),
                   dd: mediana(vs.map(function (v) { return resumoDe(dado, v.chave).dd; })), n: vs.length });
    });
    ["cdi", "ibovespa"].forEach(function (b) {
      var r = dado.benchmarks[b].resumo || {};
      quant.push({ serie: b === "cdi" ? "CDI" : "Ibovespa", _classe: "benchmark", cagr: r.cagr, dd: r.dd, n: null });
    });
    var ra = resumoDe(dado, "A_ref");
    quant.push({ serie: "Aleatório A", _classe: "benchmark", cagr: ra.cagr, dd: ra.dd, n: null });
    C.tabela(document.getElementById("tabela-h-quant"), [
      { chave: "serie", rotulo: "Comparação" },
      { chave: "cagr", rotulo: "CAGR", titulo: "No núcleo, a mediana dos CAGR; nos estudos quant, a média das métricas", formato: fmt.pct },
      { chave: "dd", rotulo: "Drawdown", titulo: "Mediana dos drawdowns máximos", formato: fmt.pct },
      { chave: "n", rotulo: "Séries", formato: fmtInt },
    ], quant, null);
  }

  // ---- I: valor justo combinado × réguas × núcleo do H × H_ord (nº230, nº232) ----
  function medianaDe(xs) {
    xs = xs.filter(fmt.ok).sort(function (a, b) { return a - b; });
    if (!xs.length) return null;
    var k = Math.floor(xs.length / 2);
    return xs.length % 2 ? xs[k] : (xs[k - 1] + xs[k]) / 2;
  }
  function desenharI(dado, de) {
    var painel = document.getElementById("painel-i");
    painel.hidden = !ehI(dado);
    if (painel.hidden) return;
    document.getElementById("i-cenario").textContent = "· " + dado.cenario.rotulo + (dado.cenario.principal ? " ★ principal" : "") +
      " · venda no " + ROTULO_VENDA[estado.venda] + " · N = " + dado.n_padrao;
    var fator = fatorAporte(dado);
    var atual = varianteAtual(dado);
    var daVenda = function (v) { return (v.venda || "base") === estado.venda; };
    var selecoes = dado.variantes.filter(function (v) { return v.selecao && !v.referencia && daVenda(v); });
    var fmtInt = function (v) { return fmt.ok(v) ? String(Math.round(v)) : "—"; };
    var fmtMeses = fmt.inteiro;
    C.tabela(document.getElementById("tabela-i"), [
      { chave: "serie", rotulo: "Seleção" },
      { chave: "cagr", rotulo: "CAGR", formato: fmt.pct },
      { chave: "cagr_cx", rotulo: "CAGR caixa espelhado", formato: fmt.pct },
      { chave: "exc_cx", rotulo: "− caixa espelhado", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "p_cx", rotulo: "p vs caixa", titulo: "Romano-Wolf na família da venda (com e sem confiança), excesso sobre o caixa espelhado da variante (nº192)", formato: fmt.num3 },
      { chave: "p_aleat_cx", rotulo: "p aleat. vs caixa", titulo: "(1 + simulações do caixa espelhado com CAGR ≥ o da variante) ÷ (1 + simulações)", formato: fmt.num3 },
      { chave: "exc_cdi", rotulo: "− CDI", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "p_cdi", rotulo: "p vs CDI", formato: fmt.num3 },
      { chave: "dd", rotulo: "Drawdown", formato: fmt.pct },
      { chave: "caixa", rotulo: "Em caixa", titulo: "Fração média do patrimônio no CDI, da 1ª rodada ao fim", formato: fmt.pct0 },
      { chave: "pos", rotulo: "Posições médias", formato: fmt.num2 },
      { chave: "margem", rotulo: "Margem na compra", titulo: "1 − P/V_cons,I, média das compras novas", formato: fmt.pct0 },
      { chave: "k", rotulo: "Métodos na compra", titulo: "Número médio de métodos aplicáveis nas compras novas (2 ou 3)", formato: fmt.num2 },
      { chave: "d", rotulo: "D na compra", titulo: "Divergência média nas compras novas: máximo ÷ mínimo dos V_base dos métodos", formato: fmt.num2 },
      { chave: "l", rotulo: "L na compra", titulo: "Largura média nas compras novas: (V_otim,I − V_cons,I) ÷ V_base,I", formato: fmt.num2 },
      { chave: "giro", rotulo: "Giro", formato: fmt.pct0 },
      { chave: "imp", rotulo: "Imposto", formato: fmt.reais },
      { chave: "cor", rotulo: "Corretagem", formato: fmt.reais },
      { chave: "realizada", rotulo: "Vendas: tese realizada", formato: fmtInt },
      { chave: "quebrada", rotulo: "Vendas: tese quebrada", formato: fmtInt },
      { chave: "prazo", rotulo: "Permanência (meses)", formato: fmtMeses },
    ], selecoes.map(function (v) {
      var r = resumoDe(dado, v.chave), o = v.operacional || {}, rob = v.robustez || {};
      return {
        serie: rotuloMetodo(v).replace(" · venda no V_otim", "") + (v.selecao === "com_confianca" ? " ★" : ""),
        _classe: v.chave === atual ? "destaque" : "",
        cagr: r.cagr, cagr_cx: resumoDe(dado, "CX_" + v.chave).cagr, exc_cx: r.exc_cx, p_cx: (rob.vs_cx || {}).p_rw,
        p_aleat_cx: (rob.vs_cx || {}).p_aleat, exc_cdi: r.exc_cdi, p_cdi: (rob.vs_cdi || {}).p_rw, dd: r.dd,
        caixa: o.fracao_caixa, pos: o.posicoes_medias, margem: o.margem_media_compra, k: o.metodos_media_compra,
        d: o.divergencia_media_compra, l: o.largura_media_compra, giro: o.giro_anual,
        imp: fmt.ok(o.imposto) ? o.imposto * fator : null, cor: fmt.ok(o.corretagem) ? o.corretagem : null,
        realizada: o.vendas_realizada, quebrada: o.vendas_quebrada, prazo: o.prazo_medio_meses,
      };
    }), null);

    // a comparação com o núcleo do H e o H_ord (método a método e a mediana), CDI, Ibovespa e o aleatório A
    var linhas = selecoes.map(function (v) {
      var r = resumoDe(dado, v.chave);
      return { serie: "I · " + rotuloMetodo(v).replace(" · venda no V_otim", ""), _classe: v.chave === atual ? "destaque" : "",
               cagr: r.cagr, dd: r.dd, vol: r.vol };
    });
    [["referencia_h", "H"], ["referencia_h_ord", "H_ord"]].forEach(function (par) {
      var vs = dado.variantes.filter(function (v) { return v.familia === par[0] && daVenda(v); });
      vs.forEach(function (v) {
        var r = resumoDe(dado, v.chave);
        linhas.push({ serie: par[1] + " · " + (ROTULO_METODO_CURTO[v.metodo] || v.metodo), cagr: r.cagr, dd: r.dd, vol: r.vol });
      });
      if (vs.length) {
        linhas.push({ serie: par[1] + " (mediana dos " + vs.length + " métodos)", _classe: "benchmark",
                      cagr: medianaDe(vs.map(function (v) { return resumoDe(dado, v.chave).cagr; })),
                      dd: medianaDe(vs.map(function (v) { return resumoDe(dado, v.chave).dd; })),
                      vol: medianaDe(vs.map(function (v) { return resumoDe(dado, v.chave).vol; })) });
      }
    });
    ["cdi", "ibovespa"].forEach(function (b) {
      var r = dado.benchmarks[b].resumo || {};
      linhas.push({ serie: b === "cdi" ? "CDI" : "Ibovespa", _classe: "benchmark", cagr: r.cagr, dd: r.dd, vol: r.vol });
    });
    var ra = resumoDe(dado, "A_ref");
    linhas.push({ serie: "Aleatório A", _classe: "benchmark", cagr: ra.cagr, dd: ra.dd, vol: ra.vol });
    C.tabela(document.getElementById("tabela-i-h"), [
      { chave: "serie", rotulo: "Comparação" },
      { chave: "cagr", rotulo: "CAGR", formato: fmt.pct },
      { chave: "dd", rotulo: "Drawdown", formato: fmt.pct },
      { chave: "vol", rotulo: "Vol.", formato: fmt.pct },
    ], linhas, null);

    // as hipóteses (no cenário principal, N padrão; a sub-janela 2008–2025 é só descritiva)
    var hip = (de && de.hipoteses) || [];
    document.getElementById("i-hipoteses-vazio").hidden = hip.length > 0;
    var fmtNum = fmt.pct;  // CAGR, drawdown, desvio-padrão, volatilidade, excesso e fração: todos em %
    C.tabela(document.getElementById("tabela-i-hip"), [
      { chave: "hipotese", rotulo: "Hipótese" },
      { chave: "componente", rotulo: "Parte", texto: true },
      { chave: "janela", rotulo: "Janela", texto: true },
      { chave: "valor_i", rotulo: "I", formato: fmtNum },
      { chave: "referencia", rotulo: "Referência", formato: fmtNum },
      { chave: "diferenca", rotulo: "Diferença", formato: fmtNum, classe: C.sinal },
      { chave: "p", rotulo: "p", titulo: "Hi3: Romano-Wolf no cenário (família combinado_base); Hi4: bootstrap pareado", formato: fmt.num3 },
      { chave: "p_global", rotulo: "p global", titulo: "Romano-Wolf global do aporte (reportado ao lado; não é o critério)", formato: fmt.num3 },
      { chave: "veredito", rotulo: "Veredito", texto: true },
      { chave: "observacao", rotulo: "Observação", texto: true, titulo: "Os números de cada método e os intervalos" },
      { chave: "criterio", rotulo: "Critério registrado", texto: true },
    ], hip.map(function (h) {
      var l = {};
      Object.keys(h).forEach(function (k) { l[k] = h[k]; });
      l._classe = /descritiva/.test(h.janela) ? "sutil" : (/geral|×/.test(h.componente) || h.hipotese === "Hi4" ? "destaque" : "");
      return l;
    }), null);
  }

  // ---- o P (nº272): carteira no tempo, réguas, hipóteses e leituras descritivas ----
  function desenharP(dado, de) {
    var painel = document.getElementById("painel-p");
    var vs = dado.variantes.filter(function (v) { return v.proprietario && !v.referencia; });
    painel.hidden = !vs.length;
    if (!vs.length) return;
    var atual = varianteAtual(dado);
    var v = vs.filter(function (x) { return x.chave === atual; })[0] || vs[0];
    var p = v.proprietario || {};
    document.getElementById("p-cenario").textContent = "· " + v.rotulo + " · " + dado.cenario.rotulo + (dado.cenario.principal ? " ★ principal" : "");
    G.linhasTempo("g-p-empresas", {
      periodos: dado.periodos, log: false, formatoY: fmt.num2,  // o N efetivo com 2 casas, arredondado (nº298, A5-13)
      series: [
        { nome: "Posições", dados: p.posicoes || [], cor: B3.corPaleta(0) },
        { nome: "N efetivo (1 ÷ Σ w²)", dados: p.n_efetivo || [], cor: B3.corPaleta(1) },
        { nome: "Posições que não são candidatas (sem aporte)", dados: p.nao_candidatas || [], cor: B3.corPaleta(2), tracejado: true },
      ],
    });
    G.linhasTempo("g-p-peso", {
      periodos: dado.periodos, log: false, formatoY: fmt.pct,
      series: [
        { nome: "Maior posição", dados: p.maior_peso || [], cor: B3.corPaleta(0) },
        { nome: "5 maiores", dados: p.top5 || [], cor: B3.corPaleta(1) },
        { nome: "Caixa (CDI)", dados: p.caixa || [], cor: B3.css("--cor-cdi"), tracejado: true },
      ],
    });
    // réguas: o P, a CX_ e a QN_ dele, o K de referência, o A_ref, CDI e Ibovespa (N padrão)
    var n = dado.n_padrao;
    var linhas = [v.chave, "CX_" + v.chave, "QN_" + v.chave, "K_REF", "A_ref"].map(function (c) {
      var x = dado.variantes.filter(function (y) { return y.chave === c; })[0];
      var r = x ? ((porN(x, n) || {}).resumo || {}) : null;
      return r ? { serie: rotuloVariante(x), cagr: r.cagr, dd: r.dd, vol: r.vol, exc_cdi: r.exc_cdi, _classe: c === v.chave ? "" : "benchmark",
                   caixa: (x.operacional || {}).fracao_caixa } : null;
    }).filter(Boolean);
    ["cdi", "ibovespa"].forEach(function (b) {
      var r = dado.benchmarks[b].resumo || {};
      linhas.push({ serie: b === "cdi" ? "CDI" : "Ibovespa", _classe: "benchmark", cagr: r.cagr, dd: r.dd, vol: r.vol, exc_cdi: r.exc_cdi });
    });
    C.tabela(document.getElementById("tabela-p"), [
      { chave: "serie", rotulo: "Série" },
      { chave: "cagr", rotulo: "CAGR", formato: fmt.pct },
      { chave: "exc_cdi", rotulo: "− CDI", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "dd", rotulo: "Drawdown", formato: fmt.pct },
      { chave: "vol", rotulo: "Vol.", formato: fmt.pct },
      { chave: "caixa", rotulo: "Em caixa", titulo: "Fração média do patrimônio no CDI", formato: fmt.pct },
    ], linhas, null);
    // hipóteses (cenário principal; não dependem dos controles)
    var hip = (de && de.hipoteses_p) || [];
    document.getElementById("p-hipoteses-vazio").hidden = hip.length > 0;
    C.tabela(document.getElementById("tabela-p-hip"), [
      { chave: "hipotese", rotulo: "Hipótese" },
      { chave: "componente", rotulo: "Parte", texto: true },
      { chave: "excesso P", rotulo: "Excesso", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "p", rotulo: "p", titulo: "Romano-Wolf da família proprietario no cenário (uma estratégia: o p bruto)", formato: fmt.num3 },
      { chave: "veredito", rotulo: "Veredito", texto: true },
      { chave: "observação", rotulo: "Observação", texto: true },
      { chave: "criterio", rotulo: "Critério registrado", texto: true },
    ], hip.map(function (h) { var l = {}; Object.keys(h).forEach(function (k) { l[k] = h[k]; }); l._classe = h.hipotese === "nota" ? "sutil" : ""; return l; }), null);
    // P − K em todos os cenários (descritivo)
    var comp = (de && de.comparacao_k) || [];
    C.tabela(document.getElementById("tabela-p-k"), [
      { chave: "cenario", rotulo: "Cenário", texto: true },
      { chave: "CAGR P", rotulo: "CAGR P", formato: fmt.pct },
      { chave: "CAGR P_BASE", rotulo: "CAGR P_BASE", formato: fmt.pct },
      { chave: "CAGR K_REF", rotulo: "CAGR K", formato: fmt.pct },
      { chave: "P − K (CAGR)", rotulo: "P − K", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "P_BASE − K (CAGR)", rotulo: "P_BASE − K", formato: fmt.pctSinal, classe: C.sinal },
      { chave: "fração em caixa P", rotulo: "Caixa P", formato: fmt.pct },
      { chave: "fração em caixa K_REF", rotulo: "Caixa K", formato: fmt.pct },
    ], comp.map(function (c) { var l = {}; Object.keys(c).forEach(function (k) { l[k] = c[k]; }); l._classe = c.cenario === dado.cenario.nome ? "destaque" : ""; return l; }), null);
    // leituras descritivas pré-registradas (sem teste)
    var corr = p.correlacao || {}, perm = p.permanencia || {}, conc = p.concentracao || {};
    var fmtInt = function (x) { return fmt.ok(x) ? String(Math.round(x)) : "—"; };
    var porTipo = {};
    (p.saidas || []).forEach(function (s) { porTipo[s.tipo] = (porTipo[s.tipo] || 0) + 1; });
    C.tabela(document.getElementById("tabela-p-leituras"), [
      { chave: "leitura", rotulo: "Leitura (descritiva)", texto: true },
      { chave: "valor", rotulo: "Valor", texto: true },
    ], [
      { leitura: "Retorno anualizado × ROE médio (posições ≥ 12 meses): Pearson / Spearman", valor: fmt.num2(corr.Pearson) + " / " + fmt.num2(corr.Spearman) + " (" + fmtInt(corr["posições (≥ 12 meses)"]) + " posições)" },
      { leitura: "Permanência: meses médios / medianos; fração aberta no fim", valor: fmt.num2(perm["meses médios"]) + " / " + fmt.num2(perm["meses medianos"]) + "; " + fmt.pct(perm["fração aberta no fim"]) },
      { leitura: "Fração do ganho das 5 maiores empresas", valor: fmt.pct(conc["fração das 5 maiores"]) + " (" + fmtInt(conc["empresas com contribuição"]) + " empresas)" },
      { leitura: "Saídas forçadas por tipo (a renomeado, b outra classe, c deslistagem ao último preço)", valor: Object.keys(porTipo).sort().map(function (t) { return t + ": " + porTipo[t]; }).join(" · ") || "nenhuma" },
    ], null);
    // as saídas forçadas (fim de série, nº180 e nº272), uma a uma: o tipo e o motivo, nunca "vendida pela regra"
    C.tabela(document.getElementById("tabela-p-saidas"), [
      { chave: "ticker", rotulo: "Ticker" },
      { chave: "mes", rotulo: "Mês da saída", texto: true },
      { chave: "tipo", rotulo: "Tipo", texto: true },
      { chave: "motivo", rotulo: "Motivo (o que a base diz)", texto: true },
      { chave: "fracao", rotulo: "Fração do patrimônio", titulo: "Valor da posição ÷ patrimônio no mês anterior à saída (a mercado)", formato: fmt.pct },
      { chave: "ganho", rotulo: "Ganho contra o custo", formato: fmt.pctSinal, classe: C.sinal },
    ], (p.saidas || []).map(function (s) {
      var sf = B3.SAIDA_FORCADA[s.tipo] || { rotulo: s.tipo, motivo: "" };
      return { ticker: s.ticker, mes: fmt.mes(s.mes), tipo: sf.rotulo, motivo: sf.motivo, fracao: s.fracao, ganho: s.ganho };
    }), null);
    C.tabela(document.getElementById("tabela-p-safras"), [
      { chave: "safra", rotulo: "Safra (1ª compra)" },
      { chave: "n", rotulo: "Posições", formato: fmtInt },
      { chave: "ret", rotulo: "Retorno anualizado mediano", formato: fmt.pct },
      { chave: "roe", rotulo: "ROE médio mediano", formato: fmt.pct },
    ], (p.safras || []).map(function (s) { return { safra: String(s[0]), n: s[1], ret: s[2], roe: s[3] }; }), null);
  }

  // o valor combinado de cada empresa no checkpoint (I): [índice, bits dos métodos, V_cons,I, V_base,I, V_otim,I, D, L, P, marcas]
  function combinadoNoCheckpoint(de, periodo) {
    var vc = de && de.valor_combinado;
    if (!vc || !vc.por_mes || !vc.por_mes[periodo]) return null;
    var porTicker = {};
    vc.por_mes[periodo].forEach(function (l) { porTicker[l[0]] = l; });
    return { metodos: vc.metodos, porTicker: porTicker };
  }
  function textoCombinado(comb, k) {
    var l = comb && comb.porTicker[k];
    if (!l) return null;
    var nomes = comb.metodos.filter(function (m, j) { return l[1] & (1 << j); }).map(function (m) { return ROTULO_METODO_CURTO[m] || m; });
    var marcas = l[8];  // 16 = no universo do mês; 1, 2, 4 e 8 (grupos e candidatas) só valem no universo
    var grupo = !(marcas & 16) ? "fora do universo (ou classe não usada)" :
      (marcas & 2) ? "com e sem confiança" : ((marcas & 1) ? "só sem confiança" : (nomes.length >= 2 ? "fora (ordem)" : "fora (k < 2)"));
    return {
      metodos: nomes.join(" + "), k: nomes.length, vc: l[2], vb: l[3], vo: l[4], d: l[5], l: l[6], grupo: grupo,
      candidata: (marcas & 8) ? "nas duas" : ((marcas & 4) ? "só sem confiança" : "não"),
    };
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
      v.rotulo + " · " + (v.proprietario ? "sem N" : "N = " + dado.n_padrao) + " · " + ck.n_ativos + " posições · " + fmt.reais(ck.total * fator) +
      (ck.caixa > 0 ? " (caixa " + fmt.reais(ck.caixa * fator) + ")" : "");
    var comb = combinadoNoCheckpoint(de, ck.periodo);
    var linhas = ck.itens.map(function (it) {
      var tk = de.tickers[it[0]] || { t: "?", nome: "", setor: "" };
      var linha = { ticker: tk.t, nome: tk.nome, setor: tk.setor, valor: it[1] * fator, peso: ck.total > 0 ? it[1] / ck.total : null };
      var c = textoCombinado(comb, it[0]);
      if (c) { linha.metodos = c.metodos; linha.vc = c.vc; linha.vb = c.vb; linha.vo = c.vo; linha.d = c.d; linha.l = c.l; }
      return linha;
    });
    if (ck.outros > 0) linhas.push({ ticker: "outras " + (ck.n_ativos - ck.itens.length), nome: "(todas aparecem na grade ao lado)", setor: "", valor: ck.outros * fator, peso: ck.outros / ck.total, _fim: true });
    var colunasComp = [
      { chave: "ticker", rotulo: "Ticker" },
      { chave: "nome", rotulo: "Empresa", texto: true },
      { chave: "setor", rotulo: "Setor", texto: true },
      { chave: "valor", rotulo: "Valor", formato: fmt.reais },
      { chave: "peso", rotulo: "% carteira", formato: fmt.pct },
    ];
    if (comb) {  // I (nº230): os métodos aplicáveis, a mediana por cenário, D e L no checkpoint
      colunasComp = colunasComp.concat([
        { chave: "metodos", rotulo: "Métodos", texto: true, titulo: "Métodos do núcleo aplicáveis no mês" },
        { chave: "vc", rotulo: "V_cons,I", titulo: "Mediana dos V conservadores dos métodos aplicáveis", formato: fmt.num2 },
        { chave: "vb", rotulo: "V_base,I", formato: fmt.num2 },
        { chave: "vo", rotulo: "V_otim,I", formato: fmt.num2 },
        { chave: "d", rotulo: "D", titulo: "Máximo ÷ mínimo dos V_base dos métodos (limite 3 com confiança)", formato: fmt.num2 },
        { chave: "l", rotulo: "L", titulo: "(V_otim,I − V_cons,I) ÷ V_base,I (limite 1 com confiança)", formato: fmt.num2 },
      ]);
    }
    C.tabela(document.getElementById("tabela-composicao"), colunasComp, linhas, { chave: "valor", dir: "desc" });

    // grade do universo no mês do checkpoint e, do checkpoint anterior até ele: compra (posição nova), mantido e vendido
    var est = estadosNoMes(de, ck.periodo);
    var status = {}, saidaDe = {};
    if (ck.carteira) {
      (ck.carteira || []).forEach(function (k) { status[k] = "mantido"; });
      (ck.nao_candidatas || []).forEach(function (k) { status[k] = "parado"; });  // o P (nº272): fica, sem aporte
      (ck.novas || []).forEach(function (k) { status[k] = "comprado"; });
      // o que saiu desde o checkpoint anterior: no P (sem venda por regra), a saída forçada do fim de série com o tipo
      // da nº180; nos outros estudos o payload não separa a venda pela regra do fim de série
      var saidasP = v.proprietario ? (v.proprietario.saidas || []) : null;
      var ckAnterior = periodosCk[periodosCk.indexOf(ck.periodo) - 1] || null;
      (ck.vendidas || []).forEach(function (k) {
        var s = saidasP && de.tickers[k] ? B3.saidaForcadaDe(saidasP, de.tickers[k].t, ckAnterior, ck.periodo) : null;
        status[k] = s && B3.SAIDA_FORCADA[s.tipo] ? "saida" : "vendido";
        if (s) saidaDe[k] = s;
      });
    } else {  // dado exportado antes da grade de vendas: só as compras da rodada do mês
      var i = dado.periodos.indexOf(ck.periodo);
      ((v.selecionados || {})[String(i)] || []).forEach(function (k) { status[k] = "comprado"; });
    }
    var porSetor = {};
    de.tickers.forEach(function (tk, k) {
      if (!est[k] && !status[k]) return;  // o vendido ou mantido que saiu do universo também aparece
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
        var sf = saidaDe[k] && B3.SAIDA_FORCADA[saidaDe[k].tipo];
        var s = status[k] ? " " + status[k] + (sf ? " saida-" + saidaDe[k].tipo : "") : "";
        var dica = tk.t + " — " + tk.nome + (status[k] ? " · " + (sf ? sf.rotulo + " em " + fmt.mes(saidaDe[k].mes) :
          { comprado: "compra", mantido: "mantido", parado: "mantido, não é candidata (sem aporte)",
            vendido: v.proprietario ? "saiu da carteira" : "saiu da carteira (venda pela regra ou saída forçada no fim de série)" }[status[k]]) : "") +
          (!est[k] ? " · fora do universo no mês" : "") + (sf ? "\n" + sf.motivo : "");
        var c = textoCombinado(comb, k);
        if (c) {
          dica += "\nmétodos: " + c.metodos + " · V_cons,I " + fmt.num2(c.vc) + " · V_base,I " + fmt.num2(c.vb) + " · V_otim,I " +
            fmt.num2(c.vo) + "\nD " + (fmt.ok(c.d) ? fmt.num2(c.d) : "∞ ou —") + " · L " + (fmt.ok(c.l) ? fmt.num2(c.l) : "∞ ou —") +
            " · grupo: " + c.grupo + " · candidata: " + c.candidata;
        } else if (comb) {
          dica += "\nnenhum método do núcleo aplicável";
        }
        chips.appendChild(el("span", { classe: "ticker estado-" + est[k] + s, title: dica, texto: tk.t }));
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
    desenharH(dado);
    desenharI(dado, de);
    desenharP(dado, de);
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
