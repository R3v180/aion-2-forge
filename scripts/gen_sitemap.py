"""Regenera sitemap.xml (Render) y sitemapgithub.xml (GitHub Pages) con los 8 idiomas + hreflang.

Incluye hubs, herramientas, mapa, clases, cada ficha de mascota y cada guía.
Los temas del foro, las noticias y las builds salen en vivo desde seo.entradas_dinamicas.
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
MAPA = [
    "mapa.html?z=verteron&q=rub%C3%AD",
    "mapa.html?z=altgard&q=ruby",
    "mapa.html?z=eltnen&q=odyle",
    "mapa.html?z=morheim&q=zaif",
    "mapa.html?z=chaotic-lower-reshanta",
    "mapa.html?z=chaotic-middle-reshanta",
    "mapa.html?z=chaotic-middle-reshanta-b",
    "mapa.html?z=chaotic-outer-reshanta",
    "mapa.html?z=poeta",
    "mapa.html?z=ishalgen",
]


LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")


def url(base: str, path: str, lang: str) -> str:
    if not path and lang == "es":
        return f"{base}/"
    sep = "&" if "?" in path else "?"
    return f"{base}/{path}{sep}lang={lang}"


def xml_url(u: str) -> str:
    return u.replace("&", "&amp;")


def multi_lang_block(base: str, path: str, freq: str, pri: str, langs: tuple[str, ...] = LANGS) -> str:
    links = {l: xml_url(url(base, path, l)) for l in langs}
    def_x = links.get("es") or next(iter(links.values()))
    alt_links = "\n".join(
        [f'    <xhtml:link rel="alternate" hreflang="{l}" href="{links[l]}"/>' for l in langs]
        + [f'    <xhtml:link rel="alternate" hreflang="x-default" href="{def_x}"/>']
    )
    blocks = []
    for l in langs:
        loc = links[l]
        blocks.append(
            f"""  <url>
    <loc>{loc}</loc>
    <changefreq>{freq}</changefreq><priority>{pri}</priority>
{alt_links}
  </url>"""
        )
    return "\n".join(blocks)


def _ids_mascota() -> list[str]:
    data = json.loads((RAIZ / "data" / "mascotas.json").read_text(encoding="utf-8"))
    vistos = []
    ya = set()
    for m in data.get("mascotas") or []:
        pid = str(m.get("id") or "").strip()
        if not re.fullmatch(r"[a-z0-9-]+", pid) or pid in ya:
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
        # Corea y Taiwán solo tienen ficha en español e inglés.
        idiomas = ("es", "en") if path.startswith("tops-") or "region=" in path else LANGS
        out.append(multi_lang_block(base, path, freq, pri, idiomas))
    for path, freq, pri in LEGAL_PAGES:
        out.append(multi_lang_block(base, path, freq, pri, ("es", "en")))
    for tool, pri in TOOLS:
        out.append(multi_lang_block(base, f"herramienta.html?t={tool}", "weekly", pri))
    for path in MAPA:
        out.append(multi_lang_block(base, path, "monthly", "0.75"))
    for c in CLASES:
        out.append(multi_lang_block(base, f"clase.html?c={c}", "weekly", "0.6"))
        out.append(multi_lang_block(base, f"referencia.html?c={c}", "weekly", "0.55", ("es",)))
    for pid in _ids_mascota():
        out.append(multi_lang_block(base, f"mascota.html?p={pid}", "weekly", "0.6"))
    for slug in _slugs_guia():
        out.append(multi_lang_block(base, f"guia.html?g={slug}", "weekly", "0.65", ("es",)))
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
