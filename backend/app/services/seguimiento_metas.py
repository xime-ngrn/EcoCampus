"""RF18 · Dar seguimiento a las metas de reducción: avance y semáforo.

    Avance = (base − actual) / (base − objetivo) × 100
    Semáforo: verde ≥ 100 %, amarillo 50–99 %, rojo < 50 %

`actual` es el consumo vigente del rubro (y área) en el periodo objetivo, sumado igual que el valor
base de RF17 (metas.consumo_del_periodo). Si el periodo objetivo todavía no tiene registros, la
meta queda «sin datos»: avance 0 % y rojo (con actual = 0 la fórmula daría un avance enorme y la
pintaría de verde sin que nadie haya capturado nada).

El avance y el semáforo se GUARDAN en meta_reduccion porque el PDF (RF20) y las recomendaciones
(RF19) los leen de ahí. Se recalculan:
  - al crear la meta y al consultarlas (GET /api/metas);
  - con un listener, cada vez que se guarda, corrige o anula un registro del periodo base u
    objetivo de alguna meta. Si cambia el consumo del periodo base (una corrección de RF13), también
    se actualizan el valor base y el valor objetivo;
  - a mano con `flask recalcular-metas` (p. ej. para metas creadas antes de RF18).
"""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import event, inspect, or_, select
from sqlalchemy.orm import Session

from ..extensions import db
from ..models import MetaReduccion, RegistroAmbiental

VERDE, AMARILLO, ROJO = "VERDE", "AMARILLO", "ROJO"
CANCELADA = "CANCELADA"
DOS_DECIMALES = Decimal("0.01")
# porcentaje_avance es NUMERIC(5, 2): de -999.99 a 999.99
LIMITE_AVANCE = Decimal("999.99")


def _decimal(valor) -> Decimal:
    return Decimal(str(valor))


def calcular_avance(valor_base, valor_objetivo, valor_actual) -> Decimal:
    """Avance = (base − actual) / (base − objetivo) × 100, con 2 decimales.

    Negativo si el consumo subió respecto al base; se acota a ±999.99 para caber en la columna.
    """
    base, objetivo, actual = _decimal(valor_base), _decimal(valor_objetivo), _decimal(valor_actual)
    if base <= objetivo:
        return Decimal("0.00")
    avance = (base - actual) / (base - objetivo) * 100
    avance = max(-LIMITE_AVANCE, min(LIMITE_AVANCE, avance))
    return avance.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)


def color_semaforo(avance) -> str:
    """Verde ≥ 100 %, amarillo de 50 % a menos de 100 %, rojo < 50 %."""
    avance = _decimal(avance)
    if avance >= 100:
        return VERDE
    if avance >= 50:
        return AMARILLO
    return ROJO


def actualizar_meta(meta: MetaReduccion) -> dict:
    """Recalcula valor base y objetivo (si cambió el consumo base), avance y semáforo de la meta.

    Solo asigna lo que cambió (para no ensuciar la sesión). Quien llama hace el commit.
    → {"valorActual": Decimal, "sinDatos": bool}
    """
    from .metas import consumo_del_periodo  # metas importa este módulo al crear y listar

    recurso = meta.recurso
    base = consumo_del_periodo(recurso, meta.id_periodo_base, meta.id_area)
    if base > 0 and base != _decimal(meta.valor_base):
        factor = 1 - _decimal(meta.porcentaje_reduccion) / 100
        meta.valor_base = base
        meta.valor_objetivo = (base * factor).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)

    actual = consumo_del_periodo(recurso, meta.id_periodo_objetivo, meta.id_area)
    sin_datos = actual <= 0
    if sin_datos:
        avance, color = Decimal("0.00"), ROJO
    else:
        avance = calcular_avance(meta.valor_base, meta.valor_objetivo, actual)
        color = color_semaforo(avance)

    if _decimal(meta.porcentaje_avance) != avance:
        meta.porcentaje_avance = avance
    if meta.color_semaforo != color:
        meta.color_semaforo = color
    return {"valorActual": actual, "sinDatos": sin_datos}


def recalcular_metas(id_periodo: int | None = None) -> int:
    """Recalcula todas las metas no canceladas (o las de un periodo base u objetivo) y hace commit.
    Devuelve cuántas se revisaron."""
    consulta = select(MetaReduccion).where(MetaReduccion.estado_meta != CANCELADA)
    if id_periodo is not None:
        consulta = consulta.where(
            or_(
                MetaReduccion.id_periodo_base == id_periodo,
                MetaReduccion.id_periodo_objetivo == id_periodo,
            )
        )
    metas = db.session.scalars(consulta).all()
    with db.session.no_autoflush:
        for meta in metas:
            actualizar_meta(meta)
    db.session.commit()
    return len(metas)


# --------------------------------------------------------------------------- listener
# Antes de escribir, se anotan los periodos de los registros que cambian; después de escribir
# (cuando las sumas ya los incluyen) se recalculan las metas de esos periodos. Los cambios a las
# metas los guarda el siguiente flush, que el commit hace solo.
_PENDIENTES = "rf18_periodos_por_recalcular"


@event.listens_for(Session, "before_flush")
def _anotar_periodos(session, flush_context, instances):
    for obj in (*session.new, *session.dirty, *session.deleted):
        if not isinstance(obj, RegistroAmbiental):
            continue
        periodos = session.info.setdefault(_PENDIENTES, set())
        if obj.id_periodo is not None:
            periodos.add(obj.id_periodo)
        # Si un registro se movió de periodo, también cambia el consumo del periodo anterior
        anteriores = inspect(obj).attrs.id_periodo.history.deleted or ()
        periodos.update(p for p in anteriores if p is not None)


@event.listens_for(Session, "after_flush_postexec")
def _recalcular_metas(session, flush_context):
    periodos = session.info.pop(_PENDIENTES, None)
    if not periodos:
        return
    with session.no_autoflush:
        metas = session.scalars(
            select(MetaReduccion).where(
                MetaReduccion.estado_meta != CANCELADA,
                or_(
                    MetaReduccion.id_periodo_base.in_(periodos),
                    MetaReduccion.id_periodo_objetivo.in_(periodos),
                ),
            )
        ).all()
        for meta in metas:
            actualizar_meta(meta)
