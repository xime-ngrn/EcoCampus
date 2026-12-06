"""Modelo Periodo (RF5) sobre la tabla `periodo_registro` de db/schema.sql.

Su población y sus días hábiles alimentan las estimaciones (RF7, RF8) y los
indicadores normalizados por persona y por día hábil (RF15, RF16).

En la base se guardan en MAYÚSCULAS ('ABIERTO', 'MENSUAL'...); la API los
entrega en minúsculas, que es lo que usa el frontend.
"""

from ..extensions import db

TIPOS_PERIODO = ("mensual", "trimestral", "semestral")
ESTADO_ABIERTO = "ABIERTO"
ESTADO_CERRADO = "CERRADO"


class Periodo(db.Model):
    __tablename__ = "periodo_registro"

    id = db.Column("id_periodo", db.Integer, primary_key=True)
    nombre = db.Column("nombre_periodo", db.String(50), unique=True, nullable=False)
    tipo = db.Column("tipo_periodo", db.String(20), nullable=False, default="MENSUAL")
    fecha_inicio = db.Column(db.Date, nullable=False)
    fecha_fin = db.Column(db.Date, nullable=False)
    estado = db.Column(db.String(15), nullable=False, default=ESTADO_ABIERTO)
    poblacion_alumnos = db.Column(db.Integer, nullable=False, default=0)
    poblacion_docentes = db.Column(db.Integer, nullable=False, default=0)
    poblacion_paae = db.Column(db.Integer, nullable=False, default=0)
    dias_habiles = db.Column(db.Integer, nullable=False, default=20)

    __table_args__ = (db.CheckConstraint("fecha_inicio < fecha_fin", name="chk_fechas_periodo"),)

    @property
    def poblacion_total(self) -> int:
        return self.poblacion_alumnos + self.poblacion_docentes + self.poblacion_paae

    @property
    def esta_abierto(self) -> bool:
        return self.estado == ESTADO_ABIERTO

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "tipo": self.tipo.lower(),
            "fechaInicio": self.fecha_inicio.isoformat(),
            "fechaFin": self.fecha_fin.isoformat(),
            "estado": self.estado.lower(),
            "poblacionAlumnos": self.poblacion_alumnos,
            "poblacionDocentes": self.poblacion_docentes,
            "poblacionPaae": self.poblacion_paae,
            "poblacionTotal": self.poblacion_total,
            "diasHabiles": self.dias_habiles,
        }
