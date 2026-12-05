"""RF20 · Reporte ejecutivo en PDF.

Contenido: indicadores por rubro (medido / estimado, por persona y por día hábil), huella de carbono
por fuente con gráfica, tendencia de los últimos periodos, avance de metas con semáforo y las
recomendaciones prioritarias. En modo trimestral agrega la sección de indicadores PIECC-IPN
comparados contra la línea base 2025.

Se dibuja con ReportLab (Python puro, sin navegador ni dependencias del sistema), así que funciona
igual en Windows y en el contenedor de Railway.
"""

import io
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.meta import MetaReduccion
from app.models.periodo import PeriodoRegistro
from app.services.clasificacion import RUBROS, UNIDAD_RUBRO, rubro_de_recurso
from app.services.indicadores import periodos_en_rango, resumen, tendencias
from app.services.recomendaciones import recomendaciones_priorizadas

# Paleta (coherente con el frontend: verde EcoCampus)
VERDE = colors.HexColor("#1f7a4d")
VERDE_CLARO = colors.HexColor("#e8f3ec")
GRIS = colors.HexColor("#5b6670")
GRIS_LINEA = colors.HexColor("#d5dbe0")
COLOR_RUBRO = {
    "agua": colors.HexColor("#2a78b5"),
    "electricidad": colors.HexColor("#e0a100"),
    "papel": colors.HexColor("#7a5cc4"),
    "residuos": colors.HexColor("#3f9d5b"),
}
COLOR_ESTIMADO = colors.HexColor("#a9b4bd")
SEMAFORO = {
    "VERDE": colors.HexColor("#2e9e5b"),
    "AMARILLO": colors.HexColor("#e6b400"),
    "ROJO": colors.HexColor("#d14343"),
}
ETIQUETA_RUBRO = {"agua": "Agua", "electricidad": "Electricidad", "papel": "Papel", "residuos": "Residuos"}


# ---------------------------------------------------------------------------
# Utilidades de formato
# ---------------------------------------------------------------------------


def _num(valor, decimales=2):
    if valor is None:
        return "—"
    texto = f"{valor:,.{decimales}f}"
    return texto


def _pct(valor):
    return "—" if valor is None else f"{valor:,.1f} %"


def _estilos():
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle("titulo", parent=base["Title"], textColor=VERDE, fontSize=20, alignment=TA_LEFT),
        "subtitulo": ParagraphStyle("subtitulo", parent=base["Normal"], textColor=GRIS, fontSize=10, leading=14),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], textColor=VERDE, fontSize=13, spaceBefore=14),
        "normal": ParagraphStyle("normal", parent=base["Normal"], fontSize=9, leading=12),
        "pequeno": ParagraphStyle("pequeno", parent=base["Normal"], fontSize=7.5, leading=10, textColor=GRIS),
        "celda": ParagraphStyle("celda", parent=base["Normal"], fontSize=8, leading=10),
    }


def _tabla(datos, anchos, alinear_derecha_desde=1, encabezado=True):
    tabla = Table(datos, colWidths=anchos, repeatRows=1 if encabezado else 0)
    estilo = [
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, GRIS_LINEA),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ALIGN", (alinear_derecha_desde, 0), (-1, -1), "RIGHT"),
    ]
    if encabezado:
        estilo += [
            ("BACKGROUND", (0, 0), (-1, 0), VERDE),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]
    tabla.setStyle(TableStyle(estilo))
    return tabla


# ---------------------------------------------------------------------------
# Gráficas
# ---------------------------------------------------------------------------


def _grafica_pastel_huella(por_fuente):
    dibujo = Drawing(16 * cm, 6 * cm)
    datos = [(r, v) for r, v in por_fuente.items() if v and v > 0]
    if not datos:
        dibujo.add(String(8 * cm, 3 * cm, "Sin emisiones registradas", textAnchor="middle", fontName="Helvetica", fillColor=GRIS))
        return dibujo
    pastel = Pie()
    pastel.x, pastel.y, pastel.width, pastel.height = 1 * cm, 0.5 * cm, 5 * cm, 5 * cm
    pastel.data = [v for _, v in datos]
    pastel.labels = None
    pastel.slices.strokeColor = colors.white
    pastel.slices.strokeWidth = 1
    for i, (r, _) in enumerate(datos):
        pastel.slices[i].fillColor = COLOR_RUBRO[r]
    dibujo.add(pastel)

    total = sum(v for _, v in datos)
    leyenda = Legend()
    leyenda.x, leyenda.y = 7.5 * cm, 4.8 * cm
    leyenda.fontSize = 9
    leyenda.fontName = "Helvetica"
    leyenda.dy = 10
    leyenda.deltay = 14
    leyenda.alignment = "right"
    leyenda.colorNamePairs = [
        (COLOR_RUBRO[r], f"{ETIQUETA_RUBRO[r]}: {_num(v, 1)} kg CO2e ({v * 100 / total:.1f} %)") for r, v in datos
    ]
    dibujo.add(leyenda)
    return dibujo


def _grafica_barras(etiquetas, series, colores, titulo_eje, nombres=None, apiladas=False):
    dibujo = Drawing(17 * cm, 6.5 * cm)
    if not etiquetas:
        return dibujo
    barras = VerticalBarChart()
    barras.x, barras.y, barras.width, barras.height = 1.6 * cm, 1.2 * cm, 14.6 * cm, 4.6 * cm
    barras.data = [[v or 0 for v in s] for s in series]
    barras.categoryAxis.categoryNames = [e[:12] for e in etiquetas]
    barras.categoryAxis.labels.fontSize = 7
    barras.categoryAxis.labels.fontName = "Helvetica"
    barras.valueAxis.labels.fontName = "Helvetica"
    barras.categoryAxis.labels.angle = 30 if len(etiquetas) > 6 else 0
    barras.categoryAxis.labels.boxAnchor = "ne" if len(etiquetas) > 6 else "n"
    barras.valueAxis.labels.fontSize = 7
    barras.valueAxis.valueMin = 0
    barras.valueAxis.strokeColor = GRIS_LINEA
    barras.valueAxis.gridStrokeColor = GRIS_LINEA
    barras.valueAxis.visibleGrid = True
    barras.categoryAxis.strokeColor = GRIS_LINEA
    if apiladas:
        barras.categoryAxis.style = "stacked"
    for i, c in enumerate(colores):
        barras.bars[i].fillColor = c
        barras.bars[i].strokeColor = None
    dibujo.add(barras)
    dibujo.add(String(0.2 * cm, 6.1 * cm, titulo_eje, fontName="Helvetica", fontSize=7, fillColor=GRIS))
    if nombres:
        leyenda = Legend()
        leyenda.x, leyenda.y = 11 * cm, 6.4 * cm
        leyenda.fontSize = 7
        leyenda.fontName = "Helvetica"
        leyenda.columnMaximum = 1
        leyenda.alignment = "right"
        leyenda.deltax = 70
        leyenda.colorNamePairs = list(zip(colores, nombres))
        dibujo.add(leyenda)
    return dibujo


# ---------------------------------------------------------------------------
# Secciones
# ---------------------------------------------------------------------------


def _seccion_indicadores(ind, e):
    filas = [["Rubro", "Total", "Medido", "Estimado", "Por persona", "Por día hábil"]]
    for r in RUBROS:
        t = ind["totales"][r]
        u = UNIDAD_RUBRO[r]
        filas.append(
            [
                f"{ETIQUETA_RUBRO[r]} ({u})",
                _num(t["total"]),
                _num(t["medido"]),
                _num(t["estimado"]),
                _num(ind["porPersona"][r], 3),
                _num(ind["porDiaHabil"][r]),
            ]
        )
    filas.append(
        [
            "Huella de carbono (kg CO2e)",
            _num(ind["huella"]["total"]),
            "",
            "",
            _num(ind["porPersona"]["huella"], 3),
            _num(ind["porDiaHabil"]["huella"]),
        ]
    )
    tabla = _tabla(filas, [5 * cm, 2.5 * cm, 2.4 * cm, 2.4 * cm, 2.3 * cm, 2.4 * cm])
    tabla.setStyle(TableStyle([("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("BACKGROUND", (0, -1), (-1, -1), VERDE_CLARO)]))
    res = ind["residuos"]
    nota = Paragraph(
        f"Población considerada: <b>{ind['poblacion']:,}</b> personas · Días hábiles: <b>{ind['diasHabiles']}</b> · "
        f"Registros vigentes: <b>{ind['registros']:,}</b><br/>"
        f"Residuos valorizados (reutilización, reciclaje o composta): <b>{_num(res['valorizado'])} kg</b> de "
        f"{_num(res['total'])} kg → <b>{_pct(res['porcentajeValorizado'])}</b>",
        e["normal"],
    )
    return [Paragraph("1. Indicadores del periodo", e["h2"]), tabla, Spacer(1, 6), nota]


def _seccion_huella(ind, e):
    filas = [["Fuente", "kg CO2e", "% del total"]]
    total = ind["huella"]["total"] or 0
    for r in RUBROS:
        v = ind["huella"]["porFuente"][r]
        filas.append([ETIQUETA_RUBRO[r], _num(v), _pct(v * 100 / total if total else None)])
    filas.append(["Total", _num(total), "100.0 %" if total else "—"])
    tabla = _tabla(filas, [5 * cm, 3.5 * cm, 3 * cm])
    tabla.setStyle(TableStyle([("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold")]))
    return [
        KeepTogether(
            [
                Paragraph("2. Huella de carbono por fuente", e["h2"]),
                _grafica_pastel_huella(ind["huella"]["porFuente"]),
                tabla,
                Spacer(1, 4),
                Paragraph(
                    "Huella = cantidad × factor de emisión vigente en el periodo (alcance según el catálogo de factores; "
                    "electricidad con el factor del Sistema Eléctrico Nacional).",
                    e["pequeno"],
                ),
            ]
        )
    ]


def _seccion_tendencia(periodos_tendencia, e):
    if len(periodos_tendencia) < 2:
        return []
    t = tendencias(periodos_tendencia)
    et = t["etiquetas"]
    huella = _grafica_barras(et, [t["series"]["huella"]["total"]], [VERDE], "kg CO2e")
    elec = t["series"]["electricidad"]
    energia = _grafica_barras(
        et, [elec["medido"], elec["estimado"]], [COLOR_RUBRO["electricidad"], COLOR_ESTIMADO], "kWh",
        nombres=["Medido", "Estimado"], apiladas=True,
    )  # fmt: skip
    agua = t["series"]["agua"]
    agua_g = _grafica_barras(
        et, [agua["medido"], agua["estimado"]], [COLOR_RUBRO["agua"], COLOR_ESTIMADO], "m³",
        nombres=["Medido", "Estimado"], apiladas=True,
    )  # fmt: skip
    return [
        Paragraph("3. Tendencia de los últimos periodos", e["h2"]),
        KeepTogether([Paragraph("<b>Huella de carbono total</b>", e["normal"]), huella]),
        KeepTogether([Paragraph("<b>Electricidad</b> (gris = estimado con modelo proxy)", e["normal"]), energia]),
        KeepTogether([Paragraph("<b>Agua</b> (gris = estimado con modelo proxy)", e["normal"]), agua_g]),
    ]


def _seccion_metas(e):
    metas = MetaReduccion.query.filter(MetaReduccion.estado_meta == "ACTIVA").all()
    bloque = [Paragraph("4. Avance de metas de reducción", e["h2"])]
    if not metas:
        return bloque + [Paragraph("No hay metas activas registradas.", e["normal"])]
    filas = [["Rubro", "Área", "Reducción", "Base", "Objetivo", "Avance", "Semáforo"]]
    colores_semaforo = []
    for i, m in enumerate(metas, start=1):
        rubro = rubro_de_recurso(m.recurso.nombre, m.recurso.categoria_circular) if m.recurso else "—"
        filas.append(
            [
                m.recurso.nombre if m.recurso else rubro,
                m.area.nombre_area if m.area else "Todo el plantel",
                _pct(float(m.porcentaje_reduccion)),
                _num(float(m.valor_base)),
                _num(float(m.valor_objetivo)),
                _pct(float(m.porcentaje_avance)),
                (m.color_semaforo or "").capitalize(),
            ]
        )
        c = SEMAFORO.get((m.color_semaforo or "").upper())
        if c:
            colores_semaforo += [("BACKGROUND", (6, i), (6, i), c), ("TEXTCOLOR", (6, i), (6, i), colors.white)]
    tabla = _tabla(filas, [3.6 * cm, 3.4 * cm, 1.9 * cm, 2 * cm, 2 * cm, 1.9 * cm, 2 * cm], alinear_derecha_desde=2)
    tabla.setStyle(TableStyle(colores_semaforo + [("ALIGN", (6, 1), (6, -1), "CENTER")]))
    nota = Paragraph("Avance = (base - actual) / (base - objetivo) × 100 · Verde: 100 % o más · amarillo: 50 a 99 % · rojo: menos de 50 %.", e["pequeno"])
    return bloque + [tabla, Spacer(1, 4), nota]


def _seccion_recomendaciones(periodo_ref, e, limite=6):
    recs = recomendaciones_priorizadas(periodo_ref)[:limite]
    bloque = [Paragraph("5. Recomendaciones prioritarias", e["h2"])]
    if not recs:
        return bloque + [Paragraph("El catálogo de recomendaciones está vacío.", e["normal"])]
    filas = [["Rubro", "Recomendación", "Motivo"]]
    for r in recs:
        filas.append(
            [
                ETIQUETA_RUBRO.get(r["rubro"], r["rubro"]),
                Paragraph(f"<b>{r['titulo']}</b><br/>{r['descripcion']}", e["celda"]),
                Paragraph(r["motivo"] or "Buena práctica general", e["celda"]),
            ]
        )
    return bloque + [_tabla(filas, [2.4 * cm, 11.2 * cm, 3.4 * cm], alinear_derecha_desde=99)]


# ---------------------------------------------------------------------------
# PIECC-IPN (reporte trimestral)
# ---------------------------------------------------------------------------

INDICADORES_PIECC = [
    # (clave, nombre, unidad, función que extrae el valor de los indicadores, "menor es mejor")
    ("valorizado", "Meta 1 · Residuos valorizados", "%", lambda i: i["residuos"]["porcentajeValorizado"], False),
    ("residuos_pc", "Generación de residuos per cápita", "kg/persona", lambda i: i["porPersona"]["residuos"], True),
    ("energia_pc", "Consumo de electricidad per cápita", "kWh/persona", lambda i: i["porPersona"]["electricidad"], True),
    ("agua_pc", "Consumo de agua per cápita", "m³/persona", lambda i: i["porPersona"]["agua"], True),
    ("papel_pc", "Consumo de papel per cápita", "kg/persona", lambda i: i["porPersona"]["papel"], True),
    ("huella_pc", "Huella de carbono per cápita", "kg CO2e/persona", lambda i: i["porPersona"]["huella"], True),
    ("huella_total", "Huella de carbono total", "kg CO2e", lambda i: i["huella"]["total"], True),
]


def rango_trimestre(anio, trimestre):
    mes_inicio = 3 * (trimestre - 1) + 1
    inicio = date(anio, mes_inicio, 1)
    fin = date(anio + 1, 1, 1) if trimestre == 4 else date(anio, mes_inicio + 3, 1)
    return inicio, date.fromordinal(fin.toordinal() - 1)


def periodos_del_trimestre(anio, trimestre):
    inicio, fin = rango_trimestre(anio, trimestre)
    return periodos_en_rango(inicio, fin)


def indicadores_piecc(anio, trimestre, anio_base=2025):
    """Indicadores PIECC-IPN del trimestre vs. el mismo trimestre de la línea base (2025)."""
    periodos = periodos_del_trimestre(anio, trimestre)
    if not periodos:
        raise LookupError(f"No hay periodos registrados en el trimestre {trimestre} de {anio}.")
    actual = resumen(periodos)
    base_periodos = periodos_del_trimestre(anio_base, trimestre)
    base = resumen(base_periodos) if base_periodos else None

    filas = []
    for clave, nombre, unidad, extraer, menor_mejor in INDICADORES_PIECC:
        v = extraer(actual)
        b = extraer(base) if base else None
        variacion = (v - b) * 100 / b if (v is not None and b) else None
        if variacion is None:
            estado = "Sin línea base"
        elif (variacion <= 0) == menor_mejor or variacion == 0:
            estado = "Mejora"
        else:
            estado = "Empeora"
        filas.append(
            {"clave": clave, "indicador": nombre, "unidad": unidad, "valor": v, "lineaBase": b,
             "variacionPorcentaje": round(variacion, 2) if variacion is not None else None, "estado": estado}
        )  # fmt: skip
    return {
        "anio": anio,
        "trimestre": trimestre,
        "anioBase": anio_base,
        "periodos": [p.nombre_periodo for p in periodos],
        "periodosBase": [p.nombre_periodo for p in base_periodos],
        "indicadores": filas,
        "resumen": actual,
    }


def _seccion_piecc(piecc, e):
    filas = [["Indicador", "Unidad", f"T{piecc['trimestre']} {piecc['anio']}", f"Línea base {piecc['anioBase']}", "Variación", "Estado"]]
    estilos = []
    for i, f in enumerate(piecc["indicadores"], start=1):
        filas.append(
            [
                f["indicador"], f["unidad"], _num(f["valor"], 3), _num(f["lineaBase"], 3),
                _pct(f["variacionPorcentaje"]), f["estado"],
            ]
        )  # fmt: skip
        color = {"Mejora": SEMAFORO["VERDE"], "Empeora": SEMAFORO["ROJO"]}.get(f["estado"])
        if color:
            estilos.append(("TEXTCOLOR", (5, i), (5, i), color))
    tabla = _tabla(filas, [5.2 * cm, 2.6 * cm, 2.2 * cm, 2.4 * cm, 2 * cm, 2.4 * cm], alinear_derecha_desde=2)
    tabla.setStyle(TableStyle(estilos + [("FONTNAME", (5, 1), (5, -1), "Helvetica-Bold")]))
    base_txt = ", ".join(piecc["periodosBase"]) or "no hay periodos registrados de la línea base"
    return [
        Paragraph(f"Indicadores PIECC-IPN 2026-2030 · Trimestre {piecc['trimestre']} de {piecc['anio']}", e["h2"]),
        Paragraph(
            "Indicadores para el reporte trimestral en IPN-SiSustenta, comparados contra el mismo trimestre de la "
            f"línea base {piecc['anioBase']} ({base_txt}). Valores per cápita con la población promedio del trimestre.",
            e["normal"],
        ),
        Spacer(1, 6),
        tabla,
    ]


# ---------------------------------------------------------------------------
# Generación del documento
# ---------------------------------------------------------------------------


def _ahora():
    """Hora de la Ciudad de México (Railway corre en UTC). Sin tzdata en Windows, usa UTC-6."""
    try:
        return datetime.now(ZoneInfo("America/Mexico_City"))
    except ZoneInfoNotFoundError:
        return datetime.now(timezone(timedelta(hours=-6)))


def _pie_de_pagina(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(GRIS)
    canvas.drawString(2 * cm, 1.2 * cm, "EcoCampus · ESCOM-IPN · Sistema de gestión ambiental y economía circular")
    canvas.drawRightString(letter[0] - 2 * cm, 1.2 * cm, f"Página {doc.page}")
    canvas.restoreState()


def _periodos_para_tendencia(periodo_final, n=6):
    return list(
        reversed(
            PeriodoRegistro.query.filter(PeriodoRegistro.fecha_inicio <= periodo_final.fecha_inicio)
            .order_by(PeriodoRegistro.fecha_inicio.desc())
            .limit(n)
            .all()
        )
    )


def generar_pdf(periodos, titulo_periodo, piecc=None):
    """Genera el PDF y devuelve sus bytes.

    `periodos`: periodos que cubre el reporte (uno o varios, p. ej. los de un trimestre).
    `piecc`: resultado de indicadores_piecc() para incluir la sección trimestral.
    """
    e = _estilos()
    ind = resumen(periodos)
    ultimo = max(periodos, key=lambda p: p.fecha_inicio)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
        title=f"Reporte EcoCampus · {titulo_periodo}", author="EcoCampus ESCOM-IPN",
    )  # fmt: skip

    historia = [
        Paragraph("Reporte de indicadores ambientales", e["titulo"]),
        Paragraph(
            f"Escuela Superior de Cómputo (ESCOM) · Instituto Politécnico Nacional<br/>"
            f"<b>{titulo_periodo}</b> ({ind['periodos'][0]['fechaInicio']} a {max(p['fechaFin'] for p in ind['periodos'])})"
            f" · Generado el {_ahora():%d/%m/%Y %H:%M}",
            e["subtitulo"],
        ),
        Spacer(1, 8),
    ]
    if piecc:
        historia += _seccion_piecc(piecc, e)
    historia += _seccion_indicadores(ind, e)
    historia += _seccion_huella(ind, e)
    historia += _seccion_tendencia(_periodos_para_tendencia(ultimo), e)
    historia += _seccion_metas(e)
    historia += _seccion_recomendaciones(ultimo, e)

    doc.build(historia, onFirstPage=_pie_de_pagina, onLaterPages=_pie_de_pagina)
    return buffer.getvalue()
