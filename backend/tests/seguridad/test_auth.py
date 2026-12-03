"""RF1 · Iniciar sesión, y el middleware de autenticación y rol (RNF2)."""

from app.models import RegistroBitacora


def test_login_correcto_entrega_token_y_rol_en_minusculas(client, crear_usuario):
    crear_usuario("ana@escom.test", "ADMINISTRADOR")

    res = client.post("/api/auth/login", json={"correo": "  ANA@escom.test ", "password": "Segura2026"})

    assert res.status_code == 200
    datos = res.get_json()
    assert datos["token"]
    assert datos["usuario"]["rol"] == "administrador"  # igual que ROLES en constants/roles.js
    assert datos["usuario"]["estado"] == "activa"
    assert "password_hash" not in datos["usuario"]
    assert datos["usuario"]["ultimoAcceso"]
    assert RegistroBitacora.query.filter_by(accion="INICIAR_SESION").count() == 1


def test_login_con_contrasena_incorrecta_o_correo_inexistente(client, crear_usuario):
    crear_usuario("ana@escom.test")

    for cuerpo in (
        {"correo": "ana@escom.test", "password": "Otra2026"},
        {"correo": "nadie@escom.test", "password": "Segura2026"},
        {"correo": "", "password": ""},
        {},
    ):
        res = client.post("/api/auth/login", json=cuerpo)
        assert res.status_code == 401
        assert res.get_json() == {"mensaje": "Correo o contraseña incorrectos."}


def test_login_con_contrasena_de_mas_de_72_bytes_no_truena(client, crear_usuario):
    crear_usuario("ana@escom.test")
    res = client.post("/api/auth/login", json={"correo": "ana@escom.test", "password": "A1" + "x" * 100})
    assert res.status_code == 401


def test_login_con_tipos_invalidos_no_truena(client, crear_usuario):
    crear_usuario("ana@escom.test")
    res = client.post("/api/auth/login", json={"correo": 123, "password": 456})
    assert res.status_code == 401


def test_login_de_cuenta_inactiva(client, crear_usuario):
    crear_usuario("baja@escom.test", estado="INACTIVA")
    res = client.post("/api/auth/login", json={"correo": "baja@escom.test", "password": "Segura2026"})
    assert res.status_code == 403


def test_me_requiere_token_valido(client, crear_usuario, iniciar_sesion):
    crear_usuario("ana@escom.test")
    headers = iniciar_sesion("ana@escom.test")

    assert client.get("/api/auth/me", headers=headers).get_json()["usuario"]["correo"] == "ana@escom.test"
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer basura"}).status_code == 401


def test_logout_revoca_el_token(client, crear_usuario, iniciar_sesion):
    crear_usuario("ana@escom.test")
    headers = iniciar_sesion("ana@escom.test")

    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_rol_sin_permiso_recibe_403(client, crear_usuario, iniciar_sesion):
    crear_usuario("captura@escom.test", "CAPTURISTA")
    headers = iniciar_sesion("captura@escom.test")

    res = client.get("/api/usuarios", headers=headers)

    assert res.status_code == 403
    assert "mensaje" in res.get_json()
