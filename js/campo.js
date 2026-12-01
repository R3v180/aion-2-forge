/* Encargos del Abismo: catálogo del cliente, mapa y receta de una pieza. */
(function () {
  var LANGS = ["es", "en", "fr", "de", "pt", "ru", "ko", "ja"];
  var TABS = ["em", "we", "bo", "cr"];
  var TOPE = 40;
  var fuentes = null;
  var zonas = {};
  var buscar = {};
  var catalogo = null;
  var sitiosItem = {};
  var fac = "e";
  var tab = "em";
  var marcados = {};

  function sinAcento(s) {
    return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  function contiene(blob, qn) {
    if (!blob || !qn) return false;
    var from = 0;
    while (from < blob.length) {
      var i = blob.indexOf(qn, from);
      if (i < 0) return false;
      var prev = i === 0 ? "" : blob.charAt(i - 1);
      if (!/[a-z0-9]/.test(prev)) return true;
      from = i + 1;
    }
    return false;
  }
  function re(s, vars) {
    return String(s || "").replace(/\{(\w+)\}/g, function (_, k) {
      return vars[k] == null ? "" : String(vars[k]);
    });
  }
  function textoNombre(nodo) {
    return LANGS.map(function (l) { return (nodo && nodo[l]) || ""; }).join("\n");
  }
  function nombreLocal(id, extra) {
    var n = (fuentes && fuentes.nombres[id]) || extra || {};
    return n[IDIOMA] || n.es || n.en || "";
  }
  function nombreId(id) {
    var row = catalogo && catalogo.nombres[String(id)];
    if (!row) return "";
    var i = LANGS.indexOf(IDIOMA);
    return row[i] || row[1] || row[0] || "";
  }
  function zonaNombre(slug) {
    var m = zonas[slug];
    if (!m) return slug;
    return tr(m.nombre) || slug;
  }
  function puntuacion(id, qn, extra) {
    var nodo = (fuentes && fuentes.nombres[id]) || extra || {};
    var mejor = -1;
    LANGS.forEach(function (l) {
      var n = sinAcento(nodo[l] || "");
      if (!n || !contiene(n, qn)) return;
      var score = qn.length / n.length;
      if (n === qn) score += 3;
      if (l === IDIOMA) score += 0.05;
      if (score > mejor) mejor = score;
    });
    return mejor;
  }
  function pct(s) {
    var n = parseFloat(String(s || "").replace(",", ".").replace("%", ""));
    return isNaN(n) ? 0 : n;
  }
  function sitios(n) {
    if (n === 1) {
      var uno = t("campo.sitio");
      if (uno && uno !== "campo.sitio") return uno;
    }
    return t("campo.sitios").replace("{n}", String(n));
  }
  function cuenta(n) {
    return n === 1 ? t("campo.uno") : re(t("campo.n"), { n: n });
  }
  function enlace(z, q) {
    return "mapa.html?z=" + encodeURIComponent(z) + "&q=" + encodeURIComponent(q);
  }
  function oficio(p) {
    var k = "campo.prof." + String(p || "").toLowerCase();
    var s = t(k);
    return s && s !== k ? s : (p || "");
  }
  function pctCorto(n) {
    if (!n) return "";
    var v = Math.round(n * 100) / 100;
    return numFmt(v) + "%";
  }
  function metaSitio(top) {
    var meta = zonaNombre(top.z);
    if (top.mobs > 8) meta += " · " + re(t("campo.bichos_n"), { n: numFmt(top.mobs) });
    else meta += " · " + sitios(top.n);
    if (top.best) meta += " · " + pctCorto(top.best);
    return meta;
  }
  function donde(id) {
    var lista = sitiosItem[String(id)];
    if (!lista || !lista.length) return null;
    var top = lista[0];
    var meta = metaSitio(top);
    if (lista.length > 1) meta += " · " + re(t("campo.zonas"), { n: lista.length });
    return { href: enlace(top.z, nombreId(id) || nombreLocal(String(id))), meta: meta };
  }
  function fila(titulo, meta, href) {
    return '<a class="campo-fila" href="' + href + '"><b>' + esc(titulo) + "</b><small>" +
      esc(meta) + '</small><span class="campo-ir">' + esc(t("campo.ver")) + "</span></a>";
  }
  function gruposDe(ids) {
    var map = {};
    var orden = [];
    ids.forEach(function (id) {
      var nom = nombreId(id) || ("#" + id);
      var g = map[nom];
      if (!g) {
        g = { nom: nom, ids: [] };
        map[nom] = g;
        orden.push(g);
      }
      g.ids.push(id);
    });
    return orden;
  }
  function primerDonde(ids) {
    var i, d;
    for (i = 0; i < ids.length; i++) {
      d = donde(ids[i]);
      if (d) return d;
    }
    return null;
  }
  function primeraReceta(ids) {
    var i, rec;
    for (i = 0; i < ids.length; i++) {
      rec = catalogo.craft[String(ids[i])];
      if (rec) return { id: ids[i], rec: rec };
    }
    return null;
  }
  function htmlReceta(nom, pack) {
    var rec = pack.rec;
    var etiqueta = rec.n > 1
      ? re(t("campo.receta_n"), { oficio: oficio(rec.p), n: rec.n })
      : re(t("campo.receta"), { oficio: oficio(rec.p) });
    var mats = rec.m.map(function (par) {
      var texto = numFmt(par[1]) + " × " + (nombreId(par[0]) || ("#" + par[0]));
      var d = donde(par[0]);
      if (!d) return "<li><span>" + esc(texto) + "</span></li>";
      return "<li><span>" + esc(texto) + '</span> <a href="' + esc(d.href) + '">' +
        esc(t("campo.ver")) + "</a> <small>" + esc(d.meta) + "</small></li>";
    }).join("");
    return '<div class="campo-variante"><b>' + esc(nom) + "</b>" +
      '<p class="campo-receta">' + esc(etiqueta) +
      ' · <a href="' + esc(rec.u) + '" target="_blank" rel="noopener">aion2data</a></p>' +
      '<ul class="campo-mats">' + mats + "</ul></div>";
  }
  function tarjeta(enc, conTab) {
    var grupos = gruposDe(enc.i);
    var titulo = grupos.slice(0, 4).map(function (g) { return g.nom; }).join(", ");
    if (grupos.length > 4) titulo += " " + re(t("campo.mas"), { n: grupos.length - 4 });
    var premios = numFmt(enc.ap) + " " + nombreId(catalogo.ap);
    if (enc.st) premios += " · " + numFmt(enc.st) + " " + nombreId(catalogo.stone);
    var mapas = [];
    var recetas = [];
    var sin = 0;
    var caidas = [];
    grupos.forEach(function (g) {
      var d = primerDonde(g.ids);
      var pack = primeraReceta(g.ids);
      if (d) caidas.push({ nom: g.nom, d: d });
      if (pack) recetas.push(htmlReceta(g.nom, pack));
      if (!d && !pack) sin++;
    });
    var misma = caidas.length > 1 && caidas.every(function (c) { return c.d.meta === caidas[0].d.meta; });
    var nombresCaida = caidas.map(function (c) { return c.nom; }).join(", ");
    var repetida = misma && nombresCaida === grupos.slice(0, 4).map(function (g) { return g.nom; }).join(", ");
    if (misma) {
      mapas.push('<p class="campo-donde-linea">' + (repetida ? "" : "<b>" + esc(nombresCaida) + "</b> ") +
        '<a href="' + esc(caidas[0].d.href) + '">' + esc(t("campo.ver")) + "</a> <small>" +
        esc(caidas[0].d.meta) + "</small></p>");
    } else {
      caidas.forEach(function (c) {
        mapas.push('<p class="campo-donde-linea"><b>' + esc(c.nom) + '</b> <a href="' +
          esc(c.d.href) + '">' + esc(t("campo.ver")) + "</a> <small>" + esc(c.d.meta) + "</small></p>");
      });
    }
    var extra = "";
    if (!mapas.length && !recetas.length) extra = '<p class="campo-sin">' + esc(t("campo.sin")) + "</p>";
    else if (sin === 1) extra = '<p class="campo-sin">' + esc(t("campo.sin_una")) + "</p>";
    else if (sin) extra = '<p class="campo-sin">' + esc(re(t("campo.sin_alguno"), { n: sin })) + "</p>";
    var bloqueMapa = mapas.join("");
    var bloqueReceta = "";
    if (recetas.length === 1) bloqueReceta = recetas[0];
    else if (recetas.length > 1) {
      bloqueReceta = recetas[0] + "<details class=\"campo-otras\"><summary>" + esc(t("campo.ver_recetas")) +
        " (" + (recetas.length - 1) + ")</summary>" + recetas.slice(1).join("") + "</details>";
    }
    var on = marcados[enc.u] ? " on" : "";
    var checked = marcados[enc.u] ? " checked" : "";
    var chip = conTab ? '<span class="campo-tab-mini">' + esc(t("campo.tab." + enc.t)) + "</span>" : "";
    return '<article class="campo-encargo' + on + '"><div class="campo-cabeza">' +
      "<div><b>" + esc(titulo) + "</b>" + chip + "</div>" +
      '<label class="campo-check"><input type="checkbox" data-u="' + esc(enc.u) + '"' + checked +
      '><span>' + esc(t("campo.hoy")) + "</span></label></div>" +
      '<p class="campo-meta">' + esc(re(t("campo.entrega"), { n: numFmt(enc.c) })) + " · " + esc(premios) + "</p>" +
      bloqueMapa + bloqueReceta + extra +
      '<a class="campo-ficha" href="' + esc(enc.u) + '" target="_blank" rel="noopener">' +
      esc(t("campo.ficha")) + "</a></article>";
  }
  function listaVisible(qn) {
    var rows = catalogo.encargos.filter(function (enc) {
      if (enc.f !== fac) return false;
      if (qn) return contiene(enc._b, qn);
      return enc.t === tab;
    });
    return rows;
  }
  function pintarHoy() {
    var caja = $("#campo-hoy");
    if (!caja) return;
    var mios = (catalogo && catalogo.encargos || []).filter(function (enc) {
      return enc.f === fac && marcados[enc.u];
    });
    if (!mios.length) {
      caja.innerHTML = "";
      caja.hidden = true;
      return;
    }
    caja.hidden = false;
    caja.innerHTML = "<h2>" + esc(t("campo.hoy_titulo")) + " · " + esc(cuenta(mios.length)) + "</h2>" +
      mios.map(function (enc) { return tarjeta(enc, true); }).join("");
  }
  function buscarMapa(qn) {
    var items = {};
    var mobs = [];
    (fuentes.mobs || []).forEach(function (m) {
      var blob = buscar[m.id];
      if (blob && contiene(blob, qn)) mobs.push({ id: m.id, z: m.z, score: puntuacion(m.id, qn) });
      (m.drops || []).forEach(function (par) {
        var b = buscar[par[0]];
        if (!b || !contiene(b, qn)) return;
        var sc = puntuacion(par[0], qn);
        var it = items[par[0]] || (items[par[0]] = { score: sc, zonas: {} });
        if (sc > it.score) it.score = sc;
        var z = it.zonas[m.z] || (it.zonas[m.z] = { n: 0, best: 0, quien: [], mobs: 0 });
        z.n += (m.pts && m.pts.length) || 1;
        z.mobs += 1;
        var quien = nombreLocal(m.id);
        if (quien && z.quien.indexOf(quien) < 0 && z.quien.length < 3) z.quien.push(quien);
        var p = pct(par[1]);
        if (p > z.best) z.best = p;
      });
    });
    var itemList = Object.keys(items).map(function (id) {
      return { id: id, score: items[id].score, zonas: items[id].zonas };
    }).sort(function (a, b) { return b.score - a.score; }).slice(0, 8);
    var vistos = {};
    var mobList = [];
    mobs.sort(function (a, b) { return b.score - a.score; });
    mobs.forEach(function (m) {
      var k = m.id + "@" + m.z;
      if (vistos[k] || mobList.length >= 8) return;
      vistos[k] = 1;
      mobList.push(m);
    });
    var nodoMap = {};
    (fuentes.nodos || []).forEach(function (n) {
      var extra = { es: n.nes || "", en: n.n || "" };
      var blob = buscar[n.id] || sinAcento(textoNombre(extra));
      if (!blob || !contiene(blob, qn)) return;
      var k = (n.id || n.n || "") + "@" + n.z;
      var row = nodoMap[k] || (nodoMap[k] = { id: n.id, z: n.z, n: 0, extra: extra, score: puntuacion(n.id, qn, extra) });
      row.n += 1;
    });
    var nodoList = Object.keys(nodoMap).map(function (k) { return nodoMap[k]; })
      .sort(function (a, b) { return b.score - a.score || b.n - a.n; })
      .slice(0, 8);
    return { itemList: itemList, mobList: mobList, nodoList: nodoList };
  }
  function htmlMapa(res, q) {
    var html = "";
    if (res.itemList.length) {
      html += '<section class="campo-bloque"><h2>' + esc(t("campo.items")) + "</h2>";
      res.itemList.forEach(function (it) {
        var zonasIt = Object.keys(it.zonas).map(function (z) {
          return { z: z, n: it.zonas[z].n, best: it.zonas[z].best, quien: it.zonas[z].quien };
        }).sort(function (a, b) { return b.n - a.n; }).slice(0, 6);
        zonasIt.forEach(function (z) {
          var meta = metaSitio(z);
          if (z.quien && z.quien.length) meta += " · " + z.quien.join(", ");
          html += fila(nombreLocal(it.id) || nombreId(it.id), meta, enlace(z.z, q));
        });
      });
      html += "</section>";
    }
    if (res.mobList.length) {
      html += '<section class="campo-bloque"><h2>' + esc(t("campo.bichos")) + "</h2>";
      res.mobList.forEach(function (m) {
        html += fila(nombreLocal(m.id), zonaNombre(m.z), enlace(m.z, q));
      });
      html += "</section>";
    }
    if (res.nodoList.length) {
      html += '<section class="campo-bloque"><h2>' + esc(t("campo.nodos")) + "</h2>";
      res.nodoList.forEach(function (n) {
        var nom = nombreLocal(n.id, n.extra) || n.extra.es || n.extra.en;
        html += fila(nom, zonaNombre(n.z) + " · " + sitios(n.n), enlace(n.z, q));
      });
      html += "</section>";
    }
    return html;
  }
  function pintar() {
    if (!catalogo) return;
    var q = ($("#campo-q").value || "").trim();
    var qn = sinAcento(q);
    var buscando = qn.length >= 2;
    var rows = listaVisible(buscando ? qn : "");
    var total = rows.length;
    var corte = buscando ? rows.slice(0, TOPE) : rows;
    var html = "";
    if (buscando) html += '<p class="suave campo-aviso">' + esc(t("campo.busca_todas")) + "</p>";
    html += '<p class="campo-cuenta">' + esc(cuenta(total)) + "</p>";
    if (buscando && total > TOPE) html += '<p class="suave">' + esc(re(t("campo.tope"), { n: TOPE, total: total })) + "</p>";
    if (!corte.length) html += '<p class="suave">' + esc(t("campo.sin_encargo")) + "</p>";
    else html += corte.map(function (enc) { return tarjeta(enc, buscando); }).join("");
    if (buscando && fuentes) {
      var mapa = buscarMapa(qn);
      var bloque = htmlMapa(mapa, q);
      if (!corte.length && !bloque) html = '<p class="suave">' + esc(t("campo.nada")) + "</p>";
      else html += bloque;
    }
    $("#campo-out").innerHTML = html;
    pintarHoy();
  }
  function guardarFiltro() {
    try { localStorage.setItem("forge-campo-filtro", JSON.stringify({ f: fac, t: tab })); } catch (e) {}
  }
  function urlEstado() {
    var q = $("#campo-q").value.trim();
    var p = new URLSearchParams();
    if (fac !== "e") p.set("f", fac);
    if (tab !== "em") p.set("t", tab);
    if (q) p.set("q", q);
    var s = p.toString();
    history.replaceState(null, "", "campo.html" + (s ? "?" + s : ""));
  }
  function pintarFiltros() {
    var facBox = $("#campo-fac");
    var tabBox = $("#campo-tabs");
    facBox.innerHTML = ["e", "a"].map(function (f) {
      var nombre = f === "e" ? t("espia.elyos") : t("espia.asmodian");
      return '<button type="button" data-f="' + f + '" aria-pressed="' + (fac === f ? "true" : "false") + '">' +
        esc(nombre) + "</button>";
    }).join("");
    tabBox.innerHTML = TABS.map(function (id) {
      var n = catalogo.encargos.filter(function (enc) { return enc.f === fac && enc.t === id; }).length;
      return '<button type="button" data-tab="' + id + '" aria-pressed="' + (tab === id ? "true" : "false") + '">' +
        esc(t("campo.tab." + id)) + " · " + n + "</button>";
    }).join("");
  }
  function indexarSitios() {
    var acum = {};
    function suma(id, z, n, best, mobs) {
      var key = String(id);
      var mapa = acum[key] || (acum[key] = {});
      var row = mapa[z] || (mapa[z] = { n: 0, best: 0, mobs: 0 });
      row.n += n;
      row.mobs += mobs;
      if (best > row.best) row.best = best;
    }
    (fuentes.mobs || []).forEach(function (m) {
      (m.drops || []).forEach(function (par) {
        suma(par[0], m.z, (m.pts && m.pts.length) || 1, pct(par[1]), 1);
      });
    });
    (fuentes.nodos || []).forEach(function (n) {
      if (n.id) suma(n.id, n.z, 1, 0, 0);
    });
    sitiosItem = {};
    Object.keys(acum).forEach(function (id) {
      sitiosItem[id] = Object.keys(acum[id]).map(function (z) {
        return { z: z, n: acum[id][z].n, best: acum[id][z].best, mobs: acum[id][z].mobs };
      }).sort(function (a, b) { return b.best - a.best || b.n - a.n; });
    });
  }
  function preparar() {
    catalogo.encargos.forEach(function (enc) {
      var partes = [];
      enc.i.forEach(function (id) {
        var row = catalogo.nombres[String(id)] || [];
        partes.push(row.join("\n"));
        var rec = catalogo.craft[String(id)];
        if (!rec) return;
        rec.m.forEach(function (par) {
          partes.push((catalogo.nombres[String(par[0])] || []).join("\n"));
        });
      });
      enc._b = sinAcento(partes.join("\n"));
    });
  }
  function fuente() {
    var caja = $("#campo-fuente");
    if (!caja || !catalogo) return;
    caja.innerHTML = esc(re(t("campo.fuente"), { ver: catalogo.cliente || "", fecha: catalogo.leido || "" })) +
      ' <a href="' + esc(catalogo.fuente) + '" target="_blank" rel="noopener">aion2data</a>' +
      ' · <a href="' + esc(catalogo.recetas) + '" target="_blank" rel="noopener">aion2data</a>' +
      ' · <a href="https://aion2.gaming.tools/" target="_blank" rel="noopener">gaming.tools</a>';
  }

  cabecera("campo");
  document.title = t("ht.campo.titulo") + " · Aion 2 Forge";
  var meta = document.querySelector('meta[name="description"]');
  if (meta) meta.setAttribute("content", t("campo.sub"));
  traducirPagina();

  try { marcados = JSON.parse(localStorage.getItem("forge-campo-hoy") || "{}") || {}; } catch (e) { marcados = {}; }
  var guardado = {};
  try { guardado = JSON.parse(localStorage.getItem("forge-campo-filtro") || "{}") || {}; } catch (e2) { guardado = {}; }
  if (param("f") === "a" || param("f") === "e") fac = param("f");
  else if (guardado.f === "a" || guardado.f === "e") fac = guardado.f;
  if (TABS.indexOf(param("t")) >= 0) tab = param("t");
  else if (TABS.indexOf(guardado.t) >= 0) tab = guardado.t;

  var input = $("#campo-q");
  var inicial = param("q") || "";
  if (inicial) input.value = inicial;
  input.placeholder = t("campo.ph");
  var aviso = $("#campo-aviso");
  if (aviso) aviso.textContent = t("campo.aviso");

  var espera = 0;
  function lanzar() {
    urlEstado();
    pintar();
  }
  input.addEventListener("input", function () {
    clearTimeout(espera);
    espera = setTimeout(lanzar, 280);
  });
  $("#campo-form").addEventListener("submit", function (e) {
    e.preventDefault();
    clearTimeout(espera);
    lanzar();
  });
  $("#campo-fac").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-f]");
    if (!b) return;
    fac = b.getAttribute("data-f");
    guardarFiltro();
    pintarFiltros();
    lanzar();
  });
  $("#campo-tabs").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-tab]");
    if (!b) return;
    tab = b.getAttribute("data-tab");
    guardarFiltro();
    pintarFiltros();
    lanzar();
  });
  document.getElementById("main").addEventListener("change", function (e) {
    var inputCheck = e.target;
    if (!inputCheck || inputCheck.type !== "checkbox" || !inputCheck.getAttribute("data-u")) return;
    var u = inputCheck.getAttribute("data-u");
    if (inputCheck.checked) marcados[u] = 1;
    else delete marcados[u];
    try { localStorage.setItem("forge-campo-hoy", JSON.stringify(marcados)); } catch (err) {}
    document.querySelectorAll("input[data-u]").forEach(function (el) {
      if (el.getAttribute("data-u") !== u) return;
      el.checked = !!marcados[u];
      var art = el.closest(".campo-encargo");
      if (art) art.classList.toggle("on", !!marcados[u]);
    });
    pintarHoy();
  });

  Promise.all([
    fetch("data/encargos.json?v=1").then(function (r) { return r.json(); }),
    fetch("data/mapa/fuentes.json?v=3").then(function (r) { return r.json(); }),
    fetch("data/mapa/indice.json").then(function (r) { return r.json(); })
  ]).then(function (par) {
    catalogo = par[0];
    fuentes = par[1];
    (par[2].mapas || []).forEach(function (m) { zonas[m.slug] = m; });
    Object.keys(fuentes.nombres || {}).forEach(function (id) {
      buscar[id] = sinAcento(textoNombre(fuentes.nombres[id]));
    });
    indexarSitios();
    preparar();
    fuente();
    pintarFiltros();
    pintar();
  }).catch(function () {
    $("#campo-out").innerHTML = '<p class="error">' + esc(t("campo.error")) + "</p>";
  });
})();
