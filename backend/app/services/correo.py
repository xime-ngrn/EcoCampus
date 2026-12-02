"""Envío de correos con la API de Resend (RF3: enlace y código de recuperación de contraseña).

Railway no permite SMTP, así que se usa la API HTTP de Resend:
https://resend.com/docs/api-reference/emails/send-email

Variables (ver .env.example):
  RESEND_API_KEY  llave de la API (re_...). Sin ella no se envía nada: el mensaje se escribe en
                  el log del backend, que basta para probar en local.
  RESEND_FROM     remitente. Por defecto "EcoCampus <onboarding@resend.dev>".

Plan gratuito: 100 correos al día y 3,000 al mes. Sin un dominio verificado en Resend el remitente
es onboarding@resend.dev y SOLO se puede enviar al correo dueño de la cuenta de Resend; para
cualquier otro destinatario Resend responde 403. Para enviar a todos hay que verificar un dominio.
"""

import json
import urllib.error
import urllib.request

from flask import current_app

RESEND_URL = "https://api.resend.com/emails"
TIMEOUT_SEGUNDOS = 10


def enviar_correo(destinatario: str, asunto: str, cuerpo: str) -> bool:
    """Envía un correo de texto plano. Devuelve False si no se envió (sin llave o por error)."""
    cfg = current_app.config
    api_key = cfg.get("RESEND_API_KEY")

    if not api_key:
        current_app.logger.warning(
            "RESEND_API_KEY no está configurada; el correo NO se envió.\nPara: %s\nAsunto: %s\n\n%s",
            destinatario,
            asunto,
            cuerpo,
        )
        return False

    peticion = urllib.request.Request(
        RESEND_URL,
        method="POST",
        data=json.dumps(
            {"from": cfg["RESEND_FROM"], "to": [destinatario], "subject": asunto, "text": cuerpo}
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "EcoCampus/1.0",
        },
    )

    try:
        with urllib.request.urlopen(peticion, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            id_correo = json.loads(respuesta.read() or b"{}").get("id")
    except urllib.error.HTTPError as error:
        detalle = error.read().decode("utf-8", "replace")[:500]
        current_app.logger.error(
            "Resend rechazó el correo a %s (HTTP %s): %s", destinatario, error.code, detalle
        )
        if error.code == 403:
            current_app.logger.error(
                "Con el plan gratuito y sin dominio verificado, Resend solo envía al correo de la "
                "cuenta de Resend. Verifica un dominio para enviar a cualquier usuario."
            )
        return False
    except (urllib.error.URLError, OSError, ValueError):
        current_app.logger.exception("No se pudo contactar a Resend para enviar el correo a %s", destinatario)
        return False

    current_app.logger.info("Correo enviado con Resend a %s (id %s)", destinatario, id_correo)
    return True
