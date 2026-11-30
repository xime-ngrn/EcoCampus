"""Registro de blueprints. Cada módulo de rutas es un Blueprint con prefijo /api/<recurso>."""

from ..services.errores import ReglaNegocioError
from .cierre_sesion import bp as cierre_sesion_bp
from .health import bp as health_bp
from .historial import bp as historial_bp
from .periodos import bp as periodos_bp


def register_blueprints(app):
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(cierre_sesion_bp, url_prefix="/api/auth")
    app.register_blueprint(periodos_bp, url_prefix="/api/periodos")
    app.register_blueprint(historial_bp, url_prefix="/api/historial")
    # Ejemplo al agregar un módulo nuevo:
    # from .registros import bp as registros_bp
    # app.register_blueprint(registros_bp, url_prefix="/api/registros")

    # Los servicios lanzan ReglaNegocioError; aquí se convierte en {"mensaje": ...} con su HTTP
    @app.errorhandler(ReglaNegocioError)
    def _regla_de_negocio(error):
        return error.to_response()
