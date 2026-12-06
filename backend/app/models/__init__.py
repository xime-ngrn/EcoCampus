"""Modelos de base de datos (SQLAlchemy). Todos se importan aquí para que Flask-Migrate los detecte."""

from app.models.auth_models import (  # noqa: F401
    RegistroBitacora,
    Rol,
    Sesion,
    TokenRecuperacion,
    Usuario,
)
from app.models.dominio_models import (  # noqa: F401
    AreaEdificio,
    CatRecomendacion,
    CatRecursoResiduo,
    EvidenciaDocumental,
    FactorEmisionConversion,
    HuellaCarbono,
    MetaReduccion,
    RegistroAmbiental,
)
from app.models.periodo import Periodo  # noqa: F401
