"""RF8 · Registrar consumo eléctrico (lectura directa o estimación proxy) sobre periodos de RF5."""

import json

import pytest

from muestras_evidencia import PDF


def test_catalogo_de_electricidad(client, sesion, catalogo):
    r = client.get("/api/catalogos/electricidad", headers=sesion("capturista"))
    assert r.status_code == 200
    datos = r.get_json()
    assert [a["nombre"] for a in datos["areas"]] == ["Biblioteca", "CFE - Campus"]
    assert datos["rangoKwh"] == {"min": 100.0, "max": 80000.0}
    assert datos["factor"]["valor"] == 0.444
    assert datos["factor"]["vigenteDesde"] == "2026-03-01"


def test_catalogo_exige_sesion(client, catalogo):
    assert client.get("/api/catalogos/electricidad").status_code == 401


def test_lectura_directa_guarda_registro_huella_evidencia_y_bitacora(capturar, fila, usuarios, app):
    r = capturar({"kwh": 25000})
    assert r.status_code == 201, r.get_json()
    datos = r.get_json()
    assert datos["folio"] == f"ELE-{datos['id']:06d}"
    assert datos["kwh"] == 25000.0
    assert datos["kgCO2e"] == pytest.approx(11100.0)  # 25,000 × 0.444
    assert datos["validacion"] == "valido"
    assert datos["evidencias"][0]["nombre"] == "recibo.pdf"

    registro = fila("SELECT * FROM registro_ambiental WHERE id_registro = :i", i=datos["id"])
    assert registro["tipo_ingreso"] == "LECTURA_DIRECTA"
    assert registro["unidad_capturada"] == "kWh"
    assert registro["estado_registro"] == "VIGENTE"
    assert registro["id_usuario_capturista"] == usuarios["capturista"]

    huella = fila("SELECT * FROM huella_carbono WHERE id_registro = :i", i=datos["id"])
    assert float(huella["emision_kg_co2e"]) == pytest.approx(11100.0)

    evidencia = fila("SELECT * FROM evidencia_documental WHERE id_registro = :i", i=datos["id"])
    assert evidencia["formato_archivo"] == "PDF"
    ruta = app.config["EVIDENCIAS_DIR"] + "/" + evidencia["ruta_almacenamiento"]
    with open(ruta, "rb") as archivo:
        assert archivo.read() == PDF

    bitacora = fila("SELECT * FROM bitacora WHERE entidad = 'registro_ambiental'")
    assert bitacora["accion"] == "CREAR"
    assert json.loads(bitacora["valor_nuevo"])["folio"] == datos["folio"]


def test_estimacion_recalcula_los_kwh_en_el_backend(capturar, fila):
    equipos = [
        {"tipo": "pc", "descripcion": "", "cantidad": 30, "potenciaW": 150, "horasDia": 8, "dias": 20},
        {"tipo": "otro", "descripcion": "Horno", "cantidad": 1, "potenciaW": 2000, "horasDia": 2, "dias": 20},
    ]
    r = capturar({"tipoIngreso": "estimacion", "kwh": 999999, "equipos": equipos}, archivo=None)
    assert r.status_code == 201, r.get_json()
    # (30 × 150 × 8 × 20 + 1 × 2000 × 2 × 20) / 1000 = 720 + 80; se ignora el kwh que mande el navegador
    assert r.get_json()["kwh"] == 800.0
    registro = fila("SELECT * FROM registro_ambiental WHERE id_registro = :i", i=r.get_json()["id"])
    assert registro["tipo_ingreso"] == "ESTIMACION_PROXY"
    assert json.loads(registro["variables_actividad_proxy"])["equipos"][1]["descripcion"] == "Horno"


def test_lectura_sin_evidencia_se_rechaza(capturar):
    r = capturar(archivo=None)
    assert r.status_code == 422
    assert "evidencia" in r.get_json()["errores"]


def test_fuera_de_rango_pide_justificacion(capturar):
    r = capturar({"kwh": 95000})
    assert r.status_code == 422
    assert "fuera del rango esperado (100 a 80,000 kWh)" in r.get_json()["errores"]["observaciones"]

    r = capturar({"kwh": 95000, "observaciones": "Se sumaron dos recibos atrasados."})
    assert r.status_code == 201
    assert r.get_json()["validacion"] == "fuera_de_rango_justificado"


def test_periodo_cerrado_o_inexistente(capturar, periodos):
    assert capturar({"periodoId": periodos["base"]}).status_code == 409
    assert capturar({"periodoId": 999}).status_code == 404
    assert capturar({"periodoId": None}).get_json()["errores"]["periodoId"] == "Elige el periodo."


@pytest.mark.parametrize(
    ("cambio", "campo"),
    [
        ({"kwh": 0}, "kwh"),
        ({"kwh": "mucho"}, "kwh"),
        ({"areaId": 999}, "areaId"),
        ({"tipoIngreso": "adivinanza"}, "tipoIngreso"),
        ({"tipoIngreso": "estimacion", "equipos": []}, "equipos"),
        (
            {
                "tipoIngreso": "estimacion",
                "equipos": [{"tipo": "pc", "cantidad": 1, "potenciaW": 100, "horasDia": 8, "dias": 200}],
            },
            "equipos",
        ),
        ({"observaciones": "x" * 501}, "observaciones"),
    ],
)
def test_validaciones(capturar, cambio, campo):
    r = capturar(cambio)
    assert r.status_code == 422
    assert campo in r.get_json()["errores"]


def test_dias_del_equipo_limitados_por_la_duracion_del_periodo(capturar, periodos):
    equipo = {"tipo": "led", "cantidad": 10, "potenciaW": 18, "horasDia": 10, "dias": 27}
    r = capturar(
        {"periodoId": periodos["mensual"], "tipoIngreso": "estimacion", "equipos": [equipo]},
        archivo=None,
    )
    assert r.status_code == 422  # Enero 2027 dura 26 días
    assert "de 1 a 26" in r.get_json()["errores"]["equipos"]


def test_datos_que_no_son_json(client, sesion, catalogo, periodos):
    r = client.post(
        "/api/registros/electricidad",
        data={"datos": "{no es json"},
        headers=sesion("capturista"),
        content_type="multipart/form-data",
    )
    assert r.status_code == 422


@pytest.mark.parametrize("quien", ["admin", "directivo"])
def test_solo_el_capturista_registra(capturar, quien):
    assert capturar(quien=quien).status_code == 403


def test_el_registro_aparece_en_el_historial(client, capturar, sesion):
    folio = capturar().get_json()["folio"]
    r = client.get("/api/historial?tipo=electricidad", headers=sesion("admin"))
    item = r.get_json()["items"][0]
    assert item["folio"] == folio
    assert item["tipoIngreso"] == "medido"
    assert item["tipo"] == "electricidad"


def test_un_registro_por_area_y_periodo(capturar, catalogo):
    folio = capturar().get_json()["folio"]
    r = capturar({"tipoIngreso": "estimacion", "equipos": [
        {"tipo": "pc", "cantidad": 10, "potenciaW": 150, "horasDia": 8, "dias": 20}
    ]}, archivo=None)
    assert r.status_code == 409
    assert folio in r.get_json()["mensaje"]
    otra_area = capturar({"areaId": catalogo["areas"]["Biblioteca"]})
    assert otra_area.status_code == 201
