"""Factores de emisión y conversión (RF6). Consultar: cualquier sesión. Modificar: Administrador."""

from flask import Blueprint, jsonify, request

from app.services import factores_service as servicio
from app.services.errores import ReglaNegocioError
from app.services.rbac_middleware import ADMIN, requiere_rol, usuario_actual

bp = Blueprint("factores", __name__)


def _cuerpo() -> dict:
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ReglaNegocioError("Envía un cuerpo JSON válido.", 400)
    return datos


@bp.get("")
@requiere_rol()
def listar_factores():
    """GET /api/factores?recursoId=1&vigente=true|false (ambos opcionales)"""
    recurso = request.args.get("recursoId", "")
    vigente = request.args.get("vigente", "")
    if recurso and not recurso.isdigit():
        raise ReglaNegocioError("«recursoId» debe ser un número.", 422)
    if vigente and vigente not in ("true", "false"):
        raise ReglaNegocioError("«vigente» debe ser true o false.", 422)
    return jsonify(
        servicio.obtener_factores(
            recurso_id=int(recurso) if recurso else None,
            vigente=(vigente == "true") if vigente else None,
        )
    )


@bp.get("/recursos")
@requiere_rol()
def listar_recursos():
    """GET /api/factores/recursos → catálogo de recursos con su unidad y rango de validación."""
    return jsonify(servicio.obtener_recursos())


@bp.get("/recurso/<int:id_recurso>/vigente")
@requiere_rol()
def consultar_factor_vigente(id_recurso):
    return jsonify(servicio.obtener_factor_vigente(id_recurso))


@bp.post("")
@requiere_rol(ADMIN)
def crear_factor():
    return jsonify(servicio.registrar_factor(_cuerpo(), usuario_actual().id_usuario)), 201


@bp.put("/<int:id_factor>")
@requiere_rol(ADMIN)
def actualizar_factor(id_factor):
    return jsonify(servicio.editar_factor(id_factor, _cuerpo(), usuario_actual().id_usuario))


@bp.patch("/<int:id_factor>/desactivar")
@requiere_rol(ADMIN)
def desactivar_factor(id_factor):
    return jsonify(servicio.desactivar_factor(id_factor, usuario_actual().id_usuario))


@bp.post("/<int:id_factor>/reactivar")
@requiere_rol(ADMIN)
def reactivar_factor(id_factor):
    return jsonify(servicio.reactivar_factor(id_factor, usuario_actual().id_usuario)), 201
