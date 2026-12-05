"""Registro de blueprints. Cada módulo de rutas es un Blueprint con prefijo /api/<recurso>."""

from .analitica import bp as analitica_bp
from .health import bp as health_bp
from .reportes import bp as reportes_bp


def register_blueprints(app):
    app.register_blueprint(health_bp, url_prefix="/api")
    # Módulo 6 · Analítica, huella de carbono y reportes
    app.register_blueprint(analitica_bp, url_prefix="/api")
    app.register_blueprint(reportes_bp, url_prefix="/api")
    # Ejemplo al agregar un módulo nuevo:
    # from .registros import bp as registros_bp
    # app.register_blueprint(registros_bp, url_prefix="/api/registros")
