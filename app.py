import hashlib
import html as html_lib
import json
import logging
import os
import random
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache, wraps

from flask import Flask, abort, jsonify, redirect, request, send_from_directory, session
from flask_compress import Compress
from psycopg.types.json import Jsonb
from werkzeug.security import check_password_hash, generate_password_hash

import datos as datos_cliente
import db
import indexnow
import juego
import noticias
import ranking
import reglas
import seo
import tops_builds
import tops_regionales
import visitas_meta

RAIZ = db.RAIZ
CARPETAS_PUBLICAS = {"css", "js", "data", "icons", "i18n", "img"}
USUARIO_RE = re.compile(r"^[A-Za-z0-9_.-]{3,24}$")
ROLES_MOD = {"moderador", "admin", "superadmin"}
ROLES_ADMIN = {"admin", "superadmin"}
ROLES_ASIGNABLES = {"usuario", "moderador", "admin"}
ROL_RANGO = {"usuario": 0, "moderador": 1, "admin": 2, "superadmin": 3}
ESCRIBIR_FORO = {"todos", "staff", "admin"}
CAT_ID_RE = re.compile(r"^[a-z0-9_]{2,24}$")


def _rango_rol(rol):
    return ROL_RANGO.get(rol, -1)


def _categoria_foro(cid, solo_activa=True):
    if not cid:
        return None
    if solo_activa:
        return db.uno("SELECT * FROM categorias_foro WHERE id = %s AND activa", (cid,))
    return db.uno("SELECT * FROM categorias_foro WHERE id = %s", (cid,))


def _puede_escribir_foro(u, cat):
    """Abrir temas nuevos según cat.escribir: todos | staff | admin."""
    if not u or not cat:
        return False
    if u.get("rol") == "sistema":
        return False
    nivel = cat.get("escribir") or "todos"
    if nivel == "todos":
        return True
    if nivel == "staff":
        return u.get("rol") in ROLES_MOD
    if nivel == "admin":
        return u.get("rol") in ROLES_ADMIN
    return False


def _cat_publico(c, u=None, lang="es"):
    """Serializa categoría para la API pública."""
    es = (lang or "es") != "en"
    nombre = (c.get("nombre_es") if es else c.get("nombre_en")) or c.get("nombre_es") or c.get("nombre_en") or c["id"]
    desc = (c.get("desc_es") if es else c.get("desc_en")) or c.get("desc_es") or c.get("desc_en") or ""
    return {
        "id": c["id"],
        "nombre": nombre,
        "nombre_es": c.get("nombre_es") or "",
        "nombre_en": c.get("nombre_en") or "",
        "desc": desc,
        "desc_es": c.get("desc_es") or "",
        "desc_en": c.get("desc_en") or "",
        "escribir": c.get("escribir") or "todos",
        "icono": c.get("icono") or "📌",
        "orden": c.get("orden") or 0,
        "activa": bool(c.get("activa", True)),
        "puede_escribir": _puede_escribir_foro(u, c) if u else False,
    }


def _roles_asignables_por(actor_rol):
    """Qué roles puede asignar cada actor (fijos, sin perfiles custom)."""
    if actor_rol == "superadmin":
        return {"usuario", "moderador", "admin"}
    if actor_rol == "admin":
        return {"usuario", "moderador"}
    return set()


def _puede_cambiar_rol(actor, objetivo, nuevo_rol):
    if not actor or not objetivo or objetivo["id"] == actor["id"]:
        return False
    if objetivo["rol"] in ("sistema", "superadmin"):
        return False
    if nuevo_rol not in _roles_asignables_por(actor["rol"]):
        return False
    # Solo se gestiona a alguien de rango inferior
    if _rango_rol(objetivo["rol"]) >= _rango_rol(actor["rol"]):
        return False
    return True


def _puede_suspender(actor, objetivo):
    """Suspender solo a rango inferior (mod→miembro; admin→mod/miembro; super→admin/mod/miembro)."""
    if not actor or not objetivo or objetivo["id"] == actor["id"]:
        return False
    if objetivo["rol"] in ("sistema", "superadmin"):
        return False
    return _rango_rol(actor["rol"]) > _rango_rol(objetivo["rol"])

app = Flask(__name__, static_folder=None)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or os.urandom(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("ENTORNO") == "produccion",
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    MAX_CONTENT_LENGTH=512 * 1024,
    COMPRESS_MIMETYPES=[
        "text/html",
        "text/css",
        "application/javascript",
        "application/json",
        "text/javascript",
        "image/svg+xml",
    ],
    COMPRESS_LEVEL=6,
    COMPRESS_MIN_SIZE=512,
)
Compress(app)
db.crear_esquema()

# El escaparate de GitHub Pages solo puede leer la API pública, sin cookies
ORIGENES_ESCAPARATE = {"https://r3v180.github.io"}


def origen_cors_ok(origin):
    if not origin:
        return False
    if origin in ORIGENES_ESCAPARATE:
        return True
    # Preview estático local (python http.server / tools/preview_estatico.py)
    return origin.startswith("http://127.0.0.1:") or origin.startswith("http://localhost:")


@app.before_request
def canonico_sin_lang_es():
    """GET/HEAD con lang=es vuelve a la misma ruta sin ese parámetro. 301, sin bucle."""
    destino = seo.destino_sin_lang_es(request.method, request.path, request.args.items(multi=True))
    if not destino:
        return None
    return redirect(destino, code=301)


@app.before_request
def entrar_sin_bucle_ni_meta():
    """Corta el bucle ?volver=/entrar.html?volver=… y bloquea el crawler de Meta en login."""
    if request.method not in ("GET", "HEAD"):
        return None
    path = (request.path or "").rstrip("/") or "/"
    if path not in ("/entrar.html", "/entrar"):
        return None
    ua = request.headers.get("User-Agent") or ""
    if re.search(r"meta-externalagent", ua, re.I):
        abort(403)
    volver = request.args.get("volver") or ""
    if "entrar.html" not in volver.lower():
        return None
    # Limpiar volver anidado; conservar el resto de query (p. ej. lang).
    params = [(k, v) for k, v in request.args.items(multi=True) if k != "volver"]
    query = urllib.parse.urlencode(params, doseq=True)
    return redirect("/entrar.html" + (f"?{query}" if query else ""), code=301)


@app.before_request
def cors_preflight_visita():
    """Escaparate / preview: permitir ping de visitas sin cookies."""
    if request.method != "OPTIONS" or request.path != "/api/visita":
        return None
    origin = request.headers.get("Origin")
    if not origen_cors_ok(origin):
        return ("", 204)
    resp = app.make_response(("", 204))
    resp.headers["Access-Control-Allow-Origin"] = origin
    resp.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Max-Age"] = "86400"
    resp.headers.add("Vary", "Origin")
    return resp


@app.after_request
def cors_escaparate(resp):
    origin = request.headers.get("Origin")
    if not origen_cors_ok(origin) or not request.path.startswith("/api/"):
        return resp
    if request.method == "GET" or request.path == "/api/visita":
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers.add("Vary", "Origin")
    return resp


@app.after_request
def cabeceras_seguridad(resp):
    """Cabeceras de seguridad recomendadas por Lighthouse / Google Search Console."""
    # Solo en producción o cuando se sirve sobre HTTPS
    es_prod = os.environ.get("ENTORNO") == "produccion"

    # Protección clickjacking
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")

    # No sniff content-type
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")

    # Referrer policy
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

    # Permissions policy
    resp.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=(), payment=()",
    )

    # HSTS (solo HTTPS / producción)
    if es_prod:
        resp.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )

    # COOP - aísla la ventana de popups cross-origin
    resp.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin-allow-popups")

    # Werkzeug añade charset otra vez si el mimetype ya lo traía: text/html; charset=utf-8; charset=utf-8
    tipo = resp.headers.get("Content-Type") or ""
    if tipo.lower().count("charset=") > 1:
        resp.headers["Content-Type"] = tipo.split(";", 1)[0].strip() + "; charset=utf-8"

    # CSP básica — permite assets propios, Google Fonts y no bloquea inline necesario
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://unpkg.com; "
        "worker-src 'self' blob:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://unpkg.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob: https:; "
        "connect-src 'self' https: blob:; "
        "frame-ancestors 'self'; "
        "object-src 'none'; "
        "base-uri 'self';"
    )
    resp.headers.setdefault("Content-Security-Policy", csp)

    return resp


# ---------- utilidades ----------
def error(msg, codigo=400):
    return jsonify({"error": msg}), codigo


def usuario_actual():
    uid = session.get("uid")
    if not uid:
        return None
    return db.uno("SELECT id, usuario, rol, expulsado_hasta FROM usuarios WHERE id = %s", (uid,))


def esta_expulsado(u):
    hasta = u and u.get("expulsado_hasta")
    return bool(hasta and hasta > datetime.now(timezone.utc))


def requiere_login(f):
    @wraps(f)
    def envoltura(*a, **k):
        u = usuario_actual()
        if not u:
            return error("no_autenticado", 401)
        if esta_expulsado(u):
            return error("expulsado", 403)
        return f(u, *a, **k)
    return envoltura


def requiere_escribir(f):
    """Escribir en el foro o el chat: cuenta real, no la de las builds de referencia."""
    @wraps(f)
    def envoltura(*a, **k):
        u = usuario_actual()
        if not u:
            return error("no_autenticado", 401)
        if esta_expulsado(u):
            return error("expulsado", 403)
        if u["rol"] == "sistema":
            return error("sin_permiso", 403)
        return f(u, *a, **k)
    return envoltura


def requiere_rol(*roles):
    def deco(f):
        @wraps(f)
        def envoltura(*a, **k):
            u = usuario_actual()
            if not u:
                return error("no_autenticado", 401)
            if esta_expulsado(u):
                return error("expulsado", 403)
            if u["rol"] not in roles:
                return error("sin_permiso", 403)
            return f(u, *a, **k)
        return envoltura
    return deco


def json_body():
    # exigir JSON también evita CSRF desde formularios de otras webs
    if not request.is_json:
        abort(415)
    return request.get_json(silent=True) or {}


_intentos = defaultdict(deque)


def limitar(clave, maximo=10, ventana=600):
    ahora = time.time()
    q = _intentos[clave]
    while q and ahora - q[0] > ventana:
        q.popleft()
    if len(q) >= maximo:
        return False
    q.append(ahora)
    return True


def es_fuente_top(fuente):
    return tops_builds.es_top(fuente)


def url_foto_pj(url):
    """Solo URLs de retrato NC (sin proxy ni descarga)."""
    u = str(url or "").strip()
    if u.startswith(("https://profileimg.plaync.com/", "https://assets.playnccdn.com/")):
        return u[:300]
    return ""


def build_publica(fila, con_datos=True, mi_voto=None):
    es_top = es_fuente_top(fila.get("fuente"))
    b = {
        "id": fila["id"], "clase": fila["clase"], "nombre": fila["nombre"],
        # Tops: no JcE/JcJ (no lo sabemos). Comunidad/refs sí llevan modo.
        "modo": None if es_top else fila["modo"],
        "descripcion": fila["descripcion"], "publica": fila["publica"], "fuente": fila["fuente"],
        "autor": fila["autor"], "creado": fila["creado"].isoformat(), "actualizado": fila["actualizado"].isoformat(),
        "likes": int(fila.get("likes") or 0),
        "dislikes": int(fila.get("dislikes") or 0),
    }
    img = url_foto_pj(fila.get("pj_imagen"))
    if img:
        b["imagen"] = img
    if es_top:
        meta = {}
        if isinstance(fila.get("datos"), dict):
            meta = fila["datos"].get("_top") or {}
        pj = (fila.get("top_pj") or "").strip() or str(meta.get("nombre") or "").strip()
        rank = fila.get("top_rank")
        if rank is None:
            rank = meta.get("rank")
        semana = fila.get("top_semana") or meta.get("semana")
        poder = meta.get("poder")
        if poder is None:
            poder = fila.get("rp_poder")
        ilvl = meta.get("nivel_objeto")
        if ilvl is None:
            ilvl = fila.get("rp_ilvl")
        try:
            poder = int(poder) if poder is not None else None
        except (TypeError, ValueError):
            poder = None
        try:
            ilvl = int(ilvl) if ilvl is not None else None
        except (TypeError, ValueError):
            ilvl = None
        b["top"] = {
            "nombre": pj or fila["nombre"],
            "rank": int(rank) if rank else None,
            "semana": semana,
            "vigente": tops_builds.es_top_live(fila.get("fuente")),
            "poder": poder,
            "nivel_objeto": ilvl,
            "servidor": (meta.get("servidor") or "").strip() or None,
            "region": (meta.get("region") or "").strip() or None,
        }
        # Nombre limpio para UI (sin «Top #1 · …»)
        b["nombre"] = b["top"]["nombre"]
    if mi_voto is not None:
        b["mi_voto"] = mi_voto
    if con_datos:
        b["datos"] = fila["datos"]
    return b


SELECT_BUILD = """SELECT b.*, u.usuario AS autor,
  COALESCE((SELECT count(*)::int FROM build_votos v WHERE v.build_id = b.id AND v.valor = 1), 0) AS likes,
  COALESCE((SELECT count(*)::int FROM build_votos v WHERE v.build_id = b.id AND v.valor = -1), 0) AS dislikes,
  b.datos->'_top'->>'nombre' AS top_pj,
  NULLIF(b.datos->'_top'->>'rank', '')::int AS top_rank,
  b.datos->'_top'->>'semana' AS top_semana,
  COALESCE(
    NULLIF(pj.ficha->>'imagen', ''),
    NULLIF(rp.imagen, '')
  ) AS pj_imagen,
  pj.nombre AS pj_nombre,
  pj.servidor AS pj_servidor,
  rp.poder AS rp_poder,
  rp.nivel_objeto AS rp_ilvl
  FROM builds b JOIN usuarios u ON u.id = b.usuario_id
  LEFT JOIN personajes pj ON pj.id = b.personaje_id
  LEFT JOIN ranking_pj rp
    ON rp.character_id = b.datos->'_top'->>'character_id'
   AND b.datos->'_top'->>'server_id' IS NOT NULL
   AND b.datos->'_top'->>'server_id' <> ''
   AND rp.server_id = (b.datos->'_top'->>'server_id')::int"""


def notificar(usuario_id, tipo, titulo, cuerpo="", url=""):
    if not usuario_id:
        return
    db.uno(
        """INSERT INTO notificaciones (usuario_id, tipo, titulo, cuerpo, url)
           VALUES (%s, %s, %s, %s, %s) RETURNING id""",
        (usuario_id, tipo, (titulo or "")[:120], (cuerpo or "")[:280], (url or "")[:200]),
    )


# ---------- health / keep-alive ----------
@app.get("/api/health")
def api_health():
    """Healthcheck y keep-alive para cron-jobs (despierta Render y Neon Postgres)."""
    try:
        r = db.uno("SELECT 1 AS ok")
        return jsonify({"status": "ok", "db": "ok" if r else "error"})
    except Exception as e:
        return jsonify({"status": "degraded", "error": str(e)}), 500


# ---------- cuenta ----------
@app.get("/api/yo")
def api_yo():
    u = usuario_actual()
    if not u:
        return jsonify({"usuario": None})
    datos = {"id": u["id"], "usuario": u["usuario"], "rol": u["rol"], "expulsado": esta_expulsado(u)}
    if u["rol"] in ROLES_MOD:
        n = db.uno("SELECT count(*) AS n FROM mod_casos WHERE estado = 'pendiente'")
        datos["pendientes"] = int(n["n"]) if n else 0
    n = db.uno("SELECT count(*) AS n FROM notificaciones WHERE usuario_id = %s AND NOT leida", (u["id"],))
    datos["notificaciones"] = int(n["n"]) if n else 0
    return jsonify({"usuario": datos})


TURNSTILE_SITE = (os.environ.get("TURNSTILE_SITE_KEY") or "").strip()
TURNSTILE_SECRET = (os.environ.get("TURNSTILE_SECRET_KEY") or "").strip()


def _ip_cliente():
    return (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip() or "x"


def rate_clave(prefijo, u=None):
    """Límite por usuario si hay sesión; si no, por IP (Espía/Tops públicos)."""
    if u and u.get("id"):
        return f"{prefijo}:u:{u['id']}"
    return f"{prefijo}:ip:{_ip_cliente()}"


def verificar_turnstile(token):
    if not TURNSTILE_SECRET:
        return True
    token = str(token or "").strip()
    if not token:
        return False
    cuerpo = urllib.parse.urlencode({
        "secret": TURNSTILE_SECRET,
        "response": token,
        "remoteip": _ip_cliente(),
    }).encode()
    try:
        with urllib.request.urlopen(
            urllib.request.Request(
                "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                data=cuerpo,
                method="POST",
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            ),
            timeout=8,
        ) as r:
            data = json.loads(r.read().decode() or "{}")
        return bool(data.get("success"))
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return False


def emitir_reto_humano():
    a, b = random.randint(2, 9), random.randint(1, 8)
    session["humano"] = {"r": a + b, "t": time.time()}
    return {"tipo": "suma", "pregunta": f"{a} + {b}"}


def anti_bot_registro(d):
    """Honeypot + tiempo mínimo + Turnstile (si hay clave) o reto de suma."""
    # Campo trampa: los bots suelen rellenarlo
    if str(d.get("web") or d.get("empresa") or d.get("url") or "").strip():
        return "bot"
    nacido = session.get("auth_nacido")
    if not isinstance(nacido, (int, float)) or time.time() - nacido < 2.5:
        return "bot"
    if TURNSTILE_SECRET:
        if not verificar_turnstile(d.get("captcha") or d.get("cf-turnstile-response")):
            return "captcha"
        return None
    humano = session.get("humano") or {}
    try:
        resp = int(str(d.get("humano") or "").strip())
    except (TypeError, ValueError):
        return "captcha"
    if not humano or humano.get("r") != resp or time.time() - float(humano.get("t") or 0) > 1800:
        return "captcha"
    session.pop("humano", None)
    return None


@app.get("/api/auth-reto")
def api_auth_reto():
    session["auth_nacido"] = time.time()
    out = {"turnstile": TURNSTILE_SITE or None}
    if not TURNSTILE_SECRET:
        out["humano"] = emitir_reto_humano()
    return jsonify(out)


@app.post("/api/registro")
def api_registro():
    d = json_body()
    if not limitar("registro:" + _ip_cliente(), 3, 3600):
        return error("demasiados_intentos", 429)
    if not d.get("acepto_legal"):
        return error("acepto_legal")
    fallo = anti_bot_registro(d)
    if fallo:
        return error(fallo, 400)
    usuario, clave = str(d.get("usuario", "")).strip(), str(d.get("clave", ""))
    if not USUARIO_RE.match(usuario):
        return error("usuario_invalido")
    if len(clave) < 8:
        return error("clave_corta")
    if db.uno("SELECT 1 FROM usuarios WHERE lower(usuario) = lower(%s)", (usuario,)):
        return error("usuario_existe", 409)
    u = db.uno("INSERT INTO usuarios (usuario, clave_hash) VALUES (%s, %s) RETURNING id",
               (usuario, generate_password_hash(clave)))
    session.clear()
    session.permanent = True
    session["uid"] = u["id"]
    return jsonify({"ok": True})


@app.post("/api/entrar")
def api_entrar():
    d = json_body()
    # Honeypot también en login (sin captcha visual para no molestar)
    if str(d.get("web") or d.get("empresa") or "").strip():
        return error("credenciales", 401)
    usuario, clave = str(d.get("usuario", "")).strip(), str(d.get("clave", ""))
    if not limitar("entrar:" + _ip_cliente() + ":" + usuario.lower(), 8, 600):
        return error("demasiados_intentos", 429)
    u = db.uno("SELECT id, clave_hash, expulsado_hasta FROM usuarios WHERE lower(usuario) = lower(%s)", (usuario,))
    if not u or not check_password_hash(u["clave_hash"], clave):
        return error("credenciales", 401)
    if esta_expulsado(u):
        return error("expulsado", 403)
    session.clear()
    session.permanent = True
    session["uid"] = u["id"]
    return jsonify({"ok": True})


@app.post("/api/salir")
def api_salir():
    json_body()
    session.clear()
    return jsonify({"ok": True})


@app.post("/api/clave")
@requiere_login
def api_clave(u):
    d = json_body()
    fila = db.uno("SELECT clave_hash FROM usuarios WHERE id = %s", (u["id"],))
    if not check_password_hash(fila["clave_hash"], str(d.get("actual", ""))):
        return error("credenciales", 401)
    nueva = str(d.get("nueva", ""))
    if len(nueva) < 8:
        return error("clave_corta")
    db.uno("UPDATE usuarios SET clave_hash = %s WHERE id = %s RETURNING id", (generate_password_hash(nueva), u["id"]))
    return jsonify({"ok": True})


def _usuario_anonimo():
    """Cuenta técnica para dejar foro legible tras un borrado de cuenta."""
    nombre = "Cuenta eliminada"
    f = db.uno("SELECT id FROM usuarios WHERE lower(usuario) = lower(%s)", (nombre,))
    if f:
        return f["id"]
    f = db.uno(
        "INSERT INTO usuarios (usuario, clave_hash, rol) VALUES (%s, %s, 'sistema') RETURNING id",
        (nombre, generate_password_hash(secrets.token_urlsafe(24))),
    )
    return f["id"]


def _borrar_usuario_datos(uid):
    """Anonimiza foro y borra la cuenta (CASCADE en builds/personajes/…)."""
    anon = _usuario_anonimo()
    db.todos("UPDATE temas SET usuario_id = %s WHERE usuario_id = %s RETURNING id", (anon, uid))
    db.todos("UPDATE mensajes SET usuario_id = %s WHERE usuario_id = %s RETURNING id", (anon, uid))
    db.todos("DELETE FROM chat WHERE usuario_id = %s RETURNING id", (uid,))
    db.todos("DELETE FROM denuncias WHERE usuario_id = %s RETURNING id", (uid,))
    return bool(db.uno("DELETE FROM usuarios WHERE id = %s RETURNING id", (uid,)))


@app.post("/api/cuenta/borrar")
@requiere_login
def api_borrar_cuenta(u):
    """Derecho de supresión: borra la cuenta y datos personales. Foro → anonimizado."""
    if u["rol"] == "sistema" or str(u["usuario"]).lower() in ("admin", "orden celeste", "cuenta eliminada"):
        return error("cuenta_protegida", 403)
    d = json_body()
    fila = db.uno("SELECT clave_hash FROM usuarios WHERE id = %s", (u["id"],))
    if not fila or not check_password_hash(fila["clave_hash"], str(d.get("clave", ""))):
        return error("credenciales", 401)
    conf = str(d.get("confirmacion") or "").strip().upper()
    if conf not in ("BORRAR", "DELETE"):
        return error("confirmacion_borrar")
    if not _borrar_usuario_datos(u["id"]):
        return error("no_existe", 404)
    session.clear()
    return jsonify({"ok": True})


# ---------- builds ----------
def _builds_publicas_filas(extra, extra_params, orden, limite, clase, modo, q):
    """Una tanda de builds públicas. El archivo semanal no puede tapar al resto."""
    sql, params = SELECT_BUILD + " WHERE b.publica", []
    if clase in reglas.CLASES:
        sql += " AND b.clase = %s"
        params.append(clase)
    if q:
        sql += " AND (b.nombre ILIKE %s OR u.usuario ILIKE %s)"
        params += ["%" + q[:60] + "%"] * 2
    if modo in reglas.MODOS:
        # JcE/JcJ/… solo aplica a builds de la gente (y referencias). Los tops no tienen modo de juego.
        sql += " AND (b.fuente IS NULL OR b.fuente NOT LIKE %s) AND b.modo = %s"
        params.extend(["top:%", modo])
    sql += extra + orden + " LIMIT %s"
    params.extend(extra_params)
    params.append(limite)
    return db.todos(sql, params)


@app.get("/api/builds")
def api_builds_publicas():
    tops_builds.al_dia()
    clase, modo, q = request.args.get("clase"), request.args.get("modo"), (request.args.get("q") or "").strip()
    if modo in reglas.MODOS:
        filas = _builds_publicas_filas("", [], " ORDER BY likes DESC, b.actualizado DESC", 200, clase, modo, q)
        return jsonify([build_publica(f, False) for f in filas])
    # Tres tandas: si se pide un único LIMIT, los ~1000 ex-tops se comen referencias y comunidad.
    live = _builds_publicas_filas(
        " AND b.fuente LIKE %s", ["top:live:%"], " ORDER BY b.fuente", 80, clase, modo, q)
    comunidad = _builds_publicas_filas(
        " AND (b.fuente IS NULL OR b.fuente NOT LIKE %s)", ["top:%"],
        " ORDER BY likes DESC, b.actualizado DESC", 100, clase, modo, q)
    archivo = _builds_publicas_filas(
        " AND b.fuente LIKE %s", ["top:was:%"], " ORDER BY b.actualizado DESC", 60, clase, modo, q)
    return jsonify([build_publica(f, False) for f in [*live, *comunidad, *archivo]])


def resumen_build(datos):
    """Cifras cortas para la lista, sin enviar la build entera."""
    if not isinstance(datos, dict):
        datos = {}
    habs = datos.get("habilidades") or {}
    aprendidas = sum(1 for v in habs.values() if isinstance(v, dict) and v.get("nivel")) if isinstance(habs, dict) else 0
    presets = datos.get("presets") or []
    nodos = 0
    dae = datos.get("daevanion") or {}
    if isinstance(dae, dict):
        for p in dae.get("presets") or []:
            if isinstance(p, dict):
                nodos = max(nodos, len(p.get("nodos") or []))
    return {
        "habilidades": aprendidas,
        "presets": len(presets) if isinstance(presets, list) else 0,
        "daevanion": nodos,
    }


@app.get("/api/mis-builds")
@requiere_login
def api_mis_builds(u):
    filas = db.todos(
        SELECT_BUILD + " WHERE b.usuario_id = %s ORDER BY b.actualizado DESC",
        (u["id"],),
    )
    salida = []
    for f in filas:
        b = build_publica(f, False)
        b["resumen"] = resumen_build(f["datos"])
        if f.get("pj_nombre"):
            b["personaje"] = {
                "nombre": f["pj_nombre"], "servidor": f["pj_servidor"],
                "imagen": b.get("imagen") or "",
            }
        salida.append(b)
    return jsonify(salida)


def hermanas_de(personaje_id, propio, excluir_id=None, usuario_id=None, clase=None):
    """Otras builds del mismo personaje, o del dueño y la misma clase. El visitante que no es dueño solo ve las públicas."""
    if usuario_id and clase:
        if excluir_id:
            filas = db.todos("""SELECT id, nombre, modo, publica FROM builds
                                WHERE usuario_id = %s AND clase = %s AND id <> %s ORDER BY actualizado DESC""",
                             (usuario_id, clase, excluir_id))
        else:
            filas = db.todos("""SELECT id, nombre, modo, publica FROM builds
                                WHERE usuario_id = %s AND clase = %s ORDER BY actualizado DESC""",
                             (usuario_id, clase))
    elif excluir_id:
        filas = db.todos("""SELECT id, nombre, modo, publica FROM builds
                            WHERE personaje_id = %s AND id <> %s ORDER BY actualizado DESC""",
                         (personaje_id, excluir_id))
    else:
        filas = db.todos("""SELECT id, nombre, modo, publica FROM builds
                            WHERE personaje_id = %s ORDER BY actualizado DESC""", (personaje_id,))
    if not propio:
        filas = [h for h in filas if h["publica"]]
    return [{"id": h["id"], "nombre": h["nombre"], "modo": h["modo"], "publica": h["publica"]} for h in filas]


@app.get("/api/builds/<int:bid>")
def api_build(bid):
    f = db.uno(SELECT_BUILD + " WHERE b.id = %s", (bid,))
    u = usuario_actual()
    propia = bool(u and f and f["usuario_id"] == u["id"])
    if not f or not (f["publica"] or propia):
        return error("no_existe", 404)
    mi_voto = 0
    if u:
        v = db.uno("SELECT valor FROM build_votos WHERE build_id = %s AND usuario_id = %s", (bid, u["id"]))
        mi_voto = int(v["valor"]) if v else 0
    b = build_publica(f, mi_voto=mi_voto)
    b["propia"] = propia
    b["personaje"] = None
    b["hermanas"] = []
    if f.get("personaje_id"):
        p = db.uno("SELECT * FROM personajes WHERE id = %s", (f["personaje_id"],))
        ver = p and (propia or (p["publica_equipo"] and f["publica"]))
        if ver:
            b["personaje"] = {
                "id": p["id"], "nombre": p["nombre"], "servidor": p["servidor"], "clase": p["clase"],
                "nivel": p["nivel"], "poder": p["poder"], "publica_equipo": p["publica_equipo"],
                "leido": iso(p["leido"]), "ficha": juego.completar_ficha(p["clase"], p["ficha"] or {}),
            }
            b["hermanas"] = hermanas_de(p["id"], propia, f["id"])
    # Enlace vivo Espía si es build Top
    top = (f.get("datos") or {}).get("_top") if isinstance(f.get("datos"), dict) else None
    if es_fuente_top(f.get("fuente")) and isinstance(top, dict) and top.get("character_id"):
        b["top"] = {
            "rank": top.get("rank"), "character_id": top.get("character_id"),
            "server_id": top.get("server_id"), "poder": top.get("poder"),
            "nombre": top.get("nombre"), "servidor": top.get("servidor"),
            "region": (top.get("region") or "").strip() or None,
            "semana": top.get("semana"), "vigente": bool(top.get("vigente")),
        }
        b["modo"] = None  # no inventar JcE/JcJ en tops
    return jsonify(b)


@app.post("/api/builds/<int:bid>/voto")
@requiere_login
def api_votar_build(u, bid):
    """valor: 1 like, -1 dislike, 0 quitar. Solo registrados; no en builds propias."""
    if u["rol"] == "sistema":
        return error("no_permitido", 403)
    f = db.uno("SELECT id, usuario_id, nombre, publica FROM builds WHERE id = %s", (bid,))
    if not f or not f["publica"]:
        return error("no_existe", 404)
    if f["usuario_id"] == u["id"]:
        return error("voto_propia", 400)
    d = json_body()
    try:
        valor = int(d.get("valor", 0))
    except (TypeError, ValueError):
        return error("dato_invalido")
    if valor not in (-1, 0, 1):
        return error("dato_invalido")
    anterior = db.uno("SELECT valor FROM build_votos WHERE build_id = %s AND usuario_id = %s", (bid, u["id"]))
    prev = int(anterior["valor"]) if anterior else 0
    if valor == 0:
        db.uno("DELETE FROM build_votos WHERE build_id = %s AND usuario_id = %s RETURNING build_id", (bid, u["id"]))
    else:
        db.uno(
            """INSERT INTO build_votos (build_id, usuario_id, valor) VALUES (%s, %s, %s)
               ON CONFLICT (build_id, usuario_id) DO UPDATE SET valor = EXCLUDED.valor, creado = now()
               RETURNING build_id""",
            (bid, u["id"], valor),
        )
        # Notificar solo likes nuevos (no dislikes ni quitar)
        if valor == 1 and prev != 1:
            notificar(
                f["usuario_id"], "build_like",
                f"{u['usuario']} · me gusta",
                f"Le gusta tu build «{f['nombre']}».",
                f"build.html?id={bid}",
            )
    cont = db.uno(
        """SELECT
             COALESCE(sum(CASE WHEN valor = 1 THEN 1 ELSE 0 END), 0)::int AS likes,
             COALESCE(sum(CASE WHEN valor = -1 THEN 1 ELSE 0 END), 0)::int AS dislikes
           FROM build_votos WHERE build_id = %s""",
        (bid,),
    )
    return jsonify({"ok": True, "mi_voto": valor, "likes": cont["likes"], "dislikes": cont["dislikes"]})


@app.get("/api/notificaciones")
@requiere_login
def api_notificaciones(u):
    try:
        limite = min(40, max(1, int(request.args.get("limit") or 20)))
    except (TypeError, ValueError):
        limite = 20
    filas = db.todos(
        """SELECT id, tipo, titulo, cuerpo, url, leida, creado
           FROM notificaciones WHERE usuario_id = %s
           ORDER BY creado DESC LIMIT %s""",
        (u["id"], limite),
    )
    return jsonify([
        {
            "id": f["id"], "tipo": f["tipo"], "titulo": f["titulo"], "cuerpo": f["cuerpo"],
            "url": f["url"], "leida": f["leida"], "creado": f["creado"].isoformat(),
        }
        for f in filas
    ])


@app.post("/api/notificaciones/leer")
@requiere_login
def api_notificaciones_leer(u):
    d = json_body()
    if d.get("todas"):
        db.uno(
            "UPDATE notificaciones SET leida = TRUE WHERE usuario_id = %s AND NOT leida RETURNING id",
            (u["id"],),
        )
    else:
        ids = [int(x) for x in (d.get("ids") or []) if str(x).isdigit()][:40]
        if ids:
            db.uno(
                "UPDATE notificaciones SET leida = TRUE WHERE usuario_id = %s AND id = ANY(%s) RETURNING id",
                (u["id"], ids),
            )
    n = db.uno("SELECT count(*) AS n FROM notificaciones WHERE usuario_id = %s AND NOT leida", (u["id"],))
    return jsonify({"ok": True, "notificaciones": int(n["n"]) if n else 0})


def campos_build(d, actual=None, admin=False):
    actual = actual or {}
    clase = actual.get("clase") or d.get("clase")
    if clase not in reglas.CLASES:
        raise ValueError("clase_invalida")
    nombre = str(d.get("nombre", actual.get("nombre", ""))).strip()[:80]
    if not nombre:
        raise ValueError("nombre_vacio")
    modo = d.get("modo", actual.get("modo", "pve"))
    if modo not in reglas.MODOS:
        modo = "pve"
    return {
        "clase": clase, "nombre": nombre, "modo": modo,
        "descripcion": str(d.get("descripcion", actual.get("descripcion", "")))[:4000],
        "publica": bool(d.get("publica", actual.get("publica", False))),
        "datos": reglas.limpiar_datos(clase, d.get("datos", actual.get("datos", {})), admin),
    }


@app.post("/api/builds")
@requiere_login
def api_crear_build(u):
    try:
        c = campos_build(json_body(), admin=u["rol"] in ROLES_ADMIN)
    except ValueError as e:
        return error(str(e))
    if (db.uno("SELECT count(*) AS n FROM builds WHERE usuario_id = %s", (u["id"],))["n"]) >= 100:
        return error("limite_builds")
    f = db.uno("""INSERT INTO builds (usuario_id, clase, nombre, modo, descripcion, publica, datos)
                  VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
               (u["id"], c["clase"], c["nombre"], c["modo"], c["descripcion"], c["publica"], Jsonb(c["datos"])))
    return jsonify({"id": f["id"]}), 201


@app.put("/api/builds/<int:bid>")
@requiere_login
def api_guardar_build(u, bid):
    actual = db.uno("SELECT * FROM builds WHERE id = %s AND usuario_id = %s", (bid, u["id"]))
    if not actual:
        return error("no_existe", 404)
    d = json_body()
    # Solo cambiar visibilidad: no reescribir datos (Mis builds / interruptor rápido).
    if "publica" in d and not any(k in d for k in ("nombre", "modo", "descripcion", "datos", "clase")):
        pub = bool(d.get("publica"))
        db.uno("UPDATE builds SET publica = %s, actualizado = now() WHERE id = %s RETURNING id", (pub, bid))
        return jsonify({"ok": True, "publica": pub})
    try:
        c = campos_build(d, actual, admin=u["rol"] in ROLES_ADMIN)
    except ValueError as e:
        return error(str(e))
    db.uno("""UPDATE builds SET nombre = %s, modo = %s, descripcion = %s, publica = %s, datos = %s, actualizado = now()
              WHERE id = %s RETURNING id""",
           (c["nombre"], c["modo"], c["descripcion"], c["publica"], Jsonb(c["datos"]), bid))
    return jsonify({"ok": True, "publica": c["publica"]})


@app.delete("/api/builds/<int:bid>")
@requiere_login
def api_borrar_build(u, bid):
    if not db.uno("DELETE FROM builds WHERE id = %s AND usuario_id = %s RETURNING id", (bid, u["id"])):
        return error("no_existe", 404)
    return jsonify({"ok": True})


@app.post("/api/builds/<int:bid>/copiar")
@requiere_login
def api_copiar_build(u, bid):
    f = db.uno("SELECT * FROM builds WHERE id = %s AND (publica OR usuario_id = %s)", (bid, u["id"]))
    if not f:
        return error("no_existe", 404)
    datos = reglas.limpiar_datos(f["clase"], f["datos"])
    mismo = f["usuario_id"] == u["id"]
    n = db.uno("""INSERT INTO builds (usuario_id, clase, nombre, modo, descripcion, publica, datos, personaje_id)
                  VALUES (%s, %s, %s, %s, %s, FALSE, %s, %s) RETURNING id""",
               (u["id"], f["clase"], (f["nombre"] + " (copia)")[:80], f["modo"], f["descripcion"], Jsonb(datos),
                f.get("personaje_id") if mismo else None))
    return jsonify({"id": n["id"]}), 201


def _guardar_personaje(u, leido):
    ficha = leido["ficha"]
    grupos = {"equipo": ("equipo", "stats_equipo", "sin_detalle"), "habilidades": ("habilidades",),
              "nodos": ("nodos", "bonus", "stats_nodos")}
    huecos = [g for g in grupos if not ficha.get(g)]
    if huecos:
        # NC a veces devuelve listas vacías aunque el personaje las tenga: se conserva lo último bueno
        antes = db.uno("SELECT ficha FROM personajes WHERE usuario_id = %s AND character_id = %s AND server_id = %s",
                       (u["id"], leido["character_id"], leido["server_id"]))
        previa = (antes or {}).get("ficha") or {}
        for g in huecos:
            if previa.get(g):
                for k in grupos[g]:
                    if k in previa:
                        ficha[k] = previa[k]
    fila = db.uno("""INSERT INTO personajes
                       (usuario_id, character_id, server_id, nombre, servidor, clase, nivel, poder, leido, ficha)
                     VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now(), %s)
                     ON CONFLICT (usuario_id, character_id, server_id) DO UPDATE SET
                       nombre = EXCLUDED.nombre, servidor = EXCLUDED.servidor, clase = EXCLUDED.clase,
                       nivel = EXCLUDED.nivel, poder = EXCLUDED.poder, leido = now(), ficha = EXCLUDED.ficha
                     RETURNING id, publica_equipo""",
                  (u["id"], leido["character_id"], leido["server_id"], leido["nombre"], leido["servidor"],
                   leido["clase"], leido["nivel"], leido["poder"], Jsonb(ficha)))
    conocidas = reglas.catalogo(leido["clase"])
    nuevas = sorted(sid for sid in (ficha.get("habilidades") or {}) if sid not in conocidas)
    if nuevas:
        avisos = ajuste("habilidades_nuevas", {}) or {}
        avisos[leido["clase"]] = sorted(set(avisos.get(leido["clase"], [])) | set(nuevas))[:200]
        db.uno("""INSERT INTO ajustes (clave, valor) VALUES ('habilidades_nuevas', %s)
                  ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor, cambiado = now() RETURNING clave""",
               (json.dumps(avisos),))
    return fila


def _crear_desde_personaje(u, pid, nombre, modo):
    p = db.uno("SELECT * FROM personajes WHERE id = %s AND usuario_id = %s", (pid, u["id"]))
    if not p:
        return error("no_existe", 404)
    if (db.uno("SELECT count(*) AS n FROM builds WHERE usuario_id = %s", (u["id"],))["n"]) >= 100:
        return error("limite_builds")
    nombre = (str(nombre or p["nombre"]).strip() or p["nombre"])[:80]
    if modo not in reglas.MODOS:
        modo = "pve"
    datos = juego.datos_desde_ficha(p["clase"], p["ficha"], p["nivel"])
    f = db.uno("""INSERT INTO builds (usuario_id, clase, nombre, modo, publica, datos, personaje_id)
                  VALUES (%s, %s, %s, %s, FALSE, %s, %s) RETURNING id""",
               (u["id"], p["clase"], nombre, modo, Jsonb(datos), p["id"]))
    return jsonify({"id": f["id"]}), 201


@app.get("/api/juego/servidores")
def api_juego_servidores():
    """Servidores de una región NC. Global, y también Corea y Taiwán."""
    region_q = (request.args.get("region") or "").strip().lower()
    region = region_q if region_q in juego.REGIONES_LOCALES else juego.normalizar_region(region_q)
    return jsonify({
        "region": region,
        "regiones": list(juego.REGIONES),
        "lista": juego.servidores(region),
    })


def _carnet_ranking(p):
    """Normaliza un dict ligero para ranking_pj (sin ficha completa)."""
    if not isinstance(p, dict):
        return None
    cid = str(p.get("character_id") or "").strip()
    if not juego.CID_RE.match(cid):
        return None
    try:
        sid = int(p.get("server_id") or 0)
    except (TypeError, ValueError):
        return None
    if sid <= 0:
        return None
    ficha = p.get("ficha") if isinstance(p.get("ficha"), dict) else {}
    servidor = str(p.get("servidor") or "")[:40]
    raza = str(p.get("raza") or ficha.get("raza") or "")[:16]
    if raza not in ("elyos", "asmodian"):
        raza = juego.raza_servidor(sid, servidor) or ""
    imagen = str(p.get("imagen") or ficha.get("imagen") or "")[:300]
    if imagen and not imagen.startswith("https://"):
        imagen = ""
    ilvl = p.get("nivel_objeto")
    if ilvl is None and ficha:
        ilvl = ficha.get("nivel_objeto")
    try:
        ilvl = int(ilvl) if ilvl not in (None, "") else None
    except (TypeError, ValueError):
        ilvl = None
    try:
        poder = int(p["poder"]) if p.get("poder") not in (None, "") else None
    except (TypeError, ValueError):
        poder = None
    try:
        nivel = int(p["nivel"]) if p.get("nivel") not in (None, "") else None
    except (TypeError, ValueError):
        nivel = None
    region = juego.resolver_region(p.get("region"), sid)
    return {
        "character_id": cid,
        "server_id": sid,
        "region": region,
        "nombre": str(p.get("nombre") or "")[:40],
        "servidor": servidor,
        "clase": str(p.get("clase") or "")[:24],
        "raza": raza if raza in ("elyos", "asmodian") else "",
        "nivel": nivel,
        "poder": poder,
        "nivel_objeto": ilvl,
        "imagen": imagen,
    }


def registrar_ranking(filas):
    """UPSERT best-effort del carnet ligero. No propaga errores."""
    if not filas:
        return
    if isinstance(filas, dict):
        filas = [filas]
    sql = """INSERT INTO ranking_pj
             (character_id, server_id, region, nombre, servidor, clase, raza, nivel, poder, nivel_objeto, imagen, actualizado)
             VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
             ON CONFLICT (character_id, server_id) DO UPDATE SET
               region = CASE WHEN EXCLUDED.region <> '' THEN EXCLUDED.region ELSE ranking_pj.region END,
               nombre = CASE WHEN EXCLUDED.nombre <> '' THEN EXCLUDED.nombre ELSE ranking_pj.nombre END,
               servidor = CASE WHEN EXCLUDED.servidor <> '' THEN EXCLUDED.servidor ELSE ranking_pj.servidor END,
               clase = CASE WHEN EXCLUDED.clase <> '' THEN EXCLUDED.clase ELSE ranking_pj.clase END,
               raza = CASE WHEN EXCLUDED.raza <> '' THEN EXCLUDED.raza ELSE ranking_pj.raza END,
               nivel = COALESCE(EXCLUDED.nivel, ranking_pj.nivel),
               poder = COALESCE(EXCLUDED.poder, ranking_pj.poder),
               nivel_objeto = COALESCE(EXCLUDED.nivel_objeto, ranking_pj.nivel_objeto),
               imagen = CASE WHEN EXCLUDED.imagen <> '' THEN EXCLUDED.imagen ELSE ranking_pj.imagen END,
               actualizado = now()
             RETURNING character_id"""
    for bruto in filas:
        c = _carnet_ranking(bruto)
        if not c:
            continue
        try:
            db.uno(sql, (
                c["character_id"], c["server_id"], c["region"], c["nombre"], c["servidor"], c["clase"], c["raza"],
                c["nivel"], c["poder"], c["nivel_objeto"], c["imagen"],
            ))
        except Exception:
            pass


@app.get("/api/juego/buscar")
def api_juego_buscar():
    # Público (SEO / sin cuenta). Filtros + poder hacen más trabajo.
    u = usuario_actual()
    if not limitar(rate_clave("juego", u), 40, 600):
        return error("demasiados_intentos", 429)
    ordenar = str(request.args.get("ordenar") or "") in ("poder", "1", "true")
    poder_min = request.args.get("poder_min")
    if ordenar or poder_min:
        if not limitar(rate_clave("juego_poder", u), 12, 600):
            return error("demasiados_intentos", 429)
    try:
        data = juego.buscar(
            request.args.get("q"),
            clase=request.args.get("clase"),
            server_id=request.args.get("server"),
            raza=request.args.get("raza"),
            nivel=request.args.get("nivel"),
            page=request.args.get("page") or 1,
            size=request.args.get("size") or 20,
            poder_min=poder_min,
            ordenar_poder=ordenar,
            region=request.args.get("region"),
        )
    except juego.JuegoError as e:
        return error(str(e), 502 if str(e) == "juego_no_disponible" else 400)
    registrar_ranking(data.get("lista") or [])
    return jsonify(data)


@app.get("/api/juego/ficha")
def api_juego_ficha():
    """Ficha pública de cualquier personaje para el comparador. No se guarda ni se vincula."""
    u = usuario_actual()
    if not limitar(rate_clave("verjuego", u), 20, 600):
        return error("demasiados_intentos", 429)
    try:
        leido = juego.leer(
            request.args.get("cid"), request.args.get("server"),
            region=request.args.get("region"),
        )
    except juego.JuegoError as e:
        return error(str(e), 502 if str(e) == "juego_no_disponible" else 400)
    leido["ficha"] = juego.completar_ficha(leido["clase"], leido.get("ficha") or {})
    registrar_ranking(leido)
    return jsonify({**leido, "leido": datetime.now(timezone.utc).isoformat()})


@app.get("/api/juego/vista")
def api_juego_vista():
    """Build en solo lectura de cualquier personaje (Espía Builds). No se guarda ni se vincula."""
    u = usuario_actual()
    if not limitar(rate_clave("verjuego", u), 20, 600):
        return error("demasiados_intentos", 429)
    try:
        leido = juego.leer(
            request.args.get("cid"), request.args.get("server"),
            region=request.args.get("region"),
        )
    except juego.JuegoError as e:
        return error(str(e), 502 if str(e) == "juego_no_disponible" else 400)
    ficha = juego.completar_ficha(leido["clase"], leido.get("ficha") or {})
    cuando = datetime.now(timezone.utc).isoformat()
    registrar_ranking({**leido, "ficha": ficha, "nivel_objeto": ficha.get("nivel_objeto")})
    tops_builds.al_dia()
    return jsonify({
        "id": None, "juego": True, "espia": True, "propia": False, "publica": False, "fuente": None,
        "clase": leido["clase"], "nombre": leido["nombre"], "modo": None, "descripcion": "",
        "autor": "AION 2", "creado": cuando, "actualizado": cuando,
        "datos": juego.datos_desde_ficha(leido["clase"], ficha, leido.get("nivel")),
        "personaje": {
            "id": None, "nombre": leido["nombre"], "servidor": leido["servidor"], "clase": leido["clase"],
            "nivel": leido.get("nivel"), "poder": leido.get("poder"), "raza": leido.get("raza") or ficha.get("raza"),
            "publica_equipo": False, "leido": cuando, "ficha": ficha, "propio": False,
            "character_id": leido.get("character_id"), "server_id": leido.get("server_id"),
            "region": leido.get("region"),
        },
        "hermanas": [],
        "palmares": tops_builds.palmares(leido.get("character_id"), leido.get("server_id")),
    })


def _tarjeta_ranking(f, puesto, region_defecto):
    return {
        "puesto": puesto,
        "character_id": f["character_id"],
        "server_id": f["server_id"],
        "region": f.get("region") or region_defecto,
        "nombre": f["nombre"],
        "servidor": f["servidor"],
        "clase": f["clase"],
        "raza": f["raza"],
        "nivel": f["nivel"],
        "poder": f["poder"],
        "nivel_objeto": f["nivel_objeto"],
        "imagen": f.get("imagen") or "",
        "actualizado": iso(f["actualizado"]) if f.get("actualizado") else None,
    }


@app.get("/api/tops")
def api_tops():
    """Ranking comunitario de carnets avistados en Espía (no es el top oficial de NC)."""
    u = usuario_actual()
    if not limitar(rate_clave("tops", u), 40, 600):
        return error("demasiados_intentos", 429)
    # Refresco suave en background: ≤40 fichas/h, solo si llevan ≥18 h sin actualizar
    ranking.al_dia()
    region = juego.normalizar_region(request.args.get("region"))
    ambito = str(request.args.get("ambito") or "all").lower()
    # "eu" legacy = todos de la región seleccionada
    if ambito in ("eu", "all", "todos"):
        ambito = "all"
    elif ambito not in ("elyos", "asmodian", "server"):
        ambito = "all"
    orden = str(request.args.get("orden") or "poder").lower()
    if orden not in ("poder", "ilvl"):
        orden = "poder"
    clase = str(request.args.get("clase") or "").strip()
    if clase and clase not in reglas.CLASES:
        clase = ""
    try:
        server_id = int(request.args.get("server") or 0) if ambito == "server" else None
    except (TypeError, ValueError):
        server_id = None
    if ambito == "server" and not server_id:
        return error("servidor_invalido")
    try:
        limit = min(100, max(1, int(request.args.get("limit") or 50)))
    except (TypeError, ValueError):
        limit = 50

    where, params = ["region = %s"], [region]
    if ambito in ("elyos", "asmodian"):
        where.append("raza = %s")
        params.append(ambito)
    elif ambito == "server":
        where.append("server_id = %s")
        params.append(server_id)
    if clase:
        where.append("clase = %s")
        params.append(clase)
    # Solo filas con la métrica pedida
    if orden == "ilvl":
        where.append("nivel_objeto IS NOT NULL AND nivel_objeto > 0")
        order_sql = "nivel_objeto DESC NULLS LAST, poder DESC NULLS LAST, nombre ASC"
    else:
        where.append("poder IS NOT NULL AND poder > 0")
        order_sql = "poder DESC NULLS LAST, nivel_objeto DESC NULLS LAST, nombre ASC"

    sql = ("SELECT character_id, server_id, region, nombre, servidor, clase, raza, nivel, poder, nivel_objeto, imagen, actualizado "
           "FROM ranking_pj WHERE " + " AND ".join(where) + " ORDER BY " + order_sql + " LIMIT %s")
    params.append(limit)
    filas = db.todos(sql, tuple(params))
    total_n = db.uno(
        "SELECT count(*) AS n FROM ranking_pj WHERE " + " AND ".join(where),
        tuple(params[:-1]),
    )
    lista = [_tarjeta_ranking(f, i, region) for i, f in enumerate(filas or [], 1)]

    por_clase = None
    if not clase:
        # Top 4 por cada una de las 9 clases respetando región, ámbito y orden
        sql_clases = (
            "SELECT * FROM ("
            "  SELECT character_id, server_id, region, nombre, servidor, clase, raza, nivel, poder, nivel_objeto, imagen, actualizado, "
            f"        ROW_NUMBER() OVER (PARTITION BY clase ORDER BY {order_sql}) AS puesto_clase "
            "  FROM ranking_pj WHERE " + " AND ".join(where) +
            ") sub WHERE puesto_clase <= 4 ORDER BY clase ASC, puesto_clase ASC"
        )
        filas_clases = db.todos(sql_clases, tuple(params[:-1])) or []
        por_clase = {c: [] for c in reglas.CLASES}
        for f in filas_clases:
            cl = f.get("clase")
            if cl in por_clase:
                por_clase[cl].append(_tarjeta_ranking(f, f["puesto_clase"], region))

    # Luchador: Global no tiene ranking de nivel alto. Se añaden Corea y Taiwán
    # (shugo.gg, ficha confirmada en NC), sin mezclarlos con el top general.
    lista_krtw = []
    brawler_krtw = False
    if ambito != "server" and (clase == "brawler" or not clase):
        referencia = lista if clase == "brawler" else (por_clase or {}).get("brawler") or []
        if tops_builds.global_sin_luchador_alto(referencia):
            bruto = tops_builds.tops_brawler_fuera_de_global(12 if clase == "brawler" else 4)
            if ambito in ("elyos", "asmodian"):
                bruto = [f for f in bruto if f.get("raza") == ambito]
            lista_krtw = [_tarjeta_ranking(f, i, f.get("region") or "kr") for i, f in enumerate(bruto, 1)]
            brawler_krtw = bool(lista_krtw)
            if brawler_krtw and por_clase is not None:
                por_clase["brawler"] = lista_krtw[:4]

    return jsonify({
        "lista": lista,
        "lista_krtw": lista_krtw if clase == "brawler" else [],
        "brawler_krtw": brawler_krtw,
        "general": lista[:10] if not clase else [],
        "por_clase": por_clase,
        "total": int((total_n or {}).get("n") or 0),
        "total_krtw": len(lista_krtw) if clase == "brawler" else 0,
        "region": region,
        "ambito": ambito,
        "orden": orden,
        "clase": clase or None,
        "server_id": server_id,
    })



@app.get("/api/mis-personajes")
@requiere_login
def api_mis_personajes(u):
    filas = db.todos("""SELECT id, nombre, servidor, clase, nivel, poder, leido, ficha FROM personajes
                        WHERE usuario_id = %s ORDER BY leido DESC NULLS LAST""", (u["id"],))
    return jsonify([{**f, "leido": iso(f["leido"]), "ficha": juego.completar_ficha(f["clase"], f["ficha"] or {})} for f in filas])


@app.post("/api/juego/vincular")
@requiere_login
def api_juego_vincular(u):
    d = json_body()
    if not limitar("leerjuego:" + str(u["id"]), 8, 600):
        return error("demasiados_intentos", 429)
    try:
        leido = juego.leer(d.get("character_id"), d.get("server_id"), region=d.get("region"))
    except juego.JuegoError as e:
        return error(str(e), 502 if str(e) == "juego_no_disponible" else 400)
    accion = d.get("accion") if d.get("accion") in ("vincular", "crear") else "vincular"
    if accion == "vincular":
        try:
            bid = int(d.get("build_id"))
        except (TypeError, ValueError):
            return error("no_existe", 404)
        build = db.uno("SELECT id, clase FROM builds WHERE id = %s AND usuario_id = %s", (bid, u["id"]))
        if not build:
            return error("no_existe", 404)
        if build["clase"] != leido["clase"]:
            return jsonify({"error": "clase_distinta", "clase": leido["clase"], "nombre": leido["nombre"],
                            "servidor": leido["servidor"]}), 409
        p = _guardar_personaje(u, leido)
        db.uno("UPDATE builds SET personaje_id = %s WHERE id = %s RETURNING id", (p["id"], bid))
        return jsonify({"ok": True, "id": bid})
    p = _guardar_personaje(u, leido)
    return _crear_desde_personaje(u, p["id"], d.get("nombre") or leido["nombre"], d.get("modo"))


@app.post("/api/builds/<int:bid>/desvincular")
@requiere_login
def api_desvincular(u, bid):
    json_body()
    if not db.uno("UPDATE builds SET personaje_id = NULL WHERE id = %s AND usuario_id = %s RETURNING id", (bid, u["id"])):
        return error("no_existe", 404)
    return jsonify({"ok": True})


@app.post("/api/personajes/<int:pid>/refrescar")
@requiere_login
def api_refrescar_personaje(u, pid):
    json_body()
    p = db.uno("SELECT character_id, server_id FROM personajes WHERE id = %s AND usuario_id = %s", (pid, u["id"]))
    if not p:
        return error("no_existe", 404)
    if not limitar("leerjuego:" + str(u["id"]), 8, 600):
        return error("demasiados_intentos", 429)
    try:
        leido = juego.leer(p["character_id"], p["server_id"], forzar=True)
    except juego.JuegoError as e:
        return error(str(e), 502 if str(e) == "juego_no_disponible" else 400)
    _guardar_personaje(u, leido)
    return jsonify({"ok": True})


@app.post("/api/personajes/<int:pid>/equipo-publico")
@requiere_login
def api_equipo_publico(u, pid):
    d = json_body()
    if not db.uno("UPDATE personajes SET publica_equipo = %s WHERE id = %s AND usuario_id = %s RETURNING id",
                  (bool(d.get("publica")), pid, u["id"])):
        return error("no_existe", 404)
    return jsonify({"ok": True})


@app.post("/api/personajes/<int:pid>/builds")
@requiere_login
def api_build_de_personaje(u, pid):
    d = json_body()
    return _crear_desde_personaje(u, pid, d.get("nombre"), d.get("modo"))


@app.get("/api/personajes/<int:pid>/build")
def api_build_del_juego(pid):
    p = db.uno("""SELECT p.*, u.usuario AS autor FROM personajes p JOIN usuarios u ON u.id = p.usuario_id
                  WHERE p.id = %s""", (pid,))
    u = usuario_actual()
    propio = bool(p and u and u["id"] == p["usuario_id"])
    if not p or not (propio or p["publica_equipo"]):
        return error("no_existe", 404)
    leido = iso(p["leido"])
    ficha = juego.completar_ficha(p["clase"], p["ficha"] or {})
    return jsonify({
        "id": None, "juego": True, "propia": False, "publica": False, "fuente": None,
        "clase": p["clase"], "nombre": p["nombre"], "modo": "pve", "descripcion": "", "autor": p["autor"],
        "creado": leido, "actualizado": leido,
        "datos": juego.datos_desde_ficha(p["clase"], ficha, p["nivel"]),
        "personaje": {
            "id": p["id"], "nombre": p["nombre"], "servidor": p["servidor"], "clase": p["clase"],
            "nivel": p["nivel"], "poder": p["poder"], "publica_equipo": p["publica_equipo"],
            "leido": leido, "ficha": ficha, "propio": propio,
        },
        "hermanas": hermanas_de(p["id"], propio, usuario_id=p["usuario_id"], clase=p["clase"]),
    })


def _ruta_visita(raw):
    s = str(raw or "/").strip() or "/"
    s = s.split("?")[0].split("#")[0]
    if ".." in s or "/api" in s:
        return "/index.html"
    nombre = (s.rsplit("/", 1)[-1] or "index.html").lower()
    if not nombre.endswith(".html"):
        nombre = "index.html"
    if not re.match(r"^[a-z0-9._-]{1,64}\.html$", nombre):
        nombre = "index.html"
    return "/" + nombre


def _clave_visita(vid):
    vid = re.sub(r"[^a-zA-Z0-9_-]", "", str(vid or ""))[:64]
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
    ua = (request.headers.get("User-Agent") or "")[:160]
    base = vid or f"{ip}|{ua}"
    secreto = app.config["SECRET_KEY"]
    if isinstance(secreto, bytes):
        secreto = secreto.hex()
    return hashlib.sha256(f"{base}|{secreto}".encode()).hexdigest()[:40]


def _sumar_audiencia(tabla, columnas, valores, tabla_clave, columnas_clave, valores_clave):
    """Suma un hit y, si la huella es nueva ese día, un único. Tablas fijas, valores parametrizados."""
    cols = ", ".join(columnas)
    placeholders = ", ".join(["%s"] * len(columnas))
    conflicto = ", ".join(columnas)
    db.uno(
        f"""INSERT INTO {tabla} ({cols}, hits, unicos) VALUES ({placeholders}, 1, 0)
            ON CONFLICT ({conflicto}) DO UPDATE SET hits = {tabla}.hits + 1
            RETURNING dia""",
        valores,
    )
    nuevo = db.uno(
        f"""INSERT INTO {tabla_clave} ({", ".join(columnas_clave)}) VALUES ({", ".join(["%s"] * len(columnas_clave))})
            ON CONFLICT DO NOTHING RETURNING clave""",
        valores_clave,
    )
    if nuevo:
        donde = " AND ".join(f"{c} = %s" for c in columnas)
        db.uno(
            f"UPDATE {tabla} SET unicos = unicos + 1 WHERE {donde} RETURNING dia",
            valores,
        )


def _anotar_audiencia(hoy, clave, origen, navegador, dispositivo, ambito, pais):
    _sumar_audiencia(
        "visitas_origen",
        ("dia", "ambito", "origen"),
        (hoy, ambito, origen),
        "visitas_origen_clave",
        ("dia", "ambito", "origen", "clave"),
        (hoy, ambito, origen, clave),
    )
    _sumar_audiencia(
        "visitas_cliente",
        ("dia", "ambito", "navegador", "dispositivo"),
        (hoy, ambito, navegador, dispositivo),
        "visitas_cliente_clave",
        ("dia", "ambito", "navegador", "dispositivo", "clave"),
        (hoy, ambito, navegador, dispositivo, clave),
    )
    _sumar_audiencia(
        "visitas_pais",
        ("dia", "ambito", "pais"),
        (hoy, ambito, pais),
        "visitas_pais_clave",
        ("dia", "ambito", "pais", "clave"),
        (hoy, ambito, pais, clave),
    )


def registrar_visita(ruta, vid="", origen=""):
    """Cuenta un hit (con throttle 30 min) y unicos diarios por huella+ruta."""
    ruta = _ruta_visita(ruta)
    # Bots / crawlers no cuentan. /entrar.html solo entra como ambito login, no contenido.
    if visitas_meta.es_bot(request.headers.get("User-Agent") or ""):
        total = db.uno("SELECT coalesce(sum(hits), 0) AS n FROM visitas_dia")
        return {"ok": True, "contado": False, "total": int(total["n"]) if total else 0}
    clave = _clave_visita(vid)
    hoy = date.today()
    reciente = db.uno(
        """SELECT 1 AS ok FROM visitas_throttle
           WHERE clave = %s AND ruta = %s AND visto > now() - interval '30 minutes'""",
        (clave, ruta),
    )
    if reciente:
        total = db.uno("SELECT coalesce(sum(hits), 0) AS n FROM visitas_dia")
        return {"ok": True, "contado": False, "total": int(total["n"]) if total else 0}
    db.uno(
        """INSERT INTO visitas_throttle (clave, ruta, visto) VALUES (%s, %s, now())
           ON CONFLICT (clave, ruta) DO UPDATE SET visto = now()
           RETURNING clave""",
        (clave, ruta),
    )
    db.uno(
        """INSERT INTO visitas_dia (dia, ruta, hits, unicos) VALUES (%s, %s, 1, 0)
           ON CONFLICT (dia, ruta) DO UPDATE SET hits = visitas_dia.hits + 1
           RETURNING dia""",
        (hoy, ruta),
    )
    nuevo = db.uno(
        """INSERT INTO visitas_clave (dia, ruta, clave) VALUES (%s, %s, %s)
           ON CONFLICT DO NOTHING RETURNING clave""",
        (hoy, ruta, clave),
    )
    if nuevo:
        db.uno(
            "UPDATE visitas_dia SET unicos = unicos + 1 WHERE dia = %s AND ruta = %s RETURNING dia",
            (hoy, ruta),
        )
    try:
        navegador, dispositivo = visitas_meta.cliente_de(request.headers.get("User-Agent") or "")
        ambito = "login" if ruta == visitas_meta.RUTA_LOGIN else "contenido"
        _anotar_audiencia(
            hoy, clave, visitas_meta.origen_de(origen), navegador, dispositivo, ambito,
            visitas_meta.pais_de(_ip_cliente()),
        )
    except Exception:
        logging.getLogger("aion.visitas").exception("audiencia")
    total = db.uno("SELECT coalesce(sum(hits), 0) AS n FROM visitas_dia")
    return {"ok": True, "contado": True, "total": int(total["n"]) if total else 0}


@app.post("/api/visita")
def api_visita():
    d = json_body() if request.is_json else {}
    try:
        return jsonify(registrar_visita(
            d.get("ruta") or request.args.get("ruta") or "/",
            d.get("vid") or "",
            str(d.get("origen") or "")[:200],
        ))
    except Exception:
        return jsonify({"ok": False, "total": 0}), 200


@app.get("/api/estadisticas")
def api_estadisticas():
    filas = db.todos("SELECT clase, count(*) AS n FROM builds WHERE publica GROUP BY clase")
    out = {f["clase"]: f["n"] for f in filas}
    try:
        total = db.uno("SELECT coalesce(sum(hits), 0) AS n FROM visitas_dia")
        hoy = db.uno("SELECT coalesce(sum(hits), 0) AS n FROM visitas_dia WHERE dia = %s", (date.today(),))
        out["visitas"] = int(total["n"]) if total else 0
        out["visitas_hoy"] = int(hoy["n"]) if hoy else 0
    except Exception:
        out["visitas"] = 0
        out["visitas_hoy"] = 0
    return jsonify(out)


# ---------- foro y chat ----------
def iso(v):
    return v.isoformat() if v else None


def recortar(valor, maximo):
    return str(valor or "").strip()[:maximo]


def texto_ok(valor, maximo, minimo=1):
    s = str(valor or "").strip()
    if len(s) < minimo or len(s) > maximo:
        return None
    return s


EMOJIS_REACCION = ["👍", "❤️", "😂", "🔥", "😮", "😢", "🎉", "👏"]
GREMIO = "orden celeste"


def perfiles(ids):
    """Firma de cada autor: rol, clase, si es del gremio y su personaje si lo ha hecho público."""
    ids = sorted({i for i in ids if i})
    if not ids:
        return {}
    filas = db.todos("""SELECT u.id, u.usuario, u.rol, u.creado,
        (SELECT count(*) FROM mensajes m WHERE m.usuario_id = u.id AND NOT m.oculto) AS mensajes,
        (SELECT b.clase FROM builds b WHERE b.usuario_id = u.id ORDER BY b.actualizado DESC LIMIT 1) AS clase_build,
        (SELECT bool_or(lower(p.ficha->>'gremio') = %s) FROM personajes p WHERE p.usuario_id = u.id) AS del_gremio,
        pj.nombre AS pj_nombre, pj.nivel AS pj_nivel, pj.poder AS pj_poder, pj.clase AS pj_clase,
        pj.ficha->>'gremio' AS pj_gremio, pj.ficha->>'imagen' AS pj_imagen, pj.servidor AS pj_servidor
        FROM usuarios u
        LEFT JOIN LATERAL (SELECT * FROM personajes p WHERE p.usuario_id = u.id AND p.publica_equipo
                           ORDER BY p.leido DESC NULLS LAST LIMIT 1) pj ON TRUE
        WHERE u.id = ANY(%s)""", (GREMIO, ids))
    salida = {}
    for f in filas:
        pj = None
        if f["pj_nombre"]:
            imagen = f["pj_imagen"] or ""
            pj = {"nombre": f["pj_nombre"], "nivel": f["pj_nivel"], "poder": f["pj_poder"], "clase": f["pj_clase"],
                  "gremio": f["pj_gremio"] or "", "servidor": f["pj_servidor"] or "",
                  "imagen": imagen if imagen.startswith(("https://profileimg.plaync.com/", "https://assets.playnccdn.com/")) else ""}
        salida[f["id"]] = {
            "usuario": f["usuario"], "rol": f["rol"], "desde": iso(f["creado"]), "mensajes": f["mensajes"],
            "clase": (pj and pj["clase"]) or f["clase_build"], "gremio": bool(f["del_gremio"]), "pj": pj,
        }
    return salida


def reacciones_de(tipo, ids, uid=None):
    ids = list({i for i in ids if i})
    if not ids:
        return {}
    filas = db.todos("""SELECT objetivo_id, emoji, count(*) AS n, bool_or(usuario_id = %s) AS mia
                        FROM reacciones WHERE tipo = %s AND objetivo_id = ANY(%s)
                        GROUP BY objetivo_id, emoji""", (uid or 0, tipo, ids))
    salida = defaultdict(list)
    for f in filas:
        salida[f["objetivo_id"]].append({"e": f["emoji"], "n": f["n"], "mia": bool(f["mia"])})
    for lista in salida.values():
        lista.sort(key=lambda r: EMOJIS_REACCION.index(r["e"]) if r["e"] in EMOJIS_REACCION else 99)
    return salida


_reglas_bot = {"t": 0, "lista": []}
_flood_avisos = defaultdict(deque)


def invalidar_reglas_bot():
    _reglas_bot["t"] = 0


def lista_reglas_bot():
    if time.time() - _reglas_bot["t"] > 30:
        _reglas_bot["lista"] = db.todos(
            """SELECT id, patron, accion, ambito, nota FROM mod_reglas
               WHERE activa ORDER BY length(patron) DESC, id""")
        _reglas_bot["t"] = time.time()
    return _reglas_bot["lista"]


def aplicar_bot(u, texto, ambito):
    """Devuelve ('bloquear'|'revisar', regla) o (None, None). El staff no se filtra."""
    if not texto or u["rol"] in ROLES_MOD:
        return None, None
    bajo = texto.lower()
    revisar = None
    for r in lista_reglas_bot():
        if r["ambito"] not in (ambito, "ambos"):
            continue
        p = (r["patron"] or "").strip().lower()
        if len(p) < 2 or p not in bajo:
            continue
        if r["accion"] == "bloquear":
            return "bloquear", r
        if revisar is None:
            revisar = r
    return ("revisar", revisar) if revisar else (None, None)


def crear_caso(origen, tipo, objetivo_id, autor_id=None, motivo="", extracto="", regla_id=None, denunciante_id=None):
    if db.uno("""SELECT id FROM mod_casos WHERE estado = 'pendiente' AND tipo = %s AND objetivo_id = %s
                 AND origen = %s LIMIT 1""", (tipo, objetivo_id, origen)):
        return None
    return db.uno(
        """INSERT INTO mod_casos (origen, tipo, objetivo_id, regla_id, motivo, extracto, autor_id, denunciante_id)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (origen, tipo, objetivo_id, regla_id, recortar(motivo, 200) or "", recortar(extracto, 280) or "",
         autor_id, denunciante_id),
    )


def filtro_o_caso(u, texto, ambito, tipo, objetivo_id, autor_id):
    """Tras insertar: crea caso si revisar. Antes de insertar: llamar aplicar_bot para bloquear."""
    accion, regla = aplicar_bot(u, texto, ambito)
    if accion == "revisar" and regla:
        crear_caso("bot", tipo, objetivo_id, autor_id=autor_id,
                   motivo=regla.get("nota") or regla["patron"], extracto=texto, regla_id=regla["id"])
    return accion, regla


def aviso_flood(u):
    """Si un usuario dispara rate-limit a menudo, abre un caso para el staff."""
    ahora = time.time()
    q = _flood_avisos[u["id"]]
    while q and ahora - q[0] > 600:
        q.popleft()
    q.append(ahora)
    if len(q) < 3:
        return
    crear_caso("flood", "usuario", u["id"], autor_id=u["id"], motivo="flood",
               extracto=f"Rate limit repetido: {u['usuario']}")
    q.clear()


def denunciar(u, tipo, objetivo, motivo):
    if tipo not in ("tema", "mensaje", "chat"):
        return error("no_existe", 404)
    motivo = texto_ok(motivo, 200)
    if not motivo:
        return error("texto_vacio")
    tabla = {"tema": "temas", "mensaje": "mensajes", "chat": "chat"}[tipo]
    fila = db.uno(f"SELECT id, usuario_id, {'titulo' if tipo == 'tema' else 'texto'} AS extracto FROM {tabla} WHERE id = %s", (objetivo,))
    if not fila or fila["usuario_id"] == u["id"]:
        return error("no_existe", 404)
    if db.uno("SELECT 1 FROM denuncias WHERE usuario_id = %s AND tipo = %s AND objetivo_id = %s AND NOT resuelta",
              (u["id"], tipo, objetivo)):
        return error("ya_denunciado", 409)
    db.uno("INSERT INTO denuncias (usuario_id, tipo, objetivo_id, motivo) VALUES (%s, %s, %s, %s) RETURNING id",
           (u["id"], tipo, objetivo, motivo))
    crear_caso("denuncia", tipo, objetivo, autor_id=fila["usuario_id"], motivo=motivo,
               extracto=fila.get("extracto") or "", denunciante_id=u["id"])
    return jsonify({"ok": True}), 201


@app.get("/api/foro")
def api_foro():
    u = usuario_actual()
    marcar_presencia(u, "foro")
    lang = _lang_req()
    cats = db.todos("""SELECT c.*,
        (SELECT count(*) FROM temas t WHERE t.categoria = c.id AND NOT t.oculto) AS temas,
        (SELECT count(*) FROM mensajes m JOIN temas t ON t.id = m.tema_id
          WHERE t.categoria = c.id AND NOT t.oculto AND NOT m.oculto) AS mensajes,
        ult.id AS ult_id, ult.titulo AS ult_titulo, ult.actualizado AS ult_fecha, ult.autor AS ult_autor
        FROM categorias_foro c
        LEFT JOIN LATERAL (SELECT t.id, t.titulo, t.actualizado,
              (SELECT uu.usuario FROM mensajes m JOIN usuarios uu ON uu.id = m.usuario_id
                WHERE m.tema_id = t.id AND NOT m.oculto ORDER BY m.id DESC LIMIT 1) AS autor
            FROM temas t WHERE t.categoria = c.id AND NOT t.oculto ORDER BY t.actualizado DESC LIMIT 1) ult ON TRUE
        WHERE c.activa
        ORDER BY c.orden, c.id""")
    total = db.uno("""SELECT (SELECT count(*) FROM temas WHERE NOT oculto) AS temas,
        (SELECT count(*) FROM mensajes WHERE NOT oculto) AS mensajes,
        (SELECT count(*) FROM usuarios WHERE rol <> 'sistema') AS miembros""")
    out = []
    for c in cats:
        item = _cat_publico(c, u, lang)
        item["temas"] = c["temas"]
        item["mensajes"] = c["mensajes"]
        item["ultimo"] = {"id": c["ult_id"], "titulo": c["ult_titulo"], "autor": c["ult_autor"],
                          "fecha": iso(c["ult_fecha"])} if c["ult_id"] else None
        out.append(item)
    return jsonify({
        "categorias": out,
        "total": total,
        "conectados": len(conectados_chat()),
    })


@app.get("/api/foro/<categoria>")
def api_foro_categoria(categoria):
    cat = _categoria_foro(categoria)
    if not cat:
        return error("no_existe", 404)
    filas = db.todos("""SELECT t.id, t.categoria, t.titulo, t.cerrado, t.fijado, t.creado, t.actualizado, t.vistas,
        t.usuario_id,
        (SELECT count(*) - 1 FROM mensajes m WHERE m.tema_id = t.id AND NOT m.oculto) AS respuestas,
        (SELECT u2.usuario FROM mensajes m JOIN usuarios u2 ON u2.id = m.usuario_id
          WHERE m.tema_id = t.id AND NOT m.oculto ORDER BY m.id DESC LIMIT 1) AS ultimo_autor,
        (SELECT left(m.texto, 160) FROM mensajes m WHERE m.tema_id = t.id AND NOT m.oculto ORDER BY m.id LIMIT 1) AS extracto
        FROM temas t
        WHERE t.categoria = %s AND NOT t.oculto
        ORDER BY t.fijado DESC, t.actualizado DESC LIMIT 80""", (categoria,))
    autores = perfiles(f["usuario_id"] for f in filas)
    return jsonify([{
        "id": f["id"], "categoria": f["categoria"], "titulo": f["titulo"], "autor": autores.get(f["usuario_id"]),
        "cerrado": f["cerrado"], "fijado": f["fijado"], "respuestas": max(0, f["respuestas"]), "vistas": f["vistas"],
        "ultimo_autor": f["ultimo_autor"], "extracto": f["extracto"] or "",
        "creado": iso(f["creado"]), "actualizado": iso(f["actualizado"]),
    } for f in filas])


@app.post("/api/foro/<categoria>")
@requiere_escribir
def api_foro_abrir(u, categoria):
    cat = _categoria_foro(categoria)
    if not cat:
        return error("no_existe", 404)
    if not _puede_escribir_foro(u, cat):
        return error("sin_permiso", 403)
    if not limitar("foro:" + str(u["id"]), 8, 600):
        aviso_flood(u)
        return error("demasiados_intentos", 429)
    d = json_body()
    titulo, texto = texto_ok(d.get("titulo"), 120), texto_ok(d.get("texto"), 6000)
    if not titulo or not texto:
        return error("texto_vacio")
    accion, _ = aplicar_bot(u, titulo + "\n" + texto, "foro")
    if accion == "bloquear":
        return error("texto_filtrado", 400)
    tema = db.uno("""INSERT INTO temas (categoria, usuario_id, titulo) VALUES (%s, %s, %s) RETURNING id""",
                  (categoria, u["id"], titulo))
    m = db.uno("INSERT INTO mensajes (tema_id, usuario_id, texto) VALUES (%s, %s, %s) RETURNING id",
               (tema["id"], u["id"], texto))
    filtro_o_caso(u, texto, "foro", "mensaje", m["id"], u["id"])
    return jsonify({"id": tema["id"]}), 201


@app.get("/api/foro/tema/<int:tid>")
def api_foro_tema(tid):
    t = db.uno("""UPDATE temas SET vistas = vistas + 1 WHERE id = %s AND NOT oculto
                  RETURNING id, categoria, titulo, cerrado, fijado, creado, vistas, usuario_id""", (tid,))
    if not t:
        return error("no_existe", 404)
    msgs = db.todos("""SELECT m.id, m.texto, m.creado, m.editado, m.usuario_id
                       FROM mensajes m WHERE m.tema_id = %s AND NOT m.oculto ORDER BY m.id""", (tid,))
    u = usuario_actual()
    marcar_presencia(u, "foro")
    autores = perfiles([t["usuario_id"]] + [m["usuario_id"] for m in msgs])
    reac = reacciones_de("mensaje", [m["id"] for m in msgs], u and u["id"])
    return jsonify({
        "id": t["id"], "categoria": t["categoria"], "titulo": t["titulo"], "autor": autores.get(t["usuario_id"]),
        "cerrado": t["cerrado"], "fijado": t["fijado"], "creado": iso(t["creado"]), "vistas": t["vistas"],
        "mensajes": [{
            "id": m["id"], "texto": m["texto"], "autor": autores.get(m["usuario_id"]), "creado": iso(m["creado"]),
            "editado": iso(m["editado"]), "propio": bool(u and u["id"] == m["usuario_id"]),
            "reacciones": reac.get(m["id"], []),
        } for m in msgs],
    })


@app.post("/api/foro/tema/<int:tid>")
@requiere_escribir
def api_foro_responder(u, tid):
    t = db.uno("SELECT id, cerrado, oculto FROM temas WHERE id = %s", (tid,))
    if not t or t["oculto"]:
        return error("no_existe", 404)
    if t["cerrado"]:
        return error("tema_cerrado", 403)
    if not limitar("foro:" + str(u["id"]), 8, 600):
        aviso_flood(u)
        return error("demasiados_intentos", 429)
    texto = texto_ok(json_body().get("texto"), 6000)
    if not texto:
        return error("texto_vacio")
    accion, _ = aplicar_bot(u, texto, "foro")
    if accion == "bloquear":
        return error("texto_filtrado", 400)
    m = db.uno("INSERT INTO mensajes (tema_id, usuario_id, texto) VALUES (%s, %s, %s) RETURNING id", (tid, u["id"], texto))
    db.uno("UPDATE temas SET actualizado = now() WHERE id = %s RETURNING id", (tid,))
    filtro_o_caso(u, texto, "foro", "mensaje", m["id"], u["id"])
    return jsonify({"id": m["id"]}), 201


@app.put("/api/foro/mensaje/<int:mid>")
@requiere_escribir
def api_foro_editar(u, mid):
    texto = texto_ok(json_body().get("texto"), 6000)
    if not texto:
        return error("texto_vacio")
    accion, _ = aplicar_bot(u, texto, "foro")
    if accion == "bloquear":
        return error("texto_filtrado", 400)
    if not db.uno("""UPDATE mensajes SET texto = %s, editado = now()
                     WHERE id = %s AND usuario_id = %s AND NOT oculto RETURNING id""", (texto, mid, u["id"])):
        return error("no_existe", 404)
    filtro_o_caso(u, texto, "foro", "mensaje", mid, u["id"])
    return jsonify({"ok": True})


@app.post("/api/reacciones")
@requiere_escribir
def api_reaccionar(u):
    d = json_body()
    emoji = d.get("emoji")
    try:
        oid = int(d.get("id"))
    except (TypeError, ValueError):
        return error("no_existe", 404)
    if emoji not in EMOJIS_REACCION or d.get("tipo") != "mensaje":
        return error("no_existe", 404)
    if not db.uno("SELECT id FROM mensajes WHERE id = %s AND NOT oculto", (oid,)):
        return error("no_existe", 404)
    if not limitar("reac:" + str(u["id"]), 60, 60):
        return error("demasiados_intentos", 429)
    if not db.uno("""DELETE FROM reacciones WHERE tipo = 'mensaje' AND objetivo_id = %s AND usuario_id = %s AND emoji = %s
                     RETURNING objetivo_id""", (oid, u["id"], emoji)):
        db.uno("""INSERT INTO reacciones (tipo, objetivo_id, usuario_id, emoji) VALUES ('mensaje', %s, %s, %s)
                  ON CONFLICT DO NOTHING RETURNING objetivo_id""", (oid, u["id"], emoji))
    return jsonify(reacciones_de("mensaje", [oid], u["id"]).get(oid, []))


@app.get("/api/tarjetas")
def api_tarjetas():
    """Resumen de builds públicas para pintarlas como tarjeta dentro del foro y el chat."""
    try:
        ids = [int(x) for x in str(request.args.get("ids") or "").split(",") if x.strip()][:12]
    except ValueError:
        return jsonify({})
    if not ids:
        return jsonify({})
    filas = db.todos(SELECT_BUILD + " WHERE b.id = ANY(%s) AND b.publica", (ids,))
    salida = {}
    for f in filas:
        salida[f["id"]] = {"id": f["id"], "nombre": f["nombre"], "clase": f["clase"], "modo": f["modo"],
                           "autor": f["autor"], "resumen": resumen_build(f["datos"]), "actualizado": iso(f["actualizado"])}
    return jsonify(salida)


@app.post("/api/foro/tema/<int:tid>/denunciar")
@requiere_escribir
def api_denunciar_tema(u, tid):
    return denunciar(u, "tema", tid, json_body().get("motivo"))


@app.post("/api/foro/mensaje/<int:mid>/denunciar")
@requiere_escribir
def api_denunciar_mensaje(u, mid):
    return denunciar(u, "mensaje", mid, json_body().get("motivo"))


# ---------- chat por salas ----------
# Un solo proceso (gunicorn --workers 1 --threads 8): la memoria evita ir a Neon en cada consulta del chat.
SALAS = ["general", "grupos", "clases", "comercio", "offtopic", "gremio"]
_chat = {"version": defaultdict(int), "visto_bd": 0.0, "ultimos": {}, "limpieza": 0.0}
_presencia = {}
_chat_lock = threading.Lock()
# Caché corta del resultado de acceso a sala gremio (uid → (ts, ok))
_gremio_acceso = {}
GREMIO_CACHE_S = 300       # no martillar NC en cada poll del chat
GREMIO_REVALIDAR_S = 7200  # reconsultar perfil NC cada 2 h


def _revalidar_gremio_usuario(uid):
    """Actualiza ficha.gremio con un GET ligero a NC si la última comprobación es antigua."""
    ahora = time.time()
    filas = db.todos(
        """SELECT id, character_id, server_id, ficha FROM personajes
           WHERE usuario_id = %s ORDER BY
             CASE WHEN lower(coalesce(ficha->>'gremio','')) = %s THEN 0 ELSE 1 END, leido DESC
           LIMIT 5""",
        (uid, GREMIO),
    )
    for p in filas:
        ficha = dict(p["ficha"] or {})
        try:
            ultimo = float(ficha.get("_gremio_check") or 0)
        except (TypeError, ValueError):
            ultimo = 0
        if ultimo and (ahora - ultimo) < GREMIO_REVALIDAR_S:
            continue
        try:
            nombre = juego.leer_gremio(p["character_id"], p["server_id"])
        except juego.JuegoError:
            # Fallo NC: no bloquear acceso por un error puntual; reintentar en ~15 min
            ficha["_gremio_check"] = ahora - GREMIO_REVALIDAR_S + 900
            db.uno("UPDATE personajes SET ficha = %s WHERE id = %s RETURNING id", (Jsonb(ficha), p["id"]))
            continue
        ficha["gremio"] = nombre
        ficha["_gremio_check"] = ahora
        db.uno("UPDATE personajes SET ficha = %s WHERE id = %s RETURNING id", (Jsonb(ficha), p["id"]))


def puede_sala(u, sala):
    if sala != "gremio":
        return True
    if not u:
        return False
    if u["rol"] in ROLES_MOD:
        return True
    ahora = time.time()
    cached = _gremio_acceso.get(u["id"])
    if cached and (ahora - cached[0]) < GREMIO_CACHE_S:
        return cached[1]
    try:
        _revalidar_gremio_usuario(u["id"])
    except Exception:  # noqa: BLE001 — el chat no debe tumbarse por NC
        pass
    ok = bool(db.uno(
        "SELECT 1 AS x FROM personajes WHERE usuario_id = %s AND lower(ficha->>'gremio') = %s LIMIT 1",
        (u["id"], GREMIO),
    ))
    _gremio_acceso[u["id"]] = (ahora, ok)
    if len(_gremio_acceso) > 2000:
        corte = ahora - GREMIO_CACHE_S
        for k, v in list(_gremio_acceso.items()):
            if v[0] < corte:
                _gremio_acceso.pop(k, None)
    return ok


def marcar_presencia(u, sala):
    if u:
        _presencia[u["id"]] = {"t": time.time(), "usuario": u["usuario"], "rol": u["rol"], "sala": sala}


def conectados_chat():
    ahora = time.time()
    return [p for p in _presencia.values() if ahora - p["t"] < 45]


def _fila_chat(f, autores, citas, apuntes):
    m = {"id": f["id"], "texto": f["texto"], "autor": autores.get(f["usuario_id"]), "creado": iso(f["creado"])}
    if f["responde_a"] and f["responde_a"] in citas:
        m["responde"] = citas[f["responde_a"]]
    if f["grupo"]:
        g = dict(f["grupo"])
        g["apuntados"] = apuntes.get(f["id"], [])
        m["grupo"] = g
    return m


def _leer_chat(sala, desde):
    if desde > 0:
        filas = db.todos("""SELECT id, texto, creado, usuario_id, responde_a, grupo FROM chat
                            WHERE sala = %s AND NOT oculto AND id > %s ORDER BY id LIMIT 100""", (sala, desde))
    else:
        filas = db.todos("""SELECT * FROM (SELECT id, texto, creado, usuario_id, responde_a, grupo FROM chat
                              WHERE sala = %s AND NOT oculto ORDER BY id DESC LIMIT 80) x ORDER BY id""", (sala,))
    refs = [f["responde_a"] for f in filas if f["responde_a"]]
    citas = {}
    if refs:
        for c in db.todos("""SELECT c.id, left(c.texto, 120) AS texto, u.usuario FROM chat c
                             JOIN usuarios u ON u.id = c.usuario_id WHERE c.id = ANY(%s) AND NOT c.oculto""", (refs,)):
            citas[c["id"]] = {"id": c["id"], "autor": c["usuario"], "texto": c["texto"]}
    grupos = db.todos("""SELECT a.chat_id, u.usuario FROM apuntados a JOIN usuarios u ON u.id = a.usuario_id
                         JOIN chat c ON c.id = a.chat_id
                         WHERE c.sala = %s AND c.grupo IS NOT NULL AND c.creado > now() - interval '24 hours'
                         ORDER BY u.usuario""", (sala,))
    apuntes = defaultdict(list)
    for g in grupos:
        apuntes[g["chat_id"]].append(g["usuario"])
    autores = perfiles(f["usuario_id"] for f in filas)
    return [_fila_chat(f, autores, citas, apuntes) for f in filas], dict(apuntes)


def _cambio_chat(sala):
    with _chat_lock:
        _chat["version"][sala] += 1


@app.get("/api/chat")
def api_chat():
    sala = request.args.get("sala") or "general"
    if sala not in SALAS:
        return error("no_existe", 404)
    u = usuario_actual()
    if not puede_sala(u, sala):
        return error("sin_permiso", 403)
    ahora = time.time()
    marcar_presencia(u, sala)
    try:
        desde = int(request.args.get("desde") or 0)
        version = int(request.args.get("v") or -1)
    except ValueError:
        desde, version = 0, -1
    gente = sorted(({"usuario": p["usuario"], "rol": p["rol"], "sala": p["sala"]} for p in conectados_chat()),
                   key=lambda p: p["usuario"].lower())
    actual = _chat["version"][sala]
    if desde > 0 and version == actual and ahora - _chat["visto_bd"] < 20:
        return jsonify({"sin_cambios": True, "v": actual, "conectados": gente, "ultimos": _chat["ultimos"]})
    if ahora - _chat["limpieza"] > 3600:
        _chat["limpieza"] = ahora
        db.todos("DELETE FROM chat WHERE creado < now() - interval '14 days' RETURNING id")
    mensajes, grupos = _leer_chat(sala, desde)
    _chat["ultimos"] = {f["sala"]: f["id"] for f in db.todos(
        "SELECT sala, max(id) AS id FROM chat WHERE NOT oculto GROUP BY sala")}
    _chat["visto_bd"] = ahora
    return jsonify({"mensajes": mensajes, "grupos": grupos, "v": actual, "conectados": gente, "ultimos": _chat["ultimos"]})


@app.post("/api/chat")
@requiere_escribir
def api_chat_escribir(u):
    if not limitar("chat:" + str(u["id"]), 15, 60):
        aviso_flood(u)
        return error("demasiados_intentos", 429)
    d = json_body()
    sala = d.get("sala") or "general"
    if sala not in SALAS:
        return error("no_existe", 404)
    if not puede_sala(u, sala):
        return error("sin_permiso", 403)
    grupo = None
    if d.get("grupo"):
        g = d["grupo"] if isinstance(d["grupo"], dict) else {}
        grupo = {"mazmorra": recortar(g.get("mazmorra"), 60), "rol": recortar(g.get("rol"), 40),
                 "hora": recortar(g.get("hora"), 30)}
        try:
            grupo["plazas"] = max(1, min(8, int(g.get("plazas") or 4)))
        except (TypeError, ValueError):
            grupo["plazas"] = 4
        if not grupo["mazmorra"]:
            return error("texto_vacio")
        texto = texto_ok(d.get("texto"), 300, 0) or ""
    else:
        texto = texto_ok(d.get("texto"), 500)
        if not texto:
            return error("texto_vacio")
    comprobar = (texto + " " + (grupo["mazmorra"] if grupo else "")).strip()
    accion, _ = aplicar_bot(u, comprobar, "chat")
    if accion == "bloquear":
        return error("texto_filtrado", 400)
    responde = None
    try:
        responde = int(d.get("responde_a")) if d.get("responde_a") else None
    except (TypeError, ValueError):
        responde = None
    if responde and not db.uno("SELECT id FROM chat WHERE id = %s AND sala = %s", (responde, sala)):
        responde = None
    f = db.uno("""INSERT INTO chat (usuario_id, texto, sala, responde_a, grupo) VALUES (%s, %s, %s, %s, %s)
                  RETURNING id""", (u["id"], texto, sala, responde, Jsonb(grupo) if grupo else None))
    if grupo:
        db.uno("INSERT INTO apuntados (chat_id, usuario_id) VALUES (%s, %s) RETURNING chat_id", (f["id"], u["id"]))
    filtro_o_caso(u, comprobar, "chat", "chat", f["id"], u["id"])
    _cambio_chat(sala)
    return jsonify({"id": f["id"]}), 201


@app.post("/api/chat/<int:cid>/apuntar")
@requiere_escribir
def api_chat_apuntar(u, cid):
    json_body()
    c = db.uno("SELECT id, sala, grupo FROM chat WHERE id = %s AND NOT oculto AND grupo IS NOT NULL", (cid,))
    if not c or not puede_sala(u, c["sala"]):
        return error("no_existe", 404)
    if not db.uno("DELETE FROM apuntados WHERE chat_id = %s AND usuario_id = %s RETURNING chat_id", (cid, u["id"])):
        n = db.uno("SELECT count(*) AS n FROM apuntados WHERE chat_id = %s", (cid,))["n"]
        if n >= int((c["grupo"] or {}).get("plazas") or 4):
            return error("grupo_lleno", 409)
        db.uno("INSERT INTO apuntados (chat_id, usuario_id) VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING chat_id",
               (cid, u["id"]))
    _cambio_chat(c["sala"])
    return jsonify([f["usuario"] for f in db.todos(
        """SELECT u.usuario FROM apuntados a JOIN usuarios u ON u.id = a.usuario_id
           WHERE a.chat_id = %s ORDER BY u.usuario""", (cid,))])


@app.post("/api/chat/<int:cid>/denunciar")
@requiere_escribir
def api_denunciar_chat(u, cid):
    return denunciar(u, "chat", cid, json_body().get("motivo"))


# ---------- noticias oficiales y ajustes ----------
def fila_noticia(f, contenido=False):
    n = {"id": f["id"], "tablon": f["tablon"], "idioma": f["idioma"], "titulo": f["titulo"], "resumen": f["resumen"],
         "imagen": f["imagen"], "texto_en": f["texto_en"], "url": f["url"], "publicado": iso(f["publicado"])}
    if contenido:
        n["contenido"] = f["contenido"]
    return n


@app.get("/api/noticias")
def api_noticias():
    noticias.al_dia()
    req_l = (request.args.get("idioma") or "").lower()
    idioma = req_l if req_l in ("es", "en", "de", "fr", "pt", "ja") else ("es" if req_l == "es" else "en")
    tablon = request.args.get("tablon")
    try:
        limite = max(1, min(40, int(request.args.get("limite") or 24)))
    except ValueError:
        limite = 24
    if tablon in noticias.TABLONES:
        filas = db.todos("""SELECT * FROM noticias WHERE idioma = %s AND tablon = %s
                            ORDER BY publicado DESC LIMIT %s""", (idioma, tablon, limite))
        if not filas and idioma != "en":
            filas = db.todos("""SELECT * FROM noticias WHERE idioma = 'en' AND tablon = %s
                                ORDER BY publicado DESC LIMIT %s""", (tablon, limite))
    else:
        filas = db.todos("SELECT * FROM noticias WHERE idioma = %s ORDER BY publicado DESC LIMIT %s", (idioma, limite))
        if not filas and idioma != "en":
            filas = db.todos("SELECT * FROM noticias WHERE idioma = 'en' ORDER BY publicado DESC LIMIT %s", (limite,))
    return jsonify([fila_noticia(f) for f in filas])


@app.get("/api/noticias/<nid>")
def api_noticia(nid):
    if not re.fullmatch(r"[0-9a-f]{16,40}", nid):
        return error("no_existe", 404)
    f = db.uno("SELECT * FROM noticias WHERE id = %s", (nid,))
    if not f:
        return error("no_existe", 404)
    return jsonify(fila_noticia(f, True))


def ajuste(clave, defecto=None):
    f = db.uno("SELECT valor FROM ajustes WHERE clave = %s", (clave,))
    if not f:
        return defecto
    try:
        return json.loads(f["valor"])
    except ValueError:
        return defecto


_config = {"t": 0, "valor": None}


@app.get("/api/config")
def api_config():
    if time.time() - _config["t"] > 60:
        d = ajuste("discord", {}) or {}
        discord = None
        if d.get("servidor") or d.get("invitacion"):
            discord = {"servidor": d.get("servidor") or "", "invitacion": d.get("invitacion") or ""}
        _config["valor"] = {"discord": discord, "voz": bool(d.get("voz")) and bool(discord)}
        _config["t"] = time.time()
    out = dict(_config["valor"] or {})
    out["turnstile"] = TURNSTILE_SITE or None
    return jsonify(out)


@app.post("/api/panel/discord")
@requiere_rol("superadmin")
def api_panel_discord(u):
    d = json_body()
    servidor = str(d.get("servidor") or "").strip()
    invitacion = str(d.get("invitacion") or "").strip()
    if servidor and not re.fullmatch(r"\d{15,22}", servidor):
        return error("discord_invalido")
    if invitacion and not re.fullmatch(r"https://(discord\.gg|discord\.com/invite)/[A-Za-z0-9-]{2,40}", invitacion):
        return error("discord_invalido")
    valor = json.dumps({"servidor": servidor, "invitacion": invitacion, "voz": bool(d.get("voz"))})
    db.uno("""INSERT INTO ajustes (clave, valor) VALUES ('discord', %s)
              ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor, cambiado = now() RETURNING clave""", (valor,))
    _config["t"] = 0
    return jsonify({"ok": True})


# ---------- panel ----------
def _ocultar_contenido(tipo, oid, oculto=True, motivo=None):
    if tipo == "chat":
        db.uno("UPDATE chat SET oculto = %s, motivo = %s WHERE id = %s RETURNING id", (oculto, motivo, oid))
    elif tipo == "mensaje":
        db.uno("UPDATE mensajes SET oculto = %s, motivo = %s WHERE id = %s RETURNING id", (oculto, motivo, oid))
    elif tipo == "tema":
        db.uno("""UPDATE temas SET oculto = %s, motivo = %s, actualizado = now() WHERE id = %s RETURNING id""",
               (oculto, motivo, oid))
    if oculto and tipo in ("chat", "mensaje", "tema"):
        db.todos("""UPDATE denuncias SET resuelta = TRUE WHERE tipo = %s AND objetivo_id = %s AND NOT resuelta RETURNING id""",
                 (tipo, oid))


def _max_dias_suspension(rol):
    if rol == "moderador":
        return 7
    if rol in ROLES_ADMIN:
        return 30
    return 0


@app.get("/api/panel")
@requiere_rol(*ROLES_MOD)
def api_panel(u):
    return jsonify({
        "rol": u["rol"],
        "kpi": _kpi_casos(),
        "habilidades_nuevas": ajuste("habilidades_nuevas", {}) if u["rol"] in ROLES_ADMIN else {},
        "ultimo_parche": fila_noticia(p) if (p := db.uno(
            "SELECT * FROM noticias WHERE tablon = 'update' AND idioma = 'es' ORDER BY publicado DESC LIMIT 1")) else None,
        "max_dias": _max_dias_suspension(u["rol"]),
        "puede_equipo": u["rol"] in ROLES_ADMIN,
    })


@app.get("/api/panel/resumen")
@requiere_rol("admin", "superadmin")
def api_panel_resumen(u):
    """Cifras y altas. El admin no recibe cuentas de admin ni de superadmin."""
    donde = "rol <> 'sistema'" if u["rol"] == "superadmin" else "rol IN ('usuario', 'moderador')"
    tot = db.uno(f"SELECT count(*) AS n FROM usuarios WHERE {donde}")
    altas = db.uno(
        f"SELECT count(*) AS n FROM usuarios WHERE {donde} AND creado >= now() - interval '7 days'")
    recientes = db.todos(
        f"""SELECT u.id, u.usuario, u.rol, u.creado,
                   (SELECT count(*) FROM builds b WHERE b.usuario_id = u.id AND b.publica) AS builds
            FROM usuarios u WHERE {donde} ORDER BY u.creado DESC LIMIT 20""")
    out = {
        "kpi": _kpi_casos(),
        "cuentas": int(tot["n"] or 0),
        "altas_7d": int(altas["n"] or 0),
        "recientes": [{
            "id": f["id"], "usuario": f["usuario"], "rol": f["rol"], "creado": iso(f["creado"]),
            "builds": int(f["builds"] or 0),
        } for f in recientes],
        "habilidades_nuevas": ajuste("habilidades_nuevas", {}) or {},
        "ultimo_parche": fila_noticia(p) if (p := db.uno(
            "SELECT * FROM noticias WHERE tablon = 'update' AND idioma = 'es' ORDER BY publicado DESC LIMIT 1")) else None,
    }
    if u["rol"] == "superadmin":
        hoy = date.today()
        desde_sem = hoy - timedelta(days=6)
        hoy_f = db.uno(
            "SELECT coalesce(sum(hits), 0) AS hits FROM visitas_dia WHERE dia = %s AND ruta <> %s",
            (hoy, visitas_meta.RUTA_LOGIN),
        )
        sem = db.uno(
            "SELECT coalesce(sum(hits), 0) AS hits FROM visitas_dia WHERE dia >= %s AND ruta <> %s",
            (desde_sem, visitas_meta.RUTA_LOGIN),
        )
        login = db.uno(
            "SELECT coalesce(sum(hits), 0) AS hits FROM visitas_dia WHERE dia = %s AND ruta = %s",
            (hoy, visitas_meta.RUTA_LOGIN),
        )
        out["visitas"] = {
            "hoy": int(hoy_f["hits"] or 0),
            "semana": int(sem["hits"] or 0),
            "login_hoy": int(login["hits"] or 0),
        }
    return jsonify(out)


@app.get("/api/panel/chat")
@requiere_rol(*ROLES_MOD)
def api_panel_chat_lista(u):
    try:
        limite = min(40, max(10, int(request.args.get("limit") or 20)))
    except (TypeError, ValueError):
        limite = 20
    antes = request.args.get("antes")
    antes_id = None
    if antes not in (None, ""):
        try:
            antes_id = int(antes)
        except (TypeError, ValueError):
            return error("dato_invalido")
    sql = """SELECT c.id, c.texto, c.oculto, c.motivo, c.creado, u.usuario AS autor
             FROM chat c JOIN usuarios u ON u.id = c.usuario_id"""
    args = []
    if antes_id:
        sql += " WHERE c.id < %s"
        args.append(antes_id)
    sql += " ORDER BY c.id DESC LIMIT %s"
    args.append(limite + 1)
    filas = db.todos(sql, tuple(args))
    hay_mas = len(filas) > limite
    return jsonify({
        "hay_mas": hay_mas,
        "mensajes": [{
            "id": c["id"], "texto": c["texto"], "oculto": c["oculto"], "motivo": c["motivo"],
            "autor": c["autor"], "creado": iso(c["creado"]),
        } for c in filas[:limite]],
    })


@app.get("/api/panel/casos")
@requiere_rol(*ROLES_MOD)
def api_panel_casos(u):
    origen = (request.args.get("origen") or "").strip().lower()
    sql = """SELECT c.id, c.origen, c.tipo, c.objetivo_id, c.motivo, c.extracto, c.creado, c.autor_id,
                    a.usuario AS autor, d.usuario AS denunciante, r.patron AS regla, r.nota AS regla_nota
             FROM mod_casos c
             LEFT JOIN usuarios a ON a.id = c.autor_id
             LEFT JOIN usuarios d ON d.id = c.denunciante_id
             LEFT JOIN mod_reglas r ON r.id = c.regla_id
             WHERE c.estado = 'pendiente'"""
    args = []
    if origen == "bot":
        sql += " AND c.origen IN ('bot', 'flood')"
    elif origen == "denuncia":
        sql += " AND c.origen = 'denuncia'"
    sql += " ORDER BY c.id DESC LIMIT 60"
    filas = db.todos(sql, tuple(args))
    return jsonify([{
        "id": f["id"], "origen": f["origen"], "tipo": f["tipo"], "objetivo": f["objetivo_id"],
        "motivo": f["motivo"], "extracto": f["extracto"], "creado": iso(f["creado"]),
        "autor": f["autor"], "autor_id": f["autor_id"], "denunciante": f["denunciante"],
        "regla": f["regla_nota"] or f["regla"],
    } for f in filas])


@app.post("/api/panel/casos/<int:cid>")
@requiere_rol(*ROLES_MOD)
def api_panel_caso_resolver(u, cid):
    caso = db.uno("SELECT * FROM mod_casos WHERE id = %s AND estado = 'pendiente'", (cid,))
    if not caso:
        return error("no_existe", 404)
    d = json_body()
    accion = d.get("accion")
    if accion not in ("ocultar", "dejar", "suspender"):
        return error("texto_vacio")
    motivo = recortar(d.get("motivo"), 200) or caso["motivo"] or "moderación"
    if accion == "ocultar" and caso["tipo"] in ("chat", "mensaje", "tema"):
        _ocultar_contenido(caso["tipo"], caso["objetivo_id"], True, motivo)
    elif accion == "suspender":
        autor_id = caso["autor_id"]
        if not autor_id and caso["tipo"] == "usuario":
            autor_id = caso["objetivo_id"]
        if not autor_id:
            return error("no_existe", 404)
        try:
            dias = int(d.get("dias") or 1)
        except (TypeError, ValueError):
            return error("texto_vacio")
        max_d = _max_dias_suspension(u["rol"])
        if dias < 1 or dias > max_d:
            return error("texto_vacio")
        otro = db.uno("SELECT id, rol FROM usuarios WHERE id = %s", (autor_id,))
        if not _puede_suspender(u, otro):
            return error("sin_permiso", 403)
        hasta = datetime.now(timezone.utc) + timedelta(days=dias)
        db.uno("UPDATE usuarios SET expulsado_hasta = %s WHERE id = %s RETURNING id", (hasta, autor_id))
        if caso["tipo"] in ("chat", "mensaje", "tema") and d.get("ocultar", True):
            _ocultar_contenido(caso["tipo"], caso["objetivo_id"], True, motivo)
    db.uno("""UPDATE mod_casos SET estado = 'resuelto', resuelto_por = %s, resuelto_en = now(), accion_final = %s
              WHERE id = %s RETURNING id""", (u["id"], accion, cid))
    if caso["origen"] == "denuncia" and caso["tipo"] in ("chat", "mensaje", "tema"):
        db.todos("""UPDATE denuncias SET resuelta = TRUE WHERE tipo = %s AND objetivo_id = %s AND NOT resuelta RETURNING id""",
                 (caso["tipo"], caso["objetivo_id"]))
    return jsonify({"ok": True})


@app.post("/api/panel/temas/<int:tid>")
@requiere_rol(*ROLES_MOD)
def api_panel_tema(u, tid):
    t = db.uno("SELECT id FROM temas WHERE id = %s", (tid,))
    if not t:
        return error("no_existe", 404)
    d = json_body()
    cerrado = bool(d.get("cerrado"))
    oculto = bool(d.get("oculto"))
    motivo = recortar(d.get("motivo"), 200) or None
    fijado = bool(d.get("fijado")) if u["rol"] in ROLES_ADMIN else None
    if fijado is None:
        db.uno("""UPDATE temas SET cerrado = %s, oculto = %s, motivo = %s, actualizado = now()
                  WHERE id = %s RETURNING id""", (cerrado, oculto, motivo, tid))
    else:
        db.uno("""UPDATE temas SET cerrado = %s, oculto = %s, motivo = %s, fijado = %s, actualizado = now()
                  WHERE id = %s RETURNING id""", (cerrado, oculto, motivo, fijado, tid))
    if oculto:
        _ocultar_contenido("tema", tid, True, motivo)
        db.todos("""UPDATE mod_casos SET estado = 'resuelto', resuelto_por = %s, resuelto_en = now(), accion_final = 'ocultar'
                    WHERE estado = 'pendiente' AND tipo = 'tema' AND objetivo_id = %s RETURNING id""", (u["id"], tid))
    return jsonify({"ok": True})


@app.post("/api/panel/mensajes/<int:mid>")
@requiere_rol(*ROLES_MOD)
def api_panel_mensaje(u, mid):
    if not db.uno("SELECT id FROM mensajes WHERE id = %s", (mid,)):
        return error("no_existe", 404)
    d = json_body()
    oculto = bool(d.get("oculto", True))
    motivo = recortar(d.get("motivo"), 200) or None
    _ocultar_contenido("mensaje", mid, oculto, motivo)
    if oculto:
        db.todos("""UPDATE mod_casos SET estado = 'resuelto', resuelto_por = %s, resuelto_en = now(), accion_final = 'ocultar'
                    WHERE estado = 'pendiente' AND tipo = 'mensaje' AND objetivo_id = %s RETURNING id""", (u["id"], mid))
    return jsonify({"ok": True})


@app.post("/api/panel/chat/<int:cid>")
@requiere_rol(*ROLES_MOD)
def api_panel_chat(u, cid):
    if not db.uno("SELECT id FROM chat WHERE id = %s", (cid,)):
        return error("no_existe", 404)
    d = json_body()
    oculto = bool(d.get("oculto", True))
    motivo = recortar(d.get("motivo"), 200) or None
    _ocultar_contenido("chat", cid, oculto, motivo)
    if oculto:
        db.todos("""UPDATE mod_casos SET estado = 'resuelto', resuelto_por = %s, resuelto_en = now(), accion_final = 'ocultar'
                    WHERE estado = 'pendiente' AND tipo = 'chat' AND objetivo_id = %s RETURNING id""", (u["id"], cid))
    return jsonify({"ok": True})


@app.post("/api/panel/suspender/<int:uid>")
@requiere_rol(*ROLES_MOD)
def api_panel_suspender(u, uid):
    otro = db.uno("SELECT id, rol FROM usuarios WHERE id = %s", (uid,))
    if not _puede_suspender(u, otro):
        return error("sin_permiso", 403)
    try:
        dias = int(json_body().get("dias") or 0)
    except (TypeError, ValueError):
        return error("texto_vacio")
    max_d = _max_dias_suspension(u["rol"])
    if dias < 0 or dias > max_d:
        return error("texto_vacio")
    hasta = None if dias == 0 else datetime.now(timezone.utc) + timedelta(days=dias)
    db.uno("UPDATE usuarios SET expulsado_hasta = %s WHERE id = %s RETURNING id", (hasta, uid))
    return jsonify({"ok": True})


_SEL_USUARIO = """SELECT u.id, u.usuario, u.rol, u.creado, u.expulsado_hasta,
    (SELECT count(*) FROM builds b WHERE b.usuario_id = u.id AND b.publica) AS builds
    FROM usuarios u """


def _usuario_equipo(actor, f):
    roles_ok = _roles_asignables_por(actor["rol"])
    editable = (
        f["id"] != actor["id"]
        and f["rol"] not in ("sistema", "superadmin")
        and _rango_rol(f["rol"]) < _rango_rol(actor["rol"])
        and bool(roles_ok)
    )
    return {
        "id": f["id"], "usuario": f["usuario"], "rol": f["rol"], "creado": iso(f["creado"]),
        "expulsado_hasta": iso(f["expulsado_hasta"]), "builds": int(f["builds"] or 0),
        "propio": f["id"] == actor["id"], "editable": editable,
        "roles": sorted(roles_ok, key=lambda r: _rango_rol(r)) if editable else [],
        "puede_borrar": actor["rol"] == "superadmin" and editable,
        "puede_suspender": _puede_suspender(actor, f),
    }


def _lista_equipo(actor, q, vista=None):
    """Staff, altas recientes o búsqueda. Admin no ve admins ni superadmins."""
    q = (q or "").strip()[:40]
    vista = (vista or "").strip().lower()
    if vista not in ("staff", "recientes", "buscar"):
        vista = "buscar" if len(q) >= 2 else "staff"
    if vista == "buscar":
        if len(q) < 2:
            return []
        if actor["rol"] == "superadmin":
            filas = db.todos(
                _SEL_USUARIO + """WHERE u.rol <> 'sistema' AND u.usuario ILIKE %s
                   ORDER BY CASE u.rol WHEN 'superadmin' THEN 0 WHEN 'admin' THEN 1
                            WHEN 'moderador' THEN 2 ELSE 3 END, lower(u.usuario)
                   LIMIT 40""",
                (f"%{q}%",),
            )
        else:
            filas = db.todos(
                _SEL_USUARIO + """WHERE u.rol IN ('usuario', 'moderador') AND u.usuario ILIKE %s
                   ORDER BY CASE u.rol WHEN 'moderador' THEN 0 ELSE 1 END, lower(u.usuario)
                   LIMIT 40""",
                (f"%{q}%",),
            )
    elif vista == "recientes":
        where = "u.rol <> 'sistema'" if actor["rol"] == "superadmin" else "u.rol IN ('usuario', 'moderador')"
        filas = db.todos(_SEL_USUARIO + "WHERE " + where + " ORDER BY u.creado DESC LIMIT 30")
    elif actor["rol"] == "superadmin":
        filas = db.todos(
            _SEL_USUARIO + """WHERE u.rol IN ('superadmin', 'admin', 'moderador')
               ORDER BY CASE u.rol WHEN 'superadmin' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, lower(u.usuario)"""
        )
    else:
        filas = db.todos(_SEL_USUARIO + "WHERE u.rol = 'moderador' ORDER BY lower(u.usuario)")
    return [_usuario_equipo(actor, f) for f in filas]


def _equipo_json(u):
    return {
        "rol": u["rol"],
        "roles": sorted(_roles_asignables_por(u["rol"]), key=lambda r: _rango_rol(r)),
        "max_dias": _max_dias_suspension(u["rol"]),
        "usuarios": _lista_equipo(u, request.args.get("q"), request.args.get("vista")),
    }


def _kpi_casos():
    contadores = db.uno("""SELECT
        count(*) FILTER (WHERE origen IN ('bot', 'flood')) AS bot,
        count(*) FILTER (WHERE origen = 'denuncia') AS denuncias,
        count(*) AS total
        FROM mod_casos WHERE estado = 'pendiente'""")
    return {
        "bot": int(contadores["bot"] or 0),
        "denuncias": int(contadores["denuncias"] or 0),
        "total": int(contadores["total"] or 0),
    }


@app.get("/api/panel/equipo")
@requiere_rol("admin", "superadmin")
def api_panel_equipo(u):
    """Equipo para admin (solo mods y miembros) o super si entra por aquí."""
    return jsonify(_equipo_json(u))


@app.post("/api/panel/equipo/<int:uid>")
@requiere_rol("admin", "superadmin")
def api_panel_equipo_guardar(u, uid):
    otro = db.uno("SELECT id, rol FROM usuarios WHERE id = %s", (uid,))
    d = json_body()
    rol = d.get("rol", otro["rol"] if otro else None)
    if not _puede_cambiar_rol(u, otro, rol):
        return error("sin_permiso", 403)
    dias = d.get("dias")
    max_d = _max_dias_suspension(u["rol"])
    if dias is None:
        hasta = None if "dias" in d else db.uno(
            "SELECT expulsado_hasta FROM usuarios WHERE id = %s", (uid,))["expulsado_hasta"]
    else:
        try:
            dias = int(dias)
        except (TypeError, ValueError):
            return error("texto_vacio")
        if dias < 0 or dias > max_d:
            return error("texto_vacio")
        hasta = None if dias == 0 else datetime.now(timezone.utc) + timedelta(days=dias)
    db.uno("UPDATE usuarios SET rol = %s, expulsado_hasta = %s WHERE id = %s RETURNING id", (rol, hasta, uid))
    return jsonify({"ok": True})


@app.get("/api/super")
@requiere_rol("superadmin")
def api_super(u):
    return jsonify({
        "discord": ajuste("discord", {}) or {},
        "reglas": [{
            "id": r["id"], "patron": r["patron"], "accion": r["accion"], "ambito": r["ambito"],
            "activa": r["activa"], "nota": r["nota"],
        } for r in db.todos("SELECT * FROM mod_reglas ORDER BY id")],
    })


@app.get("/api/super/visitas")
@requiere_rol("superadmin")
def api_super_visitas(u):
    try:
        dias = min(90, max(7, int(request.args.get("dias") or 30)))
    except (TypeError, ValueError):
        dias = 30
    desde = date.today() - timedelta(days=dias - 1)
    hoy = date.today()
    login = visitas_meta.RUTA_LOGIN

    def suma(extra, params):
        fila = db.uno(
            "SELECT coalesce(sum(hits), 0) AS hits, coalesce(sum(unicos), 0) AS unicos FROM visitas_dia WHERE " + extra,
            params,
        )
        return {"hits": int(fila["hits"]), "unicos": int(fila["unicos"])}

    total = suma("ruta <> %s", (login,))
    hoy_f = suma("dia = %s AND ruta <> %s", (hoy, login))
    semana = suma("dia >= %s AND ruta <> %s", (hoy - timedelta(days=6), login))
    login_total = suma("ruta = %s", (login,))
    login_hoy = suma("dia = %s AND ruta = %s", (hoy, login))
    login_semana = suma("dia >= %s AND ruta = %s", (hoy - timedelta(days=6), login))
    por_dia = db.todos(
        """SELECT dia::text AS dia, sum(hits)::int AS hits, sum(unicos)::int AS unicos
           FROM visitas_dia WHERE dia >= %s AND ruta <> %s GROUP BY dia ORDER BY dia""",
        (desde, login),
    )
    por_dia_login = db.todos(
        """SELECT dia::text AS dia, sum(hits)::int AS hits, sum(unicos)::int AS unicos
           FROM visitas_dia WHERE dia >= %s AND ruta = %s GROUP BY dia ORDER BY dia""",
        (desde, login),
    )
    por_ruta = db.todos(
        """SELECT ruta, sum(hits)::int AS hits, sum(unicos)::int AS unicos
           FROM visitas_dia WHERE dia >= %s AND ruta <> %s
           GROUP BY ruta ORDER BY hits DESC LIMIT 12""",
        (desde, login),
    )
    def por_origen(ambito):
        return db.todos(
            """SELECT origen, sum(hits)::int AS hits, sum(unicos)::int AS unicos
               FROM visitas_origen WHERE dia >= %s AND ambito = %s
               GROUP BY origen ORDER BY hits DESC LIMIT 8""",
            (desde, ambito),
        )

    def por_cliente(ambito):
        return db.todos(
            """SELECT navegador,
                      sum(hits)::int AS hits,
                      sum(unicos)::int AS unicos,
                      coalesce(sum(hits) FILTER (WHERE dispositivo = 'movil'), 0)::int AS movil
               FROM visitas_cliente WHERE dia >= %s AND ambito = %s
               GROUP BY navegador ORDER BY hits DESC""",
            (desde, ambito),
        )

    def por_pais(ambito):
        return db.todos(
            """SELECT pais, sum(hits)::int AS hits, sum(unicos)::int AS unicos
               FROM visitas_pais WHERE dia >= %s AND ambito = %s
               GROUP BY pais ORDER BY hits DESC LIMIT 12""",
            (desde, ambito),
        )

    origen = por_origen("contenido")
    cliente = por_cliente("contenido")
    origen_login = por_origen("login")
    cliente_login = por_cliente("login")
    return jsonify({
        "dias": dias,
        "total": total,
        "hoy": hoy_f,
        "semana": semana,
        "login": {
            "hits": login_total["hits"],
            "hoy": login_hoy["hits"],
            "semana": login_semana["hits"],
        },
        "hoy_dia": hoy.isoformat(),
        "por_dia": por_dia,
        "por_dia_login": por_dia_login,
        "por_ruta": por_ruta,
        "origen": origen,
        "origen_top": origen[0]["origen"] if origen else "",
        "cliente": cliente,
        "origen_login": origen_login,
        "origen_login_top": origen_login[0]["origen"] if origen_login else "",
        "cliente_login": cliente_login,
        "pais": por_pais("contenido"),
        "pais_login": por_pais("login"),
    })


@app.get("/api/super/usuarios")
@requiere_rol("superadmin")
def api_super_usuarios(u):
    return jsonify(_equipo_json(u))


@app.post("/api/super/usuarios/<int:uid>")
@requiere_rol("superadmin")
def api_super_usuario(u, uid):
    otro = db.uno("SELECT id, rol FROM usuarios WHERE id = %s", (uid,))
    d = json_body()
    rol = d.get("rol", otro["rol"] if otro else None)
    if not _puede_cambiar_rol(u, otro, rol):
        return error("sin_permiso", 403)
    dias = d.get("dias")
    max_d = _max_dias_suspension(u["rol"])
    if dias is None:
        hasta = None if "dias" in d else db.uno(
            "SELECT expulsado_hasta FROM usuarios WHERE id = %s", (uid,))["expulsado_hasta"]
    else:
        try:
            dias = int(dias)
        except (TypeError, ValueError):
            return error("texto_vacio")
        if dias < 0 or dias > max_d:
            return error("texto_vacio")
        hasta = None if dias == 0 else datetime.now(timezone.utc) + timedelta(days=dias)
    db.uno("UPDATE usuarios SET rol = %s, expulsado_hasta = %s WHERE id = %s RETURNING id", (rol, hasta, uid))
    return jsonify({"ok": True})


@app.post("/api/super/usuarios/<int:uid>/borrar")
@requiere_rol("superadmin")
def api_super_borrar_usuario(u, uid):
    """Borrar cuenta ajena (solo superadmin). No toca superadmins ni a uno mismo."""
    otro = db.uno("SELECT id, usuario, rol FROM usuarios WHERE id = %s", (uid,))
    if not otro or otro["id"] == u["id"] or otro["rol"] in ("sistema", "superadmin"):
        return error("sin_permiso", 403)
    if str(otro["usuario"]).lower() in ("admin", "orden celeste", "cuenta eliminada"):
        return error("cuenta_protegida", 403)
    conf = str(json_body().get("confirmacion") or "").strip().upper()
    if conf not in ("BORRAR", "DELETE"):
        return error("confirmacion_borrar")
    if not _borrar_usuario_datos(uid):
        return error("no_existe", 404)
    return jsonify({"ok": True})


@app.get("/api/super/foro/categorias")
@requiere_rol("superadmin")
def api_super_foro_cats(u):
    filas = db.todos("""SELECT c.*,
        (SELECT count(*) FROM temas t WHERE t.categoria = c.id AND NOT t.oculto) AS n_temas
        FROM categorias_foro c ORDER BY c.orden, c.id""")
    out = []
    for c in filas:
        item = _cat_publico(c, u, "es")
        item["temas"] = int(c["n_temas"] or 0)
        out.append(item)
    return jsonify(out)


@app.post("/api/super/foro/categorias")
@requiere_rol("superadmin")
def api_super_foro_cat_crear(u):
    d = json_body()
    cid = str(d.get("id") or "").strip().lower()
    if not CAT_ID_RE.match(cid):
        return error("dato_invalido")
    if db.uno("SELECT id FROM categorias_foro WHERE id = %s", (cid,)):
        return error("cat_existe", 409)
    escribir = d.get("escribir") if d.get("escribir") in ESCRIBIR_FORO else "todos"
    try:
        orden = int(d.get("orden") or 99)
    except (TypeError, ValueError):
        orden = 99
    nombre_es = recortar(d.get("nombre_es") or d.get("nombre"), 60) or cid
    nombre_en = recortar(d.get("nombre_en") or nombre_es, 60) or nombre_es
    desc_es = recortar(d.get("desc_es") or d.get("desc"), 200) or ""
    desc_en = recortar(d.get("desc_en") or desc_es, 200) or ""
    icono = recortar(d.get("icono"), 8) or "📌"
    db.uno("""INSERT INTO categorias_foro
              (id, orden, nombre_es, nombre_en, desc_es, desc_en, escribir, activa, icono)
              VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
           (cid, orden, nombre_es, nombre_en, desc_es, desc_en, escribir, bool(d.get("activa", True)), icono))
    return jsonify({"id": cid}), 201


@app.post("/api/super/foro/categorias/<cid>")
@requiere_rol("superadmin")
def api_super_foro_cat_editar(u, cid):
    cat = _categoria_foro(cid, solo_activa=False)
    if not cat:
        return error("no_existe", 404)
    d = json_body()
    campos, args = [], []
    if "nombre_es" in d or "nombre" in d:
        campos.append("nombre_es = %s")
        args.append(recortar(d.get("nombre_es") or d.get("nombre"), 60) or cat["id"])
    if "nombre_en" in d:
        campos.append("nombre_en = %s")
        args.append(recortar(d.get("nombre_en"), 60) or cat.get("nombre_es") or cat["id"])
    if "desc_es" in d or "desc" in d:
        campos.append("desc_es = %s")
        args.append(recortar(d.get("desc_es") or d.get("desc"), 200) or "")
    if "desc_en" in d:
        campos.append("desc_en = %s")
        args.append(recortar(d.get("desc_en"), 200) or "")
    if "escribir" in d:
        if d["escribir"] not in ESCRIBIR_FORO:
            return error("dato_invalido")
        campos.append("escribir = %s")
        args.append(d["escribir"])
    if "activa" in d:
        campos.append("activa = %s")
        args.append(bool(d.get("activa")))
    if "icono" in d:
        campos.append("icono = %s")
        args.append(recortar(d.get("icono"), 8) or "📌")
    if "orden" in d:
        try:
            orden = int(d.get("orden"))
        except (TypeError, ValueError):
            return error("dato_invalido")
        campos.append("orden = %s")
        args.append(orden)
    if not campos:
        return error("texto_vacio")
    args.append(cid)
    db.uno(f"UPDATE categorias_foro SET {', '.join(campos)} WHERE id = %s RETURNING id", tuple(args))
    return jsonify({"ok": True})


@app.post("/api/super/reglas")
@requiere_rol("superadmin")
def api_super_regla_crear(u):
    d = json_body()
    patron = recortar(d.get("patron"), 80)
    if len(patron) < 2:
        return error("texto_vacio")
    accion = d.get("accion") if d.get("accion") in ("bloquear", "revisar") else "revisar"
    ambito = d.get("ambito") if d.get("ambito") in ("chat", "foro", "ambos") else "ambos"
    nota = recortar(d.get("nota"), 40) or ""
    f = db.uno("""INSERT INTO mod_reglas (patron, accion, ambito, activa, nota) VALUES (%s, %s, %s, %s, %s)
                  RETURNING id""", (patron, accion, ambito, bool(d.get("activa", True)), nota))
    invalidar_reglas_bot()
    return jsonify({"id": f["id"]}), 201


@app.post("/api/super/reglas/<int:rid>")
@requiere_rol("superadmin")
def api_super_regla_editar(u, rid):
    if not db.uno("SELECT id FROM mod_reglas WHERE id = %s", (rid,)):
        return error("no_existe", 404)
    d = json_body()
    campos, args = [], []
    if "patron" in d:
        patron = recortar(d.get("patron"), 80)
        if len(patron) < 2:
            return error("texto_vacio")
        campos.append("patron = %s"); args.append(patron)
    if "accion" in d:
        if d["accion"] not in ("bloquear", "revisar"):
            return error("texto_vacio")
        campos.append("accion = %s"); args.append(d["accion"])
    if "ambito" in d:
        if d["ambito"] not in ("chat", "foro", "ambos"):
            return error("texto_vacio")
        campos.append("ambito = %s"); args.append(d["ambito"])
    if "nota" in d:
        campos.append("nota = %s"); args.append(recortar(d.get("nota"), 40) or "")
    if "activa" in d:
        campos.append("activa = %s"); args.append(bool(d.get("activa")))
    if not campos:
        return error("texto_vacio")
    args.append(rid)
    db.uno(f"UPDATE mod_reglas SET {', '.join(campos)} WHERE id = %s RETURNING id", tuple(args))
    invalidar_reglas_bot()
    return jsonify({"ok": True})


@app.post("/api/super/reglas/<int:rid>/borrar")
@requiere_rol("superadmin")
def api_super_regla_borrar(u, rid):
    if not db.uno("DELETE FROM mod_reglas WHERE id = %s RETURNING id", (rid,)):
        return error("no_existe", 404)
    invalidar_reglas_bot()
    return jsonify({"ok": True})


# ---------- páginas y estáticos ----------
_TEXTOS_UI = None
_PACKS_UI = {}
_PACKS_JS = {}


def _textos_ui():
    """Lee el objeto TEXTOS de js/i18n.js (claves de idioma sin comillas)."""
    global _TEXTOS_UI
    if _TEXTOS_UI is not None:
        return _TEXTOS_UI
    src = (RAIZ / "js" / "i18n.js").read_text(encoding="utf-8")
    mark = "var TEXTOS = "
    start = src.find(mark)
    i = src.find("{", start)
    depth = 0
    quote = None
    esc = False
    j = i
    while j < len(src):
        c = src[j]
        if quote:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == quote:
                quote = None
        else:
            if c in "\"'":
                quote = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
        j += 1
    chunk = re.sub(r"/\*[\s\S]*?\*/", "", src[i:j])
    chunk = re.sub(
        r"(?<=[{,])\s*(es|en|fr|de|pt|ru|ko|ja)\s*:",
        lambda m: f' "{m.group(1)}":',
        chunk,
    )
    try:
        data = json.loads(chunk)
    except json.JSONDecodeError:
        data = {}
    _TEXTOS_UI = data if isinstance(data, dict) else {}
    return _TEXTOS_UI


def _pack_ui(lang):
    """Diccionario plano de un idioma, a partir de js/i18n.js."""
    lang = lang if lang in ("es", "en", "fr", "de", "pt", "ru", "ko", "ja") else "es"
    pack = _PACKS_UI.get(lang)
    if pack is None:
        pack = {}
        for clave, valor in _textos_ui().items():
            if isinstance(valor, dict):
                pack[clave] = valor.get(lang) or valor.get("es") or ""
            elif valor is None:
                pack[clave] = ""
            else:
                pack[clave] = str(valor)
        _PACKS_UI[lang] = pack
    return pack


def _pack_js(lang):
    """`var TEXTOS=...` de un idioma. No se versiona: GitGuardian lee las etiquetas como secretos."""
    lang = lang if lang in ("es", "en", "fr", "de", "pt", "ru", "ko", "ja") else "es"
    cuerpo = _PACKS_JS.get(lang)
    if cuerpo is None:
        lineas = [
            json.dumps(k, ensure_ascii=False) + ":" + json.dumps(v, ensure_ascii=False)
            for k, v in _pack_ui(lang).items()
        ]
        cuerpo = "var TEXTOS={\n" + ",\n".join(lineas) + "\n};\n"
        _PACKS_JS[lang] = cuerpo
    return cuerpo


def _rellenar_data_t(html, lang):
    """Mete el texto del idioma en el HTML para que los enlaces tengan nombre sin JS."""
    pack = _pack_ui(lang)
    if not pack or not html:
        return html

    def sub(m):
        tag, attrs, inner = m.group(1), m.group(2), m.group(3)
        if "<" in inner:
            return m.group(0)
        km = re.search(r'\bdata-t="([^"]+)"', attrs)
        if not km:
            return m.group(0)
        txt = pack.get(km.group(1))
        if not txt:
            return m.group(0)
        return f"<{tag}{attrs}>{html_lib.escape(str(txt))}</{tag}>"

    return re.sub(
        r"<(span|a|b|small|h[12]|p|button)(\s[^>]*\bdata-t=\"[^\"]+\"[^>]*)>(.*?)</\1>",
        sub,
        html,
        flags=re.S,
    )


def _hero_por_idioma(html, lang):
    """El banner en inglés solo existe como hero-en; el resto de idiomas usa el de español."""
    if lang == "en" and html:
        return html.replace("aion2/hero-es", "aion2/hero-en")
    return html


def _inyectar_faq_home(html, lang):
    """FAQ visible + FAQPage en la home (lo que se indexa)."""
    html = _hero_por_idioma(_rellenar_data_t(html, lang), lang)
    pack = _pack_ui(lang)
    titulo = pack.get("seo.home.title") or "Aion 2 Forge · Espía Builds, mapa de drops y encargos"
    desc = pack.get("seo.home.desc") or (
        "Espía de builds, mapa de drops, encargos del Abismo y líneas de equipo de AION 2. "
        "Timers, base de datos y tops de la comunidad."
    )
    # El FAQ sigue en la home como bloque, pero el title y la description son los de la portada.
    can = seo.url_pagina("", None if lang == "es" else lang)
    items = seo.faq_items()
    # Inyectar schema FAQPage (además del head social)
    ld = seo.json_ld_faq(lang)
    ld["url"] = can
    blob = json.dumps(ld, ensure_ascii=False, separators=(",", ":"))
    if "FAQPage" not in html:
        html = html.replace(
            "</head>",
            f'<script type="application/ld+json">{blob}</script>\n</head>',
            1,
        )
    if items and 'id="faq-lista"' in html:
        bloques = []
        for it in items[:6]:
            q = (it.get("q") or {}).get(lang) or (it.get("q") or {}).get("en") or (it.get("q") or {}).get("es") or ""
            a = (it.get("a") or {}).get(lang) or (it.get("a") or {}).get("en") or (it.get("a") or {}).get("es") or ""
            if not q or not a:
                continue
            bloques.append(
                f'<details class="faq-item" id="faq-{html_lib.escape(str(it.get("id") or ""), quote=True)}" open>'
                f"<summary>{html_lib.escape(q)}</summary>"
                f'<div class="faq-a"><p>{html_lib.escape(a)}</p></div></details>'
            )
        if bloques:
            html = re.sub(
                r'<div class="faq-lista" id="faq-lista"></div>',
                f'<div class="faq-lista" id="faq-lista">{"".join(bloques)}</div>',
                html,
                count=1,
            )
    # Canonical / hreflang / OG del idioma
    html = seo.inyectar_head(
        html,
        titulo=titulo,
        descripcion=desc,
        canonical=can,
        lang=lang,
    )
    return html


def _datos_respuesta(fn):
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "?").split(",")[0].strip()
    if not limitar("datos:" + ip, maximo=90, ventana=60):
        return error("demasiados_intentos", 429)
    try:
        cuerpo = fn()
    except datos_cliente.DatosError as exc:
        return error(exc.codigo, exc.http)
    resp = jsonify(cuerpo)
    resp.headers["Cache-Control"] = "public, max-age=300"
    return resp


@app.get("/api/datos/buscar")
def api_datos_buscar():
    return _datos_respuesta(lambda: datos_cliente.buscar(
        request.args.get("q") or "",
        request.args.get("tipo") or "todo",
        lang=request.args.get("lang") or "es",
    ))


@app.get("/api/datos/ficha")
def api_datos_ficha():
    return _datos_respuesta(lambda: datos_cliente.ficha(
        request.args.get("href") or "",
        request.args.get("lang") or "es",
    ))


@app.get("/api/datos/progresion")
def api_datos_progresion():
    return _datos_respuesta(lambda: datos_cliente.progresion(
        request.args.get("href") or "",
        lang=request.args.get("lang") or "es",
    ))


@app.get("/api/datos/receta")
def api_datos_receta():
    return _datos_respuesta(lambda: datos_cliente.receta(
        request.args.get("item") or "",
        request.args.get("n") or "1",
        lang=request.args.get("lang") or "es",
    ))


@app.get("/api/datos/mejora")
def api_datos_mejora():
    return _datos_respuesta(lambda: datos_cliente.mejora(
        request.args.get("item") or "",
        request.args.get("desde") or "0",
        request.args.get("hasta") or "15",
        lang=request.args.get("lang") or "es",
    ))


@app.get("/api/datos/cubos")
def api_datos_cubos():
    return _datos_respuesta(datos_cliente.cubos)


@app.get("/api/datos/bonos")
def api_datos_bonos():
    return _datos_respuesta(lambda: datos_cliente.bonos_mejora(
        request.args.get("href") or "",
        request.args.get("lang") or "es",
    ))


@app.get("/api/mascota/<int:pet_id>/modelo.glb")
def api_mascota_modelo(pet_id):
    """Montura 3D de una mascota."""
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "?").split(",")[0].strip()
    if not limitar("modelo:" + ip, maximo=40, ventana=60):
        return error("demasiados_intentos", 429)
    try:
        data = datos_cliente.modelo_glb(pet_id)
    except datos_cliente.DatosError as exc:
        return error(exc.codigo, exc.http)
    resp = app.response_class(data, mimetype="model/gltf-binary")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.get("/")
def inicio():
    lang = _lang_req()
    html = _inyectar_faq_home(_leer_html("index.html"), lang)
    verif = seo.metas_verificacion_buscadores()
    if verif:
        ancla = '<meta name="google-site-verification"'
        pos = html.find(ancla)
        fin = html.find(">", pos) if pos != -1 else -1
        if fin != -1:
            html = html[:fin + 1] + "\n" + verif + html[fin + 1:]
        else:
            html = html.replace("</head>", verif + "\n</head>", 1)
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@app.get("/index.html")
def inicio_legacy():
    params = request.args.to_dict(flat=False)
    lang = _lang_req()
    if lang == "es":
        params.pop("lang", None)
    else:
        params["lang"] = [lang]
    query = urllib.parse.urlencode(params, doseq=True)
    return redirect("/" + (f"?{query}" if query else ""), code=301)


@app.get("/robots.txt")
def robots_txt():
    return send_from_directory(RAIZ, "robots.txt", mimetype="text/plain")


@app.get("/llms.txt")
def llms_txt():
    """Información del sitio para LLMs / agentes IA (spec llmstxt.org)."""
    return send_from_directory(RAIZ, "llms.txt", mimetype="text/plain; charset=utf-8")


@app.get("/site.webmanifest")
@app.get("/site-es.webmanifest")
@app.get("/site-en.webmanifest")
def site_webmanifest():
    nombre = (request.path or "/site.webmanifest").rsplit("/", 1)[-1]
    if nombre not in ("site.webmanifest", "site-es.webmanifest", "site-en.webmanifest"):
        abort(404)
    return send_from_directory(RAIZ, nombre, mimetype="application/manifest+json")


_MARCA_SITEMAP = "<!-- dinamico: builds y noticias -->"


@app.get("/favicon.ico")
def favicon_ico():
    """Los navegadores piden /favicon.ico. El icono del sitio es el SVG."""
    resp = send_from_directory(RAIZ / "img", "aion-2-forge-emblema.svg", max_age=86400)
    resp.headers["Content-Type"] = "image/svg+xml"
    return resp


@app.get("/<clave>.txt")
def indexnow_clave_txt(clave):
    """Fichero de clave IndexNow. 404 si no hay INDEXNOW_KEY o no coincide."""
    esperada = indexnow.clave()
    if not esperada or len(clave) != len(esperada) or not secrets.compare_digest(clave, esperada):
        abort(404)
    return app.response_class(esperada + "\n", mimetype="text/plain; charset=utf-8")


@app.get("/sitemap.xml")
def sitemap_xml():
    """Sitemap estático (es+en) más builds públicas y noticias, hasta TOPE_SITEMAP.

    El bloque dinámico entra antes de las mascotas (marcador del generador).
    """
    base = (RAIZ / "sitemap.xml").read_text(encoding="utf-8")
    if "</urlset>" in base:
        base = base.rsplit("</urlset>", 1)[0]
    candidatos = [
        ("tops-corea.html", seo.entradas_ranking_regional("tops-corea.html")),
        ("tops-taiwan.html", seo.entradas_ranking_regional("tops-taiwan.html")),
        ("region=kr", seo.entradas_ranking_regional("espia.html", region="kr")),
        ("region=tw", seo.entradas_ranking_regional("espia.html", region="tw")),
    ]
    regionales = "\n".join(bloque for marca, bloque in candidatos if marca not in base)
    usadas = base.count("<url>") + regionales.count("<url>")
    cupo = max(0, seo.TOPE_SITEMAP - usadas)
    try:
        dinamico = seo.entradas_dinamicas(db, cupo=cupo)
    except Exception:  # noqa: BLE001
        dinamico = "  <!-- dinamico no disponible -->"
    extra = "\n".join(parte for parte in (regionales, dinamico) if parte and parte.strip())
    if _MARCA_SITEMAP in base:
        pre, post = base.split(_MARCA_SITEMAP, 1)
        medio = ("\n" + extra + "\n") if extra else "\n"
        cuerpo = pre.rstrip() + medio + post.lstrip()
    else:
        cuerpo = base.rstrip() + ("\n" + extra if extra else "")
    cuerpo = cuerpo.rstrip() + "\n</urlset>\n"
    return app.response_class(cuerpo, mimetype="application/xml; charset=utf-8")


def _lang_req():
    """Idioma de la URL. Sin parámetro, español. No mira Accept-Language."""
    l = (request.args.get("lang") or "").lower()
    return l if l in ("es", "en", "fr", "de", "pt", "ru", "ko", "ja") else "es"


def _href(path, lang, **params):
    """Enlace interno. El español no lleva lang=es."""
    pares = [(k, v) for k, v in params.items() if v is not None and v != ""]
    if lang and lang != "es":
        pares.append(("lang", lang))
    qs = urllib.parse.urlencode(pares)
    return path + (f"?{qs}" if qs else "")


def _ranking_regional_html(region, espia=False):
    tops_regionales.al_dia(db)
    muestra = tops_regionales.instantanea(region, db)
    html = tops_regionales.pagina(region, _lang_req(), request.args, muestra, espia=espia)
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@app.get("/tops-corea.html")
def tops_corea_html():
    return _ranking_regional_html("kr")


@app.get("/tops-taiwan.html")
def tops_taiwan_html():
    return _ranking_regional_html("tw")


def _leer_html(nombre):
    """Lee HTML del repo tolerando Latin-1 residual (p. ej. ·) sin tumbar la ruta SSR."""
    raw = (RAIZ / nombre).read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


@lru_cache(maxsize=1)
def _mascotas_por_id():
    catalogo = json.loads((RAIZ / "data" / "mascotas.json").read_text(encoding="utf-8"))
    return {ficha["id"]: ficha for ficha in catalogo["mascotas"]}


@app.get("/mascotas.html")
def mascotas_html_seo():
    lang = _lang_req()
    pack = _pack_ui(lang)
    titulo = f'{pack["nav.mascotas"]} · AION 2 · Aion 2 Forge'
    descripcion = pack["mascotas.seo.desc"]
    familias = defaultdict(list)
    for pid, ficha in _mascotas_por_id().items():
        familias[ficha["familia"]].append((seo.nombre_mascota(ficha, lang), pid))
    secciones = []
    for familia, fichas in familias.items():
        enlaces = []
        for nombre, pid in sorted(fichas, key=lambda ficha: ficha[0].casefold()):
            href = _href("mascota.html", lang, p=pid)
            enlaces.append(f'<li><a href="{html_lib.escape(href)}">{html_lib.escape(nombre)}</a></li>')
        etiqueta = html_lib.escape(seo.familia_mascota(familia, lang))
        secciones.append(f'<details><summary>{etiqueta} ({len(fichas)})</summary><ul>{"".join(enlaces)}</ul></details>')
    html = _leer_html("mascotas.html").replace(
        '<p class="suave">…</p>',
        (
            f'<section data-mascotas-ssr><h1>{html_lib.escape(titulo)}</h1>'
            f'<p class="suave">{html_lib.escape(descripcion)}</p>{"".join(secciones)}</section>'
        ),
        1,
    )
    html = seo.inyectar_head(
        html, titulo=titulo, descripcion=descripcion,
        canonical=seo.url_pagina("mascotas.html", lang), lang=lang,
    )
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@app.get("/mascota.html")
def mascota_html_seo():
    lang = _lang_req()
    pid = request.args.get("p", "")
    if not pid:
        return redirect("/" + _href("mascotas.html", lang))
    ficha = _mascotas_por_id().get(pid)
    if ficha is None:
        abort(404)
    pack = _pack_ui(lang)
    titulo, descripcion = seo.meta_mascota(ficha, lang)
    nombre = seo.nombre_mascota(ficha, lang)

    def _nombre_fuente(entrada):
        nombres = entrada.get("n") or {}
        return nombres.get(lang) or nombres.get("es") or nombres.get("en") or ""

    def _pct_cien(pct):
        texto = str(pct or "").strip().replace(",", ".")
        if texto.endswith("%"):
            texto = texto[:-1].strip()
        try:
            return float(texto) == 100
        except ValueError:
            return False

    valores = []
    for clave, etiqueta in (("almas", "mascotas.almas.invocar"), ("almas3", "mascotas.almas.nivel3")):
        if ficha[clave]:
            valores.append(f"<dt>{html_lib.escape(pack[etiqueta])}</dt><dd>{ficha[clave]}</dd>")
    conteo = f'<dl>{"".join(valores)}</dl>' if valores else ""
    monstruos = []
    for entrada in ficha["drops"]:
        nivel = str(entrada.get("nivel") or "").strip()
        nombre_fuente = _nombre_fuente(entrada)
        if not nivel or not nombre_fuente:
            continue
        texto = f"{nombre_fuente} · {pack['mascotas.nv']} {nivel}"
        if _pct_cien(entrada.get("pct")):
            texto += " · 100%"
        monstruos.append(f"<li>{html_lib.escape(texto)}</li>")
    bloque_monstruos = ""
    if monstruos:
        bloque_monstruos = (
            f'<h2>{html_lib.escape(pack["mascotas.monstruos"])}</h2><ul>{"".join(monstruos)}</ul>'
        )
    cofres = []
    for entrada in ficha["otros"]:
        nombre_fuente = _nombre_fuente(entrada)
        if nombre_fuente:
            cofres.append(f"<li>{html_lib.escape(nombre_fuente)}</li>")
    bloque_cofres = ""
    if cofres:
        bloque_cofres = f'<h2>{html_lib.escape(pack["mascotas.cofres"])}</h2><ul>{"".join(cofres)}</ul>'
    enlaces = []
    for zona in sorted(ficha["zonas"], key=lambda zona: zona["puntos"], reverse=True):
        href = _href("mapa.html", lang, z=zona["z"], c="mascotas", q=ficha["n"].get("en") or nombre)
        etiqueta = html_lib.escape(seo.zona_mascota(zona, lang))
        puntos = zona["puntos"]
        enlaces.append(f'<li><a href="{html_lib.escape(href)}">{etiqueta}</a> ({puntos})</li>')
    mapa = ""
    if enlaces:
        mapa = (
            f'<h2>{html_lib.escape(pack["mascotas.mapa.puntos"])}</h2>'
            f'<ul>{"".join(enlaces)}</ul>'
        )
    hermanas = [
        otra for otra in _mascotas_por_id().values()
        if otra["familia"] == ficha["familia"] and otra["id"] != pid
    ]
    hermanas.sort(key=lambda otra: seo.nombre_mascota(otra, lang).casefold())
    familia_html = ""
    if hermanas:
        items = []
        for otra in hermanas[:12]:
            href = _href("mascota.html", lang, p=otra["id"])
            items.append(
                f'<li><a href="{html_lib.escape(href)}">{html_lib.escape(seo.nombre_mascota(otra, lang))}</a></li>'
            )
        familia_html = (
            f'<h2>{html_lib.escape(pack["mascotas.misma"])}</h2><ul>{"".join(items)}</ul>'
        )
    html = _leer_html("mascota.html").replace(
        '<p class="suave">…</p>',
        (
            '<section data-mascotas-ssr>'
            f'<p><a href="{html_lib.escape(_href("mascotas.html", lang))}">{html_lib.escape(pack["nav.mascotas"])}</a></p>'
            f'<h1>{html_lib.escape(nombre)}</h1><p class="suave">{html_lib.escape(descripcion)}</p>'
            f'{conteo}{bloque_monstruos}{bloque_cofres}{mapa}{familia_html}</section>'
        ),
        1,
    )
    html = seo.inyectar_head(
        html, titulo=titulo, descripcion=descripcion,
        canonical=seo.url_pagina("mascota.html", lang, p=pid), lang=lang,
    )
    return app.response_class(html, mimetype="text/html; charset=utf-8")


def _intro_html(html, titulo, descripcion, lang, extra=""):
    intro = (
        f'<section class="cabeza-seccion" data-ficha-ssr lang="{lang}">'
        f'<h1>{html_lib.escape(titulo)}</h1>'
        f'<p class="suave">{html_lib.escape(descripcion)}</p>{extra}</section>'
    )
    return re.sub(
        r'(<main id="main">).*?(</main>)',
        lambda m: m[1] + intro + m[2], html, count=1, flags=re.S,
    )


def _id_html(valor):
    numero = (valor or "").lstrip("0")
    if not re.fullmatch(r"[0-9]{1,10}", numero) or int(numero) > 2147483647:
        abort(404)
    return int(numero)


def _id_build_o_none(valor):
    """Id de build si es un entero de Postgres. None si falta o no es válido."""
    if valor is None or str(valor).strip() == "":
        return None
    numero = str(valor).strip().lstrip("0")
    if not re.fullmatch(r"[0-9]{1,10}", numero) or int(numero) > 2147483647:
        return None
    return int(numero)


def _build_sin_indexar(html, lang):
    html = seo.localizar_assets_html(html, lang).replace(
        '<meta name="robots" content="index,follow">',
        '<meta name="robots" content="noindex,follow">',
        1,
    )
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@app.get("/build.html")
def build_html_seo():
    """Sirve la introducción de builds públicas y perfiles conocidos en el HTML inicial."""
    html = _leer_html("build.html")
    lang = _lang_req()
    cid = (request.args.get("cid") or "").strip()
    server = request.args.get("server")
    pj = request.args.get("pj")
    bid = request.args.get("id")
    extra_ssr = ""
    if cid and server:
        try:
            sid = int(server)
        except ValueError:
            abort(404)
        if not juego.CID_RE.fullmatch(cid) or not 0 < sid <= 999999:
            abort(404)
        fila = db.uno(
            """SELECT character_id, server_id, region, nombre, servidor, clase, raza, nivel, poder, nivel_objeto
               FROM ranking_pj WHERE character_id = %s AND server_id = %s""",
            (cid, sid),
        )
        if not fila or not fila.get("nombre"):
            fila = db.uno(
                """SELECT character_id, server_id, nombre, clase, poder
                   FROM top_log WHERE character_id = %s AND server_id = %s AND btrim(nombre) <> ''
                   ORDER BY semana DESC LIMIT 1""",
                (cid, sid),
            )
        if not fila or not fila.get("nombre"):
            # NC todavía puede tener el perfil aunque Forge no lo tenga en el ranking.
            return _build_sin_indexar(html, lang)
        hist = db.todos(
            """SELECT semana, puesto FROM top_log
               WHERE character_id = %s AND server_id = %s
               ORDER BY semana DESC LIMIT 6""",
            (cid, sid),
        ) or []
        puestos = [f"#{h['puesto']} {h['semana']}" for h in hist]
        titulo, desc, keys = seo.meta_jugador(fila, lang, puestos)
        can = seo.url_pagina("build.html", lang, cid=cid, server=sid)
        html = seo.inyectar_head(
            html, titulo=titulo, descripcion=desc, keywords=keys, canonical=can, lang=lang,
            langs=("es", "en"), json_ld=seo.json_ld_jugador(fila, can, lang),
        )
        datos_dl = []
        for eti, val in (
            ("Clase", seo.clase_nom(fila.get("clase"), lang)),
            ("Servidor", fila.get("servidor")),
            ("Región", (fila.get("region") or "").upper()),
            ("Nivel", fila.get("nivel")),
            ("Poder", fila.get("poder")),
            ("iLvl", fila.get("nivel_objeto")),
            ("Top", ", ".join(puestos[:4])),
        ):
            if val not in (None, ""):
                datos_dl.append(f"<dt>{html_lib.escape(eti)}</dt><dd>{html_lib.escape(str(val))}</dd>")
        clase_slug = fila.get("clase") or ""
        enlaces_rel = (
            f'<p><a href="{_href("espia.html", lang)}">Espía Builds</a> · '
            f'<a href="{_href("tops.html", lang)}">Tops</a>'
            + (f' · <a href="{html_lib.escape(_href("clase.html", lang, c=clase_slug))}">{html_lib.escape(seo.clase_nom(clase_slug, lang))}</a>' if clase_slug in seo.CLASE_ES else "")
            + "</p>"
        )
        extra_ssr = (f"<dl>{''.join(datos_dl)}</dl>" if datos_dl else "") + enlaces_rel
    elif pj:
        return _build_sin_indexar(html, lang)
    else:
        # Sin id de build (o con uno que no es un entero) no hay ficha: al listado.
        bid = _id_build_o_none(bid)
        if bid is None:
            return redirect("/" + _href("builds.html", lang), code=301)
        fila = db.uno(
            """SELECT b.id, b.usuario_id, b.nombre, b.clase, b.modo, b.descripcion, b.fuente, b.publica, u.usuario AS autor
               FROM builds b JOIN usuarios u ON u.id = b.usuario_id
               WHERE b.id = %s""",
            (bid,),
        )
        if not fila or not (fila["publica"] or fila["usuario_id"] == session.get("uid")):
            abort(404)
        if not fila["publica"]:
            return _build_sin_indexar(html, lang)
        titulo, desc, keys = seo.meta_build(fila, lang)
        can = seo.url_pagina("build.html", lang, id=bid)
        html = seo.inyectar_head(
            html, titulo=titulo, descripcion=desc, keywords=keys, canonical=can, lang=lang,
            langs=("es", "en"),
        )
        datos_dl = []
        for eti, val in (
            ("Clase", seo.clase_nom(fila.get("clase"), lang)),
            ("Modo", (fila.get("modo") or "").upper()),
            ("Autor", fila.get("autor")),
        ):
            if val:
                datos_dl.append(f"<dt>{html_lib.escape(eti)}</dt><dd>{html_lib.escape(str(val))}</dd>")
        desc_b = (fila.get("descripcion") or "").strip()
        extra_ssr = (f"<dl>{''.join(datos_dl)}</dl>" if datos_dl else "") + (
            f"<p>{html_lib.escape(desc_b[:500])}</p>" if desc_b else ""
        )
    html = _intro_html(html, fila["nombre"], desc, lang, extra_ssr)
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@app.get("/faq.html")
def faq_html_seo():
    """FAQ visible + FAQPage JSON-LD (rich results) ES/EN."""
    html = _leer_html("faq.html")
    lang = _lang_req()
    titulo, desc, keys = seo.meta_faq(lang)
    can = seo.url_pagina("faq.html", lang)
    html = seo.inyectar_head(
        html, titulo=titulo, descripcion=desc, keywords=keys,
        canonical=can, lang=lang, json_ld=seo.json_ld_faq(lang),
    )
    # Contenido FAQ en HTML para que coincida con el schema (bots sin JS)
    items = seo.faq_items()
    if items:
        bloques = []
        for it in items:
            q = (it.get("q") or {}).get(lang) or (it.get("q") or {}).get("en") or (it.get("q") or {}).get("es") or ""
            a = (it.get("a") or {}).get(lang) or (it.get("a") or {}).get("en") or (it.get("a") or {}).get("es") or ""
            if not q or not a:
                continue
            bloques.append(
                f'<details class="faq-item" id="faq-{html_lib.escape(str(it.get("id") or ""), quote=True)}" open>'
                f"<summary>{html_lib.escape(q)}</summary>"
                f'<div class="faq-a"><p>{html_lib.escape(a)}</p></div></details>'
            )
        if bloques:
            lista = "".join(bloques)
            html = re.sub(
                r'<div class="faq-lista" id="faq-lista"></div>',
                f'<div class="faq-lista" id="faq-lista">{lista}</div>',
                html,
                count=1,
            )
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@app.get("/noticia.html")
def noticia_html_seo():
    nid = (request.args.get("id") or "").strip()
    if not re.fullmatch(r"[0-9a-f]{16,40}", nid):
        abort(404)
    fila = db.uno("SELECT * FROM noticias WHERE id = %s", (nid,))
    if not fila:
        abort(404)
    idioma_n = (fila.get("idioma") or "es").lower()
    lang_n = idioma_n if idioma_n in seo.LANGS_UI else "es"
    titulo, desc, keys = seo.meta_noticia(fila, lang_n)
    desc = html_lib.unescape(re.sub(r"<[^>]+>", " ", desc))
    can = seo.url_pagina("noticia.html", lang_n, id=nid)
    cuerpo = html_lib.unescape(re.sub(r"<[^>]+>", " ", fila.get("contenido") or fila.get("resumen") or ""))
    cuerpo = re.sub(r"\s+", " ", cuerpo).strip()
    extra = f"<p>{html_lib.escape(cuerpo[:2400])}</p>" if cuerpo and cuerpo != desc else ""
    html = seo.inyectar_head(
        _leer_html("noticia.html"), titulo=titulo, descripcion=desc, keywords=keys,
        canonical=can, lang=lang_n, langs=(lang_n,), json_ld=seo.json_ld_noticia(fila, can, lang_n),
        og_type="article",
    )
    html = _intro_html(html, fila["titulo"], desc, lang_n, extra)
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@lru_cache(maxsize=1)
def _guias_por_slug():
    indice = (RAIZ / "data" / "indice.js").read_text(encoding="utf-8")
    guias = json.loads(indice.partition("=")[2].strip().removesuffix(";"))
    return {guia["slug"]: guia for guia in guias}


def _leer_js_json(ruta):
    raw = ruta.read_text(encoding="utf-8")
    return json.loads(raw.partition("=")[2].strip().removesuffix(";"))


@lru_cache(maxsize=64)
def _guia_detalle(slug):
    if slug not in _guias_por_slug():
        return None
    ruta = RAIZ / "data" / "guias" / f"{slug}.js"
    return _leer_js_json(ruta) if ruta.is_file() else None


@lru_cache(maxsize=16)
def _catalogo_clase(clase):
    if clase not in seo.CLASE_ES:
        return None
    ruta = RAIZ / "data" / "catalogo" / f"{clase}.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else None


@lru_cache(maxsize=16)
def _build_referencia(clase):
    if clase not in seo.CLASE_ES:
        return None
    ruta = RAIZ / "data" / "builds" / f"{clase}.js"
    return _leer_js_json(ruta) if ruta.is_file() else None


def _render_bloques_guia(bloques):
    partes = []
    for b in bloques or []:
        if not isinstance(b, dict):
            continue
        if b.get("titulo"):
            partes.append(f"<h2>{html_lib.escape(str(b['titulo']).replace('**', ''))}</h2>")
        tipo = b.get("tipo")
        if tipo in ("lista", "pasos") and b.get("items"):
            tag = "ol" if tipo == "pasos" else "ul"
            items = "".join(f"<li>{html_lib.escape(str(it).replace('**', ''))}</li>" for it in b["items"])
            partes.append(f"<{tag}>{items}</{tag}>")
        elif tipo == "tabla" and b.get("filas"):
            cols = "".join(f"<th>{html_lib.escape(str(c))}</th>" for c in (b.get("columnas") or []))
            rows = "".join(
                "<tr>" + "".join(f"<td>{html_lib.escape(str(cel).replace('**', ''))}</td>" for cel in fila) + "</tr>"
                for fila in b["filas"]
            )
            partes.append(f"<table><thead><tr>{cols}</tr></thead><tbody>{rows}</tbody></table>")
        elif b.get("texto"):
            partes.append(f"<p>{html_lib.escape(str(b['texto']).replace('**', ''))}</p>")
    return "".join(partes)


@app.get("/guia.html")
def guia_html_seo():
    slug = request.args.get("g", "")
    guia = _guias_por_slug().get(slug)
    if not guia:
        abort(404)
    titulo = guia["titulo"].replace("**", "")
    desc = guia["resumen"].replace("**", "")
    detalle = _guia_detalle(slug) or {}
    cuerpo = _render_bloques_guia(detalle.get("bloques"))
    html = seo.inyectar_head(
        _leer_html("guia.html"), titulo=f"{titulo} · Aion 2 Forge", descripcion=desc,
        canonical=seo.url_pagina("guia.html", "es", g=slug), lang="es", langs=("es",),
    )
    html = _intro_html(html, titulo, desc, "es", cuerpo)
    return app.response_class(html, mimetype="text/html; charset=utf-8")


@app.get("/tema.html")
def tema_html_seo():
    tid = _id_html(request.args.get("id"))
    fila = db.uno("SELECT id, titulo FROM temas WHERE id = %s AND NOT oculto", (tid,))
    if not fila:
        abort(404)
    msgs = db.todos(
        """SELECT m.texto, u.usuario FROM mensajes m
           JOIN usuarios u ON u.id = m.usuario_id
           WHERE m.tema_id = %s AND NOT m.oculto
           ORDER BY m.id LIMIT 10""",
        (tid,),
    ) or []
    primero = " ".join(((msgs[0]["texto"] if msgs else "") or "").split())
    desc = primero[:320] or fila["titulo"]
    cuerpo = "".join(
        f"<article><p><b>{html_lib.escape(m['usuario'])}</b>: {html_lib.escape(' '.join((m['texto'] or '').split())[:1000])}</p></article>"
        for m in msgs
    )
    html = seo.inyectar_head(
        _leer_html("tema.html"), titulo=f'{fila["titulo"]} · Aion 2 Forge', descripcion=desc,
        canonical=seo.url_pagina("tema.html", "es", id=tid), lang="es", langs=("es",),
    )
    html = _intro_html(html, fila["titulo"], desc, "es", cuerpo)
    return app.response_class(html, mimetype="text/html; charset=utf-8")


HERRAMIENTAS_IDS = ("mejora", "craft", "odds", "drops", "potential", "stats", "pantheon", "arcana")
LEGAL_SECS = ("aviso", "privacidad", "cookies")
MAPA_Q_PERMITIDAS = {"rubí", "ruby", "odyle", "zaif"}


def _ssr_pagina_publica(pagina, html, lang):
    pack = _pack_ui(lang)
    if pagina in ("campo", "datos", "espia", "nota"):
        return seo.inyectar_head(
            _rellenar_data_t(html, lang),
            titulo=pack.get(f"seo.{pagina}.title"),
            descripcion=pack.get(f"seo.{pagina}.desc"),
            canonical=seo.url_pagina(f"{pagina}.html", lang),
            lang=lang,
        )
    if pagina == "herramientas":
        items = "".join(
            f'<li><a href="{html_lib.escape(_href("herramienta.html", lang, t=tid))}"><b>{html_lib.escape(pack.get(f"ht.{tid}.titulo", tid))}</b></a> — '
            f'{html_lib.escape(pack.get(f"ht.{tid}.card", ""))}</li>'
            for tid in HERRAMIENTAS_IDS
        )
        extra = f'<p class="suave">{html_lib.escape(pack.get("ht.hub_nota", ""))}</p><ul>{items}</ul>'
        html = _intro_html(html, pack.get("ht.hub_titulo", "Herramientas"), pack.get("ht.hub_sub", ""), lang, extra)
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("ht.hub_title", "Herramientas AION 2")} · Aion 2 Forge',
            descripcion=pack.get("ht.hub_desc", ""),
            canonical=seo.url_pagina("herramientas.html", lang),
            lang=lang,
        )
    if pagina == "herramienta":
        tid = (request.args.get("t") or "").strip().lower()
        if not tid:
            return redirect("/" + _href("herramientas.html", lang))
        if tid not in HERRAMIENTAS_IDS:
            abort(404)
        titulo_ht = pack.get(f"ht.{tid}.titulo", tid)
        sub_ht = pack.get(f"ht.{tid}.sub", "")
        desc_ht = pack.get(f"ht.{tid}.desc") or sub_ht
        extra = f'<p><a href="{html_lib.escape(_href("herramientas.html", lang))}">{html_lib.escape(pack.get("ht.volver", ""))}</a></p>'
        html = _intro_html(html, titulo_ht, sub_ht or desc_ht, lang, extra)
        return seo.inyectar_head(
            html,
            titulo=f"{titulo_ht} · Aion 2 Forge",
            descripcion=desc_ht,
            keywords=pack.get(f"ht.{tid}.kw"),
            canonical=seo.url_pagina("herramienta.html", lang, t=tid),
            lang=lang,
        )
    if pagina == "clases":
        html = _rellenar_data_t(html, lang)
        tarjetas = "".join(
            f'<a class="tarjeta-clase grande" href="{html_lib.escape(_href("clase.html", lang, c=cid))}"><b>{html_lib.escape(seo.clase_nom(cid, lang))}</b></a>'
            for cid in sorted(seo.CLASE_ES)
        )
        html = re.sub(
            r'<div class="vacio-lista"[^>]*>.*?</div>',
            tarjetas,
            html,
            count=1,
            flags=re.S,
        )
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("clases.titulo", "Clases")} · AION 2 · Aion 2 Forge',
            descripcion=pack.get("clases.sub", ""),
            canonical=seo.url_pagina("clases.html", lang),
            lang=lang,
        )
    if pagina == "clase":
        cid = (request.args.get("c") or "").strip().lower()
        if not cid:
            return redirect("/" + _href("clases.html", lang))
        if cid not in seo.CLASE_ES:
            abort(404)
        cat = _catalogo_clase(cid) or {}
        habs = cat.get("habilidades") or []
        l_txt = "es" if lang == "es" else "en"
        items = "".join(
            f"<li><b>{html_lib.escape((h.get('nombre') or {}).get(l_txt) or (h.get('nombre') or {}).get('es') or '')}</b></li>"
            for h in habs[:40]
        )
        cnom = seo.clase_nom(cid, lang)
        enlaces = (
            f'<p><a href="{html_lib.escape(_href("referencia.html", "es", c=cid))}">{html_lib.escape(pack.get("clase.guia_ref", "Guía de referencia"))}</a> · '
            f'<a href="{html_lib.escape(_href("builds.html", lang, clase=cid))}">{html_lib.escape(pack.get("clase.builds", "Builds"))}</a></p>'
        )
        html = _intro_html(html, cnom, pack.get("clases.sub", ""), lang, f"{enlaces}<ul>{items}</ul>")
        return seo.inyectar_head(
            html,
            titulo=f"{cnom} · AION 2 · Aion 2 Forge",
            descripcion=f"{cnom} AION 2: {len(habs)} habilidades, builds y referencia. Aion 2 Forge.",
            canonical=seo.url_pagina("clase.html", lang, c=cid),
            lang=lang,
        )
    if pagina == "referencia":
        cid = (request.args.get("c") or "").strip().lower()
        if not cid:
            return redirect("/clases.html")
        ref = _build_referencia(cid)
        if not ref:
            abort(404)
        textos = ref.get("textos") or {}
        resumen = str(textos.get("resumen") or "").replace("**", "")
        habs = "".join(f"<li>{html_lib.escape(h.get('nombre') or '')}</li>" for h in (ref.get("habilidades") or [])[:30])
        pros = "".join(f"<li>{html_lib.escape(str(x).replace('**', ''))}</li>" for x in (textos.get("pros") or []))
        extra = (f"<ul>{pros}</ul>" if pros else "") + (f"<ul>{habs}</ul>" if habs else "")
        titulo_ref = f"Build PvE de {ref.get('nombre') or cid}"
        html = _intro_html(html, titulo_ref, resumen, "es", extra)
        return seo.inyectar_head(
            html,
            titulo=f"{titulo_ref} · Aion 2 Forge",
            descripcion=resumen[:300] or f"Guía de referencia {cid} AION 2",
            canonical=seo.url_pagina("referencia.html", "es", c=cid),
            lang="es",
            langs=("es",),
        )
    if pagina == "builds":
        html = _rellenar_data_t(html, lang)
        try:
            filas = db.todos("SELECT id, nombre, clase FROM builds WHERE publica ORDER BY actualizado DESC LIMIT 20") or []
        except Exception:  # noqa: BLE001
            filas = []
        if filas:
            enlaces = "".join(
                f'<a class="tarjeta" href="{html_lib.escape(_href("build.html", lang, id=int(f["id"])))}"><b>{html_lib.escape(f["nombre"])}</b>'
                f'<small>{html_lib.escape(seo.clase_nom(f["clase"], lang))}</small></a>'
                for f in filas
            )
            html = re.sub(
                r'<div class="vacio-lista" data-t="comun\.cargando">.*?</div>',
                enlaces,
                html,
                count=1,
                flags=re.S,
            )
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("builds.titulo", "Builds")} · Aion 2 Forge',
            descripcion=pack.get("builds.subtitulo", ""),
            canonical=seo.url_pagina("builds.html", lang),
            lang=lang,
        )
    if pagina == "guias":
        items = "".join(
            f'<li><a href="{html_lib.escape(_href("guia.html", "es", g=g["slug"]))}"><b>{html_lib.escape(g["titulo"].replace("**", ""))}</b></a> — '
            f'{html_lib.escape(g["resumen"].replace("**", ""))}</li>'
            for g in _guias_por_slug().values()
        )
        html = _intro_html(html, pack.get("nav.guias", "Guías"), pack.get("guias.sub", ""), lang, f"<ul>{items}</ul>")
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("nav.guias", "Guías")} AION 2 · Aion 2 Forge',
            descripcion=pack.get("guias.sub", ""),
            canonical=seo.url_pagina("guias.html", lang),
            lang=lang,
        )
    if pagina == "noticias":
        try:
            filas = db.todos("SELECT id, titulo, resumen, idioma FROM noticias ORDER BY publicado DESC NULLS LAST LIMIT 20") or []
        except Exception:  # noqa: BLE001
            filas = []
        items = "".join(
            f'<li><a href="noticia.html?id={html_lib.escape(str(f["id"]))}&lang={html_lib.escape(f["idioma"] if f.get("idioma") in ("es", "en") else "es")}">'
            f'<b>{html_lib.escape(f["titulo"])}</b></a></li>'
            for f in filas
        )
        html = _intro_html(html, pack.get("noticias.titulo", "Noticias"), pack.get("noticias.sub", ""), lang, f"<ul>{items}</ul>")
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("noticias.titulo", "Noticias AION 2")} · Aion 2 Forge',
            descripcion=pack.get("noticias.sub", ""),
            canonical=seo.url_pagina("noticias.html", lang),
            lang=lang,
        )
    if pagina == "foro":
        try:
            temas = db.todos("SELECT id, titulo FROM temas WHERE NOT oculto ORDER BY actualizado DESC LIMIT 25") or []
        except Exception:  # noqa: BLE001
            temas = []
        items = "".join(
            f'<li><a href="{html_lib.escape(_href("tema.html", "es", id=int(t["id"])))}">{html_lib.escape(t["titulo"])}</a></li>'
            for t in temas
        )
        sub = pack.get("nav.hint.foro", "")
        html = _intro_html(html, pack.get("foro.titulo", "Foro"), sub, lang, f"<ul>{items}</ul>")
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("foro.titulo", "Foro")} · Aion 2 Forge',
            descripcion=sub,
            canonical=seo.url_pagina("foro.html", lang),
            lang=lang,
        )
    if pagina == "legal":
        sec = (request.args.get("s") or "aviso").strip().lower()
        if sec not in LEGAL_SECS:
            abort(404)
        html = _rellenar_data_t(html, lang)
        n = int(pack.get(f"legal.{sec}_n") or 0)
        parrafos = "".join(f"<p>{html_lib.escape(pack.get(f'legal.{sec}_{i}', ''))}</p>" for i in range(1, n + 1))
        titulo_sec = pack.get(f"legal.{sec}_h", "Legal")
        html = re.sub(
            r'<article class="panel legal-doc" id="legal-doc"></article>',
            f'<article class="panel legal-doc" id="legal-doc"><h2>{html_lib.escape(titulo_sec)}</h2>{parrafos}</article>',
            html,
            count=1,
        )
        return seo.inyectar_head(
            html,
            titulo=f"{titulo_sec} · Aion 2 Forge",
            descripcion=pack.get("legal.intro", ""),
            canonical=seo.url_pagina("legal.html", lang, s=sec),
            lang=lang,
            langs=("es", "en"),
        )
    if pagina == "mapa":
        html = _rellenar_data_t(html, lang)
        z = (request.args.get("z") or "").strip().lower()
        q = (request.args.get("q") or "").strip()
        params = {}
        if z and re.fullmatch(r"[a-z0-9-]+", z) and (RAIZ / "data" / "mapa" / f"{z}.json").is_file():
            params["z"] = z
            if q.lower() in MAPA_Q_PERMITIDAS and not request.args.get("c"):
                params["q"] = q
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("mapa.titulo", "Mapa AION 2")} · Aion 2 Forge',
            descripcion=pack.get("mapa.sub", ""),
            canonical=seo.url_pagina("mapa.html", lang, **params),
            lang=lang,
        )
    if pagina in ("tops", "timers"):
        titulo_p = pack.get(f"{pagina}.titulo", pagina.title())
        sub_p = pack.get(f"{pagina}.sub", "")
        enlaces = tops_regionales.enlaces_regiones(lang, "global") if pagina == "tops" else ""
        html = _intro_html(html, titulo_p, sub_p, lang, enlaces)
        return seo.inyectar_head(
            html,
            titulo=f"{titulo_p} · Aion 2 Forge",
            descripcion=sub_p,
            canonical=seo.url_pagina(f"{pagina}.html", lang),
            lang=lang,
        )
    if pagina == "chat":
        sub = pack.get("nav.hint.chat", "")
        extra = (
            f'<p>{html_lib.escape(pack.get("nav.comunidad", "Comunidad"))} · '
            f'<a href="{html_lib.escape(_href("foro.html", lang))}">{html_lib.escape(pack.get("nav.foro", "Foro"))}</a> · '
            f'<a href="{html_lib.escape(_href("builds.html", lang))}">{html_lib.escape(pack.get("nav.builds", "Builds"))}</a></p>'
        )
        html = _intro_html(html, pack.get("nav.chat", "Chat"), sub or "Chat de la comunidad Aion 2 Forge", lang, extra)
        return seo.inyectar_head(
            html,
            titulo=f'{pack.get("nav.chat", "Chat")} · Aion 2 Forge',
            descripcion=sub,
            canonical=seo.url_pagina("chat.html", lang),
            lang=lang,
        )
    return seo.localizar_assets_html(html, lang)


@app.get("/<pagina>.html")
def pagina(pagina):
    if not re.fullmatch(r"[a-z0-9-]+", pagina) or not (RAIZ / f"{pagina}.html").is_file():
        abort(404)
    lang = _lang_req()
    region = (request.args.get("region") or "").lower()
    if pagina in ("espia", "tops") and region in tops_regionales.RUTAS:
        if pagina == "espia":
            return _ranking_regional_html(region, espia=True)
        return redirect("/" + _href(tops_regionales.RUTAS[region], lang))
    # Las rutas específicas con SSR se resuelven antes que esta.
    html = _leer_html(f"{pagina}.html")
    res = _ssr_pagina_publica(pagina, html, lang)
    if isinstance(res, str):
        return app.response_class(res, mimetype="text/html; charset=utf-8")
    return res


@app.get("/js/i18n-<any(es,en,fr,de,pt,ru,ko,ja):lang>.min.js")
def i18n_idioma(lang):
    """Un idioma de la interfaz. ?v= lo deja cacheable un año.
    El conversor any deja libre js/i18n-boot.min.js para el estático."""
    resp = app.response_class(_pack_js(lang), mimetype="application/javascript; charset=utf-8")
    if request.args.get("v"):
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    else:
        resp.headers["Cache-Control"] = "public, max-age=604800"
    return resp


@app.get("/<carpeta>/<path:ruta>")
def estatico(carpeta, ruta):
    if carpeta not in CARPETAS_PUBLICAS:
        abort(404)
    resp = send_from_directory(RAIZ / carpeta, ruta, max_age=604800)
    # Las URLs llevan ?v= y cambian cuando cambia el archivo.
    if request.args.get("v"):
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


@app.errorhandler(415)
def no_json(_):
    return error("se_esperaba_json", 415)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("ENTORNO") == "local")
