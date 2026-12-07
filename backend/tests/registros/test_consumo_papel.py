"""RF9 · Registrar consumo de papel (kg o resmas, con su fuente) sobre periodos de RF5."""

import io
import json

import pytest
from sqlalchemy import text

from app.extensions import db
from muestras_evidencia import PDF


@pytest.fixture
def papel(catalogo):
    """Recurso PAPEL y su factor vigente, como los deja seed.py (2.26 kg por resma)."""

    def _insertar(sql, **valores):
        return db.session.execute(text(sql), valores).lastrowid

    recurso = _insertar(
        "INSERT INTO cat_recurso_residuo (nombre, categoria_circular, unidad_medida, rango_min, "
        "rango_max) VALUES ('PAPEL', 'APROVECHABLE', 'kg', 1, 2000)"
    )
    factor = _insertar(
        "INSERT INTO factor_emision_conversion (id_recurso, valor_factor, unidad_factor, alcance, "
        "fuente_oficial, fecha_vigencia, es_vigente, parametros_proxy) VALUES (:r, 0.919, "
        "'kg CO2e/kg', 'ALCANCE_3', 'GHG Protocol', '2026-01-01', 1, :p)",
        r=recurso,
        p=json.dumps({"kg_por_resma_carta": 2.26}),
    )
    db.session.commit()
    return {"recurso": recurso, "factor": factor}


@pytest.fixture
def capturar_papel(client, sesion, catalogo, periodos, papel):
    """capturar_papel(datos, archivo=None, quien="capturista") → respuesta."""
    headers = {}

    def _capturar(datos=None, archivo=None, quien="capturista"):
        if quien not in headers:
            headers[quien] = sesion(quien)
        cuerpo = {
            "periodoId": periodos["abierto"],
            "areaId": catalogo["areas"]["Biblioteca"],
            "unidad": "kg",
            "cantidad": 120,
            "fuente": "compras",
            "observaciones": "",
        }
        cuerpo.update(datos or {})
        form = {"datos": json.dumps(cuerpo)}
        if archivo:
            form["evidencia"] = (io.BytesIO(archivo[1]), archivo[0])
        return client.post(
            "/api/registros/papel",
            data=form,
            headers=headers[quien],
            content_type="multipart/form-data",
        )

    return _capturar


def test_catalogo_de_papel(client, sesion, papel):
    r = client.get("/api/catalogos/papel", headers=sesion("capturista"))
    assert r.status_code == 200
    datos = r.get_json()
    assert [a["nombre"] for a in datos["areas"]] == ["Biblioteca", "CFE - Campus"]
    assert datos["rangoKg"] == {"min": 1.0, "max": 2000.0}
    assert datos["factor"]["valor"] == 0.919
    assert datos["kgPorResma"] == 2.26


def test_catalogo_de_papel_exige_sesion(client, papel):
    assert client.get("/api/catalogos/papel").status_code == 401


def test_kg_guarda_registro_medido_con_huella_y_bitacora(capturar_papel, fila, usuarios):
    r = capturar_papel({"cantidad": 120, "fuente": "almacen"})
    assert r.status_code == 201, r.get_json()
    datos = r.get_json()
    assert datos["folio"] == f"PAP-{datos['id']:06d}"
    assert datos["kg"] == 120.0
    assert datos["kgCO2e"] == pytest.approx(110.28)  # 120 × 0.919
    assert datos["tipoIngreso"] == "lectura"
    assert datos["kgPorResma"] is None

    registro = fila("SELECT * FROM registro_ambiental WHERE id_registro = :i", i=datos["id"])
    assert registro["tipo_ingreso"] == "LECTURA_DIRECTA"
    assert registro["unidad_capturada"] == "kg"
    assert registro["id_usuario_capturista"] == usuarios["capturista"]
    variables = json.loads(registro["variables_actividad_proxy"])
    assert variables == {"fuente": "almacen", "unidad_captura": "kg", "cantidad_capturada": 120}

    huella = fila("SELECT * FROM huella_carbono WHERE id_registro = :i", i=datos["id"])
    assert float(huella["emision_kg_co2e"]) == pytest.approx(110.28)

    bitacora = fila("SELECT * FROM bitacora WHERE entidad = 'registro_ambiental'")
    assert bitacora["accion"] == "CREAR"
    assert json.loads(bitacora["valor_nuevo"])["fuente"] == "almacen"


def test_resmas_se_convierten_a_kg_y_cuentan_como_estimado(capturar_papel, fila):
    r = capturar_papel({"unidad": "resmas", "cantidad": 50, "fuente": "compras"})
    assert r.status_code == 201, r.get_json()
    datos = r.get_json()
    assert datos["kg"] == 113.0  # 50 × 2.26
    assert datos["kgPorResma"] == 2.26
    assert datos["kgCO2e"] == pytest.approx(103.847)  # 113 × 0.919
    assert datos["tipoIngreso"] == "estimacion"

    registro = fila("SELECT * FROM registro_ambiental WHERE id_registro = :i", i=datos["id"])
    assert registro["tipo_ingreso"] == "ESTIMACION_PROXY"
    assert json.loads(registro["variables_actividad_proxy"])["kg_por_resma"] == 2.26


def test_usa_el_peso_por_resma_del_factor_vigente(capturar_papel, papel):
    db.session.execute(
        text("UPDATE factor_emision_conversion SET parametros_proxy = :p WHERE id_factor = :f"),
        {"p": json.dumps({"kg_por_resma_carta": 2.5}), "f": papel["factor"]},
    )
    db.session.commit()
    r = capturar_papel({"unidad": "resmas", "cantidad": 10})
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["kg"] == 25.0


def test_sin_peso_configurado_usa_el_estandar(capturar_papel, papel):
    db.session.execute(
        text("UPDATE factor_emision_conversion SET parametros_proxy = NULL WHERE id_factor = :f"),
        {"f": papel["factor"]},
    )
    db.session.commit()
    r = capturar_papel({"unidad": "resmas", "cantidad": 10})
    assert r.get_json()["kg"] == 22.6


def test_evidencia_opcional_se_guarda(capturar_papel, fila):
    r = capturar_papel(archivo=("factura.pdf", PDF))
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["evidencias"][0]["nombre"] == "factura.pdf"
    evidencia = fila("SELECT * FROM evidencia_documental WHERE id_registro = :i", i=r.get_json()["id"])
    assert evidencia["formato_archivo"] == "PDF"


@pytest.mark.parametrize(
    "datos, campo",
    [
        ({"unidad": "hojas"}, "unidad"),
        ({"fuente": "regalo"}, "fuente"),
        ({"cantidad": 0}, "cantidad"),
        ({"cantidad": -5}, "cantidad"),
        ({"cantidad": "120"}, "cantidad"),
        ({"cantidad": 200_000}, "cantidad"),
        ({"unidad": "resmas", "cantidad": 12.5}, "cantidad"),
        ({"areaId": 9999}, "areaId"),
        ({"observaciones": "x" * 501}, "observaciones"),
    ],
)
def test_datos_invalidos_responden_422_con_el_campo(capturar_papel, datos, campo):
    r = capturar_papel(datos)
    assert r.status_code == 422
    assert campo in r.get_json()["errores"]


def test_fuera_de_rango_pide_justificacion(capturar_papel):
    r = capturar_papel({"cantidad": 2500})
    assert r.status_code == 422
    assert "fuera del rango" in r.get_json()["errores"]["observaciones"]

    r = capturar_papel({"cantidad": 2500, "observaciones": "Compra anual del semestre."})
    assert r.status_code == 201
    assert r.get_json()["validacion"] == "fuera_de_rango_justificado"


def test_un_solo_registro_por_area_y_periodo(capturar_papel):
    assert capturar_papel().status_code == 201
    r = capturar_papel({"unidad": "resmas", "cantidad": 10})
    assert r.status_code == 409
    assert "Ya existe un registro de papel" in r.get_json()["mensaje"]


def test_periodo_cerrado_responde_409(capturar_papel, periodos):
    assert capturar_papel({"periodoId": periodos["base"]}).status_code == 409


def test_solo_el_capturista_registra(capturar_papel):
    assert capturar_papel(quien="admin").status_code == 403
    assert capturar_papel(quien="directivo").status_code == 403


def test_sin_factor_vigente_responde_503(capturar_papel, papel):
    db.session.execute(
        text("UPDATE factor_emision_conversion SET es_vigente = 0 WHERE id_factor = :f"),
        {"f": papel["factor"]},
    )
    db.session.commit()
    assert capturar_papel().status_code == 503


def test_el_historial_lo_muestra_como_papel(capturar_papel, client, sesion):
    capturar_papel({"unidad": "resmas", "cantidad": 50})
    r = client.get("/api/historial?tipo=papel", headers=sesion("admin"))
    assert r.status_code == 200
    assert r.get_json()["total"] == 1
    assert r.get_json()["items"][0]["tipo"] == "papel"


def test_los_indicadores_lo_cuentan_como_papel_y_no_como_residuo(
    capturar_papel, client, sesion, periodos
):
    # El PAPEL del catálogo oficial trae categoría circular («APROVECHABLE»); aun así es consumo
    assert capturar_papel({"cantidad": 120}).status_code == 201
    r = client.get(f"/api/indicadores/resumen?periodo={periodos['abierto']}", headers=sesion("directivo"))
    assert r.status_code == 200
    datos = r.get_json()
    assert datos["totales"]["papel"]["total"] == 120
    assert datos["totales"]["residuos"]["total"] == 0
    assert datos["huella"]["porFuente"]["papel"] == 110.28
    assert datos["huella"]["porFuente"]["residuos"] == 0
