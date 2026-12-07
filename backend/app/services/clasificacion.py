"""Reglas compartidas del Módulo 6 para clasificar registros.

Aquí vive todo lo que depende de cómo se escribieron los textos del catálogo
(nombres de recursos, tipo de ingreso, destino del residuo, unidades). Si el
equipo cambia esos valores, solo hay que ajustar este archivo.
"""

import unicodedata

RUBROS = ("agua", "electricidad", "papel", "residuos")

UNIDAD_RUBRO = {"agua": "m³", "electricidad": "kWh", "papel": "kg", "residuos": "kg"}

# Destinos que cuentan como "valorizados" para la Meta 1 del PIECC-IPN (RF10/RF15)
DESTINOS_VALORIZADOS = {"REUTILIZACION", "RECICLAJE", "COMPOSTA"}


def normalizar(texto):
    """'Reutilización ' → 'REUTILIZACION' (sin acentos, mayúsculas, _ en vez de espacios)."""
    if texto is None:
        return ""
    sin_acentos = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return "_".join(sin_acentos.upper().split())


# Nombres exactos de los recursos de consumo del catálogo oficial (seed.py y services/catalogos.RUBROS).
# Van primero porque el PAPEL trae categoría circular («APROVECHABLE», su destino al desecharse) y
# aun así se captura como consumo (RF9), no como residuo.
_CONSUMO_POR_NOMBRE = {"AGUA": "agua", "ELECTRICIDAD": "electricidad", "PAPEL": "papel"}


def rubro_de_recurso(nombre, categoria_circular=None):
    """Rubro del dashboard ('agua', 'electricidad', 'papel', 'residuos') para un recurso del catálogo.

    Primero se reconocen los recursos de consumo por su nombre exacto: seed.py le pone
    categoria_circular «APROVECHABLE» a PAPEL y sin esto el consumo de papel (RF9) contaba como
    residuo. Después, todo lo que tenga categoría circular (las categorías de RF10) es residuo.
    """
    n = normalizar(nombre)
    if n in _CONSUMO_POR_NOMBRE:
        return _CONSUMO_POR_NOMBRE[n]
    if categoria_circular:
        return "residuos"
    if "AGUA" in n:
        return "agua"
    if "ELECTRIC" in n or "ENERGIA" in n:
        return "electricidad"
    if "PAPEL" in n:
        return "papel"
    return "residuos"


def es_estimado(tipo_ingreso):
    """True si el registro se obtuvo con modelo proxy; False si es lectura/medición directa."""
    t = normalizar(tipo_ingreso)
    return "ESTIM" in t or "PROXY" in t


def es_valorizado(destino_residuo):
    return normalizar(destino_residuo) in DESTINOS_VALORIZADOS


# ---------------------------------------------------------------------------
# Conversión de unidades (para aplicar factores como "tCO2e/MWh" a registros en kWh)
# ---------------------------------------------------------------------------

# unidad normalizada → (dimensión, multiplicador a la unidad base)
_UNIDADES = {
    # energía (base kWh)
    "WH": ("energia", 0.001),
    "KWH": ("energia", 1.0),
    "MWH": ("energia", 1000.0),
    "GWH": ("energia", 1_000_000.0),
    # volumen (base m³)
    "M3": ("volumen", 1.0),
    "L": ("volumen", 0.001),
    "LITRO": ("volumen", 0.001),
    "LITROS": ("volumen", 0.001),
    # masa (base kg)
    "G": ("masa", 0.001),
    "KG": ("masa", 1.0),
    "T": ("masa", 1000.0),
    "TON": ("masa", 1000.0),
    # RF9: 1 resma carta de 75 g/m² ≈ 2.26 kg
    "RESMA": ("masa", 2.26),
    "RESMAS": ("masa", 2.26),
}

# Numerador del factor → multiplicador a kg CO2e
_EMISION = {"GCO2E": 0.001, "KGCO2E": 1.0, "TCO2E": 1000.0}


def _unidad(u):
    # NFKD convierte "m³" en "M3"; también se acepta "m^3"
    clave = normalizar(u).replace("_", "").replace("^", "")
    return _UNIDADES.get(clave)


def factor_kg_co2e_por_unidad(valor_factor, unidad_factor, unidad_capturada):
    """Convierte un factor (p. ej. 0.444 'tCO2e/MWh') a kg CO2e por unidad capturada (p. ej. kWh).

    Si la unidad del factor no tiene la forma 'emisión/actividad' reconocible, se asume que
    ya está expresado en kg CO2e por la unidad capturada.
    """
    valor = float(valor_factor)
    if not unidad_factor or "/" not in unidad_factor:
        return valor

    numerador, denominador = (p.strip() for p in unidad_factor.split("/", 1))
    mult_emision = _EMISION.get(normalizar(numerador).replace("_", "").replace("₂", "2"))
    unidad_factor_act = _unidad(denominador)
    unidad_registro = _unidad(unidad_capturada)

    if mult_emision is None or unidad_factor_act is None or unidad_registro is None:
        return valor
    if unidad_factor_act[0] != unidad_registro[0]:
        raise ValueError(
            f"El factor está en '{unidad_factor}' y el registro en '{unidad_capturada}': unidades incompatibles."
        )
    # kgCO2e por 1 unidad capturada
    return valor * mult_emision * unidad_registro[1] / unidad_factor_act[1]


def a_unidad_base(cantidad, unidad_capturada):
    """Cantidad en la unidad base del rubro (kWh, m³ o kg). Ej.: 10 resmas → 22.6 kg."""
    u = _unidad(unidad_capturada)
    return float(cantidad) * (u[1] if u else 1.0)
