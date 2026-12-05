"""RF15 (dashboard) y RF16 (comparativos) · Indicadores agregados.

Todo sale de UNA consulta agrupada por periodo / recurso / tipo de ingreso / destino / unidad
(y área cuando se comparan áreas). La base de datos hace la suma y Python solo reparte unas
cuantas decenas de filas en rubros, así que el tiempo no crece con el número de registros
(RNF7: ≤ 10 s con 5,000 registros; en pruebas tarda milisegundos).
"""

from collections import defaultdict

from sqlalchemy import func

from app.extensions import db
from app.models.area import AreaEdificio
from app.models.huella import HuellaCarbono
from app.models.periodo import PeriodoRegistro
from app.models.recurso import CatRecursoResiduo
from app.models.registro import RegistroAmbiental
from app.services.clasificacion import (
    RUBROS,
    UNIDAD_RUBRO,
    a_unidad_base,
    es_estimado,
    es_valorizado,
    rubro_de_recurso,
)
from app.services.huella import ESTADO_VIGENTE

METRICAS = RUBROS + ("huella",)


# ---------------------------------------------------------------------------
# Selección de periodos
# ---------------------------------------------------------------------------


def periodos_por_ids(ids):
    periodos = PeriodoRegistro.query.filter(PeriodoRegistro.id_periodo.in_(ids)).all()
    encontrados = {p.id_periodo for p in periodos}
    faltantes = [i for i in ids if i not in encontrados]
    if faltantes:
        raise LookupError(f"No existe el periodo {faltantes[0]}.")
    # Respeta el orden en que se pidieron (el primero es la base del comparativo)
    return sorted(periodos, key=lambda p: ids.index(p.id_periodo))


def periodos_en_rango(desde=None, hasta=None):
    """Periodos cuyo inicio cae entre `desde` y `hasta` (fechas), ordenados cronológicamente."""
    consulta = PeriodoRegistro.query
    if desde:
        consulta = consulta.filter(PeriodoRegistro.fecha_inicio >= desde)
    if hasta:
        consulta = consulta.filter(PeriodoRegistro.fecha_inicio <= hasta)
    return consulta.order_by(PeriodoRegistro.fecha_inicio).all()


def periodo_json(p):
    return {
        "id": p.id_periodo,
        "nombre": p.nombre_periodo,
        "tipo": p.tipo_periodo,
        "fechaInicio": p.fecha_inicio.isoformat(),
        "fechaFin": p.fecha_fin.isoformat(),
        "estado": p.estado,
        "poblacion": p.poblacion_total,
        "diasHabiles": p.dias_habiles,
    }


# ---------------------------------------------------------------------------
# Consulta base
# ---------------------------------------------------------------------------


def _filas_agregadas(ids_periodo, ids_area=None, por_area=False):
    columnas = [
        RegistroAmbiental.id_periodo,
        CatRecursoResiduo.nombre,
        CatRecursoResiduo.categoria_circular,
        RegistroAmbiental.tipo_ingreso,
        RegistroAmbiental.destino_residuo,
        RegistroAmbiental.unidad_capturada,
    ]
    if por_area:
        columnas.append(RegistroAmbiental.id_area)

    consulta = (
        db.session.query(
            *columnas,
            func.sum(RegistroAmbiental.cantidad),
            func.coalesce(func.sum(HuellaCarbono.emision_kg_co2e), 0),
            func.count(RegistroAmbiental.id_registro),
        )
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == RegistroAmbiental.id_recurso)
        .outerjoin(HuellaCarbono, HuellaCarbono.id_registro == RegistroAmbiental.id_registro)
        .filter(RegistroAmbiental.id_periodo.in_(ids_periodo))
        .filter(RegistroAmbiental.estado_registro == ESTADO_VIGENTE)
    )
    if ids_area:
        consulta = consulta.filter(RegistroAmbiental.id_area.in_(ids_area))
    return consulta.group_by(*columnas).all()


def _bolsa_vacia():
    return {
        "totales": {r: {"total": 0.0, "medido": 0.0, "estimado": 0.0} for r in RUBROS},
        "valorizado": 0.0,
        "huella": {r: 0.0 for r in RUBROS},
        "registros": 0,
    }


def _acumular(filas, clave):
    """Reparte las filas agrupadas en bolsas por `clave(fila)`."""
    bolsas = defaultdict(_bolsa_vacia)
    for fila in filas:
        _, nombre, categoria, tipo_ingreso, destino, unidad = fila[:6]
        cantidad, emision, n = fila[-3:]
        bolsa = bolsas[clave(fila)]
        rubro = rubro_de_recurso(nombre, categoria)
        valor = a_unidad_base(cantidad or 0, unidad)
        t = bolsa["totales"][rubro]
        t["total"] += valor
        t["estimado" if es_estimado(tipo_ingreso) else "medido"] += valor
        if rubro == "residuos" and es_valorizado(destino):
            bolsa["valorizado"] += valor
        bolsa["huella"][rubro] += float(emision or 0)
        bolsa["registros"] += n
    return bolsas


def _r(x, d=2):
    return round(x, d) if x is not None else None


def _div(a, b):
    return a / b if b else None


def _formatear(bolsa, poblacion, dias_habiles):
    """Convierte una bolsa en el JSON de indicadores (absolutos + normalizados)."""
    totales = {
        r: {
            "total": _r(v["total"]),
            "medido": _r(v["medido"]),
            "estimado": _r(v["estimado"]),
            "unidad": UNIDAD_RUBRO[r],
        }
        for r, v in bolsa["totales"].items()
    }
    huella_total = sum(bolsa["huella"].values())
    residuos = bolsa["totales"]["residuos"]["total"]
    absolutos = {r: bolsa["totales"][r]["total"] for r in RUBROS} | {"huella": huella_total}

    por_persona = {k: _div(v, poblacion) for k, v in absolutos.items()}
    por_dia = {k: _div(v, dias_habiles) for k, v in absolutos.items()}
    return {
        "totales": totales,
        "residuos": {
            "total": _r(residuos),
            "valorizado": _r(bolsa["valorizado"]),
            "porcentajeValorizado": _r(_div(bolsa["valorizado"] * 100, residuos)),
        },
        "huella": {
            "porFuente": {r: _r(v) for r, v in bolsa["huella"].items()},
            "total": _r(huella_total),
            "unidad": "kg CO2e",
        },
        "porPersona": {k: _r(v, 4) for k, v in por_persona.items()},
        "porDiaHabil": {k: _r(v, 4) for k, v in por_dia.items()},
        "poblacion": poblacion,
        "diasHabiles": dias_habiles,
        "registros": bolsa["registros"],
        # Valores sin redondear para calcular variaciones exactas (se quitan antes de responder)
        "_crudo": {"absoluto": absolutos, "porPersona": por_persona, "porDiaHabil": por_dia},
    }


def _sin_crudo(ind):
    ind.pop("_crudo", None)
    return ind


def _poblacion_y_dias(periodos):
    """Para varios periodos juntos: población promedio y días hábiles sumados."""
    if not periodos:
        return 0, 0
    poblacion = round(sum(p.poblacion_total for p in periodos) / len(periodos))
    return poblacion, sum(p.dias_habiles for p in periodos)


# ---------------------------------------------------------------------------
# RF15 · Dashboard
# ---------------------------------------------------------------------------


def resumen(periodos, id_area=None):
    """Indicadores acumulados de uno o varios periodos (p. ej. los 3 meses de un trimestre)."""
    ids = [p.id_periodo for p in periodos]
    filas = _filas_agregadas(ids, [id_area] if id_area else None)
    bolsa = _acumular(filas, lambda f: "todo").get("todo", _bolsa_vacia())
    poblacion, dias = _poblacion_y_dias(periodos)
    return {"periodos": [periodo_json(p) for p in periodos], "idArea": id_area} | _sin_crudo(
        _formatear(bolsa, poblacion, dias)
    )


def tendencias(periodos, id_area=None):
    """Serie por periodo (orden cronológico), separando medido de estimado para las gráficas."""
    periodos = sorted(periodos, key=lambda p: p.fecha_inicio)
    filas = _filas_agregadas([p.id_periodo for p in periodos], [id_area] if id_area else None)
    bolsas = _acumular(filas, lambda f: f[0])

    serie = []
    for p in periodos:
        ind = _sin_crudo(_formatear(bolsas.get(p.id_periodo, _bolsa_vacia()), p.poblacion_total, p.dias_habiles))
        serie.append({"periodo": periodo_json(p)} | ind)

    # Formato listo para Chart.js: etiquetas + datasets medido/estimado por rubro
    etiquetas = [p.nombre_periodo for p in periodos]
    datasets = {
        r: {
            "medido": [s["totales"][r]["medido"] for s in serie],
            "estimado": [s["totales"][r]["estimado"] for s in serie],
            "unidad": UNIDAD_RUBRO[r],
        }
        for r in RUBROS
    }
    datasets["huella"] = {"total": [s["huella"]["total"] for s in serie], "unidad": "kg CO2e"}
    datasets["porcentajeValorizado"] = [s["residuos"]["porcentajeValorizado"] for s in serie]
    return {"etiquetas": etiquetas, "series": datasets, "periodos": serie}


# ---------------------------------------------------------------------------
# RF16 · Comparativos
# ---------------------------------------------------------------------------


def _variacion(base, actual):
    """Variación de `actual` contra `base` para absolutos y normalizados (con valores sin redondear)."""
    resultado = {}
    for grupo in ("absoluto", "porPersona", "porDiaHabil"):
        resultado[grupo] = {}
        for m in METRICAS:
            b, a = base[grupo][m], actual[grupo][m]
            if a is None or b is None:
                resultado[grupo][m] = {"diferencia": None, "porcentaje": None}
                continue
            resultado[grupo][m] = {
                "diferencia": _r(a - b, 4),
                "porcentaje": _r(_div((a - b) * 100, b)),
            }
    return resultado


def _columna(etiqueta, ind):
    crudo = ind.pop("_crudo")
    absoluto = {r: ind["totales"][r]["total"] for r in RUBROS} | {"huella": ind["huella"]["total"]}
    return {
        "etiqueta": etiqueta,
        "absoluto": absoluto,
        "porPersona": ind["porPersona"],
        "porDiaHabil": ind["porDiaHabil"],
        "porcentajeValorizado": ind["residuos"]["porcentajeValorizado"],
        "indicadores": ind,
        "_crudo": crudo,
    }


def _con_variaciones(columnas):
    base = columnas[0]["_crudo"]
    for c in columnas:
        c["variacionVsBase"] = _variacion(base, c["_crudo"])
    for c in columnas:
        c.pop("_crudo")
    return {"base": columnas[0]["etiqueta"], "columnas": columnas}


def comparar_periodos(periodos, id_area=None):
    """Dos o más periodos lado a lado. El primero de la lista es la base de la variación."""
    filas = _filas_agregadas([p.id_periodo for p in periodos], [id_area] if id_area else None)
    bolsas = _acumular(filas, lambda f: f[0])
    columnas = []
    for p in periodos:
        ind = _formatear(bolsas.get(p.id_periodo, _bolsa_vacia()), p.poblacion_total, p.dias_habiles)
        columnas.append(_columna(p.nombre_periodo, ind) | {"periodo": periodo_json(p)})
    return {"modo": "periodos"} | _con_variaciones(columnas)


def comparar_areas(periodos, ids_area):
    """Dos o más áreas lado a lado dentro de los mismos periodos. La primera área es la base.

    Las áreas no tienen población propia, así que "por persona" usa la población del plantel
    del periodo (sirve para comparar el peso de cada área en el indicador por persona).
    """
    areas = AreaEdificio.query.filter(AreaEdificio.id_area.in_(ids_area)).all()
    por_id = {a.id_area: a for a in areas}
    faltantes = [i for i in ids_area if i not in por_id]
    if faltantes:
        raise LookupError(f"No existe el área {faltantes[0]}.")

    filas = _filas_agregadas([p.id_periodo for p in periodos], ids_area, por_area=True)
    bolsas = _acumular(filas, lambda f: f[6])
    poblacion, dias = _poblacion_y_dias(periodos)
    columnas = []
    for id_area in ids_area:
        area = por_id[id_area]
        ind = _formatear(bolsas.get(id_area, _bolsa_vacia()), poblacion, dias)
        columnas.append(
            _columna(area.nombre_area, ind) | {"area": {"id": id_area, "nombre": area.nombre_area}}
        )
    return {"modo": "areas", "periodos": [periodo_json(p) for p in periodos]} | _con_variaciones(columnas)
