
from app.extensions import db

"""aqui son los factorees de emision y la conversion """

class FactorEmisionConversion(db.Model):
    __tablename__ = "factor_emision_conversion"

    id_factor = db.Column(db.Integer, primary_key=True)

    id_recurso = db.Column(
        db.Integer,
        db.ForeignKey("cat_recurso_residuo.id_recurso"),
        nullable=False
    )

    valor_factor = db.Column(db.Numeric(12, 6), nullable=False)
    unidad_factor = db.Column(db.String(25), nullable=False)
    alcance = db.Column(db.String(15), nullable=False)
    fuente_oficial = db.Column(db.String(120), nullable=False)

    fecha_vigencia = db.Column(db.Date, nullable=False)
    vigente_hasta = db.Column(db.Date, nullable=True)

    es_vigente = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    parametros_proxy = db.Column(db.Text, nullable=True)

    recurso = db.relationship(
        "RecursoResiduo",
        back_populates="factores"
    )
