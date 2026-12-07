"""Fábrica de la aplicación Flask"""

import os

from flask import Flask, abort, send_from_directory

from .config import Config
from .extensions import cors, db, migrate


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    if app.config.get("EVIDENCIAS_SIN_VOLUMEN"):
        app.logger.warning(
            "Las evidencias (RF11) se guardan en %s, dentro del contenedor, y se borran en cada "
            "deploy. Conecta un volumen al servicio en Railway para conservarlas.",
            app.config["EVIDENCIAS_DIR"],
        )

    # Extensiones
    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    # Importa los modelos para que Flask-Migrate los detecte
    from . import models  # noqa: F401

    # RF14: listener que calcula la huella de cada registro al guardarlo, modificarlo o borrarlo
    from .services import huella  # noqa: F401

    # RF18: listener que recalcula avance y semáforo de las metas cuando cambian sus registros
    from .services import seguimiento_metas  # noqa: F401

    # Rutas
    from .routes import register_blueprints

    register_blueprints(app)
    register_frontend(app)

    from .cli import register_cli

    register_cli(app)

    return app


def register_frontend(app):
    """En producción sirve el build de Vue desde Flask (mismo dominio que la API).

    Cualquier ruta que no sea /api ni un archivo del build regresa index.html,
    para que Vue Router resuelva rutas como /panel o /captura al recargar la página.
    """
    dist = app.config.get("FRONTEND_DIST")
    if not dist or not os.path.isfile(os.path.join(dist, "index.html")):
        return

    @app.get("/", defaults={"ruta": ""})
    @app.get("/<path:ruta>")
    def frontend(ruta):
        if ruta == "api" or ruta.startswith("api/"):
            abort(404)
        if ruta and os.path.isfile(os.path.join(dist, ruta)):
            return send_from_directory(dist, ruta)
        return send_from_directory(dist, "index.html")
