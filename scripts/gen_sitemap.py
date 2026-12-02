"""Regenera sitemap.xml (Render) y sitemapgithub.xml (GitHub Pages).

En <loc> solo español (URL limpia) e inglés, salvo guías y referencia (solo español).
El hreflang lista los 8 idiomas donde la página existe en los 8.
Tops regionales y espía por región: solo es+en. Mascotas: solo las de monstruo.
Sin lastmod inventado. Las noticias sueltas las añade seo.entradas_dinamicas.
"""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE_RENDER = "https://aion-2-forge.onrender.com"
BASE_PAGES = "https://r3v180.github.io/aion-2-forge"
CLASES = [
    "chanter", "cleric", "gladiator", "templar",
    "assassin", "ranger", "sorcerer", "spiritmaster",
]
TOOLS = [
    ("mejora", "0.8"), ("craft", "0.75"), ("odds", "0.75"), ("drops", "0.75"),
    ("potential", "0.75"), ("stats", "0.75"), ("pantheon", "0.75"), ("arcana", "0.75"),
]
PAGES = [
    ("", "daily", "1"),
    ("espia.html", "daily", "0.9"),
    ("builds.html", "daily", "0.8"),
    ("clases.html", "weekly", "0.8"),
    ("mascotas.html", "weekly", "0.85"),
    ("tops.html", "daily", "0.8"),
    ("tops-corea.html", "weekly", "0.8"),
    ("tops-taiwan.html", "weekly", "0.8"),
    ("espia.html?region=kr", "weekly", "0.85"),
    ("espia.html?region=tw", "weekly", "0.85"),
    ("timers.html", "daily", "0.9"),
    ("herramientas.html", "weekly", "0.9"),
    ("campo.html", "weekly", "0.85"),
    ("nota.html", "weekly", "0.85"),
    ("datos.html", "weekly", "0.9"),
    ("mapa.html", "weekly", "0.9"),
    ("guias.html", "weekly", "0.7"),
    ("faq.html", "weekly", "0.85"),
    ("noticias.html", "daily", "0.7"),
    ("foro.html", "daily", "0.6"),
]
LEGAL_PAGES = [
    ("legal.html?s=aviso", "yearly", "0.4"),
    ("legal.html?s=privacidad", "yearly", "0.5"),
    ("legal.html?s=cookies", "yearly", "0.4"),
]
LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")
LOC_ES_EN = ("es", "en")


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


def multi_lang_block(
    base: str,
    path: str,
    freq: str,
    pri: str,
    href_langs: tuple[str, ...] = LANGS,
    loc_langs: tuple[str, ...] | None = None,
) -> str:
    """hreflang del cluster y <loc> (por defecto solo es e en, si están en el cluster)."""
    if loc_langs is None:
        loc_langs = tuple(l for l in LOC_ES_EN if l in href_langs) or href_langs
    links = {l: xml_url(url(base, path, l)) for l in href_langs}
    def_x = links.get("es") or next(iter(links.values()))
    alt_links = "\n".join(
        [f'    <xhtml:link rel="alternate" hreflang="{l}" href="{links[l]}"/>' for l in href_langs]
        + [f'    <xhtml:link rel="alternate" hreflang="x-default" href="{def_x}"/>']
    )
    blocks = []
    for l in loc_langs:
        loc = links[l]
        blocks.append(
            f"""  <url>
    <loc>{loc}</loc>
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


def generar(base: str) -> str:
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for path, freq, pri in PAGES:
        # Corea y Taiwán solo tienen texto en español e inglés.
        if path.startswith("tops-") or "region=" in path:
            out.append(multi_lang_block(base, path, freq, pri, LOC_ES_EN, LOC_ES_EN))
        else:
            out.append(multi_lang_block(base, path, freq, pri, LANGS, LOC_ES_EN))
    for path, freq, pri in LEGAL_PAGES:
        out.append(multi_lang_block(base, path, freq, pri, LANGS, LOC_ES_EN))
    for tool, pri in TOOLS:
        out.append(multi_lang_block(base, f"herramienta.html?t={tool}", "weekly", pri, LANGS, LOC_ES_EN))
    for c in CLASES:
        out.append(multi_lang_block(base, f"clase.html?c={c}", "weekly", "0.6", LANGS, LOC_ES_EN))
        out.append(multi_lang_block(base, f"referencia.html?c={c}", "weekly", "0.55", ("es",), ("es",)))
    for pid in _ids_mascota_monstruo():
        out.append(multi_lang_block(base, f"mascota.html?p={pid}", "weekly", "0.6", LANGS, LOC_ES_EN))
    for slug in _slugs_guia():
        out.append(multi_lang_block(base, f"guia.html?g={slug}", "weekly", "0.65", ("es",), ("es",)))
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def main():
    for nombre, base in (
        ("sitemap.xml", BASE_RENDER),
        ("sitemapgithub.xml", BASE_PAGES),
    ):
        text = generar(base)
        (RAIZ / nombre).write_text(text, encoding="utf-8")
        print(f"{nombre}: {text.count('<url>')} urls ({base})")


if __name__ == "__main__":
    main()
