"""RF2 y verificación de sesión/rol (RNF2)."""

import pytest
from sqlalchemy import text


def test_logout_revoca_el_token(client, abrir_sesion):
    headers = abrir_sesion("capturista")
    assert client.get("/api/periodos", headers=headers).status_code == 200

    r = client.post("/api/auth/logout", headers=headers)
    assert r.status_code == 200
    assert "mensaje" in r.get_json()

    reuso = client.get("/api/periodos", headers=headers)
    assert reuso.status_code == 401
    assert "cerrada" in reuso.get_json()["mensaje"]
    assert client.post("/api/auth/logout", headers=headers).status_code == 401


def test_logout_solo_cierra_la_sesion_actual(client, abrir_sesion):
    a, b = abrir_sesion("administrador"), abrir_sesion("administrador")
    client.post("/api/auth/logout", headers=a)
    assert client.get("/api/periodos", headers=a).status_code == 401
    assert client.get("/api/periodos", headers=b).status_code == 200


def test_logout_marca_la_fila_y_deja_bitacora(client, bd, abrir_sesion):
    client.post("/api/auth/logout", headers=abrir_sesion("directivo"))
    assert bd.session.execute(text("SELECT revocada FROM sesion")).scalar() in (1, True)
    asiento = bd.session.execute(text("SELECT accion, entidad, id_usuario FROM bitacora")).one()
    assert (asiento.accion, asiento.entidad) == ("CERRAR_SESION", "sesion")


def test_logout_sin_token_es_401(client, bd):
    r = client.post("/api/auth/logout")
    assert r.status_code == 401
    assert r.get_json()["mensaje"] == "Debes iniciar sesión."


@pytest.mark.parametrize("encabezado", ["Bearer no-existe", "Basic abc", "Bearer", "token-suelto"])
def test_tokens_invalidos_son_401(client, bd, encabezado):
    r = client.get("/api/periodos", headers={"Authorization": encabezado})
    assert r.status_code == 401


def test_sesion_vencida_es_401(client, abrir_sesion, ahora):
    headers = abrir_sesion("administrador", expira_en=ahora(hours=-1))
    r = client.get("/api/periodos", headers=headers)
    assert r.status_code == 401
    assert "expiró" in r.get_json()["mensaje"]


def test_cuenta_inactiva_es_401(client, bd, abrir_sesion, usuarios):
    headers = abrir_sesion("administrador")
    bd.session.execute(
        text("UPDATE usuario SET estado_cuenta = 'BAJA' WHERE id_usuario = :u"),
        {"u": usuarios["administrador"]},
    )
    bd.session.commit()
    assert client.get("/api/periodos", headers=headers).status_code == 401
