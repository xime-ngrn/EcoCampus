
from app.extensions import db


class Bitacora(db.Model):
    __tablename__ = "bitacora"

    id_bitacora = db.Column(db.Integer, primary_key=True)

    id_usuario = db.Column(
    db.Integer,
    nullable=True
)

    fecha_hora = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp()
    )

    accion = db.Column(db.String(30), nullable=False)
    entidad = db.Column(db.String(50), nullable=False)
    id_entidad = db.Column(db.Integer, nullable=True)

    valor_anterior = db.Column(db.Text, nullable=True)
    valor_nuevo = db.Column(db.Text, nullable=True)
    motivo = db.Column(db.Text, nullable=True)
