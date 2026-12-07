"""RF13 · Consultar, corregir y eliminar registros (con las reglas de RF12, RF14 y RF18)."""

import json

import pytest
from sqlalchemy import text

from app.extensions import db


@pytest.fixture
def api(client, sesion):
    """api("get", "/api/registros", quien="admin", json=...) → respuesta."""
    headers = {}

    def _llamar(metodo, ruta, quien="capturista", **kwargs):
        if quien not in headers:
            headers[quien] = sesion(quien)
        return getattr(client, metodo)(ruta, headers=headers[quien], **kwargs)

    return _llamar


@pytest.fixture
def registro(capturar):
    """Un registro de electricidad del capturista: CFE - Campus, 25,000 kWh, con evidencia."""
    r = capturar()
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def _registro_cerrado(catalogo, periodos, usuarios):
    """Registro del capturista en el periodo base, que está cerrado."""
    db.session.execute(
        text(
            "INSERT INTO registro_ambiental (folio, id_periodo, id_recurso, id_area, "
            "id_usuario_capturista, tipo_ingreso, cantidad, unidad_capturada, estado_registro) "
            "VALUES ('ELE-C1', :p, :r, :a, :u, 'LECTURA_DIRECTA', 20000, 'kWh', 'VIGENTE')"
        ),
        {
            "p": periodos["base"],
            "r": catalogo["recursos"]["ELECTRICIDAD"],
            "a": catalogo["areas"]["CFE - Campus"],
            "u": usuarios["capturista"],
        },
    )
    db.session.commit()
    return db.session.execute(
        text("SELECT id_registro FROM registro_ambiental WHERE folio = 'ELE-C1'")
    ).scalar()


# ------------------------------------------------------------------ consultar
def test_lista_con_huella_validacion_y_evidencias(api, registro):
    r = api("get", "/api/registros", quien="admin")
    assert r.status_code == 200
    [fila] = r.get_json()
    assert fila["id"] == registro["id"]
    assert fila["folio"] == registro["folio"]
    assert fila["tipo"] == "electricidad"
    assert fila["tipoIngreso"] == "medido"
    assert fila["periodo"]["nombre"] == "Ago-Dic 2026" and fila["periodo"]["abierto"] is True
    assert fila["area"]["nombre"] == "CFE - Campus"
    assert fila["cantidad"] == 25000.0 and fila["unidad"] == "kWh"
    assert fila["kgCO2e"] == pytest.approx(11100.0)  # 25,000 × 0.444
    assert fila["validacion"] == "valido"
    assert fila["rango"] == {"min": 100.0, "max": 80000.0}
    assert fila["evidencias"] == 1
    assert fila["capturista"]["nombre"] == "Luis Ramírez"


def test_el_capturista_solo_ve_los_suyos(api, capturar, catalogo, usuarios):
    capturar()
    capturar({"areaId": catalogo["areas"]["Biblioteca"], "kwh": 5000}, quien="capturista2")

    assert len(api("get", "/api/registros", quien="admin").get_json()) == 2
    propios = api("get", "/api/registros").get_json()
    assert [f["capturista"]["id"] for f in propios] == [usuarios["capturista"]]
    # Aunque pida los de otro, el capturista solo recibe los suyos
    otros = api("get", f"/api/registros?capturistaId={usuarios['capturista2']}").get_json()
    assert [f["capturista"]["id"] for f in otros] == [usuarios["capturista"]]
    # El administrador sí filtra por capturista
    filtrados = api("get", f"/api/registros?capturistaId={usuarios['capturista2']}", quien="admin")
    assert [f["capturista"]["id"] for f in filtrados.get_json()] == [usuarios["capturista2"]]


def test_filtros_por_tipo_y_periodo(api, registro, periodos):
    assert api("get", "/api/registros?tipo=agua", quien="admin").get_json() == []
    assert len(api("get", "/api/registros?tipo=electricidad", quien="admin").get_json()) == 1
    assert api("get", f"/api/registros?periodoId={periodos['base']}", quien="admin").get_json() == []
    assert api("get", "/api/registros?tipo=gas", quien="admin").status_code == 422
    assert api("get", "/api/registros?periodoId=999", quien="admin").status_code == 404
    assert api("get", "/api/registros?periodoId=abc", quien="admin").status_code == 422


def test_roles_de_la_consulta(client, api):
    assert client.get("/api/registros").status_code == 401
    assert api("get", "/api/registros", quien="directivo").status_code == 403


# ------------------------------------------------------------------ corregir
def test_corregir_recalcula_huella_y_deja_bitacora(api, registro, fila):
    r = api("put", f"/api/registros/{registro['id']}", json={"cantidad": 30000})
    assert r.status_code == 200, r.get_json()
    datos = r.get_json()
    assert datos["cantidad"] == 30000.0
    assert datos["kgCO2e"] == pytest.approx(13320.0)  # 30,000 × 0.444

    huella = fila("SELECT * FROM huella_carbono WHERE id_registro = :i", i=registro["id"])
    assert float(huella["emision_kg_co2e"]) == pytest.approx(13320.0)

    asiento = fila("SELECT * FROM bitacora WHERE accion = 'MODIFICAR'")
    assert asiento["entidad"] == "registro_ambiental" and asiento["id_entidad"] == registro["id"]
    assert float(json.loads(asiento["valor_anterior"])["cantidad"]) == 25000.0
    assert float(json.loads(asiento["valor_nuevo"])["cantidad"]) == 30000.0


def test_fuera_de_rango_pide_observaciones(api, registro):
    ruta = f"/api/registros/{registro['id']}"
    r = api("put", ruta, json={"cantidad": 95000})
    assert r.status_code == 422
    assert "observaciones" in r.get_json()["errores"]

    r = api("put", ruta, json={"cantidad": 95000, "observaciones": "Mes con laboratorios extra"})
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["validacion"] == "fuera_de_rango_justificado"
    assert r.get_json()["observaciones"] == "Mes con laboratorios extra"


@pytest.mark.parametrize("cantidad", [0, -5, "abc", None, 0.001, True])
def test_cantidad_invalida(api, registro, cantidad):
    r = api("put", f"/api/registros/{registro['id']}", json={"cantidad": cantidad})
    assert r.status_code == 422
    assert "cantidad" in r.get_json()["errores"]


def test_observaciones_demasiado_largas(api, registro):
    r = api("put", f"/api/registros/{registro['id']}", json={"cantidad": 1000, "observaciones": "x" * 501})
    assert r.status_code == 422
    assert "observaciones" in r.get_json()["errores"]


def test_sin_cambios_no_deja_bitacora(api, registro, fila):
    r = api("put", f"/api/registros/{registro['id']}", json={"cantidad": 25000})
    assert r.status_code == 200
    assert fila("SELECT * FROM bitacora WHERE accion = 'MODIFICAR'") is None


def test_solo_quien_lo_capturo_o_el_administrador(api, registro):
    ruta = f"/api/registros/{registro['id']}"
    assert api("put", ruta, json={"cantidad": 1000}, quien="capturista2").status_code == 403
    assert api("delete", ruta, quien="capturista2").status_code == 403
    assert api("put", ruta, json={"cantidad": 1000}, quien="directivo").status_code == 403
    r = api("put", ruta, json={"cantidad": 1000}, quien="admin")
    assert r.status_code == 200 and r.get_json()["cantidad"] == 1000.0


def test_periodo_cerrado(api, catalogo, periodos, usuarios):
    registro_id = _registro_cerrado(catalogo, periodos, usuarios)
    assert api("put", f"/api/registros/{registro_id}", json={"cantidad": 1000}).status_code == 409
    assert api("delete", f"/api/registros/{registro_id}").status_code == 409


def test_registro_inexistente(api):
    assert api("put", "/api/registros/999", json={"cantidad": 1000}).status_code == 404
    assert api("delete", "/api/registros/999").status_code == 404


def test_corregir_exige_json(api, registro):
    r = api("put", f"/api/registros/{registro['id']}", data="x", content_type="text/plain")
    assert r.status_code == 400


# ------------------------------------------------------------------ eliminar
def test_eliminar_es_baja_logica(api, registro, fila, capturar):
    r = api("delete", f"/api/registros/{registro['id']}")
    assert r.status_code == 200, r.get_json()
    assert r.get_json() == {"id": registro["id"], "folio": registro["folio"], "estado": "eliminado"}

    guardado = fila("SELECT * FROM registro_ambiental WHERE id_registro = :i", i=registro["id"])
    assert guardado["estado_registro"] == "ELIMINADO"
    assert fila("SELECT * FROM huella_carbono WHERE id_registro = :i", i=registro["id"]) is None
    asiento = fila("SELECT * FROM bitacora WHERE accion = 'ELIMINAR'")
    assert asiento["id_entidad"] == registro["id"]

    # Ya no aparece en la consulta, pero sí en el historial (RF22) como eliminado
    assert api("get", "/api/registros", quien="admin").get_json() == []
    historial = api("get", "/api/historial", quien="admin").get_json()["items"]
    assert [(h["folio"], h["estado"]) for h in historial] == [(registro["folio"], "eliminado")]

    # Al salir, deja de ser duplicado: se puede volver a capturar el área en el periodo
    assert capturar().status_code == 201
    # Y no se elimina ni se corrige dos veces
    assert api("delete", f"/api/registros/{registro['id']}").status_code == 404
    assert api("put", f"/api/registros/{registro['id']}", json={"cantidad": 9}).status_code == 404


# ------------------------------------------------------------------ RF18
def test_corregir_y_eliminar_mueven_la_meta(
    api, client, sesion, catalogo, periodos, usuarios, capturar, fila
):
    """Base 40,000 kWh del campus con −10 % → objetivo 36,000."""
    db.session.execute(
        text(
            "INSERT INTO registro_ambiental (folio, id_periodo, id_recurso, id_area, "
            "id_usuario_capturista, tipo_ingreso, cantidad, unidad_capturada, estado_registro) "
            "VALUES ('ELE-B1', :p, :r, :a, :u, 'LECTURA_DIRECTA', 40000, 'kWh', 'VIGENTE')"
        ),
        {
            "p": periodos["base"],
            "r": catalogo["recursos"]["ELECTRICIDAD"],
            "a": catalogo["areas"]["CFE - Campus"],
            "u": usuarios["capturista"],
        },
    )
    db.session.commit()
    r = client.post(
        "/api/metas",
        json={
            "rubro": "electricidad",
            "areaId": None,
            "porcentajeReduccion": 10,
            "periodoBaseId": periodos["base"],
            "periodoObjetivoId": periodos["abierto"],
        },
        headers=sesion("directivo"),
    )
    meta_id = r.get_json()["id"]

    def guardada():
        meta = fila("SELECT * FROM meta_reduccion WHERE id_meta = :i", i=meta_id)
        return float(meta["porcentaje_avance"]), meta["color_semaforo"]

    registro_id = capturar({"kwh": 38000}).get_json()["id"]
    assert guardada() == (50.0, "AMARILLO")  # (40,000 − 38,000) / 4,000

    api("put", f"/api/registros/{registro_id}", json={"cantidad": 36000})
    assert guardada() == (100.0, "VERDE")

    api("delete", f"/api/registros/{registro_id}")
    assert guardada() == (0.0, "ROJO")  # sin registros vigentes en el objetivo
