
"""consulta los factores y obtiene tambien la informacion del recurso relacionado """

import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from app.extensions import db
from app.models import Bitacora, FactorEmisionConversion, RecursoResiduo


def obtener_factores():
    factores = (
        db.session.query(FactorEmisionConversion)
        .join(FactorEmisionConversion.recurso)
        .order_by(FactorEmisionConversion.id_factor)
        .all()
    )

    resultado = []

    for factor in factores:
        resultado.append({
            "id_factor": factor.id_factor,
            "id_recurso": factor.id_recurso,
            "recurso": factor.recurso.nombre,
            "categoria_circular": factor.recurso.categoria_circular,
            "unidad_medida": factor.recurso.unidad_medida,
            "rango_min": float(factor.recurso.rango_min),
            "rango_max": float(factor.recurso.rango_max),
            "valor_factor": float(factor.valor_factor),
            "unidad_factor": factor.unidad_factor,
            "alcance": factor.alcance,
            "fuente_oficial": factor.fuente_oficial,
            "fecha_vigencia": factor.fecha_vigencia.isoformat(),
            "vigente_hasta": (
                factor.vigente_hasta.isoformat()
                if factor.vigente_hasta else None
            ),
            "es_vigente": factor.es_vigente,
            "parametros_proxy": factor.parametros_proxy
        })

    return resultado




def registrar_factor(datos):
    """Registra un factor nuevo y conserva el historial del anterior."""

    if not isinstance(datos, dict):
        raise ValueError("Los datos enviados no son válidos.")

    campos = [
        "id_recurso",
        "valor_factor",
        "unidad_factor",
        "alcance",
        "fuente_oficial",
        "fecha_vigencia"
    ]

    for campo in campos:
        if datos.get(campo) is None or str(datos[campo]).strip() == "":
            raise ValueError(f"El campo {campo} es obligatorio.")

    try:
        id_recurso = int(datos["id_recurso"])
        valor_factor = Decimal(str(datos["valor_factor"]))
        fecha_vigencia = date.fromisoformat(datos["fecha_vigencia"])
    except (ValueError, TypeError, InvalidOperation):
        raise ValueError("El recurso, valor o fecha tienen un formato inválido.")

    # Validar que el valor sea positivo y finito.
    if not valor_factor.is_finite() or valor_factor <= 0:
        raise ValueError(
            "El valor del factor debe ser mayor que cero y finito."
        )

    if fecha_vigencia > date.today():
        raise ValueError("La fecha de vigencia no puede ser futura.")

    unidad_factor = str(datos["unidad_factor"]).strip()
    alcance = str(datos["alcance"]).strip().upper()
    fuente = str(datos["fuente_oficial"]).strip()

    if alcance not in ("ALCANCE_1", "ALCANCE_2", "ALCANCE_3"):
        raise ValueError("El alcance debe ser ALCANCE_1, ALCANCE_2 o ALCANCE_3.")

    if len(unidad_factor) > 25 or len(fuente) > 120:
        raise ValueError("La unidad o fuente excede la longitud permitida.")

    # Validar los parámetros proxy, si fueron proporcionados.
    parametros_proxy = datos.get("parametros_proxy")

    if parametros_proxy not in (None, ""):
        try:
            if isinstance(parametros_proxy, str):
                parametros_proxy = json.loads(parametros_proxy)

            # Solo aceptar objetos JSON (diccionarios).
            if not isinstance(parametros_proxy, dict):
                raise ValueError(
                    "Los parámetros proxy deben ser un objeto JSON."
                )

            parametros_proxy = json.dumps(
                parametros_proxy,
                ensure_ascii=False
            )

        except (json.JSONDecodeError, TypeError):
            raise ValueError(
                "Los parámetros proxy deben contener JSON válido."
            )
    else:
        parametros_proxy = None

    try:
        # Comprobar que el recurso exista.
        recurso = db.session.get(RecursoResiduo, id_recurso)

        if not recurso:
            raise ValueError("El recurso seleccionado no existe.")

        # Consultar los factores existentes de ese recurso.
        factores = (
            FactorEmisionConversion.query
            .filter_by(id_recurso=id_recurso)
            .with_for_update()
            .all()
        )

        factores_activos = [
            factor for factor in factores if factor.es_vigente
        ]

        if len(factores_activos) > 1:
            raise ValueError(
                "El recurso tiene más de un factor activo. "
                "Es necesario revisar sus registros."
            )

        factor_anterior = (
            factores_activos[0] if factores_activos else None
        )

        # No permitir fechas que se superpongan con el historial.
        for factor in factores:
            if factor.es_vigente:
                continue

            if (
                factor.vigente_hasta is None
                or factor.vigente_hasta >= fecha_vigencia
            ):
                raise ValueError(
                    "La fecha de vigencia se superpone con otro factor "
                    "del historial."
                )

        # Cerrar el factor actualmente activo.
        if factor_anterior:
            if fecha_vigencia <= factor_anterior.fecha_vigencia:
                raise ValueError(
                    "La fecha del nuevo factor debe ser posterior "
                    "a la fecha de inicio del factor actual."
                )

            factor_anterior.es_vigente = False
            factor_anterior.vigente_hasta = (
                fecha_vigencia - timedelta(days=1)
            )

        # Crear el nuevo factor.
        nuevo_factor = FactorEmisionConversion(
            id_recurso=id_recurso,
            valor_factor=valor_factor,
            unidad_factor=unidad_factor,
            alcance=alcance,
            fuente_oficial=fuente,
            fecha_vigencia=fecha_vigencia,
            vigente_hasta=None,
            es_vigente=True,
            parametros_proxy=parametros_proxy
        )

        db.session.add(nuevo_factor)
        db.session.flush()

        # Registrar la operación en la bitácora.
        registro_bitacora = Bitacora(
            id_usuario=None,
            accion="CREAR",
            entidad="factor_emision_conversion",
            id_entidad=nuevo_factor.id_factor,
            valor_anterior=None,
            valor_nuevo=json.dumps({
                "id_factor": nuevo_factor.id_factor,
                "id_recurso": id_recurso,
                "valor_factor": str(valor_factor),
                "unidad_factor": unidad_factor,
                "alcance": alcance,
                "fuente_oficial": fuente,
                "fecha_vigencia": fecha_vigencia.isoformat()
            }, ensure_ascii=False),
            motivo="Registro de un nuevo factor de emisión."
        )

        db.session.add(registro_bitacora)
        db.session.commit()

        return {
            "id_factor": nuevo_factor.id_factor,
            "id_recurso": nuevo_factor.id_recurso,
            "valor_factor": float(nuevo_factor.valor_factor),
            "unidad_factor": nuevo_factor.unidad_factor,
            "alcance": nuevo_factor.alcance,
            "fuente_oficial": nuevo_factor.fuente_oficial,
            "fecha_vigencia": nuevo_factor.fecha_vigencia.isoformat(),
            "vigente_hasta": None,
            "es_vigente": nuevo_factor.es_vigente,
            "parametros_proxy": nuevo_factor.parametros_proxy
        }

    except Exception:
        db.session.rollback()
        raise



def editar_factor(id_factor, datos):
    """Edita los datos de un factor sin alterar su recurso ni vigencia."""

    if not isinstance(datos, dict):
        raise ValueError("Los datos enviados no son válidos.")

    campos_obligatorios = [
        "valor_factor",
        "unidad_factor",
        "alcance",
        "fuente_oficial"
    ]

    for campo in campos_obligatorios:
        if datos.get(campo) is None or str(datos[campo]).strip() == "":
            raise ValueError(f"El campo {campo} es obligatorio.")

    try:
        valor_factor = Decimal(str(datos["valor_factor"]))
    except (ValueError, TypeError, InvalidOperation):
        raise ValueError("El valor del factor no tiene un formato válido.")

    if not valor_factor.is_finite() or valor_factor <= 0:
        raise ValueError("El valor del factor debe ser mayor que cero.")

    unidad_factor = str(datos["unidad_factor"]).strip()
    alcance = str(datos["alcance"]).strip().upper()
    fuente = str(datos["fuente_oficial"]).strip()

    if alcance not in ("ALCANCE_1", "ALCANCE_2", "ALCANCE_3"):
        raise ValueError("El alcance seleccionado no es válido.")

    if len(unidad_factor) > 25 or len(fuente) > 120:
        raise ValueError("La unidad o fuente excede la longitud permitida.")

    parametros_proxy = datos.get("parametros_proxy")

    if parametros_proxy not in (None, ""):
        try:
            if isinstance(parametros_proxy, str):
                parametros_proxy = json.loads(parametros_proxy)

            if not isinstance(parametros_proxy, dict):
                raise ValueError(
                    "Los parámetros proxy deben ser un objeto JSON."
                )

            parametros_proxy = json.dumps(
                parametros_proxy,
                ensure_ascii=False
            )
        except (TypeError, json.JSONDecodeError):
            raise ValueError("Los parámetros proxy deben contener JSON válido.")
    else:
        parametros_proxy = None

    try:
        factor = (
            FactorEmisionConversion.query
            .filter_by(id_factor=id_factor)
            .with_for_update()
            .first()
        )

        if not factor:
            raise ValueError("El factor que intentas editar no existe.")

        if not factor.es_vigente:
            raise ValueError(
                "No se pueden editar factores inactivos para conservar "
                "el historial."
            )

        # Evitar modificar factores utilizados en cálculos anteriores.
        from sqlalchemy import text

        resultado = db.session.execute(
            text("""
                SELECT 1
                FROM huella_carbono
                WHERE id_factor = :id_factor
                LIMIT 1
            """),
            {"id_factor": id_factor}
        ).first()

        if resultado:
            raise ValueError(
                "Este factor ya está asociado a cálculos de huella de carbono. "
                "Registra un factor nuevo para conservar el historial."
            )

        valor_anterior = {
            "valor_factor": str(factor.valor_factor),
            "unidad_factor": factor.unidad_factor,
            "alcance": factor.alcance,
            "fuente_oficial": factor.fuente_oficial,
            "parametros_proxy": factor.parametros_proxy
        }

        # Actualizar únicamente los campos permitidos.
        factor.valor_factor = valor_factor
        factor.unidad_factor = unidad_factor
        factor.alcance = alcance
        factor.fuente_oficial = fuente
        factor.parametros_proxy = parametros_proxy

        valor_nuevo = {
            "valor_factor": str(valor_factor),
            "unidad_factor": unidad_factor,
            "alcance": alcance,
            "fuente_oficial": fuente,
            "parametros_proxy": parametros_proxy
        }

        registro_bitacora = Bitacora(
            id_usuario=None,
            accion="EDITAR",
            entidad="factor_emision_conversion",
            id_entidad=factor.id_factor,
            valor_anterior=json.dumps(
                valor_anterior,
                ensure_ascii=False
            ),
            valor_nuevo=json.dumps(
                valor_nuevo,
                ensure_ascii=False
            ),
            motivo="Modificación de un factor de emisión."
        )

        db.session.add(registro_bitacora)
        db.session.commit()

        return {
            "id_factor": factor.id_factor,
            "id_recurso": factor.id_recurso,
            "valor_factor": float(factor.valor_factor),
            "unidad_factor": factor.unidad_factor,
            "alcance": factor.alcance,
            "fuente_oficial": factor.fuente_oficial,
            "fecha_vigencia": factor.fecha_vigencia.isoformat(),
            "vigente_hasta": (
                factor.vigente_hasta.isoformat()
                if factor.vigente_hasta else None
            ),
            "es_vigente": factor.es_vigente,
            "parametros_proxy": factor.parametros_proxy
        }

    except Exception:
        db.session.rollback()
        raise



def desactivar_factor(id_factor):
    """Desactiva un factor sin eliminar su registro histórico."""

    try:
        factor = (
            FactorEmisionConversion.query
            .filter_by(id_factor=id_factor)
            .with_for_update()
            .first()
        )

        if not factor:
            raise ValueError("El factor que intentas desactivar no existe.")

        if not factor.es_vigente:
            raise ValueError("El factor ya se encuentra desactivado.")

        fecha_desactivacion = date.today()

        if fecha_desactivacion < factor.fecha_vigencia:
            raise ValueError(
                "No se puede desactivar un factor antes de su fecha de vigencia."
            )

        valor_anterior = {
            "es_vigente": factor.es_vigente,
            "vigente_hasta": (
                factor.vigente_hasta.isoformat()
                if factor.vigente_hasta else None
            )
        }

        # Desactivar el factor sin eliminarlo.
        factor.es_vigente = False

        # El factor deja de estar vigente a partir de hoy.
        # Su último día de vigencia será ayer.
        if fecha_desactivacion > factor.fecha_vigencia:
            factor.vigente_hasta = fecha_desactivacion - timedelta(days=1)
        else:
            factor.vigente_hasta = fecha_desactivacion

        valor_nuevo = {
            "es_vigente": False,
            "vigente_hasta": factor.vigente_hasta.isoformat()
        }

        # Registrar la operación en bitácora.
        registro_bitacora = Bitacora(
            id_usuario=None,
            accion="DESACTIVAR",
            entidad="factor_emision_conversion",
            id_entidad=factor.id_factor,
            valor_anterior=json.dumps(
                valor_anterior,
                ensure_ascii=False
            ),
            valor_nuevo=json.dumps(
                valor_nuevo,
                ensure_ascii=False
            ),
            motivo="Desactivación de un factor de emisión."
        )

        db.session.add(registro_bitacora)
        db.session.commit()

        return {
            "id_factor": factor.id_factor,
            "id_recurso": factor.id_recurso,
            "es_vigente": factor.es_vigente,
            "vigente_hasta": factor.vigente_hasta.isoformat()
        }

    except Exception:
        db.session.rollback()
        raise


def reactivar_factor(id_factor):
    """Crea un nuevo factor vigente a partir de uno desactivado."""

    try:
        factor_anterior = (
            FactorEmisionConversion.query
            .filter_by(id_factor=id_factor)
            .with_for_update()
            .first()
        )

        if not factor_anterior:
            raise ValueError("El factor que intentas reactivar no existe.")

        if factor_anterior.es_vigente:
            raise ValueError("El factor ya se encuentra vigente.")

        fecha_reactivacion = date.today()

        if factor_anterior.fecha_vigencia >= fecha_reactivacion:
            raise ValueError(
                "No es posible reactivar este factor en la fecha actual."
            )

        # Consultar los demás factores del mismo recurso.
        otros_factores = (
            FactorEmisionConversion.query
            .filter(
                FactorEmisionConversion.id_recurso == factor_anterior.id_recurso,
                FactorEmisionConversion.id_factor != id_factor
            )
            .with_for_update()
            .all()
        )

        for otro in otros_factores:

            if otro.es_vigente:
                raise ValueError(
                    "Ya existe un factor vigente para este recurso."
                )

            if (
                otro.vigente_hasta is None
                or otro.vigente_hasta >= fecha_reactivacion
            ):
                raise ValueError(
                    "La reactivación se superpone con otro factor "
                    "del historial."
                )

        # Cerrar el periodo del factor anterior hasta ayer.
        if factor_anterior.vigente_hasta >= fecha_reactivacion:
            factor_anterior.vigente_hasta = (
                fecha_reactivacion - timedelta(days=1)
            )

        # Crear un nuevo registro conservando los valores anteriores.
        nuevo_factor = FactorEmisionConversion(
            id_recurso=factor_anterior.id_recurso,
            valor_factor=factor_anterior.valor_factor,
            unidad_factor=factor_anterior.unidad_factor,
            alcance=factor_anterior.alcance,
            fuente_oficial=factor_anterior.fuente_oficial,
            fecha_vigencia=fecha_reactivacion,
            vigente_hasta=None,
            es_vigente=True,
            parametros_proxy=factor_anterior.parametros_proxy
        )

        db.session.add(nuevo_factor)
        db.session.flush()

        # Registrar la operación en bitácora.
        registro_bitacora = Bitacora(
            id_usuario=None,
            accion="REACTIVAR",
            entidad="factor_emision_conversion",
            id_entidad=nuevo_factor.id_factor,
            valor_anterior=json.dumps({
                "id_factor_anterior": factor_anterior.id_factor,
                "es_vigente": False
            }, ensure_ascii=False),
            valor_nuevo=json.dumps({
                "id_factor": nuevo_factor.id_factor,
                "id_factor_origen": factor_anterior.id_factor,
                "es_vigente": True,
                "fecha_vigencia": fecha_reactivacion.isoformat()
            }, ensure_ascii=False),
            motivo="Reactivación mediante un nuevo registro histórico."
        )

        db.session.add(registro_bitacora)
        db.session.commit()

        return {
            "id_factor": nuevo_factor.id_factor,
            "id_factor_origen": factor_anterior.id_factor,
            "id_recurso": nuevo_factor.id_recurso,
            "valor_factor": float(nuevo_factor.valor_factor),
            "unidad_factor": nuevo_factor.unidad_factor,
            "alcance": nuevo_factor.alcance,
            "fuente_oficial": nuevo_factor.fuente_oficial,
            "fecha_vigencia": nuevo_factor.fecha_vigencia.isoformat(),
            "vigente_hasta": None,
            "es_vigente": True,
            "parametros_proxy": nuevo_factor.parametros_proxy
        }

    except Exception:
        db.session.rollback()
        raise



def obtener_factor_vigente(id_recurso):
    """Obtiene el factor vigente de un recurso específico."""

    try:
        id_recurso = int(id_recurso)
    except (ValueError, TypeError):
        raise ValueError("El identificador del recurso no es válido.")

    recurso = db.session.get(RecursoResiduo, id_recurso)

    if not recurso:
        raise ValueError("El recurso seleccionado no existe.")

    factor = (
        FactorEmisionConversion.query
        .filter_by(
            id_recurso=id_recurso,
            es_vigente=True
        )
        .order_by(FactorEmisionConversion.fecha_vigencia.desc())
        .first()
    )

    if not factor:
        return None

    return {
        "id_factor": factor.id_factor,
        "id_recurso": factor.id_recurso,
        "recurso": recurso.nombre,
        "unidad_medida": recurso.unidad_medida,
        "rango_min": float(recurso.rango_min),
        "rango_max": float(recurso.rango_max),
        "valor_factor": float(factor.valor_factor),
        "unidad_factor": factor.unidad_factor,
        "alcance": factor.alcance,
        "fuente_oficial": factor.fuente_oficial,
        "fecha_vigencia": factor.fecha_vigencia.isoformat(),
        "parametros_proxy": factor.parametros_proxy
    }