from app.extensions import db


class CatRecomendacion(db.Model):
    """Catálogo de buenas prácticas (RF19)."""

    __tablename__ = "cat_recomendacion"

    id_recomendacion = db.Column(db.Integer, primary_key=True)
    id_recurso = db.Column(db.Integer, db.ForeignKey("cat_recurso_residuo.id_recurso"), nullable=False)
    titulo = db.Column(db.String(100), nullable=False)
    descripcion_recomendacion = db.Column(db.Text, nullable=False)
    criterio_prioridad = db.Column(db.String(30), nullable=False)

    recurso = db.relationship("CatRecursoResiduo")
