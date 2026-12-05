"""RF19 (recomendaciones), RF20 (PDF) y RF21 (CSV)."""

import csv
import io

import pytest

from app.models import CatRecomendacion
from app.services.catalogo_recomendaciones import RECOMENDACIONES
from app.services.recomendaciones import precargar_recomendaciones
from tests.datos_modulo6 import cargar_escenario, crear_catalogos


@pytest.fixture
def cat(app):
    c = crear_catalogos()
    cargar_escenario(c)
    precargar_recomendaciones()
    return c


def test_precarga_idempotente(cat):
    assert CatRecomendacion.query.count() == len(RECOMENDACIONES)
    insertadas, omitidas = precargar_recomendaciones()
    assert insertadas == 0 and omitidas == []
    assert CatRecomendacion.query.count() == len(RECOMENDACIONES)


def test_recomendaciones_priorizadas(client, cat):
    d = client.get(f"/api/recomendaciones?periodo={cat['periodos']['2026-02'].id_periodo}").get_json()
    rubros = [r["rubro"] for r in d]
    # 1º papel (meta en rojo); 2º el que más aumentó por persona vs ene-2026: ninguno de los demás aumentó
    assert rubros[0] == "papel" and d[0]["motivo"] == "Meta en rojo"
    n_papel = sum(1 for r in RECOMENDACIONES if r["rubro"] == "papel")
    assert set(rubros[:n_papel]) == {"papel"}
    assert d[0]["criterioPrioridad"] == "ALTO"


def test_recomendaciones_mayor_aumento_primero(client, cat):
    d = client.get(f"/api/recomendaciones?periodo={cat['periodos']['2025-02'].id_periodo}").get_json()
    # Ene→Feb 2025: todos suben; papel va primero por estar en rojo, luego el de mayor aumento (electricidad 6.7 %)
    orden = list(dict.fromkeys(r["rubro"] for r in d))
    assert orden[:2] == ["papel", "electricidad"]


def test_recomendaciones_filtro_y_error(client, cat):
    d = client.get("/api/recomendaciones?rubro=agua").get_json()
    assert d and all(r["rubro"] == "agua" for r in d)
    assert client.get("/api/recomendaciones?rubro=gas").status_code == 400


def test_csv(client, cat):
    res = client.get(f"/api/exportar/csv?periodo={cat['periodos']['2026-01'].id_periodo}")
    assert res.status_code == 200
    assert res.mimetype == "text/csv"
    assert "attachment" in res.headers["Content-Disposition"]
    texto = res.get_data(as_text=True)
    assert texto.startswith("﻿")
    filas = list(csv.DictReader(io.StringIO(texto.lstrip("﻿"))))
    assert len(filas) == 6
    elec = [f for f in filas if f["rubro"] == "electricidad"]
    assert {f["medido_o_estimado"] for f in elec} == {"medido", "estimado"}
    org = next(f for f in filas if f["recurso"] == "Residuos orgánicos")
    assert org["valorizado"] == "si" and float(org["emision_kg_co2e"]) == pytest.approx(30)
    assert client.get("/api/exportar/csv").status_code == 400
    assert client.get("/api/exportar/csv?periodo=999").status_code == 404


def test_pdf_periodo(client, cat):
    res = client.get(f"/api/reportes/pdf?periodo={cat['periodos']['2026-02'].id_periodo}")
    assert res.status_code == 200
    assert res.mimetype == "application/pdf"
    assert res.data[:4] == b"%PDF"


def test_piecc_trimestral(client, cat):
    d = client.get("/api/reportes/piecc?anio=2026&trimestre=1").get_json()
    assert d["periodos"] == ["Enero 2026", "Febrero 2026"]
    assert d["periodosBase"] == ["Enero 2025", "Febrero 2025"]
    ind = {i["clave"]: i for i in d["indicadores"]}
    assert ind["valorizado"]["valor"] == pytest.approx(75)
    assert ind["papel_pc"]["estado"] == "Empeora"
    assert ind["agua_pc"]["estado"] == "Mejora"

    res = client.get("/api/reportes/pdf?anio=2026&trimestre=1")
    assert res.status_code == 200 and res.data[:4] == b"%PDF"
    assert client.get("/api/reportes/pdf?anio=2026&trimestre=5").status_code == 400
    assert client.get("/api/reportes/piecc?anio=2030&trimestre=1").status_code == 404
