"""Lectura de la ficha pública de un personaje de AION 2. No pide contraseña de NC."""
import json
import re
import time
from datetime import datetime, timezone
from collections import defaultdict
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import equipo
import reglas

CID_RE = re.compile(r"^[A-Za-z0-9_-]{16,160}={0,2}$")
HTML_RE = re.compile(r"<[^>]+>")
CLASE_NC = {
    "gladiator": "gladiator", "gladiador": "gladiator",
    "templar": "templar", "templario": "templar",
    "assassin": "assassin", "asesino": "assassin", "sicario": "assassin",
    "ranger": "ranger", "arquero": "ranger",
    "sorcerer": "sorcerer", "hechicero": "sorcerer",
    "elementalist": "spiritmaster", "spiritmaster": "spiritmaster", "espiritualista": "spiritmaster",
    "cleric": "cleric", "clérigo": "cleric", "clerigo": "cleric",
    "chanter": "chanter", "cantor": "chanter", "conjurador": "chanter",
    "brawler": "brawler", "luchador": "brawler", "fighter": "brawler",
}
# pcId de NC: cada clase tiene IDs distintos por facción (y a veces variantes).
PCID_NC = {
    5: "gladiator", 6: "gladiator", 7: "gladiator", 8: "gladiator",
    9: "templar", 10: "templar", 11: "templar", 12: "templar",
    13: "ranger", 14: "ranger", 15: "ranger", 16: "ranger",
    17: "assassin", 18: "assassin", 19: "assassin", 20: "assassin",
    21: "spiritmaster", 22: "spiritmaster", 23: "spiritmaster", 24: "spiritmaster",
    25: "sorcerer", 26: "sorcerer", 27: "sorcerer", 28: "sorcerer",
    29: "cleric", 30: "cleric", 31: "cleric", 32: "cleric",
    33: "chanter", 34: "chanter", 35: "chanter", 36: "chanter",
    45: "brawler", 46: "brawler", 47: "brawler", 48: "brawler",
}
CLASE_PCIDS = {
    "gladiator": (5, 6, 7, 8), "templar": (9, 10, 11, 12),
    "ranger": (13, 14, 15, 16), "assassin": (17, 18, 19, 20),
    "spiritmaster": (21, 22, 23, 24), "sorcerer": (25, 26, 27, 28),
    "cleric": (29, 30, 31, 32), "chanter": (33, 34, 35, 36),
    "brawler": (45, 46, 47, 48),
}
RAZA_NC = {1: "elyos", 2: "asmodian"}
RAZA_ID = {"elyos": 1, "asmodian": 2}
# Regiones globales NC (aion2global). Corea y Taiwán publican la ficha en otro host.
REGIONES = ("eu", "naw", "nae", "la", "as")
REGIONES_LOCALES = ("kr", "tw")
REGION_DEFECTO = "eu"
CAT_NC = {"active": "activa", "passive": "pasiva", "dp": "estigma"}
_UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Referer": "https://aion2.plaync.com/"}
_cache = {}


def _cargar_servidores_global():
    """Servidores por región desde data/servidores-global.json (cosecha NC)."""
    ruta = reglas.RAIZ / "data" / "servidores-global.json"
    bruto = json.loads(ruta.read_text(encoding="utf-8"))
    por_region, por_id, por_nombre = {}, {}, {}
    for reg in REGIONES:
        lista = []
        for s in bruto.get(reg) or []:
            try:
                sid = int(s.get("id"))
            except (TypeError, ValueError):
                continue
            if sid <= 0:
                continue
            raza = s.get("raza") if s.get("raza") in ("elyos", "asmodian") else ""
            fila = {"id": sid, "nombre": str(s.get("nombre") or "")[:40], "raza": raza, "region": reg}
            lista.append(fila)
            por_id[sid] = fila
            clave = str(fila["nombre"]).lower()
            if clave and clave not in por_nombre:
                por_nombre[clave] = fila
        lista.sort(key=lambda x: (0 if x["raza"] == "elyos" else 1, x["nombre"].lower()))
        por_region[reg] = lista
    return por_region, por_id, por_nombre


_SERVIDORES_POR_REGION, _SERVIDOR_POR_ID, _SERVIDOR_POR_NOMBRE = _cargar_servidores_global()
SERVIDORES_EU = list(_SERVIDORES_POR_REGION.get("eu") or [])


def normalizar_region(region=None):
    r = str(region or "").strip().lower()
    return r if r in REGIONES else REGION_DEFECTO


def region_de_servidor(server_id=None):
    """Infiera la región NC a partir del serverId (los IDs no se solapan entre regiones)."""
    try:
        sid = int(server_id) if server_id not in (None, "") else None
    except (TypeError, ValueError):
        sid = None
    if sid and sid in _SERVIDOR_POR_ID:
        return _SERVIDOR_POR_ID[sid].get("region") or REGION_DEFECTO
    return REGION_DEFECTO


def resolver_region(region=None, server_id=None):
    """Región explícita si es válida; si no, la del servidor; si no, EU."""
    r = str(region or "").strip().lower()
    if r in REGIONES or r in REGIONES_LOCALES:
        return r
    if server_id not in (None, "", "0"):
        return region_de_servidor(server_id)
    return REGION_DEFECTO


def _servidores_locales(region):
    """Servidores de Corea o Taiwán, guardados al identificar la muestra."""
    ruta = reglas.RAIZ / "data" / f"servidores-{region}.json"
    if not ruta.is_file():
        return []
    bruto = json.loads(ruta.read_text(encoding="utf-8"))
    lista = []
    for s in bruto if isinstance(bruto, list) else []:
        try:
            sid = int(s.get("id"))
        except (TypeError, ValueError, AttributeError):
            continue
        if sid <= 0:
            continue
        raza = s.get("raza") if s.get("raza") in ("elyos", "asmodian") else ""
        lista.append({"id": sid, "nombre": str(s.get("nombre") or sid)[:40], "raza": raza, "region": region})
    lista.sort(key=lambda x: (0 if x["raza"] == "elyos" else 1, x["nombre"].lower()))
    return lista


def servidores(region=None):
    """Lista de servidores de una región (o EU por defecto)."""
    r = str(region or "").strip().lower()
    if r in REGIONES_LOCALES:
        return _servidores_locales(r)
    return list(_SERVIDORES_POR_REGION.get(normalizar_region(region)) or [])


def raza_servidor(server_id=None, nombre=None):
    """Facción del servidor (elyos/asmodian). Cada servidor pertenece a una sola facción."""
    try:
        sid = int(server_id) if server_id not in (None, "") else None
    except (TypeError, ValueError):
        sid = None
    if sid and sid in _SERVIDOR_POR_ID:
        return _SERVIDOR_POR_ID[sid].get("raza") or ""
    if nombre:
        s = _SERVIDOR_POR_NOMBRE.get(str(nombre).lower())
        if s:
            return s.get("raza") or ""
    return ""


class JuegoError(Exception):
    pass


@lru_cache(maxsize=1)
def _stats():
    ruta = reglas.RAIZ / "data" / "estadisticas.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def _get(url):
    req = Request(url, headers=_UA)
    with urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))


def _numero(texto):
    s = str(texto or "").strip().replace("+", "").replace("%", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _sumar(acum, stat_id, texto):
    clave = str(stat_id or "").lower()
    info = _stats().get(clave)
    if not info:
        return
    bruto = str(texto or "")
    num = _numero(bruto)
    if info.get("pct") or "%" in bruto:
        num = round(num * 100)
    else:
        num = round(num)
    if num:
        acum[clave] += int(num)


def _atributos(bloque):
    """Lista de atributos del personaje (STR/DEX/… y afinidades)."""
    salida, nivel_objeto = [], 0
    for st in (bloque or {}).get("statList") or []:
        try:
            valor = int(st.get("value") or 0)
        except (TypeError, ValueError):
            valor = 0
        tipo = str(st.get("type") or "")[:32]
        if tipo == "ItemLevel":
            nivel_objeto = valor
            continue
        salida.append({
            "tipo": tipo,
            "nombre": str(st.get("name") or tipo)[:60],
            "valor": valor,
        })
    return salida[:40], nivel_objeto


def _titulos(bloque):
    """Títulos poseídos: contadores + lista con efectos."""
    lista = []
    for t in (bloque or {}).get("titleList") or []:
        efectos = []
        for grupo in (t.get("equipStatList") or []) + (t.get("statList") or []):
            d = str(grupo.get("desc") or "").strip()
            if d:
                efectos.append(d[:120])
        lista.append({
            "id": int(t.get("id") or 0),
            "nombre": str(t.get("name") or "")[:80],
            "grado": str(t.get("grade") or "")[:24],
            "categoria": str(t.get("equipCategory") or "")[:32],
            "efectos": efectos[:8],
            "poseidos_mundo": int(t.get("ownedCount") or 0),
            "total_mundo": int(t.get("totalCount") or 0),
            "porcentaje": int(t.get("ownedPercent") or 0),
        })
        if len(lista) >= 120:
            break
    return {
        "poseidos": int((bloque or {}).get("ownedCount") or len(lista)),
        "total": int((bloque or {}).get("totalCount") or 0),
        "lista": lista,
    }


def _tableros_resumen(bloque):
    """Resumen de tableros Daevanion (abiertos / nodos)."""
    salida = []
    for b in (bloque or {}).get("boardList") or []:
        salida.append({
            "id": int(b.get("id") or 0),
            "nombre": str(b.get("name") or "")[:40],
            "icono": str(b.get("icon") or "")[:300],
            "abierto": bool(b.get("open")),
            "nodos": int(b.get("openNodeCount") or 0),
            "total": int(b.get("totalNodeCount") or 0),
            "porcentaje": int(b.get("openPercent") or 0),
        })
    return salida[:20]


def _ranking(bloque):
    """Rankings públicos si NC los envía."""
    salida = []
    for r in (bloque or {}).get("rankingList") or []:
        if not isinstance(r, dict):
            continue
        salida.append({
            "nombre": str(r.get("name") or r.get("rankingName") or r.get("type") or "")[:60],
            "puesto": r.get("rank") if r.get("rank") is not None else r.get("ranking"),
            "valor": r.get("score") if r.get("score") is not None else r.get("value"),
        })
        if len(salida) >= 20:
            break
    return salida


def _fila_busqueda(f, region=REGION_DEFECTO):
    cid = HTML_RE.sub("", str(f.get("characterId") or ""))
    cid = cid.replace("%3D", "=").replace("%3d", "=")
    if not CID_RE.match(cid):
        return None
    imagen = str(f.get("profileImageUrl") or "")
    if imagen.startswith("/"):
        imagen = "https://profileimg.plaync.com" + imagen
    try:
        race_id = int(f.get("race") or 0)
    except (TypeError, ValueError):
        race_id = 0
    try:
        pc_id = int(f.get("pcId") or 0)
    except (TypeError, ValueError):
        pc_id = 0
    try:
        sid = int(f.get("serverId") or 0)
    except (TypeError, ValueError):
        sid = 0
    reg = str(f.get("region") or "").strip().lower()
    if reg not in REGIONES and reg not in REGIONES_LOCALES:
        if region in REGIONES_LOCALES:
            reg = region
        else:
            reg = region_de_servidor(sid) if sid else normalizar_region(region)
    return {
        "character_id": cid,
        "server_id": sid,
        "nombre": HTML_RE.sub("", str(f.get("name") or "")).strip()[:40],
        "servidor": str(f.get("serverName") or "")[:40],
        "nivel": int(f.get("level") or 0),
        "imagen": imagen,
        "raza": RAZA_NC.get(race_id, ""),
        "race_id": race_id,
        "clase": PCID_NC.get(pc_id, ""),
        "pc_id": pc_id,
        "region": reg,
        "poder": None,
        "nivel_objeto": None,
    }


def _url_personaje(region, path, params):
    """Ficha pública. Global y Corea viven en aion2.plaync.com; Taiwán en tw.ncsoft.com."""
    region = resolver_region(region)
    if region == "tw":
        base = "https://tw.ncsoft.com/aion2"
        params = {k: v for k, v in params.items() if k != "region"}
    else:
        base = "https://aion2.plaync.com"
        params = {"region": region, **params}
    query = "&".join(
        str(k) + "=" + quote(str(v), safe="")
        for k, v in params.items() if v is not None and v != ""
    )
    return base + path + "?" + query


def _buscar_nc(keyword, page=1, size=20, server_id=None, race_id=None, pc_id=None, nivel=None,
               region=REGION_DEFECTO):
    region = resolver_region(region)
    if region == "kr":
        base = "https://api-search.plaync.com/aion2/search/v2/character?"
        params = []
    elif region == "tw":
        base = "https://api-search.plaync.com/aion2tw/search/v2/character?"
        params = []
    else:
        region = normalizar_region(region)
        base = "https://api-search.plaync.com/aion2global/search/v2/character?"
        params = ["region=" + region, "localeInfo=en-US"]
    params = [
        "keyword=" + quote(str(keyword)),
        *params,
        "page=" + str(max(1, int(page))),
        "size=" + str(max(1, min(50, int(size)))),
    ]
    if server_id:
        params.append("serverId=" + str(int(server_id)))
    if race_id:
        params.append("race=" + str(int(race_id)))
    if pc_id:
        params.append("pcId=" + str(int(pc_id)))
    if nivel:
        params.append("level=" + str(int(nivel)))
    data = _get(base + "&".join(params))
    pag = data.get("pagination") or {}
    try:
        total = int(pag.get("total") or 0)
    except (TypeError, ValueError):
        total = 0
    filas = []
    for f in data.get("list") or []:
        fila = _fila_busqueda(f, region)
        if fila:
            filas.append(fila)
    return filas, total


def _perfil_rapido(cid, server_id, region=None):
    """Perfil ligero: combatPower + ItemLevel (sin equipo ni skills)."""
    region = resolver_region(region, server_id)
    lang = "ko-KR" if region == "kr" else "zh-TW" if region == "tw" else "en-US"
    try:
        info = _get(_url_personaje(region, "/api/character/info", {
            "lang": lang, "characterId": cid, "serverId": int(server_id),
        }))
        perfil = info.get("profile") or {}
        _, ilvl = _atributos(info.get("stat") or {})
        try:
            poder = int(perfil.get("combatPower") or 0)
        except (TypeError, ValueError):
            poder = None
        return {"poder": poder, "nivel_objeto": ilvl or None}
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, TypeError, ValueError):
        return {"poder": None, "nivel_objeto": None}


def enriquecer_poder(lista, tope=24):
    """Añade poder e iLvl a cada fila con llamadas ligeras en paralelo."""
    if not lista:
        return lista
    lote = lista[: max(1, min(40, int(tope or 24)))]
    with ThreadPoolExecutor(max_workers=6) as pool:
        futuros = [
            pool.submit(_perfil_rapido, p["character_id"], p["server_id"], p.get("region"))
            for p in lote
        ]
        for p, fut in zip(lote, futuros):
            try:
                r = fut.result() or {}
            except Exception:
                r = {}
            p["poder"] = r.get("poder")
            p["nivel_objeto"] = r.get("nivel_objeto")
    return lista


def buscar(texto, clase=None, server_id=None, raza=None, nivel=None, page=1, size=20,
           poder_min=None, ordenar_poder=False, region=None):
    """Búsqueda NC: nombre obligatorio; página NC; poder/iLvl de la página actual."""
    q = HTML_RE.sub("", str(texto or "")).strip()
    if len(q) > 24:
        raise JuegoError("busqueda_corta")
    clase = clase if clase in CLASE_PCIDS else None
    try:
        server_id = int(server_id) if server_id not in (None, "", "0") else None
    except (TypeError, ValueError):
        server_id = None
    region = resolver_region(region, server_id)
    # NC acepta 1 carácter en Global, Corea y Taiwán. En Global ese carácter
    # llega al tope de 10000 y no señala a un personaje; Corea y Taiwán sí
    # tienen nombres de una sola sílaba.
    if len(q) < (1 if region in REGIONES_LOCALES else 2):
        raise JuegoError("busqueda_corta")
    race_id = RAZA_ID.get(str(raza or "").lower())
    try:
        nivel = int(nivel) if nivel not in (None, "") else None
    except (TypeError, ValueError):
        nivel = None
    if nivel is not None and not (1 <= nivel <= 99):
        nivel = None
    try:
        poder_min = int(poder_min) if poder_min not in (None, "") else None
    except (TypeError, ValueError):
        poder_min = None
    if poder_min is not None and poder_min < 0:
        poder_min = None

    # Una sola petición NC (paginación real). La clase se filtra después.
    size = max(1, min(40, int(size or 20)))
    page = max(1, int(page or 1))
    try:
        filas, total_max = _buscar_nc(
            q, page=page, size=size, server_id=server_id, race_id=race_id, pc_id=None,
            nivel=nivel, region=region,
        )
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
        raise JuegoError("juego_no_disponible") from e

    salida = []
    vistos = {}
    for f in filas:
        if clase and f.get("clase") != clase:
            continue
        if f["character_id"] in vistos:
            continue
        vistos[f["character_id"]] = 1
        f["region"] = region
        salida.append(f)

    # Poder + iLvl de esta página (para pintar tarjetas y filtros de poder)
    if salida:
        enriquecer_poder(salida, tope=len(salida))
    if poder_min is not None:
        salida = [p for p in salida if (p.get("poder") or 0) >= poder_min]
    if ordenar_poder:
        salida.sort(key=lambda x: (-(x.get("poder") or 0), -(x.get("nivel") or 0)))
    else:
        salida.sort(key=lambda x: (-(x.get("nivel") or 0), (x.get("nombre") or "").lower()))

    pages = max(1, (int(total_max) + size - 1) // size) if total_max else 1
    return {
        "lista": salida,
        "total": int(total_max or 0),
        "page": page,
        "size": size,
        "pages": pages,
        "parcial": False,
        "con_poder": True,
        "region": region,
    }


def _detalle_item(cid, server_id, pieza, region=REGION_DEFECTO):
    # NC da 404 a ratos en el detalle, y según el momento con lang=en o con lang=en-US
    region = resolver_region(region)
    if region == "kr":
        idiomas = ("ko-KR", "ko", "en", "en-US")
    elif region == "tw":
        idiomas = ("zh-TW", "zh-tw", "en", "en-US")
    else:
        region = normalizar_region(region)
        idiomas = ("en", "en-US", "en", "en-US")
    for intento, lang in enumerate(idiomas):
        url = _url_personaje(region, "/api/character/equipment/item", {
            "id": pieza["id"], "enchantLevel": int(pieza.get("enchantLevel") or 0),
            "characterId": cid, "serverId": server_id, "slotPos": pieza.get("slotPos") or 0,
            "lang": lang, "_": int(time.time() * 1000),
        })
        try:
            return _get(url)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
            if intento < 3:
                time.sleep(0.3)
    return None


def _stats_pieza(det):
    """Estadísticas de una pieza: total (valor + encantamiento) y la parte que da el encantamiento."""
    total, extra = defaultdict(int), defaultdict(int)
    for grupo in ("mainStats", "subStats", "magicStoneStat"):
        for st in det.get(grupo) or []:
            _sumar(total, st.get("id"), st.get("value"))
            if st.get("extra"):
                _sumar(total, st.get("id"), st.get("extra"))
                _sumar(extra, st.get("id"), st.get("extra"))
    return dict(total), dict(extra)


def _lineas_habilidad(det, cat):
    """Niveles de habilidad que da la pieza (subSkills de NC), aparte de las estadísticas de combate."""
    lineas = []
    for s in det.get("subSkills") or []:
        sid = str(s.get("id") or "")
        if not sid.isdigit():
            continue
        try:
            nivel = int(s.get("level") or 0)
        except (TypeError, ValueError):
            nivel = 0
        if nivel <= 0:
            continue
        info = (cat or {}).get(sid) or {}
        nombre = info.get("nombre") or {}
        lineas.append({
            "id": sid,
            "nivel": nivel,
            "nombre": str(s.get("name") or nombre.get("en") or "")[:80],
            "nombre_es": str(nombre.get("es") or "")[:80],
        })
        if len(lineas) >= 8:
            break
    return lineas


def _pares(lista):
    """[[stat, valor]] de las sub-estadísticas o piedras de maná de una pieza, para copiarlas a una build."""
    salida = []
    for st in lista or []:
        acum = defaultdict(int)
        _sumar(acum, st.get("id"), st.get("value"))
        salida.extend([k, v] for k, v in acum.items())
    return salida[:8]


def _grado(valor):
    if valor in equipo.GRADO_NC.values():
        return valor
    try:
        return equipo.GRADO_NC.get(int(valor), str(valor or "")[:24])
    except (TypeError, ValueError):
        return str(valor or "")[:24]


def _completar_pieza(item, clase):
    """Nombre ES si falta, y grado canónico (Rare/Legend/…) aunque NC guardara 21/31."""
    sub = equipo.sub_de(clase, item.get("slot"))
    cat = equipo.por_id(sub).get(str(item.get("id") or "")) if sub else None
    es = (item.get("nombre_es") or "").strip()
    if es:
        item["nombre_es"] = es[:80]
    elif cat:
        item["nombre_es"] = (cat["n"].get("es") or cat["n"].get("en") or item.get("nombre") or "")[:80]
        if not item.get("nombre"):
            item["nombre"] = (cat["n"].get("en") or "")[:80]
    else:
        item["nombre_es"] = (item.get("nombre") or "")[:80]
    gcat = equipo.nombre_grado(cat.get("g")) if cat else ""
    item["grado"] = gcat or equipo.nombre_grado(item.get("grado")) or str(item.get("grado") or "")[:24]
    return item


def completar_ficha(clase, ficha):
    """Rellena nombre_es vacío y normaliza el grado. No escribe en la base."""
    f = dict(ficha or {})
    f["configuraciones_habilidad"] = configuraciones_publicadas()
    f["equipo"] = [_completar_pieza(dict(x), clase) if isinstance(x, dict) else x for x in (f.get("equipo") or [])]
    return f


def configuraciones_publicadas():
    """La consulta pública documentada por el cliente web entrega una skillList sin índice."""
    return {"cantidad_publicada": 1, "indice_publicado": None,
            "seleccion_disponible": False, "activa_en_juego_confirmada": False}


def _tableros(clase):
    """Cada clase tiene sus propios tableros en NC (Clérigo 71-76, Cantor 81-86…)."""
    ruta = reglas.RAIZ / "data" / "daevanion" / f"{clase}.json"
    if not ruta.exists():
        return []
    return [int(t["id"]) for t in json.loads(ruta.read_text(encoding="utf-8")).get("tableros") or [] if str(t.get("id")).isdigit()]


def _tablero(cid, server_id, board, region=REGION_DEFECTO):
    region = resolver_region(region)
    lang = "ko-KR" if region == "kr" else "zh-TW" if region == "tw" else "en-US"
    lista = []
    for _ in range(4):
        url = _url_personaje(region, "/api/character/daevanion/detail", {
            "lang": lang, "characterId": cid, "serverId": server_id,
            "boardId": board, "_": int(time.time() * 1000),
        })
        try:
            lista = _get(url).get("nodeList") or []
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
            lista = []
        if lista:
            break
        time.sleep(0.4)
    return [str(n.get("nodeId")) for n in lista if n.get("open") and n.get("nodeId")]


def _efectos(clase, nodos):
    """Extra de nivel y estadísticas de los nodos abiertos, con el catálogo local."""
    bonus, stats = defaultdict(int), defaultdict(int)
    ruta = reglas.RAIZ / "data" / "daevanion" / f"{clase}.json"
    if not ruta.exists():
        return {}, {}
    abiertos = set(nodos)
    data = json.loads(ruta.read_text(encoding="utf-8"))
    for tab in data.get("tableros") or []:
        for n in tab.get("nodos") or []:
            if str(n.get("id")) not in abiertos:
                continue
            for ef in n.get("ef") or []:
                if ef.get("h"):
                    bonus[str(ef["h"])] += int(ef.get("n") or 0)
                elif ef.get("s"):
                    stats[str(ef["s"])] += int(ef.get("v") or 0)
    return dict(bonus), {k: v for k, v in stats.items() if v}


def leer(character_id, server_id, forzar=False, region=None):
    cid = str(character_id or "").strip()
    if not CID_RE.match(cid):
        raise JuegoError("no_existe")
    try:
        server_id = int(server_id)
    except (TypeError, ValueError):
        raise JuegoError("no_existe")
    if server_id <= 0 or server_id > 999999:
        raise JuegoError("no_existe")
    region = resolver_region(region, server_id)
    q = quote(cid, safe="")
    lang = "ko-KR" if region == "kr" else "zh-TW" if region == "tw" else "en-US"
    lang_nombres = lang if region in REGIONES_LOCALES else "es-es"
    clave = (cid, server_id, region)
    guardado = _cache.get(clave)
    if not forzar and guardado and time.time() - guardado[0] < 180:
        return guardado[1]

    def pedir_info(idioma):
        if region in REGIONES_LOCALES:
            return _get(_url_personaje(region, "/api/character/info", {
                "lang": idioma, "characterId": cid, "serverId": server_id,
            }))
        return _get(f"https://aion2.plaync.com/api/character/info?region={region}&lang={idioma}&characterId={q}&serverId={server_id}")

    def pedir_equipo(idioma):
        if region in REGIONES_LOCALES:
            return _get(_url_personaje(region, "/api/character/equipment", {
                "lang": idioma, "characterId": cid, "serverId": server_id, "_": int(time.time() * 1000),
            }))
        return _get(f"https://aion2.plaync.com/api/character/equipment?region={region}&lang={idioma}&characterId={q}"
                    f"&serverId={server_id}&_={int(time.time() * 1000)}")

    try:
        info = pedir_info(lang)
        # NC responde a ratos con listas vacías: se pide varias veces y se queda la mejor de cada una
        habs_nc, piezas_nc = [], []
        for _ in range(6):
            r = pedir_equipo(lang)
            habs_nc = max(habs_nc, (r.get("skill") or {}).get("skillList") or [], key=len)
            piezas_nc = max(piezas_nc, (r.get("equipment") or {}).get("equipmentList") or [], key=len)
            if habs_nc and piezas_nc:
                break
            time.sleep(0.5)
        eq = {"skill": {"skillList": habs_nc}, "equipment": {"equipmentList": piezas_nc}}
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
        raise JuegoError("juego_no_disponible") from e
    nombres_es, titulo_es, info_es = {}, "", {}
    try:
        for _ in range(3):
            eq_es = pedir_equipo(lang_nombres)
            for p in (eq_es.get("equipment") or {}).get("equipmentList") or []:
                nombres_es[str(p.get("slotPosName") or "")] = str(p.get("name") or "")[:80]
            if nombres_es:
                break
            time.sleep(0.5)
        info_es = pedir_info(lang_nombres)
        titulo_es = str((info_es.get("profile") or {}).get("titleName") or "")[:80]
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        info_es = {}
    perfil = info.get("profile") or {}
    perfil_es = info_es.get("profile") or {}
    clase = CLASE_NC.get(str(perfil.get("className") or "").strip().lower())
    if clase not in reglas.CLASES:
        try:
            clase = PCID_NC.get(int(perfil.get("pcId") or 0), "")
        except (TypeError, ValueError):
            clase = ""
    if clase not in reglas.CLASES:
        raise JuegoError("clase_no_soportada")
    habilidades = {}
    for s in ((eq.get("skill") or {}).get("skillList") or [])[:80]:
        sid = str(s.get("id") or "")
        if not sid.isdigit():
            continue
        habilidades[sid] = {
            "nivel": int(s.get("skillLevel") or 0),
            "equipada": bool(s.get("equip")),
            "aprendida": bool(s.get("acquired")),
            "cat": CAT_NC.get(str(s.get("category") or "").lower(), "activa"),
        }
    piezas = ((eq.get("equipment") or {}).get("equipmentList") or [])[:24]
    with ThreadPoolExecutor(max_workers=6) as ex:
        detalles = list(ex.map(lambda p: _detalle_item(cid, server_id, p, region), piezas))
        nodos = []
        for grupo in ex.map(lambda b: _tablero(cid, server_id, b, region), _tableros(clase)):
            nodos.extend(grupo)
    equipo, stats_eq, sin_detalle = [], defaultdict(int), 0
    cat_hab = reglas.catalogo(clase)
    bonus_eq = defaultdict(int)

    def con_detalle(item, det):
        item["nombre"] = str(det.get("name") or item["nombre"])[:80]
        item["alma"] = int(round(_numero(det.get("soulBindRate"))))
        item["stats"], item["stats_enc"] = _stats_pieza(det)
        item["sub"], item["piedras"] = _pares(det.get("subStats")), _pares(det.get("magicStoneStat"))
        item["habilidades"] = _lineas_habilidad(det, cat_hab)
        for ln in item["habilidades"]:
            bonus_eq[ln["id"]] += int(ln["nivel"])
        for k, v in item["stats"].items():
            stats_eq[k] += v

    for pieza, det in zip(piezas, detalles):
        item = {
            "slot": str(pieza.get("slotPosName") or "")[:24],
            "id": str(pieza.get("id") or "")[:12],
            "nombre": str(pieza.get("name") or "")[:80],
            "nombre_es": (nombres_es.get(str(pieza.get("slotPosName") or ""), "") or "").strip()[:80],
            "grado": _grado(pieza.get("grade")),
            "encantamiento": int(pieza.get("enchantLevel") or 0),
            "superado": int(pieza.get("exceedLevel") or 0),
            "icono": str(pieza.get("icon") or "")[:300],
            "alma": 0,
        }
        _completar_pieza(item, clase)
        if det:
            con_detalle(item, det)
        else:
            sin_detalle += 1
        equipo.append(item)
    for i, pieza in enumerate(piezas):
        if detalles[i]:
            continue
        time.sleep(0.2)
        det = _detalle_item(cid, server_id, pieza, region)
        if det:
            con_detalle(equipo[i], det)
            sin_detalle -= 1
    bonus, stats_nodos = _efectos(clase, nodos)
    imagen = str(perfil.get("profileImage") or "")
    if not habilidades and not equipo and int(perfil.get("characterLevel") or 0) >= 8:
        raise JuegoError("juego_no_disponible")
    try:
        race_id = int(perfil.get("raceId") or 0)
    except (TypeError, ValueError):
        race_id = 0
    try:
        pc_id = int(perfil.get("pcId") or 0)
    except (TypeError, ValueError):
        pc_id = 0
    try:
        gender = int(perfil.get("gender") or 0)
    except (TypeError, ValueError):
        gender = 0
    # Textos visibles: preferir español de NC; datos crudos del perfil EN
    atributos, nivel_objeto = _atributos(info_es.get("stat") or info.get("stat") or {})
    titulos = _titulos(info_es.get("title") or info.get("title") or {})
    tableros_dae = _tableros_resumen(info_es.get("daevanion") or info.get("daevanion") or {})
    ranking = _ranking(info.get("ranking") or info_es.get("ranking") or {})
    resultado = {
        "character_id": cid,
        "server_id": server_id,
        "region": region,
        "nombre": str(perfil.get("characterName") or "")[:40],
        "servidor": str(perfil.get("serverName") or "")[:40],
        "clase": clase,
        "nivel": int(perfil.get("characterLevel") or 0),
        "poder": int(perfil.get("combatPower") or 0),
        "raza": RAZA_NC.get(race_id, ""),
        "ficha": {
            "titulo": str(perfil.get("titleName") or "")[:80],
            "titulo_es": titulo_es,
            "titulo_grado": str(perfil.get("titleGrade") or "")[:24],
            "titulo_id": int(perfil.get("titleId") or 0),
            "gremio": str(perfil.get("guildName") or perfil_es.get("guildName") or "")[:40],
            "region": str(perfil.get("regionName") or "")[:40],
            "imagen": imagen[:300],
            "raza": RAZA_NC.get(race_id, ""),
            "race_id": race_id,
            "raza_nombre": str(perfil_es.get("raceName") or perfil.get("raceName") or "")[:24],
            "genero": "female" if gender == 2 else ("male" if gender == 1 else ""),
            "gender_id": gender,
            "genero_nombre": str(perfil_es.get("genderName") or perfil.get("genderName") or "")[:24],
            "clase_nc": str(perfil_es.get("className") or perfil.get("className") or "")[:40],
            "pc_id": pc_id,
            "nivel_objeto": nivel_objeto,
            "atributos": atributos,
            "titulos": titulos,
            "tableros_dae": tableros_dae,
            "ranking": ranking,
            "habilidades": habilidades,
            "configuraciones_habilidad": configuraciones_publicadas(),
            "nodos": nodos[:600],
            "bonus": bonus,
            "bonus_equipo": {k: v for k, v in bonus_eq.items() if v},
            "stats_nodos": stats_nodos,
            "stats_equipo": dict(stats_eq),
            "equipo": equipo,
            "sin_detalle": sin_detalle,
        },
    }
    if len(_cache) > 200:
        for k in [k for k, v in _cache.items() if time.time() - v[0] >= 180]:
            _cache.pop(k, None)
    _cache[clave] = (time.time(), resultado)
    return resultado


def leer_gremio(character_id, server_id, region=None):
    """Solo perfil NC (1 GET): nombre de legión. Para revalidar acceso al chat de gremio."""
    cid = str(character_id or "").strip()
    if not CID_RE.match(cid):
        raise JuegoError("no_existe")
    try:
        server_id = int(server_id)
    except (TypeError, ValueError):
        raise JuegoError("no_existe")
    if server_id <= 0 or server_id > 999999:
        raise JuegoError("no_existe")
    region = resolver_region(region, server_id)
    lang = "ko-KR" if region == "kr" else "zh-TW" if region == "tw" else "en-US"
    try:
        info = _get(_url_personaje(region, "/api/character/info", {
            "lang": lang, "characterId": cid, "serverId": server_id,
        }))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as e:
        raise JuegoError("juego_no_disponible") from e
    perfil = info.get("profile") or {}
    return str(perfil.get("guildName") or "")[:40]


def datos_desde_ficha(clase, ficha, nivel=None):
    """Habilidades, Daevanion y equipo desde la ficha NC (solo lo que NC publica).

    skillLevel es el total publicado, incluidos equipo y Daevanion. Ambos se descuentan
    para reconstruir el rango entrenado; el visor vuelve a sumarlos una sola vez.
    Especializaciones elegidas, barra y macro no vienen de NC: no se inventan.
    """
    ficha = ficha or {}
    armadura = ficha.get("bonus_equipo") or {}
    bonus = ficha.get("bonus") or {}
    habs, ficha_habs, cat = {}, ficha.get("habilidades") or {}, reglas.catalogo(clase)
    for sid, h in ficha_habs.items():
        if not isinstance(h, dict) or not h.get("aprendida"):
            continue
        nv = int(h.get("nivel") or 0) - int(armadura.get(str(sid)) or 0) - int(bonus.get(str(sid)) or 0)
        info = cat.get(str(sid)) or {"tipo": h.get("cat") or "activa"}
        nv = max(0, min(reglas.tope_habilidad(info, nivel), nv))
        if nv:
            habs[str(sid)] = {"nivel": nv, "esp": []}
    datos = {
        "habilidades": habs,
        "daevanion": {"presets": [{"nombre": "NCSOFT", "nodos": ficha.get("nodos") or []}]},
        "presets": [],
        "equipo": equipo.desde_ficha(clase, ficha.get("equipo")),
    }
    if nivel:
        datos["nivel_pj"] = int(nivel)
    return reglas.limpiar_datos(clase, datos)


def vista_publica(character_id, server_id, region=None):
    """La misma ficha que Espía pinta en build.html, sin guardarla."""
    leido = leer(character_id, server_id, region=region)
    ficha = completar_ficha(leido["clase"], leido.get("ficha") or {})
    cuando = datetime.now(timezone.utc).isoformat()
    return {
        "id": None, "juego": True, "espia": True, "propia": False, "publica": False, "fuente": None,
        "clase": leido["clase"], "nombre": leido["nombre"], "modo": None, "descripcion": "",
        "autor": "AION 2", "creado": cuando, "actualizado": cuando,
        "datos": datos_desde_ficha(leido["clase"], ficha, leido.get("nivel")),
        "personaje": {
            "id": None, "nombre": leido["nombre"], "servidor": leido["servidor"], "clase": leido["clase"],
            "nivel": leido.get("nivel"), "poder": leido.get("poder"), "raza": leido.get("raza") or ficha.get("raza"),
            "publica_equipo": False, "leido": cuando, "ficha": ficha, "propio": False,
            "character_id": leido.get("character_id"), "server_id": leido.get("server_id"),
            "region": leido.get("region"),
        },
        "hermanas": [],
        "palmares": [],
    }
