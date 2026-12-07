from flask import Blueprint, jsonify, request

from ..services import metas as servicio
from ..services.errores import ReglaNegocioError
from ..services.rbac_middleware import ADMIN, DIRECTIVO, requiere_rol, usuario_actual

bp = Blueprint("metas", __name__)


def _cuerpo() -> dict:
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ReglaNegocioError("Envía un cuerpo JSON válido.", 400)
    return datos


@bp.get("")
@requiere_rol(DIRECTIVO, ADMIN)
def listar():
    """GET /api/metas?estado=activa|cumplida|cancelada"""
    return jsonify(servicio.listar_metas(request.args.get("estado") or None))


@bp.get("/seguimiento")
@requiere_rol()  # cualquier usuario con sesión: lo usa el dashboard (RF15)
def seguimiento():
    """RF18 · GET /api/metas/seguimiento → { metas: [...activas, con avance y semáforo],
    resumen: { verde, amarillo, rojo, sinDatos } }"""
    return jsonify(servicio.seguimiento())


@bp.post("/vista-previa")
@requiere_rol(DIRECTIVO)
def vista_previa():
    """POST /api/metas/vista-previa (mismo cuerpo que crear) → { valorBase, valorObjetivo, unidad }"""
    return jsonify(servicio.vista_previa(_cuerpo()))


@bp.post("")
@requiere_rol(DIRECTIVO)
def crear():
    """RF17. Body: { rubro, areaId|null, porcentajeReduccion, periodoBaseId, periodoObjetivoId }"""
    return jsonify(servicio.crear_meta(_cuerpo(), usuario_actual())), 201
