"""RF18 · Dar seguimiento a metas: avance = (base − actual) / (base − objetivo) × 100 y semáforo.

Escenario: en el periodo base (cerrado) hay 30,000 kWh del campus y 10,000 de la biblioteca. La meta
de todo el campus es reducir 10 %: base 40,000 → objetivo 36,000 en el periodo «abierto».
"""

from decimal import Decimal

import pytest
from sqlalchemy import select, text

from app.extensions import db
from app.models import RegistroAmbiental
from app.services import seguimiento_metas
from app.services.seguimiento_metas import AMARILLO, ROJO, VERDE, calcular_avance, color_semaforo


# ------------------------------------------------------------------ fórmula y semáforo
@pytest.mark.parametrize(
    ("actual", "avance"),
    [
        (36000, Decimal("100.00")),  # llegó justo al objetivo
        (38000, Decimal("50.00")),
        (40000, Decimal("0.00")),  # igual que el base
        (35000, Decimal("125.00")),  # redujo más de lo pedido
        (44000, Decimal("-100.00")),  # el consumo subió
        (37999.5, Decimal("50.01")),
    ],
)
def test_formula_del_avance(actual, avance):
    assert calcular_avance(40000, 36000, actual) == avance


def test_el_avance_cabe_en_la_columna():
    assert calcular_avance(100, 99.99, 0) == Decimal("999.99")
    assert calcular_avance(100, 99.99, 1000) == Decimal("-999.99")
    assert calcular_avance(100, 100, 50) == Decimal("0.00")  # sin reducción pedida no hay avance


@pytest.mark.parametrize(
    ("avance", "color"),
    [(150, VERDE), (100, VERDE), (99.99, AMARILLO), (50, AMARILLO), (49.99, ROJO), (0, ROJO), (-20, ROJO)],
)
def test_semaforo(avance, color):
    assert color_semaforo(avance) == color


# ------------------------------------------------------------------ escenario
@pytest.fixture
def consumo_base(catalogo, periodos, usuarios):
    """Electricidad del periodo base: 30,000 kWh del campus y 10,000 de la biblioteca."""
    for numero, (area, cantidad) in enumerate((("CFE - Campus", 30000), ("Biblioteca", 10000)), start=1):
        db.session.execute(
            text(
                "INSERT INTO registro_ambiental (folio, id_periodo, id_recurso, id_area, "
                "id_usuario_capturista, tipo_ingreso, cantidad, unidad_capturada, estado_registro) "
                "VALUES (:f, :p, :r, :a, :u, 'LECTURA_DIRECTA', :c, 'kWh', 'VIGENTE')"
            ),
            {
                "f": f"ELE-B{numero}",
                "p": periodos["base"],
                "r": catalogo["recursos"]["ELECTRICIDAD"],
                "a": catalogo["areas"][area],
                "u": usuarios["capturista"],
                "c": cantidad,
            },
        )
    db.session.commit()


@pytest.fixture
def crear_meta(client, sesion, consumo_base, periodos):
    """crear_meta(areaId=None, porcentaje=10) → la meta como la responde la API."""
    headers = sesion("directivo")

    def _crear(area_id=None, porcentaje=10):
        datos = {
            "rubro": "electricidad",
            "areaId": area_id,
            "porcentajeReduccion": porcentaje,
            "periodoBaseId": periodos["base"],
            "periodoObjetivoId": periodos["abierto"],
        }
        r = client.post("/api/metas", json=datos, headers=headers)
        assert r.status_code == 201, r.get_json()
        return r.get_json()

    return _crear


@pytest.fixture
def listar(client, sesion):
    headers = sesion("directivo")

    def _listar():
        return {m["id"]: m for m in client.get("/api/metas", headers=headers).get_json()}

    return _listar


def _guardada(fila, meta_id):
    """La meta tal como quedó en la base (lo que leen el PDF y las recomendaciones)."""
    meta = fila("SELECT * FROM meta_reduccion WHERE id_meta = :i", i=meta_id)
    return float(meta["porcentaje_avance"]), meta["color_semaforo"]


def test_sin_registros_en_el_periodo_objetivo(crear_meta):
    meta = crear_meta()
    assert meta["sinDatos"] is True
    assert meta["valorActual"] == 0.0
    assert meta["porcentajeAvance"] == 0.0 and meta["semaforo"] == "rojo"
    assert meta["periodoObjetivoAbierto"] is True


def test_capturar_en_el_periodo_objetivo_actualiza_la_meta_guardada(crear_meta, capturar, listar, fila):
    meta = crear_meta()
    assert capturar({"kwh": 37000}).status_code == 201  # campus en el periodo abierto

    # El listener ya la guardó, sin consultar /api/metas
    assert _guardada(fila, meta["id"]) == (75.0, "AMARILLO")  # (40,000 − 37,000) / 4,000

    actualizada = listar()[meta["id"]]
    assert actualizada["valorActual"] == 37000.0
    assert actualizada["porcentajeAvance"] == 75.0
    assert actualizada["semaforo"] == "amarillo"
    assert actualizada["sinDatos"] is False


def test_meta_de_un_area_en_verde(crear_meta, capturar, catalogo, fila):
    meta = crear_meta(area_id=catalogo["areas"]["Biblioteca"])  # base 10,000 → objetivo 9,000
    capturar({"areaId": catalogo["areas"]["Biblioteca"], "kwh": 8500})
    assert _guardada(fila, meta["id"]) == (150.0, "VERDE")
    # Un registro de otra área no la mueve
    capturar({"kwh": 30000})
    assert _guardada(fila, meta["id"]) == (150.0, "VERDE")


def test_la_meta_nace_con_avance_si_ya_hay_registros(capturar, crear_meta):
    capturar({"kwh": 39000})
    meta = crear_meta()
    assert meta["porcentajeAvance"] == 25.0  # (40,000 − 39,000) / 4,000
    assert meta["semaforo"] == "rojo"
    assert meta["sinDatos"] is False


def test_anular_un_registro_recalcula(crear_meta, capturar, fila):
    meta = crear_meta()
    folio = capturar({"kwh": 36000}).get_json()["folio"]
    assert _guardada(fila, meta["id"]) == (100.0, "VERDE")

    registro = db.session.scalar(select(RegistroAmbiental).where(RegistroAmbiental.folio == folio))
    registro.estado_registro = "ANULADO"
    db.session.commit()
    assert _guardada(fila, meta["id"]) == (0.0, "ROJO")  # sin registros vigentes: «sin datos»


def test_corregir_el_periodo_base_actualiza_base_y_objetivo(crear_meta, capturar, fila, listar):
    """Una corrección (RF13) en el periodo base también mueve el valor base y el objetivo."""
    meta = crear_meta()
    capturar({"kwh": 39600})
    registro = db.session.scalar(select(RegistroAmbiental).where(RegistroAmbiental.folio == "ELE-B1"))
    registro.cantidad = Decimal("34000")  # el campus era 34,000, no 30,000
    db.session.commit()

    guardada = fila("SELECT * FROM meta_reduccion WHERE id_meta = :i", i=meta["id"])
    assert float(guardada["valor_base"]) == 44000.0
    assert float(guardada["valor_objetivo"]) == 39600.0
    assert _guardada(fila, meta["id"]) == (100.0, "VERDE")  # (44,000 − 39,600) / 4,400
    assert listar()[meta["id"]]["valorBase"] == 44000.0


def test_recalcular_metas_creadas_antes_de_rf18(crear_meta, capturar, fila):
    meta = crear_meta()
    capturar({"kwh": 37000})
    # Como quedaron las metas de RF17 antes de este cambio
    db.session.execute(text("UPDATE meta_reduccion SET porcentaje_avance = 0, color_semaforo = 'ROJO'"))
    db.session.commit()
    assert seguimiento_metas.recalcular_metas() == 1
    assert _guardada(fila, meta["id"]) == (75.0, "AMARILLO")


# ------------------------------------------------------------------ para el dashboard
def test_seguimiento_para_el_dashboard(client, sesion, crear_meta, capturar, catalogo, fila):
    campus = crear_meta()
    biblioteca = crear_meta(area_id=catalogo["areas"]["Biblioteca"])
    capturar({"kwh": 37000})  # campus → 75 %, amarillo; la biblioteca sigue sin registros
    cancelada = crear_meta(area_id=catalogo["areas"]["CFE - Campus"], porcentaje=20)  # se cancela
    db.session.execute(
        text("UPDATE meta_reduccion SET estado_meta = 'CANCELADA' WHERE id_meta = :i"), {"i": cancelada["id"]}
    )
    db.session.commit()

    r = client.get("/api/metas/seguimiento", headers=sesion("capturista"))
    assert r.status_code == 200
    datos = r.get_json()
    assert [m["id"] for m in datos["metas"]] == [biblioteca["id"], campus["id"]]  # solo activas
    assert datos["resumen"] == {"verde": 0, "amarillo": 1, "rojo": 0, "sinDatos": 1}
    assert all("directivo" not in m for m in datos["metas"])
    por_id = {m["id"]: m for m in datos["metas"]}
    assert por_id[campus["id"]]["porcentajeAvance"] == 75.0
    assert por_id[biblioteca["id"]]["sinDatos"] is True


def test_seguimiento_exige_sesion_y_la_lista_completa_sigue_restringida(client, sesion, crear_meta):
    crear_meta()
    assert client.get("/api/metas/seguimiento").status_code == 401
    assert client.get("/api/metas", headers=sesion("capturista")).status_code == 403
