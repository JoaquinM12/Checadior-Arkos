import os
import cv2

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout,
    QCheckBox, QMessageBox
)

from PySide6.QtCore import Qt, QTimer, Signal, QThread
from PySide6.QtGui import QImage, QPixmap

from Servicios.ServicioRostros import (
    guardar_fotografia_rostro,
    contar_fotografias
)

from Servicios.ServicioReconocimiento import (
    generar_embeddings_maestro
)
from Controladores.ControlReconocimiento import invalidar_cache_reconocimiento

from Servicios.ServicioDropbox import (
    respaldar_fotografias_maestro
)
from Servicios.ServicioAuditoria import registrar_cambio


_TRABAJADORES_DROPBOX = set()


class TrabajadorRespaldoDropbox(QThread):

    terminado = Signal(bool, str)

    def __init__(self, maestro_id):
        super().__init__()
        self.maestro_id = maestro_id

    def run(self):
        try:
            cantidad = respaldar_fotografias_maestro(self.maestro_id)
            self.terminado.emit(
                True,
                f"Se respaldaron {cantidad} fotografías en Dropbox."
            )
        except Exception as error:
            self.terminado.emit(False, str(error))


class VisRostros(QWidget):

    volver_solicitado = Signal()

    MAX_FOTOGRAFIAS = 10

    def __init__(self, maestro):
        super().__init__()

        self.maestro = maestro
        self.maestro_ya_registrado = bool(maestro.get("rostro_registrado", False))

        self.camara = None
        self.frame_actual = None
        self.rostros_actuales = []

        self.procesando = False
        self.registro_completado = False
        self.cantidad_fotografias = 0
        self.trabajador_dropbox = None
        self.respaldo_en_curso = False

        self.detector_rostros = None

        self.crear_detector()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.actualizar_frame)

        self.crear_interfaz()
        self.actualizar_contador()

    # =====================================
    # DETECTOR FACIAL YUNET
    # =====================================

    def crear_detector(self):

        ruta_base = os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))
        )

        self.ruta_modelo_yunet = os.path.join(
            ruta_base,
            "Recursos",
            "ModelosIA",
            "yunet.onnx"
        )

        if not os.path.isfile(self.ruta_modelo_yunet):
            raise FileNotFoundError(
                f"No se encontró YuNet: {self.ruta_modelo_yunet}"
            )

        self.detector_rostros = cv2.FaceDetectorYN.create(
            self.ruta_modelo_yunet,
            "",
            (320, 320),
            0.7,
            0.3,
            5000
        )

        print("DETECTOR YUNET CARGADO")
        print(self.ruta_modelo_yunet)

    # =====================================
    # INTERFAZ
    # =====================================

    def crear_interfaz(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 25, 35, 25)
        layout.setSpacing(15)

        titulo = QLabel(
            "ROSTRO REGISTRADO" if self.maestro_ya_registrado
            else "REGISTRO FACIAL DE MAESTROS"
        )
        titulo.setAlignment(Qt.AlignCenter)

        titulo.setStyleSheet("""
            font-size: 25px;
            font-weight: bold;
            color: #001F3F;
        """)

        nombre_completo = (
            f"{self.maestro.get('nombre', '')} "
            f"{self.maestro.get('apellidos', '')}"
        )

        self.lbl_maestro = QLabel(
            f"Maestro: {nombre_completo}\n"
            f"ID: {self.maestro.get('id', '')}"
        )

        self.lbl_maestro.setStyleSheet("""
            background-color: white;
            color: #003B73;
            font-size: 15px;
            font-weight: bold;
            padding: 12px;
            border-radius: 8px;
        """)

        self.chk_autorizacion = QCheckBox(
            "Confirmo que el docente fue informado y autorizó "
            "el registro y respaldo de sus fotografías faciales en Dropbox."
        )

        self.chk_autorizacion.stateChanged.connect(
            self.actualizar_estado_botones
        )

        self.lbl_camara = QLabel("La cámara está detenida")
        self.lbl_camara.setAlignment(Qt.AlignCenter)
        self.lbl_camara.setMinimumSize(320, 240)

        self.lbl_camara.setStyleSheet("""
            background-color: #1C1C1C;
            color: white;
            font-size: 20px;
            border-radius: 10px;
        """)

        self.lbl_estado = QLabel(
            "Este maestro ya tiene su rostro registrado. Puedes respaldar sus fotografías."
            if self.maestro_ya_registrado
            else "Marca la autorización para comenzar."
        )

        self.lbl_estado.setAlignment(Qt.AlignCenter)

        self.lbl_estado.setStyleSheet("""
            color: #003B73;
            font-size: 15px;
            font-weight: bold;
            padding: 5px;
        """)

        self.lbl_contador = QLabel("Fotografías: 0 / 10")
        self.lbl_contador.setAlignment(Qt.AlignCenter)

        self.lbl_contador.setStyleSheet("""
            color: #001F3F;
            font-size: 17px;
            font-weight: bold;
        """)

        botones = QHBoxLayout()
        botones.setSpacing(10)

        self.btn_iniciar = QPushButton("INICIAR CÁMARA")
        self.btn_capturar = QPushButton("CAPTURAR ROSTRO")
        self.btn_detener = QPushButton("DETENER CÁMARA")
        self.btn_procesar = QPushButton("PROCESAR REGISTRO FACIAL")
        self.btn_respaldar = QPushButton("RESPALDAR EN DROPBOX")
        self.btn_volver = QPushButton("VOLVER")

        lista_botones = [
            self.btn_iniciar,
            self.btn_capturar,
            self.btn_detener,
            self.btn_procesar,
            self.btn_volver
        ]

        for boton in lista_botones:
            boton.setMinimumHeight(43)
            boton.setCursor(Qt.PointingHandCursor)

        self.btn_iniciar.setStyleSheet("""
            QPushButton {
                background-color: #003B73;
                color: white;
                border: none;
                border-radius: 7px;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton:hover {
                background-color: #1677C8;
            }
            QPushButton:disabled {
                background-color: #CBD5E1;
                color: #64748B;
            }
        """)

        self.btn_capturar.setStyleSheet("""
            QPushButton {
                background-color: #16803C;
                color: white;
                border: none;
                border-radius: 7px;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton:hover {
                background-color: #22A052;
            }
            QPushButton:disabled {
                background-color: #CBD5E1;
                color: #64748B;
            }
        """)

        self.btn_detener.setStyleSheet("""
            QPushButton {
                background-color: #C0392B;
                color: white;
                border: none;
                border-radius: 7px;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton:hover {
                background-color: #E74C3C;
            }
        """)

        self.btn_procesar.setStyleSheet("""
            QPushButton {
                background-color: #FF851B;
                color: white;
                border: none;
                border-radius: 7px;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton:hover {
                background-color: #E66F00;
            }
            QPushButton:disabled {
                background-color: #CBD5E1;
                color: #64748B;
            }
        """)

        self.btn_volver.setStyleSheet("""
            QPushButton {
                background-color: #E2E8F0;
                color: #001F3F;
                border: none;
                border-radius: 7px;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton:hover {
                background-color: #CBD5E1;
            }
        """)

        self.btn_respaldar.setStyleSheet("""
            QPushButton {
                background-color: #0061A8;
                color: white;
                border: none;
                border-radius: 7px;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton:hover {
                background-color: #0077CC;
            }
            QPushButton:disabled {
                background-color: #CBD5E1;
                color: #64748B;
            }
        """)

        self.btn_iniciar.clicked.connect(self.iniciar_camara)
        self.btn_capturar.clicked.connect(self.capturar_rostro)
        self.btn_detener.clicked.connect(self.detener_camara)
        self.btn_procesar.clicked.connect(self.procesar_registro_facial)
        self.btn_respaldar.clicked.connect(self.iniciar_respaldo_dropbox)
        self.btn_volver.clicked.connect(self.volver)

        for boton in lista_botones:
            botones.addWidget(boton)

        acciones_respaldo = QHBoxLayout()
        acciones_respaldo.addStretch()
        self.btn_respaldar.setMinimumHeight(38)
        self.btn_respaldar.setMinimumWidth(210)
        acciones_respaldo.addWidget(self.btn_respaldar)
        acciones_respaldo.addStretch()

        layout.addWidget(titulo)
        layout.addWidget(self.lbl_maestro)
        layout.addWidget(self.chk_autorizacion)
        layout.addWidget(self.lbl_camara, 1)
        layout.addWidget(self.lbl_estado)
        layout.addWidget(self.lbl_contador)
        layout.addLayout(botones)
        layout.addLayout(acciones_respaldo)

        self.actualizar_estado_botones()

        
    # =====================================
    # CONTADOR
    # =====================================

    def actualizar_contador(self):

        self.cantidad_fotografias = contar_fotografias(
            self.maestro["id"]
        )

        self.lbl_contador.setText(
            f"Fotografías: {self.cantidad_fotografias} / "
            f"{self.MAX_FOTOGRAFIAS}"
        )

        self.actualizar_estado_botones()

    # =====================================
    # ESTADO DE BOTONES
    # =====================================

    def actualizar_estado_botones(self):

        autorizado = self.chk_autorizacion.isChecked()
        puede_registrar = not self.maestro_ya_registrado

        cantidad = self.cantidad_fotografias

        self.btn_iniciar.setEnabled(
            puede_registrar
            and autorizado
            and self.camara is None
            and cantidad < self.MAX_FOTOGRAFIAS
            and not self.procesando
            and not self.registro_completado
        )

        self.btn_capturar.setEnabled(
            puede_registrar
            and autorizado
            and self.camara is not None
            and len(self.rostros_actuales) == 1
            and cantidad < self.MAX_FOTOGRAFIAS
            and not self.procesando
        )

        self.btn_detener.setEnabled(
            self.camara is not None
        )

        self.btn_procesar.setEnabled(
            puede_registrar
            and autorizado
            and cantidad == self.MAX_FOTOGRAFIAS
            and self.camara is None
            and not self.procesando
            and not self.registro_completado
        )

        self.btn_respaldar.setEnabled(
            autorizado
            and cantidad > 0
            and not self.procesando
            and not self.respaldo_en_curso
        )

    # =====================================
    # INICIAR CÁMARA
    # =====================================

    def iniciar_camara(self):

        if self.maestro_ya_registrado:
            QMessageBox.information(
                self,
                "Rostro ya registrado",
                "Este maestro ya tiene su rostro registrado. No es necesario volver a capturarlo."
            )
            return

        if not self.chk_autorizacion.isChecked():
            QMessageBox.warning(
                self,
                "Autorización necesaria",
                "El docente debe autorizar el registro."
            )
            return

        if self.camara is not None:
            return

        self.camara = cv2.VideoCapture(0, cv2.CAP_DSHOW)

        if not self.camara.isOpened():
            self.camara.release()
            self.camara = cv2.VideoCapture(0)

        if not self.camara.isOpened():

            self.camara.release()
            self.camara = None

            QMessageBox.critical(
                self,
                "Error",
                "No se pudo acceder a la cámara."
            )

            self.actualizar_estado_botones()
            return

        self.camara.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        self.lbl_estado.setText(
            "Cámara iniciada. Buscando rostro..."
        )

        self.timer.start(30)

        self.actualizar_estado_botones()

    # =====================================
    # ACTUALIZAR FRAME CON YUNET
    # =====================================

    def actualizar_frame(self):

        if self.camara is None:
            return

        correcto, frame = self.camara.read()

        if not correcto or frame is None:
            return

        frame = cv2.flip(frame, 1)

        alto, ancho = frame.shape[:2]

        try:

            self.detector_rostros.setInputSize(
                (ancho, alto)
            )

            _, detecciones = self.detector_rostros.detect(frame)

        except cv2.error as error:

            self.lbl_estado.setText(
                f"Error YuNet: {error}"
            )
            return

        rostros = []

        if detecciones is not None:

            for deteccion in detecciones:

                x, y, w, h = deteccion[:4]

                rostros.append((
                    max(0, int(x)),
                    max(0, int(y)),
                    int(w),
                    int(h)
                ))

        self.frame_actual = frame.copy()
        self.rostros_actuales = rostros

        for x, y, w, h in rostros:

            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                3
            )

            cv2.putText(
                frame,
                "ROSTRO DETECTADO",
                (x, max(y - 10, 25)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

        if len(rostros) == 0:
            self.lbl_estado.setText("No se detectaron rostros.")

        elif len(rostros) == 1:
            self.lbl_estado.setText(
                "Rostro detectado. Puedes capturar."
            )

        else:
            self.lbl_estado.setText(
                "Debe aparecer una sola persona."
            )

        self.actualizar_estado_botones()

        frame_rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        alto, ancho, canales = frame_rgb.shape

        imagen = QImage(
            frame_rgb.data,
            ancho,
            alto,
            canales * ancho,
            QImage.Format_RGB888
        ).copy()

        pixmap = QPixmap.fromImage(imagen)

        self.lbl_camara.setPixmap(
            pixmap.scaled(
                self.lbl_camara.size(),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
        )

    # =====================================
    # CAPTURAR ROSTRO
    # =====================================

    def capturar_rostro(self):

        if self.maestro_ya_registrado:
            QMessageBox.information(
                self,
                "Rostro ya registrado",
                "No se pueden agregar nuevas fotografías a un registro facial existente."
            )
            return

        if not self.chk_autorizacion.isChecked():
            return

        if self.frame_actual is None:
            return

        if len(self.rostros_actuales) != 1:

            QMessageBox.warning(
                self,
                "Rostro no válido",
                "Debe aparecer exactamente un rostro."
            )
            return

        cantidad = contar_fotografias(
            self.maestro["id"]
        )
        self.cantidad_fotografias = cantidad

        if cantidad >= self.MAX_FOTOGRAFIAS:
            self.detener_camara()
            return

        x, y, ancho, alto = self.rostros_actuales[0]

        margen_x = int(ancho * 0.20)
        margen_y = int(alto * 0.20)

        inicio_x = max(0, x - margen_x)
        inicio_y = max(0, y - margen_y)

        fin_x = min(
            self.frame_actual.shape[1],
            x + ancho + margen_x
        )

        fin_y = min(
            self.frame_actual.shape[0],
            y + alto + margen_y
        )

        rostro = self.frame_actual[
            inicio_y:fin_y,
            inicio_x:fin_x
        ]

        if rostro.size == 0:
            return

        try:

            ruta = guardar_fotografia_rostro(
                self.maestro["id"],
                rostro
            )

            print("Fotografía guardada:", ruta)

            self.actualizar_contador()

            self.lbl_estado.setText(
                "Fotografía guardada correctamente."
            )

            if self.cantidad_fotografias >= self.MAX_FOTOGRAFIAS:

                self.detener_camara()

                QMessageBox.information(
                    self,
                    "Fotografías completadas",
                    "Se registraron las 10 fotografías."
                )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Error al guardar",
                str(error)
            )

    # =====================================
    # PROCESAR REGISTRO FACIAL
    # =====================================

    def procesar_registro_facial(self):

        if self.maestro_ya_registrado:
            QMessageBox.information(
                self,
                "Rostro ya registrado",
                "Este maestro ya tiene vectores faciales guardados. No se procesará de nuevo."
            )
            return

        if not self.chk_autorizacion.isChecked():
            return

        if self.camara is not None:
            self.detener_camara()

        cantidad = contar_fotografias(
            self.maestro["id"]
        )
        self.cantidad_fotografias = cantidad

        if cantidad != self.MAX_FOTOGRAFIAS:

            QMessageBox.warning(
                self,
                "Fotografías incompletas",
                f"Se necesitan 10 fotografías. Actualmente: {cantidad}"
            )
            return

        respuesta = QMessageBox.question(
            self,
            "Procesar registro facial",
            "Se procesarán las fotografías con AuraFace.\n¿Continuar?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if respuesta != QMessageBox.Yes:
            return

        self.procesando = True
        self.actualizar_estado_botones()

        self.lbl_estado.setText(
            "Procesando registro facial..."
        )

        respaldo_automatico = False

        try:

            resultado = generar_embeddings_maestro(
                self.maestro["id"]
            )
            invalidar_cache_reconocimiento()

            procesadas = resultado.get(
                "fotografias_procesadas", 0
            )

            errores = resultado.get("errores", [])

            if procesadas != self.MAX_FOTOGRAFIAS:

                QMessageBox.warning(
                    self,
                    "Procesamiento incompleto",
                    f"Se procesaron {procesadas} de 10 fotografías.\n\n"
                    + "\n".join(errores)
                )

                return

            self.registro_completado = True
            registrar_cambio(
                "REGISTRAR ROSTRO", "Maestro", self.maestro.get("id"),
                f"Se procesaron {procesadas} fotografías"
            )

            self.lbl_estado.setText(
                "¡Registro facial completado!"
            )

            QMessageBox.information(
                self,
                "Registro exitoso",
                f"Maestro: {self.maestro.get('nombre', '')}\n"
                f"ID: {self.maestro['id']}\n"
                f"Fotografías procesadas: {procesadas}"
            )

            respaldo_automatico = True

        except Exception as error:

            QMessageBox.critical(
                self,
                "Error de procesamiento",
                str(error)
            )

        finally:

            self.procesando = False
            self.actualizar_estado_botones()

        if respaldo_automatico:
            self.iniciar_respaldo_dropbox()

    # =====================================
    # RESPALDO PRIVADO EN DROPBOX
    # =====================================

    def iniciar_respaldo_dropbox(self):

        if not self.chk_autorizacion.isChecked():
            QMessageBox.warning(
                self,
                "Autorización necesaria",
                "Confirma que el docente autorizó el respaldo de sus fotos."
            )
            return

        if self.respaldo_en_curso:
            return

        if self.cantidad_fotografias <= 0:
            QMessageBox.information(
                self,
                "Sin fotografías",
                "Todavía no hay fotografías para respaldar."
            )
            return

        self.respaldo_en_curso = True
        self.btn_volver.setEnabled(False)
        self.actualizar_estado_botones()
        self.lbl_estado.setText(
            "Respaldando fotos en Dropbox; la primera vez se abrirá el navegador..."
        )

        self.trabajador_dropbox = TrabajadorRespaldoDropbox(
            self.maestro["id"]
        )
        self.trabajador_dropbox.terminado.connect(
            self.respaldo_dropbox_terminado
        )
        _TRABAJADORES_DROPBOX.add(self.trabajador_dropbox)
        self.trabajador_dropbox.finished.connect(
            lambda trabajador=self.trabajador_dropbox:
                _TRABAJADORES_DROPBOX.discard(trabajador)
        )
        self.trabajador_dropbox.start()

    def respaldo_dropbox_terminado(self, correcto, mensaje):

        self.respaldo_en_curso = False
        self.btn_volver.setEnabled(True)
        self.actualizar_estado_botones()

        if correcto:
            self.lbl_estado.setText(
                mensaje + " Las copias locales se conservaron."
            )
            return

        self.lbl_estado.setText(
            "No se pudo respaldar en Dropbox. Las fotos siguen en esta computadora."
        )
        if self.isVisible():
            QMessageBox.warning(
                self,
                "Respaldo de Dropbox pendiente",
                f"{mensaje}\n\n"
                "Las fotos y el registro facial siguen guardados localmente. "
                "Puedes volver a intentar el respaldo."
            )

    # =====================================
    # DETENER CÁMARA
    # =====================================

    def detener_camara(self):

        self.timer.stop()

        if self.camara is not None:
            self.camara.release()
            self.camara = None

        self.frame_actual = None
        self.rostros_actuales = []

        self.lbl_camara.setPixmap(QPixmap())
        self.lbl_camara.setText("La cámara está detenida")

        if not self.procesando:
            self.lbl_estado.setText("Cámara detenida.")

        self.actualizar_estado_botones()

    # =====================================
    # VOLVER
    # =====================================

    def volver(self):

        if self.respaldo_en_curso:
            return

        self.detener_camara()
        self.volver_solicitado.emit()

    # =====================================
    # CERRAR PANTALLA
    # =====================================

    def hideEvent(self, event):

        self.detener_camara()
        super().hideEvent(event)
