"""Fixtures del Módulo 1 (RF1, RF3, RF4): roles, usuarios, inicio de sesión y correos enviados."""

import pytest

from app.extensions import db
from app.models import Rol, Usuario
from app.services.auth_service import BcryptHash

PASSWORD = "Segura2026"


@pytest.fixture
def roles(app):
    """Los tres roles como los deja seed.py (en MAYÚSCULAS). Devuelve {nombre: Rol}."""
    creados = {}
    for nombre in ("ADMINISTRADOR", "CAPTURISTA", "DIRECTIVO"):
        creados[nombre] = Rol(nombre_rol=nombre, descripcion_permisos=f"Permisos de {nombre.lower()}")
        db.session.add(creados[nombre])
    db.session.commit()
    return creados


@pytest.fixture
def crear_usuario(roles):
    def _crear(correo, rol="CAPTURISTA", *, password=PASSWORD, estado="ACTIVA", nombre=None):
        u = Usuario(
            rol=roles[rol],
            nombre_completo=nombre or correo.split("@")[0].title(),
            correo_electronico=correo,
            password_hash=BcryptHash.generar_hash(password),
            area_adscripcion="Sistemas",
            estado_cuenta=estado,
        )
        db.session.add(u)
        db.session.commit()
        return u

    return _crear


@pytest.fixture
def iniciar_sesion(client):
    """iniciar_sesion(correo) -> headers con el token de una sesión nueva."""

    def _iniciar(correo, password=PASSWORD):
        res = client.post("/api/auth/login", json={"correo": correo, "password": password})
        assert res.status_code == 200, res.get_json()
        return {"Authorization": f"Bearer {res.get_json()['token']}"}

    return _iniciar


@pytest.fixture
def admin(crear_usuario, iniciar_sesion):
    """Headers de un administrador con sesión abierta."""
    crear_usuario("admin@escom.test", "ADMINISTRADOR")
    return iniciar_sesion("admin@escom.test")


@pytest.fixture
def correos(monkeypatch):
    """Captura los correos en lugar de enviarlos. Cada elemento: {para, asunto, cuerpo}."""
    enviados = []

    def _falso(destinatario, asunto, cuerpo):
        enviados.append({"para": destinatario, "asunto": asunto, "cuerpo": cuerpo})
        return True

    monkeypatch.setattr("app.routes.auth.enviar_correo", _falso)
    return enviados
