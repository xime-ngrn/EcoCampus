from flask import Blueprint, jsonify

from ..services.rbac_middleware import requiere_rol, sesion_actual, usuario_actual
from ..services.sesiones import cerrar_sesion

bp = Blueprint("cierre_sesion", __name__)


@bp.post("/logout")
@requiere_rol()
def logout():
    """RF2: POST /api/auth/logout. Revoca el token de la sesión activa."""
    cerrar_sesion(sesion_actual().id_sesion, usuario_actual().id_usuario)
    return jsonify(mensaje="Sesión cerrada correctamente.")
