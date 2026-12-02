"""Muestra de los rankings públicos de poder de Corea y Taiwán."""
import json
import logging
import re
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

import seo

RAIZ = Path(__file__).resolve().parent
RUTAS = {"kr": "tops-corea.html", "tw": "tops-taiwan.html"}
FUENTE = "https://shugo.gg"
SEMANA = 7 * 86400
CLASES = {
    "gladiator": ("Gladiador", "Gladiator"), "templar": ("Templario", "Templar"),
    "assassin": ("Asesino", "Assassin"), "ranger": ("Arquero", "Ranger"),
    "sorcerer": ("Hechicero", "Sorcerer"), "spiritmaster": ("Espiritualista", "Spiritmaster"),
    "cleric": ("Clérigo", "Cleric"), "chanter": ("Cantor", "Chanter"), "brawler": ("Luchador", "Brawler"),
}
_log = logging.getLogger(__name__)
_lock = threading.Lock()
_ultimo_intento = None


@lru_cache(maxsize=1)
def semilla():
    return json.loads((RAIZ / "data" / "tops-regionales.json").read_text(encoding="utf-8"))


class _FilasRanking(HTMLParser):
    def __init__(self):
        super().__init__()
        self.filas = []
        self.fila = None
        self.celda = None
        self.perfil = ""

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.fila = []
        elif tag == "td" and self.fila is not None:
            self.celda = []
        elif tag == "a" and self.celda is not None:
            href = urlsplit(dict(attrs).get("href") or "")
            if not href.netloc or href.netloc == "shugo.gg":
                if re.fullmatch(r"/character/(kr|tw)/[a-z0-9-]+/[^/?#]+", href.path):
                    self.perfil = href.path

    def handle_endtag(self, tag):
        if tag == "td" and self.celda is not None:
            self.fila.append(" ".join("".join(self.celda).split()))
            self.celda = None
        elif tag == "tr" and self.fila is not None:
            if len(self.fila) == 6 and self.perfil:
                self.filas.append((self.fila, self.perfil))
            self.fila = self.celda = None
            self.perfil = ""

    def handle_data(self, data):
        if self.celda is not None:
            self.celda.append(data)


def extraer_muestra(html, region):
    parser = _FilasRanking()
    parser.feed(html)
    ranking = {}
    vistos = set()
    for (puesto, nombre, clase, nivel, servidor, poder), perfil in parser.filas:
        clase = clase.casefold().replace(" ", "")
        poder = poder.replace(",", "").replace(" ", "")
        if not (perfil.startswith(f"/character/{region}/") and clase in CLASES and nombre and servidor
                and puesto.isascii() and puesto.isdecimal() and nivel.isascii() and nivel.isdecimal()
                and poder.isascii() and poder.isdecimal()):
            continue
        posicion = int(puesto)
        if 1 <= posicion <= 100 and int(poder) > 0 and perfil not in vistos and posicion not in ranking:
            ranking[posicion] = [posicion, nombre, clase, int(nivel), servidor, int(poder), perfil]
            vistos.add(perfil)
    if len(ranking) < 80 or any(pos not in ranking for pos in range(1, 11)):
        raise ValueError(f"Tabla incompleta de {region}: {len(ranking)} filas")
    por_clase = Counter()
    resultado = []
    for posicion, fila in sorted(ranking.items()):
        por_clase[fila[2]] += 1
        if posicion <= 10 or por_clase[fila[2]] <= 5:
            resultado.append(fila)
    if len(por_clase) < len(CLASES):
        raise ValueError(f"Cobertura incompleta de clases de {region}")
    return resultado


def _retratos_nuevos(region, filas, retratos):
    """Completa retratos en segundo plano, con una única consulta por ficha nueva."""
    claves = {f"{fila[4]}|{fila[1]}" for fila in filas}
    retratos = {clave: valor for clave, valor in retratos.items() if clave in claves}
    sufijo = "aion2" if region == "kr" else "aion2_tw"
    patron = re.compile(
        rf"https://profileimg\.plaync\.com/game_profile_images/{sufijo}/images\?charKey=\d+(?:&amp;|&)gameServerKey=\d+"
    )
    for fila in filas:
        clave = f"{fila[4]}|{fila[1]}"
        if retratos.get(clave, {}).get("imagen"):
            continue
        try:
            solicitud = Request(_perfil(region, fila), headers={"User-Agent": "Aion 2 Forge rankings"})
            with urlopen(solicitud, timeout=6) as res:
                html = res.read(2_000_000).decode("utf-8")
            encontrada = patron.search(html)
            if encontrada:
                retratos[clave] = {"imagen": encontrada[0].replace("&amp;", "&")}
        except HTTPError as error:
            if error.code in (403, 429):
                break
        except (URLError, TimeoutError, UnicodeError):
            break
        time.sleep(1)
    return retratos


def _identificar(region, filas, retratos):
    """El id público de NC, el mismo que usa la ficha de Global. No abre otra web."""
    import juego
    for fila in filas:
        clave = f"{fila[4]}|{fila[1]}"
        extra = retratos.setdefault(clave, {})
        if extra.get("character_id") and extra.get("server_id"):
            continue
        imagen = extra.get("imagen") or ""
        servidor = re.search(r"gameServerKey=(\d+)", imagen)
        char = re.search(r"charKey=(\d+)", imagen)
        if not (servidor and char):
            continue
        try:
            encontrados, _ = juego._buscar_nc(
                fila[1], page=1, size=20, server_id=int(servidor[1]), region=region,
            )
        except HTTPError as error:
            if error.code in (403, 429):
                break
            continue
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        for encontrado in encontrados:
            if char[1] in (encontrado.get("imagen") or ""):
                extra["character_id"] = encontrado["character_id"]
                extra["server_id"] = encontrado["server_id"]
                break
        time.sleep(0.25)
    return retratos


def instantanea(region, db=None):
    inicial = semilla()
    retratos = inicial.get("retratos", {}).get(region, {})
    if db is not None:
        try:
            guardado = db.uno("SELECT valor FROM ajustes WHERE clave = %s", (f"tops-regionales:{region}",))
            if guardado:
                datos = json.loads(guardado["valor"])
                datos["retratos"] = {**retratos, **datos.get("retratos", {})}
                return datos
        except Exception as error:
            _log.warning("No se pudo leer el ranking %s: %s", region, error)
    return {"consultado": inicial["consultado"], "filas": inicial["regiones"][region], "retratos": retratos}


def al_dia(db):
    """Un visitante despierta el refresco. La BD limita los intentos entre workers."""
    global _ultimo_intento
    with _lock:
        ahora = time.monotonic()
        if _ultimo_intento is not None and ahora - _ultimo_intento < 300:
            return
        _ultimo_intento = ahora
    threading.Thread(target=_actualizar, args=(db,), daemon=True, name="tops-regionales").start()


def _actualizar(db):
    fecha = datetime.fromisoformat(semilla()["consultado"]).replace(tzinfo=timezone.utc)
    for region in RUTAS:
        clave = f"tops-regionales:{region}"
        try:
            edad = db.uno("SELECT extract(epoch FROM now() - cambiado) AS edad FROM ajustes WHERE clave = %s", (clave,))
            segundos = edad["edad"] if edad else (datetime.now(timezone.utc) - fecha).total_seconds()
            if segundos < SEMANA:
                continue
            turno = db.uno(
                """INSERT INTO ajustes (clave, valor) VALUES (%s, '1')
                   ON CONFLICT (clave) DO UPDATE SET cambiado = now()
                   WHERE ajustes.cambiado <= now() - interval '1 hour' RETURNING clave""",
                (f"{clave}:intento",),
            )
            if not turno:
                continue
            solicitud = Request(f"{FUENTE}/leaderboard/{region}", headers={"User-Agent": "Aion 2 Forge rankings"})
            with urlopen(solicitud, timeout=12) as res:
                html = res.read(5_000_000).decode("utf-8")
            filas = extraer_muestra(html, region)
            anteriores = instantanea(region, db)["retratos"]
            datos = {
                "consultado": datetime.now(timezone.utc).isoformat(), "filas": filas,
                "retratos": _identificar(region, filas, _retratos_nuevos(region, filas, anteriores)),
            }
            db.uno(
                """INSERT INTO ajustes (clave, valor) VALUES (%s, %s)
                   ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor, cambiado = now() RETURNING clave""",
                (clave, json.dumps(datos, ensure_ascii=False)),
            )
        except Exception as error:
            _log.warning("Refresco de ranking %s: %s", region, error)


def _con_lang(path, lang, **params):
    q = {k: v for k, v in params.items() if v is not None and v != ""}
    if lang and lang != "es":
        q["lang"] = lang
    qs = urlencode(q)
    return path + (f"?{qs}" if qs else "")


def ruta_espia(region, lang):
    return _con_lang("espia.html", lang, region=region)


def enlaces_regiones(lang, activa="", espia=False):
    es = lang == "es"
    opciones = [("global", "Global", _con_lang("espia.html" if espia else "tops.html", lang))]
    for region, nombre in (("kr", "Corea" if es else "Korea"), ("tw", "Taiwán" if es else "Taiwan")):
        href = ruta_espia(region, lang) if espia else _con_lang(RUTAS[region], lang)
        opciones.append((region, nombre, href))
    enlaces = []
    for region, nombre, href in opciones:
        actual = ' aria-current="page"' if region == activa else ""
        clase = "boton chico oro" if actual else "boton chico"
        enlaces.append(f'<a class="{clase}" href="{escape(href)}"{actual}>{nombre}</a>')
    etiqueta = "Región del juego" if es else "Game region"
    return f'<nav class="tops-regiones" aria-label="{etiqueta}">{"".join(enlaces)}</nav>'


def _perfil(region, fila):
    if len(fila) == 7:
        return FUENTE + fila[6]
    nombre, servidor = fila[1], fila[4]
    slug = re.sub(r"[^a-z0-9]+", "-", servidor.lower()).strip("-")
    return f"{FUENTE}/character/{region}/{slug}/{quote(nombre, safe='')}"


def _personajes(region, datos, lang):
    retratos = datos.get("retratos", {})
    personajes = []
    for fila in datos["filas"]:
        puesto, nombre, clase, nivel, servidor, poder = fila[:6]
        extra = retratos.get(f"{servidor}|{nombre}", {})
        imagen = extra.get("imagen")
        # NC usa IDs 1xxx para Elyos y 2xxx para asmodianos en KR y TW.
        servidor_nc = re.search(r"[?&]gameServerKey=([12])\d{3}(?:&|$)", imagen or "")
        raza = extra.get("raza") or ({"1": "elyos", "2": "asmodian"}[servidor_nc[1]] if servidor_nc else "")
        personajes.append({
            "puesto": puesto, "nombre": nombre, "region": region, "clase": clase,
            "clase_nombre": CLASES[clase][lang != "es"], "nivel": nivel,
            "servidor": servidor, "poder": poder, "imagen": imagen, "raza": raza,
            "character_id": extra.get("character_id") or "",
            "server_id": extra.get("server_id") or 0,
        })
    return personajes


def _tarjetas(filas, lang, por_clase=False):
    es = lang == "es"
    cards = []
    for indice, pj in enumerate(filas, 1):
        posicion = indice if por_clase else pj["puesto"]
        imagen = pj["imagen"]
        retrato = (
            f'<img src="{escape(imagen)}" loading="lazy" alt="">'
            if imagen and imagen.startswith("https://profileimg.plaync.com/") else
            '<span class="espia-sin-foto"></span>'
        )
        foto_clase = (
            f'<img class="espia-clase" src="icons/clases/{pj["clase"]}.webp" alt="">' if pj["clase"] != "brawler" else ""
        )
        raza = pj["raza"] if pj["raza"] in ("elyos", "asmodian") else "x"
        medalla = f" top-{posicion}" if posicion <= 3 else ""
        if pj.get("character_id") and pj.get("server_id"):
            href = "build.html?" + urlencode({
                "cid": pj["character_id"], "server": pj["server_id"], "region": pj["region"],
            })
        else:
            href = "espia.html?" + urlencode({"region": pj["region"], "q": pj["nombre"]})
        cards.append(
            f'<a class="tops-card raza-{raza}" href="{escape(href)}">'
            f'<div class="tops-puesto{medalla}">#{posicion}</div><div class="espia-foto">{retrato}{foto_clase}</div>'
            f'<div class="espia-txt"><div class="espia-top"><b>{escape(pj["nombre"])}</b></div>'
            f'<div class="espia-server">{escape(pj["servidor"])}</div>'
            f'<div class="espia-meta">{escape(pj["clase_nombre"])} · Lv. {pj["nivel"]}</div>'
            f'<em class="tops-cta">{"Ver equipo" if es else "View gear"} →</em></div>'
            f'<div class="espia-card-kpis"><div class="espia-card-kpi"><span>{"Poder" if es else "Combat power"}</span>'
            f'<b>{pj["poder"]:,}</b></div></div></a>'
        )
    estilo = "tops-res-clase" if por_clase else "tops-res-general"
    return f'<div class="tops-res {estilo}">{"".join(cards)}</div>'


def pagina(region, lang, args, datos, espia=False):
    lang = lang if lang in ("es", "en") else "en"
    es = lang == "es"
    nombre = {"kr": "Corea" if es else "Korea", "tw": "Taiwán" if es else "Taiwan"}[region]
    path = "espia.html" if espia else RUTAS[region]
    filas = _personajes(region, datos, lang)
    q = (args.get("q") or "").strip()[:40]
    clase = args.get("clase") or ""
    clase = clase if clase in CLASES else ""
    servidores = sorted({p["servidor"] for p in filas})
    servidor = args.get("server") or ""
    servidor = servidor if servidor in servidores else ""
    titulo = (
        f"Espía builds de AION 2 · {nombre}" if espia else f"Ranking AION 2 {nombre} · Poder y tops por clase"
    ) if es else (
        f"AION 2 {nombre} Build Spy" if espia else f"AION 2 {nombre} Rankings · Combat Power by Class"
    )
    descripcion = (
        f"Busca personajes destacados de {nombre} por nombre, clase o servidor y abre la ficha de su equipo."
        if espia else f"Top de poder de combate de AION 2 en {nombre}. Consulta la clasificación general y los mejores personajes por clase y servidor."
    ) if es else (
        f"Find ranked characters from {nombre} by name, class or server and inspect their equipped gear."
        if espia else f"AION 2 combat power rankings in {nombre}. Browse the overall leaderboard and the top characters by class or server."
    )
    url_tops = _con_lang(RUTAS[region], lang)
    url_espia = ruta_espia(region, lang)
    seccion = ""
    if not espia:
        seccion = f'<h2>{"Top general" if es else "Overall ranking"}</h2>' + _tarjetas(filas[:10], lang)
        seccion += f'<h2>{"Top por clases" if es else "Rankings by class"} · {nombre}</h2><div class="tops-clases-rejilla">'
        for key, etiquetas in CLASES.items():
            seleccion = [p for p in filas if p["clase"] == key]
            if seleccion:
                seccion += (
                    f'<section class="tops-clase-grupo"><h3>{etiquetas[not es]}</h3>'
                    f'{_tarjetas(seleccion[:4], lang, por_clase=True)}</section>'
                )
        seccion += "</div>"
    alternativo = (
        f'<a href="{escape(url_tops)}">{"Ver ranking regional" if es else "Regional ranking"}</a>' if espia else
        f'<a href="{escape(url_espia)}">{"Buscar personaje en Espía" if es else "Search for a build"}</a>'
    )
    fecha = escape(datos["consultado"][:10])
    nota = (
        f'{len(filas)} personajes en la muestra · Consulta {fecha} · {alternativo}'
        if es else f'{len(filas)} ranked characters in the sample · Checked {fecha} · {alternativo}'
    )
    html = (RAIZ / ("espia.html" if espia else "tops.html")).read_text(encoding="utf-8")
    payload = json.dumps({
        "region": region, "lista": filas, "descripcion": descripcion, "nota": nota,
        "servidores": [{"id": s, "nombre": s} for s in servidores],
    }, ensure_ascii=False).replace("<", "\\u003c")
    contenido = (
        f'<section class="cabeza-seccion tops-cabeza"><h1>{titulo}</h1><p class="suave">{descripcion}</p></section>'
        f'{enlaces_regiones(lang, region, espia)}<p class="suave tops-aviso">{nota}</p>'
        f'<div class="tops-contenedor">{seccion}</div><script type="application/json" id="ranking-regional">{payload}</script>'
    )
    html = re.sub(r'(<main id="main">).*?(</main>)', lambda m: m[1] + contenido + m[2], html, count=1, flags=re.S)
    if q or clase or servidor:
        html = html.replace('name="robots" content="index,follow"', 'name="robots" content="noindex,follow"', 1)
    return seo.inyectar_head(
        html, titulo=f"{titulo} · Aion 2 Forge", descripcion=descripcion,
        canonical=seo.url_pagina(path, lang, **({"region": region} if espia else {})), lang=lang, langs=("es", "en"),
    )
