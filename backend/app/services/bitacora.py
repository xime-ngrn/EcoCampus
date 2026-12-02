"""Escritura en la tabla `bitacora` (auditoría operativa).

Usa SQL directo para no depender del modelo de otro módulo. Agrega el asiento a la
transacción en curso; quien llama hace el commit.
"""

import json

from sqlalchemy import text

from ..extensions import db

_INSERT = text(
    """
    INSERT INTO bitacora (id_usuario, accion, entidad, id_entidad, valor_anterior, valor_nuevo, motivo)
    VALUES (:id_usuario, :accion, :entidad, :id_entidad, :anterior, :nuevo, :motivo)
    """
)


def _a_texto(valor) -> str | None:
    if valor is None:
        return None
    return json.dumps(valor, ensure_ascii=False, default=str)


def registrar_bitacora(
    id_usuario, accion, entidad, id_entidad=None, anterior=None, nuevo=None, motivo=None
) -> None:
    db.session.execute(
        _INSERT,
        {
            "id_usuario": id_usuario,
            "accion": accion,
            "entidad": entidad,
            "id_entidad": id_entidad,
            "anterior": _a_texto(anterior),
            "nuevo": _a_texto(nuevo),
            "motivo": motivo,
        },
    )
