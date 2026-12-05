"""Modelos de base de datos (SQLAlchemy).

Reflejan exactamente las tablas de `backend/db/schema.sql` (ya cargado en Railway).
Un archivo por entidad; impórtalo aquí para que Flask-Migrate lo detecte.
"""

from .area import AreaEdificio  # noqa: F401
from .factor import FactorEmisionConversion  # noqa: F401
from .huella import HuellaCarbono  # noqa: F401
from .meta import MetaReduccion  # noqa: F401
from .periodo import PeriodoRegistro  # noqa: F401
from .recomendacion import CatRecomendacion  # noqa: F401
from .recurso import CatRecursoResiduo  # noqa: F401
from .registro import RegistroAmbiental  # noqa: F401
from .rol import Rol  # noqa: F401
from .usuario import Usuario  # noqa: F401

# Listeners de SQLAlchemy (RF14: recalcular huella al guardar/modificar/eliminar)
from app.services import huella as _huella_listeners  # noqa: F401
