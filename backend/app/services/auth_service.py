import re
import jwt
import bcrypt
from datetime import datetime, timedelta, timezone
from flask import current_app


class BcryptHash:
    @staticmethod
    def generar_hash(texto: str) -> str:
        salt = bcrypt.gensalt(rounds=12)
        return bcrypt.hashpw(texto.encode("utf-8"), salt).decode("utf-8")

    @staticmethod
    def verificar(texto: str, hash_almacenado: str) -> bool:
        if not texto or not hash_almacenado:
            return False
        return bcrypt.checkpw(texto.encode("utf-8"), hash_almacenado.encode("utf-8"))


def validar_politica_contrasena(contrasena: str) -> bool:
    if not contrasena or len(contrasena) < 8:
        return False
    if not re.search(r"[A-Z]", contrasena):
        return False
    if not re.search(r"\d", contrasena):
        return False
    return True


def generar_jwt(usuario, horas: int = 8) -> tuple[str, datetime]:
    secret_key = current_app.config["SECRET_KEY"]
    ahora = datetime.now(timezone.utc)
    expiracion = ahora + timedelta(hours=horas)
    payload = {
        "sub": str(usuario.id_usuario),
        "correo": usuario.correo_electronico,
        "rol": usuario.rol.nombre_rol if usuario.rol else None,
        "iat": int(ahora.timestamp()),
        "exp": int(expiracion.timestamp()),
    }
    token = jwt.encode(payload, secret_key, algorithm="HS256")
    return token, expiracion


def decodificar_jwt(token: str) -> dict | None:
    secret_key = current_app.config["SECRET_KEY"]
    try:
        return jwt.decode(token, secret_key, algorithms=["HS256"])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None
