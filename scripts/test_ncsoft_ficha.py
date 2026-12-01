"""Regresiones del reparto publicado por NC: el total ya contiene Daevanion."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import juego
import reglas


class FichaNCTests(unittest.TestCase):
    def test_public_skill_total_round_trips_without_counting_dae_twice(self):
        # Publicados 10/8/7; rangos entrenados 9/7/5, con bonus 1/1/2.
        ficha = {
            "habilidades": {
                "18010000": {"nivel": 10, "aprendida": True, "cat": "activa"},
                "18100000": {"nivel": 8, "aprendida": True, "cat": "activa"},
                "18750000": {"nivel": 7, "aprendida": True, "cat": "pasiva"},
                "18120000": {"nivel": 3, "aprendida": True, "cat": "activa"},
            },
            "bonus": {"18010000": 1, "18100000": 1, "18750000": 2},
            "bonus_equipo": {"18120000": 2},
        }
        result = juego.datos_desde_ficha("chanter", ficha, 22)
        expected = {"18010000": 9, "18100000": 7, "18750000": 5, "18120000": 1}
        for sid, base in expected.items():
            self.assertEqual(result["habilidades"][sid]["nivel"], base)
            self.assertEqual(base + ficha["bonus"].get(sid, 0) + ficha["bonus_equipo"].get(sid, 0),
                             ficha["habilidades"][sid]["nivel"])
            self.assertEqual(result["habilidades"][sid]["esp"], [])
        # No crear tres configuraciones ni afirmar cuál está activa.
        self.assertEqual(result["presets"], [])
        metadata = juego.configuraciones_publicadas()
        self.assertIsNone(metadata["indice_publicado"])
        self.assertFalse(metadata["activa_en_juego_confirmada"])


if __name__ == "__main__":
    unittest.main()
