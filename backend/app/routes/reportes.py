"""Módulo 6 · Recomendaciones (RF19), reporte PDF (RF20) y exportación CSV (RF21).

  GET /api/recomendaciones?periodo=6[&rubro=agua]
      200 → [{ id, rubro, recurso, titulo, descripcion, criterioPrioridad,
               metaEnRojo, aumentoPorcentaje, motivo }]   ← ya vienen ordenadas por prioridad

  GET /api/reportes/pdf?periodo=6            (o periodos=… / desde=…&hasta=…)
  GET /api/reportes/pdf?anio=2026&trimestre=1   → reporte trimestral con indicadores PIECC-IPN
      200 → application/pdf (descarga)

  GET /api/reportes/piecc?anio=2026&trimestre=1
      200 → { anio, trimestre, anioBase, periodos[], periodosBase[], indicadores[{ clave, indicador,
              unidad, valor, lineaBase, variacionPorcentaje, estado }] }

  GET /api/exportar/csv?periodo=6[&incluirNoVigentes=true]
      200 → text/csv (descarga)

Roles: TODO(Módulo 1) — recomendaciones → todos · PDF/PIECC → administrador, directivo ·
  CSV → administrador (RF21).
"""

from flask import Blueprint, Response, jsonify, request

from app.extensions import db
from app.models.periodo import PeriodoRegistro
from app.routes._parametros import ParametroInvalido, entero, error, leer_periodos
from app.services.clasificacion import RUBROS
from app.services.exportacion_csv import generar_csv, nombre_archivo
from app.services.recomendaciones import recomendaciones_priorizadas
from app.services.reporte_pdf import generar_pdf, indicadores_piecc, periodos_del_trimestre

bp = Blueprint("reportes", __name__)


@bp.errorhandler(ParametroInvalido)
def _parametro_invalido(e):
    return error(e.mensaje, e.status)


@bp.get("/recomendaciones")
def recomendaciones():
    rubro = request.args.get("rubro") or None
    if rubro and rubro not in RUBROS:
        raise ParametroInvalido(f"'rubro' debe ser uno de: {', '.join(RUBROS)}.")
    id_periodo = entero(request.args.get("periodo"), "periodo")
    periodo = db.session.get(PeriodoRegistro, id_periodo) if id_periodo else None
    if id_periodo and periodo is None:
        return error("El periodo no existe.", 404)
    if periodo is None:  # por defecto, el periodo más reciente
        periodo = PeriodoRegistro.query.order_by(PeriodoRegistro.fecha_inicio.desc()).first()
    return jsonify(recomendaciones_priorizadas(periodo, rubro))


def _leer_trimestre(args):
    anio = entero(args.get("anio"), "anio", requerido=True)
    trimestre = entero(args.get("trimestre"), "trimestre", requerido=True)
    if trimestre not in (1, 2, 3, 4):
        raise ParametroInvalido("'trimestre' debe ser 1, 2, 3 o 4.")
    return anio, trimestre


@bp.get("/reportes/piecc")
def reporte_piecc():
    anio, trimestre = _leer_trimestre(request.args)
    try:
        datos = indicadores_piecc(anio, trimestre)
    except LookupError as e:
        return error(str(e), 404)
    datos.pop("resumen")
    return jsonify(datos)


@bp.get("/reportes/pdf")
def reporte_pdf():
    if request.args.get("trimestre"):
        anio, trimestre = _leer_trimestre(request.args)
        try:
            piecc = indicadores_piecc(anio, trimestre)
        except LookupError as e:
            return error(str(e), 404)
        periodos = periodos_del_trimestre(anio, trimestre)
        titulo = f"Reporte trimestral T{trimestre} {anio}"
        archivo = f"ecocampus_reporte_T{trimestre}_{anio}.pdf"
    else:
        piecc = None
        periodos = leer_periodos(request.args)
        nombres = [p.nombre_periodo for p in periodos]
        titulo = nombres[0] if len(nombres) == 1 else f"{nombres[0]} a {nombres[-1]}"
        seguro = "".join(c if c.isalnum() or c in "-_" else "_" for c in titulo)
        archivo = f"ecocampus_reporte_{seguro}.pdf"

    pdf = generar_pdf(periodos, titulo, piecc)
    return Response(
        pdf,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{archivo}"'},
    )


@bp.get("/exportar/csv")
def exportar_csv():
    id_periodo = entero(request.args.get("periodo"), "periodo", requerido=True)
    periodo = db.session.get(PeriodoRegistro, id_periodo)
    if periodo is None:
        return error("El periodo no existe.", 404)
    incluir = request.args.get("incluirNoVigentes", "").lower() in ("1", "true", "si", "sí")
    return Response(
        generar_csv(id_periodo, incluir),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre_archivo(periodo)}"'},
    )
