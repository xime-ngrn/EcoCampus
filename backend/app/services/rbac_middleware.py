"""Verificación de sesión y de rol en las rutas (RNF2). Es el ÚNICO middleware de autorización.

    from app.services.rbac_middleware import ADMIN, requiere_rol, usuario_actual

    @bp.post("")
    @requiere_rol(ADMIN)            # sin argumentos: cualquier usuario con sesión vigente
    def crear():
        usuario_actual().id_usuario  # el Usuario de la petición

La fuente de verdad es la tabla `sesion`: un token sirve solo si su fila existe, no está
revocada (RF2) y no ha vencido. Además se verifica la firma del JWT y que sea del mismo usuario.
Los errores se lanzan como ReglaNegocioError y la API los responde como {"mensaje": ...}.
"""

from datetime import datetime, timezone
from functools import wraps

import jwt
from flask import current_app, g, request

from app.models.auth_models import Sesion
from app.services.errores import ReglaNegocioError

# Roles como los entrega la API (en la base van en MAYÚSCULAS); se comparan sin importar mayúsculas
ADMIN = "administrador"
CAPTURISTA = "capturista"
DIRECTIVO = "directivo"


def _extraer_token() -> str | None:
    esquema, _, token = request.headers.get("Authorization", "").partition(" ")
    if esquema.lower() != "bearer":
        return None
    return token.strip() or None


def _ahora_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def autenticar() -> None:
    """Valida el token de la petición y deja el usuario y la sesión en `g`. Lanza 401 si no sirve."""
    token = _extraer_token()
    if not token:
        raise ReglaNegocioError("Debes iniciar sesión.", 401)

    sesion = Sesion.query.filter_by(token_jwt=token).first()
    if sesion is None:
        raise ReglaNegocioError("Tu sesión no es válida. Inicia sesión de nuevo.", 401)
    if sesion.revocada:
        raise ReglaNegocioError("La sesión fue cerrada. Inicia sesión de nuevo.", 401)
    if sesion.fecha_expiracion.replace(tzinfo=None) <= _ahora_utc():
        raise ReglaNegocioError("Tu sesión expiró. Inicia sesión de nuevo.", 401)

    try:
        payload = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ReglaNegocioError("Tu sesión expiró. Inicia sesión de nuevo.", 401) from None
    except jwt.InvalidTokenError:
        raise ReglaNegocioError("Tu sesión no es válida. Inicia sesión de nuevo.", 401) from None
    if str(payload.get("sub")) != str(sesion.id_usuario):
        raise ReglaNegocioError("Tu sesión no es válida. Inicia sesión de nuevo.", 401)

    usuario = sesion.usuario
    if usuario is None or not usuario.esta_activo():
        # 401 y no 403: el frontend limpia la sesión y regresa al login
        raise ReglaNegocioError("Tu cuenta no está activa.", 401)

    g.usuario_actual = usuario
    g.sesion_actual = sesion


def usuario_actual():
    """Usuario (modelo) de la petición en curso. Solo dentro de una ruta con `requiere_rol`."""
    return g.usuario_actual


def sesion_actual():
    """Sesión (modelo) de la petición en curso. Solo dentro de una ruta con `requiere_rol`."""
    return g.sesion_actual


def requiere_autenticacion(f):
    """Exige una sesión vigente, sin importar el rol."""

    @wraps(f)
    def decorated(*args, **kwargs):
        autenticar()
        return f(*args, **kwargs)

    return decorated


def requiere_rol(*roles_permitidos):
    """Exige sesión vigente y, si se indican roles, que el rol del usuario sea uno de ellos."""
    roles_norm = {r.upper() for r in roles_permitidos}

    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            autenticar()
            rol = g.usuario_actual.rol
            rol_actual = (rol.nombre_rol if rol else "").upper()
            if roles_norm and rol_actual not in roles_norm:
                raise ReglaNegocioError("Tu rol no tiene permiso para esta acción.", 403)
            return f(*args, **kwargs)

        return decorated

    return decorator

