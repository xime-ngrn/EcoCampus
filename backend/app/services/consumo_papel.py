"""Registro de consumo de papel (RF9).

Se captura en kilogramos o en resmas, con la fuente del dato:
  - compras   → facturas o pedidos del periodo;
  - almacen   → salidas del almacén;
  - contador  → contador de impresiones de los equipos.

Las resmas se convierten a kg con el peso del factor vigente del papel (RF6, parámetro proxy
`kg_por_resma_carta`). Si el factor no lo trae, se usa el de una resma carta de 75 g/m² (2.26 kg).
Por esa conversión con un peso estándar, lo capturado en resmas cuenta como dato estimado; en kg,
como medido.

Igual que RF8, el backend vuelve a calcular todo y exige que el periodo esté abierto (RF5). Solo
puede haber un registro vigente de papel por área y periodo. La huella la calcula el listener de
RF14 y la evidencia (RF11) es opcional: factura, vale de almacén o reporte del contador.
"""

import json
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select

from ..extensions import db
from ..models import AreaEdificio, RegistroAmbiental
from . import evidencias
from .bitacora import registrar_bitacora
from .catalogos import factor_a_dict, factor_vigente, listar_areas, obtener_recurso, prefijo_folio
from .consumo_electrico import _entero, _numero
from .errores import ReglaNegocioError
from .periodos import exigir_periodo_abierto

KG_POR_RESMA_DEFECTO = Decimal("2.26")  # resma carta de 500 hojas de 75 g/m²
UNIDADES = {"kg": "LECTURA_DIRECTA", "resmas": "ESTIMACION_PROXY"}
FUENTES = {"compras": "Compras", "almacen": "Almacén", "contador": "Contador de impresiones"}
# Los mismos límites que frontend/src/constants/papel.js
LIMITES = {"kg_max": 100_000, "resmas_max": 40_000, "observaciones_max": 500}
DOS_DECIMALES = Decimal("0.01")


def kg_por_resma(factor) -> Decimal:
    """Peso de una resma según el factor vigente (RF6), o el estándar si no está configurado."""
    try:
        parametros = json.loads(factor.parametros_proxy or "{}")
        valor = Decimal(str(parametros.get("kg_por_resma_carta")))
    except (ValueError, TypeError, ArithmeticError):
        return KG_POR_RESMA_DEFECTO
    return valor if valor.is_finite() and valor > 0 else KG_POR_RESMA_DEFECTO


def catalogo_papel() -> dict:
    """Lo que necesita la captura de papel: áreas, rango esperado en kg, factor y peso por resma."""
    recurso = obtener_recurso("papel")
    factor = factor_vigente(recurso)
    return {
        "areas": listar_areas(),
        "rangoKg": {"min": float(recurso.rango_min), "max": float(recurso.rango_max)},
        "factor": factor_a_dict(factor),
        "kgPorResma": float(kg_por_resma(factor)),
    }


def _miles(numero) -> str:
    return f"{numero:,.0f}"


def registrar(datos: dict, archivo, usuario) -> dict:
    """Valida, convierte a kg y guarda. Responde lo que muestra la confirmación del frontend."""
    errores: dict[str, str] = {}

    periodo_id = _entero(datos.get("periodoId"))
    if periodo_id is None:
        raise ReglaNegocioError("Elige el periodo.", 422, {"periodoId": "Elige el periodo."})
    periodo = exigir_periodo_abierto(periodo_id)  # 404 si no existe, 409 si está cerrado

    unidad = datos.get("unidad")
    if unidad not in UNIDADES:
        errores["unidad"] = "La unidad debe ser kg o resmas."

    fuente = datos.get("fuente")
    if fuente not in FUENTES:
        errores["fuente"] = "Elige la fuente del dato: compras, almacén o contador de impresiones."

    area = None
    area_id = _entero(datos.get("areaId"))
    if area_id is None:
        errores["areaId"] = "Elige el área."
    else:
        area = db.session.get(AreaEdificio, area_id)
        if area is None:
            errores["areaId"] = "El área no existe."

    observaciones = datos.get("observaciones") or ""
    if not isinstance(observaciones, str) or len(observaciones) > LIMITES["observaciones_max"]:
        errores["observaciones"] = (
            f"Las observaciones deben tener máximo {LIMITES['observaciones_max']} caracteres."
        )
        observaciones = ""
    observaciones = observaciones.strip()

    cantidad_capturada = _numero(datos.get("cantidad"))
    maximo = LIMITES["kg_max"] if unidad == "kg" else LIMITES["resmas_max"]
    if cantidad_capturada is None or not 0 < cantidad_capturada <= maximo:
        texto_unidad = "resmas" if unidad == "resmas" else "kg"
        errores["cantidad"] = f"Debe ser mayor a 0 y máximo {_miles(maximo)} {texto_unidad}."
        cantidad_capturada = None
    elif unidad == "resmas" and not float(cantidad_capturada).is_integer():
        errores["cantidad"] = "Las resmas se capturan en números enteros."
        cantidad_capturada = None

    validado = None
    if archivo is not None and bool(archivo.filename):
        validado, error = evidencias.revisar_archivo(archivo)
        if error:
            errores["evidencia"] = error

    recurso = obtener_recurso("papel")
    factor = factor_vigente(recurso)  # sin factor vigente no hay huella: 503 antes de guardar
    peso_resma = kg_por_resma(factor)

    kg = None
    fuera_de_rango = False
    if cantidad_capturada is not None and unidad in UNIDADES:
        capturada = Decimal(str(cantidad_capturada))
        kg = (capturada * peso_resma if unidad == "resmas" else capturada).quantize(
            DOS_DECIMALES, rounding=ROUND_HALF_UP
        )
        if kg <= 0:
            errores["cantidad"] = "El consumo debe ser mayor a 0 kg."
        fuera_de_rango = not (recurso.rango_min <= kg <= recurso.rango_max)
        if fuera_de_rango and not observaciones:
            errores["observaciones"] = (
                "Explica por qué el consumo está fuera del rango esperado "
                f"({_miles(recurso.rango_min)} a {_miles(recurso.rango_max)} kg)."
            )

    if errores:
        raise ReglaNegocioError("Revisa los datos del registro.", 422, errores)

    duplicado = db.session.scalar(
        select(RegistroAmbiental.folio).where(
            RegistroAmbiental.id_periodo == periodo.id,
            RegistroAmbiental.id_recurso == recurso.id_recurso,
            RegistroAmbiental.id_area == area.id_area,
            func.upper(RegistroAmbiental.estado_registro) == "VIGENTE",
        )
    )
    if duplicado:
        raise ReglaNegocioError(
            f"Ya existe un registro de papel de «{area.nombre_area}» en «{periodo.nombre}» "
            f"(folio {duplicado}). Corrígelo desde Mis registros.",
            409,
        )

    variables = {
        "fuente": fuente,
        "unidad_captura": unidad,
        "cantidad_capturada": cantidad_capturada,
    }
    if unidad == "resmas":
        variables["kg_por_resma"] = float(peso_resma)

    ruta = None
    try:
        registro = RegistroAmbiental(
            id_periodo=periodo.id,
            id_recurso=recurso.id_recurso,
            id_area=area.id_area,
            id_usuario_capturista=usuario.id_usuario,
            tipo_ingreso=UNIDADES[unidad],
            cantidad=kg,
            unidad_capturada="kg",
            variables_actividad_proxy=json.dumps(variables, ensure_ascii=False),
            estado_registro="VIGENTE",
            observaciones=observaciones or None,
        )
        db.session.add(registro)
        db.session.flush()
        registro.folio = f"{prefijo_folio('papel')}-{registro.id_registro:06d}"
        evidencia = None
        if validado:
            evidencia, ruta = evidencias.guardar(registro, validado)
        db.session.flush()
        # La huella la calcula el listener de RF14 (services/huella.py) al guardar el registro
        emision = registro.huella.emision_kg_co2e
        registrar_bitacora(
            usuario.id_usuario,
            "CREAR",
            "registro_ambiental",
            registro.id_registro,
            nuevo={
                "folio": registro.folio,
                "rubro": "papel",
                "periodo": periodo.nombre,
                "area": area.nombre_area,
                "fuente": fuente,
                "unidad": unidad,
                "cantidadCapturada": cantidad_capturada,
                "kg": kg,
                "kgCO2e": emision,
                "evidencia": evidencia.nombre_archivo if evidencia else None,
            },
            motivo="Registro de consumo de papel (RF9)",
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        evidencias.borrar_archivo(ruta)
        raise

    return {
        "id": registro.id_registro,
        "folio": registro.folio,
        "kg": float(kg),
        "cantidadCapturada": cantidad_capturada,
        "unidad": unidad,
        "fuente": fuente,
        "kgPorResma": float(peso_resma) if unidad == "resmas" else None,
        "tipoIngreso": "estimacion" if unidad == "resmas" else "lectura",
        "kgCO2e": float(emision),
        "validacion": "fuera_de_rango_justificado" if fuera_de_rango else "valido",
        "factor": {"valor": float(factor.valor_factor), "unidad": factor.unidad_factor},
        "evidencias": [evidencias.evidencia_a_dict(evidencia)] if evidencia else [],
    }
