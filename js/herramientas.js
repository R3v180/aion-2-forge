/* Hub + calculadoras AION 2 · Aion 2 Forge */
(function () {
  var D = window.HERRAMIENTAS_DATOS || {};
  var TOOLS = ["mejora", "craft", "odds", "drops", "potential", "stats", "pantheon", "arcana"];

  function L(obj) {
    if (!obj) return "";
    if (typeof obj === "string") return obj;
    return obj[IDIOMA] || obj.es || obj.en || "";
  }

  function fmt(n, dig) {
    if (n == null || isNaN(n)) return "—";
    var d = dig == null ? 2 : dig;
    return Number(n).toLocaleString(IDIOMA === "en" ? "en-US" : "es-ES", {
      maximumFractionDigits: d, minimumFractionDigits: d === 0 ? 0 : undefined
    });
  }

  function pct(x) { return fmt(x * 100, 1) + "%"; }

  /** Intentos esperados con pity lineal hasta 100%. */
  function expectedTries(rate, pity) {
    if (rate >= 1) return 1;
    var p = rate, fail = 1, e = 0, guard = 0;
    while (fail > 1e-12 && guard < 200) {
      e += fail;
      var hit = Math.min(1, p);
      fail *= (1 - hit);
      p += pity;
      guard++;
      if (hit >= 1) break;
    }
    return e;
  }

  function maxTries(rate, pity) {
    if (rate >= 1) return 1;
    if (pity <= 0) return Infinity;
    return Math.ceil((1 - rate) / pity) + 1;
  }

  function campo(label, inner) {
    return '<label class="ht-campo"><span>' + esc(label) + "</span>" + inner + "</label>";
  }

  function selectHtml(id, opts, val) {
    return '<select id="' + id + '">' + opts.map(function (o) {
      return '<option value="' + esc(o.v) + '"' + (String(o.v) === String(val) ? " selected" : "") + ">" + esc(o.t) + "</option>";
    }).join("") + "</select>";
  }

  function numInput(id, val, attrs) {
    return '<input type="number" id="' + id + '" value="' + (val == null ? "" : val) + '"' + (attrs || "") + ">";
  }

  function aviso(txt) {
    return '<p class="ht-aviso suave">' + esc(txt) + "</p>";
  }

  function fuentes(keys) {
    var bits = (keys || []).map(function (k) {
      return D.fuentes && D.fuentes[k] ? L(D.fuentes[k]) : "";
    }).filter(Boolean);
    if (!bits.length) return "";
    return '<p class="ht-fuentes suave">' + esc(t("ht.fuentes")) + " " + bits.map(esc).join(" · ") + "</p>";
  }

  function linkGuia(slug) {
    if (!slug) return "";
    return '<p class="ht-guia"><a href="guia.html?g=' + encodeURIComponent(slug) + '">' + esc(t("ht.ver_guia")) + "</a></p>";
  }

  function shell(titleKey, subKey, body, guia) {
    return '<section class="cabeza-seccion ht-cabeza">' +
      '<p class="suave"><a href="herramientas.html">' + esc(t("ht.volver")) + "</a></p>" +
      "<span class=\"antetitulo\">" + esc(t("ht.antetitulo")) + "</span>" +
      "<h1>" + esc(t(titleKey)) + "</h1>" +
      '<p class="suave">' + esc(t(subKey)) + "</p></section>" +
      '<div class="ht-body">' + body + linkGuia(guia) + "</div>";
  }

  /* ---------- Hub ---------- */
  function renderHub() {
    cabecera("herramientas");
    document.title = t("ht.hub_title") + " · Aion 2 Forge";
    var meta = document.querySelector('meta[name="description"]');
    if (meta) meta.setAttribute("content", t("ht.hub_desc"));
    var cards = (D.hub || []).map(function (h) {
      var href = h.href || ("herramienta.html?t=" + encodeURIComponent(h.id));
      return '<a class="ht-card' + (h.img ? " con-foto" : "") + '" href="' + href + '">' +
        (h.img ? '<span class="ht-foto" style="background-image:url(\'' + h.img + '\')"></span>' : "") +
        '<span class="ht-icon" aria-hidden="true">' + h.icon + "</span>" +
        "<b>" + esc(t("ht." + h.id + ".titulo")) + "</b>" +
        "<small>" + esc(t("ht." + h.id + ".card")) + "</small></a>";
    }).join("");
    $("#main").innerHTML =
      '<section class="cabeza-seccion ht-cabeza">' +
      '<span class="antetitulo">' + esc(t("ht.antetitulo")) + "</span>" +
      "<h1>" + esc(t("ht.hub_titulo")) + "</h1>" +
      '<p class="suave">' + esc(t("ht.hub_sub")) + "</p></section>" +
      '<div class="ht-grid">' + cards + "</div>" +
      '<p class="ht-fuentes suave">' + esc(t("ht.hub_nota")) + "</p>";
  }

  /* ---------- Mejora: banco, como en el cliente ---------- */
  var FORJA = {
    sub: { es: "Elige la pieza, ponla en el hueco y mejora como en el juego.", en: "Pick the piece, set it in the slot and enhance as in the game.", fr: "Choisis la pièce, pose-la et améliore comme dans le jeu.", de: "Wähle das Teil, leg es in den Slot und verbessere wie im Spiel.", pt: "Escolha a peça, coloque no encaixe e melhore como no jogo.", ru: "Выбери предмет, поставь в слот и улучшай как в игре.", ko: "장비를 골라 칸에 넣고 게임처럼 강화하세요.", ja: "装備を選んで枠に置き、ゲームと同じように強化する。" },
    buscar: { es: "Buscar pieza", en: "Find a piece", fr: "Chercher une pièce", de: "Teil suchen", pt: "Buscar peça", ru: "Найти предмет", ko: "장비 찾기", ja: "装備を探す" },
    ph: { es: "Nombre, por ejemplo Ludra", en: "Name, for example Ludra", fr: "Nom, par exemple Ludra", de: "Name, zum Beispiel Ludra", pt: "Nome, por exemplo Ludra", ru: "Имя, например Лудра", ko: "이름, 예: Ludra", ja: "名前、例: Ludra" },
    vacio: { es: "Elige un arma, una armadura o un accesorio.", en: "Pick a weapon, armor or accessory.", fr: "Choisis une arme, une armure ou un accessoire.", de: "Wähle eine Waffe, Rüstung oder ein Accessoire.", pt: "Escolha uma arma, armadura ou acessório.", ru: "Выбери оружие, броню или аксессуар.", ko: "무기, 방어구, 장신구를 고르세요.", ja: "武器、防具、アクセサリを選ぶ。" },
    nada: { es: "Ninguna pieza de equipo con ese nombre.", en: "No gear by that name.", fr: "Aucune pièce sous ce nom.", de: "Kein Ausrüstungsteil mit diesem Namen.", pt: "Nenhuma peça com esse nome.", ru: "Нет экипировки с таким именем.", ko: "그 이름의 장비가 없습니다.", ja: "その名前の装備はありません。" },
    buscando: { es: "Buscando…", en: "Searching…", fr: "Recherche…", de: "Suche…", pt: "A procurar…", ru: "Поиск…", ko: "검색 중…", ja: "検索中…" },
    cargando: { es: "Trayendo la tabla de esta pieza…", en: "Loading this piece's table…", fr: "Chargement de la table…", de: "Tabelle wird geladen…", pt: "Carregando a tabela…", ru: "Загрузка таблицы…", ko: "이 장비의 표를 불러오는 중…", ja: "この装備の表を読み込み中…" },
    mejorar: { es: "Mejorar", en: "Enhance", fr: "Améliorer", de: "Verbessern", pt: "Melhorar", ru: "Улучшить", ko: "강화", ja: "強化" },
    tope: { es: "Al máximo", en: "At the cap", fr: "Au maximum", de: "Am Maximum", pt: "No máximo", ru: "На максимуме", ko: "최대", ja: "最大" },
    exito: { es: "Éxito", en: "Success", fr: "Réussite", de: "Erfolg", pt: "Sucesso", ru: "Успех", ko: "성공", ja: "成功" },
    fallo: { es: "Fallo", en: "Fail", fr: "Échec", de: "Fehlschlag", pt: "Falha", ru: "Провал", ko: "실패", ja: "失敗" },
    seguro: { es: "Seguro", en: "Safe", fr: "Sûr", de: "Sicher", pt: "Seguro", ru: "Безопасно", ko: "안전", ja: "安全" },
    ahora: { es: "Este intento", en: "This try", fr: "Cet essai", de: "Dieser Versuch", pt: "Esta tentativa", ru: "Эта попытка", ko: "이번 시도", ja: "この試行" },
    gastado: { es: "Gastado", en: "Spent", fr: "Dépensé", de: "Ausgegeben", pt: "Gasto", ru: "Потрачено", ko: "소모", ja: "消費" },
    plan: { es: "Plan hasta", en: "Plan to", fr: "Plan jusqu'à", de: "Plan bis", pt: "Plano até", ru: "План до", ko: "목표까지", ja: "目標まで" },
    reiniciar: { es: "Volver a +0", en: "Back to +0", fr: "Revenir à +0", de: "Zurück auf +0", pt: "Voltar a +0", ru: "Снова +0", ko: "+0으로", ja: "+0に戻す" },
    detalle: { es: "Ver cada paso", en: "Each step", fr: "Chaque étape", de: "Jeder Schritt", pt: "Cada passo", ru: "Каждый шаг", ko: "단계별", ja: "各ステップ" },
    objetivo: { es: "Objetivo", en: "Goal", fr: "Objectif", de: "Ziel", pt: "Objetivo", ru: "Цель", ko: "목표", ja: "目標" },
    sin_tabla: { es: "Esta pieza no tiene tabla de mejora.", en: "This piece has no enhance table.", fr: "Cette pièce n'a pas de table.", de: "Dieses Teil hat keine Tabelle.", pt: "Esta peça não tem tabela.", ru: "У предмета нет таблицы.", ko: "강화 표가 없습니다.", ja: "強化表がありません。" },
    kinah: { es: "Kinah", en: "Kinah", fr: "Kinah", de: "Kinah", pt: "Kinah", ru: "Кинах", ko: "키나", ja: "キナ" },
    piedras: { es: "Piedras", en: "Stones", fr: "Pierres", de: "Steine", pt: "Pedras", ru: "Камни", ko: "돌", ja: "石" }
  };
  function fm(k) {
    var f = FORJA[k];
    return (f && (f[IDIOMA] || f.es || f.en)) || k;
  }
  function avisoBusca(texto) {
    return '<p class="forja-busca" role="status"><i></i>' + esc(texto) + "</p>";
  }
  function icoForja(p, grande) {
    var cls = grande ? "forja-ico" : "forja-mini";
    if (p.icon && String(p.icon).indexOf("/game/") === 0) {
      return '<img class="' + cls + '" alt="" src="https://aion2data.com' + esc(p.icon) + '">';
    }
    if (p.sprite && p.sprite.length === 3) {
      var hoja = Number(p.sprite[0]) === 1 ? " s1" : "";
      return '<span class="' + cls + " sprite" + hoja + '" style="--x:' + Number(p.sprite[1]) + ";--y:" + Number(p.sprite[2]) + '"></span>';
    }
    return '<span class="' + cls + ' letra">' + esc((p.label || "?").charAt(0)) + "</span>";
  }

  /* Primera visita: una pieza fija. La segunda abre la última que eligió la persona. */
  var HREF_CUCHILLA = "/items/110120003-ludras-blade-of-extinction";
  var HREF_ARCO = "/items/110420003-ludras-fatal-bow";
  var HREF_LINGOTE = "/recipes/115016001-orichalcum-ingot";
  var HREF_ESPADON = "/recipes/111026001-orichalcum-greatsword";
  var HREF_OD = "/items/610610013-odyle";
  var EJEMPLO_TXT = { es: "Ejemplo", en: "Example", fr: "Exemple", de: "Beispiel", pt: "Exemplo", ru: "Пример", ko: "예시", ja: "例" };
  var TRAYENDO_TXT = {
    es: "Trayendo {n}…", en: "Loading {n}…", fr: "Chargement de {n}…", de: "{n} wird geladen…",
    pt: "A trazer {n}…", ru: "Загрузка {n}…", ko: "{n} 불러오는 중…", ja: "{n}を読み込み中…"
  };
  var PIEZAS_FIJAS = [
    { href: HREF_CUCHILLA, label_en: "Ludra's Blade of Extinction", sub: "Greatsword", icon: "/game/items/equip/Icon_WP_GS_0108_T06.webp", tipo: "items", n: { es: "Cuchilla aniquiladora de Ludra", en: "Ludra's Blade of Extinction", fr: "Sabre d'extermination de Ludra", de: "Ludras Vernichtungsklinge", pt: "Lâmina da Extinção de Ludra", ru: "Истребляющий клинок Рудры", ko: "루드라의 절멸도", ja: "ルドラの絶滅刀" } },
    { href: HREF_ARCO, label_en: "Ludra's Fatal Bow", sub: "Bow", icon: "/game/items/equip/Icon_WP_BW_0108_T06.webp", tipo: "items", n: { es: "Arco fatal de Ludra", en: "Ludra's Fatal Bow", fr: "Arc fatal de Ludra", de: "Ludras Vernichtungsbogen", pt: "Arco da Extinção de Ludra", ru: "Смертоносный лук Рудры", ko: "루드라의 절명궁", ja: "ルドラの絶命弓" } },
    { href: HREF_LINGOTE, label_en: "Orichalcum Ingot recipe", sub: "Blacksmithing", icon: "/game/items/misc/Icon_Item_Craft_Ore_Ingot_A_c_001.webp", tipo: "recipes", n: { es: "Lingote de orichalcum", en: "Orichalcum Ingot", fr: "Lingot d'orichalque", de: "Oreichalkos-Barren", pt: "Lingote de Orichalcum", ru: "Слиток орихаркона", ko: "오리하르콘 주괴", ja: "オリハルコンのインゴット" } },
    { href: HREF_ESPADON, label_en: "Orichalcum Greatsword recipe", sub: "Blacksmithing", icon: "/game/items/equip/Icon_WP_GS_0052_T04.webp", tipo: "recipes", n: { es: "Espadón de orichalcum", en: "Orichalcum Greatsword", fr: "Espadon d'orichalque", de: "Oreichalkos-Großschwert", pt: "Montante de Orichalcum", ru: "Орихарконовый двуручный меч", ko: "오리하르콘 대검", ja: "オリハルコンのグレートソード" } },
    { href: HREF_OD, label_en: "Odyle", sub: "Gatherable Material", icon: "/game/items/misc/Icon_Item_Gather_Od_L_lv2_02a.webp", tipo: "items", n: { es: "Od", en: "Odyle", fr: "Od", de: "Od", pt: "Od", ru: "Эфир", ko: "오드", ja: "オード" } }
  ];
  function piezaPorHref(href) {
    for (var i = 0; i < PIEZAS_FIJAS.length; i++) if (PIEZAS_FIJAS[i].href === href) return PIEZAS_FIJAS[i];
    return null;
  }
  function piezaLista(base, ejemplo) {
    var n = (base && base.n) || {};
    return {
      href: base.href,
      label: n[IDIOMA] || n.es || n.en || base.label_en || "",
      label_en: base.label_en || "",
      sub: base.sub || "",
      icon: base.icon || "",
      tipo: base.tipo || "",
      ejemplo: !!ejemplo
    };
  }
  function localizarPieza(p) {
    if (!p || !p.href) return p;
    var base = piezaPorHref(p.href);
    if (!base) return p;
    var fresco = piezaLista(base, false);
    fresco.ejemplo = !!p.ejemplo;
    return fresco;
  }
  function txtTrayendo(nombre) { return L(TRAYENDO_TXT).replace("{n}", nombre || ""); }
  function avisoTrayendo(nombre) { return avisoBusca(txtTrayendo(nombre)); }
  function lineaEjemplo(si) {
    if (!si) return "";
    return '<p class="forja-ejemplo">' + esc(L(EJEMPLO_TXT)) + "</p>";
  }
  function leerUltimo(clave) {
    try {
      var o = JSON.parse(localStorage.getItem(clave) || "null");
      if (!o || !o.href) return null;
      return o;
    } catch (e) { return null; }
  }
  function guardarUltimo(clave, p) {
    if (!p || !p.href || p.ejemplo) return;
    try {
      localStorage.setItem(clave, JSON.stringify({
        href: p.href, label: p.label || "", label_en: p.label_en || "",
        sub: p.sub || "", icon: p.icon || "", tipo: p.tipo || ""
      }));
    } catch (e2) {}
  }
  function htmlAtajos(id, hrefs) {
    return '<div id="' + id + '" class="forja-atajos">' + hrefs.map(function (href) {
      var p = piezaLista(piezaPorHref(href), false);
      return '<button type="button" class="forja-atajo" data-href="' + esc(p.href) + '">' +
        icoForja(p, false) + "<b>" + esc(p.label) + "</b></button>";
    }).join("") + "</div>";
  }
  function pulsoAtajo(ev, id) {
    var btn = ev.target.closest("#" + id + " .forja-atajo");
    if (!btn) return null;
    var base = piezaPorHref(btn.getAttribute("data-href"));
    return base ? piezaLista(base, false) : null;
  }
  function marcarAtajos(id, attr, valor) {
    var box = document.getElementById(id);
    if (!box) return;
    var nodos = box.querySelectorAll(".forja-atajo");
    for (var i = 0; i < nodos.length; i++) nodos[i].classList.toggle("on", nodos[i].getAttribute(attr) === valor);
  }
  function arrancarPieza(clave, hrefEjemplo, cargarFn) {
    var prev = leerUltimo(clave);
    if (prev && prev.href) cargarFn(localizarPieza(prev));
    else cargarFn(piezaLista(piezaPorHref(hrefEjemplo), true));
  }

  function renderMejora() {
    var pieza = null;
    var pasos = [];
    var nivel = 0;
    var fallos = 0;
    var objetivo = 0;
    var anim = false;
    var gasto = { kinah: 0, piedras: 0, tries: 0, ok: 0, fail: 0 };
    var buscaTimer = 0;
    var buscaGen = 0;

    var body =
      '<div class="forja">' +
      '<div class="forja-banco">' +
      '<label class="forja-buscar">' + esc(fm("buscar")) +
      '<input id="forja-q" type="search" placeholder="' + esc(fm("ph")) + '" autocomplete="off"></label>' +
      htmlAtajos("forja-atajos", [HREF_CUCHILLA, HREF_ARCO]) +
      '<div id="forja-lista" class="forja-lista"></div>' +
      '<div id="forja-escena"></div>' +
      "</div>" +
      '<aside id="forja-lado" class="forja-lado"></aside>' +
      "</div>" +
      aviso(L(D.enhance.notes));
    $("#main").innerHTML = shell("ht.mejora.titulo", "ht.mejora.sub", body, "progression__enhancement-amplify-y-transfer");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = fm("sub");

    function statsPieza() {
      var stats = (pieza.bonos && pieza.bonos.stats) || [];
      if (!stats.length) return "";
      return '<ul class="forja-stats">' + stats.map(function (s) {
        var extra = Number((s.por_nivel && s.por_nivel[String(nivel)]) || 0);
        var total = s.base == null ? extra : s.base + extra;
        return "<li><span>" + esc(s.nombre) + "</span><b>" + fmt(total, 0) + "</b>" +
          (extra ? "<em>+" + fmt(extra, 0) + "</em>" : "") + "</li>";
      }).join("") + "</ul>";
    }
    function pasoDe(n) {
      for (var i = 0; i < pasos.length; i++) if (pasos[i].from === n) return pasos[i];
      return null;
    }
    function tope() {
      return pasos.length ? pasos[pasos.length - 1].to : 0;
    }
    function chance(p) {
      if (!p) return 0;
      return Math.min(1, p.rate + fallos * (p.pity || 0));
    }

    function pintar() {
      var escena = $("#forja-escena");
      var lado = $("#forja-lado");
      if (!pieza) {
        escena.innerHTML = '<p class="forja-vacio">' + esc(fm("vacio")) + "</p>";
        lado.innerHTML = "";
        return;
      }
      var p = pasoDe(nivel);
      var ch = chance(p);
      var cap = tope();
      var pips = "";
      for (var n = 1; n <= cap; n++) {
        var cls = "forja-pip";
        if (n <= nivel) cls += " hecho";
        if (n === nivel + 1) cls += " ahora";
        if (n === objetivo) cls += " meta";
        var st = pasoDe(n - 1);
        if (st && st.rate < 1) cls += " riesgo";
        pips += '<button type="button" class="' + cls + '" data-meta="' + n + '">+' + n + "</button>";
      }
      var grito = "";
      escena.innerHTML =
        '<div class="forja-hueco" id="forja-hueco">' +
        icoForja(pieza, true) +
        '<b class="forja-plus">+' + nivel + "</b>" +
        '<em class="forja-grito" id="forja-grito"></em></div>' +
        '<h2 class="forja-nombre">' + esc(pieza.label) + "</h2>" +
        lineaEjemplo(pieza.ejemplo) +
        '<p class="forja-sub">' + esc(pieza.sub || "") + "</p>" +
        statsPieza() +
        '<div class="forja-pips">' + pips + "</div>" +
        '<div class="forja-acciones">' +
        '<button type="button" class="boton oro forja-btn" id="forja-go"' + (p && !anim ? "" : " disabled") + ">" +
        esc(p ? fm("mejorar") + " +" + p.to : fm("tope")) + "</button>" +
        '<button type="button" class="boton chico" id="forja-reset">' + esc(fm("reiniciar")) + "</button></div>" +
        grito;

      var planE = 0, planK = 0, planS = 0;
      var filas = "";
      pasos.forEach(function (st) {
        if (st.from < nivel || st.to > objetivo) return;
        var esp = expectedTries(st.rate, st.pity);
        planE += esp;
        planK += st.kinah * esp;
        planS += st.piedras * esp;
        var ahora = st.from === nivel ? chance(st) : st.rate;
        filas += "<tr><td>+" + st.from + " → +" + st.to + "</td><td>" + pct(ahora) + "</td><td>" +
          (st.pity ? "+" + pct(st.pity) : "—") + "</td><td>" + fmt(st.kinah, 0) + "</td><td>" + fmt(st.piedras, 0) + "</td></tr>";
      });
      lado.innerHTML =
        (p
          ? '<section class="forja-carta"><span>' + esc(fm("ahora")) + "</span><b>" + pct(ch) + "</b>" +
            (p.rate >= 1 ? '<small>' + esc(fm("seguro")) + "</small>" : "<small>+" + pct(p.pity) + " / " + esc(fm("fallo")).toLowerCase() + "</small>") +
            "<p>" + fmt(p.kinah, 0) + " " + esc(fm("kinah")) + " · " + fmt(p.piedras, 0) + " " + esc(fm("piedras")) + "</p></section>"
          : '<section class="forja-carta"><span>' + esc(fm("tope")) + "</span><b>+" + nivel + "</b></section>") +
        '<section class="forja-carta"><span>' + esc(fm("gastado")) + "</span>" +
        "<p>" + fmt(gasto.kinah, 0) + " " + esc(fm("kinah")) + "</p>" +
        "<p>" + fmt(gasto.piedras, 0) + " " + esc(fm("piedras")) + "</p>" +
        "<p>" + gasto.tries + " · " + gasto.ok + " " + esc(fm("exito")).toLowerCase() + " · " + gasto.fail + " " + esc(fm("fallo")).toLowerCase() + "</p></section>" +
        '<section class="forja-carta"><span>' + esc(fm("plan")) + " +" + objetivo + "</span>" +
        "<p><b>" + fmt(planE, 1) + "</b> " + esc(t("ht.mejora.intentos")).toLowerCase() + "</p>" +
        "<p>" + fmt(Math.round(planK), 0) + " " + esc(fm("kinah")) + "</p>" +
        "<p>" + fmt(Math.round(planS), 0) + " " + esc(fm("piedras")) + "</p></section>" +
        "<details class=\"forja-detalle\"><summary>" + esc(fm("detalle")) + "</summary>" +
        '<table class="ht-tabla"><thead><tr><th>' + esc(t("ht.col.paso")) + "</th><th>" + esc(t("ht.col.tasa")) +
        "</th><th>" + esc(t("ht.col.pity")) + "</th><th>" + esc(fm("kinah")) + "</th><th>" + esc(fm("piedras")) +
        "</th></tr></thead><tbody>" + filas + "</tbody></table></details>";
    }

    function flash(ok) {
      var hueco = $("#forja-hueco");
      var grito = $("#forja-grito");
      if (!hueco) return;
      hueco.classList.remove("ok", "fail");
      void hueco.offsetWidth;
      hueco.classList.add(ok ? "ok" : "fail");
      if (grito) {
        grito.textContent = ok ? fm("exito") : fm("fallo");
        grito.className = "forja-grito " + (ok ? "ok" : "fail");
      }
    }

    function intentar() {
      var p = pasoDe(nivel);
      if (!p || anim) return;
      anim = true;
      var ch = chance(p);
      gasto.kinah += p.kinah || 0;
      gasto.piedras += p.piedras || 0;
      gasto.tries += 1;
      var ok = Math.random() < ch;
      if (ok) {
        nivel = p.to;
        fallos = 0;
        gasto.ok += 1;
        if (objetivo < nivel) objetivo = nivel;
      } else {
        gasto.fail += 1;
        if (p.baja) nivel = Math.max(0, nivel - 1);
        fallos += 1;
      }
      pintar();
      flash(ok);
      setTimeout(function () { anim = false; pintar(); }, 720);
    }

    function cargar(p) {
      pieza = p;
      if (!p.ejemplo) guardarUltimo("forge-ultimo-mejora", p);
      marcarAtajos("forja-atajos", "data-href", p.href);
      pasos = [];
      nivel = 0;
      fallos = 0;
      objetivo = 0;
      gasto = { kinah: 0, piedras: 0, tries: 0, ok: 0, fail: 0 };
      $("#forja-lista").innerHTML = "";
      $("#forja-escena").innerHTML = avisoTrayendo(p.label);
      $("#forja-lado").innerHTML = "";
      var q = "/api/datos/mejora?item=" + encodeURIComponent(p.label_en || p.label) + "&desde=0&hasta=20&lang=" + encodeURIComponent(IDIOMA || "es");
      api("GET", "/api/datos/bonos?href=" + encodeURIComponent(p.href || "") + "&lang=" + encodeURIComponent(IDIOMA || "es")).then(function (b) {
        if (!pieza || pieza.href !== p.href) return;
        pieza.bonos = b || null;
        if (pasos.length) pintar();
      }).catch(function () {});
      api("GET", q).then(function (d) {
        if (!pieza || pieza.href !== p.href) return;
        pasos = d.pasos || [];
        objetivo = tope();
        if (!pasos.length) {
          $("#forja-escena").innerHTML = '<p class="forja-vacio">' + esc(fm("sin_tabla")) + "</p>";
          return;
        }
        pintar();
      }).catch(function () {
        $("#forja-escena").innerHTML = '<p class="forja-vacio">' + esc(fm("sin_tabla")) + "</p>";
      });
    }

    function pintarBusca() {
      var q = ($("#forja-q").value || "").trim();
      var lista = $("#forja-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fm("buscando"));
    }
    function buscar() {
      var q = ($("#forja-q").value || "").trim();
      var lista = $("#forja-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      var gen = ++buscaGen;
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fm("buscando"));
      api("GET", "/api/datos/buscar?q=" + encodeURIComponent(q) + "&tipo=objetos&lang=" + encodeURIComponent(IDIOMA || "es") + "&limite=16").then(function (d) {
        if (gen !== buscaGen) return;
        var rows = (d.resultados || []).filter(function (r) {
          return String(r.icon || "").indexOf("/game/items/equip/") === 0;
        }).slice(0, 8);
        if (!rows.length) {
          lista.innerHTML = '<p class="forja-vacio">' + esc(fm("nada")) + "</p>";
          return;
        }
        lista.innerHTML = rows.map(function (r, i) {
          return '<button type="button" class="forja-op" data-i="' + i + '">' + icoForja(r, false) +
            "<span><b>" + esc(r.label) + "</b><small>" + esc(r.sub || "") + "</small></span></button>";
        }).join("");
        lista._rows = rows;
      }).catch(function () {
        if (gen !== buscaGen) return;
        lista.innerHTML = '<p class="forja-vacio">' + esc(fm("nada")) + "</p>";
      });
    }

    $("#forja-q").addEventListener("input", function () {
      clearTimeout(buscaTimer);
      pintarBusca();
      buscaTimer = setTimeout(buscar, 220);
    });
    $("#main").addEventListener("click", function (ev) {
      var atajo = pulsoAtajo(ev, "forja-atajos");
      if (atajo) { cargar(atajo); return; }
      var op = ev.target.closest(".forja-op");
      if (op && $("#forja-lista").contains(op)) {
        var row = ($("#forja-lista")._rows || [])[+op.getAttribute("data-i")];
        if (row) cargar(row);
        return;
      }
      var pip = ev.target.closest("[data-meta]");
      if (pip) {
        var meta = +pip.getAttribute("data-meta");
        if (meta > nivel) objetivo = meta;
        pintar();
        return;
      }
      if (ev.target.closest("#forja-go")) intentar();
      if (ev.target.closest("#forja-reset")) {
        nivel = 0;
        fallos = 0;
        gasto = { kinah: 0, piedras: 0, tries: 0, ok: 0, fail: 0 };
        objetivo = tope();
        pintar();
      }
    });
    arrancarPieza("forge-ultimo-mejora", HREF_CUCHILLA, cargar);
  }

  /* ---------- Craft: banco de oficio con la receta del cliente ---------- */
  var OFICIO = {
    sub: { es: "Elige lo que quieres fabricar. La lista es la receta del cliente.", en: "Pick what you want to craft. The list is the client's recipe.", fr: "Choisis ce que tu veux fabriquer. La liste est la recette du client.", de: "Wähle, was du herstellen willst. Die Liste ist das Rezept des Clients.", pt: "Escolha o que quer fabricar. A lista é a receita do cliente.", ru: "Выбери, что крафтить. Список — рецепт клиента.", ko: "만들 물건을 고르세요. 목록은 클라이언트 제작법입니다.", ja: "作りたいものを選ぶ。一覧はクライアントのレシピ。" },
    buscar: { es: "Qué quieres fabricar", en: "What do you want to craft", fr: "Que veux-tu fabriquer", de: "Was willst du herstellen", pt: "O que quer fabricar", ru: "Что крафтить", ko: "무엇을 만들까요", ja: "何を作る" },
    ph: { es: "Nombre, por ejemplo orichalcum", en: "Name, for example orichalcum", fr: "Nom, par exemple orichalcum", de: "Name, zum Beispiel Orichalcum", pt: "Nome, por exemplo orichalcum", ru: "Имя, например орихалк", ko: "이름, 예: 오리하르콘", ja: "名前、例: オリハルコン" },
    vacio: { es: "Busca una receta o el objeto que fabrica.", en: "Search a recipe or the item it makes.", fr: "Cherche une recette ou l'objet.", de: "Suche ein Rezept oder den Gegenstand.", pt: "Busque uma receita ou o item.", ru: "Ищи рецепт или предмет.", ko: "제작법이나 결과 아이템을 찾으세요.", ja: "レシピか完成品を探す。" },
    nada: { es: "Nada fabricable con ese nombre.", en: "Nothing craftable by that name.", fr: "Rien à fabriquer sous ce nom.", de: "Nichts Herstellbares mit diesem Namen.", pt: "Nada fabricável com esse nome.", ru: "Нечего крафтить с таким именем.", ko: "그 이름으로 만들 수 있는 것이 없습니다.", ja: "その名前で作れるものはありません。" },
    buscando: { es: "Buscando…", en: "Searching…", fr: "Recherche…", de: "Suche…", pt: "A procurar…", ru: "Поиск…", ko: "검색 중…", ja: "検索中…" },
    sin: { es: "Ese objeto no tiene receta en el cliente.", en: "That item has no recipe in the client.", fr: "Cet objet n'a pas de recette.", de: "Dieser Gegenstand hat kein Rezept.", pt: "Esse item não tem receita.", ru: "У предмета нет рецепта.", ko: "클라이언트에 제작법이 없습니다.", ja: "クライアントにレシピがありません。" },
    cantidad: { es: "Cantidad", en: "Amount", fr: "Quantité", de: "Menge", pt: "Quantidade", ru: "Количество", ko: "수량", ja: "個数" },
    pide: { es: "Pide", en: "Needs", fr: "Demande", de: "Braucht", pt: "Pede", ru: "Нужно", ko: "필요", ja: "必要" },
    tengo: { es: "Ya tengo", en: "I have", fr: "J'ai", de: "Ich habe", pt: "Já tenho", ru: "Уже есть", ko: "보유", ja: "所持" },
    falta: { es: "Falta", en: "Missing", fr: "Manque", de: "Fehlt", pt: "Falta", ru: "Не хватает", ko: "부족", ja: "不足" },
    tasa: { es: "Tasa", en: "Fee", fr: "Taxe", de: "Gebühr", pt: "Taxa", ru: "Сбор", ko: "수수료", ja: "手数料" },
    oficios: { es: "Crafteos", en: "Crafts", fr: "Crafts", de: "Herstellungen", pt: "Crafts", ru: "Крафты", ko: "제작 횟수", ja: "製作回数" },
    cadena: { es: "También fabrica", en: "Also crafts", fr: "Fabrique aussi", de: "Stellt auch her", pt: "Também fabrica", ru: "Ещё крафтит", ko: "함께 제작", ja: "同時に製作" },
    bien: { es: "La lista cuenta que cada crafteo sale bien.", en: "The list assumes every craft succeeds.", fr: "La liste suppose que chaque craft réussit.", de: "Die Liste rechnet damit, dass jede Herstellung gelingt.", pt: "A lista conta que cada craft dá certo.", ru: "Список считает, что каждый крафт успешен.", ko: "목록은 제작이 모두 성공한다고 봅니다.", ja: "一覧はすべての製作が成功する前提です。" },
    sin_tasa: { es: "Sin kinah", en: "No Kinah", fr: "Sans kinah", de: "Kein Kinah", pt: "Sem kinah", ru: "Без кина", ko: "키나 없음", ja: "キナなし" },
    listos: { es: "Listos", en: "Ready", fr: "Prêts", de: "Bereit", pt: "Prontos", ru: "Готово", ko: "준비", ja: "揃った" },
    lista: { es: "Materiales", en: "Materials", fr: "Matériaux", de: "Materialien", pt: "Materiais", ru: "Материалы", ko: "재료", ja: "素材" }
  };
  var PROF = {
    Blacksmithing: { es: "Herrería", en: "Blacksmithing", fr: "Forge", de: "Schmiede", pt: "Ferraria", ru: "Кузнечное дело", ko: "대장간", ja: "鍛冶" },
    Armorsmithing: { es: "Armería", en: "Armorsmithing", fr: "Armurerie", de: "Rüstungsschmiede", pt: "Armaria", ru: "Доспехи", ko: "방어구 제작", ja: "防具製作" },
    Handicrafting: { es: "Artesanía", en: "Handicrafting", fr: "Artisanat", de: "Handwerk", pt: "Artesanato", ru: "Рукоделие", ko: "수공예", ja: "手工芸" },
    Alchemy: { es: "Alquimia", en: "Alchemy", fr: "Alchimie", de: "Alchemie", pt: "Alquimia", ru: "Алхимия", ko: "연금술", ja: "錬金" },
    Cooking: { es: "Cocina", en: "Cooking", fr: "Cuisine", de: "Kochen", pt: "Culinária", ru: "Кулинария", ko: "요리", ja: "料理" }
  };
  function profesion(sub) {
    var f = PROF[sub];
    return f ? (f[IDIOMA] || f.en || sub) : (sub || "");
  }
  function fo(k) {
    var f = OFICIO[k];
    return (f && (f[IDIOMA] || f.es || f.en)) || k;
  }
  function claveTengo(nombre) { return String(nombre || "").trim().toLowerCase(); }
  function leerTengo() {
    try { return JSON.parse(localStorage.getItem("forge-datos-tengo") || "{}") || {}; }
    catch (e) { return {}; }
  }
  function guardarTengo(map) {
    try { localStorage.setItem("forge-datos-tengo", JSON.stringify(map)); } catch (e) {}
  }

  function renderCraft() {
    var pieza = null;
    var receta = null;
    var n = 1;
    var tengo = leerTengo();
    var buscaTimer = 0;
    var buscaGen = 0;

    var body =
      '<div class="forja oficio">' +
      '<div class="forja-banco">' +
      '<label class="forja-buscar">' + esc(fo("buscar")) +
      '<input id="oficio-q" type="search" placeholder="' + esc(fo("ph")) + '" autocomplete="off"></label>' +
      htmlAtajos("oficio-atajos", [HREF_LINGOTE, HREF_ESPADON]) +
      '<div id="oficio-lista" class="forja-lista"></div>' +
      '<div id="oficio-escena"></div>' +
      "</div>" +
      '<aside id="oficio-lado" class="forja-lado"></aside>' +
      "</div>" +
      '<p class="suave oficio-nota">' + esc(fo("bien")) + "</p>";
    $("#main").innerHTML = shell("ht.craft.titulo", "ht.craft.sub", body, "progression__fabricacion-cinco-profesiones-y-el-endgame-pve");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = fo("sub");

    function nombreCalc(r) {
      return String(r.label_en || r.label || "").replace(/ recipe$/i, "");
    }
    function faltaDe(ln) {
      var need = Number(ln.qty) || 0;
      var hay = Math.max(0, Number(tengo[claveTengo(ln.clave)]) || 0);
      return { need: need, hay: hay, rest: Math.max(0, need - hay) };
    }
    function chipTasa() {
      if (receta.fee == null) return "";
      if (!Number(receta.fee)) {
        return "<div><span>" + esc(fo("tasa")) + '</span><b class="oficio-cero">' + esc(fo("sin_tasa")) + "</b></div>";
      }
      return "<div><span>" + esc(fo("tasa")) + "</span><b>" + fmt(receta.fee, 0) + "</b></div>";
    }
    function pintar() {
      var escena = $("#oficio-escena");
      var lado = $("#oficio-lado");
      if (!pieza || !receta) {
        escena.innerHTML = '<p class="forja-vacio">' + esc(fo("vacio")) + "</p>";
        lado.innerHTML = "";
        return;
      }
      var lineas = receta.lineas || [];
      var listos = 0;
      lineas.forEach(function (ln) { if (!faltaDe(ln).rest) listos++; });
      var ancho = lineas.length ? Math.round(listos / lineas.length * 100) : 0;
      var ofi = profesion(pieza.sub);
      escena.innerHTML =
        '<div class="forja-hueco oficio-hueco">' + icoForja(pieza, true) +
        '<b class="forja-plus">×' + n + "</b></div>" +
        '<h2 class="forja-nombre">' + esc(pieza.label) + "</h2>" +
        lineaEjemplo(pieza.ejemplo) +
        (ofi ? '<p class="oficio-chip">' + esc(ofi) + "</p>" : "") +
        '<div class="oficio-cantidad"><span>' + esc(fo("cantidad")) + "</span>" +
        '<button type="button" class="boton chico" id="oficio-menos">−</button>' +
        "<b>" + n + "</b>" +
        '<button type="button" class="boton chico" id="oficio-mas">+</button></div>' +
        '<div class="oficio-progreso" aria-hidden="true"><i id="oficio-barra" style="width:' + ancho + '%"></i></div>' +
        '<div class="oficio-resumen">' +
        '<div><span>' + esc(fo("listos")) + '</span><b id="oficio-listos">' + listos + " / " + lineas.length + "</b></div>" +
        chipTasa() +
        (receta.crafts != null ? "<div><span>" + esc(fo("oficios")) + "</span><b>" + fmt(receta.crafts, 0) + "</b></div>" : "") +
        "</div>";
      lado.innerHTML = '<h3 class="oficio-titulo">' + esc(fo("lista")) + "</h3>" + lineas.map(function (ln) {
        var c = faltaDe(ln);
        return '<article class="oficio-mat' + (c.rest ? "" : " listo") + '">' +
          icoForja({ icon: ln.icon, sprite: ln.sprite, label: ln.nombre }, false) +
          '<div class="oficio-txt"><b>' + esc(ln.nombre) + "</b>" +
          (ln.como ? '<small class="oficio-como" title="' + esc(ln.como) + '">' + esc(ln.como) + "</small>" : "") +
          '<p class="oficio-pide">' + esc(fo("pide")) + " <b>" + fmt(c.need, 0) + "</b></p></div>" +
          '<div class="oficio-tengo"><span>' + esc(fo("tengo")) + "</span>" +
          '<span class="oficio-step">' +
          '<button type="button" class="boton chico" data-mat="' + esc(ln.clave) + '" data-delta="-1">−</button>' +
          '<input type="number" min="0" inputmode="numeric" value="' + c.hay + '" data-mat-input="' + esc(ln.clave) + '">' +
          '<button type="button" class="boton chico" data-mat="' + esc(ln.clave) + '" data-delta="1">+</button></span>' +
          '<em class="' + (c.rest ? "falta" : "ok") + '">' + esc(fo("falta")) + " " + fmt(c.rest, 0) + "</em></div></article>";
      }).join("") + cadena();
    }
    function refrescar() {
      if (!receta) return;
      var lineas = receta.lineas || [];
      var listos = 0;
      document.querySelectorAll("#oficio-lado .oficio-mat").forEach(function (art, i) {
        var ln = lineas[i];
        if (!ln) return;
        var c = faltaDe(ln);
        if (!c.rest) listos++;
        art.classList.toggle("listo", !c.rest);
        var em = art.querySelector(".oficio-tengo em");
        if (em) {
          em.className = c.rest ? "falta" : "ok";
          em.textContent = fo("falta") + " " + fmt(c.rest, 0);
        }
        var inp = art.querySelector("[data-mat-input]");
        if (inp && document.activeElement !== inp) inp.value = String(c.hay);
      });
      var lb = $("#oficio-listos");
      if (lb) lb.textContent = listos + " / " + lineas.length;
      var bar = $("#oficio-barra");
      if (bar) bar.style.width = (lineas.length ? Math.round(listos / lineas.length * 100) : 0) + "%";
    }
    function cadena() {
      var hace = (receta && receta.hace) || [];
      if (hace.length < 2) return "";
      return '<details class="forja-detalle oficio-extra"><summary>' + esc(fo("cadena")) + "</summary><ul class=\"oficio-cadena\">" +
        hace.slice(1, 8).map(function (h) {
          return "<li>" + icoForja({ icon: h.icon, sprite: h.sprite, label: h.nombre }, false) +
            "<b>" + esc(h.nombre) + "</b><span>" + esc(String(h.crafts)) + " × " + esc(String(h.uds)) + "</span></li>";
        }).join("") + "</ul></details>";
    }
    function cargar(p) {
      pieza = p;
      if (!p.ejemplo) guardarUltimo("forge-ultimo-craft", p);
      marcarAtajos("oficio-atajos", "data-href", p.href);
      receta = null;
      n = 1;
      $("#oficio-lista").innerHTML = "";
      $("#oficio-escena").innerHTML = avisoTrayendo(p.label);
      $("#oficio-lado").innerHTML = "";
      pedir();
    }
    function pedir() {
      if (!pieza) return;
      var item = nombreCalc(pieza);
      api("GET", "/api/datos/receta?item=" + encodeURIComponent(item) + "&n=" + n + "&lang=" + encodeURIComponent(IDIOMA || "es")).then(function (d) {
        if (!pieza || nombreCalc(pieza) !== item) return;
        receta = d;
        pintar();
      }).catch(function () {
        $("#oficio-escena").innerHTML = '<p class="forja-vacio">' + esc(fo("sin")) + "</p>";
        $("#oficio-lado").innerHTML = "";
      });
    }
    function pintarBusca() {
      var q = ($("#oficio-q").value || "").trim();
      var lista = $("#oficio-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fo("buscando"));
    }
    function buscar() {
      var q = ($("#oficio-q").value || "").trim();
      var lista = $("#oficio-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      var gen = ++buscaGen;
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fo("buscando"));
      api("GET", "/api/datos/buscar?q=" + encodeURIComponent(q) + "&tipo=todo&lang=" + encodeURIComponent(IDIOMA || "es") + "&limite=24").then(function (d) {
        if (gen !== buscaGen) return;
        var rows = (d.resultados || []).filter(function (r) {
          return r.tipo === "recipes" || r.tipo === "items";
        });
        rows.sort(function (a, b) { return (a.tipo === "recipes" ? 0 : 1) - (b.tipo === "recipes" ? 0 : 1); });
        var vistos = {};
        rows = rows.filter(function (r) {
          var k = nombreCalc(r) + "|" + (r.sub || "");
          if (vistos[k]) return false;
          vistos[k] = 1;
          return true;
        }).slice(0, 8);
        if (!rows.length) {
          lista.innerHTML = '<p class="forja-vacio">' + esc(fo("nada")) + "</p>";
          return;
        }
        lista.innerHTML = rows.map(function (r, i) {
          return '<button type="button" class="forja-op" data-i="' + i + '">' + icoForja(r, false) +
            "<span><b>" + esc(r.label) + "</b><small>" + esc(profesion(r.sub)) + "</small></span></button>";
        }).join("");
        lista._rows = rows;
      }).catch(function () {
        if (gen !== buscaGen) return;
        lista.innerHTML = '<p class="forja-vacio">' + esc(fo("nada")) + "</p>";
      });
    }
    $("#oficio-q").addEventListener("input", function () {
      clearTimeout(buscaTimer);
      pintarBusca();
      buscaTimer = setTimeout(buscar, 220);
    });
    $("#main").addEventListener("click", function (ev) {
      var atajo = pulsoAtajo(ev, "oficio-atajos");
      if (atajo) { cargar(atajo); return; }
      var op = ev.target.closest(".forja-op");
      var lista = $("#oficio-lista");
      if (op && lista && lista.contains(op)) {
        var row = (lista._rows || [])[+op.getAttribute("data-i")];
        if (row) cargar(row);
        return;
      }
      if (ev.target.closest("#oficio-mas")) { n = Math.min(99, n + 1); pedir(); return; }
      if (ev.target.closest("#oficio-menos")) { n = Math.max(1, n - 1); pedir(); return; }
      var paso = ev.target.closest("[data-mat]");
      if (paso && receta) {
        var clave = paso.getAttribute("data-mat");
        var delta = Number(paso.getAttribute("data-delta")) || 0;
        var actual = Math.max(0, Number(tengo[claveTengo(clave)]) || 0);
        tengo[claveTengo(clave)] = Math.max(0, actual + delta);
        guardarTengo(tengo);
        refrescar();
      }
    });
    $("#main").addEventListener("input", function (ev) {
      var inp = ev.target.closest("[data-mat-input]");
      if (!inp || !receta) return;
      var valor = Math.max(0, Math.floor(Number(inp.value) || 0));
      tengo[claveTengo(inp.getAttribute("data-mat-input"))] = valor;
      guardarTengo(tengo);
      refrescar();
    });
    arrancarPieza("forge-ultimo-craft", HREF_LINGOTE, cargar);
  }

  /* ---------- Odds / Manastone ---------- */
  function gradeLabel(g) {
    var map = { 11: t("ht.grado.common"), 21: t("ht.grado.rare"), 31: t("ht.grado.legendary"), 41: t("ht.grado.unique"), 51: t("ht.grado.heroic") };
    return map[g] || ("G" + g);
  }

  function renderOdds() {
    var P = window.PIEDRAS_HERRAMIENTAS || { mana: {}, labels: {}, divinas: [] };
    var MANA_ICO = "https://aion2data.com/game/items/usable/Icon_Item_Usable_Enchant_MagicStone_A_c_003.webp";
    var GRADO = {
      11: { es: "Común", en: "Common", fr: "Commun", de: "Gewöhnlich", pt: "Comum", ru: "Обычный", ko: "일반", ja: "コモン", cls: "g11" },
      21: { es: "Raro", en: "Rare", fr: "Rare", de: "Selten", pt: "Raro", ru: "Редкий", ko: "희귀", ja: "レア", cls: "g21" },
      31: { es: "Legendario", en: "Legendary", fr: "Légendaire", de: "Legendär", pt: "Lendário", ru: "Легендарный", ko: "전설", ja: "レジェンド", cls: "g31" },
      41: { es: "Único", en: "Unique", fr: "Unique", de: "Einzigartig", pt: "Único", ru: "Уникальный", ko: "유니크", ja: "ユニーク", cls: "g41" }
    };
    var GRUPOS = {
      todas: { es: "Todas", en: "All", fr: "Toutes", de: "Alle", pt: "Todas", ru: "Все", ko: "전체", ja: "すべて" },
      stun: { es: "Aturdimiento", en: "Stun", fr: "Étourdissement", de: "Betäubung", pt: "Atordoamento", ru: "Оглушение", ko: "기절", ja: "スタン" },
      paralyze: { es: "Parálisis", en: "Paralyze", fr: "Paralysie", de: "Paralyse", pt: "Paralisia", ru: "Паралич", ko: "마비", ja: "麻痺" },
      seal: { es: "Sellado", en: "Seal", fr: "Sceau", de: "Siegel", pt: "Selamento", ru: "Печать", ko: "봉인", ja: "封印" },
      blind: { es: "Ceguera", en: "Blind", fr: "Cécité", de: "Blindheit", pt: "Cegueira", ru: "Слепота", ko: "실명", ja: "盲目" },
      root: { es: "Atadura", en: "Root", fr: "Entrave", de: "Fessel", pt: "Imobilizar", ru: "Оковы", ko: "속박", ja: "バインド" },
      slow: { es: "Velocidad", en: "Move speed", fr: "Vitesse", de: "Tempo", pt: "Velocidade", ru: "Скорость", ko: "이동 속도", ja: "移動速度" },
      cast: { es: "Casteo", en: "Combat speed", fr: "Incantation", de: "Zauber", pt: "Conjuração", ru: "Каст", ko: "시전", ja: "詠唱" },
      bleed: { es: "Sangrado", en: "Bleed", fr: "Saignement", de: "Blutung", pt: "Sangramento", ru: "Кровотечение", ko: "출혈", ja: "出血" },
      poison: { es: "Veneno", en: "Poison", fr: "Poison", de: "Gift", pt: "Veneno", ru: "Яд", ko: "독", ja: "毒" },
      aoe: { es: "Área", en: "Area", fr: "Zone", de: "Fläche", pt: "Área", ru: "Область", ko: "범위", ja: "範囲" },
      golpe: { es: "Golpe", en: "Hit", fr: "Coup", de: "Treffer", pt: "Golpe", ru: "Удар", ko: "타격", ja: "打撃" }
    };
    var RANURA = {
      Greatsword: { es: "Espadón", en: "Greatsword", fr: "Espadon", de: "Großschwert", pt: "Montante", ru: "Двуручный меч", ko: "대검", ja: "大剣" },
      Longsword: { es: "Espada larga", en: "Longsword", fr: "Épée longue", de: "Langschwert", pt: "Espada longa", ru: "Длинный меч", ko: "장검", ja: "長剣" },
      Dagger: { es: "Daga", en: "Dagger", fr: "Dague", de: "Dolch", pt: "Adaga", ru: "Кинжал", ko: "단검", ja: "短剣" },
      Bow: { es: "Arco", en: "Bow", fr: "Arc", de: "Bogen", pt: "Arco", ru: "Лук", ko: "활", ja: "弓" },
      Spellbook: { es: "Libro de hechizos", en: "Spellbook", fr: "Grimoire", de: "Zauberbuch", pt: "Livro de feitiços", ru: "Книга заклинаний", ko: "마법서", ja: "魔導書" },
      Orb: { es: "Orbe", en: "Orb", fr: "Orbe", de: "Kugel", pt: "Orbe", ru: "Сфера", ko: "오브", ja: "オーブ" },
      Mace: { es: "Maza", en: "Mace", fr: "Masse", de: "Streitkolben", pt: "Maça", ru: "Булава", ko: "메이스", ja: "メイス" },
      Staff: { es: "Báculo", en: "Staff", fr: "Bâton", de: "Stab", pt: "Cajado", ru: "Посох", ko: "지팡이", ja: "杖" },
      Guard: { es: "Escudo", en: "Guard", fr: "Bouclier", de: "Schild", pt: "Escudo", ru: "Щит", ko: "방패", ja: "盾" },
      Fist: { es: "Puño", en: "Fist", fr: "Poing", de: "Faust", pt: "Punho", ru: "Кулак", ko: "권갑", ja: "ナックル" },
      Helm: { es: "Yelmo", en: "Helm", fr: "Heaume", de: "Helm", pt: "Elmo", ru: "Шлем", ko: "투구", ja: "兜" },
      Top: { es: "Pecho", en: "Top", fr: "Torse", de: "Brust", pt: "Peito", ru: "Нагрудник", ko: "상의", ja: "胴" },
      Legs: { es: "Piernas", en: "Legs", fr: "Jambes", de: "Beine", pt: "Perneiras", ru: "Поножи", ko: "하의", ja: "脚" },
      Pauldrons: { es: "Hombreras", en: "Pauldrons", fr: "Épaulières", de: "Schultern", pt: "Omoplatas", ru: "Наплечники", ko: "어깨", ja: "肩" },
      Gloves: { es: "Guantes", en: "Gloves", fr: "Gants", de: "Handschuhe", pt: "Luvas", ru: "Перчатки", ko: "장갑", ja: "手袋" },
      Shoes: { es: "Botas", en: "Shoes", fr: "Bottes", de: "Stiefel", pt: "Botas", ru: "Сапоги", ko: "신발", ja: "靴" },
      Cloak: { es: "Capa", en: "Cloak", fr: "Cape", de: "Umhang", pt: "Capa", ru: "Плащ", ko: "망토", ja: "マント" },
      Earrings: { es: "Pendientes", en: "Earrings", fr: "Boucles d'oreilles", de: "Ohrringe", pt: "Brincos", ru: "Серьги", ko: "귀걸이", ja: "耳飾り" },
      Ring: { es: "Anillo", en: "Ring", fr: "Anneau", de: "Ring", pt: "Anel", ru: "Кольцо", ko: "반지", ja: "指輪" },
      Necklace: { es: "Collar", en: "Necklace", fr: "Collier", de: "Halskette", pt: "Colar", ru: "Ожерелье", ko: "목걸이", ja: "首飾り" },
      Bracelet: { es: "Brazalete", en: "Bracelet", fr: "Bracelet", de: "Armreif", pt: "Bracelete", ru: "Браслет", ko: "팔찌", ja: "腕輪" }
    };
    function ranura(sub) {
      var f = RANURA[sub];
      return f ? (f[IDIOMA] || f.en || sub) : (sub || "");
    }
    var ODDS = {
      sub: { es: "Elige la pieza. Los engarces, el vínculo y el Sync salen de su ficha.", en: "Pick the piece. Sockets, binding and Sync come from its sheet.", fr: "Choisis la pièce. Les sertissages, le lien et le Sync viennent de sa fiche.", de: "Wähle das Teil. Fassungen, Bindung und Sync stehen auf seinem Blatt.", pt: "Escolha a peça. Os engastes, o vínculo e o Sync vêm da ficha.", ru: "Выбери предмет. Слоты, привязка и Sync — с его листа.", ko: "장비를 고르세요. 소켓, 결속, 싱크는 그 장비의 정보입니다.", ja: "装備を選ぶ。ソケット、魂の結合、シンクはその装備の情報。" },
      p1: { es: "Manastone en los engarces", en: "Manastones in the sockets", fr: "Manastone dans les sertissages", de: "Manastone in den Fassungen", pt: "Manastone nos engastes", ru: "Манастоны в слотах", ko: "소켓의 마나스톤", ja: "ソケットのマナストーン" },
      p2: { es: "Soul Binding de esa pieza", en: "That piece's Soul Binding", fr: "Soul Binding de cette pièce", de: "Soul Binding dieses Teils", pt: "Soul Binding dessa peça", ru: "Soul Binding этой вещи", ko: "그 장비의 영혼 결속", ja: "その装備の魂の結合" },
      p3: { es: "Sync, si la ficha lo trae", en: "Sync, if the sheet has it", fr: "Sync, si la fiche l'a", de: "Sync, wenn das Blatt ihn hat", pt: "Sync, se a ficha tiver", ru: "Sync, если он есть в листе", ko: "싱크, 정보에 있을 때", ja: "シンク、情報にあるとき" },
      p4: { es: "Theostone al final", en: "Theostone last", fr: "Theostone à la fin", de: "Theostone zum Schluss", pt: "Theostone no fim", ru: "Теостон в конце", ko: "신석은 마지막", ja: "神石は最後" },
      buscar: { es: "Buscar pieza", en: "Find a piece", fr: "Chercher une pièce", de: "Teil suchen", pt: "Buscar peça", ru: "Найти предмет", ko: "장비 찾기", ja: "装備を探す" },
      ph: { es: "Nombre, por ejemplo Ludra", en: "Name, for example Ludra", fr: "Nom, par exemple Ludra", de: "Name, zum Beispiel Ludra", pt: "Nome, por exemplo Ludra", ru: "Имя, например Лудра", ko: "이름, 예: Ludra", ja: "名前、例: Ludra" },
      vacio: { es: "Elige un arma, una armadura o un accesorio.", en: "Pick a weapon, armor or accessory.", fr: "Choisis une arme, une armure ou un accessoire.", de: "Wähle eine Waffe, Rüstung oder ein Accessoire.", pt: "Escolha uma arma, armadura ou acessório.", ru: "Выбери оружие, броню или аксессуар.", ko: "무기, 방어구, 장신구를 고르세요.", ja: "武器、防具、アクセサリを選ぶ。" },
      nada: { es: "Ninguna pieza con ese nombre.", en: "No piece by that name.", fr: "Aucune pièce sous ce nom.", de: "Kein Teil mit diesem Namen.", pt: "Nenhuma peça com esse nome.", ru: "Нет предмета с таким именем.", ko: "그 이름의 장비가 없습니다.", ja: "その名前の装備はありません。" },
      buscando: { es: "Buscando…", en: "Searching…", fr: "Recherche…", de: "Suche…", pt: "A procurar…", ru: "Поиск…", ko: "검색 중…", ja: "検索中…" },
      cargando: { es: "Trayendo la ficha de esta pieza…", en: "Loading this piece's sheet…", fr: "Chargement de la fiche…", de: "Blatt wird geladen…", pt: "Carregando a ficha…", ru: "Загрузка листа…", ko: "이 장비 정보를 불러오는 중…", ja: "この装備の情報を読み込み中…" },
      sin: { es: "Esa pieza no tiene ficha.", en: "That piece has no sheet.", fr: "Cette pièce n'a pas de fiche.", de: "Dieses Teil hat kein Blatt.", pt: "Essa peça não tem ficha.", ru: "У предмета нет листа.", ko: "이 장비의 정보가 없습니다.", ja: "この装備の情報がありません。" },
      mana: { es: "Manastone", en: "Manastone", fr: "Manastone", de: "Manastone", pt: "Manastone", ru: "Манастон", ko: "마나스톤", ja: "マナストーン" },
      teo: { es: "Theostone", en: "Theostone", fr: "Theostone", de: "Theostone", pt: "Theostone", ru: "Теостон", ko: "신석", ja: "神石" },
      alma: { es: "Soul Binding", en: "Soul Binding", fr: "Soul Binding", de: "Soul Binding", pt: "Soul Binding", ru: "Soul Binding", ko: "영혼 결속", ja: "魂の結合" },
      sync: { es: "Sync", en: "Sync", fr: "Sync", de: "Sync", pt: "Sync", ru: "Sync", ko: "싱크", ja: "シンク" },
      sin_mana: { es: "Esta pieza no tiene engarces de manastone.", en: "This piece has no manastone sockets.", fr: "Cette pièce n'a pas de sertissage manastone.", de: "Dieses Teil hat keine Manastone-Fassungen.", pt: "Esta peça não tem engastes de manastone.", ru: "У предмета нет слотов манастона.", ko: "마나스톤 소켓이 없습니다.", ja: "マナストーンのソケットはありません。" },
      sin_teo: { es: "Esta pieza no tiene hueco de piedra sagrada.", en: "This piece has no theostone socket.", fr: "Cette pièce n'a pas d'emplacement theostone.", de: "Dieses Teil hat keine Theostone-Fassung.", pt: "Esta peça não tem encaixe de theostone.", ru: "Нет слота теостона.", ko: "신석 소켓이 없습니다.", ja: "神石のソケットはありません。" },
      sin_alma: { es: "Esta pieza no publica Soul Binding.", en: "This piece publishes no Soul Binding.", fr: "Cette pièce ne publie pas de Soul Binding.", de: "Dieses Teil hat kein Soul Binding.", pt: "Esta peça não publica Soul Binding.", ru: "Нет Soul Binding.", ko: "영혼 결속 정보가 없습니다.", ja: "魂の結合の情報がありません。" },
      alma_nota: { es: "Saca {n} propiedades de {lista}. La barra es el reparto de la ficha. Una propiedad puede ser un efecto de habilidad.", en: "It rolls {n} properties out of {lista}. The bar is the sheet's split. A property can be a skill effect.", fr: "Elle tire {n} propriétés sur {lista}. La barre est le partage de la fiche. Une propriété peut être un effet de compétence.", de: "Sie zieht {n} Eigenschaften aus {lista}. Der Balken ist die Aufteilung des Blatts. Eine Eigenschaft kann ein Skill-Effekt sein.", pt: "Tira {n} propriedades de {lista}. A barra é a partilha da ficha. Uma propriedade pode ser um efeito de habilidade.", ru: "Выпадает {n} свойств из {lista}. Полоса — доля из листа. Свойство может быть эффектом умения.", ko: "{lista}개 중 {n}속성이 나옵니다. 막대는 시트의 비율입니다. 속성은 스킬 효과일 수 있습니다.", ja: "{lista}個から{n}属性。バーはシートの配分。属性はスキル効果にもなります。" },
      alma_simple: { es: "La barra es el reparto de la ficha. Una propiedad puede ser un efecto de habilidad.", en: "The bar is the sheet's split. A property can be a skill effect.", fr: "La barre est le partage de la fiche. Une propriété peut être un effet de compétence.", de: "Der Balken ist die Aufteilung des Blatts. Eine Eigenschaft kann ein Skill-Effekt sein.", pt: "A barra é a partilha da ficha. Uma propriedade pode ser um efeito de habilidade.", ru: "Полоса — доля из листа. Свойство может быть эффектом умения.", ko: "막대는 시트의 비율입니다. 속성은 스킬 효과일 수 있습니다.", ja: "バーはシートの配分。属性はスキル効果にもなります。" },
      sync_si: { es: "Esta pieza tiene Sync. La ficha no publica las líneas ni la tasa.", en: "This piece has Sync. The sheet does not publish the lines or the rate.", fr: "Cette pièce a un Sync. La fiche ne publie ni les lignes ni le taux.", de: "Dieses Teil hat Sync. Das Blatt nennt weder Linien noch Chance.", pt: "Esta peça tem Sync. A ficha não publica as linhas nem a taxa.", ru: "У предмета есть Sync. Лист не публикует линии и шанс.", ko: "이 장비는 싱크가 있습니다. 시트에 라인과 확률이 없습니다.", ja: "この装備にはシンクがある。シートにラインと確率はない。" },
      sync_no: { es: "Esta pieza no trae Sync.", en: "This piece has no Sync.", fr: "Cette pièce n'a pas de Sync.", de: "Dieses Teil hat kein Sync.", pt: "Esta peça não tem Sync.", ru: "У предмета нет Sync.", ko: "이 장비는 싱크가 없습니다.", ja: "この装備にシンクはない。" },
      sync_na: { es: "La ficha no publica Sync.", en: "The sheet does not publish Sync.", fr: "La fiche ne publie pas le Sync.", de: "Das Blatt veröffentlicht kein Sync.", pt: "A ficha não publica Sync.", ru: "Лист не публикует Sync.", ko: "시트에 싱크가 없습니다.", ja: "シートにシンクはない。" },
      elige: { es: "Piedra de este engarce", en: "Stone for this socket", fr: "Pierre de ce sertissage", de: "Stein für diese Fassung", pt: "Pedra deste engaste", ru: "Камень этого слота", ko: "이 소켓의 돌", ja: "このソケットの石" },
      suma: { es: "Suma", en: "Total", fr: "Total", de: "Summe", pt: "Soma", ru: "Сумма", ko: "합계", ja: "合計" },
      catalogo: { es: "Piedras sagradas", en: "Theostones", fr: "Theostones", de: "Theostones", pt: "Theostones", ru: "Теостоны", ko: "신석", ja: "神石" },
      ph_stat: { es: "Estadística de la piedra", en: "Stone stat", fr: "Stat de la pierre", de: "Wert des Steins", pt: "Atributo da pedra", ru: "Стат камня", ko: "돌의 스탯", ja: "石のステータス" },
      ph_teo: { es: "Buscar piedra sagrada", en: "Search a theostone", fr: "Chercher une theostone", de: "Theostone suchen", pt: "Buscar theostone", ru: "Искать теостон", ko: "신석 검색", ja: "神石を探す" }
    };
    function fo(k) {
      var f = ODDS[k] || GRUPOS[k] || GRADO[k];
      if (!f) return k;
      return f[IDIOMA] || f.es || f.en || k;
    }
    function gradoDe(g) {
      return GRADO[g] || { cls: "", es: "G" + g, en: "G" + g };
    }
    function nombreGrado(g) {
      var f = gradoDe(g);
      return f[IDIOMA] || f.es || f.en || ("G" + g);
    }
    function nombreStat(k) {
      var lab = P.labels && P.labels[k];
      return lab ? (lab[IDIOMA] || lab.es || lab.en || k) : k;
    }
    function iconoTeo(i) {
      if (!i) return "";
      return "https://cdn.questlog.gg/aion-2/assets/Game/UI/Resource/Texture/" + i + ".webp";
    }
    function efectoDe(x) {
      var txt = (x.d && (x.d[IDIOMA] || x.d.es || x.d.en)) || "";
      var partes = String(txt).split(/\n/).map(function (s) { return s.trim(); }).filter(Boolean);
      return partes.length ? partes[partes.length - 1] : "";
    }
    function grupoTeo(x) {
      var d = ((x.d && x.d.en) || "").toLowerCase();
      if (d.indexOf("[stun]") >= 0) return "stun";
      if (d.indexOf("[paralyze]") >= 0) return "paralyze";
      if (d.indexOf("[seal]") >= 0) return "seal";
      if (d.indexOf("[blind]") >= 0) return "blind";
      if (d.indexOf("[root]") >= 0) return "root";
      if (d.indexOf("move speed") >= 0) return "slow";
      if (d.indexOf("combat speed") >= 0) return "cast";
      if (d.indexOf("bleed") >= 0) return "bleed";
      if (d.indexOf("poison") >= 0) return "poison";
      if (d.indexOf("aoe") >= 0) return "aoe";
      return "golpe";
    }
    function teosUnicos() {
      var vistos = {};
      var out = [];
      (P.divinas || []).forEach(function (x) {
        var nom = String((x.n && x.n.en) || "").replace(/\s*\(bound\)\s*/ig, "").trim();
        var k = nom + "|" + x.g;
        if (vistos[k]) return;
        vistos[k] = 1;
        out.push(x);
      });
      return out;
    }

    var pieza = null;
    var ficha = null;
    var manaSel = [];
    var teoSel = [];
    var activo = null;
    var statPick = "";
    var grupo = "todas";
    var buscaTimer = 0;
    var buscaGen = 0;
    var cargaGen = 0;
    var teos = teosUnicos();

    var body =
      '<ol class="piedra-pasos">' + ["p1", "p2", "p3", "p4"].map(function (k, i) {
        return "<li><b>" + (i + 1) + "</b><span>" + esc(fo(k)) + "</span></li>";
      }).join("") + "</ol>" +
      '<div class="forja">' +
      '<div class="forja-banco">' +
      '<label class="forja-buscar">' + esc(fo("buscar")) +
      '<input id="piedra-busca" type="search" placeholder="' + esc(fo("ph")) + '" autocomplete="off"></label>' +
      htmlAtajos("piedra-atajos", [HREF_CUCHILLA, HREF_ARCO]) +
      '<div id="piedra-lista" class="forja-lista"></div>' +
      '<div id="piedra-escena"></div>' +
      '<div id="piedra-huecos"></div>' +
      '<div id="piedra-picker" hidden>' +
      '<label class="forja-buscar">' + esc(fo("elige")) +
      '<input id="piedra-q" type="search" placeholder="' + esc(fo("ph_stat")) + '" autocomplete="off"></label>' +
      '<div id="piedra-stats" class="piedra-stats"></div>' +
      '<div id="piedra-pares" class="piedra-pares"></div></div>' +
      '<div id="piedra-suma" class="oficio-resumen"></div>' +
      "</div>" +
      '<aside id="piedra-lado" class="forja-lado"></aside></div>' +
      '<section class="piedra-catalogo"><h2>' + esc(fo("catalogo")) + "</h2>" +
      '<label class="forja-buscar">' + esc(fo("teo")) +
      '<input id="piedra-teo-q" type="search" placeholder="' + esc(fo("ph_teo")) + '" autocomplete="off"></label>' +
      '<div id="piedra-grupos" class="piedra-grupos"></div>' +
      '<div id="piedra-teo" class="teo-grid"></div></section>';
    $("#main").innerHTML = shell("ht.odds.titulo", "ht.odds.sub", body, "progression__manastone-theostone-y-soul-binding");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = fo("sub");

    function huecos() { return (ficha && ficha.huecos) || {}; }
    function pintarEscena() {
      var escena = $("#piedra-escena");
      if (!pieza) {
        escena.innerHTML = '<p class="forja-vacio">' + esc(fo("vacio")) + "</p>";
        return;
      }
      escena.innerHTML =
        '<div class="forja-hueco">' + icoForja(pieza, true) + "</div>" +
        '<h2 class="forja-nombre">' + esc(pieza.label) + "</h2>" +
        lineaEjemplo(pieza.ejemplo) +
        (pieza.sub ? '<p class="oficio-chip">' + esc(ranura(pieza.sub)) + "</p>" : "");
    }
    function socketHtml(tipo, i, sel) {
      var lleno = sel && (tipo === "mana" ? sel.stat : sel.id);
      var on = activo && activo.tipo === tipo && activo.i === i ? " on" : "";
      var cls = "piedra-socket" + on;
      var dentro = "<span>+</span>";
      var cap = "";
      if (tipo === "mana" && sel) {
        var g = gradoDe(sel.grado);
        cls += " " + (g.cls || "");
        dentro = '<img alt="" src="' + MANA_ICO + '"><b>+' + esc(String(sel.valor)) + "</b>" +
          '<button type="button" class="piedra-x" data-limpia="' + tipo + '" data-i="' + i + '" aria-label="×">×</button>';
        cap = nombreStat(sel.stat);
      } else if (tipo === "teo" && sel) {
        var g2 = gradoDe(sel.g);
        cls += " " + (g2.cls || "");
        var src = iconoTeo(sel.i);
        dentro = (src ? '<img alt="" src="' + esc(src) + '">' : "") +
          '<button type="button" class="piedra-x" data-limpia="' + tipo + '" data-i="' + i + '" aria-label="×">×</button>';
        cap = (sel.n && (sel.n[IDIOMA] || sel.n.es || sel.n.en)) || "";
      }
      return '<div class="piedra-cap"><div class="' + cls + '" role="button" tabindex="0" data-' + tipo + '="' + i + '">' +
        dentro + "</div><small>" + esc(cap) + "</small></div>";
    }
    function pintarHuecos() {
      var box = $("#piedra-huecos");
      var h = huecos();
      if (!ficha) { box.innerHTML = ""; return; }
      var html = '<h3 class="oficio-titulo">' + esc(fo("mana")) + "</h3>";
      var n = h.mana;
      if (!n) html += '<p class="forja-vacio">' + esc(fo("sin_mana")) + "</p>";
      else {
        html += '<div class="piedra-sockets">';
        for (var i = 0; i < n; i++) html += socketHtml("mana", i, manaSel[i]);
        html += "</div>";
      }
      html += '<h3 class="oficio-titulo">' + esc(fo("teo")) + "</h3>";
      var tN = h.teo;
      if (!tN) html += '<p class="forja-vacio">' + esc(fo("sin_teo")) + "</p>";
      else {
        html += '<div class="piedra-sockets">';
        for (var j = 0; j < tN; j++) html += socketHtml("teo", j, teoSel[j]);
        html += "</div>";
      }
      box.innerHTML = html;
      var pick = $("#piedra-picker");
      if (pick) pick.hidden = !(activo && activo.tipo === "mana" && n);
      pintarSuma();
      pintarPares();
    }
    function pintarSuma() {
      var box = $("#piedra-suma");
      var tot = {};
      manaSel.forEach(function (s) {
        if (!s) return;
        tot[s.stat] = (tot[s.stat] || 0) + Number(s.valor || 0);
      });
      var keys = Object.keys(tot);
      box.innerHTML = keys.map(function (k) {
        return "<div><span>" + esc(nombreStat(k)) + "</span><b>+" + esc(String(tot[k])) + "</b></div>";
      }).join("");
    }
    function pintarStats() {
      var q = (($("#piedra-q") && $("#piedra-q").value) || "").toLowerCase();
      var keys = Object.keys(P.mana || {}).filter(function (k) {
        return !q || nombreStat(k).toLowerCase().indexOf(q) >= 0 || k.indexOf(q) >= 0;
      }).sort(function (a, b) { return nombreStat(a).localeCompare(nombreStat(b), IDIOMA || "es"); });
      $("#piedra-stats").innerHTML = keys.slice(0, 14).map(function (k) {
        return '<button type="button" class="piedra-stat' + (k === statPick ? " on" : "") + '" data-stat="' + esc(k) + '">' +
          esc(nombreStat(k)) + "</button>";
      }).join("");
    }
    function pintarPares() {
      var box = $("#piedra-pares");
      if (!box) return;
      var pares = (statPick && P.mana[statPick]) || [];
      box.innerHTML = pares.map(function (par) {
        var g = gradoDe(par[1]);
        return '<button type="button" class="piedra-par ' + (g.cls || "") + '" data-valor="' + par[0] + '" data-grado="' + par[1] + '">' +
          esc(nombreGrado(par[1])) + " <b>+" + par[0] + "</b></button>";
      }).join("");
    }
    function notaAlma() {
      var h = huecos();
      if (h.propiedades && h.lista) {
        return fo("alma_nota").replace("{n}", h.propiedades).replace("{lista}", h.lista);
      }
      return fo("alma_simple");
    }
    function pintarLado() {
      var lado = $("#piedra-lado");
      if (!ficha) { lado.innerHTML = ""; return; }
      var lineas = (ficha.soul || []).slice().sort(function (a, b) { return (b.pct || 0) - (a.pct || 0); });
      var max = 0;
      lineas.forEach(function (s) { if ((s.pct || 0) > max) max = s.pct; });
      if (!max) max = 1;
      var alma = '<h3 class="oficio-titulo">' + esc(fo("alma")) + "</h3>";
      if (!lineas.length) alma += '<p class="forja-vacio">' + esc(fo("sin_alma")) + "</p>";
      else {
        alma += '<p class="suave piedra-nota">' + esc(notaAlma()) + "</p><ul class=\"piedra-lineas\">" +
          lineas.map(function (s) {
            var w = Math.max(4, Math.round(((s.pct || 0) / max) * 100));
            return '<li><span class="piedra-nom">' + esc(s.nombre) + '</span><span class="piedra-barra"><i style="width:' + w +
              '%"></i></span><b>' + esc(s.chance || "") + "</b><small>" + esc(s.min || "") + "–" + esc(s.max || "") + "</small></li>";
          }).join("") + "</ul>";
      }
      var sN = huecos().sync;
      var syncTxt = sN === true ? fo("sync_si") : (sN === false ? fo("sync_no") : fo("sync_na"));
      lado.innerHTML = alma + '<h3 class="oficio-titulo">' + esc(fo("sync")) + '</h3><p class="piedra-nota">' + esc(syncTxt) + "</p>";
    }
    function pintarTeo() {
      var q = (($("#piedra-teo-q") && $("#piedra-teo-q").value) || "").toLowerCase();
      var ids = {};
      teos.forEach(function (x) { ids[grupoTeo(x)] = 1; });
      var chips = ["todas"].concat(Object.keys(GRUPOS).filter(function (k) { return k !== "todas" && ids[k]; }));
      $("#piedra-grupos").innerHTML = chips.map(function (k) {
        return '<button type="button" class="piedra-grupo' + (k === grupo ? " on" : "") + '" data-grupo="' + k + '">' +
          esc(GRUPOS[k][IDIOMA] || GRUPOS[k].es) + "</button>";
      }).join("");
      var list = teos.filter(function (x) {
        if (grupo !== "todas" && grupoTeo(x) !== grupo) return false;
        if (!q) return true;
        var nom = ((x.n && (x.n[IDIOMA] || x.n.es || x.n.en)) || "").toLowerCase();
        return nom.indexOf(q) >= 0 || efectoDe(x).toLowerCase().indexOf(q) >= 0;
      });
      $("#piedra-teo").innerHTML = list.map(function (x) {
        var nom = (x.n && (x.n[IDIOMA] || x.n.es || x.n.en)) || "";
        var src = iconoTeo(x.i);
        var g = gradoDe(x.g);
        return '<button type="button" class="teo-card" data-id="' + esc(x.id) + '">' +
          (src ? '<img alt="" src="' + esc(src) + '">' : '<span class="forja-mini letra">' + esc(nom.charAt(0)) + "</span>") +
          "<span><b class=\"" + (g.cls || "") + "\">" + esc(nom) + "</b><small>" + esc(efectoDe(x)) + "</small></span></button>";
      }).join("") || '<p class="forja-vacio">' + esc(fo("nada")) + "</p>";
    }
    function cargar(p) {
      pieza = p;
      if (!p.ejemplo) guardarUltimo("forge-ultimo-odds", p);
      marcarAtajos("piedra-atajos", "data-href", p.href);
      ficha = null;
      manaSel = [];
      teoSel = [];
      activo = null;
      statPick = "";
      $("#piedra-lista").innerHTML = "";
      $("#piedra-escena").innerHTML = avisoTrayendo(p.label);
      $("#piedra-huecos").innerHTML = "";
      $("#piedra-lado").innerHTML = "";
      $("#piedra-suma").innerHTML = "";
      $("#piedra-picker").hidden = true;
      var gen = ++cargaGen;
      api("GET", "/api/datos/ficha?href=" + encodeURIComponent(p.href || "") + "&lang=" + encodeURIComponent(IDIOMA || "es")).then(function (d) {
        if (gen !== cargaGen || !pieza || pieza.href !== p.href) return;
        ficha = d;
        if (d && d.icon) pieza.icon = d.icon;
        var h = huecos();
        manaSel = [];
        teoSel = [];
        var i;
        for (i = 0; i < (h.mana || 0); i++) manaSel.push(null);
        for (i = 0; i < (h.teo || 0); i++) teoSel.push(null);
        activo = h.mana ? { tipo: "mana", i: 0 } : (h.teo ? { tipo: "teo", i: 0 } : null);
        pintarEscena();
        pintarHuecos();
        pintarLado();
        pintarStats();
      }).catch(function () {
        if (gen !== cargaGen) return;
        $("#piedra-escena").innerHTML = '<p class="forja-vacio">' + esc(fo("sin")) + "</p>";
      });
    }
    function buscar() {
      var q = ($("#piedra-busca").value || "").trim();
      var lista = $("#piedra-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      var gen = ++buscaGen;
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fo("buscando"));
      api("GET", "/api/datos/buscar?q=" + encodeURIComponent(q) + "&tipo=objetos&lang=" + encodeURIComponent(IDIOMA || "es") + "&limite=16").then(function (d) {
        if (gen !== buscaGen) return;
        var vistos = {};
        var rows = (d.resultados || []).filter(function (r) {
          if (String(r.icon || "").indexOf("/game/items/equip/") !== 0) return false;
          var k = (r.label_en || r.label) + "|" + (r.sub || "");
          if (vistos[k]) return false;
          vistos[k] = 1;
          return true;
        }).slice(0, 8);
        if (!rows.length) {
          lista.innerHTML = '<p class="forja-vacio">' + esc(fo("nada")) + "</p>";
          return;
        }
        lista.innerHTML = rows.map(function (r, i) {
          return '<button type="button" class="forja-op" data-i="' + i + '">' + icoForja(r, false) +
            "<span><b>" + esc(r.label) + "</b><small>" + esc(ranura(r.sub)) + "</small></span></button>";
        }).join("");
        lista._rows = rows;
      }).catch(function () {
        if (gen !== buscaGen) return;
        lista.innerHTML = '<p class="forja-vacio">' + esc(fo("nada")) + "</p>";
      });
    }
    function ponerTeo(stone) {
      var h = huecos();
      if (!h.teo) return;
      var i = activo && activo.tipo === "teo" ? activo.i : -1;
      if (i < 0) {
        for (var k = 0; k < teoSel.length; k++) if (!teoSel[k]) { i = k; break; }
      }
      if (i < 0) i = 0;
      teoSel[i] = stone;
      activo = { tipo: "teo", i: i };
      pintarHuecos();
    }

    $("#piedra-busca").addEventListener("input", function () {
      clearTimeout(buscaTimer);
      var q = ($("#piedra-busca").value || "").trim();
      var lista = $("#piedra-lista");
      if (q.length < 2) lista.innerHTML = "";
      else if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fo("buscando"));
      buscaTimer = setTimeout(buscar, 220);
    });
    $("#piedra-q").addEventListener("input", pintarStats);
    $("#piedra-teo-q").addEventListener("input", pintarTeo);
    $("#main").addEventListener("click", function (ev) {
      var atajo = pulsoAtajo(ev, "piedra-atajos");
      if (atajo) { cargar(atajo); return; }
      var limpia = ev.target.closest("[data-limpia]");
      if (limpia) {
        ev.stopPropagation();
        var tipo = limpia.getAttribute("data-limpia");
        var idx = +limpia.getAttribute("data-i");
        if (tipo === "mana") manaSel[idx] = null;
        else teoSel[idx] = null;
        pintarHuecos();
        return;
      }
      var op = ev.target.closest("#piedra-lista .forja-op");
      if (op) {
        var row = ($("#piedra-lista")._rows || [])[+op.getAttribute("data-i")];
        if (row) cargar(row);
        return;
      }
      var mana = ev.target.closest("[data-mana]");
      if (mana && ficha) {
        activo = { tipo: "mana", i: +mana.getAttribute("data-mana") };
        pintarHuecos();
        pintarStats();
        return;
      }
      var teo = ev.target.closest("[data-teo]");
      if (teo && ficha) {
        activo = { tipo: "teo", i: +teo.getAttribute("data-teo") };
        pintarHuecos();
        return;
      }
      var st = ev.target.closest("[data-stat]");
      if (st) {
        statPick = st.getAttribute("data-stat");
        pintarStats();
        pintarPares();
        return;
      }
      var par = ev.target.closest("[data-valor]");
      if (par && statPick && activo && activo.tipo === "mana") {
        manaSel[activo.i] = { stat: statPick, valor: +par.getAttribute("data-valor"), grado: +par.getAttribute("data-grado") };
        var h = huecos();
        if (activo.i + 1 < (h.mana || 0)) activo = { tipo: "mana", i: activo.i + 1 };
        pintarHuecos();
        return;
      }
      var grupoBtn = ev.target.closest("[data-grupo]");
      if (grupoBtn) {
        grupo = grupoBtn.getAttribute("data-grupo");
        pintarTeo();
        return;
      }
      var card = ev.target.closest(".teo-card");
      if (card) {
        var id = card.getAttribute("data-id");
        var stone = null;
        teos.forEach(function (x) { if (String(x.id) === String(id)) stone = x; });
        if (stone) ponerTeo(stone);
      }
    });
    pintarEscena();
    pintarTeo();
    arrancarPieza("forge-ultimo-odds", HREF_CUCHILLA, cargar);
  }

  /* ---------- Drops ---------- */
  function renderDrops() {
    var FOTO = {
      "Krao Cave": "img/guias/d_kraocave.webp",
      "Urugugu Canyon": "img/guias/d_urugugucanyon.webp",
      "Fire Temple": "img/guias/d_firetemple.webp",
      "Draupnir": "img/guias/d_draupnir.webp",
      "Vakron Sky Island": "img/guias/c07c.jpg",
      "Ferocious Horn Den": "img/guias/ss00.jpg",
      "Dying Dramata's Nest": "img/guias/c04b.jpg",
      "Cradle of Nihility": "img/guias/cmv3a.jpg",
      "Hall of Illusion": "img/guias/cmv1a.jpg",
      "Azure Breath Island": "img/guias/c04a.jpg",
      "Citadel of the Fallen Daeva": "img/guias/cmv4a.jpg",
      "Abyssal Forge: Ludra": "img/guias/c06a.jpg",
      "Chalice of Muspel": "img/guias/ss05.jpg",
      "Corroded Decontamination Facility": "img/guias/c06b.jpg"
    };
    var NOMBRE = {
      "Krao Cave": { es: "Cueva de Krao", fr: "Grotte de Krao", de: "Kraohöhle", pt: "Caverna de Krao", ru: "Пещера Крао", ko: "크라오 동굴", ja: "クラオ洞窟", en: "Krao Cave" },
      "Urugugu Canyon": { es: "Cañón de Urugugu", fr: "Canyon Urugugu", de: "Uruguguschlucht", pt: "Desfiladeiro de Urugugu", ru: "Ущелье Уругугу", ko: "우루구구 협곡", ja: "ウルググ峡谷", en: "Urugugu Canyon" },
      "Fire Temple": { es: "Templo de Fuego", fr: "Temple Divin du Feu", de: "Feuertempel", pt: "Templo Divino do Fogo", ru: "Храм огня", ko: "불의 신전", ja: "炎の神殿", en: "Fire Temple" },
      "Draupnir": { es: "Draupnir", fr: "Draupnir", de: "Draupnir", pt: "Draupnir", ru: "Драупнир", ko: "드라웁니르", ja: "ドラウプニル", en: "Draupnir" },
      "Vakron Sky Island": { es: "Isla Aérea de Vakron", fr: "Île Céleste de Vakron", de: "Vakrons Luftinsel", pt: "Ilha Aérea de Vakron", ru: "Парящий остров Вакрона", ko: "바크론의 공중섬", ja: "バクロンの空中島", en: "Vakron Sky Island" },
      "Ferocious Horn Den": { es: "Caverna del Cuerno Feroz", fr: "Grotte de la Corne Féroce", de: "Grimmhornhöhle", pt: "Gruta do Chifre Feroz", ru: "Логово Свирепого Рога", ko: "사나운 뿔 암굴", ja: "獰猛な角岩窟", en: "Ferocious Horn Den" },
      "Dying Dramata's Nest": { es: "Nido del Dramata Muerto", fr: "Nid du Dramata Mort", de: "Nest des toten Dramatha", pt: "Ninho de Dramata Morto", ru: "Гнездо мёртвой драматы", ko: "죽은 드라마타의 둥지", ja: "死んだドラマタの巣", en: "Dying Dramata's Nest" },
      "Cradle of Nihility": { es: "Cuna de la Nada", fr: "Berceau du Néant", de: "Wiege des Nichts", pt: "Berço do Vazio", ru: "Колыбели небытия", ko: "무의 요람", ja: "武の揺りかご", en: "Cradle of Nihility" },
      "Hall of Illusion": { es: "Corredor de la Ilusión", fr: "Corridor d'Illusion", de: "Illusionskorridor", pt: "Corredor da Ilusão", ru: "Галерея иллюзий", ko: "환영의 회랑", ja: "幻影の回廊", en: "Hall of Illusion" },
      "Azure Breath Island": { es: "Isla del Aliento Azur", fr: "Île du Souffle Azur", de: "Insel des Blauatems", pt: "Ilha do Sopro Azul", ru: "Остров лазурного дыхания", ko: "푸른 숨의 섬", ja: "青い息の島", en: "Azure Breath Island" },
      "Citadel of the Fallen Daeva": { es: "Ciudadela del Daeva Caído", en: "Citadel of the Fallen Daeva" },
      "Abyssal Forge: Ludra": { es: "Forja Abismal: Ludra", fr: "Reforge de l'Abîme : Ludra", de: "Abgrundsveredelung: Ludra", ko: "심연의 재련: 루드라", ja: "深淵の再錬：ルドラ", en: "Abyssal Forge: Ludra" },
      "Chalice of Muspel": { es: "Cáliz de Muspel", fr: "Calice de Muspel", de: "Kelch von Muspel", pt: "Cálice de Muspel", ru: "Чаша Мусфеля", ko: "무스펠의 성배", ja: "ムスフェルの聖杯", en: "Chalice of Muspel" },
      "Corroded Decontamination Facility": { es: "Purificatorio de Erosión", fr: "Sanctuaire de Purification de l'Érosion", de: "Läuterungsstätte der Korrosion", pt: "Posto de Purificação da Erosão", ru: "Чистилище скверны", ko: "침식의 정화소", ja: "侵食の浄化所", en: "Corroded Decontamination Facility" }
    };
    var MODO = {
      Exploration: { es: "Exploración", fr: "Exploration", de: "Erkundung", pt: "Exploração", ru: "Исследование", ko: "탐사", ja: "探索", en: "Exploration" },
      Conquest: { es: "Conquista", fr: "Conquête", de: "Eroberung", pt: "Conquista", ru: "Завоевание", ko: "정복", ja: "征服", en: "Conquest" },
      Normal: { es: "Normal", fr: "Normal", de: "Normal", pt: "Normal", ru: "Обычный", ko: "일반", ja: "ノーマル", en: "Normal" },
      Hard: { es: "Difícil", fr: "Difficile", de: "Schwer", pt: "Difícil", ru: "Сложный", ko: "어려움", ja: "ハード", en: "Hard" },
      "Conquest [Hard]": { es: "Conquista difícil", fr: "Conquête difficile", de: "Eroberung schwer", pt: "Conquista difícil", ru: "Завоевание сложное", ko: "정복 어려움", ja: "征服ハード", en: "Conquest Hard" }
    };
    var CUBO = {
      sub: { es: "Elige la mazmorra. El cubo, la energía y el premio son los de su ficha.", en: "Pick the dungeon. The cube, the energy and the prize are the ones on its sheet.", fr: "Choisis le donjon. Le cube, l'énergie et le prix sont ceux de sa fiche.", de: "Wähle den Dungeon. Würfel, Energie und Preis stehen auf seinem Blatt.", pt: "Escolha a masmorra. O cubo, a energia e o prémio são os da ficha.", ru: "Выбери подземелье. Куб, энергия и награда — с его листа.", ko: "던전을 고르세요. 큐브, 에너지, 보상은 그 시트의 값입니다.", ja: "ダンジョンを選ぶ。キューブ、エネルギー、報酬はその情報どおり。" },
      buscar: { es: "Buscar mazmorra", en: "Find a dungeon", fr: "Chercher un donjon", de: "Dungeon suchen", pt: "Buscar masmorra", ru: "Найти подземелье", ko: "던전 찾기", ja: "ダンジョンを探す" },
      ph: { es: "Nombre, por ejemplo Krao", en: "Name, for example Krao", fr: "Nom, par exemple Krao", de: "Name, zum Beispiel Krao", pt: "Nome, por exemplo Krao", ru: "Имя, например Крао", ko: "이름, 예: 크라오", ja: "名前、例: クラオ" },
      vacio: { es: "Elige una mazmorra.", en: "Pick a dungeon.", fr: "Choisis un donjon.", de: "Wähle einen Dungeon.", pt: "Escolha uma masmorra.", ru: "Выбери подземелье.", ko: "던전을 고르세요.", ja: "ダンジョンを選ぶ。" },
      nada: { es: "Ninguna mazmorra con ese nombre.", en: "No dungeon by that name.", fr: "Aucun donjon sous ce nom.", de: "Kein Dungeon mit diesem Namen.", pt: "Nenhuma masmorra com esse nome.", ru: "Нет подземелья с таким именем.", ko: "그 이름의 던전이 없습니다.", ja: "その名前のダンジョンはありません。" },
      buscando: { es: "Buscando…", en: "Searching…", fr: "Recherche…", de: "Suche…", pt: "A procurar…", ru: "Поиск…", ko: "검색 중…", ja: "検索中…" },
      cargando: { es: "Trayendo la tabla de cubos…", en: "Loading the cube table…", fr: "Chargement de la table des cubes…", de: "Würfeltabelle wird geladen…", pt: "Carregando a tabela de cubos…", ru: "Загрузка таблицы кубов…", ko: "큐브 표를 불러오는 중…", ja: "キューブ表を読み込み中…" },
      sin_tabla: { es: "La tabla de cubos no ha llegado.", en: "The cube table did not load.", fr: "La table des cubes n'est pas arrivée.", de: "Die Würfeltabelle kam nicht an.", pt: "A tabela de cubos não chegou.", ru: "Таблица кубов не загрузилась.", ko: "큐브 표를 불러오지 못했습니다.", ja: "キューブ表が届きませんでした。" },
      energia: { es: "Energía", en: "Energy", fr: "Énergie", de: "Energie", pt: "Energia", ru: "Энергия", ko: "에너지", ja: "エネルギー" },
      hasta: { es: "Cubos hasta el premio", en: "Cubes to the prize", fr: "Cubes jusqu'au prix", de: "Würfel bis zum Preis", pt: "Cubos até o prémio", ru: "Кубов до награды", ko: "보상까지 큐브", ja: "報酬までのキューブ" },
      kinah: { es: "Kinah del cubo", en: "Cube Kinah", fr: "Kinah du cube", de: "Kinah des Würfels", pt: "Kinah do cubo", ru: "Кина куба", ko: "큐브 키나", ja: "キューブのキナ" },
      premio: { es: "Premio", en: "Prize", fr: "Prix", de: "Preis", pt: "Prémio", ru: "Награда", ko: "보상", ja: "報酬" },
      abiertos: { es: "Cubos abiertos", en: "Cubes opened", fr: "Cubes ouverts", de: "Geöffnete Würfel", pt: "Cubos abertos", ru: "Открыто кубов", ko: "연 큐브", ja: "開けたキューブ" },
      falta: { es: "Faltan", en: "Left", fr: "Reste", de: "Fehlen", pt: "Faltam", ru: "Осталось", ko: "남음", ja: "残り" },
      sin_cubos: { es: "Esta ficha no publica cuántos cubos faltan para el premio.", en: "This sheet does not publish how many cubes are left to the prize.", fr: "Cette fiche ne publie pas combien de cubes manquent pour le prix.", de: "Dieses Blatt sagt nicht, wie viele Würfel bis zum Preis fehlen.", pt: "Esta ficha não publica quantos cubos faltam para o prémio.", ru: "Лист не пишет, сколько кубов до награды.", ko: "시트에 보상까지 남은 큐브 수가 없습니다.", ja: "シートに報酬までのキューブ数はありません。" },
      asterisco: { es: "El asterisco: ese cofre aún no está en la tabla. El kinah es la cifra de referencia.", en: "The asterisk: that chest is not in the table yet. The Kinah is the reference figure.", fr: "L'astérisque : ce coffre n'est pas encore dans la table. Le kinah est le chiffre de référence.", de: "Der Stern: diese Truhe steht noch nicht in der Tabelle. Das Kinah ist die Referenzzahl.", pt: "O asterisco: esse baú ainda não está na tabela. O kinah é o valor de referência.", ru: "Звёздочка: этого сундука ещё нет в таблице. Кина — справочная.", ko: "별표: 그 상자는 아직 표에 없습니다. 키나는 참고 수치입니다.", ja: "星印: その箱はまだ表にありません。キナは参考値です。" },
      farm: { es: "Dónde sale", en: "Where it drops", fr: "Où ça tombe", de: "Wo es fällt", pt: "Onde sai", ru: "Где падает", ko: "어디서 나오나", ja: "どこで出るか" },
      ph_item: { es: "Objeto, por ejemplo Ludra u odyle", en: "Item, for example Ludra or odyle", fr: "Objet, par exemple Ludra ou odyle", de: "Gegenstand, zum Beispiel Ludra oder Odyle", pt: "Item, por exemplo Ludra ou odyle", ru: "Предмет, например Лудра или одил", ko: "아이템, 예: Ludra 또는 오딜", ja: "アイテム、例: ルドラかオディル" },
      sin_drop: { es: "Esta ficha no publica botín de mazmorra.", en: "This sheet does not publish dungeon loot.", fr: "Cette fiche ne publie pas de butin de donjon.", de: "Dieses Blatt veröffentlicht keine Dungeon-Beute.", pt: "Esta ficha não publica saque de masmorra.", ru: "Лист не публикует добычу подземелья.", ko: "시트에 던전 전리품이 없습니다.", ja: "シートにダンジョン報酬はありません。" },
      mapa: { es: "Ver en el mapa", en: "See on the map", fr: "Voir sur la carte", de: "Auf der Karte", pt: "Ver no mapa", ru: "На карте", ko: "지도에서 보기", ja: "地図で見る" },
      por_vez: { es: "por vez", en: "per clear", fr: "par passage", de: "pro Lauf", pt: "por vez", ru: "за заход", ko: "1회당", ja: "1回あたり" }
    };
    function cu(k) {
      var f = CUBO[k];
      return (f && (f[IDIOMA] || f.es || f.en)) || k;
    }
    function nombreDun(en) {
      var f = NOMBRE[en];
      return f ? (f[IDIOMA] || f.en || en) : en;
    }
    function nombreModo(modo) {
      var f = MODO[modo];
      if (f) return f[IDIOMA] || f.en || modo;
      var tr = /^Transcendence Stage (\d+)$/.exec(modo || "");
      if (tr) {
        var base = { es: "Trascendencia", fr: "Transcendance", de: "Transzendenz", pt: "Transcendência", ru: "Трансцендентность", ko: "초월", ja: "超越", en: "Transcendence" };
        return (base[IDIOMA] || base.en) + " " + tr[1];
      }
      return modo || "";
    }
    function numCelda(texto) {
      var s = String(texto == null ? "" : texto).trim();
      if (!s || s === "—" || s === "-") return null;
      var m = s.replace(/[, ]/g, "").match(/\d+/);
      return m ? parseInt(m[0], 10) : null;
    }
    function claveCubo(dun, modo) { return dun + "|" + modo; }
    function leerAbiertos() {
      try { return JSON.parse(localStorage.getItem("forge-cubos-abiertos") || "{}") || {}; }
      catch (e) { return {}; }
    }
    function guardarAbiertos(map) {
      try { localStorage.setItem("forge-cubos-abiertos", JSON.stringify(map)); } catch (e) {}
    }

    var tabla = null;
    var mazmorras = [];
    var actual = null;
    var modoIdx = 0;
    var abiertos = leerAbiertos();
    var pieza = null;
    var fichaItem = null;
    var buscaTimer = 0;
    var buscaGen = 0;
    var itemGen = 0;
    function htmlDunAtajos() {
      var nombres = ["Krao Cave", "Fire Temple", "Draupnir"];
      return '<div id="cubo-atajos" class="forja-atajos">' + nombres.map(function (en) {
        var foto = FOTO[en] || "";
        var img = foto
          ? '<img class="forja-mini" alt="" src="' + esc(foto) + '">'
          : '<span class="forja-mini letra">' + esc(nombreDun(en).charAt(0)) + "</span>";
        return '<button type="button" class="forja-atajo" data-en="' + esc(en) + '">' + img +
          "<b>" + esc(nombreDun(en)) + "</b></button>";
      }).join("") + "</div>";
    }

    var body =
      '<div class="forja">' +
      '<div class="forja-banco">' +
      '<label class="forja-buscar">' + esc(cu("buscar")) +
      '<input id="cubo-q" type="search" placeholder="' + esc(cu("ph")) + '" autocomplete="off"></label>' +
      htmlDunAtajos() +
      '<div id="cubo-lista" class="forja-lista"></div>' +
      '<div id="cubo-escena"></div>' +
      "</div>" +
      '<aside id="cubo-lado" class="forja-lado"></aside></div>' +
      '<section class="piedra-catalogo">' +
      '<h2>' + esc(cu("farm")) + "</h2>" +
      '<label class="forja-buscar">' +
      '<input id="farm-q" type="search" placeholder="' + esc(cu("ph_item")) + '" autocomplete="off"></label>' +
      htmlAtajos("farm-atajos", [HREF_OD, HREF_CUCHILLA]) +
      '<div id="farm-lista" class="forja-lista"></div>' +
      '<div id="farm-escena"></div></section>';
    $("#main").innerHTML = shell("ht.drops.titulo", "ht.drops.sub", body, "dungeons__recompensas-de-mazmorra-el-cubo-y-el-contador-de-pity");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = cu("sub");
    var cuboPedido = null;
    var ejemploCubo = false;
    function leerCubo() {
      try {
        var o = JSON.parse(localStorage.getItem("forge-ultimo-cubo") || "null");
        if (!o || !o.en) return null;
        return o;
      } catch (e) { return null; }
    }
    function guardarCubo() {
      if (!actual || ejemploCubo) return;
      var fila = filaActual();
      try {
        localStorage.setItem("forge-ultimo-cubo", JSON.stringify({ en: actual.en, modo: fila ? fila.modo : "" }));
      } catch (e2) {}
    }
    function modoPreferido(row, modo) {
      var i;
      if (modo) {
        for (i = 0; i < row.modos.length; i++) if (row.modos[i].modo === modo) return i;
      }
      for (i = 0; i < row.modos.length; i++) if (row.modos[i].modo === "Conquest") return i;
      for (i = 0; i < row.modos.length; i++) if (row.modos[i].modo === "Normal") return i;
      return 0;
    }
    function pedirDun(en, modo, ejemplo) {
      cuboPedido = { en: en, modo: modo || "", ejemplo: !!ejemplo };
      $("#cubo-escena").innerHTML = avisoTrayendo(nombreDun(en));
      $("#cubo-lado").innerHTML = "";
      if (mazmorras.length) aplicarCubo();
    }
    function aplicarCubo() {
      if (!cuboPedido) return;
      var pedido = cuboPedido;
      var row = null;
      mazmorras.forEach(function (d) { if (d.en === pedido.en) row = d; });
      cuboPedido = null;
      if (!row) {
        $("#cubo-escena").innerHTML = '<p class="forja-vacio">' + esc(cu("vacio")) + "</p>";
        return;
      }
      actual = row;
      ejemploCubo = !!pedido.ejemplo;
      modoIdx = modoPreferido(row, pedido.modo);
      if (!ejemploCubo) guardarCubo();
      $("#cubo-lista").innerHTML = "";
      pintarCubo();
    }

    function grupos(mods) {
      var out = [];
      var idx = {};
      (mods || []).forEach(function (m) {
        if (idx[m.dungeon] == null) {
          idx[m.dungeon] = out.length;
          out.push({ en: m.dungeon, modos: [] });
        }
        out[idx[m.dungeon]].modos.push(m);
      });
      return out;
    }
    function filaActual() {
      if (!actual) return null;
      return actual.modos[modoIdx] || actual.modos[0] || null;
    }
    function pintarLista(q) {
      var lista = $("#cubo-lista");
      var nq = (q || "").toLowerCase();
      var rows = mazmorras.filter(function (d) {
        if (!nq) return false;
        return nombreDun(d.en).toLowerCase().indexOf(nq) >= 0 || d.en.toLowerCase().indexOf(nq) >= 0;
      }).slice(0, 8);
      if ((q || "").trim().length < 2) { lista.innerHTML = ""; return; }
      if (!rows.length) {
        lista.innerHTML = '<p class="forja-vacio">' + esc(cu("nada")) + "</p>";
        return;
      }
      lista.innerHTML = rows.map(function (d, i) {
        var foto = FOTO[d.en] ? '<img class="forja-mini" alt="" src="' + esc(FOTO[d.en]) + '">' : '<span class="forja-mini letra">' + esc(nombreDun(d.en).charAt(0)) + "</span>";
        return '<button type="button" class="forja-op" data-dun="' + i + '">' + foto +
          "<span><b>" + esc(nombreDun(d.en)) + "</b><small>" + d.modos.length + "</small></span></button>";
      }).join("");
      lista._rows = rows;
    }
    function pintarCubo() {
      var escena = $("#cubo-escena");
      var lado = $("#cubo-lado");
      if (!actual) {
        escena.innerHTML = '<p class="forja-vacio">' + esc(cu("vacio")) + "</p>";
        lado.innerHTML = "";
        return;
      }
      var fila = filaActual();
      var foto = FOTO[actual.en];
      var chips = actual.modos.map(function (m, i) {
        return '<button type="button" class="piedra-grupo' + (i === modoIdx ? " on" : "") + '" data-modo="' + i + '">' +
          esc(nombreModo(m.modo)) + "</button>";
      }).join("");
      escena.innerHTML =
        '<div class="forja-hueco' + (foto ? " cubo-foto" : "") + '"' +
        (foto ? ' style="background-image:url(\'' + esc(foto) + '\')"' : "") + "></div>" +
        '<h2 class="forja-nombre">' + esc(nombreDun(actual.en)) + "</h2>" +
        lineaEjemplo(ejemploCubo) +
        '<div class="piedra-grupos cubo-modos">' + chips + "</div>";
      if (!fila) { lado.innerHTML = ""; return; }
      var tope = numCelda(fila.cubos);
      var estrella = /\*/.test(String(fila.kinah || "") + String(fila.premio || "") + String(fila.cubos || ""));
      var clave = claveCubo(actual.en, fila.modo);
      var n = Math.max(0, Number(abiertos[clave]) || 0);
      var falta = tope == null ? null : Math.max(0, tope - n);
      var ancho = tope ? Math.min(100, Math.round(n / tope * 100)) : 0;
      var premio = String(fila.premio || "").trim();
      var muestraPremio = premio && premio !== "—" && premio !== "-";
      lado.innerHTML =
        '<div class="oficio-resumen cubo-nums">' +
        '<div><span>' + esc(cu("energia")) + "</span><b>" + esc(String(fila.energia || "—")) + "</b></div>" +
        '<div><span>' + esc(cu("hasta")) + "</span><b>" + esc(tope == null ? "—" : String(tope)) + "</b></div>" +
        '<div><span>' + esc(cu("kinah")) + "</span><b>" + esc(String(fila.kinah || "—")) + "</b></div>" +
        (falta == null ? "" : '<div><span>' + esc(cu("falta")) + "</span><b class=\"oficio-cero\" id=\"cubo-falta\">" + falta + "</b></div>") +
        "</div>" +
        (tope == null ? '<p class="piedra-nota">' + esc(cu("sin_cubos")) + "</p>" :
          '<div class="oficio-progreso" aria-hidden="true"><i id="cubo-barra" style="width:' + ancho + '%"></i></div>' +
          '<div class="oficio-cantidad"><span>' + esc(cu("abiertos")) + "</span>" +
          '<button type="button" class="boton chico" id="cubo-menos">−</button>' +
          '<input id="cubo-n" type="number" min="0" inputmode="numeric" value="' + n + '">' +
          '<button type="button" class="boton chico" id="cubo-mas">+</button></div>') +
        (muestraPremio ? '<p class="piedra-nota"><b>' + esc(cu("premio")) + "</b> " + esc(premio) + "</p>" : "") +
        (estrella ? '<p class="piedra-nota">' + esc(cu("asterisco")) + "</p>" : "");
      marcarAtajos("cubo-atajos", "data-en", actual.en);
    }
    function fijarAbiertos(n) {
      var fila = filaActual();
      if (!actual || !fila) return;
      abiertos[claveCubo(actual.en, fila.modo)] = Math.max(0, n);
      guardarAbiertos(abiertos);
      var tope = numCelda(fila.cubos);
      var falta = tope == null ? null : Math.max(0, tope - abiertos[claveCubo(actual.en, fila.modo)]);
      var el = $("#cubo-falta");
      if (el && falta != null) el.textContent = String(falta);
      var bar = $("#cubo-barra");
      if (bar && tope) bar.style.width = Math.min(100, Math.round(abiertos[claveCubo(actual.en, fila.modo)] / tope * 100)) + "%";
      var inp = $("#cubo-n");
      if (inp && document.activeElement !== inp) inp.value = String(abiertos[claveCubo(actual.en, fila.modo)]);
    }
    function esRecoleccion(p) {
      var t = ((p && (p.label_en || p.label)) || "") + " " + ((p && p.sub) || "");
      return /odyle|ruby|rub[ií]|orichalcum|aria|asvata|zaif/i.test(t);
    }
    function qMapa(p) {
      var t = ((p && (p.label_en || p.label)) || "");
      if (/ruby|rub[ií]/i.test(t)) return "ruby";
      if (/odyle/i.test(t)) return "Odyle";
      if (/orichalcum/i.test(t)) return "Orichalcum";
      if (/aria/i.test(t)) return "Aria";
      if (/asvata/i.test(t)) return "Asvata";
      if (/zaif/i.test(t)) return "Zaif";
      return t;
    }
    function pintarFarm() {
      var box = $("#farm-escena");
      if (!pieza) { box.innerHTML = ""; return; }
      var drops = (fichaItem && fichaItem.drops) || [];
      var mapa = "";
      if (esRecoleccion(pieza)) {
        var lang = (typeof IDIOMA === "string" && IDIOMA) ? IDIOMA : "es";
        mapa = '<p><a class="boton chico" href="mapa.html?c=recoleccion&q=' + encodeURIComponent(qMapa(pieza)) +
          "&lang=" + encodeURIComponent(lang) + '">' + esc(cu("mapa")) + "</a></p>";
      }
      var max = 0;
      drops.forEach(function (s) { if ((s.pct || 0) > max) max = s.pct; });
      if (!max) max = 1;
      var lista = drops.length ? '<ul class="piedra-lineas">' + drops.map(function (s) {
        var w = Math.max(4, Math.round(((s.pct || 0) / max) * 100));
        return "<li><span class=\"piedra-nom\">" + esc(s.nombre) + '</span><span class="piedra-barra"><i style="width:' + w +
          '%"></i></span><b>' + esc(s.chance || "") + "</b></li>";
      }).join("") + "</ul>" : (mapa ? "" : '<p class="forja-vacio">' + esc(cu("sin_drop")) + "</p>");
      box.innerHTML =
        '<div class="forja-hueco cubo-item">' + icoForja(pieza, true) + "</div>" +
        '<h2 class="forja-nombre">' + esc(pieza.label) + "</h2>" +
        lista + mapa;
    }
    function cargarItem(p) {
      pieza = p;
      if (!p.ejemplo) guardarUltimo("forge-ultimo-farm", p);
      marcarAtajos("farm-atajos", "data-href", p.href);
      fichaItem = null;
      $("#farm-lista").innerHTML = "";
      $("#farm-escena").innerHTML = avisoTrayendo(p.label);
      var gen = ++itemGen;
      api("GET", "/api/datos/ficha?href=" + encodeURIComponent(p.href || "") + "&lang=" + encodeURIComponent(IDIOMA || "es")).then(function (d) {
        if (gen !== itemGen || !pieza || pieza.href !== p.href) return;
        fichaItem = d;
        if (d && d.icon) pieza.icon = d.icon;
        pintarFarm();
      }).catch(function () {
        if (gen !== itemGen) return;
        pintarFarm();
      });
    }
    function buscarItem() {
      var q = ($("#farm-q").value || "").trim();
      var lista = $("#farm-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      var gen = ++buscaGen;
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(cu("buscando"));
      api("GET", "/api/datos/buscar?q=" + encodeURIComponent(q) + "&tipo=objetos&lang=" + encodeURIComponent(IDIOMA || "es") + "&limite=16").then(function (d) {
        if (gen !== buscaGen) return;
        var vistos = {};
        var rows = (d.resultados || []).filter(function (r) {
          var k = (r.label_en || r.label) + "|" + (r.sub || "");
          if (vistos[k]) return false;
          vistos[k] = 1;
          return true;
        }).slice(0, 8);
        if (!rows.length) {
          lista.innerHTML = '<p class="forja-vacio">' + esc(cu("nada")) + "</p>";
          return;
        }
        lista.innerHTML = rows.map(function (r, i) {
          return '<button type="button" class="forja-op" data-item="' + i + '">' + icoForja(r, false) +
            "<span><b>" + esc(r.label) + "</b><small>" + esc(r.sub || "") + "</small></span></button>";
        }).join("");
        lista._rows = rows;
      }).catch(function () {
        if (gen !== buscaGen) return;
        lista.innerHTML = '<p class="forja-vacio">' + esc(cu("nada")) + "</p>";
      });
    }

    var cuboInicial = leerCubo();
    if (cuboInicial) cuboPedido = { en: cuboInicial.en, modo: cuboInicial.modo || "", ejemplo: false };
    else cuboPedido = { en: "Krao Cave", modo: "Conquest", ejemplo: true };
    $("#cubo-escena").innerHTML = avisoTrayendo(nombreDun(cuboPedido.en));
    api("GET", "/api/datos/cubos").then(function (d) {
      tabla = d;
      mazmorras = grupos(d.modos || []);
      var qLista = ($("#cubo-q").value || "").trim();
      if (qLista.length >= 2) pintarLista(qLista);
      if (!cuboPedido) cuboPedido = { en: "Krao Cave", modo: "Conquest", ejemplo: true };
      aplicarCubo();
    }).catch(function () {
      $("#cubo-escena").innerHTML = '<p class="forja-vacio">' + esc(cu("sin_tabla")) + "</p>";
    });

    $("#cubo-q").addEventListener("input", function () {
      pintarLista(($("#cubo-q").value || "").trim());
    });
    $("#farm-q").addEventListener("input", function () {
      clearTimeout(buscaTimer);
      var q = ($("#farm-q").value || "").trim();
      var lista = $("#farm-lista");
      if (q.length < 2) lista.innerHTML = "";
      else if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(cu("buscando"));
      buscaTimer = setTimeout(buscarItem, 220);
    });
    $("#main").addEventListener("click", function (ev) {
      var chipDun = ev.target.closest("#cubo-atajos .forja-atajo");
      if (chipDun) { pedirDun(chipDun.getAttribute("data-en"), "", false); return; }
      var farmAt = pulsoAtajo(ev, "farm-atajos");
      if (farmAt) { cargarItem(farmAt); return; }
      var dun = ev.target.closest("#cubo-lista .forja-op");
      if (dun) {
        var row = ($("#cubo-lista")._rows || [])[+dun.getAttribute("data-dun")];
        if (row) pedirDun(row.en, "", false);
        return;
      }
      var modo = ev.target.closest("[data-modo]");
      if (modo && actual) {
        modoIdx = +modo.getAttribute("data-modo");
        ejemploCubo = false;
        guardarCubo();
        pintarCubo();
        return;
      }
      if (ev.target.closest("#cubo-mas")) {
        var fila = filaActual();
        if (!fila) return;
        fijarAbiertos((Number(abiertos[claveCubo(actual.en, fila.modo)]) || 0) + 1);
        var inp = $("#cubo-n");
        if (inp) inp.value = String(abiertos[claveCubo(actual.en, fila.modo)]);
        return;
      }
      if (ev.target.closest("#cubo-menos")) {
        var fila2 = filaActual();
        if (!fila2) return;
        fijarAbiertos((Number(abiertos[claveCubo(actual.en, fila2.modo)]) || 0) - 1);
        var inp2 = $("#cubo-n");
        if (inp2) inp2.value = String(abiertos[claveCubo(actual.en, fila2.modo)]);
        return;
      }
      var item = ev.target.closest("#farm-lista .forja-op");
      if (item) {
        var piezaRow = ($("#farm-lista")._rows || [])[+item.getAttribute("data-item")];
        if (piezaRow) cargarItem(piezaRow);
      }
    });
    $("#main").addEventListener("input", function (ev) {
      if (ev.target.id !== "cubo-n" || !actual) return;
      var fila = filaActual();
      if (!fila) return;
      fijarAbiertos(Math.floor(Number(ev.target.value) || 0));
    });
    var farmPrev = leerUltimo("forge-ultimo-farm");
    if (farmPrev && farmPrev.href) cargarItem(localizarPieza(farmPrev));
  }

  /* ---------- Potential / Amplify / Transfer ---------- */
  function renderPotential() {
    var RANURA = {
      Greatsword: { es: "Espadón", en: "Greatsword", fr: "Espadon", de: "Großschwert", pt: "Montante", ru: "Двуручный меч", ko: "대검", ja: "大剣" },
      Longsword: { es: "Espada larga", en: "Longsword", fr: "Épée longue", de: "Langschwert", pt: "Espada longa", ru: "Длинный меч", ko: "장검", ja: "長剣" },
      Dagger: { es: "Daga", en: "Dagger", fr: "Dague", de: "Dolch", pt: "Adaga", ru: "Кинжал", ko: "단검", ja: "短剣" },
      Bow: { es: "Arco", en: "Bow", fr: "Arc", de: "Bogen", pt: "Arco", ru: "Лук", ko: "활", ja: "弓" },
      Spellbook: { es: "Libro de hechizos", en: "Spellbook", fr: "Grimoire", de: "Zauberbuch", pt: "Livro de feitiços", ru: "Книга заклинаний", ko: "마법서", ja: "魔導書" },
      Orb: { es: "Orbe", en: "Orb", fr: "Orbe", de: "Kugel", pt: "Orbe", ru: "Сфера", ko: "오브", ja: "オーブ" },
      Mace: { es: "Maza", en: "Mace", fr: "Masse", de: "Streitkolben", pt: "Maça", ru: "Булава", ko: "메이스", ja: "メイス" },
      Staff: { es: "Báculo", en: "Staff", fr: "Bâton", de: "Stab", pt: "Cajado", ru: "Посох", ko: "지팡이", ja: "杖" },
      Guard: { es: "Escudo", en: "Guard", fr: "Bouclier", de: "Schild", pt: "Escudo", ru: "Щит", ko: "방패", ja: "盾" },
      Helm: { es: "Yelmo", en: "Helm", fr: "Heaume", de: "Helm", pt: "Elmo", ru: "Шлем", ko: "투구", ja: "兜" },
      Top: { es: "Pecho", en: "Top", fr: "Torse", de: "Brust", pt: "Peito", ru: "Нагрудник", ko: "상의", ja: "胴" },
      Legs: { es: "Piernas", en: "Legs", fr: "Jambes", de: "Beine", pt: "Perneiras", ru: "Поножи", ko: "하의", ja: "脚" },
      Pauldrons: { es: "Hombreras", en: "Pauldrons", fr: "Épaulières", de: "Schultern", pt: "Omoplatas", ru: "Наплечники", ko: "어깨", ja: "肩" },
      Gloves: { es: "Guantes", en: "Gloves", fr: "Gants", de: "Handschuhe", pt: "Luvas", ru: "Перчатки", ko: "장갑", ja: "手袋" },
      Shoes: { es: "Botas", en: "Shoes", fr: "Bottes", de: "Stiefel", pt: "Botas", ru: "Сапоги", ko: "신발", ja: "靴" },
      Cloak: { es: "Capa", en: "Cloak", fr: "Cape", de: "Umhang", pt: "Capa", ru: "Плащ", ko: "망토", ja: "マント" },
      Earrings: { es: "Pendientes", en: "Earrings", fr: "Boucles d'oreilles", de: "Ohrringe", pt: "Brincos", ru: "Серьги", ko: "귀걸이", ja: "耳飾り" },
      Ring: { es: "Anillo", en: "Ring", fr: "Anneau", de: "Ring", pt: "Anel", ru: "Кольцо", ko: "반지", ja: "指輪" },
      Necklace: { es: "Collar", en: "Necklace", fr: "Collier", de: "Halskette", pt: "Colar", ru: "Ожерелье", ko: "목걸이", ja: "首飾り" }
    };
    var PROG = {
      sub: { es: "Elige la pieza. Amplify, Potential y Transfer salen de su ficha.", en: "Pick the piece. Amplify, Potential and Transfer come from its sheet.", fr: "Choisis la pièce. Amplify, Potential et Transfer viennent de sa fiche.", de: "Wähle das Teil. Amplify, Potential und Transfer stehen auf seinem Blatt.", pt: "Escolha a peça. Amplify, Potential e Transfer vêm da ficha.", ru: "Выбери предмет. Amplify, Potential и Transfer — с его листа.", ko: "장비를 고르세요. 증폭, 잠재, 전이는 그 시트의 값입니다.", ja: "装備を選ぶ。増幅、潜在、転移はその情報どおり。" },
      buscar: { es: "Buscar pieza", en: "Find a piece", fr: "Chercher une pièce", de: "Teil suchen", pt: "Buscar peça", ru: "Найти предмет", ko: "장비 찾기", ja: "装備を探す" },
      ph: { es: "Nombre, por ejemplo Ludra", en: "Name, for example Ludra", fr: "Nom, par exemple Ludra", de: "Name, zum Beispiel Ludra", pt: "Nome, por exemplo Ludra", ru: "Имя, например Лудра", ko: "이름, 예: Ludra", ja: "名前、例: Ludra" },
      vacio: { es: "Elige un arma, una armadura o un accesorio.", en: "Pick a weapon, armor or accessory.", fr: "Choisis une arme, une armure ou un accessoire.", de: "Wähle eine Waffe, Rüstung oder ein Accessoire.", pt: "Escolha uma arma, armadura ou acessório.", ru: "Выбери оружие, броню или аксессуар.", ko: "무기, 방어구, 장신구를 고르세요.", ja: "武器、防具、アクセサリを選ぶ。" },
      nada: { es: "Ninguna pieza con ese nombre.", en: "No piece by that name.", fr: "Aucune pièce sous ce nom.", de: "Kein Teil mit diesem Namen.", pt: "Nenhuma peça com esse nome.", ru: "Нет предмета с таким именем.", ko: "그 이름의 장비가 없습니다.", ja: "その名前の装備はありません。" },
      buscando: { es: "Buscando…", en: "Searching…", fr: "Recherche…", de: "Suche…", pt: "A procurar…", ru: "Поиск…", ko: "검색 중…", ja: "検索中…" },
      cargando: { es: "Trayendo la ficha de esta pieza…", en: "Loading this piece's sheet…", fr: "Chargement de la fiche…", de: "Blatt wird geladen…", pt: "Carregando a ficha…", ru: "Загрузка листа…", ko: "이 장비 정보를 불러오는 중…", ja: "この装備の情報を読み込み中…" },
      sin: { es: "Esa pieza no tiene ficha de progresión.", en: "That piece has no progression sheet.", fr: "Cette pièce n'a pas de fiche.", de: "Dieses Teil hat kein Blatt.", pt: "Essa peça não tem ficha.", ru: "Нет листа прогрессии.", ko: "진행 정보가 없습니다.", ja: "進行の情報がありません。" },
      amp: { es: "Amplify", en: "Amplify", fr: "Amplify", de: "Amplify", pt: "Amplify", ru: "Amplify", ko: "증폭", ja: "増幅" },
      pot: { es: "Potential", en: "Potential", fr: "Potential", de: "Potential", pt: "Potential", ru: "Potential", ko: "잠재", ja: "潜在" },
      tr: { es: "Transfer", en: "Transfer", fr: "Transfer", de: "Transfer", pt: "Transfer", ru: "Transfer", ko: "전이", ja: "転移" },
      sin_amp: { es: "Esta pieza no tiene Amplify.", en: "This piece has no Amplify.", fr: "Cette pièce n'a pas d'Amplify.", de: "Dieses Teil hat kein Amplify.", pt: "Esta peça não tem Amplify.", ru: "Нет Amplify.", ko: "증폭이 없습니다.", ja: "増幅はありません。" },
      sin_pot: { es: "Esta pieza no tiene Potential.", en: "This piece has no Potential.", fr: "Cette pièce n'a pas de Potential.", de: "Dieses Teil hat kein Potential.", pt: "Esta peça não tem Potential.", ru: "Нет Potential.", ko: "잠재가 없습니다.", ja: "潜在はありません。" },
      sin_tr: { es: "Esta ficha no publica Transfer.", en: "This sheet does not publish Transfer.", fr: "Cette fiche ne publie pas le Transfer.", de: "Dieses Blatt veröffentlicht kein Transfer.", pt: "Esta ficha não publica Transfer.", ru: "Лист не публикует Transfer.", ko: "시트에 전이가 없습니다.", ja: "シートに転移はありません。" },
      sin_tasa: { es: "La ficha no publica la probabilidad de cada ◆.", en: "The sheet does not publish the chance of each ◆.", fr: "La fiche ne publie pas la chance de chaque ◆.", de: "Das Blatt nennt die Chance jedes ◆ nicht.", pt: "A ficha não publica a chance de cada ◆.", ru: "Лист не пишет шанс каждого ◆.", ko: "시트에 ◆ 확률이 없습니다.", ja: "シートに◆の確率はありません。" },
      seguro: { es: "Cada paso sale al 100 %. El coste es exacto.", en: "Every step is 100%. The cost is exact.", fr: "Chaque pas est à 100 %. Le coût est exact.", de: "Jeder Schritt ist 100 %. Die Kosten sind genau.", pt: "Cada passo é 100 %. O custo é exato.", ru: "Каждый шаг 100 %. Цена точная.", ko: "모든 단계는 100%입니다. 비용은 정확합니다.", ja: "各段階は100%。費用は正確です。" },
      este: { es: "En este nivel", en: "At this level", fr: "À ce niveau", de: "Auf dieser Stufe", pt: "Neste nível", ru: "На этом уровне", ko: "이 단계", ja: "この段階" },
      piedras: { es: "Piedras", en: "Stones", fr: "Pierres", de: "Steine", pt: "Pedras", ru: "Камни", ko: "돌", ja: "石" },
      puntos: { es: "Puntos de Abismo", en: "Abyss Points", fr: "Points de l'Abîme", de: "Abgrundspunkte", pt: "Pontos do Abismo", ru: "Очки Бездны", ko: "어비스 포인트", ja: "アビスポイント" },
      total: { es: "Hasta aquí", en: "Up to here", fr: "Jusqu'ici", de: "Bis hier", pt: "Até aqui", ru: "Досюда", ko: "여기까지", ja: "ここまで" },
      hechas: { es: "Ya hechas", en: "Already done", fr: "Déjà faites", de: "Schon erfolgt", pt: "Já feitas", ru: "Уже сделано", ko: "이미 함", ja: "済み" },
      nivel: { es: "Nivel de objeto", en: "Item level", fr: "Niveau d'objet", de: "Gegenstandsstufe", pt: "Nível de item", ru: "Уровень предмета", ko: "아이템 레벨", ja: "アイテムレベル" },
      piezas: { es: "piezas", en: "items", fr: "pièces", de: "Teile", pt: "peças", ru: "предметов", ko: "개", ja: "個" },
      mismo: { es: "Mismo grupo", en: "Same group", fr: "Même groupe", de: "Gleiche Gruppe", pt: "Mesmo grupo", ru: "Та же группа", ko: "같은 그룹", ja: "同じグループ" },
      fabricado: { es: "Fabricado", en: "Crafted", fr: "Fabriqué", de: "Hergestellt", pt: "Fabricado", ru: "Создано", ko: "제작", ja: "製作" },
      grupo: { es: "Esta pieza", en: "This piece", fr: "Cette pièce", de: "Dieses Teil", pt: "Esta peça", ru: "Этот предмет", ko: "이 장비", ja: "この装備" },
      como: { es: "También sirve de origen", en: "It can also be a source", fr: "Elle peut aussi servir de source", de: "Sie kann auch Quelle sein", pt: "Também serve de origem", ru: "Может быть источником", ko: "재료로도 쓸 수 있음", ja: "素材にもなる" },
      piedra_pot: { es: "Piedra de Potential", en: "Potential Stone", fr: "Pierre de Potential", de: "Potential-Stein", pt: "Pedra de Potential", ru: "Камень Potential", ko: "잠재의 돌", ja: "潜在の石" },
      piedra_tr: { es: "Piedra de Transfer", en: "Transfer Stone", fr: "Pierre de Transfer", de: "Transfer-Stein", pt: "Pedra de Transfer", ru: "Камень Transfer", ko: "전이석", ja: "転移石" }
    };
    function fp(k) {
      var f = PROG[k];
      return (f && (f[IDIOMA] || f.es || f.en)) || k;
    }
    function ranura(sub) {
      var f = RANURA[sub];
      return f ? (f[IDIOMA] || f.en || sub) : (sub || "");
    }
    function coma(t) {
      if (!t || IDIOMA === "en" || IDIOMA === "ko" || IDIOMA === "ja") return t || "";
      return String(t).replace(/(\d)\.(\d)/g, "$1,$2");
    }
    function piedraCorta(nombre) {
      if (/potential/i.test(nombre || "")) return fp("piedra_pot");
      if (/transfer/i.test(nombre || "")) return fp("piedra_tr");
      return nombre || "";
    }
    function origenTxt(o) {
      if (!o) return "";
      if (o.texto) return o.texto;
      var bits = ["Tier " + o.tier, o.hueco];
      if (o.fabricado) bits.push(fp("fabricado"));
      if (o.piezas) bits.push(o.piezas + " " + fp("piezas"));
      if (o.mismo) bits.push(fp("mismo"));
      return bits.join(" · ");
    }

    var pieza = null;
    var datos = null;
    var ampN = 0;
    var potN = 0;
    var buscaTimer = 0;
    var buscaGen = 0;
    var cargaGen = 0;

    var body =
      '<div class="forja">' +
      '<div class="forja-banco">' +
      '<label class="forja-buscar">' + esc(fp("buscar")) +
      '<input id="prog-q" type="search" placeholder="' + esc(fp("ph")) + '" autocomplete="off"></label>' +
      htmlAtajos("prog-atajos", [HREF_ARCO, HREF_CUCHILLA]) +
      '<div id="prog-lista" class="forja-lista"></div>' +
      '<div id="prog-escena"></div>' +
      "</div>" +
      '<aside id="prog-lado" class="forja-lado"></aside></div>';
    $("#main").innerHTML = shell("ht.potential.titulo", "ht.potential.sub", body, "progression__enhancement-amplify-y-transfer");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = fp("sub");

    function pips(prefijo, tope, actual) {
      var html = '<div class="forja-pips">';
      for (var i = 1; i <= tope; i++) {
        var cls = "forja-pip";
        if (i < actual) cls += " hecho";
        if (i === actual) cls += " ahora hecho";
        html += '<button type="button" class="' + cls + '" data-' + prefijo + '="' + i + '">◆' + i + "</button>";
      }
      return html + "</div>";
    }
    function icoPiedra(icon, nombre) {
      if (!icon) return "";
      return icoForja({ icon: icon, label: nombre || "" }, false);
    }
    function pintar() {
      var escena = $("#prog-escena");
      var lado = $("#prog-lado");
      if (!pieza || !datos) {
        escena.innerHTML = '<p class="forja-vacio">' + esc(fp("vacio")) + "</p>";
        lado.innerHTML = "";
        return;
      }
      var amp = datos.amplify || { tope: 0, niveles: [] };
      var pot = datos.potential || { tope: 0, pasos: [], niveles: [] };
      var tr = datos.transfer || { filas: [], como_origen: [] };
      escena.innerHTML =
        '<div class="forja-hueco">' + icoForja(pieza, true) + "</div>" +
        '<h2 class="forja-nombre">' + esc(pieza.label) + "</h2>" +
        lineaEjemplo(pieza.ejemplo) +
        (pieza.sub ? '<p class="oficio-chip">' + esc(ranura(pieza.sub)) + "</p>" : "") +
        '<h3 class="oficio-titulo">' + esc(fp("amp")) + "</h3>" +
        (amp.tope ? pips("amp", amp.tope, ampN) : '<p class="forja-vacio">' + esc(fp("sin_amp")) + "</p>") +
        '<h3 class="oficio-titulo">' + esc(fp("pot")) + "</h3>" +
        (pot.tope ? pips("pot", pot.tope, potN) : '<p class="forja-vacio">' + esc(fp("sin_pot")) + "</p>");
      var html = "";
      if (amp.tope) {
        var nivel = null;
        (amp.niveles || []).forEach(function (nv) { if (nv.n === ampN) nivel = nv; });
        html += '<h3 class="oficio-titulo">' + esc(fp("amp")) + " ◆" + ampN + "</h3>";
        html += '<p class="piedra-nota">' + esc(fp("sin_tasa")) + "</p>";
        html += '<ul class="forja-stats">' + ((nivel && nivel.stats) || []).map(function (s) {
          return "<li><span>" + esc(s.nombre) + "</span><b>" + esc(coma(s.texto)) + "</b></li>";
        }).join("") + "</ul>";
      }
      if (pot.pasos && pot.pasos.length) {
        var paso = null;
        pot.pasos.forEach(function (p) { if (p.to === potN) paso = p; });
        var piedras = 0;
        var puntos = 0;
        pot.pasos.forEach(function (p) {
          if (p.to <= potN) { piedras += p.piedras || 0; puntos += p.puntos || 0; }
        });
        html += '<h3 class="oficio-titulo">' + esc(fp("pot")) + " ◆" + potN + "</h3>";
        html += '<p class="piedra-nota">' + esc(fp("seguro")) + "</p>";
        if (paso) {
          html += '<div class="oficio-resumen">' +
            '<div><span>' + esc(fp("este")) + "</span><b>" + esc(coma(paso.stat || "")) + "</b></div>" +
            '<div><span>' + esc(fp("piedras")) + "</span><b>" + (paso.piedras || 0) + "</b></div>" +
            (paso.puntos ? '<div><span>' + esc(fp("puntos")) + "</span><b>" + fmt(paso.puntos, 0) + "</b></div>" : "") +
            "</div>";
          html += '<p class="prog-piedra">' + icoPiedra(paso.icon, paso.piedra) +
            "<span>" + esc(piedraCorta(paso.piedra)) + "</span></p>";
        }
        html += '<div class="oficio-resumen"><div><span>' + esc(fp("total")) + "</span><b>" +
          piedras + " · " + fmt(puntos, 0) + "</b></div></div>";
      }
      html += '<h3 class="oficio-titulo">' + esc(fp("tr")) + "</h3>";
      if (tr.grupo && tr.grupo.destino) {
        html += '<p class="piedra-nota">' + esc(fp("grupo")) + " · " + esc(origenTxt(tr.grupo.destino)) +
          " · " + esc(tr.grupo.nivel || "") + "</p>";
      }
      if (!(tr.filas || []).length && !(tr.como_origen || []).length) {
        html += '<p class="forja-vacio">' + esc(fp("sin_tr")) + "</p>";
      }
      html += (tr.filas || []).map(function (f) {
        return '<article class="oficio-mat prog-tr">' + icoPiedra(f.icon, f.piedra) +
          "<div><b>" + esc(origenTxt(f.origen)) + "</b>" +
          "<small>" + esc(fp("nivel")) + " " + esc(f.nivel || "") + "</small>" +
          "<small>" + esc(fp("hechas")) + " " + esc(f.hechas || "") + "</small></div>" +
          '<div class="oficio-tengo"><b>×' + (f.piedras || 0) + "</b><em class=\"ok\">" + esc(f.chance || "") + "</em></div></article>";
      }).join("");
      if ((tr.como_origen || []).length) {
        html += '<h3 class="oficio-titulo">' + esc(fp("como")) + "</h3>";
        html += tr.como_origen.map(function (f) {
          return '<article class="oficio-mat prog-tr">' + icoPiedra(f.icon, f.piedra) +
            "<div><b>" + esc(origenTxt(f.destino)) + "</b>" +
            "<small>" + esc(fp("nivel")) + " " + esc(f.nivel || "") + "</small></div>" +
            '<div class="oficio-tengo"><b>×' + (f.piedras || 0) + "</b></div></article>";
        }).join("");
      }
      lado.innerHTML = html;
    }
    function cargar(p) {
      pieza = p;
      if (!p.ejemplo) guardarUltimo("forge-ultimo-potential", p);
      marcarAtajos("prog-atajos", "data-href", p.href);
      datos = null;
      $("#prog-lista").innerHTML = "";
      $("#prog-escena").innerHTML = avisoTrayendo(p.label);
      $("#prog-lado").innerHTML = "";
      var gen = ++cargaGen;
      api("GET", "/api/datos/progresion?href=" + encodeURIComponent(p.href || "") + "&lang=" + encodeURIComponent(IDIOMA || "es")).then(function (d) {
        if (gen !== cargaGen || !pieza || pieza.href !== p.href) return;
        datos = d;
        ampN = (d.amplify && d.amplify.tope) || 0;
        potN = (d.potential && d.potential.tope) || 0;
        pintar();
      }).catch(function () {
        if (gen !== cargaGen) return;
        $("#prog-escena").innerHTML = '<p class="forja-vacio">' + esc(fp("sin")) + "</p>";
      });
    }
    function buscar() {
      var q = ($("#prog-q").value || "").trim();
      var lista = $("#prog-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      var gen = ++buscaGen;
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fp("buscando"));
      api("GET", "/api/datos/buscar?q=" + encodeURIComponent(q) + "&tipo=objetos&lang=" + encodeURIComponent(IDIOMA || "es") + "&limite=16").then(function (d) {
        if (gen !== buscaGen) return;
        var vistos = {};
        var rows = (d.resultados || []).filter(function (r) {
          if (String(r.icon || "").indexOf("/game/items/equip/") !== 0) return false;
          var k = (r.label_en || r.label) + "|" + (r.sub || "");
          if (vistos[k]) return false;
          vistos[k] = 1;
          return true;
        }).slice(0, 8);
        if (!rows.length) {
          lista.innerHTML = '<p class="forja-vacio">' + esc(fp("nada")) + "</p>";
          return;
        }
        lista.innerHTML = rows.map(function (r, i) {
          return '<button type="button" class="forja-op" data-i="' + i + '">' + icoForja(r, false) +
            "<span><b>" + esc(r.label) + "</b><small>" + esc(ranura(r.sub)) + "</small></span></button>";
        }).join("");
        lista._rows = rows;
      }).catch(function () {
        if (gen !== buscaGen) return;
        lista.innerHTML = '<p class="forja-vacio">' + esc(fp("nada")) + "</p>";
      });
    }
    $("#prog-q").addEventListener("input", function () {
      clearTimeout(buscaTimer);
      var q = ($("#prog-q").value || "").trim();
      var lista = $("#prog-lista");
      if (q.length < 2) lista.innerHTML = "";
      else if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(fp("buscando"));
      buscaTimer = setTimeout(buscar, 220);
    });
    $("#main").addEventListener("click", function (ev) {
      var atajo = pulsoAtajo(ev, "prog-atajos");
      if (atajo) { cargar(atajo); return; }
      var op = ev.target.closest("#prog-lista .forja-op");
      if (op) {
        var row = ($("#prog-lista")._rows || [])[+op.getAttribute("data-i")];
        if (row) cargar(row);
        return;
      }
      var amp = ev.target.closest("[data-amp]");
      if (amp && datos) {
        ampN = +amp.getAttribute("data-amp");
        pintar();
        return;
      }
      var pot = ev.target.closest("[data-pot]");
      if (pot && datos) {
        potN = +pot.getAttribute("data-pot");
        pintar();
      }
    });
    arrancarPieza("forge-ultimo-potential", HREF_ARCO, cargar);
  }

  /* ---------- Stats ---------- */
  function renderStats() {
    var P = window.PIEDRAS_HERRAMIENTAS || { mana: {}, divinas: [] };
    var MANA_ICO = "https://aion2data.com/game/items/usable/Icon_Item_Usable_Enchant_MagicStone_A_c_003.webp";
    var NOMBRES = {"accuracy":{"de":"Zusatzpräzision","en":"Accuracy Bonus","es":"Precisión Adicional","fr":"Précision supplémentaire","ja":"追加命中","ko":"추가 명중","pt":"Precisão Adicional","ru":"Доп. меткость"},"amplifyalldamage":{"de":"Schadensverstärkung","en":"Damage Boost","es":"Amplificación de Daño","fr":"Boost de DGT","ja":"ダメージ増幅","ko":"피해 증폭","pt":"Amplificação de Dano","ru":"Увелич. урона"},"amplifybackattack":{"de":"Schadensverstärkung (Rückseitig)","en":"Back Attack Damage Boost","es":"Amplificación de Daño por la Espalda","fr":"Boost de DGT dans le dos","ja":"後方ダメージ増幅","ko":"후방 피해 증폭","pt":"Amplificação de Dano da Retaguarda","ru":"Увеличение урона от атаки с тыла"},"amplifycriticaldamage":{"de":"Krit.-Schadensverstärkung","en":"Critical Damage Boost","es":"Amplificación de Daño Crítico","fr":"Boost de DGT CRIT","ja":"クリティカル ダメージ増幅","ko":"치명타 피해 증폭","pt":"Amplificação de Dano Crítico","ru":"Увелич. крит. урона"},"amplifyfrontattack":{"de":"Schadensverstärkung (Frontal)","en":"Front Attack Damage Boost","es":"Amplificación de Daño Frontal","fr":"Boost de DGT frontaux","ja":"前方ダメージ増幅","ko":"전방 피해 증폭","pt":"Amplificação de Dano de Ataque Frontal","ru":"Увеличение урона от атаки спереди"},"amplifyweapondamage":{"de":"Verstärkung (Waffenschaden)","en":"Weapon Damage Boost","es":"Amplificación de Daño de Arma","fr":"Boost de DGT arme","ja":"武器ダメージ増幅","ko":"무기 피해 증폭","pt":"Amplificação de Dano de Arma","ru":"Увелич. урона оружия"},"armordefense":{"de":"Verteidigung","en":"Defense","es":"Defensa","fr":"DÉF","ja":"防御力","ko":"방어력","pt":"Defesa","ru":"ЗЩТ"},"block":{"de":"Block","en":"Block","es":"Bloqueo","fr":"Blocage","ja":"ガード","ko":"막기","pt":"Bloqueio","ru":"Блок"},"critical":{"de":"Kritischer Treffer","en":"Critical Hit","es":"Crítico","fr":"CRIT","ja":"クリティカル","ko":"치명타","pt":"Acerto Crítico","ru":"Крит. удар"},"criticalresist":{"de":"Krit.-Widerstand","en":"Critical Hit Resist","es":"Resistencia Crítica","fr":"RÉS aux CRIT","ja":"クリティカル抵抗","ko":"치명타 저항","pt":"Resistência a Acerto Crítico","ru":"Сопротивление крит. удару"},"evasion":{"de":"Zusatzausweichen","en":"Evasion Bonus","es":"Evasión Adicional","fr":"Esquive supplémentaire","ja":"追加回避","ko":"추가 회피","pt":"Evasão Adicional","ru":"Доп. УКЛ"},"hpmax":{"de":"LP","en":"HP","es":"Puntos de Vida","fr":"PV","ja":"HP","ko":"생명력","pt":"PV","ru":"ОЗ"},"mpmax":{"de":"MP","en":"MP","es":"Puntos de Maná","fr":"PM","ja":"MP","ko":"정신력","pt":"PM","ru":"ОМ"},"pvpaccuracy":{"de":"Präzision (PvP)","en":"PvP Accuracy","es":"Precisión JcJ","fr":"Précision JcJ","ja":"PvP命中","ko":"PVP 명중","pt":"Precisão em JvJ","ru":"Меткость в PvP"},"pvpadddamage":{"de":"Angriffskraft (PvP)","en":"PvP Attack","es":"Ataque JcJ","fr":"ATQ JcJ","ja":"PvP攻撃力","ko":"PVP 공격력","pt":"Ataque em JvJ","ru":"АТК в PvP"},"pvpamplifydamage":{"de":"Schadensverstärkung (PvP)","en":"PvP Damage Boost","es":"Amplificación de Daño JcJ","fr":"Boost de DGT JcJ","ja":"PvPダメージ増幅","ko":"PVP 피해 증폭","pt":"Amplificação de Dano em JvJ","ru":"Увеличене урона в PvP"},"pvpblock":{"de":"Block (PvP)","en":"PvP Block","es":"Bloqueo JcJ","fr":"Blocage JcJ","ja":"PvPガード","ko":"PVP 막기","pt":"Bloqueio em JvJ","ru":"Блок в PvP"},"pvpcritical":{"de":"Krit.-Treffer (PvP)","en":"PvP Critical Hit","es":"Crítico JcJ","fr":"CRIT JcJ","ja":"PvPクリティカル","ko":"PVP 치명타","pt":"Acerto Crítico em JvJ","ru":"Крит. удар в PvP"},"pvpcriticalresist":{"de":"Krit.-Widerstand (PvP)","en":"PvP Critical Hit Resist","es":"Resistencia Crítica JcJ","fr":"RÉS aux CRIT JcJ","ja":"PvPクリティカル抵抗","ko":"PVP 치명타 저항","pt":"Resistência a Acerto Crítico em JvJ","ru":"Сопротивление крит. удару в PvP"},"pvpdamagedefense":{"de":"Verteidigung (PvP)","en":"PvP Defense","es":"Defensa JcJ","fr":"DÉF JcJ","ja":"PvP防御力","ko":"PVP 방어력","pt":"Defesa em JvJ","ru":"ЗЩТ в PvP"},"pvpevasion":{"de":"Ausweichen (PvP)","en":"PvP Evasion","es":"Evasión JcJ","fr":"Esquive JcJ","ja":"PvP回避","ko":"PVP 회피","pt":"Evasão em JvJ","ru":"УКЛ в PvP"},"weaponfixingdamage":{"de":"Angriffskraft","en":"Attack","es":"Ataque","fr":"ATQ","ja":"攻撃力","ko":"공격력","pt":"Ataque","ru":"АТК"}};
    var GRADO = {
      11: { es: "Común", en: "Common", fr: "Commun", de: "Gewöhnlich", pt: "Comum", ru: "Обычный", ko: "일반", ja: "コモン", cls: "g11" },
      21: { es: "Raro", en: "Rare", fr: "Rare", de: "Selten", pt: "Raro", ru: "Редкий", ko: "희귀", ja: "レア", cls: "g21" },
      31: { es: "Legendario", en: "Legendary", fr: "Légendaire", de: "Legendär", pt: "Lendário", ru: "Легендарный", ko: "전설", ja: "レジェンド", cls: "g31" },
      41: { es: "Único", en: "Unique", fr: "Unique", de: "Einzigartig", pt: "Único", ru: "Уникальный", ko: "유니크", ja: "ユニーク", cls: "g41" }
    };
    var GRUPOS = {
      todas: { es: "Todas", en: "All", fr: "Toutes", de: "Alle", pt: "Todas", ru: "Все", ko: "전체", ja: "すべて" },
      stun: { es: "Aturdimiento", en: "Stun", fr: "Étourdissement", de: "Betäubung", pt: "Atordoamento", ru: "Оглушение", ko: "기절", ja: "スタン" },
      paralyze: { es: "Parálisis", en: "Paralyze", fr: "Paralysie", de: "Paralyse", pt: "Paralisia", ru: "Паралич", ko: "마비", ja: "麻痺" },
      seal: { es: "Sellado", en: "Seal", fr: "Sceau", de: "Siegel", pt: "Selamento", ru: "Печать", ko: "봉인", ja: "封印" },
      blind: { es: "Ceguera", en: "Blind", fr: "Cécité", de: "Blindheit", pt: "Cegueira", ru: "Слепота", ko: "실명", ja: "盲目" },
      root: { es: "Atadura", en: "Root", fr: "Entrave", de: "Fessel", pt: "Imobilizar", ru: "Оковы", ko: "속박", ja: "バインド" },
      slow: { es: "Velocidad", en: "Move speed", fr: "Vitesse", de: "Tempo", pt: "Velocidade", ru: "Скорость", ko: "이동 속도", ja: "移動速度" },
      cast: { es: "Casteo", en: "Combat speed", fr: "Incantation", de: "Zauber", pt: "Conjuração", ru: "Каст", ko: "시전", ja: "詠唱" },
      bleed: { es: "Sangrado", en: "Bleed", fr: "Saignement", de: "Blutung", pt: "Sangramento", ru: "Кровотечение", ko: "출혈", ja: "出血" },
      poison: { es: "Veneno", en: "Poison", fr: "Poison", de: "Gift", pt: "Veneno", ru: "Яд", ko: "독", ja: "毒" },
      aoe: { es: "Área", en: "Area", fr: "Zone", de: "Fläche", pt: "Área", ru: "Область", ko: "범위", ja: "範囲" },
      golpe: { es: "Golpe", en: "Hit", fr: "Coup", de: "Treffer", pt: "Golpe", ru: "Удар", ko: "타격", ja: "打撃" }
    };
    var RANURA = {
      Greatsword: { es: "Espadón", en: "Greatsword", fr: "Espadon", de: "Großschwert", pt: "Montante", ru: "Двуручный меч", ko: "대검", ja: "大剣" },
      Longsword: { es: "Espada larga", en: "Longsword", fr: "Épée longue", de: "Langschwert", pt: "Espada longa", ru: "Длинный меч", ko: "장검", ja: "長剣" },
      Dagger: { es: "Daga", en: "Dagger", fr: "Dague", de: "Dolch", pt: "Adaga", ru: "Кинжал", ko: "단검", ja: "短剣" },
      Bow: { es: "Arco", en: "Bow", fr: "Arc", de: "Bogen", pt: "Arco", ru: "Лук", ko: "활", ja: "弓" },
      Spellbook: { es: "Libro de hechizos", en: "Spellbook", fr: "Grimoire", de: "Zauberbuch", pt: "Livro de feitiços", ru: "Книга заклинаний", ko: "마법서", ja: "魔導書" },
      Orb: { es: "Orbe", en: "Orb", fr: "Orbe", de: "Kugel", pt: "Orbe", ru: "Сфера", ko: "오브", ja: "オーブ" },
      Mace: { es: "Maza", en: "Mace", fr: "Masse", de: "Streitkolben", pt: "Maça", ru: "Булава", ko: "메이스", ja: "メイス" },
      Staff: { es: "Báculo", en: "Staff", fr: "Bâton", de: "Stab", pt: "Cajado", ru: "Посох", ko: "지팡이", ja: "杖" },
      Guard: { es: "Escudo", en: "Guard", fr: "Bouclier", de: "Schild", pt: "Escudo", ru: "Щит", ko: "방패", ja: "盾" },
      Helm: { es: "Yelmo", en: "Helm", fr: "Heaume", de: "Helm", pt: "Elmo", ru: "Шлем", ko: "투구", ja: "兜" },
      Top: { es: "Pecho", en: "Top", fr: "Torse", de: "Brust", pt: "Peito", ru: "Нагрудник", ko: "상의", ja: "胴" },
      Legs: { es: "Piernas", en: "Legs", fr: "Jambes", de: "Beine", pt: "Perneiras", ru: "Поножи", ko: "하의", ja: "脚" },
      Pauldrons: { es: "Hombreras", en: "Pauldrons", fr: "Épaulières", de: "Schultern", pt: "Omoplatas", ru: "Наплечники", ko: "어깨", ja: "肩" },
      Gloves: { es: "Guantes", en: "Gloves", fr: "Gants", de: "Handschuhe", pt: "Luvas", ru: "Перчатки", ko: "장갑", ja: "手袋" },
      Shoes: { es: "Botas", en: "Shoes", fr: "Bottes", de: "Stiefel", pt: "Botas", ru: "Сапоги", ko: "신발", ja: "靴" },
      Cloak: { es: "Capa", en: "Cloak", fr: "Cape", de: "Umhang", pt: "Capa", ru: "Плащ", ko: "망토", ja: "マント" },
      Earrings: { es: "Pendientes", en: "Earrings", fr: "Boucles d'oreilles", de: "Ohrringe", pt: "Brincos", ru: "Серьги", ko: "귀걸이", ja: "耳飾り" },
      Ring: { es: "Anillo", en: "Ring", fr: "Anneau", de: "Ring", pt: "Anel", ru: "Кольцо", ko: "반지", ja: "指輪" },
      Necklace: { es: "Collar", en: "Necklace", fr: "Collier", de: "Halskette", pt: "Colar", ru: "Ожерелье", ko: "목걸이", ja: "首飾り" }
    };
    var PLAN = {
      sub: { es: "Elige la pieza. Los engarces, la mejora, Amplify y Potential salen de su ficha.", en: "Pick the piece. The sockets, the enhancement, Amplify and Potential come from its sheet.", fr: "Choisis la pièce. Les sertissages, l'amélioration, Amplify et Potential viennent de sa fiche.", de: "Wähle das Teil. Fassungen, Verbesserung, Amplify und Potential stehen auf seinem Blatt.", pt: "Escolha a peça. Os engastes, a melhoria, Amplify e Potential vêm da ficha.", ru: "Выбери предмет. Слоты, улучшение, Amplify и Potential — с его листа.", ko: "장비를 고르세요. 소켓, 강화, 증폭, 잠재는 그 시트의 값입니다.", ja: "装備を選ぶ。ソケット、強化、増幅、潜在はその情報どおり。" },
      buscar: { es: "Buscar pieza", en: "Find a piece", fr: "Chercher une pièce", de: "Teil suchen", pt: "Buscar peça", ru: "Найти предмет", ko: "장비 찾기", ja: "装備を探す" },
      ph: { es: "Nombre, por ejemplo Ludra", en: "Name, for example Ludra", fr: "Nom, par exemple Ludra", de: "Name, zum Beispiel Ludra", pt: "Nome, por exemplo Ludra", ru: "Имя, например Лудра", ko: "이름, 예: Ludra", ja: "名前、例: Ludra" },
      vacio: { es: "Elige un arma, una armadura o un accesorio.", en: "Pick a weapon, armor or accessory.", fr: "Choisis une arme, une armure ou un accessoire.", de: "Wähle eine Waffe, Rüstung oder ein Accessoire.", pt: "Escolha uma arma, armadura ou acessório.", ru: "Выбери оружие, броню или аксессуар.", ko: "무기, 방어구, 장신구를 고르세요.", ja: "武器、防具、アクセサリを選ぶ。" },
      nada: { es: "Ninguna pieza de equipo con ese nombre.", en: "No gear by that name.", fr: "Aucune pièce sous ce nom.", de: "Kein Ausrüstungsteil mit diesem Namen.", pt: "Nenhuma peça com esse nome.", ru: "Нет экипировки с таким именем.", ko: "그 이름의 장비가 없습니다.", ja: "その名前の装備はありません。" },
      buscando: { es: "Buscando…", en: "Searching…", fr: "Recherche…", de: "Suche…", pt: "A procurar…", ru: "Поиск…", ko: "검색 중…", ja: "検索中…" },
      sin_mana: { es: "Esta pieza no tiene engarces de manastone.", en: "This piece has no manastone sockets.", fr: "Cette pièce n'a pas de sertissage manastone.", de: "Dieses Teil hat keine Manastone-Fassungen.", pt: "Esta peça não tem engastes de manastone.", ru: "У предмета нет слотов манастона.", ko: "마나스톤 소켓이 없습니다.", ja: "マナストーンのソケットはありません。" },
      sin_teo: { es: "Esta pieza no tiene hueco de piedra sagrada.", en: "This piece has no theostone socket.", fr: "Cette pièce n'a pas d'emplacement theostone.", de: "Dieses Teil hat keine Theostone-Fassung.", pt: "Esta peça não tem encaixe de theostone.", ru: "Нет слота теостона.", ko: "신석 소켓이 없습니다.", ja: "神石のソケットはありません。" },
      sin_mejora: { es: "Esta pieza no tiene tabla de mejora.", en: "This piece has no enhance table.", fr: "Cette pièce n'a pas de table.", de: "Dieses Teil hat keine Tabelle.", pt: "Esta peça não tem tabela.", ru: "У предмета нет таблицы.", ko: "강화 표가 없습니다.", ja: "強化表がありません。" },
      sin_amp: { es: "Esta pieza no tiene Amplify.", en: "This piece has no Amplify.", fr: "Cette pièce n'a pas d'Amplify.", de: "Dieses Teil hat kein Amplify.", pt: "Esta peça não tem Amplify.", ru: "Нет Amplify.", ko: "증폭이 없습니다.", ja: "増幅はありません。" },
      sin_pot: { es: "Esta pieza no tiene Potential.", en: "This piece has no Potential.", fr: "Cette pièce n'a pas de Potential.", de: "Dieses Teil hat kein Potential.", pt: "Esta peça não tem Potential.", ru: "Нет Potential.", ko: "잠재가 없습니다.", ja: "潜在はありません。" },
      sin_alma: { es: "Esta pieza no publica Soul Binding.", en: "This piece publishes no Soul Binding.", fr: "Cette pièce ne publie pas de Soul Binding.", de: "Dieses Teil hat kein Soul Binding.", pt: "Esta peça não publica Soul Binding.", ru: "Нет Soul Binding.", ko: "영혼 결속 정보가 없습니다.", ja: "魂の結合の情報がありません。" },
      alma: { es: "Soul Binding", en: "Soul Binding", fr: "Soul Binding", de: "Soul Binding", pt: "Soul Binding", ru: "Soul Binding", ko: "영혼 결속", ja: "魂の結合" },
      alma_nota: { es: "Saca {n} propiedades de {lista}. La barra es el reparto de la ficha. No se suma al total.", en: "It rolls {n} properties out of {lista}. The bar is the sheet's split. It is not added to the total.", fr: "Elle tire {n} propriétés sur {lista}. La barre est le partage de la fiche. Ce n'est pas ajouté au total.", de: "Sie zieht {n} Eigenschaften aus {lista}. Der Balken ist die Aufteilung des Blatts. Es zählt nicht zur Summe.", pt: "Tira {n} propriedades de {lista}. A barra é a partilha da ficha. Não entra na soma.", ru: "Выпадает {n} свойств из {lista}. Полоса — доля из листа. В сумму не входит.", ko: "{lista}개 중 {n}속성. 막대는 시트의 비율입니다. 합계에 넣지 않습니다.", ja: "{lista}個から{n}属性。バーはシートの配分。合計には足さない。" },
      alma_simple: { es: "La barra es el reparto de la ficha. No se suma al total.", en: "The bar is the sheet's split. It is not added to the total.", fr: "La barre est le partage de la fiche. Ce n'est pas ajouté au total.", de: "Der Balken ist die Aufteilung des Blatts. Es zählt nicht zur Summe.", pt: "A barra é a partilha da ficha. Não entra na soma.", ru: "Полоса — доля из листа. В сумму не входит.", ko: "막대는 시트의 비율입니다. 합계에 넣지 않습니다.", ja: "バーはシートの配分。合計には足さない。" },
      sync_si: { es: "Esta pieza tiene Sync. La ficha no publica las líneas ni la tasa.", en: "This piece has Sync. The sheet does not publish the lines or the rate.", fr: "Cette pièce a un Sync. La fiche ne publie ni les lignes ni le taux.", de: "Dieses Teil hat Sync. Das Blatt nennt weder Linien noch Chance.", pt: "Esta peça tem Sync. A ficha não publica as linhas nem a taxa.", ru: "У предмета есть Sync. Лист не публикует линии и шанс.", ko: "이 장비는 싱크가 있습니다. 시트에 라인과 확률이 없습니다.", ja: "この装備にはシンクがある。シートにラインと確率はない。" },
      sync_no: { es: "Esta pieza no trae Sync.", en: "This piece has no Sync.", fr: "Cette pièce n'a pas de Sync.", de: "Dieses Teil hat kein Sync.", pt: "Esta peça não tem Sync.", ru: "У предмета нет Sync.", ko: "이 장비는 싱크가 없습니다.", ja: "この装備にシンクはない。" },
      sync_na: { es: "La ficha no publica Sync.", en: "The sheet does not publish Sync.", fr: "La fiche ne publie pas le Sync.", de: "Das Blatt veröffentlicht kein Sync.", pt: "A ficha não publica Sync.", ru: "Лист не публикует Sync.", ko: "시트에 싱크가 없습니다.", ja: "シートにシンクはない。" },
      suma: { es: "Suma de manastones", en: "Manastone total", fr: "Total des manastones", de: "Manastone-Summe", pt: "Soma das manastones", ru: "Сумма манастонов", ko: "마나스톤 합계", ja: "マナストーンの合計" },
      mejora: { es: "Mejora", en: "Enhance", fr: "Amélioration", de: "Verbesserung", pt: "Melhoria", ru: "Улучшение", ko: "강화", ja: "強化" },
      amp: { es: "Amplify", en: "Amplify", fr: "Amplify", de: "Amplify", pt: "Amplify", ru: "Amplify", ko: "증폭", ja: "増幅" },
      pot: { es: "Potential", en: "Potential", fr: "Potential", de: "Potential", pt: "Potential", ru: "Potential", ko: "잠재", ja: "潜在" },
      teo: { es: "Piedra sagrada", en: "Theostone", fr: "Theostone", de: "Theostone", pt: "Theostone", ru: "Теостон", ko: "신석", ja: "神石" },
      sync: { es: "Sync", en: "Sync", fr: "Sync", de: "Sync", pt: "Sync", ru: "Sync", ko: "싱크", ja: "シンク" },
      mana: { es: "Manastone", en: "Manastone", fr: "Manastone", de: "Manastone", pt: "Manastone", ru: "Манастон", ko: "마나스톤", ja: "マナストーン" },
      elige: { es: "Piedra de este engarce", en: "Stone for this socket", fr: "Pierre de ce sertissage", de: "Stein für diese Fassung", pt: "Pedra deste engaste", ru: "Камень этого слота", ko: "이 소켓의 돌", ja: "このソケットの石" },
      ph_stat: { es: "Estadística de la piedra", en: "Stone stat", fr: "Stat de la pierre", de: "Wert des Steins", pt: "Atributo da pedra", ru: "Стат камня", ko: "돌의 스탯", ja: "石のステータス" },
      ph_teo: { es: "Buscar piedra sagrada", en: "Search a theostone", fr: "Chercher une theostone", de: "Theostone suchen", pt: "Buscar theostone", ru: "Искать теостон", ko: "신석 검색", ja: "神石を探す" },
      tambien: { es: "También en estas mesas", en: "Also on these benches", fr: "Aussi sur ces établis", de: "Auch auf diesen Bänken", pt: "Também nestas bancas", ru: "Ещё на этих столах", ko: "다른 작업대", ja: "ほかの作業台" },
      piedras: { es: "Piedras", en: "Stones", fr: "Pierres", de: "Steine", pt: "Pedras", ru: "Камни", ko: "돌", ja: "石" },
      puntos: { es: "Puntos de Abismo", en: "Abyss Points", fr: "Points de l'Abîme", de: "Abgrundspunkte", pt: "Pontos do Abismo", ru: "Очки Бездны", ko: "어비스 포인트", ja: "アビスポイント" },
      este: { es: "En este nivel", en: "At this level", fr: "À ce niveau", de: "Auf dieser Stufe", pt: "Neste nível", ru: "На этом уровне", ko: "이 단계", ja: "この段階" }
    };
    var MESAS = [
      { t: "mejora", img: "img/oficial/ss_09.webp", n: { es: "Mejora", en: "Enhance", fr: "Amélioration", de: "Verbesserung", pt: "Melhoria", ru: "Улучшение", ko: "강화", ja: "強化" } },
      { t: "odds", img: "img/oficial/ss_05.webp", n: { es: "Manastone", en: "Manastone", fr: "Manastone", de: "Manastone", pt: "Manastone", ru: "Манастон", ko: "마나스톤", ja: "マナストーン" } },
      { t: "potential", img: "img/oficial/ss_13.webp", n: { es: "Amplify", en: "Amplify", fr: "Amplify", de: "Amplify", pt: "Amplify", ru: "Amplify", ko: "증폭", ja: "増幅" } }
    ];
    function tx(k) {
      var f = PLAN[k];
      return (f && (f[IDIOMA] || f.es || f.en)) || k;
    }
    function nombreStat(k) {
      var n = NOMBRES[k];
      return n ? (n[IDIOMA] || n.es || n.en || k) : k;
    }
    function nombreGrado(g) {
      var f = GRADO[g] || {};
      return f[IDIOMA] || f.es || f.en || ("G" + g);
    }
    function ranura(sub) {
      var f = RANURA[sub];
      return f ? (f[IDIOMA] || f.en || sub) : (sub || "");
    }
    function iconoTeo(i) {
      if (!i) return "";
      return "https://cdn.questlog.gg/aion-2/assets/Game/UI/Resource/Texture/" + i + ".webp";
    }
    function efectoDe(x) {
      var txt = (x.d && (x.d[IDIOMA] || x.d.es || x.d.en)) || "";
      var partes = String(txt).split(/\n/).map(function (s) { return s.trim(); }).filter(Boolean);
      return partes.length ? partes[partes.length - 1] : "";
    }
    function grupoTeo(x) {
      var d = ((x.d && x.d.en) || "").toLowerCase();
      if (d.indexOf("[stun]") >= 0) return "stun";
      if (d.indexOf("[paralyze]") >= 0) return "paralyze";
      if (d.indexOf("[seal]") >= 0) return "seal";
      if (d.indexOf("[blind]") >= 0) return "blind";
      if (d.indexOf("[root]") >= 0) return "root";
      if (d.indexOf("move speed") >= 0) return "slow";
      if (d.indexOf("combat speed") >= 0) return "cast";
      if (d.indexOf("bleed") >= 0) return "bleed";
      if (d.indexOf("poison") >= 0) return "poison";
      if (d.indexOf("aoe") >= 0) return "aoe";
      return "golpe";
    }
    function teosUnicos() {
      var vistos = {};
      var out = [];
      (P.divinas || []).forEach(function (x) {
        var nom = String((x.n && x.n.en) || "").replace(/\s*\(bound\)\s*/ig, "").trim();
        var k = nom + "|" + x.g;
        if (vistos[k]) return;
        vistos[k] = 1;
        out.push(x);
      });
      return out;
    }
    function piedraValida(s) {
      if (!s || !NOMBRES[s.stat]) return false;
      return (P.mana[s.stat] || []).some(function (par) { return par[0] === s.valor && par[1] === s.grado; });
    }

    var pieza = null;
    var ficha = null;
    var bonos = null;
    var prog = null;
    var manaSel = [];
    var teoSel = [];
    var activo = null;
    var statPick = "";
    var grupo = "todas";
    var nivel = 0;
    var ampN = null;
    var potN = null;
    var ampFijado = false;
    var potFijado = false;
    var planPendiente = null;
    var teos = teosUnicos();
    var buscaTimer = 0;
    var buscaGen = 0;
    var cargaGen = 0;

    var mesas = MESAS.map(function (m) {
      var nom = m.n[IDIOMA] || m.n.es;
      return '<a href="herramienta.html?t=' + m.t + '"><img alt="" src="' + m.img + '"><b>' + esc(nom) + "</b></a>";
    }).join("");
    var body =
      '<div class="forja plan">' +
      '<div class="forja-banco">' +
      '<label class="forja-buscar">' + esc(tx("buscar")) +
      '<input id="plan-q" type="search" placeholder="' + esc(tx("ph")) + '" autocomplete="off"></label>' +
      htmlAtajos("plan-atajos", [HREF_CUCHILLA, HREF_ARCO]) +
      '<div id="plan-lista" class="forja-lista"></div>' +
      '<div id="plan-escena"></div>' +
      '<div id="plan-huecos"></div>' +
      '<div id="plan-picker" hidden>' +
      '<label class="forja-buscar">' + esc(tx("elige")) +
      '<input id="plan-stat-q" type="search" placeholder="' + esc(tx("ph_stat")) + '" autocomplete="off"></label>' +
      '<div id="plan-stats" class="piedra-stats"></div>' +
      '<div id="plan-pares" class="piedra-pares"></div></div>' +
      '<div id="plan-teo-box" hidden>' +
      '<label class="forja-buscar">' + esc(tx("teo")) +
      '<input id="plan-teo-q" type="search" placeholder="' + esc(tx("ph_teo")) + '" autocomplete="off"></label>' +
      '<div id="plan-grupos" class="piedra-grupos"></div>' +
      '<div id="plan-teo" class="teo-grid plan-teo"></div></div>' +
      "</div>" +
      '<aside id="plan-lado" class="forja-lado"></aside></div>' +
      '<section class="plan-capas"><h2>' + esc(tx("tambien")) + "</h2>" + mesas + "</section>";
    $("#main").innerHTML = shell("ht.stats.titulo", "ht.stats.sub", body, "progression__manastone-theostone-y-soul-binding");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = tx("sub");

    function huecos() { return (ficha && ficha.huecos) || {}; }
    function guardarPlan() {
      if (!pieza || pieza.ejemplo) return;
      try {
        localStorage.setItem("forge-ultimo-stats", JSON.stringify({
          href: pieza.href, label: pieza.label || "", label_en: pieza.label_en || "",
          sub: pieza.sub || "", icon: pieza.icon || "", tipo: pieza.tipo || "",
          plan: {
            mana: manaSel.map(function (s) { return s ? { stat: s.stat, valor: s.valor, grado: s.grado } : null; }),
            teo: (teoSel[0] && teoSel[0].id) || "",
            nivel: nivel,
            amp: ampN,
            pot: potN
          }
        }));
      } catch (e) {}
    }
    function adoptar() {
      if (!pieza) return;
      pieza.ejemplo = false;
      guardarPlan();
      pintar();
    }
    function aplicarHuecos() {
      var h = huecos();
      var plan = planPendiente;
      manaSel = [];
      var i;
      for (i = 0; i < (h.mana || 0); i++) {
        var s = plan && plan.mana && plan.mana[i];
        manaSel.push(piedraValida(s) ? { stat: s.stat, valor: s.valor, grado: s.grado } : null);
      }
      teoSel = [];
      for (i = 0; i < (h.teo || 0); i++) {
        var id = plan && i === 0 ? plan.teo : "";
        var stone = null;
        teos.forEach(function (x) { if (String(x.id) === String(id)) stone = x; });
        teoSel.push(stone);
      }
      activo = h.mana ? { tipo: "mana", i: 0 } : (h.teo ? { tipo: "teo", i: 0 } : null);
      if (plan && !pieza.ejemplo) {
        nivel = Math.max(0, Number(plan.nivel) || 0);
        if (plan.amp != null) { ampN = Number(plan.amp); ampFijado = true; }
        if (plan.pot != null) { potN = Number(plan.pot); potFijado = true; }
      }
      planPendiente = null;
      if (!pieza.ejemplo) guardarPlan();
    }
    function topeMejora() {
      var m = 0;
      ((bonos && bonos.stats) || []).forEach(function (s) {
        Object.keys(s.por_nivel || {}).forEach(function (k) { if (+k > m) m = +k; });
      });
      return m;
    }
    function ajustarTopes() {
      if (bonos && nivel > topeMejora()) nivel = topeMejora();
      if (prog) {
        var at = (prog.amplify && prog.amplify.tope) || 0;
        var pt = (prog.potential && prog.potential.tope) || 0;
        if (!ampFijado || ampN == null || ampN > at) ampN = at;
        if (!potFijado || potN == null || potN > pt) potN = pt;
        if (ampN < 0) ampN = 0;
        if (potN < 0) potN = 0;
      }
    }
    function pintarEscena() {
      var escena = $("#plan-escena");
      if (!pieza) {
        escena.innerHTML = '<p class="forja-vacio">' + esc(tx("vacio")) + "</p>";
        return;
      }
      escena.innerHTML =
        '<div class="forja-hueco">' + icoForja(pieza, true) + "</div>" +
        '<h2 class="forja-nombre">' + esc(pieza.label) + "</h2>" +
        lineaEjemplo(pieza.ejemplo) +
        (pieza.sub ? '<p class="oficio-chip">' + esc(ranura(pieza.sub)) + "</p>" : "");
    }
    function socketHtml(tipo, i, sel) {
      var on = activo && activo.tipo === tipo && activo.i === i ? " on" : "";
      var cls = "piedra-socket" + on;
      var dentro = "<span>+</span>";
      var cap = "";
      if (tipo === "mana" && sel) {
        cls += " " + ((GRADO[sel.grado] && GRADO[sel.grado].cls) || "");
        dentro = '<img alt="" src="' + MANA_ICO + '"><b>+' + esc(String(sel.valor)) + "</b>" +
          '<button type="button" class="piedra-x" data-limpia="mana" data-i="' + i + '" aria-label="×">×</button>';
        cap = nombreStat(sel.stat);
      } else if (tipo === "teo" && sel) {
        cls += " " + ((GRADO[sel.g] && GRADO[sel.g].cls) || "");
        var src = iconoTeo(sel.i);
        dentro = (src ? '<img alt="" src="' + esc(src) + '">' : "") +
          '<button type="button" class="piedra-x" data-limpia="teo" data-i="' + i + '" aria-label="×">×</button>';
        cap = (sel.n && (sel.n[IDIOMA] || sel.n.es || sel.n.en)) || "";
      }
      return '<div class="piedra-cap"><div class="' + cls + '" role="button" tabindex="0" data-' + tipo + '="' + i + '">' +
        dentro + "</div><small>" + esc(cap) + "</small></div>";
    }
    function pintarHuecos() {
      var box = $("#plan-huecos");
      if (!ficha) { box.innerHTML = ""; return; }
      var h = huecos();
      var html = '<h3 class="oficio-titulo">' + esc(tx("mana")) + "</h3>";
      if (!h.mana) html += '<p class="forja-vacio">' + esc(tx("sin_mana")) + "</p>";
      else {
        html += '<div class="piedra-sockets">';
        for (var i = 0; i < h.mana; i++) html += socketHtml("mana", i, manaSel[i]);
        html += "</div>";
      }
      html += '<h3 class="oficio-titulo">' + esc(tx("teo")) + "</h3>";
      if (!h.teo) html += '<p class="forja-vacio">' + esc(tx("sin_teo")) + "</p>";
      else {
        html += '<div class="piedra-sockets">';
        for (var j = 0; j < h.teo; j++) html += socketHtml("teo", j, teoSel[j]);
        html += "</div>";
      }
      box.innerHTML = html;
      var manaOn = activo && activo.tipo === "mana" && h.mana;
      var teoOn = activo && activo.tipo === "teo" && h.teo;
      $("#plan-picker").hidden = !manaOn;
      $("#plan-teo-box").hidden = !teoOn;
    }
    function pintarStats() {
      var q = (($("#plan-stat-q") && $("#plan-stat-q").value) || "").toLowerCase();
      var keys = Object.keys(NOMBRES).filter(function (k) {
        return !q || nombreStat(k).toLowerCase().indexOf(q) >= 0;
      }).sort(function (a, b) { return nombreStat(a).localeCompare(nombreStat(b), IDIOMA || "es"); });
      $("#plan-stats").innerHTML = keys.map(function (k) {
        return '<button type="button" class="piedra-stat' + (k === statPick ? " on" : "") + '" data-stat="' + esc(k) + '">' +
          esc(nombreStat(k)) + "</button>";
      }).join("");
    }
    function pintarPares() {
      var pares = (statPick && P.mana[statPick]) || [];
      $("#plan-pares").innerHTML = pares.map(function (par) {
        var g = GRADO[par[1]] || {};
        return '<button type="button" class="piedra-par ' + (g.cls || "") + '" data-valor="' + par[0] + '" data-grado="' + par[1] + '">' +
          esc(nombreGrado(par[1])) + " <b>+" + par[0] + "</b></button>";
      }).join("");
    }
    function pintarTeo() {
      var q = (($("#plan-teo-q") && $("#plan-teo-q").value) || "").toLowerCase();
      var ids = {};
      teos.forEach(function (x) { ids[grupoTeo(x)] = 1; });
      var chips = ["todas"].concat(Object.keys(GRUPOS).filter(function (k) { return k !== "todas" && ids[k]; }));
      $("#plan-grupos").innerHTML = chips.map(function (k) {
        return '<button type="button" class="piedra-grupo' + (k === grupo ? " on" : "") + '" data-grupo="' + k + '">' +
          esc(GRUPOS[k][IDIOMA] || GRUPOS[k].es) + "</button>";
      }).join("");
      var list = teos.filter(function (x) {
        if (grupo !== "todas" && grupoTeo(x) !== grupo) return false;
        if (!q) return true;
        var nom = ((x.n && (x.n[IDIOMA] || x.n.es || x.n.en)) || "").toLowerCase();
        return nom.indexOf(q) >= 0 || efectoDe(x).toLowerCase().indexOf(q) >= 0;
      });
      $("#plan-teo").innerHTML = list.map(function (x) {
        var nom = (x.n && (x.n[IDIOMA] || x.n.es || x.n.en)) || "";
        var src = iconoTeo(x.i);
        var g = GRADO[x.g] || {};
        return '<button type="button" class="teo-card" data-teo-id="' + esc(x.id) + '">' +
          (src ? '<img alt="" src="' + esc(src) + '">' : "") +
          "<span><b class=\"" + (g.cls || "") + "\">" + esc(nom) + "</b><small>" + esc(efectoDe(x)) + "</small></span></button>";
      }).join("");
    }
    function bloqueStats(stats) {
      if (!stats || !stats.length) return "";
      return '<ul class="forja-stats">' + stats.map(function (s) {
        return "<li><span>" + esc(s.nombre) + "</span><b>" + esc(String(s.texto)) + "</b></li>";
      }).join("") + "</ul>";
    }
    function pips(attr, desde, hasta, actual, prefijo) {
      var html = '<div class="forja-pips">';
      for (var i = desde; i <= hasta; i++) {
        var cls = "forja-pip";
        if (i < actual) cls += " hecho";
        if (i === actual) cls += " ahora hecho";
        html += '<button type="button" class="' + cls + '" data-' + attr + '="' + i + '">' + prefijo + i + "</button>";
      }
      return html + "</div>";
    }
    function pintarLado() {
      var lado = $("#plan-lado");
      if (!ficha && !bonos && !prog) { lado.innerHTML = ""; return; }
      ajustarTopes();
      var html = "";
      var tot = {};
      manaSel.forEach(function (s) {
        if (!s) return;
        tot[s.stat] = (tot[s.stat] || 0) + Number(s.valor || 0);
      });
      var keys = Object.keys(tot).sort(function (a, b) { return nombreStat(a).localeCompare(nombreStat(b), IDIOMA || "es"); });
      if (keys.length) {
        html += '<h3 class="oficio-titulo">' + esc(tx("suma")) + "</h3>";
        html += '<ul class="forja-stats">' + keys.map(function (k) {
          return "<li><span>" + esc(nombreStat(k)) + "</span><b>+" + tot[k] + "</b></li>";
        }).join("") + "</ul>";
      }
      html += '<h3 class="oficio-titulo">' + esc(tx("mejora")) + "</h3>";
      var statsM = (bonos && bonos.stats) || [];
      var tope = topeMejora();
      if (!statsM.length) html += '<p class="forja-vacio">' + esc(tx("sin_mejora")) + "</p>";
      else {
        if (tope) html += pips("mas", 0, tope, nivel, "+");
        html += '<ul class="forja-stats">' + statsM.map(function (s) {
          var extra = Number((s.por_nivel && s.por_nivel[String(nivel)]) || 0);
          var texto = s.base == null ? (extra ? fmt(extra, 0) : "—") : fmt(Number(s.base) + extra, 0);
          return "<li><span>" + esc(s.nombre) + "</span><b>" + esc(texto) + "</b></li>";
        }).join("") + "</ul>";
      }
      var amp = (prog && prog.amplify) || { tope: 0, niveles: [] };
      var pot = (prog && prog.potential) || { tope: 0, niveles: [], pasos: [] };
      html += '<h3 class="oficio-titulo">' + esc(tx("amp")) + "</h3>";
      if (!amp.tope) html += '<p class="forja-vacio">' + esc(tx("sin_amp")) + "</p>";
      else {
        html += pips("amp", 1, amp.tope, ampN || amp.tope, "◆");
        var nvA = null;
        (amp.niveles || []).forEach(function (nv) { if (nv.n === (ampN || amp.tope)) nvA = nv; });
        html += bloqueStats(nvA && nvA.stats);
      }
      html += '<h3 class="oficio-titulo">' + esc(tx("pot")) + "</h3>";
      if (!pot.tope) html += '<p class="forja-vacio">' + esc(tx("sin_pot")) + "</p>";
      else {
        var potActual = potN || pot.tope;
        html += pips("pot", 1, pot.tope, potActual, "◆");
        var nvP = null;
        (pot.niveles || []).forEach(function (nv) { if (nv.n === potActual) nvP = nv; });
        html += bloqueStats(nvP && nvP.stats);
        var paso = null;
        (pot.pasos || []).forEach(function (p) { if (p.to === potActual) paso = p; });
        if (paso) {
          html += '<p class="piedra-nota">' + esc(tx("este")) + " · " + (paso.piedras || 0) + " " + esc(tx("piedras")) +
            (paso.puntos ? " · " + fmt(paso.puntos, 0) + " " + esc(tx("puntos")) : "") + "</p>";
        }
      }
      if (ficha) {
        var lineas = (ficha.soul || []).slice().sort(function (a, b) { return (b.pct || 0) - (a.pct || 0); });
        var max = 0;
        lineas.forEach(function (s) { if ((s.pct || 0) > max) max = s.pct; });
        if (!max) max = 1;
        html += '<h3 class="oficio-titulo">' + esc(tx("alma")) + "</h3>";
        if (!lineas.length) html += '<p class="forja-vacio">' + esc(tx("sin_alma")) + "</p>";
        else {
          var h = huecos();
          var nota = (h.propiedades && h.lista) ? tx("alma_nota").replace("{n}", h.propiedades).replace("{lista}", h.lista) : tx("alma_simple");
          html += '<p class="piedra-nota">' + esc(nota) + "</p><ul class=\"piedra-lineas\">" +
            lineas.map(function (s) {
              var w = Math.max(4, Math.round(((s.pct || 0) / max) * 100));
              return '<li><span class="piedra-nom">' + esc(s.nombre) + '</span><span class="piedra-barra"><i style="width:' + w +
                '%"></i></span><b>' + esc(s.chance || "") + "</b><small>" + esc(s.min || "") + "–" + esc(s.max || "") + "</small></li>";
            }).join("") + "</ul>";
        }
        var sN = huecos().sync;
        var syncTxt = sN === true ? tx("sync_si") : (sN === false ? tx("sync_no") : tx("sync_na"));
        html += '<h3 class="oficio-titulo">' + esc(tx("sync")) + '</h3><p class="piedra-nota">' + esc(syncTxt) + "</p>";
        if (teoSel[0]) {
          html += '<h3 class="oficio-titulo">' + esc(tx("teo")) + "</h3>";
          var nom = (teoSel[0].n && (teoSel[0].n[IDIOMA] || teoSel[0].n.es || teoSel[0].n.en)) || "";
          html += '<p class="piedra-nota"><b>' + esc(nom) + "</b> " + esc(efectoDe(teoSel[0])) + "</p>";
        }
      }
      lado.innerHTML = html;
    }
    function pintar() {
      pintarEscena();
      pintarHuecos();
      pintarStats();
      pintarPares();
      pintarTeo();
      pintarLado();
    }
    function cargar(p) {
      pieza = p;
      planPendiente = (!p.ejemplo && p.plan) ? p.plan : null;
      marcarAtajos("plan-atajos", "data-href", p.href);
      ficha = null;
      bonos = null;
      prog = null;
      manaSel = [];
      teoSel = [];
      activo = null;
      statPick = "";
      nivel = 0;
      ampN = null;
      potN = null;
      ampFijado = false;
      potFijado = false;
      $("#plan-lista").innerHTML = "";
      $("#plan-escena").innerHTML = avisoTrayendo(p.label);
      $("#plan-huecos").innerHTML = "";
      $("#plan-lado").innerHTML = "";
      $("#plan-picker").hidden = true;
      $("#plan-teo-box").hidden = true;
      var gen = ++cargaGen;
      var lang = encodeURIComponent(IDIOMA || "es");
      api("GET", "/api/datos/ficha?href=" + encodeURIComponent(p.href || "") + "&lang=" + lang).then(function (d) {
        if (gen !== cargaGen) return;
        ficha = d;
        if (d && d.icon) pieza.icon = d.icon;
        aplicarHuecos();
        pintar();
      }).catch(function () {
        if (gen !== cargaGen) return;
        $("#plan-escena").innerHTML = '<p class="forja-vacio">' + esc(tx("vacio")) + "</p>";
      });
      api("GET", "/api/datos/bonos?href=" + encodeURIComponent(p.href || "") + "&lang=" + lang).then(function (d) {
        if (gen !== cargaGen) return;
        bonos = d;
        pintar();
      }).catch(function () { if (gen === cargaGen) { bonos = { stats: [] }; pintar(); } });
      api("GET", "/api/datos/progresion?href=" + encodeURIComponent(p.href || "") + "&lang=" + lang).then(function (d) {
        if (gen !== cargaGen) return;
        prog = d;
        pintar();
      }).catch(function () { if (gen === cargaGen) { prog = { amplify: { tope: 0 }, potential: { tope: 0 } }; pintar(); } });
    }
    function buscar() {
      var q = ($("#plan-q").value || "").trim();
      var lista = $("#plan-lista");
      if (q.length < 2) { lista.innerHTML = ""; return; }
      var gen = ++buscaGen;
      if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(tx("buscando"));
      api("GET", "/api/datos/buscar?q=" + encodeURIComponent(q) + "&tipo=objetos&lang=" + encodeURIComponent(IDIOMA || "es") + "&limite=16").then(function (d) {
        if (gen !== buscaGen) return;
        var vistos = {};
        var rows = (d.resultados || []).filter(function (r) {
          if (String(r.icon || "").indexOf("/game/items/equip/") !== 0) return false;
          var k = (r.label_en || r.label) + "|" + (r.sub || "");
          if (vistos[k]) return false;
          vistos[k] = 1;
          return true;
        }).slice(0, 8);
        if (!rows.length) {
          lista.innerHTML = '<p class="forja-vacio">' + esc(tx("nada")) + "</p>";
          return;
        }
        lista.innerHTML = rows.map(function (r, i) {
          return '<button type="button" class="forja-op" data-i="' + i + '">' + icoForja(r, false) +
            "<span><b>" + esc(r.label) + "</b><small>" + esc(ranura(r.sub)) + "</small></span></button>";
        }).join("");
        lista._rows = rows;
      }).catch(function () {
        if (gen !== buscaGen) return;
        lista.innerHTML = '<p class="forja-vacio">' + esc(tx("nada")) + "</p>";
      });
    }
    $("#plan-q").addEventListener("input", function () {
      clearTimeout(buscaTimer);
      var q = ($("#plan-q").value || "").trim();
      var lista = $("#plan-lista");
      if (q.length < 2) lista.innerHTML = "";
      else if (!lista.querySelector(".forja-busca")) lista.innerHTML = avisoBusca(tx("buscando"));
      buscaTimer = setTimeout(buscar, 220);
    });
    $("#plan-stat-q").addEventListener("input", pintarStats);
    $("#plan-teo-q").addEventListener("input", pintarTeo);
    $("#main").addEventListener("click", function (ev) {
      var atajo = pulsoAtajo(ev, "plan-atajos");
      if (atajo) { cargar(atajo); return; }
      var limpia = ev.target.closest("[data-limpia]");
      if (limpia && $("#plan-huecos").contains(limpia)) {
        ev.stopPropagation();
        var tipo = limpia.getAttribute("data-limpia");
        var idx = +limpia.getAttribute("data-i");
        if (tipo === "mana") manaSel[idx] = null;
        else teoSel[idx] = null;
        adoptar();
        return;
      }
      var op = ev.target.closest("#plan-lista .forja-op");
      if (op) {
        var row = ($("#plan-lista")._rows || [])[+op.getAttribute("data-i")];
        if (row) cargar(row);
        return;
      }
      var mana = ev.target.closest("#plan-huecos [data-mana]");
      if (mana && ficha) { activo = { tipo: "mana", i: +mana.getAttribute("data-mana") }; pintar(); return; }
      var teo = ev.target.closest("#plan-huecos [data-teo]");
      if (teo && ficha) { activo = { tipo: "teo", i: +teo.getAttribute("data-teo") }; pintar(); return; }
      var st = ev.target.closest("#plan-stats [data-stat]");
      if (st) { statPick = st.getAttribute("data-stat"); pintarStats(); pintarPares(); return; }
      var par = ev.target.closest("#plan-pares [data-valor]");
      if (par && activo && activo.tipo === "mana") {
        manaSel[activo.i] = { stat: statPick, valor: +par.getAttribute("data-valor"), grado: +par.getAttribute("data-grado") };
        adoptar();
        return;
      }
      var grupoBtn = ev.target.closest("#plan-grupos [data-grupo]");
      if (grupoBtn) { grupo = grupoBtn.getAttribute("data-grupo"); pintarTeo(); return; }
      var teoCard = ev.target.closest("#plan-teo [data-teo-id]");
      if (teoCard && activo && activo.tipo === "teo") {
        var id = teoCard.getAttribute("data-teo-id");
        var stone = null;
        teos.forEach(function (x) { if (String(x.id) === String(id)) stone = x; });
        if (stone) teoSel[activo.i] = stone;
        adoptar();
        return;
      }
      var mas = ev.target.closest("#plan-lado [data-mas]");
      if (mas) { nivel = +mas.getAttribute("data-mas"); adoptar(); return; }
      var amp = ev.target.closest("#plan-lado [data-amp]");
      if (amp) { ampN = +amp.getAttribute("data-amp"); ampFijado = true; adoptar(); return; }
      var pot = ev.target.closest("#plan-lado [data-pot]");
      if (pot) { potN = +pot.getAttribute("data-pot"); potFijado = true; adoptar(); return; }
    });
    var prev = leerUltimo("forge-ultimo-stats");
    if (prev && prev.href) {
      var guardada = localizarPieza(prev);
      guardada.ejemplo = false;
      guardada.plan = prev.plan || null;
      cargar(guardada);
    } else {
      cargar(piezaLista(piezaPorHref(HREF_CUCHILLA), true));
    }
  }

  /* ---------- Pantheon ---------- */
  function renderPantheon() {
    var TIPOS = {
      coloso: {
        n: 1,
        sprite: [1, 832, 1728],
        dioses: ["justice", "time", "destruction"],
        grados: [
          { id: "raro", lines: 2, pts: 35, g: 21 },
          { id: "unico", lines: 3, pts: 45, g: 41 },
          { id: "epico", lines: 3, pts: 55, g: 51 }
        ]
      },
      escultura: {
        n: 4,
        sprite: [1, 1920, 1728],
        dioses: ["freedom", "death", "space"],
        grados: [
          { id: "comun", lines: 1, pts: 6, g: 11 },
          { id: "raro", lines: 2, pts: 8, g: 21 },
          { id: "legendario", lines: 2, pts: 10, g: 31 },
          { id: "unico", lines: 3, pts: 12, g: 41 }
        ]
      },
      obra: {
        n: 12,
        sprite: [1, 512, 1664],
        dioses: ["illusion", "wisdom", "destiny", "life"],
        grados: [
          { id: "raro", lines: 2, pts: 2, g: 21 },
          { id: "legendario", lines: 2, pts: 3, g: 31 },
          { id: "unico", lines: 3, pts: 4, g: 41 },
          { id: "epico", lines: 3, pts: 5, g: 51 }
        ]
      }
    };
    var ORDEN = ["coloso", "escultura", "obra"];
    var GRADO = {
      comun: { es: "Común", en: "Common", fr: "Commun", de: "Gewöhnlich", pt: "Comum", ru: "Обычный", ko: "일반", ja: "コモン", cls: "g11" },
      raro: { es: "Raro", en: "Rare", fr: "Rare", de: "Selten", pt: "Raro", ru: "Редкий", ko: "희귀", ja: "レア", cls: "g21" },
      legendario: { es: "Legendario", en: "Legendary", fr: "Légendaire", de: "Legendär", pt: "Lendário", ru: "Легендарный", ko: "전설", ja: "レジェンド", cls: "g31" },
      unico: { es: "Único", en: "Unique", fr: "Unique", de: "Einzigartig", pt: "Único", ru: "Уникальный", ko: "유니크", ja: "ユニーク", cls: "g41" },
      epico: { es: "Épico", en: "Epic", fr: "Épique", de: "Episch", pt: "Épico", ru: "Эпический", ko: "에픽", ja: "エピック", cls: "g51" }
    };
    var DIOSES = {
      justice: { es: "Justicia [Nezekan]", en: "Justice [Nezekan]", fr: "Justice [Nezekan]", de: "Gerechtigkeit [Nezekan]", pt: "Justiça [Nezekan]", ru: "[Неджакан] Справедливость", ko: "정의[네자칸]", ja: "正義[ネザカン]" },
      time: { es: "Tiempo [Siel]", en: "Time [Siel]", fr: "Temps [Siel]", de: "Zeit [Siel]", pt: "Tempo [Siel]", ru: "[Сиэль] Время", ko: "시간[시엘]", ja: "時間[シエル]" },
      destruction: { es: "Destrucción [Zikel]", en: "Destruction [Zikel]", fr: "Destruction [Zikel]", de: "Zerstörung [Zikel]", pt: "Destruição [Zikel]", ru: "[Джикел] Разрушение", ko: "파괴[지켈]", ja: "破壊[ジケル]" },
      freedom: { es: "Libertad [Vaizel]", en: "Freedom [Vaizel]", fr: "Liberté [Vaizel]", de: "Freiheit [Vaizel]", pt: "Liberdade [Vaizel]", ru: "[Байзел] Свобода", ko: "자유[바이젤]", ja: "自由[バイゼル]" },
      death: { es: "Muerte [Triniel]", en: "Death [Triniel]", fr: "Mort [Triniel]", de: "Tod [Triniel]", pt: "Morte [Triniel]", ru: "[Триниэль] Смерть", ko: "죽음[트리니엘]", ja: "死[トリニエル]" },
      space: { es: "Espacio [Israphel]", en: "Space [Israphel]", fr: "Espace [Israphel]", de: "Raum [Israphel]", pt: "Espaço [Israphel]", ru: "[Израфель] Пространство", ko: "공간[이스라펠]", ja: "空間[イズラフェル]" },
      illusion: { es: "Fantasía [Kaisinel]", en: "Illusion [Kaisinel]", fr: "Illusion [Kaisinel]", de: "Illusion [Kaisinel]", pt: "Ilusão [Kaisinel]", ru: "[Кайсинель] Видение", ko: "환상[카이시넬]", ja: "幻想[カイジネル]" },
      wisdom: { es: "Sabiduría [Lumiel]", en: "Wisdom [Lumiel]", fr: "Sagesse [Lumiel]", de: "Weisheit [Lumiel]", pt: "Sabedoria [Lumiel]", ru: "[Румиэль] Мудрость", ko: "지혜[루미엘]", ja: "知恵[ルミエル]" },
      destiny: { es: "Destino [Marchutan]", en: "Destiny [Marchutan]", fr: "Destinée [Marchutan]", de: "Schicksal [Marchutan]", pt: "Destino [Marchutan]", ru: "[Маркутан] Судьба", ko: "운명[마르쿠탄]", ja: "運命[マルクタン]" },
      life: { es: "Vida [Yustiel]", en: "Life [Yustiel]", fr: "Vie [Yustiel]", de: "Leben [Yustiel]", pt: "Vida [Yustiel]", ru: "[Юстиэль] Жизнь", ko: "생명[유스티엘]", ja: "生命[ユスティエル]" }
    };
    var TIPO_NOM = {
      coloso: { es: "Coloso", en: "Colossus", fr: "Colosse", de: "Koloss", pt: "Colosso", ru: "Колосс", ko: "거상", ja: "巨像" },
      escultura: { es: "Escultura", en: "Statue", fr: "Sculpture", de: "Statue", pt: "Escultura", ru: "Скульптура", ko: "조각상", ja: "彫像" },
      obra: { es: "Obra maestra", en: "Artwork", fr: "Œuvre d'art", de: "Gemälde", pt: "Obra-prima", ru: "Картина", ko: "명화", ja: "名画" }
    };
    var OBRA_EJ = { es: "Obra maestra: Templo de Fuego", en: "Artwork: Fire Temple", fr: "Œuvre d'art : Temple Divin du Feu", de: "Gemälde: Feuertempel", pt: "Obra-prima: Templo Divino do Fogo", ru: "Картина: Храм огня", ko: "명화: 불의 신전", ja: "名画：炎の神殿" };
    var PAN = {
      sub: { es: "1 coloso, 4 esculturas y 12 obras. Cada línea lleva un stat de los que la guía asigna a ese tipo.", en: "1 colossus, 4 statues and 12 artworks. Each line takes a stat the guide assigns to that type.", fr: "1 colosse, 4 sculptures et 12 œuvres. Chaque ligne prend un stat que le guide donne à ce type.", de: "1 Koloss, 4 Statuen und 12 Gemälde. Jede Linie nimmt einen Wert, den die Anleitung diesem Typ gibt.", pt: "1 colosso, 4 esculturas e 12 obras. Cada linha leva um atributo que o guia dá a esse tipo.", ru: "1 колосс, 4 скульптуры и 12 картин. Каждая линия берёт стат, который гид даёт этому типу.", ko: "거상 1, 조각상 4, 명화 12. 각 라인은 가이드가 그 종류에 둔 스탯입니다.", ja: "巨像1、彫像4、名画12。各ラインはその種類にガイドが割り当てたステータス。" },
      grado: { es: "Grado", en: "Grade", fr: "Grade", de: "Grad", pt: "Grau", ru: "Редкость", ko: "등급", ja: "等級" },
      linea: { es: "Línea", en: "Line", fr: "Ligne", de: "Linie", pt: "Linha", ru: "Линия", ko: "라인", ja: "ライン" },
      suma: { es: "Suma por stat", en: "Total by stat", fr: "Total par stat", de: "Summe je Wert", pt: "Soma por atributo", ru: "Сумма по стату", ko: "스탯별 합계", ja: "ステータスごとの合計" },
      vacio: { es: "Elige el grado de un hueco. Luego asigna cada línea.", en: "Pick a slot's grade. Then assign each line.", fr: "Choisis le grade d'un emplacement. Puis assigne chaque ligne.", de: "Wähle den Grad eines Platzes. Dann jede Linie.", pt: "Escolha o grau de um encaixe. Depois atribua cada linha.", ru: "Выбери редкость слота. Потом назначь каждую линию.", ko: "칸의 등급을 고르고, 각 라인을 지정하세요.", ja: "枠の等級を選び、各ラインを割り当てる。" },
      nota_kr: { es: "Los puntos de cada grado salen de la guía y se midieron en Corea. Este extracto nombra las decoraciones y no publica las líneas de cada una.", en: "The points for each grade come from the guide and were measured in Korea. This extract names the decorations and does not publish each one's lines.", fr: "Les points de chaque grade viennent du guide et ont été mesurés en Corée. Cet extrait nomme les décorations et ne publie pas leurs lignes.", de: "Die Punkte jedes Grades stehen in der Anleitung und wurden in Korea gemessen. Dieser Auszug nennt die Dekorationen und nicht die Linien jeder einzelnen.", pt: "Os pontos de cada grau vêm do guia e foram medidos na Coreia. Este extrato nomeia as decorações e não publica as linhas de cada uma.", ru: "Очки каждого грейда взяты из гида и измерены в Корее. Эта выгрузка называет декорации и не публикует линии каждой.", ko: "등급별 점수는 가이드의 값이고 한국에서 측정했습니다. 이 추출본은 장식 이름만 있고 각각의 라인은 없습니다.", ja: "各等級のポイントはガイドの値で、韓国で測ったもの。この抽出は装飾の名前だけで、それぞれのラインは載っていない。" },
      nota_epico: { es: "La guía dice que un par de obras épicas dan 4 líneas en vez de 3. No nombra cuáles.", en: "The guide says a pair of epic artworks give 4 lines instead of 3. It does not name them.", fr: "Le guide dit qu'une paire d'œuvres épiques donne 4 lignes au lieu de 3. Il ne les nomme pas.", de: "Die Anleitung sagt, ein Paar epischer Gemälde gibt 4 Linien statt 3. Sie nennt sie nicht.", pt: "O guia diz que um par de obras épicas dá 4 linhas em vez de 3. Não diz quais.", ru: "Гид говорит, что пара эпических картин даёт 4 линии вместо 3. Не называет какие.", ko: "가이드는 에픽 명화 한 쌍이 3줄이 아니라 4줄이라고 합니다. 어느 것인지 말하지 않습니다.", ja: "ガイドはエピックの名画の一組が3ラインではなく4ラインだと言う。どれかは書いていない。" },
      nota_wis: { es: "La guía nombra tres colosos que también traen Sabiduría junto a Tiempo y Destrucción. Esos nombres no están en este extracto, así que Sabiduría no se ofrece en todos los colosos.", en: "The guide names three colossi that also bring Wisdom alongside Time and Destruction. Those names are not in this extract, so Wisdom is not offered on every colossus.", fr: "Le guide nomme trois colosses qui apportent aussi la Sagesse avec Temps et Destruction. Ces noms ne sont pas dans cet extrait, donc la Sagesse n'est pas offerte sur tous les colosses.", de: "Die Anleitung nennt drei Kolosse, die auch Weisheit neben Zeit und Zerstörung bringen. Diese Namen fehlen in diesem Auszug, deshalb gibt es Weisheit nicht bei jedem Koloss.", pt: "O guia nomeia três colossos que também trazem Sabedoria junto de Tempo e Destruição. Esses nomes não estão neste extrato, por isso Sabedoria não entra em todos os colossos.", ru: "Гид называет трёх колосов, которые дают ещё Мудрость вместе со Временем и Разрушением. Этих имён нет в выгрузке, поэтому Мудрость не предлагается на каждом колоссе.", ko: "가이드는 시간과 파괴와 함께 지혜를 주는 거상 셋을 부릅니다. 그 이름은 이 추출본에 없어서, 모든 거상에 지혜를 두지 않습니다.", ja: "ガイドは時間と破壊に加えて知恵も持つ巨像を三つ名指しする。その名前はこの抽出にないので、すべての巨像に知恵は出さない。" }
    };
    function tx(k) {
      var f = PAN[k];
      return (f && (f[IDIOMA] || f.es || f.en)) || k;
    }
    function langDe(obj) { return (obj && (obj[IDIOMA] || obj.es || obj.en)) || ""; }
    function nombreTipo(id) { return langDe(TIPO_NOM[id]); }
    function nombreDios(id) { return langDe(DIOSES[id]); }
    function nombreGrado(id) { return langDe(GRADO[id]); }
    function gradoDe(slot) {
      if (!slot || !slot.grado) return null;
      var lista = (TIPOS[slot.tipo] && TIPOS[slot.tipo].grados) || [];
      for (var i = 0; i < lista.length; i++) if (lista[i].id === slot.grado) return lista[i];
      return null;
    }
    function huecosVacios() {
      var out = [];
      ORDEN.forEach(function (tipo) {
        for (var i = 0; i < TIPOS[tipo].n; i++) out.push({ tipo: tipo, grado: "", lineas: [] });
      });
      return out;
    }
    function indiceEjemplo() {
      return TIPOS.coloso.n + TIPOS.escultura.n;
    }
    function sanear(lista) {
      if (!lista || lista.length !== 17) return null;
      var base = huecosVacios();
      for (var i = 0; i < base.length; i++) {
        var raw = lista[i] || {};
        if (raw.tipo !== base[i].tipo) return null;
        var slot = { tipo: base[i].tipo, grado: "", lineas: [] };
        var g = null;
        (TIPOS[slot.tipo].grados || []).forEach(function (row) { if (row.id === raw.grado) g = row; });
        if (g) {
          slot.grado = g.id;
          var prev = raw.lineas || [];
          for (var n = 0; n < g.lines; n++) {
            var d = prev[n];
            slot.lineas.push(TIPOS[slot.tipo].dioses.indexOf(d) >= 0 ? d : "");
          }
        }
        base[i] = slot;
      }
      return base;
    }

    var slots = huecosVacios();
    var activo = indiceEjemplo();
    var ejemplo = true;
    var guardado = null;
    try { guardado = JSON.parse(localStorage.getItem("forge-ultimo-pantheon") || "null"); } catch (e) { guardado = null; }
    var limpio = guardado && sanear(guardado.slots);
    if (limpio) {
      slots = limpio;
      ejemplo = false;
      activo = Math.max(0, Math.min(16, Number(guardado.activo) || 0));
    }

    var body =
      '<div class="forja panteon">' +
      '<div class="forja-banco">' +
      '<div id="pan-sala"></div>' +
      '<div id="pan-picker"></div>' +
      "</div>" +
      '<aside id="pan-lado" class="forja-lado"></aside></div>';
    $("#main").innerHTML = shell("ht.pantheon.titulo", "ht.pantheon.sub", body, "progression__pantheon-wardrobe-y-titulos-stats-ocultos");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = tx("sub");

    function guardar() {
      if (ejemplo) return;
      try {
        localStorage.setItem("forge-ultimo-pantheon", JSON.stringify({
          activo: activo,
          slots: slots.map(function (s) { return { tipo: s.tipo, grado: s.grado, lineas: s.lineas.slice() }; })
        }));
      } catch (e2) {}
    }
    function adoptar() {
      ejemplo = false;
      guardar();
      pintar();
    }
    function slotHtml(i) {
      var s = slots[i];
      var tipo = TIPOS[s.tipo];
      var g = gradoDe(s);
      var cls = "piedra-socket" + (i === activo ? " on" : "") + (g ? " " + GRADO[g.id].cls : "");
      var cap = (ejemplo && i === indiceEjemplo()) ? langDe(OBRA_EJ) : nombreTipo(s.tipo);
      var sub = g ? (nombreGrado(g.id) + " · " + g.lines + " × " + g.pts) : "";
      return '<div class="piedra-cap"><div class="' + cls + '" role="button" tabindex="0" data-hueco="' + i + '">' +
        icoForja({ sprite: tipo.sprite, label: cap }, false) +
        "</div><small>" + esc(cap) + (sub ? "<br>" + esc(sub) : "") + "</small>" +
        (ejemplo && i === indiceEjemplo() ? lineaEjemplo(true) : "") + "</div>";
    }
    function pintarSala() {
      var html = "";
      var i = 0;
      ORDEN.forEach(function (tipo) {
        html += '<h3 class="oficio-titulo">' + esc(nombreTipo(tipo)) + " · " + TIPOS[tipo].n + "</h3>";
        html += '<div class="piedra-sockets">';
        for (var k = 0; k < TIPOS[tipo].n; k++, i++) html += slotHtml(i);
        html += "</div>";
      });
      $("#pan-sala").innerHTML = html;
    }
    function pintarPicker() {
      var s = slots[activo];
      var tipo = TIPOS[s.tipo];
      var g = gradoDe(s);
      var grados = '<h3 class="oficio-titulo">' + esc(tx("grado")) + "</h3><div class=\"piedra-pares\">" +
        tipo.grados.map(function (row) {
          return '<button type="button" class="piedra-par ' + GRADO[row.id].cls + (g && g.id === row.id ? " on" : "") +
            '" data-grado="' + row.id + '">' + esc(nombreGrado(row.id)) + " · " + row.lines + " × " + row.pts + "</button>";
        }).join("") + "</div>";
      var lineas = "";
      if (g) {
        for (var n = 0; n < g.lines; n++) {
          var elegido = s.lineas[n] || "";
          lineas += '<div class="panteon-linea"><span>' + esc(tx("linea")) + " " + (n + 1) +
            '</span><div class="piedra-grupos">' + tipo.dioses.map(function (id) {
              return '<button type="button" class="piedra-grupo' + (elegido === id ? " on" : "") +
                '" data-lin="' + n + '" data-dios="' + id + '">' + esc(nombreDios(id)) + "</button>";
            }).join("") + "</div></div>";
        }
      }
      $("#pan-picker").innerHTML = grados + lineas;
    }
    function pintarLado() {
      var tot = {};
      slots.forEach(function (s) {
        var g = gradoDe(s);
        if (!g) return;
        (s.lineas || []).forEach(function (id) {
          if (!id) return;
          tot[id] = (tot[id] || 0) + g.pts;
        });
      });
      var keys = Object.keys(tot).sort(function (a, b) {
        return nombreDios(a).localeCompare(nombreDios(b), IDIOMA || "es");
      });
      var html = '<h3 class="oficio-titulo">' + esc(tx("suma")) + "</h3>";
      if (!keys.length) html += '<p class="forja-vacio">' + esc(tx("vacio")) + "</p>";
      else {
        html += '<ul class="forja-stats">' + keys.map(function (id) {
          return "<li><span>" + esc(nombreDios(id)) + "</span><b>" + tot[id] + "</b></li>";
        }).join("") + "</ul>";
      }
      html += '<p class="piedra-nota">' + esc(tx("nota_kr")) + "</p>";
      html += '<p class="piedra-nota">' + esc(tx("nota_epico")) + "</p>";
      html += '<p class="piedra-nota">' + esc(tx("nota_wis")) + "</p>";
      $("#pan-lado").innerHTML = html;
    }
    function pintar() {
      pintarSala();
      pintarPicker();
      pintarLado();
    }
    $("#main").addEventListener("click", function (ev) {
      var hueco = ev.target.closest("#pan-sala [data-hueco]");
      if (hueco) {
        activo = +hueco.getAttribute("data-hueco");
        if (!ejemplo) guardar();
        pintar();
        return;
      }
      var grado = ev.target.closest("#pan-picker [data-grado]");
      if (grado) {
        var s = slots[activo];
        var id = grado.getAttribute("data-grado");
        var row = null;
        TIPOS[s.tipo].grados.forEach(function (g) { if (g.id === id) row = g; });
        if (!row) return;
        var prev = s.lineas || [];
        var next = [];
        for (var n = 0; n < row.lines; n++) {
          var d = prev[n];
          next.push(TIPOS[s.tipo].dioses.indexOf(d) >= 0 ? d : "");
        }
        s.grado = id;
        s.lineas = next;
        adoptar();
        return;
      }
      var dios = ev.target.closest("#pan-picker [data-dios]");
      if (dios) {
        var sl = slots[activo];
        var lin = +dios.getAttribute("data-lin");
        var cual = dios.getAttribute("data-dios");
        if (!sl.lineas || lin >= sl.lineas.length) return;
        sl.lineas[lin] = sl.lineas[lin] === cual ? "" : cual;
        adoptar();
      }
    });
    pintar();
  }

  /* ---------- Arcana ---------- */
  function renderArcana() {
    var PIEZAS = ["compass", "bell", "parchment", "mirror", "chalice"];
    var CARTA = {
      compass: {
        icono: "icons/objetos/Icon_Arcana_Card_Compass_u_PveSet2.webp",
        dun: "deus",
        tipo: { es: "Brújula", en: "Compass", fr: "Boussole", de: "Kompass", pt: "Bússola", ru: "Компас", ko: "나침반", ja: "コンパス" },
        vigor: { es: "Arcana: Brújula de vitalidad", en: "Arcana: Compass of Vigor", fr: "Arcane : Boussole de vigueur", de: "Arkana: Kompass der Lebenskraft", pt: "Arcana: Bússola do Vigor", ru: "Аркана: Компас жизни", ko: "아르카나: 활력의 나침반", ja: "アルカナ：活力のコンパス" },
        magic: { es: "Arcana: Brújula de magia", en: "Arcana: Compass of Magic", fr: "Arcane : Boussole de magie", de: "Arkana: Kompass der Magie", pt: "Arcana: Bússola da Mana", ru: "Аркана: Компас магии", ko: "아르카나: 마력의 나침반", ja: "アルカナ：魔力のコンパス" }
      },
      bell: {
        icono: "icons/objetos/Icon_Arcana_Card_Bell_u_DefenceSet2.webp",
        dun: "deus",
        tipo: { es: "Campana", en: "Bell", fr: "Cloche", de: "Glocke", pt: "Sino", ru: "Колокол", ko: "종", ja: "鐘" },
        vigor: { es: "Arcana: Campana de vitalidad", en: "Arcana: Bell of Vigor", fr: "Arcane : Cloche de vigueur", de: "Arkana: Glocke der Lebenskraft", pt: "Arcana: Sino do Vigor", ru: "Аркана: Колокол жизни", ko: "아르카나: 활력의 종", ja: "アルカナ：活力の鐘" },
        magic: { es: "Arcana: Campana de magia", en: "Arcana: Bell of Magic", fr: "Arcane : Cloche de magie", de: "Arkana: Glocke der Magie", pt: "Arcana: Sino da Mana", ru: "Аркана: Колокол магии", ko: "아르카나: 마력의 종", ja: "アルカナ：魔力の鐘" }
      },
      parchment: {
        icono: "icons/objetos/Icon_Arcana_Card_Parchment_u_PveSet2.webp",
        dun: "arkanis",
        tipo: { es: "Pergamino", en: "Parchment", fr: "Manuscrit", de: "Pergament", pt: "Manuscrito", ru: "Пергамент", ko: "양피지", ja: "羊皮紙" },
        vigor: { es: "Arcana: Pergamino de vitalidad", en: "Arcana: Parchment of Vigor", fr: "Arcane : Manuscrit de vigueur", de: "Arkana: Pergament der Lebenskraft", pt: "Arcana: Manuscrito do Vigor", ru: "Аркана: Пергамент жизни", ko: "아르카나: 활력의 양피지", ja: "アルカナ：活力の羊皮紙" },
        magic: { es: "Arcana: Pergamino de magia", en: "Arcana: Parchment of Magic", fr: "Arcane : Manuscrit de magie", de: "Arkana: Pergament der Magie", pt: "Arcana: Manuscrito da Mana", ru: "Аркана: Пергамент магии", ko: "아르카나: 마력의 양피지", ja: "アルカナ：魔力の羊皮紙" }
      },
      mirror: {
        icono: "icons/objetos/Icon_Arcana_Card_Mirror_u_PveSet2.webp",
        dun: "arkanis",
        tipo: { es: "Espejo", en: "Mirror", fr: "Miroir", de: "Spiegel", pt: "Espelho", ru: "Зеркало", ko: "거울", ja: "鏡" },
        vigor: { es: "Arcana: Espejo de vitalidad", en: "Arcana: Mirror of Vigor", fr: "Arcane : Miroir de vigueur", de: "Arkana: Spiegel der Lebenskraft", pt: "Arcana: Espelho do Vigor", ru: "Аркана: Зеркало жизни", ko: "아르카나: 활력의 거울", ja: "アルカナ：活力の鏡" },
        magic: { es: "Arcana: Espejo de magia", en: "Arcana: Mirror of Magic", fr: "Arcane : Miroir de magie", de: "Arkana: Spiegel der Magie", pt: "Arcana: Espelho da Mana", ru: "Аркана: Зеркало магии", ko: "아르카나: 마력의 거울", ja: "アルカナ：魔力の鏡" }
      },
      chalice: {
        icono: "icons/objetos/Icon_Arcana_Card_Grail_u_PveSet2.webp",
        dun: "ambas",
        tipo: { es: "Cáliz", en: "Chalice", fr: "Calice", de: "Heiliger Gral", pt: "Cálice", ru: "Грааль", ko: "성배", ja: "聖杯" },
        vigor: { es: "Arcana: Cáliz de vitalidad", en: "Arcana: Chalice of Vigor", fr: "Arcane : Calice de vigueur", de: "Arkana: Heiliger Gral der Lebenskraft", pt: "Arcana: Cálice do Vigor", ru: "Аркана: Грааль жизни", ko: "아르카나: 활력의 성배", ja: "アルカナ：活力の聖杯" },
        magic: { es: "Arcana: Cáliz de magia", en: "Arcana: Chalice of Magic", fr: "Arcane : Calice de magie", de: "Arkana: Heiliger Gral der Magie", pt: "Arcana: Cálice da Mana", ru: "Аркана: Грааль магии", ko: "아르카나: 마력의 성배", ja: "アルカナ：魔力の聖杯" }
      }
    };
    var GRADO = {
      comun: { n: 1, g: "g11", es: "Común", en: "Common", fr: "Commun", de: "Gewöhnlich", pt: "Comum", ru: "Обычный", ko: "일반", ja: "コモン" },
      raro: { n: 2, g: "g21", es: "Raro", en: "Rare", fr: "Rare", de: "Selten", pt: "Raro", ru: "Редкий", ko: "희귀", ja: "レア" },
      legendario: { n: 3, g: "g31", es: "Legendario", en: "Legendary", fr: "Légendaire", de: "Legendär", pt: "Lendário", ru: "Легендарный", ko: "전설", ja: "レジェンド" },
      unico: { n: 4, g: "g41", es: "Único", en: "Unique", fr: "Unique", de: "Einzigartig", pt: "Único", ru: "Уникальный", ko: "유니크", ja: "ユニーク" }
    };
    var ORDEN_GRADO = ["comun", "raro", "legendario", "unico"];
    var DUN = {
      deus: { es: "Base de Investigación Deus", en: "Deus Research Base", fr: "Base de Recherche Deus", de: "Forschungsbasis Deus", pt: "Base de Pesquisa Deus", ru: "Исследовательская база Деус", ko: "데우스 연구기지", ja: "デウス研究基地" },
      arkanis: { es: "Shattered Arkanis", en: "Shattered Arkanis", fr: "Shattered Arkanis", de: "Shattered Arkanis", pt: "Shattered Arkanis", ru: "Shattered Arkanis", ko: "Shattered Arkanis", ja: "Shattered Arkanis" }
    };
    var ARC = {
      sub: { es: "Cinco cartas del cliente. El grado dice cuántas habilidades lleva cada una.", en: "Five cards from the client. The grade says how many skills each one carries.", fr: "Cinq cartes du client. Le grade dit combien de compétences chacune porte.", de: "Fünf Karten aus dem Client. Der Grad sagt, wie viele Fähigkeiten jede trägt.", pt: "Cinco cartas do cliente. O grau diz quantas habilidades cada uma traz.", ru: "Пять карт из клиента. Редкость говорит, сколько умений на каждой.", ko: "클라이언트의 카드 다섯 장. 등급은 각 카드의 기술 수입니다.", ja: "クライアントのカード5枚。等級はそれぞれのスキル数。" },
      version: { es: "Versión", en: "Version", fr: "Version", de: "Version", pt: "Versão", ru: "Версия", ko: "버전", ja: "バージョン" },
      grado: { es: "Grado", en: "Grade", fr: "Grade", de: "Grad", pt: "Grau", ru: "Редкость", ko: "등급", ja: "等級" },
      habilidades: { es: "Habilidades en la carta", en: "Skills on the card", fr: "Compétences sur la carte", de: "Fähigkeiten auf der Karte", pt: "Habilidades na carta", ru: "Умения на карте", ko: "카드의 기술", ja: "カードのスキル" },
      vacio: { es: "Elige el grado de una carta.", en: "Pick a card's grade.", fr: "Choisis le grade d'une carte.", de: "Wähle den Grad einer Karte.", pt: "Escolha o grau de uma carta.", ru: "Выбери редкость карты.", ko: "카드의 등급을 고르세요.", ja: "カードの等級を選ぶ。" },
      sets: { es: "Sets", en: "Sets", fr: "Sets", de: "Sets", pt: "Sets", ru: "Сеты", ko: "세트", ja: "セット" },
      set_nota: { es: "Referencia del parche coreano de febrero de 2026. El extracto no dice qué versión pertenece a cada set.", en: "Reference from the Korean February 2026 patch. The extract does not say which version belongs to each set.", fr: "Référence du patch coréen de février 2026. L'extrait ne dit pas quelle version va dans chaque set.", de: "Referenz aus dem koreanischen Patch vom Februar 2026. Der Auszug sagt nicht, welche Version zu welchem Set gehört.", pt: "Referência do patch coreano de fevereiro de 2026. O extrato não diz que versão pertence a cada set.", ru: "Справка по корейскому патчу февраля 2026. Выгрузка не пишет, какая версия в каком сете.", ko: "2026년 2월 한국 패치의 참고. 이 추출본은 어느 버전이 어느 세트인지 말하지 않습니다.", ja: "2026年2月の韓国パッチの参考。この抽出はどのバージョンがどのセットか書いていない。" },
      set_jefe: { es: "Daño a jefes", en: "Boss damage", fr: "Dégâts aux boss", de: "Bossschaden", pt: "Dano a chefes", ru: "Урон боссам", ko: "보스 피해", ja: "ボスへのダメージ" },
      set_jefe_txt: { es: "2 piezas: Ataque JcE. 4 piezas: Amplificación de Daño de Jefe y un bonus de supervivencia por debajo del 70% de vida.", en: "2 pieces: PvE Attack. 4 pieces: Boss Damage Boost and a survival bonus below 70% HP.", fr: "2 pièces : ATQ JcE. 4 pièces : Boost de DGT de boss et un bonus de survie sous 70 % de PV.", de: "2 Teile: PvE-Angriff. 4 Teile: Boss-Schadensverstärkung und ein Überlebensbonus unter 70 % LP.", pt: "2 peças: Ataque JvE. 4 peças: Amplificação de Dano de Chefe e um bónus de sobrevivência abaixo de 70% de PV.", ru: "2 карты: АТК в PvE. 4 карты: усиление урона боссам и бонус выживания ниже 70% ОЗ.", ko: "2장: PvE 공격력. 4장: 보스 피해 증폭과 생명력 70% 미만의 생존 보너스.", ja: "2枚: PvE攻撃力。4枚: ボスダメージ増幅とHP70%未満の生存ボーナス。" },
      set_def: { es: "Defensa", en: "Defense", fr: "Défense", de: "Verteidigung", pt: "Defesa", ru: "Защита", ko: "방어", ja: "防御" },
      set_def_txt: { es: "2 piezas: Defensa JcE. 4 piezas: Amplificación de Daño Crítico.", en: "2 pieces: PvE Defense. 4 pieces: Critical Damage Boost.", fr: "2 pièces : DÉF JcE. 4 pièces : Boost de DGT CRIT.", de: "2 Teile: PvE-Verteidigung. 4 Teile: Krit.-Schadensverstärkung.", pt: "2 peças: Defesa JvE. 4 peças: Amplificação de Dano Crítico.", ru: "2 карты: ЗЩТ в PvE. 4 карты: усиление крит. урона.", ko: "2장: PvE 방어력. 4장: 치명타 피해 증폭.", ja: "2枚: PvE防御力。4枚: クリティカルダメージ増幅。" },
      scales: { es: "Scales llegó en Corea el 25 de febrero de 2026, abrió el reparto 4+2 y es Season 2. En este extracto no hay esa carta. Cinco ranuras no son un fallo.", en: "Scales arrived in Korea on 25 February 2026, opened the 4+2 split and is Season 2. This extract has no such card. Five slots are not a bug.", fr: "Scales est arrivé en Corée le 25 février 2026, a ouvert le partage 4+2 et c'est la Season 2. Cet extrait n'a pas cette carte. Cinq emplacements ne sont pas un bug.", de: "Scales kam in Korea am 25. Februar 2026, öffnete die 4+2-Aufteilung und ist Season 2. Dieser Auszug hat die Karte nicht. Fünf Plätze sind kein Fehler.", pt: "Scales chegou na Coreia a 25 de fevereiro de 2026, abriu a divisão 4+2 e é Season 2. Este extrato não tem essa carta. Cinco encaixes não são um erro.", ru: "Scales вышли в Корее 25 февраля 2026, открыли схему 4+2 и это Season 2. В этой выгрузке такой карты нет. Пять слотов — не ошибка.", ko: "Scales는 2026년 2월 25일 한국에 나왔고 4+2를 열었으며 Season 2입니다. 이 추출본에는 그 카드가 없습니다. 칸이 다섯인 것은 버그가 아닙니다.", ja: "Scalesは2026年2月25日に韓国へ来て、4+2を開き、Season 2だ。この抽出にそのカードはない。枠が5なのは不具合ではない。" },
      sintesis: { es: "Fijar habilidades, en la guía de Corea: 5 cristales misteriosos y 2 millones de kinah la primera, 15 y 5 millones la segunda. Esos precios son de esa economía y pueden no valer en el global. En Scales siguen siendo aleatorias.", en: "Locking skills, in the Korean guide: 5 mysterious crystals and 2 million Kinah for the first, 15 and 5 million for the second. Those prices belong to that economy and may not hold on global. On Scales they stay random.", fr: "Fixer des compétences, dans le guide coréen : 5 cristaux mystérieux et 2 millions de kinah pour la première, 15 et 5 millions pour la seconde. Ces prix sont de cette économie et peuvent ne pas valoir en global. Sur Scales elles restent aléatoires.", de: "Fähigkeiten festlegen, in der koreanischen Anleitung: 5 mysteriöse Kristalle und 2 Millionen Kinah für die erste, 15 und 5 Millionen für die zweite. Diese Preise gehören zu jener Wirtschaft und gelten vielleicht nicht global. Bei Scales bleiben sie zufällig.", pt: "Fixar habilidades, no guia da Coreia: 5 cristais misteriosos e 2 milhões de kinah na primeira, 15 e 5 milhões na segunda. Esses preços são dessa economia e podem não valer no global. Em Scales continuam aleatórias.", ru: "Закрепить умения, в корейском гиде: 5 таинственных кристаллов и 2 миллиона кина за первое, 15 и 5 миллионов за второе. Эти цены той экономики и могут не подойти глобалу. На Scales они остаются случайными.", ko: "기술 고정은 한국 가이드 기준입니다. 첫 번째는 신비한 수정 5개와 키나 200만, 두 번째는 15개와 500만. 그 가격은 그 경제의 값이라 글로벌에서 다를 수 있습니다. Scales에서는 그대로 무작위입니다.", ja: "スキル固定は韓国のガイドの値。1つ目は神秘の結晶5とキナ200万、2つ目は15と500万。その経済の値段なのでグローバルでは違うかもしれない。Scalesではランダムのまま。" }
    };
    function tx(k) {
      var f = ARC[k];
      return (f && (f[IDIOMA] || f.es || f.en)) || k;
    }
    function langDe(obj) { return (obj && (obj[IDIOMA] || obj.es || obj.en)) || ""; }
    function nombreGrado(id) { return langDe(GRADO[id]); }
    function versionMostrada(id) {
      var v = slots[id].version;
      if (v) return v;
      if (ejemplo && id === "compass") return "vigor";
      return "";
    }
    function nombreCarta(id) {
      var v = versionMostrada(id);
      if (v) return langDe(CARTA[id][v]);
      return langDe(CARTA[id].tipo);
    }
    function textoDun(id) {
      var cual = CARTA[id].dun;
      if (cual === "ambas") return langDe(DUN.deus) + " · " + langDe(DUN.arkanis);
      return langDe(DUN[cual]);
    }
    function vacioSlot() { return { version: "", grade: "" }; }
    function sanear(raw) {
      if (!raw || !raw.slots) return null;
      var out = {};
      for (var i = 0; i < PIEZAS.length; i++) {
        var id = PIEZAS[i];
        var s = raw.slots[id] || {};
        var version = s.version === "vigor" || s.version === "magic" ? s.version : "";
        var grade = GRADO[s.grade] ? s.grade : "";
        out[id] = { version: version, grade: grade };
      }
      var activo = PIEZAS.indexOf(raw.activo) >= 0 ? raw.activo : "compass";
      return { activo: activo, slots: out };
    }

    var slots = {};
    PIEZAS.forEach(function (id) { slots[id] = vacioSlot(); });
    var activo = "compass";
    var ejemplo = true;
    var guardado = null;
    try { guardado = JSON.parse(localStorage.getItem("forge-ultimo-arcana") || "null"); } catch (e) { guardado = null; }
    var limpio = sanear(guardado);
    if (limpio && guardado && guardado.slots) {
      slots = limpio.slots;
      activo = limpio.activo;
      ejemplo = false;
    }

    var body =
      '<div class="forja arcana">' +
      '<div class="forja-banco">' +
      '<div id="ar-sala" class="piedra-sockets"></div>' +
      '<div id="ar-picker"></div>' +
      "</div>" +
      '<aside id="ar-lado" class="forja-lado"></aside></div>';
    $("#main").innerHTML = shell("ht.arcana.titulo", "ht.arcana.sub", body, "progression__daevanion-y-arcana-mas-alla-del-techo-de-habilidad");
    var subs = document.querySelectorAll("#main .cabeza-seccion > p.suave");
    if (subs.length > 1) subs[1].textContent = tx("sub");

    function guardar() {
      if (ejemplo) return;
      try {
        localStorage.setItem("forge-ultimo-arcana", JSON.stringify({ activo: activo, slots: slots }));
      } catch (e2) {}
    }
    function adoptar() {
      ejemplo = false;
      guardar();
      pintar();
    }
    function pintarSala() {
      $("#ar-sala").innerHTML = PIEZAS.map(function (id) {
        var g = GRADO[slots[id].grade];
        var cls = "piedra-socket" + (id === activo ? " on" : "") + (g ? " " + g.g : "");
        var sub = g ? (nombreGrado(slots[id].grade) + " · " + g.n) : textoDun(id);
        return '<div class="piedra-cap"><div class="' + cls + '" role="button" tabindex="0" data-carta="' + id + '">' +
          '<img alt="" src="' + CARTA[id].icono + '">' +
          "</div><small>" + esc(nombreCarta(id)) + "<br>" + esc(sub) + "</small>" +
          (ejemplo && id === "compass" ? lineaEjemplo(true) : "") + "</div>";
      }).join("");
    }
    function pintarPicker() {
      var carta = CARTA[activo];
      var s = slots[activo];
      var vers = ["vigor", "magic"].map(function (v) {
        var on = s.version === v ? " on" : "";
        return '<button type="button" class="piedra-grupo' + on + '" data-version="' + v + '">' +
          esc(langDe(carta[v])) + "</button>";
      }).join("");
      var grados = ORDEN_GRADO.map(function (id) {
        var g = GRADO[id];
        return '<button type="button" class="piedra-par ' + g.g + (s.grade === id ? " on" : "") +
          '" data-grado="' + id + '">' + esc(nombreGrado(id)) + " · " + g.n + "</button>";
      }).join("");
      $("#ar-picker").innerHTML =
        '<p class="piedra-nota">' + esc(textoDun(activo)) + "</p>" +
        '<h3 class="oficio-titulo">' + esc(tx("version")) + '</h3><div class="piedra-grupos">' + vers + "</div>" +
        '<h3 class="oficio-titulo">' + esc(tx("grado")) + '</h3><div class="piedra-pares">' + grados + "</div>";
    }
    function pintarLado() {
      var filas = PIEZAS.filter(function (id) { return slots[id].grade; }).map(function (id) {
        return "<li><span>" + esc(nombreCarta(id)) + "</span><b>" + GRADO[slots[id].grade].n + "</b></li>";
      }).join("");
      var html = '<h3 class="oficio-titulo">' + esc(tx("habilidades")) + "</h3>";
      html += filas ? '<ul class="forja-stats">' + filas + "</ul>" : '<p class="forja-vacio">' + esc(tx("vacio")) + "</p>";
      html += '<h3 class="oficio-titulo">' + esc(tx("sets")) + "</h3>";
      html += '<p class="piedra-nota">' + esc(tx("set_nota")) + "</p>";
      html += '<p class="piedra-nota"><b>' + esc(tx("set_jefe")) + "</b> " + esc(tx("set_jefe_txt")) + "</p>";
      html += '<p class="piedra-nota"><b>' + esc(tx("set_def")) + "</b> " + esc(tx("set_def_txt")) + "</p>";
      html += '<p class="piedra-nota">' + esc(tx("scales")) + "</p>";
      html += '<p class="piedra-nota">' + esc(tx("sintesis")) + "</p>";
      $("#ar-lado").innerHTML = html;
    }
    function pintar() {
      pintarSala();
      pintarPicker();
      pintarLado();
    }
    $("#main").addEventListener("click", function (ev) {
      var carta = ev.target.closest("#ar-sala [data-carta]");
      if (carta) {
        activo = carta.getAttribute("data-carta");
        if (!ejemplo) guardar();
        pintar();
        return;
      }
      var ver = ev.target.closest("#ar-picker [data-version]");
      if (ver) {
        var v = ver.getAttribute("data-version");
        slots[activo].version = slots[activo].version === v ? "" : v;
        adoptar();
        return;
      }
      var grado = ev.target.closest("#ar-picker [data-grado]");
      if (grado) {
        var g = grado.getAttribute("data-grado");
        if (!slots[activo].version) {
          var mostrada = versionMostrada(activo);
          if (mostrada) slots[activo].version = mostrada;
        }
        slots[activo].grade = slots[activo].grade === g ? "" : g;
        adoptar();
      }
    });
    pintar();
  }

  /* ---------- Boot ---------- */
  function metaTool(id) {
    document.title = t("ht." + id + ".titulo") + " · Aion 2 Forge AION 2";
    var meta = document.querySelector('meta[name="description"]');
    if (meta) meta.setAttribute("content", t("ht." + id + ".desc"));
    var kw = document.querySelector('meta[name="keywords"]');
    if (kw) kw.setAttribute("content", t("ht." + id + ".kw"));
  }

  function renderTool(id) {
    cabecera("herramientas");
    metaTool(id);
    var map = {
      mejora: renderMejora,
      craft: renderCraft,
      odds: renderOdds,
      drops: renderDrops,
      potential: renderPotential,
      stats: renderStats,
      pantheon: renderPantheon,
      arcana: renderArcana
    };
    if (!map[id]) {
      $("#main").innerHTML = '<p class="suave">' + esc(t("ht.no_existe")) +
        ' <a href="herramientas.html">' + esc(t("ht.volver")) + "</a></p>";
      return;
    }
    map[id]();
  }

  window.OC_HERRAMIENTAS = { renderHub: renderHub, renderTool: renderTool, TOOLS: TOOLS };
})();
