"""RF21 · Exportar los registros de un periodo a CSV.

El archivo se genera fila por fila (streaming) para no cargar todo en memoria, en UTF-8 con BOM
para que Excel muestre bien acentos y "m³".
"""

import csv
import io

from app.extensions import db
from app.models import (
    AreaEdificio,
    CatRecursoResiduo,
    FactorEmisionConversion,
    HuellaCarbono,
    Periodo,
    RegistroAmbiental,
    Usuario,
)
from app.services.clasificacion import es_estimado, es_valorizado, rubro_de_recurso

ENCABEZADOS = [
    "id_registro", "folio", "periodo", "fecha_inicio_periodo", "fecha_fin_periodo",
    "rubro", "recurso", "categoria_circular", "area", "tipo_ingreso", "medido_o_estimado",
    "cantidad", "unidad_capturada", "destino_residuo", "valorizado",
    "emision_kg_co2e", "factor_valor", "factor_unidad", "factor_fuente",
    "estado_registro", "capturista", "fecha_registro", "observaciones",
]  # fmt: skip


def _consulta(id_periodo, incluir_no_vigentes=False):
    consulta = (
        db.session.query(
            RegistroAmbiental, Periodo, CatRecursoResiduo, AreaEdificio,
            Usuario.nombre_completo, HuellaCarbono.emision_kg_co2e,
            FactorEmisionConversion.valor_factor, FactorEmisionConversion.unidad_factor,
            FactorEmisionConversion.fuente_oficial,
        )
        .join(Periodo, Periodo.id == RegistroAmbiental.id_periodo)
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == RegistroAmbiental.id_recurso)
        .join(AreaEdificio, AreaEdificio.id_area == RegistroAmbiental.id_area)
        .outerjoin(Usuario, Usuario.id_usuario == RegistroAmbiental.id_usuario_capturista)
        .outerjoin(HuellaCarbono, HuellaCarbono.id_registro == RegistroAmbiental.id_registro)
        .outerjoin(FactorEmisionConversion, FactorEmisionConversion.id_factor == HuellaCarbono.id_factor)
        .filter(RegistroAmbiental.id_periodo == id_periodo)
    )
    if not incluir_no_vigentes:
        consulta = consulta.filter(RegistroAmbiental.estado_registro == "VIGENTE")
    return consulta.order_by(RegistroAmbiental.id_registro)


def _texto(valor):
    """Texto que escribió un usuario: si empieza como fórmula (=, +, -, @) se antepone ' para que
    Excel lo muestre como texto y no lo ejecute (inyección de fórmulas en CSV)."""
    texto = "" if valor is None else str(valor)
    return "'" + texto if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


def _fila(reg, per, rec, area, capturista, emision, f_valor, f_unidad, f_fuente):
    rubro = rubro_de_recurso(rec.nombre, rec.categoria_circular)
    return [
        reg.id_registro, reg.folio or "", _texto(per.nombre), per.fecha_inicio.isoformat(),
        per.fecha_fin.isoformat(), rubro, _texto(rec.nombre), _texto(rec.categoria_circular),
        _texto(area.nombre_area),
        reg.tipo_ingreso, "estimado" if es_estimado(reg.tipo_ingreso) else "medido",
        f"{float(reg.cantidad):.2f}", reg.unidad_capturada, _texto(reg.destino_residuo),
        ("si" if es_valorizado(reg.destino_residuo) else "no") if rubro == "residuos" else "",
        f"{float(emision):.4f}" if emision is not None else "",
        f"{float(f_valor):g}" if f_valor is not None else "", f_unidad or "", _texto(f_fuente),
        reg.estado_registro, _texto(capturista),
        reg.fecha_registro.isoformat(sep=" ", timespec="seconds") if reg.fecha_registro else "",
        _texto(reg.observaciones),
    ]  # fmt: skip


def generar_csv(id_periodo, incluir_no_vigentes=False):
    """Generador de líneas CSV (para Response en streaming)."""
    buffer = io.StringIO()
    escritor = csv.writer(buffer)

    def vaciar():
        dato = buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        return dato

    yield "﻿"  # BOM para Excel
    escritor.writerow(ENCABEZADOS)
    yield vaciar()
    for fila in _consulta(id_periodo, incluir_no_vigentes).yield_per(500):
        escritor.writerow(_fila(*fila))
        yield vaciar()


def nombre_archivo(periodo):
    seguro = "".join(c if c.isalnum() or c in "-_" else "_" for c in periodo.nombre)
    return f"ecocampus_registros_{seguro}.csv"
