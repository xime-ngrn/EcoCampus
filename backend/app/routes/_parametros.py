"""Lectura de parámetros comunes de los endpoints del Módulo 6.

Los errores salen como ReglaNegocioError → { "mensaje", "errores": { parametro: texto } }:
422 si el parámetro está mal escrito y 404 si el periodo o el área no existen.
"""

from datetime import date

from app.services.errores import ReglaNegocioError
from app.services.indicadores import periodos_en_rango, periodos_por_ids


def invalido(nombre, mensaje):
    return ReglaNegocioError(mensaje, 422, {nombre: mensaje})


def lista_enteros(texto, nombre):
    if not texto:
        return []
    try:
        return [int(x) for x in str(texto).split(",") if x.strip()]
    except ValueError:
        raise invalido(nombre, f"'{nombre}' debe ser una lista de números separados por coma.")


def entero(texto, nombre, requerido=False):
    if texto in (None, ""):
        if requerido:
            raise invalido(nombre, f"Falta el parámetro '{nombre}'.")
        return None
    try:
        return int(texto)
    except (TypeError, ValueError):
        raise invalido(nombre, f"'{nombre}' debe ser un número.")


def fecha(texto, nombre, fin_de_mes=False):
    """Acepta 'AAAA-MM-DD' o 'AAAA-MM' (como manda el frontend)."""
    if not texto:
        return None
    try:
        if len(texto) == 7:
            anio, mes = map(int, texto.split("-"))
            if not fin_de_mes:
                return date(anio, mes, 1)
            siguiente = date(anio + (mes == 12), mes % 12 + 1, 1)
            return date.fromordinal(siguiente.toordinal() - 1)
        return date.fromisoformat(texto)
    except ValueError:
        raise invalido(nombre, f"'{nombre}' debe tener formato AAAA-MM-DD o AAAA-MM.")


def leer_periodos(args, minimo=1):
    """Periodos pedidos con `periodo=ID`, `periodos=1,2,3` o `desde=…&hasta=…`."""
    ids = lista_enteros(args.get("periodos"), "periodos")
    unico = entero(args.get("periodo"), "periodo")
    if unico is not None:
        ids = [unico] + [i for i in ids if i != unico]

    if ids:
        try:
            periodos = periodos_por_ids(ids)
        except LookupError as e:
            raise ReglaNegocioError(str(e), 404)
    else:
        desde = fecha(args.get("desde"), "desde")
        hasta = fecha(args.get("hasta"), "hasta", fin_de_mes=True)
        if not (desde or hasta):
            raise invalido("periodo", "Indica 'periodo', 'periodos' o un rango 'desde'/'hasta'.")
        periodos = periodos_en_rango(desde, hasta)

    if len(periodos) < minimo:
        if minimo == 1:
            raise ReglaNegocioError("No hay periodos en el rango indicado.", 404)
        raise invalido("periodos", f"Se necesitan al menos {minimo} periodos para comparar.")
    return periodos
