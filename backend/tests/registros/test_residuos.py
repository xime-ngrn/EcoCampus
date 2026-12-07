"""RF10 · Registrar generación y manejo de residuos (con RF11 evidencias y RF12 validación).

El periodo «abierto» de conftest.py va del 31/08/2026 al 18/12/2026. Las categorías se insertan
como las deja la migración 3c1e5a7b9d20; solo los orgánicos tienen factor de emisión, para probar
la huella con y sin factor.
"""

import io
import json
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.extensions import db
from app.models import CatRecursoResiduo
from app.services import catalogos, metas, residuos
from app.services.clasificacion import rubro_de_recurso
from muestras_evidencia import PDF

CATEGORIAS = {
    "organicos": ("RESIDUO_ORGANICO", "APROVECHABLE", 1, 10000),
    "inorganicos_reciclables": ("RESIDUO_INORGANICO_RECICLABLE", "APROVECHABLE", 1, 10000),
    "inorganicos_no_reciclables": ("RESIDUO_INORGANICO_NO_RECICLABLE", "NO_APROVECHABLE", 1, 10000),
    "manejo_especial": ("RESIDUO_MANEJO_ESPECIAL", "MANEJO_ESPECIAL", 0.1, 2000),
    "peligrosos": ("RESIDUO_PELIGROSO", "PELIGROSO", 0.1, 500),
}

# Captura de ejemplo: 160 + 144 valorizados de 406 kg → 74.88 %
LINEAS = [
    {"categoria": "organicos", "cantidad": 160, "destino": "COMPOSTA"},
    {"categoria": "inorganicos_reciclables", "cantidad": 144, "destino": "RECICLAJE"},
    {"categoria": "inorganicos_no_reciclables", "cantidad": 102, "destino": "DISPOSICION_FINAL"},
]


@pytest.fixture
def categorias(catalogo):
    """{clave: id_recurso} de las cinco categorías."""
    ids = {
        clave: db.session.execute(
            text(
                "INSERT INTO cat_recurso_residuo (nombre, categoria_circular, unidad_medida, "
                "rango_min, rango_max) VALUES (:n, :c, 'kg', :a, :b)"
            ),
            {"n": nombre, "c": clase, "a": minimo, "b": maximo},
        ).lastrowid
        for clave, (nombre, clase, minimo, maximo) in CATEGORIAS.items()
    }
    db.session.execute(
        text(
            "INSERT INTO factor_emision_conversion (id_recurso, valor_factor, unidad_factor, alcance, "
            "fuente_oficial, fecha_vigencia, es_vigente) "
            "VALUES (:r, 0.587, 'kg CO2e/kg', 'ALCANCE_3', 'SEMARNAT / Relleno sanitario', '2026-01-01', 1)"
        ),
        {"r": ids["organicos"]},
    )
    db.session.commit()
    return ids


@pytest.fixture
def capturar_residuos(client, sesion, catalogo, periodos, categorias):
    """capturar_residuos(cambios, archivo=None, quien="capturista") → respuesta de POST /api/registros/residuos."""
    headers = {}

    def _capturar(cambios=None, archivo=None, quien="capturista"):
        if quien not in headers:
            headers[quien] = sesion(quien)
        cuerpo = {
            "periodoId": periodos["abierto"],
            "areaId": catalogo["areas"]["Biblioteca"],
            "fechaPesaje": "2026-10-31",
            "observaciones": "",
            "lineas": [dict(linea) for linea in LINEAS],
        }
        cuerpo.update(cambios or {})
        form = {"datos": json.dumps(cuerpo)}
        if archivo:
            form["evidencia"] = (io.BytesIO(archivo[1]), archivo[0])
        return client.post(
            "/api/registros/residuos",
            data=form,
            headers=headers[quien],
            content_type="multipart/form-data",
        )

    return _capturar


# ------------------------------------------------------------------ catálogo
def test_catalogo_de_residuos(client, sesion, categorias):
    r = client.get("/api/catalogos/residuos", headers=sesion("capturista"))
    assert r.status_code == 200, r.get_json()
    datos = r.get_json()
    assert [c["clave"] for c in datos["categorias"]] == list(CATEGORIAS)
    organicos, reciclables, _, especial, peligrosos = datos["categorias"]
    assert organicos["nombre"] == "Orgánicos"
    assert organicos["clasificacion"] == "APROVECHABLE"
    assert organicos["rango"] == {"min": 1.0, "max": 10000.0}
    assert "COMPOSTA" in organicos["destinos"]
    assert "COMPOSTA" not in reciclables["destinos"]
    assert especial["requiereManifiesto"] and peligrosos["requiereManifiesto"]
    assert not organicos["requiereManifiesto"]
    assert {d["clave"]: d["valorizado"] for d in datos["destinos"]} == {
        "REUTILIZACION": True,
        "RECICLAJE": True,
        "COMPOSTA": True,
        "DISPOSICION_FINAL": False,
    }
    assert [a["nombre"] for a in datos["areas"]] == ["Biblioteca", "CFE - Campus"]


def test_catalogo_sin_categorias_avisa(client, sesion, catalogo):
    r = client.get("/api/catalogos/residuos", headers=sesion("capturista"))
    assert r.status_code == 503
    assert "categorías de residuos" in r.get_json()["mensaje"]


# ------------------------------------------------------------------ registro
def test_guarda_una_fila_por_categoria_con_folio_destino_y_huella(capturar_residuos, fila):
    r = capturar_residuos()
    assert r.status_code == 201, r.get_json()
    datos = r.get_json()
    assert datos["totalKg"] == 406.0
    assert datos["valorizadoKg"] == 304.0
    assert datos["porcentajeValorizado"] == 74.88
    assert datos["evidencias"] == []

    organicos, reciclables, no_reciclables = datos["registros"]
    assert organicos["folio"] == f"RES-{organicos['id']:06d}"
    assert organicos["clasificacion"] == "APROVECHABLE"
    assert organicos["valorizado"] and not no_reciclables["valorizado"]
    assert organicos["validacion"] == "valido"
    assert organicos["kgCO2e"] == pytest.approx(93.92)  # 160 kg × 0.587
    assert reciclables["kgCO2e"] is None  # sin factor de emisión no hay huella

    registro = fila("SELECT * FROM registro_ambiental WHERE id_registro = :i", i=organicos["id"])
    assert registro["tipo_ingreso"] == "LECTURA_DIRECTA"
    assert registro["unidad_capturada"] == "kg"
    assert registro["destino_residuo"] == "COMPOSTA"
    assert json.loads(registro["variables_actividad_proxy"]) == {
        "categoria": "organicos",
        "fechaPesaje": "2026-10-31",
    }
    assert fila("SELECT COUNT(*) AS n FROM bitacora WHERE entidad = 'registro_ambiental'")["n"] == 3


def test_una_categoria_puede_ir_a_varios_destinos(capturar_residuos):
    lineas = [
        {"categoria": "inorganicos_reciclables", "cantidad": 80, "destino": "RECICLAJE"},
        {"categoria": "inorganicos_reciclables", "cantidad": 20, "destino": "DISPOSICION_FINAL"},
    ]
    r = capturar_residuos({"lineas": lineas})
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["porcentajeValorizado"] == 80.0


def test_misma_categoria_y_destino_dos_veces_en_la_captura(capturar_residuos):
    lineas = [LINEAS[0], {**LINEAS[0], "cantidad": 5}]
    r = capturar_residuos({"lineas": lineas})
    assert r.status_code == 422
    assert "suma las cantidades" in r.get_json()["errores"]["lineas.1.categoria"]


def test_duplicado_contra_lo_ya_capturado(capturar_residuos, catalogo):
    folio = capturar_residuos().get_json()["registros"][0]["folio"]
    r = capturar_residuos()
    assert r.status_code == 409
    assert r.get_json()["mensaje"] == (
        "Ya existe un registro de residuos orgánicos con destino composta de «Biblioteca» en "
        f"«Ago-Dic 2026» (folio {folio}). Corrígelo desde Mis registros."
    )
    # Otro destino de la misma categoría, u otra área, sí se pueden capturar
    otro_destino = [{"categoria": "organicos", "cantidad": 12, "destino": "DISPOSICION_FINAL"}]
    assert capturar_residuos({"lineas": otro_destino}).status_code == 201
    assert capturar_residuos({"areaId": catalogo["areas"]["CFE - Campus"]}).status_code == 201


def test_solo_los_organicos_van_a_composta(capturar_residuos):
    r = capturar_residuos({"lineas": [{"categoria": "inorganicos_reciclables", "cantidad": 10, "destino": "COMPOSTA"}]})
    assert r.status_code == 422
    assert r.get_json()["errores"]["lineas.0.destino"] == "Solo los orgánicos se envían a composta."


def test_manejo_especial_exige_el_manifiesto(capturar_residuos, fila):
    lineas = [LINEAS[0], {"categoria": "manejo_especial", "cantidad": 6, "destino": "RECICLAJE"}]
    r = capturar_residuos({"lineas": lineas})
    assert r.status_code == 422
    assert "manifiesto" in r.get_json()["errores"]["evidencia"]

    r = capturar_residuos({"lineas": lineas}, archivo=("manifiesto.pdf", PDF))
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["evidencias"][0]["nombre"] == "manifiesto.pdf"
    # El mismo archivo queda como evidencia de cada fila, guardado una sola vez
    conteo = fila("SELECT COUNT(*) AS n, COUNT(DISTINCT ruta_almacenamiento) AS rutas FROM evidencia_documental")
    assert (conteo["n"], conteo["rutas"]) == (2, 1)


def test_evidencia_que_no_es_pdf_ni_imagen(capturar_residuos):
    r = capturar_residuos(archivo=("bascula.pdf", b"esto no es un pdf"))
    assert r.status_code == 422
    assert "evidencia" in r.get_json()["errores"]


def test_fuera_de_rango_se_acepta_con_justificacion(capturar_residuos):
    lineas = [{"categoria": "peligrosos", "cantidad": 600, "destino": "DISPOSICION_FINAL"}]
    manifiesto = ("manifiesto.pdf", PDF)
    r = capturar_residuos({"lineas": lineas}, archivo=manifiesto)
    assert r.status_code == 422
    motivo = r.get_json()["errores"]["observaciones"]
    assert motivo.startswith("Peligrosos: La cantidad (600 kg) está fuera del rango esperado")

    r = capturar_residuos(
        {"lineas": lineas, "observaciones": "Limpieza del almacén de laboratorio."}, archivo=manifiesto
    )
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["registros"][0]["validacion"] == "fuera_de_rango_justificado"


@pytest.mark.parametrize(
    ("cambios", "campo"),
    [
        ({"fechaPesaje": "2026-07-01"}, "fechaPesaje"),  # antes del periodo
        ({"fechaPesaje": "ayer"}, "fechaPesaje"),
        ({"areaId": 999}, "areaId"),
        ({"areaId": None}, "areaId"),
        ({"lineas": []}, "lineas"),
        ({"lineas": [{"categoria": "vidrio", "cantidad": 1, "destino": "RECICLAJE"}]}, "lineas.0.categoria"),
        ({"lineas": [{"categoria": "organicos", "cantidad": 0, "destino": "COMPOSTA"}]}, "lineas.0.cantidad"),
        ({"lineas": [{"categoria": "organicos", "cantidad": "mucho", "destino": "COMPOSTA"}]}, "lineas.0.cantidad"),
        ({"lineas": [{"categoria": "organicos", "cantidad": 5, "destino": "TIRAR"}]}, "lineas.0.destino"),
        ({"observaciones": "x" * 501}, "observaciones"),
    ],
)
def test_validaciones(capturar_residuos, cambios, campo):
    r = capturar_residuos(cambios)
    assert r.status_code == 422
    assert campo in r.get_json()["errores"]


def test_fecha_de_pesaje_futura(capturar_residuos, monkeypatch):
    monkeypatch.setattr(residuos, "_hoy", lambda: date(2026, 10, 1))
    r = capturar_residuos({"fechaPesaje": "2026-10-31"})
    assert r.status_code == 422
    assert r.get_json()["errores"]["fechaPesaje"] == "No puede ser una fecha futura."


def test_periodo_cerrado_o_inexistente(capturar_residuos, periodos):
    assert capturar_residuos({"periodoId": periodos["base"]}).status_code == 409
    assert capturar_residuos({"periodoId": 999}).status_code == 404


@pytest.mark.parametrize("quien", ["admin", "directivo"])
def test_solo_el_capturista_registra(capturar_residuos, quien):
    assert capturar_residuos(quien=quien).status_code == 403


def test_datos_que_no_son_json(client, sesion, categorias, periodos):
    r = client.post(
        "/api/registros/residuos",
        data={"datos": "{no es json"},
        headers=sesion("capturista"),
        content_type="multipart/form-data",
    )
    assert r.status_code == 422


# ------------------------------------------------------------ resumen e integración
def test_resumen_de_economia_circular_del_periodo(client, sesion, capturar_residuos, periodos):
    assert capturar_residuos().status_code == 201
    r = client.get(f"/api/registros/residuos/resumen?periodoId={periodos['abierto']}", headers=sesion("directivo"))
    assert r.status_code == 200
    resumen = r.get_json()
    assert (resumen["totalKg"], resumen["valorizadoKg"], resumen["porcentajeValorizado"]) == (406.0, 304.0, 74.88)
    assert resumen["porClasificacion"]["APROVECHABLE"] == 304.0
    assert resumen["porClasificacion"]["NO_APROVECHABLE"] == 102.0
    assert resumen["porClasificacion"]["PELIGROSO"] == 0.0

    vacio = client.get(f"/api/registros/residuos/resumen?periodoId={periodos['mensual']}", headers=sesion("capturista"))
    assert vacio.get_json()["porcentajeValorizado"] == 0.0
    assert client.get("/api/registros/residuos/resumen?periodoId=999", headers=sesion("capturista")).status_code == 404


def test_historial_y_metas_cuentan_las_categorias(client, sesion, capturar_residuos, categorias, periodos):
    assert capturar_residuos().status_code == 201
    historial = client.get("/api/historial?tipo=residuos", headers=sesion("admin")).get_json()
    assert len(historial["items"]) == 3
    assert {i["tipo"] for i in historial["items"]} == {"residuos"}
    assert {i["tipoIngreso"] for i in historial["items"]} == {"medido"}

    # RF17: el consumo de residuos de una meta suma todas las categorías
    organicos = db.session.get(CatRecursoResiduo, categorias["organicos"])
    assert catalogos.rubro_de(organicos) == "residuos"
    assert metas.consumo_del_periodo(organicos, periodos["abierto"], None) == Decimal("406.00")


@pytest.mark.parametrize(
    ("nombre", "categoria", "rubro"),
    [
        ("PAPEL", "APROVECHABLE", "papel"),  # seed.py le pone categoría al papel; sigue siendo consumo
        ("AGUA", None, "agua"),
        ("RESIDUO_ORGANICO", "APROVECHABLE", "residuos"),
        ("RESIDUO", "VALORIZABLE_Y_NO_VALORIZABLE", "residuos"),
    ],
)
def test_rubro_de_cada_recurso(nombre, categoria, rubro):
    assert rubro_de_recurso(nombre, categoria) == rubro
