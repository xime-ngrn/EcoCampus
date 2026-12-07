"""RF12 · Validación compartida de los registros ambientales.

Antes de guardar o corregir un registro, cada módulo de captura pasa la cantidad por aquí
(RF7 agua, RF8 electricidad, RF9 papel y RF10 residuos; RF13 edición, cuando tenga backend):

  1. La cantidad es un número finito, mayor que 0 y cabe en registro_ambiental.cantidad.
  2. Está dentro del rango del catálogo de RF6 (rango_min a rango_max del recurso). Si sale del
     rango, se guarda solo con observaciones que expliquen el motivo y queda marcada como
     «fuera_de_rango_justificado» (regla del equipo; la misma que ya usaba RF8).
  3. No hay otro registro VIGENTE con el mismo recurso, periodo y área (en residuos, RF10, también
     con el mismo destino). Para cambiar uno ya capturado se corrige (RF13), no se vuelve a capturar.

Dos formas de usarlo:
  - validar_registro(...) revisa todo y lanza ReglaNegocioError: 422 con el motivo en «mensaje» y
    en «errores» por campo, o 409 si hay duplicado. Devuelve la cantidad y el estado de validación.
  - revisar_cantidad(...) y revisar_rango(...) devuelven el motivo sin lanzar, para los módulos que
    juntan todos los errores de su formulario antes de responder (como RF8); después llaman a
    exigir_sin_duplicado(...).
"""

from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select

from ..extensions import db
from ..models import RegistroAmbiental
from .clasificacion import rubro_de_recurso
from .errores import ReglaNegocioError

VALIDO = "valido"
FUERA_DE_RANGO_JUSTIFICADO = "fuera_de_rango_justificado"

# registro_ambiental.cantidad es NUMERIC(12, 2): hasta 9,999,999,999.99
CANTIDAD_MAXIMA = Decimal("9999999999.99")

_UNIDADES_LEGIBLES = {"M3": "m³", "KWH": "kWh", "KG": "kg"}


# ------------------------------------------------------------------ utilidades
def unidad_legible(unidad: str | None) -> str:
    """'m3' → 'm³', 'kwh' → 'kWh'; cualquier otra se deja igual."""
    texto = (unidad or "").strip()
    return _UNIDADES_LEGIBLES.get(texto.upper(), texto)


def _cifra(numero) -> str:
    """80000 → '80,000'; 10.5 → '10.50'."""
    valor = Decimal(str(numero))
    if valor == valor.to_integral_value():
        return f"{valor:,.0f}"
    return f"{valor:,.2f}"


def _decimal(valor) -> Decimal | None:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, str) and not valor.strip():
        return None
    try:
        numero = Decimal(str(valor).strip())
    except (InvalidOperation, ValueError, TypeError):
        return None
    return numero if numero.is_finite() else None


# --------------------------------------------------------- revisiones sin lanzar
def revisar_cantidad(valor) -> tuple[Decimal | None, str | None]:
    """(cantidad, None) si es válida; (None, motivo) si no es numérica, positiva o es enorme."""
    cantidad = _decimal(valor)
    if cantidad is None:
        return None, "La cantidad debe ser un número."
    if cantidad <= 0:
        return None, "La cantidad debe ser mayor que 0."
    if cantidad > CANTIDAD_MAXIMA:
        return None, "La cantidad es demasiado grande; revisa las unidades."
    return cantidad, None


def revisar_rango(recurso, cantidad, observaciones=None, unidad=None) -> tuple[str, str | None]:
    """Compara la cantidad con el rango de RF6 del recurso.

    → (VALIDO, None) dentro del rango.
    → (FUERA_DE_RANGO_JUSTIFICADO, None) fuera del rango, con observaciones.
    → (FUERA_DE_RANGO_JUSTIFICADO, motivo) fuera del rango y sin observaciones: no se puede guardar.
    """
    valor = Decimal(str(cantidad))
    minimo = None if recurso.rango_min is None else Decimal(str(recurso.rango_min))
    maximo = None if recurso.rango_max is None else Decimal(str(recurso.rango_max))
    dentro = (minimo is None or valor >= minimo) and (maximo is None or valor <= maximo)
    if dentro:
        return VALIDO, None
    if isinstance(observaciones, str) and observaciones.strip():
        return FUERA_DE_RANGO_JUSTIFICADO, None

    medida = unidad_legible(unidad or recurso.unidad_medida)
    if minimo is not None and maximo is not None:
        rango = f"{_cifra(minimo)} a {_cifra(maximo)} {medida}"
    elif maximo is not None:
        rango = f"hasta {_cifra(maximo)} {medida}"
    else:
        rango = f"desde {_cifra(minimo)} {medida}"
    return FUERA_DE_RANGO_JUSTIFICADO, (
        f"La cantidad ({_cifra(valor)} {medida}) está fuera del rango esperado ({rango}). "
        "Explica el motivo en las observaciones para poder guardarla."
    )


# ------------------------------------------------------------------- duplicados
def buscar_duplicado(
    id_periodo: int,
    id_recurso: int,
    id_area: int,
    excluir_id: int | None = None,
    destino: str | None = None,
):
    """El registro VIGENTE con el mismo recurso, periodo y área (fila con id_registro y folio), o None.

    excluir_id: el registro que se está corrigiendo (RF13), para que no choque consigo mismo.
    destino: en residuos (RF10) una categoría puede ir a varios destinos; solo choca con el mismo.
    """
    consulta = select(RegistroAmbiental.id_registro, RegistroAmbiental.folio).where(
        RegistroAmbiental.id_periodo == id_periodo,
        RegistroAmbiental.id_recurso == id_recurso,
        RegistroAmbiental.id_area == id_area,
        func.upper(RegistroAmbiental.estado_registro) == "VIGENTE",
    )
    if excluir_id is not None:
        consulta = consulta.where(RegistroAmbiental.id_registro != excluir_id)
    if destino is not None:
        consulta = consulta.where(RegistroAmbiental.destino_residuo == destino)
    return db.session.execute(consulta.limit(1)).first()


def exigir_sin_duplicado(
    id_periodo: int,
    recurso,
    area,
    *,
    nombre_periodo: str | None = None,
    excluir_id: int | None = None,
    destino: str | None = None,
    descripcion: str | None = None,
) -> None:
    """Lanza 409 si ya hay un registro vigente del mismo recurso en esa área y periodo.

    descripcion: qué se duplicó, para el mensaje (por omisión, el rubro: «agua», «electricidad»).
    """
    existente = buscar_duplicado(id_periodo, recurso.id_recurso, area.id_area, excluir_id, destino)
    if existente is None:
        return
    que = descripcion or rubro_de_recurso(recurso.nombre, recurso.categoria_circular)
    donde = f"en «{nombre_periodo}»" if nombre_periodo else "en este periodo"
    referencia = f"folio {existente.folio}" if existente.folio else f"registro {existente.id_registro}"
    raise ReglaNegocioError(
        f"Ya existe un registro de {que} de «{area.nombre_area}» {donde} ({referencia}). "
        "Corrígelo desde Mis registros.",
        409,
    )


# ------------------------------------------------------------- todo en una llamada
def validar_registro(
    *,
    cantidad,
    recurso,
    id_periodo: int,
    area,
    observaciones=None,
    campo: str = "cantidad",
    unidad: str | None = None,
    nombre_periodo: str | None = None,
    excluir_id: int | None = None,
) -> dict:
    """Aplica las tres reglas de RF12 en orden y lanza ReglaNegocioError en la primera que falle.

    campo: nombre del campo del formulario al que se asocia el error de la cantidad.
    → {"cantidad": Decimal, "validacion": "valido" | "fuera_de_rango_justificado"}
    """
    valor, motivo = revisar_cantidad(cantidad)
    if motivo:
        raise ReglaNegocioError(motivo, 422, {campo: motivo})

    estado, motivo = revisar_rango(recurso, valor, observaciones, unidad)
    if motivo:
        raise ReglaNegocioError(motivo, 422, {"observaciones": motivo})

    exigir_sin_duplicado(
        id_periodo, recurso, area, nombre_periodo=nombre_periodo, excluir_id=excluir_id
    )
    return {"cantidad": valor, "validacion": estado}
