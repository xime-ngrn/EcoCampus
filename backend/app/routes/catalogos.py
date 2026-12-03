from flask import Blueprint, jsonify

from ..services import catalogos as servicio
from ..services.rbac_middleware import requiere_rol

bp = Blueprint("catalogos", __name__)


@bp.get("/areas")
@requiere_rol()  # cualquier usuario con sesión
def areas():
    """GET /api/catalogos/areas → [{ id, nombre, tipoEspacio }]"""
    return jsonify(servicio.listar_areas())


@bp.get("/electricidad")
@requiere_rol()
def electricidad():
    """GET /api/catalogos/electricidad → { areas, rangoKwh: { min, max }, factor } (RF8)"""
    return jsonify(servicio.catalogo_electricidad())
