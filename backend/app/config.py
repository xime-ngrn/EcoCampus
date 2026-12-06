"""Configuración leída de variables de entorno (archivo .env)."""

import os

from dotenv import load_dotenv

load_dotenv()


BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _en_railway():
    """Railway define RAILWAY_ENVIRONMENT_* en todos sus contenedores (no hay que crearlas)."""
    return bool(
        os.getenv("RAILWAY_ENVIRONMENT_ID")
        or os.getenv("RAILWAY_ENVIRONMENT_NAME")
        or os.getenv("RAILWAY_ENVIRONMENT")
    )


def _requerida_en_railway(nombre, como_definirla):
    """En Railway, una variable que falta detiene el arranque con un mensaje claro."""
    if _en_railway():
        raise RuntimeError(
            f"Falta la variable {nombre} en el servicio de Railway. {como_definirla} "
            "y vuelve a desplegar."
        )


def _secret_key():
    llave = os.getenv("SECRET_KEY")
    if not llave:
        # La llave por defecto está en el repositorio: con ella cualquiera firmaría sesiones válidas
        _requerida_en_railway("SECRET_KEY", "Agrega una llave larga y aleatoria")
        llave = "dev-inseguro-cambiar"
    return llave


def _database_url():
    url = os.getenv("DATABASE_URL")
    if not url:
        # Sin esto la app usaría SQLite dentro del contenedor y el deploy fallaría en la migración
        # inicial con "no such index: idx_huella_periodo", que no dice cuál es el problema.
        _requerida_en_railway("DATABASE_URL", "Agrégala con el valor ${{Postgres.DATABASE_URL}}")
        url = "sqlite:///ecocampus.db"
    # Railway entrega "postgresql://..." (o "postgres://..."). Se fija el driver psycopg 3
    # para no depender del que SQLAlchemy elija por defecto según su versión.
    for prefijo in ("postgres://", "postgresql://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url[len(prefijo):]
    return url


def _carpeta_evidencias():
    if os.getenv("EVIDENCIAS_DIR"):
        return os.getenv("EVIDENCIAS_DIR")
    # Si el servicio tiene un volumen, Railway da su ruta en RAILWAY_VOLUME_MOUNT_PATH
    volumen = os.getenv("RAILWAY_VOLUME_MOUNT_PATH")
    if volumen:
        return os.path.join(volumen, "evidencias")
    return os.path.join(BACKEND_DIR, "instance", "evidencias")


def _url_publica():
    """Dominio público del servicio en Railway (RAILWAY_PUBLIC_DOMAIN viene sin https://)."""
    dominio = os.getenv("RAILWAY_PUBLIC_DOMAIN")
    return f"https://{dominio}" if dominio else None


class Config:
    SECRET_KEY = _secret_key()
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
    # Carpeta de los archivos. En Railway debe estar en un VOLUMEN, porque el disco del contenedor
    # se borra en cada deploy. Con un volumen conectado al servicio se usa <volumen>/evidencias
    # sin configurar nada más; EVIDENCIAS_DIR permite elegir otra carpeta.
    EVIDENCIAS_DIR = _carpeta_evidencias()
    # create_app lo avisa en el log: en Railway sin volumen, las evidencias se pierden al desplegar
    EVIDENCIAS_SIN_VOLUMEN = _en_railway() and not (
        os.getenv("EVIDENCIAS_DIR") or os.getenv("RAILWAY_VOLUME_MOUNT_PATH")
    )

    # Recuperación de contraseña (RF3): correos con la API de Resend (Railway no permite SMTP).
    # Sin RESEND_API_KEY no se envía nada y el enlace se escribe en el log del backend (desarrollo).
    RESEND_API_KEY = os.getenv("RESEND_API_KEY")
    RESEND_FROM = os.getenv("RESEND_FROM") or "EcoCampus <onboarding@resend.dev>"

    # URL pública del frontend, para armar el enlace de recuperación que va en el correo.
    # Se fija por configuración (no se toma del encabezado Host) para que nadie pueda
    # mandar enlaces que apunten a otro sitio. En Railway, si no se define FRONTEND_URL, se usa
    # el dominio público del servicio, que sirve también el frontend.
    FRONTEND_URL = (os.getenv("FRONTEND_URL") or _url_publica() or CORS_ORIGINS[0]).rstrip("/")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "llave-solo-para-pruebas-de-32-bytes-o-mas"
    BCRYPT_ROUNDS = 4  # el mínimo de bcrypt: las pruebas no necesitan hashes lentos
    RESEND_API_KEY = None  # las pruebas nunca llaman a Resend de verdad
    FRONTEND_URL = "http://frontend.test"
    EVIDENCIAS_DIR = None  # cada prueba usa su propia carpeta temporal (tmp_path)
    EVIDENCIAS_SIN_VOLUMEN = False
