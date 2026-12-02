"""Registro de blueprints. Cada módulo de rutas es un Blueprint con prefijo /api/<recurso>."""

from .auth import bp as auth_bp
from .health import bp as health_bp
from .usuarios import bp as usuarios_bp


def register_blueprints(app):
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(usuarios_bp, url_prefix="/api/usuarios")
