# -*- coding: utf-8 -*-
"""Índice de botín de los jefes que ya están en el mapa.

Lee los puntos de data/mapa/*.json, los nombres de data/nombres-cliente.json
y las tablas de https://aion2data.com (botín propio y tablas de nivel).
Escribe data/mapa/botin.json. El HTML se queda en cache/ y no se versiona.
"""
from __future__ import annotations

import json
import re
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CACHE = RAIZ / "cache" / "botin-html"
LANGS = ("es", "en", "fr", "de", "pt", "ru", "ko", "ja")
UA = "Aion2Forge/1.0 (+https://aion-2-forge.onrender.com)"
FILA = re.compile(
    r'href="/items/(\d+)-[^"]+"[\s\S]{0,700}?</a></td>((?:<td class="num[^"]*">[^<]*</td>)+)'
)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def nombres_de(raw: dict) -> dict:
    src = raw.get("n") if isinstance(raw.get("n"), dict) else raw
    out = {}
    for lang in LANGS:
        txt = (src.get(lang) or "").strip()
        if txt:
            out[lang] = txt
    return out


def indice_monstruos() -> dict[str, list[str]]:
    ruta = RAIZ / "cache" / "aion2data-search.json"
    if not ruta.exists():
        bajar("https://aion2data.com/search.json", ruta)
    data = json.loads(ruta.read_text(encoding="utf-8"))
    por: dict[str, list[str]] = {}
    for row in data:
        href = row.get("href") or ""
        if not href.startswith("/monsters/"):
            continue
        slug = href.rsplit("/", 1)[-1]
        num, _, nombre = slug.partition("-")
        if num.isdigit() and nombre:
            por.setdefault(nombre, []).append(href)
    return por


def jefes_mapa() -> list[dict]:
    filas = []
    for p in sorted((RAIZ / "data" / "mapa").glob("*.json")):
        if p.name in ("indice.json", "middle-raw.json", "lower-raw.json", "botin.json"):
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        for it in (data.get("capas") or {}).get("jefes") or []:
            filas.append({"z": p.stem, "id": it["id"], "en": it.get("n") or ""})
    return filas


def bajar(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 1000:
        return
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{exc.code} {url}") from exc


def drops_de(html: str, items: dict) -> list[list]:
    vistos: dict[str, str] = {}
    for iid, tds in FILA.findall(html):
        if iid not in items:
            continue
        partes = re.findall(r'class="(num[^"]*)">([^<]*)</td>', tds)
        pcts = [(c, v.strip()) for c, v in partes if "%" in v]
        if not pcts:
            continue
        fuerte = next((v for c, v in pcts if "semibold" in c), pcts[-1][1])
        previo = vistos.get(iid)
        if previo is None or (previo in ("", "0%") and fuerte not in ("", "0%")):
            vistos[iid] = fuerte
    orden = sorted(vistos.items(), key=lambda kv: kv[0])
    return [[iid, pct] for iid, pct in orden]


def main() -> None:
    pack = json.loads((RAIZ / "data" / "nombres-cliente.json").read_text(encoding="utf-8"))
    npcs = pack["npcs"]
    items = pack["items"]
    por_en: dict[str, list[str]] = {}
    for nid, nombres in npcs.items():
        clave = norm(nombres.get("en"))
        if clave:
            por_en.setdefault(clave, []).append(nid)

    jefes = jefes_mapa()
    por_slug = indice_monstruos()
    tareas = []
    for jefe in jefes:
        ids = por_en.get(norm(jefe["en"])) or []
        if not ids:
            raise SystemExit("sin nombre de cliente: " + jefe["en"])
        jefe["npc"] = ids[0]
        hrefs = por_slug.get(jefe["id"]) or []
        prefer = [h for h in hrefs if h.rsplit("/", 1)[-1].startswith(jefe["npc"] + "-")]
        href = (prefer or hrefs[:1] or [f"/monsters/{jefe['npc']}-{jefe['id']}"])[0]
        dest = CACHE / (href.rsplit("/", 1)[-1] + ".html")
        alt = CACHE / f"{jefe['npc']}-{jefe['id']}.html"
        if alt.exists() and alt.stat().st_size > 1000 and alt != dest:
            dest = alt
        url = "https://aion2data.com" + href
        tareas.append((jefe, url, dest))

    CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futuros = {pool.submit(bajar, url, dest): jefe["id"] for jefe, url, dest in tareas}
        for fut in as_completed(futuros):
            fut.result()
            print("ok", futuros[fut])

    nombres: dict[str, dict] = {}
    salida = []
    for jefe, _url, dest in tareas:
        npc = npcs[jefe["npc"]]
        nombres[jefe["npc"]] = nombres_de(npc)
        drops = drops_de(dest.read_text(encoding="utf-8", errors="replace"), items)
        for iid, _pct in drops:
            if iid not in nombres:
                nombres[iid] = nombres_de(items[iid])
        salida.append({
            "id": jefe["id"],
            "z": jefe["z"],
            "npc": jefe["npc"],
            "drops": drops,
        })

    doc = {
        "fuente": "https://aion2data.com",
        "cliente": "2026.11.11",
        "nota": "Botín por muerte de los jefes del mapa. Incluye la tabla propia y las tablas de nivel que aion2data publica en la ficha del monstruo.",
        "nombres": nombres,
        "jefes": salida,
    }
    dest = RAIZ / "data" / "mapa" / "botin.json"
    dest.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("jefes", len(salida), "nombres", len(nombres), "bytes", dest.stat().st_size)


if __name__ == "__main__":
    main()
