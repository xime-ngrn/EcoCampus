from app.extensions import db


class HuellaCarbono(db.Model):
    """Emisión en kg CO2e de un registro (RF14). Una fila por registro."""

    __tablename__ = "huella_carbono"

    id_huella = db.Column(db.Integer, primary_key=True)
    id_registro = db.Column(
        db.Integer,
        db.ForeignKey("registro_ambiental.id_registro", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    id_periodo = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_factor = db.Column(db.Integer, db.ForeignKey("factor_emision_conversion.id_factor"), nullable=False)
    emision_kg_co2e = db.Column(db.Numeric(14, 4), nullable=False)
    fecha_calculo = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    registro = db.relationship("RegistroAmbiental", back_populates="huella")
    factor = db.relationship("FactorEmisionConversion")
