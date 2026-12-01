
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QStackedWidget,
)

from Vistas.VisLogin import VisLogin
from Vistas.VisInicio import VisInicio
from Configuracion.EstilosDialogos import (
    ESTILO_DIALOGOS,
    TraductorBotonesMensaje,
)
from Configuracion.Rutas import ruta_recurso


class ArkosChecador(QMainWindow):

    def __init__(self, icono=None):
        super().__init__()

        # =====================================
        # CONFIGURACIÓN DE LA VENTANA
        # =====================================

        self.setWindowTitle("ARKOS CHECADOR")
        if icono is not None:
            self.setWindowIcon(icono)
        pantalla = QApplication.primaryScreen()
        area = pantalla.availableGeometry() if pantalla else None
        ancho_disponible = area.width() if area else 1250
        alto_disponible = area.height() if area else 780
        self.setMinimumSize(min(830, ancho_disponible), min(420, alto_disponible))
        self.resize(min(1250, ancho_disponible), min(780, alto_disponible))

        # =====================================
        # CONTENEDOR PRINCIPAL
        # =====================================

        self.contenedor = QStackedWidget()
        self.setCentralWidget(self.contenedor)

        # =====================================
        # CREAR PANTALLAS
        # =====================================

        self.login = VisLogin()
        self.inicio = VisInicio()

        self.contenedor.addWidget(self.login)
        self.contenedor.addWidget(self.inicio)

        # =====================================
        # CONEXIONES
        # =====================================

        self.login.login_exitoso.connect(self.mostrar_inicio)

        self.inicio.cerrar_sesion_solicitado.connect(
            self.mostrar_login
        )

        # Mostrar login al iniciar
        self.mostrar_login()


    # =====================================
    # MOSTRAR LOGIN
    # =====================================

    def mostrar_login(self):

        self.inicio.preparar_cierre_sesion()

        # Regresar a Inicio dentro del menú
        self.inicio.paginas.setCurrentIndex(0)

        self.contenedor.setCurrentWidget(
            self.login
        )

        self.login.txt_password.clear()
        self.login.txt_usuario.setFocus()

    # =====================================
    # MOSTRAR PANEL PRINCIPAL
    # =====================================

    def mostrar_inicio(self, cuenta):

        if not self.inicio.iniciar_sesion(cuenta):
            self.login.lbl_error.setText(
                "La cuenta tiene un rol sin permisos configurados. "
                "Contacta al administrador."
            )
            return

        self.contenedor.setCurrentWidget(
            self.inicio
        )


# =========================================
# EJECUTAR APLICACIÓN
# =========================================

if __name__ == "__main__":

    QApplication.setAttribute(Qt.AA_DontUseNativeDialogs, True)
    app = QApplication(sys.argv)
    icono_arkos = QIcon(
        str(ruta_recurso("Recursos", "ArkosChecadorIcono.png"))
    )
    app.setWindowIcon(icono_arkos)
    app.setStyleSheet(ESTILO_DIALOGOS)
    traductor_botones = TraductorBotonesMensaje(app)
    app.installEventFilter(traductor_botones)

    ventana = ArkosChecador(icono_arkos)
    ventana.showMaximized()

    sys.exit(app.exec())
