"""Respaldos locales de MySQL con ejecución desacoplada de la interfaz."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from Configuracion.ConexionMySQL import obtener_conexion
from Configuracion.Rutas import ruta_datos_locales


def _valor_sql(valor):
    if valor is None:
        return "NULL"
    if isinstance(valor, bool):
        return "1" if valor else "0"
    if isinstance(valor, (int, float, Decimal)):
        return str(valor)
    if isinstance(valor, (datetime, date, time, timedelta)):
        if isinstance(valor, timedelta):
            segundos = int(valor.total_seconds())
            horas, resto = divmod(abs(segundos), 3600)
            minutos, segundos = divmod(resto, 60)
            texto = f"{'-' if valor.total_seconds() < 0 else ''}{horas:02}:{minutos:02}:{segundos:02}"
        elif isinstance(valor, datetime):
            texto = valor.isoformat(sep=" ")
        else:
            texto = valor.isoformat()
        valor = texto
    if isinstance(valor, bytes):
        return "0x" + valor.hex()
    hexadecimal = str(valor).encode("utf-8").hex()
    return f"CONVERT(0x{hexadecimal} USING utf8mb4)"


def crear_respaldo_automatico():
    """Crea un respaldo por día; devuelve (ruta, creado)."""
    carpeta = ruta_datos_locales() / "Respaldos"
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = f"ARKOS_RESPALDO_{date.today():%Y%m%d}_AUTO.sql"
    destino = carpeta / nombre
    if destino.is_file() and destino.stat().st_size > 0:
        return destino, False

    conexion = obtener_conexion()
    if conexion is None:
        raise ConnectionError("No fue posible conectar con MySQL para respaldar.")
    cursor = None
    temporal = destino.with_suffix(".sql.tmp")
    try:
        cursor = conexion.cursor()
        cursor.execute("SELECT DATABASE()")
        base = cursor.fetchone()
        if not base or not base[0]:
            raise RuntimeError("No se pudo identificar la base de datos.")
        cursor.execute("SHOW TABLES")
        tablas = [fila[0] for fila in cursor.fetchall()]
        if not tablas:
            raise RuntimeError("La base de datos no contiene tablas.")

        with temporal.open("w", encoding="utf-8", newline="\n") as archivo:
            archivo.write(
                "-- ARKOS CHECADOR - RESPALDO AUTOMÁTICO\n"
                f"-- Fecha: {datetime.now().isoformat(sep=' ', timespec='seconds')}\n"
                f"-- Base de datos: {base[0]}\n\n"
                "SET FOREIGN_KEY_CHECKS=0;\n\n"
            )
            archivo.write(f"USE `{base[0]}`;\n\n")
            for tabla in tablas:
                # El nombre proviene de SHOW TABLES y se escapa para SQL.
                nombre_tabla = tabla.replace("`", "``")
                cursor.execute(f"SHOW CREATE TABLE `{nombre_tabla}`")
                definicion = cursor.fetchone()[1]
                archivo.write(f"DROP TABLE IF EXISTS `{nombre_tabla}`;\n{definicion};\n")
                cursor.execute(f"SELECT * FROM `{nombre_tabla}`")
                columnas = [columna[0] for columna in cursor.description]
                lista_columnas = ", ".join(f"`{c.replace('`', '``')}`" for c in columnas)
                while True:
                    registros = cursor.fetchmany(500)
                    if not registros:
                        break
                    for registro in registros:
                        valores = ", ".join(_valor_sql(valor) for valor in registro)
                        archivo.write(
                            f"INSERT INTO `{nombre_tabla}` ({lista_columnas}) "
                            f"VALUES ({valores});\n"
                        )
                archivo.write("\n")
            archivo.write("SET FOREIGN_KEY_CHECKS=1;\n")

        temporal.replace(destino)
        _limpiar_respaldos_automaticos(carpeta, conservar=30)
        return destino, True
    except Exception:
        temporal.unlink(missing_ok=True)
        raise
    finally:
        if cursor:
            cursor.close()
        conexion.close()


def _limpiar_respaldos_automaticos(carpeta, conservar):
    archivos = sorted(
        carpeta.glob("ARKOS_RESPALDO_*_AUTO.sql"),
        key=lambda archivo: archivo.stat().st_mtime,
        reverse=True,
    )
    for antiguo in archivos[conservar:]:
        try:
            antiguo.unlink()
        except OSError:
            pass
