from flask import Blueprint, jsonify

from ..services import catalogos as servicio
from ..services import consumo_papel, residuos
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


@bp.get("/papel")
@requiere_rol()
def papel():
    """GET /api/catalogos/papel → { areas, rangoKg: { min, max }, factor, kgPorResma } (RF9)"""
    return jsonify(consumo_papel.catalogo_papel())


@bp.get("/residuos")
@requiere_rol()
def residuos_catalogo():
    """GET /api/catalogos/residuos → { areas, categorias: [{ clave, id, nombre, clasificacion, rango,
    requiereManifiesto, destinos }], destinos: [{ clave, nombre, valorizado }] } (RF10)"""
    return jsonify(residuos.catalogo())
