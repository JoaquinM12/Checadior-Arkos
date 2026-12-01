"""Consultas agregadas de MySQL para los indicadores del panel principal."""

from datetime import date, datetime, time, timedelta

from Configuracion.ConexionMySQL import obtener_conexion


def cargar_resumen_dashboard(fecha_referencia=None):
    """Obtiene conteos y actividad reciente con una conexión y consultas acotadas."""

    hoy = fecha_referencia or date.today()
    if isinstance(hoy, datetime):
        hoy = hoy.date()
    inicio_dia = datetime.combine(hoy, time.min)
    inicio_siguiente_dia = inicio_dia + timedelta(days=1)

    conexion = obtener_conexion()
    if conexion is None:
        raise ConnectionError("No fue posible conectar con MySQL.")

    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM tblMaestros) AS maestros,
                (SELECT COUNT(*) FROM tblMaterias WHERE estado = 'ACTIVA') AS materias,
                (SELECT COUNT(*) FROM tblClasesImpartidas) AS clases,
                (
                    SELECT COUNT(*)
                    FROM tblClasesImpartidas
                    WHERE fecha >= %s AND fecha < %s
                ) AS asistencias_hoy
            """,
            (inicio_dia, inicio_siguiente_dia),
        )
        conteos = cursor.fetchone() or {}

        cursor.execute(
            """
            SELECT
                ci.fecha,
                ci.hora_asistencia,
                ci.estado,
                m.nombre AS nombre_maestro,
                m.apellido AS apellido_maestro,
                ma.nombre AS materia,
                ma.carrera,
                ma.cuatrimestre
            FROM tblClasesImpartidas ci
            LEFT JOIN tblMaestros m ON m.id_maestro = ci.id_maestro
            LEFT JOIN tblHorarios h ON h.id_horario = ci.id_horario
            LEFT JOIN tblMaterias ma ON ma.id_materia = h.id_materia
            ORDER BY ci.fecha DESC, ci.id_clase DESC
            LIMIT 5
            """
        )
        return {
            "conteos": conteos,
            "actividad_reciente": cursor.fetchall(),
        }
    finally:
        if cursor:
            cursor.close()
        conexion.close()
