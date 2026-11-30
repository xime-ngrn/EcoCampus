"""Historial de registros (RF22): consulta de solo lectura sobre `registro_ambiental`.

Usa SQL directo (parametrizado) para no depender de los modelos de otros módulos.

SUPUESTOS sobre los datos que siembra el Módulo 1; si los nombres reales son otros, solo hay
que ajustar los dos diccionarios de abajo:
  - `tipo` de registro: se deduce del nombre del recurso en `cat_recurso_residuo`
    (agua, electricidad, papel); un registro con `destino_residuo` es de residuos.
  - `tipo_ingreso`: 'medido' = lectura directa; 'estimado' = estimación proxy.
"""

from sqlalchemy import text

from ..extensions import db
from .errores import ReglaNegocioError

POR_PAGINA_MAXIMO = 100

# Condición SQL (con alias r = registro, rec = recurso) de cada tipo de registro
FILTROS_TIPO = {
    "agua": "r.destino_residuo IS NULL AND LOWER(rec.nombre) LIKE '%agua%'",
    "electricidad": (
        "r.destino_residuo IS NULL AND (LOWER(rec.nombre) LIKE '%electric%' "
        "OR LOWER(rec.nombre) LIKE '%energ%')"
    ),
    "papel": "r.destino_residuo IS NULL AND LOWER(rec.nombre) LIKE '%papel%'",
    "residuos": "r.destino_residuo IS NOT NULL",
}
FILTROS_INGRESO = {
    "medido": "LOWER(r.tipo_ingreso) NOT LIKE 'estim%'",
    "estimado": "LOWER(r.tipo_ingreso) LIKE 'estim%'",
}
TIPOS = tuple(FILTROS_TIPO)
TIPOS_INGRESO = tuple(FILTROS_INGRESO)

_DESDE = """
    FROM registro_ambiental r
    JOIN periodo_registro p ON p.id_periodo = r.id_periodo
    JOIN cat_recurso_residuo rec ON rec.id_recurso = r.id_recurso
    JOIN usuario u ON u.id_usuario = r.id_usuario_capturista
"""


def _entero_positivo(valor, nombre: str, defecto: int) -> int:
    if valor in (None, ""):
        return defecto
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        numero = 0
    if numero < 1:
        raise ReglaNegocioError(f"«{nombre}» debe ser un entero mayor a 0.", 422)
    return numero


def _tipo_de(recurso: str, destino) -> str:
    if destino:
        return "residuos"
    nombre = (recurso or "").lower()
    for tipo, pista in (("agua", "agua"), ("electricidad", "electric"), ("papel", "papel")):
        if pista in nombre:
            return tipo
    if "energ" in nombre:
        return "electricidad"
    return nombre


def _iso(valor) -> str | None:
    if valor is None:
        return None
    return valor.replace(" ", "T") if isinstance(valor, str) else valor.isoformat()


def consultar_historial(tipo=None, periodo_id=None, tipo_ingreso=None, pagina=None, por_pagina=None):
    if tipo and tipo not in FILTROS_TIPO:
        raise ReglaNegocioError(f"El tipo debe ser uno de: {', '.join(TIPOS)}.", 422)
    if tipo_ingreso and tipo_ingreso not in FILTROS_INGRESO:
        raise ReglaNegocioError("El tipo de ingreso debe ser medido o estimado.", 422)
    pagina = _entero_positivo(pagina, "pagina", 1)
    por_pagina = min(_entero_positivo(por_pagina, "porPagina", 20), POR_PAGINA_MAXIMO)

    condiciones, params = [], {}
    if tipo:
        condiciones.append(FILTROS_TIPO[tipo])
    if tipo_ingreso:
        condiciones.append(FILTROS_INGRESO[tipo_ingreso])
    if periodo_id not in (None, ""):
        periodo_id = _entero_positivo(periodo_id, "periodoId", 0)
        existe = db.session.execute(
            text("SELECT 1 FROM periodo_registro WHERE id_periodo = :p"), {"p": periodo_id}
        ).first()
        if existe is None:
            raise ReglaNegocioError("El periodo no existe.", 404)
        condiciones.append("r.id_periodo = :periodo_id")
        params["periodo_id"] = periodo_id
    donde = f"WHERE {' AND '.join(f'({c})' for c in condiciones)}" if condiciones else ""

    total = db.session.execute(text(f"SELECT COUNT(*) {_DESDE} {donde}"), params).scalar()
    filas = db.session.execute(
        text(
            f"""
            SELECT r.id_registro, r.folio, r.tipo_ingreso, r.cantidad, r.unidad_capturada,
                   r.destino_residuo, r.estado_registro, r.fecha_registro,
                   rec.nombre AS recurso, p.id_periodo, p.nombre_periodo,
                   u.id_usuario, u.nombre_completo
            {_DESDE} {donde}
            ORDER BY r.fecha_registro DESC, r.id_registro DESC
            LIMIT :limite OFFSET :salto
            """
        ),
        {**params, "limite": por_pagina, "salto": (pagina - 1) * por_pagina},
    ).mappings()

    items = [
        {
            "id": f["id_registro"],
            "folio": f["folio"],
            "tipo": _tipo_de(f["recurso"], f["destino_residuo"]),
            "recurso": f["recurso"],
            "periodo": {"id": f["id_periodo"], "nombre": f["nombre_periodo"]},
            "tipoIngreso": "estimado" if str(f["tipo_ingreso"]).lower().startswith("estim") else "medido",
            "cantidad": float(f["cantidad"]),
            "unidad": f["unidad_capturada"],
            "estado": str(f["estado_registro"]).lower(),
            "capturista": {"id": f["id_usuario"], "nombre": f["nombre_completo"]},
            "fechaRegistro": _iso(f["fecha_registro"]),
        }
        for f in filas
    ]
    return {
        "items": items,
        "total": total,
        "pagina": pagina,
        "porPagina": por_pagina,
        "paginas": max(1, -(-total // por_pagina)),
    }
