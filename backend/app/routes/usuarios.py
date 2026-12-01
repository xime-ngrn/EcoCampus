from flask import Blueprint, request, jsonify, g
from sqlalchemy import or_
from app.extensions import db
from app.models.auth_models import Usuario, Rol, Sesion
from app.services.auth_service import BcryptHash, validar_politica_contrasena
from app.services.rbac_middleware import requiere_rol
from app.routes.auth import _bitacora

usuarios_bp = Blueprint("usuarios", __name__, url_prefix="/api/usuarios")


@usuarios_bp.route("", methods=["GET"])
@requiere_rol("ADMINISTRADOR")
def listar_usuarios():
    buscar = (request.args.get("buscar") or "").strip()
    rol = (request.args.get("rol") or "").strip().upper()
    estado = (request.args.get("estado") or "").strip().upper()

    q = Usuario.query.join(Rol)
    if buscar:
        like = f"%{buscar}%"
        q = q.filter(or_(Usuario.nombre_completo.ilike(like), Usuario.correo_electronico.ilike(like)))
    if rol and rol != "TODOS":
        q = q.filter(Rol.nombre_rol == rol)
    if estado and estado != "TODOS":
        q = q.filter(Usuario.estado_cuenta == estado)

    usuarios = q.order_by(Usuario.id_usuario.asc()).all()
    return jsonify([u.to_dict() for u in usuarios]), 200


@usuarios_bp.route("/roles", methods=["GET"])
@requiere_rol("ADMINISTRADOR")
def listar_roles():
    roles = Rol.query.order_by(Rol.id_rol.asc()).all()
    return jsonify([
        {"id": r.id_rol, "nombre": r.nombre_rol, "descripcion": r.descripcion_permisos}
        for r in roles
    ]), 200


@usuarios_bp.route("", methods=["POST"])
@requiere_rol("ADMINISTRADOR")
def crear_usuario():
    data = request.get_json(silent=True) or {}
    nombre = (data.get("nombre") or data.get("nombre_completo") or "").strip()
    correo = (data.get("correo") or data.get("correo_electronico") or "").strip().lower()
    password = data.get("password") or data.get("contrasena_inicial") or ""
    rol_nombre = (data.get("rol") or "").strip().upper()
    area = (data.get("area") or data.get("area_adscripcion") or "").strip()

    if not nombre or not correo or not password or not rol_nombre:
        return jsonify({"mensaje": "Nombre, correo, contraseña y rol son obligatorios."}), 400

    if not validar_politica_contrasena(password):
        return jsonify({"mensaje": "La contraseña debe tener al menos 8 caracteres, una mayúscula y un número."}), 400

    if Usuario.query.filter_by(correo_electronico=correo).first():
        return jsonify({"mensaje": "El correo ya está registrado."}), 409

    rol = Rol.query.filter_by(nombre_rol=rol_nombre).first()
    if not rol:
        return jsonify({"mensaje": "Rol no válido."}), 400

    u = Usuario(
        id_rol=rol.id_rol,
        nombre_completo=nombre,
        correo_electronico=correo,
        password_hash=BcryptHash.generar_hash(password),
        area_adscripcion=area,
        estado_cuenta="ACTIVA",
    )
    db.session.add(u)
    db.session.flush()
    _bitacora(g.usuario_actual.id_usuario, "ALTA", "Usuario", u.id_usuario, nuevo=f"{correo} ({rol_nombre})")
    db.session.commit()
    return jsonify(u.to_dict()), 201


@usuarios_bp.route("/<int:id_usuario>", methods=["PUT", "PATCH"])
@requiere_rol("ADMINISTRADOR")
def actualizar_usuario(id_usuario):
    u = db.session.get(Usuario, id_usuario)
    if not u:
        return jsonify({"mensaje": "Usuario no encontrado."}), 404

    data = request.get_json(silent=True) or {}
    anterior = f"{u.correo_electronico}|{u.rol.nombre_rol}|{u.estado_cuenta}"

    if "nombre" in data or "nombre_completo" in data:
        nuevo_nom = (data.get("nombre") or data.get("nombre_completo") or "").strip()
        if nuevo_nom:
            u.nombre_completo = nuevo_nom

    if "correo" in data or "correo_electronico" in data:
        nuevo_cor = (data.get("correo") or data.get("correo_electronico") or "").strip().lower()
        if nuevo_cor:
            dup = Usuario.query.filter(Usuario.correo_electronico == nuevo_cor, Usuario.id_usuario != id_usuario).first()
            if dup:
                return jsonify({"mensaje": "El correo ya está en uso."}), 409
            u.correo_electronico = nuevo_cor

    if "area" in data or "area_adscripcion" in data:
        u.area_adscripcion = (data.get("area") or data.get("area_adscripcion") or "").strip()

    if "rol" in data and data["rol"]:
        rol = Rol.query.filter_by(nombre_rol=str(data["rol"]).strip().upper()).first()
        if not rol:
            return jsonify({"mensaje": "Rol no válido."}), 400
        u.id_rol = rol.id_rol

    if "estado" in data or "estado_cuenta" in data:
        nuevo_est = str(data.get("estado") or data.get("estado_cuenta") or "").strip().upper()
        if nuevo_est in ("ACTIVA", "INACTIVA"):
            u.estado_cuenta = nuevo_est
            if nuevo_est == "INACTIVA":
                Sesion.query.filter_by(id_usuario=u.id_usuario, revocada=False).update({"revocada": True})

    nuevo = f"{u.correo_electronico}|{u.rol.nombre_rol}|{u.estado_cuenta}"
    _bitacora(g.usuario_actual.id_usuario, "EDICION", "Usuario", u.id_usuario, anterior=anterior, nuevo=nuevo)
    db.session.commit()
    return jsonify(u.to_dict()), 200
