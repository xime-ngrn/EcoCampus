"""Evidencias documentales (RF11, RNF11): PDF, JPG o PNG de hasta 5 MB asociados a un registro.

Los archivos van a disco, en la carpeta `EVIDENCIAS_DIR` (en Railway, un volumen), con un nombre
aleatorio; la tabla `evidencia_documental` guarda el nombre original y la ruta relativa.

Además de la extensión se revisa la firma del archivo (los primeros bytes), para no aceptar,
por ejemplo, un ejecutable renombrado a .pdf.
"""

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path, PurePath

from flask import current_app
from sqlalchemy import select

from ..extensions import db
from ..models import EvidenciaDocumental, RegistroAmbiental
from .bitacora import registrar_bitacora
from .errores import ReglaNegocioError
from .periodos import exigir_periodo_abierto
from .rbac_middleware import ADMIN

MAX_EVIDENCIAS_POR_REGISTRO = 5

# extensión → (formato guardado, firma de los primeros bytes, tipo MIME)
FORMATOS = {
    "pdf": ("PDF", b"%PDF-", "application/pdf"),
    "jpg": ("JPG", b"\xff\xd8\xff", "image/jpeg"),
    "jpeg": ("JPG", b"\xff\xd8\xff", "image/jpeg"),
    "png": ("PNG", b"\x89PNG\r\n\x1a\n", "image/png"),
}
MIME_DE_FORMATO = {formato: mime for formato, _, mime in FORMATOS.values()}
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class ArchivoValidado:
    nombre: str
    extension: str
    formato: str
    mime: str
    contenido: bytes


def _limite_bytes() -> int:
    return current_app.config["EVIDENCIA_MAX_BYTES"]


def _carpeta() -> Path:
    carpeta = current_app.config.get("EVIDENCIAS_DIR")
    if not carpeta:
        raise ReglaNegocioError("El servidor no tiene configurada la carpeta de evidencias.", 503)
    return Path(carpeta)


def _nombre_seguro(original: str) -> str:
    """Solo el nombre (sin carpetas), sin caracteres de control y de máximo 150 caracteres."""
    nombre = _CONTROL.sub("", PurePath(original.replace("\\", "/")).name).strip() or "archivo"
    if len(nombre) <= 150:
        return nombre
    base, punto, extension = nombre.rpartition(".")
    return (base[: 149 - len(extension)] + punto + extension) if punto else nombre[:150]


def revisar_archivo(archivo) -> tuple[ArchivoValidado | None, str | None]:
    """Valida un archivo subido (werkzeug FileStorage). Devuelve (archivo, None) o (None, error)."""
    if archivo is None or not archivo.filename:
        return None, "Adjunta un archivo PDF, JPG o PNG."
    extension = archivo.filename.rsplit(".", 1)[-1].lower() if "." in archivo.filename else ""
    if extension not in FORMATOS:
        return None, "Solo se aceptan archivos PDF, JPG o PNG."
    limite = _limite_bytes()
    contenido = archivo.stream.read(limite + 1)
    if not contenido:
        return None, "El archivo está vacío."
    if len(contenido) > limite:
        return None, f"El archivo pesa más de {limite // (1024 * 1024)} MB."
    formato, firma, mime = FORMATOS[extension]
    if not contenido.startswith(firma):
        return None, f"El archivo no es un {formato} válido."
    return ArchivoValidado(_nombre_seguro(archivo.filename), extension, formato, mime, contenido), None


def leer_archivo(archivo) -> ArchivoValidado:
    validado, error = revisar_archivo(archivo)
    if error:
        raise ReglaNegocioError(error, 422, {"evidencia": error})
    return validado


def guardar(registro: RegistroAmbiental, archivo: ArchivoValidado) -> tuple[EvidenciaDocumental, Path]:
    """Escribe el archivo y agrega su fila a la sesión (sin commit). Devuelve la evidencia y la
    ruta en disco: si el commit falla, quien llama debe borrarla con `borrar_archivo`."""
    relativa = f"{registro.id_registro}/{uuid.uuid4().hex}.{archivo.extension}"
    destino = _carpeta() / relativa
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(archivo.contenido)

    evidencia = EvidenciaDocumental(
        id_registro=registro.id_registro,
        nombre_archivo=archivo.nombre,
        formato_archivo=archivo.formato,
        tamano_mb=max(Decimal("0.01"), round(Decimal(len(archivo.contenido)) / 1024 / 1024, 2)),
        ruta_almacenamiento=relativa,
        metadatos=json.dumps(
            {
                "mime": archivo.mime,
                "bytes": len(archivo.contenido),
                "sha256": hashlib.sha256(archivo.contenido).hexdigest(),
            }
        ),
    )
    db.session.add(evidencia)
    return evidencia, destino


def guardar_para_varios(
    registros: list[RegistroAmbiental], archivo: ArchivoValidado
) -> tuple[list[EvidenciaDocumental], Path]:
    """Como `guardar`, pero el mismo archivo queda como evidencia de varios registros (RF10: la
    bitácora de pesaje o el manifiesto cubre todas las categorías). Se escribe una sola vez."""
    primera, destino = guardar(registros[0], archivo)
    copias = [
        EvidenciaDocumental(
            id_registro=registro.id_registro,
            nombre_archivo=primera.nombre_archivo,
            formato_archivo=primera.formato_archivo,
            tamano_mb=primera.tamano_mb,
            ruta_almacenamiento=primera.ruta_almacenamiento,
            metadatos=primera.metadatos,
        )
        for registro in registros[1:]
    ]
    db.session.add_all(copias)
    return [primera, *copias], destino


def borrar_archivo(ruta: Path | None) -> None:
    if ruta is not None:
        ruta.unlink(missing_ok=True)


def evidencia_a_dict(evidencia: EvidenciaDocumental) -> dict:
    metadatos = json.loads(evidencia.metadatos or "{}")
    fecha = evidencia.fecha_carga
    return {
        "id": evidencia.id_evidencia,
        "registroId": evidencia.id_registro,
        "nombre": evidencia.nombre_archivo,
        "formato": evidencia.formato_archivo.lower(),
        "bytes": metadatos.get("bytes"),
        "tamanoMb": float(evidencia.tamano_mb),
        "fechaCarga": fecha.isoformat() if hasattr(fecha, "isoformat") else fecha,
        "url": f"/api/evidencias/{evidencia.id_evidencia}/archivo",
    }


# ------------------------------------------------------------------ API del módulo
def _obtener_registro(registro_id: int) -> RegistroAmbiental:
    registro = db.session.get(RegistroAmbiental, registro_id)
    if registro is None:
        raise ReglaNegocioError("El registro no existe.", 404)
    return registro


def listar_de_registro(registro_id: int) -> list[dict]:
    _obtener_registro(registro_id)
    evidencias = db.session.scalars(
        select(EvidenciaDocumental)
        .where(EvidenciaDocumental.id_registro == registro_id)
        .order_by(EvidenciaDocumental.id_evidencia)
    )
    return [evidencia_a_dict(e) for e in evidencias]


def adjuntar_a_registro(registro_id: int, archivo, usuario, rol: str) -> dict:
    """Agrega una evidencia a un registro ya guardado. Solo en periodos abiertos y solo quien
    capturó el registro (o un administrador)."""
    registro = _obtener_registro(registro_id)
    if rol != ADMIN and registro.id_usuario_capturista != usuario.id_usuario:
        raise ReglaNegocioError("Solo quien capturó el registro puede adjuntarle evidencias.", 403)
    if str(registro.estado_registro).upper() != "VIGENTE":
        raise ReglaNegocioError("El registro ya no está vigente.", 409)
    exigir_periodo_abierto(registro.id_periodo)

    total = db.session.query(EvidenciaDocumental).filter_by(id_registro=registro_id).count()
    if total >= MAX_EVIDENCIAS_POR_REGISTRO:
        raise ReglaNegocioError(
            f"El registro ya tiene {MAX_EVIDENCIAS_POR_REGISTRO} evidencias, que es el máximo.", 409
        )

    validado = leer_archivo(archivo)
    ruta = None
    try:
        evidencia, ruta = guardar(registro, validado)
        db.session.flush()
        registrar_bitacora(
            usuario.id_usuario,
            "CREAR",
            "evidencia_documental",
            evidencia.id_evidencia,
            nuevo={"registro": registro.folio, "archivo": evidencia.nombre_archivo},
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        borrar_archivo(ruta)
        raise
    return evidencia_a_dict(evidencia)


def abrir_archivo(evidencia_id: int) -> tuple[Path, str, str]:
    """(ruta en disco, tipo MIME, nombre original) de una evidencia."""
    evidencia = db.session.get(EvidenciaDocumental, evidencia_id)
    if evidencia is None:
        raise ReglaNegocioError("La evidencia no existe.", 404)
    base = _carpeta().resolve()
    ruta = (base / evidencia.ruta_almacenamiento).resolve()
    if base not in ruta.parents or not ruta.is_file():
        # Pasa si se subió desde otra máquina: la base es compartida, pero los archivos no
        raise ReglaNegocioError("El archivo de esta evidencia no está disponible en este servidor.", 404)
    mime = MIME_DE_FORMATO.get(evidencia.formato_archivo, "application/octet-stream")
    return ruta, mime, evidencia.nombre_archivo
