"""Consultas de carga inicial ejecutadas fuera del hilo de la interfaz."""

from Configuracion.ConexionMySQL import obtener_conexion


def cargar_datos_seccion(nombre, parametros=None):
    parametros = parametros or {}

    if nombre == "Maestros":
        from Servicios.ServicioAlmacenamiento import cargar_maestros
        from Servicios.ServicioReconocimiento import cargar_ids_maestros_con_embeddings
        return cargar_maestros(), cargar_ids_maestros_con_embeddings()

    if nombre == "Materias":
        conexion = obtener_conexion()
        if conexion is None:
            raise ConnectionError("No fue posible conectar con MySQL.")
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute("""
                SELECT id_materia, nombre, carrera, cuatrimestre,
                       estado, fecha_registro
                FROM tblMaterias
                ORDER BY id_materia ASC
            """)
            return cursor.fetchall()
        finally:
            if cursor:
                cursor.close()
            conexion.close()

    if nombre == "Horarios":
        conexion = obtener_conexion()
        if conexion is None:
            raise ConnectionError("No fue posible conectar con MySQL.")
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute("""
                SELECT id_maestro, nombre, apellido, estado
                FROM tblMaestros
                WHERE estado = 'ACTIVO'
                ORDER BY apellido ASC, nombre ASC
            """)
            maestros = cursor.fetchall()
            cursor.execute("""
                SELECT id_materia, nombre, carrera, cuatrimestre, estado
                FROM tblMaterias
                WHERE estado = 'ACTIVA'
                ORDER BY carrera, cuatrimestre, nombre
            """)
            materias = cursor.fetchall()
            cursor.execute("""
                SELECT h.id_horario, h.id_maestro, h.id_materia, h.dia,
                       h.hora_inicio, h.hora_fin, h.turno, h.estado,
                       m.nombre AS nombre_maestro,
                       m.apellido AS apellido_maestro,
                       ma.nombre AS nombre_materia, ma.carrera,
                       ma.cuatrimestre
                FROM tblHorarios h
                INNER JOIN tblMaestros m ON h.id_maestro = m.id_maestro
                INNER JOIN tblMaterias ma ON h.id_materia = ma.id_materia
                WHERE h.estado = 'ACTIVO'
                ORDER BY FIELD(h.dia, 'LUNES', 'MARTES', 'MIÉRCOLES',
                               'JUEVES', 'VIERNES', 'SÁBADO'), h.hora_inicio
            """)
            return maestros, materias, cursor.fetchall()
        finally:
            if cursor:
                cursor.close()
            conexion.close()

    from Servicios.ServicioAsistencias import (
        cargar_asistencias,
        cargar_control_diario,
        cargar_faltas,
        cargar_retardos,
    )
    inicio = parametros.get("inicio")
    fin = parametros.get("fin")
    if nombre == "Asistencias":
        return cargar_asistencias(inicio, fin) or []
    if nombre == "Retardos":
        return cargar_retardos(inicio, fin) or []
    if nombre == "Faltas":
        return cargar_faltas(inicio, fin) or []
    if nombre == "Control diario":
        fecha = parametros["fecha"]
        return fecha, cargar_control_diario(fecha)
    return None
