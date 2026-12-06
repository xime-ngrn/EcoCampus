"""Exportación de los registros de un periodo a Excel (RF21).

Genera un .xlsx con dos hojas:
  - «Registros»: una fila por registro (todos los rubros y estados), lista para filtrar.
  - «Periodo»: los datos del periodo y la fecha de la exportación.

Los textos que capturan los usuarios se guardan como texto aunque empiecen con «=», «+», «-» o
«@», para que Excel no los ejecute como fórmulas (inyección de fórmulas).
"""

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from io import BytesIO
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select

from ..extensions import db
from ..models import (
    AreaEdificio,
    CatRecursoResiduo,
    EvidenciaDocumental,
    HuellaCarbono,
    RegistroAmbiental,
    Usuario,
)
from .bitacora import registrar_bitacora
from .catalogos import rubro_de
from .periodos import obtener_periodo

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# Las fechas se guardan en UTC; en el Excel van en hora del centro de México.
try:
    ZONA = ZoneInfo("America/Mexico_City")
except ZoneInfoNotFoundError:  # Windows sin el paquete tzdata
    ZONA = timezone(timedelta(hours=-6))  # México ya no usa horario de verano (desde 2022)
ENCABEZADO = Font(bold=True, color="FFFFFF")
RELLENO = PatternFill("solid", fgColor="1F6F4A")

# (encabezado, ancho, formato numérico)
COLUMNAS = [
    ("Folio", 13, None),
    ("Fecha de registro", 18, "dd/mm/yyyy hh:mm"),
    ("Rubro", 13, None),
    ("Área", 28, None),
    ("Tipo de ingreso", 17, None),
    ("Cantidad", 13, "#,##0.00"),
    ("Unidad", 9, None),
    ("Emisiones (kg CO2e)", 19, "#,##0.0000"),
    ("Destino del residuo", 20, None),
    ("Estado", 11, None),
    ("Capturista", 26, None),
    ("Evidencias", 11, "0"),
    ("Observaciones", 45, None),
]


def _texto(celda, valor) -> None:
    """Escribe texto que nunca se interpreta como fórmula."""
    celda.value = valor
    if isinstance(valor, str):
        celda.data_type = "s"


def _sin_acentos(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", plano).strip("-").lower() or "periodo"


def _hora_local(valor):
    """UTC sin zona (como lo guarda la base) → hora de México sin zona (Excel no maneja zonas)."""
    if not isinstance(valor, datetime):
        return valor
    return valor.replace(tzinfo=timezone.utc).astimezone(ZONA).replace(tzinfo=None, microsecond=0)


def _tipo_ingreso(valor: str) -> str:
    return "Estimado" if str(valor).lower().startswith("estim") else "Medido"


def _filas(periodo_id: int):
    evidencias = (
        select(EvidenciaDocumental.id_registro, func.count().label("total"))
        .group_by(EvidenciaDocumental.id_registro)
        .subquery()
    )
    return db.session.execute(
        select(
            RegistroAmbiental,
            CatRecursoResiduo,
            AreaEdificio.nombre_area,
            Usuario.nombre_completo,
            HuellaCarbono.emision_kg_co2e,
            func.coalesce(evidencias.c.total, 0),
        )
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == RegistroAmbiental.id_recurso)
        .join(AreaEdificio, AreaEdificio.id_area == RegistroAmbiental.id_area)
        .join(Usuario, Usuario.id_usuario == RegistroAmbiental.id_usuario_capturista)
        .outerjoin(HuellaCarbono, HuellaCarbono.id_registro == RegistroAmbiental.id_registro)
        .outerjoin(evidencias, evidencias.c.id_registro == RegistroAmbiental.id_registro)
        .where(RegistroAmbiental.id_periodo == periodo_id)
        .order_by(RegistroAmbiental.fecha_registro, RegistroAmbiental.id_registro)
    ).all()


def exportar_registros(periodo_id: int, id_usuario: int) -> tuple[bytes, str, int]:
    """Devuelve (contenido del .xlsx, nombre de archivo, número de registros)."""
    periodo = obtener_periodo(periodo_id)  # 404 si no existe
    filas = _filas(periodo.id)

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Registros"
    for columna, (titulo, ancho, _) in enumerate(COLUMNAS, start=1):
        celda = hoja.cell(row=1, column=columna, value=titulo)
        celda.font, celda.fill = ENCABEZADO, RELLENO
        celda.alignment = Alignment(vertical="center")
        hoja.column_dimensions[get_column_letter(columna)].width = ancho

    for numero, (registro, recurso, area, capturista, emision, total_evidencias) in enumerate(
        filas, start=2
    ):
        valores = [
            registro.folio,
            _hora_local(registro.fecha_registro),
            rubro_de(recurso).capitalize(),
            area,
            _tipo_ingreso(registro.tipo_ingreso),
            float(registro.cantidad),
            registro.unidad_capturada,
            float(emision) if emision is not None else None,
            registro.destino_residuo,
            str(registro.estado_registro).capitalize(),
            capturista,
            int(total_evidencias),
            registro.observaciones,
        ]
        for columna, valor in enumerate(valores, start=1):
            celda = hoja.cell(row=numero, column=columna)
            _texto(celda, valor)
            formato = COLUMNAS[columna - 1][2]
            if formato and valor is not None:
                celda.number_format = formato
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNAS))}{max(1, len(filas) + 1)}"

    datos = libro.create_sheet("Periodo")
    resumen = [
        ("Periodo", periodo.nombre),
        ("Tipo", periodo.tipo.capitalize()),
        ("Fecha de inicio", periodo.fecha_inicio),
        ("Fecha de fin", periodo.fecha_fin),
        ("Estado", periodo.estado.capitalize()),
        ("Población total", periodo.poblacion_total),
        ("Días hábiles", periodo.dias_habiles),
        ("Registros exportados", len(filas)),
        ("Fecha de exportación", datetime.now(ZONA).replace(tzinfo=None, microsecond=0)),
    ]
    for numero, (etiqueta, valor) in enumerate(resumen, start=1):
        datos.cell(row=numero, column=1, value=etiqueta).font = Font(bold=True)
        celda = datos.cell(row=numero, column=2)
        _texto(celda, valor)
        if hasattr(valor, "year"):
            celda.number_format = "dd/mm/yyyy hh:mm" if isinstance(valor, datetime) else "dd/mm/yyyy"
            celda.alignment = Alignment(horizontal="left")
    datos.column_dimensions["A"].width = 22
    datos.column_dimensions["B"].width = 30

    salida = BytesIO()
    libro.save(salida)

    registrar_bitacora(
        id_usuario,
        "EXPORTAR",
        "periodo_registro",
        periodo.id,
        nuevo={"formato": "xlsx", "registros": len(filas)},
    )
    db.session.commit()
    return salida.getvalue(), f"registros_{_sin_acentos(periodo.nombre)}.xlsx", len(filas)
