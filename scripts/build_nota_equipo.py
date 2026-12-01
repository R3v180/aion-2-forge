"""Pasa la tabla pública de kisk.app/scoring a data/nota-equipo.json.

La página guardada está en cache/kisk-score.html (no se sube). El JSON sí:
es la cuota de los mejores de Corea por clase y hueco, foto del 2026-10-19.
No incluye el valor máximo de cada tirada, así que no se fabrica una nota.
"""
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = RAIZ / "cache" / "kisk-score.html"
SALIDA = RAIZ / "data" / "nota-equipo.json"

SLOT = {
    "Weapon": "MainHand",
    "Guard": "SubHand",
    "Torso": "Torso",
    "Pants": "Pants",
    "Helmet": "Helmet",
    "Shoulders": "Shoulder",
    "Gloves": "Gloves",
    "Boots": "Boots",
    "Cape": "Cape",
    "Necklace": "Necklace",
    "Earrings": "Earring",
    "Rings": "Ring",
    "Bracelet": "Bracelet",
}
ALIAS = {"status effect accuracy": "abnormalaccuracy"}
ORDEN = ["MainHand", "SubHand", "Helmet", "Shoulder", "Torso", "Pants", "Gloves", "Boots", "Cape", "Necklace", "Earring", "Ring", "Bracelet"]


def main():
    html = HTML.read_text(encoding="utf-8")
    est = json.loads((RAIZ / "data" / "estadisticas.json").read_text(encoding="utf-8"))
    por_en = {(v.get("en") or "").strip().lower(): k for k, v in est.items() if v.get("en")}
    partes = re.split(r'<section class="class ([a-z]+)">', html)
    clases = {}
    muestra = {}
    for i in range(1, len(partes), 2):
        clase, cuerpo = partes[i], partes[i + 1]
        if clase == "fighter":
            continue
        m = re.search(r"What (\d+) top", cuerpo)
        if m:
            muestra[clase] = int(m.group(1))
        huecos = {}
        for slot, celda in re.findall(r"<tr><td>([^<]+)</td><td>(.*?)</td></tr>", cuerpo):
            clave = SLOT.get(slot)
            if not clave:
                raise SystemExit("hueco sin mapa: " + slot)
            lineas = []
            for nombre, pct in re.findall(r"([^<,]+?)\s*<span class=\"note\">(\d+)%</span>", celda):
                nombre = nombre.strip()
                sid = ALIAS.get(nombre.lower()) or por_en.get(nombre.lower())
                if not sid:
                    raise SystemExit("stat sin id: " + nombre)
                lineas.append({"id": sid, "p": int(pct)})
            huecos[clave] = lineas
        faltan = [s for s in ORDEN if s not in huecos]
        if faltan:
            raise SystemExit(clase + " sin " + ",".join(faltan))
        clases[clase] = {s: huecos[s] for s in ORDEN}
    doc = {
        "fuente": "https://kisk.app/scoring",
        "fecha": "2026-10-19",
        "muestra": muestra,
        "clases": clases,
    }
    SALIDA.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"escrito {SALIDA.name} clases={len(clases)} bytes={SALIDA.stat().st_size}")


if __name__ == "__main__":
    main()
