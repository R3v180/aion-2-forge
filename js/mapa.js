/* Mapa interactivo: filtros por capa + marcadores Leaflet */
(function () {
  var COLORES = {
    recoleccion: "#5ec8ff",
    mascotas: "#c084fc",
    jefes: "#ef6b6b",
    cubos: "#e0b864",
    rastros: "#6fd39a",
    kibelisks: "#5fd3e8",
    lugares: "#a8b0c0",
    mazmorras: "#f0a060",
    grietas: "#d48cff",
    monolitos: "#ffe08a"
  };
  var DEFECTO_ON = { kibelisks: true };

  var indice = null;
  var mapaDatos = null;
  var zona = param("z") || "altgard";
  var q = "";
  var capaFija = param("c") || "";
  var FICHAS = {};
  var BOTIN = null;
  var jefesSet = new WeakSet();
  var autoJefes = {};
  var autoBotin = {};
  var autoReco = {};
  var FUENTES = null;
  var activo = {};
  var map = null;
  var overlay = null;
  var layerGroup = null;
  var imgSize = { w: 2303, h: 2400 };
  var abiertas = { recoleccion: true };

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
    if (!nodo) return "";
    return ["es", "en", "fr", "de", "pt", "ru", "ko", "ja"].map(function (l) {
      return nodo[l] || "";
    }).join("\n");
  }
  function indexarBotin(d) {
    BOTIN = { nombres: d.nombres || {}, porZona: {}, buscar: {} };
    Object.keys(BOTIN.nombres).forEach(function (id) {
      BOTIN.buscar[id] = sinAcento(textoNombre(BOTIN.nombres[id]));
    });
    (d.jefes || []).forEach(function (j) {
      (BOTIN.porZona[j.z] = BOTIN.porZona[j.z] || {})[j.id] = j;
    });
  }
  function indexarFuentes(d) {
    FUENTES = { nombres: d.nombres || {}, porZona: {}, nodos: d.nodos || [], buscar: {} };
    Object.keys(FUENTES.nombres).forEach(function (id) {
      FUENTES.buscar[id] = sinAcento(textoNombre(FUENTES.nombres[id]));
    });
    (d.mobs || []).forEach(function (m) {
      (FUENTES.porZona[m.z] = FUENTES.porZona[m.z] || []).push(m);
    });
  }
  function nodoNombre(id) {
    return (FUENTES && FUENTES.nombres[id]) || (BOTIN && BOTIN.nombres[id]) || {};
  }
  function marcarJefes() {
    jefesSet = new WeakSet();
    ((mapaDatos && mapaDatos.capas && mapaDatos.capas.jefes) || []).forEach(function (it) {
      jefesSet.add(it);
    });
  }
  function fichaJefe(it) {
    if (!BOTIN || !jefesSet.has(it)) return null;
    var mapa = BOTIN.porZona[zona];
    return (mapa && mapa[it.id]) || null;
  }
  function nombreLocal(id) {
    var n = nodoNombre(id);
    return n[IDIOMA] || n.es || n.en || "";
  }
  function puntuacionDrop(id, qn) {
    var nodo = nodoNombre(id);
    var mejor = -1;
    ["es", "en", "fr", "de", "pt", "ru", "ko", "ja"].forEach(function (l) {
      var n = sinAcento(nodo[l] || "");
      if (!n || !contiene(n, qn)) return;
      var score = qn.length / n.length;
      if (n === qn) score += 3;
      if (l === IDIOMA) score += 0.05;
      if (score > mejor) mejor = score;
    });
    return mejor;
  }
  function pctNumero(s) {
    var n = parseFloat(String(s || "").replace(",", ".").replace("%", ""));
    return isNaN(n) ? 0 : n;
  }
  function dropsCoinciden(jefe, qn) {
    if (!jefe || !qn || !BOTIN) return [];
    var out = [];
    (jefe.drops || []).forEach(function (par) {
      var blob = BOTIN.buscar[par[0]];
      if (blob && contiene(blob, qn)) out.push(par);
    });
    out.sort(function (a, b) {
      var sa = puntuacionDrop(a[0], qn);
      var sb = puntuacionDrop(b[0], qn);
      if (sa >= 0.85 || sb >= 0.85 || Math.abs(sb - sa) > 0.15) return sb - sa;
      return pctNumero(b[1]) - pctNumero(a[1]);
    });
    return out;
  }
  function dropsDe(mob, qn) {
    if (!mob || !qn || !FUENTES) return [];
    var out = [];
    (mob.drops || []).forEach(function (par) {
      var blob = FUENTES.buscar[par[0]];
      if (blob && contiene(blob, qn)) out.push(par);
    });
    out.sort(function (a, b) {
      var sa = puntuacionDrop(a[0], qn);
      var sb = puntuacionDrop(b[0], qn);
      if (sa >= 0.85 || sb >= 0.85 || Math.abs(sb - sa) > 0.15) return sb - sa;
      return pctNumero(b[1]) - pctNumero(a[1]);
    });
    return out;
  }
  function mobCoincide(mob, qn) {
    if (!mob || !qn || !FUENTES) return false;
    var blob = FUENTES.buscar[mob.id];
    if (blob && contiene(blob, qn)) return true;
    return dropsDe(mob, qn).length > 0;
  }
  function fuentesVisibles() {
    if (!FUENTES || !q) return [];
    var qn = sinAcento(q);
    var lista = (FUENTES.porZona[zona] || []).filter(function (mob) { return mobCoincide(mob, qn); });
    lista.sort(function (a, b) {
      var da = dropsDe(a, qn)[0];
      var db = dropsDe(b, qn)[0];
      return pctNumero(db && db[1]) - pctNumero(da && da[1]);
    });
    return lista;
  }
  function nombreItem(it) {
    var jefe = fichaJefe(it);
    if (jefe) {
      var local = nombreLocal(jefe.npc);
      if (local) return local;
    }
    var base = (IDIOMA === "es" && it.nes) ? it.nes : it.n;
    // Fallback: si el título sigue genérico, anteponer zona/tipo del detalle
    if (/^(empyrean trace|rastro empyreo|hidden cube|cubo oculto)/i.test(base)) {
      var extra = [];
      if (it.s && !/posibles|gathering|rastros|level\s+\d+/i.test(it.s) && base.toLowerCase().indexOf(String(it.s).toLowerCase()) < 0) extra.push(it.s);
      if (it.f && !/hidden cube/i.test(it.f) && base.toLowerCase().indexOf(String(it.f).toLowerCase()) < 0) extra.push(it.f);
      if (extra.length) base = extra.join(" · ") + " · " + base;
    }
    return base;
  }
  function claveItem(capaId, it) {
    return capaId + "::" + it.id;
  }
  function loadJSON(ruta) {
    return fetch(ruta).then(function (r) {
      if (!r.ok) throw new Error("mapa");
      return r.json();
    });
  }
  function imgNatural(src) {
    return new Promise(function (res) {
      var im = new Image();
      im.onload = function () { res({ w: im.naturalWidth || 2303, h: im.naturalHeight || 2400 }); };
      im.onerror = function () { res({ w: 2303, h: 2400 }); };
      im.src = src;
    });
  }
  function toLatLng(pt, crs, size) {
    var x = pt[0] / crs * size.w;
    var y = pt[1] / crs * size.h;
    return [size.h - y, x];
  }
  var FAC = {
    elyos: { es: "Elyos", en: "Elyos", fr: "Elyos", de: "Elyos", pt: "Elyos", ru: "Элийцы", ko: "엘리오스", ja: "エリオス" },
    asmodian: { es: "Asmodian", en: "Asmodian", fr: "Asmodian", de: "Asmodier", pt: "Asmodian", ru: "Асмодиане", ko: "아스모디안", ja: "アスモディアン" },
    abyss: { es: "Abismo", en: "Abyss", fr: "Abysse", de: "Abgrund", pt: "Abismo", ru: "Бездна", ko: "심연", ja: "アビス" },
    instance: { es: "Mazmorra", en: "Dungeon", fr: "Donjon", de: "Dungeon", pt: "Masmorra", ru: "Подземелье", ko: "던전", ja: "ダンジョン" }
  };
  function facLabel(fac) {
    var nodo = FAC[fac];
    if (!nodo) return fac || "";
    return nodo[IDIOMA] || nodo.en || nodo.es || fac;
  }
  function pintarSelect() {
    var sel = $("#mapa-zona");
    sel.innerHTML = (indice.mapas || []).map(function (m) {
      return '<option value="' + esc(m.slug) + '"' + (m.slug === zona ? " selected" : "") + ">" +
        esc(tr(m.nombre)) + " · " + facLabel(m.fac) + "</option>";
    }).join("");
  }
  function asegurarActivos() {
    Object.keys(activo).forEach(function (k) {
      if (activo[k] == null) delete activo[k];
    });
  }
  function itemsVisibles(capaId) {
    var lista = (mapaDatos.capas && mapaDatos.capas[capaId]) || [];
    if (!q) return lista;
    var qq = q.toLowerCase();
    lista = lista.filter(function (it) { return coincide(it, qq); });
    if (capaId === "jefes" && FUENTES) {
      var ids = {};
      fuentesVisibles().forEach(function (m) { ids[String(m.id)] = true; });
      lista = lista.filter(function (it) {
        var jefe = fichaJefe(it);
        return !jefe || !ids[String(jefe.npc)];
      });
    }
    return lista;
  }
  function contarActivos(capaId) {
    var items = itemsVisibles(capaId);
    var on = 0;
    items.forEach(function (it) {
      if (activo[claveItem(capaId, it)]) on++;
    });
    return { on: on, total: items.length };
  }
  function pintarCapas() {
    var caja = $("#mapa-capas");
    if (!indice || !mapaDatos) { caja.innerHTML = ""; return; }
    var botinItems = fuentesVisibles();
    var extra = "";
    if (botinItems.length) {
      var onB = botinItems.filter(function (m) { return activo["botin::" + m.id]; }).length;
      extra = '<section class="mapa-capa abierta" data-capa="botin">' +
        "<header>" +
          '<button type="button" class="mapa-capa-toggle" data-toggle="botin">' +
            '<b style="--c:#e2b657">' + esc(t("mapa.donde")) +
              ' <em class="etiqueta-nueva">' + esc(t("mapa.nuevo")) + "</em></b>" +
            "<small>" + onB + " / " + botinItems.length + "</small>" +
          "</button>" +
          '<span class="mapa-capa-acciones">' +
            '<button type="button" data-capa-all="botin">' + esc(t("mapa.todas")) + "</button>" +
            '<button type="button" data-capa-none="botin">' + esc(t("mapa.ninguna")) + "</button>" +
          "</span>" +
        "</header>" +
        "<ul>" + filasBotin(botinItems) + "</ul></section>";
    }
    caja.innerHTML = extra + (indice.capas || []).map(function (c) {
      var items = itemsVisibles(c.id);
      if (!items.length && q) return "";
      var ct = contarActivos(c.id);
      var abierta = !!abiertas[c.id] || (!!q && items.length > 0);
      return '<section class="mapa-capa' + (abierta ? " abierta" : "") + '" data-capa="' + c.id + '">' +
        '<header>' +
          '<button type="button" class="mapa-capa-toggle" data-toggle="' + c.id + '">' +
            '<b style="--c:' + (COLORES[c.id] || "#fff") + '">' + esc(tr(c)) +
              (c.id === "jefes" ? ' <em class="etiqueta-nueva">' + esc(t("mapa.nuevo")) + "</em>" : "") + "</b>" +
            "<small>" + ct.on + " / " + ct.total + "</small>" +
          "</button>" +
          '<span class="mapa-capa-acciones">' +
            '<button type="button" data-capa-all="' + c.id + '">' + esc(t("mapa.todas")) + "</button>" +
            '<button type="button" data-capa-none="' + c.id + '">' + esc(t("mapa.ninguna")) + "</button>" +
          "</span>" +
        "</header>" +
        "<ul>" + filasCapa(c, items) + "</ul></section>";
    }).join("");
  }
  function filasBotin(items) {
    var qn = sinAcento(q);
    return items.map(function (mob) {
      var k = "botin::" + mob.id;
      var nom = nombreLocal(mob.id) || mob.id;
      var dropsQ = dropsDe(mob, qn);
      var sub = "";
      if (dropsQ.length) {
        var primero = nombreLocal(dropsQ[0][0]);
        var pct = dropsQ[0][1] ? " " + dropsQ[0][1] + "%" : "";
        sub = primero + pct + (dropsQ.length > 1 ? " +" + (dropsQ.length - 1) : "");
      } else if (mob.s) {
        sub = mob.s;
      }
      var tip = [nom, sub].filter(Boolean).join(" · ");
      return '<li><label title="' + esc(tip) + '">' +
        '<input type="checkbox" data-item="' + esc(k) + '"' + (activo[k] ? " checked" : "") + ">" +
        '<span class="punto" style="background:#e2b657"></span>' +
        '<span class="nom' + (sub ? " con-drop" : "") + '">' + esc(nom) +
          (sub ? "<small>" + esc(sub) + "</small>" : "") + "</span>" +
        "<em>" + mob.pts.length + "</em></label></li>";
    }).join("");
  }
  function filasCapa(c, items) {
    var grupos = [{ fam: "", items: items }];
    if (c.id === "mascotas") {
      var orden = ["Fera", "Cogni", "Natura", "Varian", "Special"];
      var por = {};
      items.forEach(function (it) {
        var f = it.f || "Special";
        (por[f] = por[f] || []).push(it);
      });
      grupos = orden.filter(function (f) { return por[f] && por[f].length; }).map(function (f) {
        return { fam: f, items: por[f] };
      });
      Object.keys(por).forEach(function (f) {
        if (orden.indexOf(f) < 0) grupos.push({ fam: f, items: por[f] });
      });
    }
    return grupos.map(function (g) {
      var cabeza = g.fam ? '<li class="mapa-familia">' + esc(g.fam) + "</li>" : "";
      return cabeza + g.items.map(function (it) {
        var k = claveItem(c.id, it);
        var checked = !!activo[k];
        var nom = nombreItem(it);
        var jefe = fichaJefe(it);
        var dropsQ = jefe && q ? dropsCoinciden(jefe, sinAcento(q)) : [];
        var subDrop = "";
        if (dropsQ.length) {
          var primero = nombreLocal(dropsQ[0][0]);
          var pct = dropsQ[0][1] ? " " + dropsQ[0][1] : "";
          subDrop = primero + pct + (dropsQ.length > 1 ? " +" + (dropsQ.length - 1) : "");
        }
        var ficha = FICHAS[it.id];
        var alma = "";
        if (ficha && ficha.almas) {
          alma = ficha.almas + (ficha.drops && ficha.drops[0] ? " · " + ficha.drops[0].pct : "");
        }
        var tip = [nom, it.f && it.f !== it.n ? it.f : "", it.s || "", alma].filter(Boolean).join(" · ");
        var enlace = c.id === "mascotas"
          ? '<a class="mapa-ficha" href="mascota.html?p=' + encodeURIComponent(it.id) + '">+</a>'
          : "";
        return '<li><label title="' + esc(tip) + '">' +
          '<input type="checkbox" data-item="' + esc(k) + '"' + (checked ? " checked" : "") + ">" +
          '<span class="punto" style="background:' + (COLORES[c.id] || "#fff") + '"></span>' +
          '<span class="nom' + (subDrop ? " con-drop" : "") + '">' + esc(nom) +
            (subDrop ? "<small>" + esc(subDrop) + "</small>" : "") + "</span>" +
          "<em>" + it.pts.length + "</em></label>" + enlace + "</li>";
      }).join("");
    }).join("");
  }
  function coincide(it, qq) {
    var qn = sinAcento(qq);
    if (!qn) return false;
    if (contiene(sinAcento(nombreItem(it)), qn)) return true;
    if (it.n && contiene(sinAcento(it.n), qn)) return true;
    if (it.nes && contiene(sinAcento(it.nes), qn)) return true;
    if (it.f && contiene(sinAcento(it.f), qn)) return true;
    if (it.s && contiene(sinAcento(it.s), qn)) return true;
    var jefe = fichaJefe(it);
    if (!jefe || !BOTIN) return false;
    var blob = BOTIN.buscar[jefe.npc];
    if (blob && contiene(blob, qn)) return true;
    return dropsCoinciden(jefe, qn).length > 0;
  }
  function setRapido(modo) {
    activo = {};
    autoJefes = {};
    autoBotin = {};
    autoReco = {};
    if (modo !== "none") {
      (indice.capas || []).forEach(function (c) {
        var encender = modo === "all" || !!DEFECTO_ON[c.id];
        if (!encender) return;
        ((mapaDatos.capas && mapaDatos.capas[c.id]) || []).forEach(function (it) {
          activo[claveItem(c.id, it)] = true;
        });
      });
    }
    if (q) {
      if (FUENTES) aplicarBotinBusqueda();
      else aplicarJefesBusqueda();
      aplicarRecoBusqueda();
    }
    pintarCapas();
    pintarMarcadores();
  }
  function pintarMarcadores() {
    if (!map || !mapaDatos) return;
    if (layerGroup) layerGroup.clearLayers();
    else layerGroup = L.layerGroup().addTo(map);
    var crs = mapaDatos.crs || 9600;
    var n = 0;
    var tapados = {};
    fuentesVisibles().forEach(function (mob) {
      if (activo["botin::" + mob.id]) tapados[String(mob.id)] = true;
    });
    (indice.capas || []).forEach(function (c) {
      var color = COLORES[c.id] || "#fff";
      ((mapaDatos.capas && mapaDatos.capas[c.id]) || []).forEach(function (it) {
        if (!activo[claveItem(c.id, it)]) return;
        if (q && !coincide(it, q.toLowerCase())) return;
        var jefePrev = fichaJefe(it);
        if (c.id === "jefes" && jefePrev && tapados[String(jefePrev.npc)]) return;
        var ficha = FICHAS[it.id];
        var extra = "";
        if (ficha && ficha.almas) {
          var pct = ficha.drops && ficha.drops[0] ? " · " + ficha.drops[0].pct : "";
          extra = "<br>" + esc(String(ficha.almas)) + pct;
        }
        var jefe = fichaJefe(it);
        if (jefe && q) {
          var lineas = dropsCoinciden(jefe, sinAcento(q)).slice(0, 6).map(function (par) {
            return esc(nombreLocal(par[0])) + (par[1] ? " · " + esc(par[1]) : "");
          });
          if (lineas.length) extra += "<br>" + lineas.join("<br>");
        }
        it.pts.forEach(function (pt) {
          var ll = toLatLng(pt, crs, imgSize);
          L.circleMarker(ll, {
            radius: c.id === "recoleccion" || c.id === "mascotas" ? 4 : 6,
            color: "#0b0d12",
            weight: 1,
            fillColor: color,
            fillOpacity: 0.92
          }).bindTooltip(
            "<b>" + esc(nombreItem(it)) + "</b><br>" + esc(tr(c)) +
            (it.f ? "<br>" + esc(it.f) : "") +
            (it.s ? "<br>" + esc(it.s) : "") +
            extra,
            { sticky: true }
          ).addTo(layerGroup);
          n++;
        });
      });
    });
    var qnBotin = sinAcento(q);
    fuentesVisibles().forEach(function (mob) {
      if (!activo["botin::" + mob.id]) return;
      var lineas = dropsDe(mob, qnBotin).slice(0, 6).map(function (par) {
        return esc(nombreLocal(par[0])) + (par[1] ? " · " + esc(par[1]) + "%" : "");
      });
      var nom = nombreLocal(mob.id) || mob.id;
      mob.pts.forEach(function (pt) {
        L.circleMarker(toLatLng(pt, crs, imgSize), {
          radius: 5,
          color: "#0b0d12",
          weight: 1,
          fillColor: "#e2b657",
          fillOpacity: 0.92
        }).bindTooltip(
          "<b>" + esc(nom) + "</b>" + (mob.s ? "<br>" + esc(mob.s) : "") +
          (lineas.length ? "<br>" + lineas.join("<br>") : ""),
          { sticky: true }
        ).addTo(layerGroup);
        n++;
      });
    });
    $("#mapa-estado").textContent = t("mapa.marcadores").replace("{n}", String(n));
  }
  function montarMapa() {
    return imgNatural(mapaDatos.img).then(function (size) {
      imgSize = size;
      var bounds = [[0, 0], [size.h, size.w]];
      if (!map) {
        map = L.map("mapa-leaflet", {
          crs: L.CRS.Simple,
          minZoom: -2,
          maxZoom: 3,
          zoomSnap: 0.25,
          preferCanvas: true,
          attributionControl: true
        });
        map.attributionControl.setPrefix("");
        map.attributionControl.addAttribution(esc(t("mapa.fuente")));
      } else {
        map.eachLayer(function (ly) {
          if (ly === overlay) map.removeLayer(ly);
        });
      }
      if (overlay) map.removeLayer(overlay);
      overlay = L.imageOverlay(mapaDatos.img, bounds).addTo(map);
      map.fitBounds(bounds);
      if (layerGroup) { map.removeLayer(layerGroup); layerGroup = null; }
      pintarMarcadores();
      map.invalidateSize();
    });
  }
  function aplicarEnlace() {
    if (!capaFija || !COLORES[capaFija] || !mapaDatos) return;
    activo = {};
    abiertas = {};
    abiertas[capaFija] = true;
    var qq = (q || "").toLowerCase();
    // Recolección sin texto: el panel queda abierto para buscar, sin encender miles de nodos.
    var encender = capaFija !== "recoleccion" || !!qq;
    ((mapaDatos.capas && mapaDatos.capas[capaFija]) || []).forEach(function (it) {
      if (!encender) return;
      if (!qq || coincide(it, qq)) activo[claveItem(capaFija, it)] = true;
    });
    pintarCapas();
    pintarMarcadores();
    if (!map || !qq || !encender) return;
    var crs = mapaDatos.crs || 9600;
    var bounds = [];
    ((mapaDatos.capas && mapaDatos.capas[capaFija]) || []).forEach(function (it) {
      if (!activo[claveItem(capaFija, it)]) return;
      (it.pts || []).forEach(function (pt) { bounds.push(toLatLng(pt, crs, imgSize)); });
    });
    if (bounds.length) map.fitBounds(bounds, { padding: [48, 48], maxZoom: 1 });
  }
  function sincronizarUrl() {
    var qs = "z=" + encodeURIComponent(zona);
    if (q) qs += "&q=" + encodeURIComponent(q);
    if (capaFija) qs += "&c=" + encodeURIComponent(capaFija);
    var lang = param("lang");
    if (lang) qs += "&lang=" + encodeURIComponent(lang);
    history.replaceState(null, "", "mapa.html?" + qs);
  }
  function aplicarJefesBusqueda() {
    Object.keys(autoJefes).forEach(function (k) { delete activo[k]; });
    autoJefes = {};
    if (!q || !mapaDatos) return [];
    var qn = sinAcento(q);
    var hits = [];
    ((mapaDatos.capas && mapaDatos.capas.jefes) || []).forEach(function (it) {
      if (!coincide(it, qn)) return;
      var k = claveItem("jefes", it);
      if (!activo[k]) autoJefes[k] = true;
      activo[k] = true;
      hits.push(it);
    });
    if (hits.length) abiertas.jefes = true;
    return hits;
  }
  function aplicarBotinBusqueda() {
    Object.keys(autoBotin).forEach(function (k) { delete activo[k]; });
    autoBotin = {};
    if (!q || !FUENTES) return [];
    var hits = fuentesVisibles();
    hits.forEach(function (mob) {
      var k = "botin::" + mob.id;
      if (!activo[k]) autoBotin[k] = true;
      activo[k] = true;
    });
    return hits;
  }
  function aplicarRecoBusqueda() {
    Object.keys(autoReco).forEach(function (k) { delete activo[k]; });
    autoReco = {};
    if (!q || !mapaDatos) return [];
    var qn = sinAcento(q);
    var hits = [];
    ((mapaDatos.capas && mapaDatos.capas.recoleccion) || []).forEach(function (it) {
      var blob = sinAcento([it.n, it.nes, it.f, it.s].join("\n"));
      if (!contiene(blob, qn)) return;
      var k = claveItem("recoleccion", it);
      if (!activo[k]) autoReco[k] = true;
      activo[k] = true;
      hits.push(it);
    });
    if (hits.length) abiertas.recoleccion = true;
    return hits;
  }
  function centrar(items) {
    if (!map || !items || !items.length || !mapaDatos) return;
    var crs = mapaDatos.crs || 9600;
    var bounds = [];
    items.forEach(function (it) {
      (it.pts || []).forEach(function (pt) { bounds.push(toLatLng(pt, crs, imgSize)); });
    });
    if (!bounds.length) return;
    if (bounds.length === 1) map.setView(bounds[0], 1);
    else map.fitBounds(bounds, { padding: [48, 48], maxZoom: 1 });
  }
  function nombreZona(slug) {
    var m = ((indice && indice.mapas) || []).filter(function (x) { return x.slug === slug; })[0];
    return m ? tr(m.nombre) : slug;
  }
  function zonasConQuery() {
    if (!q) return [];
    var qn = sinAcento(q);
    if (FUENTES) {
      var seen = {};
      var outF = [];
      function sumar(z, n) {
        if (!n) return;
        if (!seen[z]) {
          seen[z] = { slug: z, n: 0, nombre: nombreZona(z) };
          outF.push(seen[z]);
        }
        seen[z].n += n;
      }
      Object.keys(FUENTES.porZona).forEach(function (z) {
        var n = 0;
        (FUENTES.porZona[z] || []).forEach(function (mob) {
          if (mobCoincide(mob, qn)) n++;
        });
        sumar(z, n);
      });
      (FUENTES.nodos || []).forEach(function (it) {
        var blob = sinAcento([it.n, it.nes, it.f].join("\n"));
        if (contiene(blob, qn)) sumar(it.z, 1);
      });
      return outF;
    }
    if (!BOTIN) return [];
    var out = [];
    Object.keys(BOTIN.porZona).forEach(function (z) {
      var mapa = BOTIN.porZona[z];
      var n = 0;
      Object.keys(mapa).forEach(function (id) {
        var jefe = mapa[id];
        var blob = BOTIN.buscar[jefe.npc] || "";
        if (contiene(blob, qn) || dropsCoinciden(jefe, qn).length) n++;
      });
      if (n) out.push({ slug: z, n: n, nombre: nombreZona(z) });
    });
    return out;
  }
  function anunciarOtras() {
    var el = $("#mapa-otras");
    if (!el) return;
    var otras = zonasConQuery().filter(function (z) { return z.slug !== zona; });
    if (!q || !otras.length) { el.innerHTML = ""; return; }
    el.innerHTML = esc(t("mapa.tambien")) + " " + otras.map(function (z) {
      return '<button type="button" data-zona="' + esc(z.slug) + '">' + esc(z.nombre) + "</button>";
    }).join(" ");
  }
  function buscarEnOtraZona() {
    if (!q || !mapaDatos || (!FUENTES && !BOTIN)) return false;
    var zonas = zonasConQuery();
    if (zonas.some(function (z) { return z.slug === zona; })) return false;
    if (!zonas.length) return false;
    zonas.sort(function (a, b) { return b.n - a.n; });
    cargarZona(zonas[0].slug);
    return true;
  }
  var cargaToken = 0;
  function resaltarBusqueda() {
    if (capaFija === "jefes") { anunciarOtras(); return; }
    var hits = FUENTES ? aplicarBotinBusqueda() : aplicarJefesBusqueda();
    var reco = aplicarRecoBusqueda();
    pintarCapas();
    pintarMarcadores();
    var todo = (hits || []).concat(reco || []);
    if (q && todo.length) centrar(todo);
    anunciarOtras();
  }
  function alBuscar() {
    sincronizarUrl();
    if (buscarEnOtraZona()) return;
    if (capaFija && COLORES[capaFija]) aplicarEnlace();
    resaltarBusqueda();
  }
  function cargarZona(slug) {
    var token = ++cargaToken;
    zona = slug;
    var sel = $("#mapa-zona");
    if (sel && sel.value !== slug) sel.value = slug;
    sincronizarUrl();
    $("#mapa-estado").textContent = t("comun.cargando");
    return loadJSON("data/mapa/" + slug + ".json").then(function (d) {
      if (token !== cargaToken) return;
      mapaDatos = d;
      marcarJefes();
      autoJefes = {};
      setRapido("default");
      return montarMapa().then(function () {
        if (token !== cargaToken) return;
        if (capaFija && COLORES[capaFija]) aplicarEnlace();
        if (q) {
          if (!buscarEnOtraZona()) resaltarBusqueda();
        } else anunciarOtras();
      });
    }).catch(function () {
      if (token === cargaToken) $("#mapa-estado").textContent = t("mapa.error");
    });
  }

  cabecera("mapa");
  traducirPagina();
  seoSocial({ titulo: t("seo.mapa.title"), descripcion: t("seo.mapa.desc") });
  document.querySelectorAll("[data-t-ph]").forEach(function (el) {
    el.placeholder = t(el.getAttribute("data-t-ph"));
  });

  var vistaMovil = window.matchMedia("(max-width: 900px)");
  function panelAbierto(abierto) {
    document.body.classList.toggle("mapa-panel-cerrado", !abierto && vistaMovil.matches);
    var boton = $("#mapa-toggle");
    if (boton) boton.setAttribute("aria-expanded", abierto || !vistaMovil.matches ? "true" : "false");
    setTimeout(function () { if (map) map.invalidateSize(); }, 240);
  }
  if (vistaMovil.matches) panelAbierto(false);
  var cerrarTxt = { es: "Ver el mapa", en: "Show the map", fr: "Voir la carte", de: "Karte zeigen", pt: "Ver o mapa", ru: "Показать карту", ko: "지도 보기", ja: "マップを見る" };
  var cerrar = $("#mapa-cerrar");
  if (cerrar) cerrar.textContent = cerrarTxt[IDIOMA] || cerrarTxt.es;
  $("#mapa-toggle").addEventListener("click", function () {
    panelAbierto(document.body.classList.contains("mapa-panel-cerrado"));
  });
  if (cerrar) cerrar.addEventListener("click", function () { panelAbierto(false); });
  vistaMovil.addEventListener("change", function () {
    panelAbierto(!vistaMovil.matches);
  });
  $("#mapa-zona").addEventListener("change", function () {
    cargarZona(this.value);
  });
  var timerQ = 0;
  $("#mapa-q").addEventListener("input", function () {
    q = this.value.trim();
    clearTimeout(timerQ);
    timerQ = setTimeout(alBuscar, 280);
  });
  var cajaOtras = $("#mapa-otras");
  if (cajaOtras) cajaOtras.addEventListener("click", function (e) {
    var b = e.target.closest("[data-zona]");
    if (!b) return;
    cargarZona(b.getAttribute("data-zona"));
  });
  document.querySelector(".mapa-rapidos").addEventListener("click", function (e) {
    var b = e.target.closest("[data-rapido]");
    if (!b) return;
    document.querySelectorAll(".mapa-rapidos button").forEach(function (x) { x.classList.toggle("on", x === b); });
    setRapido(b.getAttribute("data-rapido"));
  });
  $("#mapa-capas").addEventListener("click", function (e) {
    var tog = e.target.closest("[data-toggle]");
    if (tog) {
      var idt = tog.getAttribute("data-toggle");
      var abrir = !abiertas[idt];
      abiertas = {};
      if (abrir) abiertas[idt] = true;
      pintarCapas();
      return;
    }
    var all = e.target.closest("[data-capa-all]");
    if (all) {
      var id = all.getAttribute("data-capa-all");
      if (id === "botin") fuentesVisibles().forEach(function (mob) { activo["botin::" + mob.id] = true; });
      else itemsVisibles(id).forEach(function (it) { activo[claveItem(id, it)] = true; });
      asegurarActivos(); pintarCapas(); pintarMarcadores(); return;
    }
    var none = e.target.closest("[data-capa-none]");
    if (none) {
      var idn = none.getAttribute("data-capa-none");
      if (idn === "botin") fuentesVisibles().forEach(function (mob) { delete activo["botin::" + mob.id]; });
      else itemsVisibles(idn).forEach(function (it) { delete activo[claveItem(idn, it)]; });
      pintarCapas(); pintarMarcadores();
    }
  });
  $("#mapa-capas").addEventListener("change", function (e) {
    var inp = e.target.closest("input[data-item]");
    if (!inp) return;
    var k = inp.getAttribute("data-item");
    if (inp.checked) activo[k] = true;
    else delete activo[k];
    pintarCapas();
    pintarMarcadores();
  });

  var q0 = param("q");
  if (q0) { q = q0; $("#mapa-q").value = q0; }

  loadJSON("data/mapa/fuentes.json?v=3").then(function (d) {
    indexarFuentes(d);
    if (mapaDatos && q) alBuscar();
  }).catch(function () {});
  loadJSON("data/mapa/botin.json").then(function (d) {
    indexarBotin(d);
    if (mapaDatos && q) alBuscar();
  }).catch(function () {});
  loadJSON("data/mascotas.json").then(function (d) {
    (d.mascotas || []).forEach(function (p) { FICHAS[p.id] = p; });
    if (mapaDatos) { pintarCapas(); pintarMarcadores(); }
  }).catch(function () {});
  loadJSON("data/mapa/indice.json").then(function (ix) {
    indice = ix;
    if (!(indice.mapas || []).some(function (m) { return m.slug === zona; })) zona = (indice.mapas[0] || {}).slug || "altgard";
    pintarSelect();
    return cargarZona(zona);
  }).catch(function () {
    $("#mapa-estado").textContent = t("mapa.error");
  });
})();
