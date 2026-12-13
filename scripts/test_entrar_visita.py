"""Bucle de login, bloqueo Meta y filtro de bots en /api/visita."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DATABASE_URL", "postgresql://seo-test/none")
os.environ.setdefault("SECRET_KEY", "test-entrar-visita")
os.environ.setdefault("ENTORNO", "local")

import db  # noqa: E402

db.crear_esquema = lambda: None

import app as appmod  # noqa: E402
import visitas_meta  # noqa: E402


class OrigenYBot(unittest.TestCase):
    def test_es_bot(self):
        self.assertTrue(visitas_meta.es_bot("meta-externalagent/1.1"))
        self.assertTrue(visitas_meta.es_bot("Mozilla/5.0 (compatible; Googlebot/2.1)"))
        self.assertTrue(visitas_meta.es_bot("bingbot"))
        self.assertTrue(visitas_meta.es_bot("HeadlessChrome/120"))
        self.assertFalse(visitas_meta.es_bot("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"))

    def test_origen_buscadores(self):
        self.assertEqual(visitas_meta.origen_de("https://www.google.com/"), "google")
        self.assertEqual(visitas_meta.origen_de("www.bing.com"), "bing")
        self.assertEqual(visitas_meta.origen_de("duckduckgo.com"), "duckduckgo")
        self.assertEqual(visitas_meta.origen_de("yandex.ru"), "yandex")
        self.assertEqual(visitas_meta.origen_de("search.seznam.cz"), "seznam")
        self.assertEqual(visitas_meta.origen_de("m.search.daum.net"), "daum")
        self.assertEqual(visitas_meta.origen_de("search.naver.com"), "naver")
        self.assertEqual(visitas_meta.origen_de("www.baidu.com"), "baidu")
        self.assertEqual(visitas_meta.origen_de("www.ecosia.org"), "ecosia")
        self.assertEqual(visitas_meta.origen_de("www.qwant.com"), "qwant")
        self.assertEqual(visitas_meta.origen_de("search.yahoo.com"), "yahoo")


class EntrarHttp(unittest.TestCase):
    def setUp(self):
        self.client = appmod.app.test_client()

    def test_meta_externalagent_403(self):
        r = self.client.get(
            "/entrar.html",
            headers={"User-Agent": "meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)"},
        )
        self.assertEqual(r.status_code, 403)

    def test_volver_anidado_301_limpio(self):
        r = self.client.get("/entrar.html?volver=/entrar.html?volver=/tops.html")
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r.headers.get("Location"), "/entrar.html")

    def test_volver_anidado_conserva_lang(self):
        r = self.client.get("/entrar.html?lang=en&volver=/entrar.html%3Fvolver%3D%2F")
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r.headers.get("Location"), "/entrar.html?lang=en")

    def test_volver_normal_ok(self):
        r = self.client.get("/entrar.html?volver=/tops.html")
        self.assertEqual(r.status_code, 200)

    def test_visita_bot_no_cuenta(self):
        consultas = []

        def uno(sql, params=()):
            consultas.append(sql)
            if "sum" in sql.lower():
                return {"n": 42}
            raise AssertionError("bot no debe escribir visitas: " + sql)

        with patch.object(db, "uno", uno):
            r = self.client.post(
                "/api/visita",
                json={"ruta": "/tops.html", "vid": "abc", "origen": "directo"},
                headers={"User-Agent": "facebookexternalhit/1.1"},
            )
        self.assertEqual(r.status_code, 200)
        body = r.get_json()
        self.assertEqual(body.get("contado"), False)
        self.assertEqual(body.get("total"), 42)
        self.assertEqual(len(consultas), 1)
        self.assertIn("sum", consultas[0].lower())

    def test_visita_entrar_ambito_login_no_contenido(self):
        """entrar.html se puede registrar, pero el ambito de audiencia es login."""
        self.assertEqual(
            "login" if "/entrar.html" == visitas_meta.RUTA_LOGIN else "contenido",
            "login",
        )


if __name__ == "__main__":
    unittest.main()
