"""RF14 · Cálculo de la huella de carbono.

    emisión (kg CO2e) = cantidad capturada × factor de emisión vigente (convertido a kg CO2e/unidad)

Se recalcula SOLO, sin que los demás módulos tengan que llamar nada:
  - al guardar un registro nuevo        → se crea su fila en huella_carbono
  - al modificar un registro            → se actualiza su emisión (y factor, si cambió el periodo)
  - al eliminar un registro             → su huella se borra (cascade / ON DELETE CASCADE)
  - si el registro deja de estar VIGENTE (baja lógica) → su huella se borra

Esto funciona con un listener `before_flush` de SQLAlchemy: cada vez que cualquier módulo hace
`db.session.commit()` con registros nuevos o modificados, aquí se calcula su huella.

Cuando el administrador cambia un factor de emisión (RF6), se puede recalcular un periodo
completo con `recalcular_huella(id_periodo)` o con POST /api/huella/recalcular.
"""

from sqlalchemy import event, func, or_
from sqlalchemy.orm import Session

from app.extensions import db
from app.models.factor import FactorEmisionConversion
from app.models.huella import HuellaCarbono
from app.models.periodo import PeriodoRegistro
from app.models.recurso import CatRecursoResiduo
from app.models.registro import RegistroAmbiental
from app.services.clasificacion import factor_kg_co2e_por_unidad, rubro_de_recurso

ESTADO_VIGENTE = "VIGENTE"


def obtener_factor_vigente(session, id_recurso, periodo=None):
    """Factor que estaba vigente durante el periodo del registro.

    Se busca por fechas (fecha_vigencia / vigente_hasta) para respetar el historial de factores:
    un registro de 2025 se calcula con el factor de 2025 aunque hoy haya uno nuevo. Si ningún
    factor cubre esas fechas, se usa el último marcado como `es_vigente`.
    """
    consulta = session.query(FactorEmisionConversion).filter(FactorEmisionConversion.id_recurso == id_recurso)

    if periodo is not None:
        inicio, fin = periodo.fecha_inicio, periodo.fecha_fin
        por_fechas = (
            consulta.filter(
                FactorEmisionConversion.fecha_vigencia <= fin,
                or_(
                    FactorEmisionConversion.vigente_hasta.is_(None),
                    FactorEmisionConversion.vigente_hasta >= inicio,
                ),
            )
            .order_by(FactorEmisionConversion.fecha_vigencia.desc(), FactorEmisionConversion.id_factor.desc())
            .first()
        )
        if por_fechas:
            return por_fechas

    return (
        consulta.filter(FactorEmisionConversion.es_vigente.is_(True))
        .order_by(FactorEmisionConversion.fecha_vigencia.desc(), FactorEmisionConversion.id_factor.desc())
        .first()
    )


def calcular_emision(cantidad, factor, unidad_capturada):
    """kg CO2e de una cantidad capturada con un factor dado (redondeado a 4 decimales, como la BD)."""
    por_unidad = factor_kg_co2e_por_unidad(factor.valor_factor, factor.unidad_factor, unidad_capturada)
    return round(float(cantidad) * por_unidad, 4)


def sincronizar_huella(session, registro):
    """Crea, actualiza o borra la huella de un registro. Devuelve la HuellaCarbono o None."""
    if registro.estado_registro and registro.estado_registro.upper() != ESTADO_VIGENTE:
        if registro.huella is not None:
            registro.huella = None  # delete-orphan la elimina
        return None

    periodo = registro.periodo or session.get(PeriodoRegistro, registro.id_periodo)
    factor = obtener_factor_vigente(session, registro.id_recurso, periodo)
    if factor is None:
        # Sin factor configurado (p. ej. un residuo sin factor): no hay emisión que reportar
        if registro.huella is not None:
            registro.huella = None
        return None

    emision = calcular_emision(registro.cantidad, factor, registro.unidad_capturada)
    huella = registro.huella
    if huella is None:
        huella = HuellaCarbono()
        registro.huella = huella
    huella.id_periodo = registro.id_periodo
    huella.id_factor = factor.id_factor
    huella.emision_kg_co2e = emision
    huella.fecha_calculo = func.now()
    return huella


@event.listens_for(Session, "before_flush")
def _recalcular_al_guardar(session, flush_context, instances):
    pendientes = [
        obj
        for obj in list(session.new) + list(session.dirty)
        if isinstance(obj, RegistroAmbiental) and obj not in session.deleted
    ]
    if not pendientes:
        return
    with session.no_autoflush:
        for registro in pendientes:
            if registro in session.dirty and not session.is_modified(registro, include_collections=False):
                continue
            sincronizar_huella(session, registro)


def recalcular_huella(id_periodo=None):
    """Recalcula la huella de todos los registros (o de un periodo). Devuelve cuántos se procesaron."""
    consulta = db.session.query(RegistroAmbiental)
    if id_periodo is not None:
        consulta = consulta.filter(RegistroAmbiental.id_periodo == id_periodo)
    total = 0
    with db.session.no_autoflush:
        for registro in consulta.yield_per(500):
            sincronizar_huella(db.session, registro)
            total += 1
    db.session.commit()
    return total


# ---------------------------------------------------------------------------
# Consultas agregadas de huella (por fuente, por periodo, total)
# ---------------------------------------------------------------------------


def huella_por_fuente(ids_periodo, id_area=None):
    """{rubro: kg CO2e} + total para uno o varios periodos, con una sola consulta agrupada."""
    consulta = (
        db.session.query(
            CatRecursoResiduo.nombre,
            CatRecursoResiduo.categoria_circular,
            func.coalesce(func.sum(HuellaCarbono.emision_kg_co2e), 0),
        )
        .join(RegistroAmbiental, RegistroAmbiental.id_registro == HuellaCarbono.id_registro)
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == RegistroAmbiental.id_recurso)
        .filter(HuellaCarbono.id_periodo.in_(ids_periodo))
        .filter(RegistroAmbiental.estado_registro == ESTADO_VIGENTE)
    )
    if id_area is not None:
        consulta = consulta.filter(RegistroAmbiental.id_area == id_area)
    consulta = consulta.group_by(CatRecursoResiduo.nombre, CatRecursoResiduo.categoria_circular)

    por_fuente = {"agua": 0.0, "electricidad": 0.0, "papel": 0.0, "residuos": 0.0}
    for nombre, categoria, emision in consulta:
        por_fuente[rubro_de_recurso(nombre, categoria)] += float(emision)
    por_fuente = {k: round(v, 2) for k, v in por_fuente.items()}
    return {"porFuente": por_fuente, "total": round(sum(por_fuente.values()), 2)}

