"""RF19 · Recomendaciones de buenas prácticas.

Orden de prioridad de los rubros:
  1. Rubros con al menos una meta ACTIVA en semáforo ROJO.
  2. Rubros con mayor aumento (%) contra el periodo anterior.
  3. Dentro de cada rubro, por `criterio_prioridad` del catálogo (ALTO → MEDIO → BAJO).
"""

from app.extensions import db
from app.models.meta import MetaReduccion
from app.models.periodo import PeriodoRegistro
from app.models.recomendacion import CatRecomendacion
from app.models.recurso import CatRecursoResiduo
from app.services.catalogo_recomendaciones import RECOMENDACIONES
from app.services.clasificacion import RUBROS, normalizar, rubro_de_recurso
from app.services.indicadores import comparar_periodos

ORDEN_CRITERIO = {"ALTO": 0, "MEDIO": 1, "BAJO": 2}


def periodo_anterior(periodo):
    return (
        PeriodoRegistro.query.filter(PeriodoRegistro.fecha_inicio < periodo.fecha_inicio)
        .order_by(PeriodoRegistro.fecha_inicio.desc())
        .first()
    )


def _rubros_en_rojo():
    filas = (
        db.session.query(CatRecursoResiduo.nombre, CatRecursoResiduo.categoria_circular)
        .join(MetaReduccion, MetaReduccion.id_recurso == CatRecursoResiduo.id_recurso)
        .filter(MetaReduccion.color_semaforo == "ROJO", MetaReduccion.estado_meta == "ACTIVA")
        .distinct()
    )
    return {rubro_de_recurso(n, c) for n, c in filas}


def _aumentos(periodo):
    """% de cambio por rubro contra el periodo anterior (normalizado por persona)."""
    if periodo is None:
        return {}
    anterior = periodo_anterior(periodo)
    if anterior is None:
        return {}
    comp = comparar_periodos([anterior, periodo])
    var = comp["columnas"][1]["variacionVsBase"]["porPersona"]
    return {r: var[r]["porcentaje"] for r in RUBROS}


def recomendaciones_priorizadas(periodo=None, rubro=None):
    en_rojo = _rubros_en_rojo()
    aumentos = _aumentos(periodo)

    filas = db.session.query(CatRecomendacion, CatRecursoResiduo).join(
        CatRecursoResiduo, CatRecursoResiduo.id_recurso == CatRecomendacion.id_recurso
    )
    items = []
    for rec, recurso in filas:
        r = rubro_de_recurso(recurso.nombre, recurso.categoria_circular)
        if rubro and r != rubro:
            continue
        aumento = aumentos.get(r)
        motivo = None
        if r in en_rojo:
            motivo = "Meta en rojo"
        elif aumento is not None and aumento > 0:
            motivo = f"Aumentó {aumento:.1f}% vs. periodo anterior"
        items.append(
            {
                "id": rec.id_recomendacion,
                "rubro": r,
                "recurso": recurso.nombre,
                "titulo": rec.titulo,
                "descripcion": rec.descripcion_recomendacion,
                "criterioPrioridad": rec.criterio_prioridad,
                "metaEnRojo": r in en_rojo,
                "aumentoPorcentaje": aumento,
                "motivo": motivo,
            }
        )

    items.sort(
        key=lambda i: (
            0 if i["metaEnRojo"] else 1,
            -i["aumentoPorcentaje"] if i["aumentoPorcentaje"] is not None else float("inf"),
            ORDEN_CRITERIO.get(normalizar(i["criterioPrioridad"]), 3),
            i["id"],
        )
    )
    return items


# ---------------------------------------------------------------------------
# Precarga del catálogo
# ---------------------------------------------------------------------------


def _recurso_para(rubro, categoria):
    """Recurso del catálogo al que se ligará la recomendación."""
    recursos = CatRecursoResiduo.query.order_by(CatRecursoResiduo.id_recurso).all()
    candidatos = [r for r in recursos if rubro_de_recurso(r.nombre, r.categoria_circular) == rubro]
    if categoria:
        clave = normalizar(categoria)
        exactos = [
            r for r in candidatos if clave in normalizar(r.categoria_circular) or clave in normalizar(r.nombre)
        ]
        if exactos:
            return exactos[0]
    return candidatos[0] if candidatos else None


def precargar_recomendaciones():
    """Inserta el catálogo base. Es idempotente: no duplica títulos que ya existen.

    Devuelve (insertadas, omitidas_por_falta_de_recurso).
    """
    existentes = {t for (t,) in db.session.query(CatRecomendacion.titulo)}
    insertadas, omitidas = 0, []
    for item in RECOMENDACIONES:
        if item["titulo"] in existentes:
            continue
        recurso = _recurso_para(item["rubro"], item.get("categoria"))
        if recurso is None:
            omitidas.append(item["titulo"])
            continue
        db.session.add(
            CatRecomendacion(
                id_recurso=recurso.id_recurso,
                titulo=item["titulo"],
                descripcion_recomendacion=item["descripcion"],
                criterio_prioridad=item["criterio"],
            )
        )
        insertadas += 1
    db.session.commit()
    return insertadas, omitidas
