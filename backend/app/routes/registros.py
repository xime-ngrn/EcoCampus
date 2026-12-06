"""Rutas de captura de registros ambientales.

Todas cuelgan de /api (ver routes/__init__.py):
  - RF7  · agua:          /api/registros, /api/registros/recursos, /areas, /periodos-abiertos
  - RF8  · electricidad:  /api/registros/electricidad
  - RF11 · evidencias:    /api/registros/<id>/evidencias, /api/evidencias/<id>/archivo
"""

from flask import Blueprint, jsonify, request, send_file

from ..services import consumo_electrico, evidencias
from ..services import registros_service as servicio
from ..services.errores import ReglaNegocioError
from ..services.rbac_middleware import ADMIN, CAPTURISTA, requiere_rol, usuario_actual

bp = Blueprint("registros", __name__)


def _rol(usuario) -> str:
    return (usuario.rol.nombre_rol if usuario.rol else "").lower()


def _cuerpo():
    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        raise ReglaNegocioError("Envía un cuerpo JSON válido.", 400)

    return datos


# ------------------------------------------------------------------ RF7 · agua
@bp.get("/registros/recursos")
@requiere_rol()
def listar_recursos():
    return jsonify(servicio.listar_recursos())


@bp.get("/registros/areas")
@requiere_rol()
def listar_areas():
    return jsonify(servicio.listar_areas())


@bp.get("/registros/periodos-abiertos")
@requiere_rol()
def listar_periodos_abiertos():
    return jsonify(servicio.listar_periodos_abiertos())


@bp.post("/registros")
@requiere_rol(CAPTURISTA)
def registrar_consumo():
    datos = _cuerpo()
    usuario = usuario_actual()

    registro = servicio.registrar_consumo_agua(
        datos,
        usuario.id_usuario
    )

    return jsonify({
        "mensaje": "Registro de consumo de agua guardado correctamente.",
        "registro": registro
    }), 201


# ---------------------------------------------------------- RF8 · electricidad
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


# ----------------------------------------------------------- RF11 · evidencias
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
