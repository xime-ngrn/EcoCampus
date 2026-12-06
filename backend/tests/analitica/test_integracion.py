"""Integración del Módulo 6 con los demás: roles, errores con {mensaje, errores} y CSV seguro."""

import csv
import io

import pytest

from app.extensions import db
from app.models import HuellaCarbono, RegistroBitacora
from tests.analitica.datos_modulo6 import cargar_escenario, crear_catalogos, registro


@pytest.fixture
def cat(app):
    c = crear_catalogos()
    cargar_escenario(c)
    return c


def _urls(cat):
    p = cat["periodos"]["2026-01"].id
    return {
        "resumen": f"/api/indicadores/resumen?periodo={p}",
        "tendencias": "/api/indicadores/tendencias?desde=2026-01&hasta=2026-02",
        "recomendaciones": f"/api/recomendaciones?periodo={p}",
        "comparar": f"/api/indicadores/comparar?periodos={cat['periodos']['2025-01'].id},{p}",
        "huella": f"/api/huella?periodo={p}",
        "pdf": f"/api/reportes/pdf?periodo={p}",
        "piecc": "/api/reportes/piecc?anio=2026&trimestre=1",
        "csv": f"/api/exportar/csv?periodo={p}",
    }


# Lo mismo que muestra el menú de router/routes.js a cada rol
PERMITIDOS = {
    "CAPTURISTA": {"resumen", "tendencias", "recomendaciones"},
    "DIRECTIVO": {"resumen", "tendencias", "recomendaciones", "comparar", "huella", "pdf", "piecc"},
}


@pytest.mark.parametrize("rol", ["CAPTURISTA", "DIRECTIVO"])
def test_permisos_por_rol(app, cat, sesion, rol):
    cliente = app.test_client()
    headers = sesion(rol)
    for nombre, url in _urls(cat).items():
        esperado = 200 if nombre in PERMITIDOS[rol] else 403
        assert cliente.get(url, headers=headers).status_code == esperado, (rol, nombre)
    assert cliente.post("/api/huella/recalcular", json={}, headers=headers).status_code == 403


def test_sin_sesion_401(app, cat):
    cliente = app.test_client()
    for url in _urls(cat).values():
        assert cliente.get(url).status_code == 401, url
    assert cliente.post("/api/huella/recalcular").status_code == 401


def test_errores_con_mensaje_y_campo(client, cat):
    r = client.get("/api/indicadores/resumen?periodo=abc")
    assert r.status_code == 422
    assert r.get_json()["errores"] == {"periodo": "'periodo' debe ser un número."}


def test_recalcular_queda_en_la_bitacora(client, cat):
    r = client.post("/api/huella/recalcular", json={"periodo": cat["periodos"]["2026-01"].id})
    assert r.status_code == 200 and r.get_json()["recalculados"] == 6
    asiento = RegistroBitacora.query.filter_by(accion="RECALCULAR").one()
    assert asiento.entidad == "huella_carbono"


def test_csv_neutraliza_formulas(client, cat):
    r = registro(cat, "papel", "2026-02", 5, "kg")
    r.observaciones = '=HYPERLINK("http://malicioso","clic")'
    db.session.commit()
    texto = client.get(f"/api/exportar/csv?periodo={cat['periodos']['2026-02'].id}").get_data(as_text=True)
    filas = list(csv.DictReader(io.StringIO(texto.lstrip("﻿"))))
    fila = next(f for f in filas if f["observaciones"])
    assert fila["observaciones"].startswith("'=")


def test_una_sola_huella_por_registro_aunque_se_modifique(cat):
    r = registro(cat, "agua", "2026-01", 100, "m3", folio=None)
    db.session.commit()
    r.folio = "AGU-000999"  # como RF7 y RF8, que ponen el folio después del primer flush
    db.session.commit()
    assert HuellaCarbono.query.filter_by(id_registro=r.id_registro).count() == 1
    assert float(r.huella.emision_kg_co2e) == pytest.approx(34.4)
