# -*- coding: utf-8 -*-
"""Mapas que aion2data no dibuja: Poeta, Ishalgen, Abismo exterior y mazmorras.

Las imágenes salen de los paquetes de teselas de aion2.gaming.tools.
Los puntos de los bichos, del mismo archivo interactive-map, pasados al
espacio de píxeles del webp. El resultado intermedio queda en cache/gt-puntos.json
para que build_fuentes_mapa.py lo una al índice.
"""
from __future__ import annotations

import io
import json
import re
import struct
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

import importlib.util

RAIZ = Path(__file__).resolve().parents[1]
CACHE = RAIZ / "cache"
MAPAS = RAIZ / "data" / "mapa"
CDN = "https://cdn-hosted.gaming.tools/aion2"
UA = "Aion2Forge/1.0 (+https://aion-2-forge.onrender.com)"
LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")
# Estos seis ya tienen imagen y puntos calibrados. No se regeneran.
YA = {
    "1010", "1011", "1110", "1111", "20", "22",
}
SLUG_FIJO = {
    "1000": "poeta",
    "1100": "ishalgen",
    "23": "chaotic-outer-reshanta",
}
MAX_LADO = 2048

_espera = threading.Lock()
_ultimo = [0.0]


def _decode_mod():
    spec = importlib.util.spec_from_file_location("bf", RAIZ / "scripts" / "build_fuentes_mapa.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BF = _decode_mod()


def _pausa():
    with _espera:
        falta = 0.18 - (time.monotonic() - _ultimo[0])
        if falta > 0:
            time.sleep(falta)
        _ultimo[0] = time.monotonic()


def bajar(path: str, dest: Path) -> str:
    if dest.is_file() and dest.stat().st_size > 40:
        return "cache"
    dest.parent.mkdir(parents=True, exist_ok=True)
    for intento in range(4):
        _pausa()
        req = urllib.request.Request(CDN + path, headers={
            "User-Agent": UA,
            "Referer": "https://aion2.gaming.tools/",
            "Accept": "*/*",
        })
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                cuerpo = resp.read()
            if len(cuerpo) < 40:
                return "corto"
            dest.write_bytes(cuerpo)
            return "ok"
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return "404"
            time.sleep(2 * (intento + 1))
        except OSError:
            time.sleep(1.5 * (intento + 1))
    return "error"


def slugify(nombre: str, mid: str) -> str:
    if mid in SLUG_FIJO:
        return SLUG_FIJO[mid]
    base = re.sub(r"[^a-z0-9]+", "-", (nombre or "").lower()).strip("-")
    return base or f"mapa-{mid}"


def indice_nombres(lang_rows: dict, mid: str, en_name: str) -> dict:
    out = {}
    for lang in LANGS:
        fila = (lang_rows.get(lang) or {}).get(mid)
        txt = (fila or en_name or "").strip()
        if txt:
            out[lang] = txt
    if "en" not in out and en_name:
        out["en"] = en_name
    for lang in LANGS:
        out.setdefault(lang, out.get("en") or en_name)
    return out


def stitch(blob: bytes, dest: Path) -> tuple[int, int] | None:
    if len(blob) < 48:
        return None
    magic, version, count, tile, _minimum, maximum, width, height, entry_size, offset, _, _ = struct.unpack_from("<12I", blob)
    if magic != 0x4B505447 or version != 2 or tile != 512 or entry_size != 24:
        return None
    canvas = Image.new("RGB", (width, height), (244, 236, 220))
    for index in range(count):
        z, x, y, start, length = struct.unpack_from("<B3xIIQI", blob, offset + index * entry_size)
        if z != maximum or length <= 0 or start + length > len(blob):
            continue
        try:
            tile_im = Image.open(io.BytesIO(blob[start:start + length])).convert("RGB")
        except OSError:
            continue
        canvas.paste(tile_im, (x * tile, y * tile))
    if max(canvas.size) > MAX_LADO:
        canvas.thumbnail((MAX_LADO, MAX_LADO), Image.Resampling.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest, "WEBP", quality=76, method=4)
    return canvas.size


def pts_de(grupo, bounds, src_w, src_h, out_w, out_h) -> list:
    pos = grupo.get("positions") or []
    if not isinstance(pos, list) or len(pos) < 2:
        return []
    numeros = []
    if pos and isinstance(pos[0], dict):
        for p in pos:
            if "x" in p and "y" in p:
                numeros.extend([p["x"], p["y"]])
    else:
        numeros = pos
    minx = float(bounds["minX"])
    miny = float(bounds["minY"])
    maxx = float(bounds["maxX"])
    maxy = float(bounds["maxY"])
    sx = (maxx - minx) or 1
    sy = (maxy - miny) or 1
    fx = out_w / src_w
    fy = out_h / src_h
    out = []
    vistos = set()
    for i in range(0, len(numeros) - 1, 2):
        try:
            wx = float(numeros[i])
            wy = float(numeros[i + 1])
        except (TypeError, ValueError):
            continue
        px = (wx - minx) / sx * src_w * fx
        py = (wy - miny) / sy * src_h * fy
        # toLatLng usa un solo crs (el ancho): la Y se guarda en esa misma escala.
        py_crs = py * out_w / out_h
        key = (int(round(px)), int(round(py_crs)))
        if key in vistos:
            continue
        if key[0] < -20 or key[1] < -20 or key[0] > out_w + 20 or key[1] > out_w + 20:
            continue
        vistos.add(key)
        out.append([key[0], key[1]])
    return out


def main():
    en_path = CACHE / "gt-map-index.d.json"
    if not en_path.is_file():
        raise SystemExit("falta cache/gt-map-index.d.json")
    indices = {"en": BF.decode(json.loads(en_path.read_text(encoding="utf-8")))}
    for lang in LANGS:
        if lang == "en":
            continue
        dest = CACHE / f"gt-map-index-{lang}.d.json"
        estado = bajar(f"/data/{lang}/interactive-map.d.json", dest)
        print("indice", lang, estado, flush=True)
        if estado in ("ok", "cache"):
            try:
                indices[lang] = BF.decode(json.loads(dest.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, IndexError, KeyError, TypeError):
                pass
    por_lang = {}
    for lang, doc in indices.items():
        por_lang[lang] = {str(row.get("id")): row.get("name") or "" for row in doc.get("maps") or []}
    mapas = []
    for row in indices["en"]["maps"]:
        mid = str(row.get("id"))
        if mid in YA:
            continue
        mm = row.get("map") or {}
        if not mm.get("tilePackPath") or not mm.get("bounds"):
            continue
        mapas.append(row)
    print("mapas nuevos", len(mapas), flush=True)

    def traer(row):
        mid = str(row["id"])
        mm = row["map"]
        djson = CACHE / "gt-maps" / f"{mid}.d.json"
        gtpk = CACHE / "gt-tiles" / (Path(mm["tilePackPath"]).name)
        e1 = bajar(f"/data/en/interactive-map/{mid}.d.json", djson)
        e2 = bajar(mm["tilePackPath"], gtpk)
        return mid, e1, e2

    with ThreadPoolExecutor(max_workers=4) as pool:
        futuros = [pool.submit(traer, row) for row in mapas]
        for n, fut in enumerate(as_completed(futuros), 1):
            mid, e1, e2 = fut.result()
            if n % 20 == 0 or n == len(mapas):
                print(f"bajados {n}/{len(mapas)} ultimo {mid} {e1} {e2}", flush=True)

    puntos = {}
    zonas = []
    slugs = set()
    for row in mapas:
        mid = str(row["id"])
        mm = row["map"]
        djson = CACHE / "gt-maps" / f"{mid}.d.json"
        gtpk = CACHE / "gt-tiles" / (Path(mm["tilePackPath"]).name)
        if not djson.is_file() or not gtpk.is_file():
            print("sin archivo", mid, flush=True)
            continue
        try:
            data = BF.decode(json.loads(djson.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, IndexError, KeyError, TypeError) as exc:
            print("json", mid, exc, flush=True)
            continue
        grupos = [g for g in (data.get("groups") or []) if g.get("npcId") and g.get("positions")]
        if not grupos and row.get("group") == "instance":
            continue
        nombre = row.get("name") or mid
        slug = slugify(nombre, mid)
        if slug in slugs:
            slug = f"{slug}-{mid}"
        slugs.add(slug)
        webp = MAPAS / f"{slug}.webp"
        size = None
        if webp.is_file() and webp.stat().st_size > 1000:
            with Image.open(webp) as im:
                size = im.size
        else:
            size = stitch(gtpk.read_bytes(), webp)
        if not size:
            print("stitch", mid, flush=True)
            continue
        out_w, out_h = size
        src_w = int(mm.get("imageWidth") or out_w)
        src_h = int(mm.get("imageHeight") or out_h)
        bounds = mm["bounds"]
        cuenta = 0
        for grupo in grupos:
            npc = str(grupo.get("npcId"))
            if not npc.isdigit():
                continue
            pts = pts_de(grupo, bounds, src_w, src_h, out_w, out_h)
            if not pts:
                continue
            ent = grupo.get("entity") or {}
            nivel = ent.get("level")
            info = puntos.setdefault(npc, {}).get(slug)
            if info:
                info["pts"].extend(pts)
            else:
                puntos.setdefault(npc, {})[slug] = {
                    "pts": pts,
                    "s": f"level {nivel}" if nivel else "",
                    "en": ent.get("name") or "",
                }
            cuenta += 1
        fac = row.get("group") or "instance"
        if fac not in ("elyos", "asmodian", "abyss"):
            fac = "instance"
        zona_json = {
            "slug": slug,
            "nombre": nombre,
            "fac": fac,
            "crs": out_w,
            "img": f"data/mapa/{slug}.webp",
            "capas": {},
        }
        (MAPAS / f"{slug}.json").write_text(json.dumps(zona_json, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        zonas.append({
            "slug": slug,
            "nombre": indice_nombres(por_lang, mid, nombre),
            "fac": fac,
            "counts": {
                "recoleccion": 0, "mascotas": 0, "jefes": 0, "cubos": 0, "rastros": 0,
                "kibelisks": 0, "lugares": 0, "mazmorras": 0, "grietas": 0, "monolitos": 0,
            },
            "gt": cuenta,
        })
        print(f"{slug} {out_w}x{out_h} grupos {cuenta} webp {webp.stat().st_size}", flush=True)

    (CACHE / "gt-puntos.json").write_text(json.dumps(puntos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    indice = json.loads((MAPAS / "indice.json").read_text(encoding="utf-8"))
    tengo = {m["slug"] for m in indice.get("mapas") or []}
    for zona in zonas:
        if zona["slug"] in tengo:
            for mapa in indice["mapas"]:
                if mapa["slug"] == zona["slug"]:
                    mapa["nombre"] = zona["nombre"]
                    mapa["fac"] = zona["fac"]
            continue
        indice["mapas"].append({
            "slug": zona["slug"],
            "nombre": zona["nombre"],
            "fac": zona["fac"],
            "counts": zona["counts"],
        })
    (MAPAS / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"zonas {len(zonas)} npcs {len(puntos)}", flush=True)


if __name__ == "__main__":
    main()
