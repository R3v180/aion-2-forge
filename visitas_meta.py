# -*- coding: utf-8 -*-
"""Clasifica origen y navegador para el panel. Solo totales, sin guardar la cadena cruda."""
import re
from urllib.parse import urlparse

RUTA_LOGIN = "/entrar.html"

_PROPIOS = {
    "localhost",
    "127.0.0.1",
    "aion-2-forge.onrender.com",
    "orden-celeste-aion2.onrender.com",
    "r3v180.github.io",
}
_GOOGLE = re.compile(r"^(?:[a-z0-9-]+\.)*google(?:\.[a-z]{2,3}){1,2}$")
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)+")
_MOVIL = re.compile(r"Mobile|Android|iPhone|iPad|iPod")
# Bots / crawlers: no cuentan en estadísticas de audiencia.
_BOT = re.compile(
    r"bot|crawler|spider|externalagent|facebookexternalhit|googlebot|bingbot|"
    r"applebot|gptbot|oai-searchbot|baiduspider|yandex|seznambot|daumoa|"
    r"amazonbot|headless",
    re.I,
)
# Buscadores reconocidos por nombre en el host (antes de devolver el host suelto).
_BUSCADORES = (
    ("google", _GOOGLE),
    ("bing", re.compile(r"(?:^|\.)bing\.com$")),
    ("duckduckgo", re.compile(r"(?:^|\.)duckduckgo\.com$")),
    ("yandex", re.compile(r"(?:^|\.)yandex\.(?:[a-z]{2,3})(?:\.[a-z]{2})?$")),
    ("seznam", re.compile(r"(?:^|\.)seznam\.cz$")),
    ("daum", re.compile(r"(?:^|\.)daum\.net$")),
    ("naver", re.compile(r"(?:^|\.)naver\.com$")),
    ("baidu", re.compile(r"(?:^|\.)baidu\.com$")),
    ("ecosia", re.compile(r"(?:^|\.)ecosia\.org$")),
    ("qwant", re.compile(r"(?:^|\.)qwant\.com$")),
    ("yahoo", re.compile(r"(?:^|\.)(?:yahoo|search\.yahoo)\.(?:[a-z]{2,3})(?:\.[a-z]{2})?$")),
)


def _host(raw):
    s = str(raw or "").strip().lower()
    if "://" in s:
        s = (urlparse(s).hostname or "").lower()
    s = s.split("/")[0].split("?")[0].split("#")[0]
    if "@" in s:
        s = s.split("@")[-1]
    s = s.split(":")[0]
    if s.startswith("www."):
        s = s[4:]
    return s[:80]


def es_bot(ua):
    """True si el User-Agent parece crawler / bot (no contar en visitas)."""
    return bool(_BOT.search(str(ua or "")))


def origen_de(raw):
    """Host suelto o «directo». Buscadores, Reddit y Discord van agrupados por nombre."""
    s = _host(raw)
    if not s or s == "directo" or s in _PROPIOS:
        return "directo"
    for nombre, patron in _BUSCADORES:
        if patron.search(s):
            return nombre
    if s == "reddit.com" or s.endswith(".reddit.com") or s == "redd.it":
        return "reddit"
    if s in ("discord.com", "discord.gg", "discordapp.com") or s.endswith(".discord.com"):
        return "discord"
    if not _HOST.fullmatch(s):
        return "otro"
    return s


_SCRIPT = re.compile(
    r"python-requests|aiohttp|httpx|curl/|wget|go-http-client|okhttp|scrapy|libwww|java/|node-fetch|undici",
    re.I,
)


_GEO = None


def pais_de(ip):
    """Código de país (ES, US…) a partir de la IP. No se guarda la IP.

    Red local, IP inválida o sin ficha: ``zz``.
    """
    global _GEO
    ip = str(ip or "").strip().split("%")[0]
    if ip.startswith("[") and ip.endswith("]"):
        ip = ip[1:-1]
    if not ip or ip == "x":
        return "zz"
    if _GEO is None:
        from geoip2fast import GeoIP2Fast
        _GEO = GeoIP2Fast(geoip2fast_data_file="geoip2fast-ipv6.dat.gz")
    try:
        code = (_GEO.lookup(ip).country_code or "").upper()
    except Exception:
        return "zz"
    if not re.fullmatch(r"[A-Z]{2}", code):
        return "zz"
    return code


def cliente_de(ua):
    """Familia de navegador y móvil o escritorio. No se guarda el user-agent."""
    ua = str(ua or "")[:400]
    if not ua.strip():
        return "sin-navegador", "escritorio"
    if _SCRIPT.search(ua):
        return "script", "escritorio"
    if "Edg/" in ua or "Edge/" in ua or "EdgiOS" in ua:
        nav = "edge"
    elif "Firefox/" in ua or "FxiOS" in ua:
        nav = "firefox"
    elif "Chrome/" in ua or "CriOS" in ua or "Chromium" in ua:
        nav = "chrome"
    elif "Safari/" in ua:
        nav = "safari"
    else:
        nav = "otro"
    return nav, "movil" if _MOVIL.search(ua) else "escritorio"
