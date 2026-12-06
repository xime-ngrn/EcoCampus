"""Fixtures de captura (RF8), evidencias (RF11), metas (RF17) y exportación (RF21).

Igual que las del Módulo 2: las tablas salen de db/schema.sql (adaptado a SQLite) y las sesiones
son JWT firmados con su fila en `sesion`, como los que entrega /api/auth/login.
"""

import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from sqlalchemy import text

from app.extensions import db
from muestras_evidencia import PDF

SCHEMA = Path(__file__).resolve().parents[2] / "db" / "schema.sql"


@pytest.fixture
def bd(app, tmp_path):
    db.drop_all()
    sql = SCHEMA.read_text(encoding="utf-8").replace(
        "SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT"
    )
    with db.engine.begin() as conexion:
        for sentencia in sql.split(";"):
            if sentencia.strip():
                conexion.exec_driver_sql(sentencia)
    app.config["EVIDENCIAS_DIR"] = str(tmp_path / "evidencias")
    return db


def _insertar(sql, **valores):
    return db.session.execute(text(sql), valores).lastrowid


@pytest.fixture
def usuarios(bd):
    """{clave: id_usuario}. Hay dos capturistas para probar quién puede tocar qué registro."""
    roles = {
        rol: _insertar("INSERT INTO rol (nombre_rol, descripcion_permisos) VALUES (:n, 'p')", n=rol)
        for rol in ("ADMINISTRADOR", "CAPTURISTA", "DIRECTIVO")
    }
    cuentas = {
        "admin": ("ADMINISTRADOR", "Ana Torres"),
        "capturista": ("CAPTURISTA", "Luis Ramírez"),
        "capturista2": ("CAPTURISTA", "Eva Soto"),
        "directivo": ("DIRECTIVO", "Rosa Díaz"),
    }
    creados = {
        clave: _insertar(
            "INSERT INTO usuario (id_rol, nombre_completo, correo_electronico, password_hash) "
            "VALUES (:r, :n, :c, 'x')",
            r=roles[rol],
            n=nombre,
            c=f"{clave}@escom.test",
        )
        for clave, (rol, nombre) in cuentas.items()
    }
    db.session.commit()
    return creados


@pytest.fixture
def sesion(app, usuarios):
    """sesion('capturista') → headers con un token vigente de esa cuenta."""
    contador = {"n": 0}

    def _abrir(clave):
        contador["n"] += 1
        token = jwt.encode(
            {"sub": str(usuarios[clave]), "jti": f"{clave}-{contador['n']}"},
            app.config["SECRET_KEY"],
            algorithm="HS256",
        )
        expira = (datetime.now(timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")
        _insertar(
            "INSERT INTO sesion (id_usuario, token_jwt, fecha_expiracion) VALUES (:u, :t, :e)",
            u=usuarios[clave],
            t=token,
            e=expira,
        )
        db.session.commit()
        return {"Authorization": f"Bearer {token}"}

    return _abrir


@pytest.fixture
def catalogo(bd):
    """Áreas, recursos y factores como los deja seed.py (solo lo necesario)."""
    areas = {
        nombre: _insertar(
            "INSERT INTO area_edificio (nombre_area, tipo_espacio) VALUES (:n, :t)", n=nombre, t=tipo
        )
        for nombre, tipo in (("CFE - Campus", "Campus General"), ("Biblioteca", "Servicios"))
    }
    recursos = {
        nombre: _insertar(
            "INSERT INTO cat_recurso_residuo (nombre, unidad_medida, rango_min, rango_max) "
            "VALUES (:n, :u, :a, :b)",
            n=nombre,
            u=unidad,
            a=minimo,
            b=maximo,
        )
        for nombre, unidad, minimo, maximo in (
            ("ELECTRICIDAD", "kWh", 100, 80000),
            ("AGUA", "m3", 10, 5000),
        )
    }
    factor = _insertar(
        "INSERT INTO factor_emision_conversion (id_recurso, valor_factor, unidad_factor, alcance, "
        "fuente_oficial, fecha_vigencia, es_vigente) "
        "VALUES (:r, 0.444, 'kg CO2e/kWh', 'ALCANCE_2', 'CRE, SEN 2024', '2026-03-01', 1)",
        r=recursos["ELECTRICIDAD"],
    )
    db.session.commit()
    return {"areas": areas, "recursos": recursos, "factor": factor}


@pytest.fixture
def periodos(bd):
    """{clave: id_periodo}: dos semestres cerrados (base) y uno abierto."""
    datos = {
        "base": ("Feb-Jun 2026", "SEMESTRAL", "2026-02-02", "2026-06-12", "CERRADO", 88),
        "abierto": ("Ago-Dic 2026", "SEMESTRAL", "2026-08-31", "2026-12-18", "ABIERTO", 80),
        "mensual": ("Enero 2027", "MENSUAL", "2027-01-04", "2027-01-29", "ABIERTO", 20),
    }
    creados = {
        clave: _insertar(
            "INSERT INTO periodo_registro (nombre_periodo, tipo_periodo, fecha_inicio, fecha_fin, "
            "estado, poblacion_alumnos, dias_habiles) VALUES (:n, :t, :i, :f, :e, 100, :d)",
            n=n,
            t=t,
            i=i,
            f=f,
            e=e,
            d=d,
        )
        for clave, (n, t, i, f, e, d) in datos.items()
    }
    db.session.commit()
    return creados


@pytest.fixture
def capturar(client, sesion, catalogo, periodos):
    """capturar(datos, archivo=("recibo.pdf", PDF), quien="capturista") → respuesta."""
    headers = {}

    def _capturar(datos=None, archivo=("recibo.pdf", PDF), quien="capturista"):
        if quien not in headers:
            headers[quien] = sesion(quien)
        cuerpo = {
            "periodoId": periodos["abierto"],
            "tipoIngreso": "lectura",
            "areaId": catalogo["areas"]["CFE - Campus"],
            "kwh": 25000,
            "observaciones": "",
        }
        cuerpo.update(datos or {})
        form = {"datos": json.dumps(cuerpo)}
        if archivo:
            form["evidencia"] = (io.BytesIO(archivo[1]), archivo[0])
        return client.post(
            "/api/registros/electricidad",
            data=form,
            headers=headers[quien],
            content_type="multipart/form-data",
        )

    return _capturar


@pytest.fixture
def fila(bd):
    """fila("SELECT ... WHERE x = :x", x=1) → la primera fila como dict (o None)."""

    def _fila(sql, **valores):
        return db.session.execute(text(sql), valores).mappings().first()

    return _fila
