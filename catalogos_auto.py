"""Refresh Forge's generated game catalogs once a week on an HTML visit."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOG = logging.getLogger(__name__)
RAIZ = Path(__file__).resolve().parent
INTERVALO = timedelta(days=7)
REINTENTO = timedelta(hours=24)
LIMITE_SEGUNDOS = 20 * 60
GENERADORES = (
    ("scripts/generar_equipo.py", "--refrescar"),
    ("scripts/generar_catalogo.py", "--refrescar"),
    ("scripts/generar_daevanion.py", "--refrescar"),
)

_lock = threading.Lock()
_en_curso = False


def _estado_path(raiz: Path) -> Path:
    return raiz / "data" / ".catalogos-auto.json"


def _leer_estado(raiz: Path) -> dict:
    try:
        return json.loads(_estado_path(raiz).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}


def _guardar_estado(raiz: Path, estado: dict) -> None:
    path = _estado_path(raiz)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporal = path.with_suffix(path.suffix + ".tmp")
    temporal.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
    temporal.replace(path)


def _fecha(valor) -> datetime | None:
    if not valor:
        return None
    try:
        fecha = datetime.fromisoformat(valor)
        return fecha.replace(tzinfo=timezone.utc) if fecha.tzinfo is None else fecha.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _respaldo(raiz: Path, destino: Path) -> None:
    for relativa in ("data/equipo", "data/catalogo", "data/daevanion"):
        origen = raiz / relativa
        if origen.is_dir():
            shutil.copytree(origen, destino / relativa)
    stats = raiz / "data/estadisticas.json"
    if stats.is_file():
        (destino / "data").mkdir(parents=True, exist_ok=True)
        shutil.copy2(stats, destino / "data/estadisticas.json")


def _restaurar(raiz: Path, respaldo: Path) -> None:
    for relativa in ("data/equipo", "data/catalogo", "data/daevanion"):
        origen = respaldo / relativa
        destino = raiz / relativa
        if destino.exists():
            shutil.rmtree(destino)
        if origen.exists():
            shutil.copytree(origen, destino)
    stats = raiz / "data/estadisticas.json"
    copia_stats = respaldo / "data/estadisticas.json"
    if copia_stats.exists():
        shutil.copy2(copia_stats, stats)
    elif stats.exists():
        stats.unlink()


def iniciar_si_corresponde(raiz: Path | str = RAIZ) -> bool:
    """Schedule an update if due; return immediately without blocking the request."""
    global _en_curso
    raiz = Path(raiz)
    ahora = datetime.now(timezone.utc)
    with _lock:
        if _en_curso:
            return False
        estado = _leer_estado(raiz)
        exito = _fecha(estado.get("ultimo_exito"))
        intento = _fecha(estado.get("ultimo_intento"))
        if exito and ahora - exito < INTERVALO:
            return False
        if intento and ahora - intento < REINTENTO:
            return False
        estado["ultimo_intento"] = ahora.isoformat()
        _guardar_estado(raiz, estado)
        _en_curso = True
        threading.Thread(target=_refrescar, args=(raiz,), name="forge-catalog-refresh", daemon=True).start()
        return True


def _refrescar(raiz: Path) -> None:
    global _en_curso
    ahora = datetime.now(timezone.utc)
    try:
        with tempfile.TemporaryDirectory(prefix="forge-catalog-backup-") as temp:
            respaldo = Path(temp)
            _respaldo(raiz, respaldo)
            try:
                for script, argumento in GENERADORES:
                    resultado = subprocess.run(
                        [sys.executable, str(raiz / script), argumento],
                        cwd=raiz,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=LIMITE_SEGUNDOS,
                        check=False,
                    )
                    if resultado.returncode:
                        detalle = (resultado.stderr or resultado.stdout or "sin detalle")[-4000:]
                        raise RuntimeError(f"{script} terminó con código {resultado.returncode}: {detalle}")
            except Exception:
                _restaurar(raiz, respaldo)
                raise
        estado = _leer_estado(raiz)
        estado["ultimo_exito"] = ahora.isoformat()
        estado.pop("ultimo_error", None)
        _guardar_estado(raiz, estado)
        LOG.info("Catálogos Forge actualizados automáticamente (%s)", ahora.isoformat())
    except Exception as exc:
        estado = _leer_estado(raiz)
        estado["ultimo_error"] = str(exc)[:4000]
        _guardar_estado(raiz, estado)
        LOG.exception("Falló el refresco semanal de los catálogos Forge")
    finally:
        with _lock:
            _en_curso = False
