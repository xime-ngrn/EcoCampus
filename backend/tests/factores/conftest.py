"""Fixtures de RF6 (factores de emisión).

Como las del Módulo 2: las tablas salen de db/schema.sql (adaptado a SQLite) y las sesiones son
JWT firmados con su fila en `sesion`, como los que entrega /api/auth/login.
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from sqlalchemy import text

from app.extensions import db
from app.services import factores_service

SCHEMA = Path(__file__).resolve().parents[2] / "db" / "schema.sql"
HOY = date(2026, 12, 3)


def _insertar(sql, **valores):
    return db.session.execute(text(sql), valores).lastrowid


@pytest.fixture
def bd(app, monkeypatch):
    db.drop_all()
    sql = SCHEMA.read_text(encoding="utf-8").replace(
        "SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT"
    )
    with db.engine.begin() as conexion:
        for sentencia in sql.split(";"):
            if sentencia.strip():
                conexion.exec_driver_sql(sentencia)
    # Las reglas dependen de la fecha de hoy: se fija para que las pruebas no cambien con el día
    monkeypatch.setattr(factores_service, "hoy", lambda: HOY)
    return db


@pytest.fixture
def usuarios(bd):
    roles = {
        rol: _insertar("INSERT INTO rol (nombre_rol, descripcion_permisos) VALUES (:n, 'p')", n=rol)
        for rol in ("ADMINISTRADOR", "CAPTURISTA", "DIRECTIVO")
    }
    creados = {
        clave: _insertar(
            "INSERT INTO usuario (id_rol, nombre_completo, correo_electronico, password_hash) "
            "VALUES (:r, :n, :c, 'x')",
            r=roles[rol],
            n=clave.title(),
            c=f"{clave}@escom.test",
        )
        for clave, rol in (
            ("admin", "ADMINISTRADOR"),
            ("capturista", "CAPTURISTA"),
            ("directivo", "DIRECTIVO"),
        )
    }
    db.session.commit()
    return creados


@pytest.fixture
def sesion(app, usuarios):
    """sesion('admin') → headers con un token vigente de esa cuenta."""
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
def admin(sesion):
    return sesion("admin")


@pytest.fixture
def catalogo(bd):
    """Recursos y factores como los deja seed.py: {'ELECTRICIDAD': id, ..., 'factor_luz': id}."""
    ids = {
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
            ("PAPEL", "kg", 1, 2000),
        )
    }
    sql = (
        "INSERT INTO factor_emision_conversion (id_recurso, valor_factor, unidad_factor, alcance, "
        "fuente_oficial, fecha_vigencia, es_vigente, parametros_proxy) "
        "VALUES (:r, :v, :u, :a, :f, :d, 1, :p)"
    )
    ids["factor_luz"] = _insertar(
        sql,
        r=ids["ELECTRICIDAD"],
        v=0.444,
        u="kg CO2e/kWh",
        a="ALCANCE_2",
        f="CRE, SEN 2024",
        d="2026-03-01",
        p='{"potencia_pc_w": 200}',
    )
    ids["factor_agua"] = _insertar(
        sql, r=ids["AGUA"], v=0.344, u="kg CO2e/m3", a="ALCANCE_3", f="CONAGUA", d="2026-01-01", p=None
    )
    db.session.commit()
    return ids


@pytest.fixture
def fila(bd):
    def _fila(sql, **valores):
        return db.session.execute(text(sql), valores).mappings().first()

    return _fila
