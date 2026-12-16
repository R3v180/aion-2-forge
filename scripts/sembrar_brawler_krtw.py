"""Siembra ranking_pj con Luchadores reales.

Corea y Taiwán (nivel 55): shugo.gg, 16/12/2026 (builds/kr/brawler y
leaderboards). Global no publica un ranking de Luchador: en EU solo entran
personajes que la búsqueda de NC devolvió por clase y nivel (16/12/2026),
por encima del nivel 15. Cada fila se vuelve a buscar y solo se guarda si
el character_id y la clase coinciden. No toca otras clases.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import juego  # noqa: E402
from app import registrar_ranking  # noqa: E402

# nombre, region, server_id, character_id esperado (NC, 16/12/2026)
LISTA = [
    ("에바권", "kr", 2003, "4TM83IsO3cfwogMtf1vDHxZQSkUWUpSYMrLZY6HZbTg="),
    ("겪", "kr", 2001, "oisiQKqpLUdCs_u7SxGgNIsK8VQFFHRxdaUQW724dwk="),
    ("몽룡", "kr", 2001, "oisiQKqpLUdCs_u7SxGgNLAZNW4uwS6M0vDYgpqXT-g="),
    ("돤돤", "kr", 2005, "z46-AlUPOaCdB5-wBu_izn3GNumBkkIREGn_wLxgKfY="),
    ("유튜브월령", "kr", 1006, "kt0fdTM0I30cuOrpYMxiFRhB-EZSGoSgGlZeS2WHBcc="),
    ("권돌개구리", "kr", 1018, "uzctRqn0veHRHHGkmLv-HVAs-iASz0iaQc1wfb58_Mk="),
    ("오징어땅콩", "kr", 1018, "upfaqpSRHoQ4BvrRL5Q5lx2HenTpLJ6x8bOuCXskVZ4="),
    ("夾安蝶琳", "tw", 2013, "kPneHw0JUJ57qrEvofAWzX0entUVl1Bt3KhI8jUBYkM="),
    ("上弦", "tw", 1002, "iW_qVWDnklDXWB-fcU-jH7DaoMIybPQwswyF5jhoMPQ="),
    ("你行Nissan丶", "tw", 2018, "lrXpidRveDSY43S2JfjQrt3pNFlWN4FJSjpkMEntJ98="),
    # EU: búsqueda NC por pcId y nivel. No es un ranking publicado.
    ("Nashkalac", "eu", 1302, "5Ld-L4slCNU8JB2OIV-C-Z91Dlej05UyU0Oje-kfc4c="),
    ("Ultimäte", "eu", 1302, "5Ld-L4slCNU8JB2OIV-C-YRagYXSTXBRGugyuLTS-j4="),
    ("Vaelithe", "eu", 1304, "hcnRD6Uc9OwqDz5Dx1A0kznaLeCAqQfYLSwD26xt05A="),
    ("Frostmorn", "eu", 1316, "yr_dmH9sXzDlCsUaXA1fRQ7hvycOI96z71bQxO3GMAA="),
    ("Pessimystic", "eu", 2304, "kdPX-_ocYSqMloiCy7IXZ7JH5nQN8HbspzishGp6wn8="),
]


def log(msg):
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        print(msg.encode("ascii", "backslashreplace").decode("ascii"), flush=True)


def encontrar(nombre, region, server_id, cid):
    filas, _ = juego._buscar_nc(nombre, page=1, size=30, server_id=server_id, region=region)
    nombre_l = nombre.casefold()
    for f in filas:
        if f.get("character_id") == cid and (f.get("nombre") or "").casefold() == nombre_l:
            return f
    return None


def main():
    ok, fallos = [], []
    for i, (nombre, region, server_id, cid) in enumerate(LISTA, 1):
        etiqueta = "%s | %s | %s" % (nombre, region, server_id)
        try:
            fila = encontrar(nombre, region, server_id, cid)
            if not fila or fila.get("clase") != "brawler":
                fallos.append((etiqueta, "no_es_brawler" if fila else "no_encontrado"))
                log("[%d/%d] FAIL %s" % (i, len(LISTA), etiqueta))
                time.sleep(0.4)
                continue
            perfil = juego._perfil_rapido(fila["character_id"], fila["server_id"], region) or {}
            registrar_ranking({
                **fila,
                "region": region,
                "poder": perfil.get("poder"),
                "nivel_objeto": perfil.get("nivel_objeto"),
            })
            ok.append((etiqueta, fila.get("nivel"), perfil.get("poder"), fila.get("servidor")))
            log("[%d/%d] OK %s lv=%s poder=%s %s" % (
                i, len(LISTA), etiqueta, fila.get("nivel"), perfil.get("poder"), fila.get("servidor")))
        except Exception as e:
            fallos.append((etiqueta, str(e)[:160]))
            log("[%d/%d] FAIL %s %s" % (i, len(LISTA), etiqueta, e))
        time.sleep(0.45)
    log("OK %d · fallos %d" % (len(ok), len(fallos)))
    for et, motivo in fallos:
        log(" - %s -> %s" % (et, motivo))
    return 0 if not fallos else 1


if __name__ == "__main__":
    raise SystemExit(main())
