"""Rutas persistentes y de recursos, también compatibles con PyInstaller."""

import os
import shutil
import sys
from pathlib import Path


def ruta_proyecto():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def ruta_recurso(*partes):
    """Busca un recurso en el bundle y en el árbol fuente de desarrollo."""
    bases = []
    empaquetado = getattr(sys, "_MEIPASS", None)
    if empaquetado:
        bases.append(Path(empaquetado))
    bases.extend((ruta_proyecto(), Path(__file__).resolve().parent.parent))

    revisadas = set()
    for base in bases:
        base = base.resolve()
        if base in revisadas:
            continue
        revisadas.add(base)
        candidato = base.joinpath(*partes)
        if candidato.exists():
            return candidato

    return bases[0].joinpath(*partes)


def ruta_datos_locales():
    """Conserva los datos fuera de la carpeta reemplazada por cada actualización."""
    if not getattr(sys, "frozen", False):
        return ruta_proyecto() / "DatosLocales"

    base_local = Path(
        os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    )
    destino = base_local / "ArkosChecador" / "DatosLocales"
    origen_anterior = ruta_proyecto() / "DatosLocales"

    if not destino.exists() and origen_anterior.is_dir():
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(origen_anterior, destino)

    destino.mkdir(parents=True, exist_ok=True)
    return destino
