"""RF3 · Envío del correo de recuperación con la API de Resend (sin llamadas reales)."""

import io
import json
import re
import urllib.error

import pytest

from app.services.correo import RESEND_URL, enviar_correo


class RespuestaFalsa(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def resend(app, monkeypatch):
    """Configura una llave y captura las peticiones a Resend. `respuesta` define qué contesta."""
    app.config.update(RESEND_API_KEY="re_prueba_123", RESEND_FROM="EcoCampus <onboarding@resend.dev>")
    estado = {"peticiones": [], "respuesta": lambda req: RespuestaFalsa(b'{"id": "abc-123"}')}

    def urlopen_falso(peticion, timeout=None):
        estado["peticiones"].append(peticion)
        return estado["respuesta"](peticion)

    monkeypatch.setattr("app.services.correo.urllib.request.urlopen", urlopen_falso)
    return estado


def _error_http(codigo, cuerpo):
    return urllib.error.HTTPError(RESEND_URL, codigo, "error", {}, io.BytesIO(json.dumps(cuerpo).encode()))


def test_envia_con_la_api_de_resend(app, resend):
    assert enviar_correo("ana@escom.test", "Asunto", "Hola") is True

    (peticion,) = resend["peticiones"]
    assert peticion.full_url == "https://api.resend.com/emails"
    assert peticion.get_method() == "POST"
    assert peticion.get_header("Authorization") == "Bearer re_prueba_123"
    assert peticion.get_header("Content-type") == "application/json"
    assert peticion.get_header("User-agent") == "EcoCampus/1.0"
    assert json.loads(peticion.data) == {
        "from": "EcoCampus <onboarding@resend.dev>",
        "to": ["ana@escom.test"],
        "subject": "Asunto",
        "text": "Hola",
    }


def test_sin_llave_no_envia_y_deja_el_mensaje_en_el_log(app, monkeypatch, caplog):
    llamadas = []
    monkeypatch.setattr("app.services.correo.urllib.request.urlopen", lambda *a, **k: llamadas.append(a))

    assert enviar_correo("ana@escom.test", "Asunto", "codigo 123456") is False
    assert llamadas == []
    assert "RESEND_API_KEY no está configurada" in caplog.text
    assert "codigo 123456" in caplog.text


def test_destinatario_no_permitido_en_plan_gratuito(app, resend, caplog):
    def responder(req):
        raise _error_http(403, {"name": "validation_error", "message": "You can only send testing emails to your own email address"})

    resend["respuesta"] = responder

    assert enviar_correo("otro@escom.test", "Asunto", "Hola") is False
    assert "HTTP 403" in caplog.text
    assert "dominio" in caplog.text


@pytest.mark.parametrize(
    "falla",
    [
        _error_http(401, {"message": "API key is invalid"}),
        _error_http(429, {"message": "daily_quota_exceeded"}),
        urllib.error.URLError("sin red"),
        TimeoutError("lento"),
    ],
)
def test_errores_de_resend_no_truenan(app, resend, falla):
    def responder(req):
        raise falla

    resend["respuesta"] = responder
    assert enviar_correo("ana@escom.test", "Asunto", "Hola") is False


def test_recuperar_manda_enlace_y_codigo_por_resend(client, crear_usuario, resend):
    crear_usuario("ana@escom.test")

    res = client.post("/api/auth/recuperar", json={"correo": "ana@escom.test"})

    assert res.status_code == 200 and set(res.get_json()) == {"mensaje"}
    (peticion,) = resend["peticiones"]
    enviado = json.loads(peticion.data)
    assert enviado["to"] == ["ana@escom.test"]
    assert re.search(r"http://frontend\.test/recuperar\?token=[\w-]+", enviado["text"])
    assert re.search(r"pantalla de recuperación: \d{6}", enviado["text"])


def test_si_resend_falla_la_respuesta_no_cambia(client, crear_usuario, resend):
    crear_usuario("ana@escom.test")

    def responder(req):
        raise _error_http(403, {"message": "domain not verified"})

    resend["respuesta"] = responder
    res = client.post("/api/auth/recuperar", json={"correo": "ana@escom.test"})

    # No revela si la cuenta existe ni detalles del proveedor
    assert res.status_code == 200
    assert set(res.get_json()) == {"mensaje"}


def test_el_login_solo_pide_correo_y_contrasena(client, crear_usuario, resend):
    crear_usuario("ana@escom.test")

    res = client.post("/api/auth/login", json={"correo": "ana@escom.test", "password": "Segura2026"})

    assert res.status_code == 200 and res.get_json()["token"]
    assert resend["peticiones"] == []  # iniciar sesión nunca manda correos
