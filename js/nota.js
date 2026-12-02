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
  var adicionales = {};
  var catalogos = {};
  var ARMAS = { gladiator: "greatsword", templar: "sword", assassin: "dagger", ranger: "bow",
    sorcerer: "magicbook", spiritmaster: "orb", cleric: "mace", chanter: "staff" };
  var TEXTOS_TARJETA = {
    es: ["Tus atributos", "Atributos recomendados", "Uso entre los tops", "Comparar", "Ver mi pieza", "Buscar primero", "No hay referencia para este hueco."],
    en: ["Your current lines","Target lines for your class","Usage among top players","Compare","View my item","Look for first","No reference for this slot."],
    fr: ["Tes lignes actuelles","Lignes cibles pour ta classe","Usage chez les meilleurs","Comparer","Voir mon objet","À chercher en premier","Aucune référence pour cet emplacement."],
    de: ["Deine aktuellen Werte","Zielwerte für deine Klasse","Bei Top-Spielern","Vergleichen","Mein Ausrüstungsteil","Zuerst suchen","Keine Referenz für diesen Platz."],
    pt: ["As tuas linhas atuais","Linhas alvo para a tua classe","Uso entre os melhores","Comparar","Ver a minha peça","Procurar primeiro","Sem referência para este encaixe."],
    ru: ["Твои текущие параметры","Целевые параметры класса","Частота у лучших игроков","Сравнить","Мой предмет","Искать в первую очередь","Нет данных для этой ячейки."],
    ko: ["현재 옵션","직업 추천 옵션","상위 유저 채택률","비교","내 장비 보기","우선 추천","이 부위의 참고 자료가 없습니다."],
    ja: ["現在のオプション","クラスの目標オプション","上位プレイヤーの採用率","比較","装備を表示","優先して狙う","この部位の参考データはありません。"]
  };

  function grupo(slot) { return GRUPO[slot] || slot; }
  function nombreSlot(slot) {
    var n = SLOT[grupo(slot)] || SLOT[slot];
    return n ? (n[IDIOMA] || n.es) : slot;
  }
  function nombreStat(id) {
    if (IDIOMA === "es" && id === "combatspeed") return "Velocidad de combate";
    if (IDIOMA === "es" && id === "perfect") return "Probabilidad perfecta";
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
  function aviso(texto) {
    var nodo = $("#nota-estado");
    if (!nodo) return;
    nodo.hidden = !texto;
    nodo.textContent = texto || "";
  }
  function enlaceOtro(visible) {
    var nodo = $("#nota-otra");
    if (nodo) nodo.hidden = !visible;
  }

  var HUECOS = ["MainHand", "SubHand", "Helmet", "Shoulder", "Torso", "Pants", "Gloves", "Boots", "Cape", "Necklace", "Earring", "Ring", "Bracelet"];
  var claseVista = "gladiator";

  function pintarReferencia(clase) {
    var pack = tabla && tabla.clases && tabla.clases[clase];
    if (!pack) return;
    claseVista = clase;
    var info = claseInfo(clase);
    var claseNom = info ? tr(info) : clase;
    var textos = TEXTOS_TARJETA[IDIOMA] || TEXTOS_TARJETA.en;
    var muestra = re(t("nota.muestra"), { fecha: tabla.fecha, n: numFmt(tabla.muestra[clase] || 0), clase: claseNom });
    var clases = CLASES_INFO.map(function (c) {
      if (!tabla.clases[c.id]) return "";
      var pulsada = c.id === clase;
      return '<button type="button" class="nota-clase' + (pulsada ? " activo" : "") + '" data-clase="' + c.id + '"' +
        (pulsada ? ' aria-pressed="true"' : ' aria-pressed="false"') + '>' +
        '<img src="icons/clases/' + c.id + '.webp" alt="">' +
        "<span>" + esc(tr(c)) + "</span></button>";
    }).join("");
    var cards = HUECOS.filter(function (slot) { return pack[slot] && pack[slot].length; }).map(function (slot) {
      var lineas = pack[slot].slice(0, 4).map(function (ln) {
        return "<li><span>" + esc(nombreStat(ln.id)) + "</span><strong>" + ln.p + "%</strong>" + barra(ln.p) + "</li>";
      }).join("");
      return '<article class="nota-tarjeta nota-referencia"><header class="nota-pieza"><div><span class="nota-hueco">' +
        esc(nombreSlot(slot)) + "</span><h3>" + esc(textos[2]) + "</h3></div></header>" +
        '<div class="nota-caras"><section class="nota-cara"><ul>' + lineas + "</ul></section></div></article>";
    }).join("");
    var fuente = tabla.fuente && /^https:\/\//.test(tabla.fuente)
      ? ' <a href="' + esc(tabla.fuente) + '">kisk</a>' : "";
    var frase = t("nota.fuente").split(/[.。]\s*/)[0];
    out('<div class="nota-clases">' + clases + '</div><p class="nota-muestra">' + esc(muestra) +
      '</p><div class="nota-equipo">' + cards + '</div><p class="nota-fuente suave">' + esc(frase) + "." + fuente + "</p>");
    enlaceOtro(false);
    $("#nota-out").querySelectorAll(".nota-clase").forEach(function (boton) {
      boton.addEventListener("click", function () { pintarReferencia(boton.getAttribute("data-clase")); });
    });
  }

  function valorSinSigno(id, v) {
    return valorDe(id, v).replace(/^\+/, "");
  }

  function barra(pct) {
    return Number.isFinite(pct)
      ? '<span class="nota-medidor" aria-hidden="true"><i style="width:' + Math.min(Math.max(pct, 0), 100) + '%"></i></span>' : "";
  }

  function lineaActual(nombre, valor, maximo, uso, proporcion) {
    return '<li><span>' + esc(nombre) + ' <b class="nota-valor">' + esc(valor) +
      (maximo ? ' <small>/ ' + esc(maximo) + '</small>' : "") + '</b></span><strong>' +
      (uso == null ? "–" : uso + "%") + '</strong>' + barra(proporcion) + '</li>';
  }

  function lineaObjetivo(ln, tengo) {
    return '<li class="' + (tengo ? "coincide" : "pendiente") + '"><span class="nota-marca" aria-hidden="true">' +
      (tengo ? "✓" : "○") + '</span><span class="nota-lector">' + esc(t(tengo ? "nota.tiene" : "nota.falta")) +
      '</span><span>' + esc(ln.nombre) + (ln.valor ? ' <b class="nota-valor">' + esc(ln.valor) + '</b>' : "") +
      '</span><strong>' + ln.p + '%</strong>' + barra(ln.p) + '</li>';
  }

  function recomendado(referencia, extra, habilidades) {
    var nombre = Object.fromEntries(habilidades.map(function (hab) { return [hab.id, hab]; }));
    var objetivos = referencia.slice(0, 4).map(function (ln) {
      var tope = extra.objetivo && extra.objetivo[ln.id];
      return { id: ln.id, nombre: nombreStat(ln.id), p: ln.p, valor: tope && valorSinSigno(ln.id, tope) };
    });
    (extra.habilidades || []).filter(function (ln) { return ln.nivel; }).forEach(function (ln) {
      var hab = nombre[ln.id];
      var local = IDIOMA === "es" ? ln.es : (hab && (hab.nombre || hab.nombre_es)) || ln.en;
      objetivos.push({ id: ln.id, nombre: local, p: ln.p, valor: "+" + ln.nivel, habilidad: true });
    });
    return objetivos.sort(function (a, b) { return b.p - a.p; });
  }

  function tarjeta(pieza, slot, referencia, extra, catalogo, textos, prioridades) {
    var nombre = (IDIOMA === "es" && pieza.nombre_es) || pieza.nombre || pieza.nombre_es || nombreSlot(slot);
    var llevo = Object.fromEntries((pieza.sub || []).filter(function (par) { return par && par[0]; }));
    var habilidades = pieza.habilidades || [];
    var llevoHab = new Set(habilidades.map(function (hab) { return String(hab.id); }));
    var maximos = Object.fromEntries(((catalogo && catalogo.sub) || []).map(function (rango) { return [rango[0], rango[2]]; }));
    var uso = Object.fromEntries(referencia.concat(extra.habilidades || []).map(function (ln) { return [ln.id, ln.p]; }));
    var actuales = Object.keys(llevo).map(function (id) {
      var maximo = maximos[id] >= llevo[id] && maximos[id] > 0 ? maximos[id] : null;
      return lineaActual(nombreStat(id), valorSinSigno(id, llevo[id]), maximo && valorSinSigno(id, maximo),
        uso[id], maximo ? llevo[id] * 100 / maximo : null);
    }).concat(habilidades.map(function (hab) {
      var habilidad = (IDIOMA === "es" && hab.nombre_es) || hab.nombre || hab.nombre_es || hab.id;
      return lineaActual(habilidad, "+" + numFmt(hab.nivel), null, uso[hab.id], null);
    }));
    var objetivos = recomendado(referencia, extra, habilidades);
    function tengo(ln) { return ln.habilidad ? llevoHab.has(ln.id) : llevo[ln.id] != null; }
    var ok = objetivos.filter(tengo).length;
    var primera = objetivos.find(function (ln) { return !tengo(ln); });
    var comparar = actuales.length > 0 && objetivos.length > 0;
    if (comparar && primera) prioridades.push({ slot: slot, linea: primera });
    var id = "nota-objetivo-" + slot;
    var icono = /^https:\/\/(assets\.playnccdn\.com|cdn\.questlog\.gg)\//i.test(pieza.icono || "")
      ? '<img src="' + esc(pieza.icono) + '" alt="" loading="lazy" decoding="async" width="60" height="60">' : "";
    var vinculo = pieza.alma ? re(t("nota.vinculo"), { n: pieza.alma }) : "";
    var coincidencias = re(t("nota.cobertura"), { ok: ok, n: objetivos.length });
    var pie = comparar ? '<button class="nota-comparar" type="button" aria-expanded="false" aria-controls="' + id + '">' +
      '<span>' + esc(textos[3]) + '</span><strong class="nota-cuenta">' + esc(coincidencias) +
      '</strong><span aria-hidden="true">⇄</span></button>' : "";

    return '<article class="nota-tarjeta"><header class="nota-pieza"><span class="nota-icono" aria-hidden="true">' +
      '<span>◇</span>' + icono + '</span><div><span class="nota-hueco">' + esc(nombreSlot(slot)) +
      '</span><h3>' + esc(nombre) + '</h3>' + (vinculo ? '<small>' + esc(vinculo) + '</small>' : "") +
      '</div>' + (pieza.encantamiento ? '<span class="nota-encanto">+' + esc(numFmt(pieza.encantamiento)) + '</span>' : "") +
      '</header><div class="nota-caras"><section class="nota-cara nota-actual" aria-hidden="false"><h4>' + esc(textos[0]) +
      '</h4>' + (actuales.length ? '<p class="nota-frecuencia">' + esc(textos[2]) + '</p><ul>' + actuales.join("") + '</ul>' :
        '<p>' + esc(t("nota.sin_lineas")) + '</p>') +
      (actuales.length && !objetivos.length ? '<p>' + esc(textos[6]) + '</p>' : "") +
      '</section>' + (comparar ? '<section id="' + id + '" class="nota-cara nota-objetivo" aria-hidden="true"><h4>' +
      esc(textos[1]) + '</h4><p class="nota-frecuencia">' + esc(textos[2]) + '</p><ul>' + objetivos.map(function (ln) {
        return lineaObjetivo(ln, tengo(ln));
      }).join("") + '</ul>' +
      (primera ? '<p class="nota-prioridad"><strong>' + esc(textos[5]) + '</strong> ' + esc(primera.nombre) + ' · ' + primera.p + '%</p>' : "") +
      '</section>' : "") + '</div>' + pie + '</article>';
  }

  function activarTarjetas(textos) {
    $("#nota-out").querySelectorAll(".nota-tarjeta").forEach(function (card) {
      var imagen = card.querySelector("img");
      if (imagen) {
        imagen.addEventListener("error", function () { imagen.hidden = true; });
        if (imagen.complete && !imagen.naturalWidth) imagen.hidden = true;
      }
      var boton = card.querySelector(".nota-comparar");
      if (!boton) return;
      var actual = card.querySelector(".nota-actual");
      var objetivo = card.querySelector(".nota-objetivo");
      var fija = false;
      function mostrar(abierta) {
        card.classList.toggle("comparando", abierta);
        boton.setAttribute("aria-expanded", abierta);
        actual.setAttribute("aria-hidden", abierta);
        objetivo.setAttribute("aria-hidden", !abierta);
        boton.firstElementChild.textContent = textos[abierta ? 4 : 3];
      }
      card.addEventListener("pointerenter", function (e) {
        if (e.pointerType === "mouse") mostrar(true);
      });
      card.addEventListener("pointerleave", function (e) {
        if (e.pointerType === "mouse") mostrar(fija);
      });
      card.addEventListener("click", function () {
        fija = boton.getAttribute("aria-expanded") === "false";
        mostrar(fija);
      });
      card.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && boton.getAttribute("aria-expanded") === "true") {
          fija = false;
          mostrar(false);
          e.stopPropagation();
        }
      });
    });
  }

  function categoria(slot, clase) {
    if (slot === "MainHand") return ARMAS[clase];
    return slot === "SubHand" ? "guarder" : grupo(slot).toLowerCase();
  }

  function cargarCatalogos(pj) {
    var categorias = new Set((pj.ficha && pj.ficha.equipo || []).filter(function (pieza) {
      return ORDEN.indexOf(pieza.slot) >= 0;
    }).map(function (pieza) { return categoria(pieza.slot, pj.clase); }));
    return Promise.all(Array.from(categorias).filter(Boolean).map(function (sub) {
      if (!catalogos[sub]) {
        catalogos[sub] = fetch("data/equipo/" + sub + ".json").then(function (r) {
          return r.ok ? r.json() : [];
        }).then(function (piezas) {
          return Object.fromEntries(piezas.map(function (p) { return [p.id, p]; }));
        }).catch(function () { return {}; });
      }
      return catalogos[sub].then(function (piezas) { return [sub, piezas]; });
    })).then(function (datos) { render(pj, Object.fromEntries(datos)); });
  }

  function render(pj, catalogo) {
    var ficha = pj.ficha || {};
    var clase = pj.clase;
    var pack = tabla.clases[clase];
    var info = claseInfo(clase);
    var claseNom = info ? tr(info) : clase;
    var cabeza = "<h2>" + esc(pj.nombre) + "</h2><p class=\"suave\">" + esc(claseNom) +
      " · " + esc(t("juego.nv")) + " " + (pj.nivel || "—") + " · " + esc(pj.servidor || "") +
      (pj.poder ? " · " + esc(numFmt(pj.poder)) : "") + "</p>";
    if (!pack) {
      enlaceOtro(true);
      out(cabeza + '<p class="nota-aviso">' + esc(t("nota.sin_clase")) + "</p>");
      return;
    }
    var porSlot = {};
    (ficha.equipo || []).forEach(function (p) { porSlot[p.slot] = p; });
    var textos = TEXTOS_TARJETA[IDIOMA] || TEXTOS_TARJETA.en;
    var prioridades = [];
    var complementos = adicionales[clase] || {};
    var cards = ORDEN.filter(function (slot) { return porSlot[slot]; }).map(function (slot) {
      var sub = catalogo && catalogo[categoria(slot, clase)];
      return tarjeta(porSlot[slot], slot, pack[grupo(slot)] || [], complementos[grupo(slot)] || {},
        sub && sub[porSlot[slot].id], textos, prioridades);
    }).join("");
    var muestra = re(t("nota.muestra"), { fecha: tabla.fecha, n: numFmt(tabla.muestra[clase] || 0), clase: claseNom });
    var resumen = prioridades.length ? '<details class="nota-mejoras"><summary>' + esc(t("nota.prioridades")) + '</summary><ul>' +
      prioridades.sort(function (a, b) { return b.linea.p - a.linea.p; }).map(function (p) {
        return '<li><b>' + esc(nombreSlot(p.slot)) + '</b> · ' + esc(p.linea.nombre) + ' <strong>' + p.linea.p + '%</strong></li>';
      }).join("") + '</ul></details>' : "";
    enlaceOtro(true);
    out('<div class="nota-personaje">' + cabeza + '<p class="nota-muestra">' + esc(muestra) + '</p></div>' + resumen +
      (cards ? '<div class="nota-equipo">' + cards + "</div>" : '<p class="suave">' + esc(t("nota.sin_lineas")) + "</p>") +
      '<p class="nota-fuente suave">' + esc(t("nota.cobertura_datos")) + "</p>");
    activarTarjetas(textos);
  }

  function cargar(cid, server, region) {
    out('<p class="suave">' + esc(t("nota.leyendo")) + "</p>");
    var q = "cid=" + encodeURIComponent(cid) + "&server=" + encodeURIComponent(server) + "&region=" + encodeURIComponent(region || "eu");
    api("GET", "/api/juego/ficha?" + q).then(cargarCatalogos).catch(function (e) {
      out('<p class="error">' + esc(textoError(e)) + "</p>");
    });
  }

  function buscar(region) {
    var q = $("#nota-q").value.trim();
    if (q.length < 2) { aviso(t("nota.corto")); return; }
    aviso("");
    out('<p class="suave">' + esc(t("comun.cargando")) + "</p>");
    api("GET", "/api/juego/buscar?q=" + encodeURIComponent(q) + "&region=" + encodeURIComponent(region) + "&size=12")
      .then(function (data) {
        var lista = data.lista || data || [];
        if (!lista.length) { out('<p class="suave">' + esc(t("nota.vacio")) + "</p>"); return; }
        out('<div class="campo-bloque">' + lista.map(function (p) {
          var info = p.clase ? claseInfo(p.clase) : null;
          var href = "nota.html?cid=" + encodeURIComponent(p.character_id) + "&server=" + encodeURIComponent(p.server_id) +
            "&region=" + encodeURIComponent(p.region || region) + "&lang=" + encodeURIComponent(IDIOMA);
          var meta = (info ? tr(info) + " · " : "") + t("juego.nv") + " " + (p.nivel || "—") + " · " + (p.servidor || "");
          return '<a class="campo-fila" href="' + href + '"><b>' + esc(p.nombre) + "</b><small>" + esc(meta) +
            '</small><span class="campo-ir">' + esc(t("nota.leyendo")) + "</span></a>";
        }).join("") + "</div>");
      }).catch(function (e) { out('<p class="error">' + esc(textoError(e)) + "</p>"); });
  }

  window.OC_NOTA = { render: render };

  cabecera("nota");
  traducirPagina();
  seoSocial({ titulo: t("seo.nota.title"), descripcion: t("seo.nota.desc") });
  var region = param("region") || "eu";
  if (REGIONES.indexOf(region) < 0) region = "eu";
  var sel = $("#nota-region");
  sel.innerHTML = REGIONES.map(function (r) {
    return '<option value="' + r + '"' + (r === region ? " selected" : "") + ">" + esc(t("region." + r)) + "</option>";
  }).join("");
  $("#nota-q").placeholder = t("nota.ph");
  $("#nota-form").addEventListener("submit", function (e) {
    e.preventDefault();
    history.replaceState(null, "", "nota.html?region=" + encodeURIComponent(sel.value) + "&lang=" + encodeURIComponent(IDIOMA));
    buscar(sel.value);
  });
  Promise.all([
    fetch("data/nota-equipo.json?v=1").then(function (r) { return r.json(); }),
    fetch("data/estadisticas.json").then(function (r) { return r.json(); }),
    fetch("data/nota-habilidades.json?v=1").then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; })
  ]).then(function (par) {
    tabla = par[0];
    stats = par[1];
    if (par[2] && par[2].fecha === tabla.fecha) adicionales = par[2].clases;
    var cid = param("cid"), server = param("server");
    if (cid && server) cargar(cid, server, sel.value);
    else pintarReferencia(tabla.clases[claseVista] ? claseVista : "gladiator");
  }).catch(function () {
    out('<p class="error">' + esc(t("campo.error")) + "</p>");
  });
})();
