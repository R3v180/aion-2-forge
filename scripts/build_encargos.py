# -*- coding: utf-8 -*-
"""Catálogo de encargos del Abismo (aion2data) con la receta de una pieza.

Lee cache/a2d-supply-requests.json y cache/a2d-recipes.json, que no se suben.
Escribe data/encargos.json: ids, entrega, recompensas y materiales.
Los nombres salen de data/nombres-cliente.json, no de una traducción nueva.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")
FAC = {"Elyos": "e", "Asmodian": "a"}
TAB = {
    "Emergency": "em",
    "Weekly": "we",
    "Regular: Boss": "bo",
    "Regular: Craft": "cr",
}
REW_AP = 930100003
REW_STONE = 930100023


def cargar(nombre):
    return json.loads((ROOT / nombre).read_text(encoding="utf-8"))


def nombre(items, iid):
    row = items.get(str(iid)) or {}
    n = row.get("n") or {}
    out = {lang: n[lang] for lang in LANGS if n.get(lang)}
    return out


def main():
    supply = cargar("cache/a2d-supply-requests.json")
    recipes = cargar("cache/a2d-recipes.json")
    cliente = cargar("data/nombres-cliente.json")
    items = cliente["items"]

    por_producto = {}
    for row in recipes["records"]:
        pid = int(row["product"]["id"])
        por_producto.setdefault(pid, []).append(row)

    def elegir(rows):
        return sorted(rows, key=lambda r: (int(r.get("proficiency") or 0), len(r["materials"]), int(r["id"])))[0]

    craft = {}
    for pid, rows in por_producto.items():
        row = elegir(rows)
        craft[str(pid)] = {
            "p": row["profession"],
            "n": int(row["count"] or 1),
            "m": [[int(m["id"]), int(m["count"])] for m in row["materials"]],
            "u": row["url"],
        }

    vistos = set()
    encargos = []
    for rec in supply["records"]:
        url = rec["url"]
        if url in vistos:
            raise SystemExit("url repetida: " + url)
        vistos.add(url)
        ap = 0
        stone = 0
        for rew in rec["rewards"]:
            if rew["item"] == "Abyss Points":
                ap = int(rew["amount"])
            elif rew["item"] == "Enhance Stone":
                stone = int(rew["amount"])
            else:
                raise SystemExit("recompensa no prevista: " + rew["item"])
        if not ap:
            raise SystemExit("sin puntos: " + url)
        encargos.append({
            "f": FAC[rec["faction"]],
            "t": TAB[rec["tab"]],
            "c": int(rec["handIn"]),
            "i": [int(it["id"]) for it in rec["items"]],
            "ap": ap,
            "st": stone,
            "u": url,
        })

    necesarios = {REW_AP, REW_STONE}
    for enc in encargos:
        necesarios.update(enc["i"])
    for row in craft.values():
        necesarios.update(mid for mid, _ in row["m"])

    nombres = {}
    sin = []
    for iid in sorted(necesarios):
        n = nombre(items, iid)
        if "en" not in n or "es" not in n:
            sin.append(iid)
            continue
        nombres[str(iid)] = [n.get(lang) or n["en"] for lang in LANGS]

    # Recetas solo de objetos que un encargo pide.
    pedidos = {iid for enc in encargos for iid in enc["i"]}
    craft_out = {k: v for k, v in craft.items() if int(k) in pedidos}

    out = {
        "fuente": "https://aion2data.com/item-collections",
        "recetas": "https://aion2data.com/crafting",
        "cliente": supply.get("clientVersion"),
        "leido": supply.get("readOn"),
        "ap": REW_AP,
        "stone": REW_STONE,
        "nombres": nombres,
        "craft": craft_out,
        "encargos": encargos,
    }
    dest = ROOT / "data" / "encargos.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(
        "encargos", len(encargos),
        "craft", len(craft_out),
        "nombres", len(nombres),
        "sin_nombre", len(sin),
        "bytes", dest.stat().st_size,
    )
    if sin[:8]:
        print("faltan", sin[:8])


if __name__ == "__main__":
    main()
