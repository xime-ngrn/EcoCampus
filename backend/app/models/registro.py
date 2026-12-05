from app.extensions import db


class RegistroAmbiental(db.Model):
    __tablename__ = "registro_ambiental"

    id_registro = db.Column(db.Integer, primary_key=True)
    folio = db.Column(db.String(20), unique=True)
    id_periodo = db.Column(db.Integer, db.ForeignKey("periodo_registro.id_periodo"), nullable=False)
    id_recurso = db.Column(db.Integer, db.ForeignKey("cat_recurso_residuo.id_recurso"), nullable=False)
    id_area = db.Column(db.Integer, db.ForeignKey("area_edificio.id_area"), nullable=False)
    id_usuario_capturista = db.Column(db.Integer, db.ForeignKey("usuario.id_usuario"), nullable=False)
    tipo_ingreso = db.Column(db.String(25), nullable=False)
    cantidad = db.Column(db.Numeric(12, 2), nullable=False)
    unidad_capturada = db.Column(db.String(15), nullable=False)
    destino_residuo = db.Column(db.String(40))
    variables_actividad_proxy = db.Column(db.Text)
    estado_registro = db.Column(db.String(20), nullable=False, default="VIGENTE")
    observaciones = db.Column(db.Text)
    fecha_registro = db.Column(db.DateTime, nullable=False, server_default=db.func.now())

    periodo = db.relationship("PeriodoRegistro")
    recurso = db.relationship("CatRecursoResiduo")
    area = db.relationship("AreaEdificio")
    capturista = db.relationship("Usuario")
    # RF14: la huella vive y muere con su registro (ON DELETE CASCADE en la BD)
    huella = db.relationship(
        "HuellaCarbono",
        back_populates="registro",
        uselist=False,
        cascade="all, delete-orphan",
    )
