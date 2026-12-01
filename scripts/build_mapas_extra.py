# -*- coding: utf-8 -*-
"""Mapas que gaming.tools no lista como mundo y los que se quedaron sin imagen.

El piso B del Abismo medio (mundo 21) no está en el índice de aion2.gaming.tools.
La imagen es la del cliente que publica questlog.gg. Los puntos, la API pública
de aion2hub.me (mundo 21, espacio de imagen). Las diez instancias que sí están
en gaming.tools pero no tenían grupos de bichos se publican igual: tienen teselas.
"""
from __future__ import annotations

import json
import shutil
from collections import defaultdict
from pathlib import Path

import importlib.util

RAIZ = Path(__file__).resolve().parents[1]
CACHE = RAIZ / "cache"
MAPAS = RAIZ / "data" / "mapa"
LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")
SLUG_B = "chaotic-middle-reshanta-b"
INSTANCIAS = ("50", "60", "61", "62", "63", "64", "200003", "310062", "500040", "600061")
CAPA_MARCA = {
    "monolith": "monolitos",
    "lord-monolith": "monolitos",
    "teleport": "kibelisks",
    "od": "recoleccion",
    "dungeon-entrance": "mazmorras",
    "flight-circle": "lugares",
    "abyss-artifact": "lugares",
    "shop": "lugares",
    "shop-conversion": "lugares",
    "storage": "lugares",
}
NOMBRE_B = {
    "es": "Reshanta Medio del Caos (B)",
    "en": "Chaotic Middle Reshanta (B)",
    "fr": "Reshanta Intermédiaire du Chaos (B)",
    "de": "Chaotische Mittlere Ebene von Reshanta (B)",
    "pt": "Piso Intermediário de Reshanta do Caos (B)",
    "ru": "Средний уровень Арэшурата хаоса (B)",
    "ko": "혼돈의 에레슈란타 중층 (B)",
    "ja": "混沌のエレシュランタ中層 (B)",
}


def _mod(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GT = _mod("gt", RAIZ / "scripts" / "build_mapas_gt.py")
BF = GT.BF


def _vacio():
    return {
        "recoleccion": [], "mascotas": [], "jefes": [], "cubos": [], "rastros": [],
        "kibelisks": [], "lugares": [], "mazmorras": [], "grietas": [], "monolitos": [],
    }


def _counts(capas: dict) -> dict:
    return {k: sum(len(it.get("pts") or []) for it in (capas.get(k) or [])) for k in _vacio()}


def _anadir_indice(entrada: dict):
    indice = json.loads((MAPAS / "indice.json").read_text(encoding="utf-8"))
    for mapa in indice["mapas"]:
        if mapa["slug"] == entrada["slug"]:
            mapa["nombre"] = entrada["nombre"]
            mapa["fac"] = entrada["fac"]
            mapa["counts"] = entrada["counts"]
            break
    else:
        indice["mapas"].append(entrada)
    (MAPAS / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _pixel(wx, wy, bounds, src_w, src_h, out_w, out_h):
    pts = GT.pts_de({"positions": [wx, wy]}, bounds, src_w, src_h, out_w, out_h)
    return pts[0] if pts else None


def instancias(puntos: dict):
    en = BF.decode(json.loads((CACHE / "gt-map-index.d.json").read_text(encoding="utf-8")))
    por_id = {str(row.get("id")): row for row in en["maps"]}
    idiomas = {"en": en}
    for lang in LANGS:
        if lang == "en":
            continue
        ruta = CACHE / f"gt-map-index-{lang}.d.json"
        if not ruta.is_file():
            continue
        try:
            idiomas[lang] = BF.decode(json.loads(ruta.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, IndexError, KeyError, TypeError):
            pass
    por_lang = {
        lang: {str(row.get("id")): row.get("name") or "" for row in (doc.get("maps") or [])}
        for lang, doc in idiomas.items()
    }
    for mid in INSTANCIAS:
        row = por_id.get(mid)
        if not row:
            print("sin indice", mid, flush=True)
            continue
        mm = row.get("map") or {}
        gtpk = CACHE / "gt-tiles" / Path(mm.get("tilePackPath") or "").name
        djson = CACHE / "gt-maps" / f"{mid}.d.json"
        if not gtpk.is_file():
            print("sin teselas", mid, flush=True)
            continue
        nombre = row.get("name") or mid
        slug = GT.slugify(nombre, mid)
        webp = MAPAS / f"{slug}.webp"
        if webp.is_file() and webp.stat().st_size > 1000:
            from PIL import Image
            with Image.open(webp) as im:
                size = im.size
        else:
            size = GT.stitch(gtpk.read_bytes(), webp)
        if not size:
            print("stitch", mid, flush=True)
            continue
        out_w, out_h = size
        src_w = int(mm.get("imageWidth") or out_w)
        src_h = int(mm.get("imageHeight") or out_h)
        bounds = mm.get("bounds") or {}
        capas = _vacio()
        cubos = defaultdict(list)
        cuenta_npc = 0
        if djson.is_file() and bounds:
            data = BF.decode(json.loads(djson.read_text(encoding="utf-8")))
            for punto in data.get("points") or []:
                if not isinstance(punto, dict) or "x" not in punto or "y" not in punto:
                    continue
                pix = _pixel(punto["x"], punto["y"], bounds, src_w, src_h, out_w, out_h)
                if not pix:
                    continue
                npc = str((punto.get("entity") or {}).get("id") or "")
                if npc.isdigit():
                    cuenta_npc += 1
                    dest = puntos.setdefault(npc, {}).setdefault(slug, {"pts": [], "s": "", "en": ""})
                    dest["pts"].append(pix)
                    dest["en"] = (punto.get("entity") or {}).get("name") or dest["en"]
                titulo = punto.get("name") or " ".join(punto.get("types") or []) or "Punto"
                cubos[titulo].append(pix)
            for grupo in data.get("groups") or []:
                if not grupo.get("positions"):
                    continue
                pts = GT.pts_de(grupo, bounds, src_w, src_h, out_w, out_h)
                npc = str(grupo.get("npcId") or "")
                if npc.isdigit() and pts:
                    cuenta_npc += 1
                    ent = grupo.get("entity") or {}
                    dest = puntos.setdefault(npc, {}).setdefault(slug, {"pts": [], "s": "", "en": ""})
                    dest["pts"].extend(pts)
                    dest["en"] = ent.get("name") or dest["en"]
                elif pts:
                    cubos[grupo.get("name") or npc or "Punto"].extend(pts)
        for titulo, pts in cubos.items():
            capas["lugares"].append({
                "id": GT.slugify(titulo, mid),
                "n": titulo,
                "pts": pts,
            })
        fac = row.get("group") or "instance"
        if fac not in ("elyos", "asmodian", "abyss"):
            fac = "instance"
        zona = {
            "slug": slug,
            "nombre": nombre,
            "fac": fac,
            "crs": out_w,
            "img": f"data/mapa/{slug}.webp",
            "capas": capas,
        }
        (MAPAS / f"{slug}.json").write_text(json.dumps(zona, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        _anadir_indice({
            "slug": slug,
            "nombre": GT.indice_nombres(por_lang, mid, nombre),
            "fac": fac,
            "counts": _counts(capas),
        })
        print(f"{slug} {out_w}x{out_h} npcs {cuenta_npc} lugares {len(capas['lugares'])}", flush=True)


def reshanta_b(puntos: dict):
    src = CACHE / "ql-reshanta-b.webp"
    if not src.is_file():
        raise SystemExit("falta cache/ql-reshanta-b.webp")
    dest = MAPAS / f"{SLUG_B}.webp"
    if not dest.is_file() or dest.stat().st_size < 1000:
        shutil.copyfile(src, dest)
    data = json.loads((CACHE / "hub-b-full.json").read_text(encoding="utf-8"))
    marcas = (data.get("stats") or {}).get("markers") or []
    capas = _vacio()
    grupos = defaultdict(list)
    for marca in marcas:
        try:
            x = int(round(float(marca["x"])))
            y = int(round(float(marca["y"])))
        except (KeyError, TypeError, ValueError):
            continue
        if x < -20 or y < -20 or x > 2068 or y > 2068:
            continue
        npc = str((marca.get("link") or {}).get("slug") or "")
        if npc.isdigit():
            dest_p = puntos.setdefault(npc, {}).setdefault(SLUG_B, {"pts": [], "s": "", "en": ""})
            dest_p["pts"].append([x, y])
            dest_p["en"] = marca.get("name") or dest_p["en"]
        capa = CAPA_MARCA.get(marca.get("category") or "")
        if capa:
            grupos[(capa, marca.get("name") or capa)].append([x, y])
    for (capa, titulo), pts in grupos.items():
        capas[capa].append({
            "id": GT.slugify(titulo, "21"),
            "n": titulo,
            "pts": pts,
        })
    zona = {
        "slug": SLUG_B,
        "nombre": NOMBRE_B["en"],
        "fac": "abyss",
        "crs": 2048,
        "img": f"data/mapa/{SLUG_B}.webp",
        "capas": capas,
    }
    (MAPAS / f"{SLUG_B}.json").write_text(json.dumps(zona, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _anadir_indice({
        "slug": SLUG_B,
        "nombre": NOMBRE_B,
        "fac": "abyss",
        "counts": _counts(capas),
    })
    npcs = len(puntos and {npc for npc, zonas in puntos.items() if SLUG_B in zonas})
    print(f"{SLUG_B} marcas {len(marcas)} npcs {npcs}", flush=True)


def main():
    ruta = CACHE / "gt-puntos.json"
    puntos = json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}
    instancias(puntos)
    reshanta_b(puntos)
    ruta.write_text(json.dumps(puntos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("puntos", len(puntos), flush=True)


if __name__ == "__main__":
    main()
