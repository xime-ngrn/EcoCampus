"""RF12 · Validación compartida de los registros (services/validacion.py).

Las reglas: cantidad numérica y positiva, dentro del rango de RF6 (fuera del rango solo con
observaciones) y sin otro registro vigente del mismo recurso, periodo y área. Aquí se prueba el
servicio solo; tests/registros/test_consumo_agua.py y test_consumo_electrico.py prueban que
agua (RF7) y electricidad (RF8) lo usan.
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.extensions import db
from app.models import AreaEdificio, CatRecursoResiduo
from app.services import validacion
from app.services.errores import ReglaNegocioError

AGUA = SimpleNamespace(rango_min=Decimal("10"), rango_max=Decimal("5000"), unidad_medida="m3")


# ------------------------------------------------------------- cantidad
@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(30.25, Decimal("30.25")), ("12", Decimal("12")), (Decimal("0.01"), Decimal("0.01")), (7, Decimal("7"))],
)
def test_cantidad_valida(valor, esperado):
    assert validacion.revisar_cantidad(valor) == (esperado, None)


@pytest.mark.parametrize(
    ("valor", "motivo"),
    [
        (None, "número"),
        ("", "número"),
        ("abc", "número"),
        (True, "número"),
        ("nan", "número"),
        ("inf", "número"),
        (0, "mayor que 0"),
        (-3, "mayor que 0"),
        (Decimal("10000000000"), "demasiado grande"),
    ],
)
def test_cantidad_invalida(valor, motivo):
    cantidad, error = validacion.revisar_cantidad(valor)
    assert cantidad is None
    assert motivo in error


# ------------------------------------------------------------- rango de RF6
@pytest.mark.parametrize("cantidad", [10, 30.25, 5000])
def test_dentro_del_rango_incluye_los_limites(cantidad):
    assert validacion.revisar_rango(AGUA, cantidad) == (validacion.VALIDO, None)


@pytest.mark.parametrize("observaciones", [None, "", "   "])
def test_fuera_del_rango_sin_justificacion_no_se_guarda(observaciones):
    estado, motivo = validacion.revisar_rango(AGUA, 5, observaciones)
    assert estado == validacion.FUERA_DE_RANGO_JUSTIFICADO
    assert motivo == (
        "La cantidad (5 m³) está fuera del rango esperado (10 a 5,000 m³). "
        "Explica el motivo en las observaciones para poder guardarla."
    )


def test_fuera_del_rango_con_justificacion_se_acepta():
    estado, motivo = validacion.revisar_rango(AGUA, 6200.5, "Se repararon fugas en los baños.")
    assert (estado, motivo) == (validacion.FUERA_DE_RANGO_JUSTIFICADO, None)


def test_la_unidad_del_mensaje_se_puede_indicar():
    electricidad = SimpleNamespace(rango_min=Decimal("100"), rango_max=Decimal("80000"), unidad_medida="kWh")
    _, motivo = validacion.revisar_rango(electricidad, 95000, unidad="kWh")
    assert "(95,000 kWh)" in motivo and "(100 a 80,000 kWh)" in motivo


# ------------------------------------------------------------- duplicados
@pytest.fixture
def registro_agua(catalogo, periodos, usuarios):
    """Inserta un registro de agua de Biblioteca en el periodo abierto → función (estado) → id."""

    def _insertar(estado="VIGENTE", area="Biblioteca", folio="AGU-000001"):
        id_registro = db.session.execute(
            text(
                "INSERT INTO registro_ambiental (folio, id_periodo, id_recurso, id_area, "
                "id_usuario_capturista, tipo_ingreso, cantidad, unidad_capturada, estado_registro) "
                "VALUES (:f, :p, :r, :a, :u, 'LECTURA_DIRECTA', 30, 'm3', :e)"
            ),
            {
                "f": folio,
                "p": periodos["abierto"],
                "r": catalogo["recursos"]["AGUA"],
                "a": catalogo["areas"][area],
                "u": usuarios["capturista"],
                "e": estado,
            },
        ).lastrowid
        db.session.commit()
        return id_registro

    return _insertar


@pytest.fixture
def agua_biblioteca(catalogo):
    return (
        db.session.get(CatRecursoResiduo, catalogo["recursos"]["AGUA"]),
        db.session.get(AreaEdificio, catalogo["areas"]["Biblioteca"]),
    )


def test_duplicado_del_mismo_recurso_periodo_y_area(registro_agua, agua_biblioteca, periodos):
    registro_agua()
    recurso, area = agua_biblioteca
    with pytest.raises(ReglaNegocioError) as error:
        validacion.exigir_sin_duplicado(periodos["abierto"], recurso, area, nombre_periodo="Ago-Dic 2026")
    assert error.value.status == 409
    assert error.value.mensaje == (
        "Ya existe un registro de agua de «Biblioteca» en «Ago-Dic 2026» (folio AGU-000001). "
        "Corrígelo desde Mis registros."
    )


def test_sin_duplicado_en_otra_area_otro_periodo_o_si_no_esta_vigente(
    registro_agua, agua_biblioteca, periodos
):
    recurso, area = agua_biblioteca
    registro_agua(area="CFE - Campus", folio="AGU-000002")
    registro_agua(estado="ANULADO", folio="AGU-000003")
    validacion.exigir_sin_duplicado(periodos["abierto"], recurso, area)  # no lanza
    registro_agua(folio="AGU-000004")
    validacion.exigir_sin_duplicado(periodos["mensual"], recurso, area)  # otro periodo: no lanza


def test_al_corregir_un_registro_no_choca_consigo_mismo(registro_agua, agua_biblioteca, periodos):
    """RF13 pasará el id del registro que corrige."""
    id_registro = registro_agua()
    recurso, area = agua_biblioteca
    assert validacion.buscar_duplicado(periodos["abierto"], recurso.id_recurso, area.id_area, id_registro) is None
    validacion.exigir_sin_duplicado(periodos["abierto"], recurso, area, excluir_id=id_registro)


def test_mensaje_sin_folio_ni_nombre_de_periodo(registro_agua, agua_biblioteca, periodos):
    id_registro = registro_agua(folio=None)
    recurso, area = agua_biblioteca
    with pytest.raises(ReglaNegocioError) as error:
        validacion.exigir_sin_duplicado(periodos["abierto"], recurso, area)
    assert f"en este periodo (registro {id_registro})" in error.value.mensaje


# ------------------------------------------------------------- todo junto
def test_validar_registro_devuelve_cantidad_y_estado(agua_biblioteca, periodos):
    recurso, area = agua_biblioteca
    comun = {"recurso": recurso, "area": area, "id_periodo": periodos["abierto"]}
    assert validacion.validar_registro(cantidad=30.25, **comun) == {
        "cantidad": Decimal("30.25"),
        "validacion": "valido",
    }
    fuera = validacion.validar_registro(cantidad=8000, observaciones="Llenado de cisterna.", **comun)
    assert fuera["validacion"] == "fuera_de_rango_justificado"


@pytest.mark.parametrize(
    ("cambios", "campo"),
    [
        ({"cantidad": "abc", "campo": "lecturaFinal"}, "lecturaFinal"),
        ({"cantidad": 0}, "cantidad"),
        ({"cantidad": 8000}, "observaciones"),
    ],
)
def test_validar_registro_lanza_422_con_el_motivo(agua_biblioteca, periodos, cambios, campo):
    recurso, area = agua_biblioteca
    datos = {"recurso": recurso, "area": area, "id_periodo": periodos["abierto"], **cambios}
    with pytest.raises(ReglaNegocioError) as error:
        validacion.validar_registro(**datos)
    assert error.value.status == 422
    assert list(error.value.errores) == [campo]
    assert error.value.mensaje == error.value.errores[campo]  # la pantalla puede mostrar solo el mensaje


def test_validar_registro_revisa_el_duplicado_al_final(registro_agua, agua_biblioteca, periodos):
    registro_agua()
    recurso, area = agua_biblioteca
    datos = {"recurso": recurso, "area": area, "id_periodo": periodos["abierto"]}
    with pytest.raises(ReglaNegocioError) as error:
        validacion.validar_registro(cantidad=0, **datos)
    assert error.value.status == 422  # primero la cantidad
    with pytest.raises(ReglaNegocioError) as error:
        validacion.validar_registro(cantidad=40, **datos)
    assert error.value.status == 409
