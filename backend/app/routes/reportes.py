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
      200 → text/csv (descarga). El Excel de RF21 está en /api/exportaciones/registros.

Roles (los mismos que las vistas de router/routes.js):
  recomendaciones → cualquier sesión («Buenas prácticas») · PDF y PIECC → administrador y directivo
  («Reportes y exportación») · CSV → administrador, como el Excel de RF21.
"""

from flask import Blueprint, Response, jsonify, request, stream_with_context

from app.extensions import db
from app.models import Periodo
from app.routes._parametros import entero, invalido, leer_periodos
from app.services.bitacora import registrar_bitacora
from app.services.clasificacion import RUBROS
from app.services.errores import ReglaNegocioError
from app.services.exportacion_csv import generar_csv, nombre_archivo
from app.services.rbac_middleware import ADMIN, DIRECTIVO, requiere_rol, usuario_actual
from app.services.recomendaciones import recomendaciones_priorizadas
from app.services.reporte_pdf import generar_pdf, indicadores_piecc, periodos_del_trimestre

bp = Blueprint("reportes", __name__)


@bp.get("/recomendaciones")
@requiere_rol()
def recomendaciones():
    rubro = request.args.get("rubro") or None
    if rubro and rubro not in RUBROS:
        raise invalido("rubro", f"'rubro' debe ser uno de: {', '.join(RUBROS)}.")
    id_periodo = entero(request.args.get("periodo"), "periodo")
    periodo = db.session.get(Periodo, id_periodo) if id_periodo else None
    if id_periodo and periodo is None:
        raise ReglaNegocioError("El periodo no existe.", 404)
    if periodo is None:  # por defecto, el periodo más reciente
        periodo = Periodo.query.order_by(Periodo.fecha_inicio.desc()).first()
    return jsonify(recomendaciones_priorizadas(periodo, rubro))


def _leer_trimestre(args):
    anio = entero(args.get("anio"), "anio", requerido=True)
    trimestre = entero(args.get("trimestre"), "trimestre", requerido=True)
    if trimestre not in (1, 2, 3, 4):
        raise invalido("trimestre", "'trimestre' debe ser 1, 2, 3 o 4.")
    return anio, trimestre


def _piecc(anio, trimestre):
    try:
        return indicadores_piecc(anio, trimestre)
    except LookupError as e:
        raise ReglaNegocioError(str(e), 404)


@bp.get("/reportes/piecc")
@requiere_rol(ADMIN, DIRECTIVO)
def reporte_piecc():
    datos = _piecc(*_leer_trimestre(request.args))
    datos.pop("resumen")
    return jsonify(datos)


@bp.get("/reportes/pdf")
@requiere_rol(ADMIN, DIRECTIVO)
def reporte_pdf():
    if request.args.get("trimestre"):
        anio, trimestre = _leer_trimestre(request.args)
        piecc = _piecc(anio, trimestre)
        periodos = periodos_del_trimestre(anio, trimestre)
        titulo = f"Reporte trimestral T{trimestre} {anio}"
        archivo = f"ecocampus_reporte_T{trimestre}_{anio}.pdf"
    else:
        piecc = None
        periodos = leer_periodos(request.args)
        nombres = [p.nombre for p in periodos]
        titulo = nombres[0] if len(nombres) == 1 else f"{nombres[0]} a {nombres[-1]}"
        seguro = "".join(c if c.isalnum() or c in "-_" else "_" for c in titulo)
        archivo = f"ecocampus_reporte_{seguro}.pdf"

    pdf = generar_pdf(periodos, titulo, piecc)
    registrar_bitacora(
        usuario_actual().id_usuario,
        "EXPORTAR",
        "reporte_pdf",
        nuevo={"titulo": titulo, "periodos": [p.id for p in periodos]},
        motivo="Reporte PDF (RF20)",
    )
    db.session.commit()
    return Response(
        pdf,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{archivo}"'},
    )


@bp.get("/exportar/csv")
@requiere_rol(ADMIN)
def exportar_csv():
    id_periodo = entero(request.args.get("periodo"), "periodo", requerido=True)
    periodo = db.session.get(Periodo, id_periodo)
    if periodo is None:
        raise ReglaNegocioError("El periodo no existe.", 404)
    incluir = request.args.get("incluirNoVigentes", "").lower() in ("1", "true", "si", "sí")
    registrar_bitacora(
        usuario_actual().id_usuario,
        "EXPORTAR",
        "registro_ambiental",
        nuevo={"periodo": periodo.nombre, "formato": "csv", "incluirNoVigentes": incluir},
        motivo="Exportación CSV (RF21)",
    )
    db.session.commit()
    return Response(
        # El CSV sale fila por fila: el contexto sigue abierto para consultar la BD mientras se envía
        stream_with_context(generar_csv(id_periodo, incluir)),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre_archivo(periodo)}"'},
    )
