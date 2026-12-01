"""Consulta y genera reportes PDF de incidencias de asistencia."""

from calendar import monthrange
from datetime import date, datetime, time, timedelta

from PySide6.QtCore import Qt, QRect, QMarginsF
from PySide6.QtGui import (
    QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen,
    QPixmap,
)

from Servicios.ServicioAsistencias import cargar_faltas, cargar_retardos
from Servicios.ServicioRecursos import ruta_logo_arkos


MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)

ROMANOS_CUATRIMESTRE = {
    "PRIMERO": "I", "SEGUNDO": "II", "TERCERO": "III",
    "CUARTO": "IV", "QUINTO": "V", "SEXTO": "VI",
    "SÉPTIMO": "VII", "SEPTIMO": "VII", "OCTAVO": "VIII",
    "NOVENO": "IX",
}


def obtener_periodo_reporte_quincenal(fecha_referencia=None):
    """Devuelve la quincena actual con el corte un día antes del pago."""

    hoy = fecha_referencia or date.today()
    if isinstance(hoy, datetime):
        hoy = hoy.date()
    if not isinstance(hoy, date):
        raise ValueError("La fecha de referencia no es válida.")

    ultimo_dia = monthrange(hoy.year, hoy.month)[1]
    primer_periodo = hoy.day <= 15
    dia_pago = 15 if primer_periodo else ultimo_dia
    pago_programado = date(hoy.year, hoy.month, dia_pago)
    pago_ajustado = pago_programado
    while pago_ajustado.weekday() >= 5:
        pago_ajustado -= timedelta(days=1)
    fecha_corte = pago_ajustado - timedelta(days=1)

    return {
        "inicio": date(hoy.year, hoy.month, 1 if primer_periodo else 16),
        "fin": fecha_corte,
        "pago_programado": pago_programado,
        "pago_ajustado": pago_ajustado,
        "fecha_corte": fecha_corte,
    }


def cargar_datos_reporte(fecha_inicio, fecha_fin):
    """Carga faltas y retardos del periodo elegido."""

    return {
        "faltas": cargar_faltas(fecha_inicio, fecha_fin),
        "retardos": cargar_retardos(fecha_inicio, fecha_fin),
    }


def _fecha(valor):
    if isinstance(valor, datetime):
        valor = valor.date()
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%y")
    return str(valor or "")


def _fecha_larga(valor):
    if isinstance(valor, datetime):
        valor = valor.date()
    if isinstance(valor, date):
        return f"{valor.day} de {MESES[valor.month - 1]} de {valor.year}"
    return str(valor or "")


def _fecha_orden(valor):
    if isinstance(valor, datetime):
        return valor.date()
    return valor if isinstance(valor, date) else date.min


def _minutos_hora(valor):
    if isinstance(valor, datetime):
        valor = valor.time()
    if isinstance(valor, time):
        return valor.hour * 60 + valor.minute
    if isinstance(valor, timedelta):
        return int(valor.total_seconds() // 60)
    if isinstance(valor, str):
        for formato in ("%H:%M:%S", "%H:%M"):
            try:
                hora = datetime.strptime(valor.strip(), formato).time()
                return hora.hour * 60 + hora.minute
            except ValueError:
                pass
    return None


def _duracion_clase(registro):
    inicio = _minutos_hora(registro.get("hora_inicio"))
    fin = _minutos_hora(registro.get("hora_fin"))
    if inicio is None or fin is None:
        return "—"
    minutos = max(0, fin - inicio)
    horas, resto = divmod(minutos, 60)
    if resto == 0:
        return str(horas)
    if horas == 0:
        return f"{resto} min"
    return f"{horas} h {resto} min"


def _duracion_retardo(minutos):
    minutos = max(0, int(minutos or 0))
    horas, resto = divmod(minutos, 60)
    partes = []
    if horas:
        partes.append(f"{horas} {'hora' if horas == 1 else 'horas'}")
    if resto:
        partes.append(f"{resto} {'minuto' if resto == 1 else 'minutos'}")
    return " ".join(partes) if partes else "0 minutos"


def _programa(registro):
    carrera = str(registro.get("carrera") or "").strip().upper()
    cuatrimestre = str(registro.get("cuatrimestre") or "").strip().upper()
    cuatrimestre = ROMANOS_CUATRIMESTRE.get(cuatrimestre, cuatrimestre)
    turno = str(registro.get("turno") or "").strip().upper()
    partes = [parte for parte in (carrera, cuatrimestre) if parte]
    if "SEMI" in turno and "SEMI" not in cuatrimestre:
        partes.append("SEMI")
    return " ".join(partes) or "—"


def preparar_filas_reporte(datos):
    """Crea las filas de incidencias y de clases cubiertas."""

    incidencias = []
    for falta in datos.get("faltas", []):
        nombre = f"{falta.get('nombre', '')} {falta.get('apellido', '')}".strip()
        motivo = str(falta.get("observaciones") or "").strip()
        tipo = "Falta justificada" if falta.get("tipo") == "JUSTIFICADA" else "Falta a clases"
        observacion = f"{tipo} ({motivo})" if motivo else tipo
        incidencias.append((
            falta.get("fecha"),
            [nombre, _duracion_clase(falta), _fecha(falta.get("fecha")),
             _programa(falta), observacion],
        ))

    for retardo in datos.get("retardos", []):
        nombre = f"{retardo.get('nombre', '')} {retardo.get('apellido', '')}".strip()
        demora = _duracion_retardo(retardo.get("minutos_retardo"))
        materia = str(retardo.get("materia") or "").strip()
        observacion = f"Llegó tarde {demora} a su clase"
        if materia:
            observacion += f" de {materia}"
        observacion += "."
        incidencias.append((
            retardo.get("fecha"),
            [nombre, demora, _fecha(retardo.get("fecha")),
             _programa(retardo), observacion],
        ))

    incidencias.sort(key=lambda fila: _fecha_orden(fila[0]))

    cubiertas = []
    for falta in datos.get("faltas", []):
        suplente = str(falta.get("maestro_cubrio") or "").strip()
        if not suplente:
            continue
        nombre = f"{falta.get('nombre', '')} {falta.get('apellido', '')}".strip()
        motivo = str(falta.get("observaciones") or "").strip()
        observacion = f"El maestro {suplente} cubrió la clase."
        if motivo:
            observacion += f" {motivo}"
        cubiertas.append((
            falta.get("fecha"),
            [nombre, _duracion_clase(falta), _fecha(falta.get("fecha")),
             _programa(falta), observacion],
        ))
    cubiertas.sort(key=lambda fila: _fecha_orden(fila[0]))
    return [fila[1] for fila in incidencias], [fila[1] for fila in cubiertas]


def _texto_centrado(painter, texto, x, y, ancho, alto, font, color):
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(
        QRect(x, y, ancho, alto),
        Qt.AlignCenter | Qt.TextWordWrap,
        str(texto or ""),
    )


def generar_pdf_reporte(ruta, datos, fecha_inicio, fecha_fin):
    """Genera el reporte horizontal siguiendo la estructura del PDF de ejemplo."""

    filas_incidencias, filas_cubiertas = preparar_filas_reporte(datos)
    pdf = QPdfWriter(ruta)
    pdf.setResolution(96)
    pdf.setPageLayout(QPageLayout(
        QPageSize(QPageSize.PageSizeId.Letter),
        QPageLayout.Orientation.Landscape,
        QMarginsF(0, 0, 0, 0),
    ))

    painter = QPainter()
    if not painter.begin(pdf):
        raise OSError("No se pudo iniciar la creación del PDF.")

    ancho_pagina = pdf.width()
    alto_pagina = pdf.height()
    margen = 42
    ancho_tabla = ancho_pagina - 2 * margen
    fecha_periodo = (
        f"DEL {_fecha_larga(fecha_inicio).upper()} AL "
        f"{_fecha_larga(fecha_fin).upper()}"
    )
    numero_pagina = [1]
    logo = QPixmap(str(ruta_logo_arkos()))

    def encabezado(titulo, continuacion=False):
        painter.fillRect(0, 0, ancho_pagina, alto_pagina, QColor("white"))
        azul = QColor("#0B2D4B")
        _texto_centrado(
            painter, "CENTRO DE ESTUDIOS UNIVERSITARIOS ARKOS",
            margen, 28, ancho_tabla, 25, QFont("Arial", 12, QFont.Bold), azul,
        )
        texto_titulo = titulo + (" (CONTINUACIÓN)" if continuacion else "")
        _texto_centrado(
            painter, texto_titulo, margen, 55, ancho_tabla, 26,
            QFont("Arial", 11, QFont.Bold), QColor("#111111"),
        )
        _texto_centrado(
            painter, fecha_periodo, margen, 82, ancho_tabla, 20,
            QFont("Arial", 9, QFont.Bold), QColor("#222222"),
        )
        if not logo.isNull():
            logo_escalado = logo.scaled(
                86, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            painter.drawPixmap(margen, 20, logo_escalado)
        return 112

    def pie():
        linea = alto_pagina - 42
        painter.setPen(QPen(QColor("#A0A0A0"), 1))
        painter.drawLine(margen, linea - 12, ancho_pagina - margen, linea - 12)
        painter.setPen(QColor("#333333"))
        painter.setFont(QFont("Arial", 8))
        painter.drawText(margen, linea + 4, "Elaboró: Prefectura Arkos")
        painter.drawText(ancho_pagina - margen - 100, linea + 4, f"Hoja {numero_pagina[0]}")

    def tabla(titulo, encabezados, filas, anchos_relativos, y_inicio):
        anchos = [int(ancho_tabla * proporcion) for proporcion in anchos_relativos]
        anchos[-1] = ancho_tabla - sum(anchos[:-1])
        alto_cabecera = 34
        alto_util = alto_pagina - 72
        y = y_inicio
        tipo_linea = QPen(QColor("#222222"), 1)
        font_cabecera = QFont("Arial", 8, QFont.Bold)
        font_fila = QFont("Arial", 8, QFont.DemiBold)

        def pintar_cabecera(y_cabecera):
            x = margen
            for indice, texto in enumerate(encabezados):
                rect = QRect(x, y_cabecera, anchos[indice], alto_cabecera)
                painter.fillRect(rect, QColor("#F1F3F5"))
                painter.setPen(tipo_linea)
                painter.drawRect(rect)
                _texto_centrado(painter, texto, x + 3, y_cabecera + 2,
                                anchos[indice] - 6, alto_cabecera - 4,
                                font_cabecera, "#111111")
                x += anchos[indice]

        pintar_cabecera(y)
        y += alto_cabecera
        if not filas:
            filas = [["", "", "", "", "Sin registros en el periodo seleccionado."]]

        for datos_fila in filas:
            alturas = []
            for indice, texto in enumerate(datos_fila):
                metrics = painter.fontMetrics()
                rect_texto = metrics.boundingRect(
                    0, 0, max(20, anchos[indice] - 12), 2000,
                    Qt.TextWordWrap | Qt.AlignHCenter,
                    str(texto or ""),
                )
                alturas.append(rect_texto.height())
            alto_fila = max(26, max(alturas, default=18) + 10)

            if y + alto_fila > alto_util:
                pie()
                pdf.newPage()
                numero_pagina[0] += 1
                y = encabezado(titulo, continuacion=True)
                pintar_cabecera(y)
                y += alto_cabecera

            x = margen
            for indice, texto in enumerate(datos_fila):
                rect = QRect(x, y, anchos[indice], alto_fila)
                painter.setPen(tipo_linea)
                painter.drawRect(rect)
                _texto_centrado(
                    painter, texto, x + 4, y + 3, anchos[indice] - 8,
                    alto_fila - 6, font_fila, "#111111",
                )
                x += anchos[indice]
            y += alto_fila
        return y

    try:
        y = encabezado("REPORTE DE FALTAS Y RETARDOS")
        y = tabla(
            "REPORTE DE FALTAS Y RETARDOS",
            ("NOMBRE", "No. DE HORAS / RETRASO", "FECHA", "LIC.", "OBSERVACIÓN"),
            filas_incidencias,
            (0.25, 0.14, 0.10, 0.15, 0.36),
            y,
        )
        pie()

        pdf.newPage()
        numero_pagina[0] += 1
        y = encabezado("REPORTE DE PROFESORES QUE CUBRIERON")
        tabla(
            "REPORTE DE PROFESORES QUE CUBRIERON",
            ("NOMBRE DEL MTRO. QUE FALTÓ", "No. DE HORAS", "FECHA", "LIC.", "OBSERVACIÓN Y MTRO. QUE CUBRIÓ"),
            filas_cubiertas,
            (0.25, 0.12, 0.10, 0.15, 0.38),
            y,
        )
        pie()
    finally:
        painter.end()

    return len(filas_incidencias), len(filas_cubiertas)
