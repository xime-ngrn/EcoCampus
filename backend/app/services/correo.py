"""Envío de correos por SMTP (RF3: enlace de recuperación de contraseña).

Se configura con las variables MAIL_* (ver .env.example). Si MAIL_SERVER no está definido no se
envía nada: el mensaje se escribe en el log del backend para poder probar el flujo en local.
"""

import smtplib
from email.message import EmailMessage

from flask import current_app


def enviar_correo(destinatario: str, asunto: str, cuerpo: str) -> bool:
    """Envía un correo de texto plano. Devuelve False si no se envió (sin SMTP o por error)."""
    cfg = current_app.config

    if not cfg.get("MAIL_SERVER"):
        current_app.logger.warning(
            "MAIL_SERVER no está configurado; el correo NO se envió.\nPara: %s\nAsunto: %s\n\n%s",
            destinatario,
            asunto,
            cuerpo,
        )
        return False

    mensaje = EmailMessage()
    mensaje["From"] = cfg.get("MAIL_SENDER") or cfg.get("MAIL_USERNAME")
    mensaje["To"] = destinatario
    mensaje["Subject"] = asunto
    mensaje.set_content(cuerpo)

    try:
        with smtplib.SMTP(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=10) as smtp:
            if cfg.get("MAIL_USE_TLS"):
                smtp.starttls()
            if cfg.get("MAIL_USERNAME"):
                smtp.login(cfg["MAIL_USERNAME"], cfg.get("MAIL_PASSWORD") or "")
            smtp.send_message(mensaje)
    except (smtplib.SMTPException, OSError):
        current_app.logger.exception("No se pudo enviar el correo a %s", destinatario)
        return False
    return True
