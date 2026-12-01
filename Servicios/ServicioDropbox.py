"""Copia privada de las fotografías faciales a Dropbox.

La aplicación conserva siempre los JPG locales y usa Dropbox solo como respaldo.
La autorización de escritorio usa OAuth PKCE; el refresh token se protege con DPAPI.
"""
import base64
import ctypes
import hashlib
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


APP_KEY = "mpr0tdcf5gt0pji"
REDIRECT_URI = "http://localhost:53682/callback"
OAUTH_SCOPE = "files.content.write"
DROPBOX_API = "https://api.dropboxapi.com/2"
DROPBOX_CONTENT_API = "https://content.dropboxapi.com/2"
CARPETA_RAIZ = "/Rostros"
TIEMPO_MAXIMO_AUTORIZACION = 180


class ErrorDropbox(RuntimeError):
    def __init__(self, mensaje, codigo="", resumen=""):
        super().__init__(mensaje)
        self.codigo = codigo
        self.resumen = resumen


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


def _transformar_dpapi(datos, proteger):
    """Protege o revela bytes usando DPAPI del usuario actual de Windows."""
    if os.name != "nt":
        raise RuntimeError("El respaldo seguro de Dropbox requiere Windows.")

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    entrada_buffer = ctypes.create_string_buffer(datos)
    entrada = _DataBlob(
        len(datos),
        ctypes.cast(entrada_buffer, ctypes.POINTER(ctypes.c_byte)),
    )
    salida = _DataBlob()

    if proteger:
        funcion = crypt32.CryptProtectData
        funcion.argtypes = [
            ctypes.POINTER(_DataBlob), wintypes.LPCWSTR,
            ctypes.POINTER(_DataBlob), wintypes.LPVOID,
            wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        funcion.restype = wintypes.BOOL
        correcto = funcion(
            ctypes.byref(entrada), "Arkos Checador Dropbox",
            None, None, None, 0x1, ctypes.byref(salida),
        )
        descripcion = None
    else:
        funcion = crypt32.CryptUnprotectData
        descripcion = wintypes.LPWSTR()
        funcion.argtypes = [
            ctypes.POINTER(_DataBlob), ctypes.POINTER(wintypes.LPWSTR),
            ctypes.POINTER(_DataBlob), wintypes.LPVOID,
            wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        funcion.restype = wintypes.BOOL
        correcto = funcion(
            ctypes.byref(entrada), ctypes.byref(descripcion),
            None, None, None, 0x1, ctypes.byref(salida),
        )

    if not correcto:
        codigo = ctypes.get_last_error()
        raise OSError(codigo, "Windows no pudo proteger las credenciales de Dropbox.")

    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree(ctypes.cast(salida.pbData, ctypes.c_void_p))
        if descripcion and descripcion.value:
            kernel32.LocalFree(ctypes.cast(descripcion, ctypes.c_void_p))


def _ruta_token():
    carpeta_local = os.environ.get("LOCALAPPDATA")
    if not carpeta_local:
        carpeta_local = str(Path.home() / "AppData" / "Local")
    carpeta = Path(carpeta_local) / "ArkosChecador"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "dropbox_auth.bin"


def _leer_refresh_token():
    archivo = _ruta_token()
    if not archivo.exists():
        return None
    try:
        datos = _transformar_dpapi(archivo.read_bytes(), proteger=False)
        token = json.loads(datos.decode("utf-8")).get("refresh_token")
        return token if isinstance(token, str) and token else None
    except Exception as error:
        raise RuntimeError(
            "No se pudieron leer las credenciales protegidas de Dropbox. "
            "Vuelve a conectar Dropbox desde esta computadora."
        ) from error


def _guardar_refresh_token(refresh_token):
    datos = json.dumps(
        {"refresh_token": refresh_token},
        separators=(",", ":"),
    ).encode("utf-8")
    protegido = _transformar_dpapi(datos, proteger=True)
    archivo = _ruta_token()
    temporal = archivo.with_suffix(".tmp")
    temporal.write_bytes(protegido)
    os.replace(temporal, archivo)


def _solicitud_formulario(url, campos):
    cuerpo = urllib.parse.urlencode(campos).encode("utf-8")
    solicitud = urllib.request.Request(
        url,
        data=cuerpo,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(solicitud, timeout=30) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        cuerpo_error = error.read().decode("utf-8", errors="replace")
        try:
            datos_error = json.loads(cuerpo_error)
        except json.JSONDecodeError:
            datos_error = {}
        codigo = str(datos_error.get("error", ""))
        descripcion = datos_error.get("error_description") or codigo or (
            f"HTTP {error.code}"
        )
        raise ErrorDropbox(
            f"Dropbox rechazó la autorización: {descripcion}",
            codigo=codigo,
            resumen=descripcion,
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            "No se pudo conectar con Dropbox. Revisa la conexión a internet."
        ) from error


def _autorizar_usuario():
    """Autoriza esta computadora con OAuth PKCE y obtiene un refresh token."""
    verificador = secrets.token_urlsafe(64)
    reto = base64.urlsafe_b64encode(
        hashlib.sha256(verificador.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    estado = secrets.token_urlsafe(32)

    class ServidorOAuth(ThreadingHTTPServer):
        allow_reuse_address = True
        daemon_threads = True

    class ManejadorOAuth(BaseHTTPRequestHandler):
        def log_message(self, formato, *args):
            return

        def do_GET(self):
            partes = urlsplit(self.path)
            if partes.path != "/callback":
                self.send_error(404)
                return

            parametros = parse_qs(partes.query)
            estado_recibido = parametros.get("state", [None])[0]
            if estado_recibido != self.server.estado_esperado:
                self.server.error_oauth = "La validación de seguridad no coincidió."
                self._responder(
                    400,
                    "No se pudo validar la autorización. Puedes cerrar esta pestaña.",
                )
                return

            error = parametros.get("error", [None])[0]
            if error:
                self.server.error_oauth = (
                    "No se autorizó el acceso a Dropbox."
                    if error == "access_denied"
                    else "Dropbox no pudo completar la autorización."
                )
                self._responder(
                    400,
                    "No se autorizó Dropbox. Puedes cerrar esta pestaña.",
                )
                return

            codigo = parametros.get("code", [None])[0]
            if not codigo:
                self.server.error_oauth = "Dropbox no devolvió el código de autorización."
                self._responder(
                    400,
                    "Faltó el código de autorización. Puedes cerrar esta pestaña.",
                )
                return

            self.server.codigo_autorizacion = codigo
            self._responder(
                200,
                "Dropbox quedó conectado con Arkos Checador. "
                "Puedes cerrar esta pestaña y volver al programa.",
            )

        def _responder(self, estado_http, texto):
            contenido = (
                "<!doctype html><html lang='es'><meta charset='utf-8'>"
                "<title>Arkos Checador</title>"
                "<body style='font-family:Segoe UI,sans-serif;padding:32px'>"
                f"<h2>{texto}</h2></body></html>"
            ).encode("utf-8")
            self.send_response(estado_http)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(contenido)))
            self.end_headers()
            self.wfile.write(contenido)

    try:
        servidor = ServidorOAuth(("127.0.0.1", 53682), ManejadorOAuth)
    except OSError as error:
        raise RuntimeError(
            "No se pudo abrir el puerto local para conectar Dropbox. "
            "Cierra otra instancia del checador e inténtalo de nuevo."
        ) from error

    servidor.estado_esperado = estado
    servidor.codigo_autorizacion = None
    servidor.error_oauth = None
    servidor.timeout = 0.5
    parametros = {
        "client_id": APP_KEY,
        "response_type": "code",
        "token_access_type": "offline",
        "code_challenge_method": "S256",
        "code_challenge": reto,
        "state": estado,
        "redirect_uri": REDIRECT_URI,
        "scope": OAUTH_SCOPE,
    }
    url_autorizacion = (
        "https://www.dropbox.com/oauth2/authorize?"
        + urllib.parse.urlencode(parametros)
    )

    try:
        webbrowser.open(url_autorizacion, new=1, autoraise=True)
        limite = time.monotonic() + TIEMPO_MAXIMO_AUTORIZACION
        while (
            time.monotonic() < limite
            and servidor.codigo_autorizacion is None
            and servidor.error_oauth is None
        ):
            servidor.handle_request()

        if servidor.error_oauth:
            raise RuntimeError(servidor.error_oauth)
        if not servidor.codigo_autorizacion:
            raise TimeoutError(
                "La autorización de Dropbox no terminó. "
                "Vuelve a intentar el respaldo."
            )

        respuesta = _solicitud_formulario(
            "https://api.dropboxapi.com/oauth2/token",
            {
                "code": servidor.codigo_autorizacion,
                "grant_type": "authorization_code",
                "client_id": APP_KEY,
                "redirect_uri": REDIRECT_URI,
                "code_verifier": verificador,
            },
        )
    finally:
        servidor.server_close()

    refresh_token = respuesta.get("refresh_token")
    if not refresh_token:
        raise RuntimeError(
            "Dropbox no devolvió un token de renovación. "
            "Verifica que la aplicación permita clientes públicos."
        )

    _guardar_refresh_token(refresh_token)
    return respuesta.get("access_token")


def _obtener_token_acceso():
    refresh_token = _leer_refresh_token()
    if not refresh_token:
        return _autorizar_usuario()

    try:
        respuesta = _solicitud_formulario(
            "https://api.dropboxapi.com/oauth2/token",
            {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": APP_KEY,
            },
        )
    except ErrorDropbox as error:
        if error.codigo != "invalid_grant":
            raise
        archivo = _ruta_token()
        if archivo.exists():
            archivo.unlink()
        return _autorizar_usuario()

    token = respuesta.get("access_token")
    if not token:
        raise RuntimeError("Dropbox no devolvió un token de acceso válido.")
    return token


def _llamar_api_json(endpoint, token, datos):
    solicitud = urllib.request.Request(
        f"{DROPBOX_API}/{endpoint}",
        data=json.dumps(datos).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(solicitud, timeout=30) as respuesta:
            contenido = respuesta.read()
            return json.loads(contenido.decode("utf-8")) if contenido else {}
    except urllib.error.HTTPError as error:
        cuerpo = error.read().decode("utf-8", errors="replace")
        try:
            detalle = json.loads(cuerpo)
        except json.JSONDecodeError:
            detalle = {}
        resumen = str(detalle.get("error_summary", ""))
        mensaje = resumen or f"Dropbox respondió HTTP {error.code}."
        if "missing_scope" in resumen:
            mensaje = (
                "La app de Dropbox no tiene habilitado el permiso "
                "para escribir archivos."
            )
        raise ErrorDropbox(
            mensaje,
            codigo=str(error.code),
            resumen=resumen,
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            "No se pudo conectar con Dropbox. Las fotos permanecen guardadas localmente."
        ) from error


def _crear_carpeta_si_falta(token, ruta):
    try:
        _llamar_api_json(
            "files/create_folder_v2",
            token,
            {"path": ruta, "autorename": False},
        )
    except ErrorDropbox as error:
        if not error.resumen.startswith("path/conflict/folder"):
            raise


def _subir_archivo(token, ruta_local, ruta_remota):
    argumentos = {
        "path": ruta_remota,
        "mode": "overwrite",
        "autorename": False,
        "mute": True,
    }
    solicitud = urllib.request.Request(
        f"{DROPBOX_CONTENT_API}/files/upload",
        data=ruta_local.read_bytes(),
        headers={
            "Authorization": f"Bearer {token}",
            "Dropbox-API-Arg": json.dumps(
                argumentos,
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            "Content-Type": "application/octet-stream",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(solicitud, timeout=60) as respuesta:
            json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        cuerpo = error.read().decode("utf-8", errors="replace")
        try:
            detalle = json.loads(cuerpo)
        except json.JSONDecodeError:
            detalle = {}
        resumen = str(detalle.get("error_summary", ""))
        if "missing_scope" in resumen:
            mensaje = (
                "La app de Dropbox no tiene habilitado el permiso "
                "para escribir archivos."
            )
        elif error.code == 401:
            mensaje = "Dropbox no autorizó la carga. Vuelve a conectar la cuenta."
        else:
            mensaje = resumen or f"Dropbox respondió HTTP {error.code} al subir una foto."
        raise ErrorDropbox(
            mensaje,
            codigo=str(error.code),
            resumen=resumen,
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            "No se pudo conectar con Dropbox. Las fotos permanecen guardadas localmente."
        ) from error


def respaldar_fotografias_maestro(maestro_id):
    """Sube una copia de las fotos de un maestro a la carpeta privada de la app."""
    maestro_id = str(maestro_id).strip().upper()
    if not maestro_id.startswith("MST-") or not maestro_id[4:].isdigit():
        raise ValueError("El identificador del maestro no es válido.")

    from Servicios.ServicioRostros import obtener_fotografias

    fotografias = obtener_fotografias(maestro_id)
    if not fotografias:
        raise FileNotFoundError("No hay fotografías locales para respaldar.")

    token = _obtener_token_acceso()
    ruta_maestro = f"{CARPETA_RAIZ}/{maestro_id}"
    _crear_carpeta_si_falta(token, CARPETA_RAIZ)
    _crear_carpeta_si_falta(token, ruta_maestro)

    for fotografia in fotografias:
        _subir_archivo(
            token,
            Path(fotografia),
            f"{ruta_maestro}/{Path(fotografia).name}",
        )

    return len(fotografias)
