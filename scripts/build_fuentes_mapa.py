# -*- coding: utf-8 -*-
"""Índice de todo el botín que podemos marcar en el mapa.

Las tablas (qué suelta cada bicho, incluida la de nivel) salen de
https://aion2.gaming.tools/  (data/{lang}/items/{id}.d.json).
Los puntos, en el mismo espacio 9600 del mapa, salen de
https://aion2data.com/map/{zona}/dense.json (cache/denso).

Escribe data/mapa/fuentes.json. Los .d.json se quedan en cache/ y no se versionan.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DENSO = RAIZ / "cache" / "denso"
ITEMS = RAIZ / "cache" / "gaming-tools" / "items"
CATALOGO = RAIZ / "cache" / "gt-items.d.json"
SALIDA = RAIZ / "data" / "mapa" / "fuentes.json"
CDN = "https://cdn-hosted.gaming.tools/aion2"
UA = "Aion2Forge/1.0 (+https://aion-2-forge.onrender.com)"
LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")
ZONAS = (
    "verteron",
    "altgard",
    "eltnen",
    "morheim",
    "chaotic-lower-reshanta",
    "chaotic-middle-reshanta",
)
HREF_ID = re.compile(r"/(\d+)-")

_espera = threading.Lock()
_ultimo = [0.0]
_parar = threading.Event()


def decode(values):
    """Formato .d.json (devalue): el índice 0 es la raíz."""
    if not isinstance(values, list):
        return values
    memo = {}

    def resolve(index):
        if not isinstance(index, int) or index < 0:
            return index
        if index in memo:
            return memo[index]
        value = values[index]
        if isinstance(value, list):
            result = []
            memo[index] = result
            result.extend(resolve(v) for v in value)
        elif isinstance(value, dict):
            result = {}
            memo[index] = result
            result.update((k, resolve(v)) for k, v in value.items())
        else:
            result = value
            memo[index] = result
        return result

    return resolve(0)


def nombres_de(raw) -> dict:
    if not isinstance(raw, dict):
        return {}
    src = raw.get("n") if isinstance(raw.get("n"), dict) else raw
    out = {}
    for lang in LANGS:
        txt = src.get(lang) if isinstance(src, dict) else None
        if isinstance(txt, str) and txt.strip():
            out[lang] = txt.strip()
    return out


def cargar_cliente():
    data = json.loads((RAIZ / "data" / "nombres-cliente.json").read_text(encoding="utf-8"))
    items = data.get("items") or {}
    npcs = data.get("npcs") or data.get("npc") or data.get("monsters") or {}
    return items, npcs, list(data.keys())


def puntos_mapa():
    """npc id -> zona -> {pts, s, en}."""
    out = {}
    for zona in ZONAS:
        ruta = DENSO / f"{zona}.json"
        if not ruta.is_file():
            raise SystemExit(f"falta {ruta}")
        data = json.loads(ruta.read_text(encoding="utf-8"))
        for grupo in (data.get("monsters") or []) + (data.get("npcs") or []):
            href = grupo.get("h") or ""
            m = HREF_ID.search(href)
            if not m:
                continue
            npc = m.group(1)
            pts = [[int(p[0]), int(p[1])] for p in (grupo.get("pts") or []) if len(p) >= 2]
            if not pts:
                continue
            zona_map = out.setdefault(npc, {})
            prev = zona_map.get(zona)
            if prev:
                prev["pts"].extend(pts)
            else:
                zona_map[zona] = {
                    "pts": pts,
                    "s": grupo.get("s") or "",
                    "en": grupo.get("n") or "",
                }
    extra = RAIZ / "cache" / "gt-puntos.json"
    if extra.is_file():
        mas = json.loads(extra.read_text(encoding="utf-8"))
        for npc, zonas in mas.items():
            for zona, info in (zonas or {}).items():
                pts = info.get("pts") or []
                if not pts:
                    continue
                prev = out.setdefault(str(npc), {}).get(zona)
                if prev:
                    prev["pts"].extend(pts)
                else:
                    out[str(npc)][zona] = {
                        "pts": pts,
                        "s": info.get("s") or "",
                        "en": info.get("en") or "",
                    }
    return out


def _pausa():
    with _espera:
        falta = 0.22 - (time.monotonic() - _ultimo[0])
        if falta > 0:
            time.sleep(falta)
        _ultimo[0] = time.monotonic()


def bajar(item_id: str) -> str:
    if _parar.is_set():
        return "stop"
    dest = ITEMS / f"{item_id}.d.json"
    if dest.is_file() and dest.stat().st_size > 20:
        return "cache"
    url = f"{CDN}/data/en/items/{item_id}.d.json"
    for intento in range(4):
        if _parar.is_set():
            return "stop"
        _pausa()
        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Referer": "https://aion2.gaming.tools/",
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                cuerpo = resp.read()
            if not cuerpo.startswith(b"[") and not cuerpo.startswith(b"{"):
                return "malo"
            dest.write_bytes(cuerpo)
            return "ok"
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429):
                time.sleep(8 * (intento + 1))
                if intento == 3:
                    _parar.set()
                    return f"http{exc.code}"
            elif exc.code == 404:
                return "404"
            else:
                time.sleep(1.5 * (intento + 1))
        except OSError:
            time.sleep(1.5 * (intento + 1))
    return "error"


def ids_catalogo():
    if not CATALOGO.is_file():
        raise SystemExit(f"falta {CATALOGO}")
    filas = decode(json.loads(CATALOGO.read_text(encoding="utf-8")))
    return [str(f["id"]) for f in filas if f.get("id")]


def pct_de(fila) -> float:
    mejor = 0.0
    for loot in fila.get("loot") or []:
        for ventana in loot.get("windows") or []:
            try:
                mejor = max(mejor, float(ventana.get("chancePercent") or 0))
            except (TypeError, ValueError):
                pass
    return mejor


def fuentes_item(item):
    """npc id -> (pct, nombre inglés del bicho)."""
    filas = list(item.get("acquisition") or [])
    for variante in item.get("variants") or []:
        if isinstance(variante, dict):
            filas.extend(variante.get("acquisition") or [])
    out = {}
    for fila in filas:
        if not isinstance(fila, dict) or fila.get("method") != "drop":
            continue
        src = fila.get("source") or {}
        if src.get("mainCategoryId") not in (None, "npcs"):
            continue
        npc = str(src.get("id") or "")
        if not npc.isdigit():
            continue
        pct = pct_de(fila)
        if pct <= 0:
            continue
        prev = out.get(npc)
        if not prev or pct > prev[0]:
            out[npc] = (pct, src.get("name") or "")
    return out


def fmt_pct(n: float) -> str:
    txt = f"{n:.4f}".rstrip("0").rstrip(".")
    return txt or "0"


def construir(ids, puntos, items_cli, npcs_cli):
    # npc -> {itemId: pct}
    botin = {}
    nombres_item = {}
    nombres_npc = {}
    con_drop = 0
    for i, item_id in enumerate(ids, 1):
        ruta = ITEMS / f"{item_id}.d.json"
        if not ruta.is_file():
            continue
        try:
            item = decode(json.loads(ruta.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, IndexError, KeyError, TypeError):
            continue
        if not isinstance(item, dict):
            continue
        fuentes = fuentes_item(item)
        if not fuentes:
            continue
        colocados = {npc: par for npc, par in fuentes.items() if npc in puntos}
        if not colocados:
            continue
        con_drop += 1
        nom = nombres_de(items_cli.get(item_id) or items_cli.get(int(item_id) if item_id.isdigit() else item_id))
        if not nom and item.get("name"):
            nom = {"en": str(item["name"])}
        if nom:
            nombres_item[item_id] = nom
        for npc, (pct, en) in colocados.items():
            botin.setdefault(npc, {})[item_id] = max(botin.get(npc, {}).get(item_id, 0), pct)
            if npc not in nombres_npc:
                cli = nombres_de(npcs_cli.get(npc) or npcs_cli.get(int(npc) if npc.isdigit() else npc))
                if not cli:
                    en_denso = next(iter(puntos[npc].values())).get("en") or en
                    cli = {"en": en_denso} if en_denso else {}
                if cli:
                    nombres_npc[npc] = cli
        if i % 200 == 0:
            print(f"leídos {i}/{len(ids)} con sitio {con_drop}", flush=True)

    def filas_de(npc, info, lista):
        vistos = set()
        pts = []
        for pt in info["pts"]:
            key = (int(pt[0]), int(pt[1]))
            if key in vistos:
                continue
            vistos.add(key)
            pts.append([key[0], key[1]])
        if not pts:
            return None
        return {
            "id": npc,
            "z": "",
            "s": info.get("s") or "",
            "pts": pts,
            "drops": lista,
        }

    mobs = []
    emitidos = set()
    for npc, drops in botin.items():
        lista = [[iid, fmt_pct(pct)] for iid, pct in drops.items()]
        lista.sort(key=lambda par: -float(par[1]))
        for zona, info in puntos[npc].items():
            fila = filas_de(npc, info, lista)
            if not fila:
                continue
            fila["z"] = zona
            mobs.append(fila)
            emitidos.add(npc)
    for npc, zonas in puntos.items():
        if npc in emitidos:
            continue
        cli = nombres_de(npcs_cli.get(npc) or npcs_cli.get(int(npc) if str(npc).isdigit() else npc))
        if not cli:
            en_denso = next(iter(zonas.values())).get("en") or ""
            cli = {"en": en_denso} if en_denso else {}
        if not cli:
            continue
        nombres_npc[npc] = cli
        for zona, info in zonas.items():
            fila = filas_de(npc, info, [])
            if not fila:
                continue
            fila["z"] = zona
            mobs.append(fila)
    nombres = {}
    nombres.update(nombres_npc)
    nombres.update(nombres_item)
    nodos = []
    indice_mapas = json.loads((RAIZ / "data" / "mapa" / "indice.json").read_text(encoding="utf-8"))
    for mapa in indice_mapas.get("mapas") or []:
        zona = mapa.get("slug")
        ruta = RAIZ / "data" / "mapa" / f"{zona}.json"
        if not zona or not ruta.is_file():
            continue
        data = json.loads(ruta.read_text(encoding="utf-8"))
        for it in (data.get("capas") or {}).get("recoleccion") or []:
            nodos.append({
                "z": zona,
                "id": it.get("id") or "",
                "n": it.get("n") or "",
                "nes": it.get("nes") or "",
                "f": it.get("f") or "",
            })
    doc = {
        "fuente": "https://aion2.gaming.tools/",
        "puntos": "https://aion2data.com/",
        "nota": "Botín por muerte de los bichos con punto. El piso B del Abismo medio usa los puntos públicos de aion2hub.me y la imagen de questlog.gg.",
        "nombres": nombres,
        "mobs": mobs,
        "nodos": nodos,
    }
    SALIDA.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"escrito {SALIDA} mobs={len(mobs)} nombres={len(nombres)} items={con_drop} bytes={SALIDA.stat().st_size}", flush=True)
    return doc


def resumir(doc, item_id, etiqueta):
    nombres = doc["nombres"].get(item_id, {})
    print(etiqueta, nombres.get("es") or nombres.get("en") or item_id)
    por = {}
    for mob in doc["mobs"]:
        for par in mob["drops"]:
            if par[0] == item_id:
                por[mob["z"]] = por.get(mob["z"], 0) + 1
    print("  zonas", por or "ninguna")


def main():
    ITEMS.mkdir(parents=True, exist_ok=True)
    ids = ids_catalogo()
    items_cli, npcs_cli, claves = cargar_cliente()
    print(f"catálogo {len(ids)} claves {claves} npcs {len(npcs_cli)}", flush=True)
    puntos = puntos_mapa()
    print(f"bichos con punto {len(puntos)}", flush=True)
    pendientes = [i for i in ids if not (ITEMS / f"{i}.d.json").is_file()]
    print(f"a bajar {len(pendientes)}", flush=True)
    hechos = {"ok": 0, "cache": 0, "404": 0, "error": 0}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futuros = [pool.submit(bajar, i) for i in pendientes]
        for n, fut in enumerate(as_completed(futuros), 1):
            estado = fut.result()
            if estado in ("ok", "cache"):
                hechos["ok"] += 1
            elif estado == "404":
                hechos["404"] += 1
            elif estado.startswith("http"):
                hechos["error"] += 1
                print("corte", estado, flush=True)
                break
            else:
                hechos["error"] += 1
            if n % 100 == 0 or n == len(pendientes):
                print(f"bajados {n}/{len(pendientes)} {hechos}", flush=True)
    doc = construir(ids, puntos, items_cli, npcs_cli)
    resumir(doc, "610512002", "carne")
    resumir(doc, "630512002", "carne vinculada")
    resumir(doc, "110150010", "espadón")


if __name__ == "__main__":
    main()
