"""Servicio de registro ambiental (RF7): consumo de agua por lectura directa o estimación proxy.

Guarda lo mismo que la captura eléctrica (RF8): folio AGU-000123, la huella de carbono con el
factor vigente (RF6) y el tipo de ingreso común LECTURA_DIRECTA / ESTIMACION_PROXY, que es el
que el historial (RF22) y la exportación (RF21) distinguen como medido o estimado.
"""

import json
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from sqlalchemy import func, select

from app.extensions import db
from app.models import (
    AreaEdificio,
    CatRecursoResiduo,
    HuellaCarbono,
    RegistroAmbiental,
)
from app.services import catalogos, factores_service, periodos
from app.services.bitacora import registrar_bitacora
from app.services.errores import ReglaNegocioError

# Método del formulario → tipo_ingreso guardado (el mismo que usa la captura eléctrica)
TIPOS_INGRESO = {"LECTURA_DIRECTA": "LECTURA_DIRECTA", "PROXY": "ESTIMACION_PROXY"}
CUATRO_DECIMALES = Decimal("0.0001")


def listar_recursos():
    """Obtiene los recursos disponibles desde el catálogo existente."""
    return factores_service.obtener_recursos()


def listar_areas():
    """Obtiene las áreas del edificio para el formulario de captura."""
    return catalogos.listar_areas()


def listar_periodos_abiertos():
    """Obtiene los periodos abiertos disponibles para captura."""
    registros = periodos.listar_periodos(estado="abierto")
    return [registro.to_dict() for registro in registros]


def obtener_recurso(id_recurso):
    """Obtiene y valida que el recurso seleccionado exista."""
    recurso = db.session.get(CatRecursoResiduo, id_recurso)

    if recurso is None:
        raise ReglaNegocioError("El recurso seleccionado no existe.", 404)

    return recurso


def validar_periodo_captura(periodo_id):
    """Comprueba que el periodo exista y permanezca abierto."""
    return periodos.exigir_periodo_abierto(periodo_id)


def obtener_parametros_factor(id_recurso):
    """Obtiene los parámetros del factor vigente, si existe."""
    obtener_recurso(id_recurso)
    factor = factores_service.factor_vigente(id_recurso)

    if factor is None:
        return None

    return factores_service.obtener_factor_vigente(id_recurso)

def _convertir_decimal(valor, campo):
    """Convierte un valor a Decimal y valida que sea numérico."""
    try:
        if isinstance(valor, bool):
            raise InvalidOperation
        numero = Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        raise ReglaNegocioError(
            "Revisa los datos del consumo.",
            422,
            {campo: "Debe ser un valor numérico válido."}
        )

    if not numero.is_finite():
        raise ReglaNegocioError(
            "Revisa los datos del consumo.",
            422,
            {campo: "Debe ser un valor finito."}
        )

    return numero


def calcular_consumo_agua(periodo_id, id_recurso, metodo, datos):
    """Calcula el consumo de agua mediante lectura directa o proxy."""

    periodo = validar_periodo_captura(periodo_id)
    recurso = obtener_recurso(id_recurso)

    if recurso.nombre.upper() != "AGUA":
        raise ReglaNegocioError(
            "Este registro corresponde únicamente al recurso AGUA.",
            422,
            {"recursoId": "Selecciona el recurso agua."}
        )

    factor = obtener_parametros_factor(id_recurso)

    if factor is None:
        raise ReglaNegocioError(
            "El recurso no tiene un factor vigente configurado.",
            409
        )

    parametros = factor.get("parametrosProxy") or {}
    metodo = str(metodo or "").strip().upper()
    if metodo == "ESTIMACION_PROXY":
        metodo = "PROXY"

    if metodo == "LECTURA_DIRECTA":
        inicial = _convertir_decimal(
            datos.get("lecturaInicial"), "lecturaInicial"
        )
        final = _convertir_decimal(
            datos.get("lecturaFinal"), "lecturaFinal"
        )

        if inicial < 0 or final < 0:
            raise ReglaNegocioError(
                "Las lecturas no pueden ser negativas.",
                422
            )

        if final <= inicial:
            raise ReglaNegocioError(
                "La lectura final debe ser mayor que la inicial.",
                422,
                {"lecturaFinal": "Revisa la lectura del medidor."}
            )

        cantidad = final - inicial

        variables = {
            "metodo_calculo": "LECTURA_DIRECTA",
            "lectura_inicial": float(inicial),
            "lectura_final": float(final)
        }

    elif metodo == "PROXY":
        dotacion = parametros.get("dotacion_litros_alumno_dia")

        if dotacion is None:
            raise ReglaNegocioError(
                "El factor vigente no tiene configurada la dotación para el cálculo proxy.",
                409
            )

        dotacion = _convertir_decimal(
            dotacion, "dotacion"
        )

        alumnos = periodo.poblacion_alumnos
        dias = periodo.dias_habiles

        if dotacion <= 0 or alumnos <= 0 or dias <= 0:
            raise ReglaNegocioError(
                "No hay parámetros suficientes para calcular el consumo proxy.",
                422
            )

        cantidad = (dotacion * alumnos * dias) / Decimal("1000")

        variables = {
            "metodo_calculo": "PROXY",
            "dotacion_litros_alumno_dia": float(dotacion),
            "poblacion": {
                "alumnos": alumnos
            },
            "dias_habiles": dias
        }

    else:
        raise ReglaNegocioError(
            "El método de captura no es válido.",
            422,
            {"metodo": "Selecciona lectura directa o proxy."}
        )

    if cantidad < Decimal(str(recurso.rango_min)) or cantidad > Decimal(str(recurso.rango_max)):
        raise ReglaNegocioError(
            "El consumo calculado está fuera del rango permitido para agua.",
            422,
            {
                "cantidad": (
                    f"El consumo debe estar entre {recurso.rango_min} "
                    f"y {recurso.rango_max} m³."
                )
            }
        )

    return {
        "cantidad": float(cantidad.quantize(Decimal("0.01"))),
        "unidad": recurso.unidad_medida,
        "tipoIngreso": TIPOS_INGRESO[metodo],
        "variablesActividadProxy": json.dumps(
            variables, ensure_ascii=False
        ),
        "factor": factor
    }


def _exigir_sin_duplicado(periodo_id, id_recurso, area):
    """Un solo registro vigente de agua por área y periodo (como en RF8); se corrige, no se repite."""
    existente = db.session.execute(
        select(RegistroAmbiental.id_registro, RegistroAmbiental.folio).where(
            RegistroAmbiental.id_periodo == periodo_id,
            RegistroAmbiental.id_recurso == id_recurso,
            RegistroAmbiental.id_area == area.id_area,
            func.upper(RegistroAmbiental.estado_registro) == "VIGENTE",
        )
    ).first()
    if existente is not None:
        referencia = existente.folio or f"registro {existente.id_registro}"
        raise ReglaNegocioError(
            f"Ya existe un registro de agua de «{area.nombre_area}» en este periodo "
            f"({referencia}). Corrígelo desde Mis registros.",
            409,
        )


def registrar_consumo_agua(datos, id_usuario):
    """Calcula y guarda un registro de consumo de agua con su bitácora."""

    try:
        periodo_id = int(datos.get("periodoId"))
        id_recurso = int(datos.get("recursoId"))
        id_area = int(datos.get("areaId"))
    except (TypeError, ValueError):
        raise ReglaNegocioError(
            "Selecciona un periodo, recurso y área válidos.",
            422,
            {"datos": "Faltan identificadores o no son válidos."}
        )

    if not id_usuario:
        raise ReglaNegocioError("No se identificó al usuario capturista.", 401)

    area = db.session.get(AreaEdificio, id_area)

    if area is None:
        raise ReglaNegocioError(
            "El área seleccionada no existe.",
            404,
            {"areaId": "Selecciona un área válida."}
        )

    observaciones = datos.get("observaciones")
    if observaciones is not None and not isinstance(observaciones, str):
        raise ReglaNegocioError(
            "Las observaciones deben ser texto.",
            422,
            {"observaciones": "Valor no válido."}
        )

    try:
        # Valida el periodo, recurso y calcula el consumo.
        resultado = calcular_consumo_agua(
            periodo_id,
            id_recurso,
            datos.get("metodo", ""),
            datos
        )
        _exigir_sin_duplicado(periodo_id, id_recurso, area)

        cantidad = Decimal(str(resultado["cantidad"]))
        factor = factores_service.factor_vigente(id_recurso)
        emision = (cantidad * factor.valor_factor).quantize(
            CUATRO_DECIMALES, rounding=ROUND_HALF_UP
        )

        registro = RegistroAmbiental(
            id_periodo=periodo_id,
            id_recurso=id_recurso,
            id_area=id_area,
            id_usuario_capturista=id_usuario,
            tipo_ingreso=resultado["tipoIngreso"],
            cantidad=cantidad,
            unidad_capturada=resultado["unidad"],
            variables_actividad_proxy=resultado["variablesActividadProxy"],
            estado_registro="VIGENTE",
            observaciones=observaciones.strip() if observaciones else None,
        )

        db.session.add(registro)
        db.session.flush()
        registro.folio = f"{catalogos.prefijo_folio('agua')}-{registro.id_registro:06d}"
        db.session.add(
            HuellaCarbono(
                id_registro=registro.id_registro,
                id_periodo=periodo_id,
                id_factor=factor.id_factor,
                emision_kg_co2e=emision,
            )
        )

        nuevo = {
            "id": registro.id_registro,
            "folio": registro.folio,
            "periodoId": registro.id_periodo,
            "recursoId": registro.id_recurso,
            "areaId": registro.id_area,
            "usuarioCapturistaId": registro.id_usuario_capturista,
            "tipoIngreso": registro.tipo_ingreso,
            "cantidad": float(registro.cantidad),
            "unidad": registro.unidad_capturada,
            "variablesActividadProxy": json.loads(
                registro.variables_actividad_proxy
            ),
            "estado": registro.estado_registro,
            "observaciones": registro.observaciones,
            "kgCO2e": float(emision),
        }

        registrar_bitacora(
            id_usuario=id_usuario,
            accion="CREAR",
            entidad="registro_ambiental",
            id_entidad=registro.id_registro,
            nuevo=nuevo,
            motivo="Registro de consumo de agua (RF7)",
        )

        db.session.commit()

        return nuevo

    except Exception:
        db.session.rollback()
        raise
