"""Datos semilla de EcoCampus: roles, usuarios de prueba y catálogos.

    SEED_PASSWORD=MiClave2026 python seed.py

El repositorio es público, así que las contraseñas NO se escriben aquí: todas las cuentas de
prueba usan SEED_PASSWORD; si no se define, se genera una al azar y se imprime una sola vez.
Solo se crean los registros que faltan; los existentes no se modifican.
"""

import os
import secrets
from datetime import date

from app import create_app
from app.extensions import db
from app.models.auth_models import Rol, Usuario
from app.models.periodo import Periodo
from app.models.dominio_models import (
    AreaEdificio,
    CatRecursoResiduo,
    FactorEmisionConversion,
    CatRecomendacion,
)
from app.services.auth_service import BcryptHash, validar_politica_contrasena


def _password_semilla():
    password = os.getenv("SEED_PASSWORD")
    if password:
        if not validar_politica_contrasena(password):
            raise SystemExit("SEED_PASSWORD debe tener 8+ caracteres, una mayúscula y un número.")
        return password
    password = f"Eco{secrets.token_urlsafe(9)}1"
    print(f"SEED_PASSWORD no está definida. Contraseña generada para las cuentas nuevas: {password}")
    return password


def ejecutar_seed():
    app = create_app()
    with app.app_context():
        db.create_all()

        roles_data = [
            ("ADMINISTRADOR", "Configura usuarios, roles, periodos, factores de emisión y exportaciones"),
            ("CAPTURISTA", "Registra consumos, residuos y evidencias documentales en periodos abiertos"),
            ("DIRECTIVO", "Consulta dashboard, comparativas, define metas de reducción y genera reportes"),
        ]
        roles_map = {}
        for nombre, desc in roles_data:
            rol = Rol.query.filter_by(nombre_rol=nombre).first()
            if not rol:
                rol = Rol(nombre_rol=nombre, descripcion_permisos=desc)
                db.session.add(rol)
                db.session.flush()
            roles_map[nombre] = rol.id_rol

        usuarios_data = [
            ("Ana Torres Ríos", "a.torres@escuela.edu.mx", "ADMINISTRADOR", "Sistemas", "ACTIVA"),
            ("Dra. Patricia Vega", "p.vega@escuela.edu.mx", "DIRECTIVO", "Dirección", "ACTIVA"),
            ("Luis Ramírez Ortega", "l.ramirez@escuela.edu.mx", "CAPTURISTA", "Mantenimiento", "ACTIVA"),
            ("Mariana Cruz", "m.cruz@escuela.edu.mx", "CAPTURISTA", "Servicios generales", "ACTIVA"),
            ("Ricardo Peña", "r.pena@escuela.edu.mx", "CAPTURISTA", "Cafetería", "INACTIVA"),
        ]
        faltantes = [u for u in usuarios_data if not Usuario.query.filter_by(correo_electronico=u[1]).first()]
        password = _password_semilla() if faltantes else None
        for nombre, correo, rol_nom, area, estado in faltantes:
            db.session.add(
                Usuario(
                    id_rol=roles_map[rol_nom],
                    nombre_completo=nombre,
                    correo_electronico=correo,
                    password_hash=BcryptHash.generar_hash(password),
                    area_adscripcion=area,
                    estado_cuenta=estado,
                )
            )

        areas_data = [
            ("CFE - Campus", "Campus General"),
            ("M-01 - Edificio principal", "Edificio Académico"),
            ("Laboratorios de Cómputo", "Laboratorio"),
            ("Biblioteca", "Servicios Educativos"),
            ("Control escolar", "Administrativo"),
            ("Patio norte", "Almacén Temporal / Acopio"),
            ("Cafetería", "Servicios"),
        ]
        for nombre_area, tipo in areas_data:
            if not AreaEdificio.query.filter_by(nombre_area=nombre_area).first():
                db.session.add(AreaEdificio(nombre_area=nombre_area, tipo_espacio=tipo))

        periodos_data = [
            ("Agosto 2026", "MENSUAL", date(2026, 8, 1), date(2026, 8, 31), "CERRADO", 3200, 280, 140, 21),
            ("Septiembre 2026", "MENSUAL", date(2026, 9, 1), date(2026, 9, 30), "CERRADO", 3200, 280, 140, 20),
            ("Octubre 2026", "MENSUAL", date(2026, 10, 1), date(2026, 10, 31), "ABIERTO", 3200, 280, 140, 22),
        ]
        for nom, tipo, ini, fin, est, alum, doc, paae, dias in periodos_data:
            if not Periodo.query.filter_by(nombre=nom).first():
                db.session.add(
                    Periodo(
                        nombre=nom,
                        tipo=tipo,
                        fecha_inicio=ini,
                        fecha_fin=fin,
                        estado=est,
                        poblacion_alumnos=alum,
                        poblacion_docentes=doc,
                        poblacion_paae=paae,
                        dias_habiles=dias,
                    )
                )

        recursos_data = [
            ("ELECTRICIDAD", None, "kWh", 100.00, 80000.00),
            ("AGUA", None, "m3", 10.00, 5000.00),
            ("PAPEL", "APROVECHABLE", "kg", 1.00, 2000.00),
            ("RESIDUO", "VALORIZABLE_Y_NO_VALORIZABLE", "kg", 1.00, 10000.00),
            # RF10: una categoría de residuo por recurso (la clasificación va en categoria_circular).
            # Igual que la migración 3c1e5a7b9d20.
            ("RESIDUO_ORGANICO", "APROVECHABLE", "kg", 1.00, 10000.00),
            ("RESIDUO_INORGANICO_RECICLABLE", "APROVECHABLE", "kg", 1.00, 10000.00),
            ("RESIDUO_INORGANICO_NO_RECICLABLE", "NO_APROVECHABLE", "kg", 1.00, 10000.00),
            ("RESIDUO_MANEJO_ESPECIAL", "MANEJO_ESPECIAL", "kg", 0.10, 2000.00),
            ("RESIDUO_PELIGROSO", "PELIGROSO", "kg", 0.10, 500.00),
        ]
        recursos_map = {}
        for nom, cat, unidad, rmin, rmax in recursos_data:
            rec = CatRecursoResiduo.query.filter_by(nombre=nom).first()
            if not rec:
                rec = CatRecursoResiduo(
                    nombre=nom,
                    categoria_circular=cat,
                    unidad_medida=unidad,
                    rango_min=rmin,
                    rango_max=rmax,
                )
                db.session.add(rec)
                db.session.flush()
            recursos_map[nom] = rec.id_recurso

        factores_data = [
            ("ELECTRICIDAD", 0.444000, "kg CO2e/kWh", "ALCANCE_2", "CRE, SEN 2024 / SEMARNAT COA 2026", date(2026, 3, 1), '{"potencia_pc_w": 200, "potencia_proyector_w": 300}'),
            ("AGUA", 0.344000, "kg CO2e/m3", "ALCANCE_3", "CONAGUA / IMTA", date(2026, 1, 1), '{"dotacion_litros_alumno_dia": 50}'),
            ("PAPEL", 0.919000, "kg CO2e/kg", "ALCANCE_3", "GHG Protocol Scope 3 - Papel bond virgen", date(2026, 1, 1), '{"kg_por_resma_carta": 2.26}'),
            ("RESIDUO", 0.587000, "kg CO2e/kg", "ALCANCE_3", "SEMARNAT / Relleno sanitario", date(2026, 1, 1), None),
        ]
        # RF10: las categorías arrancan con el factor del residuo genérico (se cambia en RF6)
        factores_data += [
            (categoria, 0.587000, "kg CO2e/kg", "ALCANCE_3", "SEMARNAT / Relleno sanitario", date(2026, 1, 1), None)
            for categoria in (
                "RESIDUO_ORGANICO",
                "RESIDUO_INORGANICO_RECICLABLE",
                "RESIDUO_INORGANICO_NO_RECICLABLE",
                "RESIDUO_MANEJO_ESPECIAL",
                "RESIDUO_PELIGROSO",
            )
        ]
        for rec_nom, val, uni, alc, fuente, vig, proxy in factores_data:
            id_rec = recursos_map[rec_nom]
            if not FactorEmisionConversion.query.filter_by(id_recurso=id_rec, es_vigente=True).first():
                db.session.add(
                    FactorEmisionConversion(
                        id_recurso=id_rec,
                        valor_factor=val,
                        unidad_factor=uni,
                        alcance=alc,
                        fuente_oficial=fuente,
                        fecha_vigencia=vig,
                        es_vigente=True,
                        parametros_proxy=proxy,
                    )
                )

        recomendaciones_data = [
            ("ELECTRICIDAD", "Apagado programado fuera de horario", "Programa el apagado de aire acondicionado, proyectores y equipos de cómputo al terminar el último turno.", "IMPACTO_ALTO"),
            ("ELECTRICIDAD", "Cambiar a iluminación LED", "Sustituye lámparas fluorescentes en aulas y pasillos; prioriza las que pasan más horas encendidas.", "IMPACTO_ALTO"),
            ("AGUA", "Revisar fugas cada mes", "Recorre sanitarios, llaves y cisternas; reporta cualquier goteo al área de mantenimiento.", "IMPACTO_ALTO"),
            ("PAPEL", "Doble cara como opción predeterminada", "Configura todas las impresoras para imprimir a doble cara y en escala de grises.", "IMPACTO_ALTO"),
            ("RESIDUO", "Separar residuos en origen", "Coloca contenedores rotulados para orgánicos, papel, plásticos y no reciclables en cada edificio.", "IMPACTO_ALTO"),
        ]
        for rec_nom, titulo, desc, prio in recomendaciones_data:
            if not CatRecomendacion.query.filter_by(titulo=titulo).first():
                db.session.add(
                    CatRecomendacion(
                        id_recurso=recursos_map[rec_nom],
                        titulo=titulo,
                        descripcion_recomendacion=desc,
                        criterio_prioridad=prio,
                    )
                )

        db.session.commit()
        print("Datos semilla de EcoCampus cargados correctamente.")


if __name__ == "__main__":
    ejecutar_seed()
