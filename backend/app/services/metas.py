"""Metas de reducción (RF17).

El directivo fija rubro, área (opcional: sin área es todo el campus), % de reducción, periodo base
y periodo objetivo. El sistema calcula:

    valor base     = Σ cantidad de los registros VIGENTES del rubro (y área) en el periodo base
    valor objetivo = valor base × (1 − % / 100)

El avance y el semáforo son de RF18 (services/seguimiento_metas.py): se calculan al crear la
meta, al consultarlas y cada vez que cambian los registros de sus periodos.
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from ..extensions import db
from ..models import AreaEdificio, CatRecursoResiduo, MetaReduccion, RegistroAmbiental, Usuario
from ..models.periodo import Periodo
from . import seguimiento_metas
from .bitacora import registrar_bitacora
from .catalogos import RUBROS, ids_del_rubro, obtener_recurso, rubro_de
from .errores import ReglaNegocioError

ESTADOS_META = ("activa", "cumplida", "cancelada")
DOS_DECIMALES = Decimal("0.01")


def _entero(valor) -> int | None:
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str) and valor.strip().isdigit():
        return int(valor.strip())
    return None


def _porcentaje(valor) -> Decimal | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float, str)):
        return None
    try:
        numero = Decimal(str(valor).strip())
    except InvalidOperation:
        return None
    if not numero.is_finite() or not Decimal("0") < numero <= Decimal("100"):
        return None
    return numero.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)


def _validar(datos: dict) -> dict:
    """Valida los campos (camelCase) y devuelve los objetos ya cargados, o lanza 422."""
    errores: dict[str, str] = {}

    rubro = datos.get("rubro")
    if rubro not in RUBROS:
        errores["rubro"] = "Elige el rubro."

    area = None
    area_crudo = datos.get("areaId")
    if area_crudo not in (None, ""):
        area_id = _entero(area_crudo)
        area = db.session.get(AreaEdificio, area_id) if area_id is not None else None
        if area is None:
            errores["areaId"] = "El área no existe."

    porcentaje = _porcentaje(datos.get("porcentajeReduccion"))
    if porcentaje is None:
        errores["porcentajeReduccion"] = "El porcentaje debe ser mayor a 0 y máximo 100."

    periodos = {}
    for campo in ("periodoBaseId", "periodoObjetivoId"):
        periodo_id = _entero(datos.get(campo))
        periodo = db.session.get(Periodo, periodo_id) if periodo_id is not None else None
        if periodo is None:
            errores[campo] = "Elige el periodo." if periodo_id is None else "El periodo no existe."
        periodos[campo] = periodo

    base, objetivo = periodos["periodoBaseId"], periodos["periodoObjetivoId"]
    if base and objetivo:
        if base.id == objetivo.id:
            errores["periodoObjetivoId"] = "Debe ser distinto del periodo base."
        elif objetivo.fecha_inicio <= base.fecha_fin:
            errores["periodoObjetivoId"] = "Debe empezar después de que termine el periodo base."

    if errores:
        raise ReglaNegocioError("Revisa los datos de la meta.", 422, errores)
    return {
        "rubro": rubro,
        "recurso": obtener_recurso(rubro),
        "area": area,
        "porcentaje": porcentaje,
        "base": base,
        "objetivo": objetivo,
    }


def consumo_del_periodo(recurso: CatRecursoResiduo, periodo_id: int, area_id: int | None) -> Decimal:
    """Σ cantidad de los registros vigentes del rubro del recurso en el periodo (y área, si se
    indica). En residuos suma todas las categorías de RF10, no solo el recurso genérico."""
    ids = ids_del_rubro(rubro_de(recurso)) or [recurso.id_recurso]
    consulta = select(func.coalesce(func.sum(RegistroAmbiental.cantidad), 0)).where(
        RegistroAmbiental.id_recurso.in_(ids),
        RegistroAmbiental.id_periodo == periodo_id,
        func.upper(RegistroAmbiental.estado_registro) == "VIGENTE",
    )
    if area_id is not None:
        consulta = consulta.where(RegistroAmbiental.id_area == area_id)
    return Decimal(str(db.session.scalar(consulta))).quantize(DOS_DECIMALES)


def _calcular(validos: dict) -> tuple[Decimal, Decimal]:
    area = validos["area"]
    valor_base = consumo_del_periodo(
        validos["recurso"], validos["base"].id, area.id_area if area else None
    )
    if valor_base <= 0:
        donde = f" en «{area.nombre_area}»" if area else ""
        mensaje = (
            f"No hay registros de {validos['rubro']}{donde} en «{validos['base'].nombre}»; "
            "sin consumo base no se puede calcular la meta."
        )
        raise ReglaNegocioError(mensaje, 422, {"periodoBaseId": mensaje})
    factor = 1 - validos["porcentaje"] / 100
    valor_objetivo = (valor_base * factor).quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP)
    return valor_base, valor_objetivo


def vista_previa(datos: dict) -> dict:
    """Lo que valdría la meta, sin guardarla (para el formulario)."""
    validos = _validar(datos)
    valor_base, valor_objetivo = _calcular(validos)
    return {
        "valorBase": float(valor_base),
        "valorObjetivo": float(valor_objetivo),
        "unidad": validos["recurso"].unidad_medida,
    }


def crear_meta(datos: dict, usuario) -> dict:
    validos = _validar(datos)
    valor_base, valor_objetivo = _calcular(validos)
    recurso, area, objetivo = validos["recurso"], validos["area"], validos["objetivo"]

    duplicada = db.session.scalar(
        select(MetaReduccion.id_meta).where(
            MetaReduccion.id_recurso == recurso.id_recurso,
            (MetaReduccion.id_area == area.id_area) if area else MetaReduccion.id_area.is_(None),
            MetaReduccion.id_periodo_objetivo == objetivo.id,
            MetaReduccion.estado_meta == "ACTIVA",
        )
    )
    if duplicada:
        raise ReglaNegocioError(
            f"Ya hay una meta activa de {validos['rubro']} "
            f"{'para esa área' if area else 'para todo el campus'} en «{objetivo.nombre}».",
            409,
        )

    meta = MetaReduccion(
        id_recurso=recurso.id_recurso,
        id_area=area.id_area if area else None,
        id_periodo_base=validos["base"].id,
        id_periodo_objetivo=objetivo.id,
        id_usuario_directivo=usuario.id_usuario,
        porcentaje_reduccion=validos["porcentaje"],
        valor_base=valor_base,
        valor_objetivo=valor_objetivo,
        porcentaje_avance=Decimal("0"),
        color_semaforo="ROJO",
        estado_meta="ACTIVA",
    )
    db.session.add(meta)
    db.session.flush()
    # RF18: si el periodo objetivo ya tiene registros, la meta nace con su avance y semáforo
    seguimiento_metas.actualizar_meta(meta)
    registrar_bitacora(
        usuario.id_usuario,
        "CREAR",
        "meta_reduccion",
        meta.id_meta,
        nuevo={
            "rubro": validos["rubro"],
            "area": area.nombre_area if area else None,
            "porcentajeReduccion": validos["porcentaje"],
            "periodoBase": validos["base"].nombre,
            "periodoObjetivo": objetivo.nombre,
            "valorBase": valor_base,
            "valorObjetivo": valor_objetivo,
        },
    )
    db.session.commit()
    return obtener_meta(meta.id_meta)


# ------------------------------------------------------------------- consultas
def _consulta_metas():
    base = aliased(Periodo)
    objetivo = aliased(Periodo)
    return (
        select(MetaReduccion, CatRecursoResiduo, AreaEdificio, base, objetivo, Usuario)
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == MetaReduccion.id_recurso)
        .outerjoin(AreaEdificio, AreaEdificio.id_area == MetaReduccion.id_area)
        .join(base, base.id == MetaReduccion.id_periodo_base)
        .join(objetivo, objetivo.id == MetaReduccion.id_periodo_objetivo)
        .join(Usuario, Usuario.id_usuario == MetaReduccion.id_usuario_directivo)
    )


def _a_dict(fila, seguimiento: dict) -> dict:
    meta, recurso, area, base, objetivo, directivo = fila
    return {
        "id": meta.id_meta,
        "rubro": rubro_de(recurso),
        "unidad": recurso.unidad_medida,
        "area": {"id": area.id_area, "nombre": area.nombre_area} if area else None,
        "porcentajeReduccion": float(meta.porcentaje_reduccion),
        "periodoBase": {"id": base.id, "nombre": base.nombre},
        "periodoObjetivo": {"id": objetivo.id, "nombre": objetivo.nombre},
        "valorBase": float(meta.valor_base),
        "valorObjetivo": float(meta.valor_objetivo),
        "porcentajeAvance": float(meta.porcentaje_avance),
        "semaforo": str(meta.color_semaforo).lower(),
        "estado": str(meta.estado_meta).lower(),
        "directivo": {"id": directivo.id_usuario, "nombre": directivo.nombre_completo},
        # RF18: consumo del periodo objetivo y si el avance todavía puede cambiar
        "valorActual": float(seguimiento["valorActual"]),
        "sinDatos": seguimiento["sinDatos"],
        "periodoObjetivoAbierto": objetivo.esta_abierto,
    }


def _con_seguimiento(filas) -> list[dict]:
    """RF18: recalcula avance y semáforo de cada meta (guarda solo si algo cambió) y las convierte."""
    resultado = []
    with db.session.no_autoflush:
        for fila in filas:
            seguimiento = seguimiento_metas.actualizar_meta(fila[0])
            resultado.append(_a_dict(fila, seguimiento))
    if db.session.dirty:
        db.session.commit()
    return resultado


def obtener_meta(meta_id: int) -> dict:
    fila = db.session.execute(_consulta_metas().where(MetaReduccion.id_meta == meta_id)).first()
    if fila is None:
        raise ReglaNegocioError("La meta no existe.", 404)
    return _con_seguimiento([fila])[0]


def listar_metas(estado: str | None = None) -> list[dict]:
    consulta = _consulta_metas().order_by(MetaReduccion.id_meta.desc())
    if estado:
        if estado not in ESTADOS_META:
            raise ReglaNegocioError(f"El estado debe ser uno de: {', '.join(ESTADOS_META)}.", 422)
        consulta = consulta.where(MetaReduccion.estado_meta == estado.upper())
    return _con_seguimiento(db.session.execute(consulta).all())


def seguimiento() -> dict:
    """RF18 · Avance de las metas ACTIVAS para el dashboard (cualquier usuario con sesión).

    Lo mismo que listar_metas, sin el directivo que la creó, y con cuántas hay de cada color.
    """
    consulta = (
        _consulta_metas()
        .where(MetaReduccion.estado_meta == "ACTIVA")
        .order_by(MetaReduccion.id_meta.desc())
    )
    metas = [
        {clave: valor for clave, valor in meta.items() if clave != "directivo"}
        for meta in _con_seguimiento(db.session.execute(consulta).all())
    ]
    resumen = {"verde": 0, "amarillo": 0, "rojo": 0, "sinDatos": 0}
    for meta in metas:
        resumen["sinDatos" if meta["sinDatos"] else meta["semaforo"]] += 1
    return {"metas": metas, "resumen": resumen}
