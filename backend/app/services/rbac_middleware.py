from functools import wraps
from flask import request, jsonify, g
from app.extensions import db
from app.models.auth_models import Sesion, Usuario
from app.services.auth_service import decodificar_jwt


def _extraer_token() -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth.split(" ", 1)[1].strip()
    return None


def requiere_autenticacion(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = _extraer_token()
        if not token:
            return jsonify({"mensaje": "Token de autenticación requerido."}), 401

        payload = decodificar_jwt(token)
        if not payload:
            return jsonify({"mensaje": "Token inválido o expirado."}), 401

        sesion = Sesion.query.filter_by(token_jwt=token).first()
        if not sesion or not sesion.esta_vigente():
            return jsonify({"mensaje": "Sesión cerrada o expirada."}), 401

        usuario = db.session.get(Usuario, int(payload["sub"]))
        if not usuario or not usuario.esta_activo():
            return jsonify({"mensaje": "Cuenta inactiva o inexistente."}), 403

        g.usuario_actual = usuario
        g.sesion_actual = sesion
        return f(*args, **kwargs)

    return decorated


def requiere_rol(*roles_permitidos):
    roles_norm = {r.upper() for r in roles_permitidos}

    def decorator(f):
        @wraps(f)
        @requiere_autenticacion
        def decorated(*args, **kwargs):
            rol_actual = (g.usuario_actual.rol.nombre_rol or "").upper() if g.usuario_actual.rol else ""
            if rol_actual not in roles_norm:
                return jsonify({
                    "mensaje": "Acceso denegado para su rol.",
                    "rol_actual": rol_actual,
                }), 403
            return f(*args, **kwargs)

        return decorated

    return decorator

