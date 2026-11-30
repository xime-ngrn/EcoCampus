from flask import Blueprint, g, jsonify

from ..services.acceso import requiere_rol, usuario_actual
from ..services.sesiones import cerrar_sesion

bp = Blueprint("cierre_sesion", __name__)


@bp.post("/logout")
@requiere_rol()
def logout():
    """RF2: POST /api/auth/logout. Revoca el token de la sesión activa."""
    cerrar_sesion(g.sesion_id, usuario_actual()["id"])
    return jsonify(mensaje="Sesión cerrada correctamente.")
