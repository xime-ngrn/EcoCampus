from flask import Blueprint, request, send_file
from io import BytesIO

from ..services import exportacion
from ..services.errores import ReglaNegocioError
from ..services.rbac_middleware import ADMIN, requiere_rol, usuario_actual

bp = Blueprint("exportaciones", __name__)


@bp.get("/registros")
@requiere_rol(ADMIN)
def registros():
    """RF21: GET /api/exportaciones/registros?periodoId=3 → archivo .xlsx con los registros."""
    periodo_id = request.args.get("periodoId", "")
    if not periodo_id.isdigit():
        mensaje = "Elige el periodo que quieres exportar."
        raise ReglaNegocioError(mensaje, 422, {"periodoId": mensaje})
    contenido, nombre, total = exportacion.exportar_registros(int(periodo_id), usuario_actual().id_usuario)
    respuesta = send_file(
        BytesIO(contenido), mimetype=exportacion.MIME_XLSX, as_attachment=True, download_name=nombre
    )
    respuesta.headers["X-Total-Registros"] = str(total)
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta
