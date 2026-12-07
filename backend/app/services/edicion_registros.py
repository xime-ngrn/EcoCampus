"""RF13 · Consultar, corregir y eliminar registros ambientales.

  - listar(...)    GET /api/registros: los registros VIGENTES con su huella, su validación (RF12) y
                   cuántas evidencias tienen. El administrador ve todos; el capturista, solo los
                   que capturó («Mis registros»).
  - corregir(...)  PUT /api/registros/<id>: cambia la cantidad y las observaciones con las mismas
                   reglas de RF12 que la captura: número positivo y dentro del rango de RF6; fuera
                   del rango solo con observaciones que lo justifiquen.
  - eliminar(...)  DELETE /api/registros/<id>: baja lógica (estado ELIMINADO). El registro deja de
                   contar en indicadores, huella, metas y reportes, pero sigue en el historial
                   (RF22) y en la bitácora. Al quedar fuera, se puede volver a capturar.

Las tres reglas comunes: solo en periodos abiertos (RF5); el administrador puede con cualquier
registro y el capturista solo con los suyos. La huella (RF14) y el avance de las metas (RF18) se
recalculan solos: sus listeners ven el registro modificado al hacer commit.
"""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select

from ..extensions import db
from ..models import (
    AreaEdificio,
    CatRecursoResiduo,
    EvidenciaDocumental,
    HuellaCarbono,
    Periodo,
    RegistroAmbiental,
    Usuario,
)
from . import validacion
from .bitacora import registrar_bitacora
from .catalogos import ids_del_rubro, rubro_de
from .clasificacion import es_estimado
from .errores import ReglaNegocioError
from .periodos import exigir_periodo_abierto, obtener_periodo
from .rbac_middleware import ADMIN
from .residuos import _CATEGORIA_DE_RECURSO, CATEGORIAS, DESTINOS

VIGENTE = "VIGENTE"
ELIMINADO = "ELIMINADO"
RUBROS = ("agua", "electricidad", "papel", "residuos")
OBSERVACIONES_MAX = 500
DOS_DECIMALES = Decimal("0.01")
FUERA_DE_RANGO = "fuera_de_rango"  # registros viejos fuera del rango y sin justificar


# ------------------------------------------------------------------ utilidades
def _entero(valor, nombre: str) -> int | None:
    if valor in (None, ""):
        return None
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        numero = 0
    if numero < 1:
        raise ReglaNegocioError(f"«{nombre}» debe ser un entero mayor a 0.", 422)
    return numero


def _rol(usuario) -> str:
    return (usuario.rol.nombre_rol if usuario.rol else "").lower()


def _estado_validacion(recurso, cantidad, observaciones) -> str:
    """La validación de RF12 no se guarda: se vuelve a calcular con el rango vigente de RF6."""
    estado, motivo = validacion.revisar_rango(recurso, cantidad, observaciones)
    return FUERA_DE_RANGO if motivo else estado


def _etiqueta_recurso(recurso) -> str:
    clave = _CATEGORIA_DE_RECURSO.get(recurso.nombre)
    if clave:
        return CATEGORIAS[clave]["etiqueta"]
    return recurso.nombre.capitalize()


def _a_dict(registro, recurso, periodo, area, capturista, emision, evidencias: int) -> dict:
    cantidad = Decimal(str(registro.cantidad))
    return {
        "id": registro.id_registro,
        "folio": registro.folio,
        "tipo": rubro_de(recurso),
        "recurso": _etiqueta_recurso(recurso),
        "destino": DESTINOS.get(registro.destino_residuo) if registro.destino_residuo else None,
        "tipoIngreso": "estimado" if es_estimado(registro.tipo_ingreso) else "medido",
        "periodo": {"id": periodo.id, "nombre": periodo.nombre, "abierto": periodo.esta_abierto},
        "area": {"id": area.id_area, "nombre": area.nombre_area},
        "cantidad": float(cantidad),
        "unidad": validacion.unidad_legible(registro.unidad_capturada),
        "kgCO2e": float(emision) if emision is not None else None,
        "validacion": _estado_validacion(recurso, cantidad, registro.observaciones),
        "rango": {"min": float(recurso.rango_min), "max": float(recurso.rango_max)},
        "observaciones": registro.observaciones or "",
        "capturista": {"id": capturista.id_usuario, "nombre": capturista.nombre_completo},
        "evidencias": int(evidencias or 0),
        "fechaRegistro": registro.fecha_registro.isoformat() if registro.fecha_registro else None,
    }


def _consulta():
    evidencias = (
        select(EvidenciaDocumental.id_registro, func.count().label("total"))
        .group_by(EvidenciaDocumental.id_registro)
        .subquery()
    )
    return (
        select(
            RegistroAmbiental,
            CatRecursoResiduo,
            Periodo,
            AreaEdificio,
            Usuario,
            HuellaCarbono.emision_kg_co2e,
            func.coalesce(evidencias.c.total, 0),
        )
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == RegistroAmbiental.id_recurso)
        .join(Periodo, Periodo.id == RegistroAmbiental.id_periodo)
        .join(AreaEdificio, AreaEdificio.id_area == RegistroAmbiental.id_area)
        .join(Usuario, Usuario.id_usuario == RegistroAmbiental.id_usuario_capturista)
        .outerjoin(HuellaCarbono, HuellaCarbono.id_registro == RegistroAmbiental.id_registro)
        .outerjoin(evidencias, evidencias.c.id_registro == RegistroAmbiental.id_registro)
        .where(func.upper(RegistroAmbiental.estado_registro) == VIGENTE)
    )


def _uno(registro_id: int) -> dict:
    fila = db.session.execute(
        _consulta().where(RegistroAmbiental.id_registro == registro_id)
    ).first()
    return _a_dict(*fila)


def _registro_editable(registro_id: int, usuario) -> RegistroAmbiental:
    """El registro si existe, está vigente, su periodo sigue abierto y el usuario puede tocarlo."""
    registro = db.session.get(RegistroAmbiental, registro_id)
    if registro is None or str(registro.estado_registro).upper() != VIGENTE:
        raise ReglaNegocioError("El registro no existe o ya fue eliminado.", 404)
    if _rol(usuario) != ADMIN and registro.id_usuario_capturista != usuario.id_usuario:
        raise ReglaNegocioError("Solo puedes corregir o eliminar los registros que capturaste.", 403)
    exigir_periodo_abierto(registro.id_periodo)  # 409 si el periodo ya se cerró
    return registro


# ------------------------------------------------------------------ API del módulo
def listar(filtros, usuario) -> list[dict]:
    """GET /api/registros?tipo=&periodoId=&capturistaId= (el capturista solo ve los suyos)."""
    consulta = _consulta()

    tipo = (filtros.get("tipo") or "").strip().lower()
    if tipo:
        if tipo not in RUBROS:
            raise ReglaNegocioError(f"El tipo debe ser uno de: {', '.join(RUBROS)}.", 422)
        consulta = consulta.where(RegistroAmbiental.id_recurso.in_(ids_del_rubro(tipo) or [0]))

    periodo_id = _entero(filtros.get("periodoId"), "periodoId")
    if periodo_id is not None:
        obtener_periodo(periodo_id)  # 404 si no existe
        consulta = consulta.where(RegistroAmbiental.id_periodo == periodo_id)

    if _rol(usuario) == ADMIN:
        capturista_id = _entero(filtros.get("capturistaId"), "capturistaId")
    else:
        capturista_id = usuario.id_usuario
    if capturista_id is not None:
        consulta = consulta.where(RegistroAmbiental.id_usuario_capturista == capturista_id)

    consulta = consulta.order_by(Periodo.fecha_inicio.desc(), RegistroAmbiental.id_registro.desc())
    return [_a_dict(*fila) for fila in db.session.execute(consulta)]


def corregir(registro_id: int, datos: dict, usuario) -> dict:
    """PUT /api/registros/<id> con { cantidad, observaciones? } (cantidad en la unidad del registro)."""
    registro = _registro_editable(registro_id, usuario)
    recurso = db.session.get(CatRecursoResiduo, registro.id_recurso)
    errores: dict[str, str] = {}

    observaciones = registro.observaciones or ""
    if "observaciones" in datos:
        observaciones = datos.get("observaciones") or ""
        if not isinstance(observaciones, str) or len(observaciones) > OBSERVACIONES_MAX:
            errores["observaciones"] = (
                f"Las observaciones deben tener máximo {OBSERVACIONES_MAX} caracteres."
            )
            observaciones = ""
        observaciones = observaciones.strip()

    # RF12, igual que en la captura: número positivo (con 2 decimales, como la columna) y dentro
    # del rango de RF6; fuera del rango solo con observaciones
    cantidad, motivo = validacion.revisar_cantidad(datos.get("cantidad"))
    if not motivo:
        cantidad = cantidad.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)
        if cantidad <= 0:
            motivo = "La cantidad debe ser mayor que 0."
    estado = validacion.VALIDO
    if motivo:
        errores["cantidad"] = motivo
    elif "observaciones" not in errores:
        estado, motivo = validacion.revisar_rango(
            recurso, cantidad, observaciones, registro.unidad_capturada
        )
        if motivo:
            errores["observaciones"] = motivo
    if errores:
        raise ReglaNegocioError("Revisa los datos del registro.", 422, errores)

    anterior_cantidad = Decimal(str(registro.cantidad))
    anterior_obs = registro.observaciones or ""
    if cantidad == anterior_cantidad and observaciones == anterior_obs:
        return _uno(registro.id_registro)  # nada que corregir

    anterior_emision = registro.huella.emision_kg_co2e if registro.huella else None
    try:
        registro.cantidad = cantidad
        registro.observaciones = observaciones or None
        db.session.flush()  # el listener de RF14 recalcula la huella aquí
        nueva_emision = registro.huella.emision_kg_co2e if registro.huella else None
        registrar_bitacora(
            usuario.id_usuario,
            "MODIFICAR",
            "registro_ambiental",
            registro.id_registro,
            anterior={
                "folio": registro.folio,
                "cantidad": anterior_cantidad,
                "observaciones": anterior_obs,
                "kgCO2e": anterior_emision,
            },
            nuevo={
                "folio": registro.folio,
                "cantidad": cantidad,
                "observaciones": observaciones,
                "kgCO2e": nueva_emision,
                "validacion": estado,
            },
            motivo="Corrección de registro (RF13)",
        )
        db.session.commit()  # el listener de RF18 recalcula las metas del periodo
    except Exception:
        db.session.rollback()
        raise
    return _uno(registro.id_registro)


def eliminar(registro_id: int, usuario) -> dict:
    """DELETE /api/registros/<id>: baja lógica; el registro queda en el historial."""
    registro = _registro_editable(registro_id, usuario)
    emision = registro.huella.emision_kg_co2e if registro.huella else None
    try:
        registro.estado_registro = ELIMINADO  # el listener de RF14 borra su huella
        registrar_bitacora(
            usuario.id_usuario,
            "ELIMINAR",
            "registro_ambiental",
            registro.id_registro,
            anterior={
                "folio": registro.folio,
                "estado": VIGENTE,
                "cantidad": registro.cantidad,
                "kgCO2e": emision,
            },
            nuevo={"folio": registro.folio, "estado": ELIMINADO},
            motivo="Eliminación de registro (RF13)",
        )
        db.session.commit()  # el listener de RF18 recalcula las metas del periodo
    except Exception:
        db.session.rollback()
        raise
    return {"id": registro.id_registro, "folio": registro.folio, "estado": ELIMINADO.lower()}
