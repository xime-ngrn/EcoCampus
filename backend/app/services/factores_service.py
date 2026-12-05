"""Factores de emisión y conversión (RF6).

Reglas:
  - Cada recurso tiene a lo más UN factor vigente. Registrar uno nuevo cierra el anterior
    (vigente_hasta = día previo) y lo deja en el historial; nunca se borra un factor.
  - La vigencia de un factor nuevo no puede ser futura ni encimarse con el historial.
  - Solo se editan factores vigentes que todavía no se usan en `huella_carbono`; si ya se
    usaron, hay que registrar uno nuevo para no alterar cálculos pasados.
  - Desactivar cierra la vigencia; reactivar crea un registro nuevo con los mismos valores.

La API recibe y entrega camelCase; los errores se lanzan como ReglaNegocioError.
"""

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select, text

from app.extensions import db
from app.models import CatRecursoResiduo, FactorEmisionConversion
from app.services.bitacora import registrar_bitacora
from app.services.errores import ReglaNegocioError

ALCANCES = ("ALCANCE_1", "ALCANCE_2", "ALCANCE_3")
ENTIDAD = "factor_emision_conversion"

try:
    _ZONA = ZoneInfo("America/Mexico_City")
except ZoneInfoNotFoundError:  # Windows sin el paquete tzdata
    _ZONA = timezone(timedelta(hours=-6))  # México ya no usa horario de verano


def hoy() -> date:
    """Fecha de hoy en México (el servidor de Railway trabaja en UTC)."""
    return datetime.now(_ZONA).date()


# ------------------------------------------------------------------ formato
def _proxy_a_objeto(texto):
    if not texto:
        return None
    try:
        return json.loads(texto)
    except ValueError:
        return None


def factor_a_dict(factor: FactorEmisionConversion, recurso: CatRecursoResiduo | None = None) -> dict:
    recurso = recurso or db.session.get(CatRecursoResiduo, factor.id_recurso)
    return {
        "id": factor.id_factor,
        "recursoId": factor.id_recurso,
        "recurso": recurso.nombre if recurso else None,
        "unidadMedida": recurso.unidad_medida if recurso else None,
        "valor": float(factor.valor_factor),
        "unidad": factor.unidad_factor,
        "alcance": factor.alcance,
        "fuente": factor.fuente_oficial,
        "vigenteDesde": factor.fecha_vigencia.isoformat(),
        "vigenteHasta": factor.vigente_hasta.isoformat() if factor.vigente_hasta else None,
        "esVigente": bool(factor.es_vigente),
        "parametrosProxy": _proxy_a_objeto(factor.parametros_proxy),
    }


def recurso_a_dict(recurso: CatRecursoResiduo) -> dict:
    return {
        "id": recurso.id_recurso,
        "nombre": recurso.nombre,
        "categoriaCircular": recurso.categoria_circular,
        "unidadMedida": recurso.unidad_medida,
        "rangoMin": float(recurso.rango_min),
        "rangoMax": float(recurso.rango_max),
    }


def _para_bitacora(factor: FactorEmisionConversion) -> dict:
    return {
        "recursoId": factor.id_recurso,
        "valor": str(factor.valor_factor),
        "unidad": factor.unidad_factor,
        "alcance": factor.alcance,
        "fuente": factor.fuente_oficial,
        "vigenteDesde": factor.fecha_vigencia,
        "vigenteHasta": factor.vigente_hasta,
        "esVigente": factor.es_vigente,
        "parametrosProxy": factor.parametros_proxy,
    }


# --------------------------------------------------------------- validación
def _validar_campos(datos: dict, *, nuevo: bool) -> dict:
    """Valida lo que se puede capturar. `nuevo` agrega recurso y fecha de vigencia, que en
    una edición no cambian. Lanza 422 con el error de cada campo."""
    if not isinstance(datos, dict):
        raise ReglaNegocioError("Envía un cuerpo JSON válido.", 400)
    errores: dict[str, str] = {}
    limpio: dict = {}

    try:
        limpio["valor"] = Decimal(str(datos.get("valor")).strip())
        if not limpio["valor"].is_finite() or limpio["valor"] <= 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        errores["valor"] = "El valor del factor debe ser un número mayor que cero."

    for campo, maximo, nombre in (("unidad", 25, "La unidad"), ("fuente", 120, "La fuente oficial")):
        valor = datos.get(campo)
        valor = valor.strip() if isinstance(valor, str) else ""
        if not valor:
            errores[campo] = f"{nombre} es obligatoria."
        elif len(valor) > maximo:
            errores[campo] = f"{nombre} admite máximo {maximo} caracteres."
        limpio[campo] = valor

    alcance = str(datos.get("alcance") or "").strip().upper()
    if alcance not in ALCANCES:
        errores["alcance"] = "El alcance debe ser ALCANCE_1, ALCANCE_2 o ALCANCE_3."
    limpio["alcance"] = alcance

    # Parámetros proxy: objeto JSON opcional (se acepta como objeto o como texto JSON)
    proxy = datos.get("parametrosProxy")
    if proxy in (None, ""):
        limpio["parametros_proxy"] = None
    else:
        try:
            if isinstance(proxy, str):
                proxy = json.loads(proxy)
            if not isinstance(proxy, dict):
                raise ValueError
            limpio["parametros_proxy"] = json.dumps(proxy, ensure_ascii=False)
        except ValueError:
            errores["parametrosProxy"] = "Los parámetros proxy deben ser un objeto JSON válido."

    if nuevo:
        recurso_id = datos.get("recursoId")
        if isinstance(recurso_id, str) and recurso_id.strip().isdigit():
            recurso_id = int(recurso_id)
        recurso = None
        if isinstance(recurso_id, int) and not isinstance(recurso_id, bool):
            recurso = db.session.get(CatRecursoResiduo, recurso_id)
        if recurso is None:
            errores["recursoId"] = "Elige un recurso existente."
        limpio["recurso"] = recurso

        try:
            limpio["fecha"] = date.fromisoformat(str(datos.get("vigenteDesde")).strip())
            if limpio["fecha"] > hoy():
                errores["vigenteDesde"] = "La fecha de vigencia no puede ser futura."
        except ValueError:
            errores["vigenteDesde"] = "Indica la fecha de vigencia (AAAA-MM-DD)."

    if errores:
        raise ReglaNegocioError("Revisa los datos del factor.", 422, errores)
    return limpio


def _obtener(id_factor: int, *, bloquear: bool = False) -> FactorEmisionConversion:
    consulta = select(FactorEmisionConversion).where(FactorEmisionConversion.id_factor == id_factor)
    if bloquear:
        consulta = consulta.with_for_update()
    factor = db.session.scalar(consulta)
    if factor is None:
        raise ReglaNegocioError("El factor no existe.", 404)
    return factor


def _factores_del_recurso(id_recurso: int, excluir: int | None = None):
    consulta = (
        select(FactorEmisionConversion)
        .where(FactorEmisionConversion.id_recurso == id_recurso)
        .with_for_update()
    )
    if excluir is not None:
        consulta = consulta.where(FactorEmisionConversion.id_factor != excluir)
    return db.session.scalars(consulta).all()


# ---------------------------------------------------------------- consultas
def obtener_recursos() -> list[dict]:
    recursos = db.session.scalars(select(CatRecursoResiduo).order_by(CatRecursoResiduo.id_recurso))
    return [recurso_a_dict(r) for r in recursos]


def obtener_factores(recurso_id=None, vigente=None) -> list[dict]:
    """Todos los factores (vigentes e historial), del recurso y del más reciente al más antiguo."""
    consulta = (
        select(FactorEmisionConversion, CatRecursoResiduo)
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == FactorEmisionConversion.id_recurso)
        .order_by(
            FactorEmisionConversion.id_recurso,
            FactorEmisionConversion.fecha_vigencia.desc(),
            FactorEmisionConversion.id_factor.desc(),
        )
    )
    if recurso_id is not None:
        consulta = consulta.where(FactorEmisionConversion.id_recurso == recurso_id)
    if vigente is not None:
        consulta = consulta.where(FactorEmisionConversion.es_vigente.is_(vigente))
    return [factor_a_dict(f, r) for f, r in db.session.execute(consulta)]


def factor_vigente(id_recurso: int) -> FactorEmisionConversion | None:
    """El factor vigente de un recurso (modelo) o None. Para otros módulos (RF7-RF10, RF14)."""
    return db.session.scalar(
        select(FactorEmisionConversion)
        .where(
            FactorEmisionConversion.id_recurso == id_recurso,
            FactorEmisionConversion.es_vigente.is_(True),
        )
        .order_by(FactorEmisionConversion.fecha_vigencia.desc())
    )


def obtener_factor_vigente(id_recurso: int) -> dict:
    recurso = db.session.get(CatRecursoResiduo, id_recurso)
    if recurso is None:
        raise ReglaNegocioError("El recurso no existe.", 404)
    factor = factor_vigente(id_recurso)
    if factor is None:
        raise ReglaNegocioError(f"«{recurso.nombre}» no tiene un factor vigente.", 404)
    return {**factor_a_dict(factor, recurso), "recursoDetalle": recurso_a_dict(recurso)}


# ---------------------------------------------------------------- escritura
def registrar_factor(datos: dict, id_usuario: int) -> dict:
    """Registra un factor nuevo y deja el anterior en el historial."""
    limpio = _validar_campos(datos, nuevo=True)
    recurso, fecha = limpio["recurso"], limpio["fecha"]

    try:
        factores = _factores_del_recurso(recurso.id_recurso)
        activos = [f for f in factores if f.es_vigente]
        if len(activos) > 1:
            raise ReglaNegocioError(
                f"«{recurso.nombre}» tiene más de un factor vigente; hay que revisar sus registros.",
                409,
            )

        # La nueva vigencia no puede encimarse con el historial
        for factor in factores:
            if not factor.es_vigente and (factor.vigente_hasta is None or factor.vigente_hasta >= fecha):
                raise ReglaNegocioError(
                    "La fecha de vigencia se encima con otro factor del historial.",
                    409,
                    {"vigenteDesde": "Se encima con el historial de este recurso."},
                )

        anterior = activos[0] if activos else None
        if anterior:
            if fecha <= anterior.fecha_vigencia:
                mensaje = (
                    "Debe ser posterior al inicio del factor vigente "
                    f"({anterior.fecha_vigencia.isoformat()})."
                )
                raise ReglaNegocioError(mensaje, 422, {"vigenteDesde": mensaje})
            anterior.es_vigente = False
            anterior.vigente_hasta = fecha - timedelta(days=1)

        nuevo = FactorEmisionConversion(
            id_recurso=recurso.id_recurso,
            valor_factor=limpio["valor"],
            unidad_factor=limpio["unidad"],
            alcance=limpio["alcance"],
            fuente_oficial=limpio["fuente"],
            fecha_vigencia=fecha,
            vigente_hasta=None,
            es_vigente=True,
            parametros_proxy=limpio["parametros_proxy"],
        )
        db.session.add(nuevo)
        db.session.flush()
        registrar_bitacora(
            id_usuario,
            "CREAR",
            ENTIDAD,
            nuevo.id_factor,
            anterior={"factorAnterior": anterior.id_factor} if anterior else None,
            nuevo=_para_bitacora(nuevo),
            motivo="Registro de un nuevo factor de emisión.",
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return factor_a_dict(nuevo, recurso)


def editar_factor(id_factor: int, datos: dict, id_usuario: int) -> dict:
    """Edita valor, unidad, alcance, fuente y parámetros proxy (no el recurso ni la vigencia)."""
    limpio = _validar_campos(datos, nuevo=False)
    try:
        factor = _obtener(id_factor, bloquear=True)
        if not factor.es_vigente:
            raise ReglaNegocioError(
                "Solo se editan factores vigentes; los del historial se conservan como están.", 409
            )
        usado = db.session.execute(
            text("SELECT 1 FROM huella_carbono WHERE id_factor = :id LIMIT 1"), {"id": id_factor}
        ).first()
        if usado:
            raise ReglaNegocioError(
                "Este factor ya se usó en cálculos de huella de carbono. Registra un factor nuevo "
                "para conservar el historial.",
                409,
            )

        antes = _para_bitacora(factor)
        factor.valor_factor = limpio["valor"]
        factor.unidad_factor = limpio["unidad"]
        factor.alcance = limpio["alcance"]
        factor.fuente_oficial = limpio["fuente"]
        factor.parametros_proxy = limpio["parametros_proxy"]
        registrar_bitacora(
            id_usuario,
            "MODIFICAR",
            ENTIDAD,
            factor.id_factor,
            anterior=antes,
            nuevo=_para_bitacora(factor),
            motivo="Modificación de un factor de emisión.",
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return factor_a_dict(factor)


def desactivar_factor(id_factor: int, id_usuario: int) -> dict:
    """Cierra la vigencia de un factor sin borrarlo."""
    try:
        factor = _obtener(id_factor, bloquear=True)
        if not factor.es_vigente:
            raise ReglaNegocioError("El factor ya está desactivado.", 409)
        fecha = hoy()
        if fecha < factor.fecha_vigencia:
            raise ReglaNegocioError("No se puede desactivar un factor antes de que entre en vigor.", 409)

        antes = _para_bitacora(factor)
        factor.es_vigente = False
        # Su último día de vigencia es ayer (u hoy, si empezó hoy)
        factor.vigente_hasta = fecha - timedelta(days=1) if fecha > factor.fecha_vigencia else fecha
        registrar_bitacora(
            id_usuario,
            "DESACTIVAR",
            ENTIDAD,
            factor.id_factor,
            anterior=antes,
            nuevo=_para_bitacora(factor),
            motivo="Desactivación de un factor de emisión.",
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return factor_a_dict(factor)


def reactivar_factor(id_factor: int, id_usuario: int) -> dict:
    """Crea un factor vigente nuevo con los valores de uno desactivado (el original queda igual)."""
    try:
        anterior = _obtener(id_factor, bloquear=True)
        if anterior.es_vigente:
            raise ReglaNegocioError("El factor ya está vigente.", 409)
        fecha = hoy()
        if anterior.fecha_vigencia >= fecha:
            raise ReglaNegocioError("Este factor no se puede reactivar hoy: empezó hoy o después.", 409)

        for otro in _factores_del_recurso(anterior.id_recurso, excluir=id_factor):
            if otro.es_vigente:
                raise ReglaNegocioError("Ya existe un factor vigente para este recurso.", 409)
            if otro.vigente_hasta is None or otro.vigente_hasta >= fecha:
                raise ReglaNegocioError("La reactivación se encima con otro factor del historial.", 409)

        if anterior.vigente_hasta is None or anterior.vigente_hasta >= fecha:
            anterior.vigente_hasta = fecha - timedelta(days=1)

        nuevo = FactorEmisionConversion(
            id_recurso=anterior.id_recurso,
            valor_factor=anterior.valor_factor,
            unidad_factor=anterior.unidad_factor,
            alcance=anterior.alcance,
            fuente_oficial=anterior.fuente_oficial,
            fecha_vigencia=fecha,
            vigente_hasta=None,
            es_vigente=True,
            parametros_proxy=anterior.parametros_proxy,
        )
        db.session.add(nuevo)
        db.session.flush()
        registrar_bitacora(
            id_usuario,
            "REACTIVAR",
            ENTIDAD,
            nuevo.id_factor,
            anterior={"factorOrigen": anterior.id_factor},
            nuevo=_para_bitacora(nuevo),
            motivo="Reactivación mediante un nuevo registro histórico.",
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return {**factor_a_dict(nuevo), "factorOrigenId": anterior.id_factor}
