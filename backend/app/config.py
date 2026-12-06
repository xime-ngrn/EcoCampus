"""Configuración leída de variables de entorno (archivo .env)."""

import os

from dotenv import load_dotenv

load_dotenv()


def _database_url():
    url = os.getenv("DATABASE_URL", "sqlite:///ecocampus.db")
    # Railway entrega "postgresql://..." (o "postgres://..."). Se fija el driver psycopg 3
    # para no depender del que SQLAlchemy elija por defecto según su versión.
    for prefijo in ("postgres://", "postgresql://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url[len(prefijo):]
    return url


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-inseguro-cambiar")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Revisa la conexión antes de usarla (PostgreSQL cierra las que quedan inactivas)
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")]

    # Carpeta con el build de Vue (`npm run build`). Solo se define en producción (Dockerfile);
    # en desarrollo queda vacía y el frontend lo sirve Vite.
    FRONTEND_DIST = os.getenv("FRONTEND_DIST")

    # Evidencias documentales (RF11): PDF, JPG o PNG de hasta 5 MB por archivo. La petición
    # completa puede pesar un poco más (el archivo + los datos del registro en el mismo envío).
    EVIDENCIA_MAX_BYTES = 5 * 1024 * 1024
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024
    # Carpeta de los archivos. En Railway debe apuntar a un VOLUMEN (el disco del contenedor se
    # borra en cada deploy), p. ej. EVIDENCIAS_DIR=/data/evidencias con el volumen en /data.
    EVIDENCIAS_DIR = os.getenv("EVIDENCIAS_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "instance", "evidencias"
    )

    # Recuperación de contraseña (RF3): correos con la API de Resend (Railway no permite SMTP).
    # Sin RESEND_API_KEY no se envía nada y el enlace se escribe en el log del backend (desarrollo).
    RESEND_API_KEY = os.getenv("RESEND_API_KEY")
    RESEND_FROM = os.getenv("RESEND_FROM") or "EcoCampus <onboarding@resend.dev>"

    # URL pública del frontend, para armar el enlace de recuperación que va en el correo.
    # Se fija por configuración (no se toma del encabezado Host) para que nadie pueda
    # mandar enlaces que apunten a otro sitio.
    FRONTEND_URL = (os.getenv("FRONTEND_URL") or CORS_ORIGINS[0]).rstrip("/")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "llave-solo-para-pruebas-de-32-bytes-o-mas"
    BCRYPT_ROUNDS = 4  # el mínimo de bcrypt: las pruebas no necesitan hashes lentos
    RESEND_API_KEY = None  # las pruebas nunca llaman a Resend de verdad
    FRONTEND_URL = "http://frontend.test"
    EVIDENCIAS_DIR = None  # cada prueba usa su propia carpeta temporal (tmp_path)
