"""RF6 · Gestionar factores de emisión y conversión (con historial)."""

import json

import pytest
from sqlalchemy import text

from app.extensions import db


def _nuevo(catalogo, **cambios):
    datos = {
        "recursoId": catalogo["ELECTRICIDAD"],
        "valor": 0.438,
        "unidad": "kg CO2e/kWh",
        "alcance": "ALCANCE_2",
        "fuente": "CRE, SEN 2025",
        "vigenteDesde": "2026-11-01",
        "parametrosProxy": {"potencia_pc_w": 180},
    }
    datos.update(cambios)
    return datos


# ------------------------------------------------------------------ consultas
def test_listar_en_camel_case(client, sesion, catalogo):
    r = client.get("/api/factores", headers=sesion("capturista"))
    assert r.status_code == 200
    luz = next(f for f in r.get_json() if f["recurso"] == "ELECTRICIDAD")
    assert luz == {
        "id": catalogo["factor_luz"],
        "recursoId": catalogo["ELECTRICIDAD"],
        "recurso": "ELECTRICIDAD",
        "unidadMedida": "kWh",
        "valor": 0.444,
        "unidad": "kg CO2e/kWh",
        "alcance": "ALCANCE_2",
        "fuente": "CRE, SEN 2024",
        "vigenteDesde": "2026-03-01",
        "vigenteHasta": None,
        "esVigente": True,
        "parametrosProxy": {"potencia_pc_w": 200},
    }


def test_filtros(client, admin, catalogo):
    r = client.get(f"/api/factores?recursoId={catalogo['AGUA']}", headers=admin)
    assert [f["recurso"] for f in r.get_json()] == ["AGUA"]
    assert client.get("/api/factores?vigente=false", headers=admin).get_json() == []
    assert client.get("/api/factores?vigente=quizas", headers=admin).status_code == 422


def test_consultar_exige_sesion(client, catalogo):
    assert client.get("/api/factores").status_code == 401
    assert client.get("/api/factores/recursos").status_code == 401


def test_recursos(client, sesion, catalogo):
    recursos = client.get("/api/factores/recursos", headers=sesion("directivo")).get_json()
    assert recursos[0] == {
        "id": catalogo["ELECTRICIDAD"],
        "nombre": "ELECTRICIDAD",
        "categoriaCircular": None,
        "unidadMedida": "kWh",
        "rangoMin": 100.0,
        "rangoMax": 80000.0,
    }


def test_factor_vigente(client, sesion, catalogo):
    r = client.get(f"/api/factores/recurso/{catalogo['ELECTRICIDAD']}/vigente", headers=sesion("capturista"))
    assert r.status_code == 200
    assert r.get_json()["valor"] == 0.444
    assert r.get_json()["recursoDetalle"]["rangoMax"] == 80000.0

    sin_factor = client.get(f"/api/factores/recurso/{catalogo['PAPEL']}/vigente", headers=sesion("capturista"))
    assert sin_factor.status_code == 404
    assert "no tiene un factor vigente" in sin_factor.get_json()["mensaje"]
    assert client.get("/api/factores/recurso/999/vigente", headers=sesion("capturista")).status_code == 404


# ------------------------------------------------------------------ registrar
def test_registrar_cierra_el_anterior_y_deja_historial(client, admin, catalogo, usuarios, fila):
    r = client.post("/api/factores", json=_nuevo(catalogo), headers=admin)
    assert r.status_code == 201, r.get_json()
    nuevo = r.get_json()
    assert nuevo["esVigente"] and nuevo["vigenteDesde"] == "2026-11-01"
    assert nuevo["parametrosProxy"] == {"potencia_pc_w": 180}

    anterior = fila("SELECT * FROM factor_emision_conversion WHERE id_factor = :i", i=catalogo["factor_luz"])
    assert not anterior["es_vigente"]
    assert str(anterior["vigente_hasta"]) == "2026-10-31"

    vigentes = client.get(f"/api/factores?recursoId={catalogo['ELECTRICIDAD']}&vigente=true", headers=admin)
    assert [f["id"] for f in vigentes.get_json()] == [nuevo["id"]]

    bitacora = fila("SELECT * FROM bitacora WHERE accion = 'CREAR'")
    assert bitacora["entidad"] == "factor_emision_conversion"
    assert bitacora["id_usuario"] == usuarios["admin"]
    assert json.loads(bitacora["valor_nuevo"])["valor"] == "0.438"


def test_registrar_primer_factor_de_un_recurso(client, admin, catalogo):
    r = client.post(
        "/api/factores",
        json=_nuevo(catalogo, recursoId=catalogo["PAPEL"], unidad="kg CO2e/kg", alcance="alcance_3"),
        headers=admin,
    )
    assert r.status_code == 201
    assert r.get_json()["alcance"] == "ALCANCE_3"


@pytest.mark.parametrize(
    ("cambio", "campo"),
    [
        ({"valor": 0}, "valor"),
        ({"valor": "abc"}, "valor"),
        ({"unidad": ""}, "unidad"),
        ({"fuente": "x" * 121}, "fuente"),
        ({"alcance": "ALCANCE_9"}, "alcance"),
        ({"parametrosProxy": [1, 2]}, "parametrosProxy"),
        ({"parametrosProxy": "{no es json"}, "parametrosProxy"),
        ({"recursoId": 999}, "recursoId"),
        ({"vigenteDesde": "2026-12-04"}, "vigenteDesde"),  # futura (hoy es 2026-12-03)
        ({"vigenteDesde": "ayer"}, "vigenteDesde"),
        ({"vigenteDesde": "2026-03-01"}, "vigenteDesde"),  # no es posterior al vigente
    ],
)
def test_validaciones_al_registrar(client, admin, catalogo, cambio, campo):
    r = client.post("/api/factores", json=_nuevo(catalogo, **cambio), headers=admin)
    assert r.status_code == 422
    assert campo in r.get_json()["errores"]


def test_no_se_encima_con_el_historial(client, admin, catalogo):
    # El 0.444 queda en el historial hasta el 2026-10-31 y el nuevo se desactiva: ya no hay
    # factor vigente, pero una vigencia desde el 2026-10-15 se encima con el historial
    nuevo = client.post("/api/factores", json=_nuevo(catalogo), headers=admin).get_json()
    client.patch(f"/api/factores/{nuevo['id']}/desactivar", headers=admin)
    r = client.post("/api/factores", json=_nuevo(catalogo, vigenteDesde="2026-10-15"), headers=admin)
    assert r.status_code == 409
    assert "historial" in r.get_json()["mensaje"]


# ------------------------------------------------------------------- editar
def test_editar_factor_vigente(client, admin, catalogo, fila):
    r = client.put(
        f"/api/factores/{catalogo['factor_agua']}",
        json={"valor": 0.35, "unidad": "kg CO2e/m3", "alcance": "ALCANCE_3", "fuente": "CONAGUA 2026"},
        headers=admin,
    )
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["valor"] == 0.35
    assert r.get_json()["vigenteDesde"] == "2026-01-01"  # la vigencia no cambia

    bitacora = fila("SELECT * FROM bitacora WHERE accion = 'MODIFICAR'")
    assert json.loads(bitacora["valor_anterior"])["valor"] == "0.344000"
    assert json.loads(bitacora["valor_nuevo"])["fuente"] == "CONAGUA 2026"


def test_no_se_edita_un_factor_ya_usado_en_la_huella(client, admin, catalogo, usuarios):
    periodo = db.session.execute(
        text(
            "INSERT INTO periodo_registro (nombre_periodo, fecha_inicio, fecha_fin) "
            "VALUES ('Oct 2026', '2026-10-01', '2026-10-31')"
        )
    ).lastrowid
    area = db.session.execute(
        text("INSERT INTO area_edificio (nombre_area, tipo_espacio) VALUES ('Campus', 'General')")
    ).lastrowid
    registro = db.session.execute(
        text(
            "INSERT INTO registro_ambiental (id_periodo, id_recurso, id_area, id_usuario_capturista, "
            "tipo_ingreso, cantidad, unidad_capturada) VALUES (:p, :r, :a, :u, 'LECTURA_DIRECTA', 100, 'kWh')"
        ),
        {"p": periodo, "r": catalogo["ELECTRICIDAD"], "a": area, "u": usuarios["capturista"]},
    ).lastrowid
    db.session.execute(
        text(
            "INSERT INTO huella_carbono (id_registro, id_periodo, id_factor, emision_kg_co2e) "
            "VALUES (:r, :p, :f, 44.4)"
        ),
        {"r": registro, "p": periodo, "f": catalogo["factor_luz"]},
    )
    db.session.commit()

    r = client.put(
        f"/api/factores/{catalogo['factor_luz']}",
        json={"valor": 0.5, "unidad": "kg CO2e/kWh", "alcance": "ALCANCE_2", "fuente": "x"},
        headers=admin,
    )
    assert r.status_code == 409
    assert "huella de carbono" in r.get_json()["mensaje"]


def test_no_se_edita_un_factor_del_historial(client, admin, catalogo):
    client.patch(f"/api/factores/{catalogo['factor_agua']}/desactivar", headers=admin)
    r = client.put(
        f"/api/factores/{catalogo['factor_agua']}",
        json={"valor": 0.35, "unidad": "kg CO2e/m3", "alcance": "ALCANCE_3", "fuente": "x"},
        headers=admin,
    )
    assert r.status_code == 409
    assert client.put("/api/factores/999", json={"valor": 1, "unidad": "u", "alcance": "ALCANCE_1", "fuente": "f"}, headers=admin).status_code == 404


# --------------------------------------------------------- desactivar y reactivar
def test_desactivar_y_reactivar(client, admin, catalogo, fila):
    r = client.patch(f"/api/factores/{catalogo['factor_agua']}/desactivar", headers=admin)
    assert r.status_code == 200
    assert r.get_json()["esVigente"] is False
    assert r.get_json()["vigenteHasta"] == "2026-12-02"  # ayer
    assert client.patch(f"/api/factores/{catalogo['factor_agua']}/desactivar", headers=admin).status_code == 409

    r = client.post(f"/api/factores/{catalogo['factor_agua']}/reactivar", headers=admin)
    assert r.status_code == 201
    nuevo = r.get_json()
    assert nuevo["factorOrigenId"] == catalogo["factor_agua"]
    assert nuevo["id"] != catalogo["factor_agua"]
    assert nuevo["vigenteDesde"] == "2026-12-03" and nuevo["valor"] == 0.344

    origen = fila("SELECT * FROM factor_emision_conversion WHERE id_factor = :i", i=catalogo["factor_agua"])
    assert not origen["es_vigente"]  # el original se queda en el historial
    acciones = [f["accion"] for f in db.session.execute(text("SELECT accion FROM bitacora ORDER BY id_bitacora")).mappings()]
    assert acciones == ["DESACTIVAR", "REACTIVAR"]


def test_no_se_reactiva_si_ya_hay_uno_vigente(client, admin, catalogo):
    client.post("/api/factores", json=_nuevo(catalogo), headers=admin)  # el 0.444 pasa al historial
    r = client.post(f"/api/factores/{catalogo['factor_luz']}/reactivar", headers=admin)
    assert r.status_code == 409
    assert "Ya existe un factor vigente" in r.get_json()["mensaje"]
    assert client.post(f"/api/factores/{catalogo['factor_agua']}/reactivar", headers=admin).status_code == 409


# ---------------------------------------------------------------------- roles
@pytest.mark.parametrize("quien", ["capturista", "directivo"])
def test_solo_el_admin_modifica(client, sesion, catalogo, quien):
    headers = sesion(quien)
    assert client.post("/api/factores", json=_nuevo(catalogo), headers=headers).status_code == 403
    assert client.put(f"/api/factores/{catalogo['factor_luz']}", json={}, headers=headers).status_code == 403
    assert client.patch(f"/api/factores/{catalogo['factor_luz']}/desactivar", headers=headers).status_code == 403
    assert client.post(f"/api/factores/{catalogo['factor_luz']}/reactivar", headers=headers).status_code == 403


def test_sin_sesion_no_se_modifica(client, catalogo):
    assert client.post("/api/factores", json=_nuevo(catalogo)).status_code == 401
