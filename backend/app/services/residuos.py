"""RF10 · Registrar generación y manejo de residuos (criterios de economía circular del PIECC-IPN).

El capturista pesa los residuos de un punto de acopio (área) en un periodo abierto y captura una
fila por categoría y destino:

    categoría:  orgánicos · inorgánicos reciclables · inorgánicos no reciclables ·
                manejo especial · peligrosos            (un recurso del catálogo por categoría)
    destino:    reutilización · reciclaje · composta · disposición final

Cada fila se guarda como un registro_ambiental (folio RES-000123) con su destino en
`destino_residuo`; la huella la calcula el listener de RF14 si la categoría tiene factor. Antes de
guardar, cada cantidad pasa por RF12 (services/validacion.py); el duplicado cuenta también el
destino. Con el destino se calcula el % de residuos valorizados (reutilización, reciclaje y
composta), el indicador central del PIECC-IPN.
"""

import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select

from ..extensions import db
from ..models import AreaEdificio, CatRecursoResiduo, RegistroAmbiental
from . import evidencias, validacion
from .bitacora import registrar_bitacora
from .catalogos import listar_areas, prefijo_folio
from .clasificacion import DESTINOS_VALORIZADOS
from .errores import ReglaNegocioError
from .periodos import exigir_periodo_abierto, obtener_periodo

# Clave de la API → recurso de cat_recurso_residuo y cómo se muestra. La clasificación (categoria_circular)
# vive en el catálogo; la migración 3c1e5a7b9d20 y seed.py crean estos recursos.
CATEGORIAS = {
    "organicos": {"recurso": "RESIDUO_ORGANICO", "etiqueta": "Orgánicos"},
    "inorganicos_reciclables": {"recurso": "RESIDUO_INORGANICO_RECICLABLE", "etiqueta": "Inorgánicos reciclables"},
    "inorganicos_no_reciclables": {"recurso": "RESIDUO_INORGANICO_NO_RECICLABLE", "etiqueta": "Inorgánicos no reciclables"},
    "manejo_especial": {"recurso": "RESIDUO_MANEJO_ESPECIAL", "etiqueta": "Manejo especial"},
    "peligrosos": {"recurso": "RESIDUO_PELIGROSO", "etiqueta": "Peligrosos"},
}  # fmt: skip
_CATEGORIA_DE_RECURSO = {datos["recurso"]: clave for clave, datos in CATEGORIAS.items()}

DESTINOS = {
    "REUTILIZACION": "Reutilización",
    "RECICLAJE": "Reciclaje",
    "COMPOSTA": "Composta",
    "DISPOSICION_FINAL": "Disposición final",
}
# Solo la materia orgánica se composta
DESTINOS_SOLO_ORGANICOS = {"COMPOSTA"}
# Llevan comprobante del gestor autorizado (manifiesto de entrega): la evidencia es obligatoria
CATEGORIAS_CON_MANIFIESTO = {"manejo_especial", "peligrosos"}

CLASIFICACIONES = ("APROVECHABLE", "MANEJO_ESPECIAL", "NO_APROVECHABLE", "PELIGROSO")

LIMITES = {"lineas_max": 20, "observaciones_max": 500}
TIPO_INGRESO = "LECTURA_DIRECTA"  # se pesa: es una medición directa, no una estimación
DOS_DECIMALES = Decimal("0.01")


# ------------------------------------------------------------------ catálogo
def _recursos_de_categorias() -> dict[str, CatRecursoResiduo]:
    """{clave: recurso}. 503 si falta alguna categoría en el catálogo."""
    nombres = [datos["recurso"] for datos in CATEGORIAS.values()]
    recursos = db.session.scalars(
        select(CatRecursoResiduo).where(CatRecursoResiduo.nombre.in_(nombres))
    ).all()
    por_clave = {_CATEGORIA_DE_RECURSO[r.nombre]: r for r in recursos}
    faltan = [CATEGORIAS[c]["etiqueta"] for c in CATEGORIAS if c not in por_clave]
    if faltan:
        raise ReglaNegocioError(
            "El catálogo no tiene las categorías de residuos (" + ", ".join(faltan) + "). "
            "Aplica las migraciones (flask db upgrade) o corre seed.py.",
            503,
        )
    return por_clave


def clasificacion_de(recurso: CatRecursoResiduo) -> str:
    """APROVECHABLE / MANEJO_ESPECIAL / NO_APROVECHABLE / PELIGROSO (o SIN_CLASIFICAR, p. ej. el
    recurso genérico RESIDUO de antes de RF10)."""
    valor = (recurso.categoria_circular or "").upper()
    return valor if valor in CLASIFICACIONES else "SIN_CLASIFICAR"


def catalogo() -> dict:
    """Lo que necesita la pantalla de captura (GET /api/catalogos/residuos)."""
    recursos = _recursos_de_categorias()
    return {
        "areas": listar_areas(),
        "categorias": [
            {
                "clave": clave,
                "id": recursos[clave].id_recurso,
                "nombre": datos["etiqueta"],
                "clasificacion": clasificacion_de(recursos[clave]),
                "rango": {
                    "min": float(recursos[clave].rango_min),
                    "max": float(recursos[clave].rango_max),
                },
                "requiereManifiesto": clave in CATEGORIAS_CON_MANIFIESTO,
                "destinos": [d for d in DESTINOS if clave == "organicos" or d not in DESTINOS_SOLO_ORGANICOS],
            }
            for clave, datos in CATEGORIAS.items()
        ],
        "destinos": [
            {"clave": clave, "nombre": nombre, "valorizado": clave in DESTINOS_VALORIZADOS}
            for clave, nombre in DESTINOS.items()
        ],
    }


# --------------------------------------------------------------- utilidades
def _entero(valor) -> int | None:
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    if isinstance(valor, str) and valor.strip().isdigit():
        return int(valor.strip())
    return None


def _fecha(valor) -> date | None:
    if not isinstance(valor, str):
        return None
    try:
        return date.fromisoformat(valor.strip()[:10])
    except ValueError:
        return None


def _porcentaje(parte: Decimal, total: Decimal) -> float:
    if total <= 0:
        return 0.0
    return float((parte * 100 / total).quantize(DOS_DECIMALES))


def leer_datos(texto: str | None) -> dict:
    """El campo `datos` del multipart trae el JSON del formulario."""
    try:
        datos = json.loads(texto or "")
    except ValueError:
        datos = None
    if not isinstance(datos, dict):
        raise ReglaNegocioError("El campo «datos» debe ser un objeto JSON.", 422)
    return datos


def _hoy() -> date:
    """Fecha de hoy (función aparte para poder fijarla en las pruebas)."""
    return date.today()


# ------------------------------------------------------------------ caso de uso
def registrar(datos: dict, archivo, usuario) -> dict:
    """Valida todas las filas, las guarda juntas (o ninguna) y responde la confirmación.

    datos = {
      periodoId, areaId, fechaPesaje: "AAAA-MM-DD", observaciones,
      lineas: [{ categoria: "organicos", cantidad: 160, destino: "COMPOSTA" }, ...]
    }
    """
    hoy = _hoy()
    errores: dict[str, str] = {}

    periodo_id = _entero(datos.get("periodoId"))
    if periodo_id is None:
        raise ReglaNegocioError("Elige el periodo.", 422, {"periodoId": "Elige el periodo."})
    periodo = exigir_periodo_abierto(periodo_id)  # 404 si no existe, 409 si está cerrado

    area = None
    area_id = _entero(datos.get("areaId"))
    if area_id is None:
        errores["areaId"] = "Elige el punto de acopio."
    else:
        area = db.session.get(AreaEdificio, area_id)
        if area is None:
            errores["areaId"] = "El punto de acopio no existe."

    fecha = _fecha(datos.get("fechaPesaje"))
    if fecha is None:
        errores["fechaPesaje"] = "Escribe la fecha de pesaje."
    elif not periodo.fecha_inicio <= fecha <= periodo.fecha_fin:
        errores["fechaPesaje"] = (
            f"Debe estar dentro del periodo ({periodo.fecha_inicio:%d/%m/%Y} a "
            f"{periodo.fecha_fin:%d/%m/%Y})."
        )
    elif fecha > hoy:
        errores["fechaPesaje"] = "No puede ser una fecha futura."

    observaciones = datos.get("observaciones") or ""
    if not isinstance(observaciones, str) or len(observaciones) > LIMITES["observaciones_max"]:
        errores["observaciones"] = (
            f"Las observaciones deben tener máximo {LIMITES['observaciones_max']} caracteres."
        )
        observaciones = ""
    observaciones = observaciones.strip()

    recursos = _recursos_de_categorias()

    # Filas: categoría, cantidad (RF12: número > 0 y rango de RF6) y destino
    lineas = datos.get("lineas")
    filas: list[dict] = []
    fuera_de_rango: list[str] = []
    if not isinstance(lineas, list) or not lineas:
        errores["lineas"] = "Agrega al menos una categoría."
    elif len(lineas) > LIMITES["lineas_max"]:
        errores["lineas"] = f"Se pueden capturar máximo {LIMITES['lineas_max']} filas a la vez."
    else:
        vistas = set()
        for i, linea in enumerate(lineas):
            if not isinstance(linea, dict):
                errores[f"lineas.{i}.categoria"] = "Fila no válida."
                continue
            clave = linea.get("categoria")
            destino = linea.get("destino")
            if clave not in CATEGORIAS:
                errores[f"lineas.{i}.categoria"] = "Elige la categoría."
            if destino not in DESTINOS:
                errores[f"lineas.{i}.destino"] = "Elige el manejo o destino."
            elif destino in DESTINOS_SOLO_ORGANICOS and clave in CATEGORIAS and clave != "organicos":
                errores[f"lineas.{i}.destino"] = "Solo los orgánicos se envían a composta."
            cantidad, motivo = validacion.revisar_cantidad(linea.get("cantidad"))
            if cantidad is not None:
                # Se guarda con 2 decimales: 0.004 kg quedaría en 0
                cantidad, motivo = validacion.revisar_cantidad(cantidad.quantize(DOS_DECIMALES, ROUND_HALF_UP))
            if motivo:
                errores[f"lineas.{i}.cantidad"] = motivo
            if clave not in CATEGORIAS or destino not in DESTINOS or cantidad is None:
                continue
            if (clave, destino) in vistas:
                errores[f"lineas.{i}.categoria"] = (
                    "Esta categoría ya tiene una fila con ese destino; suma las cantidades en una sola."
                )
                continue
            vistas.add((clave, destino))
            recurso = recursos[clave]
            estado, motivo = validacion.revisar_rango(recurso, cantidad, observaciones, "kg")
            if motivo:
                fuera_de_rango.append(f"{CATEGORIAS[clave]['etiqueta']}: {motivo}")
            filas.append(
                {"clave": clave, "recurso": recurso, "cantidad": cantidad,
                 "destino": destino, "validacion": estado}
            )  # fmt: skip

    if fuera_de_rango and "observaciones" not in errores:
        errores["observaciones"] = " ".join(fuera_de_rango)

    # Evidencia (RF11): obligatoria si hay residuos de manejo especial o peligrosos (manifiesto)
    validado = None
    tiene_archivo = archivo is not None and bool(archivo.filename)
    if tiene_archivo:
        validado, error = evidencias.revisar_archivo(archivo)
        if error:
            errores["evidencia"] = error
    elif any(f["clave"] in CATEGORIAS_CON_MANIFIESTO for f in filas):
        errores["evidencia"] = (
            "Los residuos de manejo especial o peligrosos requieren el manifiesto de entrega del "
            "gestor autorizado."
        )

    if errores:
        raise ReglaNegocioError("Revisa los datos del registro.", 422, errores)

    # RF12: no repetir la misma categoría y destino en el área y periodo (se corrige desde Mis registros)
    for fila in filas:
        validacion.exigir_sin_duplicado(
            periodo.id,
            fila["recurso"],
            area,
            nombre_periodo=periodo.nombre,
            destino=fila["destino"],
            descripcion=(
                f"residuos {CATEGORIAS[fila['clave']]['etiqueta'].lower()} con destino "
                f"{DESTINOS[fila['destino']].lower()}"
            ),
        )

    ruta = None
    try:
        registros = []
        for fila in filas:
            registro = RegistroAmbiental(
                id_periodo=periodo.id,
                id_recurso=fila["recurso"].id_recurso,
                id_area=area.id_area,
                id_usuario_capturista=usuario.id_usuario,
                tipo_ingreso=TIPO_INGRESO,
                cantidad=fila["cantidad"],
                unidad_capturada="kg",
                destino_residuo=fila["destino"],
                variables_actividad_proxy=json.dumps(
                    {"categoria": fila["clave"], "fechaPesaje": fecha.isoformat()}, ensure_ascii=False
                ),
                estado_registro="VIGENTE",
                observaciones=observaciones or None,
            )
            db.session.add(registro)
            registros.append(registro)
        db.session.flush()
        for registro in registros:
            registro.folio = f"{prefijo_folio('residuos')}-{registro.id_registro:06d}"

        guardadas = []
        if validado:
            guardadas, ruta = evidencias.guardar_para_varios(registros, validado)
        db.session.flush()  # el listener de RF14 calcula la huella de cada fila

        for registro, fila in zip(registros, filas):
            registrar_bitacora(
                usuario.id_usuario,
                "CREAR",
                "registro_ambiental",
                registro.id_registro,
                nuevo={
                    "folio": registro.folio,
                    "rubro": "residuos",
                    "categoria": fila["clave"],
                    "destino": fila["destino"],
                    "kg": fila["cantidad"],
                    "periodo": periodo.nombre,
                    "area": area.nombre_area,
                    "fechaPesaje": fecha.isoformat(),
                    "evidencia": validado.nombre if validado else None,
                },
            )
        db.session.commit()
    except Exception:
        db.session.rollback()
        evidencias.borrar_archivo(ruta)
        raise

    total = sum((f["cantidad"] for f in filas), Decimal("0"))
    valorizado = sum((f["cantidad"] for f in filas if f["destino"] in DESTINOS_VALORIZADOS), Decimal("0"))
    return {
        "registros": [
            {
                "id": registro.id_registro,
                "folio": registro.folio,
                "categoria": fila["clave"],
                "categoriaNombre": CATEGORIAS[fila["clave"]]["etiqueta"],
                "clasificacion": clasificacion_de(fila["recurso"]),
                "cantidad": float(fila["cantidad"]),
                "destino": fila["destino"],
                "valorizado": fila["destino"] in DESTINOS_VALORIZADOS,
                "validacion": fila["validacion"],
                "kgCO2e": float(registro.huella.emision_kg_co2e) if registro.huella else None,
            }
            for registro, fila in zip(registros, filas)
        ],
        "totalKg": float(total),
        "valorizadoKg": float(valorizado),
        "porcentajeValorizado": _porcentaje(valorizado, total),
        "evidencias": [evidencias.evidencia_a_dict(guardadas[0])] if guardadas else [],
    }


# ------------------------------------------------------------ resumen del periodo
def resumen_del_periodo(periodo_id) -> dict:
    """Economía circular del periodo (todas las áreas): kg por clasificación y % valorizado.

    Cuenta los registros vigentes con destino (los de residuos), igual que el historial (RF22).
    """
    periodo_id = _entero(periodo_id)
    if periodo_id is None:
        raise ReglaNegocioError("Indica el periodo.", 422, {"periodoId": "Indica el periodo."})
    periodo = obtener_periodo(periodo_id)  # 404 si no existe

    filas = db.session.execute(
        select(
            CatRecursoResiduo.categoria_circular,
            RegistroAmbiental.destino_residuo,
            func.coalesce(func.sum(RegistroAmbiental.cantidad), 0),
        )
        .join(CatRecursoResiduo, CatRecursoResiduo.id_recurso == RegistroAmbiental.id_recurso)
        .where(
            RegistroAmbiental.id_periodo == periodo.id,
            RegistroAmbiental.destino_residuo.is_not(None),
            func.upper(RegistroAmbiental.estado_registro) == "VIGENTE",
        )
        .group_by(CatRecursoResiduo.categoria_circular, RegistroAmbiental.destino_residuo)
    ).all()

    por_clasificacion = {c: Decimal("0") for c in (*CLASIFICACIONES, "SIN_CLASIFICAR")}
    total = valorizado = Decimal("0")
    for categoria, destino, kg in filas:
        kg = Decimal(str(kg))
        clase = (categoria or "").upper()
        por_clasificacion[clase if clase in CLASIFICACIONES else "SIN_CLASIFICAR"] += kg
        total += kg
        if destino in DESTINOS_VALORIZADOS:
            valorizado += kg

    return {
        "periodoId": periodo.id,
        "totalKg": float(total),
        "valorizadoKg": float(valorizado),
        "porcentajeValorizado": _porcentaje(valorizado, total),
        "porClasificacion": {clave: float(valor) for clave, valor in por_clasificacion.items()},
    }
