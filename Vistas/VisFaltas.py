from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame,
    QScrollArea, QDateEdit, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QAbstractItemView,
)

from Servicios.ServicioAsistencias import cargar_faltas


class VisFaltas(QWidget):

    def __init__(self):
        super().__init__()
        self.setObjectName("paginaFaltas")
        self.registros = []
        self.crear_estilos()
        self.crear_interfaz()

    def crear_estilos(self):
        self.setStyleSheet("""
            QWidget#paginaFaltas { background: #FFFFFF; color: #1B2E43; font-family: "Segoe UI"; }
            QScrollArea { background: #FFFFFF; border: none; }
            QScrollArea QWidget#contenidoFaltas { background: #FFFFFF; color: #1B2E43; }
            QWidget#paginaFaltas QLabel { color: #1B2E43; }
            QFrame#hero { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #092746,stop:1 #14598C); border-radius: 16px; }
            QFrame#hero QLabel#tituloHero { color: white; font-size: 22pt; font-weight: 800; }
            QFrame#hero QLabel#textoHero { color: #D6E4F0; font-size: 10pt; }
            QFrame#hero QLabel#eyebrow { color: #F7B267; font-weight: 800; }
            QLabel#tituloSeccion { color: #0B2D4B; font-size: 14pt; font-weight: 800; }
            QLabel#valorDato { color: #18334D; font-size: 22pt; font-weight: 800; }
            QLabel#nombreDato { color: #526B82; font-weight: 700; }
            QFrame#tarjeta, QFrame#panel { background: white; border: 1px solid #E1E8F0; border-radius: 12px; }
            QLineEdit, QDateEdit { min-height: 34px; border: 1px solid #CBD5E1; border-radius: 6px; padding: 3px 8px; background: #FFFFFF; color: #1B2E43; selection-background-color: #14598C; selection-color: #FFFFFF; }
            QDateEdit::drop-down { background: #F1F5F9; border-left: 1px solid #CBD5E1; width: 24px; }
            QCalendarWidget QWidget { background: #FFFFFF; color: #1B2E43; }
            QCalendarWidget QToolButton { color: #1B2E43; background: #FFFFFF; }
            QCalendarWidget QAbstractItemView { color: #1B2E43; background: #FFFFFF; selection-background-color: #14598C; selection-color: #FFFFFF; }
            QPushButton { min-height: 36px; padding: 0 14px; border: none; border-radius: 6px; background: #14598C; color: white; font-weight: 700; }
            QPushButton:hover { background: #0B4776; }
            QTableWidget { background: #FFFFFF; alternate-background-color: #F8FAFC; color: #1B2E43; border: none; gridline-color: #E8EEF4; selection-background-color: #DCEBFA; selection-color: #163A59; }
            QTableWidget::item { color: #1B2E43; padding: 4px; }
            QHeaderView::section { background: #F1F5F9; color: #526B82; padding: 9px; border: none; font-weight: 800; }
        """)

    def crear_interfaz(self):
        base = QVBoxLayout(self)
        base.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        contenido = QWidget()
        contenido.setObjectName("contenidoFaltas")
        contenido.setAutoFillBackground(True)
        layout = QVBoxLayout(contenido)
        layout.setContentsMargins(26, 24, 26, 26)
        layout.setSpacing(16)

        hero = QFrame()
        hero.setObjectName("hero")
        hero.setStyleSheet(
            "QFrame#hero { background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #092746,stop:1 #14598C); border:0; border-radius:16px; }"
        )
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(24, 20, 24, 20)
        eyebrow = QLabel("ARKOS  /  CONTROL DE ASISTENCIA")
        eyebrow.setObjectName("eyebrow")
        eyebrow.setStyleSheet("color:#F7B267; background:transparent; border:none; font-weight:800;")
        titulo = QLabel("Faltas")
        titulo.setObjectName("tituloHero")
        titulo.setStyleSheet("color:#FFFFFF; background:transparent; border:none; font-size:22pt; font-weight:800;")
        descripcion = QLabel("Consulta las ausencias, su motivo y los maestros suplentes registrados.")
        descripcion.setObjectName("textoHero")
        descripcion.setStyleSheet("color:#D6E4F0; background:transparent; border:none; font-size:10pt;")
        hero_layout.addWidget(eyebrow)
        hero_layout.addWidget(titulo)
        hero_layout.addWidget(descripcion)
        layout.addWidget(hero)

        resumen = QGridLayout()
        resumen.setSpacing(12)
        self.valor_faltas = self.crear_tarjeta(resumen, 0, "Faltas en el periodo")
        self.valor_maestros = self.crear_tarjeta(resumen, 1, "Maestros con falta")
        self.valor_justificadas = self.crear_tarjeta(resumen, 2, "Faltas justificadas")
        layout.addLayout(resumen)

        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(16, 15, 16, 16)
        filtros = QHBoxLayout()
        self.fecha_inicio = QDateEdit()
        self.fecha_inicio.setCalendarPopup(True)
        self.fecha_inicio.setDisplayFormat("dd/MM/yyyy")
        self.fecha_inicio.setStyleSheet("color:#1B2E43; background:#FFFFFF;")
        self.fecha_fin = QDateEdit()
        self.fecha_fin.setCalendarPopup(True)
        self.fecha_fin.setDisplayFormat("dd/MM/yyyy")
        self.fecha_fin.setStyleSheet("color:#1B2E43; background:#FFFFFF;")
        hoy = QDate.currentDate()
        self.fecha_inicio.setDate(QDate(hoy.year(), hoy.month(), 1))
        self.fecha_fin.setDate(hoy)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar maestro, materia, motivo o suplente…")
        self.buscar.setStyleSheet("color:#1B2E43; background:#FFFFFF; selection-background-color:#14598C; selection-color:#FFFFFF;")
        self.btn_actualizar = QPushButton("ACTUALIZAR")
        filtros.addWidget(QLabel("Desde"))
        filtros.addWidget(self.fecha_inicio)
        filtros.addWidget(QLabel("Hasta"))
        filtros.addWidget(self.fecha_fin)
        filtros.addWidget(self.buscar, 1)
        filtros.addWidget(self.btn_actualizar)
        panel_layout.addLayout(filtros)

        self.tabla = QTableWidget(0, 8)
        self.tabla.setStyleSheet("background:#FFFFFF; color:#1B2E43; alternate-background-color:#F8FAFC; selection-background-color:#DCEBFA; selection-color:#163A59; gridline-color:#E8EEF4;")
        self.tabla.horizontalHeader().setStyleSheet("QHeaderView::section { background:#F1F5F9; color:#526B82; padding:9px; border:none; font-weight:800; }")
        self.tabla.setHorizontalHeaderLabels([
            "MAESTRO", "FECHA", "HORARIO", "MATERIA", "CARRERA / CUATRIMESTRE", "TIPO", "MOTIVO", "SUPLENTE"
        ])
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(6, QHeaderView.Stretch)
        panel_layout.addWidget(self.tabla)
        self.lbl_estado = QLabel("")
        self.lbl_estado.setStyleSheet("color:#718096;")
        panel_layout.addWidget(self.lbl_estado)
        layout.addWidget(panel, 1)
        scroll.setWidget(contenido)
        scroll.viewport().setStyleSheet("background:#FFFFFF;")
        base.addWidget(scroll)

        self.btn_actualizar.clicked.connect(self.cargar_datos)
        self.buscar.textChanged.connect(self.mostrar_registros)
        self.fecha_inicio.dateChanged.connect(self.cargar_datos)
        self.fecha_fin.dateChanged.connect(self.cargar_datos)

    @staticmethod
    def crear_tarjeta(grid, columna, texto):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        layout = QVBoxLayout(tarjeta)
        layout.setContentsMargins(16, 13, 16, 13)
        valor = QLabel("0")
        valor.setObjectName("valorDato")
        nombre = QLabel(texto)
        nombre.setObjectName("nombreDato")
        layout.addWidget(valor)
        layout.addWidget(nombre)
        grid.addWidget(tarjeta, 0, columna)
        grid.setColumnStretch(columna, 1)
        return valor

    def cargar_datos(self, *_):
        inicio = self.fecha_inicio.date().toString("yyyy-MM-dd")
        fin = self.fecha_fin.date().toString("yyyy-MM-dd")
        if inicio > fin:
            QMessageBox.warning(self, "Periodo no válido", "La fecha inicial no puede ser posterior a la fecha final.")
            return
        try:
            self.registros = cargar_faltas(inicio, fin)
            self.mostrar_registros()
        except Exception as error:
            QMessageBox.critical(self, "Error al cargar faltas", f"No se pudieron consultar los registros.\n\n{error}")

    def aplicar_faltas_cargadas(self, registros):
        self.registros = registros or []
        self.mostrar_registros()

    def mostrar_registros(self, *_):
        consulta = self.buscar.text().strip().casefold()
        visibles = [r for r in self.registros if consulta in " ".join(str(r.get(k) or "") for k in (
            "nombre", "apellido", "materia", "carrera", "cuatrimestre", "observaciones", "maestro_cubrio", "tipo"
        )).casefold()]
        self.tabla.setRowCount(len(visibles))
        for fila, registro in enumerate(visibles):
            fecha = registro.get("fecha")
            hora_inicio = registro.get("hora_inicio")
            hora_fin = registro.get("hora_fin")
            horario = "–".join(
                valor.strftime("%H:%M") if hasattr(valor, "strftime") else str(valor or "")[:5]
                for valor in (hora_inicio, hora_fin)
            )
            datos = [
                f"{registro.get('nombre', '')} {registro.get('apellido', '')}".strip(),
                fecha.strftime("%d/%m/%Y") if hasattr(fecha, "strftime") else str(fecha or ""),
                horario,
                registro.get("materia", ""),
                f"{registro.get('carrera', '')} / {registro.get('cuatrimestre', '')}",
                "Justificada" if registro.get("tipo") == "JUSTIFICADA" else "No justificada",
                registro.get("observaciones") or "—",
                registro.get("maestro_cubrio") or "—",
            ]
            for columna, dato in enumerate(datos):
                item = QTableWidgetItem(str(dato))
                if columna == 5:
                    item.setTextAlignment(Qt.AlignCenter)
                self.tabla.setItem(fila, columna, item)
        total = len(self.registros)
        maestros = {r.get("id_maestro") for r in self.registros}
        justificadas = sum(r.get("tipo") == "JUSTIFICADA" for r in self.registros)
        self.valor_faltas.setText(str(total))
        self.valor_maestros.setText(str(len(maestros)))
        self.valor_justificadas.setText(str(justificadas))
        self.lbl_estado.setText(
            "No hay faltas en el periodo seleccionado."
            if total == 0 else f"Mostrando {len(visibles)} de {total} faltas del periodo."
        )
