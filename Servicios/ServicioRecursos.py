"""Rutas de recursos estáticos del proyecto y de ejecutables empaquetados."""

import sys
from pathlib import Path

from PySide6.QtGui import QColor, QPainter, QPixmap


def buscar_recurso(*partes):
    candidatos = []
    ruta_empaquetada = getattr(sys, "_MEIPASS", None)
    if ruta_empaquetada:
        candidatos.append(Path(ruta_empaquetada))
    candidatos.append(Path(__file__).resolve().parent.parent)
    candidatos.append(Path(sys.executable).resolve().parent)

    for base in candidatos:
        ruta = base.joinpath(*partes)
        if ruta.is_file():
            return ruta

    return candidatos[0].joinpath(*partes) if candidatos else Path(*partes)


def ruta_logo_arkos():
    return buscar_recurso("Imagenes", "LogoReportes.png")


def cargar_logo_arkos(color=None):
    """Carga el logo transparente y permite recolorear solo sus trazos."""

    pixmap = QPixmap(str(ruta_logo_arkos()))
    if pixmap.isNull() or not color:
        return pixmap

    recoloreado = QPixmap(pixmap.size())
    recoloreado.fill(QColor(0, 0, 0, 0))
    painter = QPainter(recoloreado)
    painter.drawPixmap(0, 0, pixmap)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(recoloreado.rect(), QColor(color))
    painter.end()
    return recoloreado
