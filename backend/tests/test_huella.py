"""RF14 · Cálculo y recálculo automático de la huella de carbono."""

import pytest

from app.extensions import db
from app.models import HuellaCarbono
from app.services.clasificacion import factor_kg_co2e_por_unidad
from tests.datos_modulo6 import crear_catalogos, registro


@pytest.fixture
def cat(app):
    return crear_catalogos()


def test_crea_huella_al_guardar(cat):
    r = registro(cat, "electricidad", "2026-01", 1000, "kWh")
    db.session.commit()
    assert r.huella is not None
    assert float(r.huella.emision_kg_co2e) == pytest.approx(444.0)  # 1000 kWh × 0.444 kg/kWh
    assert r.huella.id_factor == cat["factores"]["elec_2026"].id_factor
    assert r.huella.id_periodo == r.id_periodo


def test_usa_factor_vigente_en_el_periodo(cat):
    viejo = registro(cat, "electricidad", "2025-01", 1000, "kWh")
    db.session.commit()
    assert float(viejo.huella.emision_kg_co2e) == pytest.approx(500.0)  # factor 2025 = 0.5 t/MWh


def test_recalcula_al_modificar(cat):
    r = registro(cat, "agua", "2026-01", 100, "m3")
    db.session.commit()
    assert float(r.huella.emision_kg_co2e) == pytest.approx(34.4)
    r.cantidad = 200
    db.session.commit()
    assert float(r.huella.emision_kg_co2e) == pytest.approx(68.8)
    assert HuellaCarbono.query.count() == 1


def test_borra_huella_al_eliminar_registro(cat):
    r = registro(cat, "papel", "2026-01", 10, "kg")
    db.session.commit()
    assert HuellaCarbono.query.count() == 1
    db.session.delete(r)
    db.session.commit()
    assert HuellaCarbono.query.count() == 0


def test_baja_logica_quita_la_huella(cat):
    r = registro(cat, "papel", "2026-01", 10, "kg")
    db.session.commit()
    r.estado_registro = "ELIMINADO"
    db.session.commit()
    assert HuellaCarbono.query.count() == 0


def test_resmas_se_convierten_a_kg(cat):
    r = registro(cat, "papel", "2026-01", 10, "resmas")
    db.session.commit()
    assert float(r.huella.emision_kg_co2e) == pytest.approx(10 * 2.26 * 0.9)


def test_recurso_sin_factor_no_genera_huella(cat):
    r = registro(cat, "reciclable", "2026-01", 50, "kg", destino="Reciclaje")
    db.session.commit()
    assert r.huella is None


@pytest.mark.parametrize(
    "valor,unidad_factor,unidad_reg,esperado",
    [(0.444, "tCO2e/MWh", "kWh", 0.444), (0.444, "tCO₂e/MWh", "MWh", 444), (1, "kgCO2e/L", "m³", 1000),
     (0.9, "kgCO2e/kg", "t", 900), (2.5, "kg CO2e", "kg", 2.5)],
)  # fmt: skip
def test_conversion_de_unidades(valor, unidad_factor, unidad_reg, esperado):
    assert factor_kg_co2e_por_unidad(valor, unidad_factor, unidad_reg) == pytest.approx(esperado)


def test_unidades_incompatibles():
    with pytest.raises(ValueError):
        factor_kg_co2e_por_unidad(0.444, "tCO2e/MWh", "m3")


def test_endpoint_huella_y_recalcular(client, cat):
    registro(cat, "electricidad", "2026-01", 1000, "kWh")
    registro(cat, "papel", "2026-01", 10, "kg")
    db.session.commit()
    res = client.get(f"/api/huella?periodo={cat['periodos']['2026-01'].id_periodo}")
    assert res.status_code == 200
    datos = res.get_json()
    assert datos["porFuente"]["electricidad"] == pytest.approx(444)
    assert datos["total"] == pytest.approx(453)

    # El admin corrige el factor de papel y recalcula
    cat["factores"]["papel"].valor_factor = 1.0
    db.session.commit()
    res = client.post("/api/huella/recalcular", json={"periodo": cat["periodos"]["2026-01"].id_periodo})
    assert res.get_json() == {"recalculados": 2}
    assert client.get(f"/api/huella?periodo={cat['periodos']['2026-01'].id_periodo}").get_json()["total"] == pytest.approx(454)
