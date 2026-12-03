"""Aviso a IndexNow (Bing, Naver, Yandex y otros).

La clave sale de INDEXNOW_KEY. Sin esa variable, o si no tiene forma de clave,
no se envía nada y no se lanza error. El fichero de la clave lo sirve Flask en
GET /<clave>.txt.

Manual, desde la raíz del repo (con la env y, si hay base, las URLs dinámicas):

    python indexnow.py
"""
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import seo

RAIZ = Path(__file__).resolve().parent
ENDPOINT = "https://api.indexnow.org/indexnow"
HOST = "aion-2-forge.onrender.com"
LOTE = 1000
_CLAVE_RE = re.compile(r"^[A-Za-z0-9-]{8,128}$")
# La clave IndexNow es pública (se sirve en /<clave>.txt). La env, si existe, manda.
CLAVE_DEFECTO = "20bb85473365409c99727d7d49ba2bef"


def clave():
    """Clave IndexNow, o cadena vacía si no hay que avisar."""
    valor = (os.environ.get("INDEXNOW_KEY") or CLAVE_DEFECTO).strip()
    if not _CLAVE_RE.fullmatch(valor):
        return ""
    return valor


def notificar(urls):
    """POST por lotes. Devuelve un resumen y no lanza si falta la clave o la red."""
    key = clave()
    if not key:
        return {"ok": False, "omitido": "sin_clave", "enviadas": 0, "lotes": 0}
    limpias = []
    visto = set()
    for url in urls or []:
        loc = str(url or "").strip().replace("&amp;", "&")
        if loc != f"{seo.BASE}/" and not loc.startswith(f"{seo.BASE}/"):
            continue
        if loc in visto:
            continue
        visto.add(loc)
        limpias.append(loc)
    if not limpias:
        return {"ok": False, "omitido": "sin_urls", "enviadas": 0, "lotes": 0}
    enviadas = 0
    lotes = 0
    errores = []
    for i in range(0, len(limpias), LOTE):
        lote = limpias[i:i + LOTE]
        cuerpo = json.dumps({
            "host": HOST,
            "key": key,
            "keyLocation": f"{seo.BASE}/{key}.txt",
            "urlList": lote,
        }).encode("utf-8")
        req = Request(
            ENDPOINT,
            data=cuerpo,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        lotes += 1
        try:
            with urlopen(req, timeout=20) as resp:
                resp.read()
                if resp.status in (200, 202):
                    enviadas += len(lote)
                else:
                    errores.append(resp.status)
        except HTTPError as exc:
            errores.append(exc.code)
        except (URLError, TimeoutError, OSError):
            errores.append("red")
    return {
        "ok": not errores and enviadas == len(limpias),
        "omitido": None,
        "enviadas": enviadas,
        "lotes": lotes,
        "errores": errores,
    }


def _locs_xml(texto):
    return [u.replace("&amp;", "&") for u in re.findall(r"<loc>([^<]+)</loc>", texto or "")]


def urls_a_avisar():
    """<loc> del sitemap estático más builds y noticias si hay base de datos."""
    estaticas = _locs_xml((RAIZ / "sitemap.xml").read_text(encoding="utf-8"))
    cupo = max(0, seo.TOPE_SITEMAP - len(estaticas))
    dinamicas = []
    if cupo:
        try:
            import db
            dinamicas = _locs_xml(seo.entradas_dinamicas(db, cupo=cupo))
        except Exception:  # noqa: BLE001 - sin base, se avisa igual del sitemap estático
            dinamicas = []
    visto = set()
    todas = []
    for loc in estaticas + dinamicas:
        if loc not in visto:
            visto.add(loc)
            todas.append(loc)
    return todas


def main():
    try:
        from dotenv import load_dotenv
        load_dotenv(RAIZ / ".env")
    except Exception:  # noqa: BLE001
        pass
    resultado = notificar(urls_a_avisar())
    print(json.dumps({k: v for k, v in resultado.items() if k != "key"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
