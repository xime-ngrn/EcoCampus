"""RF15 (dashboard) y RF16 (comparativos)."""

import time

import pytest

from app.extensions import db
from tests.analitica.datos_modulo6 import cargar_escenario, crear_catalogos, registro


@pytest.fixture
def cat(app):
    c = crear_catalogos()
    cargar_escenario(c)
    return c


def _id(cat, clave):
    return cat["periodos"][clave].id


def test_resumen_de_un_periodo(client, cat):
    res = client.get(f"/api/indicadores/resumen?periodo={_id(cat, '2026-01')}")
    assert res.status_code == 200
    d = res.get_json()
    elec = d["totales"]["electricidad"]
    assert elec["total"] == pytest.approx(33000)
    assert elec["medido"] == pytest.approx(26400)
    assert elec["estimado"] == pytest.approx(6600)
    assert d["totales"]["agua"]["estimado"] == pytest.approx(380)
    assert d["residuos"]["total"] == pytest.approx(400)
    assert d["residuos"]["porcentajeValorizado"] == pytest.approx(75.0)  # 300 composta / 400
    # Huella: 33000×0.444 + 380×0.344 + 50×0.9 + 300×0.1
    assert d["huella"]["total"] == pytest.approx(14652 + 130.72 + 45 + 30, abs=0.05)
    assert d["poblacion"] == 1200
    assert d["porPersona"]["electricidad"] == pytest.approx(27.5)
    assert d["porDiaHabil"]["agua"] == pytest.approx(19)


def test_resumen_por_rango_y_area(client, cat):
    d = client.get("/api/indicadores/resumen?desde=2026-01&hasta=2026-02&area=" + str(cat["areas"][1].id_area)).get_json()
    assert len(d["periodos"]) == 2
    assert d["totales"]["electricidad"]["total"] == pytest.approx(6600 + 6000)  # solo lo estimado del área 1
    assert d["totales"]["papel"]["total"] == pytest.approx(110)
    assert d["diasHabiles"] == 39


def test_tendencias_formato_chartjs(client, cat):
    d = client.get("/api/indicadores/tendencias?desde=2025-01-01&hasta=2026-12-31").get_json()
    assert d["etiquetas"] == ["Enero 2025", "Febrero 2025", "Enero 2026", "Febrero 2026"]
    assert d["series"]["electricidad"]["medido"] == [24000, 25600, 26400, 24000]
    assert d["series"]["agua"]["medido"] == [0, 0, 0, 0]
    assert d["series"]["porcentajeValorizado"] == [75.0] * 4
    assert len(d["series"]["huella"]["total"]) == 4


def test_comparar_periodos(client, cat):
    d = client.get(f"/api/indicadores/comparar?periodos={_id(cat, '2025-01')},{_id(cat, '2026-01')}").get_json()
    assert d["modo"] == "periodos" and d["base"] == "Enero 2025"
    var = d["columnas"][1]["variacionVsBase"]
    assert var["absoluto"]["papel"]["diferencia"] == pytest.approx(10)
    assert var["absoluto"]["papel"]["porcentaje"] == pytest.approx(25)
    # por persona: 40/1000 → 50/1200
    assert var["porPersona"]["papel"]["porcentaje"] == pytest.approx((50 / 1200 - 0.04) / 0.04 * 100, abs=0.01)
    assert d["columnas"][0]["variacionVsBase"]["absoluto"]["agua"]["porcentaje"] == 0


def test_comparar_areas(client, cat):
    a0, a1 = cat["areas"][0].id_area, cat["areas"][1].id_area
    d = client.get(f"/api/indicadores/comparar?areas={a0},{a1}&periodo={_id(cat, '2026-01')}").get_json()
    assert d["modo"] == "areas"
    assert [c["etiqueta"] for c in d["columnas"]] == ["Edificio principal", "Cafetería"]
    assert d["columnas"][1]["absoluto"]["papel"] == pytest.approx(50)
    assert d["columnas"][0]["absoluto"]["papel"] == 0


@pytest.mark.parametrize(
    "url,status",
    [("/api/indicadores/resumen", 422), ("/api/indicadores/resumen?periodo=999", 404),
     ("/api/indicadores/resumen?periodo=abc", 422), ("/api/indicadores/comparar?periodos=1", 422),
     ("/api/indicadores/resumen?desde=2030-01", 404), ("/api/indicadores/comparar?areas=1&periodo=1", 422)],
)  # fmt: skip
def test_errores(client, cat, url, status):
    res = client.get(url)
    assert res.status_code == status
    assert "mensaje" in res.get_json()


def test_rnf7_5000_registros(client, cat):
    """RNF7: los indicadores del dashboard responden muy por debajo de 10 s con 5,000 registros."""
    recursos = ["electricidad", "agua", "papel", "organico", "reciclable"]
    for i in range(5000):
        registro(cat, recursos[i % 5], "2026-02", 10 + i % 7, "kg" if i % 5 > 1 else ("kWh" if i % 5 == 0 else "m3"),
                 area=i % 2, tipo="MEDIDO" if i % 3 else "ESTIMADO", destino="Reciclaje" if i % 5 == 4 else None)  # fmt: skip
    db.session.commit()
    inicio = time.perf_counter()
    for url in (f"/api/indicadores/resumen?periodo={_id(cat, '2026-02')}",
                "/api/indicadores/tendencias?desde=2025-01&hasta=2026-12",
                f"/api/indicadores/comparar?periodos={_id(cat, '2026-01')},{_id(cat, '2026-02')}"):  # fmt: skip
        assert client.get(url).status_code == 200
    assert time.perf_counter() - inicio < 10
    assert client.get(f"/api/indicadores/resumen?periodo={_id(cat, '2026-02')}").get_json()["registros"] == 5006
