"""Registro de operaciones administrativas sin guardar datos sensibles."""

from datetime import datetime
from threading import Lock

from Configuracion.ConexionMySQL import obtener_conexion
from Configuracion.Rutas import ruta_datos_locales


_actor_actual = None
_tabla_lista = False
_lock = Lock()


def establecer_actor(cuenta):
    """Define el usuario autenticado que se asociará a los cambios."""
    global _actor_actual
    _actor_actual = dict(cuenta) if cuenta else None


def _asegurar_tabla(conexion):
    global _tabla_lista
    if _tabla_lista:
        return
    with _lock:
        if _tabla_lista:
            return
        cursor = conexion.cursor()
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tblAuditoriaAdministrativa (
                    id_auditoria BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    fecha TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    id_usuario INT NULL,
                    usuario VARCHAR(80) NOT NULL,
                    rol VARCHAR(40) NOT NULL,
                    accion VARCHAR(40) NOT NULL,
                    entidad VARCHAR(60) NOT NULL,
                    id_entidad VARCHAR(100) NULL,
                    detalle VARCHAR(500) NULL,
                    INDEX idx_auditoria_fecha (fecha),
                    INDEX idx_auditoria_entidad (entidad, fecha)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            conexion.commit()
            _tabla_lista = True
        finally:
            cursor.close()


def registrar_cambio(accion, entidad, id_entidad=None, detalle=""):
    """Guarda una operación exitosa; jamás propaga fallos al flujo original."""
    cuenta = _actor_actual or {}
    usuario = str(cuenta.get("usuario") or "sistema")[:80]
    rol = str(cuenta.get("rol") or "Sistema")[:40]
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        if conexion is None:
            raise ConnectionError("No hay conexión disponible para auditoría.")
        _asegurar_tabla(conexion)
        _sincronizar_fallback(conexion)
        cursor = conexion.cursor()
        cursor.execute("""
            INSERT INTO tblAuditoriaAdministrativa
                (id_usuario, usuario, rol, accion, entidad, id_entidad, detalle)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            cuenta.get("id"), usuario, rol, str(accion)[:40],
            str(entidad)[:60],
            None if id_entidad is None else str(id_entidad)[:100],
            str(detalle or "")[:500],
        ))
        conexion.commit()
    except Exception as error:
        # El cambio principal ya puede estar confirmado. Un fallo de auditoría
        # no debe presentarlo falsamente como fallido ni repetirlo.
        _guardar_fallback(usuario, rol, accion, entidad, id_entidad, detalle, error)
    finally:
        if cursor:
            cursor.close()
        if conexion:
            conexion.close()


def _guardar_fallback(usuario, rol, accion, entidad, id_entidad, detalle, error):
    """Conserva localmente un evento si la tabla remota no responde."""
    try:
        ruta = ruta_datos_locales() / "auditoria_pendiente.log"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        campos = (
            datetime.now().isoformat(timespec="seconds"), usuario, rol,
            str(accion), str(entidad), str(id_entidad or ""),
            str(detalle or "").replace("\n", " "), str(error),
        )
        with ruta.open("a", encoding="utf-8") as archivo:
            archivo.write("\t".join(c.replace("\t", " ") for c in campos) + "\n")
    except OSError:
        pass


def _sincronizar_fallback(conexion):
    ruta = ruta_datos_locales() / "auditoria_pendiente.log"
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    if not lineas:
        return
    cursor = None
    transferidas = 0
    try:
        cursor = conexion.cursor()
        for linea in lineas:
            campos = linea.split("\t")
            if len(campos) != 8:
                continue
            fecha, usuario, rol, accion, entidad, id_entidad, detalle, _ = campos
            cursor.execute(
                "INSERT INTO tblAuditoriaAdministrativa "
                "(fecha, usuario, rol, accion, entidad, id_entidad, detalle) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (fecha.replace("T", " "), usuario, rol, accion, entidad,
                 id_entidad or None, detalle),
            )
            transferidas += 1
        if transferidas:
            conexion.commit()
            ruta.write_text("", encoding="utf-8")
    finally:
        if cursor:
            cursor.close()


def listar_cambios(limite=500):
    conexion = obtener_conexion()
    if conexion is None:
        raise ConnectionError("No fue posible conectar con MySQL.")
    cursor = None
    try:
        _asegurar_tabla(conexion)
        _sincronizar_fallback(conexion)
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_auditoria, fecha, usuario, rol, accion, entidad, "
            "id_entidad, detalle FROM tblAuditoriaAdministrativa "
            "ORDER BY fecha DESC, id_auditoria DESC LIMIT %s",
            (max(1, min(int(limite), 2000)),),
        )
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        conexion.close()
