"""Fixtures del Módulo 2 (RF2, RF5, RF22).

Las pruebas corren contra el MISMO esquema que usa el equipo (db/schema.sql), adaptado a
SQLite, no contra tablas inventadas: así detectan si el módulo se sale del diseño de la base.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from sqlalchemy import text

from app.extensions import db

SCHEMA = Path(__file__).resolve().parents[2] / "db" / "schema.sql"
FORMATO = "%Y-%m-%d %H:%M:%S"


def _ahora(**delta) -> str:
    return (datetime.now(timezone.utc) + timedelta(**delta)).strftime(FORMATO)


@pytest.fixture
def bd(app):
    """Reemplaza las tablas de los modelos por las de schema.sql (convertido a SQLite)."""
    db.drop_all()
    sql = SCHEMA.read_text(encoding="utf-8").replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    with db.engine.begin() as conexion:
        for sentencia in sql.split(";"):
            if sentencia.strip():
                conexion.exec_driver_sql(sentencia)
    return db


@pytest.fixture
def usuarios(bd):
    """Un usuario por rol. Devuelve {rol_en_minúsculas: id_usuario}."""
    creados = {}
    for rol in ("Administrador", "Capturista", "Directivo"):
        id_rol = bd.session.execute(
            text("INSERT INTO rol (nombre_rol, descripcion_permisos) VALUES (:n, 'permisos')"),
            {"n": rol},
        ).lastrowid
        creados[rol.lower()] = bd.session.execute(
            text(
                "INSERT INTO usuario (id_rol, nombre_completo, correo_electronico, password_hash) "
                "VALUES (:r, :n, :c, 'x')"
            ),
            {"r": id_rol, "n": f"Usuario {rol}", "c": f"{rol.lower()}@escom.test"},
        ).lastrowid
    bd.session.commit()
    return creados


@pytest.fixture
def abrir_sesion(app, bd, usuarios):
    """abrir_sesion('administrador') -> headers con un token nuevo y vigente para ese rol.

    El token es un JWT firmado, como los que entrega /api/auth/login: el middleware verifica la
    firma además de la fila de `sesion`."""
    contador = {"n": 0}

    def _abrir(rol, *, revocada=False, expira_en=None):
        contador["n"] += 1
        token = jwt.encode(
            {"sub": str(usuarios[rol]), "jti": f"{rol}-{contador['n']}"},
            app.config["SECRET_KEY"],
            algorithm="HS256",
        )
        bd.session.execute(
            text(
                "INSERT INTO sesion (id_usuario, token_jwt, fecha_expiracion, revocada) "
                "VALUES (:u, :t, :e, :r)"
            ),
            {"u": usuarios[rol], "t": token, "e": expira_en or _ahora(hours=8), "r": revocada},
        )
        bd.session.commit()
        return {"Authorization": f"Bearer {token}"}

    return _abrir


@pytest.fixture
def admin(abrir_sesion):
    return abrir_sesion("administrador")


@pytest.fixture
def ahora():
    return _ahora


DATOS_PERIODO = {
    "nombre": "Ago-Dic 2026",
    "tipo": "semestral",
    "fechaInicio": "2026-08-31",
    "fechaFin": "2026-12-18",
    "poblacionAlumnos": 2900,
    "poblacionDocentes": 185,
    "poblacionPaae": 92,
    "diasHabiles": 80,
}


@pytest.fixture
def datos_periodo():
    return dict(DATOS_PERIODO)
