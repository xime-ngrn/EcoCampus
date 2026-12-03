
from flask import Blueprint, jsonify, request

from app.services.factores_service import (
    obtener_factores,
    registrar_factor,
    editar_factor,
    desactivar_factor,
    reactivar_factor,
    obtener_factor_vigente
)

bp = Blueprint("factores", __name__)


@bp.get("/")
def listar_factores():
    try:
        factores = obtener_factores()
        return jsonify({
            "factores": factores,
            "total": len(factores)
        }), 200

    except Exception:
        return jsonify({
            "error": "No fue posible consultar los factores."
        }), 500


@bp.post("/")
def crear_factor():
    try:
        datos = request.get_json(silent=True)

        if datos is None:
            return jsonify({
                "error": "Se requiere un cuerpo JSON válido."
            }), 400

        factor = registrar_factor(datos)

        return jsonify({
            "mensaje": "Factor registrado correctamente.",
            "factor": factor
        }), 201

    except ValueError as error:
        return jsonify({
            "error": str(error)
        }), 400

    except Exception:
        return jsonify({
            "error": "No fue posible registrar el factor."
        }), 500


@bp.put("/<int:id_factor>")
def actualizar_factor(id_factor):

    try:
        datos = request.get_json(silent=True)

        if datos is None:
            return jsonify({
                "error": "Se requiere un cuerpo JSON válido."
            }), 400

        factor = editar_factor(id_factor, datos)

        return jsonify({
            "mensaje": "Factor actualizado correctamente.",
            "factor": factor
        }), 200

    except ValueError as error:
        return jsonify({
            "error": str(error)
        }), 400

    except Exception as error:
        import traceback
        traceback.print_exc()
        return jsonify({"error": "No fue posible actualizar el factor."}), 500



@bp.patch("/<int:id_factor>/desactivar")
def desactivar_factor_endpoint(id_factor):
    try:
        factor = desactivar_factor(id_factor)

        return jsonify({
            "mensaje": "Factor desactivado correctamente.",
            "factor": factor
        }), 200

    except ValueError as error:
        return jsonify({
            "error": str(error)
        }), 400

    except Exception:
        import traceback
        traceback.print_exc()

        return jsonify({
            "error": "No fue posible desactivar el factor."
        }), 500



@bp.post("/<int:id_factor>/reactivar")
def reactivar_factor_endpoint(id_factor):
    try:
        factor = reactivar_factor(id_factor)

        return jsonify({
            "mensaje": "Factor reactivado correctamente.",
            "factor": factor
        }), 201

    except ValueError as error:
        return jsonify({
            "error": str(error)
        }), 400

    except Exception:
        import traceback
        traceback.print_exc()

        return jsonify({
            "error": "No fue posible reactivar el factor."
        }), 500



@bp.get("/recurso/<int:id_recurso>/vigente")
def consultar_factor_vigente(id_recurso):
    try:
        factor = obtener_factor_vigente(id_recurso)

        if factor is None:
            return jsonify({
                "error": "El recurso no tiene un factor vigente."
            }), 404

        return jsonify({
            "factor": factor
        }), 200

    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    except Exception:
        return jsonify({
            "error": "Ocurrió un error al consultar el factor vigente."
        }), 500