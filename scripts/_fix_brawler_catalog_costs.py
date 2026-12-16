# -*- coding: utf-8 -*-
"""Rellena coste[] del catálogo Luchador con la fórmula oficial del juego
(verificada contra ranger/chanter) y niveles de apertura de aion2data/cliente.

NO modifica otras clases.
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CAT = RAIZ / "data" / "catalogo" / "brawler.json"

# Apertura por ID (fuente: datos de cliente / aion2data, cruzado con nombres NCSOFT).
ABRE = {
    "19010000": 1,   # Aluvión
    "19040000": 1,   # Ataque circular
    "19130000": 1,   # Frenesí
    "19070000": 3,   # Golpe de Vendaval
    "19420000": 4,   # Golpe encadenado
    "19250000": 5,   # Ráfaga de Tifón
    "19170000": 7,   # Patada barredora
    "19090000": 8,   # Golpe de superficie
    "19230000": 10,  # Embestida con el hombro
    "19200000": 12,  # Puño explosivo
    "19160000": 14,  # Golpe ascendente
    "19450000": 16,  # Eliminación de impacto
    "19730000": 1,   # Cambiar Mente
    "19710000": 6,   # Mantener la primera línea
    "19720000": 9,   # Avance frontal
    "19740000": 11,  # Presencia Imponente
    "19750000": 13,  # Amplificación de Frenesí
    "19760000": 15,  # Acierto de impacto
    "19780000": 17,  # Frecuencia de impacto
    "19770000": 21,  # Ira masiva
    "19790000": 23,  # Pacto de resurrección
    "19800000": 25,  # Aligeramiento
    # Estigmas: Ascensión grado 3 / nivel 22
    "19290000": 22,
    "19350000": 22,
    "19460000": 22,
    "19300000": 22,
    "19310000": 22,
    "19280000": 22,
    "19330000": 22,
    "19370000": 22,
    "19320000": 22,
    "19360000": 22,
    "19390000": 22,
    "19380000": 22,
    "19400000": 22,
}

# [nivel_hab, skillPoints, stigmaPoints] para activas/pasivas 1..10
# Fórmula publicada (Aion2Data skill-levels) = misma que data/catalogo/ranger.json
ACTIVA_PTS = [0, 1, 1, 1, 2, 2, 2, 4, 4, 4]
# Estigma 1..20 (mismo patrón que ranger stigma)
ESTIGMA_PTS = [1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 4, 4, 4, 4, 4, 8, 8, 8, 8, 8]


def coste_activa(abre: int) -> list:
    out = []
    for nv in range(1, 11):
        pts = ACTIVA_PTS[nv - 1]
        req = abre if nv <= 2 else abre + 3 * (nv - 2)
        out.append([nv, pts, 0, req])
    return out


def coste_estigma(abre: int = 22) -> list:
    return [[nv, 0, ESTIGMA_PTS[nv - 1], abre] for nv in range(1, 21)]


def main() -> None:
    data = json.loads(CAT.read_text(encoding="utf-8"))
    faltan = []
    for h in data["habilidades"]:
        sid = str(h["id"])
        abre = ABRE.get(sid)
        if abre is None:
            faltan.append(sid)
            continue
        if h.get("tipo") == "estigma":
            h["coste"] = coste_estigma(abre)
        else:
            h["coste"] = coste_activa(abre)
        fuentes = list(h.get("fuentes") or [])
        if "coste-formula-oficial-2026-12-16" not in fuentes:
            fuentes.append("coste-formula-oficial-2026-12-16")
        if "apertura-cliente-aion2data" not in fuentes:
            fuentes.append("apertura-cliente-aion2data")
        h["fuentes"] = fuentes
    if faltan:
        raise SystemExit(f"IDs sin apertura: {faltan}")
    CAT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("OK", CAT, "habilidades", len(data["habilidades"]))


if __name__ == "__main__":
    main()
