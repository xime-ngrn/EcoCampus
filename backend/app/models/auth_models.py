from datetime import datetime, timezone

from sqlalchemy import func

from app.extensions import db


class Rol(db.Model):
    __tablename__ = "rol"

    id_rol = db.Column(db.Integer, primary_key=True)
    nombre_rol = db.Column(db.String(30), unique=True, nullable=False)
    descripcion_permisos = db.Column(db.String(150), nullable=False)

    usuarios = db.relationship("Usuario", back_populates="rol", lazy="dynamic")

    @classmethod
    def buscar(cls, nombre):
        """Busca un rol sin importar mayúsculas: la API usa 'administrador', la base 'ADMINISTRADOR'."""
        nombre = (nombre or "").strip()
        if not nombre:
            return None
        return cls.query.filter(func.upper(cls.nombre_rol) == nombre.upper()).first()

    def to_dict(self):
        return {
            "id": self.id_rol,
            "nombre": self.nombre_rol.lower(),
            "descripcion": self.descripcion_permisos,
        }


class Usuario(db.Model):
    __tablename__ = "usuario"

    id_usuario = db.Column(db.Integer, primary_key=True)
    id_rol = db.Column(db.Integer, db.ForeignKey("rol.id_rol"), nullable=False)
    nombre_completo = db.Column(db.String(120), nullable=False)
    correo_electronico = db.Column(db.String(100), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(60), nullable=False)
    area_adscripcion = db.Column(db.String(80), nullable=True)
    estado_cuenta = db.Column(db.String(15), nullable=False, default="ACTIVA")
    codigo_verificacion = db.Column(db.String(10), nullable=True)
    fecha_alta = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), server_default=db.func.current_timestamp())
    ultimo_acceso = db.Column(db.DateTime, nullable=True)

    rol = db.relationship("Rol", back_populates="usuarios")
    sesiones = db.relationship("Sesion", back_populates="usuario", lazy="dynamic")
    tokens_recuperacion = db.relationship("TokenRecuperacion", back_populates="usuario", lazy="dynamic")

    def esta_activo(self):
        return self.estado_cuenta == "ACTIVA"

    def tiene_rol(self, nombre_rol):
        return bool(self.rol and self.rol.nombre_rol.upper() == nombre_rol.upper())

    def cambiar_contrasena(self, nuevo_hash):
        self.password_hash = nuevo_hash

    def to_dict(self):
        """Contrato de la API. En la base los valores van en MAYÚSCULAS ('ADMINISTRADOR', 'ACTIVA');
        la API los entrega en minúsculas, que es lo que usa el frontend (constants/roles.js)."""
        return {
            "id": self.id_usuario,
            "nombre": self.nombre_completo,
            "correo": self.correo_electronico,
            "rol": self.rol.nombre_rol.lower() if self.rol else None,
            "area": self.area_adscripcion,
            "estado": (self.estado_cuenta or "").lower(),
            "fechaAlta": self.fecha_alta.isoformat() if self.fecha_alta else None,
            "ultimoAcceso": self.ultimo_acceso.isoformat() if self.ultimo_acceso else None,
        }


class Sesion(db.Model):
    __tablename__ = "sesion"

    id_sesion = db.Column(db.Integer, primary_key=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey("usuario.id_usuario", ondelete="CASCADE"), nullable=False)
    token_jwt = db.Column(db.String(512), unique=True, nullable=False, index=True)
    fecha_inicio = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), server_default=db.func.current_timestamp())
    fecha_expiracion = db.Column(db.DateTime, nullable=False)
    revocada = db.Column(db.Boolean, nullable=False, default=False)

    usuario = db.relationship("Usuario", back_populates="sesiones")

    def esta_vigente(self):
        ahora = datetime.now(timezone.utc).replace(tzinfo=None)
        exp = self.fecha_expiracion.replace(tzinfo=None)
        return (not self.revocada) and (ahora < exp)

    def revocar(self):
        self.revocada = True


class TokenRecuperacion(db.Model):
    __tablename__ = "token_recuperacion"

    id_token = db.Column(db.Integer, primary_key=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey("usuario.id_usuario", ondelete="CASCADE"), nullable=False)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    codigo = db.Column(db.String(10), nullable=False)
    fecha_expiracion = db.Column(db.DateTime, nullable=False)
    usado = db.Column(db.Boolean, nullable=False, default=False)

    usuario = db.relationship("Usuario", back_populates="tokens_recuperacion")

    def es_valido(self):
        ahora = datetime.now(timezone.utc).replace(tzinfo=None)
        exp = self.fecha_expiracion.replace(tzinfo=None)
        return (not self.usado) and (ahora < exp)

    def marcar_usado(self):
        self.usado = True


class RegistroBitacora(db.Model):
    __tablename__ = "bitacora"

    id_bitacora = db.Column(db.Integer, primary_key=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey("usuario.id_usuario", ondelete="SET NULL"), nullable=True)
    fecha_hora = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), server_default=db.func.current_timestamp())
    accion = db.Column(db.String(30), nullable=False)
    entidad = db.Column(db.String(50), nullable=False)
    id_entidad = db.Column(db.Integer, nullable=True)
    valor_anterior = db.Column(db.Text, nullable=True)
    valor_nuevo = db.Column(db.Text, nullable=True)
    motivo = db.Column(db.Text, nullable=True)
