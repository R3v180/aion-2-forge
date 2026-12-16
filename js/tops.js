// Tops comunitarios: carnets avistados en Espía (poder / iLvl).
var TOPS_REGIONES = ["eu", "naw", "nae", "la", "as"];
var TOPS_REGION_STORE = "oc:espia:region";

function poderFmtTop(n) {
  if (n == null || n === "") return "—";
  n = Number(n);
  if (!isFinite(n)) return "—";
  if (n >= 1000) return (Math.round(n / 100) / 10) + "K";
  return String(n);
}

function chipRazaTop(raza) {
  if (raza === "elyos") return '<span class="chip raza elyos">' + esc(t("espia.elyos")) + "</span>";
  if (raza === "asmodian") return '<span class="chip raza asmodian">' + esc(t("espia.asmodian")) + "</span>";
  return "";
}

function leerRegionTops() {
  var q = param("region");
  if (q && TOPS_REGIONES.indexOf(q) >= 0) return q;
  try {
    var s = localStorage.getItem(TOPS_REGION_STORE);
    if (s && TOPS_REGIONES.indexOf(s) >= 0) return s;
  } catch (e) {}
  return "eu";
}

function guardarRegionTops(r) {
  try { localStorage.setItem(TOPS_REGION_STORE, r); } catch (e) {}
}

function optsRegionTops(sel) {
  return TOPS_REGIONES.map(function (r) {
    return '<option value="' + r + '"' + (sel === r ? " selected" : "") + ">" +
      esc(t("region." + r)) + "</option>";
  }).join("");
}

function optsClaseTop(sel, regional) {
  return '<option value="">' + esc(t("espia.filtro_todas")) + "</option>" +
    clasesRanking(regional).map(function (c) {
      return '<option value="' + c.id + '"' + (sel === c.id ? " selected" : "") + ">" + esc(tr(c)) + "</option>";
    }).join("");
}

function optsServidorTop(lista, sel) {
  var h = '<option value="">' + esc(t("tops.elige_servidor")) + "</option>";
  (lista || []).forEach(function (s) {
    var marca = s.raza === "elyos" ? " · E" : (s.raza === "asmodian" ? " · A" : "");
    h += '<option value="' + esc(s.id) + '"' + (String(sel) === String(s.id) ? " selected" : "") + ">" +
      esc(s.nombre) + marca + "</option>";
  });
  return h;
}

function pintarCardTop(p, puesto) {
  var foto = /^https:\/\/(profileimg\.plaync\.com|assets\.playnccdn\.com)\//.test(p.imagen || "")
    ? '<img src="' + esc(p.imagen) + '" alt="" loading="lazy">' : '<span class="espia-sin-foto"></span>';
  var clase = p.clase ? claseInfo(p.clase) : null;
  var conocida = clase && CLASES_INFO.some(function (c) { return c.id === clase.id; });
  var emb = conocida
    ? '<img class="espia-clase" src="icons/clases/' + clase.id + '.webp" alt="" title="' + esc(tr(clase)) + '">'
    : "";
  var meta = [];
  if (clase || p.clase_nombre) meta.push(esc(clase ? tr(clase) : p.clase_nombre));
  meta.push(esc(t("juego.nv")) + " " + (p.nivel || "—"));
  if (p.region) meta.push(esc(String(p.region).toUpperCase()));
  var puestoNum = Number(puesto != null ? puesto : p.puesto) || 0;
  var medalla = puestoNum <= 3 ? " top-" + puestoNum : "";
  var href = enlaceFichaPublica(p, p.region);
  var accion = esc(t("tops.espia_build"));
  var ilvlTxt = textoIlvlPublico(p);
  return '<a class="tops-card raza-' + esc(p.raza || "x") + '" href="' + href + '" title="' + accion + '">' +
    '<div class="tops-puesto' + medalla + '">#' + puestoNum + "</div>" +

    '<div class="espia-foto">' + foto + emb + "</div>" +
    '<div class="espia-txt">' +
    '<div class="espia-top"><b>' + esc(p.nombre) + "</b>" + chipRazaTop(p.raza) + "</div>" +
    '<div class="espia-server">' + esc(p.servidor || "—") + "</div>" +
    '<div class="espia-meta">' + meta.join(" · ") + "</div>" +
    '<em class="tops-cta"><span class="boton-espia-ico" aria-hidden="true"></span>' + accion + " →</em>" +
    "</div>" +
    '<div class="espia-card-kpis">' +
    '<div class="espia-card-kpi"><span>' + esc(t("juego.poder")) + "</span><b>" + esc(poderFmtTop(p.poder)) + "</b></div>" +
    (ilvlTxt === "" ? "" : '<div class="espia-card-kpi"><span>' + esc(t("espia.ilvl")) + "</span><b>" +
      esc(ilvlTxt) + "</b></div>") +
    "</div></a>";
}

function notaBrawlerOrigen() {
  var notas = {
    es: "Global aún no tiene un ranking público de Luchador de nivel alto. Estos nombres son de Corea y Taiwán (shugo.gg), contrastados con la armería de NC. Su poder no es el de EU.",
    en: "Global has no public high-level Brawler ranking yet. These names are from Korea and Taiwan (shugo.gg), checked on the NC armory. Their combat power is not EU power.",
    fr: "Global n’a pas encore de classement public de Bagarreur de haut niveau. Ces noms viennent de Corée et de Taïwan (shugo.gg), vérifiés dans l’armurerie NC. Leur puissance n’est pas celle de l’EU.",
    de: "Global hat noch kein öffentliches High-Level-Ranking für den Raufbold. Diese Namen stammen aus Korea und Taiwan (shugo.gg) und sind mit der NC-Rüstkammer abgeglichen. Ihre Kraft ist nicht die der EU.",
    pt: "Global ainda não tem um ranking público de Lutador de nível alto. Estes nomes são da Coreia e de Taiwan (shugo.gg), conferidos na armaria da NC. O poder não é o da EU.",
    ru: "В Global ещё нет публичного рейтинга Бойца высокого уровня. Эти имена из Кореи и Тайваня (shugo.gg), сверены с арсеналом NC. Их мощь не сравнима с EU.",
    ko: "글로벌에는 아직 고레벨 권성 공개 랭킹이 없습니다. 이 이름은 한국·대만(shugo.gg)이며 NC 아머리에서 확인했습니다. 전투력은 EU와 비교하지 않습니다.",
    ja: "グローバルにはまだ高レベルのファイター公開ランキングがありません。これらは韓国・台湾（shugo.gg）の名前で、NCのアーモリーと照合済みです。戦闘力はEUのものではありません。"
  };
  return notas[typeof IDIOMA !== "undefined" ? IDIOMA : "es"] || notas.es;
}

function htmlTopsKrtw(data) {
  var extra = (data && data.lista_krtw) || [];
  if (!extra.length) return "";
  return '<p class="suave tops-aviso">' + esc(notaBrawlerOrigen()) + "</p>" +
    '<div class="tops-res">' + extra.map(function (p, i) {
      return pintarCardTop(p, i + 1);
    }).join("") + "</div>";
}

function pintarListaTops(caja, data, claseFiltro, region, regional) {
  var lista = (data && data.lista) || [];
  if (!lista.length && (!data || !data.por_clase)) {
    caja.innerHTML = '<p class="suave">' + esc(t("tops.vacio")) + "</p>";
    return;
  }

  // Si hay filtro por clase específica, pintamos la lista directa de esa clase
  if (claseFiltro || !data.por_clase) {
    var krtw = claseFiltro === "brawler" ? htmlTopsKrtw(data) : "";
    var local = "";
    if (lista.length) {
      local = '<div class="tops-res">' + lista.map(function (p) {
        return pintarCardTop(p);
      }).join("") + "</div>";
      if (krtw) local = "<h2>" + esc(t("region." + region)) + "</h2>" + local;
    } else if (!krtw) {
      local = '<p class="suave">' + esc(t("tops.vacio")) + "</p>";
    }
    caja.innerHTML = krtw + local;
    return;
  }

  // Vista estructurada: 1) Top 10 General + 2) Top 4 por clase
  var general = (data.general && data.general.length) ? data.general : lista.slice(0, 10);
  var porClase = data.por_clase || {};
  var nombreRegion = (regional ? "" : "Global / ") + esc(t("region." + region));

  var html = "";

  // 1. Top 10 General
  if (general.length) {
    html += '<section class="tops-bloque tops-bloque-general">' +
      '<div class="tops-bloque-cab">' +
      '<div class="tops-bloque-txt">' +
      '<span class="antetitulo">' + esc(t("tops.sec_general_antetitulo")) + "</span>" +
      "<h2>🏆 " + esc(t("tops.sec_top_general")) + " · " + nombreRegion + "</h2>" +
      '<p class="suave">' + esc(t("tops.sec_top_general_sub")) + "</p>" +
      "</div>" +
      "</div>" +
      '<div class="tops-res tops-res-general">' +
      general.map(function (p, idx) { return pintarCardTop(p, idx + 1); }).join("") +
      "</div>" +
      "</section>";
  }

  // 2. Top 4 por clase
  html += '<section class="tops-bloque tops-bloque-clases">' +
    '<div class="tops-bloque-cab">' +
    '<div class="tops-bloque-txt">' +
    '<span class="antetitulo">' + esc(t("tops.sec_clases_antetitulo")) + "</span>" +
    "<h2>⚔️ " + esc(t("tops.sec_top_clases")) + " · " + nombreRegion + "</h2>" +
    '<p class="suave">' + esc(t("tops.sec_top_clases_sub")) + "</p>" +
    "</div>" +
    "</div>" +
    '<div class="tops-clases-rejilla">';

  clasesRanking(regional).forEach(function (c) {
    var pjs = porClase[c.id] || [];
    if (!pjs.length) return;
    html += '<div class="tops-clase-grupo">' +
      '<div class="tops-clase-cab">' +
      (c.rol ? '<img class="tops-clase-ico" src="icons/clases/' + c.id + '.webp" alt="">' : "") +
      "<div>" +
      "<h3>" + esc(tr(c)) + "</h3>" +
      (c.rol ? '<small class="suave">' + esc(tr(c.rol) || "") + "</small>" : "") +
      (c.id === "brawler" && data.brawler_krtw ? '<p class="suave">' + esc(notaBrawlerOrigen()) + "</p>" : "") +
      "</div>" +
      "</div>" +
      '<div class="tops-res tops-res-clase">' +
      pjs.map(function (p, idx) { return pintarCardTop(p, idx + 1); }).join("") +
      "</div>" +
      "</div>";
  });

  html += "</div></section>";

  caja.innerHTML = html;
}


function paginaTops() {
  var main = $("#main");
  var regional = consultarRankingRegional();
  var regionActiva = regional ? regional.region : leerRegionTops();
  cabecera("tops").then(function () {
    var nombreRegion = regional ? esc(t("region." + regionActiva)) : "Global";
    var enlaceEspia = regional ? "espia.html?region=" + regionActiva + "&amp;" : "espia.html?";
    main.innerHTML = '<section class="cabeza-seccion tops-cabeza"><span class="antetitulo">' + esc(t("tops.antetitulo")) +
      "</span><h1>" + esc(t("tops.titulo")) + " · " + nombreRegion + '</h1><p class="suave">' +
      esc(regional ? regional.descripcion : t("tops.sub")) + "</p></section>" +
      navegacionRankings(false, regional && regional.region) +
      '<form class="tops-filtros" id="tops-form">' +
      '<label><span>' + esc(t("espia.region")) + '</span><select name="region" id="tops-region">' +
      (regional ? '<option value="' + regionActiva + '">' + nombreRegion + '</option>' : optsRegionTops(regionActiva)) + "</select></label>" +
      '<label><span>' + esc(t("tops.ambito")) + '</span><select name="ambito" id="tops-ambito">' +
      '<option value="all">' + esc(t("tops.ambito_all")) + "</option>" +
      '<option value="elyos">' + esc(t("tops.ambito_elyos")) + "</option>" +
      '<option value="asmodian">' + esc(t("tops.ambito_asmodian")) + "</option>" +
      '<option value="server">' + esc(t("tops.ambito_server")) + "</option>" +
      "</select></label>" +
      '<label id="tops-server-wrap" hidden><span>' + esc(t("espia.servidor")) + "</span>" +
      '<select name="server" id="tops-server"><option value="">...</option></select></label>' +
      '<label><span>' + esc(t("espia.clase")) + '</span><select name="clase" id="tops-clase">' + optsClaseTop("", regional) + "</select></label>" +
      '<label><span>' + esc(t("tops.orden")) + '</span><select name="orden" id="tops-orden">' +
      '<option value="poder">' + esc(t("tops.orden_poder")) + "</option>" +
      (regional ? "" : '<option value="ilvl">' + esc(t("tops.orden_ilvl")) + "</option>") +
      "</select></label>" +
      '<button class="boton oro" type="submit">' + esc(t("tops.ver")) + "</button>" +
      "</form>" +
      '<p class="suave tops-aviso">' + (regional ? regional.nota : esc(t("tops.aviso"))) + "</p>" +
      '<p class="suave" id="tops-estado"></p>' +
      '<div id="tops-res" class="tops-contenedor"></div>' +
      '<p class="suave tops-pie"><a href="' + enlaceEspia + 'lang=' + encodeURIComponent(IDIOMA) + '">' + esc(t("tops.ir_espia")) + "</a></p>";


    var form = $("#tops-form"), ambito = $("#tops-ambito"), wrapSrv = $("#tops-server-wrap"), selSrv = $("#tops-server");
    var selRegion = $("#tops-region");

    function syncServer() {
      wrapSrv.hidden = ambito.value !== "server";
    }
    ambito.addEventListener("change", syncServer);
    syncServer();

    function cargarServidores(region) {
      if (!selSrv) return;
      if (regional) {
        selSrv.innerHTML = optsServidorTop(regional.servidores, "");
        return;
      }
      selSrv.innerHTML = '<option value="">...</option>';
      api("GET", "/api/juego/servidores?region=" + encodeURIComponent(region)).then(function (data) {
        var lista = Array.isArray(data) ? data : (data.lista || []);
        selSrv.innerHTML = optsServidorTop(lista, "");
      }).catch(function () {});
    }

    cargarServidores(regionActiva);
    selRegion.addEventListener("change", function () {
      regionActiva = this.value || "eu";
      if (!regional) guardarRegionTops(regionActiva);
      cargarServidores(regionActiva);
    });

    function cargar() {
      var estado = $("#tops-estado"), caja = $("#tops-res");
      var p = new URLSearchParams();
      regionActiva = (selRegion || {}).value || "eu";
      if (!regional) guardarRegionTops(regionActiva);
      p.set("region", regionActiva);
      p.set("ambito", ambito.value || "all");
      p.set("orden", ($("#tops-orden") || {}).value || "poder");
      var clase = ($("#tops-clase") || {}).value;
      if (clase) p.set("clase", clase);
      if (ambito.value === "server") {
        var sid = (selSrv || {}).value;
        if (!sid) {
          estado.textContent = t("tops.elige_servidor");
          caja.innerHTML = "";
          return;
        }
        p.set("server", sid);
      }
      p.set("limit", "50");
      estado.textContent = t("tops.cargando");
      caja.innerHTML = "";
      var consulta = regional ? Promise.resolve(filtrarTopsRegional(regional, p)) :
        api("GET", "/api/tops?" + p.toString());
      consulta.then(function (data) {
        var lista = (data && data.lista) || [];
        var nKrtw = (data.lista_krtw || []).length;
        estado.textContent = t("tops.resultado")
          .replace("{n}", String(lista.length + nKrtw))
          .replace("{total}", String((data.total || 0) + (data.total_krtw || nKrtw)));
        pintarListaTops(caja, data, clase, p.get("region"), regional);
      }).catch(function (er) {

        estado.textContent = textoError(er);
      });
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      cargar();
    });
    if (regional) {
      var claseInicial = param("clase");
      if (claseInicial && regional.lista.some(function (p) { return p.clase === claseInicial; })) {
        $("#tops-clase").value = claseInicial;
      }
      var servidorInicial = param("server");
      if (regional.servidores.some(function (s) { return s.id === servidorInicial; })) {
        ambito.value = "server";
        selSrv.value = servidorInicial;
        syncServer();
      }
    }
    cargar();
  });
}

function filtrarTopsRegional(regional, params) {
  var clase = params.get("clase"), ambito = params.get("ambito"), servidor = params.get("server");
  var lista = regional.lista.filter(function (p) {
    return (!clase || clase === p.clase) && (ambito === "all" ||
      (ambito === "server" ? p.servidor === servidor : p.raza === ambito));
  }).map(function (p, i) {
    return Object.assign({}, p, { puesto: i + 1 });
  });
  var porClase = {};
  lista.forEach(function (p) {
    if (!porClase[p.clase]) porClase[p.clase] = [];
    if (porClase[p.clase].length < 4) porClase[p.clase].push(p);
  });
  return { lista: lista, total: lista.length, general: lista.slice(0, 10), por_clase: lista.length && porClase };
}
