"""Autenticación (RF1) y recuperación de contraseña (RF3). Prefijo: /api/auth."""

import re
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, g, jsonify, request

from app.extensions import db
from app.models.auth_models import RegistroBitacora, Sesion, TokenRecuperacion, Usuario
from app.services.auth_service import (
    MENSAJE_POLITICA_CONTRASENA,
    BcryptHash,
    generar_jwt,
    validar_politica_contrasena,
)
from app.services.correo import enviar_correo
from app.services.rbac_middleware import requiere_autenticacion

bp = Blueprint("auth", __name__)

FORMATO_CORREO = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

VIGENCIA_RECUPERACION = timedelta(minutes=30)
MAX_INTENTOS_CODIGO = 5
MENSAJE_RECUPERACION = (
    "Si el correo está registrado, recibirás un enlace y un código válidos por 30 minutos."
)
MENSAJE_ENLACE_INVALIDO = "El enlace no es válido o ya expiró. Solicita uno nuevo."
MENSAJE_CODIGO_INVALIDO = "El código no es correcto o ya expiró."


def texto(data, *claves):
    """Primer valor de texto no vacío entre `claves` (ya sin espacios). Ignora valores que no son str."""
    for clave in claves:
        valor = data.get(clave)
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return ""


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


# ---------------------------------------------------------------------------
# RF1 · Iniciar sesión
# ---------------------------------------------------------------------------


@bp.post("/login")
def login():
    """POST /api/auth/login  { correo, password } → { token, expira_en, usuario }"""
    data = request.get_json(silent=True) or {}
    correo = texto(data, "correo", "correo_electronico").lower()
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


@bp.post("/logout")
@requiere_autenticacion
def logout():
    g.sesion_actual.revocar()
    _bitacora(g.usuario_actual.id_usuario, "CIERRE_SESION", "Sesion", g.sesion_actual.id_sesion)
    db.session.commit()
    return jsonify({"mensaje": "Sesión cerrada."}), 200


@bp.get("/me")
@requiere_autenticacion
def perfil_actual():
    return jsonify({"usuario": g.usuario_actual.to_dict()}), 200


# ---------------------------------------------------------------------------
# RF3 · Restablecer contraseña
#
#   1. POST /recuperar       { correo }            → manda por correo un enlace y un código
#   2. POST /validar-codigo  { token }             → el usuario abrió el enlace
#                            { correo, codigo }    → o escribió el código (máx. 5 intentos)
#      → 200 { token }  (el token sirve para el paso 3)
#   3. POST /restablecer     { token, nueva_contrasena }
#
# El token y el código NUNCA viajan en las respuestas de /recuperar: solo llegan al correo.
# ---------------------------------------------------------------------------


def _token_vigente(token):
    if not token:
        return None
    rec = TokenRecuperacion.query.filter_by(token=token).first()
    if not rec or not rec.es_valido() or not rec.usuario.esta_activo():
        return None
    return rec


def _enviar_correo_recuperacion(usuario, rec):
    enlace = f"{current_app.config['FRONTEND_URL']}/recuperar?token={rec.token}"
    minutos = int(VIGENCIA_RECUPERACION.total_seconds() // 60)
    cuerpo = (
        f"Hola, {usuario.nombre_completo}:\n\n"
        "Recibimos una solicitud para restablecer la contraseña de tu cuenta de EcoCampus.\n\n"
        f"Abre este enlace para crear una contraseña nueva:\n{enlace}\n\n"
        f"O escribe este código en la pantalla de recuperación: {rec.codigo}\n\n"
        f"El enlace y el código vencen en {minutos} minutos y solo se pueden usar una vez.\n"
        "Si no fuiste tú, ignora este correo: tu contraseña actual sigue funcionando.\n"
    )
    enviar_correo(usuario.correo_electronico, "EcoCampus · Restablecer contraseña", cuerpo)


@bp.post("/recuperar")
def solicitar_recuperacion():
    data = request.get_json(silent=True) or {}
    correo = texto(data, "correo", "correo_electronico").lower()

    if not FORMATO_CORREO.match(correo):
        return jsonify({"mensaje": "Ingresa un correo electrónico válido."}), 400

    # Misma respuesta exista o no la cuenta, para no revelar qué correos están registrados
    usuario = Usuario.query.filter_by(correo_electronico=correo).first()
    if usuario and usuario.esta_activo():
        # Solo vale la solicitud más reciente
        TokenRecuperacion.query.filter_by(id_usuario=usuario.id_usuario, usado=False).update({"usado": True})
        rec = TokenRecuperacion(
            id_usuario=usuario.id_usuario,
            token=secrets.token_urlsafe(32),
            codigo=f"{secrets.randbelow(1_000_000):06d}",
            fecha_expiracion=datetime.now(timezone.utc) + VIGENCIA_RECUPERACION,
            usado=False,
        )
        db.session.add(rec)
        _bitacora(usuario.id_usuario, "SOLICITUD_RECUPERACION", "Usuario", usuario.id_usuario)
        db.session.commit()
        _enviar_correo_recuperacion(usuario, rec)

    return jsonify({"mensaje": MENSAJE_RECUPERACION}), 200


@bp.post("/validar-codigo")
def validar_codigo():
    data = request.get_json(silent=True) or {}
    token = texto(data, "token")

    # a) Llegó desde el enlace del correo
    if token:
        rec = _token_vigente(token)
        if not rec:
            return jsonify({"mensaje": MENSAJE_ENLACE_INVALIDO}), 400
        return jsonify({"mensaje": "Enlace válido.", "token": rec.token}), 200

    # b) Escribió el código: siempre ligado al correo, nunca se busca un código "suelto"
    correo = texto(data, "correo", "correo_electronico").lower()
    codigo = texto(data, "codigo")
    if not correo or not codigo:
        return jsonify({"mensaje": "Escribe tu correo y el código de 6 dígitos."}), 400

    usuario = Usuario.query.filter_by(correo_electronico=correo).first()
    rec = None
    if usuario:
        rec = (
            TokenRecuperacion.query.filter_by(id_usuario=usuario.id_usuario, usado=False)
            .order_by(TokenRecuperacion.id_token.desc())
            .first()
        )
    if not rec or not rec.es_valido() or not usuario.esta_activo():
        return jsonify({"mensaje": MENSAJE_CODIGO_INVALIDO}), 400

    if not secrets.compare_digest(rec.codigo.encode(), codigo.encode()):
        # Los intentos fallidos quedan en la bitácora; al 5.º el código deja de servir
        _bitacora(usuario.id_usuario, "CODIGO_INVALIDO", "TokenRecuperacion", rec.id_token)
        fallidos = RegistroBitacora.query.filter_by(
            accion="CODIGO_INVALIDO", entidad="TokenRecuperacion", id_entidad=rec.id_token
        ).count()
        if fallidos >= MAX_INTENTOS_CODIGO:
            rec.marcar_usado()
            db.session.commit()
            return jsonify({"mensaje": "Demasiados intentos. Solicita un código nuevo."}), 400
        db.session.commit()
        return jsonify({"mensaje": MENSAJE_CODIGO_INVALIDO}), 400

    return jsonify({"mensaje": "Código aceptado.", "token": rec.token}), 200


@bp.post("/restablecer")
def restablecer_contrasena():
    data = request.get_json(silent=True) or {}
    rec = _token_vigente(texto(data, "token"))
    if not rec:
        return jsonify({"mensaje": MENSAJE_ENLACE_INVALIDO}), 400

    nueva = data.get("nueva_contrasena") or data.get("password") or ""
    if not validar_politica_contrasena(nueva):
        return jsonify({"mensaje": MENSAJE_POLITICA_CONTRASENA}), 400

    usuario = rec.usuario
    usuario.cambiar_contrasena(BcryptHash.generar_hash(nueva))
    rec.marcar_usado()
    # La contraseña anterior deja de servir y también las sesiones abiertas con ella
    Sesion.query.filter_by(id_usuario=usuario.id_usuario, revocada=False).update({"revocada": True})
    _bitacora(usuario.id_usuario, "EDICION", "Usuario", usuario.id_usuario, motivo="Restablecimiento de contraseña")
    db.session.commit()

    return jsonify({"mensaje": "Tu contraseña se actualizó correctamente."}), 200
