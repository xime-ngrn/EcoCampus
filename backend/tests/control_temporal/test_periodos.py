"""RF5: periodos de registro y la regla de periodo abierto."""

from datetime import date

import pytest
from sqlalchemy import text

from app.services.errores import ReglaNegocioError
from app.services.periodos import exigir_periodo_abierto, periodo_abierto_para_fecha


def crear(client, headers, datos):
    return client.post("/api/periodos", json=datos, headers=headers)


def bitacora(bd):
    return [f.accion for f in bd.session.execute(text("SELECT accion FROM bitacora ORDER BY id_bitacora"))]


# ------------------------------------------------------------------- creación
def test_crear_periodo_valido(client, admin, datos_periodo):
    r = crear(client, admin, datos_periodo)
    assert r.status_code == 201
    p = r.get_json()
    assert (p["estado"], p["tipo"]) == ("abierto", "semestral")
    assert p["poblacionTotal"] == 2900 + 185 + 92
    assert p["diasHabiles"] == 80


def test_se_guarda_en_la_tabla_del_esquema(client, bd, admin, datos_periodo):
    crear(client, admin, datos_periodo)
    fila = bd.session.execute(
        text("SELECT nombre_periodo, tipo_periodo, estado, poblacion_paae FROM periodo_registro")
    ).one()
    assert tuple(fila) == ("Ago-Dic 2026", "SEMESTRAL", "ABIERTO", 92)


@pytest.mark.parametrize(
    "cambio, campo",
    [
        ({"fechaInicio": "2026-12-18", "fechaFin": "2026-08-31"}, "fechaFin"),
        ({"fechaInicio": "2026-08-31", "fechaFin": "2026-08-31"}, "fechaFin"),
        ({"tipo": "mensual"}, "fechaFin"),  # 110 días no caben en un mes
        ({"tipo": "anual"}, "tipo"),
        ({"nombre": "   "}, "nombre"),
        ({"nombre": "x" * 51}, "nombre"),
        ({"fechaInicio": "31/08/2026"}, "fechaInicio"),
        ({"diasHabiles": 0}, "diasHabiles"),
        ({"diasHabiles": 500}, "diasHabiles"),
        ({"poblacionAlumnos": -1}, "poblacionAlumnos"),
        ({"poblacionDocentes": "mucho"}, "poblacionDocentes"),
        ({"poblacionAlumnos": 0, "poblacionDocentes": 0, "poblacionPaae": 0}, "poblacionAlumnos"),
    ],
)
def test_validaciones_rechazan_datos_incoherentes(client, admin, datos_periodo, cambio, campo):
    datos_periodo.update(cambio)
    r = crear(client, admin, datos_periodo)
    assert r.status_code == 422
    assert campo in r.get_json()["errores"]
    assert client.get("/api/periodos", headers=admin).get_json() == []


# ------------------------------------------------------------------ traslapes
def test_rechaza_periodo_traslapado(client, admin, datos_periodo):
    crear(client, admin, datos_periodo)
    otro = dict(datos_periodo, nombre="Otro", fechaInicio="2026-12-18", fechaFin="2027-01-10",
                tipo="mensual", diasHabiles=10)  # comparte el 18 de diciembre
    r = crear(client, admin, otro)
    assert r.status_code == 409
    assert "se traslapan" in r.get_json()["mensaje"]


def test_periodos_contiguos_no_se_traslapan(client, admin, datos_periodo):
    crear(client, admin, datos_periodo)
    siguiente = dict(datos_periodo, nombre="Ene 2027", fechaInicio="2026-12-19",
                     fechaFin="2027-01-18", tipo="mensual", diasHabiles=15)
    assert crear(client, admin, siguiente).status_code == 201


def test_rechaza_nombre_duplicado(client, admin, datos_periodo):
    crear(client, admin, datos_periodo)
    otro = dict(datos_periodo, fechaInicio="2027-02-01", fechaFin="2027-06-01")
    r = crear(client, admin, otro)
    assert r.status_code == 409
    assert "nombre" in r.get_json()["errores"]


# ---------------------------------------------------------------- modificación
def test_modificar_no_choca_consigo_mismo(client, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    r = client.put(f"/api/periodos/{pid}", json={"diasHabiles": 75, "fechaFin": "2026-12-15"}, headers=admin)
    assert r.status_code == 200
    assert r.get_json()["diasHabiles"] == 75


def test_modificar_no_puede_traslapar_con_otro(client, admin, datos_periodo):
    crear(client, admin, datos_periodo)
    b = crear(client, admin, dict(datos_periodo, nombre="Feb 2027", fechaInicio="2027-02-01",
                                  fechaFin="2027-06-01")).get_json()
    r = client.put(f"/api/periodos/{b['id']}", json={"fechaInicio": "2026-12-01"}, headers=admin)
    assert r.status_code == 409


def test_periodo_cerrado_no_se_modifica(client, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    client.post(f"/api/periodos/{pid}/cerrar", headers=admin)
    r = client.put(f"/api/periodos/{pid}", json={"diasHabiles": 70}, headers=admin)
    assert r.status_code == 409
    assert "cerrado" in r.get_json()["mensaje"]


def test_con_registros_no_cambian_las_fechas(client, bd, admin, usuarios, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    rec = bd.session.execute(text(
        "INSERT INTO cat_recurso_residuo (nombre, unidad_medida, rango_max) VALUES ('Agua','m3',9999)")).lastrowid
    area = bd.session.execute(text(
        "INSERT INTO area_edificio (nombre_area, tipo_espacio) VALUES ('Edificio 1','aula')")).lastrowid
    bd.session.execute(text(
        "INSERT INTO registro_ambiental (id_periodo,id_recurso,id_area,id_usuario_capturista,tipo_ingreso,"
        "cantidad,unidad_capturada) VALUES (:p,:r,:a,:u,'LECTURA_DIRECTA',10,'m3')"),
        {"p": pid, "r": rec, "a": area, "u": usuarios["capturista"]})
    bd.session.commit()

    r = client.put(f"/api/periodos/{pid}", json={"fechaFin": "2026-12-10"}, headers=admin)
    assert r.status_code == 409
    assert "fechaInicio" in r.get_json()["errores"]
    # población y días hábiles sí se pueden ajustar
    assert client.put(f"/api/periodos/{pid}", json={"poblacionAlumnos": 3000}, headers=admin).status_code == 200


# ------------------------------------------------------------ abrir y cerrar
def test_cerrar_y_reabrir(client, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    assert client.post(f"/api/periodos/{pid}/cerrar", headers=admin).get_json()["estado"] == "cerrado"
    assert client.post(f"/api/periodos/{pid}/cerrar", headers=admin).status_code == 409
    assert client.post(f"/api/periodos/{pid}/abrir", headers=admin).get_json()["estado"] == "abierto"
    assert client.post(f"/api/periodos/{pid}/abrir", headers=admin).status_code == 409


def test_periodo_inexistente_es_404(client, admin):
    assert client.get("/api/periodos/999", headers=admin).status_code == 404
    assert client.post("/api/periodos/999/cerrar", headers=admin).status_code == 404


def test_filtrar_por_estado_y_tipo(client, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    assert len(client.get("/api/periodos?estado=abierto&tipo=semestral", headers=admin).get_json()) == 1
    client.post(f"/api/periodos/{pid}/cerrar", headers=admin)
    assert client.get("/api/periodos?estado=abierto", headers=admin).get_json() == []
    assert client.get("/api/periodos?estado=roto", headers=admin).status_code == 422
    assert client.get("/api/periodos?tipo=anual", headers=admin).status_code == 422


def test_cuerpo_invalido_es_400(client, admin):
    r = client.post("/api/periodos", data="no es json", headers=admin)
    assert r.status_code == 400


def test_acciones_quedan_en_bitacora(client, bd, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    client.put(f"/api/periodos/{pid}", json={"diasHabiles": 70}, headers=admin)
    client.post(f"/api/periodos/{pid}/cerrar", headers=admin)
    assert bitacora(bd) == ["CREAR", "MODIFICAR", "CERRAR"]
    cambio = bd.session.execute(
        text("SELECT valor_anterior, valor_nuevo FROM bitacora WHERE accion = 'MODIFICAR'")).one()
    assert '"diasHabiles": 80' in cambio.valor_anterior and '"diasHabiles": 70' in cambio.valor_nuevo


def test_sin_cambios_no_genera_asiento(client, bd, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    client.put(f"/api/periodos/{pid}", json={"diasHabiles": 80}, headers=admin)
    assert bitacora(bd) == ["CREAR"]


# -------------------------------------------------------------------- permisos
def test_solo_el_administrador_gestiona(client, abrir_sesion, admin, datos_periodo):
    for rol in ("capturista", "directivo"):
        h = abrir_sesion(rol)
        assert crear(client, h, datos_periodo).status_code == 403
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    cap = abrir_sesion("capturista")
    assert client.put(f"/api/periodos/{pid}", json={}, headers=cap).status_code == 403
    assert client.post(f"/api/periodos/{pid}/cerrar", headers=cap).status_code == 403
    assert client.post(f"/api/periodos/{pid}/abrir", headers=cap).status_code == 403


def test_cualquier_rol_puede_consultar(client, abrir_sesion, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    for rol in ("administrador", "capturista", "directivo"):
        h = abrir_sesion(rol)
        assert client.get("/api/periodos", headers=h).status_code == 200
        assert client.get(f"/api/periodos/{pid}", headers=h).status_code == 200


def test_sin_token_no_hay_acceso(client, bd):
    assert client.get("/api/periodos").status_code == 401
    assert client.post("/api/periodos", json={}).status_code == 401


# ------------------------------------------- regla reutilizable de captura
def test_exigir_periodo_abierto(app, client, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    assert exigir_periodo_abierto(pid).id == pid

    client.post(f"/api/periodos/{pid}/cerrar", headers=admin)
    with pytest.raises(ReglaNegocioError) as e:
        exigir_periodo_abierto(pid)
    assert e.value.status == 409 and "cerrado" in e.value.mensaje

    with pytest.raises(ReglaNegocioError) as e:
        exigir_periodo_abierto(9999)
    assert e.value.status == 404


def test_exigir_periodo_abierto_se_convierte_en_respuesta_http(app, client, admin, datos_periodo):
    """Un módulo de captura que la llame no necesita capturar el error."""
    periodo = {}

    @app.post("/api/_prueba_captura")  # se registra antes de la primera petición
    def captura():
        exigir_periodo_abierto(periodo["id"])
        return {"ok": True}

    periodo["id"] = crear(client, admin, datos_periodo).get_json()["id"]
    assert client.post("/api/_prueba_captura").status_code == 200  # abierto: pasa

    client.post(f"/api/periodos/{periodo['id']}/cerrar", headers=admin)
    r = client.post("/api/_prueba_captura")
    assert r.status_code == 409
    assert "solo se captura en periodos abiertos" in r.get_json()["mensaje"]


def test_periodo_abierto_para_fecha(client, admin, datos_periodo):
    pid = crear(client, admin, datos_periodo).get_json()["id"]
    assert periodo_abierto_para_fecha(date(2026, 10, 1)).id == pid
    assert periodo_abierto_para_fecha(date(2027, 1, 1)) is None
    client.post(f"/api/periodos/{pid}/cerrar", headers=admin)
    assert periodo_abierto_para_fecha(date(2026, 10, 1)) is None
