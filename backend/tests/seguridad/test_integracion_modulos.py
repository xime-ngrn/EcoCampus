"""Módulo 1 + Módulo 2: el token de /api/auth/login sirve en las rutas de periodos, el cierre de
sesión (RF2) lo revoca y los roles se respetan con el middleware único."""

from app.models import RegistroBitacora, Sesion

PERIODO = {
    "nombre": "Ene-Jun 2027",
    "tipo": "semestral",
    "fechaInicio": "2027-01-11",
    "fechaFin": "2027-06-25",
    "poblacionAlumnos": 3000,
    "poblacionDocentes": 190,
    "poblacionPaae": 95,
    "diasHabiles": 90,
}


def test_token_del_login_sirve_en_periodos_y_respeta_el_rol(client, crear_usuario, iniciar_sesion, admin):
    crear_usuario("captura@escom.test", "CAPTURISTA")
    capturista = iniciar_sesion("captura@escom.test")

    assert client.get("/api/periodos", headers=capturista).status_code == 200
    assert client.post("/api/periodos", json=PERIODO, headers=capturista).status_code == 403

    creado = client.post("/api/periodos", json=PERIODO, headers=admin)
    assert creado.status_code == 201
    asiento = RegistroBitacora.query.filter_by(accion="CREAR", entidad="periodo_registro").one()
    yo = client.get("/api/auth/me", headers=admin).get_json()["usuario"]
    assert asiento.id_usuario == yo["id"]


def test_cierre_de_sesion_revoca_el_token_del_login(client, crear_usuario, iniciar_sesion):
    crear_usuario("ana@escom.test")
    headers = iniciar_sesion("ana@escom.test")

    res = client.post("/api/auth/logout", headers=headers)

    assert res.status_code == 200
    assert client.get("/api/periodos", headers=headers).get_json()["mensaje"].startswith("La sesión fue cerrada")
    assert RegistroBitacora.query.filter_by(accion="CERRAR_SESION", entidad="sesion").count() == 1


def test_dos_inicios_de_sesion_seguidos_dan_tokens_distintos(client, crear_usuario, iniciar_sesion):
    crear_usuario("ana@escom.test")

    a = iniciar_sesion("ana@escom.test")
    b = iniciar_sesion("ana@escom.test")

    assert a != b
    assert Sesion.query.count() == 2
    client.post("/api/auth/logout", headers=a)
    assert client.get("/api/auth/me", headers=b).status_code == 200


def test_cuenta_dada_de_baja_ya_no_entra_a_periodos(client, admin, crear_usuario, iniciar_sesion):
    u = crear_usuario("luis@escom.test")
    headers = iniciar_sesion("luis@escom.test")

    client.put(f"/api/usuarios/{u.id_usuario}", json={"estado": "inactiva"}, headers=admin)

    assert client.get("/api/periodos", headers=headers).status_code == 401
