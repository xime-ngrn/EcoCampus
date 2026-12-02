from flask import Blueprint, jsonify, request

from ..services import periodos as servicio
from ..services.rbac_middleware import ADMIN, requiere_rol, usuario_actual
from ..services.errores import ReglaNegocioError

bp = Blueprint("periodos", __name__)


def _cuerpo() -> dict:
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ReglaNegocioError("Envía un cuerpo JSON válido.", 400)
    return datos


@bp.get("")
@requiere_rol()  # cualquier usuario con sesión: capturistas y directivos eligen periodo
def listar():
    """GET /api/periodos?estado=abierto|cerrado&tipo=mensual|trimestral|semestral"""
    periodos = servicio.listar_periodos(request.args.get("estado"), request.args.get("tipo"))
    return jsonify([p.to_dict() for p in periodos])


@bp.get("/<int:periodo_id>")
@requiere_rol()
def detalle(periodo_id):
    return jsonify(servicio.obtener_periodo(periodo_id).to_dict())


@bp.post("")
@requiere_rol(ADMIN)
def crear():
    periodo = servicio.crear_periodo(_cuerpo(), usuario_actual().id_usuario)
    return jsonify(periodo.to_dict()), 201


@bp.put("/<int:periodo_id>")
@bp.patch("/<int:periodo_id>")
@requiere_rol(ADMIN)
def modificar(periodo_id):
    periodo = servicio.actualizar_periodo(periodo_id, _cuerpo(), usuario_actual().id_usuario)
    return jsonify(periodo.to_dict())


@bp.post("/<int:periodo_id>/abrir")
@requiere_rol(ADMIN)
def abrir(periodo_id):
    return jsonify(servicio.abrir_periodo(periodo_id, usuario_actual().id_usuario).to_dict())


@bp.post("/<int:periodo_id>/cerrar")
@requiere_rol(ADMIN)
def cerrar(periodo_id):
    return jsonify(servicio.cerrar_periodo(periodo_id, usuario_actual().id_usuario).to_dict())
