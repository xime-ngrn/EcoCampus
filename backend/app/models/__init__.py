"""Modelos de base de datos (SQLAlchemy).

Crea un archivo por entidad (usuario.py, registro.py, periodo.py, ...) e
impórtalo aquí para que Flask-Migrate lo detecte, por ejemplo:

    from .usuario import Usuario  # noqa: F401
"""

from .recurso import RecursoResiduo
from .factor import FactorEmisionConversion
from .bitacora import Bitacora
