import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, request, jsonify, g
from app.extensions import db
from app.models.auth_models import Usuario, Sesion, TokenRecuperacion, RegistroBitacora
from app.services.auth_service import BcryptHash, generar_jwt, validar_politica_contrasena
from app.services.rbac_middleware import requiere_autenticacion

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _bitacora(id_usuario, accion, entidad, id_entidad=None, anterior=None, nuevo=None, motivo=None):
    db.session.add(
        RegistroBitacora(
            id_usuario=id_usuario,
            accion=accion,
            entidad=entidad,
            id_entidad=id_entidad,
            valor_anterior=anterior,
            valor_nuevo=nuevo,
            motivo=motivo,
        )
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    correo = (data.get("correo") or data.get("correo_electronico") or "").strip().lower()
    password = data.get("password") or data.get("contrasena") or ""

    if not correo or not password:
        return jsonify({"mensaje": "Correo o contraseña incorrectos."}), 401

    usuario = Usuario.query.filter_by(correo_electronico=correo).first()
    if not usuario or not BcryptHash.verificar(password, usuario.password_hash):
        return jsonify({"mensaje": "Correo o contraseña incorrectos."}), 401

    if not usuario.esta_activo():
        return jsonify({"mensaje": "La cuenta está inactiva o dada de baja."}), 403

    token, exp = generar_jwt(usuario)
    sesion = Sesion(id_usuario=usuario.id_usuario, token_jwt=token, fecha_expiracion=exp, revocada=False)
    usuario.ultimo_acceso = datetime.now(timezone.utc)
    db.session.add(sesion)
    _bitacora(usuario.id_usuario, "INICIO_SESION", "Usuario", usuario.id_usuario)
    db.session.commit()

    return jsonify({
        "token": token,
        "expira_en": exp.isoformat(),
        "usuario": usuario.to_dict(),
    }), 200


@auth_bp.route("/logout", methods=["POST"])
@requiere_autenticacion
def logout():
    g.sesion_actual.revocar()
    _bitacora(g.usuario_actual.id_usuario, "CIERRE_SESION", "Sesion", g.sesion_actual.id_sesion)
    db.session.commit()
    return jsonify({"mensaje": "Sesión cerrada."}), 200


@auth_bp.route("/recuperar", methods=["POST"])
def solicitar_recuperacion():
    data = request.get_json(silent=True) or {}
    correo = (data.get("correo") or data.get("correo_electronico") or "").strip().lower()
    resp = {"mensaje": "Si el correo está registrado, recibirás un enlace válido por 30 minutos."}

    if not correo:
        return jsonify({"mensaje": "Ingresa un correo electrónico válido."}), 400

    usuario = Usuario.query.filter_by(correo_electronico=correo).first()
    if not usuario or not usuario.esta_activo():
        return jsonify(resp), 200

    TokenRecuperacion.query.filter_by(id_usuario=usuario.id_usuario, usado=False).update({"usado": True})
    token_str = secrets.token_urlsafe(32)
    codigo_str = f"{secrets.randbelow(1000000):06d}"
    exp = datetime.now(timezone.utc) + timedelta(minutes=30)

    rec = TokenRecuperacion(
        id_usuario=usuario.id_usuario,
        token=token_str,
        codigo=codigo_str,
        fecha_expiracion=exp,
        usado=False,
    )
    usuario.codigo_verificacion = codigo_str
    db.session.add(rec)
    db.session.commit()

    return jsonify({**resp, "token": token_str, "codigo": codigo_str}), 200


@auth_bp.route("/validar-codigo", methods=["POST"])
def validar_codigo():
    data = request.get_json(silent=True) or {}
    token = data.get("token")
    codigo = data.get("codigo")

    rec = None
    if token:
        rec = TokenRecuperacion.query.filter_by(token=token).first()
    elif codigo:
        rec = (
            TokenRecuperacion.query.filter_by(codigo=codigo, usado=False)
            .order_by(TokenRecuperacion.id_token.desc())
            .first()
        )

    if not rec or not rec.es_valido():
        return jsonify({"mensaje": "El enlace o código no es válido o expiró. Solicita uno nuevo."}), 400

    return jsonify({"mensaje": "Código aceptado.", "token": rec.token}), 200


@auth_bp.route("/restablecer", methods=["POST"])
def restablecer_contrasena():
    data = request.get_json(silent=True) or {}
    token = data.get("token")
    codigo = data.get("codigo")
    nueva = data.get("nueva_contrasena") or data.get("password") or ""

    if not validar_politica_contrasena(nueva):
        return jsonify({
            "mensaje": "La contraseña debe tener al menos 8 caracteres, una mayúscula y un número."
        }), 400

    rec = None
    if token:
        rec = TokenRecuperacion.query.filter_by(token=token).first()
    elif codigo:
        rec = (
            TokenRecuperacion.query.filter_by(codigo=codigo, usado=False)
            .order_by(TokenRecuperacion.id_token.desc())
            .first()
        )

    if not rec or not rec.es_valido():
        return jsonify({"mensaje": "El enlace o código no es válido o expiró. Solicita uno nuevo."}), 400

    usuario = rec.usuario
    usuario.cambiar_contrasena(BcryptHash.generar_hash(nueva))
    usuario.codigo_verificacion = None
    rec.marcar_usado()
    Sesion.query.filter_by(id_usuario=usuario.id_usuario, revocada=False).update({"revocada": True})
    _bitacora(usuario.id_usuario, "EDICION", "Usuario", usuario.id_usuario, motivo="Restablecimiento de contraseña")
    db.session.commit()

    return jsonify({"mensaje": "Tu contraseña se actualizó correctamente."}), 200


@auth_bp.route("/me", methods=["GET"])
@requiere_autenticacion
def perfil_actual():
    return jsonify({"usuario": g.usuario_actual.to_dict()}), 200


