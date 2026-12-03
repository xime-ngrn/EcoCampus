"""RF21 · Exportar los registros de un periodo a Excel (.xlsx)."""

import io
import json
from datetime import datetime

from openpyxl import load_workbook
from sqlalchemy import text

from app.extensions import db


def _libro(respuesta):
    return load_workbook(io.BytesIO(respuesta.data))


def test_exporta_los_registros_del_periodo(client, capturar, sesion, catalogo, periodos, fila):
    capturar({"kwh": 25000})
    capturar(
        {
            "areaId": catalogo["areas"]["Biblioteca"],
            "kwh": 95000,
            "observaciones": "=HYPERLINK(\"http://malo\")",
        }
    )

    r = client.get(f"/api/exportaciones/registros?periodoId={periodos['abierto']}", headers=sesion("admin"))
    assert r.status_code == 200
    assert r.mimetype == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "registros_ago-dic-2026.xlsx" in r.headers["Content-Disposition"]
    assert r.headers["X-Total-Registros"] == "2"

    libro = _libro(r)
    hoja = libro["Registros"]
    encabezados = [c.value for c in hoja[1]]
    assert encabezados[:3] == ["Folio", "Fecha de registro", "Rubro"]
    filas = list(hoja.iter_rows(min_row=2, values_only=True))
    assert len(filas) == 2
    primera = dict(zip(encabezados, filas[0]))
    assert primera["Rubro"] == "Electricidad"
    assert primera["Área"] == "CFE - Campus"
    assert primera["Tipo de ingreso"] == "Medido"
    assert primera["Cantidad"] == 25000
    assert primera["Emisiones (kg CO2e)"] == 11100
    assert primera["Capturista"] == "Luis Ramírez"
    assert primera["Evidencias"] == 1

    # Lo que escribe el usuario nunca se vuelve fórmula
    celda = hoja.cell(row=3, column=encabezados.index("Observaciones") + 1)
    assert celda.data_type == "s" and celda.value.startswith("=HYPERLINK")

    resumen = {fila_[0]: fila_[1] for fila_ in libro["Periodo"].iter_rows(values_only=True)}
    assert resumen["Periodo"] == "Ago-Dic 2026"
    assert resumen["Registros exportados"] == 2

    bitacora = fila("SELECT * FROM bitacora WHERE accion = 'EXPORTAR'")
    assert bitacora["entidad"] == "periodo_registro"
    assert json.loads(bitacora["valor_nuevo"]) == {"formato": "xlsx", "registros": 2}


def test_periodo_sin_registros_exporta_solo_encabezados(client, sesion, catalogo, periodos):
    r = client.get(f"/api/exportaciones/registros?periodoId={periodos['base']}", headers=sesion("admin"))
    assert r.status_code == 200
    assert _libro(r)["Registros"].max_row == 1


def test_periodo_obligatorio_y_existente(client, sesion, catalogo):
    admin = sesion("admin")
    assert client.get("/api/exportaciones/registros", headers=admin).status_code == 422
    assert client.get("/api/exportaciones/registros?periodoId=999", headers=admin).status_code == 404


def test_solo_el_administrador_exporta(client, sesion, periodos):
    for quien in ("capturista", "directivo"):
        r = client.get(f"/api/exportaciones/registros?periodoId={periodos['abierto']}", headers=sesion(quien))
        assert r.status_code == 403


def test_fechas_en_hora_de_mexico(client, capturar, sesion, periodos):
    registro_id = capturar().get_json()["id"]
    # La base guarda UTC: 15:20 UTC son las 09:20 en el centro de México (UTC−6)
    db.session.execute(
        text("UPDATE registro_ambiental SET fecha_registro = '2026-10-03 15:20:00' WHERE id_registro = :i"),
        {"i": registro_id},
    )
    db.session.commit()
    r = client.get(f"/api/exportaciones/registros?periodoId={periodos['abierto']}", headers=sesion("admin"))
    assert _libro(r)["Registros"]["B2"].value == datetime(2026, 10, 3, 9, 20)
