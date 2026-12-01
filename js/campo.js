/* Buscador de encargos: mismo índice que el mapa, cada fila abre la zona. */
(function () {
  var LANGS = ["es", "en", "fr", "de", "pt", "ru", "ko", "ja"];
  var fuentes = null;
  var zonas = {};
  var buscar = {};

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
  function textoNombre(nodo) {
    return LANGS.map(function (l) { return (nodo && nodo[l]) || ""; }).join("\n");
  }
  function nombreLocal(id, extra) {
    var n = (fuentes && fuentes.nombres[id]) || extra || {};
    return n[IDIOMA] || n.es || n.en || "";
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
  function enlace(z, q) {
    return "mapa.html?z=" + encodeURIComponent(z) + "&q=" + encodeURIComponent(q);
  }
  function fila(titulo, meta, href) {
    return '<a class="campo-fila" href="' + href + '"><b>' + esc(titulo) + "</b><small>" +
      esc(meta) + '</small><span class="campo-ir">' + esc(t("campo.ver")) + "</span></a>";
  }
  function pintar(html) {
    $("#campo-out").innerHTML = html;
  }
  function buscarAhora(raw) {
    if (!fuentes) return;
    var q = String(raw || "").trim();
    var qn = sinAcento(q);
    if (qn.length < 2) {
      pintar('<p class="suave">' + esc(t("campo.corto")) + "</p>");
      return;
    }
    var items = {};
    var mobs = [];
    (fuentes.mobs || []).forEach(function (m) {
      var blob = buscar[m.id];
      if (blob && contiene(blob, qn)) {
        mobs.push({ id: m.id, z: m.z, score: puntuacion(m.id, qn) });
      }
      (m.drops || []).forEach(function (par) {
        var b = buscar[par[0]];
        if (!b || !contiene(b, qn)) return;
        var sc = puntuacion(par[0], qn);
        var it = items[par[0]] || (items[par[0]] = { score: sc, zonas: {} });
        if (sc > it.score) it.score = sc;
        var z = it.zonas[m.z] || (it.zonas[m.z] = { n: 0, best: 0, quien: [] });
        z.n += (m.pts && m.pts.length) || 1;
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

    if (!itemList.length && !mobList.length && !nodoList.length) {
      pintar('<p class="suave">' + esc(t("campo.nada")) + "</p>");
      return;
    }
    var html = "";
    if (itemList.length) {
      html += '<section class="campo-bloque"><h2>' + esc(t("campo.items")) + "</h2>";
      itemList.forEach(function (it) {
        var zonasIt = Object.keys(it.zonas).map(function (z) {
          return { z: z, n: it.zonas[z].n, best: it.zonas[z].best, quien: it.zonas[z].quien };
        }).sort(function (a, b) { return b.n - a.n; }).slice(0, 6);
        zonasIt.forEach(function (z) {
          var meta = zonaNombre(z.z) + " · " + sitios(z.n);
          if (z.best) meta += " · " + String(z.best).replace(/\.0$/, "") + "%";
          if (z.quien && z.quien.length) meta += " · " + z.quien.join(", ");
          html += fila(nombreLocal(it.id), meta, enlace(z.z, q));
        });
      });
      html += "</section>";
    }
    if (mobList.length) {
      html += '<section class="campo-bloque"><h2>' + esc(t("campo.bichos")) + "</h2>";
      mobList.forEach(function (m) {
        html += fila(nombreLocal(m.id), zonaNombre(m.z), enlace(m.z, q));
      });
      html += "</section>";
    }
    if (nodoList.length) {
      html += '<section class="campo-bloque"><h2>' + esc(t("campo.nodos")) + "</h2>";
      nodoList.forEach(function (n) {
        var nom = nombreLocal(n.id, n.extra) || n.extra.es || n.extra.en;
        html += fila(nom, zonaNombre(n.z) + " · " + sitios(n.n), enlace(n.z, q));
      });
      html += "</section>";
    }
    pintar(html);
  }

  cabecera("campo");
  document.title = t("ht.campo.titulo") + " · Aion 2 Forge";
  var meta = document.querySelector('meta[name="description"]');
  if (meta) meta.setAttribute("content", t("campo.sub"));
  traducirPagina();
  var input = $("#campo-q");
  var inicial = param("q") || "";
  if (inicial) input.value = inicial;
  input.placeholder = t("campo.ph");
  var espera = 0;
  function lanzar(push) {
    var q = input.value.trim();
    if (push) {
      var url = "campo.html" + (q ? "?q=" + encodeURIComponent(q) : "");
      history.replaceState(null, "", url);
    }
    buscarAhora(q);
  }
  input.addEventListener("input", function () {
    clearTimeout(espera);
    espera = setTimeout(function () { lanzar(true); }, 280);
  });
  $("#campo-form").addEventListener("submit", function (e) {
    e.preventDefault();
    clearTimeout(espera);
    lanzar(true);
  });

  Promise.all([
    fetch("data/mapa/fuentes.json?v=3").then(function (r) { return r.json(); }),
    fetch("data/mapa/indice.json").then(function (r) { return r.json(); })
  ]).then(function (par) {
    fuentes = par[0];
    (par[1].mapas || []).forEach(function (m) { zonas[m.slug] = m; });
    Object.keys(fuentes.nombres || {}).forEach(function (id) {
      buscar[id] = sinAcento(textoNombre(fuentes.nombres[id]));
    });
    if (input.value.trim()) lanzar(false);
    else pintar('<p class="suave">' + esc(t("campo.corto")) + "</p>");
  }).catch(function () {
    pintar('<p class="error">' + esc(t("campo.error")) + "</p>");
  });
})();
