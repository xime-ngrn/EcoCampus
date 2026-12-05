from app.extensions import db


class PeriodoRegistro(db.Model):
    __tablename__ = "periodo_registro"
    __table_args__ = (db.CheckConstraint("fecha_inicio < fecha_fin", name="chk_fechas_periodo"),)

    id_periodo = db.Column(db.Integer, primary_key=True)
    nombre_periodo = db.Column(db.String(50), unique=True, nullable=False)
    tipo_periodo = db.Column(db.String(20), nullable=False, default="MENSUAL")
    fecha_inicio = db.Column(db.Date, nullable=False)
    fecha_fin = db.Column(db.Date, nullable=False)
    estado = db.Column(db.String(15), nullable=False, default="ABIERTO")
    poblacion_alumnos = db.Column(db.Integer, nullable=False, default=0)
    poblacion_docentes = db.Column(db.Integer, nullable=False, default=0)
    poblacion_paae = db.Column(db.Integer, nullable=False, default=0)
    dias_habiles = db.Column(db.Integer, nullable=False, default=20)

    @property
    def poblacion_total(self):
        return (self.poblacion_alumnos or 0) + (self.poblacion_docentes or 0) + (self.poblacion_paae or 0)
