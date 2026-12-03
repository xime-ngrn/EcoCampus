from flask import Blueprint, current_app, jsonify
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db

bp = Blueprint("health", __name__)


@bp.get("/health")
def health():
    """Comprobación rápida de que el backend responde: GET /api/health

    No toca la base de datos: Railway lo usa como healthcheck y el despliegue
    no debe fallar si la base está caída.
    """
    return jsonify(status="ok")


@bp.get("/health/db")
def health_db():
    """Comprueba la conexión a la base de datos: GET /api/health/db

    200 → { "status": "ok", "motor": "postgresql", "tablas": 14 }
    503 → { "mensaje": "No se pudo conectar a la base de datos." }
    """
    try:
        db.session.execute(text("SELECT 1"))
        tablas = inspect(db.engine).get_table_names()
    except SQLAlchemyError:
        current_app.logger.exception("Falló la conexión a la base de datos")
        return jsonify(mensaje="No se pudo conectar a la base de datos."), 503
    return jsonify(status="ok", motor=db.engine.dialect.name, tablas=len(tablas))
