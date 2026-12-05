from app.extensions import db


class Usuario(db.Model):
    __tablename__ = "usuario"

    id_usuario = db.Column(db.Integer, primary_key=True)
    id_rol = db.Column(db.Integer, db.ForeignKey("rol.id_rol"), nullable=False)
    nombre_completo = db.Column(db.String(120), nullable=False)
    correo_electronico = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(60), nullable=False)
    area_adscripcion = db.Column(db.String(80))
    estado_cuenta = db.Column(db.String(15), nullable=False, default="ACTIVA")
    codigo_verificacion = db.Column(db.String(10))
    fecha_alta = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    ultimo_acceso = db.Column(db.DateTime)

    rol = db.relationship("Rol")
