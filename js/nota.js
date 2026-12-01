/* Líneas de soul bind que llevan los mejores de la clase, contra las de un personaje. */
(function () {
  var REGIONES = ["eu", "naw", "nae", "la", "as"];
  var ORDEN = ["MainHand", "SubHand", "Helmet", "Shoulder", "Torso", "Pants", "Gloves", "Boots", "Cape", "Necklace", "Earring1", "Earring2", "Ring1", "Ring2", "Bracelet1", "Bracelet2"];
  var GRUPO = { Earring1: "Earring", Earring2: "Earring", Ring1: "Ring", Ring2: "Ring", Bracelet1: "Bracelet", Bracelet2: "Bracelet" };
  var SLOT = {
    MainHand: { es: "Arma", en: "Weapon", fr: "Arme", de: "Waffe", pt: "Arma", ru: "Оружие", ko: "무기", ja: "武器" },
    SubHand: { es: "Auxiliar", en: "Off-hand", fr: "Main secondaire", de: "Nebenhand", pt: "Auxiliar", ru: "Вторая рука", ko: "보조", ja: "補助" },
    Helmet: { es: "Yelmo", en: "Helm", fr: "Heaume", de: "Helm", pt: "Elmo", ru: "Шлем", ko: "투구", ja: "兜" },
    Shoulder: { es: "Hombreras", en: "Pauldrons", fr: "Épaulières", de: "Schultern", pt: "Ombreiras", ru: "Наплечники", ko: "어깨", ja: "肩" },
    Torso: { es: "Pecho", en: "Chest", fr: "Torse", de: "Brust", pt: "Peito", ru: "Нагрудник", ko: "갑옷", ja: "胴" },
    Pants: { es: "Piernas", en: "Legs", fr: "Jambes", de: "Beine", pt: "Pernas", ru: "Поножи", ko: "바지", ja: "脚" },
    Gloves: { es: "Guantes", en: "Gloves", fr: "Gants", de: "Handschuhe", pt: "Luvas", ru: "Перчатки", ko: "장갑", ja: "手袋" },
    Boots: { es: "Botas", en: "Boots", fr: "Bottes", de: "Stiefel", pt: "Botas", ru: "Сапоги", ko: "장화", ja: "靴" },
    Cape: { es: "Capa", en: "Cloak", fr: "Cape", de: "Umhang", pt: "Capa", ru: "Плащ", ko: "망토", ja: "マント" },
    Necklace: { es: "Collar", en: "Necklace", fr: "Collier", de: "Halskette", pt: "Colar", ru: "Ожерелье", ko: "목걸이", ja: "ネックレス" },
    Earring: { es: "Pendiente", en: "Earring", fr: "Boucle", de: "Ohrring", pt: "Brinco", ru: "Серьга", ko: "귀걸이", ja: "イヤリング" },
    Ring: { es: "Anillo", en: "Ring", fr: "Anneau", de: "Ring", pt: "Anel", ru: "Кольцо", ko: "반지", ja: "指輪" },
    Bracelet: { es: "Brazalete", en: "Bracelet", fr: "Bracelet", de: "Armreif", pt: "Bracelete", ru: "Браслет", ko: "팔찌", ja: "腕輪" }
  };
  var tabla = null;
  var stats = null;

  function grupo(slot) { return GRUPO[slot] || slot; }
  function nombreSlot(slot) {
    var n = SLOT[grupo(slot)] || SLOT[slot];
    return n ? (n[IDIOMA] || n.es) : slot;
  }
  function nombreStat(id) {
    var e = stats && stats[id];
    return e ? (e[IDIOMA] || e.es || e.en || id) : id;
  }
  function valorDe(id, v) {
    var e = stats && stats[id];
    var txt = e && e.pct ? numFmt(v / 100) + "%" : numFmt(v);
    return (v >= 0 ? "+" : "") + txt;
  }
  function re(s, mapa) {
    return String(s).replace(/\{(\w+)\}/g, function (_, k) { return mapa[k] == null ? "" : mapa[k]; });
  }
  function out(html) { $("#nota-out").innerHTML = html; }

  function linea(ln, tengo) {
    var cls = tengo ? "si" : "no";
    var val = tengo ? valorDe(ln.id, tengo) : t("nota.falta");
    return '<div class="nota-linea ' + cls + '"><span class="nom">' + esc(nombreStat(ln.id)) +
      '</span><span class="val">' + esc(val) + '</span><span class="nota-barra"><i style="width:' + ln.p + '%"></i></span></div>';
  }

  function render(pj) {
    var ficha = pj.ficha || {};
    var clase = pj.clase;
    var pack = tabla.clases[clase];
    var info = claseInfo(clase);
    var claseNom = info ? tr(info) : clase;
    var cabeza = "<h2>" + esc(pj.nombre) + "</h2><p class=\"suave\">" + esc(claseNom) +
      " · " + esc(t("juego.nv")) + " " + (pj.nivel || "—") + " · " + esc(pj.servidor || "") +
      (pj.poder ? " · " + esc(numFmt(pj.poder)) : "") + "</p>";
    if (!pack) {
      out(cabeza + '<p class="nota-aviso">' + esc(t("nota.sin_clase")) + "</p>");
      return;
    }
    var porSlot = {};
    (ficha.equipo || []).forEach(function (p) { porSlot[p.slot] = p; });
    var faltan = [];
    var cards = ORDEN.filter(function (slot) { return porSlot[slot]; }).map(function (slot) {
      var pieza = porSlot[slot];
      var ideal = pack[grupo(slot)] || [];
      var llevo = {};
      (pieza && pieza.sub || []).forEach(function (par) { if (par && par[0]) llevo[par[0]] = par[1]; });
      var importantes = ideal.filter(function (ln) { return ln.p >= 80; });
      var otras = ideal.filter(function (ln) { return ln.p < 80; });
      var ok = 0;
      importantes.forEach(function (ln) {
        if (llevo[ln.id] != null) ok += 1;
        else faltan.push(nombreSlot(slot) + " · " + nombreStat(ln.id));
      });
      var nombre = pieza ? (pieza.nombre_es || pieza.nombre || "") : "";
      var extra = "";
      if (pieza && pieza.encantamiento) extra += " +" + pieza.encantamiento;
      if (pieza && pieza.alma) extra += " · " + re(t("nota.vinculo"), { n: pieza.alma });
      var cuerpo = importantes.map(function (ln) { return linea(ln, llevo[ln.id]); }).join("");
      if (pieza && !(pieza.sub || []).length) {
        cuerpo = '<p class="pieza">' + esc(t("nota.sin_lineas")) + "</p>" + cuerpo;
      }
      var det = otras.length
        ? '<details class="nota-otras"><summary>' + esc(re(t("nota.otras"), { n: otras.length })) + "</summary>" +
          otras.map(function (ln) { return linea(ln, llevo[ln.id]); }).join("") + "</details>"
        : "";
      var aviso = pieza && pieza.alma && pieza.alma < 100
        ? '<p class="pieza">' + esc(t("nota.vinculo_parcial")) + "</p>" : "";
      return '<article class="nota-card"><header><b>' + esc(nombreSlot(slot)) + "</b><span>" +
        esc(re(t("nota.cobertura"), { ok: ok, n: importantes.length })) + "</span></header>" +
        '<p class="pieza">' + esc(nombre + extra) + "</p>" + cuerpo + det + aviso + "</article>";
    }).join("");
    var resumen = faltan.length
      ? "<b>" + esc(re(t("nota.faltan_titulo"), { n: faltan.length })) + "</b><ul class=\"nota-faltan\">" +
        faltan.slice(0, 8).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>"
      : "<b>" + esc(t("nota.ok_resumen")) + "</b>";
    var muestra = re(t("nota.muestra"), { fecha: tabla.fecha, n: numFmt(tabla.muestra[clase] || 0), clase: claseNom });
    out(cabeza + '<div class="nota-resumen">' + resumen + "<p class=\"suave\">" + esc(muestra) + "</p></div>" +
      '<div class="nota-grid">' + cards + "</div>" +
      '<p class="nota-fuente suave">' + esc(t("nota.fuente")) + ' <a href="' + esc(tabla.fuente) + '" rel="noopener">' + esc(tabla.fuente) + "</a></p>");
  }

  function cargar(cid, server, region) {
    out('<p class="suave">' + esc(t("nota.leyendo")) + "</p>");
    var q = "cid=" + encodeURIComponent(cid) + "&server=" + encodeURIComponent(server) + "&region=" + encodeURIComponent(region || "eu");
    api("GET", "/api/juego/ficha?" + q).then(render).catch(function (e) {
      out('<p class="error">' + esc(textoError(e)) + "</p>");
    });
  }

  function buscar(region) {
    var q = $("#nota-q").value.trim();
    if (q.length < 2) { out('<p class="suave">' + esc(t("nota.corto")) + "</p>"); return; }
    out('<p class="suave">' + esc(t("comun.cargando")) + "</p>");
    api("GET", "/api/juego/buscar?q=" + encodeURIComponent(q) + "&region=" + encodeURIComponent(region) + "&size=12")
      .then(function (data) {
        var lista = data.lista || data || [];
        if (!lista.length) { out('<p class="suave">' + esc(t("nota.vacio")) + "</p>"); return; }
        out('<div class="campo-bloque">' + lista.map(function (p) {
          var info = p.clase ? claseInfo(p.clase) : null;
          var href = "nota.html?cid=" + encodeURIComponent(p.character_id) + "&server=" + encodeURIComponent(p.server_id) +
            "&region=" + encodeURIComponent(p.region || region);
          var meta = (info ? tr(info) + " · " : "") + t("juego.nv") + " " + (p.nivel || "—") + " · " + (p.servidor || "");
          return '<a class="campo-fila" href="' + href + '"><b>' + esc(p.nombre) + "</b><small>" + esc(meta) +
            '</small><span class="campo-ir">' + esc(t("nota.leyendo")) + "</span></a>";
        }).join("") + "</div>");
      }).catch(function (e) { out('<p class="error">' + esc(textoError(e)) + "</p>"); });
  }

  window.OC_NOTA = { render: render };

  cabecera("nota");
  document.title = t("ht.nota.titulo") + " · Aion 2 Forge";
  var meta = document.querySelector('meta[name="description"]');
  if (meta) meta.setAttribute("content", t("nota.sub"));
  traducirPagina();
  var region = param("region") || "eu";
  if (REGIONES.indexOf(region) < 0) region = "eu";
  var sel = $("#nota-region");
  sel.innerHTML = REGIONES.map(function (r) {
    return '<option value="' + r + '"' + (r === region ? " selected" : "") + ">" + esc(t("region." + r)) + "</option>";
  }).join("");
  $("#nota-q").placeholder = t("nota.ph");
  $("#nota-form").addEventListener("submit", function (e) {
    e.preventDefault();
    history.replaceState(null, "", "nota.html?region=" + encodeURIComponent(sel.value));
    buscar(sel.value);
  });
  Promise.all([
    fetch("data/nota-equipo.json?v=1").then(function (r) { return r.json(); }),
    fetch("data/estadisticas.json").then(function (r) { return r.json(); })
  ]).then(function (par) {
    tabla = par[0];
    stats = par[1];
    var cid = param("cid"), server = param("server");
    if (cid && server) cargar(cid, server, sel.value);
    else out('<p class="suave">' + esc(t("nota.corto")) + "</p>");
  }).catch(function () {
    out('<p class="error">' + esc(t("campo.error")) + "</p>");
  });
})();
