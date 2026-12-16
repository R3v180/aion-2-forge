"""Regenera sitemap.xml de Render.

Una <url> por página: <loc> = canónica en español (URL limpia).
Los idiomas van solo como xhtml:link hreflang (no una entrada por ?lang=).
Tops regionales y espía por región: hreflang es+en. Guías y referencia: solo es.
Mascotas (solo monstruo) al final. lastmod = mtime/commit real, sin fecha inventada.
Builds públicas y noticias: las inserta seo.entradas_dinamicas en el marcador,
antes de las mascotas. No incluye temas de foro ni mapa?z=.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE_RENDER = "https://aion-2-forge.onrender.com"
MARCA_DINAMICO = "<!-- dinamico: builds y noticias -->"
CLASES = [
    "chanter", "cleric", "gladiator", "templar",
    "assassin", "ranger", "sorcerer", "spiritmaster", "brawler",
]
TOOLS = [
    ("mejora", "0.74"), ("craft", "0.73"), ("odds", "0.73"), ("drops", "0.73"),
    ("potential", "0.73"), ("stats", "0.73"), ("pantheon", "0.73"), ("arcana", "0.73"),
]
# Orden de rastreo: home, espía, tops, clases, herramientas, builds, noticias.
# Las mascotas van las últimas (las añade generar() después del marcador dinámico).
PAGES = [
    ("", "daily", "1.0", ("index.html",)),
    ("espia.html", "daily", "0.90", ("espia.html",)),
    ("espia.html?region=kr", "weekly", "0.88", ("espia.html", "tops_regionales.py")),
    ("espia.html?region=tw", "weekly", "0.88", ("espia.html", "tops_regionales.py")),
    ("tops.html", "daily", "0.85", ("tops.html",)),
    ("tops-corea.html", "weekly", "0.84", ("tops.html", "tops_regionales.py")),
    ("tops-taiwan.html", "weekly", "0.84", ("tops.html", "tops_regionales.py")),
    ("clases.html", "weekly", "0.80", ("clases.html",)),
    ("herramientas.html", "weekly", "0.78", ("herramientas.html",)),
    ("timers.html", "daily", "0.77", ("timers.html",)),
    ("mapa.html", "weekly", "0.76", ("mapa.html",)),
    ("datos.html", "weekly", "0.76", ("datos.html",)),
    ("campo.html", "weekly", "0.75", ("campo.html",)),
    ("nota.html", "weekly", "0.75", ("nota.html",)),
    ("builds.html", "daily", "0.72", ("builds.html",)),
    ("noticias.html", "daily", "0.68", ("noticias.html",)),
    ("faq.html", "weekly", "0.62", ("data/faq.json", "faq.html")),
    ("guias.html", "weekly", "0.60", ("data/indice.js", "guias.html")),
    ("foro.html", "weekly", "0.45", ("foro.html",)),
]
LEGAL_PAGES = [
    ("legal.html?s=aviso", "yearly", "0.30"),
    ("legal.html?s=privacidad", "yearly", "0.30"),
    ("legal.html?s=cookies", "yearly", "0.30"),
]
LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")
HREF_ES_EN = ("es", "en")
# Una sola <loc> canónica (español). El resto solo en hreflang.
LOC_CANONICA = ("es",)


def url(base: str, path: str, lang: str) -> str:
    """Español sin ?lang=es. La home vacía es la raíz."""
    if lang == "es":
        return f"{base}/" if not path else f"{base}/{path}"
    if not path:
        return f"{base}/?lang={lang}"
    sep = "&" if "?" in path else "?"
    return f"{base}/{path}{sep}lang={lang}"


def xml_url(u: str) -> str:
    return u.replace("&", "&amp;")


_CACHE_FECHA: dict[str, str | None] = {}


def _fecha_un_fichero(rel: str) -> str | None:
    """Fecha real del fichero: último commit que lo tocó, o el mtime si git no lo tiene.

    En un clon o en Render el mtime es el del deploy, no el del cambio. El commit
    sí es la fecha en que el contenido cambió. No se inventa una fecha de hoy.
    """
    if rel in _CACHE_FECHA:
        return _CACHE_FECHA[rel]
    ruta = RAIZ / rel
    fecha = None
    if ruta.is_file():
        try:
            import subprocess
            out = subprocess.check_output(
                ["git", "log", "-1", "--format=%cI", "--", rel],
                cwd=RAIZ, stderr=subprocess.DEVNULL, text=True,
            ).strip()
            if out[:10] and len(out) >= 10 and out[4] == "-" and out[7] == "-":
                fecha = out[:10]
        except (OSError, subprocess.CalledProcessError):
            fecha = None
        if not fecha:
            fecha = datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc).date().isoformat()
    _CACHE_FECHA[rel] = fecha
    return fecha


def fecha_archivo(*relativos: str) -> str | None:
    """Fecha real del primer fichero que exista. Ese es la fuente del contenido.

    Los siguientes solo cubren si el primero no está. No se elige el más reciente
    a propósito: un retoque del HTML no debe marcar como nuevos cientos de fichas
    cuya data no cambió, ni al revés inventar una fecha.
    """
    for rel in relativos:
        fecha = _fecha_un_fichero(rel)
        if fecha:
            return fecha
    return None


def multi_lang_block(
    base: str,
    path: str,
    freq: str,
    pri: str,
    href_langs: tuple[str, ...] = LANGS,
    loc_langs: tuple[str, ...] | None = None,
    lastmod: str | None = None,
) -> str:
    """Una <url> canónica (es) + xhtml:link hreflang del cluster."""
    if loc_langs is None:
        loc_langs = tuple(l for l in LOC_CANONICA if l in href_langs) or (href_langs[0],)
    links = {l: xml_url(url(base, path, l)) for l in href_langs}
    def_x = links.get("es") or next(iter(links.values()))
    alt_links = "\n".join(
        [f'    <xhtml:link rel="alternate" hreflang="{l}" href="{links[l]}"/>' for l in href_langs]
        + [f'    <xhtml:link rel="alternate" hreflang="x-default" href="{def_x}"/>']
    )
    fecha = f"\n    <lastmod>{lastmod}</lastmod>" if lastmod else ""
    blocks = []
    for l in loc_langs:
        loc = links[l]
        blocks.append(
            f"""  <url>
    <loc>{loc}</loc>{fecha}
    <changefreq>{freq}</changefreq><priority>{pri}</priority>
{alt_links}
  </url>"""
        )
    return "\n".join(blocks)


def _ids_mascota_monstruo() -> list[str]:
    """Solo fichas con al menos un drop de monstruo (tiene nivel)."""
    data = json.loads((RAIZ / "data" / "mascotas.json").read_text(encoding="utf-8"))
    vistos = []
    ya = set()
    for m in data.get("mascotas") or []:
        pid = str(m.get("id") or "").strip()
        if not re.fullmatch(r"[a-z0-9-]+", pid) or pid in ya:
            continue
        if not any(str((d or {}).get("nivel") or "").strip() for d in (m.get("drops") or [])):
            continue
        ya.add(pid)
        vistos.append(pid)
    return vistos


def _slugs_guia() -> list[str]:
    text = (RAIZ / "data" / "indice.js").read_text(encoding="utf-8")
    vistos = []
    ya = set()
    for slug in re.findall(r'"slug"\s*:\s*"([A-Za-z0-9_-]+)"', text):
        if slug in ya:
            continue
        ya.add(slug)
        vistos.append(slug)
    return vistos


def _bloque(base: str, path: str, freq: str, pri: str, ficheros: tuple[str, ...], solo_es_en=False, solo_es=False) -> str:
    if solo_es:
        href, loc = ("es",), LOC_CANONICA
    elif solo_es_en or path.startswith("tops-") or "region=" in path:
        href, loc = HREF_ES_EN, LOC_CANONICA
    else:
        href, loc = LANGS, LOC_CANONICA
    return multi_lang_block(
        base, path, freq, pri, href, loc, lastmod=fecha_archivo(*ficheros),
    )


def generar(base: str) -> str:
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for path, freq, pri, ficheros in PAGES:
        out.append(_bloque(base, path, freq, pri, ficheros))
        if path == "clases.html":
            for c in CLASES:
                out.append(_bloque(
                    base, f"clase.html?c={c}", "weekly", "0.79",
                    (f"data/catalogo/{c}.json", "clase.html"),
                ))
        elif path == "herramientas.html":
            for tool, tpri in TOOLS:
                out.append(_bloque(
                    base, f"herramienta.html?t={tool}", "weekly", tpri, ("herramienta.html",),
                ))
    for slug in _slugs_guia():
        out.append(_bloque(
            base, f"guia.html?g={slug}", "weekly", "0.55",
            (f"data/guias/{slug}.js", "data/indice.js", "guia.html"),
            solo_es=True,
        ))
    for c in CLASES:
        out.append(_bloque(
            base, f"referencia.html?c={c}", "weekly", "0.40",
            (f"data/catalogo/{c}.json", "referencia.html"),
            solo_es=True,
        ))
    for path, freq, pri in LEGAL_PAGES:
        out.append(_bloque(base, path, freq, pri, ("legal.html",)))
    # Builds públicas y noticias entran aquí, en la respuesta en vivo, antes de las mascotas.
    out.append(f"  {MARCA_DINAMICO}")
    out.append(_bloque(base, "mascotas.html", "weekly", "0.58", ("data/mascotas.json", "mascotas.html")))
    for pid in _ids_mascota_monstruo():
        out.append(_bloque(
            base, f"mascota.html?p={pid}", "weekly", "0.50",
            ("data/mascotas.json", "mascota.html"),
        ))
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def main():
    text = generar(BASE_RENDER)
    (RAIZ / "sitemap.xml").write_text(text, encoding="utf-8")
    print(f"sitemap.xml: {text.count('<url>')} urls ({BASE_RENDER})")


if __name__ == "__main__":
    main()
