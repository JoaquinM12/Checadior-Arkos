
# ==========================================================
# ARKOS CHECADOR
# Archivo: Vistas/VisInicio.py
# Panel principal y navegación del sistema
# ==========================================================

from datetime import datetime

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QGridLayout,
    QStackedWidget,
    QMessageBox,
    QScrollArea,
    QSizePolicy
)

from PySide6.QtCore import Qt, Signal, QTimer, QThread

from Servicios.ServicioDashboard import cargar_resumen_dashboard
from Servicios.ServicioRecursos import cargar_logo_arkos
from Servicios.ServicioAuditoria import establecer_actor


class TrabajadorRespaldoAutomatico(QThread):
    terminado = Signal(object, object)

    def run(self):
        try:
            from Servicios.ServicioRespaldos import crear_respaldo_automatico
            self.terminado.emit(crear_respaldo_automatico(), None)
        except Exception as error:
            self.terminado.emit(None, str(error))


class TrabajadorCargaSeccion(QThread):
    resultado_listo = Signal(str, object, object)

    def __init__(self, nombre, parametros=None, parent=None):
        super().__init__(parent)
        self.nombre = nombre
        self.parametros = parametros or {}

    def run(self):
        try:
            from Servicios.ServicioCargaInicialVistas import cargar_datos_seccion
            resultado = cargar_datos_seccion(self.nombre, self.parametros)
            self.resultado_listo.emit(self.nombre, resultado, None)
        except Exception as error:
            self.resultado_listo.emit(self.nombre, None, str(error))


class TrabajadorDashboard(QThread):
    resumen_listo = Signal(object, object)

    def run(self):
        try:
            self.resumen_listo.emit(cargar_resumen_dashboard(), None)
        except Exception as error:
            self.resumen_listo.emit(None, str(error))



# ==========================================================
# COLORES
# ==========================================================

AZUL_MARINO = "#001F3F"
AZUL = "#003B73"
NARANJA = "#FF851B"

FONDO = "#F1F5F9"
BLANCO = "#FFFFFF"

TEXTO = "#1E293B"
TEXTO_SECUNDARIO = "#64748B"

BORDE = "#E2E8F0"

PERMISOS_SECCIONES = {
    "Administrador": frozenset({
        "Inicio", "Checador facial", "Maestros", "Materias", "Horarios",
        "Asistencias", "Control diario", "Retardos", "Faltas",
        "Reportes", "Configuración",
    }),
    "Director": frozenset({
        "Inicio", "Asistencias", "Retardos", "Faltas", "Reportes",
    }),
    "Control Escolar": frozenset({
        "Inicio", "Checador facial", "Maestros", "Materias", "Horarios",
        "Asistencias", "Control diario", "Retardos", "Faltas", "Reportes",
    }),
    "Prefecto": frozenset({
        "Checador facial", "Control diario", "Retardos", "Faltas",
    }),
    "Coordinación Académica": frozenset({
        "Inicio", "Maestros", "Materias", "Horarios", "Asistencias",
        "Control diario", "Retardos", "Faltas", "Reportes",
    }),
    "Maestro": frozenset({"Checador facial"}),
    "Recursos Humanos": frozenset({
        "Inicio", "Maestros", "Asistencias", "Control diario", "Retardos",
        "Faltas", "Reportes",
    }),
    "Consulta": frozenset({
        "Inicio", "Asistencias", "Retardos", "Faltas", "Reportes",
    }),
}

SECCIONES_EDITABLES_POR_ROL = {
    "Administrador": PERMISOS_SECCIONES["Administrador"],
    "Director": frozenset(),
    "Control Escolar": frozenset({
        "Maestros", "Materias", "Horarios", "Asistencias", "Control diario",
    }),
    "Prefecto": frozenset({"Control diario"}),
    "Coordinación Académica": frozenset({"Materias", "Horarios"}),
    "Maestro": frozenset(),
    "Recursos Humanos": frozenset({
        "Maestros", "Asistencias", "Control diario",
    }),
    "Consulta": frozenset(),
}


# ==========================================================
# CLASE PRINCIPAL
# ==========================================================

class VisInicio(QWidget):

    cerrar_sesion_solicitado = Signal()

    def __init__(self):

        super().__init__()

        self.setObjectName("VisInicio")

        self.setMinimumSize(640, 420)

        self.setStyleSheet("""
            QWidget#VisInicio {
                background-color: #F1F5F9;
            }
        """)

        self.indices = {}
        self.paginas_provisionales = {}

        self.pagina_registro_rostro = None
        self.pagina_editar_maestro = None
        self.pagina_checador = None
        self.pagina_maestros = None
        self.pagina_nuevo_maestro = None
        self.pagina_materias = None
        self.pagina_horarios = None
        self.pagina_asistencias = None
        self.pagina_control_diario = None
        self.pagina_reportes = None
        self.pagina_retardos = None
        self.pagina_faltas = None
        self.pagina_configuracion = None

        self.indicadores = {}
        self.tarjetas_indicadores = []
        self._columnas_indicadores = None

        self.botones_menu = {}
        self._tamano_fuente_hora = None
        self.usuario_actual = None
        self.secciones_permitidas = frozenset()
        self.secciones_editables = frozenset()
        self._trabajador_dashboard = None
        self._ultima_carga_seccion = {}
        self._secciones_en_carga = set()
        self._trabajadores_carga = {}
        self._trabajador_respaldo = None

        self.crear_interfaz()

        self.actualizar_fecha_hora_inicio()
        self.timer_reloj = QTimer(self)
        self.timer_reloj.timeout.connect(
            self.actualizar_fecha_hora_inicio
        )
        self.timer_reloj.start(1000)

        self.timer_supervision = QTimer(self)
        self.timer_supervision.timeout.connect(
            self.actualizar_supervision
        )
        # Se activa únicamente tras una sesión válida.
        self.timer_respaldo = QTimer(self)
        self.timer_respaldo.setInterval(15 * 60 * 1000)
        self.timer_respaldo.timeout.connect(self._iniciar_respaldo_automatico)

    # ======================================================
    # ADAPTACIÓN AL CAMBIO DE TAMAÑO
    # ======================================================

    def resizeEvent(self, event):

        super().resizeEvent(event)

        ancho = self.width()

        if ancho < 1000:
            self.menu_lateral.setFixedWidth(190)
        elif ancho < 1250:
            self.menu_lateral.setFixedWidth(215)
        else:
            self.menu_lateral.setFixedWidth(245)

        self.actualizar_distribucion_indicadores()
        self.ajustar_elementos_responsivos(ancho)

    # ======================================================
    # DISTRIBUCIÓN RESPONSIVA DE INDICADORES
    # ======================================================

    def actualizar_distribucion_indicadores(self):

        if not hasattr(self, "grid_indicadores"):
            return

        ancho = self.scroll.viewport().width()

        columnas = 1 if ancho < 650 else 2

        if columnas == self._columnas_indicadores:
            return

        self._columnas_indicadores = columnas

        while self.grid_indicadores.count():

            elemento = self.grid_indicadores.takeAt(0)

            if elemento.widget():
                elemento.widget().setParent(None)

        for indice, tarjeta in enumerate(
            self.tarjetas_indicadores
        ):

            fila = indice // columnas
            columna = indice % columnas

            self.grid_indicadores.addWidget(
                tarjeta,
                fila,
                columna
            )

        for columna in range(2):

            self.grid_indicadores.setColumnStretch(
                columna,
                1 if columna < columnas else 0
            )

    # ======================================================
    # AJUSTES RESPONSIVOS
    # ======================================================

    def ajustar_elementos_responsivos(self, ancho):

        if not hasattr(self, "layout_encabezado"):
            return

        if ancho < 750:

            tamano_fuente_hora = 18

            self.tarjeta_reloj.setMinimumWidth(160)
            self.tarjeta_reloj.setMaximumWidth(195)

            self.boton_checador.setMinimumWidth(135)

            self.layout_contenido.setContentsMargins(
                15, 15, 15, 15
            )

            self.layout_contenido.setSpacing(14)

            self.banner.setMinimumHeight(155)
            self.banner.setMaximumHeight(185)

        elif ancho < 1100:

            tamano_fuente_hora = 21

            self.tarjeta_reloj.setMinimumWidth(205)
            self.tarjeta_reloj.setMaximumWidth(230)

            self.boton_checador.setMinimumWidth(155)

            self.layout_contenido.setContentsMargins(
                22, 20, 22, 18
            )

            self.layout_contenido.setSpacing(17)

            self.banner.setMinimumHeight(145)
            self.banner.setMaximumHeight(165)

        else:

            tamano_fuente_hora = 23

            self.tarjeta_reloj.setMinimumWidth(235)
            self.tarjeta_reloj.setMaximumWidth(270)

            self.boton_checador.setMinimumWidth(175)

            self.layout_contenido.setContentsMargins(
                30, 25, 30, 20
            )

            self.layout_contenido.setSpacing(20)

            self.banner.setMinimumHeight(135)
            self.banner.setMaximumHeight(155)

        if self._tamano_fuente_hora != tamano_fuente_hora:
            self.lbl_hora.setStyleSheet(f"""
                color: #003B73;
                font-size: {tamano_fuente_hora}px;
                font-weight: bold;
                background: transparent;
                border: none;
            """)
            self._tamano_fuente_hora = tamano_fuente_hora

        self.actualizar_distribucion_indicadores()

    # ======================================================
    # INTERFAZ PRINCIPAL
    # ======================================================

    def crear_interfaz(self):

        principal = QHBoxLayout(self)

        principal.setContentsMargins(0, 0, 0, 0)
        principal.setSpacing(0)

        # ==================================================
        # MENÚ LATERAL
        # ==================================================

        self.menu_lateral = QFrame()
        self.menu_lateral.setFixedWidth(245)

        self.menu_lateral.setStyleSheet("""
            QFrame#MenuLateral {
                background-color: #001F3F;
                border: none;
            }
        """)

        self.menu_lateral.setObjectName("MenuLateral")

        layout_menu = QVBoxLayout(self.menu_lateral)

        layout_menu.setContentsMargins(
            12, 20, 12, 16
        )

        layout_menu.setSpacing(7)

        # LOGOTIPO

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo.setFixedSize(170, 120)
        logo.setToolTip("Centro de Estudios Universitarios ARKOS")
        pixmap_logo = cargar_logo_arkos("#FFFFFF")
        if not pixmap_logo.isNull():
            logo.setPixmap(pixmap_logo.scaled(
                158, 108, Qt.KeepAspectRatio, Qt.SmoothTransformation
            ))
        else:
            logo.setText("ARKOS")

        logo.setStyleSheet("""
            color: #FFFFFF;
            background: transparent;
            border: none;
            font-size: 24px;
            font-weight: bold;
        """)

        subtitulo = QLabel("CHECADOR DOCENTE")
        subtitulo.setAlignment(Qt.AlignCenter)

        subtitulo.setStyleSheet("""
            color: #93C5FD;
            font-size: 10px;
            font-weight: bold;
            background: transparent;
            padding-bottom: 18px;
        """)

        layout_menu.addWidget(logo, 0, Qt.AlignHCenter)
        layout_menu.addWidget(subtitulo)

        # ==================================================
        # ÁREA DESLIZABLE DEL MENÚ
        # ==================================================

        self.scroll_menu = QScrollArea()

        self.scroll_menu.setWidgetResizable(True)
        self.scroll_menu.setFrameShape(QFrame.NoFrame)

        self.scroll_menu.setHorizontalScrollBarPolicy(
            Qt.ScrollBarAlwaysOff
        )

        self.scroll_menu.setVerticalScrollBarPolicy(
            Qt.ScrollBarAsNeeded
        )

        self.scroll_menu.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }

            QScrollBar:vertical {
                background: #002B50;
                width: 5px;
                border: none;
            }

            QScrollBar::handle:vertical {
                background: #64748B;
                border-radius: 2px;
                min-height: 25px;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        contenido_menu = QWidget()

        contenido_menu.setStyleSheet("""
            QWidget {
                background: transparent;
            }
        """)

        self.layout_opciones = QVBoxLayout(contenido_menu)

        self.layout_opciones.setContentsMargins(
            0, 0, 0, 0
        )

        self.layout_opciones.setSpacing(6)

        self.scroll_menu.setWidget(contenido_menu)

        layout_menu.addWidget(self.scroll_menu, 1)

        # ==================================================
        # CONTENEDOR DE PÁGINAS
        # ==================================================

        self.paginas = QStackedWidget()

        self.paginas.setStyleSheet("""
            QStackedWidget {
                background-color: #F1F5F9;
                border: none;
            }
        """)

        # ==================================================
        # INICIO
        # ==================================================

        self.pagina_inicio = self.crear_pagina_inicio()
        self.indices["Inicio"] = self.paginas.addWidget(self.pagina_inicio)

        # Las demás pantallas se crean cuando se visitan por primera vez.
        # Esto evita construir formularios y consultar MySQL durante el arranque.
        for nombre in (
            "Checador facial", "Maestros", "Nuevo maestro", "Materias",
            "Horarios", "Asistencias", "Control diario", "Reportes",
            "Retardos", "Faltas", "Configuración",
        ):
            placeholder = QWidget()
            placeholder.setObjectName(f"CargaInicial_{nombre.replace(' ', '_')}")
            self.indices[nombre] = self.paginas.addWidget(placeholder)

        # ==================================================
        # BOTONES DEL MENÚ

        opciones = [
            "Inicio",
            "Checador facial",
            "Maestros",
            "Materias",
            "Horarios",
            "Asistencias",
            "Control diario",
            "Retardos",
            "Faltas",
            "Reportes",
            "Configuración"
        ]

        for opcion in opciones:

            boton = QPushButton(opcion)

            boton.setCursor(Qt.PointingHandCursor)
            boton.setMinimumHeight(43)
            boton.setCheckable(True)

            boton.setStyleSheet("""
                QPushButton {
                    color: #CBD5E1;
                    background-color: transparent;
                    border: none;
                    border-radius: 7px;
                    text-align: left;
                    padding-left: 14px;
                    font-size: 12px;
                }

                QPushButton:hover {
                    background-color: #003B73;
                    color: #FFFFFF;
                }

                QPushButton:checked {
                    background-color: #003B73;
                    color: #FFFFFF;
                    font-weight: bold;
                    border-left: 4px solid #FF851B;
                    padding-left: 10px;
                }
            """)

            boton.clicked.connect(
                lambda checked=False, nombre=opcion:
                self.cambiar_seccion(nombre)
            )

            self.layout_opciones.addWidget(boton)

            self.botones_menu[opcion] = boton

        self.layout_opciones.addStretch()

        # ==================================================
        # CERRAR SESIÓN
        # ==================================================

        cerrar = QPushButton("Cerrar sesión")

        cerrar.setMinimumHeight(43)
        cerrar.setCursor(Qt.PointingHandCursor)

        cerrar.setStyleSheet("""
            QPushButton {
                background-color: #991B1B;
                color: #FFFFFF;
                border: none;
                border-radius: 7px;
                font-weight: bold;
                font-size: 12px;
            }

            QPushButton:hover {
                background-color: #DC2626;
            }

            QPushButton:pressed {
                background-color: #7F1D1D;
            }
        """)

        cerrar.clicked.connect(
            self.cerrar_sesion_solicitado.emit
        )

        layout_menu.addWidget(cerrar)

        # ==================================================
        # AGREGAR ELEMENTOS PRINCIPALES
        # ==================================================

        principal.addWidget(self.menu_lateral)
        principal.addWidget(self.paginas, 1)

        self.paginas.setCurrentIndex(
            self.indices["Inicio"]
        )

        self.botones_menu["Inicio"].setChecked(True)

    def _asegurar_pagina(self, nombre):
        """Crea una vista pesada solo la primera vez que se abre."""
        atributos = {
            "Checador facial": "pagina_checador",
            "Maestros": "pagina_maestros",
            "Nuevo maestro": "pagina_nuevo_maestro",
            "Materias": "pagina_materias",
            "Horarios": "pagina_horarios",
            "Asistencias": "pagina_asistencias",
            "Control diario": "pagina_control_diario",
            "Reportes": "pagina_reportes",
            "Retardos": "pagina_retardos",
            "Faltas": "pagina_faltas",
            "Configuración": "pagina_configuracion",
        }
        atributo = atributos.get(nombre)
        if atributo is None:
            return None
        existente = getattr(self, atributo)
        if existente is not None:
            return existente

        if nombre == "Checador facial":
            from Vistas.VisChecador import VisChecador
            pagina = VisChecador()
            pagina.cerrar_sesion_solicitado.connect(
                self.cerrar_sesion_solicitado.emit
            )
        elif nombre == "Maestros":
            from Vistas.VisMaestros import VisMaestros
            pagina = VisMaestros()
            pagina.nuevo_maestro_solicitado.connect(self.mostrar_nuevo_maestro)
            pagina.editar_maestro_solicitado.connect(self.mostrar_editar_maestro)
            pagina.registro_rostro_solicitado.connect(self.mostrar_registro_rostro)
        elif nombre == "Nuevo maestro":
            from Vistas.VisNuevoMaestro import VisNuevoMaestro
            pagina = VisNuevoMaestro()
            pagina.cancelar_solicitado.connect(self.mostrar_maestros)
            pagina.maestro_guardado.connect(self.maestro_registrado)
        elif nombre == "Materias":
            from Vistas.VisMaterias import VisMaterias
            pagina = VisMaterias()
        elif nombre == "Horarios":
            from Vistas.VisHorarios import VisHorarios
            pagina = VisHorarios()
        elif nombre == "Asistencias":
            from Vistas.VisAsistencias import VisAsistencias
            pagina = VisAsistencias()
        elif nombre == "Control diario":
            from Vistas.VisControlDiario import VisControlDiario
            pagina = VisControlDiario()
        elif nombre == "Reportes":
            from Vistas.VisReportes import VisReportes
            pagina = VisReportes()
        elif nombre == "Retardos":
            from Vistas.VisRetardos import VisRetardos
            pagina = VisRetardos()
        elif nombre == "Faltas":
            from Vistas.VisFaltas import VisFaltas
            pagina = VisFaltas()
        else:
            from Vistas.VisConfiguracion import VisConfiguracion
            pagina = VisConfiguracion()
            pagina.volver_solicitado.connect(self.volver_al_panel_principal)

        indice = self.indices[nombre]
        placeholder = self.paginas.widget(indice)
        self.paginas.removeWidget(placeholder)
        self.paginas.insertWidget(indice, pagina)
        placeholder.deleteLater()
        setattr(self, atributo, pagina)

        if hasattr(pagina, "configurar_solo_lectura"):
            pagina.configurar_solo_lectura(
                nombre not in self.secciones_editables
            )

        return pagina

    # ======================================================
    # CREAR PÁGINA DE INICIO
    # ======================================================

    def crear_pagina_inicio(self):

        pagina = QWidget()
        pagina.setObjectName("PaginaInicio")

        pagina.setStyleSheet("""
            QWidget#PaginaInicio {
                background-color: #F1F5F9;
            }
        """)

        layout_principal = QVBoxLayout(pagina)

        layout_principal.setContentsMargins(
            0, 0, 0, 0
        )

        layout_principal.setSpacing(0)

        # ==================================================
        # SCROLL
        # ==================================================

        self.scroll = QScrollArea()

        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)

        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarAlwaysOff
        )

        self.scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarAsNeeded
        )

        self.scroll.setStyleSheet("""
            QScrollArea {
                background-color: #F1F5F9;
                border: none;
            }

            QScrollBar:vertical {
                background: #E2E8F0;
                width: 8px;
                border-radius: 4px;
                margin: 0px;
            }

            QScrollBar::handle:vertical {
                background: #94A3B8;
                border-radius: 4px;
                min-height: 30px;
            }

            QScrollBar::handle:vertical:hover {
                background: #64748B;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        contenido = QWidget()

        contenido.setStyleSheet("""
            QWidget {
                background-color: #F1F5F9;
            }
        """)

        self.layout_contenido = QVBoxLayout(contenido)

        self.layout_contenido.setContentsMargins(
            30, 25, 30, 20
        )

        self.layout_contenido.setSpacing(20)

        # ==================================================
        # ENCABEZADO
        # ==================================================

        self.layout_encabezado = QHBoxLayout()
        self.layout_encabezado.setSpacing(15)

        bloque_titulo = QVBoxLayout()
        bloque_titulo.setSpacing(5)

        titulo = QLabel("Panel de supervisión")

        titulo.setWordWrap(True)

        titulo.setStyleSheet("""
            color: #001F3F;
            font-size: 27px;
            font-weight: bold;
            background: transparent;
        """)

        descripcion = QLabel(
            "Resumen general de la actividad académica."
        )

        descripcion.setWordWrap(True)

        descripcion.setStyleSheet("""
            color: #475569;
            font-size: 13px;
            background: transparent;
        """)

        bloque_titulo.addWidget(titulo)
        bloque_titulo.addWidget(descripcion)

        self.layout_encabezado.addLayout(
            bloque_titulo,
            1
        )

        # ==================================================
        # RELOJ
        # ==================================================

        self.tarjeta_reloj = QFrame()

        self.tarjeta_reloj.setMinimumHeight(75)

        self.tarjeta_reloj.setSizePolicy(
            QSizePolicy.Preferred,
            QSizePolicy.Fixed
        )

        self.tarjeta_reloj.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
        """)

        layout_reloj = QVBoxLayout(
            self.tarjeta_reloj
        )

        layout_reloj.setContentsMargins(
            12, 9, 12, 9
        )

        layout_reloj.setSpacing(4)

        self.lbl_fecha = QLabel()
        self.lbl_hora = QLabel()

        self.lbl_fecha.setAlignment(Qt.AlignRight)
        self.lbl_fecha.setWordWrap(True)

        self.lbl_hora.setAlignment(Qt.AlignRight)

        self.lbl_fecha.setStyleSheet("""
            color: #64748B;
            font-size: 11px;
            font-weight: 600;
            background: transparent;
            border: none;
        """)

        self.lbl_hora.setStyleSheet("""
            color: #003B73;
            font-size: 23px;
            font-weight: bold;
            background: transparent;
            border: none;
        """)

        layout_reloj.addWidget(self.lbl_fecha)
        layout_reloj.addWidget(self.lbl_hora)

        self.layout_encabezado.addWidget(
            self.tarjeta_reloj
        )

        self.layout_contenido.addLayout(
            self.layout_encabezado
        )

        # ==================================================
        # BANNER
        # ==================================================

        self.banner = QFrame()

        self.banner.setMinimumHeight(135)
        self.banner.setMaximumHeight(170)

        self.banner.setStyleSheet("""
            QFrame {
                background-color: #001F3F;
                border: none;
                border-radius: 12px;
            }
        """)

        layout_banner = QHBoxLayout(self.banner)

        layout_banner.setContentsMargins(
            22, 18, 22, 18
        )

        layout_banner.setSpacing(15)

        texto_banner = QVBoxLayout()
        texto_banner.setSpacing(8)

        titulo_banner = QLabel("ARKOS CHECADOR")

        titulo_banner.setStyleSheet("""
            color: #FFFFFF;
            font-size: 23px;
            font-weight: bold;
            background: transparent;
            border: none;
        """)

        descripcion_banner = QLabel(
            "Control de asistencia y supervisión de la actividad docente."
        )

        descripcion_banner.setWordWrap(True)

        descripcion_banner.setStyleSheet("""
            color: #E2E8F0;
            font-size: 13px;
            background: transparent;
            border: none;
        """)

        texto_banner.addWidget(titulo_banner)
        texto_banner.addWidget(descripcion_banner)
        texto_banner.addStretch()

        layout_banner.addLayout(texto_banner, 1)

        self.boton_checador = QPushButton(
            "Abrir checador facial"
        )

        self.boton_checador.setMinimumHeight(43)

        self.boton_checador.setCursor(
            Qt.PointingHandCursor
        )

        self.boton_checador.setSizePolicy(
            QSizePolicy.Preferred,
            QSizePolicy.Fixed
        )

        self.boton_checador.setStyleSheet("""
            QPushButton {
                background-color: #FF851B;
                color: #FFFFFF;
                border: none;
                border-radius: 7px;
                padding: 0 15px;
                font-size: 12px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #E66F0B;
            }

            QPushButton:pressed {
                background-color: #C75A00;
            }
        """)

        self.boton_checador.clicked.connect(
            lambda: self.cambiar_seccion(
                "Checador facial"
            )
        )

        layout_banner.addWidget(
            self.boton_checador
        )

        self.layout_contenido.addWidget(
            self.banner
        )

        # ==================================================
        # INDICADORES
        # ==================================================

        titulo_indicadores = QLabel(
            "Indicadores generales"
        )

        titulo_indicadores.setStyleSheet("""
            color: #001F3F;
            font-size: 18px;
            font-weight: bold;
            background: transparent;
        """)

        self.layout_contenido.addWidget(
            titulo_indicadores
        )

        self.grid_indicadores = QGridLayout()
        self.grid_indicadores.setSpacing(14)

        tarjetas = [
            (
                "maestros",
                "MAESTROS REGISTRADOS",
                "Total de docentes",
                "#003B73"
            ),
            (
                "materias",
                "MATERIAS REGISTRADAS",
                "Materias activas",
                "#0F766E"
            ),
            (
                "clases",
                "CLASES IMPARTIDAS",
                "Total histórico",
                "#7C3AED"
            ),
            (
                "asistencias",
                "ASISTENCIAS DE HOY",
                "Clases registradas hoy",
                "#EA580C"
            )
        ]

        for clave, titulo, detalle, color in tarjetas:

            tarjeta = QFrame()

            tarjeta.setMinimumHeight(125)

            tarjeta.setSizePolicy(
                QSizePolicy.Expanding,
                QSizePolicy.Fixed
            )

            tarjeta.setStyleSheet("""
                QFrame {
                    background-color: #FFFFFF;
                    border: 1px solid #E2E8F0;
                    border-radius: 10px;
                }

                QFrame:hover {
                    border: 1px solid #94A3B8;
                }
            """)

            layout_tarjeta = QVBoxLayout(tarjeta)

            layout_tarjeta.setContentsMargins(
                17, 13, 17, 13
            )

            layout_tarjeta.setSpacing(5)

            lbl_titulo = QLabel(titulo)

            lbl_titulo.setWordWrap(True)

            lbl_titulo.setStyleSheet("""
                color: #475569;
                font-size: 11px;
                font-weight: bold;
                background: transparent;
                border: none;
            """)

            lbl_valor = QLabel("...")

            lbl_valor.setStyleSheet(f"""
                color: {color};
                font-size: 30px;
                font-weight: bold;
                background: transparent;
                border: none;
            """)

            lbl_detalle = QLabel(detalle)

            lbl_detalle.setWordWrap(True)

            lbl_detalle.setStyleSheet("""
                color: #64748B;
                font-size: 11px;
                background: transparent;
                border: none;
            """)

            layout_tarjeta.addWidget(lbl_titulo)
            layout_tarjeta.addWidget(lbl_valor)
            layout_tarjeta.addWidget(lbl_detalle)
            layout_tarjeta.addStretch()

            self.indicadores[clave] = lbl_valor

            self.tarjetas_indicadores.append(
                tarjeta
            )

        self.layout_contenido.addLayout(
            self.grid_indicadores
        )

        # ==================================================
        # ACTIVIDAD RECIENTE
        # ==================================================

        titulo_actividad = QLabel(
            "Actividad reciente"
        )

        titulo_actividad.setStyleSheet("""
            color: #001F3F;
            font-size: 18px;
            font-weight: bold;
            background: transparent;
        """)

        self.layout_contenido.addWidget(
            titulo_actividad
        )

        tarjeta_actividad = QFrame()

        tarjeta_actividad.setMinimumHeight(160)

        tarjeta_actividad.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Minimum
        )

        tarjeta_actividad.setStyleSheet("""
            QFrame {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 10px;
            }
        """)

        layout_actividad = QVBoxLayout(
            tarjeta_actividad
        )

        layout_actividad.setContentsMargins(
            18, 15, 18, 15
        )

        self.lbl_actividad = QLabel(
            "Consultando actividad..."
        )

        self.lbl_actividad.setWordWrap(True)
        self.lbl_actividad.setMinimumHeight(110)

        self.lbl_actividad.setStyleSheet("""
            color: #334155;
            font-size: 12px;
            background: transparent;
            border: none;
        """)

        layout_actividad.addWidget(
            self.lbl_actividad
        )

        self.layout_contenido.addWidget(
            tarjeta_actividad
        )

        # ==================================================
        # PIE DE PÁGINA
        # ==================================================

        pie = QLabel(
            "ARKOS CHECADOR  |  Sistema de supervisión docente"
        )

        pie.setAlignment(Qt.AlignCenter)

        pie.setStyleSheet("""
            color: #64748B;
            font-size: 10px;
            background: transparent;
            padding: 8px;
        """)

        self.layout_contenido.addWidget(pie)

        self.layout_contenido.addStretch()

        self.scroll.setWidget(contenido)

        layout_principal.addWidget(self.scroll)

        return pagina

    # ======================================================
    # FECHA Y HORA
    # ======================================================

    def actualizar_fecha_hora_inicio(self):

        ahora = datetime.now()

        dias = [
            "lunes", "martes", "miércoles",
            "jueves", "viernes", "sábado", "domingo"
        ]

        meses = [
            "enero", "febrero", "marzo",
            "abril", "mayo", "junio",
            "julio", "agosto", "septiembre",
            "octubre", "noviembre", "diciembre"
        ]

        fecha = (
            f"{dias[ahora.weekday()]}, "
            f"{ahora.day} de "
            f"{meses[ahora.month - 1]} de "
            f"{ahora.year}"
        )

        hora = ahora.strftime("%I:%M:%S %p")

        self.lbl_fecha.setText(fecha)
        self.lbl_hora.setText(hora)

    # ======================================================
    # ACTUALIZAR INDICADORES
    # ======================================================

    def actualizar_supervision(self):
        if self._trabajador_dashboard is not None:
            if self._trabajador_dashboard.isRunning():
                return
            self._trabajador_dashboard = None

        trabajador = TrabajadorDashboard(self)
        self._trabajador_dashboard = trabajador
        trabajador.resumen_listo.connect(self._mostrar_resumen_dashboard)
        trabajador.finished.connect(self._limpiar_trabajador_dashboard)
        trabajador.start()

    def _limpiar_trabajador_dashboard(self):
        trabajador = self.sender()
        if trabajador is self._trabajador_dashboard:
            self._trabajador_dashboard = None
        if trabajador is not None:
            trabajador.deleteLater()

    def _mostrar_resumen_dashboard(self, resumen, error):
        if error:
            print("ERROR AL CARGAR RESUMEN DEL PANEL:", error)
            for indicador in self.indicadores.values():
                indicador.setText("--")
            self.lbl_actividad.setText(
                "No fue posible consultar la actividad reciente."
            )
            self.lbl_actividad.setAlignment(Qt.AlignCenter)
            return

        try:
            conteos = resumen["conteos"]
            self.indicadores["maestros"].setText(str(conteos.get("maestros", 0)))
            self.indicadores["materias"].setText(str(conteos.get("materias", 0)))
            self.indicadores["clases"].setText(str(conteos.get("clases", 0)))
            self.indicadores["asistencias"].setText(str(conteos.get("asistencias_hoy", 0)))

            recientes = resumen["actividad_reciente"]

            if recientes:

                lineas = []

                for clase in recientes:

                    maestro = " ".join(filter(None, (
                        clase.get("nombre_maestro"),
                        clase.get("apellido_maestro"),
                    ))) or "Maestro no identificado"

                    materia = clase.get(
                        "materia",
                        "Materia no identificada"
                    )

                    fecha = clase.get(
                        "fecha",
                        "Sin fecha"
                    )

                    hora = clase.get("hora_asistencia") or "Sin hora"

                    if hasattr(fecha, "strftime"):
                        fecha = fecha.strftime("%d/%m/%Y")

                    if hasattr(hora, "strftime"):
                        hora = hora.strftime("%H:%M")

                    carrera = clase.get("carrera", "")

                    cuatrimestre = clase.get(
                        "cuatrimestre",
                        ""
                    )

                    contexto = " | ".join(
                        str(dato)
                        for dato in [
                            carrera,
                            cuatrimestre
                        ]
                        if dato
                    )

                    linea = (
                        f"•  {maestro}\n"
                        f"   {materia}\n"
                        f"   {fecha}  |  {hora}"
                    )

                    if contexto:
                        linea += f"\n   {contexto}"

                    lineas.append(linea)

                self.lbl_actividad.setText(
                    "\n\n".join(lineas)
                )

                self.lbl_actividad.setAlignment(
                    Qt.AlignLeft | Qt.AlignVCenter
                )

            else:

                self.lbl_actividad.setText(
                    "Todavía no hay clases impartidas registradas."
                )

                self.lbl_actividad.setAlignment(
                    Qt.AlignCenter
                )

        except Exception as error:

            print("ERROR AL CARGAR RESUMEN DEL PANEL:", error)

            for indicador in self.indicadores.values():
                indicador.setText("--")

            self.indicadores["clases"].setText("--")
            self.indicadores["asistencias"].setText("--")

            self.lbl_actividad.setText(
                "No fue posible consultar la actividad reciente."
            )

            self.lbl_actividad.setAlignment(
                Qt.AlignCenter
            )

    # ======================================================
    # NAVEGACIÓN
    # ======================================================

    def iniciar_sesion(self, cuenta):
        self.usuario_actual = cuenta or {}
        establecer_actor(self.usuario_actual)
        rol = self.usuario_actual.get("rol")
        if rol not in PERMISOS_SECCIONES:
            self.usuario_actual = None
            establecer_actor(None)
            self.secciones_permitidas = frozenset()
            self.menu_lateral.setVisible(False)
            return False

        self.secciones_permitidas = PERMISOS_SECCIONES[rol]
        self.secciones_editables = SECCIONES_EDITABLES_POR_ROL[rol]
        es_maestro = rol == "Maestro"

        if rol == "Administrador":
            self._iniciar_respaldo_automatico()
            self.timer_respaldo.start()
        else:
            self.timer_respaldo.stop()

        if "Inicio" in self.secciones_permitidas:
            self.timer_supervision.start(60000)
        else:
            self.timer_supervision.stop()

        self.menu_lateral.setVisible(not es_maestro)
        for nombre, boton in self.botones_menu.items():
            boton.setVisible(nombre in self.secciones_permitidas)

        if es_maestro:
            self._asegurar_pagina("Checador facial")
            self.pagina_checador.configurar_modo_maestro(True)
            self.paginas.setCurrentIndex(self.indices["Checador facial"])
        else:
            seccion_inicial = (
                "Inicio" if "Inicio" in self.secciones_permitidas
                else next((n for n in self.botones_menu if n in self.secciones_permitidas), None)
            )
            if seccion_inicial is None:
                return False
            self.cambiar_seccion(seccion_inicial)

        return True
    def preparar_cierre_sesion(self):
        self.timer_supervision.stop()
        self.timer_respaldo.stop()
        self._ultima_carga_seccion.clear()
        if self.pagina_checador is not None:
            self.pagina_checador.configurar_modo_maestro(False)
            self.pagina_checador.detener_camara()
        self.usuario_actual = None
        establecer_actor(None)
        self.secciones_permitidas = frozenset()
        self.secciones_editables = frozenset()
        for boton in self.botones_menu.values():
            boton.setVisible(True)
        self.menu_lateral.setVisible(True)

    def _iniciar_respaldo_automatico(self):
        if not self.usuario_actual or self.usuario_actual.get("rol") != "Administrador":
            return
        if self._trabajador_respaldo is not None and self._trabajador_respaldo.isRunning():
            return
        self._trabajador_respaldo = TrabajadorRespaldoAutomatico(self)
        self._trabajador_respaldo.terminado.connect(
            self._respaldo_automatico_terminado
        )
        self._trabajador_respaldo.start()

    def _respaldo_automatico_terminado(self, resultado, error):
        from Vistas.Notificaciones import Notificaciones
        if error:
            print(f"No se pudo crear el respaldo automático: {error}")
            Notificaciones.informacion(
                self,
                "No se completó el respaldo diario. Revisa la conexión y vuelve a iniciar sesión como Administrador.",
                "Respaldo pendiente",
            )
            return
        ruta, creado = resultado
        if creado:
            print(f"Respaldo automático creado: {ruta}")
            Notificaciones.informacion(
                self,
                f"Se guardó la copia diaria {ruta.name} en la carpeta local de respaldos.",
                "Respaldo automático listo",
            )
    def tiene_permiso(self, seccion, modificar=False):

        permisos = (
            self.secciones_editables
            if modificar
            else self.secciones_permitidas
        )
        return seccion in permisos

    # ======================================================
    # NAVEGACIÓN
    # ======================================================

    def cambiar_seccion(self, nombre):
        if not self.tiene_permiso(nombre):
            return
        try:
            if nombre == "Maestros":
                self.mostrar_maestros()
                return
            if nombre != "Inicio":
                self._asegurar_pagina(nombre)

            if nombre == "Inicio":
                self.actualizar_supervision()
            elif nombre not in self.indices:
                self.mostrar_pagina_provisional(nombre)
                return

            self.paginas.setCurrentIndex(self.indices[nombre])
            self.menu_lateral.setVisible(nombre != "Configuración")
            self.actualizar_boton_seleccionado(nombre)
            self._programar_carga_seccion(nombre)
        except Exception as error:
            print(f"ERROR AL ABRIR LA SECCIÓN {nombre}:", error)
            QMessageBox.critical(
                self, "Error de navegación",
                f"No fue posible abrir la sección:\n{nombre}\n\nDetalle: {error}"
            )

    def _programar_carga_seccion(self, nombre):
        """Consulta datos fuera del hilo visual y conserva cada vista en memoria."""
        if nombre not in {
            "Maestros", "Materias", "Horarios", "Asistencias",
            "Control diario", "Retardos", "Faltas",
        }:
            return
        if nombre in self._ultima_carga_seccion:
            return
        if nombre in self._secciones_en_carga:
            return

        parametros = {}
        if nombre in {"Asistencias", "Retardos", "Faltas"}:
            pagina = {
                "Asistencias": self.pagina_asistencias,
                "Retardos": self.pagina_retardos,
                "Faltas": self.pagina_faltas,
            }[nombre]
            parametros = {
                "inicio": pagina.fecha_inicio.date().toString("yyyy-MM-dd"),
                "fin": pagina.fecha_fin.date().toString("yyyy-MM-dd"),
            }
        elif nombre == "Control diario":
            pagina = self.pagina_control_diario
            parametros = {
                "fecha": datetime.strptime(
                    pagina.fecha.date().toString("yyyy-MM-dd"), "%Y-%m-%d"
                ).date()
            }

        self._secciones_en_carga.add(nombre)
        trabajador = TrabajadorCargaSeccion(nombre, parametros, self)
        self._trabajadores_carga[nombre] = trabajador
        trabajador.resultado_listo.connect(self._carga_seccion_terminada)
        trabajador.finished.connect(self._limpiar_trabajador_carga)
        trabajador.start()

    def _carga_seccion_terminada(self, nombre, resultado, error):
        self._secciones_en_carga.discard(nombre)
        if error:
            print(f"ERROR AL CARGAR LA SECCIÓN {nombre}:", error)
            QMessageBox.critical(
                self,
                "Error al cargar la sección",
                f"No fue posible actualizar {nombre}:\n\n{error}",
            )
            return
        try:
            if nombre == "Maestros":
                self.pagina_maestros.aplicar_maestros_cargados(*resultado)
            elif nombre == "Materias":
                self.pagina_materias.aplicar_materias_cargadas(resultado)
            elif nombre == "Horarios":
                self.pagina_horarios.aplicar_datos_iniciales(*resultado)
            elif nombre == "Asistencias":
                self.pagina_asistencias.aplicar_asistencias_cargadas(resultado)
            elif nombre == "Control diario":
                fecha, registros = resultado
                self.pagina_control_diario.aplicar_datos_cargados(fecha, registros)
            elif nombre == "Retardos":
                self.pagina_retardos.aplicar_retardos_cargados(resultado)
            elif nombre == "Faltas":
                self.pagina_faltas.aplicar_faltas_cargadas(resultado)
            self._ultima_carga_seccion[nombre] = True
        except Exception as error:
            print(f"ERROR AL ACTUALIZAR LA SECCIÓN {nombre}:", error)
            QMessageBox.critical(
                self,
                "Error al cargar la sección",
                f"No fue posible actualizar {nombre}:\n\n{error}",
            )

    def _limpiar_trabajador_carga(self):
        trabajador = self.sender()
        if trabajador is not None:
            nombre = trabajador.nombre
            if self._trabajadores_carga.get(nombre) is trabajador:
                self._trabajadores_carga.pop(nombre, None)
            trabajador.deleteLater()
    def volver_al_panel_principal(self):
        self.menu_lateral.setVisible(True)
        self.paginas.setCurrentIndex(self.indices["Inicio"])
        self.actualizar_boton_seleccionado("Inicio")

    # ======================================================
    # BOTÓN SELECCIONADO
    # ======================================================

    def actualizar_boton_seleccionado(self, nombre):

        for nombre_boton, boton in self.botones_menu.items():

            boton.setChecked(
                nombre_boton == nombre
            )

    # ======================================================
    # MAESTROS
    # ======================================================

    def mostrar_maestros(self):
        if not self.tiene_permiso("Maestros"):
            return
        self._asegurar_pagina("Maestros")
        self.paginas.setCurrentIndex(self.indices["Maestros"])
        self.menu_lateral.setVisible(True)
        self.actualizar_boton_seleccionado("Maestros")
        self._programar_carga_seccion("Maestros")
    # ======================================================
    # NUEVO MAESTRO
    # ======================================================

    def mostrar_nuevo_maestro(self):
        if not self.tiene_permiso("Maestros", modificar=True):
            return
        self._asegurar_pagina("Nuevo maestro")
        self.paginas.setCurrentIndex(self.indices["Nuevo maestro"])
        self.actualizar_boton_seleccionado("Maestros")
    def maestro_registrado(self, maestro):
        self._asegurar_pagina("Maestros")
        self._ultima_carga_seccion.pop("Maestros", None)
        self.actualizar_supervision()
        self.mostrar_maestros()
    # ======================================================
    # EDITAR MAESTRO
    # ======================================================

    def mostrar_editar_maestro(self, maestro):

        if not self.tiene_permiso("Maestros", modificar=True):
            return

        if self.pagina_editar_maestro is not None:

            self.paginas.removeWidget(
                self.pagina_editar_maestro
            )

            self.pagina_editar_maestro.deleteLater()

            self.pagina_editar_maestro = None

        from Vistas.VisEditarMaestro import VisEditarMaestro

        self.pagina_editar_maestro = VisEditarMaestro(
            maestro
        )

        self.pagina_editar_maestro.cancelar_solicitado.connect(
            self.mostrar_maestros
        )

        self.pagina_editar_maestro.maestro_actualizado.connect(
            self.maestro_actualizado
        )

        indice = self.paginas.addWidget(
            self.pagina_editar_maestro
        )

        self.paginas.setCurrentIndex(indice)

        self.actualizar_boton_seleccionado(
            "Maestros"
        )

    def maestro_actualizado(self, maestro):
        self._asegurar_pagina("Maestros")
        self.pagina_maestros.actualizar_lista()
        self.actualizar_supervision()
        self.paginas.setCurrentIndex(self.indices["Maestros"])
        self.actualizar_boton_seleccionado("Maestros")
    # ======================================================
    # REGISTRO FACIAL
    # ======================================================

    def mostrar_registro_rostro(self, maestro):

        if not self.tiene_permiso("Maestros", modificar=True):
            return

        try:

            from Vistas.VisRostros import VisRostros

        except ImportError as error:

            QMessageBox.information(
                self,
                "Módulo no disponible",
                "El módulo de registro facial no está disponible.\n\n"
                f"Detalle: {error}"
            )

            return

        if self.pagina_registro_rostro is not None:

            self.paginas.removeWidget(
                self.pagina_registro_rostro
            )

            self.pagina_registro_rostro.deleteLater()

            self.pagina_registro_rostro = None

        self.pagina_registro_rostro = VisRostros(
            maestro
        )

        self.pagina_registro_rostro.volver_solicitado.connect(
            self.mostrar_maestros
        )

        indice = self.paginas.addWidget(
            self.pagina_registro_rostro
        )

        self.paginas.setCurrentIndex(indice)

        self.actualizar_boton_seleccionado(
            "Maestros"
        )

    # ======================================================
    # PÁGINAS PROVISIONALES
    # ======================================================

    def mostrar_pagina_provisional(self, nombre):

        if nombre in self.paginas_provisionales:

            self.paginas.setCurrentIndex(
                self.indices[nombre]
            )

            self.actualizar_boton_seleccionado(
                nombre
            )

            return

        pagina = QWidget()

        pagina.setStyleSheet("""
            QWidget {
                background-color: #F1F5F9;
            }
        """)

        layout = QVBoxLayout(pagina)

        layout.setContentsMargins(
            30, 25, 30, 25
        )

        titulo = QLabel(nombre)

        titulo.setStyleSheet("""
            color: #001F3F;
            font-size: 27px;
            font-weight: bold;
            background: transparent;
        """)

        mensaje = QLabel(
            "Esta sección todavía está pendiente de desarrollo."
        )

        mensaje.setWordWrap(True)

        mensaje.setStyleSheet("""
            color: #475569;
            font-size: 14px;
            background: transparent;
        """)

        layout.addWidget(titulo)
        layout.addWidget(mensaje)
        layout.addStretch()

        indice = self.paginas.addWidget(pagina)

        self.indices[nombre] = indice

        self.paginas_provisionales[nombre] = pagina

        self.paginas.setCurrentIndex(indice)

        self.actualizar_boton_seleccionado(nombre)

    # ======================================================
    # CIERRE DE LA VISTA
    # ======================================================

    def closeEvent(self, event):

        if hasattr(self, "timer_reloj"):
            self.timer_reloj.stop()

        if hasattr(self, "timer_supervision"):
            self.timer_supervision.stop()

        if getattr(self, "pagina_checador", None) is not None:
            try:
                self.pagina_checador.detener_camara(esperar_trabajadores=True)
            except Exception:
                pass

        if self._trabajador_dashboard is not None and self._trabajador_dashboard.isRunning():
            self._trabajador_dashboard.wait()

        for trabajador in tuple(self._trabajadores_carga.values()):
            if trabajador.isRunning():
                trabajador.wait()

        super().closeEvent(event)
