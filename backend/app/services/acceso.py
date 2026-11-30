"""Verificación de sesión y de rol en las rutas (RNF2).

PROVISIONAL: el middleware de autorización es entregable del Módulo 1. Este archivo hace
solo lo necesario para que las rutas del Módulo 2 estén protegidas y se puedan probar:
busca el token en la tabla `sesion`, descarta sesiones revocadas o vencidas y obtiene el rol.
Si el Módulo 1 ya tiene su decorador, basta con que exponga `requiere_rol(*roles)` y
`usuario_actual()` con estos mismos nombres, o cambiar los imports de las rutas.
"""

from functools import wraps

from flask import g, request
from sqlalchemy import text

from ..extensions import db
from .errores import ReglaNegocioError

ADMIN = "administrador"
CAPTURISTA = "capturista"
DIRECTIVO = "directivo"

_SESION = text(
    """
    SELECT s.id_sesion, s.id_usuario, s.revocada,
           (s.fecha_expiracion > CURRENT_TIMESTAMP) AS vigente,
           u.nombre_completo, u.estado_cuenta, r.nombre_rol
    FROM sesion s
    JOIN usuario u ON u.id_usuario = s.id_usuario
    JOIN rol r ON r.id_rol = u.id_rol
    WHERE s.token_jwt = :token
    """
)


def _token_de_la_peticion() -> str | None:
    encabezado = request.headers.get("Authorization", "")
    esquema, _, token = encabezado.partition(" ")
    return token.strip() or None if esquema.lower() == "bearer" else None


def autenticar() -> dict:
    """Valida el token de la petición y deja los datos en `g`. Lanza 401 si no sirve."""
    token = _token_de_la_peticion()
    if not token:
        raise ReglaNegocioError("Debes iniciar sesión.", 401)

    fila = db.session.execute(_SESION, {"token": token}).mappings().first()
    if fila is None:
        raise ReglaNegocioError("Tu sesión no es válida. Inicia sesión de nuevo.", 401)
    if fila["revocada"]:
        raise ReglaNegocioError("La sesión fue cerrada. Inicia sesión de nuevo.", 401)
    if not fila["vigente"]:
        raise ReglaNegocioError("Tu sesión expiró. Inicia sesión de nuevo.", 401)
    if str(fila["estado_cuenta"]).upper() != "ACTIVA":
        raise ReglaNegocioError("Tu cuenta no está activa.", 401)

    g.sesion_id = fila["id_sesion"]
    g.usuario = {
        "id": fila["id_usuario"],
        "nombre": fila["nombre_completo"],
        "rol": str(fila["nombre_rol"]).strip().lower(),
    }
    return g.usuario


def usuario_actual() -> dict:
    """Usuario de la petición en curso ({"id", "nombre", "rol"}); solo tras `requiere_rol`."""
    return g.usuario


def requiere_rol(*roles: str):
    """Exige sesión vigente y, si se indican roles, que el rol del usuario sea uno de ellos."""

    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            usuario = autenticar()
            if roles and usuario["rol"] not in roles:
                raise ReglaNegocioError("Tu rol no tiene permiso para esta acción.", 403)
            return vista(*args, **kwargs)

        return envoltura

    return decorador
