"""Conexión MySQL desde configuración local, sin credenciales en el ejecutable."""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import mysql.connector
from mysql.connector import Error

_ultimo_error_conexion = ""


def _ruta_configuracion():
    """Devuelve la ruta privada según se ejecute desde código o desde el EXE."""
    if getattr(sys, "frozen", False):
        base = Path(
            os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        ) / "ArkosChecador"
        return base / "conexion_mysql.json"
    return Path(__file__).resolve().with_name("conexion.local.json")


def registrar_error_conexion(error):
    """Guarda el motivo técnico para diagnosticar fallos desde el EXE."""
    global _ultimo_error_conexion
    _ultimo_error_conexion = f"{type(error).__name__}: {error}"
    try:
        ruta_log = _ruta_configuracion().with_name("conexion.log")
        ruta_log.parent.mkdir(parents=True, exist_ok=True)
        with ruta_log.open("a", encoding="utf-8") as archivo:
            archivo.write(
                f"[{datetime.now().isoformat(timespec='seconds')}] "
                f"{_ultimo_error_conexion}\n"
            )
    except OSError:
        pass


def obtener_ultimo_error_conexion():
    """Devuelve el motivo técnico del último intento fallido."""
    return _ultimo_error_conexion


def _leer_configuracion():
    ruta = _ruta_configuracion()
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(
            "Falta la configuración privada de MySQL. "
            f"Crea el archivo: {ruta}"
        ) from None
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"No se pudo leer la configuración de MySQL: {error}") from error

    requeridos = ("host", "port", "database", "user", "password")
    faltantes = [campo for campo in requeridos if not datos.get(campo)]
    if faltantes:
        raise ValueError(
            "Faltan valores en la configuración privada de MySQL: "
            + ", ".join(faltantes)
        )
    return ruta, datos


def obtener_conexion():
    global _ultimo_error_conexion
    _ultimo_error_conexion = ""
    try:
        ruta, datos = _leer_configuracion()
        opciones = {
            "host": datos["host"],
            "port": int(datos["port"]),
            "database": datos["database"],
            "user": datos["user"],
            "password": datos["password"],
            "connection_timeout": int(datos.get("connection_timeout", 10)),
        }

        certificado = str(datos.get("ssl_ca", "")).strip()
        if certificado:
            ruta_certificado = Path(certificado).expanduser()
            if not ruta_certificado.is_absolute():
                ruta_certificado = ruta.parent / ruta_certificado
            ruta_certificado = ruta_certificado.resolve()
            if not ruta_certificado.is_file():
                raise ValueError(
                    f"No se encontró el certificado CA configurado: {ruta_certificado}"
                )
            opciones.update(
                ssl_ca=str(ruta_certificado),
                ssl_verify_cert=True,
                ssl_verify_identity=True,
            )

        conexion = mysql.connector.connect(**opciones)

        if conexion.is_connected():
            return conexion

    except ValueError as error:
        registrar_error_conexion(error)
        print(f"Configuración MySQL incompleta: {error}")
    except Error as error:
        registrar_error_conexion(error)
        print(f"Error al conectar con MySQL: {error}")

    return None


def probar_conexion():
    conexion = obtener_conexion()

    if conexion is None:
        print("No fue posible conectar con MySQL.")
        return False

    cursor = None

    try:
        cursor = conexion.cursor()
        cursor.execute("SELECT DATABASE(), VERSION()")

        resultado = cursor.fetchone()

        print("================================")
        print("ARKOS - CONEXION MYSQL EXITOSA")
        print("================================")
        print(f"Base de datos: {resultado[0]}")
        print(f"Version MySQL: {resultado[1]}")

        return True

    except Error as error:
        registrar_error_conexion(error)
        print(f"Error al consultar MySQL: {error}")
        return False

    finally:
        if cursor:
            cursor.close()

        conexion.close()