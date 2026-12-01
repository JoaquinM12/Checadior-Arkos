# ==========================================================
# ARKOS CHECADOR
# Archivo: Vistas/VisChecador.py
# ==========================================================

import cv2
import numpy as np

from pathlib import Path
from datetime import datetime
from time import perf_counter
from threading import Event, Lock

from PySide6.QtWidgets import (
    QWidget,
    QSizePolicy,
    QBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
    QScrollArea,
)

from PySide6.QtCore import Qt, QTimer, Signal, QThread
from PySide6.QtGui import QImage, QPixmap

from Controladores.ControlReconocimiento import reconocer_imagen

from Servicios.ServicioAlmacenamiento import buscar_maestro

from Servicios.ServicioClasesImpartidas import (
    obtener_clase_actual,
    buscar_registro_clase
)

from Vistas.VisRegistroClase import VisRegistroClase


class TrabajadorCamara(QThread):
    """Captura y analiza la cámara fuera del hilo de la interfaz."""

    camara_lista = Signal(int, bool, str)
    error_camara = Signal(int, str)

    def __init__(self, generacion, ruta_yunet, confianza, parent=None):
        super().__init__(parent)
        self.generacion = generacion
        self.ruta_yunet = str(ruta_yunet)
        self.confianza = confianza
        self._detener = Event()
        self._pausar = Event()
        self._reiniciar_parpadeo = Event()
        self._analizar_parpadeo = Event()
        self._lock_paquete = Lock()
        self._paquete = None
        self._secuencia = 0
        self._ultima_secuencia_leida = 0

    def solicitar_detencion(self):
        self._detener.set()

    def pausar_analisis(self):
        self._pausar.set()

    def reanudar_analisis(self):
        self._pausar.clear()

    def solicitar_reinicio_parpadeo(self):
        self._analizar_parpadeo.clear()
        self._reiniciar_parpadeo.set()

    def permitir_analisis_parpadeo(self):
        self._analizar_parpadeo.set()

    def leer_paquete(self):
        with self._lock_paquete:
            if (
                self._paquete is None
                or self._paquete[0] <= self._ultima_secuencia_leida
            ):
                return None
            self._ultima_secuencia_leida = self._paquete[0]
            return self._paquete[1:]

    def run(self):
        captura = None
        validador_parpadeo = None
        listo = False
        try:
            # OpenCV no debe ocupar todos los núcleos y dejar sin respuesta la UI.
            cv2.setNumThreads(2)
            captura = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if not captura.isOpened():
                self.camara_lista.emit(
                    self.generacion, False, "No se pudo acceder a la cámara."
                )
                return

            captura.set(cv2.CAP_PROP_FRAME_WIDTH, 480)
            captura.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
            captura.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if self._detener.is_set():
                return

            if not Path(self.ruta_yunet).is_file():
                raise FileNotFoundError(
                    f"No se encontró el modelo YuNet: {self.ruta_yunet}"
                )

            detector = cv2.FaceDetectorYN.create(
                self.ruta_yunet,
                "",
                (480, 360),
                self.confianza,
                0.30,
                5000,
            )
            from Servicios.ServicioParpadeo import DetectorParpadeo
            validador_parpadeo = DetectorParpadeo()
            if self._detener.is_set():
                return

            self.camara_lista.emit(self.generacion, True, "")
            listo = True
            tamano_entrada = None
            lecturas_fallidas = 0

            while not self._detener.is_set():
                if self._pausar.is_set():
                    self.msleep(40)
                    continue
                inicio_ciclo = perf_counter()
                correcto, frame_original = captura.read()
                if not correcto or frame_original is None:
                    lecturas_fallidas += 1
                    if lecturas_fallidas >= 80:
                        self.error_camara.emit(
                            self.generacion,
                            "La cámara dejó de enviar imagen. Comprueba que siga conectada.",
                        )
                        return
                    self.msleep(20)
                    continue
                lecturas_fallidas = 0

                frame = cv2.flip(frame_original, 1)
                alto, ancho = frame.shape[:2]
                tamano = (ancho, alto)
                if tamano != tamano_entrada:
                    detector.setInputSize(tamano)
                    tamano_entrada = tamano

                _, detecciones = detector.detect(frame)
                rostros = [] if detecciones is None else detecciones.tolist()
                parpadeo_detectado = False

                if self._reiniciar_parpadeo.is_set():
                    validador_parpadeo.reiniciar()
                    self._reiniciar_parpadeo.clear()

                if rostros:
                    principal = max(
                        rostros,
                        key=lambda cara: float(cara[2]) * float(cara[3]),
                    )
                    x, y, ancho_rostro, alto_rostro = map(
                        int, principal[:4]
                    )
                    confianza_rostro = float(principal[14])
                    if (
                        confianza_rostro >= self.confianza
                        and ancho_rostro > 0
                        and alto_rostro > 0
                    ):
                        x1 = max(0, x)
                        y1 = max(0, y)
                        x2 = min(ancho, x + ancho_rostro)
                        y2 = min(alto, y + alto_rostro)
                        recorte = frame[y1:y2, x1:x2]
                        if recorte.size and self._analizar_parpadeo.is_set():
                            parpadeo_detectado = (
                                validador_parpadeo.evaluar_fotograma(recorte)
                            )
                    else:
                        validador_parpadeo.reiniciar()
                else:
                    validador_parpadeo.reiniciar()

                with self._lock_paquete:
                    self._secuencia += 1
                    self._paquete = (
                        self._secuencia,
                        frame,
                        frame_original,
                        rostros,
                        parpadeo_detectado,
                    )
                # La interfaz muestra como máximo 20 FPS. Limitar también la
                # inferencia a ese ritmo evita trabajo de CPU que se descartaría.
                espera_ms = max(
                    0,
                    int(50 - (perf_counter() - inicio_ciclo) * 1000),
                )
                if espera_ms:
                    self.msleep(espera_ms)

        except Exception as error:
            if listo:
                self.error_camara.emit(self.generacion, str(error))
            else:
                self.camara_lista.emit(self.generacion, False, str(error))
        finally:
            if validador_parpadeo is not None:
                try:
                    validador_parpadeo.face_mesh.close()
                except Exception:
                    pass
            if captura is not None:
                captura.release()


class TrabajadorReconocimiento(QThread):
    resultado_listo = Signal(int, object)

    def __init__(self, generacion, frame):
        super().__init__()
        self.generacion = generacion
        self.frame = frame

    def run(self):
        try:
            resultado = reconocer_imagen(self.frame)
        except Exception as error:
            resultado = {"reconocido": False, "mensaje": str(error)}
        self.resultado_listo.emit(self.generacion, resultado)


class TrabajadorAntiSpoof(QThread):
    resultado_listo = Signal(int, object)

    def __init__(self, generacion, evaluar_rostro, frame, caja):
        super().__init__()
        self.generacion = generacion
        self.evaluar_rostro = evaluar_rostro
        self.frame = frame
        self.caja = caja

    def run(self):
        try:
            from Servicios.ServicioAntiSpoofing import cargar_modelo
            cargar_modelo()
            resultado = self.evaluar_rostro(self.frame, self.caja)
        except Exception as error:
            resultado = {
                "correcto": False,
                "es_real": False,
                "mensaje": str(error),
            }
        self.resultado_listo.emit(self.generacion, resultado)

class TrabajadorContextoClase(QThread):
    resultado_listo = Signal(int, object)

    def __init__(self, generacion, maestro_id, fecha_hora):
        super().__init__()
        self.generacion = generacion
        self.maestro_id = maestro_id
        self.fecha_hora = fecha_hora

    def run(self):
        try:
            maestro = buscar_maestro(self.maestro_id)
            if not maestro:
                resultado = {"estado": "error", "mensaje": "No se encontraron los datos del maestro en MySQL."}
            elif not maestro.get("activo", True):
                resultado = {"estado": "error", "mensaje": "El maestro se encuentra inactivo."}
            else:
                nombre = (
                    f"{maestro.get('nombre', '').strip()} "
                    f"{maestro.get('apellidos', '').strip()}"
                ).strip()
                maestro["nombre"] = nombre
                horario = obtener_clase_actual(self.maestro_id, self.fecha_hora)
                if not horario:
                    resultado = {"estado": "sin_clase", "maestro": maestro}
                elif buscar_registro_clase(
                    self.maestro_id, horario.get("id"), self.fecha_hora
                ):
                    resultado = {"estado": "existente", "maestro": maestro}
                else:
                    resultado = {
                        "estado": "listo", "maestro": maestro,
                        "horario": horario,
                    }
        except Exception as error:
            resultado = {"estado": "error", "mensaje": str(error)}
        self.resultado_listo.emit(self.generacion, resultado)

class VisChecador(QWidget):

    cerrar_sesion_solicitado = Signal()

    # ==================================================
    # CONFIGURACION DE SEGURIDAD
    # ==================================================

    # Reduce el tiempo entre verificaciones sin cambiar cuántas confirmaciones
    # de vida ni de identidad se exigen.
    INTERVALO_RECONOCIMIENTO = 5

    CONFIANZA_DETECCION = 0.88

    TAMANO_MINIMO_ROSTRO = 110

    BRILLO_MINIMO = 55
    BRILLO_MAXIMO = 200

    NITIDEZ_MINIMA = 45

    CONFIRMACIONES_NECESARIAS = 3

    CONFIRMACIONES_ANTI_SPOOF = 3

    # La confirmación rápida se complementa con parpadeo y anti suplantación.
    DETECCIONES_NECESARIAS = 3

    UMBRAL_ESTABILIDAD = 0.20

    TIEMPO_RESULTADO_FALLIDO = 2500

    # ==================================================
    # INICIALIZACION
    # ==================================================

    def __init__(self):

        super().__init__()

        self.camara = None
        self.trabajador_camara = None
        self.contador_frames = 0
        self._generacion_camara = 0
        self.reconocimiento_en_curso = False
        self.anti_spoof_en_curso = False
        self.evaluar_rostro = None
        self.trabajador_reconocimiento = None
        self.trabajador_anti_spoof = None
        self.trabajador_registro = None

        self.parpadeo_confirmado = False

        self.contador_detecciones = 0
        self.ultima_caja_detectada = None
        self.deteccion_confirmada = False

        self.ultimo_id_candidato = None
        self.confirmaciones = 0

        self.maestro_confirmado = None
        self.resultado_reconocimiento = None

        self.contador_rostro_real = 0
        self.ultimo_resultado_anti_spoof = None

        self.mostrar_resultado_fallido = False

        self.ventana_clase_abierta = False

        self.esperando_retiro_rostro = False

        self.fecha_hora_reconocimiento = None
        self.modo_maestro = False

        self.timer_resultado = QTimer(self)
        self.timer_resultado.setSingleShot(True)
        self.timer_resultado.timeout.connect(
            self.finalizar_intento_no_reconocido
        )

        # Cargar modelo YuNet

        ruta_proyecto = Path(__file__).resolve().parent.parent

        ruta_yunet = (
            ruta_proyecto
            / "Recursos"
            / "ModelosIA"
            / "yunet.onnx"
        )

        self.ruta_yunet = ruta_yunet

        self.crear_interfaz()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.actualizar_frame)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "contenido"):
            ancho = self.width()
            self.contenido.setDirection(
                QBoxLayout.LeftToRight if ancho >= 850
                else QBoxLayout.TopToBottom
            )
            compacto = ancho < 600
            self.encabezado_layout.setContentsMargins(
                12 if compacto else 18,
                10 if compacto else 12,
                12 if compacto else 18,
                10 if compacto else 12,
            )
            self.titulo_principal.setStyleSheet(
                "font-size: 16pt; font-weight: 700; color: #FFFFFF;"
                if compacto
                else "font-size: 21pt; font-weight: 700; color: #FFFFFF;"
            )

    # ==================================================
    # INTERFAZ
    # ==================================================

    def crear_interfaz(self):

        self.setWindowTitle("ARKOS | Checador facial")
        # Permite que la vista se adapte a portátiles con escalado alto
        # de Windows y al modo de ventana reducida.
        self.setMinimumSize(360, 300)

        self.setStyleSheet("""
            QWidget {
                background-color: #F3F6FA;
                color: #172B4D;
                font-family: Segoe UI;
                font-size: 10pt;
            }

            /* Evita que las etiquetas hereden el fondo general.
               Esta regla elimina las franjas vacias que aparecian
               detras de los textos. */

            QLabel {
                background-color: transparent;
            }

            QFrame#encabezado {
                background-color: #001F3F;
                border-radius: 14px;
            }

            QFrame#panelCamara,
            QFrame#panelControl {
                background-color: #FFFFFF;
                border: 1px solid #DCE4EE;
                border-radius: 14px;
            }

            QLabel#tituloPrincipal {
                background-color: transparent;
                color: #FFFFFF;
                font-size: 21pt;
                font-weight: 700;
            }

            QLabel#subtitulo {
                background-color: transparent;
                color: #C8D8E8;
                font-size: 9pt;
            }

            QLabel#tituloPanel {
                background-color: transparent;
                color: #001F3F;
                font-size: 12pt;
                font-weight: 700;
            }

            QLabel#camara {
                background-color: #101820;
                color: #DCE6F1;
                border: 2px solid #243B53;
                border-radius: 10px;
                font-size: 13pt;
            }

            QLabel#estado {
                background-color: #EAF2FA;
                color: #003B73;
                border-radius: 8px;
                padding: 12px;
                font-size: 11pt;
                font-weight: 700;
            }

            QLabel#maestro {
                background-color: #F5F8FC;
                color: #001F3F;
                border: 1px solid #E0E8F0;
                border-radius: 8px;
                padding: 14px;
                font-size: 11pt;
                font-weight: 600;
            }

            QLabel#nota {
                background-color: transparent;
                color: #66788A;
                font-size: 9pt;
            }

            QPushButton {
                min-height: 44px;
                border: none;
                border-radius: 8px;
                padding: 8px 14px;
                font-weight: 700;
            }

            QPushButton#btnIniciar {
                background-color: #003B73;
                color: white;
            }

            QPushButton#btnIniciar:hover {
                background-color: #075A9E;
            }

            QPushButton#btnDetener {
                background-color: #E9EEF4;
                color: #34495E;
                border: 1px solid #D3DDE7;
            }

            QPushButton#btnDetener:hover {
                background-color: #DCE5EE;
            }

            QPushButton#btnCerrarSesion {
                background-color: #991B1B;
                color: #FFFFFF;
            }

            QPushButton#btnCerrarSesion:hover {
                background-color: #B91C1C;
            }

            QPushButton:disabled {
                background-color: #DCE2E8;
                color: #8995A1;
            }
        """)

        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(14, 12, 14, 14)
        layout_principal.setSpacing(10)

        # ENCABEZADO

        encabezado = QFrame()
        encabezado.setObjectName("encabezado")

        encabezado_layout = QVBoxLayout(encabezado)
        encabezado_layout.setContentsMargins(18, 12, 18, 12)
        encabezado_layout.setSpacing(4)

        self.titulo_principal = QLabel("ARKOS | CHECADOR FACIAL")
        self.titulo_principal.setObjectName("tituloPrincipal")

        self.subtitulo = QLabel(
            "Sistema de identificación y registro de clases"
        )
        self.subtitulo.setObjectName("subtitulo")

        self.encabezado_layout = encabezado_layout
        encabezado_layout.addWidget(self.titulo_principal)
        encabezado_layout.addWidget(self.subtitulo)

        layout_principal.addWidget(encabezado)

        # CONTENIDO PRINCIPAL

        contenido = QBoxLayout(QBoxLayout.LeftToRight)
        self.contenido = contenido
        contenido.setSpacing(10)

        # PANEL DE CAMARA

        panel_camara = QFrame()
        panel_camara.setObjectName("panelCamara")

        camara_layout = QVBoxLayout(panel_camara)
        camara_layout.setContentsMargins(12, 12, 12, 12)
        camara_layout.setSpacing(6)

        titulo_camara = QLabel("Vista de cámara")
        titulo_camara.setObjectName("tituloPanel")

        self.lbl_camara = QLabel("La cámara está detenida")
        self.lbl_camara.setObjectName("camara")
        self.lbl_camara.setAlignment(Qt.AlignCenter)
        self.lbl_camara.setMinimumSize(160, 120)
        self.lbl_camara.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.lbl_camara.setScaledContents(False)

        nota_camara = QLabel(
            "Colócate frente a la cámara y mantén el rostro visible."
        )
        nota_camara.setObjectName("nota")
        nota_camara.setWordWrap(True)

        camara_layout.addWidget(titulo_camara)
        camara_layout.addWidget(self.lbl_camara, 1)
        camara_layout.addWidget(nota_camara)

        contenido.addWidget(panel_camara, 3)

        # PANEL DE IDENTIFICACION

        panel_control = QFrame()
        panel_control.setObjectName("panelControl")

        control_layout = QVBoxLayout(panel_control)
        control_layout.setContentsMargins(12, 12, 12, 12)
        control_layout.setSpacing(8)

        titulo_control = QLabel("Panel de identificación")
        titulo_control.setObjectName("tituloPanel")

        descripcion = QLabel("Estado del proceso")
        descripcion.setObjectName("nota")

        self.lbl_estado = QLabel("Esperando inicio de cámara...")
        self.lbl_estado.setObjectName("estado")
        self.lbl_estado.setAlignment(Qt.AlignCenter)
        self.lbl_estado.setWordWrap(True)
        self.lbl_estado.setMinimumHeight(54)

        etiqueta_maestro = QLabel("Maestro")
        etiqueta_maestro.setObjectName("nota")

        self.lbl_maestro = QLabel("Ningún maestro identificado")
        self.lbl_maestro.setObjectName("maestro")
        self.lbl_maestro.setAlignment(Qt.AlignCenter)
        self.lbl_maestro.setWordWrap(True)
        self.lbl_maestro.setMinimumHeight(64)

        separador = QLabel("INSTRUCCIONES")
        separador.setStyleSheet("""
            background-color: transparent;
            color: #003B73;
            font-weight: 700;
            font-size: 9pt;
        """)

        instrucciones = QLabel(
            "1. Inicia la cámara.\n"
            "2. Colócate frente a ella.\n"
            "3. Realiza la prueba de vida.\n"
            "4. Espera la confirmación de identidad."
        )
        instrucciones.setObjectName("nota")
        instrucciones.setWordWrap(True)

        self.btn_iniciar = QPushButton("INICIAR CÁMARA")
        self.btn_iniciar.setObjectName("btnIniciar")
        self.btn_iniciar.clicked.connect(self.iniciar_camara)

        self.btn_detener = QPushButton("DETENER CÁMARA")
        self.btn_detener.setObjectName("btnDetener")
        self.btn_detener.clicked.connect(self.detener_camara)
        self.btn_detener.setEnabled(False)

        self.btn_cerrar_sesion = QPushButton("CERRAR SESIÓN")
        self.btn_cerrar_sesion.setObjectName("btnCerrarSesion")
        self.btn_cerrar_sesion.clicked.connect(
            self.cerrar_sesion_solicitado.emit
        )
        self.btn_cerrar_sesion.setVisible(False)

        control_layout.addWidget(titulo_control)
        control_layout.addWidget(descripcion)
        control_layout.addWidget(self.lbl_estado)
        control_layout.addWidget(etiqueta_maestro)
        control_layout.addWidget(self.lbl_maestro)
        control_layout.addSpacing(8)
        control_layout.addWidget(separador)
        control_layout.addWidget(instrucciones)
        control_layout.addStretch(1)
        control_layout.addWidget(self.btn_iniciar)
        control_layout.addWidget(self.btn_detener)
        control_layout.addWidget(self.btn_cerrar_sesion)

        contenido.addWidget(panel_control, 2)

        desplazamiento = QScrollArea()
        desplazamiento.setWidgetResizable(True)
        desplazamiento.setFrameShape(QFrame.NoFrame)
        desplazamiento.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        desplazamiento.setMinimumWidth(0)
        panel_contenido = QWidget()
        panel_contenido.setMinimumWidth(0)
        panel_contenido.setLayout(contenido)
        desplazamiento.setWidget(panel_contenido)
        layout_principal.addWidget(desplazamiento, 1)

    # ==================================================
    # REINICIAR ESTABILIDAD
    # ==================================================

    def reiniciar_deteccion(self):

        self.contador_detecciones = 0
        self.ultima_caja_detectada = None
        self.deteccion_confirmada = False

    # ==================================================
    # REINICIAR IDENTIFICACION
    # ==================================================

    def reiniciar_identificacion(self):

        self.ultimo_id_candidato = None
        self.confirmaciones = 0

        self.maestro_confirmado = None
        self.resultado_reconocimiento = None

        self.contador_rostro_real = 0
        self.ultimo_resultado_anti_spoof = None

        self.parpadeo_confirmado = False
        if self.trabajador_camara is not None:
            self.trabajador_camara.solicitar_reinicio_parpadeo()

    # ==================================================
    # REINICIAR TODO EL PROCESO
    # ==================================================

    def reiniciar_proceso(self):

        self.reiniciar_deteccion()
        self.reiniciar_identificacion()

        self.contador_frames = 0

    # ==================================================
    # MOSTRAR MAESTRO NO RECONOCIDO
    # ==================================================

    def mostrar_maestro_no_reconocido(self, mensaje=None):

        if self.mostrar_resultado_fallido:
            return

        self.ultimo_id_candidato = None
        self.confirmaciones = 0

        self.maestro_confirmado = None
        self.resultado_reconocimiento = None

        self.contador_rostro_real = 0
        self.ultimo_resultado_anti_spoof = None

        if self.trabajador_camara is not None:
            self.trabajador_camara.pausar_analisis()

        self.mostrar_resultado_fallido = True

        self.lbl_estado.setText("IDENTIDAD NO CONFIRMADA")

        self.lbl_maestro.setText(
            mensaje or "Maestro no registrado"
        )

        print("[CHECADOR] Maestro no reconocido.")

        self.timer_resultado.start(
            self.TIEMPO_RESULTADO_FALLIDO
        )

    # ==================================================
    # FINALIZAR INTENTO FALLIDO
    # ==================================================

    def finalizar_intento_no_reconocido(self):

        if self.camara is None:

            self.mostrar_resultado_fallido = False
            return

        self.mostrar_resultado_fallido = False
        if self.trabajador_camara is not None:
            self.trabajador_camara.reanudar_analisis()

        self.reiniciar_proceso()

        self.lbl_estado.setText("PRUEBA DE VIDA (PARPADEO)")

        self.lbl_maestro.setText(
            "Por favor, parpadee frente a la camara..."
        )

    # ==================================================
    # COMPARAR POSICION DE DETECCIONES
    # ==================================================

    def calcular_iou(self, caja1, caja2):

        x1, y1, w1, h1 = caja1
        x2, y2, w2, h2 = caja2

        izquierda = max(x1, x2)
        arriba = max(y1, y2)

        derecha = min(
            x1 + w1,
            x2 + w2
        )

        abajo = min(
            y1 + h1,
            y2 + h2
        )

        ancho_interseccion = max(
            0,
            derecha - izquierda
        )

        alto_interseccion = max(
            0,
            abajo - arriba
        )

        area_interseccion = (
            ancho_interseccion * alto_interseccion
        )

        area1 = w1 * h1
        area2 = w2 * h2

        area_union = (
            area1 + area2 - area_interseccion
        )

        if area_union <= 0:
            return 0

        return area_interseccion / area_union

    # ==================================================
    # CONFIRMAR ESTABILIDAD DEL ROSTRO
    # ==================================================

    def confirmar_deteccion(
        self,
        x,
        y,
        ancho,
        alto
    ):

        caja_actual = (
            x,
            y,
            ancho,
            alto
        )

        if self.ultima_caja_detectada is None:

            self.contador_detecciones = 1
            self.ultima_caja_detectada = caja_actual
            self.deteccion_confirmada = False

            return False

        # Una vez confirmada la presencia estable, conserva el seguimiento
        # ante el jitter normal de la cámara. Solo reinicia si el rostro salta
        # de forma marcada o cambia mucho de tamaño.
        if self.deteccion_confirmada:
            x_anterior, y_anterior, ancho_anterior, alto_anterior = (
                self.ultima_caja_detectada
            )
            centro_distancia = np.hypot(
                (x + ancho / 2) - (x_anterior + ancho_anterior / 2),
                (y + alto / 2) - (y_anterior + alto_anterior / 2),
            )
            referencia = max(ancho, alto, ancho_anterior, alto_anterior)
            variacion_tamano = max(
                abs(ancho - ancho_anterior) / max(ancho, ancho_anterior, 1),
                abs(alto - alto_anterior) / max(alto, alto_anterior, 1),
            )
            mismo_seguimiento = (
                centro_distancia <= max(36, referencia * 0.85)
                and variacion_tamano <= 0.60
            )
            if mismo_seguimiento:
                self.ultima_caja_detectada = caja_actual
                return True

            self.contador_detecciones = 1
            self.ultima_caja_detectada = caja_actual
            self.deteccion_confirmada = False
            return False

        similitud = self.calcular_iou(
            self.ultima_caja_detectada,
            caja_actual
        )

        x_anterior, y_anterior, ancho_anterior, alto_anterior = (
            self.ultima_caja_detectada
        )
        distancia_centro = np.hypot(
            (x + ancho / 2) - (x_anterior + ancho_anterior / 2),
            (y + alto / 2) - (y_anterior + alto_anterior / 2),
        )
        escala_referencia = max(ancho, alto, ancho_anterior, alto_anterior)
        cambio_tamano = max(
            abs(ancho - ancho_anterior) / max(ancho, ancho_anterior, 1),
            abs(alto - alto_anterior) / max(alto, alto_anterior, 1),
        )
        movimiento_coherente = (
            distancia_centro <= max(24, escala_referencia * 0.45)
            and cambio_tamano <= 0.45
        )

        # YuNet cambia unos píxeles entre fotogramas: usa también la posición
        # y el tamaño para no reiniciar el conteo por pequeñas variaciones.
        if similitud >= self.UMBRAL_ESTABILIDAD or movimiento_coherente:

            self.contador_detecciones += 1

        else:

            self.contador_detecciones = 1
            self.deteccion_confirmada = False

        self.ultima_caja_detectada = caja_actual

        if (
            self.contador_detecciones
            >= self.DETECCIONES_NECESARIAS
        ):

            self.deteccion_confirmada = True

        return self.deteccion_confirmada

    # ==================================================
    # INICIAR CAMARA
    # ==================================================

    def configurar_modo_maestro(self, activo):

        self.modo_maestro = bool(activo)
        self.btn_cerrar_sesion.setVisible(self.modo_maestro)
        self.btn_detener.setVisible(not self.modo_maestro)
        self.btn_iniciar.setVisible(not self.modo_maestro)

        if self.modo_maestro and self.camara is None:
            QTimer.singleShot(250, self.iniciar_camara)

        elif not self.modo_maestro:
            self.btn_iniciar.setText("INICIAR CÁMARA")

    # ==================================================
    # INICIAR CAMARA
    # ==================================================

    def iniciar_camara(self):

        if self.camara is not None:
            return
        if self.trabajador_camara is not None and self.trabajador_camara.isRunning():
            self.lbl_estado.setText("La cámara anterior aún se está cerrando.")
            return
        self._generacion_camara += 1
        self.reiniciar_proceso()
        self.mostrar_resultado_fallido = False
        self.esperando_retiro_rostro = False
        self.timer_resultado.stop()
        self.lbl_camara.setText("Preparando cámara y reconocimiento...")
        self.lbl_estado.setText("Inicializando cámara y modelos faciales...")
        self.lbl_maestro.setText("Esto puede tardar unos segundos la primera vez.")

        trabajador = TrabajadorCamara(
            self._generacion_camara,
            self.ruta_yunet,
            self.CONFIANZA_DETECCION,
            self,
        )
        self.trabajador_camara = trabajador
        self.camara = trabajador
        trabajador.camara_lista.connect(self._camara_lista)
        trabajador.error_camara.connect(self._error_camara)
        trabajador.finished.connect(self._limpiar_trabajador_camara)
        trabajador.start()
        self.timer.start(50)

        if self.modo_maestro:
            self.btn_iniciar.setVisible(False)
        self.btn_iniciar.setEnabled(False)
        self.btn_detener.setEnabled(True)

    def _camara_lista(self, generacion, correcto, mensaje):
        if generacion != self._generacion_camara:
            return
        if not correcto:
            trabajador = self.camara
            self.camara = None
            if trabajador is not None:
                trabajador.solicitar_detencion()
            self.timer.stop()
            self.lbl_camara.setText("No se pudo iniciar la cámara")
            self.lbl_estado.setText("Error al preparar el reconocimiento")
            self.lbl_maestro.setText(mensaje or "Revisa la cámara y sus permisos.")
            self.btn_iniciar.setEnabled(True)
            self.btn_detener.setEnabled(False)
            if self.modo_maestro:
                self.btn_iniciar.setText("REINTENTAR CÁMARA")
                self.btn_iniciar.setVisible(True)
            QMessageBox.critical(
                self,
                "No se pudo iniciar el checador",
                mensaje or "No se pudo abrir la cámara.",
            )
            return

        self.lbl_camara.setText("Colócate frente a la cámara")
        self.lbl_estado.setText("Buscando rostro...")
        self.lbl_maestro.setText("Esperando identificación...")

    def _error_camara(self, generacion, mensaje):
        if generacion != self._generacion_camara:
            return
        self.timer.stop()
        trabajador = self.camara
        self.camara = None
        if trabajador is not None:
            trabajador.solicitar_detencion()
        self.lbl_camara.setText("Se detuvo el análisis de la cámara")
        self.lbl_estado.setText("Error durante el análisis facial")
        self.lbl_maestro.setText(mensaje)
        self.btn_iniciar.setEnabled(True)
        self.btn_detener.setEnabled(False)
        if self.modo_maestro:
            self.btn_iniciar.setText("REINTENTAR CÁMARA")
            self.btn_iniciar.setVisible(True)

    def _limpiar_trabajador_camara(self):
        trabajador = self.sender()
        if trabajador is self.trabajador_camara:
            self.trabajador_camara = None
        if trabajador is not None:
            trabajador.deleteLater()

    # ==================================================
    # FILTRO DE CALIDAD FACIAL
    # ==================================================

    def validar_calidad_rostro(
        self,
        frame,
        x,
        y,
        ancho,
        alto
    ):

        alto_frame, ancho_frame = frame.shape[:2]

        if (
            ancho < self.TAMANO_MINIMO_ROSTRO
            or alto < self.TAMANO_MINIMO_ROSTRO
        ):

            return False, "Acercate mas a la camara."

        x1 = max(0, x)
        y1 = max(0, y)

        x2 = min(
            ancho_frame,
            x + ancho
        )

        y2 = min(
            alto_frame,
            y + alto
        )

        if x2 <= x1 or y2 <= y1:

            return False, "Rostro fuera de los limites."

        rostro = frame[y1:y2, x1:x2]

        if rostro.size == 0:

            return False, "No se pudo analizar el rostro."

        gris = cv2.cvtColor(
            rostro,
            cv2.COLOR_BGR2GRAY
        )

        brillo = np.mean(gris)

        if brillo < self.BRILLO_MINIMO:

            return False, "Hay poca iluminacion."

        if brillo > self.BRILLO_MAXIMO:

            return False, "Hay demasiada iluminacion."

        nitidez = cv2.Laplacian(
            gris,
            cv2.CV_64F
        ).var()

        if nitidez < self.NITIDEZ_MINIMA:

            return False, "Rostro borroso. Mantente quieto."

        return True, "Calidad facial correcta."

    # ==================================================
    # PROCESAR RECONOCIMIENTO
    # ==================================================

    def procesar_reconocimiento(self, frame_original):
        if self.mostrar_resultado_fallido or self.ventana_clase_abierta:
            return
        if self.reconocimiento_en_curso:
            return

        self.reconocimiento_en_curso = True
        trabajador = TrabajadorReconocimiento(
            self._generacion_camara,
            frame_original.copy(),
        )
        self.trabajador_reconocimiento = trabajador
        trabajador.resultado_listo.connect(self._recibir_resultado_reconocimiento)
        trabajador.finished.connect(self._limpiar_trabajador_reconocimiento)
        trabajador.start()

    def _limpiar_trabajador_reconocimiento(self):
        trabajador = self.sender()
        if trabajador is self.trabajador_reconocimiento:
            self.trabajador_reconocimiento = None
        if trabajador is not None:
            trabajador.deleteLater()

    def _iniciar_anti_spoofing(self, frame, x, y, ancho, alto):
        if self.anti_spoof_en_curso:
            return
        if self.evaluar_rostro is None:
            from Servicios.ServicioAntiSpoofing import evaluar_rostro
            self.evaluar_rostro = evaluar_rostro
        self.anti_spoof_en_curso = True
        self.lbl_estado.setText("Verificando seguridad facial...")
        caja = (x, y, x + ancho, y + alto)
        trabajador = TrabajadorAntiSpoof(
            self._generacion_camara,
            self.evaluar_rostro,
            frame.copy(),
            caja,
        )
        self.trabajador_anti_spoof = trabajador
        trabajador.resultado_listo.connect(self._recibir_resultado_anti_spoof)
        trabajador.finished.connect(self._limpiar_trabajador_anti_spoof)
        trabajador.start()

    def _limpiar_trabajador_anti_spoof(self):
        trabajador = self.sender()
        if trabajador is self.trabajador_anti_spoof:
            self.trabajador_anti_spoof = None
        if trabajador is not None:
            trabajador.deleteLater()

    def _recibir_resultado_anti_spoof(self, generacion, resultado):
        self.anti_spoof_en_curso = False
        if generacion != self._generacion_camara or self.camara is None:
            return
        self.ultimo_resultado_anti_spoof = resultado
        if not resultado.get("correcto") or not resultado.get("es_real"):
            self.reiniciar_identificacion()
            self.lbl_estado.setText("VERIFICACIÓN DE SEGURIDAD RECHAZADA")
            self.lbl_maestro.setText(
                resultado.get("mensaje", "No se pudo validar el rostro.")
            )
            return

        self.contador_rostro_real += 1
        if self.contador_rostro_real < self.CONFIRMACIONES_ANTI_SPOOF:
            self.lbl_estado.setText("Verificando autenticidad del rostro...")
            self.lbl_maestro.setText(
                f"Comprobación de seguridad {self.contador_rostro_real}/"
                f"{self.CONFIRMACIONES_ANTI_SPOOF}"
            )
            return

        self.lbl_estado.setText("SEGURIDAD FACIAL VALIDADA")
        if self.trabajador_reconocimiento is None:
            self.lbl_estado.setText("Consultando identidad en la base de datos...")
            self.procesar_reconocimiento(self._ultimo_frame_reconocimiento)

    def _recibir_resultado_reconocimiento(self, generacion, resultado):
        self.reconocimiento_en_curso = False
        if generacion != self._generacion_camara or self.camara is None:
            return
        if self.mostrar_resultado_fallido or self.ventana_clase_abierta:
            return
        self._procesar_resultado_reconocimiento(resultado)

    def _procesar_resultado_reconocimiento(self, resultado):
        if not resultado.get("reconocido"):
            self.mostrar_maestro_no_reconocido("Maestro no registrado")
            return

        maestro_id = resultado.get("maestro_id")
        if not maestro_id:
            self.mostrar_maestro_no_reconocido("Maestro no registrado")
            return

        if maestro_id == self.ultimo_id_candidato:
            self.confirmaciones += 1
        else:
            self.ultimo_id_candidato = maestro_id
            self.confirmaciones = 1
            self.maestro_confirmado = None

        if self.confirmaciones >= self.CONFIRMACIONES_NECESARIAS:
            self.maestro_confirmado = resultado
            self.resultado_reconocimiento = resultado
            self.fecha_hora_reconocimiento = datetime.now()
            self.lbl_estado.setText("MAESTRO IDENTIFICADO Y CONFIRMADO")
            self.lbl_maestro.setText(
                f"{resultado.get('nombre', maestro_id)} | {maestro_id}"
            )
            print("[CHECADOR] Maestro confirmado:", maestro_id)
            print(
                "[CHECADOR] Hora de reconocimiento:",
                self.fecha_hora_reconocimiento.strftime("%Y-%m-%d %H:%M:%S"),
            )
            self.abrir_registro_clase(maestro_id, resultado)
        else:
            self.lbl_estado.setText("Verificando identidad...")
            self.lbl_maestro.setText(
                f"Coincidencia {self.confirmaciones}/"
                f"{self.CONFIRMACIONES_NECESARIAS}"
            )
    # ==================================================
    # ABRIR REGISTRO DE CLASE
    # ==================================================

    def abrir_registro_clase(self, maestro_id, resultado_reconocimiento):
        if self.ventana_clase_abierta:
            return

        self.ventana_clase_abierta = True
        self.timer.stop()
        if self.trabajador_camara is not None:
            self.trabajador_camara.pausar_analisis()
        fecha = self.fecha_hora_reconocimiento
        trabajador = TrabajadorContextoClase(
            self._generacion_camara, maestro_id, fecha
        )
        self.trabajador_registro = trabajador
        trabajador.resultado_listo.connect(self._mostrar_contexto_clase)
        trabajador.finished.connect(self._limpiar_trabajador_registro)
        trabajador.start()

    def _limpiar_trabajador_registro(self):
        trabajador = self.sender()
        if trabajador is self.trabajador_registro:
            self.trabajador_registro = None
        if trabajador is not None:
            trabajador.deleteLater()

    def _mostrar_contexto_clase(self, generacion, resultado):
        if generacion != self._generacion_camara or self.camara is None:
            return

        try:
            estado = resultado.get("estado")
            maestro = resultado.get("maestro") or {}
            nombre = maestro.get("nombre", "Maestro")

            if estado == "error":
                QMessageBox.critical(
                    self, "Error de registro", resultado.get("mensaje", "No se pudo consultar la clase.")
                )
            elif estado == "sin_clase":
                QMessageBox.information(
                    self,
                    "Sin clase programada",
                    f"Maestro: {nombre}\n\nNo tienes una clase programada en este momento.",
                )
            elif estado == "existente":
                QMessageBox.information(
                    self,
                    "Clase ya registrada",
                    "La asistencia y los temas de esta clase ya fueron registrados anteriormente.\n\n"
                    "No es necesario volver a registrarlos.",
                )
            elif estado == "listo":
                ventana = VisRegistroClase(
                    maestro=maestro,
                    horario=resultado["horario"],
                    fecha_hora_reconocimiento=self.fecha_hora_reconocimiento,
                    parent=self,
                )
                ventana.exec()
                if ventana.registro_guardado:
                    self.lbl_estado.setText("CLASE REGISTRADA CORRECTAMENTE")
                    self.lbl_maestro.setText(f"{nombre} | ASISTENCIA GUARDADA")
                else:
                    self.lbl_estado.setText("REGISTRO DE CLASE CANCELADO")
                    self.lbl_maestro.setText("Retira tu rostro para realizar otro intento.")
        except Exception as error:
            print("[CHECADOR] Error al abrir registro:", error)
            QMessageBox.critical(self, "Error de registro", str(error))
        finally:
            self.ventana_clase_abierta = False
            self.esperando_retiro_rostro = True
            if self.camara is not None:
                if self.trabajador_camara is not None:
                    self.trabajador_camara.reanudar_analisis()
                self.timer.start(100)
    # ==================================================
    # ACTUALIZAR CAMARA
    # ==================================================

    def actualizar_frame(self):

        if self.camara is None:
            return

        paquete = self.camara.leer_paquete()
        if paquete is None:
            return

        frame, frame_original, rostros, parpadeo_detectado = paquete

        # PAUSA PARA RESULTADO NO RECONOCIDO

        if self.mostrar_resultado_fallido:

            self._mostrar_frame_en_interfaz(frame)
            return

        alto, ancho = frame.shape[:2]

        cantidad = len(rostros)

        # ESPERAR A QUE EL MAESTRO RETIRE SU ROSTRO

        if self.esperando_retiro_rostro:

            if cantidad > 0:

                self.lbl_estado.setText(
                    "REGISTRO FINALIZADO"
                )

                self.lbl_maestro.setText(
                    "Retira tu rostro para continuar."
                )

                self._mostrar_frame_en_interfaz(frame)
                return

            else:

                self.esperando_retiro_rostro = False

                self.reiniciar_proceso()

                self.lbl_estado.setText(
                    "Buscando rostro..."
                )

                self.lbl_maestro.setText(
                    "Esperando identificacion..."
                )

        # Priorizar el rostro más grande, que suele ser quien está más cerca
        # de la cámara. Los demás se muestran como rostros de segundo plano.
        if cantidad > 1:
            rostro_principal = max(
                rostros,
                key=lambda rostro: float(rostro[2]) * float(rostro[3])
            )

            for rostro_secundario in rostros:
                if rostro_secundario is rostro_principal:
                    continue

                x_sec, y_sec, ancho_sec, alto_sec = map(
                    int,
                    rostro_secundario[:4]
                )
                cv2.rectangle(
                    frame,
                    (x_sec, y_sec),
                    (x_sec + ancho_sec, y_sec + alto_sec),
                    (120, 120, 120),
                    1
                )
                cv2.putText(
                    frame,
                    "SEGUNDO PLANO",
                    (x_sec, max(y_sec - 8, 22)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (120, 120, 120),
                    1
                )

            rostros = [rostro_principal]
            cantidad = 1

        # NINGUN ROSTRO

        if cantidad == 0:

            self.reiniciar_proceso()

            self.lbl_estado.setText(
                "No se detectaron rostros."
            )

            self.lbl_maestro.setText(
                "Colocate frente a la camara."
            )

        else:

            rostro = rostros[0]

            x, y, w, h = map(
                int,
                rostro[:4]
            )

            confianza_detector = float(
                rostro[14]
            )

            # VALIDAR CONFIANZA

            if (
                confianza_detector
                < self.CONFIANZA_DETECCION
            ):

                self.reiniciar_proceso()

                self.lbl_estado.setText(
                    "DETECCION FACIAL INSUFICIENTE"
                )

                self.lbl_maestro.setText(
                    "Coloca tu rostro correctamente."
                )

            else:

                # VALIDAR CALIDAD

                calidad_correcta, mensaje = (
                    self.validar_calidad_rostro(
                        frame,
                        x,
                        y,
                        w,
                        h
                    )
                )

                if not calidad_correcta:

                    self.reiniciar_proceso()

                    self.lbl_estado.setText(
                        "FILTRO DE CALIDAD"
                    )

                    self.lbl_maestro.setText(
                        mensaje
                    )

                else:

                    # CONFIRMAR ESTABILIDAD

                    deteccion_estable = (
                        self.confirmar_deteccion(
                            x,
                            y,
                            w,
                            h
                        )
                    )

                    if not deteccion_estable:

                        self.reiniciar_identificacion()

                        self.contador_frames = 0

                        self.lbl_estado.setText(
                            "COMPROBANDO DETECCION FACIAL"
                        )

                        self.lbl_maestro.setText(
                            f"Detecciones estables: "
                            f"{self.contador_detecciones}/"
                            f"{self.DETECCIONES_NECESARIAS}"
                        )

                    else:

                        if self.trabajador_camara is not None:
                            self.trabajador_camara.permitir_analisis_parpadeo()

                        self.contador_frames += 1

                        # 1. EVALUAR PARPADEO

                        if not self.parpadeo_confirmado:
                            x1 = max(0, x)
                            y1 = max(0, y)
                            x2 = min(ancho, x + w)
                            y2 = min(alto, y + h)
                            rostro_ojos = frame[y1:y2, x1:x2]

                            self.parpadeo_confirmado = (
                                rostro_ojos.size > 0 and parpadeo_detectado
                            )
                            if (
                                self.parpadeo_confirmado
                                and self.trabajador_camara is not None
                            ):
                                self.trabajador_camara.solicitar_reinicio_parpadeo()

                            if not self.parpadeo_confirmado:

                                self.lbl_estado.setText(
                                    "PRUEBA DE VIDA (PARPADEO)"
                                )

                                self.lbl_maestro.setText(
                                    "Por favor, parpadee frente a la camara..."
                                )

                                color = (0, 165, 255)

                                cv2.rectangle(
                                    frame,
                                    (x, y),
                                    (x + w, y + h),
                                    color,
                                    3
                                )

                                cv2.putText(
                                    frame,
                                    "PARPADEE...",
                                    (x, max(y - 10, 25)),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.6,
                                    color,
                                    2
                                )

                                self._mostrar_frame_en_interfaz(
                                    frame
                                )

                                return

                        # 2. EJECUTAR ANTI-SPOOFING

                        if (
                            self.contador_frames
                            % self.INTERVALO_RECONOCIMIENTO == 0
                        ):

                            if (
                                not self.anti_spoof_en_curso
                                and self.trabajador_reconocimiento is None
                            ):
                                self._ultimo_frame_reconocimiento = frame_original.copy()
                                self._iniciar_anti_spoofing(frame, x, y, w, h)

                        # DIBUJAR RECUADRO

                        if not deteccion_estable:

                            color = (0, 165, 255)
                            texto = "CONFIRMANDO ROSTRO"

                        elif self.maestro_confirmado:

                            color = (0, 255, 0)
                            texto = "IDENTIDAD CONFIRMADA"

                        elif (
                            self.contador_rostro_real
                            >= self.CONFIRMACIONES_ANTI_SPOOF
                        ):

                            color = (0, 255, 255)
                            texto = "ROSTRO VALIDADO"

                        else:

                            color = (0, 165, 255)
                            texto = "VERIFICANDO SEGURIDAD"

                        cv2.rectangle(
                            frame,
                            (x, y),
                            (x + w, y + h),
                            color,
                            3
                        )

                        cv2.putText(
                            frame,
                            texto,
                            (x, max(y - 10, 25)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6,
                            color,
                            2
                        )

        self._mostrar_frame_en_interfaz(frame)

    # ==================================================
    # MOSTRAR IMAGEN EN INTERFAZ
    # ==================================================

    def _mostrar_frame_en_interfaz(self, frame):

        frame_rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        alto, ancho, canales = frame_rgb.shape

        bytes_por_linea = canales * ancho

        imagen = QImage(
            frame_rgb.data,
            ancho,
            alto,
            bytes_por_linea,
            QImage.Format_RGB888
        ).copy()

        pixmap = QPixmap.fromImage(imagen)

        self.lbl_camara.setPixmap(
            pixmap.scaled(
                self.lbl_camara.size(),
                Qt.KeepAspectRatio,
                Qt.FastTransformation
            )
        )

    # ==================================================
    # DETENER CAMARA
    # ==================================================

    def detener_camara(self, esperar_trabajadores=False):

        self._generacion_camara += 1

        self.timer.stop()
        self.timer_resultado.stop()

        self.mostrar_resultado_fallido = False
        self.esperando_retiro_rostro = False
        self.ventana_clase_abierta = False

        trabajador_camara = self.camara
        self.camara = None
        if trabajador_camara is not None:
            trabajador_camara.solicitar_detencion()

        if esperar_trabajadores:
            for trabajador in (
                trabajador_camara,
                self.trabajador_anti_spoof,
                self.trabajador_reconocimiento,
                self.trabajador_registro,
            ):
                if trabajador is not None and trabajador.isRunning():
                    trabajador.wait()

        self.reiniciar_proceso()

        self.lbl_camara.setPixmap(
            QPixmap()
        )

        self.lbl_camara.setText(
            "La camara esta detenida"
        )

        self.lbl_estado.setText(
            "Esperando inicio de camara..."
        )

        self.lbl_maestro.setText(
            "Ningun maestro identificado"
        )

        self.btn_iniciar.setEnabled(True)
        self.btn_detener.setEnabled(False)

    # ==================================================
    # CERRAR APLICACION
    # ==================================================

    def closeEvent(self, event):

        self.detener_camara(esperar_trabajadores=True)

        event.accept()
