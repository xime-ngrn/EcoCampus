"""Registro de blueprints. Cada módulo de rutas es un Blueprint con prefijo /api/<recurso>."""

from ..services.errores import ReglaNegocioError
from .analitica import bp as analitica_bp
from .auth import bp as auth_bp
from .catalogos import bp as catalogos_bp
from .cierre_sesion import bp as cierre_sesion_bp
from .exportaciones import bp as exportaciones_bp
from .factores import bp as factores_bp
from .health import bp as health_bp
from .historial import bp as historial_bp
from .metas import bp as metas_bp
from .periodos import bp as periodos_bp
from .registros import bp as registros_bp
from .reportes import bp as reportes_bp
from .usuarios import bp as usuarios_bp


def register_blueprints(app):
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")  # RF1, RF3
    app.register_blueprint(cierre_sesion_bp, url_prefix="/api/auth")  # RF2
    app.register_blueprint(usuarios_bp, url_prefix="/api/usuarios")  # RF4
    app.register_blueprint(periodos_bp, url_prefix="/api/periodos")  # RF5
    app.register_blueprint(historial_bp, url_prefix="/api/historial")  # RF22
    app.register_blueprint(factores_bp, url_prefix="/api/factores")  # RF6
    app.register_blueprint(catalogos_bp, url_prefix="/api/catalogos")  # RF8 (y metas)
    app.register_blueprint(registros_bp, url_prefix="/api")  # RF7, RF8, RF11
    app.register_blueprint(metas_bp, url_prefix="/api/metas")  # RF17
    app.register_blueprint(exportaciones_bp, url_prefix="/api/exportaciones")  # RF21
    app.register_blueprint(analitica_bp, url_prefix="/api")  # RF14, RF15, RF16
    app.register_blueprint(reportes_bp, url_prefix="/api")  # RF19, RF20 y CSV (RF21)

    # Los servicios lanzan ReglaNegocioError; aquí se convierte en {"mensaje": ...} con su HTTP
    @app.errorhandler(ReglaNegocioError)
    def _regla_de_negocio(error):
        return error.to_response()

    # La petición rebasa MAX_CONTENT_LENGTH (evidencias de más de 5 MB)
    @app.errorhandler(413)
    def _demasiado_grande(_error):
        return {"mensaje": "El archivo pesa más de 5 MB.", "errores": {"evidencia": "El archivo pesa más de 5 MB."}}, 413
