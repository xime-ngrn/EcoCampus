"""Módulo 6 · Endpoints de huella de carbono (RF14) e indicadores agregados (RF15, RF16).

Contratos (todas las respuestas son JSON; los errores son { "mensaje", "errores" }):

  GET  /api/indicadores/resumen?periodo=3            (o periodos=1,2,3 · o desde=2026-01&hasta=2026-03)
       [&area=2]
       200 → { periodos, totales{agua,electricidad,papel,residuos:{total,medido,estimado,unidad}},
               residuos{total,valorizado,porcentajeValorizado}, huella{porFuente,total,unidad},
               porPersona{…,huella}, porDiaHabil{…,huella}, poblacion, diasHabiles, registros }

  GET  /api/indicadores/tendencias?desde=2026-01&hasta=2026-12[&area=2]
       200 → { etiquetas[], series{agua:{medido[],estimado[],unidad}, …, huella:{total[]},
               porcentajeValorizado[]}, periodos[] }     ← listo para Chart.js

  GET  /api/indicadores/comparar?periodos=4,5,6[&area=2]          → compara periodos
  GET  /api/indicadores/comparar?areas=1,2&periodos=6             → compara áreas
       200 → { modo, base, columnas[{ etiqueta, absoluto, porPersona, porDiaHabil,
               porcentajeValorizado, variacionVsBase{absoluto|porPersona|porDiaHabil:
               {metrica:{diferencia,porcentaje}}} }] }

  GET  /api/huella?periodo=3[&area=2]   → { porFuente{agua,electricidad,papel,residuos}, total }
  GET  /api/huella/registro/<id>        → { idRegistro, emisionKgCO2e, factor{…} }
  POST /api/huella/recalcular           body opcional { "periodo": 3 } → { recalculados }

Roles (los mismos que las vistas de router/routes.js):
  resumen y tendencias → cualquier sesión (alimentan el «Panel general» de todos los roles)
  comparar y huella    → administrador y directivo
  recalcular           → administrador
"""

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import RegistroAmbiental
from app.routes._parametros import entero, invalido, leer_periodos, lista_enteros
from app.services import huella as huella_srv
from app.services import indicadores as ind_srv
from app.services.bitacora import registrar_bitacora
from app.services.errores import ReglaNegocioError
from app.services.rbac_middleware import ADMIN, DIRECTIVO, requiere_rol, usuario_actual

bp = Blueprint("analitica", __name__)


@bp.get("/indicadores/resumen")
@requiere_rol()
def resumen():
    periodos = leer_periodos(request.args)
    return jsonify(ind_srv.resumen(periodos, entero(request.args.get("area"), "area")))


@bp.get("/indicadores/tendencias")
@requiere_rol()
def tendencias():
    periodos = leer_periodos(request.args)
    return jsonify(ind_srv.tendencias(periodos, entero(request.args.get("area"), "area")))


@bp.get("/indicadores/comparar")
@requiere_rol(ADMIN, DIRECTIVO)
def comparar():
    areas = lista_enteros(request.args.get("areas"), "areas")
    if areas:
        if len(areas) < 2:
            raise invalido("areas", "Se necesitan al menos 2 áreas para comparar.")
        periodos = leer_periodos(request.args)
        try:
            return jsonify(ind_srv.comparar_areas(periodos, areas))
        except LookupError as e:
            raise ReglaNegocioError(str(e), 404)

    periodos = leer_periodos(request.args, minimo=2)
    return jsonify(ind_srv.comparar_periodos(periodos, entero(request.args.get("area"), "area")))


@bp.get("/huella")
@requiere_rol(ADMIN, DIRECTIVO)
def huella_por_fuente():
    periodos = leer_periodos(request.args)
    datos = huella_srv.huella_por_fuente([p.id for p in periodos], entero(request.args.get("area"), "area"))
    return jsonify(datos | {"unidad": "kg CO2e", "periodos": [ind_srv.periodo_json(p) for p in periodos]})


@bp.get("/huella/registro/<int:id_registro>")
@requiere_rol(ADMIN, DIRECTIVO)
def huella_de_registro(id_registro):
    registro = db.session.get(RegistroAmbiental, id_registro)
    if registro is None:
        raise ReglaNegocioError("El registro no existe.", 404)
    h = registro.huella
    if h is None:
        return jsonify(
            idRegistro=id_registro,
            emisionKgCO2e=None,
            factor=None,
            mensaje="El registro no tiene factor de emisión vigente o no está vigente.",
        )
    f = h.factor
    return jsonify(
        idRegistro=id_registro,
        emisionKgCO2e=float(h.emision_kg_co2e),
        fechaCalculo=h.fecha_calculo.isoformat() if h.fecha_calculo else None,
        factor={
            "id": f.id_factor,
            "valor": float(f.valor_factor),
            "unidad": f.unidad_factor,
            "alcance": f.alcance,
            "fuente": f.fuente_oficial,
        },
    )


@bp.post("/huella/recalcular")
@requiere_rol(ADMIN)
def recalcular():
    cuerpo = request.get_json(silent=True) or {}
    if not isinstance(cuerpo, dict):
        raise invalido("periodo", "Envía un cuerpo JSON válido.")
    id_periodo = entero(cuerpo.get("periodo"), "periodo")
    recalculados = huella_srv.recalcular_huella(id_periodo)
    registrar_bitacora(
        usuario_actual().id_usuario,
        "RECALCULAR",
        "huella_carbono",
        nuevo={"periodo": id_periodo, "recalculados": recalculados},
        motivo="Recálculo de la huella de carbono (RF14)",
    )
    db.session.commit()
    return jsonify(recalculados=recalculados)
