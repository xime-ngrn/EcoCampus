"""Datos de prueba compartidos por las pruebas del Módulo 6."""

from datetime import date

from app.extensions import db
from app.models import (
    AreaEdificio,
    CatRecursoResiduo,
    FactorEmisionConversion,
    MetaReduccion,
    PeriodoRegistro,
    RegistroAmbiental,
    Rol,
    Usuario,
)


def crear_catalogos():
    rol = Rol(nombre_rol="capturista", descripcion_permisos="Captura")
    db.session.add(rol)
    db.session.flush()
    usuario = Usuario(id_rol=rol.id_rol, nombre_completo="L. Ramírez", correo_electronico="l@ipn.mx", password_hash="x")
    areas = [AreaEdificio(nombre_area="Edificio principal", tipo_espacio="Aulas"),
             AreaEdificio(nombre_area="Cafetería", tipo_espacio="Servicios")]  # fmt: skip
    recursos = {
        "agua": CatRecursoResiduo(nombre="Agua potable", unidad_medida="m3", rango_max=10000),
        "electricidad": CatRecursoResiduo(nombre="Energía eléctrica", unidad_medida="kWh", rango_max=100000),
        "papel": CatRecursoResiduo(nombre="Papel bond", unidad_medida="kg", rango_max=1000),
        "organico": CatRecursoResiduo(nombre="Residuos orgánicos", categoria_circular="ORGANICO", unidad_medida="kg", rango_max=5000),
        "reciclable": CatRecursoResiduo(nombre="Inorgánicos reciclables", categoria_circular="INORGANICO_RECICLABLE", unidad_medida="kg", rango_max=5000),
    }  # fmt: skip
    db.session.add_all([usuario, *areas, *recursos.values()])
    db.session.flush()

    def factor(rec, valor, unidad, desde, hasta=None, vigente=True):
        return FactorEmisionConversion(
            id_recurso=recursos[rec].id_recurso, valor_factor=valor, unidad_factor=unidad, alcance="ALCANCE_2",
            fuente_oficial="Prueba", fecha_vigencia=desde, vigente_hasta=hasta, es_vigente=vigente,
        )  # fmt: skip

    factores = {
        # Electricidad: 2025 con un factor viejo, 2026 con el del SEN (0.444 tCO2e/MWh)
        "elec_2025": factor("electricidad", 0.5, "tCO2e/MWh", date(2025, 1, 1), date(2025, 12, 31), vigente=False),
        "elec_2026": factor("electricidad", 0.444, "tCO2e/MWh", date(2026, 1, 1)),
        "agua": factor("agua", 0.344, "kgCO2e/m3", date(2025, 1, 1)),
        "papel": factor("papel", 0.9, "kgCO2e/kg", date(2025, 1, 1)),
        "organico": factor("organico", 0.1, "kgCO2e/kg", date(2025, 1, 1)),
        # Reciclables sin factor: no generan huella
    }
    db.session.add_all(factores.values())

    def periodo(nombre, inicio, fin, alumnos, dias):
        return PeriodoRegistro(nombre_periodo=nombre, fecha_inicio=inicio, fecha_fin=fin, estado="CERRADO",
                               poblacion_alumnos=alumnos, poblacion_docentes=80, poblacion_paae=20, dias_habiles=dias)  # fmt: skip

    periodos = {
        "2025-01": periodo("Enero 2025", date(2025, 1, 1), date(2025, 1, 31), 900, 20),
        "2025-02": periodo("Febrero 2025", date(2025, 2, 1), date(2025, 2, 28), 900, 20),
        "2026-01": periodo("Enero 2026", date(2026, 1, 1), date(2026, 1, 31), 1100, 20),
        "2026-02": periodo("Febrero 2026", date(2026, 2, 1), date(2026, 2, 28), 1100, 19),
    }
    db.session.add_all(periodos.values())
    db.session.commit()
    return {"usuario": usuario, "areas": areas, "recursos": recursos, "factores": factores, "periodos": periodos}


def registro(cat, rec, periodo, cantidad, unidad, area=0, tipo="MEDIDO", destino=None, folio=None):
    r = RegistroAmbiental(
        folio=folio, id_periodo=cat["periodos"][periodo].id_periodo, id_recurso=cat["recursos"][rec].id_recurso,
        id_area=cat["areas"][area].id_area, id_usuario_capturista=cat["usuario"].id_usuario,
        tipo_ingreso=tipo, cantidad=cantidad, unidad_capturada=unidad, destino_residuo=destino,
    )  # fmt: skip
    db.session.add(r)
    return r


def cargar_escenario(cat):
    """Escenario con medidos/estimados, residuos valorizados y no valorizados, dos áreas."""
    for per, kwh, agua, papel in (("2025-01", 30000, 400, 40), ("2025-02", 32000, 420, 42),
                                  ("2026-01", 33000, 380, 50), ("2026-02", 30000, 360, 60)):  # fmt: skip
        registro(cat, "electricidad", per, kwh * 0.8, "kWh", tipo="MEDIDO")
        registro(cat, "electricidad", per, kwh * 0.2, "kWh", area=1, tipo="ESTIMACION_PROXY")
        registro(cat, "agua", per, agua, "m3", tipo="ESTIMADO")
        registro(cat, "papel", per, papel, "kg", area=1)
        registro(cat, "organico", per, 300, "kg", area=1, destino="Composta")
        registro(cat, "reciclable", per, 100, "kg", destino="Disposición final")
    db.session.commit()
    meta = MetaReduccion(
        id_recurso=cat["recursos"]["papel"].id_recurso, id_periodo_base=cat["periodos"]["2025-01"].id_periodo,
        id_periodo_objetivo=cat["periodos"]["2026-02"].id_periodo, id_usuario_directivo=cat["usuario"].id_usuario,
        porcentaje_reduccion=10, valor_base=40, valor_objetivo=36, porcentaje_avance=0, color_semaforo="ROJO",
    )  # fmt: skip
    db.session.add(meta)
    db.session.commit()
