
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QSizePolicy
)

from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QPixmap
from Servicios.ServicioUsuarios import autenticar_usuario
from Configuracion.ConexionMySQL import registrar_error_conexion
from Servicios.ServicioRecursos import ruta_logo_arkos


class TrabajadorAutenticacion(QThread):
    resultado = Signal(object, object)

    def __init__(self, usuario, password, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.password = password

    def run(self):
        try:
            self.resultado.emit(
                autenticar_usuario(self.usuario, self.password), None
            )
        except Exception as error:
            self.resultado.emit(None, str(error))
        finally:
            self.password = ""


class VisLogin(QWidget):

    login_exitoso = Signal(object)

    def __init__(self):
        super().__init__()

        self.usuario_actual = None
        self.trabajador_login = None

        self.crear_interfaz()
        self.aplicar_estilos()
        self.ajustar_marca_responsiva()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.ajustar_marca_responsiva()

    def ajustar_marca_responsiva(self):
        if not hasattr(self, "icono_marca") or not hasattr(self, "nombre_marca"):
            return

        ancho = self.width()
        compacto = ancho < 950
        self.panel_izquierdo.setVisible(not compacto)
        self.tarjeta_login.setMinimumWidth(0 if compacto else 460)
        self.tarjeta_login.setMaximumWidth(540 if not compacto else 500)
        self.layout_derecho.setContentsMargins(
            18 if compacto else 35,
            18 if compacto else 30,
            18 if compacto else 35,
            18 if compacto else 25,
        )
        if ancho >= 1700:
            tamano, fuente, marca_fuente = 78, 43, 29
        elif ancho >= 1300:
            tamano, fuente, marca_fuente = 64, 35, 26
        else:
            tamano, fuente, marca_fuente = 48, 27, 23

        self.icono_marca.setFixedSize(tamano, tamano)
        self.icono_marca.setStyleSheet(f"""
            QLabel#iconoMarca {{
                background-color: #FF851B;
                color: #001F3F;
                border-radius: {max(9, tamano // 5)}px;
                font-size: {fuente}px;
                font-weight: 900;
            }}
        """)
        self.nombre_marca.setStyleSheet(f"""
            color: #FFFFFF;
            font-size: {marca_fuente}px;
            font-weight: 900;
            letter-spacing: 3px;
        """)

    def crear_interfaz(self):

        principal = QHBoxLayout(self)
        principal.setContentsMargins(0, 0, 0, 0)
        principal.setSpacing(0)

        # ==================================================
        # PANEL IZQUIERDO
        # ==================================================

        self.panel_izquierdo = QFrame()
        self.panel_izquierdo.setObjectName("panelIzquierdo")

        layout_izquierdo = QVBoxLayout(self.panel_izquierdo)
        layout_izquierdo.setContentsMargins(45, 45, 45, 35)
        layout_izquierdo.setSpacing(0)

        marca = QHBoxLayout()
        marca.setSpacing(10)

        self.icono_marca = QLabel("A")
        self.icono_marca.setObjectName("iconoMarca")
        self.icono_marca.setAlignment(Qt.AlignCenter)
        self.icono_marca.setFixedSize(48, 48)

        textos_marca = QVBoxLayout()
        textos_marca.setSpacing(1)

        self.nombre_marca = QLabel("ARKOS")
        self.nombre_marca.setObjectName("nombreMarca")

        subtitulo_marca = QLabel("CHECADOR DOCENTE")
        subtitulo_marca.setObjectName("subtituloMarca")

        textos_marca.addWidget(self.nombre_marca)
        textos_marca.addWidget(subtitulo_marca)

        marca.addWidget(self.icono_marca)
        marca.addLayout(textos_marca)
        marca.addStretch()

        layout_izquierdo.addLayout(marca)
        layout_izquierdo.addStretch(2)

        etiqueta_sistema = QLabel("SISTEMA INSTITUCIONAL")
        etiqueta_sistema.setObjectName("etiquetaSistema")

        titulo_izquierdo = QLabel(
            "Control docente\ninteligente."
        )
        titulo_izquierdo.setObjectName("tituloIzquierdo")
        titulo_izquierdo.setWordWrap(True)

        descripcion_izquierda = QLabel(
            "Una plataforma diseñada para gestionar la asistencia "
            "docente de manera ágil, segura y eficiente mediante "
            "tecnología de reconocimiento facial."
        )
        descripcion_izquierda.setObjectName("descripcionIzquierda")
        descripcion_izquierda.setWordWrap(True)

        layout_izquierdo.addWidget(etiqueta_sistema)
        layout_izquierdo.addSpacing(18)
        layout_izquierdo.addWidget(titulo_izquierdo)
        layout_izquierdo.addSpacing(18)
        layout_izquierdo.addWidget(descripcion_izquierda)
        layout_izquierdo.addSpacing(40)

        caracteristicas = [
            ("01", "Reconocimiento facial"),
            ("02", "Registro de asistencia"),
            ("03", "Administración académica")
        ]

        for numero, texto in caracteristicas:

            fila = QHBoxLayout()
            fila.setSpacing(13)

            lbl_numero = QLabel(numero)
            lbl_numero.setObjectName("numeroCaracteristica")
            lbl_numero.setFixedSize(32, 32)
            lbl_numero.setAlignment(Qt.AlignCenter)

            lbl_texto = QLabel(texto)
            lbl_texto.setObjectName("textoCaracteristica")

            fila.addWidget(lbl_numero)
            fila.addWidget(lbl_texto)
            fila.addStretch()

            layout_izquierdo.addLayout(fila)
            layout_izquierdo.addSpacing(12)

        layout_izquierdo.addStretch(2)

        pie_izquierdo = QLabel(
            "ARKOS CHECADOR  |  PLATAFORMA DE CONTROL"
        )
        pie_izquierdo.setObjectName("pieIzquierdo")

        layout_izquierdo.addWidget(pie_izquierdo)

        # ==================================================
        # PANEL DERECHO
        # ==================================================

        panel_derecho = QFrame()
        panel_derecho.setObjectName("panelDerecho")

        layout_derecho = QVBoxLayout(panel_derecho)
        layout_derecho.setContentsMargins(35, 30, 35, 25)
        layout_derecho.setAlignment(Qt.AlignCenter)

        # TARJETA DE ACCESO
        tarjeta_login = QFrame()
        tarjeta_login.setObjectName("tarjetaLogin")

        self.tarjeta_login = tarjeta_login
        self.layout_derecho = layout_derecho
        tarjeta_login.setMinimumWidth(460)
        tarjeta_login.setMaximumWidth(540)

        tarjeta_login.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Preferred
        )

        formulario = QVBoxLayout(tarjeta_login)
        formulario.setContentsMargins(42, 42, 42, 38)
        formulario.setSpacing(0)

        # ENCABEZADO
        etiqueta_acceso = QLabel("ACCESO AL SISTEMA")
        etiqueta_acceso.setObjectName("etiquetaAcceso")

        titulo_login = QLabel("Bienvenido")
        titulo_login.setObjectName("tituloLogin")

        logo_login = QLabel()
        logo_login.setObjectName("logoEscuelaLogin")
        logo_login.setAlignment(Qt.AlignCenter)
        logo_login.setFixedSize(88, 62)
        pixmap_login = QPixmap(str(ruta_logo_arkos()))
        if not pixmap_login.isNull():
            logo_login.setPixmap(pixmap_login.scaled(
                84, 58, Qt.KeepAspectRatio, Qt.SmoothTransformation
            ))

        textos_encabezado = QVBoxLayout()
        textos_encabezado.setSpacing(5)
        textos_encabezado.addWidget(etiqueta_acceso)
        textos_encabezado.addWidget(titulo_login)

        encabezado_login = QHBoxLayout()
        encabezado_login.setSpacing(14)
        encabezado_login.addWidget(logo_login, 0, Qt.AlignVCenter)
        encabezado_login.addLayout(textos_encabezado, 1)

        descripcion_login = QLabel(
            "Ingresa tus credenciales para continuar."
        )
        descripcion_login.setObjectName("descripcionLogin")
        descripcion_login.setWordWrap(True)

        formulario.addLayout(encabezado_login)
        formulario.addSpacing(12)
        formulario.addWidget(descripcion_login)
        formulario.addSpacing(28)

        # USUARIO
        etiqueta_usuario = QLabel("USUARIO")
        etiqueta_usuario.setObjectName("etiquetaCampo")

        self.txt_usuario = QLineEdit()
        self.txt_usuario.setObjectName("campoLogin")
        self.txt_usuario.setPlaceholderText("Ingresa tu usuario")
        self.txt_usuario.setMinimumHeight(56)
        self.txt_usuario.setClearButtonEnabled(True)

        formulario.addWidget(etiqueta_usuario)
        formulario.addSpacing(10)
        formulario.addWidget(self.txt_usuario)
        formulario.addSpacing(25)

        # CONTRASEÑA
        etiqueta_password = QLabel("CONTRASEÑA")
        etiqueta_password.setObjectName("etiquetaCampo")

        contenedor_password = QFrame()
        contenedor_password.setObjectName("contenedorPassword")
        contenedor_password.setMinimumHeight(56)

        layout_password = QHBoxLayout(contenedor_password)
        layout_password.setContentsMargins(0, 0, 10, 0)
        layout_password.setSpacing(0)

        self.txt_password = QLineEdit()
        self.txt_password.setObjectName("campoPassword")
        self.txt_password.setPlaceholderText("Ingresa tu contraseña")
        self.txt_password.setEchoMode(QLineEdit.Password)
        self.txt_password.setMinimumHeight(54)

        self.btn_ver_password = QPushButton("VER")
        self.btn_ver_password.setObjectName("btnVerPassword")
        self.btn_ver_password.setCursor(Qt.PointingHandCursor)
        self.btn_ver_password.setFixedWidth(75)
        self.btn_ver_password.setCheckable(True)

        self.btn_ver_password.toggled.connect(
            self.cambiar_visibilidad_password
        )

        layout_password.addWidget(self.txt_password, 1)
        layout_password.addWidget(self.btn_ver_password)

        formulario.addWidget(etiqueta_password)
        formulario.addSpacing(10)
        formulario.addWidget(contenedor_password)
        formulario.addSpacing(12)

        # MENSAJE DE ERROR
        self.lbl_error = QLabel("")
        self.lbl_error.setObjectName("lblError")
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setMinimumHeight(25)

        formulario.addWidget(self.lbl_error)
        formulario.addSpacing(15)

        # BOTÓN DE INGRESO
        self.btn_ingresar = QPushButton("INICIAR SESIÓN")
        self.btn_ingresar.setObjectName("btnIngresar")
        self.btn_ingresar.setMinimumHeight(56)
        self.btn_ingresar.setCursor(Qt.PointingHandCursor)

        formulario.addWidget(self.btn_ingresar)
        formulario.addSpacing(28)

        # PIE DE TARJETA
        separador = QFrame()
        separador.setObjectName("separador")
        separador.setFixedHeight(1)

        formulario.addWidget(separador)
        formulario.addSpacing(20)

        pie_tarjeta = QLabel(
            "Acceso exclusivo para personal autorizado."
        )
        pie_tarjeta.setObjectName("pieTarjeta")
        pie_tarjeta.setAlignment(Qt.AlignCenter)
        pie_tarjeta.setWordWrap(True)

        formulario.addWidget(pie_tarjeta)

        layout_derecho.addWidget(
            tarjeta_login,
            alignment=Qt.AlignCenter
        )

        layout_derecho.addStretch()

        pie_derecho = QLabel(
            "ARKOS CHECADOR  •  SISTEMA INTERNO"
        )
        pie_derecho.setObjectName("pieDerecho")
        pie_derecho.setAlignment(Qt.AlignCenter)

        layout_derecho.addWidget(pie_derecho)

        # AGREGAR PANELES
        principal.addWidget(self.panel_izquierdo, 5)
        principal.addWidget(panel_derecho, 6)

        # ==================================================
        # CONEXIONES
        # ==================================================

        self.btn_ingresar.clicked.connect(self.validar_login)

        self.txt_password.returnPressed.connect(
            self.validar_login
        )

        self.txt_usuario.returnPressed.connect(
            self.txt_password.setFocus
        )

    # ======================================================
    # ESTILOS
    # ======================================================

    def aplicar_estilos(self):

        self.setStyleSheet("""
            QWidget {
                font-family: "Segoe UI";
            }

            QFrame#panelIzquierdo {
                background-color: #001F3F;
                border: none;
            }

            QLabel#iconoMarca {
                background-color: #FF851B;
                color: #001F3F;
                border-radius: 9px;
                font-size: 27px;
                font-weight: 900;
            }

            QLabel#logoEscuelaLogin {
                background: transparent;
                border: none;
            }

            QLabel#nombreMarca {
                color: #FFFFFF;
                font-size: 23px;
                font-weight: 900;
                letter-spacing: 3px;
            }

            QLabel#subtituloMarca {
                color: #FF851B;
                font-size: 10px;
                font-weight: 800;
                letter-spacing: 2px;
            }

            QLabel#etiquetaSistema {
                color: #FF9B43;
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 2px;
            }

            QLabel#tituloIzquierdo {
                color: #FFFFFF;
                font-size: 42px;
                font-weight: 800;
            }

            QLabel#descripcionIzquierda {
                color: #C5D3E2;
                font-size: 14px;
            }

            QLabel#numeroCaracteristica {
                background-color: #173B5C;
                color: #FF9B43;
                border: 1px solid #315573;
                border-radius: 8px;
                font-size: 11px;
                font-weight: 800;
            }

            QLabel#textoCaracteristica {
                color: #E2EAF2;
                font-size: 13px;
                font-weight: 600;
            }

            QLabel#pieIzquierdo {
                color: #91A8BE;
                font-size: 10px;
                font-weight: 600;
                letter-spacing: 1px;
            }

            QFrame#panelDerecho {
                background-color: #F2F5F9;
                border: none;
            }

            QFrame#tarjetaLogin {
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 18px;
            }

            QLabel#etiquetaAcceso {
                color: #D66A0A;
                font-size: 11px;
                font-weight: 900;
                letter-spacing: 2px;
            }

            QLabel#tituloLogin {
                color: #001F3F;
                font-size: 36px;
                font-weight: 800;
            }

            QLabel#descripcionLogin {
                color: #64748B;
                font-size: 14px;
            }

            QLabel#etiquetaCampo {
                color: #334155;
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 1px;
            }

            QLineEdit#campoLogin {
                background-color: #F8FAFC;
                border: 1px solid #D8E0E9;
                border-radius: 9px;
                padding: 0 16px;
                color: #1E293B;
                font-size: 15px;
                selection-background-color: #1677C8;
            }

            QLineEdit#campoLogin:hover {
                border: 1px solid #A8BBD0;
                background-color: #FFFFFF;
            }

            QLineEdit#campoLogin:focus {
                border: 2px solid #1677C8;
                background-color: #FFFFFF;
            }

            QFrame#contenedorPassword {
                background-color: #F8FAFC;
                border: 1px solid #D8E0E9;
                border-radius: 9px;
            }

            QFrame#contenedorPassword:focus-within {
                border: 2px solid #1677C8;
                background-color: #FFFFFF;
            }

            QLineEdit#campoPassword {
                background-color: transparent;
                border: none;
                padding: 0 16px;
                color: #1E293B;
                font-size: 15px;
            }

            QPushButton#btnVerPassword {
                background-color: transparent;
                color: #64748B;
                border: none;
                font-size: 11px;
                font-weight: 800;
            }

            QPushButton#btnVerPassword:hover {
                color: #1677C8;
            }

            QLabel#lblError {
                color: #DC2626;
                font-size: 12px;
                font-weight: 600;
            }

            QPushButton#btnIngresar {
                background-color: #003B73;
                color: #FFFFFF;
                border: none;
                border-radius: 9px;
                font-size: 14px;
                font-weight: 800;
                letter-spacing: 1px;
            }

            QPushButton#btnIngresar:hover {
                background-color: #07569B;
            }

            QPushButton#btnIngresar:pressed {
                background-color: #001F3F;
            }

            QPushButton#btnIngresar:disabled {
                background-color: #94A3B8;
                color: #E2E8F0;
            }

            QFrame#separador {
                background-color: #E8EDF3;
                border: none;
            }

            QLabel#pieTarjeta {
                color: #94A3B8;
                font-size: 12px;
            }

            QLabel#pieDerecho {
                color: #94A3B8;
                font-size: 10px;
                font-weight: 600;
                letter-spacing: 1px;
            }
        """)

    # ======================================================
    # MOSTRAR / OCULTAR CONTRASEÑA
    # ======================================================

    def cambiar_visibilidad_password(self, visible):

        if visible:
            self.txt_password.setEchoMode(QLineEdit.Normal)
            self.btn_ver_password.setText("OCULTAR")
        else:
            self.txt_password.setEchoMode(QLineEdit.Password)
            self.btn_ver_password.setText("VER")

    # ======================================================
    # VALIDAR LOGIN
    # ======================================================

    def validar_login(self):

        usuario = self.txt_usuario.text().strip()
        password = self.txt_password.text()

        self.lbl_error.setText("")

        if not usuario or not password:

            self.lbl_error.setText(
                "Ingresa tu usuario y contraseña para continuar."
            )

            if not usuario:
                self.txt_usuario.setFocus()
            else:
                self.txt_password.setFocus()

            return

        self.btn_ingresar.setEnabled(False)
        self.btn_ingresar.setText("VALIDANDO...")
        self.txt_usuario.setEnabled(False)
        self.txt_password.setEnabled(False)
        trabajador = TrabajadorAutenticacion(usuario, password, self)
        self.trabajador_login = trabajador
        trabajador.resultado.connect(self._recibir_resultado_login)
        trabajador.finished.connect(self._limpiar_trabajador_login)
        trabajador.finished.connect(trabajador.deleteLater)
        trabajador.start()

    def _recibir_resultado_login(self, cuenta, error):
        self.btn_ingresar.setEnabled(True)
        self.btn_ingresar.setText("INICIAR SESIÓN")
        self.txt_usuario.setEnabled(True)
        self.txt_password.setEnabled(True)
        if error:
            registrar_error_conexion(RuntimeError(error))
            detalle = error.replace("\n", " ").strip()
            self.lbl_error.setText(f"Error de conexión: {detalle[:140]}")
            self.lbl_error.setToolTip(detalle)
            return
        if cuenta:
            self.usuario_actual = cuenta
            self.login_exitoso.emit(cuenta)
        else:
            self.lbl_error.setText(
                "Usuario o contraseña incorrectos."
            )

            self.txt_password.clear()
            self.txt_password.setFocus()

    def _limpiar_trabajador_login(self):
        if self.sender() is self.trabajador_login:
            self.trabajador_login = None
