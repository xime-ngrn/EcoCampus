from app.extensions import db


class AreaEdificio(db.Model):
    __tablename__ = "area_edificio"

    id_area = db.Column(db.Integer, primary_key=True)
    nombre_area = db.Column(db.String(80), unique=True, nullable=False)
    tipo_espacio = db.Column(db.String(40), nullable=False)
