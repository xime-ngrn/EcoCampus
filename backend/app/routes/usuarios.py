"""Gestión de usuarios y roles (RF4). Solo el rol administrador. Prefijo: /api/usuarios.

La API entrega `rol` y `estado` en minúsculas ('capturista', 'activa') y los acepta en
cualquier capitalización. "Dar de baja" una cuenta es dejarla en estado 'inactiva': no se
borra para no perder la autoría de los registros que capturó.

Errores de validación: 400 { "mensaje": "...", "errores": { "<campo>": "..." } }
"""

from flask import Blueprint, jsonify, request
from sqlalchemy import func, or_

from app.extensions import db
from app.models.auth_models import Rol, Sesion, Usuario
from app.routes.auth import FORMATO_CORREO, texto
from app.services.auth_service import (
    MENSAJE_POLITICA_CONTRASENA,
    BcryptHash,
    validar_politica_contrasena,
)
from app.services.bitacora import registrar_bitacora
from app.services.rbac_middleware import requiere_rol, usuario_actual

bp = Blueprint("usuarios", __name__)

ESTADOS_CUENTA = ("ACTIVA", "INACTIVA")
LONGITUD_MAXIMA = {"nombre": 120, "correo": 100, "area": 80}


def _error(mensaje, errores=None, status=400):
    cuerpo = {"mensaje": mensaje}
    if errores:
        cuerpo["errores"] = errores
    return jsonify(cuerpo), status


def _resumen(u):
    """Lo que se guarda en la bitácora antes y después de un cambio."""
    return {
        "nombre": u.nombre_completo,
        "correo": u.correo_electronico,
        "rol": u.rol.nombre_rol.lower(),
        "area": u.area_adscripcion,
        "estado": u.estado_cuenta.lower(),
    }


@bp.get("")
@requiere_rol("ADMINISTRADOR")
def listar_usuarios():
    """GET /api/usuarios?buscar=&rol=&estado=  → [usuario]"""
    buscar = (request.args.get("buscar") or "").strip()
    rol = (request.args.get("rol") or "").strip().upper()
    estado = (request.args.get("estado") or "").strip().upper()

    q = Usuario.query.join(Rol)
    if buscar:
        like = f"%{buscar}%"
        q = q.filter(or_(Usuario.nombre_completo.ilike(like), Usuario.correo_electronico.ilike(like)))
    if rol and rol != "TODOS":
        q = q.filter(func.upper(Rol.nombre_rol) == rol)
    if estado and estado != "TODOS":
        q = q.filter(Usuario.estado_cuenta == estado)

    usuarios = q.order_by(Usuario.nombre_completo.asc()).all()
    return jsonify([u.to_dict() for u in usuarios]), 200


@bp.get("/roles")
@requiere_rol("ADMINISTRADOR")
def listar_roles():
    """GET /api/usuarios/roles  → [{ id, nombre, descripcion }]"""
    roles = Rol.query.order_by(Rol.id_rol.asc()).all()
    return jsonify([r.to_dict() for r in roles]), 200


def _validar_campos(data, *, parcial):
    """Valida nombre, correo, área y rol. Devuelve (valores, errores).

    parcial=True (edición): solo se validan los campos que vienen en el cuerpo.
    """
    valores, errores = {}, {}

    def presente(*claves):
        return not parcial or any(c in data for c in claves)

    if presente("nombre", "nombre_completo"):
        nombre = texto(data, "nombre", "nombre_completo")
        if not nombre:
            errores["nombre"] = "El nombre es obligatorio."
        elif len(nombre) > LONGITUD_MAXIMA["nombre"]:
            errores["nombre"] = f"Máximo {LONGITUD_MAXIMA['nombre']} caracteres."
        valores["nombre"] = nombre

    if presente("correo", "correo_electronico"):
        correo = texto(data, "correo", "correo_electronico").lower()
        if not FORMATO_CORREO.match(correo):
            errores["correo"] = "Escribe un correo válido."
        elif len(correo) > LONGITUD_MAXIMA["correo"]:
            errores["correo"] = f"Máximo {LONGITUD_MAXIMA['correo']} caracteres."
        valores["correo"] = correo

    if presente("area", "area_adscripcion"):
        area = texto(data, "area", "area_adscripcion")
        if len(area) > LONGITUD_MAXIMA["area"]:
            errores["area"] = f"Máximo {LONGITUD_MAXIMA['area']} caracteres."
        valores["area"] = area or None

    if presente("rol"):
        rol = Rol.buscar(texto(data, "rol"))
        if not rol:
            errores["rol"] = "Elige un rol válido."
        valores["rol"] = rol

    return valores, errores


@bp.post("")
@requiere_rol("ADMINISTRADOR")
def crear_usuario():
    """POST /api/usuarios  { nombre, correo, rol, area?, password }  → 201 usuario"""
    data = request.get_json(silent=True) or {}
    valores, errores = _validar_campos(data, parcial=False)

    password = data.get("password") or data.get("contrasena_inicial") or ""
    if not validar_politica_contrasena(password):
        errores["password"] = MENSAJE_POLITICA_CONTRASENA

    if "correo" not in errores and Usuario.query.filter_by(correo_electronico=valores["correo"]).first():
        return _error("El correo ya está registrado.", {"correo": "Ya existe una cuenta con este correo."}, 409)

    if errores:
        return _error("Revisa los datos del usuario.", errores)

    u = Usuario(
        rol=valores["rol"],
        nombre_completo=valores["nombre"],
        correo_electronico=valores["correo"],
        password_hash=BcryptHash.generar_hash(password),
        area_adscripcion=valores["area"],
        estado_cuenta="ACTIVA",
    )
    db.session.add(u)
    db.session.flush()
    registrar_bitacora(usuario_actual().id_usuario, "CREAR", "usuario", u.id_usuario, nuevo=_resumen(u))
    db.session.commit()
    return jsonify(u.to_dict()), 201


@bp.route("/<int:id_usuario>", methods=["PUT", "PATCH"])
@requiere_rol("ADMINISTRADOR")
def actualizar_usuario(id_usuario):
    """PUT /api/usuarios/<id>  { nombre?, correo?, rol?, area?, estado? }  → usuario

    estado: 'activa' | 'inactiva'. Al desactivar se cierran todas las sesiones de la cuenta.
    """
    u = db.session.get(Usuario, id_usuario)
    if not u:
        return _error("Usuario no encontrado.", status=404)

    data = request.get_json(silent=True) or {}
    valores, errores = _validar_campos(data, parcial=True)

    nuevo_estado = None
    if "estado" in data or "estado_cuenta" in data:
        nuevo_estado = texto(data, "estado", "estado_cuenta").upper()
        if nuevo_estado not in ESTADOS_CUENTA:
            errores["estado"] = "El estado debe ser 'activa' o 'inactiva'."

    if errores:
        return _error("Revisa los datos del usuario.", errores)

    # El administrador no puede bloquearse a sí mismo (quedaría el sistema sin quien lo administre)
    if u.id_usuario == usuario_actual().id_usuario:
        if nuevo_estado == "INACTIVA" or (valores.get("rol") and valores["rol"].id_rol != u.id_rol):
            return _error("No puedes desactivar tu propia cuenta ni quitarte el rol de administrador.")

    if "correo" in valores and valores["correo"] != u.correo_electronico:
        dup = Usuario.query.filter(
            Usuario.correo_electronico == valores["correo"], Usuario.id_usuario != id_usuario
        ).first()
        if dup:
            return _error("El correo ya está en uso.", {"correo": "Ya existe una cuenta con este correo."}, 409)

    anterior = _resumen(u)
    if "nombre" in valores:
        u.nombre_completo = valores["nombre"]
    if "correo" in valores:
        u.correo_electronico = valores["correo"]
    if "area" in valores:
        u.area_adscripcion = valores["area"]
    if "rol" in valores:
        u.rol = valores["rol"]
    if nuevo_estado:
        u.estado_cuenta = nuevo_estado
        if nuevo_estado == "INACTIVA":
            Sesion.query.filter_by(id_usuario=u.id_usuario, revocada=False).update({"revocada": True})

    despues = _resumen(u)
    cambios = [c for c in despues if despues[c] != anterior[c]]
    if cambios:
        registrar_bitacora(
            usuario_actual().id_usuario,
            "MODIFICAR",
            "usuario",
            u.id_usuario,
            anterior={c: anterior[c] for c in cambios},
            nuevo={c: despues[c] for c in cambios},
        )
    db.session.commit()
    return jsonify(u.to_dict()), 200
