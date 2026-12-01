"""Registro de blueprints. Cada módulo de rutas es un Blueprint con prefijo /api."""

from .health import bp as health_bp
from .auth import auth_bp
from .usuarios import usuarios_bp


def register_blueprints(app):
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp)
    app.register_blueprint(usuarios_bp)

