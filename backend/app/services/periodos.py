"""Reglas de negocio de los periodos de registro (RF5).

`exigir_periodo_abierto` es la regla "solo se captura en periodos abiertos": los módulos
de captura (RF7-RF10) y de edición (RF13) deben llamarla antes de guardar, modificar o
eliminar un registro.
"""

from datetime import date

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models.periodo import ESTADO_ABIERTO, ESTADO_CERRADO, TIPOS_PERIODO, Periodo
from .bitacora import registrar_bitacora
from .errores import ReglaNegocioError

# Duración máxima (en días naturales) por tipo: evita fechas absurdas sin obligar a que el
# periodo coincida exacto con el mes o trimestre del calendario.
DURACION_MAXIMA = {"mensual": 31, "trimestral": 92, "semestral": 184}

# Campos que la API recibe y entrega (camelCase) y su atributo en el modelo.
CAMPOS = {
    "nombre": "nombre",
    "tipo": "tipo",
    "fechaInicio": "fecha_inicio",
    "fechaFin": "fecha_fin",
    "poblacionAlumnos": "poblacion_alumnos",
    "poblacionDocentes": "poblacion_docentes",
    "poblacionPaae": "poblacion_paae",
    "diasHabiles": "dias_habiles",
}
_POBLACION = ("poblacionAlumnos", "poblacionDocentes", "poblacionPaae")


# ----------------------------------------------------------------- validación
def _como_fecha(valor):
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        try:
            return date.fromisoformat(valor.strip())
        except ValueError:
            return None
    return None


def _como_entero(valor):
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, str) and valor.strip().lstrip("-").isdigit():
        return int(valor.strip())
    return None


def validar_datos(datos: dict) -> dict:
    """Valida los datos de un periodo (claves camelCase) y devuelve los valores ya
    normalizados con los nombres del modelo. Lanza 422 con el error de cada campo."""
    errores: dict[str, str] = {}

    nombre = datos.get("nombre")
    nombre = nombre.strip() if isinstance(nombre, str) else ""
    if not nombre:
        errores["nombre"] = "El nombre es obligatorio."
    elif len(nombre) > 50:
        errores["nombre"] = "El nombre no puede pasar de 50 caracteres."

    tipo = datos.get("tipo")
    if tipo not in TIPOS_PERIODO:
        errores["tipo"] = "El tipo debe ser mensual, trimestral o semestral."

    inicio = _como_fecha(datos.get("fechaInicio"))
    fin = _como_fecha(datos.get("fechaFin"))
    if inicio is None:
        errores["fechaInicio"] = "Indica una fecha de inicio válida."
    if fin is None:
        errores["fechaFin"] = "Indica una fecha de fin válida."

    dias_calendario = None
    if inicio and fin:
        if inicio >= fin:
            errores["fechaFin"] = "La fecha de inicio debe ser anterior a la de fin."
        else:
            dias_calendario = (fin - inicio).days + 1
            maximo = DURACION_MAXIMA.get(tipo)
            if maximo and dias_calendario > maximo:
                errores["fechaFin"] = (
                    f"Un periodo {tipo} no puede durar más de {maximo} días "
                    f"(este dura {dias_calendario})."
                )

    poblacion = {}
    for campo in _POBLACION:
        valor = _como_entero(datos.get(campo))
        if valor is None or valor < 0:
            errores[campo] = "Debe ser un número entero mayor o igual a 0."
        poblacion[campo] = valor
    if not any(c in errores for c in _POBLACION) and sum(poblacion.values()) == 0:
        errores["poblacionAlumnos"] = "La población total del periodo debe ser mayor a 0."

    dias_habiles = _como_entero(datos.get("diasHabiles"))
    if dias_habiles is None or dias_habiles < 1:
        errores["diasHabiles"] = "Los días hábiles deben ser un entero mayor a 0."
    elif dias_calendario is not None and dias_habiles > dias_calendario:
        errores["diasHabiles"] = (
            f"Los días hábiles ({dias_habiles}) no pueden exceder los días del periodo "
            f"({dias_calendario})."
        )

    if errores:
        raise ReglaNegocioError("Revisa los datos del periodo.", 422, errores)

    return {
        "nombre": nombre,
        "tipo": tipo.upper(),
        "fecha_inicio": inicio,
        "fecha_fin": fin,
        "poblacion_alumnos": poblacion["poblacionAlumnos"],
        "poblacion_docentes": poblacion["poblacionDocentes"],
        "poblacion_paae": poblacion["poblacionPaae"],
        "dias_habiles": dias_habiles,
    }


# ------------------------------------------------------------------- consultas
def obtener_periodo(periodo_id: int) -> Periodo:
    periodo = db.session.get(Periodo, periodo_id)
    if periodo is None:
        raise ReglaNegocioError("El periodo no existe.", 404)
    return periodo


def listar_periodos(estado: str | None = None, tipo: str | None = None) -> list[Periodo]:
    if estado and estado.upper() not in (ESTADO_ABIERTO, ESTADO_CERRADO):
        raise ReglaNegocioError("El estado debe ser abierto o cerrado.", 422)
    if tipo and tipo not in TIPOS_PERIODO:
        raise ReglaNegocioError("El tipo de periodo no es válido.", 422)
    consulta = select(Periodo).order_by(Periodo.fecha_inicio.desc())
    if estado:
        consulta = consulta.where(Periodo.estado == estado.upper())
    if tipo:
        consulta = consulta.where(Periodo.tipo == tipo.upper())
    return list(db.session.scalars(consulta))


def periodo_abierto_para_fecha(fecha: date) -> Periodo | None:
    """Periodo abierto que contiene la fecha, o None. Sirve para precargar la captura."""
    return db.session.scalars(
        select(Periodo).where(
            Periodo.estado == ESTADO_ABIERTO,
            Periodo.fecha_inicio <= fecha,
            Periodo.fecha_fin >= fecha,
        )
    ).first()


def exigir_periodo_abierto(periodo_id: int) -> Periodo:
    """REGLA REUTILIZABLE: solo se captura en periodos abiertos.

    Devuelve el periodo si existe y está abierto. Si no existe lanza 404 y si está cerrado
    lanza 409; la API convierte ese error en {"mensaje": ...}, no hay que capturarlo.

        periodo = exigir_periodo_abierto(datos["periodoId"])
        # periodo.poblacion_total y periodo.dias_habiles alimentan las estimaciones
    """
    periodo = obtener_periodo(periodo_id)
    if not periodo.esta_abierto:
        raise ReglaNegocioError(
            f"El periodo «{periodo.nombre}» está cerrado; solo se captura en periodos abiertos.",
            409,
        )
    return periodo


# ------------------------------------------------------------ reglas internas
def _verificar_traslape_y_nombre(limpio: dict, excluir_id: int | None = None) -> None:
    consulta = select(Periodo).where(
        Periodo.fecha_inicio <= limpio["fecha_fin"], Periodo.fecha_fin >= limpio["fecha_inicio"]
    )
    if excluir_id is not None:
        consulta = consulta.where(Periodo.id != excluir_id)
    traslapado = db.session.scalars(consulta).first()
    if traslapado:
        raise ReglaNegocioError(
            f"Las fechas se traslapan con el periodo «{traslapado.nombre}» "
            f"({traslapado.fecha_inicio.isoformat()} a {traslapado.fecha_fin.isoformat()}).",
            409,
            {"fechaInicio": "Se traslapa con otro periodo."},
        )

    consulta = select(Periodo.id).where(Periodo.nombre == limpio["nombre"])
    if excluir_id is not None:
        consulta = consulta.where(Periodo.id != excluir_id)
    if db.session.scalars(consulta).first() is not None:
        raise ReglaNegocioError(
            "Ya existe un periodo con ese nombre.", 409, {"nombre": "Ya existe un periodo con ese nombre."}
        )


def _tiene_registros(periodo_id: int) -> bool:
    fila = db.session.execute(
        text("SELECT 1 FROM registro_ambiental WHERE id_periodo = :p LIMIT 1"), {"p": periodo_id}
    ).first()
    return fila is not None


def _guardar(operacion) -> None:
    """Commit; si la base rechaza por unicidad (dos peticiones a la vez) responde 409."""
    try:
        operacion()
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ReglaNegocioError(
            "El periodo choca con otro ya existente (nombre o fechas). Revisa y vuelve a intentar.", 409
        ) from None


# ----------------------------------------------------------------- operaciones
def crear_periodo(datos: dict, id_usuario: int | None) -> Periodo:
    limpio = validar_datos(datos)
    _verificar_traslape_y_nombre(limpio)
    periodo = Periodo(**limpio, estado=ESTADO_ABIERTO)

    def operacion():
        db.session.add(periodo)
        db.session.flush()
        registrar_bitacora(id_usuario, "CREAR", "periodo_registro", periodo.id, nuevo=periodo.to_dict())

    _guardar(operacion)
    return periodo


def actualizar_periodo(periodo_id: int, cambios: dict, id_usuario: int | None) -> Periodo:
    periodo = obtener_periodo(periodo_id)
    if not periodo.esta_abierto:
        raise ReglaNegocioError("El periodo está cerrado. Ábrelo de nuevo para modificarlo.", 409)

    antes = periodo.to_dict()
    nuevos = {**antes, **{k: v for k, v in cambios.items() if k in CAMPOS}}
    limpio = validar_datos(nuevos)

    fechas_cambian = (limpio["fecha_inicio"], limpio["fecha_fin"]) != (
        periodo.fecha_inicio,
        periodo.fecha_fin,
    )
    if fechas_cambian and _tiene_registros(periodo.id):
        raise ReglaNegocioError(
            "No se pueden cambiar las fechas de un periodo que ya tiene registros.",
            409,
            {"fechaInicio": "El periodo ya tiene registros capturados."},
        )
    _verificar_traslape_y_nombre(limpio, excluir_id=periodo.id)

    def operacion():
        for atributo, valor in limpio.items():
            setattr(periodo, atributo, valor)
        db.session.flush()
        despues = periodo.to_dict()
        distintos = [c for c in CAMPOS if antes[c] != despues[c]]
        if distintos:
            registrar_bitacora(
                id_usuario,
                "MODIFICAR",
                "periodo_registro",
                periodo.id,
                anterior={c: antes[c] for c in distintos},
                nuevo={c: despues[c] for c in distintos},
            )

    _guardar(operacion)
    return periodo


def _cambiar_estado(periodo_id: int, destino: str, accion: str, id_usuario: int | None) -> Periodo:
    periodo = obtener_periodo(periodo_id)
    if periodo.estado == destino:
        raise ReglaNegocioError(f"El periodo ya está {destino.lower()}.", 409)
    anterior = periodo.estado.lower()
    periodo.estado = destino

    def operacion():
        registrar_bitacora(
            id_usuario,
            accion,
            "periodo_registro",
            periodo.id,
            anterior={"estado": anterior},
            nuevo={"estado": destino.lower()},
        )

    _guardar(operacion)
    return periodo


def abrir_periodo(periodo_id: int, id_usuario: int | None) -> Periodo:
    return _cambiar_estado(periodo_id, ESTADO_ABIERTO, "ABRIR", id_usuario)


def cerrar_periodo(periodo_id: int, id_usuario: int | None) -> Periodo:
    return _cambiar_estado(periodo_id, ESTADO_CERRADO, "CERRAR", id_usuario)
