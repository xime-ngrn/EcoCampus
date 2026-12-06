"""RF3 · Restablecer contraseña: enlace o código por correo, nueva contraseña, la anterior deja de servir."""

import re
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import TokenRecuperacion


def _solicitar(client, correo):
    return client.post("/api/auth/recuperar", json={"correo": correo})


def _token_y_codigo(correo_enviado):
    cuerpo = correo_enviado["cuerpo"]
    token = re.search(r"/recuperar\?token=([\w-]+)", cuerpo).group(1)
    codigo = re.search(r"código en la pantalla de recuperación: (\d{6})", cuerpo).group(1)
    return token, codigo


def test_la_respuesta_no_incluye_token_ni_codigo(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")

    res = _solicitar(client, "ana@escom.test")

    assert res.status_code == 200
    assert set(res.get_json()) == {"mensaje"}
    assert len(correos) == 1 and correos[0]["para"] == "ana@escom.test"
    assert "http://frontend.test/recuperar?token=" in correos[0]["cuerpo"]


def test_correo_no_registrado_responde_igual_y_no_envia_nada(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")

    registrado = _solicitar(client, "ana@escom.test").get_json()
    desconocido = _solicitar(client, "nadie@escom.test").get_json()

    assert registrado == desconocido
    assert len(correos) == 1


def test_cuenta_inactiva_no_recibe_correo(client, crear_usuario, correos):
    crear_usuario("baja@escom.test", estado="INACTIVA")
    assert _solicitar(client, "baja@escom.test").status_code == 200
    assert correos == []


def test_correo_con_formato_invalido(client):
    assert _solicitar(client, "no-es-correo").status_code == 400


def test_flujo_por_enlace_cambia_la_contrasena_y_la_anterior_deja_de_servir(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")
    _solicitar(client, "ana@escom.test")
    token, _ = _token_y_codigo(correos[0])

    assert client.post("/api/auth/validar-codigo", json={"token": token}).status_code == 200
    res = client.post("/api/auth/restablecer", json={"token": token, "nueva_contrasena": "Nueva2026x"})
    assert res.status_code == 200

    viejo = client.post("/api/auth/login", json={"correo": "ana@escom.test", "password": "Segura2026"})
    nuevo = client.post("/api/auth/login", json={"correo": "ana@escom.test", "password": "Nueva2026x"})
    assert viejo.status_code == 401
    assert nuevo.status_code == 200

    # El enlace es de un solo uso
    otra_vez = client.post("/api/auth/restablecer", json={"token": token, "nueva_contrasena": "Otra2026xx"})
    assert otra_vez.status_code == 400


def test_flujo_por_codigo_requiere_el_correo(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")
    _solicitar(client, "ana@escom.test")
    token, codigo = _token_y_codigo(correos[0])

    # Un código "suelto" no basta: siempre va ligado al correo
    assert client.post("/api/auth/validar-codigo", json={"codigo": codigo}).status_code == 400
    assert client.post("/api/auth/restablecer", json={"codigo": codigo, "nueva_contrasena": "Nueva2026x"}).status_code == 400

    res = client.post("/api/auth/validar-codigo", json={"correo": "ana@escom.test", "codigo": codigo})
    assert res.status_code == 200
    assert res.get_json()["token"] == token


def test_cinco_codigos_incorrectos_invalidan_la_solicitud(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")
    _solicitar(client, "ana@escom.test")
    token, codigo = _token_y_codigo(correos[0])
    incorrecto = f"{(int(codigo) + 1) % 1_000_000:06d}"

    for _ in range(5):
        res = client.post("/api/auth/validar-codigo", json={"correo": "ana@escom.test", "codigo": incorrecto})
        assert res.status_code == 400

    correcto = client.post("/api/auth/validar-codigo", json={"correo": "ana@escom.test", "codigo": codigo})
    assert correcto.status_code == 400
    assert client.post("/api/auth/validar-codigo", json={"token": token}).status_code == 400


def test_una_solicitud_nueva_invalida_la_anterior(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")
    _solicitar(client, "ana@escom.test")
    _solicitar(client, "ana@escom.test")
    token_viejo, _ = _token_y_codigo(correos[0])
    token_nuevo, _ = _token_y_codigo(correos[1])

    assert client.post("/api/auth/validar-codigo", json={"token": token_viejo}).status_code == 400
    assert client.post("/api/auth/validar-codigo", json={"token": token_nuevo}).status_code == 200


def test_enlace_vencido(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")
    _solicitar(client, "ana@escom.test")
    token, _ = _token_y_codigo(correos[0])
    rec = TokenRecuperacion.query.filter_by(token=token).one()
    rec.fecha_expiracion = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.session.commit()

    assert client.post("/api/auth/validar-codigo", json={"token": token}).status_code == 400


def test_contrasena_debil_se_rechaza_y_el_enlace_sigue_sirviendo(client, crear_usuario, correos):
    crear_usuario("ana@escom.test")
    _solicitar(client, "ana@escom.test")
    token, _ = _token_y_codigo(correos[0])

    for debil in ("corta1A", "sinmayuscula1", "SinNumeroAqui", "A1" + "x" * 80):
        res = client.post("/api/auth/restablecer", json={"token": token, "nueva_contrasena": debil})
        assert res.status_code == 400

    assert client.post("/api/auth/restablecer", json={"token": token, "nueva_contrasena": "Valida2026"}).status_code == 200


def test_restablecer_cierra_las_sesiones_abiertas(client, crear_usuario, iniciar_sesion, correos):
    crear_usuario("ana@escom.test")
    headers = iniciar_sesion("ana@escom.test")
    _solicitar(client, "ana@escom.test")
    token, _ = _token_y_codigo(correos[0])

    client.post("/api/auth/restablecer", json={"token": token, "nueva_contrasena": "Nueva2026x"})

    assert client.get("/api/auth/me", headers=headers).status_code == 401
