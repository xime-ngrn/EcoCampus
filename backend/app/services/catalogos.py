"""Catálogos que comparten las pantallas de captura, metas y reportes: rubros, áreas y factor
de emisión vigente.

`factor_vigente` es provisional mientras el Módulo 3 (RF6) entrega su servicio de factores con
historial. Si lo reemplazan, basta con conservar la firma.
"""

from sqlalchemy import select

from ..extensions import db
from ..models import AreaEdificio, CatRecursoResiduo, FactorEmisionConversion
from . import factores_service
from .clasificacion import rubro_de_recurso
from .errores import ReglaNegocioError

# Rubro de la API → (nombre en cat_recurso_residuo, prefijo del folio)
RUBROS = {
    "electricidad": ("ELECTRICIDAD", "ELE"),
    "agua": ("AGUA", "AGU"),
    "papel": ("PAPEL", "PAP"),
    "residuos": ("RESIDUO", "RES"),
}
_RUBRO_DE_RECURSO = {nombre: rubro for rubro, (nombre, _) in RUBROS.items()}


def rubro_de(recurso: CatRecursoResiduo) -> str:
    """'ELECTRICIDAD' → 'electricidad' (lo que usa el frontend). Las categorías de residuos de
    RF10 (RESIDUO_ORGANICO, ...) son del rubro 'residuos'."""
    rubro = _RUBRO_DE_RECURSO.get(recurso.nombre)
    return rubro or rubro_de_recurso(recurso.nombre, recurso.categoria_circular)


def ids_del_rubro(rubro: str) -> list[int]:
    """Ids de todos los recursos del rubro: para residuos, el genérico y cada categoría de RF10."""
    recursos = db.session.scalars(select(CatRecursoResiduo))
    return [r.id_recurso for r in recursos if rubro_de(r) == rubro]


def prefijo_folio(rubro: str) -> str:
    return RUBROS[rubro][1]


def obtener_recurso(rubro: str) -> CatRecursoResiduo:
    if rubro not in RUBROS:
        raise ReglaNegocioError(f"El rubro debe ser uno de: {', '.join(RUBROS)}.", 422)
    recurso = db.session.scalar(
        select(CatRecursoResiduo).where(CatRecursoResiduo.nombre == RUBROS[rubro][0])
    )
    if recurso is None:
        raise ReglaNegocioError(
            f"El catálogo de recursos no tiene «{rubro}». Pide al administrador que cargue los "
            "catálogos (seed.py).",
            503,
        )
    return recurso


def factor_vigente(recurso: CatRecursoResiduo) -> FactorEmisionConversion:
    """Factor vigente del recurso (RF6); sin él no se puede calcular la huella."""
    factor = factores_service.factor_vigente(recurso.id_recurso)
    if factor is None:
        raise ReglaNegocioError(
            f"No hay un factor de emisión vigente para «{rubro_de(recurso)}». "
            "El administrador debe registrarlo en «Factores de emisión».",
            503,
        )
    return factor


def listar_areas() -> list[dict]:
    areas = db.session.scalars(select(AreaEdificio).order_by(AreaEdificio.nombre_area))
    return [
        {"id": a.id_area, "nombre": a.nombre_area, "tipoEspacio": a.tipo_espacio} for a in areas
    ]


def factor_a_dict(factor: FactorEmisionConversion) -> dict:
    return {
        "id": factor.id_factor,
        "valor": float(factor.valor_factor),
        "unidad": factor.unidad_factor,
        "fuente": factor.fuente_oficial,
        "vigenteDesde": factor.fecha_vigencia.isoformat(),
    }


def catalogo_electricidad() -> dict:
    """Lo que necesita la captura de electricidad (RF8)."""
    recurso = obtener_recurso("electricidad")
    return {
        "areas": listar_areas(),
        "rangoKwh": {"min": float(recurso.rango_min), "max": float(recurso.rango_max)},
        "factor": factor_a_dict(factor_vigente(recurso)),
    }
