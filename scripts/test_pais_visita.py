"""País de una IP, sin base de datos y sin guardar la dirección."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import visitas_meta


class PaisVisita(unittest.TestCase):
    def test_paises_conocidos(self):
        self.assertEqual(visitas_meta.pais_de("79.117.10.1"), "ES")
        self.assertEqual(visitas_meta.pais_de("8.8.8.8"), "US")
        self.assertEqual(visitas_meta.pais_de("2001:4860:4860::8888"), "US")

    def test_sin_pais(self):
        self.assertEqual(visitas_meta.pais_de(""), "zz")
        self.assertEqual(visitas_meta.pais_de("x"), "zz")
        self.assertEqual(visitas_meta.pais_de("127.0.0.1"), "zz")
        self.assertEqual(visitas_meta.pais_de("no-es-una-ip"), "zz")


if __name__ == "__main__":
    unittest.main()
