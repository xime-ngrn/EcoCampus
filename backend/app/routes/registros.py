"""Rutas para el registro ambiental (RF7)."""

from flask import Blueprint, jsonify, request

from app.services import registros_service as servicio
from app.services.errores import ReglaNegocioError
from app.services.rbac_middleware import CAPTURISTA, requiere_rol, usuario_actual


bp = Blueprint("registros", __name__)


def _cuerpo():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        raise ReglaNegocioError("Envía un cuerpo JSON válido.", 400)

    return datos


@bp.get("/recursos")
@requiere_rol()
def listar_recursos():
    return jsonify(servicio.listar_recursos())


@bp.get("/areas")
@requiere_rol()
def listar_areas():
    return jsonify(servicio.listar_areas())


@bp.get("/periodos-abiertos")
@requiere_rol()
def listar_periodos_abiertos():
    return jsonify(servicio.listar_periodos_abiertos())


@bp.post("")
@requiere_rol(CAPTURISTA)
def registrar_consumo():
    datos = _cuerpo()
    usuario = usuario_actual()

    registro = servicio.registrar_consumo_agua(
        datos,
        usuario.id_usuario
    )

    return jsonify({
        "mensaje": "Registro de consumo de agua guardado correctamente.",
        "registro": registro
    }), 201