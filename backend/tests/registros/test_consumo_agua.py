"""RF7 · Registrar consumo de agua (lectura directa o estimación proxy).

Usa las fixtures de tests/registros/conftest.py: el periodo «abierto» tiene 100 alumnos y 80 días
hábiles, y el recurso AGUA acepta de 10 a 5,000 m³.
"""

import json

import pytest
from sqlalchemy import text

from app.extensions import db


@pytest.fixture
def factor_agua(catalogo):
    """Factor vigente del agua con la dotación del IMTA (50 L por alumno al día), como seed.py."""
    id_factor = db.session.execute(
        text(
            "INSERT INTO factor_emision_conversion (id_recurso, valor_factor, unidad_factor, "
            "alcance, fuente_oficial, fecha_vigencia, es_vigente, parametros_proxy) "
            "VALUES (:r, 0.344, 'kg CO2e/m3', 'ALCANCE_3', 'CONAGUA / IMTA', '2026-01-01', 1, :p)"
        ),
        {"r": catalogo["recursos"]["AGUA"], "p": '{"dotacion_litros_alumno_dia": 50}'},
    ).lastrowid
    db.session.commit()
    return id_factor


@pytest.fixture
def capturar_agua(client, sesion, catalogo, periodos, factor_agua):
    """capturar_agua(cambios, quien="capturista") → respuesta de POST /api/registros/agua."""
    headers = {}

    def _capturar(cambios=None, quien="capturista"):
        if quien not in headers:
            headers[quien] = sesion(quien)
        cuerpo = {
            "periodoId": periodos["abierto"],
            "recursoId": catalogo["recursos"]["AGUA"],
            "areaId": catalogo["areas"]["Biblioteca"],
            "metodo": "LECTURA_DIRECTA",
            "lecturaInicial": 1250.5,
            "lecturaFinal": 1280.75,
            "observaciones": "",
        }
        cuerpo.update(cambios or {})
        return client.post("/api/registros/agua", json=cuerpo, headers=headers[quien])

    return _capturar


def test_lectura_directa_guarda_folio_huella_y_bitacora(capturar_agua, fila, factor_agua, usuarios):
    r = capturar_agua()
    assert r.status_code == 201, r.get_json()
    registro = r.get_json()
    assert registro["folio"] == f"AGU-{registro['id']:06d}"
    assert registro["cantidad"] == 30.25
    assert registro["unidad"] == "m3"
    assert registro["tipoIngreso"] == "LECTURA_DIRECTA"
    assert registro["kgCO2e"] == pytest.approx(10.406)  # 30.25 m³ × 0.344
    assert registro["validacion"] == "valido"

    huella = fila("SELECT * FROM huella_carbono WHERE id_registro = :i", i=registro["id"])
    assert huella["id_factor"] == factor_agua
    assert float(huella["emision_kg_co2e"]) == pytest.approx(10.406)

    bitacora = fila("SELECT * FROM bitacora WHERE accion = 'CREAR'")
    assert bitacora["id_usuario"] == usuarios["capturista"]
    assert json.loads(bitacora["valor_nuevo"])["folio"] == registro["folio"]


def test_estimacion_proxy_queda_como_estimado_en_el_historial(capturar_agua, client, sesion):
    r = capturar_agua({"metodo": "PROXY", "lecturaInicial": None, "lecturaFinal": None})
    assert r.status_code == 201, r.get_json()
    registro = r.get_json()
    assert registro["cantidad"] == 400.0  # 50 L × 100 alumnos × 80 días / 1000
    assert registro["tipoIngreso"] == "ESTIMACION_PROXY"
    assert registro["variablesActividadProxy"]["dotacion_litros_alumno_dia"] == 50

    # RF22 distingue medido/estimado por el tipo de ingreso guardado
    historial = client.get("/api/historial?tipoIngreso=estimado", headers=sesion("admin")).get_json()
    assert [i["folio"] for i in historial["items"]] == [registro["folio"]]
    assert historial["items"][0]["tipoIngreso"] == "estimado"


def test_un_solo_registro_vigente_por_area_y_periodo(capturar_agua, catalogo):
    assert capturar_agua().status_code == 201
    r = capturar_agua({"metodo": "PROXY"})
    assert r.status_code == 409
    assert "Ya existe un registro de agua de «Biblioteca»" in r.get_json()["mensaje"]
    # Otra área del mismo periodo sí se puede capturar
    assert capturar_agua({"areaId": catalogo["areas"]["CFE - Campus"]}).status_code == 201


def test_periodo_cerrado(capturar_agua, periodos):
    r = capturar_agua({"periodoId": periodos["base"]})
    assert r.status_code == 409


@pytest.mark.parametrize(
    ("cambios", "estado"),
    [
        ({"lecturaFinal": 1250.5}, 422),  # la final no es mayor que la inicial
        ({"lecturaInicial": 0, "lecturaFinal": 5}, 422),  # 5 m³: debajo del rango (10 a 5,000)
        ({"lecturaInicial": "abc"}, 422),
        ({"metodo": "OTRO"}, 422),
        ({"metodo": None}, 422),
        ({"areaId": 999}, 404),
        ({"areaId": None}, 422),
    ],
)
def test_validaciones(capturar_agua, cambios, estado):
    assert capturar_agua(cambios).status_code == estado


def test_fuera_de_rango_se_acepta_solo_con_justificacion(capturar_agua):
    """RF12: fuera del rango de RF6 se guarda si trae observaciones y queda marcado."""
    cambios = {"lecturaInicial": 0, "lecturaFinal": 5}  # 5 m³: debajo del rango (10 a 5,000)
    r = capturar_agua(cambios)
    assert r.status_code == 422
    assert "fuera del rango esperado (10 a 5,000 m³)" in r.get_json()["mensaje"]
    assert "observaciones" in r.get_json()["errores"]

    r = capturar_agua({**cambios, "observaciones": "El medidor se cambió a mitad del periodo."})
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["validacion"] == "fuera_de_rango_justificado"
    assert r.get_json()["observaciones"] == "El medidor se cambió a mitad del periodo."


def test_solo_acepta_el_recurso_agua(capturar_agua, catalogo):
    r = capturar_agua({"recursoId": catalogo["recursos"]["ELECTRICIDAD"]})
    assert r.status_code == 422
    assert "recursoId" in r.get_json()["errores"]


def test_proxy_sin_dotacion_configurada(capturar_agua, factor_agua):
    db.session.execute(
        text("UPDATE factor_emision_conversion SET parametros_proxy = NULL WHERE id_factor = :i"),
        {"i": factor_agua},
    )
    db.session.commit()
    r = capturar_agua({"metodo": "PROXY"})
    assert r.status_code == 409
    assert "dotación" in r.get_json()["mensaje"]


@pytest.mark.parametrize("quien", ["admin", "directivo"])
def test_solo_el_capturista_registra(capturar_agua, quien):
    assert capturar_agua(quien=quien).status_code == 403


def test_sin_sesion(client, factor_agua):
    assert client.post("/api/registros/agua", json={}).status_code == 401
    assert client.get("/api/registros/areas").status_code == 401


def test_catalogos_del_formulario(client, sesion, catalogo, periodos):
    headers = sesion("capturista")
    areas = client.get("/api/registros/areas", headers=headers).get_json()
    assert [a["nombre"] for a in areas] == ["Biblioteca", "CFE - Campus"]
    recursos = client.get("/api/registros/recursos", headers=headers).get_json()
    assert {r["nombre"] for r in recursos} == {"ELECTRICIDAD", "AGUA"}
    abiertos = client.get("/api/registros/periodos-abiertos", headers=headers).get_json()
    assert {p["id"] for p in abiertos} == {periodos["abierto"], periodos["mensual"]}
