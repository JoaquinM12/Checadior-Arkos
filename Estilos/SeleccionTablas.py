"""Comportamiento y resaltado uniforme para las tablas de administración."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView


def aplicar_seleccion_tabla(tabla):
    """Hace que la selección de una fila completa sea clara y consistente."""

    tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    tabla.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    selector = "QTableWidget"
    if tabla.objectName():
        selector += f"#{tabla.objectName()}"

    tabla.setStyleSheet(tabla.styleSheet() + f"""
        {selector} {{
            selection-background-color: #0B4A76;
            selection-color: #FFFFFF;
        }}

        {selector}::item:selected {{
            background-color: #0B4A76;
            color: #FFFFFF;
            border-top: 1px solid #F28C28;
            border-bottom: 1px solid #F28C28;
            font-weight: 600;
        }}
    """)
