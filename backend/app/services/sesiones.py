"""Cierre de sesión (RF2): revoca el token de la sesión activa."""

from sqlalchemy import text

from ..extensions import db
from .bitacora import registrar_bitacora

_REVOCAR = text("UPDATE sesion SET revocada = :si WHERE id_sesion = :id_sesion")


def cerrar_sesion(id_sesion: int, id_usuario: int) -> None:
    """Marca la sesión como revocada: desde ese momento su token da 401 en toda la API.

    Solo se revoca ESA sesión; las que el usuario tenga abiertas en otros dispositivos siguen.
    """
    db.session.execute(_REVOCAR, {"si": True, "id_sesion": id_sesion})
    registrar_bitacora(id_usuario, "CERRAR_SESION", "sesion", id_sesion)
    db.session.commit()
