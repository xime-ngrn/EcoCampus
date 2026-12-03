
from app.extensions import db

"""catalogo de recursos como elctricidad, agua papel y resifuos """

class RecursoResiduo(db.Model):
    __tablename__ = "cat_recurso_residuo"

    id_recurso = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), nullable=False, unique=True)
    categoria_circular = db.Column(db.String(40), nullable=True)
    unidad_medida = db.Column(db.String(15), nullable=False)
    rango_min = db.Column(db.Numeric(10, 2), nullable=False)
    rango_max = db.Column(db.Numeric(10, 2), nullable=False)

    factores = db.relationship(
        "FactorEmisionConversion",
        back_populates="recurso",
        lazy="select"
    )
