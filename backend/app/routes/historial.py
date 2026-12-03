from flask import Blueprint, jsonify, request

from ..services.rbac_middleware import ADMIN, CAPTURISTA, requiere_rol
from ..services.historial import consultar_historial

bp = Blueprint("historial", __name__)


@bp.get("")
@requiere_rol(ADMIN, CAPTURISTA)
def listar():
    """RF22: GET /api/historial?tipo=&periodoId=&tipoIngreso=&pagina=&porPagina="""
    a = request.args
    return jsonify(
        consultar_historial(
            tipo=a.get("tipo") or None,
            periodo_id=a.get("periodoId") or None,
            tipo_ingreso=a.get("tipoIngreso") or None,
            pagina=a.get("pagina"),
            por_pagina=a.get("porPagina"),
        )
    )
