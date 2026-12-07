"""Registros ambientales: captura de agua (RF7), electricidad (RF8), papel (RF9) y residuos (RF10),
evidencias (RF11) y consulta, corrección y baja de registros (RF13)."""

from flask import Blueprint, jsonify, request, send_file

from ..services import consumo_electrico, consumo_papel, edicion_registros, evidencias, residuos
from ..services import registros_service as agua
from ..services.errores import ReglaNegocioError
from ..services.rbac_middleware import ADMIN, CAPTURISTA, requiere_rol, usuario_actual

bp = Blueprint("registros", __name__)


def _rol(usuario) -> str:
    return (usuario.rol.nombre_rol if usuario.rol else "").lower()


def _cuerpo() -> dict:
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ReglaNegocioError("Envía un cuerpo JSON válido.", 400)
    return datos


# ------------------------------------------------------------------- RF7 · agua
@bp.get("/registros/recursos")
@requiere_rol()
def listar_recursos():
    return jsonify(agua.listar_recursos())


@bp.get("/registros/areas")
@requiere_rol()
def listar_areas():
    return jsonify(agua.listar_areas())


@bp.get("/registros/periodos-abiertos")
@requiere_rol()
def listar_periodos_abiertos():
    return jsonify(agua.listar_periodos_abiertos())


@bp.post("/registros/agua")
@requiere_rol(CAPTURISTA)
def registrar_agua():
    """RF7. JSON { periodoId, recursoId, areaId, metodo, lecturaInicial?, lecturaFinal?, observaciones? }.

    201 → { id, folio, cantidad, unidad, kgCO2e, tipoIngreso, ... }
    404/409 → periodo o área inexistente, periodo cerrado o registro duplicado · 422 → datos inválidos
    """
    return jsonify(agua.registrar_consumo_agua(_cuerpo(), usuario_actual().id_usuario)), 201


# ------------------------------------------------------------ RF8 · electricidad
@bp.post("/registros/electricidad")
@requiere_rol(CAPTURISTA)
def registrar_electricidad():
    """RF8 + RF11. multipart/form-data con `datos` (JSON) y, opcional, `evidencia` (archivo).

    201 → { id, folio, kwh, kgCO2e, validacion, factor, evidencias }
    404/409 → el periodo no existe o está cerrado · 422 → { mensaje, errores: { campo: texto } }
    """
    datos = consumo_electrico.leer_datos(request.form.get("datos"))
    respuesta = consumo_electrico.registrar(datos, request.files.get("evidencia"), usuario_actual())
    return jsonify(respuesta), 201


# ------------------------------------------------------------------- RF9 · papel
@bp.post("/registros/papel")
@requiere_rol(CAPTURISTA)
def registrar_papel():
    """RF9 + RF11. multipart/form-data con `datos` (JSON) y, opcional, `evidencia` (archivo).

    datos: { periodoId, areaId, unidad: "kg"|"resmas", cantidad, fuente: "compras"|"almacen"|
             "contador", observaciones? }
    201 → { id, folio, kg, cantidadCapturada, unidad, fuente, kgPorResma, tipoIngreso, kgCO2e,
            validacion, factor, evidencias }
    404/409 → el periodo no existe, está cerrado o ya hay un registro de esa área
    422 → { mensaje, errores: { campo: texto } }
    """
    datos = consumo_electrico.leer_datos(request.form.get("datos"))
    respuesta = consumo_papel.registrar(datos, request.files.get("evidencia"), usuario_actual())
    return jsonify(respuesta), 201


# --------------------------------------------------------------- RF10 · residuos
@bp.post("/registros/residuos")
@requiere_rol(CAPTURISTA)
def registrar_residuos():
    """RF10 + RF11. multipart/form-data con `datos` (JSON) y `evidencia` (obligatoria si hay residuos
    de manejo especial o peligrosos).

    201 → { registros: [{ id, folio, categoria, clasificacion, cantidad, destino, validacion, kgCO2e }],
            totalKg, valorizadoKg, porcentajeValorizado, evidencias }
    404/409 → el periodo no existe o está cerrado; 409 también si la categoría y destino ya se
    capturaron en esa área y periodo · 422 → { mensaje, errores: { campo: texto } }
    """
    datos = residuos.leer_datos(request.form.get("datos"))
    respuesta = residuos.registrar(datos, request.files.get("evidencia"), usuario_actual())
    return jsonify(respuesta), 201


@bp.get("/registros/residuos/resumen")
@requiere_rol()
def resumen_residuos():
    """RF10: economía circular del periodo → { totalKg, valorizadoKg, porcentajeValorizado,
    porClasificacion: { APROVECHABLE, MANEJO_ESPECIAL, NO_APROVECHABLE, PELIGROSO, SIN_CLASIFICAR } }"""
    return jsonify(residuos.resumen_del_periodo(request.args.get("periodoId")))


# ------------------------------------------------- RF13 · consultar, corregir, eliminar
@bp.get("/registros")
@requiere_rol(ADMIN, CAPTURISTA)
def listar_registros():
    """RF13. GET /api/registros?tipo=&periodoId=&capturistaId= → registros vigentes.

    El administrador ve todos (y puede filtrar por capturista); el capturista, solo los suyos.
    → [{ id, folio, tipo, recurso, destino, tipoIngreso, periodo: { id, nombre, abierto },
         area: { id, nombre }, cantidad, unidad, kgCO2e, validacion, rango, observaciones,
         capturista: { id, nombre }, evidencias, fechaRegistro }]
    """
    return jsonify(edicion_registros.listar(request.args, usuario_actual()))


@bp.put("/registros/<int:registro_id>")
@requiere_rol(ADMIN, CAPTURISTA)
def corregir_registro(registro_id):
    """RF13. JSON { cantidad, observaciones? } → el registro corregido (mismo formato que la lista).

    403 → no es suyo · 404 → no existe o ya se eliminó · 409 → periodo cerrado
    422 → { mensaje, errores: { cantidad | observaciones: texto } } (reglas de RF12)
    """
    return jsonify(edicion_registros.corregir(registro_id, _cuerpo(), usuario_actual()))


@bp.delete("/registros/<int:registro_id>")
@requiere_rol(ADMIN, CAPTURISTA)
def eliminar_registro(registro_id):
    """RF13. Baja lógica → { id, folio, estado: "eliminado" } · 403/404/409 como al corregir."""
    return jsonify(edicion_registros.eliminar(registro_id, usuario_actual()))


# --------------------------------------------------------------- RF11 · evidencias
@bp.get("/registros/<int:registro_id>/evidencias")
@requiere_rol(ADMIN, CAPTURISTA)
def listar_evidencias(registro_id):
    """RF11: evidencias de un registro."""
    return jsonify(evidencias.listar_de_registro(registro_id))


@bp.post("/registros/<int:registro_id>/evidencias")
@requiere_rol(ADMIN, CAPTURISTA)
def adjuntar_evidencia(registro_id):
    """RF11: agrega una evidencia (campo `evidencia`) a un registro de un periodo abierto."""
    usuario = usuario_actual()
    evidencia = evidencias.adjuntar_a_registro(
        registro_id, request.files.get("evidencia"), usuario, _rol(usuario)
    )
    return jsonify(evidencia), 201


@bp.get("/evidencias/<int:evidencia_id>/archivo")
@requiere_rol(ADMIN, CAPTURISTA)
def descargar_evidencia(evidencia_id):
    """RF11: el archivo tal cual se subió (inline para que el navegador muestre PDF e imágenes)."""
    ruta, mime, nombre = evidencias.abrir_archivo(evidencia_id)
    return send_file(ruta, mimetype=mime, download_name=nombre, max_age=0)
