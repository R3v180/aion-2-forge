"""Sitemap, metas SSR, robots, favicon e IndexNow. No necesita base de datos."""
import json
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DATABASE_URL", "postgresql://seo-test/none")
os.environ.setdefault("SECRET_KEY", "test-seo")
os.environ.setdefault("ENTORNO", "local")

import db  # noqa: E402

db.crear_esquema = lambda: None

import app as appmod  # noqa: E402
import indexnow  # noqa: E402
import seo  # noqa: E402

NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


class SitemapEstatico(unittest.TestCase):
    def test_xml_real_sin_duplicados_viejos(self):
        text = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        root = ET.fromstring(text)
        urls = root.findall("s:url", NS)
        self.assertGreaterEqual(len(urls), 200)
        self.assertLess(len(urls), seo.TOPE_SITEMAP)
        locs = [u.find("s:loc", NS).text for u in urls]
        self.assertEqual(len(locs), len(set(locs)), "cada página una sola vez en el sitemap")
        self.assertTrue(all(u.find("s:lastmod", NS) is not None for u in urls))
        # Canónica en español: sin ?lang= en <loc>
        self.assertTrue(all("lang=" not in (loc or "") for loc in locs))
        self.assertIn('hreflang="en"', text)
        self.assertIn('hreflang="x-default"', text)
        self.assertNotIn("tema.html", text)
        self.assertNotIn("mapa.html?z", text)
        self.assertNotIn("github.io", text)
        self.assertNotIn("build.html?id=", text)
        hubs = [
            "https://aion-2-forge.onrender.com/",
            "https://aion-2-forge.onrender.com/espia.html",
            "https://aion-2-forge.onrender.com/tops.html",
            "https://aion-2-forge.onrender.com/clases.html",
            "https://aion-2-forge.onrender.com/herramientas.html",
            "https://aion-2-forge.onrender.com/builds.html",
            "https://aion-2-forge.onrender.com/noticias.html",
            "https://aion-2-forge.onrender.com/mascotas.html",
        ]
        idx = [locs.index(h) for h in hubs]
        self.assertEqual(idx, sorted(idx))
        self.assertLess(text.index("dinamico: builds y noticias"), text.index("mascotas.html"))


class HeadYSchema(unittest.TestCase):
    def test_og_twitter_e_idioma_real(self):
        html = seo.inyectar_head(
            "<html lang=\"es\"><head><title>x</title></head><body></body></html>",
            titulo='Build "A"',
            descripcion="Ficha en coreano",
            canonical="https://aion-2-forge.onrender.com/build.html?id=3&lang=ko",
            lang="ko",
            json_ld=seo.json_ld_faq("ko"),
        )
        self.assertIn('property="og:url" content="https://aion-2-forge.onrender.com/build.html?id=3&amp;lang=ko"', html)
        self.assertIn('property="og:type" content="website"', html)
        self.assertIn('property="og:locale" content="ko_KR"', html)
        self.assertIn('name="twitter:title"', html)
        self.assertIn('name="twitter:description" content="Ficha en coreano"', html)
        self.assertIn('"inLanguage":"ko"', html)
        self.assertNotIn('"inLanguage":"es"', html)
        self.assertEqual(html.count('property="og:locale"'), 1)
        self.assertEqual(html.count(seo.script_json_ld_website()), 1)
        self.assertIn('"@type":"FAQPage"', html)


class Dinamico(unittest.TestCase):
    def test_builds_publicas_es_en_y_noticia_en_su_idioma(self):
        class Fake:
            def todos(self, sql, params=()):
                if "FROM builds" in sql:
                    self.limite_builds = params[0]
                    return [{"id": 9, "actualizado": datetime(2026, 11, 20, tzinfo=timezone.utc)}]
                return [{
                    "id": "ab" * 8,
                    "idioma": "fr",
                    "actualizado": datetime(2026, 11, 15, tzinfo=timezone.utc),
                    "publicado": datetime(2026, 11, 1, tzinfo=timezone.utc),
                }]

        db = Fake()
        xml = seo.entradas_dinamicas(db, cupo=3)
        self.assertEqual(db.limite_builds, 3)  # 1 URL por build; pide hasta el cupo
        self.assertIn("build.html?id=9</loc>", xml)
        self.assertNotIn("build.html?id=9&amp;lang=en</loc>", xml)
        self.assertIn('hreflang="en" href="https://aion-2-forge.onrender.com/build.html?id=9&amp;lang=en"', xml)
        self.assertEqual(xml.count("build.html?id=9</loc>"), 1)
        self.assertIn("noticia.html?id=abababababababab&amp;lang=fr", xml)
        self.assertIn("<lastmod>2026-11-20</lastmod>", xml)
        self.assertIn("<lastmod>2026-11-15</lastmod>", xml)
        self.assertNotIn("tema.html", xml)

    def test_sin_cupo_no_hay_urls(self):
        class Fake:
            def todos(self, sql, params=()):
                raise AssertionError("no debía consultar")

        self.assertEqual(seo.entradas_dinamicas(Fake(), cupo=0), "")


class IndexNow(unittest.TestCase):
    def test_sin_clave_no_falla(self):
        with patch.dict(os.environ, {"INDEXNOW_KEY": ""}, clear=False), \
                patch.object(indexnow, "CLAVE_DEFECTO", ""):
            self.assertEqual(indexnow.clave(), "")
            self.assertEqual(indexnow.notificar(["https://aion-2-forge.onrender.com/"]), {
                "ok": False, "omitido": "sin_clave", "enviadas": 0, "lotes": 0,
            })

    def test_post_por_lotes(self):
        enviados = []

        class Resp:
            status = 200

            def read(self):
                return b""

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout=0):
            enviados.append(json.loads(req.data.decode()))
            return Resp()

        urls = [f"https://aion-2-forge.onrender.com/n{i}.html" for i in range(5)]
        with patch.dict(os.environ, {"INDEXNOW_KEY": "abc12345"}, clear=False), \
                patch.object(indexnow, "LOTE", 2), \
                patch.object(indexnow, "urlopen", fake_urlopen):
            res = indexnow.notificar(urls)
        self.assertTrue(res["ok"])
        self.assertEqual(res["enviadas"], 5)
        self.assertEqual(len(enviados), 3)
        self.assertEqual(enviados[0]["host"], "aion-2-forge.onrender.com")
        self.assertEqual(enviados[0]["key"], "abc12345")
        self.assertEqual(len(enviados[0]["urlList"]), 2)
        self.assertTrue(enviados[0]["keyLocation"].endswith("/abc12345.txt"))


class Rutas(unittest.TestCase):
    def setUp(self):
        self.client = appmod.app.test_client()
        self._env = {
            "NAVER_SITE_VERIFICATION": os.environ.get("NAVER_SITE_VERIFICATION"),
            "BING_SITE_VERIFICATION": os.environ.get("BING_SITE_VERIFICATION"),
            "YANDEX_VERIFICATION": os.environ.get("YANDEX_VERIFICATION"),
            "INDEXNOW_KEY": os.environ.get("INDEXNOW_KEY"),
        }
        for k in self._env:
            os.environ.pop(k, None)

    def tearDown(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_robots_home_favicon_y_build(self):
        robots = self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        cuerpo = robots.get_data(as_text=True)
        self.assertIn("Allow: /", cuerpo)
        self.assertNotIn("Allow: /espia.html", cuerpo)
        self.assertNotIn("certero.html", cuerpo)
        for ruta in ("/api/", "/entrar.html", "/panel.html", "/panel-super.html", "/mis-builds.html", "/nueva-build.html"):
            self.assertIn(f"Disallow: {ruta}", cuerpo)
        self.assertIn("Sitemap: https://aion-2-forge.onrender.com/sitemap.xml", cuerpo)

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertEqual(home.headers.get("Content-Type"), "text/html; charset=utf-8")
        html = home.get_data(as_text=True)
        self.assertIn('property="og:url" content="https://aion-2-forge.onrender.com/"', html)
        self.assertIn('property="og:locale" content="es_ES"', html)
        self.assertIn('property="og:site_name" content="Aion 2 Forge"', html)
        self.assertIn('"@type":"WebSite"', html)
        self.assertIn('"name":"Aion 2 Forge"', html)
        self.assertIn('name="twitter:title"', html)
        self.assertIn("google-site-verification", html)
        self.assertNotIn("naver-site-verification", html)
        self.assertIn('"inLanguage":"es"', html)

        os.environ["NAVER_SITE_VERIFICATION"] = "naver1234"
        os.environ["BING_SITE_VERIFICATION"] = "BING0123456789AB"
        os.environ["YANDEX_VERIFICATION"] = "yandex123456"
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('name="naver-site-verification" content="naver1234"', html)
        self.assertIn('name="msvalidate.01" content="BING0123456789AB"', html)
        self.assertIn('name="yandex-verification" content="yandex123456"', html)
        self.assertLess(html.index("google-site-verification"), html.index("naver-site-verification"))

        ico = self.client.get("/favicon.ico")
        self.assertEqual(ico.status_code, 200)
        self.assertEqual(ico.headers.get("Content-Type"), "image/svg+xml")
        self.assertTrue(ico.get_data().startswith(b"<svg"))

        self.assertEqual(self.client.get("/build.html").status_code, 301)
        self.assertEqual(self.client.get("/build.html").headers.get("Location"), "/builds.html")
        en = self.client.get("/build.html?lang=fr")
        self.assertEqual(en.status_code, 301)
        self.assertEqual(en.headers.get("Location"), "/builds.html?lang=fr")
        self.assertEqual(self.client.get("/build.html?id=abc").headers.get("Location"), "/builds.html")

        def uno(*a, **k):
            return None

        with patch.object(db, "uno", uno):
            self.assertEqual(self.client.get("/build.html?id=4").status_code, 404)

        os.environ["INDEXNOW_KEY"] = "abc12345"
        clave = self.client.get("/abc12345.txt")
        self.assertEqual(clave.status_code, 200)
        self.assertEqual(clave.get_data(as_text=True).strip(), "abc12345")
        self.assertEqual(self.client.get("/otra-clave.txt").status_code, 404)
        self.assertEqual(self.client.get("/robots.txt").status_code, 200)

    def test_sitemap_en_vivo_inserta_antes_de_mascotas(self):
        def todos(sql, params=()):
            if "FROM builds" in sql:
                return [{"id": 7, "actualizado": datetime(2026, 11, 20, tzinfo=timezone.utc)}]
            if "FROM noticias" in sql:
                return [{
                    "id": "cd" * 8,
                    "idioma": "en",
                    "actualizado": datetime(2026, 11, 2, tzinfo=timezone.utc),
                    "publicado": datetime(2026, 10, 1, tzinfo=timezone.utc),
                }]
            return []

        with patch.object(db, "todos", todos):
            r = self.client.get("/sitemap.xml")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("Content-Type"), "application/xml; charset=utf-8")
        text = r.get_data(as_text=True)
        ET.fromstring(text)
        self.assertIn("build.html?id=7</loc>", text)
        self.assertNotIn("build.html?id=7&amp;lang=en</loc>", text)
        self.assertIn('hreflang="en" href="https://aion-2-forge.onrender.com/build.html?id=7&amp;lang=en"', text)
        self.assertIn("noticia.html?id=cdcdcdcdcdcdcdcd&amp;lang=en", text)
        self.assertLess(text.index("build.html?id=7"), text.index("mascotas.html"))
        self.assertNotIn("tema.html?id=", text)
        self.assertEqual(r.headers.get("Content-Type").lower().count("charset="), 1)


if __name__ == "__main__":
    unittest.main()
