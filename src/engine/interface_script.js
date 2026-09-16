(function () {
  "use strict";
  const PACOTE = JSON.parse(document.getElementById("dados-payload").textContent);
  const ABAS = PACOTE.abas; // [{chave, rotulo, n_universo_total, dados}, ...] -- 1 aba (A) ou N abas (B: 1 por setor)

  document.getElementById("rotulo-estudo").textContent = PACOTE.estudo;

  // ---------- estado global (DADOS/NS/PERIODOS/TICKERS/ESTADOS/BENCH mudam a cada troca de aba) ----------
  let abaIdx = 0;
  let DADOS, NS, PERIODOS, TICKERS, ESTADOS, BENCH, ROTULOS_PERIODO;
  let nosTicker = [];
  let barras = [];

  const estado = {
    n: 10,
    m: 1000,
    periodoIdx: 0,
    reproduzindo: false,
    timerReproducao: null,
  };

  // ---------- barra de abas (só aparece com mais de 1 backtest no pacote) ----------
  const elAbas = document.getElementById("abas-estudo");
  const botoesAba = [];
  if (ABAS.length > 1) {
    elAbas.hidden = false;
    ABAS.forEach((aba, i) => {
      const b = document.createElement("button");
      b.className = "aba-botao" + (aba.pendente ? " aba-pendente" : "");
      b.innerHTML = aba.pendente
        ? `${aba.rotulo} <span class="contagem">pendente</span>`
        : `${aba.rotulo} <span class="contagem">${aba.n_universo_total}</span>`;
      b.addEventListener("click", () => selecionarAba(i));
      elAbas.appendChild(b);
      botoesAba.push(b);
    });
  }
  function atualizarBarraAbas() {
    botoesAba.forEach((b, i) => b.classList.toggle("ativa", i === abaIdx));
  }

  // ---------- abas "pendentes" (métrica sem dado suficiente ainda -- decisão nº43) ----------
  // `aba.pendente` é opcional: {motivo}. Quando presente, `aba.dados` não
  // existe (nenhuma simulação foi rodada) -- em vez de tentar montar
  // gráficos/painel de tickers sobre dado ausente, esconde os blocos
  // normais e mostra só o texto do motivo. Nenhuma outra função do
  // template precisa saber disso: elas só são chamadas quando a aba não
  // é pendente.
  const elPainelPendente = document.getElementById("painel-pendente");
  const elBlocoControles = document.getElementById("bloco-controles");
  const elBlocoPeriodo = document.getElementById("bloco-periodo");
  const elBlocoPrincipal = document.getElementById("bloco-principal");
  const elBlocoComposicao = document.getElementById("bloco-composicao");

  function mostrarAba(i) {
    pararReproducao();
    abaIdx = i;
    const aba = ABAS[i];
    if (aba.pendente) {
      elPainelPendente.hidden = false;
      elBlocoControles.hidden = true;
      elBlocoPeriodo.hidden = true;
      elBlocoPrincipal.hidden = true;
      elBlocoComposicao.hidden = true;
      document.getElementById("pendente-titulo-aba").textContent = aba.rotulo;
      document.getElementById("pendente-motivo").textContent = aba.pendente.motivo;
      atualizarBarraAbas();
      return;
    }
    elPainelPendente.hidden = true;
    elBlocoControles.hidden = false;
    elBlocoPeriodo.hidden = false;
    elBlocoPrincipal.hidden = false;
    elBlocoComposicao.hidden = false;
    carregarDadosAba();
    reconstruirGradeTickers();
    reconstruirTiraPeriodos();
    ajustarControleN();
    estado.periodoIdx = PERIODOS.length - 1;
    atualizarBarraAbas();
    atualizarTudo();
  }
  function selecionarAba(i) {
    mostrarAba(i);
  }

  function carregarDadosAba() {
    DADOS = ABAS[abaIdx].dados;
    NS = DADOS.meta.ns_disponiveis;
    PERIODOS = DADOS.periodos;
    TICKERS = DADOS.tickers;
    ESTADOS = DADOS.estados; // [T][K] 0/1/2
    BENCH = DADOS.benchmarks;
    ROTULOS_PERIODO = DADOS.rotulos_periodo || [];
    // contagem e intervalo de períodos são derivados dos dados, nunca fixos
    // no template -- estudos diferentes cobrem intervalos diferentes (ex.:
    // A/B vão de 2010Q1 a 2025Q4, 64 trimestres; C começa em 2011Q4, 57
    // trimestres, por causa da cobertura de DIVIDEND_YIELD -- ver
    // DECISOES.md).
    document.getElementById("contagem-periodos").textContent = PERIODOS.length;
    document.getElementById("intervalo-periodos").textContent =
      PERIODOS[0] + "–" + PERIODOS[PERIODOS.length - 1];
  }

  // N deste subuniverso pode ser bem menor que o teto global de 40 -- ver
  // `interface_export.n_maximo_sensato` (DECISOES.md, decisão nº35). O
  // slider (min/max/value) acompanha a aba selecionada; se o N atual não
  // existe mais no novo intervalo, cai para o maior N disponível.
  function ajustarControleN() {
    const nMin = NS[0], nMax = NS[NS.length - 1];
    entradaN.min = nMin;
    entradaN.max = nMax;
    if (estado.n > nMax) estado.n = nMax;
    if (estado.n < nMin) estado.n = nMin;
    entradaN.value = estado.n;
  }

  // ---------- grade de tickers: reconstrói a cada troca de aba (setor tem tickers diferentes) ----------
  const elGrade = document.getElementById("grade-setores");
  function reconstruirGradeTickers() {
    elGrade.innerHTML = "";
    nosTicker = new Array(TICKERS.length);

    const porSetor = new Map();
    TICKERS.forEach((t, idx) => {
      if (!porSetor.has(t.setor)) porSetor.set(t.setor, []);
      porSetor.get(t.setor).push(idx);
    });
    const setoresOrdenados = Array.from(porSetor.keys()).sort((a, b) => {
      if (a === "Não Classificado") return 1;
      if (b === "Não Classificado") return -1;
      return a.localeCompare(b, "pt-BR");
    });
    setoresOrdenados.forEach((s) => porSetor.get(s).sort((a, b) => TICKERS[a].ticker.localeCompare(TICKERS[b].ticker, "pt-BR")));

    // com 1 aba só (estudo A: universo inteiro, agrupado por setor) o
    // agrupamento acima já faz o trabalho; com múltiplas abas (estudo B:
    // 1 setor por aba) o "grupo" vira sempre 1 só -- omite o cabeçalho de
    // setor redundante (o nome do setor já está na aba selecionada).
    const omitirCabecalhoSetor = ABAS.length > 1;

    setoresOrdenados.forEach((setor) => {
      const idxs = porSetor.get(setor);
      const grupo = document.createElement("div");
      grupo.className = "grupo-setor";
      if (!omitirCabecalhoSetor) {
        const titulo = document.createElement("div");
        titulo.className = "nome-setor";
        titulo.innerHTML = `${setor} <span class="contagem">${idxs.length}</span>`;
        grupo.appendChild(titulo);
      }
      const grade = document.createElement("div");
      grade.className = "grade-tickers";
      idxs.forEach((idx) => {
        const t = TICKERS[idx];
        const el = document.createElement("span");
        el.className = "ticker";
        el.textContent = t.ticker;
        el.addEventListener("mouseenter", (ev) => mostrarTooltip(ev, idx));
        el.addEventListener("mousemove", posicionarTooltip);
        el.addEventListener("mouseleave", esconderTooltip);
        grade.appendChild(el);
        nosTicker[idx] = el;
      });
      grupo.appendChild(grade);
      elGrade.appendChild(grupo);
    });
  }

  const NOMES_ESTADO = ["indisponível (sem negociação/liquidez mínima)", "negociado, mas sem dado fundamentalista utilizável", "elegível para sorteio"];
  const tooltip = document.getElementById("tooltip");
  function mostrarTooltip(ev, idx) {
    const t = TICKERS[idx];
    const est = ESTADOS[estado.periodoIdx][idx];
    const selecionados = new Set(DADOS.cenarios_n[estado.n].selecionados[estado.periodoIdx]);
    const linhaEstado = selecionados.has(idx) ? "selecionado na carteira" : NOMES_ESTADO[est];
    tooltip.innerHTML = `<strong>${t.ticker}</strong> · ${t.setor}<br>${linhaEstado}`;
    tooltip.classList.add("visivel");
    posicionarTooltip(ev);
  }
  function posicionarTooltip(ev) {
    tooltip.style.left = (ev.clientX + 14) + "px";
    tooltip.style.top = (ev.clientY + 14) + "px";
  }
  function esconderTooltip() { tooltip.classList.remove("visivel"); }

  // ---------- tira de períodos: reconstrói a cada troca de aba ----------
  const elTira = document.getElementById("tira-periodos");
  const elEixo = document.getElementById("tira-eixo");
  function reconstruirTiraPeriodos() {
    elTira.innerHTML = "";
    elEixo.innerHTML = "";
    barras = [];
    PERIODOS.forEach((p, i) => {
      const b = document.createElement("button");
      b.className = "barra-periodo";
      b.setAttribute("aria-label", p);
      b.addEventListener("click", () => { pararReproducao(); estado.periodoIdx = i; atualizarTudo(); });
      elTira.appendChild(b);
      barras.push(b);
    });
    // 5 marcas no eixo, sempre incluindo a primeira e a última -- não
    // assume mais que PERIODOS tenha exatamente 64 pontos (robusto a
    // qualquer período/aba).
    const ultimoIdx = PERIODOS.length - 1;
    const marcas = new Set([0, ultimoIdx]);
    for (let k = 1; k < 4; k++) marcas.add(Math.round((ultimoIdx * k) / 4));
    Array.from(marcas).sort((a, b) => a - b).forEach((i) => {
      const s = document.createElement("span");
      s.textContent = PERIODOS[i];
      elEixo.appendChild(s);
    });
  }

  function corRetornoBarra(n, i) {
    const q = DADOS.cenarios_n[n].quota_mediana;
    if (i === 0 || q[i] == null || q[i - 1] == null) return "var(--surface-3)";
    return q[i] >= q[i - 1] ? "var(--cor-selecionado)" : "var(--cor-ibov)";
  }

  function atualizarTiraPeriodos() {
    const q = DADOS.cenarios_n[estado.n].quota_mediana;
    let maxAbs = 0.0001;
    const deltas = q.map((v, i) => (i === 0 || v == null || q[i - 1] == null) ? 0 : (v / q[i - 1] - 1));
    deltas.forEach((d) => { if (Math.abs(d) > maxAbs) maxAbs = Math.abs(d); });
    barras.forEach((b, i) => {
      const alturaPct = 18 + Math.round((Math.abs(deltas[i]) / maxAbs) * 82);
      b.style.height = alturaPct + "%";
      b.style.background = i === 0 ? "var(--surface-3)" : (deltas[i] >= 0 ? "var(--cor-selecionado)" : "var(--cor-ibov)");
      b.classList.toggle("selecionada", i === estado.periodoIdx);
    });
  }

  // ---------- grade de tickers: atualizar estado visual ----------
  function atualizarGrade() {
    const est = ESTADOS[estado.periodoIdx];
    const selecionados = new Set(DADOS.cenarios_n[estado.n].selecionados[estado.periodoIdx]);
    for (let idx = 0; idx < TICKERS.length; idx++) {
      const el = nosTicker[idx];
      const e = est[idx];
      el.className = "ticker estado-" + e + (selecionados.has(idx) ? " selecionado" : "");
    }
  }

  // ---------- gráficos SVG ----------
  const NS_VB = { w: 640, h: 260, padL: 38, padR: 60, padT: 10, padB: 22 };

  function escalaX(i, n) {
    const largura = NS_VB.w - NS_VB.padL - NS_VB.padR;
    return NS_VB.padL + (n <= 1 ? 0 : (i / (n - 1)) * largura);
  }
  function construirEscalaY(valores) {
    let min = Infinity, max = -Infinity;
    valores.forEach((v) => { if (v != null) { if (v < min) min = v; if (v > max) max = v; } });
    if (!isFinite(min) || !isFinite(max)) { min = 0; max = 1; }
    if (min === max) { min -= 1; max += 1; }
    const folga = (max - min) * 0.08;
    min -= folga; max += folga;
    const altura = NS_VB.h - NS_VB.padT - NS_VB.padB;
    return (v) => NS_VB.padT + altura - ((v - min) / (max - min)) * altura;
  }
  function caminho(valores, n, escalaY) {
    let d = "";
    for (let i = 0; i < n; i++) {
      if (valores[i] == null) continue;
      const x = escalaX(i, PERIODOS.length), y = escalaY(valores[i]);
      d += (d ? "L" : "M") + x.toFixed(2) + "," + y.toFixed(2);
    }
    return d;
  }
  function faixa(p10, p90, n, escalaY) {
    let cima = "";
    for (let i = 0; i < n; i++) {
      if (p10[i] == null || p90[i] == null) continue;
      const x = escalaX(i, PERIODOS.length);
      cima += (cima ? "L" : "M") + x.toFixed(2) + "," + escalaY(p90[i]).toFixed(2);
    }
    return cima + " " + baixoInvertido(p10, n, escalaY);
  }
  function baixoInvertido(p10, n, escalaY) {
    let s = "";
    for (let i = n - 1; i >= 0; i--) {
      if (p10[i] == null) continue;
      const x = escalaX(i, PERIODOS.length);
      s += "L" + x.toFixed(2) + "," + escalaY(p10[i]).toFixed(2);
    }
    return s + "Z";
  }

  function rotularExtremidades(entradas, minGap) {
    // entradas: [{y, cor, texto}], já convertidas p/ coordenada de tela (svg)
    const ordenado = entradas.slice().sort((a, b) => a.y - b.y);
    for (let i = 1; i < ordenado.length; i++) {
      if (ordenado[i].y - ordenado[i - 1].y < minGap) ordenado[i].y = ordenado[i - 1].y + minGap;
    }
    return ordenado;
  }

  function desenharGrafico(svgId, series, formatador) {
    const svg = document.getElementById(svgId);
    svg.innerHTML = "";
    const n = estado.periodoIdx + 1;
    const todosValores = [].concat(
      series.mediana.slice(0, n), series.p10.slice(0, n), series.p90.slice(0, n),
      ...series.benchmarks.map((b) => b.valores.slice(0, n))
    );
    const escalaY = construirEscalaY(todosValores);

    const ns = "http://www.w3.org/2000/svg";
    const g = document.createElementNS(ns, "g");

    // eixo Y (4 marcas de grade)
    for (let k = 0; k <= 3; k++) {
      const frac = k / 3;
      const yPix = NS_VB.padT + frac * (NS_VB.h - NS_VB.padT - NS_VB.padB);
      const linha = document.createElementNS(ns, "line");
      linha.setAttribute("x1", NS_VB.padL); linha.setAttribute("x2", NS_VB.w - NS_VB.padR);
      linha.setAttribute("y1", yPix); linha.setAttribute("y2", yPix);
      linha.setAttribute("stroke", "var(--border)"); linha.setAttribute("stroke-width", "1");
      g.appendChild(linha);
    }

    // faixa p10-p90
    const pathFaixa = document.createElementNS(ns, "path");
    pathFaixa.setAttribute("d", faixa(series.p10, series.p90, n, escalaY));
    pathFaixa.setAttribute("class", "faixa-mc");
    pathFaixa.setAttribute("fill", "var(--accent)");
    g.appendChild(pathFaixa);

    // benchmarks
    series.benchmarks.forEach((b) => {
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", caminho(b.valores, n, escalaY));
      p.setAttribute("class", "linha-benchmark");
      p.setAttribute("stroke", b.cor);
      p.setAttribute("stroke-dasharray", b.tracejado);
      g.appendChild(p);
    });

    // mediana do estudo
    const pMed = document.createElementNS(ns, "path");
    pMed.setAttribute("d", caminho(series.mediana, n, escalaY));
    pMed.setAttribute("class", "linha-serie");
    pMed.setAttribute("stroke", "var(--accent)");
    g.appendChild(pMed);

    svg.appendChild(g);

    // rótulos de extremidade
    const xFim = escalaX(n - 1, PERIODOS.length);
    let entradas = [];
    if (series.mediana[n - 1] != null) entradas.push({ y: escalaY(series.mediana[n - 1]), cor: "var(--accent)", texto: formatador(series.mediana[n - 1]) });
    series.benchmarks.forEach((b) => { if (b.valores[n - 1] != null) entradas.push({ y: escalaY(b.valores[n - 1]), cor: b.cor, texto: formatador(b.valores[n - 1]) }); });
    entradas = rotularExtremidades(entradas, 13);
    entradas.forEach((e) => {
      const txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", xFim + 8); txt.setAttribute("y", e.y + 3.5);
      txt.setAttribute("class", "rotulo-linha"); txt.setAttribute("fill", e.cor);
      txt.textContent = e.texto;
      svg.appendChild(txt);
    });
  }

  // ---------- gráfico de N: rentabilidade acumulada por tamanho de carteira, no período fixo selecionado ----------
  // Não é progressivo (ao contrário de grafico-quota/grafico-valor): o eixo X aqui é N (1..40), não tempo -- ver
  // DECISOES.md, decisão nº32. Cada ponto reaproveita o cenário de N já pré-computado (nenhuma conta nova de motor).
  function escalaXN(nVal) {
    const largura = NS_VB.w - NS_VB.padL - NS_VB.padR;
    const nMin = NS[0], nMax = NS[NS.length - 1];
    return NS_VB.padL + (nMax === nMin ? 0 : ((nVal - nMin) / (nMax - nMin)) * largura);
  }

  function desenharGraficoN() {
    const svg = document.getElementById("grafico-n");
    svg.innerHTML = "";
    const periodoIdx = estado.periodoIdx;

    const medianas = NS.map((n) => DADOS.cenarios_n[n].quota_mediana[periodoIdx]);
    const p10s = NS.map((n) => DADOS.cenarios_n[n].quota_p10[periodoIdx]);
    const p90s = NS.map((n) => DADOS.cenarios_n[n].quota_p90[periodoIdx]);
    const escalaY = construirEscalaY([].concat(medianas, p10s, p90s));

    const ns = "http://www.w3.org/2000/svg";
    const g = document.createElementNS(ns, "g");

    // eixo Y (4 marcas de grade, mesmo padrão dos outros dois gráficos)
    for (let k = 0; k <= 3; k++) {
      const frac = k / 3;
      const yPix = NS_VB.padT + frac * (NS_VB.h - NS_VB.padT - NS_VB.padB);
      const linha = document.createElementNS(ns, "line");
      linha.setAttribute("x1", NS_VB.padL); linha.setAttribute("x2", NS_VB.w - NS_VB.padR);
      linha.setAttribute("y1", yPix); linha.setAttribute("y2", yPix);
      linha.setAttribute("stroke", "var(--border)"); linha.setAttribute("stroke-width", "1");
      g.appendChild(linha);
    }

    // faixa p10-p90 ao longo de N
    let cima = "";
    NS.forEach((nVal, i) => {
      if (p90s[i] == null) return;
      const x = escalaXN(nVal);
      cima += (cima ? "L" : "M") + x.toFixed(2) + "," + escalaY(p90s[i]).toFixed(2);
    });
    let baixo = "";
    for (let i = NS.length - 1; i >= 0; i--) {
      if (p10s[i] == null) continue;
      const x = escalaXN(NS[i]);
      baixo += "L" + x.toFixed(2) + "," + escalaY(p10s[i]).toFixed(2);
    }
    const pathFaixa = document.createElementNS(ns, "path");
    pathFaixa.setAttribute("d", cima + " " + baixo + "Z");
    pathFaixa.setAttribute("class", "faixa-mc");
    pathFaixa.setAttribute("fill", "var(--cor-n-sweep)");
    g.appendChild(pathFaixa);

    // linha mediana
    let dMed = "";
    NS.forEach((nVal, i) => {
      if (medianas[i] == null) return;
      const x = escalaXN(nVal), y = escalaY(medianas[i]);
      dMed += (dMed ? "L" : "M") + x.toFixed(2) + "," + y.toFixed(2);
    });
    const pMed = document.createElementNS(ns, "path");
    pMed.setAttribute("d", dMed);
    pMed.setAttribute("class", "linha-serie");
    pMed.setAttribute("stroke", "var(--cor-n-sweep)");
    g.appendChild(pMed);

    // eixo X: rótulos de N (evita poluir com 40 rótulos -- passo 5, sempre com as pontas)
    const passo = NS.length > 20 ? 5 : 2;
    NS.forEach((nVal) => {
      if (nVal !== NS[0] && nVal !== NS[NS.length - 1] && nVal % passo !== 0) return;
      const x = escalaXN(nVal);
      const txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", x); txt.setAttribute("y", NS_VB.h - 5);
      txt.setAttribute("class", "eixo-texto"); txt.setAttribute("text-anchor", "middle");
      txt.textContent = nVal;
      g.appendChild(txt);
    });

    svg.appendChild(g);

    // destaque do N selecionado no controle -- conecta este gráfico (fixo) aos outros dois (progressivos)
    const idxSelecionado = NS.indexOf(estado.n);
    if (idxSelecionado >= 0 && medianas[idxSelecionado] != null) {
      const x = escalaXN(estado.n), y = escalaY(medianas[idxSelecionado]);
      const linhaV = document.createElementNS(ns, "line");
      linhaV.setAttribute("x1", x); linhaV.setAttribute("x2", x);
      linhaV.setAttribute("y1", NS_VB.padT); linhaV.setAttribute("y2", NS_VB.h - NS_VB.padB);
      linhaV.setAttribute("stroke", "var(--cor-selecionado)"); linhaV.setAttribute("stroke-width", "1.5");
      linhaV.setAttribute("stroke-dasharray", "3,3");
      svg.appendChild(linhaV);

      const ponto = document.createElementNS(ns, "circle");
      ponto.setAttribute("cx", x); ponto.setAttribute("cy", y); ponto.setAttribute("r", 4);
      ponto.setAttribute("fill", "var(--cor-selecionado)");
      svg.appendChild(ponto);

      const txt = document.createElementNS(ns, "text");
      const ancoraDireita = x > NS_VB.w - NS_VB.padR - 70;
      txt.setAttribute("x", ancoraDireita ? x - 8 : x + 8);
      txt.setAttribute("y", Math.max(NS_VB.padT + 9, y - 8));
      txt.setAttribute("text-anchor", ancoraDireita ? "end" : "start");
      txt.setAttribute("class", "rotulo-linha"); txt.setAttribute("fill", "var(--cor-selecionado)");
      txt.textContent = "N atual = " + estado.n;
      svg.appendChild(txt);
    }

    document.getElementById("rotulo-periodo-n").textContent = PERIODOS[periodoIdx];
    document.getElementById("rotulo-n-max").textContent = NS[NS.length - 1];
  }

  function corBenchmarks() {
    const lista = [{ chave: "cdi", cor: "var(--cor-cdi)", tracejado: "5,4", nome: "CDI" }];
    if (BENCH.ibovespa) lista.push({ chave: "ibovespa", cor: "var(--cor-ibov)", tracejado: "1.5,3", nome: "Ibovespa" });
    return lista;
  }

  function atualizarGraficos() {
    const cen = DADOS.cenarios_n[estado.n];
    const listaBench = corBenchmarks();

    desenharGrafico("grafico-quota", {
      mediana: cen.quota_mediana, p10: cen.quota_p10, p90: cen.quota_p90,
      benchmarks: listaBench.map((b) => ({ valores: BENCH[b.chave].quota, cor: b.cor, tracejado: b.tracejado })),
    }, (v) => (v - 1 >= 0 ? "+" : "") + ((v - 1) * 100).toFixed(0) + "%");

    const escalaM = estado.m;
    desenharGrafico("grafico-valor", {
      mediana: cen.valor_por_unidade_m_mediana.map((v) => v * escalaM),
      p10: cen.valor_por_unidade_m_p10.map((v) => v * escalaM),
      p90: cen.valor_por_unidade_m_p90.map((v) => v * escalaM),
      benchmarks: listaBench.map((b) => ({ valores: BENCH[b.chave].valor_por_unidade_m.map((v) => v * escalaM), cor: b.cor, tracejado: b.tracejado })),
    }, formatarReais);

    document.getElementById("leitura-ibov-1").textContent = BENCH.ibovespa ? " e Ibovespa" : " (Ibovespa indisponível neste pacote de dados)";

    desenharGraficoN();
  }

  function formatarReais(v) {
    if (v >= 1e6) return "R$ " + (v / 1e6).toFixed(1) + "mi";
    if (v >= 1e3) return "R$ " + (v / 1e3).toFixed(0) + "mil";
    return "R$ " + v.toFixed(0);
  }

  // ---------- estatísticas laterais ----------
  function atualizarStats() {
    const cen = DADOS.cenarios_n[estado.n];
    const n = estado.periodoIdx;
    document.getElementById("stat-selecionados").textContent = cen.selecionados[n].length + " / " + estado.n;
    const rentab = cen.quota_mediana[n];
    document.getElementById("stat-rentab").textContent = rentab == null ? "—" : ((rentab - 1 >= 0 ? "+" : "") + ((rentab - 1) * 100).toFixed(1) + "%");
  }

  // ---------- composição da carteira por trimestre (decisão nº52) ----------
  // Ao contrário dos 3 gráficos acima, a composição completa (ticker + R$ +
  // % da carteira) só foi pré-computada para um pequeno conjunto de
  // "checkpoints" de N (`DADOS.meta.ns_composicao`, tipicamente ~6 valores,
  // não os até 40 do slider principal) -- ver
  // `interface_export._ns_checkpoint_composicao` para o porquê (custo cresce
  // sem limite com o nº de posições acumuladas num estudo que nunca vende,
  // não é limitado por N). O slider principal continua controlando N
  // livremente para os outros 2 gráficos; esta seção usa o checkpoint mais
  // próximo do N escolhido e avisa explicitamente qual N está mostrando.
  const elComposicaoLegenda = document.getElementById("composicao-legenda");
  const elComposicaoValorTotal = document.getElementById("composicao-valor-total");
  const elComposicaoNPosicoes = document.getElementById("composicao-n-posicoes");
  const elBarraComposicao = document.getElementById("barra-composicao");
  const elTabelaComposicaoCorpo = document.getElementById("tabela-composicao-corpo");
  const elLegendaSaidaTexto = document.getElementById("legenda-saida-texto");

  function nComposicaoMaisProximo() {
    const disponiveis = DADOS.meta.ns_composicao || [];
    if (disponiveis.length === 0) return null;
    let melhor = disponiveis[0];
    disponiveis.forEach((n) => {
      if (Math.abs(n - estado.n) < Math.abs(melhor - estado.n)) melhor = n;
    });
    return melhor;
  }

  function linhasComposicao(nSnap, periodoIdx) {
    // Desde a decisão nº53: "saiu" não é mais reconstruído aqui comparando
    // o período atual com o anterior (o que produzia o valor obsoleto,
    // avaliado na cotação do trimestre em que a posição ainda estava na
    // carteira -- bug relatado pelo usuário). O Python já exporta,
    // separadamente, `cen.saidas[periodoIdx]` com o valor de saída correto
    // (unidades detidas × cotação DESTE trimestre) -- aqui só juntamos as
    // três listas para a tabela/barra.
    const cen = DADOS.cenarios_n[nSnap];
    if (!cen || !cen.composicao) return null;
    const atual = cen.composicao[periodoIdx] || [];
    const anterior = periodoIdx > 0 ? (cen.composicao[periodoIdx - 1] || []) : [];
    const saidas = (cen.saidas && cen.saidas[periodoIdx]) || [];
    const mapaAtual = new Map(atual.map(([pos, valor, pct]) => [pos, { valor, pct }]));
    const mapaAnterior = new Map(anterior.map(([pos]) => [pos, true]));
    const linhas = [];
    mapaAtual.forEach((v, pos) => {
      const status = mapaAnterior.has(pos) ? "mantida" : "entrou";
      linhas.push({ pos, valor: v.valor, pct: v.pct, status });
    });
    saidas.forEach(([pos, valor, pct]) => {
      linhas.push({ pos, valor, pct, status: "saiu" });
    });
    linhas.sort((a, b) => b.valor - a.valor);
    return linhas;
  }

  const ROTULO_STATUS = {
    entrou: { texto: "entrou", cor: "var(--cor-selecionado)" },
    mantida: { texto: "mantida", cor: "var(--accent)" },
    saiu: { texto: null, cor: "var(--cor-saida)" }, // texto depende de mecanismo_carteira -- ver abaixo
  };

  function atualizarComposicao() {
    if (!elBlocoComposicao || elBlocoComposicao.hidden) return;

    const rotuloSaida = DADOS.meta.mecanismo_carteira === "rotativo" ? "vendida (rotação)" : "saiu (deslistagem)";
    ROTULO_STATUS.saiu.texto = rotuloSaida;
    elLegendaSaidaTexto.textContent = rotuloSaida;

    const nSnap = nComposicaoMaisProximo();
    elBarraComposicao.innerHTML = "";
    elTabelaComposicaoCorpo.innerHTML = "";

    if (nSnap == null) {
      elComposicaoLegenda.textContent = "Composição não disponível para este estudo.";
      elComposicaoValorTotal.textContent = "—";
      elComposicaoNPosicoes.textContent = "—";
      return;
    }

    const linhas = linhasComposicao(nSnap, estado.periodoIdx);
    const notaSnap = nSnap === estado.n ? "" : ` (checkpoint mais próximo do N = ${estado.n} escolhido acima; composição pré-computada só para N ∈ {${DADOS.meta.ns_composicao.join(", ")}})`;
    const notaMecanismo = DADOS.meta.deterministico
      ? "Esta é a composição exata da carteira -- seleção determinística, mesma carteira em qualquer simulação com este N."
      : "Esta é a composição de 1 simulação ilustrativa entre as 500 do Monte Carlo (mesma seed usada no restante da página) -- a mediana de 500 simulações não tem uma composição única, só uma distribuição de valores; use esta carteira como exemplo de como a estratégia se comporta, não como \"a\" carteira.";
    elComposicaoLegenda.textContent = `Composição para N = ${nSnap}${notaSnap}. ${notaMecanismo}`;

    if (!linhas || linhas.length === 0) {
      elComposicaoValorTotal.textContent = "—";
      elComposicaoNPosicoes.textContent = "0";
      return;
    }

    const mantidasOuEntraram = linhas.filter((l) => l.status !== "saiu");
    const valorTotal = mantidasOuEntraram.reduce((soma, l) => soma + l.valor, 0) * estado.m;
    elComposicaoValorTotal.textContent = formatarReais(valorTotal);
    elComposicaoNPosicoes.textContent = String(mantidasOuEntraram.length);

    // barra empilhada -- só posições atuais (entrou/mantida) compõem 100%;
    // "saiu" não entra na barra (não faz parte da carteira agora), só na tabela.
    mantidasOuEntraram.forEach((l) => {
      const t = TICKERS[l.pos];
      const seg = document.createElement("div");
      seg.className = "segmento-composicao";
      seg.style.width = Math.max(l.pct, 0.15) + "%";
      seg.style.background = ROTULO_STATUS[l.status].cor;
      seg.title = `${t.ticker} · ${formatarReais(l.valor * estado.m)} · ${l.pct.toFixed(1)}%`;
      elBarraComposicao.appendChild(seg);
    });

    // tabela completa -- inclui "saiu" (mostrando o valor/peso que tinha
    // antes de sair, para dar contexto de compra/venda entre trimestres).
    linhas.forEach((l) => {
      const t = TICKERS[l.pos];
      const tr = document.createElement("tr");
      tr.className = l.status === "saiu" ? "linha-saiu" : "";
      const badge = ROTULO_STATUS[l.status];
      tr.innerHTML = `
        <td class="num">${t.ticker}</td>
        <td>${t.setor}</td>
        <td class="num">${formatarReais(l.valor * estado.m)}</td>
        <td class="num">${l.pct.toFixed(2)}%</td>
        <td><span class="status-badge" style="color:${badge.cor}; border-color:${badge.cor};">${badge.texto}</span></td>
      `;
      elTabelaComposicaoCorpo.appendChild(tr);
    });
  }

  // ---------- laço principal ----------
  function atualizarTudo() {
    document.getElementById("rotulo-periodo-atual").textContent = PERIODOS[estado.periodoIdx] + " (" + (estado.periodoIdx + 1) + "/" + PERIODOS.length + ")";
    document.getElementById("rotulo-n").textContent = "N = " + estado.n;
    const elBadge = document.getElementById("badge-periodo-especial");
    const rotuloEspecial = ROTULOS_PERIODO[estado.periodoIdx];
    if (rotuloEspecial) {
      elBadge.textContent = rotuloEspecial[0];
      elBadge.className = "badge-periodo tom-" + rotuloEspecial[1];
      elBadge.hidden = false;
    } else {
      elBadge.hidden = true;
    }
    atualizarTiraPeriodos();
    atualizarGrade();
    atualizarGraficos();
    atualizarStats();
    atualizarComposicao();
  }

  // ---------- controles ----------
  const entradaN = document.getElementById("entrada-n");
  entradaN.addEventListener("input", () => {
    estado.n = parseInt(entradaN.value, 10);
    atualizarTudo();
  });

  const entradaM = document.getElementById("entrada-m");
  entradaM.addEventListener("input", () => {
    const v = parseFloat(entradaM.value);
    estado.m = isFinite(v) && v > 0 ? v : 0;
    atualizarGraficos();
    atualizarComposicao();
  });

  function pararReproducao() {
    estado.reproduzindo = false;
    document.getElementById("botao-reproduzir").textContent = "▶ reproduzir";
    document.getElementById("botao-reproduzir").classList.remove("ativo");
    if (estado.timerReproducao) { clearInterval(estado.timerReproducao); estado.timerReproducao = null; }
  }
  document.getElementById("botao-reproduzir").addEventListener("click", () => {
    if (estado.reproduzindo) { pararReproducao(); return; }
    estado.reproduzindo = true;
    document.getElementById("botao-reproduzir").textContent = "⏸ pausar";
    document.getElementById("botao-reproduzir").classList.add("ativo");
    estado.timerReproducao = setInterval(() => {
      estado.periodoIdx = (estado.periodoIdx + 1) % PERIODOS.length;
      atualizarTudo();
      if (estado.periodoIdx === PERIODOS.length - 1) pararReproducao();
    }, 380);
  });
  // `irParaPeriodo` é a única função que de fato move `estado.periodoIdx` --
  // tanto os botões (anterior/próximo/fim, abaixo) quanto o atalho de
  // teclado (decisão nº53) chamam ela, em vez de cada um duplicar o mesmo
  // clamp + `pararReproducao` + `atualizarTudo`.
  function irParaPeriodo(idx) {
    pararReproducao();
    estado.periodoIdx = Math.max(0, Math.min(PERIODOS.length - 1, idx));
    atualizarTudo();
  }
  document.getElementById("botao-anterior").addEventListener("click", () => irParaPeriodo(estado.periodoIdx - 1));
  document.getElementById("botao-proximo").addEventListener("click", () => irParaPeriodo(estado.periodoIdx + 1));
  document.getElementById("botao-fim").addEventListener("click", () => irParaPeriodo(PERIODOS.length - 1));

  // ---------- atalhos de teclado: ←/→ trimestre anterior/próximo, Home/End primeiro/último (decisão nº53) ----------
  // Ignorado quando o foco está num controle de formulário (`#entrada-n`,
  // o slider de N, já responde nativamente a ←/→/Home/End para mudar o
  // próprio valor; `#entrada-m` tem o Home/End nativo de cursor de texto) --
  // sem essa guarda, o atalho global brigaria com o comportamento nativo
  // desses dois controles em vez de só navegar trimestre.
  document.addEventListener("keydown", (ev) => {
    const alvo = ev.target;
    const emControleDeFormulario = alvo && (alvo.tagName === "INPUT" || alvo.tagName === "TEXTAREA" || alvo.tagName === "SELECT" || alvo.isContentEditable);
    if (emControleDeFormulario) return;
    if (elBlocoPeriodo.hidden) return; // aba pendente (decisão nº43): não há período pra navegar
    switch (ev.key) {
      case "ArrowLeft":
        ev.preventDefault();
        irParaPeriodo(estado.periodoIdx - 1);
        break;
      case "ArrowRight":
        ev.preventDefault();
        irParaPeriodo(estado.periodoIdx + 1);
        break;
      case "Home":
        ev.preventDefault();
        irParaPeriodo(0);
        break;
      case "End":
        ev.preventDefault();
        irParaPeriodo(PERIODOS.length - 1);
        break;
    }
  });

  // ---------- carga inicial (aba 0) ----------
  mostrarAba(0);
})();
