# -*- coding: utf-8 -*-
"""Comprueba que cada página HTML pública tiene exactamente un WebSite JSON-LD válido."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import seo  # noqa: E402

PRIVADAS = frozenset({
    "entrar.html",
    "panel.html",
    "panel-super.html",
    "mis-builds.html",
    "nueva-build.html",
})

RUTAS_SSR = (
    "/",
    "/mapa.html",
    "/mascotas.html",
    "/noticias.html",
    "/espia.html",
    "/herramientas.html",
    "/builds.html",
    "/faq.html",
    "/clases.html",
    "/datos.html",
    "/campo.html",
    "/timers.html",
    "/tops.html",
    "/foro.html",
    "/guias.html",
    "/legal.html?s=aviso",
    "/chat.html",
    "/nota.html",
)


def paginas_publicas():
    for p in sorted(ROOT.glob("*.html")):
        if p.name in PRIVADAS or p.name.startswith("google"):
            continue
        yield p


def websites_en(html: str):
    out = []
    for m in seo._LD_JSON_SCRIPT_RE.finditer(html or ""):
        try:
            data = json.loads(m.group(1))
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        if seo._es_website_raiz(data):
            out.append(data)
    return out


class WebSiteEstatico(unittest.TestCase):
    def test_un_website_exacto_por_html_publico(self):
        fallos = []
        for path in paginas_publicas():
            html = path.read_text(encoding="utf-8")
            sitios = websites_en(html)
            if len(sitios) != 1:
                fallos.append(f"{path.name}: {len(sitios)} WebSite")
                continue
            if sitios[0] != seo.JSON_LD_WEBSITE:
                fallos.append(f"{path.name}: WebSite distinto del canónico")
        self.assertEqual(fallos, [], "\n".join(fallos))


class WebSiteSSR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        import db

        db.crear_esquema = lambda: None
        os.environ.setdefault("DATABASE_URL", "postgresql://seo-test/none")
        os.environ.setdefault("SECRET_KEY", "test-seo")
        os.environ.setdefault("ENTORNO", "local")
        import app as appmod

        cls.client = appmod.app.test_client()

    def test_rutas_publicas_ssr_un_website(self):
        fallos = []
        for ruta in RUTAS_SSR:
            resp = self.client.get(ruta)
            if resp.status_code != 200:
                fallos.append(f"{ruta}: HTTP {resp.status_code}")
                continue
            html = resp.get_data(as_text=True)
            sitios = websites_en(html)
            if len(sitios) != 1:
                fallos.append(f"{ruta}: {len(sitios)} WebSite")
                continue
            if sitios[0] != seo.JSON_LD_WEBSITE:
                fallos.append(f"{ruta}: WebSite distinto del canónico")
            # FAQPage / otros schemas pueden coexistir; WebSite no se mezcla
            if ruta == "/faq.html":
                self.assertIn('"@type":"FAQPage"', html)
        self.assertEqual(fallos, [], "\n".join(fallos))

    def test_inyectar_head_unifica_website_previo(self):
        viejo = (
            '<html><head><title>x</title>'
            '<script type="application/ld+json">'
            '{"@context":"https://schema.org","@type":"WebSite","name":"Viejo"}'
            "</script></head><body></body></html>"
        )
        html = seo.inyectar_head(
            viejo,
            titulo="T",
            descripcion="D",
            canonical="https://aion-2-forge.onrender.com/mapa.html",
            lang="es",
            json_ld=seo.json_ld_faq("es"),
        )
        sitios = websites_en(html)
        self.assertEqual(len(sitios), 1)
        self.assertEqual(sitios[0], seo.JSON_LD_WEBSITE)
        self.assertIn('"@type":"FAQPage"', html)
        self.assertEqual(html.count('type="application/ld+json"'), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
