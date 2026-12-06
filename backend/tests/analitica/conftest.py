"""Fixtures del Módulo 6 (analítica, huella y reportes).

Las tablas salen de los modelos (db.create_all del conftest raíz). Las sesiones son JWT firmados
con su fila en `sesion`, como los que entrega /api/auth/login.

`client` ya va autenticado como administrador, que puede usar todos los endpoints del módulo; para
probar otros roles se usa `sesion("CAPTURISTA")` o `sesion("DIRECTIVO")` en los headers.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest

from app.extensions import db
from app.models import Rol, Sesion, Usuario


@pytest.fixture
def sesion(app):
    """sesion("DIRECTIVO") → headers con un token vigente de una cuenta con ese rol."""
    cuentas = {}

    def _abrir(rol):
        if rol not in cuentas:
            registro_rol = Rol(nombre_rol=rol, descripcion_permisos="Pruebas del Módulo 6")
            db.session.add(registro_rol)
            db.session.flush()
            usuario = Usuario(
                id_rol=registro_rol.id_rol,
                nombre_completo=f"Cuenta {rol.title()}",
                correo_electronico=f"{rol.lower()}@modulo6.test",
                password_hash="x",
            )
            db.session.add(usuario)
            db.session.flush()
            cuentas[rol] = usuario.id_usuario
        token = jwt.encode(
            {"sub": str(cuentas[rol]), "jti": uuid4().hex},
            app.config["SECRET_KEY"],
            algorithm="HS256",
        )
        db.session.add(
            Sesion(
                id_usuario=cuentas[rol],
                token_jwt=token,
                fecha_expiracion=datetime.now(timezone.utc) + timedelta(hours=8),
            )
        )
        db.session.commit()
        return {"Authorization": f"Bearer {token}"}

    return _abrir


@pytest.fixture
def client(app, sesion):
    """Cliente con sesión de administrador en todas sus peticiones."""
    cliente = app.test_client()
    cliente.environ_base["HTTP_AUTHORIZATION"] = sesion("ADMINISTRADOR")["Authorization"]
    return cliente
