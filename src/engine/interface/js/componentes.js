/*
 * Componentes de controle (nº171): segmentado, seletor, tabela ordenável.
 * Sem estado próprio: recebem as opções e um callback; quem guarda o estado
 * é o controlador da vista.
 */
(function () {
  "use strict";
  var B3 = window.B3;
  var el = B3.el;

  B3.componentes = {
    /* opcoes: [{valor, rotulo, titulo, desabilitado, cor}] */
    segmentado: function (container, opcoes, ativo, aoMudar) {
      container.innerHTML = "";
      opcoes.forEach(function (o) {
        var b = el("button", { type: "button", title: o.titulo || o.rotulo, "data-valor": o.valor });
        if (o.cor) b.appendChild(el("span", { classe: "marca", style: "background:" + o.cor }));
        b.appendChild(document.createTextNode(o.rotulo));
        if (o.valor === ativo) b.classList.add("ativo");
        if (o.desabilitado) b.disabled = true;
        b.addEventListener("click", function () { if (o.valor !== ativo) aoMudar(o.valor); });
        container.appendChild(b);
      });
    },

    /* opcoes: [{valor, rotulo, desabilitado, grupo}] */
    seletor: function (select, opcoes, ativo, aoMudar) {
      select.innerHTML = "";
      var grupos = {};
      opcoes.forEach(function (o) {
        var opt = el("option", { value: o.valor, texto: o.rotulo });
        if (o.desabilitado) opt.disabled = true;
        if (o.valor === ativo) opt.selected = true;
        if (o.grupo) {
          if (!grupos[o.grupo]) { grupos[o.grupo] = el("optgroup", { label: o.grupo }); select.appendChild(grupos[o.grupo]); }
          grupos[o.grupo].appendChild(opt);
        } else select.appendChild(opt);
      });
      select.onchange = function () { aoMudar(select.value); };
    },

    /*
     * colunas: [{chave, rotulo, formato(v, linha), numerica, classe(v)}]
     * linhas: [{..., _classe, _marca(cor)}]
     */
    tabela: function (container, colunas, linhas, ordemInicial) {
      var ordem = ordemInicial || null;
      function desenhar() {
        var dados = linhas.slice();
        if (ordem) {
          var c = ordem.chave, s = ordem.dir === "asc" ? 1 : -1;
          dados.sort(function (a, b) {
            if (a._fim !== b._fim) return a._fim ? 1 : -1;  // linhas de rodapé (ex.: "outras") ficam no fim
            var va = a[c], vb = b[c];
            var na = va === null || va === undefined || (typeof va === "number" && !isFinite(va));
            var nb = vb === null || vb === undefined || (typeof vb === "number" && !isFinite(vb));
            if (na && nb) return 0;
            if (na) return 1;
            if (nb) return -1;
            return (va > vb ? 1 : va < vb ? -1 : 0) * s;
          });
        }
        var thead = el("thead", {}, [el("tr", {}, colunas.map(function (col) {
          var th = el("th", { texto: col.rotulo, title: col.titulo || col.rotulo });
          if (col.texto) th.classList.add("texto");
          if (ordem && ordem.chave === col.chave) th.setAttribute("data-ordem", ordem.dir);
          th.addEventListener("click", function () {
            ordem = { chave: col.chave, dir: ordem && ordem.chave === col.chave && ordem.dir === "desc" ? "asc" : "desc" };
            desenhar();
          });
          return th;
        }))]);
        var tbody = el("tbody", {}, dados.map(function (linha) {
          var tr = el("tr", { classe: linha._classe || "" });
          colunas.forEach(function (col, j) {
            var v = linha[col.chave];
            var td = el("td", {});
            if (j === 0 && linha._marca) td.appendChild(el("span", { classe: "marca-serie", style: "background:" + linha._marca }));
            td.appendChild(document.createTextNode(col.formato ? col.formato(v, linha) : (v === null || v === undefined ? "—" : String(v))));
            if (col.texto) td.classList.add("texto");
            if (col.classe) { var k = col.classe(v, linha); if (k) td.classList.add(k); }
            tr.appendChild(td);
          });
          return tr;
        }));
        container.innerHTML = "";
        container.appendChild(el("table", { classe: "tabela" }, [thead, tbody]));
      }
      desenhar();
    },

    sinal: function (v) { return !B3.fmt.ok(v) ? "" : v > 0 ? "positivo" : v < 0 ? "negativo" : ""; },
  };
})();
