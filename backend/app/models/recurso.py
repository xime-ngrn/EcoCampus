from app.extensions import db


class CatRecursoResiduo(db.Model):
    __tablename__ = "cat_recurso_residuo"

    id_recurso = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), unique=True, nullable=False)
    categoria_circular = db.Column(db.String(40))
    unidad_medida = db.Column(db.String(15), nullable=False)
    rango_min = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    rango_max = db.Column(db.Numeric(10, 2), nullable=False)
