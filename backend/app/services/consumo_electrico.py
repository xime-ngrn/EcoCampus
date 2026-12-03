"""Registro de consumo eléctrico (RF8).

Dos formas de obtener los kWh:
  - lectura    → kWh del recibo de CFE o del medidor (la evidencia es obligatoria, RF11).
  - estimacion → kWh = Σ (cantidad × potencia W × horas/día × días) / 1,000 (censo de carga).

El backend vuelve a calcular todo (no confía en lo que calculó el navegador), exige que el
periodo esté abierto (RF5), guarda el registro con su huella de carbono y, si viene, la evidencia.
Solo puede haber un registro vigente de electricidad por área y periodo.
"""

import json
import math
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select

from ..extensions import db
from ..models import AreaEdificio, HuellaCarbono, RegistroAmbiental
from . import evidencias
from .bitacora import registrar_bitacora
from .catalogos import factor_vigente, obtener_recurso, prefijo_folio
from .errores import ReglaNegocioError
from .periodos import exigir_periodo_abierto

TIPOS_INGRESO = {"lectura": "LECTURA_DIRECTA", "estimacion": "ESTIMACION_PROXY"}
TIPOS_EQUIPO = (
    "pc", "laptop", "monitor", "proyector", "led", "fluorescente",
    "minisplit", "impresora", "refrigerador", "otro",
)  # fmt: skip
# Los mismos límites que frontend/src/constants/electricidad.js
LIMITES = {
    "kwh_max": 1_000_000,
    "cantidad_max": 1000,
    "potencia_max_w": 20_000,
    "horas_max": 24,
    "equipos_max": 50,
    "observaciones_max": 500,
}
DOS_DECIMALES = Decimal("0.01")
CUATRO_DECIMALES = Decimal("0.0001")


# ------------------------------------------------------------------- utilidades
def _numero(valor) -> float | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return float(valor) if math.isfinite(valor) else None


def _entero(valor) -> int | None:
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return None


def _miles(numero) -> str:
    return f"{numero:,.0f}"


def leer_datos(texto: str | None) -> dict:
    """El campo `datos` del multipart trae el JSON del formulario."""
    try:
        datos = json.loads(texto or "")
    except ValueError:
        datos = None
    if not isinstance(datos, dict):
        raise ReglaNegocioError("El campo «datos» debe ser un objeto JSON.", 422)
    return datos


def _validar_equipo(equipo, dias_max: int) -> str | None:
    if not isinstance(equipo, dict):
        return "cada equipo debe ser un objeto"
    tipo = equipo.get("tipo")
    descripcion = equipo.get("descripcion") or ""
    if tipo not in TIPOS_EQUIPO:
        return "elige el tipo de equipo"
    if not isinstance(descripcion, str) or len(descripcion) > 100:
        return "la descripción debe tener máximo 100 caracteres"
    if tipo == "otro" and not descripcion.strip():
        return "describe el equipo"
    cantidad = _entero(equipo.get("cantidad"))
    if cantidad is None or not 1 <= cantidad <= LIMITES["cantidad_max"]:
        return f"la cantidad debe ser un número entero de 1 a {LIMITES['cantidad_max']}"
    potencia = _numero(equipo.get("potenciaW"))
    if potencia is None or not 0 < potencia <= LIMITES["potencia_max_w"]:
        return f"la potencia debe ser mayor a 0 y máximo {_miles(LIMITES['potencia_max_w'])} W"
    horas = _numero(equipo.get("horasDia"))
    if horas is None or not 0 < horas <= LIMITES["horas_max"]:
        return f"las horas por día deben ser mayores a 0 y máximo {LIMITES['horas_max']}"
    dias = _entero(equipo.get("dias"))
    if dias is None or not 1 <= dias <= dias_max:
        return f"los días deben ser un número entero de 1 a {dias_max}"
    return None


def kwh_de_equipos(equipos: list[dict]) -> float:
    return sum(e["cantidad"] * e["potenciaW"] * e["horasDia"] * e["dias"] for e in equipos) / 1000


# ------------------------------------------------------------------ caso de uso
def registrar(datos: dict, archivo, usuario) -> dict:
    """Valida, calcula y guarda. Responde lo que muestra la confirmación del frontend."""
    errores: dict[str, str] = {}

    periodo_id = _entero(datos.get("periodoId"))
    if periodo_id is None:
        raise ReglaNegocioError("Elige el periodo.", 422, {"periodoId": "Elige el periodo."})
    periodo = exigir_periodo_abierto(periodo_id)  # 404 si no existe, 409 si está cerrado
    dias_periodo = (periodo.fecha_fin - periodo.fecha_inicio).days + 1

    tipo_ingreso = datos.get("tipoIngreso")
    if tipo_ingreso not in TIPOS_INGRESO:
        errores["tipoIngreso"] = "El tipo de ingreso debe ser lectura o estimacion."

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

    kwh = None
    equipos: list[dict] = []
    if tipo_ingreso == "lectura":
        kwh = _numero(datos.get("kwh"))
        if kwh is None or not 0 < kwh <= LIMITES["kwh_max"]:
            errores["kwh"] = f"Debe ser mayor a 0 y máximo {_miles(LIMITES['kwh_max'])} kWh."
            kwh = None
    elif tipo_ingreso == "estimacion":
        crudos = datos.get("equipos")
        if not isinstance(crudos, list) or not crudos:
            errores["equipos"] = "Agrega al menos un equipo al inventario."
        elif len(crudos) > LIMITES["equipos_max"]:
            errores["equipos"] = f"El inventario admite máximo {LIMITES['equipos_max']} equipos."
        else:
            for numero, equipo in enumerate(crudos, start=1):
                problema = _validar_equipo(equipo, dias_periodo)
                if problema:
                    errores["equipos"] = f"Equipo {numero}: {problema}."
                    break
            else:
                equipos = [
                    {
                        "tipo": e["tipo"],
                        "descripcion": (e.get("descripcion") or "").strip(),
                        "cantidad": _entero(e["cantidad"]),
                        "potenciaW": _numero(e["potenciaW"]),
                        "horasDia": _numero(e["horasDia"]),
                        "dias": _entero(e["dias"]),
                    }
                    for e in crudos
                ]
                kwh = kwh_de_equipos(equipos)
                if kwh > LIMITES["kwh_max"]:
                    errores["equipos"] = (
                        f"La estimación da más de {_miles(LIMITES['kwh_max'])} kWh; revisa el inventario."
                    )
                    kwh = None

    # Evidencia (RF11): obligatoria con lectura directa, opcional con estimación
    validado = None
    tiene_archivo = archivo is not None and bool(archivo.filename)
    if tiene_archivo:
        validado, error = evidencias.revisar_archivo(archivo)
        if error:
            errores["evidencia"] = error
    elif tipo_ingreso == "lectura":
        errores["evidencia"] = "Adjunta el recibo de CFE o la foto del medidor."

    recurso = obtener_recurso("electricidad")
    cantidad = None
    fuera_de_rango = False
    if kwh is not None:
        cantidad = Decimal(str(kwh)).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)
        if cantidad <= 0:
            errores["kwh" if tipo_ingreso == "lectura" else "equipos"] = "El consumo debe ser mayor a 0 kWh."
        fuera_de_rango = not (recurso.rango_min <= cantidad <= recurso.rango_max)
        if fuera_de_rango and not observaciones:
            errores["observaciones"] = (
                "Explica por qué el consumo está fuera del rango esperado "
                f"({_miles(recurso.rango_min)} a {_miles(recurso.rango_max)} kWh)."
            )

    if errores:
        raise ReglaNegocioError("Revisa los datos del registro.", 422, errores)

    # Un solo registro vigente de electricidad por área en cada periodo; para cambiarlo se corrige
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
            f"Ya existe un registro de electricidad de «{area.nombre_area}» en «{periodo.nombre}» "
            f"(folio {duplicado}). Corrígelo desde Mis registros.",
            409,
        )

    factor = factor_vigente(recurso)
    emision = (cantidad * factor.valor_factor).quantize(CUATRO_DECIMALES, rounding=ROUND_HALF_UP)

    ruta = None
    try:
        registro = RegistroAmbiental(
            id_periodo=periodo.id,
            id_recurso=recurso.id_recurso,
            id_area=area.id_area,
            id_usuario_capturista=usuario.id_usuario,
            tipo_ingreso=TIPOS_INGRESO[tipo_ingreso],
            cantidad=cantidad,
            unidad_capturada="kWh",
            variables_actividad_proxy=(
                json.dumps({"equipos": equipos}, ensure_ascii=False) if equipos else None
            ),
            estado_registro="VIGENTE",
            observaciones=observaciones or None,
        )
        db.session.add(registro)
        db.session.flush()
        registro.folio = f"{prefijo_folio('electricidad')}-{registro.id_registro:06d}"
        db.session.add(
            HuellaCarbono(
                id_registro=registro.id_registro,
                id_periodo=periodo.id,
                id_factor=factor.id_factor,
                emision_kg_co2e=emision,
            )
        )
        evidencia = None
        if validado:
            evidencia, ruta = evidencias.guardar(registro, validado)
        db.session.flush()
        registrar_bitacora(
            usuario.id_usuario,
            "CREAR",
            "registro_ambiental",
            registro.id_registro,
            nuevo={
                "folio": registro.folio,
                "rubro": "electricidad",
                "periodo": periodo.nombre,
                "area": area.nombre_area,
                "tipoIngreso": tipo_ingreso,
                "kwh": cantidad,
                "kgCO2e": emision,
                "evidencia": evidencia.nombre_archivo if evidencia else None,
            },
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        evidencias.borrar_archivo(ruta)
        raise

    return {
        "id": registro.id_registro,
        "folio": registro.folio,
        "kwh": float(cantidad),
        "kgCO2e": float(emision),
        "validacion": "fuera_de_rango_justificado" if fuera_de_rango else "valido",
        "factor": {"valor": float(factor.valor_factor), "unidad": factor.unidad_factor},
        "evidencias": [evidencias.evidencia_a_dict(evidencia)] if evidencia else [],
    }
