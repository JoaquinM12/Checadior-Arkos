"""Prioriza los Qt DLL empaquetados frente a Qt ajenos presentes en PATH."""
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    raiz = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    directorios = [raiz / "PySide6", raiz / "shiboken6", raiz]
    rutas_validas = [str(ruta) for ruta in directorios if ruta.is_dir()]
    os.environ["PATH"] = os.pathsep.join(
        rutas_validas + [os.environ.get("PATH", "")]
    )
    for variable in (
        "QT_PLUGIN_PATH",
        "QT_QPA_PLATFORM_PLUGIN_PATH",
        "QT_QPA_FONTDIR",
        "QML_IMPORT_PATH",
        "QML2_IMPORT_PATH",
    ):
        os.environ.pop(variable, None)
    _ARKOS_DLL_HANDLES = []
    if hasattr(os, "add_dll_directory"):
        for ruta in directorios:
            if ruta.is_dir():
                _ARKOS_DLL_HANDLES.append(os.add_dll_directory(str(ruta)))
