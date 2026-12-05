"""Lectura de parámetros comunes de los endpoints del Módulo 6."""

from datetime import date

from flask import jsonify

from app.services.indicadores import periodos_en_rango, periodos_por_ids


class ParametroInvalido(Exception):
    def __init__(self, mensaje, status=400):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.status = status


def error(mensaje, status):
    return jsonify(mensaje=mensaje), status


def lista_enteros(texto, nombre):
    if not texto:
        return []
    try:
        return [int(x) for x in str(texto).split(",") if x.strip()]
    except ValueError:
        raise ParametroInvalido(f"'{nombre}' debe ser una lista de números separados por coma.")


def entero(texto, nombre, requerido=False):
    if texto in (None, ""):
        if requerido:
            raise ParametroInvalido(f"Falta el parámetro '{nombre}'.")
        return None
    try:
        return int(texto)
    except ValueError:
        raise ParametroInvalido(f"'{nombre}' debe ser un número.")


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
        raise ParametroInvalido(f"'{nombre}' debe tener formato AAAA-MM-DD o AAAA-MM.")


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
            raise ParametroInvalido(str(e), 404)
    else:
        desde = fecha(args.get("desde"), "desde")
        hasta = fecha(args.get("hasta"), "hasta", fin_de_mes=True)
        if not (desde or hasta):
            raise ParametroInvalido("Indica 'periodo', 'periodos' o un rango 'desde'/'hasta'.")
        periodos = periodos_en_rango(desde, hasta)

    if len(periodos) < minimo:
        if minimo == 1:
            raise ParametroInvalido("No hay periodos en el rango indicado.", 404)
        raise ParametroInvalido(f"Se necesitan al menos {minimo} periodos para comparar.")
    return periodos
