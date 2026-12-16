# -*- coding: utf-8 -*-
"""Genera data/{catalogo,daevanion,builds,textos}/brawler* una vez. Solo lectura de APIs públicas."""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (Aion2Forge brawler gen)"}
CDN = "https://cdn.questlog.gg/aion-2"
API = "https://questlog.gg/aion-2/api/trpc/"
FUENTES = RAIZ / "scripts" / "fuentes" / "questlog"

# Nombres oficiales armería NCSOFT (es-es / en-US) — 16/12/2026 via RompeTechos
NOMBRES = {
    "19010000": ("Aluvión", "Flurry", "activa"),
    "19040000": ("Ataque circular", "Roundhouse", "activa"),
    "19130000": ("Frenesí", "Rampage", "activa"),
    "19070000": ("Golpe de Vendaval", "Whirlwind", "activa"),
    "19420000": ("Golpe encadenado", "Chain Fist", "activa"),
    "19250000": ("Ráfaga de Tifón", "Typhoon Flurry", "activa"),
    "19170000": ("Patada barredora", "Sweeping Kick", "activa"),
    "19090000": ("Golpe de superficie", "Ground Smash", "activa"),
    "19230000": ("Embestida con el hombro", "Shoulder Tackle", "activa"),
    "19200000": ("Puño explosivo", "Exploding Fist", "activa"),
    "19160000": ("Golpe ascendente", "Ascending Blow", "activa"),
    "19450000": ("Eliminación de impacto", "Defiance", "activa"),
    "19730000": ("Cambiar Mente", "Mental Conversion", "pasiva"),
    "19710000": ("Mantener la primera línea", "Hold the Line", "pasiva"),
    "19720000": ("Avance frontal", "Shatter Frontline", "pasiva"),
    "19740000": ("Presencia Imponente", "Dominance", "pasiva"),
    "19750000": ("Amplificación de Frenesí", "Rampage Boost", "pasiva"),
    "19760000": ("Acierto de impacto", "Impact Hit", "pasiva"),
    "19780000": ("Frecuencia de impacto", "Impact Blow", "pasiva"),
    "19770000": ("Ira masiva", "Massive Rage", "pasiva"),
    "19790000": ("Pacto de resurrección", "Revitalization Contract", "pasiva"),
    "19800000": ("Aligeramiento", "Lightweight", "pasiva"),
    "19290000": ("Corte impetuoso", "Surging Cleave", "estigma"),
    "19350000": ("Bloqueo concentrado", "Focused Block", "estigma"),
    "19460000": ("Paso súbito", "Flash Step", "estigma"),
    "19300000": ("Terremoto", "Quake", "estigma"),
    "19310000": ("Pulverización", "Pulverize", "estigma"),
    "19280000": ("Furia", "Ferocity", "estigma"),
    "19330000": ("Clon", "Phantom", "estigma"),
    "19370000": ("Fuerza máxima", "Full Force", "estigma"),
    "19320000": ("Corte sanguíneo", "Sever Bloodstream", "estigma"),
    "19360000": ("Imparable", "Unstoppable", "estigma"),
    # API devolvió concatenado "Descarga de energíaEmisión de aura" — pendiente cliente
    "19390000": ("Descarga de energía", "Discharge Energy", "estigma"),
    "19380000": ("Golpe de asalto", "Assault Blow", "estigma"),
    "19400000": ("Invocación de Área", "Time Bomb", "estigma"),
}

ICONOS = {
    "19010000": "ICON_GT_SKILL_001",
    "19040000": "ICON_GT_SKILL_004",
    "19070000": "ICON_GT_SKILL_007",
    "19090000": "ICON_GT_SKILL_009",
    "19130000": "ICON_GT_SKILL_013",
    "19160000": "ICON_GT_SKILL_016",
    "19170000": "ICON_GT_SKILL_017",
    "19200000": "ICON_GT_SKILL_020",
    "19230000": "ICON_GT_SKILL_023",
    "19250000": "ICON_GT_SKILL_025",
    "19420000": "ICON_GT_SKILL_042",
    "19450000": "ICON_CO_SKILL_002",
    "19710000": "ICON_GT_SKILL_Passive_001",
    "19720000": "ICON_GT_SKILL_Passive_002",
    "19730000": "ICON_GT_SKILL_Passive_003",
    "19740000": "ICON_GT_SKILL_Passive_004",
    "19750000": "ICON_GT_SKILL_Passive_005",
    "19760000": "ICON_GT_SKILL_Passive_006",
    "19770000": "ICON_GT_SKILL_Passive_007",
    "19780000": "ICON_GT_SKILL_Passive_008",
    "19790000": "ICON_GT_SKILL_Passive_009",
    "19800000": "ICON_GT_SKILL_Passive_010",
}

PENDIENTE_DESC = (
    "Descripción oficial ES pendiente de armería/cliente. "
    "Nombre ES/EN de armería NCSOFT (16/12/2026)."
)


def pedir(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def trpc(proc, lang):
    f = FUENTES / f"{proc}_{lang}_fighter.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    url = API + proc + "?input=" + urllib.parse.quote(json.dumps({"language": lang}))
    datos = json.loads(pedir(url))["result"]["data"]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return datos


def gen_daevanion():
    b_es, b_en = trpc("daevanionPlanner.getDaevanionBoards", "es"), trpc("daevanionPlanner.getDaevanionBoards", "en")
    n_es, n_en = trpc("daevanionPlanner.getDaevanionNodes", "es"), trpc("daevanionPlanner.getDaevanionNodes", "en")
    nombre_en = {x["id"]: x["name"] for x in b_en}
    nodo_en = {x["id"]: x["name"] for x in n_en}
    por_tablero = {}
    for x in n_es:
        por_tablero.setdefault(x["boardId"], []).append(x)
    salida = []
    for b in sorted((b for b in b_es if b["mainCategory"] == "fighter"), key=lambda b: b["order"]):
        nodos = []
        for x in sorted(por_tablero.get(b["id"], []), key=lambda x: (x["row"], x["col"])):
            efectos = []
            for e in x.get("effect") or []:
                if e["type"] == "stat":
                    efectos.append({"s": e["stat_name"], "v": e["stat_value"]})
                elif e["type"] == "skill_level":
                    efectos.append({"h": str(e["skill_id"]), "n": e.get("level_increase", 1)})
            icono = Path(x["icon"]).name.split(".")[0] if x.get("icon") else ""
            nodos.append({
                "id": str(x["id"]), "f": x["row"], "c": x["col"], "g": x["grade"],
                "tipo": x["nodeType"], "coste": x["costDaevanionPoint"], "icono": icono,
                "nombre": {"es": x["name"], "en": nodo_en.get(x["id"], x["name"])},
                "ef": efectos,
            })
        salida.append({
            "id": str(b["id"]),
            "nombre": {"es": b["name"], "en": nombre_en.get(b["id"], b["name"])},
            "nivel": b["needLevel"], "punto": b["costPointType"], "nodos": nodos,
        })
    dest = RAIZ / "data" / "daevanion" / "brawler.json"
    dest.write_text(
        json.dumps({"clase": "brawler", "tableros": salida}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"daevanion: {len(salida)} tableros, {sum(len(t['nodos']) for t in salida)} nodos -> {dest}")


def gen_catalogo():
    habilidades = []
    for sid, (es, en, tipo) in NOMBRES.items():
        icono = ICONOS.get(sid)
        if icono and not (RAIZ / "icons" / "habilidades" / f"{icono}.webp").exists():
            # Defiance compartida con otras clases
            if icono == "ICON_CO_SKILL_002" and (RAIZ / "icons" / "habilidades" / "ICON_CO_SKILL_002.webp").exists():
                pass
            else:
                print("  aviso: falta icono", icono, "para", sid)
        nota = ""
        if sid == "19390000":
            nota = " API NCSOFT devolvió «Descarga de energíaEmisión de aura»; ES acortado a Descarga de energía — pendiente confirmar en cliente."
        h = {
            "id": sid,
            "tipo": tipo,
            "icono": icono,
            "nombre": {"es": es, "en": en},
            "desc": {
                "es": PENDIENTE_DESC + nota,
                "en": "[EN description pending official source]" + nota,
            },
            "dano": {},
            "esp": [],
            "enfriamiento": None,
            "armas": ["fist"] if tipo != "pasiva" else [],
            "coste": [],
            "fuentes": ["ncsoft-armory-2026-12-16"],
        }
        if sid == "19390000":
            h["pendiente"] = "nombre_es_api_ambiguo"
        habilidades.append(h)
    dest = RAIZ / "data" / "catalogo" / "brawler.json"
    dest.write_text(
        json.dumps({"clase": "brawler", "habilidades": habilidades}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"catalogo: {len(habilidades)} habilidades -> {dest}")
    return habilidades


def gen_build_y_textos(habilidades):
    # Preset provisional: no hay top Global fiable el día del lanzamiento.
    habs_build = []
    for h in habilidades:
        if h["tipo"] == "pasiva":
            continue
        nivel = 1
        if h["id"] in ("19130000", "19200000", "19040000", "19420000"):
            nivel = 8  # umbral primer spec (provisional Global)
        habs_build.append({
            "id": h["id"],
            "nombre": h["nombre"]["es"],
            "icono": h["icono"] or "",
            "tipo": "Activa" if h["tipo"] == "activa" else "Estigma",
            "nivel": nivel,
            "base": nivel,
            "extra": 0,
            "efecto": h["desc"]["es"],
            "enfriamiento": None,
            "especializaciones": [],
        })

    build = {
        "clase": "brawler",
        "nombre": "Brawler",
        "rol": "Ataque · Guanteletes",
        "faccion": "Asmodian",
        "nivel": 45,
        "actualizado": "2026-12-16",
        "puntuacion_equipo": 0,
        "huecos": [],
        "contadores": [
            {"label": "Cristal de Daevanion", "used": 0, "cap": 840},
            {"label": "Cristal de batalla", "used": 0, "cap": 232},
        ],
        "macro_rmb": True,
        "habilidades": habs_build,
        "barra": [],
        "estigmas": [h["id"] for h in habilidades if h["tipo"] == "estigma"][:4],
        "daevanion": {"presets": []},
        "notas": (
            "PROVISIONAL Global (lanzamiento 16/12/2026). Sin build top Global en armería. "
            "Nombres oficiales NCSOFT. No copiar macros KR post-11/11 (투기 no existe en Global)."
        ),
        "habilidades_extra": [],
    }
    dest_js = RAIZ / "data" / "builds" / "brawler.js"
    dest_js.write_text(
        "window.BUILD = " + json.dumps(build, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    print(f"builds: -> {dest_js}")

    textos = {
        "clase": "brawler",
        "nombre": "Luchador",
        "resumen": (
            "**PROVISIONAL Global (16/12/2026).** DPS cuerpo a cuerpo con guanteletes. "
            "Genera Furia con **Aluvión**, entra en **Frenesí** y descarga **Puño explosivo** / **Golpe ascendente** "
            "(instantáneos a carga máxima durante Frenesí). **Golpe encadenado** ya no exige crítico en Global; "
            "**Ataque circular** baja 1 s el enfriamiento de Golpe encadenado. "
            "**Ráfaga de Tifón** solo con Tambaleo. No hay builds top Global aún; no copies macros KR post-11/11 "
            "(투기 / espíritu marcial no está en Global)."
        ),
        "pros": [
            "Ventana de Frenesí con cargas instantáneas de Puño explosivo y Golpe ascendente.",
            "Guanteletes: combate cuerpo a cuerpo con movilidad (Golpe de Vendaval, Embestida con el hombro).",
            "Control de grupos con Golpe de superficie y Patada barredora.",
        ],
        "contras": [
            "Depende de Furia y de ventanas de Frenesí bien alineadas.",
            "Sin 투기 (KR desde 11/11): no copies builds/macros coreanas posteriores sin adaptar.",
            "Referencia aún provisional: faltan tops Global y descripciones ES oficiales de habilidades.",
        ],
        "presets": [
            {
                "nombre_en": "Easy macro (charges in macro)",
                "nombre": "Macro FÁCIL (cargas en macro)",
                "uso": "Aprendizaje: Puño explosivo y Golpe ascendente van en la macro.",
            },
            {
                "nombre_en": "Pro macro (charges by hand)",
                "nombre": "Macro PRO (cargas a mano)",
                "uso": "Dentro de Frenesí lanzas a mano Puño explosivo y luego Golpe ascendente.",
            },
        ],
        "tecla_macro": "Clic der. (Ajustes → Configuración de teclas → General → Macro). Clic izq. = Aluvión. Nunca Q/E.",
        "macros_por_preset": [],
        "secciones": {
            "equipo": [
                {
                    "titulo": "Arma",
                    "tipo": "aviso",
                    "texto": (
                        "Arma = **guanteletes** (NCSOFT: Fist / Guanteletes). "
                        "En `data/equipo/` aún no hay `gauntlet.json` (pendiente generar desde catálogo). "
                        "Prioriza ataque del arma, velocidad de combate y amplificación de daño."
                    ),
                },
                {
                    "tipo": "aviso",
                    "texto": "Fuente de progresión: guía personal + Gamers Together / nerfplz Global. Marca provisional.",
                },
            ],
            "habilidades": [
                {
                    "titulo": "Activas (nombres oficiales NCSOFT)",
                    "tipo": "tabla",
                    "columnas": ["Orden", "Habilidad", "Uso Global"],
                    "filas": [
                        ["1", "Frenesí", "Ventana fuerte con Furia alta"],
                        ["2", "Puño explosivo", "Durante Frenesí sale instantáneo a carga máx."],
                        ["3", "Ataque circular", "Relleno; −1 s CD de Golpe encadenado"],
                        ["4", "Golpe encadenado", "Sin exigir crítico en Global"],
                        ["5", "Aluvión", "Ataque básico / generar Furia (clic izq.)"],
                        ["6", "Golpe ascendente", "Tras Puño explosivo en Frenesí"],
                        ["7", "Eliminación de impacto", "Desde nivel 16"],
                        ["8", "Golpe de superficie", "Control / grupos"],
                        ["9", "Ráfaga de Tifón", "Solo con Tambaleo"],
                        ["10", "Patada barredora", "Tras bloqueo"],
                        ["11", "Golpe de Vendaval", "Entrada / recolocar (a mano)"],
                        ["12", "Embestida con el hombro", "Cierre de distancia"],
                    ],
                },
                {
                    "tipo": "aviso",
                    "texto": "Descripciones detalladas y especializaciones: pendiente de catálogo oficial ES (hoy solo nombres + EN de cliente parcial).",
                },
            ],
            "estigmas": [
                {
                    "titulo": "Estigmas (nombres oficiales)",
                    "tipo": "tabla",
                    "columnas": ["Prioridad guía", "Estigma", "Notas"],
                    "filas": [
                        ["1", "Furia", "Antes de ventana fuerte"],
                        ["2", "Clon", "Con daño de Frenesí"],
                        ["3", "Pulverización", "Jefes y grupos"],
                        ["4", "Bloqueo concentrado", "Supervivencia"],
                        ["5", "Corte impetuoso", "Entrada / tambaleo"],
                        ["—", "Corte sanguíneo", "Solo / absorción"],
                        ["—", "Descarga de energía", "Pendiente confirmar nombre ES en cliente (API rara)"],
                        ["—", "Imparable / Paso súbito / Terremoto / Fuerza máxima / Golpe de asalto / Invocación de Área", "Según contenido"],
                    ],
                },
            ],
            "daevanion": [
                {
                    "tipo": "aviso",
                    "texto": (
                        "Tableros Nezekan/Zikel/Vaizel/Triniel/Ariel/Azphel desde Questlog (categoría fighter). "
                        "Marchután está en la guía personal (visor local); no figura en el planificador web de las otras clases."
                    ),
                },
            ],
            "rotacion": [
                {
                    "id": "formato",
                    "tipo": "aviso",
                    "texto": (
                        "Columnas **6, 7 y 8**. Hasta 4 habilidades de **abajo hacia arriba** (1 = abajo = más prioridad). "
                        "Secuencia **6 → 7 → 8**, **10 ms** entre pasos, máx. 20 pasos. "
                        "**Clic der.** = macro; **clic izq.** = Aluvión. Nunca Q/E."
                    ),
                },
                {
                    "id": "macro-facil",
                    "titulo": "MACRO FÁCIL (cargas en macro)",
                    "tipo": "lista",
                    "items": [
                        "Columna 6 (abajo→arriba): 1. Puño explosivo · 2. Golpe ascendente · 3. Ataque circular",
                        "Columna 7: 1. Golpe encadenado · 2. Patada barredora · 3. Embestida con el hombro",
                        "Columna 8: 1. Golpe de superficie",
                        "Secuencia 6→7→8, 10 ms. Der: macro. Izq: Aluvión.",
                        "A mano: Frenesí (Furia alta), Golpe de Vendaval (lanzarte/recolocar), Ráfaga de Tifón (Tambaleo), Eliminación de impacto (desde 16).",
                    ],
                },
                {
                    "id": "macro-pro",
                    "titulo": "MACRO PRO (cargas a mano)",
                    "tipo": "lista",
                    "items": [
                        "Columna 6: 1. Ataque circular",
                        "Columna 7: 1. Golpe encadenado · 2. Patada barredora",
                        "Columna 8: 1. Golpe de superficie · 2. Embestida con el hombro",
                        "Secuencia 6→7→8, 10 ms. Der: macro. Izq: Aluvión.",
                        "A mano: Frenesí (Furia alta); dentro del Frenesí, Puño explosivo listo y justo después Golpe ascendente; Golpe de Vendaval; Ráfaga de Tifón (Tambaleo); Eliminación de impacto (desde 16).",
                        "Golpe de Vendaval y habilidades que desplazan van a mano.",
                    ],
                },
                {
                    "tipo": "aviso",
                    "texto": "KR desde 11/11 usa 투기 tras bloqueo: **no existe en Global**. No copies esas macros.",
                },
            ],
            "coleccionables": [
                {
                    "tipo": "aviso",
                    "texto": "Pendiente: líneas de arcanas/afinación confirmadas en Global para Luchador.",
                },
            ],
            "mascotas": [
                {
                    "tipo": "aviso",
                    "texto": "Orientación PvE: Ataque, Ataque JcE, Crítico, Precisión. Confirmar en cliente.",
                },
            ],
        },
    }
    dest_txt = RAIZ / "data" / "textos" / "builds" / "brawler.json"
    dest_txt.parent.mkdir(parents=True, exist_ok=True)
    dest_txt.write_text(json.dumps(textos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"textos: -> {dest_txt}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    gen_daevanion()
    habs = gen_catalogo()
    gen_build_y_textos(habs)


if __name__ == "__main__":
    main()
