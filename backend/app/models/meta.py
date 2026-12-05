from app.extensions import db


class MetaReduccion(db.Model):
    __tablename__ = "meta_reduccion"

    id_meta = db.Column(db.Integer, primary_key=True)
    id_recurso = db.Column(db.Integer, db.ForeignKey("cat_recurso_residuo.id_recurso"), nullable=False)
    id_area = db.Column(db.Integer, db.ForeignKey("area_edificio.id_area"))
    id_periodo_base = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_periodo_objetivo = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_usuario_directivo = db.Column(db.Integer, db.ForeignKey("usuario.id_usuario"), nullable=False)
    porcentaje_reduccion = db.Column(db.Numeric(5, 2), nullable=False)
    valor_base = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    valor_objetivo = db.Column(db.Numeric(12, 2), nullable=False)
    porcentaje_avance = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    color_semaforo = db.Column(db.String(10), nullable=False, default="ROJO")
    estado_meta = db.Column(db.String(15), nullable=False, default="ACTIVA")

    recurso = db.relationship("CatRecursoResiduo")
    area = db.relationship("AreaEdificio")
    periodo_objetivo = db.relationship("PeriodoRegistro", foreign_keys=[id_periodo_objetivo])
