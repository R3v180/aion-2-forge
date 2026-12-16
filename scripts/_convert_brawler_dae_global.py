# -*- coding: utf-8 -*-
"""Convierte personal/planes/brawler-daevanion-global.json al formato web
data/daevanion/<clase>.json. Solo Luchador.

Grado Global 0/1/2/3/4 → g web 0/11/21/31/41.
tipo skill → skilllevel; efectos → ef {h,n} / {s,v}.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "personal" / "planes" / "brawler-daevanion-global.json"
DST = RAIZ / "data" / "daevanion" / "brawler.json"
BACKUP_DIR = RAIZ / "data" / "daevanion" / "_kr_tw_chatgpt"

GRADO_WEB = {0: 0, 1: 11, 2: 21, 3: 31, 4: 41}
# Misma moneda canónica que ranger/chanter (Ariel=conquista, Azphel=batalla).
# Marchutan es tablero Global extra: clave propia, no mezclar con Ariel.
MONEDA_WEB = {
    "normal": "daevanion_crystal",
    "daevanion_crystal": "daevanion_crystal",
    "ariel": "conquest_crystal",
    "conquest_crystal": "conquest_crystal",
    "azphel": "battle_crystal",
    "battle_crystal": "battle_crystal",
    "marchutan": "marchutan_crystal",
}
ICONO = {
    0: "UT_FWindow_Daevanion_Node_Start_Sprite",
    1: "UT_FWindow_Daevanion_Node_Common_Sprite",
    2: "UT_FWindow_Daevanion_Node_Rare_Sprite",
    3: "UT_FWindow_Daevanion_Node_Legend_Sprite",
    4: "UT_FWindow_Daevanion_Node_Unique_Sprite",
}


def ef_web(efectos: list, tipo: str) -> list:
    out = []
    for e in efectos or []:
        if not isinstance(e, dict):
            continue
        if e.get("skill") is not None or tipo in ("skill", "skilllevel"):
            sid = str(e.get("skill") or "")
            if sid:
                out.append({"h": sid, "n": int(e.get("value") or 1)})
        elif e.get("stat") is not None:
            out.append({"s": str(e["stat"]), "v": int(e.get("value") or 0)})
    return out


def nodo_web(n: dict) -> dict:
    grado = int(n.get("grado") or 0)
    tipo = str(n.get("tipo") or "stat")
    if tipo == "skill":
        tipo = "skilllevel"
    nombre = str(n.get("nombre") or n.get("nombre_api") or "")
    return {
        "id": str(n["id"]),
        "f": int(n["f"]),
        "c": int(n["c"]),
        "g": GRADO_WEB.get(grado, 11),
        "tipo": tipo,
        "coste": int(n.get("coste") or 0),
        "icono": ICONO.get(grado, ICONO[1]),
        "nombre": {"es": nombre, "en": nombre},
        "ef": ef_web(n.get("efectos") or [], str(n.get("tipo") or "")),
    }


def tablero_web(t: dict) -> dict:
    nodos = [nodo_web(n) for n in (t.get("nodos") or [])]
    inicio = next((n for n in nodos if n["tipo"] == "start"), None)
    nombre = str(t.get("nombre") or "")
    moneda = str(t.get("moneda") or "normal")
    return {
        "id": str(t["id"]),
        "nombre": {"es": nombre, "en": nombre},
        "nivel": int(t.get("nivel") or 0),
        "punto": MONEDA_WEB.get(moneda, moneda),
        "inicio": str(t["inicio"]) if t.get("inicio") is not None else (inicio["id"] if inicio else None),
        "nodos": nodos,
    }


def main() -> None:
    if not SRC.exists():
        raise SystemExit(f"No está {SRC}")
    src = json.loads(SRC.read_text(encoding="utf-8"))
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if DST.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(DST, BACKUP_DIR / f"brawler-{stamp}.json")
        # también copia estable
        shutil.copy2(DST, BACKUP_DIR / "brawler.json")

    tableros = [tablero_web(t) for t in src.get("tableros") or []]
    # Comprobaciones
    esperados = {91: 89, 92: 89, 93: 89, 94: 117, 95: 153, 96: 153, 97: 153}
    for t in tableros:
        tid = int(t["id"])
        n = len(t["nodos"])
        exp = esperados.get(tid)
        if exp and n != exp:
            raise SystemExit(f"Tablero {tid}: {n} nodos, esperados {exp}")
        starts = [x for x in t["nodos"] if x["tipo"] == "start"]
        if len(starts) != 1:
            raise SystemExit(f"Tablero {tid}: {len(starts)} inicios")
        s = starts[0]
        fs = [x["f"] for x in t["nodos"]]
        cs = [x["c"] for x in t["nodos"]]
        # centro del bounding box
        mid_f = (min(fs) + max(fs)) // 2
        mid_c = (min(cs) + max(cs)) // 2
        if s["f"] != mid_f or s["c"] != mid_c:
            print(f"AVISO {tid}: inicio ({s['f']},{s['c']}) vs centro bbox ({mid_f},{mid_c})")

    out = {
        "clase": "brawler",
        "fuente": "ncsoft-armory-global-eu-2026-12-16",
        "nota": "Convertido desde personal/planes/brawler-daevanion-global.json (API EU es-es).",
        "tableros": tableros,
    }
    DST.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("OK", DST)
    for t in tableros:
        print(t["id"], t["nombre"]["es"], len(t["nodos"]), "inicio", t["inicio"])


if __name__ == "__main__":
    main()
