"""RF22: historial de registros."""

import pytest
from sqlalchemy import text


@pytest.fixture
def datos(bd, usuarios):
    """5 registros en 2 periodos, de distinto tipo, ingreso y capturista."""
    s = bd.session
    ids = {}
    for nombre, ini, fin in (("P1", "2026-02-02", "2026-06-12"), ("P2", "2026-08-31", "2026-12-18")):
        ids[nombre] = s.execute(text(
            "INSERT INTO periodo_registro (nombre_periodo,tipo_periodo,fecha_inicio,fecha_fin,dias_habiles) "
            "VALUES (:n,'SEMESTRAL',:i,:f,80)"), {"n": nombre, "i": ini, "f": fin}).lastrowid
    rec = {n: s.execute(text(
        "INSERT INTO cat_recurso_residuo (nombre,unidad_medida,rango_max) VALUES (:n,'u',99999)"),
        {"n": n}).lastrowid for n in ("Agua potable", "Electricidad", "Papel", "Residuos orgánicos")}
    area = s.execute(text("INSERT INTO area_edificio (nombre_area,tipo_espacio) VALUES ('A','aula')")).lastrowid
    cap, adm = usuarios["capturista"], usuarios["administrador"]
    filas = [  # recurso, periodo, ingreso, cantidad, destino, quien, fecha
        ("Agua potable", "P1", "LECTURA_DIRECTA", 10, None, cap, "2026-03-01 10:00:00"),
        ("Agua potable", "P1", "ESTIMACION_PROXY", 20, None, cap, "2026-03-02 10:00:00"),
        ("Electricidad", "P2", "LECTURA_DIRECTA", 30, None, adm, "2026-09-01 10:00:00"),
        ("Papel", "P2", "ESTIMACION_PROXY", 40, None, cap, "2026-09-02 10:00:00"),
        ("Residuos orgánicos", "P2", "LECTURA_DIRECTA", 50.5, "COMPOSTA", cap, "2026-09-03 10:00:00"),
    ]
    for r, p, ing, cant, dest, quien, fecha in filas:
        s.execute(text(
            "INSERT INTO registro_ambiental (id_periodo,id_recurso,id_area,id_usuario_capturista,tipo_ingreso,"
            "cantidad,unidad_capturada,destino_residuo,fecha_registro) VALUES (:p,:r,:a,:u,:i,:c,'u',:d,:f)"),
            {"p": ids[p], "r": rec[r], "a": area, "u": quien, "i": ing, "c": cant, "d": dest, "f": fecha})
    s.commit()
    return ids


def consultar(client, headers, query=""):
    return client.get(f"/api/historial{query}", headers=headers)


def test_lista_todo_mas_reciente_primero_con_capturista(client, abrir_sesion, datos):
    cuerpo = consultar(client, abrir_sesion("capturista")).get_json()
    assert cuerpo["total"] == 5
    primero = cuerpo["items"][0]
    assert (primero["tipo"], primero["cantidad"], primero["periodo"]["nombre"]) == ("residuos", 50.5, "P2")
    assert primero["capturista"]["nombre"] == "Usuario Capturista"
    assert cuerpo["items"][2]["capturista"]["nombre"] == "Usuario Administrador"
    assert [i["tipo"] for i in cuerpo["items"]] == ["residuos", "papel", "electricidad", "agua", "agua"]


def test_normaliza_tipo_de_ingreso(client, abrir_sesion, datos):
    items = consultar(client, abrir_sesion("administrador")).get_json()["items"]
    assert [i["tipoIngreso"] for i in items] == ["medido", "estimado", "medido", "estimado", "medido"]


def test_filtros_individuales(client, abrir_sesion, datos):
    h = abrir_sesion("administrador")
    assert consultar(client, h, "?tipo=agua").get_json()["total"] == 2
    assert consultar(client, h, "?tipo=residuos").get_json()["total"] == 1
    assert consultar(client, h, "?tipoIngreso=medido").get_json()["total"] == 3
    assert consultar(client, h, "?tipoIngreso=estimado").get_json()["total"] == 2
    assert consultar(client, h, f"?periodoId={datos['P2']}").get_json()["total"] == 3


def test_filtros_combinados(client, abrir_sesion, datos):
    h = abrir_sesion("administrador")
    items = consultar(client, h, f"?tipo=agua&tipoIngreso=estimado&periodoId={datos['P1']}").get_json()["items"]
    assert len(items) == 1 and items[0]["cantidad"] == 20


def test_sin_resultados(client, abrir_sesion, datos):
    r = consultar(client, abrir_sesion("administrador"), f"?tipo=papel&periodoId={datos['P1']}").get_json()
    assert (r["items"], r["total"], r["paginas"]) == ([], 0, 1)


def test_paginacion(client, abrir_sesion, datos):
    h = abrir_sesion("administrador")
    p1 = consultar(client, h, "?porPagina=2&pagina=1").get_json()
    p3 = consultar(client, h, "?porPagina=2&pagina=3").get_json()
    assert (len(p1["items"]), p1["paginas"], len(p3["items"])) == (2, 3, 1)


@pytest.mark.parametrize("query", [
    "?tipo=plutonio", "?tipoIngreso=adivinado", "?pagina=0", "?porPagina=abc", "?periodoId=x",
])
def test_filtros_invalidos_son_422(client, abrir_sesion, datos, query):
    assert consultar(client, abrir_sesion("administrador"), query).status_code == 422


def test_periodo_inexistente_es_404(client, abrir_sesion, datos):
    assert consultar(client, abrir_sesion("administrador"), "?periodoId=999").status_code == 404


def test_texto_con_sql_no_inyecta(client, abrir_sesion, datos):
    h = abrir_sesion("administrador")
    assert consultar(client, h, "?tipo=agua';DROP TABLE registro_ambiental;--").status_code == 422
    assert consultar(client, h).get_json()["total"] == 5


def test_roles(client, abrir_sesion, datos):
    assert consultar(client, abrir_sesion("administrador")).status_code == 200
    assert consultar(client, abrir_sesion("capturista")).status_code == 200
    assert consultar(client, abrir_sesion("directivo")).status_code == 403
    assert client.get("/api/historial").status_code == 401
