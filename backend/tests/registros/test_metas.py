"""RF17 · Definir metas de reducción: el sistema calcula valor base y valor objetivo."""

import json

import pytest
from sqlalchemy import text

from app.extensions import db


@pytest.fixture
def consumo_base(catalogo, periodos, usuarios):
    """Registros de electricidad en el periodo base: 30,000 kWh en el campus y 10,000 en la
    biblioteca, más uno ANULADO que no debe contar."""
    filas = [
        ("CFE - Campus", 30000, "VIGENTE"),
        ("Biblioteca", 10000, "VIGENTE"),
        ("Biblioteca", 5000, "ANULADO"),
    ]
    for numero, (area, cantidad, estado) in enumerate(filas, start=1):
        db.session.execute(
            text(
                "INSERT INTO registro_ambiental (folio, id_periodo, id_recurso, id_area, "
                "id_usuario_capturista, tipo_ingreso, cantidad, unidad_capturada, estado_registro) "
                "VALUES (:f, :p, :r, :a, :u, 'LECTURA_DIRECTA', :c, 'kWh', :e)"
            ),
            {
                "f": f"ELE-B{numero}",
                "p": periodos["base"],
                "r": catalogo["recursos"]["ELECTRICIDAD"],
                "a": catalogo["areas"][area],
                "u": usuarios["capturista"],
                "c": cantidad,
                "e": estado,
            },
        )
    db.session.commit()


@pytest.fixture
def directivo(sesion):
    return sesion("directivo")


@pytest.fixture
def datos_meta(periodos):
    return {
        "rubro": "electricidad",
        "areaId": None,
        "porcentajeReduccion": 10,
        "periodoBaseId": periodos["base"],
        "periodoObjetivoId": periodos["abierto"],
    }


def test_crea_meta_de_todo_el_campus(client, directivo, consumo_base, datos_meta, usuarios, fila):
    r = client.post("/api/metas", json=datos_meta, headers=directivo)
    assert r.status_code == 201, r.get_json()
    meta = r.get_json()
    assert meta["valorBase"] == 40000.0  # 30,000 + 10,000; el ANULADO no cuenta
    assert meta["valorObjetivo"] == 36000.0  # 40,000 × (1 − 0.10)
    assert meta["unidad"] == "kWh"
    assert meta["area"] is None
    assert meta["semaforo"] == "rojo" and meta["estado"] == "activa"
    assert meta["periodoBase"]["nombre"] == "Feb-Jun 2026"
    assert meta["directivo"]["id"] == usuarios["directivo"]

    bitacora = fila("SELECT * FROM bitacora WHERE entidad = 'meta_reduccion'")
    assert bitacora["accion"] == "CREAR"
    assert json.loads(bitacora["valor_nuevo"])["valorObjetivo"] == "36000.00"


def test_meta_de_un_area(client, directivo, consumo_base, datos_meta, catalogo):
    datos_meta.update(areaId=catalogo["areas"]["Biblioteca"], porcentajeReduccion=12.5)
    meta = client.post("/api/metas", json=datos_meta, headers=directivo).get_json()
    assert meta["valorBase"] == 10000.0
    assert meta["valorObjetivo"] == 8750.0
    assert meta["area"]["nombre"] == "Biblioteca"


def test_vista_previa_no_guarda(client, directivo, consumo_base, datos_meta, fila):
    r = client.post("/api/metas/vista-previa", json=datos_meta, headers=directivo)
    assert r.get_json() == {"valorBase": 40000.0, "valorObjetivo": 36000.0, "unidad": "kWh"}
    assert fila("SELECT COUNT(*) AS n FROM meta_reduccion")["n"] == 0


def test_sin_consumo_base_no_hay_meta(client, directivo, catalogo, datos_meta):
    r = client.post("/api/metas", json=datos_meta, headers=directivo)
    assert r.status_code == 422
    assert "sin consumo base" in r.get_json()["errores"]["periodoBaseId"]


@pytest.mark.parametrize(
    ("cambio", "campo"),
    [
        ({"rubro": "gas"}, "rubro"),
        ({"porcentajeReduccion": 0}, "porcentajeReduccion"),
        ({"porcentajeReduccion": 101}, "porcentajeReduccion"),
        ({"porcentajeReduccion": "diez"}, "porcentajeReduccion"),
        ({"areaId": 999}, "areaId"),
        ({"periodoBaseId": None}, "periodoBaseId"),
        ({"periodoObjetivoId": 999}, "periodoObjetivoId"),
    ],
)
def test_validaciones(client, directivo, consumo_base, datos_meta, cambio, campo):
    datos_meta.update(cambio)
    r = client.post("/api/metas", json=datos_meta, headers=directivo)
    assert r.status_code == 422
    assert campo in r.get_json()["errores"]


def test_periodo_objetivo_posterior_al_base(client, directivo, consumo_base, datos_meta, periodos):
    datos_meta.update(periodoBaseId=periodos["abierto"], periodoObjetivoId=periodos["base"])
    r = client.post("/api/metas", json=datos_meta, headers=directivo)
    assert "después" in r.get_json()["errores"]["periodoObjetivoId"]

    datos_meta.update(periodoObjetivoId=periodos["abierto"])
    r = client.post("/api/metas", json=datos_meta, headers=directivo)
    assert "distinto" in r.get_json()["errores"]["periodoObjetivoId"]


def test_no_duplica_meta_activa(client, directivo, consumo_base, datos_meta):
    assert client.post("/api/metas", json=datos_meta, headers=directivo).status_code == 201
    assert client.post("/api/metas", json=datos_meta, headers=directivo).status_code == 409


def test_listar_metas(client, sesion, directivo, consumo_base, datos_meta):
    client.post("/api/metas", json=datos_meta, headers=directivo)
    for quien in ("directivo", "admin"):
        r = client.get("/api/metas?estado=activa", headers=sesion(quien))
        assert r.status_code == 200 and len(r.get_json()) == 1
    assert client.get("/api/metas?estado=rara", headers=directivo).status_code == 422
    assert client.get("/api/metas", headers=sesion("capturista")).status_code == 403


@pytest.mark.parametrize("quien", ["admin", "capturista"])
def test_solo_el_directivo_define_metas(client, sesion, consumo_base, datos_meta, quien):
    assert client.post("/api/metas", json=datos_meta, headers=sesion(quien)).status_code == 403
