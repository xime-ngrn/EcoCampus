"""RF4 · Gestionar usuarios y roles (solo administrador)."""

import json

from app.models import RegistroBitacora

NUEVO = {
    "nombre": "Mariana Cruz",
    "correo": "m.cruz@escom.test",
    "rol": "capturista",
    "area": "Servicios generales",
    "password": "Inicial2026",
}


def test_listar_y_filtrar(client, admin, crear_usuario):
    crear_usuario("luis@escom.test", "CAPTURISTA", nombre="Luis Ramírez")
    crear_usuario("paty@escom.test", "DIRECTIVO", nombre="Patricia Vega")
    crear_usuario("baja@escom.test", "CAPTURISTA", nombre="Ricardo Peña", estado="INACTIVA")

    todos = client.get("/api/usuarios", headers=admin).get_json()
    assert len(todos) == 4

    capturistas = client.get("/api/usuarios?rol=capturista", headers=admin).get_json()
    assert {u["correo"] for u in capturistas} == {"luis@escom.test", "baja@escom.test"}
    assert all(u["rol"] == "capturista" for u in capturistas)

    inactivos = client.get("/api/usuarios?estado=inactiva", headers=admin).get_json()
    assert [u["correo"] for u in inactivos] == ["baja@escom.test"]

    busqueda = client.get("/api/usuarios?buscar=vega", headers=admin).get_json()
    assert [u["correo"] for u in busqueda] == ["paty@escom.test"]


def test_listar_roles_en_minusculas(client, admin):
    roles = client.get("/api/usuarios/roles", headers=admin).get_json()
    assert [r["nombre"] for r in roles] == ["administrador", "capturista", "directivo"]


def test_crear_usuario(client, admin):
    res = client.post("/api/usuarios", json=NUEVO, headers=admin)

    assert res.status_code == 201
    creado = res.get_json()
    assert creado["rol"] == "capturista" and creado["estado"] == "activa"
    assert RegistroBitacora.query.filter_by(accion="CREAR", entidad="usuario", id_entidad=creado["id"]).count() == 1

    login = client.post("/api/auth/login", json={"correo": NUEVO["correo"], "password": NUEVO["password"]})
    assert login.status_code == 200


def test_no_permite_correos_duplicados(client, admin):
    client.post("/api/usuarios", json=NUEVO, headers=admin)
    res = client.post("/api/usuarios", json={**NUEVO, "correo": "M.CRUZ@escom.test"}, headers=admin)

    assert res.status_code == 409
    assert "correo" in res.get_json()["errores"]


def test_crear_valida_campos(client, admin):
    res = client.post(
        "/api/usuarios",
        json={"nombre": "", "correo": "malo", "rol": "superusuario", "password": "debil"},
        headers=admin,
    )

    assert res.status_code == 400
    assert set(res.get_json()["errores"]) == {"nombre", "correo", "rol", "password"}


def test_editar_rol_y_datos(client, admin, crear_usuario):
    u = crear_usuario("luis@escom.test", "CAPTURISTA")

    res = client.put(
        f"/api/usuarios/{u.id_usuario}",
        json={"rol": "Directivo", "nombre": "Luis R.", "area": "Dirección"},
        headers=admin,
    )

    assert res.status_code == 200
    assert res.get_json()["rol"] == "directivo"
    asiento = RegistroBitacora.query.filter_by(accion="MODIFICAR", id_entidad=u.id_usuario).one()
    assert json.loads(asiento.valor_anterior) == {"nombre": "Luis", "rol": "capturista", "area": "Sistemas"}
    assert json.loads(asiento.valor_nuevo) == {"nombre": "Luis R.", "rol": "directivo", "area": "Dirección"}


def test_desactivar_cierra_sesiones_y_bloquea_el_login(client, admin, crear_usuario, iniciar_sesion):
    u = crear_usuario("luis@escom.test")
    headers_luis = iniciar_sesion("luis@escom.test")

    res = client.put(f"/api/usuarios/{u.id_usuario}", json={"estado": "inactiva"}, headers=admin)

    assert res.status_code == 200 and res.get_json()["estado"] == "inactiva"
    assert client.get("/api/auth/me", headers=headers_luis).status_code == 401
    login = client.post("/api/auth/login", json={"correo": "luis@escom.test", "password": "Segura2026"})
    assert login.status_code == 403

    reactivar = client.put(f"/api/usuarios/{u.id_usuario}", json={"estado": "ACTIVA"}, headers=admin)
    assert reactivar.get_json()["estado"] == "activa"


def test_estado_invalido(client, admin, crear_usuario):
    u = crear_usuario("luis@escom.test")
    res = client.put(f"/api/usuarios/{u.id_usuario}", json={"estado": "borrada"}, headers=admin)
    assert res.status_code == 400


def test_el_admin_no_puede_bloquearse_a_si_mismo(client, admin):
    yo = client.get("/api/auth/me", headers=admin).get_json()["usuario"]

    for cambio in ({"estado": "inactiva"}, {"rol": "capturista"}):
        res = client.put(f"/api/usuarios/{yo['id']}", json=cambio, headers=admin)
        assert res.status_code == 400

    # Sí puede editar sus otros datos
    res = client.put(f"/api/usuarios/{yo['id']}", json={"nombre": "Admin General"}, headers=admin)
    assert res.status_code == 200


def test_editar_a_un_correo_existente(client, admin, crear_usuario):
    crear_usuario("luis@escom.test")
    otra = crear_usuario("ana@escom.test")

    res = client.put(f"/api/usuarios/{otra.id_usuario}", json={"correo": "LUIS@escom.test"}, headers=admin)

    assert res.status_code == 409


def test_editar_usuario_inexistente(client, admin):
    assert client.put("/api/usuarios/999", json={"nombre": "X"}, headers=admin).status_code == 404
