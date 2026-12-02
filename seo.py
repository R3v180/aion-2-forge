"""SEO: metas SSR, JSON-LD y entradas dinámicas del sitemap (tops, builds, noticias, foro)."""
import html as html_lib
import json
import re
from datetime import timezone
from urllib.parse import quote, urlencode

BASE = "https://aion-2-forge.onrender.com"
OG_IMAGE = f"{BASE}/img/og-aion-2-forge-es.jpg"
OG_IMAGE_W, OG_IMAGE_H = "1200", "630"


LANGS_UI = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")


# Solo estos idiomas tienen banner OG / iconos PWA propios.
ASSET_LANGS = frozenset({"es", "en"})


def asset_suf(lang="es"):
    """Sufijo de arte social/PWA. Sin imagen del idioma → inglés (lo más internacional)."""
    return "es" if lang == "es" else "en"


def og_image(lang="es"):
    return f"{BASE}/img/og-aion-2-forge-{asset_suf(lang)}.jpg"


def localizar_assets_html(html, lang="es"):
    """Cambia og/twitter/PWA al banner del idioma (para bots que no ejecutan JS)."""
    if not html:
        return html
    html = re.sub(r'(js/i18n-boot\.min\.js\?v=)\d+', r'\g<1>96', html)
    lang = lang if lang in LANGS_UI else "es"
    suf = asset_suf(lang)
    img = og_image(lang)
    html = re.sub(
        r'(property="og:image"\s+content=")[^"]*(")',
        rf"\1{_esc(img)}\2",
        html,
        flags=re.I,
    )
    html = re.sub(
        r'(name="twitter:image"\s+content=")[^"]*(")',
        rf"\1{_esc(img)}\2",
        html,
        flags=re.I,
    )
    html = re.sub(
        r'(rel="apple-touch-icon"\s+href=")[^"]*(")',
        rf'\1img/pwa-icon-{suf}-192.png\2',
        html,
        flags=re.I,
    )
    html = re.sub(
        r'(rel="manifest"\s+href=")[^"]*(")',
        rf'\1site-{suf}.webmanifest\2',
        html,
        flags=re.I,
    )
    if lang in LANGS_UI:
        html = re.sub(r'(<html[^>]*\slang=")[^"]*(")', rf"\1{lang}\2", html, count=1, flags=re.I)
    return html

CLASE_ES = {
    "gladiator": "Gladiador", "templar": "Templario", "assassin": "Asesino",
    "ranger": "Arquero", "sorcerer": "Hechicero", "spiritmaster": "Espiritualista",
    "cleric": "Clérigo", "chanter": "Cantor",
}
CLASE_EN = {
    "gladiator": "Gladiator", "templar": "Templar", "assassin": "Assassin",
    "ranger": "Ranger", "sorcerer": "Sorcerer", "spiritmaster": "Spiritmaster",
    "cleric": "Cleric", "chanter": "Chanter",
}
CLASE_FR = {
    "gladiator": "Gladiateur", "templar": "Templier", "assassin": "Assassin",
    "ranger": "Ranger", "sorcerer": "Sorcier", "spiritmaster": "Spiritualiste",
    "cleric": "Clerc", "chanter": "Chanter",
}
CLASE_DE = {
    "gladiator": "Gladiator", "templar": "Templer", "assassin": "Assassine",
    "ranger": "Jäger", "sorcerer": "Zauberer", "spiritmaster": "Beschwörer",
    "cleric": "Kleriker", "chanter": "Kantor",
}
CLASE_PT = {
    "gladiator": "Gladiador", "templar": "Templário", "assassin": "Assassino",
    "ranger": "Arqueiro", "sorcerer": "Feiticeiro", "spiritmaster": "Invocador",
    "cleric": "Clérigo", "chanter": "Cantor",
}
CLASE_RU = {
    "gladiator": "Гладиатор", "templar": "Страж", "assassin": "Убийца",
    "ranger": "Стрелок", "sorcerer": "Волшебник", "spiritmaster": "Заклинатель",
    "cleric": "Целитель", "chanter": "Чародей",
}
CLASE_KO = {
    "gladiator": "검성", "templar": "수호성", "assassin": "살성",
    "ranger": "궁성", "sorcerer": "마도성", "spiritmaster": "정령성",
    "cleric": "치유성", "chanter": "호법성",
}
CLASE_JA = {
    "gladiator": "ソードウイング", "templar": "シールドウイング", "assassin": "シャドウウイング",
    "ranger": "ボウウイング", "sorcerer": "スペルウイング", "spiritmaster": "スピリットウイング",
    "cleric": "キュアウイング", "chanter": "チャントウイング",
}

CLASES_MAP = {
    "es": CLASE_ES,
    "en": CLASE_EN,
    "fr": CLASE_FR,
    "de": CLASE_DE,
    "pt": CLASE_PT,
    "ru": CLASE_RU,
    "ko": CLASE_KO,
    "ja": CLASE_JA,
}


def _esc(s):
    return html_lib.escape(str(s or ""), quote=True)


def _xml(u):
    return str(u).replace("&", "&amp;")


def url_pagina(path, lang=None, **params):
    q = dict(params)
    if lang:
        q["lang"] = lang
    qs = urlencode(q, doseq=True, quote_via=quote)
    return f"{BASE}/{path}" + (f"?{qs}" if qs else "")


def poder_txt(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return None
    if n >= 1000:
        return f"{round(n / 100) / 10:.1f}".rstrip("0").rstrip(".") + "K"
    return str(int(n)) if n == int(n) else str(n)


def clase_nom(clase, lang="es"):
    tab = CLASES_MAP.get(lang, CLASE_ES)
    return tab.get(clase, clase or "")


MASCOTA_TEXTOS = {
    # Tipo, familia, familia especial, zonas de obtención, ausencia de puntos en el mapa.
    "es": ("Mascota", "Familia", "Especial", "Zonas", "Sin puntos registrados en el mapa"),
    "en": ("Pet", "Family", "Special", "Zones", "No recorded map locations"),
    "fr": ("Familier", "Famille", "Spéciale", "Zones", "Aucun emplacement répertorié sur la carte"),
    "de": ("Begleiter", "Familie", "Spezial", "Gebiete", "Keine Fundorte auf der Karte verzeichnet"),
    "pt": ("Mascote", "Família", "Especial", "Zonas", "Sem locais registados no mapa"),
    "ru": ("Питомец", "Семейство", "Особое", "Зоны", "На карте нет отмеченных мест"),
    "ko": ("펫", "계열", "특수", "지역", "지도에 등록된 위치 없음"),
    "ja": ("ペット", "系統", "特殊", "地域", "マップに登録された場所なし"),
}
MASCOTA_ZONAS_LOCALIZADAS = {
    "chaotic-lower-reshanta": {
        "en": "Lower Abyss", "fr": "Abysse inférieur", "de": "Unterer Abyss",
        "pt": "Abismo Inferior", "ru": "Нижний Абисс", "ko": "어비스 하층", "ja": "アビス下層",
    },
    "chaotic-middle-reshanta": {
        "en": "Middle Abyss", "fr": "Abysse intermédiaire", "de": "Mittlerer Abyss",
        "pt": "Abismo Médio", "ru": "Средний Абисс", "ko": "어비스 중층", "ja": "アビス中層",
    },
}


def nombre_mascota(ficha, lang):
    nombres = ficha["n"]
    return nombres.get(lang) or nombres.get("es") or nombres.get("en") or ficha["id"]


def familia_mascota(familia, lang):
    return MASCOTA_TEXTOS[lang][2] if familia == "Special" else familia


def zona_mascota(zona, lang):
    return MASCOTA_ZONAS_LOCALIZADAS.get(zona["z"], {}).get(lang, zona["zona"])


def meta_mascota(ficha, lang="es"):
    tipo, etiqueta_familia, _, etiqueta_zonas, sin_zona = MASCOTA_TEXTOS[lang]
    nombre = nombre_mascota(ficha, lang)
    familia = familia_mascota(ficha["familia"], lang)
    zonas = [zona_mascota(z, lang) for z in ficha["zonas"]]
    ubicacion = f"{etiqueta_zonas}: {', '.join(zonas)}" if zonas else sin_zona
    titulo = f"{nombre} · {tipo} · Aion 2 Forge"
    descripcion = f"{nombre} ({tipo} · AION 2). {etiqueta_familia}: {familia}. {ubicacion}."
    return titulo, descripcion


def inyectar_head(html, *, titulo, descripcion, keywords=None, canonical=None, json_ld=None, lang=None, langs=LANGS_UI):
    """Sustituye title/description/keywords y añade canonical + JSON-LD para bots."""
    if not html:
        return html
    if lang in LANGS_UI:
        html = re.sub(r'(<html[^>]*\slang=")[^"]*(")', rf"\1{lang}\2", html, count=1, flags=re.I)
    if titulo:
        html = re.sub(r"<title>[^<]*</title>", lambda _: f"<title>{_esc(titulo)}</title>", html, count=1, flags=re.I)
        if re.search(r'property="og:title"', html, re.I):
            html = re.sub(
                r'(property="og:title"\s+content=")[^"]*(")',
                lambda m: m[1] + _esc(titulo) + m[2], html, count=1, flags=re.I,
            )
        else:
            html = html.replace("</head>", f'<meta property="og:title" content="{_esc(titulo)}">\n</head>', 1)
    if descripcion:
        if re.search(r'name="description"', html, re.I):
            html = re.sub(
                r'(name="description"\s+content=")[^"]*(")',
                lambda m: m[1] + _esc(descripcion) + m[2], html, count=1, flags=re.I,
            )
        else:
            html = html.replace("</head>", f'<meta name="description" content="{_esc(descripcion)}">\n</head>', 1)
        if re.search(r'property="og:description"', html, re.I):
            html = re.sub(
                r'(property="og:description"\s+content=")[^"]*(")',
                lambda m: m[1] + _esc(descripcion) + m[2], html, count=1, flags=re.I,
            )
        else:
            html = html.replace("</head>", f'<meta property="og:description" content="{_esc(descripcion)}">\n</head>', 1)
    if keywords:
        if re.search(r'name="keywords"', html, re.I):
            html = re.sub(
                r'(name="keywords"\s+content=")[^"]*(")',
                lambda m: m[1] + _esc(keywords) + m[2], html, count=1, flags=re.I,
            )
        else:
            html = html.replace("</head>", f'<meta name="keywords" content="{_esc(keywords)}">\n</head>', 1)
    if canonical:
        can = _esc(canonical)
        if re.search(r'rel="canonical"', html, re.I):
            html = re.sub(
                r'(rel="canonical"\s+href=")[^"]*(")',
                rf"\1{can}\2", html, count=1, flags=re.I,
            )
        else:
            html = html.replace("</head>", f'<link rel="canonical" href="{can}">\n</head>', 1)
        # hreflang dinámico según parámetros reales de canonical y langs disponibles
        if langs:
            try:
                from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
                html = re.sub(r'[ \t]*<link\s+rel="alternate"\s+hreflang="[^"]+"\s+href="[^"]*"\s*/?>\r?\n?', "", html, flags=re.I)
                parts = urlsplit(canonical)
                q = dict(parse_qsl(parts.query, keep_blank_values=True))
                es_raiz = parts.path in ("", "/") and not any(k != "lang" for k in q)
                alts = []
                for l in langs:
                    if es_raiz and l == "es":
                        href = urlunsplit((parts.scheme, parts.netloc, "/", "", ""))
                    else:
                        q2 = dict(q)
                        q2["lang"] = l
                        href = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(q2), ""))
                    alts.append(f'<link rel="alternate" hreflang="{l}" href="{_esc(href)}">')
                def_lang = "es" if "es" in langs else langs[0]
                if es_raiz and def_lang == "es":
                    href_def = urlunsplit((parts.scheme, parts.netloc, "/", "", ""))
                else:
                    q3 = dict(q)
                    q3["lang"] = def_lang
                    href_def = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(q3), ""))
                alts.append(f'<link rel="alternate" hreflang="x-default" href="{_esc(href_def)}">')
                html = html.replace("</head>", "\n".join(alts) + "\n</head>", 1)
            except Exception:  # noqa: BLE001
                pass
    if json_ld:
        blob = json.dumps(json_ld, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        html = html.replace(
            "</head>",
            f'<script type="application/ld+json">{blob}</script>\n</head>',
            1,
        )
    # Imagen social según idioma (Facebook/WhatsApp leen el HTML del servidor)
    img = og_image(lang if lang in LANGS_UI else "es")
    if re.search(r'property="og:image"', html, re.I):
        html = re.sub(
            r'(property="og:image"\s+content=")[^"]*(")',
            rf"\1{_esc(img)}\2", html, count=1, flags=re.I,
        )
        html = re.sub(
            r'(name="twitter:image"\s+content=")[^"]*(")',
            rf"\1{_esc(img)}\2", html, count=1, flags=re.I,
        )
    else:
        html = html.replace(
            "</head>",
            (
                f'<meta property="og:image" content="{_esc(img)}">\n'
                f'<meta property="og:image:width" content="{OG_IMAGE_W}">\n'
                f'<meta property="og:image:height" content="{OG_IMAGE_H}">\n'
                f'<meta name="twitter:card" content="summary_large_image">\n'
                f'<meta name="twitter:image" content="{_esc(img)}">\n'
                "</head>"
            ),
            1,
        )
    if not re.search(r'property="og:site_name"', html or "", re.I):
        html = html.replace(
            "</head>",
            '<meta property="og:site_name" content="Aion 2 Forge">\n</head>',
            1,
        )
    html = localizar_assets_html(html, lang if lang in LANGS_UI else "es")
    return html


def meta_jugador(fila, lang="es", puestos=None):
    """Título/desc SEO para ficha Espía (cid+server)."""
    nombre = (fila.get("nombre") or "Jugador").strip()
    servidor = (fila.get("servidor") or "").strip()
    clase = fila.get("clase") or ""
    cn = clase_nom(clase, lang)
    poder = poder_txt(fila.get("poder"))
    ilvl = fila.get("nivel_objeto")
    puestos = puestos or []
    if lang == "en":
        bits = [f"AION 2 spy profile of {nombre}"]
        if servidor:
            bits.append(f"on {servidor}")
        if cn:
            bits.append(cn)
        if poder:
            bits.append(f"power {poder}")
        if ilvl:
            bits.append(f"iLvl {ilvl}")
        if puestos:
            bits.append("community top: " + ", ".join(puestos[:4]))
        desc = ". ".join(bits) + ". Aion 2 Forge community fan site."
        titulo = f"{nombre} · AION 2 Spy / Top · Aion 2 Forge"
        keys = ", ".join(x for x in [nombre, "AION 2", servidor, cn, "top", "spy build", "Aion 2 Forge"] if x)
    else:
        bits = [f"Ficha Espía de {nombre} en AION 2"]
        if servidor:
            bits.append(f"servidor {servidor}")
        if cn:
            bits.append(cn)
        if poder:
            bits.append(f"poder {poder}")
        if ilvl:
            bits.append(f"iLvl {ilvl}")
        if puestos:
            bits.append("top comunidad: " + ", ".join(puestos[:4]))
        desc = ". ".join(bits) + ". Web de la comunidad Aion 2 Forge."
        titulo = f"{nombre} · Espía / Top AION 2 · Aion 2 Forge"
        keys = ", ".join(x for x in [nombre, "AION 2", servidor, cn, "top", "espía builds", "Aion 2 Forge"] if x)
    return titulo, desc[:320], keys


def meta_build(fila, lang="es"):
    nombre = (fila.get("nombre") or "Build").strip()
    autor = (fila.get("autor") or "").strip()
    clase = fila.get("clase") or ""
    cn = clase_nom(clase, lang)
    fuente = fila.get("fuente") or ""
    top = isinstance(fuente, str) and fuente.startswith("top:")
    if lang == "en":
        if top:
            titulo = f"{nombre} · Weekly AION 2 top build · Aion 2 Forge"
            desc = f"Community top snapshot for {nombre} ({cn}). Skills, stigmas and Daevanion from the Spy ranking."
        else:
            titulo = f"{nombre} · AION 2 build · Aion 2 Forge"
            desc = f"AION 2 {cn} build «{nombre}»" + (f" by {autor}" if autor else "") + ". Skills, stigmas and Daevanion."
        keys = f"{nombre}, AION 2 build, {cn}, {autor}, Aion 2 Forge".strip(", ")
    else:
        if top:
            titulo = f"{nombre} · Top semanal AION 2 · Aion 2 Forge"
            desc = f"Instantánea del top comunitario de {nombre} ({cn}). Habilidades, estigmas y Daevanion vía Espía."
        else:
            titulo = f"{nombre} · Build AION 2 · Aion 2 Forge"
            desc = f"Build de {cn} «{nombre}»" + (f" por {autor}" if autor else "") + ". Habilidades, estigmas y Daevanion."
        keys = f"{nombre}, AION 2 build, {cn}, {autor}, Aion 2 Forge".strip(", ")
    return titulo, desc[:320], keys


def meta_noticia(fila, lang="es"):
    titulo_n = (fila.get("titulo") or "Noticia AION 2").strip()
    if lang == "en":
        titulo = f"{titulo_n} · AION 2 news · Aion 2 Forge"
        desc = (fila.get("resumen") or fila.get("contenido") or "Official AION 2 news on Aion 2 Forge.")[:280]
        keys = f"{titulo_n}, AION 2 news, NCSOFT, Aion 2 Forge"
    else:
        titulo = f"{titulo_n} · Noticias AION 2 · Aion 2 Forge"
        desc = (fila.get("resumen") or fila.get("contenido") or "Noticia oficial de AION 2 en Aion 2 Forge.")[:280]
        # strip crude html
        desc = re.sub(r"<[^>]+>", " ", desc)
        desc = re.sub(r"\s+", " ", desc).strip()
        keys = f"{titulo_n}, AION 2 noticia, NCSOFT, Aion 2 Forge"
    return titulo, desc[:320], keys


def json_ld_jugador(fila, canonical, lang="es"):
    nombre = fila.get("nombre") or ""
    return {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "name": nombre,
        "url": canonical,
        "inLanguage": "en" if lang == "en" else "es",
        "mainEntity": {
            "@type": "Person",
            "name": nombre,
            "identifier": f"{fila.get('character_id')}:{fila.get('server_id')}",
            "description": meta_jugador(fila, lang)[1],
        },
        "isPartOf": {"@type": "WebSite", "name": "Aion 2 Forge", "url": BASE + "/"},
    }


def faq_items():
    """Carga data/faq.json (preguntas bilingües para página + FAQPage)."""
    from pathlib import Path
    ruta = Path(__file__).resolve().parent / "data" / "faq.json"
    try:
        data = json.loads(ruta.read_text(encoding="utf-8"))
        return data.get("items") or []
    except Exception:  # noqa: BLE001
        return []


def json_ld_faq(lang="es"):
    lang = lang if lang in LANGS_UI else "es"
    entities = []
    for it in faq_items():
        q = (it.get("q") or {}).get(lang) or (it.get("q") or {}).get("en") or (it.get("q") or {}).get("es") or ""
        a = (it.get("a") or {}).get(lang) or (it.get("a") or {}).get("en") or (it.get("a") or {}).get("es") or ""
        if not q or not a:
            continue
        entities.append({
            "@type": "Question",
            "name": q,
            "acceptedAnswer": {"@type": "Answer", "text": a},
        })
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "inLanguage": "en" if lang == "en" else "es",
        "url": url_pagina("faq.html", lang),
        "isPartOf": {"@type": "WebSite", "name": "Aion 2 Forge", "url": BASE + "/"},
        "mainEntity": entities,
    }


def meta_faq(lang="es"):
    if lang == "en":
        return (
            "AION 2 FAQ · Frequently asked questions · Aion 2 Forge",
            "FAQ about Aion 2 Forge: Spy Builds, tops, account, ES/EN language, NC data and the EU community.",
            "AION 2 FAQ, Spy Builds, Aion 2 Forge, frequently asked questions, EU",
        )
    return (
        "FAQ AION 2 · Preguntas frecuentes · Aion 2 Forge",
        "Preguntas frecuentes sobre Aion 2 Forge: Espía Builds, tops, cuenta, idioma ES/EN, datos de NC y comunidad AION 2 Europa.",
        "AION 2 FAQ, preguntas frecuentes, Espía Builds, Aion 2 Forge, EU",
    )


def json_ld_noticia(fila, canonical, lang="es"):
    return {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": fila.get("titulo") or "",
        "datePublished": (fila.get("publicado").isoformat() if hasattr(fila.get("publicado"), "isoformat") else fila.get("publicado")),
        "url": canonical,
        "inLanguage": "en" if lang == "en" else "es",
        "publisher": {"@type": "Organization", "name": "Aion 2 Forge"},
        "isPartOf": {"@type": "WebSite", "name": "Aion 2 Forge", "url": BASE + "/"},
    }


def _url_entry(loc, freq="weekly", pri="0.6", alternates=None, *, lastmod=None):
    lines = [
        "  <url>",
        f"    <loc>{_xml(loc)}</loc>",
    ]
    if lastmod:
        fecha = lastmod.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        lines.append(f"    <lastmod>{fecha}</lastmod>")
    lines.append(f"    <changefreq>{freq}</changefreq><priority>{pri}</priority>")
    for lang, href in (alternates or []):
        lines.append(f'    <xhtml:link rel="alternate" hreflang="{lang}" href="{_xml(href)}"/>')
    if alternates:
        # x-default = es
        es = next((h for l, h in alternates if l == "es"), alternates[0][1])
        lines.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{_xml(es)}"/>')
    lines.append("  </url>")
    return "\n".join(lines)


def _pair_entries(path_params, freq, pri, *, lastmod=None):
    """path_params: dict without lang, path is first key '_path'."""
    path = path_params.pop("_path")
    es = url_pagina(path, "es", **path_params)
    en = url_pagina(path, "en", **path_params)
    alts = [("es", es), ("en", en)]
    return "\n".join(_url_entry(href, freq, pri, alts, lastmod=lastmod) for _, href in alts)


def _lang_entries(path_params, freq, pri, *, lastmod=None):
    """Una URL por idioma de la interfaz, con hreflang cruzado."""
    params = dict(path_params)
    path = params.pop("_path")
    alts = [(lang, url_pagina(path, lang, **params)) for lang in LANGS_UI]
    return "\n".join(_url_entry(href, freq, pri, alts, lastmod=lastmod) for _, href in alts)


def entradas_ranking_regional(ruta, **params):
    return _pair_entries({"_path": ruta, **params}, "weekly", "0.8")


def entradas_dinamicas(db):
    """Tops, builds, noticias y temas públicos del foro → URLs indexables."""
    bloques = ["  <!-- Dinámico: tops / builds / noticias / foro -->"]
    vistos = set()

    def _seguro(nombre, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            bloques.append(f"  <!-- {nombre}: {type(e).__name__} -->")

    def _tops():
        tops = db.todos(
            """SELECT DISTINCT ON (character_id, server_id)
                  character_id, server_id, nombre, clase, poder
               FROM top_log
               WHERE character_id IS NOT NULL AND character_id <> ''
                 AND btrim(nombre) <> ''
               ORDER BY character_id, server_id, semana DESC
               LIMIT 400"""
        ) or []
        for f in tops:
            clave = (str(f["character_id"]), int(f["server_id"]))
            vistos.add(clave)
            bloques.append(_pair_entries({
                "_path": "build.html",
                "cid": f["character_id"],
                "server": int(f["server_id"]),
            }, "weekly", "0.85"))

    def _ranking():
        ranking = db.todos(
            """SELECT character_id, server_id, nombre FROM ranking_pj
               WHERE COALESCE(poder, 0) > 0
                 AND character_id IS NOT NULL AND character_id <> ''
                 AND btrim(nombre) <> ''
               ORDER BY poder DESC NULLS LAST
               LIMIT 120"""
        ) or []
        for f in ranking:
            clave = (str(f["character_id"]), int(f["server_id"]))
            if clave in vistos:
                continue
            vistos.add(clave)
            bloques.append(_pair_entries({
                "_path": "build.html",
                "cid": f["character_id"],
                "server": int(f["server_id"]),
            }, "weekly", "0.7"))

    def _builds():
        builds = db.todos(
            """SELECT id, fuente, actualizado FROM builds WHERE publica
               ORDER BY CASE WHEN fuente LIKE %s THEN 0 ELSE 1 END, actualizado DESC
               LIMIT 400""",
            ("top:%",),
        ) or []
        for b in builds:
            fecha = None if (b["fuente"] or "").startswith("top:") else b["actualizado"]
            bloques.append(_pair_entries(
                {"_path": "build.html", "id": int(b["id"])}, "weekly", "0.65", lastmod=fecha,
            ))

    def _noticias():
        noticias = db.todos(
            """SELECT id, idioma, actualizado FROM noticias
               ORDER BY publicado DESC NULLS LAST LIMIT 120"""
        ) or []
        for n in noticias:
            lang = n["idioma"] if n["idioma"] in ("es", "en") else "es"
            nid = str(n["id"])
            loc = url_pagina("noticia.html", lang, id=nid)
            bloques.append(_url_entry(loc, "weekly", "0.7", [(lang, loc)], lastmod=n["actualizado"]))

    def _foro():
        temas = db.todos(
            """SELECT id, actualizado FROM temas
               WHERE NOT oculto
               ORDER BY actualizado DESC
               LIMIT 500"""
        ) or []
        for t in temas:
            loc = url_pagina("tema.html", "es", id=int(t["id"]))
            bloques.append(_url_entry(
                loc,
                "weekly",
                "0.5",
                [("es", loc)],
                lastmod=t["actualizado"],
            ))

    _seguro("tops", _tops)
    _seguro("ranking", _ranking)
    _seguro("builds", _builds)
    _seguro("noticias", _noticias)
    _seguro("foro", _foro)
    return "\n".join(bloques)
