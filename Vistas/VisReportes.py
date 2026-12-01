# ==========================================================
# ARKOS CHECADOR
# Archivo: Vistas/VisReportes.py
# Diseño visual de la sección de reportes
# ==========================================================

from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QScrollArea,
    QPushButton,
    QFileDialog,
    QMessageBox,
)
from PySide6.QtGui import QPalette
from PySide6.QtCore import Qt
from datetime import date

from Servicios.ServicioReportes import (
    cargar_datos_reporte,
    generar_pdf_reporte,
    obtener_periodo_reporte_quincenal,
)


class VisReportes(QWidget):

    def __init__(self):
        super().__init__()
        self.crear_estilos()
        self.crear_interfaz()

    def crear_estilos(self):
        self.setStyleSheet("""
            QWidget#paginaReportes {
                background: #FFFFFF;
                color: #1B2E43;
                font-family: "Segoe UI";
            }

            QScrollArea#scrollReportes {
                background: transparent;
                border: none;
            }

            QFrame#heroReportes {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #092746, stop:1 #14598C);
                border: none;
                border-radius: 18px;
            }

            QLabel#etiquetaHero {
                color: #F7B267;
                font-size: 9pt;
                font-weight: 800;
                letter-spacing: 1px;
            }

            QLabel#tituloHero {
                color: #FFFFFF;
                font-size: 23pt;
                font-weight: 800;
            }

            QLabel#textoHero {
                color: #C7D8E8;
                font-size: 10pt;
            }

            QLabel#insigniaHero {
                color: #EAF4FD;
                background: #214E73;
                border: 1px solid #3A6485;
                border-radius: 10px;
                padding: 9px 13px;
                font-size: 8pt;
                font-weight: 800;
            }

            QLabel#tituloSeccionReportes {
                color: #0B2D4B;
                font-size: 17pt;
                font-weight: 800;
            }

            QLabel#descripcionSeccion {
                color: #718096;
                font-size: 9pt;
            }

            QFrame#tarjetaReporte {
                background: #FFFFFF;
                border: 1px solid #E1E8F0;
                border-radius: 15px;
            }

            QLabel#iconoReporte {
                border-radius: 11px;
                font-size: 13pt;
                font-weight: 900;
            }

            QLabel#iconoReporte[tipo="AS"] {
                background: #E5F1FB;
                color: #17618F;
            }

            QLabel#iconoReporte[tipo="RE"] {
                background: #FFF1E2;
                color: #B96815;
            }

            QLabel#iconoReporte[tipo="FA"] {
                background: #FDEBEC;
                color: #B6424B;
            }

            QLabel#iconoReporte[tipo="DO"] {
                background: #E9F5EE;
                color: #28734C;
            }

            QLabel#tituloTarjetaReporte {
                color: #143858;
                font-size: 12pt;
                font-weight: 800;
            }

            QLabel#textoTarjetaReporte {
                color: #718096;
                font-size: 9pt;
            }

            QLabel#etiquetaEstadoReporte {
                color: #718096;
                background: #F1F5F9;
                border-radius: 8px;
                padding: 6px 9px;
                font-size: 8pt;
                font-weight: 700;
            }

            QFrame#panelResumen {
                background: #FFFFFF;
                border: 1px solid #E1E8F0;
                border-radius: 14px;
            }

            QLabel#tituloResumen {
                color: #143858;
                font-size: 10pt;
                font-weight: 800;
            }

            QLabel#textoResumen {
                color: #718096;
                font-size: 9pt;
            }

            QLabel#marcaResumen {
                background: #EAF1F7;
                color: #17466D;
                border-radius: 14px;
                font-weight: 800;
            }

            QFrame#panelGenerador {
                background: #FFFFFF;
                border: 1px solid #D8E3ED;
                border-radius: 14px;
            }

            QLabel#tituloGenerador {
                color: #143858;
                font-size: 12pt;
                font-weight: 800;
            }

            QLabel#ayudaGenerador {
                color: #718096;
                font-size: 9pt;
            }

            QLabel#fechaReporte {
                min-height: 36px;
                min-width: 130px;
                padding: 8px;
                color: #1B2E43;
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                qproperty-alignment: AlignCenter;
            }

            QPushButton#botonGenerarReporte {
                min-height: 40px;
                padding: 0 17px;
                color: #FFFFFF;
                background: #14598C;
                border: none;
                border-radius: 7px;
                font-weight: 800;
            }

            QPushButton#botonGenerarReporte:hover {
                background: #0B4776;
            }

            QLabel#estadoGenerador {
                color: #526B82;
                font-size: 9pt;
            }
        """)

    def crear_interfaz(self):
        self.setObjectName("paginaReportes")
        paleta_blanca = self.palette()
        paleta_blanca.setColor(QPalette.ColorRole.Window, Qt.GlobalColor.white)
        self.setPalette(paleta_blanca)
        self.setAutoFillBackground(True)

        principal = QVBoxLayout(self)
        principal.setContentsMargins(0, 0, 0, 0)
        principal.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("scrollReportes")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        paleta_scroll = scroll.viewport().palette()
        paleta_scroll.setColor(QPalette.ColorRole.Window, Qt.GlobalColor.white)
        scroll.viewport().setPalette(paleta_scroll)
        scroll.viewport().setAutoFillBackground(True)

        contenido = QWidget()
        paleta_contenido = contenido.palette()
        paleta_contenido.setColor(QPalette.ColorRole.Window, Qt.GlobalColor.white)
        contenido.setPalette(paleta_contenido)
        contenido.setAutoFillBackground(True)
        layout = QVBoxLayout(contenido)
        layout.setContentsMargins(28, 26, 28, 28)
        layout.setSpacing(22)

        layout.addWidget(self.crear_encabezado())
        layout.addWidget(self.crear_panel_generador())
        layout.addWidget(self.crear_seccion_reportes())
        layout.addWidget(self.crear_resumen())
        layout.addStretch(1)

        scroll.setWidget(contenido)
        principal.addWidget(scroll)

    def crear_panel_generador(self):
        panel = QFrame()
        panel.setObjectName("panelGenerador")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(19, 16, 19, 16)
        layout.setSpacing(11)

        titulo = QLabel("Generar reporte de incidencias")
        titulo.setObjectName("tituloGenerador")
        ayuda = QLabel(
            "La quincena se detecta automáticamente. El PDF reúne faltas y retardos, y después las clases cubiertas."
        )
        ayuda.setObjectName("ayudaGenerador")
        ayuda.setWordWrap(True)
        layout.addWidget(titulo)
        layout.addWidget(ayuda)

        filtros = QHBoxLayout()
        filtros.setSpacing(9)
        self.fecha_inicio_reporte = None
        self.fecha_fin_reporte = None
        self.lbl_fecha_inicio_reporte = QLabel()
        self.lbl_fecha_inicio_reporte.setObjectName("fechaReporte")
        self.lbl_fecha_fin_reporte = QLabel()
        self.lbl_fecha_fin_reporte.setObjectName("fechaReporte")

        filtros.addWidget(QLabel("Desde"))
        filtros.addWidget(self.lbl_fecha_inicio_reporte)
        filtros.addWidget(QLabel("Hasta"))
        filtros.addWidget(self.lbl_fecha_fin_reporte)
        filtros.addStretch(1)

        self.btn_generar_reporte = QPushButton("GENERAR REPORTE PDF")
        self.btn_generar_reporte.setObjectName("botonGenerarReporte")
        self.btn_generar_reporte.clicked.connect(self.generar_reporte)
        filtros.addWidget(self.btn_generar_reporte)
        layout.addLayout(filtros)

        self.lbl_estado_generador = QLabel(
            "Selecciona el periodo que quieres reportar."
        )
        self.lbl_estado_generador.setObjectName("estadoGenerador")
        layout.addWidget(self.lbl_estado_generador)
        self.lbl_periodo_quincenal = QLabel("")
        self.lbl_periodo_quincenal.setObjectName("ayudaGenerador")
        self.lbl_periodo_quincenal.setWordWrap(True)
        layout.addWidget(self.lbl_periodo_quincenal)
        self.actualizar_quincena_automatica()
        return panel

    def actualizar_quincena_automatica(self):
        periodo = obtener_periodo_reporte_quincenal(date.today())
        self.fecha_inicio_reporte = periodo["inicio"]
        self.fecha_fin_reporte = periodo["fin"]
        if hasattr(self, "lbl_fecha_inicio_reporte"):
            self.lbl_fecha_inicio_reporte.setText(
                self.fecha_inicio_reporte.strftime("%d/%m/%Y")
            )
            self.lbl_fecha_fin_reporte.setText(
                self.fecha_fin_reporte.strftime("%d/%m/%Y")
            )
        self.actualizar_mensaje_periodo()

    def actualizar_mensaje_periodo(self, *_):
        if not self.fecha_inicio_reporte or not self.fecha_fin_reporte:
            return
        inicio = self.fecha_inicio_reporte
        fin = self.fecha_fin_reporte
        periodo_pago = obtener_periodo_reporte_quincenal(fin)
        if periodo_pago["inicio"] == inicio and periodo_pago["fin"] == fin:
            texto_pago = (
                f"Pago programado: {periodo_pago['pago_programado'].strftime('%d/%m/%Y')}. "
            )
            if periodo_pago["pago_ajustado"] != periodo_pago["pago_programado"]:
                texto_pago += (
                    "Se adelanta al viernes "
                    f"{periodo_pago['pago_ajustado'].strftime('%d/%m/%Y')} por fin de semana. "
                )
            texto_pago += (
                "Envía el reporte el día anterior al pago ajustado."
            )
        else:
            texto_pago = "El reporte se envía un día antes del pago quincenal."
        self.lbl_periodo_quincenal.setText(
            f"Periodo del reporte: {inicio.strftime('%d/%m/%Y')} al "
            f"{fin.strftime('%d/%m/%Y')}. {texto_pago}"
        )

    def generar_reporte(self):
        self.actualizar_quincena_automatica()
        inicio_qdate = self.fecha_inicio_reporte
        fin_qdate = self.fecha_fin_reporte

        nombre_archivo = (
            "Reporte de faltas maestros del día "
            f"{inicio_qdate.strftime('%d-%m-%Y')} al día "
            f"{fin_qdate.strftime('%d-%m-%Y')}.pdf"
        )
        ruta, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar reporte PDF",
            nombre_archivo,
            "Documento PDF (*.pdf)",
        )
        if not ruta:
            return
        if not ruta.lower().endswith(".pdf"):
            ruta += ".pdf"

        self.btn_generar_reporte.setEnabled(False)
        self.lbl_estado_generador.setText("Consultando incidencias y preparando el PDF...")
        try:
            inicio = inicio_qdate.strftime("%Y-%m-%d")
            fin = fin_qdate.strftime("%Y-%m-%d")
            datos = cargar_datos_reporte(inicio, fin)
            total_incidencias, total_cubiertas = generar_pdf_reporte(
                ruta, datos, inicio_qdate, fin_qdate,
            )
            self.lbl_estado_generador.setText(
                f"Reporte guardado. {total_incidencias} faltas/retardos y "
                f"{total_cubiertas} clases cubiertas."
            )
            QMessageBox.information(
                self,
                "Reporte generado",
                f"El PDF se guardó correctamente en:\n{ruta}\n\n"
                f"Incidencias: {total_incidencias}\n"
                f"Clases cubiertas: {total_cubiertas}",
            )
        except Exception as error:
            self.lbl_estado_generador.setText("No se pudo generar el reporte.")
            QMessageBox.critical(
                self,
                "Error al generar el reporte",
                f"No se pudo consultar o generar el PDF.\n\n{error}",
            )
        finally:
            self.btn_generar_reporte.setEnabled(True)

    def crear_encabezado(self):
        hero = QFrame()
        hero.setObjectName("heroReportes")
        hero.setMinimumHeight(172)

        fila = QHBoxLayout(hero)
        fila.setContentsMargins(28, 23, 28, 23)
        fila.setSpacing(18)

        textos = QVBoxLayout()
        textos.setSpacing(7)

        etiqueta = QLabel("ARKOS  /  CENTRO DE INFORMES")
        etiqueta.setObjectName("etiquetaHero")

        titulo = QLabel("Reportes académicos")
        titulo.setObjectName("tituloHero")

        descripcion = QLabel(
            "Consulta visual de asistencia y actividad docente."
        )
        descripcion.setObjectName("textoHero")
        descripcion.setWordWrap(True)

        textos.addWidget(etiqueta)
        textos.addWidget(titulo)
        textos.addWidget(descripcion)

        insignia = QLabel("PANEL DE REPORTES")
        insignia.setObjectName("insigniaHero")
        insignia.setAlignment(Qt.AlignCenter)
        insignia.setFixedWidth(150)

        fila.addLayout(textos, 1)
        fila.addWidget(insignia, 0, Qt.AlignVCenter)
        return hero

    def crear_tarjeta_reporte(self, iniciales, titulo, descripcion):
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjetaReporte")
        tarjeta.setMinimumHeight(172)

        layout = QVBoxLayout(tarjeta)
        layout.setContentsMargins(19, 17, 19, 17)
        layout.setSpacing(10)

        fila = QHBoxLayout()
        icono = QLabel(iniciales)
        icono.setObjectName("iconoReporte")
        icono.setProperty("tipo", iniciales)
        icono.setAlignment(Qt.AlignCenter)
        icono.setFixedSize(42, 42)
        fila.addWidget(icono)
        fila.addStretch(1)

        estado = QLabel("INCLUIDO EN PDF")
        estado.setObjectName("etiquetaEstadoReporte")
        fila.addWidget(estado, 0, Qt.AlignVCenter)

        titulo_label = QLabel(titulo)
        titulo_label.setObjectName("tituloTarjetaReporte")

        descripcion_label = QLabel(descripcion)
        descripcion_label.setObjectName("textoTarjetaReporte")
        descripcion_label.setWordWrap(True)

        layout.addLayout(fila)
        layout.addWidget(titulo_label)
        layout.addWidget(descripcion_label)
        layout.addStretch(1)
        return tarjeta

    def crear_seccion_reportes(self):
        seccion = QWidget()
        layout = QVBoxLayout(seccion)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)

        titulo = QLabel("Categorías de reporte")
        titulo.setObjectName("tituloSeccionReportes")
        descripcion = QLabel(
            "Secciones que se preparan con el periodo seleccionado."
        )
        descripcion.setObjectName("descripcionSeccion")

        layout.addWidget(titulo)
        layout.addWidget(descripcion)

        tarjetas = QGridLayout()
        tarjetas.setContentsMargins(0, 3, 0, 0)
        tarjetas.setHorizontalSpacing(14)
        tarjetas.setVerticalSpacing(14)
        tarjetas.setColumnStretch(0, 1)
        tarjetas.setColumnStretch(1, 1)

        elementos = [
            ("FA", "Faltas", "Fecha, duración de clase, programa y motivo."),
            ("RE", "Retardos", "Minutos u horas de demora y observación."),
            ("DO", "Clases cubiertas", "Maestro ausente, duración y quién cubrió."),
        ]

        for indice, datos in enumerate(elementos):
            fila, columna = divmod(indice, 2)
            tarjetas.addWidget(
                self.crear_tarjeta_reporte(*datos), fila, columna
            )

        layout.addLayout(tarjetas)
        return seccion

    def crear_resumen(self):
        panel = QFrame()
        panel.setObjectName("panelResumen")

        layout = QHBoxLayout(panel)
        layout.setContentsMargins(19, 15, 19, 15)
        layout.setSpacing(12)

        marca = QLabel("i")
        marca.setObjectName("marcaResumen")
        marca.setAlignment(Qt.AlignCenter)
        marca.setFixedSize(28, 28)

        textos = QVBoxLayout()
        textos.setSpacing(3)
        titulo = QLabel("Vista de reportes")
        titulo.setObjectName("tituloResumen")
        descripcion = QLabel(
            "El PDF incluye faltas, retardos, duración de clase, programa académico, motivos y maestros suplentes."
        )
        descripcion.setObjectName("textoResumen")
        descripcion.setWordWrap(True)
        textos.addWidget(titulo)
        textos.addWidget(descripcion)

        layout.addWidget(marca, 0, Qt.AlignTop)
        layout.addLayout(textos, 1)
        return panel
